#!/usr/bin/env python3
"""Paper 6 v1.1.1 errata re-check: Phase 1 Test 1 under a true single-snapshot,
single-writer junction update.

The published Phase 1 step (scripts/phase1/chiral_hex_core.py, step_stacked_ops)
applies the background Y-junctions, then the specialised horizontal junctions,
then the vertical vias ONE AFTER ANOTHER, and each junction reads the array as
left by the junctions before it. This script leaves that published code and its
results unchanged. It re-runs Phase 1 Test 1 (Test 1A bidirectional vertical
vias, Test 1B 3D wire crossover) with the same circuits, initial conditions,
trial sets, horizons and pass rules, but with a different junction update:

  1. Bulk Rule 30 / Rule 86 step, exactly as published.
  2. One frozen snapshot snap = nxt.copy() is taken after the bulk step.
  3. Every junction (background, specialised and via) computes its outputs by
     reading ONLY that snapshot, so no junction sees another junction's write
     from the same tick (no intra-tick cascades).
  4. Single-writer rule for cells written by more than one junction: the
     PRIMARY rule keeps the write of the junction that is applied LAST in the
     published order (background, then specialised, then vias), which is the
     junction that wins in the published sequential code. A SENSITIVITY rule
     keeps the FIRST writer's value instead. Both are reported.

For every step it also counts how many steps give a different lattice under the
published sequential update and under the single-snapshot update, and how many
of the double-written cells receive disagreeing values.

The published-trajectory comparison (sequential vs single-snapshot applied to the
same state, along the published sequential run) is also counted, by running the
published Test 1 unchanged with the step function wrapped.

Usage (from the repository root):
    python3 scripts/phase1/recheck_single_snapshot.py
Outputs go to data/phase1/errata_v1.1.1/ (override with PAPER6_RECHECK_OUT).
The published data files are never modified.
"""
import csv
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import chiral_hex_core as chc  # noqa: E402
import exp_test1_3d_via_crossover as t1  # noqa: E402

OUT = Path(os.environ.get("PAPER6_RECHECK_OUT", REPO_ROOT / "data" / "phase1" / "errata_v1.1.1")).resolve()


def junction_writes(circ):
    """List every junction write target in the published application order."""
    W = circ["W"]
    N = 6 * W
    bg = []
    hs, cL, cR = circ["hs_bg"], circ["cL_bg"], circ["cR_bg"]
    for i in range(hs.shape[0]):
        for k in range(3):
            bg.append((int(hs[i, k]), int(cL[i, k]), "bg", i, "L"))
            bg.append((int(hs[i, k]), int(cR[i, k]), "bg", i, "R"))
    spec = []
    for name, lst in (("dir", circ["ops"]), ("via", circ["via_ops"])):
        for j, (tr, d, wmask, mode) in enumerate(lst):
            dd = d if isinstance(d, tuple) else (d, d, d)
            for k in range(3):
                if wmask[k]:
                    h, s = tr[k]
                    spec.append((h, (s * W - 1 - dd[k]) % N, name, j, "L", mode))
                    spec.append((h, (s * W + dd[k]) % N, name, j, "R", mode))
    return bg, spec


def multi_writer_cells(circ):
    bg, spec = junction_writes(circ)
    wl = defaultdict(list)
    for w in bg + spec:
        wl[(w[0], w[1])].append(w[2:])
    return {k: v for k, v in wl.items() if len(v) > 1}


def bulk_step(g, mask):
    L_nb, R_nb = chc._nb2d(g)
    return np.where(mask, L_nb ^ (g | R_nb), R_nb ^ (g | L_nb)).astype(np.uint8)


