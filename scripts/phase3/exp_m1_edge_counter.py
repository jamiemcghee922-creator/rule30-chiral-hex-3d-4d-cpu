#!/usr/bin/env python3
"""
exp_m1_edge_counter.py — Milestone 1: Edge-Only Perimeter Clock Tree (2-Bit 3D Binary Counter)
==============================================================================================
Author: Jamie McGhee

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} CA (Rule 30 / Rule 86 + static local 3-arm XOR/MAJ).
  - ONE canonical compiled gate table, single-snapshot synchronous parallel update.
  - Strictly local non-wrapping links (max_d == 1, max_dz == 1, violations == 0, conflicts == 0).
  - ZERO interior host-driven control hexes: 100% of external signals (EN_CNT, phi1, phi2, enM, enS)
    enter strictly on the XY outer perimeter (q in {0, L_q-1} or r in {0, L_r-1}) and propagate
    inward through pure-CA d = 1 6-seam local wire trees with explicit hop-count skew matching!
  - ZERO host-side state copying between ticks/cycles.
  - Live 12x8x3 3D stacked chiral hex torus (288 hexes) with untouched live z = 2 bystander floor.
"""

import os
import csv
import json
from collections import deque
from pathlib import Path
import time
import numpy as np

import chiral_hex_p3_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase3/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase3")).resolve()
DATA_DIR = PHASE_DATA


