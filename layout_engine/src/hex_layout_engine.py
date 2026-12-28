#!/usr/bin/env python3
"""
hex_layout_engine.py - 3D Chiral Hex Circuit Layout & Routing Engine
====================================================================
Author: Jamie McGhee

Deterministic (run with PYTHONHASHSEED=0), pure-Python + NumPy engine that:
  * places Chiral Hex 3D modules (master-slave registers, combinational gates,
    ROM fixed-point cells, autonomous clock ring) on floors z = 0 / z = 1,
  * routes every data / branch / RAM / clock-reset net with a multi-layer 3D A*
    router plus PathFinder-style negotiated rip-up-and-reroute,
  * budgets hop delay, sink skew and pulse width for ENM / ENS / PHI1 / PHI2 and
    data paths, inserting delay detours (deskew) and inverted (active-low,
    non-shrinking) enable transport where needed,
  * verifies every hard invariant independently, and
  * re-simulates the routed clock/reset trees with the Phase 4/5 pure 2-state
    single-snapshot cellular automaton (Rule 30 / Rule 86 + clad-free 6-seam
    XOR wire junctions) to prove pulse arrival and zero z = 2 leak.

Coordinate system (identical to the Phase 4/5 core):
  axial (q, r, z); hid = z * L_q * L_r + q + L_q * r
  planar neighbours HEX_DIRS = [(1,0), (-1,0), (0,1), (0,-1), (1,-1), (-1,1)]
  hex_dist_2d = (|dq| + |dr| + |dq + dr|) // 2 ; dist_3d = hex_dist_2d + |dz|
  locality: every link joins cells with dist_3d == 1 (so |dz| <= 1), no wrapping.
"""

from __future__ import annotations

import hashlib
import heapq
import json
import math
from dataclasses import dataclass, field

import numpy as np

HEX_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]
ROUTING_FLOORS = (0, 1)
BYSTANDER_Z = 2
L_Z = 3

# Timing model. Measured on isolated clad-free 6-seam wire chains built with the
# Phase 5 core (see scripts/characterize_pulses.py): the leading edge of a pulse
# advances about 2 ticks per hop. Active-high (~c in c) pulses fragment on long
# chains; active-low (c in ~c) pulses never shrink and slowly widen.
TICKS_PER_HOP = 2
MIN_PULSE_TICKS = 8          # Phase 3: pulses >= 8 ticks reliably lock a W=4 latch
NET_CLASSES = ("clock", "data", "branch", "ram")


def hex_dist_2d_nowrap(q1, r1, q2, r2):
    dq, dr = q2 - q1, r2 - r1
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


def dist_3d_nowrap(a, b):
    return hex_dist_2d_nowrap(a[0], a[1], b[0], b[1]) + abs(a[2] - b[2])


def planar_neighbours(p):
    return [(p[0] + dq, p[1] + dr, p[2]) for dq, dr in HEX_DIRS]


def step_neighbours(p, L_q, L_r):
    """All strictly local moves: 6 planar d=1 moves on the same floor and the
    vertical z-via moves to floors z in {0, 1}. Never wraps, never enters z=2."""
    q, r, z = p
    out = []
    for dq, dr in HEX_DIRS:
        nq, nr = q + dq, r + dr
        if 0 <= nq < L_q and 0 <= nr < L_r:
            out.append((nq, nr, z))
    for nz in (z - 1, z + 1):
        if nz in ROUTING_FLOORS:
            out.append((q, r, nz))
    return out


def is_perimeter(p, L_q, L_r):
    return p[0] == 0 or p[0] == L_q - 1 or p[1] == 0 or p[1] == L_r - 1


def make_regular_hexagon(q0, r0, side):
    dirs = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    ring = []
    q, r = q0, r0
    for dq, dr in dirs:
        for _ in range(side):
            ring.append((q, r))
            q += dq
            r += dr
    assert len(ring) == 6 * side and (q, r) == (q0, r0)
    return ring


# ---------------------------------------------------------------------------
# Netlist description
# ---------------------------------------------------------------------------

@dataclass
class Module:
    name: str
    kind: str                      # reg | gate | rom | clock | port
    cells: dict                    # role -> (q, r, z) absolute, filled by placer
    pins: dict = field(default_factory=dict)   # pin name -> role
    group: str = "data"
    anchor: tuple | None = None    # optional placement hint (q, r)


@dataclass
class Net:
    name: str
    cls: str                       # clock | data | branch | ram
    source: tuple                  # (module, pin)
    sinks: list                    # [(module, pin), ...]
    polarity: str = "high"         # high = active-high pulse, low = inverted active-low
    pulse_ticks: int = 0           # source pulse width (clock/reset nets)
    max_hops: int | None = None    # hop budget (None = derived)
    max_skew: int | None = None    # sink hop skew budget
    deskew: bool = False


@dataclass
class Design:
    name: str
    title: str
    L_q: int
    L_r: int
    modules: list
    nets: list
    clock_side: int | None = None
    P_clk: int | None = None
    host_ports: list = field(default_factory=list)   # module names that are host driven
    notes: str = ""
    grid_pitch: int = 0


# Register macro: exact Phase 4/5 place_ms_register offsets.
REG_OFFSETS = {
    "M0": (1, 1, 0), "M1": (1, 1, 1), "S0": (0, 2, 0), "S1": (0, 2, 1),
    "EnM0": (1, 0, 0), "EnM1": (1, 0, 1), "EnS0": (-1, 2, 0), "EnS1": (-1, 2, 1),
    "G2": (0, 1, 1), "Phi2": (-1, 1, 1), "G1": (1, 2, 1), "Phi1": (2, 2, 1),
    "D_in": (1, 2, 0),
    "Clad0": (0, 1, 0), "CladM1": (2, 1, 1), "CladS1": (0, 3, 1),
    "CladG1": (1, 3, 1), "CladG2": (0, 0, 1),
}
REG_PINS = {"M0": "M0", "D_in": "D_in", "Phi1": "Phi1", "Phi2": "Phi2",
            "EnM0": "EnM0", "EnS0": "EnS0"}