def snapshot_junction_pass(nxt, circ, rule):
    """All junctions read one snapshot; rule in {'last', 'first'} resolves multi-writer cells."""
    W = circ["W"]
    N = 6 * W
    snap = nxt.copy()
    writes = []  # (h, c, value) in published application order
    hs, cL, cR = circ["hs_bg"], circ["cL_bg"], circ["cR_bg"]
    if hs.shape[0] > 0:
        bL = snap[hs, cL]
        bR = snap[hs, cR]
        oL = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        oR = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]
        for i in range(hs.shape[0]):
            for k in range(3):
                writes.append((int(hs[i, k]), int(cL[i, k]), int(oL[i])))
                writes.append((int(hs[i, k]), int(cR[i, k]), int(oR[i])))
    for op_list in (circ["ops"], circ["via_ops"]):
        for tr, d, wmask, mode in op_list:
            hs3 = (tr[0][0], tr[1][0], tr[2][0])
            d0, d1, d2 = d if isinstance(d, tuple) else (d, d, d)
            cLx = ((tr[0][1] * W - 1 - d0) % N, (tr[1][1] * W - 1 - d1) % N, (tr[2][1] * W - 1 - d2) % N)
            cRx = ((tr[0][1] * W + d0) % N, (tr[1][1] * W + d1) % N, (tr[2][1] * W + d2) % N)
            bL0, bL1, bL2 = snap[hs3[0], cLx[0]], snap[hs3[1], cLx[1]], snap[hs3[2], cLx[2]]
            bR0, bR1, bR2 = snap[hs3[0], cRx[0]], snap[hs3[1], cRx[1]], snap[hs3[2], cRx[2]]
            if mode == "xor":
                outL = bL0 ^ bL1 ^ bL2
                outR = bR0 ^ bR1 ^ bR2
            elif mode == "maj":
                outL = (bL0 & bL1) | (bL1 & bL2) | (bL0 & bL2)
                outR = (bR0 & bR1) | (bR1 & bR2) | (bR0 & bR2)
            elif mode == "z2_maj":
                pL = bL0 ^ bR0
                pR = 1 ^ pL
                outL = (pL & bL1) | (bL1 & bL2) | (pL & bL2)
                outR = (pR & bR1) | (bR1 & bR2) | (pR & bR2)
            else:
                raise ValueError(mode)
            for k in range(3):
                if wmask[k]:
                    writes.append((hs3[k], cLx[k], int(outL)))
                    writes.append((hs3[k], cRx[k], int(outR)))
    chosen = {}
    disagree = set()
    for h, c, v in writes:
        key = (h, c)
        if key in chosen:
            if chosen[key][1] != v:
                disagree.add(key)
            if rule == "last":
                chosen[key] = (v, v)
        else:
            chosen[key] = (v, v)
    out = snap.copy()
    for (h, c), (v, _) in chosen.items():
        out[h, c] = v
    return out, disagree


class Stats:
    def __init__(self):
        self.steps = 0
        self.diff_steps = 0
        self.disagree_steps = 0


def make_stepper(circ, rule, stats):
    """Return a step function with the published signature behaviour, plus bookkeeping."""
    W = circ["W"]

    def step(g):
        nxt = bulk_step(g, circ["msk"])
        seq = chc.step_stacked_ops(g, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
                                   circ["ops"], circ["via_ops"], W)
        snapres, disagree = snapshot_junction_pass(nxt, circ, rule)
        stats.steps += 1
        if not np.array_equal(seq, snapres):
            stats.diff_steps += 1
        if disagree:
            stats.disagree_steps += 1
        return snapres
    return step


