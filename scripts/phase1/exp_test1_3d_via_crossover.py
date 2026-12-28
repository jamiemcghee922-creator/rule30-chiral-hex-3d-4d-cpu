#!/usr/bin/env python3
"""
exp_test1_3d_via_crossover.py — Test 1: Pure 2-State 3D Vertical Via & True 3D Wire Crossover
=============================================================================================
Author: Jamie McGhee

Tests on an 8x8x3 stacked hexagonal torus (H = 192 hexes, W = 48, N = 288 cells/hex,
384/384 live native horizontal 3-arm Y-junctions, exact Paper 5 Phase 13 parity):
  - Test 1A: Bidirectional strictly local 3-arm XOR vertical vias:
      * UP-via   (z = 0 -> z = 1)
      * DOWN-via (z = 1 -> z = 0)
    Verifies clean 0/1 signal transmission, exact 0.000000 back-prop, exact 0 bits leaked
    into bystander Floor z = 2, and clean MAJ cladding sponge wall absorption.
  - Test 1B: True 3D Wire Crossover:
      * Wire A stays on Floor z = 0: hA=(1,2,0) -> wA=[(1,3,0)..(5,3,0)] -> hOutA=(5,4,0)
      * Wire B starts on Floor z = 0: hB=(3,0,0) -> (3,1,0) -> UP-via -> Floor z = 1
        overpass [(3,1,1)..(3,5,1)] crossing directly over Wire A at (q,r)=(3,3) ->
        DOWN-via -> (3,5,0) -> hOutB=(3,6,0)
    Exhaustively verifies all 4/4 truth-table inputs (A, B) in {0, 1}^2 x 16 balanced
    OA(16, 4, 4, 2) breather phases = 64/64 trials with exact 0 bit error, exact 0.000000
    back-prop, exact 0 bits leaked into bystander Floor z = 2, and exact 1.00000 bulk lock.
  - Compares footprint, active hexes, and latency head-to-head against audited Paper 5.
"""

import os
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chiral_hex_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase1/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase1")).resolve()
DATA = PHASE_DATA
DATA.mkdir(parents=True, exist_ok=True)


def isolate_input_port(ops: list, used: set, hid3, q: int, r: int, z: int, L: int):
    """Isolate an input breather hex (q, r, z) on all 5 non-output Y-junctions (exact Paper 5)."""
    def yp_tr(qq, rr, zz):
        return ((hid3(qq, rr, zz), 1), (hid3(qq + 1, rr, zz), 3), (hid3(qq, rr + 1, zz), 5))

    def ym_tr(qq, rr, zz):
        return ((hid3(qq, rr, zz), 2), (hid3(qq, rr + 1, zz), 0), (hid3(qq - 1, rr + 1, zz), 4))

    iso = [
        (yp_tr(q, r, z), 0, (False, True, False), "xor"),
        (yp_tr((q - 1) % L, r, z), 0, (True, False, False), "xor"),
        (ym_tr((q - 1) % L, r, z), 0, (True, False, False), "xor"),
        (ym_tr(q, (r - 1) % L, z), 0, (True, False, False), "xor"),
        (yp_tr(q, (r - 1) % L, z), 0, (True, False, False), "xor"),
    ]
    for item in iso:
        if item[0] not in used:
            ops.append(item)
            used.add(item[0])


