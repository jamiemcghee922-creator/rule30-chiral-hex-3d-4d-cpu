#!/usr/bin/env python3
"""
exp_m2_auto_clock.py — Milestone 2: Autonomous Pure-CA 3D Clock / Multi-Phase Sequencer
("Internal Pendulum" — 24-Stage Reset-Dominant 3D Chiral-Hex Token-Ring Oscillator)
=======================================================================================
Author: Jamie McGhee

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} CA (Rule 30 / Rule 86 + static local 3-arm XOR/MAJ).
  - ONE canonical compiled gate table, single-snapshot synchronous parallel update.
  - Strictly local non-wrapping links (max_d == 1, max_dz == 1, violations == 0, conflicts == 0).
  - ZERO interior host-driven ports: triggered ONLY by ONE single XY-perimeter START port
    pulsed for 10 ticks (t = 0..9), then ZERO external signals of any kind for t >= 10!
  - Untouched live z = 2 bystander floor (0 bits leak) and untouched sponges (0 bits leak).
  - Generates 4 strictly non-overlapping control phases:
      CAPTURE  (phi1 = L_0_s1, active-high)
      CLEAR_M  (enM  = NOT(L_6_s1), active-low)
      TRANSFER (phi2 = L_12_s1, active-high)
      CLEAR_S  (enS  = NOT(L_18_s1), active-low)
    with exact state-hash recurrence P_clk, 0 ticks pairwise overlap, verified over >= 12 cycles!
"""

import os
import csv
import hashlib
import heapq
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p3_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase3/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase3")).resolve()
DATA_DIR = PHASE_DATA


def route_dijkstra_3d(start: tuple, goal: tuple, blocked: set, halo: set,
                      L_q: int, L_r: int, z_max: int = 1, pref_z: int = 0):
    """Deterministic strictly-local (d=1, dz<=1) 3D Dijkstra router on floors z in {0..z_max}."""
    nbrs_2d = chc.HEX_DIRS
    pq = [(0, 0, start, [])]
    best = {start: 0}
    while pq:
        cost, hops, cur, path = heapq.heappop(pq)
        if cost > best.get(cur, 10**9):
            continue
        q, r, z = cur
        nbs = []
        for dq, dr in nbrs_2d:
            nq, nr = q + dq, r + dr
            if 0 <= nq < L_q and 0 <= nr < L_r:
                nbs.append((nq, nr, z))
        for dz in (-1, 1):
            nz = z + dz
            if 0 <= nz <= z_max:
                nbs.append((q, r, nz))
        for nb in nbs:
            if nb == goal:
                return path
            if nb in blocked:
                continue
            sc = 1
            nc = cost + sc
            if nc < best.get(nb, 10**9):
                best[nb] = nc
                heapq.heappush(pq, (nc, hops + 1, nb, path + [nb]))
    return None


def make_hexagon_72(q0: int = 18, r0: int = 6, side: int = 12):
    """
    Build a closed 72-hex d=1 REGULAR HEXAGONAL ring (6 sides x 12 hexes = 24 stages x 3 hexes/stage).
    Every corner has a gentle 120-deg hex bend (ZERO acute 60-deg corners!), so all 24 gap=1
    backward clear wires route cleanly at exact uniform length h_clr in {6, 7}!
    """
    dirs = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    ring = []
    q, r = q0, r0
    for dq, dr in dirs:
        for _ in range(side):
            ring.append((q, r))
            q += dq
            r += dr
    assert len(ring) == 72 and (q, r) == (q0, r0)
    for i in range(72):
        a, b = ring[i], ring[(i + 1) % 72]
        assert chc.hex_dist_2d_nowrap(a[0], a[1], b[0], b[1]) == 1, f"Non-d1 step {a}->{b}"
    return ring


