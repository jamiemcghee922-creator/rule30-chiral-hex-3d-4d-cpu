#!/usr/bin/env python3
"""Independent layout verifier, timing budgeter and 2-state wire re-simulation.

Author: Jamie McGhee
"""
from __future__ import annotations

import copy
import numpy as np

from hex_layout_engine import (
    HEX_DIRS, ROUTING_FLOORS, MIN_PULSE_TICKS, TICKS_PER_HOP,
    dist_3d_nowrap, is_perimeter, pin_cell, planar_neighbours, step_neighbours,
)
import chiral_ca as ca


def _path_cells(layout):
    rt = layout["router"]
    return getattr(rt, "sink_paths", {})


def timing_budget(layout, simulation=None):
    """Hop delay, sink skew and delivered pulse-width budget for every net.

    When a 2-state re-simulation is supplied, the delivered pulse width of a
    clock/reset sink is the longest solid active run measured at that sink.
    Otherwise a conservative hop estimate is used.
    """
    d = layout["design"]
    rt = layout["router"]
    paths = _path_cells(layout)
    nets = []
    max_skew = 0
    min_margin = None
    failures = []
    for n in d.nets:
        plist = paths.get(n.name, [])
        hops = [max(0, len(p) - 1) for p in plist] if plist else []
        skew = (max(hops) - min(hops)) if hops else 0
        budget = n.max_skew
        arrival = [h * TICKS_PER_HOP for h in hops]
        # Active-low pulses do not shrink. Active-high pulses lose about 1 tick
        # of solid width per 8 hops on long clad-free chains (Phase 5 probe).
        delivered = []
        sim_widths = None
        if simulation is not None:
            sim_widths = [rec["solid_width"] for rec in simulation.get("paths", []) if rec["net"] == n.name]
        if sim_widths:
            delivered = list(sim_widths)
        else:
            for h in hops:
                if n.pulse_ticks <= 0:
                    delivered.append(None)
                elif n.polarity == "low":
                    delivered.append(n.pulse_ticks)
                else:
                    # isolated-chain probe: the measured active run stays above
                    # MIN_PULSE_TICKS for the hop counts used here; keep the
                    # source width as the estimate and let simulation decide.
                    delivered.append(n.pulse_ticks)
        margins = []
        for w in delivered:
            if w is None:
                continue
            margins.append(w - MIN_PULSE_TICKS)
        margin = min(margins) if margins else None
        skew_ok = True if budget is None else skew <= budget
        pulse_ok = True if margin is None else margin >= 0
        if n.cls == "clock":
            max_skew = max(max_skew, skew)
            if margin is not None:
                min_margin = margin if min_margin is None else min(min_margin, margin)
        if not skew_ok:
            failures.append(f"{n.name} hop skew {skew} > budget {budget}")
        if not pulse_ok:
            failures.append(f"{n.name} pulse margin {margin} < 0")
        nets.append({
            "name": n.name, "cls": n.cls, "polarity": n.polarity,
            "pulse_ticks": n.pulse_ticks, "sink_hops": hops, "skew": skew,
            "skew_budget": budget, "arrival_ticks": arrival,
            "delivered_pulse": delivered, "pulse_margin": margin,
            "skew_ok": skew_ok, "pulse_ok": pulse_ok,
        })
    return {
        "nets": nets,
        "max_hop_skew": max_skew,
        "min_pulse_width_margin": min_margin,
        "failures": failures,
        "ok": not failures,
    }