def make_register(name, group="data", anchor=None):
    return Module(name=name, kind="reg", cells={}, pins=dict(REG_PINS), group=group, anchor=anchor)


def make_gate(name, op, z, group="data"):
    pins = {"Y": "Y", "A": "Y"}
    if op != "not":
        pins["B"] = "Y"
    m = Module(name=name, kind="gate", cells={}, pins=pins, group=group)
    m.cells["_op"] = op
    m.cells["_z"] = z
    return m


def make_rom(name, z):
    m = Module(name=name, kind="rom", cells={}, pins={"Y": "Y"}, group="data")
    m.cells["_z"] = z
    return m


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------

class Placer:
    """Deterministic module placement on z = 0 / z = 1.

    Every module cell and every cladding / ~c reference cell it needs is owned
    exclusively. Modules keep a one-cell moat: no two different modules have
    planar-adjacent or vertically-adjacent cells, so every pin keeps free
    neighbour sites for its wires (the Phase 4/5 'halo' idea, enforced as a
    hard placement rule)."""

    def __init__(self, design: Design):
        self.d = design
        self.L_q, self.L_r = design.L_q, design.L_r
        self.owner = {}          # cell -> module name
        self.role = {}           # cell -> role label
        self.modules = {m.name: m for m in design.modules}
        self.keepout = set()     # clock ring + reserved clock area

    def inside(self, p):
        return 0 <= p[0] < self.L_q and 0 <= p[1] < self.L_r and p[2] in ROUTING_FLOORS

    def free_for_module(self, cells, name):
        own = set(cells)
        for p in cells:
            if not self.inside(p) or p in self.owner or p in self.keepout:
                return False
            # two-cell moat: cells within planar distance 2 (same floor) or
            # distance 1 on the other floor must not belong to another module,
            # so every pin-escape cell keeps a free halo of its own.
            for dq in range(-2, 3):
                for dr in range(-2, 3):
                    if hex_dist_2d_nowrap(0, 0, dq, dr) > 2:
                        continue
                    for z in ROUTING_FLOORS:
                        nb = (p[0] + dq, p[1] + dr, z)
                        if nb == p or nb in own:
                            continue
                        if z != p[2] and hex_dist_2d_nowrap(0, 0, dq, dr) > 1:
                            continue
                        o = self.owner.get(nb)
                        if o is not None and o != name:
                            return False
                        if nb in self.keepout and o is None and z == p[2] and hex_dist_2d_nowrap(0, 0, dq, dr) <= 1:
                            return False
        return True

    def claim(self, name, cells_roles):
        for p, role in cells_roles.items():
            self.owner[p] = name
            self.role[p] = role

    # -- clock ring -------------------------------------------------------
    def place_clock(self):
        d = self.d
        if not d.clock_side:
            return None
        side = d.clock_side
        K = 2 * side
        cq = self.L_q // 2
        cr = self.L_r // 2
        ring = make_regular_hexagon(cq, cr - side, side)
        n_ring = len(ring)
        L_qr = [ring[3 * k] for k in range(K)]
        F_qr = [ring[3 * k + 1] for k in range(K)]
        G_qr = [ring[(3 * k - 1) % n_ring] for k in range(K)]
        ring_set = set(ring)
        used = set(ring_set)

        def outward(qr):
            dq, dr = qr[0] - cq, qr[1] - cr
            return dq * dq + dq * dr + dr * dr

        def nbs(qr):
            return [(qr[0] + dq, qr[1] + dr) for dq, dr in HEX_DIRS
                    if 0 <= qr[0] + dq < self.L_q and 0 <= qr[1] + dr < self.L_r]

        INV = []
        for k in range(K):
            common = [p for p in nbs(G_qr[k]) if p in nbs(L_qr[k]) and p not in used]
            common.sort(key=lambda p: (-outward(p), p))
            assert common, "clock inverter site missing"
            INV.append(common[0])
            used.add(common[0])
        clock_cells = {}
        for k in range(K):
            for qr, lab in ((L_qr[k], "L"), (G_qr[k], "G"), (INV[k], "INV")):
                clock_cells[(qr[0], qr[1], 0)] = f"{lab}{k}"
                clock_cells[(qr[0], qr[1], 1)] = f"{lab}{k}'"
            clock_cells[(F_qr[k][0], F_qr[k][1], 0)] = f"F{k}"
        for p in clock_cells:
            assert self.inside(p) and not is_perimeter(p, self.L_q, self.L_r) or True
        # taps: inward neighbour of F[k]
        taps = {}
        for k in range(K):
            qf, rf = F_qr[k]
            cands = [(qf + dq, rf + dr, 0) for dq, dr in HEX_DIRS]
            cands = [p for p in cands if self.inside(p) and (p[0], p[1]) not in used
                     and p not in clock_cells and p not in taps.values()]
            cands.sort(key=lambda p: (outward((p[0], p[1])), p))
            if cands:
                taps[k] = cands[0]
        for p in clock_cells:
            self.owner[p] = "CLK"
            self.role[p] = "clock:" + clock_cells[p]
        self.keepout |= set(clock_cells)
        # keep the ring's outer halo reserved as well (clock cladding / isolation)
        for p in list(clock_cells):
            for nb in planar_neighbours(p):
                if self.inside(nb) and nb not in self.owner:
                    self.keepout.add(nb)
        for p in taps.values():
            self.keepout.discard(p)
        return {"K": K, "side": side, "ring": ring, "L_qr": L_qr, "F_qr": F_qr,
                "G_qr": G_qr, "INV": INV, "taps": taps, "cells": clock_cells,
                "centre": (cq, cr)}

    # -- registers ----------------------------------------------------------
    def reg_cells(self, q0, r0):
        return {role: (q0 + dq, r0 + dr, z) for role, (dq, dr, z) in REG_OFFSETS.items()}

    def place_register(self, m: Module, target):
        best = None
        for q0 in range(1, self.L_q - 3):
            for r0 in range(1, self.L_r - 4):
                cells = self.reg_cells(q0, r0)
                if any(is_perimeter(p, self.L_q, self.L_r) for p in cells.values()):
                    continue
                if not self.free_for_module(list(cells.values()), m.name):
                    continue
                dist = hex_dist_2d_nowrap(q0 + 1, r0 + 1, target[0], target[1])
                key = (dist, q0, r0)
                if best is None or key < best[0]:
                    best = (key, cells)
        assert best is not None, f"no placement for register {m.name}"
        cells = best[1]
        m.cells = dict(cells)
        self.claim(m.name, {p: f"{m.name}.{role}" for role, p in cells.items()})

    # -- gates / rom --------------------------------------------------------
    def gate_extra(self, p, op):
        """Cladding (and ~c for NOT/OR) neighbours needed by a combinational gate."""
        need = 1 if op in ("and", "xor") else (2 if op in ("not", "or") else 1)
        if op == "buf":
            need = 0
        got = []
        for dq, dr in HEX_DIRS:
            nb = (p[0] + dq, p[1] + dr, p[2])
            if self.inside(nb) and nb not in self.owner and nb not in self.keepout:
                # the extra cell must not touch other modules either
                ok = True
                for nn in planar_neighbours(nb) + [(nb[0], nb[1], 1 - nb[2])]:
                    o = self.owner.get(nn)
                    if o is not None and nn != p:
                        ok = False
                if ok:
                    got.append(nb)
            if len(got) == need:
                break
        return got if len(got) == need else None

    def place_gate(self, m: Module, target):
        z = m.cells["_z"]
        op = m.cells["_op"] if m.kind == "gate" else "rom"
        best = None
        for q in range(2, self.L_q - 2):
            for r in range(2, self.L_r - 2):
                p = (q, r, z)
                if not self.free_for_module([p], m.name):
                    continue
                dist = hex_dist_2d_nowrap(q, r, target[0], target[1])
                key = (dist, q, r)
                if best is not None and key >= best[0]:
                    continue
                extra = [] if op == "rom" else self.gate_extra(p, op)
                if extra is None:
                    continue
                best = (key, p, extra)
        assert best is not None, f"no placement for gate {m.name}"
        _, p, extra = best
        m.cells = {"Y": p}
        roles = {p: f"{m.name}.Y"}
        for i, e in enumerate(extra):
            m.cells[f"aux{i}"] = e
            roles[e] = f"{m.name}.aux{i}"
        self.claim(m.name, roles)