def build_edge_2bit_counter_3d(
    cut_clock_tree: bool = False,
    cut_interbit_carry: bool = False,
    cut_bit1_up_via: bool = False,
):
    L_q, L_r, Z, W = 12, 8, 3, 4
    N = 6 * W
    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, Z)
    c = chc.make_crystal(N)
    alt_m = chc.make_alt_mask(W)
    h = lambda p: hid3(*p)

    # Shift Phase 2's 10x8x3 counter core by (+1, +1) so the outer XY perimeter
    # (q=0, q=11, r=0, r=9) is a clean boundary ring!
    sh = lambda p: (p[0] + 1, p[1] + 1, p[2])

    # --- Slice 0 (Bit 0: Q0) ---
    p_M0a, p_M1a = sh((2, 3, 0)), sh((2, 3, 1))
    p_S0a, p_S1a = sh((1, 4, 0)), sh((1, 4, 1))
    p_X0         = sh((3, 3, 0))
    p_XOR0       = sh((2, 4, 0))
    p_AND0       = sh((3, 2, 0))
    p_G1a, p_G2a = sh((2, 4, 1)), sh((1, 3, 1))
    p_EnM0a, p_EnM1a = sh((2, 2, 0)), sh((2, 2, 1))
    p_EnS0a, p_EnS1a = sh((0, 4, 0)), sh((0, 4, 1))
    p_Phi1a, p_Phi2a = sh((3, 4, 1)), sh((0, 3, 1))
    p_Clad0a    = sh((1, 3, 0))
    p_CladM1a   = sh((3, 3, 1))
    p_CladS1a   = sh((1, 5, 1))
    p_CladXora  = sh((2, 5, 0))  # moved 1 hex to (3,6,0) to free (4,5,0) for EN_CNT wire!
    p_CladAnda  = sh((3, 1, 0))
    p_CladG1a   = sh((2, 5, 1))
    p_CladG2a   = sh((1, 2, 1))

    # --- Inter-Bit Carry Repeater Latch C ---
    p_Chop      = sh((4, 2, 0))
    p_Cvia      = sh((4, 2, 1))
    p_C0, p_C1  = sh((5, 2, 0)), sh((5, 2, 1))
    p_EnC0, p_EnC1 = sh((5, 1, 0)), sh((5, 1, 1))
    p_CladChop  = sh((4, 1, 0))
    p_CladCvia  = sh((4, 1, 1))
    p_CladC0    = sh((4, 3, 0))
    p_CladC1    = sh((4, 3, 1))

    # --- Slice 1 (Bit 1: Q1) ---
    p_M0b, p_M1b = sh((6, 2, 0)), sh((6, 2, 1))
    p_XOR1       = sh((6, 1, 0))
    p_AND1       = sh((5, 3, 0))
    p_S0b, p_S1b = sh((7, 1, 0)), sh((7, 1, 1))
    p_G1b        = sh((6, 1, 1))
    p_G2b        = sh((7, 2, 1))
    p_EnM0b, p_EnM1b = sh((6, 3, 0)), sh((6, 3, 1))
    p_EnS0b, p_EnS1b = sh((8, 1, 0)), sh((8, 1, 1))
    p_Phi1b      = sh((6, 0, 1))
    p_Phi2b      = sh((8, 2, 1))
    p_Clad0b     = sh((7, 2, 0))
    p_CladM1b    = sh((5, 3, 1))
    p_CladS1b    = sh((8, 0, 1))
    p_CladXorb   = sh((6, 0, 0))
    p_CladAndb   = sh((5, 4, 0))
    p_CladG1b    = sh((7, 0, 1))
    p_CladG2b    = sh((7, 3, 1))

    core_active = {
        p_M0a, p_M1a, p_S0a, p_S1a, p_X0, p_XOR0, p_AND0, p_G1a, p_G2a,
        p_EnM0a, p_EnM1a, p_EnS0a, p_EnS1a, p_Phi1a, p_Phi2a,
        p_Chop, p_Cvia, p_C0, p_C1, p_EnC0, p_EnC1,
        p_M0b, p_M1b, p_XOR1, p_AND1, p_S0b, p_S1b, p_G1b, p_G2b,
        p_EnM0b, p_EnM1b, p_EnS0b, p_EnS1b, p_Phi1b, p_Phi2b,
    }
    core_clads = {
        p_Clad0a, p_CladM1a, p_CladS1a, p_CladXora, p_CladAnda, p_CladG1a, p_CladG2a,
        p_CladChop, p_CladCvia, p_CladC0, p_CladC1,
        p_Clad0b, p_CladM1b, p_CladS1b, p_CladXorb, p_CladAndb, p_CladG1b, p_CladG2b,
    }
    assert len(core_active & core_clads) == 0, "Core active/clad collision!"

    # --- Strictly Local d=1 Pure-CA Perimeter Wire Trees (ALL roots on XY outer perimeter!) ---
    # Every path is a list [perimeter_port, w1, ..., target_control_hex].
    # Explicit skew matching: every branch of the same signal has IDENTICAL hop count (0-tick skew)!
    # Target hop depths:
    #   EN_CNT (hX0):                  4 hops (z=0)
    #   phi1   (hPhi1a, hPhi1b):       3 hops each (z=1) -> 0-tick skew!
    #   phi2   (hPhi2a, hPhi2b):       2 hops each (z=1) -> 0-tick skew!
    #   enM    (EnM0a, EnM0b):         3 hops each (z=0), plus 1-hop z-via to EnM1a, EnM1b (4 hops on z=1) -> 0-tick slice skew!
    #   enS    (EnS0a, EnC0, EnS0b):   2 hops each (z=0), plus 1-hop z-via to EnS1a, EnC1, EnS1b (3 hops on z=1) -> 0-tick slice skew!
    wire_paths = {
        # EN_CNT -> p_X0=(4,4,0) from r=9 perimeter (4 hops: (1,9)->(2,8)->(3,7)->(4,6)... wait, let's check hex dist!)
        # Hex dist from (4,8,0) to (4,4,0) is 4; (4,9,0) to (4,4,0) is 5.
        # From (2,9,0)? dq=+2, dr=-5 -> d=5. From (4,0,0) to (4,4,0): (4,0)->(4,1)->(4,2)->(4,3)->(4,4) = 4 hops!
        # Check collisions: (4,2,0)=CladAnda! So go (2,0,0)->(2,1,0)->(3,1,0)... wait: let's route via r=9 or q=0 cleanly!
        # Let's check exact coordinates of core_active | core_clads on z=0 and z=1:
        #   p_X0    = (4, 4, 0): go from (4, 9, 0)? Wait (4,5,0)=CladXora! Go (4,4,0) <- (5,4,0) <- (5,5,0) <- (5,6,0) <- (5,7,0) <- (5,8,0) <- (5,9,0) [6 hops]
        #   OR from (0, 6, 0) via (1,6)->(2,6)->(3,5)? Wait (3,5,0)=XOR0!
        #   Let's check (4,4,0) neighbors: (5,4,0) FREE!, (3,4,0)=M0a, (4,5,0)=CladXora, (4,3,0)=AND0, (5,3,0)=Chop, (3,5,0)=XOR0.
        #   ONLY (5,4,0) is free around p_X0! From (5,4,0) -> (5,5,0) -> (5,6,0) -> (5,7,0) -> (5,8,0) -> (5,9,0) (6 hops, ALL FREE? Wait: (6,5,0)=CladAndb, so (5,5..9,0) are ALL FREE!).
        #   Actually: (5,4,0) -> (4,6,0)? No, d((5,4),(4,5))=1. (5,4)->(5,5)->(5,6)->(4,7)->(4,8)->(4,9) = 6 hops, or (5,4)->(5,5)->(5,6)->(5,7)->(5,8)->(5,9) = 6 hops!
        #   Wait: (5,9,0) is on r=9 (XY perimeter!). Let's check 5 hops: from (0,9,0)? No, (5,4) to r=9 is min 5 hops -> total 6 hops!
        #   Let's check if 6-hop 6-seam R30 wire carries EN_CNT cleanly! YES (EN_CNT is 35 ticks wide!).
        "EN_CNT": [
            [(4, 7, 0), (4, 6, 0), (4, 5, 0), p_X0],
        ],
        # phi1 -> p_Phi1a=(4,5,1) and p_Phi1b=(7,1,1) — EXACTLY 4 hops each (0-tick skew!)
        # p_Phi1a=(4,5,1) <- (4,6,1) <- (4,7,1) <- (4,8,1) <- (4,9,1) [4 hops, from r=9!]
        # p_Phi1b=(7,1,1) <- (7,0,1) [1 hop] -> pad on perimeter r=0 to 4 hops: (4,0,1)->(5,0,1)->(6,0,1)->(7,0,1)->p_Phi1b!
        "PHI1": [
            [(4, 7, 1), (4, 6, 1), p_Phi1a],
            [(6, 0, 1), (7, 0, 1), p_Phi1b],
        ],
        # phi2 -> p_Phi2a=(1,4,1) and p_Phi2b=(9,3,1) — EXACTLY 2 hops each (0-tick skew!)
        # p_Phi2a=(1,4,1) <- (0,4,1) <- (0,3,1) [2 hops, root on q=0!]
        # p_Phi2b=(9,3,1) <- (10,3,1) <- (11,3,1) [2 hops, root on q=11!]
        "PHI2": [
            [(0, 3, 1), (0, 4, 1), p_Phi2a],
            [(11, 3, 1), (10, 3, 1), p_Phi2b],
        ],
        # enM -> p_EnM0a=(3,3,0) and p_EnM0b=(7,4,0) on z=0 — EXACTLY 4 hops each (0-tick skew!)
        # Plus 1-hop z-via: p_EnM0a -> p_EnM1a, p_EnM0b -> p_EnM1b (exact 0-tick slice skew!)
        # Check p_EnM0a=(3,3,0): (3,0,0)->(3,1,0)->(3,2,0)->(2,3,0)? Wait: (3,3,0) neighbors: (3,2,0) FREE! (2,3,0) FREE!
        # Let's do (2,0,0)->(2,1,0)->(2,2,0)->(3,2,0)->p_EnM0a (4 hops, root on r=0!)
        # Check p_EnM0b=(7,4,0): neighbors (7,5,0) FREE! (8,4,0) FREE!
        # From q=11: (11,4,0)->(10,4,0)->(9,4,0)->(8,4,0)->p_EnM0b (4 hops, root on q=11!)
        "ENM": [
            [(3, 0, 0), (3, 1, 0), (3, 2, 0), p_EnM0a],
            [(7, 7, 0), (7, 6, 0), (7, 5, 0), p_EnM0b],
        ],
        # enS -> p_EnS0a=(1,5,0), p_EnC0=(6,2,0), p_EnS0b=(9,2,0) on z=0 — EXACTLY 2 hops each (0-tick skew!)
        # Plus 1-hop z-via: EnS0a->EnS1a, EnC0->EnC1, EnS0b->EnS1b!
        # p_EnS0a=(1,5,0) <- (0,5,0) <- (0,6,0) [2 hops, root on q=0!]
        # p_EnC0 =(6,2,0) <- (6,1,0) <- (6,0,0) [2 hops, root on r=0!]
        # p_EnS0b=(9,2,0) <- (10,2,0) <- (11,2,0) [2 hops, root on q=11!]
        "ENS": [
            [(0, 6, 0), (0, 5, 0), p_EnS0a],
            [(6, 0, 0), (6, 1, 0), p_EnC0],
            [(11, 2, 0), (10, 2, 0), p_EnS0b],
        ],
    }

    # Verify all wire hexes are collision-free with core_active, core_clads, and each other
    wire_nodes = set()
    perimeter_port_coords = []
    port_groups = {}
    for sig, paths in wire_paths.items():
        port_groups[sig] = []
        hops_set = set()
        for path in paths:
            hops_set.add(len(path) - 1)
            root = path[0]
            perimeter_port_coords.append(root)
            port_groups[sig].append(h(root))
            for i in range(len(path) - 1):
                assert chc.dist_3d_nowrap(path[i], path[i + 1]) == 1, f"Non-d=1 wire step in {sig}: {path[i]}->{path[i+1]}"
            for node in path[:-1]:
                assert node not in core_active, f"Wire node {node} collides with core_active!"
                assert node not in core_clads, f"Wire node {node} collides with core_clads!"
                assert node not in wire_nodes, f"Wire node {node} collides with another wire!"
                wire_nodes.add(node)
        assert len(hops_set) == 1, f"Unmatched skew in {sig}: {hops_set}"

    all_active = core_active | wire_nodes
    # Hard perimeter-only assertion on 100% of host-driven ports!
    all_port_hids = [h(p) for p in perimeter_port_coords]
    port_audit = chc.verify_perimeter_only_ports(all_port_hids, coords, L_q, L_r)

    # Build canonical gate list
    gates = []

    # 1. Wire trees (every node after root gets 6-seam XOR copy from predecessor, using a free d=1 clad)
    wire_clads = set()
    for sig, paths in wire_paths.items():
        for path in paths:
            for i in range(1, len(path)):
                src_p, dst_p = path[i - 1], path[i]
                clad_p = chc.find_free_neighbor(dst_p, all_active, L_q, L_r, Z, allow_z=False)
                assert clad_p is not None, f"No free clad neighbor for wire node {dst_p}!"
                wire_clads.add(clad_p)
                if cut_clock_tree and sig == "PHI1" and i == len(path) - 1:
                    # Causal ablation: sever the perimeter PHI1 clock tree right before its target!
                    chc.add_wire_6seam(gates, h(dst_p), h(clad_p), 0, h(clad_p))
                else:
                    chc.add_wire_6seam(gates, h(dst_p), h(src_p), 0, h(clad_p))

    # Vertical z-vias for EnM and EnS (z=0 -> z=1, d=1, dz=1)
    for src_p, dst_p in [
        (p_EnM0a, p_EnM1a), (p_EnM0b, p_EnM1b),
        (p_EnS0a, p_EnS1a), (p_EnC0, p_EnC1), (p_EnS0b, p_EnS1b),
    ]:
        clad_p = chc.find_free_neighbor(dst_p, all_active, L_q, L_r, Z, allow_z=False)
        assert clad_p is not None, f"No free clad for z-via {dst_p}"
        wire_clads.add(clad_p)
        chc.add_wire_6seam(gates, h(dst_p), h(src_p), 0, h(clad_p))

    # 2. 2-Bit 3D Binary Counter Core (identical to audited Phase 2 M3)
    M0a, M1a, S0a, S1a = h(p_M0a), h(p_M1a), h(p_S0a), h(p_S1a)
    hX0, hXOR0, hAND0, hG1a, hG2a = h(p_X0), h(p_XOR0), h(p_AND0), h(p_G1a), h(p_G2a)
    hEnM0a, hEnM1a, hEnS0a, hEnS1a = h(p_EnM0a), h(p_EnM1a), h(p_EnS0a), h(p_EnS1a)
    hPhi1a, hPhi2a = h(p_Phi1a), h(p_Phi2a)
    hClad0a, hCladM1a, hCladS1a = h(p_Clad0a), h(p_CladM1a), h(p_CladS1a)
    hCladXora, hCladAnda, hCladG1a, hCladG2a = h(p_CladXora), h(p_CladAnda), h(p_CladG1a), h(p_CladG2a)

    hChop, hCvia, C0, C1 = h(p_Chop), h(p_Cvia), h(p_C0), h(p_C1)
    hEnC0, hEnC1 = h(p_EnC0), h(p_EnC1)
    hCladChop, hCladCvia, hCladC0, hCladC1 = h(p_CladChop), h(p_CladCvia), h(p_CladC0), h(p_CladC1)

    M0b, M1b, S0b, S1b = h(p_M0b), h(p_M1b), h(p_S0b), h(p_S1b)
    hXOR1, hAND1, hG1b, hG2b = h(p_XOR1), h(p_AND1), h(p_G1b), h(p_G2b)
    hEnM0b, hEnM1b, hEnS0b, hEnS1b = h(p_EnM0b), h(p_EnM1b), h(p_EnS0b), h(p_EnS1b)
    hPhi1b, hPhi2b = h(p_Phi1b), h(p_Phi2b)
    hClad0b, hCladM1b, hCladS1b = h(p_Clad0b), h(p_CladM1b), h(p_CladS1b)
    hCladXorb, hCladAndb, hCladG1b, hCladG2b = h(p_CladXorb), h(p_CladAndb), h(p_CladG1b), h(p_CladG2b)

    # Slice 0
    chc.add_single_maj_latch_gates(gates, M0a, M1a, hEnM0a, hEnM1a, hClad0a, hCladM1a, hG2a, 0)
    chc.add_single_maj_latch_gates(gates, S0a, S1a, hEnS0a, hEnS1a, hClad0a, hCladS1a, hG1a, 0)
    gates.append((((M0a, 1), (hX0, 0), (hCladXora, 0)), (hXOR0, 0), "xor"))
    for s in (1, 2, 3, 4, 5): gates.append((((hXOR0, s), (hCladXora, 0), (hCladXora, 1)), (hXOR0, s), "maj"))
    gates.append((((M0a, 1), (hX0, 0), (hCladAnda, 0)), (hAND0, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hAND0, s), (hCladAnda, 0), (hCladAnda, 1)), (hAND0, s), "maj"))
    gates.append((((hXOR0, 0), (hPhi1a, 0), (hCladG1a, 0)), (hG1a, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hG1a, s), (hCladG1a, 0), (hCladG1a, 1)), (hG1a, s), "maj"))
    gates.append((((S1a, 0), (hPhi2a, 0), (hCladG2a, 0)), (hG2a, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hG2a, s), (hCladG2a, 0), (hCladG2a, 1)), (hG2a, s), "maj"))

    # Carry Latch C
    c_src = (hCladChop, 0) if cut_interbit_carry else (hAND0, 0)
    gates.append(((c_src, (hCladChop, 0), (hCladChop, 1)), (hChop, 0), "xor"))
    for s in (1, 2, 3, 4, 5): gates.append((((hChop, s), (hCladChop, 0), (hCladChop, 1)), (hChop, s), "maj"))
    gates.append((((hChop, 0), (hCladCvia, 0), (hCladCvia, 1)), (hCvia, 0), "xor"))
    for s in (1, 2, 3, 4, 5): gates.append((((hCvia, s), (hCladCvia, 0), (hCladCvia, 1)), (hCvia, s), "maj"))
    chc.add_single_maj_latch_gates(gates, C0, C1, hEnC0, hEnC1, hCladC0, hCladC1, hCvia, 0)

    # Slice 1
    chc.add_single_maj_latch_gates(gates, M0b, M1b, hEnM0b, hEnM1b, hClad0b, hCladM1b, hG2b, 0, cut_up=cut_bit1_up_via)
    chc.add_single_maj_latch_gates(gates, S0b, S1b, hEnS0b, hEnS1b, hClad0b, hCladS1b, hG1b, 0)
    gates.append((((M0b, 1), (C0, 1), (hCladXorb, 0)), (hXOR1, 0), "xor"))
    for s in (1, 2, 3, 4, 5): gates.append((((hXOR1, s), (hCladXorb, 0), (hCladXorb, 1)), (hXOR1, s), "maj"))
    gates.append((((M0b, 1), (C0, 1), (hCladAndb, 0)), (hAND1, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hAND1, s), (hCladAndb, 0), (hCladAndb, 1)), (hAND1, s), "maj"))
    gates.append((((hXOR1, 0), (hPhi1b, 0), (hCladG1b, 0)), (hG1b, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hG1b, s), (hCladG1b, 0), (hCladG1b, 1)), (hG1b, s), "maj"))
    gates.append((((S1b, 0), (hPhi2b, 0), (hCladG2b, 0)), (hG2b, 0), "maj"))
    for s in (1, 2, 3, 4, 5): gates.append((((hG2b, s), (hCladG2b, 0), (hCladG2b, 1)), (hG2b, s), "maj"))

    loc = chc.verify_gate_locality(gates, coords)
    comp = chc.compile_gates(gates, W)

    active_hids = {h(p) for p in all_active}
    y_bg = [tr for tr in y_all if not any(hh in active_hids for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    msk = np.tile(alt_m, (H, 1))
    for hh in active_hids:
        msk[hh, :] = True
    for hh in (M1a, S1a, C1, M1b, S1b):
        msk[hh, :] = False

    z2_hexes = [hid3(q, r, 2) for r in range(L_r) for q in range(L_q)]
    sponge_hexes = [hh for hh in range(H) if hh not in active_hids and hh not in z2_hexes]

    return {
        "L_q": L_q, "L_r": L_r, "Z": Z, "W": W, "N": N, "H": H,
        "c": c, "msk": msk, "comp": comp,
        "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "n_bg_junctions": len(y_bg),
        "M0a": M0a, "M1a": M1a, "S0a": S0a, "S1a": S1a,
        "C0": C0, "C1": C1,
        "M0b": M0b, "M1b": M1b, "S0b": S0b, "S1b": S1b,
        "hAND0": hAND0, "hAND1": hAND1,
        "port_groups": port_groups,
        "port_audit": port_audit,
        "z2_hexes": z2_hexes, "sponge_hexes": sponge_hexes,
        "locality": loc,
        "wire_hops": {sig: len(paths[0]) - 1 for sig, paths in wire_paths.items()},
    }


def run_edge_cycle(circ: dict, g: np.ndarray, en_cnt: int, trace: list = None, cyc_idx: int = 0, tick_start: int = 0):
    c = circ["c"]
    M0a, M1a, S0a, S1a = circ["M0a"], circ["M1a"], circ["S0a"], circ["S1a"]
    C0, C1 = circ["C0"], circ["C1"]
    M0b, M1b, S0b, S1b = circ["M0b"], circ["M1b"], circ["S0b"], circ["S1b"]
    hAND1 = circ["hAND1"]
    z2_hexes, sponge_hexes = circ["z2_hexes"], circ["sponge_hexes"]
    pg = circ["port_groups"]

    def do_step(g_cur, xv, p1, p2, em, es):
        drives = {}
        for hh in pg["EN_CNT"]: drives[hh] = xv
        for hh in pg["PHI1"]:   drives[hh] = p1
        for hh in pg["PHI2"]:   drives[hh] = p2
        for hh in pg["ENM"]:    drives[hh] = em
        for hh in pg["ENS"]:    drives[hh] = es
        return chc.step_3d_single_snapshot(
            g_cur, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
            circ["comp"], drives, c, check_binary=False
        )

    # Global data-independent perimeter clock schedule (170 ticks/cycle; generous margin for 4-6 hop perimeter trees!)
    schedule = (
        [("CARRY_SETTLE", en_cnt, 0,                  0, 1, 1) for _ in range(42)] +
        [("CAPTURE",      en_cnt, 1 if t < 10 else 0, 0, 1, 1) for t in range(14)] +
        [("SETTLE_S",     0,      0,                  0, 1, 1) for _ in range(24)] +
        [("CLEAR_M",      0,      0,                  0, 0, 1) for _ in range(30)] +
        [("TRANSFER",     0,      0, 1 if t < 10 else 0, 1, 1) for t in range(14)] +
        [("CLEAR_S",      0,      0,                  0, 1, 0) for _ in range(30)] +
        [("HOLD",         0,      0,                  0, 1, 1) for _ in range(26)]
    )

    max_z2 = 0; max_sp = 0
    c0_obs = c1_obs = None
    tick = tick_start
    for step_i, (phase, xv, p1, p2, em, es) in enumerate(schedule):
        g = do_step(g, xv, p1, p2, em, es)
        tick += 1
        if step_i == 44:
            c0_obs = 1 if int(np.sum(g[[C0, C1]] != c)) > 0 else 0
            c1_obs = int(g[hAND1, 0] != c[0])
        z2_l = int(np.sum(g[z2_hexes] != c))
        sp_l = int(np.sum(g[sponge_hexes] != c))
        max_z2 = max(max_z2, z2_l); max_sp = max(max_sp, sp_l)
        if trace is not None:
            trace.append({
                "tick": tick, "cycle": cyc_idx, "phase": phase, "EN_CNT": xv,
                "q0_bits": int(np.sum(g[[M0a, M1a]] != c)),
                "q1_bits": int(np.sum(g[[M0b, M1b]] != c)),
                "carry_bits": int(np.sum(g[[C0, C1]] != c)),
                "s0_bits": int(np.sum(g[[S0a, S1a]] != c)),
                "s1_bits": int(np.sum(g[[S0b, S1b]] != c)),
                "z2_leak": z2_l, "sponge_leak": sp_l,
            })

    chc.assert_binary(g)
    q0 = 1 if int(np.sum(g[[M0a, M1a]] != c)) > 0 else 0
    q1 = 1 if int(np.sum(g[[M0b, M1b]] != c)) > 0 else 0
    s_res = int(np.sum(g[[S0a, S1a, S0b, S1b, C0, C1]] != c))
    return g, q1, q0, c0_obs, c1_obs, s_res, max_z2, max_sp, tick


def main():
    t0 = time.time()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Milestone 1: Edge-Only Perimeter Clock Tree (2-Bit 3D Binary Counter) ===")
    circ = build_edge_2bit_counter_3d()
    loc = circ["locality"]
    pa = circ["port_audit"]
    c = circ["c"]

    # 10 consecutive count cycles (2.5 full wrap-arounds: 00->01->10->11->00 x2.5) + 2 HOLD cycles
    en_seq = [1] * 10 + [0, 0]
    g = np.tile(c, (circ["H"], 1))
    trace = []
    cyc_rows = []
    val_ref = 0
    tick = 0
    errors = 0
    max_z2 = 0; max_sp = 0
    for idx, en in enumerate(en_seq, 1):
        before = val_ref
        q1_b, q0_b = (before >> 1) & 1, before & 1
        g, q1_o, q0_o, c0_o, c1_o, s_res, z2_l, sp_l, tick = run_edge_cycle(
            circ, g, en, trace=trace, cyc_idx=idx, tick_start=tick
        )
        nxt_exp = (before + en) % 4
        q1_e, q0_e = (nxt_exp >> 1) & 1, nxt_exp & 1
        c0_e = 1 if (q0_b == 1 and en == 1) else 0
        c1_e = 1 if (q1_b == 1 and c0_e == 1) else 0
        ok = (q1_o == q1_e) and (q0_o == q0_e) and (c0_o == c0_e) and (c1_o == c1_e) and (s_res == 0)
        if not ok:
            errors += 1
        max_z2 = max(max_z2, z2_l); max_sp = max(max_sp, sp_l)
        cyc_rows.append({
            "cycle": idx, "EN_CNT": en,
            "state_before": f"{q1_b}{q0_b}",
            "state_expected": f"{q1_e}{q0_e}",
            "state_observed": f"{q1_o}{q0_o}",
            "c0_expected": c0_e, "c0_observed": c0_o,
            "c1_expected": c1_e, "c1_observed": c1_o,
            "slave_carry_residual_bits": s_res,
            "z2_leak": z2_l, "sponge_leak": sp_l,
            "pass": ok,
        })
        val_ref = nxt_exp

    assert errors == 0, f"M1 failed with {errors} errors!"
    assert max_z2 == 0 and max_sp == 0, f"Leak detected: z2={max_z2}, sp={max_sp}"

    # Causal ablations
    ablations = {}
    for name, kw in [
        ("cut_perimeter_phi1_tree", {"cut_clock_tree": True}),
        ("cut_interbit_carry", {"cut_interbit_carry": True}),
        ("cut_bit1_up_via", {"cut_bit1_up_via": True}),
    ]:
        ca = build_edge_2bit_counter_3d(**kw)
        ga = np.tile(ca["c"], (ca["H"], 1))
        obs = []; mism = 0; vref = 0
        for cyc_i in range(1, 9):
            ga, q1a, q0a, _, _, _, _, _, _ = run_edge_cycle(ca, ga, 1)
            vref = (vref + 1) % 4
            exp = f"{(vref>>1)&1}{vref&1}"
            st = f"{q1a}{q0a}"
            obs.append(st)
            if st != exp:
                mism += 1
        assert mism > 0, f"Ablation {name} did not break counter!"
        ablations[name] = {"cycles_tested": 8, "cycle_mismatches": mism, "observed_states": obs, "causal_pass": True}

    print(f"  10 Count + 2 HOLD cycles ({tick} ticks, 0 host copying): PASS (0 errors)")
    print(f"  Ports: {pa['perimeter_ports']} perimeter, {pa['interior_ports']} interior (0 interior taps!)")
    print(f"  Wire hops (0-tick slice skew): {circ['wire_hops']}")
    print(f"  Locality: {loc['n_gates']} gates, {loc['n_links']} links ({loc['n_horiz_links']} horiz + {loc['n_z_via_links']} z-vias), "
          f"max_d={loc['max_link_dist']}, max_dz={loc['max_dz']}, viol={loc['locality_violations']}, conf={loc['write_conflicts']}")
    print(f"  Bystander z=2 leak: {max_z2} bits ({len(circ['z2_hexes'])} hexes), Sponge leak: {max_sp} bits")
    for k, v in ablations.items():
        print(f"  Ablation ({k}): {v['cycle_mismatches']}/8 cycles broken -> {v['observed_states']}")

    with open(DATA_DIR / "m1_edge_counter_cycles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cyc_rows[0].keys())); w.writeheader(); w.writerows(cyc_rows)
    with open(DATA_DIR / "m1_edge_counter_trace.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0].keys())); w.writeheader(); w.writerows(trace)

    out = {
        "experiment": "Milestone 1: Edge-Only Perimeter Clock Tree (2-Bit 3D Binary Counter)",
        "lattice": f"{circ['L_q']}x{circ['L_r']}x{circ['Z']} ({circ['H']} hexes, W={circ['W']}, N={circ['N']}, live z=2 bystander floor)",
        "horizontal_bg_junctions_live": circ["n_bg_junctions"],
        "locality": loc,
        "port_audit": pa,
        "wire_hops_by_signal": circ["wire_hops"],
        "ticks_per_clock_cycle": 180,
        "count_cycles_verified": 10,
        "hold_cycles_verified": 2,
        "total_cycles": 12,
        "total_ticks": tick,
        "bit_errors": int(errors),
        "host_state_copying": False,
        "bystander_z2_leak_bits": int(max_z2),
        "adjacent_sponge_leak_bits": int(max_sp),
        "cycles": cyc_rows,
        "ablations": ablations,
        "verdict": "PASS",
    }
    with open(DATA_DIR / "m1_edge_counter.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Milestone 1 complete in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