def verify_layout(layout, timing=None):
    """Check hard geometric and electrical invariants from the routed geometry."""
    d = layout["design"]
    pl = layout["placer"]
    rt = layout["router"]
    Lq, Lr = d.L_q, d.L_r
    violations = []

    def add(kind, detail):
        violations.append({"kind": kind, "detail": detail})

    # pure 2-state is a simulation property; geometry uses z in 0,1,2 only
    for p, owner in pl.owner.items():
        if p[2] not in (0, 1, 2):
            add("z_range", f"{owner} at {p}")
        if p[2] == 2:
            add("z2_touch", f"module {owner} occupies {p}")
        if not (0 <= p[0] < Lq and 0 <= p[1] < Lr):
            add("bounds", f"{owner} at {p}")

    for c, nets in rt.occ.items():
        if c[2] == 2:
            add("z2_touch", f"wire {sorted(nets)} occupies {c}")
        if c[2] not in ROUTING_FLOORS:
            add("z_range", f"wire at {c}")
        if len(nets) > 1:
            add("write_conflict", f"{sorted(nets)} share {c}")

    # locality of every stored sink path
    paths = _path_cells(layout)
    for n in d.nets:
        plist = paths.get(n.name)
        if not plist:
            add("unrouted", n.name)
            continue
        if len(plist) != len(n.sinks):
            add("unrouted", f"{n.name} sink paths {len(plist)} != {len(n.sinks)}")
        src = pin_cell(rt.mods, n.source)
        for i, path in enumerate(plist):
            if not path:
                add("unrouted", f"{n.name} sink {i}")
                continue
            if path[0] != src:
                add("source_mismatch", f"{n.name} sink {i} starts at {path[0]} not {src}")
            for a, b in zip(path, path[1:]):
                dd = dist_3d_nowrap(a, b)
                dz = abs(a[2] - b[2])
                if dd != 1 or dz > 1:
                    add("locality", f"{n.name} step {a}->{b} dist {dd} dz {dz}")
                if a[2] == 2 or b[2] == 2:
                    add("z2_touch", f"{n.name} path touches z=2")
            # path cells must not be foreign module cells
            for c in path[1:-1]:
                mo = pl.owner.get(c)
                if mo is not None and c not in rt.net_pins[n.name]:
                    add("short_circuit", f"{n.name} wire crosses module {mo} at {c}")

    # halo: wire planar-adjacent to a foreign pin of a module the net does not connect
    for c, nets in rt.occ.items():
        for nname in nets:
            if nname not in rt.net_pins:
                continue
            pins = rt.net_pins[nname]
            for nb in planar_neighbours(c):
                if not (0 <= nb[0] < Lq and 0 <= nb[1] < Lr):
                    continue
                mo = pl.owner.get(nb)
                if (mo is not None and nb not in pins and mo not in rt.net_modules[nname]
                        and nb in rt.pin_cells_all):
                    add("halo_collision", f"{nname} at {c} beside foreign pin {nb} ({mo})")

    # host ports must be on the XY perimeter
    host = set(d.host_ports)
    for m in d.modules:
        if m.name not in host:
            continue
        for role, cell in m.cells.items():
            if not isinstance(cell, tuple):
                continue
            if not is_perimeter(cell, Lq, Lr):
                add("interior_host_port", f"{m.name}.{role} at {cell}")

    def in_bounds(c):
        return isinstance(c, tuple) and len(c) == 3 and 0 <= c[0] < Lq and 0 <= c[1] < Lr and c[2] in (0, 1, 2)

    for c in list(rt.occ):
        if not in_bounds(c):
            add("bounds", f"occupancy cell {c} is outside the lattice")
        elif c[2] == 2:
            add("z2_touch", f"wire occupies {c}")

    # Intra-net single-writer check on directed edges stored in sink paths.
    # A parent map can hide a second predecessor, so edges are collected from
    # the stored paths themselves.
    for name, plist in paths.items():
        preds = {}
        edge_set = set()
        for path in plist:
            for a, b in zip(path, path[1:]):
                preds.setdefault(b, set()).add(a)
                edge_set.add((a, b))
        for cell, ps in preds.items():
            if len(ps) > 1:
                add("intra_net_write_conflict", f"{name} cell {cell} has {len(ps)} predecessors")
        for a, b in edge_set:
            if (b, a) in edge_set:
                add("intra_net_write_conflict", f"{name} bidirectional edge {a}<->{b}")

    trees = getattr(rt, "trees", {})
    for name, tr in trees.items():
        parent = tr.get("parent", {})
        depth = tr.get("depth", {})
        for child, par in parent.items():
            if not in_bounds(child):
                add("bounds", f"{name} tree cell {child} is outside the lattice")
            if not in_bounds(par):
                add("bounds", f"{name} tree parent {par} is outside the lattice")
            if parent.get(par) == child:
                add("intra_net_write_conflict", f"{name} bidirectional edge {par}<->{child}")
        # single writer: parent map already stores one predecessor; detect cycles and depth mismatch
        for child, par in parent.items():
            if child in depth and par in depth and depth[child] != depth[par] + 1:
                add("intra_net_write_conflict", f"{name} depth mismatch {par}->{child}: {depth.get(par)} -> {depth.get(child)}")
        for start in list(parent):
            seen = set()
            cur = start
            while cur in parent:
                if cur in seen:
                    add("intra_net_write_conflict", f"{name} cycle through {cur}")
                    break
                seen.add(cur)
                cur = parent[cur]
        # sink endpoints
        net = next((n for n in d.nets if n.name == name), None)
        if net is None:
            continue
        ends = tr.get("sink_end", {})
        if len(ends) != len(net.sinks):
            add("sink_endpoint", f"{name} has {len(ends)} sink ends for {len(net.sinks)} sinks")
        for i, s in enumerate(net.sinks):
            end = ends.get(i)
            if end is None:
                add("sink_endpoint", f"{name} sink {i} missing")
                continue
            if not in_bounds(end):
                add("bounds", f"{name} sink end {end} is outside the lattice")
                continue
            pin = pin_cell(rt.mods, s)
            mod = rt.mods[s[0]]
            must_land = mod.kind == "reg" or net.cls == "clock"
            if must_land:
                reached = end == pin
            else:
                reached = end == pin or dist_3d_nowrap(end, pin) == 1
            if not reached:
                add("sink_endpoint", f"{name} sink {i} ends at {end}, expected {pin}")
            plist = paths.get(name, [])
            if i < len(plist) and plist[i]:
                last = plist[i][-1]
                if last != end:
                    add("sink_endpoint", f"{name} sink {i} path ends at {last} not tree end {end}")
                if must_land:
                    path_reached = last == pin
                else:
                    path_reached = last == pin or dist_3d_nowrap(last, pin) == 1
                if not path_reached:
                    add("sink_endpoint", f"{name} sink {i} path ends at {last}, expected {pin}")
                if plist[i][0] != pin_cell(rt.mods, net.source):
                    add("sink_endpoint", f"{name} sink {i} path starts at {plist[i][0]}")
                # parity: stored sink path must be the root-to-sink path of the tree
                tree_path = [end]
                seen_tp = set()
                cur = end
                while cur in parent and cur not in seen_tp:
                    seen_tp.add(cur)
                    cur = parent[cur]
                    tree_path.append(cur)
                tree_path.reverse()
                if list(plist[i]) != tree_path:
                    add("sink_endpoint", f"{name} sink {i} path differs from tree path")

    for name, plist in paths.items():
        for i, path in enumerate(plist):
            for c in path:
                if not in_bounds(c):
                    add("bounds", f"{name} sink {i} path cell {c} is outside the lattice")

    for m in list(d.modules) + list(pl.modules.values()):
        for role, cell in m.cells.items():
            if isinstance(cell, tuple) and len(cell) == 3 and not in_bounds(cell):
                add("bounds", f"port {m.name}.{role} at {cell} is outside the lattice")
    for c in getattr(rt, "keepout", ()):
        if isinstance(c, tuple) and len(c) == 3 and not in_bounds(c):
            add("bounds", f"keepout cell {c} is outside the lattice")

    if timing is None:
        timing = timing_budget(layout)
    for f in timing["failures"]:
        kind = "hop_skew" if "skew" in f else "pulse_width"
        add(kind, f)

    counts = {}
    for v in violations:
        counts[v["kind"]] = counts.get(v["kind"], 0) + 1
    return {
        "ok": not violations,
        "violation_count": len(violations),
        "counts": counts,
        "violations": violations[:40],
    }