def run_via_tests(rule):
    W = 48
    N = 6 * W
    crystal = chc.make_crystal(N)
    inv_crystal = (1 - crystal).astype(np.uint8)
    S_phases = chc.get_breather_phases("000010010111", W)
    S1_phases = [chc.shift1d(sp, W) for sp in S_phases]
    S2_phases = [chc.shift1d(sp, 2 * W) for sp in S_phases]
    rows = []
    stats_all = Stats()
    T_sim = 700
    for direction in ("up", "down"):
        circ = build_via_cached(direction)
        step = make_stepper(circ, rule, stats_all)
        for val in (0, 1):
            n_pass = 0
            max_bp_all = 0.0
            max_leak_z2 = 0
            min_blk = 1.0
            arrivals = []
            classes = []
            for p_in in range(4):
                g = np.tile(crystal, (circ["H"], 1))
                if val == 1:
                    g[circ["hIn"]] = S2_phases[p_in].copy()
                g[circ["hOut"]] = S1_phases[(p_in + 1) % 4].copy()
                ref_in = g[circ["hIn"]].copy()
                tail_out = np.zeros((32, N), dtype=np.uint8)
                t_arr = None
                for t in range(T_sim):
                    g = step(g)
                    ref_in = chc.step_1d_alt(ref_in, circ["alt_m"])
                    bp = float(np.mean(g[circ["hIn"]] != ref_in))
                    max_bp_all = max(max_bp_all, bp)
                    max_leak_z2 = max(max_leak_z2, int(np.sum(g[circ["floor2"]] != crystal)))
                    min_blk = min(min_blk, float(np.mean(g[circ["bulk_h"]] == crystal)))
                    if t_arr is None and np.any(g[circ["w_dst"][-1]] != crystal):
                        t_arr = t + 1
                    if t >= T_sim - 32:
                        tail_out[t - (T_sim - 32)] = g[circ["hOut"]]
                cls = chc.classify_hex_seam_z2(tail_out, 1, W, crystal, inv_crystal)[0]
                classes.append(cls)
                ok = (cls != "S") if val == 1 else (cls == "S")
                n_pass += int(ok)
                if t_arr is not None:
                    arrivals.append(t_arr)
            rows.append({
                "test": f"via_{direction}", "input_bit": val,
                "trials_passed": n_pass, "trials_total": 4,
                "arrival_tick_min": min(arrivals) if arrivals else None,
                "arrival_tick_max": max(arrivals) if arrivals else None,
                "max_bp": max_bp_all, "bystander_z2_leak_bits": max_leak_z2,
                "min_bulk_d3_lock": min_blk, "output_classes": classes,
            })
            print(f"  [{rule}] Via {direction:4s} in={val}: {n_pass}/4, arr={arrivals}, max_bp={max_bp_all}, z2_leak={max_leak_z2}, min_bulk={min_blk}, classes={classes}")
    return rows, stats_all


_CACHE = {}


def build_via_cached(direction):
    key = ("via", direction)
    if key not in _CACHE:
        _CACHE[key] = t1.build_via_test(direction)
    return _CACHE[key]


def build_cross_cached():
    if "cross" not in _CACHE:
        _CACHE["cross"] = t1.build_3d_crossover()
    return _CACHE["cross"]


def run_crossover_test(rule):
    W = 48
    N = 6 * W
    crystal = chc.make_crystal(N)
    inv_crystal = (1 - crystal).astype(np.uint8)
    S_phases = chc.get_breather_phases("000010010111", W)
    S2_phases = [chc.shift1d(sp, 2 * W) for sp in S_phases]
    circ = build_cross_cached()
    oa = chc.balanced_phases_16(4)
    T_sim = 1100
    rows = []
    stats = Stats()
    step = make_stepper(circ, rule, stats)
    for a in (0, 1):
        for b in (0, 1):
            n_pass = 0
            max_bp_all = 0.0
            max_leak_z2 = 0
            min_blk = 1.0
            arrA_list, arrB_list = [], []
            classes = []
            for pA, pB, pOA, pOB in oa:
                g = np.tile(crystal, (circ["H"], 1))
                if a == 1:
                    g[circ["hA"]] = S2_phases[pA].copy()
                if b == 1:
                    g[circ["hB"]] = S2_phases[pB].copy()
                g[circ["hOutA"]] = S_phases[pOA].copy()
                g[circ["hOutB"]] = S_phases[pOB].copy()
                refA = g[circ["hA"]].copy()
                refB = g[circ["hB"]].copy()
                tailA = np.zeros((32, N), dtype=np.uint8)
                tailB = np.zeros((32, N), dtype=np.uint8)
                tA = tB = None
                for t in range(T_sim):
                    g = step(g)
                    refA = chc.step_1d_alt(refA, circ["alt_m"])
                    refB = chc.step_1d_alt(refB, circ["alt_m"])
                    bp = max(float(np.mean(g[circ["hA"]] != refA)), float(np.mean(g[circ["hB"]] != refB)))
                    max_bp_all = max(max_bp_all, bp)
                    max_leak_z2 = max(max_leak_z2, int(np.sum(g[circ["floor2"]] != crystal)))
                    min_blk = min(min_blk, float(np.mean(g[circ["bulk_h"]] == crystal)))
                    if tA is None and np.any(g[circ["wA"][-1]] != crystal):
                        tA = t + 1
                    if tB is None and np.any(g[circ["wB_out"][-1]] != crystal):
                        tB = t + 1
                    if t >= T_sim - 32:
                        tailA[t - (T_sim - 32)] = g[circ["hOutA"]]
                        tailB[t - (T_sim - 32)] = g[circ["hOutB"]]
                clsA = chc.classify_hex_seam_z2(tailA, 0, W, crystal, inv_crystal)[0]
                clsB = chc.classify_hex_seam_z2(tailB, 0, W, crystal, inv_crystal)[0]
                classes.append([clsA, clsB])
                detA = 1 if clsA != "S" else 0
                detB = 1 if clsB != "S" else 0
                n_pass += int(detA == a and detB == b)
                if tA is not None:
                    arrA_list.append(tA)
                if tB is not None:
                    arrB_list.append(tB)
            rows.append({
                "A_in": a, "B_in": b, "trials_passed": n_pass, "trials_total": 16,
                "t_arr_A_min": min(arrA_list) if arrA_list else None,
                "t_arr_A_max": max(arrA_list) if arrA_list else None,
                "t_arr_B_min": min(arrB_list) if arrB_list else None,
                "t_arr_B_max": max(arrB_list) if arrB_list else None,
                "max_bp": max_bp_all, "bystander_z2_leak_bits": max_leak_z2,
                "min_bulk_d3_lock": min_blk, "output_classes": classes,
            })
            print(f"  [{rule}] Crossover ({a},{b}): {n_pass}/16, tA={arrA_list[:1]}, tB={arrB_list[:1]}, max_bp={max_bp_all}, z2_leak={max_leak_z2}, min_bulk={min_blk}")
    return rows, stats