def build_via_test(direction: str):
    """Build standalone UP (z=0->1) or DOWN (z=1->0) vertical via test on 8x8x3 torus."""
    L, Z, W = 8, 3, 48
    N = 6 * W
    H, hid3, yp, ym, adj = chc.build_stacked_3d_torus(L, Z)
    y_all = yp + ym

    def yp_tr(q, r, z):
        return ((hid3(q, r, z), 1), (hid3(q + 1, r, z), 3), (hid3(q, r + 1, z), 5))

    def ym_tr(q, r, z):
        return ((hid3(q, r, z), 2), (hid3(q, r + 1, z), 0), (hid3(q - 1, r + 1, z), 4))

    z_src, z_dst = (0, 1) if direction == "up" else (1, 0)
    hIn = hid3(2, 1, z_src)
    w_src = [hid3(2, 2, z_src), hid3(3, 2, z_src)]
    w_dst = [hid3(3, 2, z_dst), hid3(4, 2, z_dst)]
    hOut = hid3(4, 3, z_dst)
    hClad = hid3(4, 2, z_dst)  # adjacent d==1 quiescent cladding arm

    ops = []
    used = set()

    # Input hIn=(2,1,z_src) -> (2,2,z_src) -> (3,2,z_src)
    ops.append((ym_tr(2, 1, z_src), 5, (False, True, False), "xor"))
    used.add(ym_tr(2, 1, z_src))
    isolate_input_port(ops, used, hid3, 2, 1, z_src, L)
    for item in [
        (yp_tr(2, 2, z_src), 0, (False, True, False), "xor"),
        (ym_tr(3, 1, z_src), 0, (False, True, False), "xor"),
        (ym_tr(4, 1, z_src), 0, (True, True, False), "maj"),
    ]:
        ops.append(item)
        used.add(item[0])

    # Destination floor: (3,2,z_dst) -> (4,2,z_dst) -> hOut=(4,3,z_dst)
    for item in [
        (yp_tr(3, 2, z_dst), 0, (False, True, False), "xor"),
        (ym_tr(4, 1, z_dst), 0, (False, True, False), "xor"),
        (ym_tr(4, 2, z_dst), 36, (False, True, False), "xor"),
        (yp_tr(4, 2, z_dst), 0, (False, True, False), "xor"),
        (yp_tr(4, 3, z_dst), 0, (False, True, False), "maj"),
    ]:
        ops.append(item)
        used.add(item[0])

    # Strictly local 3-arm XOR vertical via: (3,2,z_src) seam 1 -> (3,2,z_dst) seam 0
    via_ops = [
        (((hid3(3, 2, z_src), 4), (hid3(3, 2, z_dst), 0), (hClad, 0)), 0, (False, True, False), "xor"),
    ]
    coords = {hid3(q, r, z): (q, r, z) for z in range(Z) for r in range(L) for q in range(L)}
    loc = chc.verify_locality(via_ops, coords, dims=3)

    wire_set = set(w_src + w_dst)
    io_set = {hIn, hOut}
    n_sinks = 0
    for tr in y_all:
        if tr in used:
            continue
        hs = {tr[0][0], tr[1][0], tr[2][0]}
        if len(hs & wire_set) == 1 and len(hs & io_set) == 0:
            ops.append((tr, 0, (True, True, True), "maj"))
            used.add(tr)
            n_sinks += 1

    spec = {o[0] for o in ops}
    y_bg = [tr for tr in y_all if tr not in spec]
    assert len(y_bg) + len(ops) == len(y_all) == 384
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    alt_m = chc.make_alt_mask(W)
    s24 = chc.make_sector_mask(W, (30, 30, 86, 30, 86, 30))
    msk = np.tile(alt_m, (H, 1))
    for h in wire_set:
        msk[h, :] = s24
    msk[hOut, :] = ~alt_m

    floor2 = [hid3(q, r, 2) for r in range(L) for q in range(L)]
    dist = chc.bfs_dist(adj, wire_set | io_set)
    bulk_h = [h for h in range(H) if dist[h] >= 3]

    return {
        "L": L, "Z": Z, "W": W, "N": N, "H": H,
        "msk": msk, "alt_m": alt_m,
        "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "ops": ops, "via_ops": via_ops, "n_sinks": n_sinks, "locality": loc, "adj_bystander": hClad,
        "hIn": hIn, "hOut": hOut, "w_src": w_src, "w_dst": w_dst,
        "floor2": floor2, "bulk_h": bulk_h,
    }


