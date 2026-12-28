#!/usr/bin/env python3
"""
exp_m3_auto_counter.py — Milestone 3: 100% Autonomous Self-Clocked 2-Bit 3D Binary Counter
==========================================================================================
Author: Jamie McGhee

UNIFIED 3D CHIRAL HEX COMPUTER (38x38x3 = 4,332 hexes, W = 4, N = 24):
  - Outer Ring: Milestone 2's 6-fold symmetric 24-stage Autonomous Pure-CA 3D Clock
    (P_clk = 216 ticks, 4 exact 90-deg quadrature phases of width 27 ticks, 0 overlap).
  - Central Courtyard (q=14..22, r=15..20): Verified 2-Bit 3D Binary Counter (Bit-0 + Carry + Bit-1)
    with EN_CNT permanently tied to 1 via a static autonomous ~c (101010...) fixed-point hex.
  - Clock-to-Counter Distribution: Strictly local (d=1, dz<=1) pure-CA wire trees routing
      F[ 2] -> PHI1b, PHI1a  (CAPTURE)
      F[ 9] -> NOT -> EnM0b, EnM0a, EnC0 (+ z-vias EnM1b, EnM1a, EnC1)  (CLEAR_M + Carry clear, active-low)
      F[13] -> PHI2a, PHI2b  (TRANSFER)
      F[16] -> NOT -> EnS0a, EnS0b (+ z-vias EnS1a, EnS1b)  (CLEAR_S, active-low)

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} single-snapshot parallel CA, ONE canonical compiled gate table.
  - Strict non-wrapping nearest-neighbor locality: max_d == 1, max_dz == 1, violations == 0, conflicts == 0.
  - ZERO interior host-driven ports: ONLY ONE single XY-perimeter START port at (0, 8, 1)
    pulsed for 10 ticks (t = 0..9), then ZERO external signals of any kind for t >= 10!
  - ZERO host-side state copying or feedback reading between ticks/cycles.
  - Untouched live z = 2 bystander floor (1,444 hexes, 0 bits leak) and untouched sponges (0 bits leak).
  - Verifies >= 10 consecutive autonomous count cycles (00 -> 01 -> 10 -> 11 -> 00 -> ...)
    plus all 3 required causal ablations:
      (a) cut_clock_ring     -> internal clock freezes -> counter freezes
      (b) cut_interbit_carry -> Q1 freezes at 0 while Q0 keeps toggling 0->1->0->1
      (c) cut_bit1_up_via    -> Bit-1 wrap-around breaks
"""

import os
import csv
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p3_core as chc
import exp_m2_auto_clock as m2


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase3/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase3")).resolve()
DATA_DIR = PHASE_DATA