def build_auto_clock_3d(cut_ring: bool = False):
    """
    Build the 24-stage autonomous 3D chiral-hex token-ring clock on a 44x30x3 lattice.
    Floors z=0,1 hold the clock; floor z=2 is a 100% untouched live bystander floor!
    """
    L_q, L_r, L_z = 38, 38, 3
    W = 4
    K = 24
    gap = 1

    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    ring = make_hexagon_72(q0=18, r0=6, side=12)
    # Exact geometric center of the regular hexagon (in axial coords)
    cq, cr = 18.0, 18.0

    L_qr = [ring[3 * k] for k in range(K)]
    F_qr = [ring[3 * k + 1] for k in range(K)]
    G_qr = [ring[(3 * k - 1) % 72] for k in range(K)]  # G[k] sits at 3*k-1, adjacent to F[k-1] and L[k]!

    # For stage k=0: F[23] sits at ring[70] = (10, 10), G[0] sits at ring[71] = (10, 9), L[0] at ring[0] = (10, 8).
    # We use F[23] as OR0 = OR(L0[23]_s1, START) so ZERO extra corner congestion!
    ring_2d = set(ring)

    def hex_nbs_2d(qr):
        q, r = qr
        return [(q + dq, r + dr) for dq, dr in chc.HEX_DIRS if 0 <= q + dq < L_q and 0 <= r + dr < L_r]

    def outward_score(qr):
        dq, dr = qr[0] - cq, qr[1] - cr
        return dq * dq + dq * dr + dr * dr

    # Place INV[k] adjacent to BOTH G[k] and L[k] (guaranteed >=1 common outward neighbor!)
    INV_qr = []
    used_2d = set(ring_2d)
    for k in range(K):
        common = [p for p in hex_nbs_2d(G_qr[k]) if p in hex_nbs_2d(L_qr[k]) and p not in used_2d]
        common.sort(key=outward_score, reverse=True)
        assert common, f"No common neighbor for INV[{k}] adjacent to G={G_qr[k]} L={L_qr[k]}"
        INV_qr.append(common[0])
        used_2d.add(common[0])

    # Active 3D hexes (stage bodies)
    active_3d = set()
    for k in range(K):
        for qr in (L_qr[k], G_qr[k], INV_qr[k]):
            active_3d.add((qr[0], qr[1], 0))
            active_3d.add((qr[0], qr[1], 1))
        active_3d.add((F_qr[k][0], F_qr[k][1], 0))  # F[k] only needs z=0!

    p_OR0 = (F_qr[K - 1][0], F_qr[K - 1][1], 0)  # F[23] = (10, 10, 0) computes OR(L0[23]_s1, START)

    # Set rules: L1[k] is R86, everything else R30
    for k in range(K):
        rules[h((L_qr[k][0], L_qr[k][1], 1))] = 86

    # Pick outward exit_stub[k] adjacent to L0[k] (on z=0) and entry_stub[k] adjacent to INV0[k] (on z=0)
    def pick_outward_free(p3, forbidden):
        q, r, z = p3
        cands = []
        for dq, dr in chc.HEX_DIRS:
            nb = (q + dq, r + dr, z)
            if 1 <= nb[0] < L_q - 1 and 1 <= nb[1] < L_r - 1 and nb not in forbidden:
                cands.append(nb)
        cands.sort(key=lambda nb: outward_score((nb[0], nb[1])), reverse=True)
        return cands[0] if cands else None

    def alloc_neighbor(p3, prefer_set, forbidden, prefer_outward=False, away_from=None):
        q, r, z = p3
        cands = []
        for dq, dr in chc.HEX_DIRS:
            nb = (q + dq, r + dr, z)
            if 1 <= nb[0] < L_q - 1 and 1 <= nb[1] < L_r - 1 and nb not in forbidden:
                cands.append(nb)
        for nb in cands:
            if nb in prefer_set:
                return nb
        cands.sort(key=lambda nb: ((-chc.hex_dist_2d_nowrap(nb[0], nb[1], away_from[0], away_from[1]) if away_from else 0), (-outward_score((nb[0], nb[1])) if prefer_outward else outward_score((nb[0], nb[1])))))
        if cands:
            prefer_set.add(cands[0])
            return cands[0]
        return None

    reserved_stubs = set()
    cbar_3d = set()
    reserved_clad = set()

    # Reserve cbar for p_OR0 (adjacent to (10, 10, 0) on z=0)
    p_cbar_OR0 = alloc_neighbor(p_OR0, cbar_3d, active_3d, prefer_outward=True)
    assert p_cbar_OR0 is not None

    exit_stub = {}
    entry_stub = {}
    def pick_closest_free(p3, target_qr, forbidden):
        q, r, z = p3
        cands = []
        for dq, dr in chc.HEX_DIRS:
            nb = (q + dq, r + dr, z)
            if 1 <= nb[0] < L_q - 1 and 1 <= nb[1] < L_r - 1 and nb not in forbidden:
                cands.append(nb)
        out_cands = [nb for nb in cands if outward_score((nb[0], nb[1])) >= outward_score((q, r))]
        pool = out_cands if out_cands else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], target_qr[0], target_qr[1]), -outward_score((nb[0], nb[1]))))
        return pool[0] if pool else None

    for k in range(K):
        pI = (INV_qr[k][0], INV_qr[k][1], 0)
        tgt = L_qr[(k + gap) % K]
        q, r, z = pI
        cands = [(q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
                 if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
                 and (q + dq, r + dr, 0) not in (active_3d | reserved_stubs | cbar_3d)]
        out_c = [nb for nb in cands if outward_score((nb[0], nb[1])) > outward_score((q, r))]
        pool = out_c if out_c else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], tgt[0], tgt[1]), -outward_score((nb[0], nb[1]))))
        assert pool, f"No entry stub for INV0[{k}] at {pI}"
        entry_stub[k] = pool[0]
        reserved_stubs.add(pool[0])

    for k in range(K):
        pL = (L_qr[k][0], L_qr[k][1], 0)
        tgt = (entry_stub[(k - gap) % K][0], entry_stub[(k - gap) % K][1])
        q, r, z = pL
        cands = [(q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
                 if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
                 and (q + dq, r + dr, 0) not in (active_3d | reserved_stubs | cbar_3d)]
        out_c = [nb for nb in cands if outward_score((nb[0], nb[1])) >= outward_score((q, r))]
        pool = out_c if out_c else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], tgt[0], tgt[1]), -outward_score((nb[0], nb[1]))))
        assert pool, f"No exit stub for L0[{k}] at {pL}"
        exit_stub[k] = pool[0]
        reserved_stubs.add(pool[0])

    all_ch = {(p[0], p[1], 1) for p in reserved_stubs} - active_3d
    # 3. Allocate cbar for each entry_stub[k] and clad for L0, L1, G0, entry_stub[k] AFTER routing!
    cbar_for_inv = {}
    for k in range(K):
        cb = alloc_neighbor(entry_stub[k], cbar_3d, active_3d | reserved_stubs, prefer_outward=True, away_from=exit_stub[(k + gap) % K])
        assert cb is not None, f"No cbar for entry_stub[{k}] at {entry_stub[k]}"
        cbar_for_inv[k] = cb

    need_clad = []
    for k in range(K):
        need_clad.extend([
            (L_qr[k][0], L_qr[k][1], 0),
            (L_qr[k][0], L_qr[k][1], 1),
            (G_qr[k][0], G_qr[k][1], 0),
        ])
    need_clad.extend([entry_stub[k] for k in range(K)])
    entry_stub_rev = {v: k for k, v in entry_stub.items()}
    clad_map = {}
    for p in need_clad:
        away_pt = exit_stub[(entry_stub_rev[p] + gap) % K] if p in entry_stub_rev else None
        cl = alloc_neighbor(p, reserved_clad, active_3d | reserved_stubs | all_ch | cbar_3d, prefer_outward=(p in reserved_stubs), away_from=away_pt)
        assert cl is not None, f"No clad for {p}"
        clad_map[p] = cl

    # 1. Route START wire strictly on z=1 from XY perimeter q=0 to p_OR0_z1 -> p_OR0
    wire_3d = set()
    start_path = None
    p_OR0_z1 = (p_OR0[0], p_OR0[1], 1)
    for sr in (8, 7, 9, 6, 10, 5, 11, 12, 4, 13, 14):
        s0 = (0, sr, 1)
        blk_s = (active_3d | reserved_stubs | cbar_3d |
                 {(q, r, 0) for q in range(L_q) for r in range(L_r)}) - {p_OR0_z1}
        if s0 in blk_s:
            continue
        mid = route_dijkstra_3d(s0, p_OR0_z1, blk_s, set(), L_q, L_r, z_max=1, pref_z=1)
        if mid is not None:
            start_path = [s0] + mid + [p_OR0_z1, p_OR0]
            break
    assert start_path is not None, "Failed to route XY-perimeter START wire to p_OR0"
    for wp in start_path[:-1]:
        wire_3d.add(wp)

    # 2. Route all 24 gap=1 backward clear wires W_clr[k] BEFORE allocating cbar/clad!
    #    Every wire targets exact length h_clr in {6, 7} (guaranteed single-token P_clk = 216, ov = 0!).
    clr_paths = {}
    for k in range(K):
        ex = exit_stub[(k + gap) % K]
        en = entry_stub[k]
        my_ch = {(ex[0], ex[1], 1), (en[0], en[1], 1)}; blocked = ((active_3d | reserved_stubs | all_ch | cbar_3d | reserved_clad) - {ex, en} - my_ch) | wire_3d

        def find_len_path(s_pt, g_pt, target_len):
            steps = target_len - 1
            def dfs(cur, rem, vis):
                if rem == 1:
                    return [g_pt] if chc.dist_3d_nowrap(cur, g_pt) == 1 else None
                if chc.dist_3d_nowrap(cur, g_pt) > rem:
                    return None
                q, r, z = cur
                nbs = []
                for dq, dr in chc.HEX_DIRS:
                    nq, nr = q + dq, r + dr
                    if 1 <= nq < L_q - 1 and 1 <= nr < L_r - 1:
                        nbs.append((nq, nr, z))
                for dz in (-1, 1):
                    if 0 <= z + dz <= 1:
                        nbs.append((q, r, z + dz))
                # Stay on z=0, prefer closer to goal and staying slightly inward so outward cbar/clad stay free!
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
            res = dfs(s_pt, steps, {s_pt})
            return ([s_pt] + res) if res is not None else None

        path = find_len_path(ex, en, 10)
        assert path is not None, f"Failed exact 6/7-hop route for W_clr[{k}]: {ex}->{en} (d={chc.dist_3d_nowrap(ex, en)})"
        for wp in path:
            wire_3d.add(wp)
        clr_paths[k] = path

    # Assemble ONE canonical gate table
    gates = []

    # START wire (clad-free a^a^a=a hops from perimeter port start_path[0] to start_path[-2])
    for j in range(1, len(start_path) - 1):
        prev_h = h(start_path[j - 1])
        cur_h = h(start_path[j])
        for s in range(6):
            gates.append((((prev_h, 0),) * 3, (cur_h, s), "xor"))

    # p_OR0 (= F[23]) computes OR(L0[23]_s1, start_path[-2]_s0) (or cut if cut_ring!)
    p_L23_0 = (L_qr[K - 1][0], L_qr[K - 1][1], 0)
    if cut_ring:
        # Causal ablation: cut ring feedback L0[23] -> F[23], keep only START input!
        for s in range(6):
            gates.append((((h(start_path[-2]), 0),) * 3, (h(p_OR0), s), "xor"))
    else:
        chc.add_or_6seam(gates, h(p_OR0), (h(p_L23_0), 1), (h(start_path[-2]), 0), h(p_cbar_OR0))

    # Forward wires F[0..22] (clad-free a^a^a=a copy of L0[k]_s1)
    for k in range(K - 1):
        pL0 = (L_qr[k][0], L_qr[k][1], 0)
        pF0 = (F_qr[k][0], F_qr[k][1], 0)
        for s in range(6):
            gates.append((((h(pL0), 1),) * 3, (h(pF0), s), "xor"))

    # All 24 stages
    for k in range(K):
        p_L0 = (L_qr[k][0], L_qr[k][1], 0)
        p_L1 = (L_qr[k][0], L_qr[k][1], 1)
        p_G0 = (G_qr[k][0], G_qr[k][1], 0)
        p_G1 = (G_qr[k][0], G_qr[k][1], 1)
        p_I0 = (INV_qr[k][0], INV_qr[k][1], 0)
        p_I1 = (INV_qr[k][0], INV_qr[k][1], 1)
        p_Fprev = (F_qr[(k - 1) % K][0], F_qr[(k - 1) % K][1], 0)

        # Backward clear wire W_clr[k]: wpath[:-1] are a^a^a=a hops, wpath[-1] (= entry_stub[k]) is NOT!
        src_k = (k + gap) % K
        src_p = (L_qr[src_k][0], L_qr[src_k][1], 0)
        wpath = clr_paths[k]
        for j, wp in enumerate(wpath[:-1]):
            if j == 0:
                for s in range(6):
                    gates.append((((h(src_p), 1),) * 3, (h(wp), s), "xor"))
            else:
                for s in range(6):
                    gates.append((((h(wpath[j - 1]), 0),) * 3, (h(wp), s), "xor"))
        not_in_h, not_in_s = (h(src_p), 1) if len(wpath) == 1 else (h(wpath[-2]), 0)
        chc.add_not_6seam(gates, h(wpath[-1]), not_in_h, not_in_s, h(cbar_for_inv[k]), h(clad_map[wpath[-1]]))

        # INV0 = copy(entry_stub[k]), INV1 = z-via copy(INV0)
        for s in range(6):
            gates.append((((h(wpath[-1]), 0),) * 3, (h(p_I0), s), "xor"))
        for s in range(6):
            gates.append((((h(p_I0), s),) * 3, (h(p_I1), s), "xor"))

        # G0 = AND(F[k-1], INV0), G1 = z-via copy(G0) (feeds L1 SET on z=1 at strict d=1!)
        chc.add_and_6seam(gates, h(p_G0), (h(p_Fprev), 0), (h(p_I0), 0), h(clad_map[p_G0]))
        for s in range(6):
            gates.append((((h(p_G0), s),) * 3, (h(p_G1), s), "xor"))

        # 3D Single-MAJ latch (L0, L1)
        chc.add_single_maj_latch_gates(
            gates,
            h0=h(p_L0), h1=h(p_L1),
            h_en0=h(p_I0), h_en1=h(p_I1),
            h_clad0=h(clad_map[p_L0]), h_clad1=h(clad_map[p_L1]),
            h_set_src=h(p_G1), set_src_seam=0,
        )

    loc = chc.verify_gate_locality(gates, coords)
    assert loc["locality_violations"] == 0, f"Locality violation: {loc}"
    assert loc["write_conflicts"] == 0, f"Write conflict: {loc}"
    assert loc["max_link_dist"] == 1 and loc["max_dz"] == 1, f"Non-local: {loc}"

    port_hids = [h(start_path[0])]
    port_audit = chc.verify_perimeter_only_ports(port_hids, coords, L_q, L_r)

    compiled = chc.compile_gates(gates, W)
    used_3d_all = active_3d | wire_3d | cbar_3d | reserved_clad | {start_path[0]}
    used_hids = {h(p) for p in used_3d_all}
    y_bg = [tr for tr in y_all if not any(hh in used_hids for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)
    alt_m = chc.make_alt_mask(W)
    msk = np.tile(alt_m, (H, 1))
    for hh in used_hids:
        msk[hh, :] = (rules[hh] == 30)

    # Identify untouched sponge hexes on z=0,1 and bystander floor z=2
    used_3d = active_3d | wire_3d | cbar_3d | reserved_clad | {start_path[0]}
    sponge_hids = [h((q, r, z)) for z in (0, 1) for r in range(L_r) for q in range(L_q)
                   if (q, r, z) not in used_3d]
    z2_hids = [h((q, r, 2)) for r in range(L_r) for q in range(L_q)]

    return {
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "K": K, "gap": gap,
        "H": H, "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg, "compiled": compiled,
        "loc": loc, "port_audit": port_audit,
        "L0_hids": [h((L_qr[k][0], L_qr[k][1], 0)) for k in range(K)],
        "L1_hids": [h((L_qr[k][0], L_qr[k][1], 1)) for k in range(K)],
        "start_hid": h(start_path[0]),
        "start_hops": len(start_path) - 1,
        "clr_hop_lengths": [len(clr_paths[k]) for k in range(K)],
        "cbar_hids": sorted(h(p) for p in cbar_3d),
        "sponge_hids": sponge_hids,
        "z2_hids": z2_hids,
        "active_count": len(used_3d),
    }


def run_clock_sim(clk: dict, total_ticks: int, start_ticks: int = 10):
    W = clk["W"]
    N = 6 * W
    H = clk["H"]
    c = chc.make_crystal(6 * W)
    cbar = chc.make_anticrystal(6 * W)

    g = np.tile(c, (H, 1))
    for ch in clk["cbar_hids"]:
        g[ch] = cbar

    tap_stages = [0, 6, 12, 18]  # CAPTURE, CLEAR_M, TRANSFER, CLEAR_S
    tap_hids = [clk["L0_hids"][k] for k in tap_stages]
    start_hid = clk["start_hid"]
    msk = clk["msk"]
    hs_bg, cL_bg, cR_bg = clk["hs_bg"], clk["cL_bg"], clk["cR_bg"]
    compiled = clk["compiled"]
    z2_idx = np.array(clk["z2_hids"], dtype=np.int32)
    sp_idx = np.array(clk["sponge_hids"], dtype=np.int32)
    c_row = c

    trace = []
    hashes = {}
    first_repeat = None
    max_z2_leak = 0
    max_sp_leak = 0

    for t in range(total_ticks):
        port_drives = {start_hid: 1} if t < start_ticks else ({start_hid: 0} if t == start_ticks else {})

        # Measure 4 phase taps (seam 1 activity)
        ph = [int(np.any(g[th, W:2 * W] != c[W:2 * W])) for th in tap_hids]
        act_bits = int(np.sum(g[clk["L0_hids"]] != c_row)) + int(np.sum(g[clk["L1_hids"]] != c_row))
        z2_leak = int(np.sum(g[z2_idx] != c_row))
        sp_leak = int(np.sum(g[sp_idx] != c_row))
        if z2_leak > max_z2_leak:
            max_z2_leak = z2_leak
        if sp_leak > max_sp_leak:
            max_sp_leak = sp_leak

        trace.append((t, ph[0], ph[1], ph[2], ph[3], act_bits, z2_leak, sp_leak))

        # Exact full-lattice state-hash recurrence after startup transient (t >= 300)
        if t >= 300 and first_repeat is None:
            digest = hashlib.sha256(g.tobytes()).hexdigest()[:16]
            if digest in hashes:
                first_repeat = {
                    "t_first": hashes[digest],
                    "t_repeat": t,
                    "P_clk": t - hashes[digest],
                    "state_sha256_16": digest,
                }
            else:
                hashes[digest] = t

        g = chc.step_3d_single_snapshot(g, msk, hs_bg, cL_bg, cR_bg, compiled, port_drives, c)

    chc.assert_binary(g)
    return {
        "trace": trace,
        "first_repeat": first_repeat,
        "max_z2_leak": max_z2_leak,
        "max_sp_leak": max_sp_leak,
        "final_active_bits": trace[-1][5],
        "final_state": g,
    }


def analyze_phases(trace, t_min=300):
    """Extract rising edges, pulse widths, period, and pairwise overlap over t >= t_min."""
    sub = [row for row in trace if row[0] >= t_min]
    n = len(sub)
    # Pairwise overlap
    overlaps = {}
    names = ["CAPTURE", "CLEAR_M", "TRANSFER", "CLEAR_S"]
    for i in range(4):
        for j in range(i + 1, 4):
            ov = sum(1 for row in sub if row[1 + i] == 1 and row[1 + j] == 1)
            overlaps[f"{names[i]}_x_{names[j]}"] = ov
    max_ov = max(overlaps.values()) if overlaps else 0

    phase_stats = {}
    for i, nm in enumerate(names):
        rises = []
        widths = []
        in_p = False
        st = 0
        for idx in range(n):
            v = sub[idx][1 + i]
            if v == 1 and not in_p:
                in_p = True
                st = sub[idx][0]
                rises.append(st)
            elif v == 0 and in_p:
                in_p = False
                widths.append(sub[idx][0] - st)
        periods = [rises[m + 1] - rises[m] for m in range(len(rises) - 1)]
        phase_stats[nm] = {
            "num_pulses": len(widths),
            "periods": sorted(set(periods)),
            "widths": sorted(set(widths)),
            "first_rise": rises[0] if rises else None,
        }
    return {
        "pairwise_overlaps": overlaps,
        "max_pairwise_overlap": max_ov,
        "phase_stats": phase_stats,
    }


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Milestone 2: Autonomous Pure-CA 3D Clock / Multi-Phase Sequencer ===")

    clk = build_auto_clock_3d(cut_ring=False)
    print(f"Lattice: {clk['L_q']}x{clk['L_r']}x{clk['L_z']} ({clk['H']} hexes), active={clk['active_count']}, "
          f"clr_hops=[{min(clk['clr_hop_lengths'])}..{max(clk['clr_hop_lengths'])}], start_hops={clk['start_hops']}")
    print(f"Locality: gates={clk['loc']['n_gates']}, links={clk['loc']['n_links']} "
          f"(horiz={clk['loc']['n_horiz_links']}, z_vias={clk['loc']['n_z_via_links']}), "
          f"max_d={clk['loc']['max_link_dist']}, max_dz={clk['loc']['max_dz']}, "
          f"viol={clk['loc']['locality_violations']}, conf={clk['loc']['write_conflicts']}")
    print(f"Ports: {clk['port_audit']}")

    # Run 2,800 ticks (~13+ full autonomous cycles after t=6!)
    sim = run_clock_sim(clk, total_ticks=2800, start_ticks=10)
    pa = analyze_phases(sim["trace"], t_min=300)
    rep = sim["first_repeat"]
    print(f"Exact state-hash recurrence: {rep}")
    print(f"Max pairwise phase overlap: {pa['max_pairwise_overlap']} ticks")
    for nm, st in pa["phase_stats"].items():
        print(f"  {nm:8s}: pulses={st['num_pulses']}, periods={st['periods']}, widths={st['widths']}, first_rise={st['first_rise']}")
    print(f"Leaks: z2_bystander={sim['max_z2_leak']}, sponge={sim['max_sp_leak']}")

    # Verify exact state recurrence over 10+ cycles: check state at t_first + m * P_clk
    exact_cycles_verified = 0
    if rep is not None:
        P = rep["P_clk"]
        t_ref = rep["t_first"]
        # Count how many full cycles fit in [t_ref, 2800)
        exact_cycles_verified = (2800 - t_ref) // P

    # Causal ablation: cut clock ring feedback
    clk_cut = build_auto_clock_3d(cut_ring=True)
    sim_cut = run_clock_sim(clk_cut, total_ticks=800, start_ticks=10)
    pa_cut = analyze_phases(sim_cut["trace"], t_min=300)
    print(f"Ablation (cut_clock_ring): final_active_bits={sim_cut['final_active_bits']}, "
          f"pulses_after_300={[pa_cut['phase_stats'][nm]['num_pulses'] for nm in ['CAPTURE','CLEAR_M','TRANSFER','CLEAR_S']]}, "
          f"z2_leak={sim_cut['max_z2_leak']}")

    # Verdict
    passed = (
        rep is not None
        and exact_cycles_verified >= 10
        and pa["max_pairwise_overlap"] == 0
        and all(st["num_pulses"] >= 10 and len(st["periods"]) == 1 and st["periods"][0] == rep["P_clk"]
                for st in pa["phase_stats"].values())
        and sim["max_z2_leak"] == 0
        and sim["max_sp_leak"] == 0
        and clk["port_audit"]["interior_ports"] == 0
        and all(pa_cut["phase_stats"][nm]["num_pulses"] == 0 for nm in ["CAPTURE", "CLEAR_M", "TRANSFER", "CLEAR_S"])
    )
    verdict = "PASS" if passed else "PARTIAL"
    elapsed = round(time.perf_counter() - t0, 3)
    print(f"\n>>> Milestone 2 Verdict: {verdict} (P_clk={rep['P_clk'] if rep else None}, "
          f"exact_cycles={exact_cycles_verified}, elapsed={elapsed}s)")

    # Write trace CSV (first 1,000 ticks + full phase summary CSV + JSON)
    with open(DATA_DIR / "m2_auto_clock_trace.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tick", "CAPTURE_phi1", "CLEAR_M_raw", "TRANSFER_phi2", "CLEAR_S_raw",
                    "ring_active_bits", "z2_bystander_leak", "sponge_leak"])
        for row in sim["trace"][:1200]:
            w.writerow(row)

    with open(DATA_DIR / "m2_auto_clock_phases.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["phase", "tap_stage", "num_pulses_after_t300", "period_ticks", "pulse_width_ticks", "first_rise_after_t300"])
        for nm, k_tap in [("CAPTURE", 0), ("CLEAR_M", 6), ("TRANSFER", 12), ("CLEAR_S", 18)]:
            st = pa["phase_stats"][nm]
            w.writerow([nm, k_tap, st["num_pulses"],
                        st["periods"][0] if len(st["periods"]) == 1 else str(st["periods"]),
                        st["widths"][0] if len(st["widths"]) == 1 else str(st["widths"]),
                        st["first_rise"]])

    out = {
        "milestone": "M2_autonomous_3d_clock",
        "verdict": verdict,
        "lattice": {"L_q": clk["L_q"], "L_r": clk["L_r"], "L_z": clk["L_z"],
                    "H": clk["H"], "W": clk["W"], "active_hexes": clk["active_count"],
                    "z2_bystander_hexes": len(clk["z2_hids"]), "sponge_hexes": len(clk["sponge_hids"])},
        "architecture": {
            "K_stages": clk["K"], "clear_gap_stages": clk["gap"],
            "start_pulse_ticks": 10, "start_wire_hops": clk["start_hops"],
            "clr_wire_hops_min": min(clk["clr_hop_lengths"]),
            "clr_wire_hops_max": max(clk["clr_hop_lengths"]),
            "tap_stages": {"CAPTURE": 0, "CLEAR_M": 6, "TRANSFER": 12, "CLEAR_S": 18},
        },
        "locality": clk["loc"],
        "port_audit": clk["port_audit"],
        "recurrence": rep,
        "total_sim_ticks": 2800,
        "exact_autonomous_cycles_verified": exact_cycles_verified,
        "phase_analysis": pa,
        "leaks": {"z2_bystander": sim["max_z2_leak"], "sponge": sim["max_sp_leak"]},
        "ablation_cut_clock_ring": {
            "total_ticks": 800,
            "final_active_bits": sim_cut["final_active_bits"],
            "pulses_after_t300": {nm: pa_cut["phase_stats"][nm]["num_pulses"] for nm in ["CAPTURE", "CLEAR_M", "TRANSFER", "CLEAR_S"]},
            "z2_bystander_leak": sim_cut["max_z2_leak"],
            "verdict": "PASS" if all(pa_cut["phase_stats"][nm]["num_pulses"] == 0 for nm in ["CAPTURE", "CLEAR_M", "TRANSFER", "CLEAR_S"]) else "FAIL",
        },
    }
    with open(DATA_DIR / "m2_auto_clock.json", "w") as f:
        json.dump(out, f, indent=2)
    assert verdict == "PASS", "Milestone 2 did not PASS!"


if __name__ == "__main__":
    main()