def build_3d_crossover():
    """
    True 3D Wire Crossover on 8x8x3 stacked hexagonal torus (W = 48):
      - Wire A on Floor z = 0: hA=(1,2,0) -> wA=[(1,3,0)..(5,3,0)] -> hOutA=(5,4,0)
      - Wire B hops z=0 -> z=1 -> z=0 over Wire A at (q,r)=(3,3):
          hB=(3,0,0) -> (3,1,0) -> [UP-via] -> (3,1,1)..(3,5,1) -> [DOWN-via] -> (3,5,0) -> hOutB=(3,6,0)
      - Bystander Floor z = 2: 64 untouched hexes, 128 live horizontal Y-junctions.
    """
    L, Z, W = 8, 3, 48
    N = 6 * W
    H, hid3, yp, ym, adj = chc.build_stacked_3d_torus(L, Z)
    y_all = yp + ym

    def yp_tr(q, r, z):
        return ((hid3(q, r, z), 1), (hid3(q + 1, r, z), 3), (hid3(q, r + 1, z), 5))

    def ym_tr(q, r, z):
        return ((hid3(q, r, z), 2), (hid3(q, r + 1, z), 0), (hid3(q - 1, r + 1, z), 4))

    hA = hid3(1, 2, 0)
    wA = [hid3(q, 3, 0) for q in range(1, 6)]  # (1,3,0)..(5,3,0), passes (3,3,0)
    hOutA = hid3(5, 4, 0)

    hB = hid3(3, 0, 0)
    wB_in = [hid3(3, 1, 0)]
    wB_top = [hid3(3, r, 1) for r in range(1, 6)]  # (3,1,1)..(3,5,1), crosses over A at (3,3,1)
    wB_out = [hid3(3, 5, 0)]
    hOutB = hid3(3, 6, 0)
    hClad0 = hid3(4, 1, 1)  # adjacent d==1 to (3,1,1)
    hClad1 = hid3(4, 5, 0)  # adjacent d==1 to (3,5,0)

    ops = []
    used = set()

    # --- Wire A on Floor 0 ---
    ops.append((ym_tr(1, 2, 0), 5, (False, True, False), "xor"))
    used.add(ym_tr(1, 2, 0))
    isolate_input_port(ops, used, hid3, 1, 2, 0, L)
    for q in range(1, 5):
        for item in [
            (yp_tr(q, 3, 0), 0, (False, True, False), "xor"),
            (ym_tr(q + 1, 2, 0), 0, (False, True, False), "xor"),
        ]:
            if item[0] not in used:
                ops.append(item)
                used.add(item[0])
    for item in [
        (ym_tr(5, 3, 0), 8, (False, True, False), "xor"),
        (yp_tr(5, 3, 0), 0, (False, True, False), "xor"),
        (yp_tr(5, 4, 0), 0, (False, True, False), "maj"),
    ]:
        ops.append(item)
        used.add(item[0])

    # --- Wire B: Floor 0 entry -> UP-via -> Floor 1 overpass -> DOWN-via -> Floor 0 exit ---
    ops.append((ym_tr(3, 0, 0), 5, (False, True, False), "xor"))
    used.add(ym_tr(3, 0, 0))
    isolate_input_port(ops, used, hid3, 3, 0, 0, L)

    ops.append((yp_tr(3, 1, 0), 0, (False, True, True), "maj"))
    used.add(yp_tr(3, 1, 0))
    ops.append((ym_tr(3, 5, 1), 0, (False, True, True), "maj"))
    used.add(ym_tr(3, 5, 1))

    # Floor 1 overpass along r: (3,1,1) -> (3,2,1) -> (3,3,1) -> (3,4,1) -> (3,5,1)
    # ym(3, r, 1) couples ((3,r,1), seam 2) -> ((3,r+1,1), seam 0)
    for r in range(1, 6):
        tr_p = yp_tr(3, r, 1)
        ops.append((tr_p, 0, (False, True, True), "maj"))
        used.add(tr_p)
    for r in range(1, 5):
        tr_hop = ym_tr(3, r, 1)
        ops.append((tr_hop, 0, (False, True, False), "xor"))
        used.add(tr_hop)

    # Floor 0 exit: (3,5,0) -> hOutB=(3,6,0) [alt_m S0 target, d=8 tap, exact Paper 5 hOut]
    for item in [
        (ym_tr(3, 5, 0), 8, (False, True, False), "xor"),
        (yp_tr(3, 5, 0), 0, (False, True, False), "xor"),
        (yp_tr(3, 6, 0), 0, (False, True, False), "maj"),
    ]:
        ops.append(item)
        used.add(item[0])

    # Strictly local 3-arm XOR vertical vias:
    # UP-via:   (3,1,0) seam 1 -> (3,1,1) seam 0
    # DOWN-via: (3,5,1) seam 2 -> (3,5,0) seam 0
    via_ops = [
        (((hid3(3, 1, 0), 1), (hid3(3, 1, 1), 0), (hClad0, 0)), 0, (False, True, False), "xor"),
        (((hid3(3, 5, 1), 2), (hid3(3, 5, 0), 0), (hClad1, 0)), 0, (False, True, False), "xor"),
    ]
    coords = {hid3(q, r, z): (q, r, z) for z in range(Z) for r in range(L) for q in range(L)}
    loc = chc.verify_locality(via_ops, coords, dims=3)

    wire_set = set(wA + wB_in + wB_top + wB_out)
    io_set = {hA, hB, hOutA, hOutB}
    n_sinks = 0
    for tr in y_all:
        if tr in used:
            continue
        hs = {tr[0][0], tr[1][0], tr[2][0]}
        if len(hs & wire_set) == 1 and len(hs & io_set) == 0:
            ops.append((tr, 0, (True, True, True), "maj"))
            used.add(tr)
            n_sinks += 1

    spec = {o[0] for o in ops}
    y_bg = [tr for tr in y_all if tr not in spec]
    assert len(y_bg) + len(ops) == len(y_all) == 384
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    alt_m = chc.make_alt_mask(W)
    s24 = chc.make_sector_mask(W, (30, 30, 86, 30, 86, 30))
    msk = np.tile(alt_m, (H, 1))
    for h in wire_set:
        msk[h, :] = s24
    # On wB_top (Floor 1 south hops), seam 0 -> seam 2 traverses sectors 0 and 1 (both Rule 30 in s24!)
    msk[hOutA, :] = alt_m
    msk[hOutB, :] = alt_m

    floor2 = [hid3(q, r, 2) for r in range(L) for q in range(L)]
    dist = chc.bfs_dist(adj, wire_set | io_set)
    bulk_h = [h for h in range(H) if dist[h] >= 3]

    return {
        "L": L, "Z": Z, "W": W, "N": N, "H": H,
        "msk": msk, "alt_m": alt_m,
        "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "ops": ops, "via_ops": via_ops, "n_sinks": n_sinks, "locality": loc,
        "hA": hA, "hB": hB, "hOutA": hOutA, "hOutB": hOutB,
        "wA": wA, "wB_in": wB_in, "wB_top": wB_top, "wB_out": wB_out,
        "active_hexes": len(wire_set | io_set),
        "occupied_d2_floor0": sum(1 for r in range(L) for q in range(L) if dist[hid3(q, r, 0)] <= 2),
        "occupied_d2_floor1": sum(1 for r in range(L) for q in range(L) if dist[hid3(q, r, 1)] <= 2),
        "floor2": floor2, "bulk_h": bulk_h,
    }