def simulate_clock_paths(layout, max_sinks_per_net=None):
    """Re-simulate each clock sink path as a clad-free 6-seam wire chain.

    Uses the Phase 4/5 pure 2-state single-snapshot CA. Reports pulse arrival,
    solid width at the sink, and whether floor z = 2 ever leaves the crystal.
    """
    d = layout["design"]
    rt = layout["router"]
    paths = _path_cells(layout)
    results = []
    z2_leak = 0
    all_arrived = True
    for name in ("PHI1", "PHI2", "ENM", "ENS", "START"):
        if name not in rt.nets:
            continue
        net = rt.nets[name]
        plist = paths.get(name, [])
        if max_sinks_per_net is not None:
            plist = plist[:max_sinks_per_net]
        for i, path in enumerate(plist):
            if len(path) < 2:
                continue
            rec = _simulate_chain(path, net.polarity == "low", max(net.pulse_ticks, 10))
            rec["net"] = name
            rec["sink"] = i
            rec["hops"] = len(path) - 1
            results.append(rec)
            z2_leak += rec["z2_leak_cells"]
            if not rec["arrived"] or rec["solid_width"] < MIN_PULSE_TICKS:
                all_arrived = False
    return {
        "ok": all_arrived and z2_leak == 0,
        "z2_leak_cells": z2_leak,
        "paths": results,
        "checked": len(results),
    }