PUB = {"calls": 0, "diff_last": 0, "diff_first": 0, "disagree": 0}


def _published_probe(g, mask, hs_bg, cL_bg, cR_bg, dir_ops, via_ops, W):
    """Wraps the published step: compares it with the single-snapshot update on the same state."""
    seq = _ORIG_STEP(g, mask, hs_bg, cL_bg, cR_bg, dir_ops, via_ops, W)
    circ = dict(W=W, msk=mask, hs_bg=hs_bg, cL_bg=cL_bg, cR_bg=cR_bg, ops=dir_ops, via_ops=via_ops)
    L_nb, R_nb = chc._nb2d(g)
    nxt = np.where(mask, L_nb ^ (g | R_nb), R_nb ^ (g | L_nb)).astype(np.uint8)
    a, dis = snapshot_junction_pass(nxt, circ, "last")
    b, _ = snapshot_junction_pass(nxt, circ, "first")
    PUB["calls"] += 1
    PUB["diff_last"] += int(not np.array_equal(seq, a))
    PUB["diff_first"] += int(not np.array_equal(seq, b))
    PUB["disagree"] += int(bool(dis))
    return seq


_ORIG_STEP = chc.step_stacked_ops


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    pub = json.load(open(REPO_ROOT / "data" / "phase1" / "test1_3d_via_crossover.json"))
    conflicts = {}
    for label, circ in (("via_up", build_via_cached("up")), ("via_down", build_via_cached("down")),
                        ("crossover", build_cross_cached())):
        mw = multi_writer_cells(circ)
        conflicts[label] = [{"hex": h, "cell": c, "writers": [list(map(str, w)) for w in v]} for (h, c), v in sorted(mw.items())]
        print(f"{label}: {len(mw)} multi-writer seam cells: {sorted(mw.keys())}")
    # Published sequential Test 1, unchanged, with the step wrapped to count differences.
    import io, contextlib, tempfile
    chc.step_stacked_ops = _published_probe
    saved_data = t1.DATA
    tmpd = Path(tempfile.mkdtemp(prefix="p6_recheck_pub_"))
    t1.DATA = tmpd
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            t1.main()
    finally:
        t1.DATA = saved_data
        chc.step_stacked_ops = _ORIG_STEP
    pub_same = all((tmpd / f).read_bytes() == (REPO_ROOT / "data" / "phase1" / f).read_bytes()
                   for f in ("test1_3d_crossover.csv", "test1_3d_via_crossover.json", "test1_via_verification.csv"))
    print(f"Published sequential Test 1 reproduced bit-for-bit: {pub_same}")
    print(f"Along the published trajectory: {PUB['diff_last']}/{PUB['calls']} steps differ from single-snapshot (last-writer rule); "
          f"{PUB['diff_first']}/{PUB['calls']} differ (first-writer rule); writers disagree in {PUB['disagree']}/{PUB['calls']} steps")

    result = {"recheck": "Paper 6 Phase 1 Test 1 under a true single-snapshot, single-writer junction update",
              "published_update": "sequential: background, then specialised, then via junctions, each reading the array left by earlier junctions",
              "multi_writer_cells": conflicts, "rules": {}}
    result["published_sequential_test1_reproduced_bit_for_bit"] = pub_same
    result["published_trajectory_comparison"] = {
        "steps": PUB["calls"],
        "steps_differing_single_snapshot_last_writer": PUB["diff_last"],
        "steps_differing_single_snapshot_first_writer": PUB["diff_first"],
        "steps_where_the_two_writers_disagree": PUB["disagree"],
    }
    for rule in ("last", "first"):
        print(f"=== Single-snapshot re-check, multi-writer rule = {rule}-writer-wins ===")
        via_rows, vs = run_via_tests(rule)
        cross_rows, cs = run_crossover_test(rule)
        via_pass = sum(r["trials_passed"] for r in via_rows)
        cross_pass = sum(r["trials_passed"] for r in cross_rows)
        result["rules"][rule] = {
            "via_rows": via_rows, "crossover_rows": cross_rows,
            "via_total_passed": f"{via_pass}/16", "crossover_total_passed": f"{cross_pass}/64",
            "via_steps": vs.steps, "via_steps_differing_from_sequential": vs.diff_steps,
            "via_steps_with_disagreeing_writers": vs.disagree_steps,
            "crossover_steps": cs.steps, "crossover_steps_differing_from_sequential": cs.diff_steps,
            "crossover_steps_with_disagreeing_writers": cs.disagree_steps,
            "all_steps": vs.steps + cs.steps,
            "all_steps_differing_from_sequential": vs.diff_steps + cs.diff_steps,
        }
        print(f"  [{rule}] vias {via_pass}/16, crossover {cross_pass}/64; steps differing from sequential: "
              f"vias {vs.diff_steps}/{vs.steps}, crossover {cs.diff_steps}/{cs.steps}, total {vs.diff_steps + cs.diff_steps}/{vs.steps + cs.steps}")
    # Compare headline metrics with the published rows.
    keys_v = ["trials_passed", "arrival_tick_min", "arrival_tick_max", "max_bp", "bystander_z2_leak_bits", "min_bulk_d3_lock"]
    keys_c = ["trials_passed", "t_arr_A_min", "t_arr_A_max", "t_arr_B_min", "t_arr_B_max", "max_bp", "bystander_z2_leak_bits", "min_bulk_d3_lock"]
    for rule, rr in result["rules"].items():
        mism = []
        for p, r in zip(pub["via_tests"], rr["via_rows"]):
            for k in keys_v:
                if p[k] != r[k]:
                    mism.append(f"via {r['test']} in={r['input_bit']} {k}: published {p[k]} vs recheck {r[k]}")
        for p, r in zip(pub["crossover_truth_table"], rr["crossover_rows"]):
            for k in keys_c:
                if p[k] != r[k]:
                    mism.append(f"crossover ({r['A_in']},{r['B_in']}) {k}: published {p[k]} vs recheck {r[k]}")
        rr["metric_mismatches_vs_published"] = mism
        rr["headline_metrics_identical_to_published"] = not mism
        print(f"  [{rule}] headline metrics identical to published: {not mism}; mismatches: {mism}")
    with open(OUT / "test1_single_snapshot_recheck.json", "w") as f:
        json.dump(result, f, indent=2)
    print(f"Wrote {OUT / 'test1_single_snapshot_recheck.json'} in {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