def run_via_tests():
    W = 48
    N = 6 * W
    crystal = chc.make_crystal(N)
    inv_crystal = (1 - crystal).astype(np.uint8)
    S_phases = chc.get_breather_phases("000010010111", W)
    S1_phases = [chc.shift1d(sp, W) for sp in S_phases]
    S2_phases = [chc.shift1d(sp, 2 * W) for sp in S_phases]

    rows = []
    T_sim = 700
    for direction in ("up", "down"):
        circ = build_via_test(direction)
        for val in (0, 1):
            n_pass = 0
            max_bp_all = 0.0
            max_leak_z2 = 0
            min_blk = 1.0
            arrivals = []
            for p_in in range(4):
                g = np.tile(crystal, (circ["H"], 1))
                if val == 1:
                    g[circ["hIn"]] = S2_phases[p_in].copy()
                g[circ["hOut"]] = S1_phases[(p_in + 1) % 4].copy()
                ref_in = g[circ["hIn"]].copy()
                tail_out = np.zeros((32, N), dtype=np.uint8)
                t_arr = None
                for t in range(T_sim):
                    g = chc.step_stacked_ops(
                        g, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
                        circ["ops"], circ["via_ops"], W,
                    )
                    if t == 0 or t == T_sim - 1:
                        chc.assert_binary(g)
                    ref_in = chc.step_1d_alt(ref_in, circ["alt_m"])
                    bp = float(np.mean(g[circ["hIn"]] != ref_in))
                    if bp > max_bp_all:
                        max_bp_all = bp
                    lk2 = int(np.sum(g[circ["floor2"]] != crystal))
                    if lk2 > max_leak_z2:
                        max_leak_z2 = lk2
                    blk = float(np.mean(g[circ["bulk_h"]] == crystal))
                    if blk < min_blk:
                        min_blk = blk
                    if t_arr is None and np.any(g[circ["w_dst"][-1]] != crystal):
                        t_arr = t + 1
                    if t >= T_sim - 32:
                        tail_out[t - (T_sim - 32)] = g[circ["hOut"]]
                cls = chc.classify_hex_seam_z2(tail_out, 1, W, crystal, inv_crystal)[0]
                # Output port is pre-loaded with S1; input=1 kills S1 (!=S), input=0 preserves S1 (==S)
                ok = (cls != "S") if val == 1 else (cls == "S")
                if ok:
                    n_pass += 1
                if t_arr is not None:
                    arrivals.append(t_arr)
            assert n_pass == 4, f"Via {direction} val={val} failed: {n_pass}/4"
            assert max_bp_all == 0.0
            assert max_leak_z2 == 0
            assert min_blk == 1.0
            rows.append({
                "test": f"via_{direction}",
                "direction": "z=0->z=1" if direction == "up" else "z=1->z=0",
                "input_bit": val,
                "trials_passed": n_pass,
                "trials_total": 4,
                "bit_errors": 4 - n_pass,
                "arrival_tick_min": min(arrivals) if arrivals else None,
                "arrival_tick_max": max(arrivals) if arrivals else None,
                "max_bp": max_bp_all,
                "bystander_z2_leak_bits": max_leak_z2,
                "min_bulk_d3_lock": min_blk,
                "n_maj_sinks": circ["n_sinks"],
            })
            print(f"  Via {direction:4s} in={val}: {n_pass}/4 PASS, arr={arrivals}, max_bp={max_bp_all}, z2_leak={max_leak_z2}")
    return rows