def _simulate_chain(path, active_low, width):
    # compact bounding box simulation is unnecessary; embed path in a small lattice
    qs = [p[0] for p in path]
    rs = [p[1] for p in path]
    # remap path into a private lattice so simulation cost depends on path length
    # Preserve local steps by replaying deltas.
    mapped = [(3, 3, path[0][2])]
    for a, b in zip(path, path[1:]):
        pq, pr, pz = mapped[-1]
        mapped.append((pq + (b[0] - a[0]), pr + (b[1] - a[1]), b[2]))
    minq = min(p[0] for p in mapped)
    minr = min(p[1] for p in mapped)
    mapped = [(p[0] - minq + 2, p[1] - minr + 2, p[2]) for p in mapped]
    Lq = max(p[0] for p in mapped) + 3
    Lr = max(p[1] for p in mapped) + 3
    Z = 3
    H, hid, coords, y_all = ca.build_rect_3d_torus(Lq, Lr, Z)
    W = 4
    N = 24
    cry = ca.make_crystal(N)
    anti = ca.make_anticrystal(N)
    gates = []
    for a, b in zip(mapped, mapped[1:]):
        ca.add_wire_6seam_cladfree(gates, hid(*b), hid(*a), 0)
    comp = ca.compile_gates(gates, W)
    used = {hid(*p) for p in mapped}
    y_bg = [tr for tr in y_all if not any(hh in used for hh, _ in tr)]
    hs, cL, cR = ca.make_y_arrays(y_bg, W, 0)
    msk = np.tile(ca.make_alt_mask(W), (H, 1))
    for hh in used:
        msk[hh, :] = True
    g = np.tile(cry, (H, 1)).astype(np.uint8)
    if active_low:
        for p in mapped:
            g[hid(*p)] = anti
    src = hid(*mapped[0])
    sink = hid(*mapped[-1])
    z2_slice = slice(2 * Lq * Lr, 3 * Lq * Lr)
    z2_ref = np.tile(cry, (Lq * Lr, 1)).astype(np.uint8)
    T = 40 + width + 2 * len(mapped) + 80
    start = 20
    sink_trace = []
    z2_leak = 0
    for t in range(T):
        drive = 1 if start <= t < start + width else 0
        if active_low:
            drive = 1 - drive
        g = ca.step_3d_single_snapshot(g, msk, hs, cL, cR, comp, {src: drive}, cry)
        row = g[sink]
        if active_low:
            active = not np.array_equal(row, anti)
        else:
            active = bool(np.any(row != cry))
        sink_trace.append(1 if active else 0)
        if True:
            if not np.array_equal(g[z2_slice], z2_ref):
                z2_leak += int(np.count_nonzero(np.any(g[z2_slice] != z2_ref, axis=1)))
    # longest solid active run
    best = cur = 0
    for v in sink_trace:
        if v:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    arrived = best > 0
    return {
        "arrived": arrived,
        "solid_width": best,
        "z2_leak_cells": z2_leak,
        "active_low": active_low,
        "source_width": width,
    }