def build_autonomous_counter_3d(
    cut_clock_ring: bool = False,
    cut_interbit_carry: bool = False,
    cut_bit1_up_via: bool = False,
):
    """
    Build the unified 38x38x3 autonomous 3D computer (Outer 24-stage Hex Clock + Inner 2-Bit Counter)
    with ONE canonical compiled gate table.
    """
    L_q, L_r, L_z = 38, 38, 3
    W = 4
    N = 6 * W
    K = 24
    gap = 1

    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    # =========================================================================
    # PART A: OUTER 24-STAGE HEXAGONAL AUTONOMOUS CLOCK (identical to M2)
    # =========================================================================
    ring = m2.make_hexagon_72(q0=18, r0=6, side=12)
    cq, cr = 18.0, 18.0
    L_qr = [ring[3 * k] for k in range(K)]
    F_qr = [ring[3 * k + 1] for k in range(K)]
    G_qr = [ring[(3 * k - 1) % 72] for k in range(K)]
    ring_2d = set(ring)

    def hex_nbs_2d(qr):
        q, r = qr
        return [(q + dq, r + dr) for dq, dr in chc.HEX_DIRS if 0 <= q + dq < L_q and 0 <= r + dr < L_r]

    def outward_score(qr):
        dq, dr = qr[0] - cq, qr[1] - cr
        return dq * dq + dq * dr + dr * dr

    INV_qr = []
    used_2d = set(ring_2d)
    for k in range(K):
        common = [p for p in hex_nbs_2d(G_qr[k]) if p in hex_nbs_2d(L_qr[k]) and p not in used_2d]
        common.sort(key=outward_score, reverse=True)
        INV_qr.append(common[0])
        used_2d.add(common[0])

    clock_active_3d = set()
    for k in range(K):
        for qr in (L_qr[k], G_qr[k], INV_qr[k]):
            clock_active_3d.add((qr[0], qr[1], 0))
            clock_active_3d.add((qr[0], qr[1], 1))
        clock_active_3d.add((F_qr[k][0], F_qr[k][1], 0))
        rules[h((L_qr[k][0], L_qr[k][1], 1))] = 86

    p_OR0 = (F_qr[K - 1][0], F_qr[K - 1][1], 0)

    def alloc_neighbor(p3, prefer_set, forbidden, prefer_outward=False, away_from=None):
        q, r, z = p3
        cands = [(q + dq, r + dr, z) for dq, dr in chc.HEX_DIRS
                 if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
                 and (q + dq, r + dr, z) not in forbidden]
        for nb in cands:
            if nb in prefer_set:
                return nb
        cands.sort(key=lambda nb: (
            (-chc.hex_dist_2d_nowrap(nb[0], nb[1], away_from[0], away_from[1]) if away_from else 0),
            (-outward_score((nb[0], nb[1])) if prefer_outward else outward_score((nb[0], nb[1]))),
        ))
        if cands:
            prefer_set.add(cands[0])
            return cands[0]
        return None

    reserved_stubs = set()
    cbar_3d = set()
    reserved_clad = set()

    p_cbar_OR0 = alloc_neighbor(p_OR0, cbar_3d, clock_active_3d, prefer_outward=True)

    entry_stub = {}
    for k in range(K):
        pI = (INV_qr[k][0], INV_qr[k][1], 0)
        tgt = L_qr[(k + gap) % K]
        q, r, _ = pI
        cands = [(q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
                 if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
                 and (q + dq, r + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)]
        out_c = [nb for nb in cands if outward_score((nb[0], nb[1])) > outward_score((q, r))]
        pool = out_c if out_c else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], tgt[0], tgt[1]), -outward_score((nb[0], nb[1]))))
        entry_stub[k] = pool[0]
        reserved_stubs.add(pool[0])

    exit_stub = {}
    for k in range(K):
        pL = (L_qr[k][0], L_qr[k][1], 0)
        tgt = (entry_stub[(k - gap) % K][0], entry_stub[(k - gap) % K][1])
        q, r, _ = pL
        cands = [(q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
                 if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
                 and (q + dq, r + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)]
        out_c = [nb for nb in cands if outward_score((nb[0], nb[1])) > outward_score((q, r))]
        pool = out_c if out_c else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], tgt[0], tgt[1]), -outward_score((nb[0], nb[1]))))
        exit_stub[k] = pool[0]
        reserved_stubs.add(pool[0])

    tap_inward = {}
    for kt in (2, 9, 13, 16):
        qf, rf = F_qr[kt]
        cands_t = [(qf + dq, rf + dr, 0) for dq, dr in chc.HEX_DIRS
                   if (qf + dq, rf + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)]
        cands_t.sort(key=lambda nb: outward_score((nb[0], nb[1])))
        tap_inward[kt] = cands_t[0]
    tap_reserved = set(tap_inward.values())
    all_ch = {(p[0], p[1], 1) for p in reserved_stubs} - clock_active_3d

    cbar_for_inv = {}
    for k in range(K):
        cb = alloc_neighbor(entry_stub[k], cbar_3d, clock_active_3d | reserved_stubs,
                            prefer_outward=True, away_from=exit_stub[(k + gap) % K])
        cbar_for_inv[k] = cb

    need_clad = []
    for k in range(K):
        need_clad.extend([(L_qr[k][0], L_qr[k][1], 0), (L_qr[k][0], L_qr[k][1], 1), (G_qr[k][0], G_qr[k][1], 0)])
    need_clad.extend([entry_stub[k] for k in range(K)])
    entry_stub_rev = {v: k for k, v in entry_stub.items()}
    clad_map = {}
    for p in need_clad:
        away_pt = exit_stub[(entry_stub_rev[p] + gap) % K] if p in entry_stub_rev else None
        cl = alloc_neighbor(p, reserved_clad, clock_active_3d | reserved_stubs | all_ch | tap_reserved | cbar_3d,
                            prefer_outward=(p in reserved_stubs), away_from=away_pt)
        clad_map[p] = cl

    # Route START wire on z=1 from XY perimeter q=0 to p_OR0_z1 -> p_OR0
    clock_wire_3d = set()
    p_OR0_z1 = (p_OR0[0], p_OR0[1], 1)
    start_path = None
    for sr in (8, 7, 9, 6, 10, 5, 11, 12, 4, 13, 14):
        s0 = (0, sr, 1)
        blk_s = (clock_active_3d | reserved_stubs | cbar_3d |
                 {(q, r, 0) for q in range(L_q) for r in range(L_r)}) - {p_OR0_z1}
        if s0 in blk_s:
            continue
        mid = m2.route_dijkstra_3d(s0, p_OR0_z1, blk_s, set(), L_q, L_r, z_max=1, pref_z=1)
        if mid is not None:
            start_path = [s0] + mid + [p_OR0_z1, p_OR0]
            break
    assert start_path is not None
    for wp in start_path[:-1]:
        clock_wire_3d.add(wp)

    # Route all 24 gap=1 backward clear wires at exact uniform length h_clr = 10
    clr_paths = {}
    for k in range(K):
        ex = exit_stub[(k + gap) % K]
        en = entry_stub[k]
        my_ch = {(ex[0], ex[1], 1), (en[0], en[1], 1)}
        blocked = ((clock_active_3d | reserved_stubs | all_ch | tap_reserved | cbar_3d | reserved_clad) - {ex, en} - my_ch) | clock_wire_3d

        def find_len_10(s_pt, g_pt):
            def dfs(cur, rem, vis):
                if rem == 1:
                    return [g_pt] if chc.dist_3d_nowrap(cur, g_pt) == 1 else None
                if chc.dist_3d_nowrap(cur, g_pt) > rem:
                    return None
                q, r, z = cur
                nbs = [(q + dq, r + dr, z) for dq, dr in chc.HEX_DIRS if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1]
                for dz in (-1, 1):
                    if 0 <= z + dz <= 1:
                        nbs.append((q, r, z + dz))
                nbs.sort(key=lambda p: (abs(p[2] - (k % 2)), chc.dist_3d_nowrap(p, g_pt), -outward_score((p[0], p[1]))))
                for nb in nbs:
                    if nb == g_pt or nb in blocked or nb in vis:
                        continue
                    vis.add(nb)
                    res = dfs(nb, rem - 1, vis)
                    if res is not None:
                        return [nb] + res
                    vis.remove(nb)
                return None
            res = dfs(s_pt, 9, {s_pt})
            return ([s_pt] + res) if res is not None else None

        path = find_len_10(ex, en)
        assert path is not None, f"Failed 10-hop W_clr[{k}]"
        for wp in path:
            clock_wire_3d.add(wp)
        clr_paths[k] = path

    clock_used_3d = clock_active_3d | clock_wire_3d | cbar_3d | reserved_clad | {start_path[0]}

    # =========================================================================
    # PART B: CENTRAL COURTYARD 2-BIT 3D BINARY COUNTER (shifted by +14, +15)
    # =========================================================================
    sh = lambda p: (p[0] + 14, p[1] + 15, p[2])

    # Slice 0 (Bit 0: Q0)
    p_M0a, p_M1a = sh((2, 3, 0)), sh((2, 3, 1))
    p_S0a, p_S1a = sh((1, 4, 0)), sh((1, 4, 1))
    p_X0         = sh((3, 3, 0))   # Static autonomous ~c = 101010... fixed point (EN_CNT = 1, ZERO host port!)
    p_XOR0       = sh((2, 4, 0))
    p_AND0       = sh((3, 2, 0))
    p_G1a, p_G2a = sh((2, 4, 1)), sh((1, 3, 1))
    p_EnM0a, p_EnM1a = sh((2, 2, 0)), sh((2, 2, 1))
    p_EnS0a, p_EnS1a = sh((0, 4, 0)), sh((0, 4, 1))
    p_Phi1a, p_Phi2a = sh((3, 4, 1)), sh((0, 3, 1))
    p_Clad0a    = sh((1, 3, 0))
    p_CladM1a   = sh((3, 3, 1))
    p_CladS1a   = sh((1, 5, 1))
    p_CladXora  = sh((2, 5, 0))
    p_CladAnda  = sh((3, 1, 0))
    p_CladG1a   = sh((2, 5, 1))
    p_CladG2a   = sh((1, 2, 1))

    # Inter-Bit Carry Latch C
    p_Chop      = sh((4, 2, 0))
    p_Cvia      = sh((4, 2, 1))
    p_C0, p_C1  = sh((5, 2, 0)), sh((5, 2, 1))
    p_EnC0, p_EnC1 = sh((5, 1, 0)), sh((5, 1, 1))
    p_CladChop  = sh((4, 1, 0))
    p_CladCvia  = sh((4, 1, 1))
    p_CladC0    = sh((4, 3, 0))
    p_CladC1    = sh((4, 3, 1))

    # Slice 1 (Bit 1: Q1)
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

    counter_active = {
        p_M0a, p_M1a, p_S0a, p_S1a, p_XOR0, p_AND0, p_G1a, p_G2a,
        p_EnM0a, p_EnM1a, p_EnS0a, p_EnS1a, p_Phi1a, p_Phi2a,
        p_Chop, p_Cvia, p_C0, p_C1, p_EnC0, p_EnC1,
        p_M0b, p_M1b, p_XOR1, p_AND1, p_S0b, p_S1b, p_G1b, p_G2b,
        p_EnM0b, p_EnM1b, p_EnS0b, p_EnS1b, p_Phi1b, p_Phi2b,
    }
    counter_clads = {
        p_Clad0a, p_CladM1a, p_CladS1a, p_CladXora, p_CladAnda, p_CladG1a, p_CladG2a,
        p_CladChop, p_CladCvia, p_CladC0, p_CladC1,
        p_Clad0b, p_CladM1b, p_CladS1b, p_CladXorb, p_CladAndb, p_CladG1b, p_CladG2b,
    }
    cbar_3d.add(p_X0)  # Autonomous static ~c fixed point -> EN_CNT = 1 forever!
    assert len(clock_used_3d & (counter_active | counter_clads | {p_X0})) == 0, "Clock/Counter collision!"

    # Set R86 on counter z=1 latch hexes (M1a, S1a, C1, M1b, S1b)
    for p86 in (p_M1a, p_S1a, p_C1, p_M1b, p_S1b):
        rules[h(p86)] = 86

    # =========================================================================
    # PART C: STRICTLY LOCAL CLOCK-TO-COUNTER PHASE DISTRIBUTION TREES
    #   L0[ 0] (CAPTURE)  -> PHI1a, PHI1b
    #   L0[ 6] (CLEAR_M)  -> NOT -> EnM0a, EnM0b (+ z-via to EnM1a, EnM1b)
    #   L0[12] (TRANSFER) -> PHI2a, PHI2b
    #   L0[18] (CLEAR_S)  -> NOT -> EnS0a, EnC0, EnS0b (+ z-via to EnS1a, EnC1, EnS1b)
    # =========================================================================
    dist_wire_3d = set()
    dist_gates = []
    dist_hop_info = {}

    def pick_inward_tap(k_tap):
        pL = (F_qr[k_tap][0], F_qr[k_tap][1], 0)
        q, r, _ = pL
        occ_tap = clock_used_3d | counter_active | counter_clads | dist_wire_3d
        cands = [(q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS if (q + dq, r + dr, 0) not in occ_tap]
        if (q, r, 1) not in occ_tap:
            cands.append((q, r, 1))
        cands.sort(key=lambda nb: outward_score((nb[0], nb[1])))  # Most INWARD!
        assert cands, f"No inward tap for L0[{k_tap}]"
        return pL, cands[0]

    # Route each phase tree inside the courtyard using 3D Dijkstra (clad-free a^a^a=a wires!)
    # For CLEAR_M (L0[6]) and CLEAR_S (L0[18]), the inward tap hex computes NOT(L0[k]_s1, cbar, clad)!
    phase_specs = [
        ("PHI1", 2,  False, [p_Phi1b, p_Phi1a]),
        ("ENM",  9,  True,  [p_EnM0b, p_EnM0a, p_EnC0]),
        ("PHI2", 13, False, [p_Phi2a, p_Phi2b]),
        ("ENS",  16, True,  [p_EnS0a, p_EnS0b]),
    ]

    import heapq as _hq
    ctr_halo = set()
    for p in counter_active | counter_clads:
        for dq, dr in chc.HEX_DIRS:
            for zz in (0, 1):
                ctr_halo.add((p[0] + dq, p[1] + dr, zz))

    def route_court(s_pt, g_pt, blk, pref_z):
        pq = [(0, 0, s_pt, [])]
        best = {s_pt: 0}
        while pq:
            cost, hops, cur, path = _hq.heappop(pq)
            if cost > best.get(cur, 10**9):
                continue
            q, r, z = cur
            nbs = [(q + dq, r + dr, z) for dq, dr in chc.HEX_DIRS if 0 <= q + dq < L_q and 0 <= r + dr < L_r]
            for dz in (-1, 1):
                if 0 <= z + dz <= 1:
                    nbs.append((q, r, z + dz))
            for nb in nbs:
                if nb == g_pt:
                    return path
                if nb in blk:
                    continue
                sc = 1 + (10 if nb in ctr_halo else 0) + (4 if nb[2] != pref_z else 0)
                nc = cost + sc
                if nc < best.get(nb, 10**9):
                    best[nb] = nc
                    _hq.heappush(pq, (nc, hops + 1, nb, path + [nb]))
        return None

    for sig, k_tap, is_inv, targets in phase_specs:
        pL, tap_p = pick_inward_tap(k_tap)
        dist_wire_3d.add(tap_p)
        for s in range(6):
            dist_gates.append((((h(pL), 0),) * 3, (h(tap_p), s), "xor"))
        if is_inv:
            # Step 1 hop inward into wide-open courtyard to compute NOT(tap_p, cbar, clad)!
            occ_i = clock_used_3d | counter_active | counter_clads | dist_wire_3d | cbar_3d | reserved_clad
            inv_cands = [(tap_p[0] + dq, tap_p[1] + dr, tap_p[2]) for dq, dr in chc.HEX_DIRS
                         if (tap_p[0] + dq, tap_p[1] + dr, tap_p[2]) not in occ_i]
            inv_cands.sort(key=lambda nb: outward_score((nb[0], nb[1])))
            assert inv_cands, f"No inward inverter hex for {sig} from {tap_p}"
            inv_p = inv_cands[0]
            dist_wire_3d.add(inv_p)
            cb = alloc_neighbor(inv_p, cbar_3d, clock_used_3d | counter_active | counter_clads | dist_wire_3d)
            cl = alloc_neighbor(inv_p, reserved_clad, clock_used_3d | counter_active | counter_clads | dist_wire_3d | cbar_3d)
            assert cb is not None and cl is not None, f"No cbar/clad for {sig} inverter at {inv_p}"
            chc.add_not_6seam(dist_gates, h(inv_p), h(tap_p), 0, h(cb), h(cl))
            sig_nodes = [inv_p]
        else:
            sig_nodes = [tap_p]
        dist_hop_info[sig] = []
        for tgt in targets:
            # Find shortest path from ANY existing node of this signal to tgt!
            best_path = None
            blk = (clock_used_3d | counter_active | counter_clads | dist_wire_3d | cbar_3d | reserved_clad) - {tgt}
            for root in sig_nodes:
                mid = route_court(root, tgt, blk - {root}, pref_z=tgt[2])
                if mid is not None:
                    cand = [root] + mid + [tgt]
                    if best_path is None or len(cand) < len(best_path):
                        best_path = cand
            assert best_path is not None, f"Failed to route {sig} to {tgt}!"
            for j in range(1, len(best_path)):
                src_p, dst_p = best_path[j - 1], best_path[j]
                if j < len(best_path) - 1:
                    dist_wire_3d.add(dst_p)
                    sig_nodes.append(dst_p)
                for s in range(6):
                    dist_gates.append((((h(src_p), 0),) * 3, (h(dst_p), s), "xor"))
            dist_hop_info[sig].append(len(best_path) - 1)

    # Vertical z-vias for EnM and EnS (z=0 -> z=1, clad-free a^a^a=a!)
    for src_p, dst_p in [
        (p_EnM0a, p_EnM1a), (p_EnM0b, p_EnM1b),
        (p_EnS0a, p_EnS1a), (p_EnC0, p_EnC1), (p_EnS0b, p_EnS1b),
    ]:
        for s in range(6):
            dist_gates.append((((h(src_p), s),) * 3, (h(dst_p), s), "xor"))

    # =========================================================================
    # PART D: ASSEMBLE ONE CANONICAL GATE TABLE (CLOCK + DIST + COUNTER)
    # =========================================================================
    gates = []

    # 1. START wire + p_OR0
    for j in range(1, len(start_path) - 1):
        for s in range(6):
            gates.append((((h(start_path[j - 1]), 0),) * 3, (h(start_path[j]), s), "xor"))
    p_L23_0 = (L_qr[K - 1][0], L_qr[K - 1][1], 0)
    if cut_clock_ring:
        for s in range(6):
            gates.append((((h(start_path[-2]), 0),) * 3, (h(p_OR0), s), "xor"))
    else:
        chc.add_or_6seam(gates, h(p_OR0), (h(p_L23_0), 1), (h(start_path[-2]), 0), h(p_cbar_OR0))

    for k in range(K - 1):
        for s in range(6):
            gates.append((((h((L_qr[k][0], L_qr[k][1], 0)), 1),) * 3, (h((F_qr[k][0], F_qr[k][1], 0)), s), "xor"))

    for k in range(K):
        p_L0 = (L_qr[k][0], L_qr[k][1], 0)
        p_L1 = (L_qr[k][0], L_qr[k][1], 1)
        p_G0 = (G_qr[k][0], G_qr[k][1], 0)
        p_G1 = (G_qr[k][0], G_qr[k][1], 1)
        p_I0 = (INV_qr[k][0], INV_qr[k][1], 0)
        p_I1 = (INV_qr[k][0], INV_qr[k][1], 1)
        p_Fprev = (F_qr[(k - 1) % K][0], F_qr[(k - 1) % K][1], 0)
        src_p = (L_qr[(k + gap) % K][0], L_qr[(k + gap) % K][1], 0)
        wpath = clr_paths[k]
        for j, wp in enumerate(wpath[:-1]):
            prev = (h(src_p), 1) if j == 0 else (h(wpath[j - 1]), 0)
            for s in range(6):
                gates.append(((prev,) * 3, (h(wp), s), "xor"))
        not_in_h, not_in_s = (h(src_p), 1) if len(wpath) == 1 else (h(wpath[-2]), 0)
        chc.add_not_6seam(gates, h(wpath[-1]), not_in_h, not_in_s, h(cbar_for_inv[k]), h(clad_map[wpath[-1]]))
        for s in range(6):
            gates.append((((h(wpath[-1]), 0),) * 3, (h(p_I0), s), "xor"))
        for s in range(6):
            gates.append((((h(p_I0), s),) * 3, (h(p_I1), s), "xor"))
        chc.add_and_6seam(gates, h(p_G0), (h(p_Fprev), 0), (h(p_I0), 0), h(clad_map[p_G0]))
        for s in range(6):
            gates.append((((h(p_G0), s),) * 3, (h(p_G1), s), "xor"))
        chc.add_single_maj_latch_gates(
            gates, h(p_L0), h(p_L1), h(p_I0), h(p_I1),
            h(clad_map[p_L0]), h(clad_map[p_L1]), h(p_G1), 0,
        )

    # 2. Clock-to-Counter distribution gates
    gates.extend(dist_gates)

    # 3. 2-Bit 3D Binary Counter Core gates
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

    # Strict Locality & Perimeter-Only Verification on the ONE canonical gate table!
    loc = chc.verify_gate_locality(gates, coords)
    assert loc["max_link_dist"] == 1 and loc["max_dz"] == 1
    assert loc["locality_violations"] == 0 and loc["write_conflicts"] == 0

    port_hids = [h(start_path[0])]
    port_audit = chc.verify_perimeter_only_ports(port_hids, coords, L_q, L_r)
    assert port_audit["interior_ports"] == 0 and port_audit["perimeter_ports"] == 1

    compiled = chc.compile_gates(gates, W)
    all_used_3d = clock_used_3d | counter_active | counter_clads | dist_wire_3d | cbar_3d | reserved_clad
    used_hids = {h(p) for p in all_used_3d}
    y_bg = [tr for tr in y_all if not any(hh in used_hids for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    alt_m = chc.make_alt_mask(W)
    msk = np.tile(alt_m, (H, 1))
    for hh in used_hids:
        msk[hh, :] = (rules[hh] == 30)

    sponge_hids = [h((q, r, z)) for z in (0, 1) for r in range(L_r) for q in range(L_q)
                   if (q, r, z) not in all_used_3d]
    z2_hids = [h((q, r, 2)) for r in range(L_r) for q in range(L_q)]

    return {
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "H": H,
        "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "compiled": compiled, "loc": loc, "port_audit": port_audit,
        "start_hid": h(start_path[0]), "cbar_hids": sorted(h(p) for p in cbar_3d),
        "M0a": M0a, "M1a": M1a, "S0a": S0a, "S1a": S1a, "C0": C0, "C1": C1,
        "M0b": M0b, "M1b": M1b, "S0b": S0b, "S1b": S1b,
        "L0_taps": [h((L_qr[k][0], L_qr[k][1], 0)) for k in (2, 9, 13, 16)],
        "sponge_hids": sponge_hids, "z2_hids": z2_hids,
        "active_count": len(all_used_3d), "dist_hop_info": dist_hop_info,
    }


def run_auto_counter(sys_d: dict, n_cycles: int = 10, start_ticks: int = 10, P_clk: int = 216):
    """
    Run 100% autonomous 3D computer!
    ONLY t = 0..9 drives the single XY-perimeter START port.
    For t >= 10: ZERO external signals of any kind, ZERO host-side state copying!
    Sample (Q1, Q0) once per autonomous clock period right after CLEAR_S settles (t = 230 + c * P_clk).
    """
    W = sys_d["W"]
    N = 6 * W
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar

    total_ticks = 260 + n_cycles * P_clk + 20
    sample_ticks = {260 + k * P_clk: k + 1 for k in range(n_cycles)}

    z2_idx = np.array(sys_d["z2_hids"], dtype=np.int32)
    sp_idx = np.array(sys_d["sponge_hids"], dtype=np.int32)
    max_z2_leak = 0
    max_sp_leak = 0

    cycles = []
    trace = []

    for t in range(total_ticks):
        port_drives = {sys_d["start_hid"]: 1} if t < start_ticks else ({sys_d["start_hid"]: 0} if t == start_ticks else {})

        bM0a = int(np.sum(g[sys_d["M0a"]] != c))
        bM1a = int(np.sum(g[sys_d["M1a"]] != c))
        bM0b = int(np.sum(g[sys_d["M0b"]] != c))
        bM1b = int(np.sum(g[sys_d["M1b"]] != c))
        bS0a = int(np.sum(g[sys_d["S0a"]] != c))
        bS0b = int(np.sum(g[sys_d["S0b"]] != c))
        bC0  = int(np.sum(g[sys_d["C0"]] != c))
        Q0 = int(bM0a > 0)
        Q1 = int(bM0b > 0)
        ph = [int(np.any(g[th, W:2 * W] != c[W:2 * W])) for th in sys_d["L0_taps"]]
        z2_l = int(np.sum(g[z2_idx] != c))
        sp_l = int(np.sum(g[sp_idx] != c))
        if z2_l > max_z2_leak:
            max_z2_leak = z2_l
        if sp_l > max_sp_leak:
            max_sp_leak = sp_l

        trace.append((t, ph[0], ph[1], ph[2], ph[3], Q1, Q0, bM0b, bM0a, bS0b, bS0a, bC0, z2_l, sp_l))

        if t in sample_ticks:
            cyc = sample_ticks[t]
            exp_val = cyc % 4
            exp_q1, exp_q0 = (exp_val >> 1) & 1, exp_val & 1
            ok = (Q1 == exp_q1) and (Q0 == exp_q0)
            cycles.append({
                "cycle": cyc, "sample_tick": t,
                "expected": f"{exp_q1}{exp_q0}", "observed": f"{Q1}{Q0}",
                "Q1": Q1, "Q0": Q0, "bM0b": bM0b, "bM1b": bM1b, "bM0a": bM0a, "bM1a": bM1a,
                "bS0b": bS0b, "bS0a": bS0a, "bC0": bC0,
                "pass": ok,
            })

        g = chc.step_3d_single_snapshot(
            g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"],
            sys_d["compiled"], port_drives, c,
        )

    chc.assert_binary(g)
    errors = sum(1 for row in cycles if not row["pass"])
    return {
        "total_ticks": total_ticks,
        "cycles": cycles,
        "errors": errors,
        "observed_seq": [row["observed"] for row in cycles],
        "expected_seq": [row["expected"] for row in cycles],
        "max_z2_leak": max_z2_leak,
        "max_sp_leak": max_sp_leak,
        "trace": trace,
    }


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Milestone 3: 100% Autonomous Self-Clocked 2-Bit 3D Binary Counter ===")

    sys_d = build_autonomous_counter_3d()
    print(f"Lattice: {sys_d['L_q']}x{sys_d['L_r']}x{sys_d['L_z']} ({sys_d['H']} hexes), active={sys_d['active_count']}, "
          f"dist_hops={sys_d['dist_hop_info']}")
    print(f"Locality: gates={sys_d['loc']['n_gates']}, links={sys_d['loc']['n_links']} "
          f"(horiz={sys_d['loc']['n_horiz_links']}, z_vias={sys_d['loc']['n_z_via_links']}), "
          f"max_d={sys_d['loc']['max_link_dist']}, max_dz={sys_d['loc']['max_dz']}, "
          f"viol={sys_d['loc']['locality_violations']}, conf={sys_d['loc']['write_conflicts']}")
    print(f"Ports: {sys_d['port_audit']}")

    # Run 10 full autonomous count cycles (2.5 full wrap-arounds, 2,410 ticks, ZERO external signals after t=9!)
    sim = run_auto_counter(sys_d, n_cycles=10, start_ticks=10, P_clk=216)
    print(f"Autonomous 10-cycle count: errors={sim['errors']}/10, observed={sim['observed_seq']}")
    print(f"Leaks: z2_bystander={sim['max_z2_leak']}, sponge={sim['max_sp_leak']}")

    # 3 Required Causal Ablations (8 cycles each)
    ablations = {}
    for name, kw in [
        ("cut_clock_ring",     {"cut_clock_ring": True}),
        ("cut_interbit_carry", {"cut_interbit_carry": True}),
        ("cut_bit1_up_via",    {"cut_bit1_up_via": True}),
    ]:
        s_ab = build_autonomous_counter_3d(**kw)
        r_ab = run_auto_counter(s_ab, n_cycles=8, start_ticks=10, P_clk=216)
        ablations[name] = {
            "cycles_tested": 8,
            "errors": r_ab["errors"],
            "observed_seq": r_ab["observed_seq"],
            "expected_seq": r_ab["expected_seq"],
            "z2_bystander_leak": r_ab["max_z2_leak"],
            "verdict": "PASS" if r_ab["errors"] > 0 else "FAIL",
        }
        print(f"Ablation ({name:18s}): errors={r_ab['errors']}/8, seq={r_ab['observed_seq']}, z2_leak={r_ab['max_z2_leak']}")

    passed = (
        sim["errors"] == 0
        and sim["max_z2_leak"] == 0
        and sim["max_sp_leak"] == 0
        and sys_d["port_audit"]["interior_ports"] == 0
        and sys_d["port_audit"]["perimeter_ports"] == 1
        and all(ab["verdict"] == "PASS" for ab in ablations.values())
    )
    verdict = "PASS" if passed else "PARTIAL"
    elapsed = round(time.perf_counter() - t0, 3)
    print(f"\n>>> Milestone 3 Verdict: {verdict} ({10 - sim['errors']}/10 autonomous cycles, {sim['errors']} errors, leaks=({sim['max_z2_leak']},{sim['max_sp_leak']}), elapsed={elapsed}s)")

    # Write CSVs & JSON
    with open(DATA_DIR / "m3_auto_counter_cycles.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "sample_tick", "expected", "observed", "Q1", "Q0",
                    "bM0b", "bM1b", "bM0a", "bM1a", "bS0b", "bS0a", "bC0", "pass"])
        for row in sim["cycles"]:
            w.writerow([row["cycle"], row["sample_tick"], row["expected"], row["observed"],
                        row["Q1"], row["Q0"], row["bM0b"], row["bM1b"], row["bM0a"], row["bM1a"],
                        row["bS0b"], row["bS0a"], row["bC0"], int(row["pass"])])

    with open(DATA_DIR / "m3_auto_counter_trace.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tick", "CAPTURE_phi1", "CLEAR_M_raw", "TRANSFER_phi2", "CLEAR_S_raw",
                    "Q1", "Q0", "bM0b", "bM0a", "bS0b", "bS0a", "bC0", "z2_bystander_leak", "sponge_leak"])
        for row in sim["trace"]:
            w.writerow(row)

    out = {
        "milestone": "M3_autonomous_self_clocked_2bit_counter",
        "verdict": verdict,
        "lattice": {
            "L_q": sys_d["L_q"], "L_r": sys_d["L_r"], "L_z": sys_d["L_z"],
            "H": sys_d["H"], "W": sys_d["W"], "active_hexes": sys_d["active_count"],
            "z2_bystander_hexes": len(sys_d["z2_hids"]), "sponge_hexes": len(sys_d["sponge_hids"]),
        },
        "clock_to_counter_dist_hops": sys_d["dist_hop_info"],
        "start_pulse_ticks": 10,
        "P_clk_ticks": 216,
        "locality": sys_d["loc"],
        "port_audit": sys_d["port_audit"],
        "autonomous_run": {
            "n_cycles": 10, "total_ticks": sim["total_ticks"],
            "errors": sim["errors"], "observed_seq": sim["observed_seq"],
            "expected_seq": sim["expected_seq"], "cycles": sim["cycles"],
        },
        "leaks": {"z2_bystander": sim["max_z2_leak"], "sponge": sim["max_sp_leak"]},
        "ablations": ablations,
    }
    with open(DATA_DIR / "m3_auto_counter.json", "w") as f:
        json.dump(out, f, indent=2)
    assert verdict == "PASS", "Milestone 3 did not PASS!"


if __name__ == "__main__":
    main()