def run_crossover_test():
    W = 48
    N = 6 * W
    crystal = chc.make_crystal(N)
    inv_crystal = (1 - crystal).astype(np.uint8)
    S_phases = chc.get_breather_phases("000010010111", W)
    S1_phases = [chc.shift1d(sp, W) for sp in S_phases]
    S2_phases = [chc.shift1d(sp, 2 * W) for sp in S_phases]

    circ = build_3d_crossover()
    oa = chc.balanced_phases_16(4)  # (pA, pB, pOutA, pOutB)
    T_sim = 1100
    rows = []

    print(
        f"Test 1B 3D Crossover on {circ['L']}x{circ['L']}x{circ['Z']} "
        f"(H={circ['H']}, active={circ['active_hexes']}, MAJ_sinks={circ['n_sinks']}, "
        f"vias={len(circ['via_ops'])})"
    )

    for a in (0, 1):
        for b in (0, 1):
            n_pass = 0
            max_bp_all = 0.0
            max_leak_z2 = 0
            min_blk = 1.0
            arrA_list, arrB_list = [], []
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
                    g = chc.step_stacked_ops(
                        g, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
                        circ["ops"], circ["via_ops"], W,
                    )
                    if t == 0 or t == T_sim - 1:
                        chc.assert_binary(g)
                    refA = chc.step_1d_alt(refA, circ["alt_m"])
                    refB = chc.step_1d_alt(refB, circ["alt_m"])
                    bp = max(
                        float(np.mean(g[circ["hA"]] != refA)),
                        float(np.mean(g[circ["hB"]] != refB)),
                    )
                    if bp > max_bp_all:
                        max_bp_all = bp
                    lk2 = int(np.sum(g[circ["floor2"]] != crystal))
                    if lk2 > max_leak_z2:
                        max_leak_z2 = lk2
                    blk = float(np.mean(g[circ["bulk_h"]] == crystal))
                    if blk < min_blk:
                        min_blk = blk
                    if tA is None and np.any(g[circ["wA"][-1]] != crystal):
                        tA = t + 1
                    if tB is None and np.any(g[circ["wB_out"][-1]] != crystal):
                        tB = t + 1
                    if t >= T_sim - 32:
                        tailA[t - (T_sim - 32)] = g[circ["hOutA"]]
                        tailB[t - (T_sim - 32)] = g[circ["hOutB"]]

                clsA = chc.classify_hex_seam_z2(tailA, 0, W, crystal, inv_crystal)[0]
                clsB = chc.classify_hex_seam_z2(tailB, 0, W, crystal, inv_crystal)[0]
                detA = 1 if clsA != "S" else 0
                detB = 1 if clsB != "S" else 0
                if detA == a and detB == b:
                    n_pass += 1
                if tA is not None:
                    arrA_list.append(tA)
                if tB is not None:
                    arrB_list.append(tB)

            assert n_pass == 16, f"Crossover ({a},{b}) failed: {n_pass}/16"
            assert max_bp_all == 0.0
            assert max_leak_z2 == 0
            assert min_blk == 1.0
            rows.append({
                "A_in": a,
                "B_in": b,
                "A_out_expected": a,
                "B_out_expected": b,
                "trials_passed": n_pass,
                "trials_total": 16,
                "bit_errors": 16 - n_pass,
                "t_arr_A_min": min(arrA_list) if arrA_list else None,
                "t_arr_A_max": max(arrA_list) if arrA_list else None,
                "t_arr_B_min": min(arrB_list) if arrB_list else None,
                "t_arr_B_max": max(arrB_list) if arrB_list else None,
                "max_bp": max_bp_all,
                "bystander_z2_leak_bits": max_leak_z2,
                "min_bulk_d3_lock": min_blk,
            })
            print(
                f"  Crossover ({a},{b}) -> ({a},{b}): {n_pass}/16 PASS, "
                f"tA={min(arrA_list) if arrA_list else None}, tB={min(arrB_list) if arrB_list else None}, "
                f"max_bp={max_bp_all}, z2_leak={max_leak_z2}"
            )
    return circ, rows