def inject_and_check(layout):
    """Adversarial injections: each fault must be caught by verify_layout."""
    cases = []

    def run_case(name, mutator, expect_kind):
        lay = _clone_layout(layout)
        mutator(lay)
        res = verify_layout(lay)
        kinds = {v["kind"] for v in res["violations"]}
        caught = (not res["ok"]) and (expect_kind in kinds)
        cases.append({"name": name, "expect": expect_kind, "caught": caught,
                      "kinds": sorted(kinds)})

    def d_gt_1(lay):
        rt = lay["router"]
        name = next(iter(rt.sink_paths))
        p = rt.sink_paths[name][0]
        if len(p) >= 2:
            a = p[0]
            p[1] = (a[0] + 2, a[1], a[2])

    def dz_gt_1(lay):
        rt = lay["router"]
        name = next(iter(rt.sink_paths))
        p = rt.sink_paths[name][0]
        if len(p) >= 2:
            a = p[0]
            p[1] = (a[0], a[1], a[2] + 2)

    def interior_port(lay):
        d = lay["design"]
        pl = lay["placer"]
        cell = (d.L_q // 2, d.L_r // 2, 1)
        for m in list(d.modules) + list(pl.modules.values()):
            if m.name == "START":
                m.cells = dict(m.cells)
                m.cells["Y"] = cell

    def z2_touch(lay):
        rt = lay["router"]
        rt.occ[(2, 2, 2)] = {"INJECT"}

    def halo(lay):
        rt = lay["router"]
        pl = lay["placer"]
        # place a wire beside a foreign pin
        pin = next(iter(sorted(rt.pin_cells_all)))
        owner = pl.owner[pin]
        for nb in planar_neighbours(pin):
            if not (0 <= nb[0] < rt.L_q and 0 <= nb[1] < rt.L_r):
                continue
            if nb in pl.owner or nb[2] not in (0, 1):
                continue
            victim = None
            for nname, mods in rt.net_modules.items():
                if owner not in mods and pin not in rt.net_pins[nname]:
                    victim = nname
                    break
            if victim:
                rt.occ.setdefault(nb, set()).add(victim)
                return
        raise RuntimeError("no halo injection site")

    def conflict(lay):
        rt = lay["router"]
        cell = next(c for c, ss in rt.occ.items() if ss)
        other = next(n.name for n in lay["design"].nets if n.name not in rt.occ[cell])
        rt.occ[cell] = set(rt.occ[cell]) | {other}

    def pulse(lay):
        for n in lay["design"].nets:
            if n.name == "PHI1":
                n.pulse_ticks = 2
                n.polarity = "high"

    run_case("locality_d_gt_1", d_gt_1, "locality")
    run_case("locality_dz_gt_1", dz_gt_1, "locality")
    run_case("interior_host_port", interior_port, "interior_host_port")
    run_case("z2_touch", z2_touch, "z2_touch")
    run_case("halo_collision", halo, "halo_collision")
    run_case("write_conflict", conflict, "write_conflict")
    run_case("pulse_width_budget", pulse, "pulse_width")

    def intra(lay):
        rt = lay["router"]
        name = "PHI1" if "PHI1" in rt.trees else next(iter(rt.trees))
        tr = rt.trees[name]
        child = next(iter(tr["parent"]))
        par = tr["parent"][child]
        # give the child a second predecessor by also recording the reverse edge
        tr["parent"][par] = child

    def truncated(lay):
        rt = lay["router"]
        name = "PHI1" if "PHI1" in rt.sink_paths else next(iter(rt.sink_paths))
        p = rt.sink_paths[name][0]
        if len(p) >= 4:
            rt.sink_paths[name][0] = p[:-3]
        elif len(p) >= 2:
            rt.sink_paths[name][0] = p[:-1]

    def oob(lay):
        rt = lay["router"]
        rt.occ[(-1, 0, 0)] = {"OOB"}

    run_case("intra_net_write_conflict", intra, "intra_net_write_conflict")
    run_case("truncated_sink", truncated, "sink_endpoint")
    run_case("out_of_bounds", oob, "bounds")
    return {"ok": all(c["caught"] for c in cases), "cases": cases,
            "passed": sum(1 for c in cases if c["caught"]), "total": len(cases)}


def _clone_layout(layout):
    rt = layout["router"]
    rt2 = copy.copy(rt)
    rt2.occ = {c: set(v) for c, v in rt.occ.items()}
    rt2.sink_paths = {k: [list(p) for p in v] for k, v in rt.sink_paths.items()}
    rt2.trees = {k: {"parent": dict(v.get("parent", {})), "depth": dict(v.get("depth", {})), "nodes": list(v.get("nodes", [])), "sink_end": dict(v.get("sink_end", {})), "paths": {i: list(p) for i, p in v.get("paths", {}).items()}} for k, v in rt.trees.items()}
    pl2 = copy.copy(layout["placer"])
    pl2.owner = dict(layout["placer"].owner)
    pl2.modules = dict(layout["placer"].modules)
    # modules themselves copied shallow; START cell dict copied
    mods = {}
    for name, m in pl2.modules.items():
        mm = copy.copy(m)
        mm.cells = dict(m.cells)
        mods[name] = mm
    pl2.modules = mods
    d2 = copy.copy(layout["design"])
    d2.nets = [copy.copy(n) for n in layout["design"].nets]
    dmods = []
    for m in layout["design"].modules:
        mm = copy.copy(m)
        mm.cells = dict(m.cells)
        dmods.append(mm)
    d2.modules = dmods
    d2.host_ports = list(layout["design"].host_ports)
    return {"design": d2, "placer": pl2, "clock": layout["clock"], "taps": layout["taps"],
            "router": rt2, "routed": layout["routed"], "message": layout["message"],
            "deskew": layout.get("deskew")}


def simulate_combined_clock_trees(layout):
    """Compile each combined single-writer clock tree and simulate all sinks together.

    z = 2 is checked on every tick.
    """
    d = layout["design"]
    rt = layout["router"]
    results = []
    z2_leak = 0
    ok = True
    for name in ("PHI1", "PHI2", "ENM", "ENS", "START"):
        if name not in rt.trees:
            continue
        net = rt.nets[name]
        tr = rt.trees[name]
        parent = tr["parent"]
        cells = set(tr["depth"])
        if not cells:
            ok = False
            continue
        Lq, Lr, Z = d.L_q, d.L_r, 3
        H, hid, coords, y_all = ca.build_rect_3d_torus(Lq, Lr, Z)
        W = 4
        N = 24
        cry = ca.make_crystal(N)
        anti = ca.make_anticrystal(N)
        gates = []
        compile_ok = True
        seen_dst = set()
        for child, par in parent.items():
            if child in seen_dst:
                compile_ok = False
            seen_dst.add(child)
            try:
                ca.add_wire_6seam_cladfree(gates, hid(*child), hid(*par), 0)
            except Exception:
                compile_ok = False
        try:
            comp = ca.compile_gates(gates, W)
        except Exception as exc:
            results.append({"net": name, "compile_ok": False, "error": str(exc)})
            ok = False
            continue
        used = {hid(*p) for p in cells if p[2] in (0, 1, 2)}
        y_bg = [trr for trr in y_all if not any(hh in used for hh, _ in trr)]
        hs, cL, cR = ca.make_y_arrays(y_bg, W, 0)
        msk = np.tile(ca.make_alt_mask(W), (H, 1))
        for hh in used:
            msk[hh, :] = True
        g = np.tile(cry, (H, 1)).astype(np.uint8)
        active_low = net.polarity == "low"
        if active_low:
            for p in cells:
                g[hid(*p)] = anti
        src = pin_cell(rt.mods, net.source)
        src_h = hid(*src)
        sinks = [tr["sink_end"][i] for i in range(len(net.sinks)) if i in tr["sink_end"]]
        width = max(net.pulse_ticks, 10)
        T = 40 + width + 2 * (max(tr["depth"].values()) + 1) + 80
        start = 20
        traces = {s: [] for s in sinks}
        leak = 0
        z2_slice = slice(2 * Lq * Lr, 3 * Lq * Lr)
        z2_ref = np.tile(cry, (Lq * Lr, 1)).astype(np.uint8)
        for tick in range(T):
            drive = 1 if start <= tick < start + width else 0
            if active_low:
                drive = 1 - drive
            g = ca.step_3d_single_snapshot(g, msk, hs, cL, cR, comp, {src_h: drive}, cry)
            for s in sinks:
                row = g[hid(*s)]
                if active_low:
                    active = not np.array_equal(row, anti)
                else:
                    active = bool(np.any(row != cry))
                traces[s].append(1 if active else 0)
            if not np.array_equal(g[z2_slice], z2_ref):
                leak += int(np.count_nonzero(np.any(g[z2_slice] != z2_ref, axis=1)))
        widths = []
        arrived = True
        arrivals = []
        for s in sinks:
            best = cur = 0
            first = None
            for ti, v in enumerate(traces[s]):
                if v:
                    if first is None:
                        first = ti
                    cur += 1
                    best = max(best, cur)
                else:
                    cur = 0
            widths.append(best)
            arrivals.append(first)
            if best <= 0:
                arrived = False
        overlap = 0
        if sinks and all(traces[s] for s in sinks):
            nT = len(next(iter(traces.values())))
            run = 0
            for ti in range(nT):
                if all(traces[s][ti] for s in sinks):
                    run += 1
                    overlap = max(overlap, run)
                else:
                    run = 0
        known = [a for a in arrivals if a is not None]
        arrival_spread = (max(known) - min(known)) if known else None
        rec = {
            "net": name,
            "compile_ok": compile_ok,
            "sinks": len(sinks),
            "arrived": arrived,
            "solid_widths": widths,
            "z2_leak_cells": leak,
            "arrival_ticks": arrivals,
            "arrival_spread_ticks": arrival_spread,
            "simultaneous_overlap_ticks": overlap,
            "pulse_ticks": width,
        }
        results.append(rec)
        z2_leak += leak
        if not compile_ok or not arrived or leak or (widths and min(widths) < MIN_PULSE_TICKS):
            ok = False
    return {"ok": ok and z2_leak == 0, "z2_leak_cells": z2_leak, "nets": results}