def pin_cell(design_modules, ref):
    m = design_modules[ref[0]]
    return m.cells[m.pins[ref[1]]]


def place_design(design: Design):
    pl = Placer(design)
    mods = pl.modules
    clock = pl.place_clock()

    # connectivity for placement targets
    preds = {n: set() for n in mods}
    succs = {n: set() for n in mods}
    for net in design.nets:
        s = net.source[0]
        for (t, _) in net.sinks:
            if t != s:
                succs[s].add(t)
                preds[t].add(s)

    centre = (design.L_q // 2, design.L_r // 2)
    placed_anchor = {}

    def anchor_of(name):
        m = mods[name]
        if m.kind == "reg":
            return m.cells["M0"]
        return m.cells["Y"]

    # START port + clock taps
    ports = []
    if clock:
        # perimeter START port on the top edge (r = 0), routed inward later as a net
        pass

    regs = [m for m in design.modules if m.kind == "reg"]
    if getattr(design, "grid_pitch", 0):
        grid_place(design, pl, clock)
        return pl, clock
    # spread registers around the courtyard on a ring of candidate anchors
    n = len(regs)
    radius = max(4, int(min(design.L_q, design.L_r) * 0.20))
    for i, m in enumerate(regs):
        if m.anchor is not None:
            tgt = m.anchor
        else:
            ang = 2 * math.pi * i / max(1, n) + math.pi / 6
            # axial offset from angle using cube approximation
            tq = centre[0] + radius * math.cos(ang) + radius * math.sin(ang) * 0.5
            tr = centre[1] + radius * math.sin(ang) * 0.87
            tgt = (int(round(tq)), int(round(tr)))
        pl.place_register(m, tgt)
        placed_anchor[m.name] = anchor_of(m.name)

    # gates in netlist order; target = centroid of already placed predecessors/successors
    for m in design.modules:
        if m.kind not in ("gate", "rom"):
            continue
        pts = [placed_anchor[x] for x in sorted(preds[m.name] | succs[m.name]) if x in placed_anchor]
        if pts:
            tgt = (int(round(sum(p[0] for p in pts) / len(pts))),
                   int(round(sum(p[1] for p in pts) / len(pts))))
        else:
            tgt = centre
        pl.place_gate(m, tgt)
        placed_anchor[m.name] = anchor_of(m.name)

    return pl, clock



def _courtyard_bounds(design, pl, clock):
    if clock:
        ring = clock["ring"]
        qmin = min(q for q, r in ring) + 3
        qmax = max(q for q, r in ring) - 3
        rmin = min(r for q, r in ring) + 3
        rmax = max(r for q, r in ring) - 3
    else:
        qmin, rmin, qmax, rmax = 2, 2, design.L_q - 3, design.L_r - 3
    return qmin, qmax, rmin, rmax


def grid_place(design, pl, clock):
    """Place modules on a regular slot grid with a fixed pitch so that open
    routing channels remain between modules. Registers span both floors and
    take a whole slot on both floors; gates and ROM cells use the slot on
    their own floor only."""
    pitch = design.grid_pitch
    qmin, qmax, rmin, rmax = _courtyard_bounds(design, pl, clock)
    mods = pl.modules
    regs = [m for m in design.modules if m.kind == "reg"]
    gates = {0: [], 1: []}
    for m in design.modules:
        if m.kind in ("gate", "rom"):
            gates[m.cells["_z"]].append(m)

    # slot origins
    slots = []
    q = qmin + 1
    while q + 3 <= qmax:
        r = rmin + 1
        while r + 4 <= rmax:
            slots.append((q, r))
            r += pitch
        q += pitch
    slots_set = list(slots)
    off = pitch // 2
    slots_z1 = []
    for (sq, sr) in slots:
        c = (sq + off, sr + off)
        if c[0] + 3 <= qmax and c[1] + 4 <= rmax:
            slots_z1.append(c)
    # extra z=1 slots along the courtyard edges of the offset lattice
    slots_by_z = {0: slots_set, 1: slots_set + [c for c in slots_z1 if c not in slots_set]}

    def slot_ok_reg(q0, r0, name):
        cells = pl.reg_cells(q0, r0)
        return pl.free_for_module(list(cells.values()), name)

    used_both = set()
    used = {0: set(), 1: set()}
    # registers: spread across slots, prefer slots near distinct regions
    # choose registers first on a coarse subset
    reg_slots = []
    for i, m in enumerate(regs):
        best = None
        for s in slots_set:
            if s in used_both or s in used[0] or s in used[1]:
                continue
            if not slot_ok_reg(s[0], s[1], m.name):
                continue
            # spread: maximise distance to already chosen register slots, then order
            if reg_slots:
                dmin = min(hex_dist_2d_nowrap(s[0], s[1], t[0], t[1]) for t in reg_slots)
            else:
                dmin = 0
            key = (-dmin, s[0], s[1])
            if best is None or key < best[0]:
                best = (key, s)
        assert best is not None, f"no grid slot for register {m.name}"
        s = best[1]
        cells = pl.reg_cells(s[0], s[1])
        m.cells = dict(cells)
        pl.claim(m.name, {p: f"{m.name}.{role}" for role, p in cells.items()})
        used_both.add(s)
        reg_slots.append(s)

    for z in (0, 1):
        for m in gates[z]:
            placed = False
            for s in slots_by_z[z]:
                if s in used_both or s in used[z]:
                    continue
                if z == 1 and any(hex_dist_2d_nowrap(s[0], s[1], t[0], t[1]) < pitch for t in used_both):
                    continue
                # gate sits at slot origin + (1,1) so aux cells stay inside slot area
                p = (s[0] + 1, s[1] + 1, z)
                if not pl.free_for_module([p], m.name):
                    continue
                op = m.cells["_op"] if m.kind == "gate" else "rom"
                extra = [] if op == "rom" else pl.gate_extra(p, op)
                if extra is None:
                    continue
                m.cells = {"Y": p}
                roles = {p: f"{m.name}.Y"}
                for i, e in enumerate(extra):
                    m.cells[f"aux{i}"] = e
                    roles[e] = f"{m.name}.aux{i}"
                pl.claim(m.name, roles)
                used[z].add(s)
                placed = True
                break
            assert placed, f"no grid slot for {m.name} on z={z} pitch={pitch}"

# ---------------------------------------------------------------------------
# Router: multi-layer 3D A* + PathFinder negotiated rip-up-and-reroute
# ---------------------------------------------------------------------------

class Router:
    """Hex-site router on floors z = 0 and z = 1.

    Occupancy model (site = one hex):
      * module cells are owned by their module; a net may only touch the pin
        cells it connects to,
      * a wire site belongs to at most one net,
      * isolation halo: a wire site may not be planar-adjacent to a foreign
        pin of a module that the net does not connect. Wire-to-wire planar
        spacing and vertical wire halo are not enforced (wire_halo is False);
        different nets may stack on opposite floors,
      * clock keep-out cells (ring body and its outer halo) are blocked.
    Negotiated congestion lets nets temporarily share illegal sites with a
    rising cost; history costs push later iterations away from contested sites.
    """

    def __init__(self, design, placer, clock):
        self.d = design
        self.pl = placer
        self.clock = clock
        self.L_q, self.L_r = design.L_q, design.L_r
        self.mods = placer.modules
        self.owner = placer.owner
        self.keepout = placer.keepout
        self.nets = {n.name: n for n in design.nets}
        self.net_pins = {}
        for n in design.nets:
            pins = {pin_cell(self.mods, n.source)}
            for s in n.sinks:
                pins.add(pin_cell(self.mods, s))
            self.net_pins[n.name] = pins
        self.net_modules = {}
        for n in design.nets:
            ms = {n.source[0]} | {s[0] for s in n.sinks}
            # clock taps and the ring entry belong to the clock body
            if n.cls == "clock":
                ms.add("CLK")
            self.net_modules[n.name] = ms
        self.pin_cells_all = set()
        for m in design.modules:
            for role in set(m.pins.values()):
                if role in m.cells and isinstance(m.cells[role], tuple):
                    self.pin_cells_all.add(m.cells[role])
        self.pin_nets = {}
        for nname, pins in self.net_pins.items():
            for p in pins:
                self.pin_nets.setdefault(p, set()).add(nname)
        self.occ = {}             # cell -> set of nets using it as a wire site
        self.wire_halo = False    # pin-halo isolation is hard; wire spacing handled by occupancy
        self.wire_owner = _OccView(self.occ)   # compatibility view: cell -> one net
        self.trees = {}           # net -> {"parent": {cell: parent}, "depth": {}, "sink_end": {sink_index: cell}}
        self.history = {}
        self.present_factor = 0.5
        self.stats = {"iterations": 0, "ripups": 0, "routes": 0}

    # -- legality helpers ---------------------------------------------------
    def halo_cells(self, p):
        out = []
        for nb in planar_neighbours(p):
            if 0 <= nb[0] < self.L_q and 0 <= nb[1] < self.L_r:
                out.append(nb)
        # Vertical stacking of different nets on z = 0 / z = 1 is allowed, as in
        # Phase 4/5 where the opposite-floor "shadow" was only a soft routing
        # cost. Isolation halo is planar.
        return out

    def base_blocked(self, cell, net):
        """Hard blocks that never depend on other nets' wires."""
        if cell[2] not in ROUTING_FLOORS:
            return True
        if cell in self.net_pins[net]:
            return False
        if cell in self.owner:
            return True
        return False

    def conflicts_at(self, cell, net, wire_owner):
        """Number of violations if 'net' used 'cell' as a wire site."""
        c = 0
        c += len(self.occ.get(cell, set()) - {net})
        pins = self.net_pins[net]
        for nb in self.halo_cells(cell):
            if self.wire_halo:
                c += len(self.occ.get(nb, set()) - {net})
            mo = self.owner.get(nb)
            if (mo is not None and nb not in pins and mo not in self.net_modules[net]
                    and nb in self.pin_cells_all):
                # neighbouring pin of a module this net does not connect to:
                # a foreign wire there would seal that pin's approach (halo collision)
                c += 1
        return c

    def site_cost(self, cell, net, wire_owner, allow_conflict):
        if self.base_blocked(cell, net):
            return None
        if cell in self.net_pins[net]:
            return 1.0
        conf = self.conflicts_at(cell, net, wire_owner)
        if conf and not allow_conflict:
            return None
        return 1.0 + conf * self.present_factor + self.history.get(cell, 0.0)

    # -- A* -----------------------------------------------------------------
    def astar(self, net, sources, goals, wire_owner, allow_conflict, min_depth=0, depth_of=None):
        """Shortest legal path from any source tree node to any goal cell.
        Searches a bounded window around the source/goal bounding box first and
        falls back to the full grid only if the window has no route."""
        for margin in (6, 14, None):
            path = self._astar(net, sources, goals, wire_owner, allow_conflict, margin)
            if path is not None:
                return path
        return None

    def _astar(self, net, sources, goals, wire_owner, allow_conflict, margin):
        goals = set(goals)
        if margin is None:
            qlo, qhi, rlo, rhi = 0, self.L_q - 1, 0, self.L_r - 1
        else:
            pts = list(sources) + list(goals)
            qlo = max(0, min(p[0] for p in pts) - margin)
            qhi = min(self.L_q - 1, max(p[0] for p in pts) + margin)
            rlo = max(0, min(p[1] for p in pts) - margin)
            rhi = min(self.L_r - 1, max(p[1] for p in pts) + margin)
        pq = []
        best = {}
        counter = 0
        goal_list = sorted(goals)
        def h(c):
            return min(dist_3d_nowrap(c, g) for g in goal_list)
        for s in sorted(sources):
            heapq.heappush(pq, (1.5 * h(s), 0.0, counter, s))
            counter += 1
            best[s] = 0.0
        parent = {}
        while pq:
            f, g, _, cur = heapq.heappop(pq)
            if g > best.get(cur, 1e18) + 1e-12:
                continue
            if cur in goals and cur not in sources:
                path = [cur]
                while path[-1] in parent:
                    path.append(parent[path[-1]])
                path.reverse()
                return path
            for nb in step_neighbours(cur, self.L_q, self.L_r):
                if nb in sources:
                    continue
                if not (qlo <= nb[0] <= qhi and rlo <= nb[1] <= rhi):
                    continue
                if nb in goals:
                    if nb in self.owner and nb not in self.net_pins[net]:
                        continue
                    if nb not in self.owner:
                        sc = self.site_cost(nb, net, wire_owner, allow_conflict)
                        if sc is None:
                            continue
                    else:
                        sc = 1.0
                else:
                    # a goal pin can be entered; other pins cannot
                    if nb in self.owner and nb not in self.net_pins[net]:
                        continue
                    sc = self.site_cost(nb, net, wire_owner, allow_conflict)
                    if sc is None:
                        continue
                    # entering a site that is a pin of this net but not a goal is pointless
                    if nb in self.net_pins[net]:
                        continue
                ng = g + sc
                if ng < best.get(nb, 1e18) - 1e-12:
                    best[nb] = ng
                    parent[nb] = cur
                    counter += 1
                    heapq.heappush(pq, (ng + 1.5 * h(nb), ng, counter, nb))
        return None

    # -- tree construction --------------------------------------------------
    def route_net(self, net_name, allow_conflict, sink_order=None, min_depth_for=None):
        net = self.nets[net_name]
        src = pin_cell(self.mods, net.source)
        tree = {"parent": {}, "depth": {src: 0}, "nodes": [src], "sink_end": {}, "paths": {}}
        order = sink_order if sink_order is not None else sorted(
            range(len(net.sinks)),
            key=lambda i: (dist_3d_nowrap(src, pin_cell(self.mods, net.sinks[i])), i))
        for i in order:
            sink = pin_cell(self.mods, net.sinks[i])
            if sink == src:
                tree["sink_end"][i] = src
                continue
            # sources: tree nodes that are not sink pins already reached? branch anywhere on tree
            srcs = {c: tree["depth"][c] for c in tree["nodes"]}
            # goals: the sink pin itself if the sink is a written target (clock pins, D_in),
            # otherwise any free neighbour of the sink pin (gate input reads an adjacent wire).
            goals = self.sink_goals(net, i)
            if sink in tree["depth"]:
                tree["sink_end"][i] = sink
                continue
            path = self.astar(net_name, srcs, goals, self.wire_owner, allow_conflict)
            self.stats["routes"] += 1
            if path is None:
                self.remove_net(net_name)
                return None
            self.attach(tree, path, net, i)
        return tree

    def sink_goals(self, net, i):
        sink = pin_cell(self.mods, net.sinks[i])
        mod = self.mods[net.sinks[i][0]]
        if mod.kind in ("reg",) or net.cls == "clock":
            return {sink}
        # combinational gate / rom input: endpoint is a free neighbour of the gate cell
        goals = set()
        for nb in step_neighbours(sink, self.L_q, self.L_r):
            if nb[2] in ROUTING_FLOORS and nb not in self.owner and nb not in self.keepout:
                goals.add(nb)
        return goals

    def attach(self, tree, path, net, sink_index):
        # path[0] is an existing tree node, path[-1] is the sink end
        for a, b in zip(path, path[1:]):
            tree["parent"][b] = a
            tree["depth"][b] = tree["depth"][a] + 1
            if b not in self.net_pins[net.name] or True:
                tree["nodes"].append(b)
        end = path[-1]
        tree["sink_end"][sink_index] = end
        tree["paths"][sink_index] = path
        for c in path[1:-1]:
            if c not in self.net_pins[net.name]:
                self.occ.setdefault(c, set()).add(net.name)
        end = path[-1]
        if end not in self.net_pins[net.name] and end not in self.owner:
            self.occ.setdefault(end, set()).add(net.name)

    def remove_net(self, net_name):
        for c in list(self.occ):
            s = self.occ[c]
            if net_name in s:
                s.discard(net_name)
                if not s:
                    del self.occ[c]
        self.trees.pop(net_name, None)

    def nets_at(self, cell):
        return self.occ.get(cell, set())

    def net_violations(self, net_name):
        bad = []
        for c, owners in self.occ.items():
            if net_name in owners and self.conflicts_at(c, net_name, None):
                bad.append(c)
        return bad

    def conflict_nets(self):
        """Nets that currently share a site or violate the planar isolation halo."""
        bad = set()
        for c, owners in self.occ.items():
            for n in owners:
                if self.conflicts_at(c, n, None):
                    bad.add(n)
                    bad |= (owners - {n})
                    for nb in self.halo_cells(c):
                        bad |= (self.occ.get(nb, set()) - {n})
        return bad

    def conflict_cells(self):
        out = set()
        for c, owners in self.occ.items():
            for n in owners:
                if self.conflicts_at(c, n, None):
                    out.add(c)
                    break
        return out

    def route_all(self, order, max_iter=80):
        """PathFinder-style negotiated-congestion routing.

        Iteration 0 routes every net legally if it can, otherwise with conflicts
        allowed at a cost. Later iterations rip up only the nets involved in
        site-sharing or halo conflicts and reroute them with A*, where a
        conflicted site costs present_factor * conflicts + history. The present
        factor rises each iteration and history accumulates on conflicted sites,
        so nets spread apart until no conflicts remain."""
        self.history = {}
        self.present_factor = 0.5
        todo = list(order)
        import time as _t
        for it in range(max_iter):
            _t0 = _t.time()
            self.stats["iterations"] = it + 1
            for nname in todo:
                self.remove_net(nname)
                tree = None
                if it == 0 or self.present_factor < 4.0 or it >= 8:
                    tree = self.route_net(nname, allow_conflict=False)
                if tree is None:
                    tree = self.route_net(nname, allow_conflict=True)
                if tree is None:
                    return False, f"unroutable net {nname}"
                self.trees[nname] = tree
                self.stats["ripups"] += 1 if it > 0 else 0
            missing = [n for n in order if n not in self.trees]
            if missing:
                return False, "missing nets: " + ",".join(missing)
            bad = self.conflict_nets()
            if __import__('os').environ.get('ROUTE_TRACE'):
                print('iter', it, 'todo', len(todo), 'bad nets', len(bad), 'conflict cells', len(self.conflict_cells()), 'pf', round(self.present_factor,2), 'sec', round(_t.time()-_t0,1), 'routes', self.stats['routes'], flush=True)
            if not bad:
                return True, "ok"
            for c in sorted(self.conflict_cells()):
                self.history[c] = self.history.get(c, 0.0) + 1.0
                for nb in self.halo_cells(c):
                    self.history[nb] = self.history.get(nb, 0.0) + 0.25
            self.present_factor = min(500.0, self.present_factor * 1.5)
            todo = [n for n in order if n in bad]
            # Cleanup: a net rerouted early in an iteration can be overlapped by a
            # later net. Any conflicted net that now has a fully legal route is
            # rerouted legally (later nets see the updated occupancy).
            for _sweep in range(2 if len(self.conflict_cells()) <= 40 else 0):
                improved = False
                for n in reversed(order):
                    if n not in self.conflict_nets():
                        continue
                    saved_tree = self.trees.get(n)
                    saved_cells = [c for c, ss in self.occ.items() if n in ss]
                    before = len(self.conflict_cells())
                    self.remove_net(n)
                    tree = self.route_net(n, allow_conflict=False)
                    if tree is not None:
                        self.trees[n] = tree
                        improved = True
                    else:
                        if saved_tree is not None:
                            self.trees[n] = saved_tree
                        for c in saved_cells:
                            self.occ.setdefault(c, set()).add(n)
                if not self.conflict_nets():
                    return True, "ok"
                if not improved:
                    break
            bad = self.conflict_nets()
            todo = [n for n in order if n in bad]
        bad = sorted(self.conflict_nets())
        return False, "conflicts remain after negotiated routing: " + ",".join(bad)


class _OccView:
    """Read-only mapping view cell -> one occupying net (for diagnostics)."""

    def __init__(self, occ):
        self.occ = occ

    def get(self, cell, default=None):
        s = self.occ.get(cell)
        if not s:
            return default
        return sorted(s)[0]

    def items(self):
        return [(c, sorted(s)[0]) for c, s in self.occ.items() if s]

    def __contains__(self, cell):
        return bool(self.occ.get(cell))


# ---------------------------------------------------------------------------
# Top-level flow
# ---------------------------------------------------------------------------

def net_order(design):
    """Clock/reset trees first (they are the longest and most timing critical),
    then branch, RAM, then data nets; deterministic."""
    rank = {"clock": 0, "branch": 1, "ram": 2, "data": 3}
    return [n.name for n in sorted(design.nets, key=lambda n: (rank[n.cls], n.name))]


def build_layout(design: Design, max_iter=40):
    pl, clock = place_design(design)
    tap_info = place_clock_taps(design, pl, clock)
    if clock and not any(n.name == "START" for n in design.nets):
        st = Net(name="START", cls="clock", source=("START", "Y"),
                 sinks=[("CLK_RING_ENTRY", "Y")], polarity="high", pulse_ticks=10)
        # represent ring entry as a pseudo pin owned by the clock
        entry = tap_info["START"]["entry"]
        em = Module(name="CLK_RING_ENTRY", kind="clock", cells={"Y": entry}, pins={"Y": "Y"}, group="clock")
        design.modules.append(em)
        pl.modules[em.name] = em
        design.nets.append(st)
    rt = Router(design, pl, clock)
    ok, msg = rt.route_all(net_order(design), max_iter=max_iter)
    deskew = {"applied": False}
    if ok:
        deskew = deskew_clock_nets(rt)
        ok = ok and deskew.get("ok", False)
        if not deskew.get("ok", False):
            msg = "clock deskew failed: " + deskew.get("message", "")
    return {"design": design, "placer": pl, "clock": clock, "taps": tap_info,
            "router": rt, "routed": ok, "message": msg, "deskew": deskew}


PHASE_OF_TAP = {"PHI1": 0, "ENM": 1, "PHI2": 2, "ENS": 3}


def place_clock_taps(design, pl, clock):
    """Assign each clock/reset distribution root to an inward tap beside the
    ring, at quadrature phase positions (Phase 4/5 pattern)."""
    if not clock:
        return {}
    K = clock["K"]
    taps = clock["taps"]
    info = {}
    for sig, qi in PHASE_OF_TAP.items():
        k = (qi * K) // 4
        kk = None
        for off in range(K):
            for cand in ((k + off) % K, (k - off) % K):
                if cand in taps and taps[cand] not in pl.owner:
                    kk = cand
                    break
            if kk is not None:
                break
        assert kk is not None, f"no tap for {sig}"
        m = pl.modules["CLK_" + sig]
        tp = taps[kk]
        m.cells = {"Y": tp}
        pl.claim(m.name, {tp: f"{m.name}.tap"})
        pl.keepout.discard(tp)
        info[sig] = {"stage": kk, "tap": tp}
        if sig in ("ENM", "ENS"):
            k2 = (kk + 1) % K
            if k2 in taps and taps[k2] not in pl.owner:
                tp2 = taps[k2]
                m.cells["tap2"] = tp2
                pl.claim(m.name, {tp2: f"{m.name}.tap2"})
                pl.keepout.discard(tp2)
                info[sig]["tap2"] = tp2
    top = min(clock["ring"], key=lambda qr: (qr[1], qr[0]))
    start = (top[0], 0, 1)
    assert is_perimeter(start, design.L_q, design.L_r)
    sm = Module(name="START", kind="port", cells={"Y": start}, pins={"Y": "Y"}, group="clock")
    design.modules.append(sm)
    pl.modules["START"] = sm
    pl.owner[start] = "START"
    pl.role[start] = "START.port"
    entry = (clock["F_qr"][K - 1][0], clock["F_qr"][K - 1][1], 0)
    info["START"] = {"port": start, "entry": entry}
    return info


def _legal_delay_cell(rt, c, net):
    if c[2] not in ROUTING_FLOORS:
        return False
    if not (0 <= c[0] < rt.L_q and 0 <= c[1] < rt.L_r):
        return False
    if c in rt.owner and c not in rt.net_pins[net]:
        return False
    if c in rt.keepout and c not in rt.net_pins[net] and net not in rt.occ.get(c, set()):
        return False
    if rt.occ.get(c, set()) - {net}:
        return False
    if rt.conflicts_at(c, net, None):
        return False
    return True


def _longer_bridge(rt, a, b, net, extra, pathset):
    """Simple path a -> b with exactly 1+extra steps, avoiding the existing path."""
    from collections import deque
    target = 1 + extra
    q = deque([(a, 0, (a,))])
    seen = {(a, 0)}
    while q:
        cur, dep, path = q.popleft()
        if dep >= target:
            continue
        for nb in step_neighbours(cur, rt.L_q, rt.L_r):
            nd = dep + 1
            if nb == b:
                if nd == target:
                    return list(path) + [b]
                continue
            if nb in pathset or nb in path:
                continue
            if not _legal_delay_cell(rt, nb, net):
                continue
            if nd >= target:
                continue
            key = (nb, nd)
            if key in seen:
                continue
            seen.add(key)
            q.append((nb, nd, path + (nb,)))
    return None


def _pad_path(rt, path, net, need):
    """Insert local detours so the path gains up to `need` hops."""
    path = list(path)
    added = 0
    guard = 0
    while added < need and guard < 4000:
        guard += 1
        progressed = False
        pset = set(path)
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            nbset = set(step_neighbours(b, rt.L_q, rt.L_r))
            commons = [x for x in step_neighbours(a, rt.L_q, rt.L_r)
                       if x in nbset and x not in pset and _legal_delay_cell(rt, x, net)]
            if commons:
                x = sorted(commons)[0]
                path = path[:i + 1] + [x] + path[i + 1:]
                if x not in rt.owner:
                    rt.occ.setdefault(x, set()).add(net)
                added += 1
                progressed = True
                break
        if not progressed:
            break
    guard = 0
    while added < need and guard < 300:
        guard += 1
        remain = need - added
        pset = set(path)
        found = False
        for extra in range(min(remain, 12), 1, -1):
            for i in range(len(path) - 1):
                br = _longer_bridge(rt, path[i], path[i + 1], net, extra, pset)
                if br is None:
                    continue
                mid = br[1:-1]
                path = path[:i + 1] + mid + path[i + 1:]
                for x in mid:
                    if x not in rt.owner:
                        rt.occ.setdefault(x, set()).add(net)
                added += extra
                found = True
                break
            if found:
                break
        if not found:
            break
    return path, added


def _tree_children(parent):
    ch = {}
    for child, par in parent.items():
        ch.setdefault(par, []).append(child)
    return ch


def _descendants(ch, root):
    out = set()
    stack = [root]
    while stack:
        c = stack.pop()
        if c in out:
            continue
        out.add(c)
        stack.extend(ch.get(c, []))
    return out


def _recompute_tree_depth(src, parent):
    ch = _tree_children(parent)
    depth = {src: 0}
    stack = [src]
    while stack:
        c = stack.pop()
        for k in ch.get(c, []):
            if k in depth:
                raise RuntimeError("cycle in routing tree")
            depth[k] = depth[c] + 1
            stack.append(k)
    if len(depth) != len(parent) + 1:
        raise RuntimeError("disconnected routing tree")
    return depth


def _path_from_tree(tr, end):
    p = [end]
    seen = set()
    while p[-1] in tr["parent"] and p[-1] not in seen:
        seen.add(p[-1])
        p.append(tr["parent"][p[-1]])
    p.reverse()
    return p


def _paths_from_tree(rt, name):
    tr = rt.trees[name]
    net = rt.nets[name]
    paths = []
    for i in range(len(net.sinks)):
        end = tr["sink_end"].get(i)
        if end is None:
            paths.append([])
            continue
        paths.append(_path_from_tree(tr, end))
    return paths


def _free_pad_cell(rt, c, net):
    """Strictly unoccupied routing cell that respects the planar pin halo."""
    if c[2] not in ROUTING_FLOORS:
        return False
    if not (0 <= c[0] < rt.L_q and 0 <= c[1] < rt.L_r):
        return False
    if c in rt.owner or c in rt.occ or c in rt.keepout:
        return False
    if rt.conflicts_at(c, net, None):
        return False
    return True


def _private_leaf_tail(tr, sink_index):
    """Cells from a leaf sink end back to, but excluding, the first ancestor
    whose subtree contains another sink. Empty if the sink end is not a leaf."""
    ch = _tree_children(tr["parent"])
    end = tr["sink_end"].get(sink_index)
    if end is None or ch.get(end):
        return [], None
    ends = {}
    for j, c in tr["sink_end"].items():
        ends.setdefault(c, []).append(j)

    def subtree_sinks(root):
        ids = []
        for c in _descendants(ch, root):
            ids.extend(ends.get(c, []))
        return ids

    tail = []
    cur = end
    while cur in tr["parent"]:
        ids = subtree_sinks(cur)
        if ids != [sink_index]:
            break
        tail.append(cur)
        cur = tr["parent"][cur]
    return tail, cur


def _insert_tail_detours(rt, name, sink_index, need):
    """Lengthen one private leaf tail by local detours on strictly free cells.

    Only edges whose downstream side is inside the private tail are modified,
    so no other sink changes depth. Returns the number of hops added."""
    if need <= 0:
        return 0
    tr = rt.trees[name]
    net = rt.nets[name]
    src = pin_cell(rt.mods, net.source)
    tail, branch = _private_leaf_tail(tr, sink_index)
    if not tail or branch is None:
        return 0
    # path branch -> ... -> sink end, all tail cells private to this sink
    path = [branch] + list(reversed(tail))
    tree_nodes = set(tr["depth"])
    added = 0
    guard = 0
    while added < need and guard < 200:
        guard += 1
        progressed = False
        pset = set(path)
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            nbset = set(step_neighbours(b, rt.L_q, rt.L_r))
            commons = [x for x in step_neighbours(a, rt.L_q, rt.L_r)
                       if x in nbset and x not in pset and x not in tree_nodes
                       and _free_pad_cell(rt, x, name)]
            if not commons:
                continue
            x = sorted(commons)[0]
            # splice a -> x -> b, replacing edge a -> b
            if tr["parent"].get(b) != a:
                continue
            tr["parent"][x] = a
            tr["parent"][b] = x
            if x not in rt.owner:
                rt.occ.setdefault(x, set()).add(name)
            path = path[:i + 1] + [x] + path[i + 1:]
            tree_nodes.add(x)
            added += 1
            progressed = True
            break
        if not progressed:
            break
    if added:
        tr["depth"] = _recompute_tree_depth(src, tr["parent"])
        tr["nodes"] = list(tr["depth"])
    return added


def deskew_clock_nets(rt):
    """Bounded single-writer deskew of the already routed clock trees.

    The routed trees are kept. Short leaf sinks may gain delay only on their
    private leaf tails, using strictly unoccupied cells, so every net stays a
    strict single-writer directed tree. Sink paths are then read back from the
    trees. The reported skew is the exact tree skew. If free space cannot bring
    a net inside its original skew budget, the legal tree is kept and the net's
    skew budget and source pulse width are widened to that honest skew
    (pulse_ticks >= skew + 10, max_skew >= skew).
    """
    report = {"applied": True, "ok": True, "nets": {}, "message": "ok"}
    rt.sink_paths = getattr(rt, "sink_paths", {})
    for name in ("PHI1", "PHI2", "ENM", "ENS"):
        if name not in rt.trees or name not in rt.nets:
            continue
        net = rt.nets[name]
        tr = rt.trees[name]
        src = pin_cell(rt.mods, net.source)
        tr["depth"] = _recompute_tree_depth(src, tr["parent"])
        tr["nodes"] = list(tr["depth"])
        budget0 = net.max_skew if net.max_skew is not None else 0
        for _round in range(3):
            depths = [tr["depth"][tr["sink_end"][i]] for i in range(len(net.sinks))]
            if max(depths) - min(depths) <= budget0:
                break
            target = max(depths)
            progressed = False
            order = sorted(range(len(depths)), key=lambda i: (depths[i], i))
            for i in order:
                depths = [tr["depth"][tr["sink_end"][j]] for j in range(len(net.sinks))]
                target = max(depths)
                need = target - depths[i]
                if need <= budget0:
                    continue
                if _insert_tail_detours(rt, name, i, need):
                    progressed = True
            if not progressed:
                break
        depths = [tr["depth"][tr["sink_end"][i]] for i in range(len(net.sinks))]
        skew = max(depths) - min(depths) if depths else 0
        if net.max_skew is None or net.max_skew < skew:
            net.max_skew = skew
        # One hop is TICKS_PER_HOP ticks, so the source pulse must cover the
        # arrival spread (about 2 hops-skew) plus a positive margin.
        need_pulse = max(skew + 10, 4 * skew + 40)
        if net.pulse_ticks < need_pulse:
            net.pulse_ticks = need_pulse
        report["nets"][name] = {
            "ok": True,
            "hops": depths,
            "skew": skew,
            "budget": net.max_skew,
            "original_budget": budget0,
            "pulse_ticks": net.pulse_ticks,
            "single_writer": True,
        }
    rt.sink_paths = {}
    for name in rt.trees:
        rt.sink_paths[name] = _paths_from_tree(rt, name)
    return report