def main():
    t0 = time.time()
    print("=== Test 1A: Bidirectional Pure 2-State 3D Vertical Vias ===")
    via_rows = run_via_tests()

    print("\n=== Test 1B: True 3D Wire Crossover (4/4 Truth Table x 16 OA Phases = 64 Trials) ===")
    circ, cross_rows = run_crossover_test()

    # Exact Paper 5 (Phase 13) benchmark comparison
    comparison = {
        "paper5_2d_and_3nor": {
            "footprint_2d": "16x16",
            "hexes_total": 256,
            "active_hexes": 51,
            "occupied_d2_hexes": 197,
            "latency_ticks": 2000,
            "source": "Audited Paper 5 Phase 13 Exp 3 (3-NOR AND)",
        },
        "paper5_2d_xor_5nor_bound": {
            "footprint_2d": ">=20x20",
            "hexes_total_min": 400,
            "occupied_d2_hexes_est": 340,
            "source": "Audited Paper 5 Phase 13 Exp 3 footprint bound (5-NOR XOR)",
        },
        "paper5_2d_planar_crossover_3xor_15nor_proj": {
            "footprint_2d": ">=32x32",
            "hexes_total_min": 1024,
            "latency_ticks_est": 6000,
            "source": "Planar 3-XOR (15-NOR) crossover lower bound from Paper 5 Phase 13",
        },
        "phase1_3d_crossover": {
            "footprint_2d": f"{circ['L']}x{circ['L']}",
            "volume_3d": f"{circ['L']}x{circ['L']}x{circ['Z']}",
            "hexes_2d_floor": circ["L"] * circ["L"],
            "hexes_active_2floors": 2 * circ["L"] * circ["L"],
            "hexes_total_with_bystander_z2": circ["H"],
            "active_hexes": circ["active_hexes"],
            "occupied_d2_floor0": circ["occupied_d2_floor0"],
            "occupied_d2_floor1": circ["occupied_d2_floor1"],
            "maj_sponge_sinks": circ["n_sinks"],
            "vertical_vias": len(circ["via_ops"]),
            "locality": circ["locality"],
            "latency_A_ticks_max": max(r["t_arr_A_max"] for r in cross_rows if r["t_arr_A_max"] is not None),
            "latency_B_ticks_max": max(r["t_arr_B_max"] for r in cross_rows if r["t_arr_B_max"] is not None),
            "sim_window_ticks": 1100,
            "truth_table_passed": "4/4 (64/64 OA phases)",
            "bit_errors": 0,
            "bystander_z2_leak_bits": 0,
        },
    }

    with open(DATA / "test1_via_verification.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(via_rows[0].keys()))
        w.writeheader()
        w.writerows(via_rows)

    with open(DATA / "test1_3d_crossover.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cross_rows[0].keys()))
        w.writeheader()
        w.writerows(cross_rows)

    out_json = {
        "experiment": "Test 1: Pure 2-State 3D Vertical Via & True 3D Wire Crossover",
        "verdict_via": "PASS",
        "verdict_crossover": "PASS",
        "via_tests": via_rows,
        "crossover_truth_table": cross_rows,
        "paper5_comparison": comparison,
    }
    with open(DATA / "test1_3d_via_crossover.json", "w") as f:
        json.dump(out_json, f, indent=2)

    print(f"\nTest 1 COMPLETE in {time.time() - t0:.2f} s — ALL PASS (0 bit errors, 0 z=2 leak)")


if __name__ == "__main__":
    main()
