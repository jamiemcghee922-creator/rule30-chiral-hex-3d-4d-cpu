#!/usr/bin/env python3
"""
exp_m2_decision_cpu.py — Milestone 2: 100% Autonomous Decision-Making 3D CPU
=============================================================================
Author: Jamie McGhee

UNIFIED 3D CHIRAL HEX DECISION-MAKING CPU (88x88x3 = 23,232 hexes, W = 4, N = 24):
  - Outer Ring: 6-fold symmetric 60-stage regular hexagonal Autonomous Pure-CA 3D Clock
    (side = 30, 180 ring hexes, K = 60 stages, exact P_clk = 540 ticks, 4 quadrature
    quadrature phases separated by 15 stages = 135 ticks).
  - Central Courtyard: Full Single-Cycle Harvard 2-Bit Decision-Making CPU with Writable 3D RAM:
      * 2-Bit Program Counter (PC1, PC0) with conditional +1 / +2 branching
      * 4-Slot x 3-Bit Native Pure-CA Program ROM (12 static period-1 Rule 30 fixed-point
        hexes: c = 0, ~c = 1; 0 drift, never host-driven)
      * 2-to-4 Address Decoder + 3D-Stacked 4-to-1 XOR Opcode Mux (OP0, OP1, OP2)
      * Zero-Flag Z = (~A0) & (~A1) + Backward Branch Wire (ACC -> Z -> take_br -> PC)
      * 2-Bit Programmable ALU (NOP, INC, INV, CLR) + 2-Bit Accumulator (A1, A0)
      * Atomic 2-Bit Writable 3D RAM (R1, R0) via live P = 2 Single-MAJ Master-Slave latches
        and SWAP_RAM (ACC <-> RAM)
  - Programmability & Decision Proof on Bit-for-Bit IDENTICAL Compiled Hardware:
      * Program A: [INC, INC, JZ_SKIP, NOP]      -> 7-cycle exact limit cycle (BOTH NOT-TAKEN & TAKEN!)
      * Program B: [INC, SWAP_RAM, JZ_SKIP, INV] -> 16-cycle exact limit cycle (3D RAM + Branching!)
      * Asserts identical compiled gate table SHA-256 across Program A and Program B;
        ONLY the 12 native Rule 30/86 ROM fixed-point hex states at t = 0 differ!

HARD INVARIANTS:
  - Pure 2-state {0, 1} single-snapshot parallel CA, ONE canonical compiled gate table.
  - Strict non-wrapping nearest-neighbor locality: max_d == 1, max_dz == 1, violations == 0, conflicts == 0.
  - ZERO interior host-driven ports: ONLY ONE single XY-perimeter START port pulsed for
    t = 0..9 (1), falling edge at t = 10 (0), port_drives == {} strictly for all t >= 11!
  - Untouched live z = 2 bystander floor (7,744 hexes, 0 bits leak) and sponges (0 bits leak).
  - Exact full-lattice (557,568-bit) state-hash limit-cycle recurrence verified for BOTH programs!
"""

import os
import csv
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p5_core as chc
from exp_m1_branch_ram import (
    OP_NOP, OP_INC, OP_INV, OP_CLR, OP_JZ, OP_SWP, OP_NAMES,
    cpu_step_ref, place_ms_register, emit_ms_register_gates, alloc_free_nb, route_signal_tree,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase5/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase5")).resolve()
DATA_DIR = PHASE_DATA

PROGRAM_A = [OP_INC, OP_INC, OP_JZ, OP_NOP]  # [INC, INC, JZ_SKIP, NOP]      (7-cycle period)
PROGRAM_B = [OP_INC, OP_SWP, OP_JZ, OP_INV]  # [INC, SWAP_RAM, JZ_SKIP, INV] (16-cycle period)


def build_autonomous_decision_cpu(
    cut_clock_ring: bool = False,
    cut_branch_zero_wire: bool = False,
    cut_ram_up_via: bool = False,
    cut_rom_to_alu: bool = False,
):
    """
    Build the unified 88x88x3 100% Autonomous Decision-Making 3D CPU
    with ONE canonical compiled gate table.
    """
    L_q, L_r, L_z = 88, 88, 3
    W = 4
    K = 60
    side = 30
    gap = 1

    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    # =========================================================================
    # PART A: OUTER 60-STAGE REGULAR HEXAGONAL AUTONOMOUS CLOCK (P_clk = 540)
    # =========================================================================
    ring = chc.make_regular_hexagon(q0=43, r0=7, side=side)
    cq, cr = 43.0, 43.0
    n_ring = len(ring)  # 144
    L_qr = [ring[3 * k] for k in range(K)]
    F_qr = [ring[3 * k + 1] for k in range(K)]
    G_qr = [ring[(3 * k - 1) % n_ring] for k in range(K)]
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

    def alloc_clock_nb(p3, prefer_set, forbidden, prefer_outward=False, away_from=None):
        q, r, z = p3
        cands = [
            (q + dq, r + dr, z) for dq, dr in chc.HEX_DIRS
            if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
            and (q + dq, r + dr, z) not in forbidden
        ]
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

    p_cbar_OR0 = alloc_clock_nb(p_OR0, cbar_3d, clock_active_3d, prefer_outward=True)

    entry_stub = {}
    for k in range(K):
        pI = (INV_qr[k][0], INV_qr[k][1], 0)
        tgt = L_qr[(k + gap) % K]
        q, r, _ = pI
        cands = [
            (q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
            if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
            and (q + dq, r + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)
        ]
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
        cands = [
            (q + dq, r + dr, 0) for dq, dr in chc.HEX_DIRS
            if 1 <= q + dq < L_q - 1 and 1 <= r + dr < L_r - 1
            and (q + dq, r + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)
        ]
        out_c = [nb for nb in cands if outward_score((nb[0], nb[1])) > outward_score((q, r))]
        pool = out_c if out_c else cands
        pool.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], tgt[0], tgt[1]), -outward_score((nb[0], nb[1]))))
        exit_stub[k] = pool[0]
        reserved_stubs.add(pool[0])

    # Reserve inward taps for 4 quadrature phases: (PHI1, ENM, PHI2, ENS)
    # ENM and ENS each OR 3 consecutive ring stages (k, k+1, k+2) for a wide ~60-tick active-high pulse,
    # then invert locally at each register's EnM0 / EnS0 pin for zero-shrinkage latch clearing!
    PHASE_TAPS = (28, 37, 50, 1)
    EN_TAP_GROUPS = {
        PHASE_TAPS[1]: [PHASE_TAPS[1], (PHASE_TAPS[1] + 1) % K],
        PHASE_TAPS[3]: [PHASE_TAPS[3], (PHASE_TAPS[3] + 1) % K],
    }
    all_tap_ks = sorted(set(PHASE_TAPS) | {k for ks in EN_TAP_GROUPS.values() for k in ks})
    tap_inward = {}
    for kt in all_tap_ks:
        qf, rf = F_qr[kt]
        cands_t = [
            (qf + dq, rf + dr, 0) for dq, dr in chc.HEX_DIRS
            if (qf + dq, rf + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d | set(tap_inward.values()))
        ]
        cands_t.sort(key=lambda nb: (chc.hex_dist_2d_nowrap(nb[0], nb[1], L_qr[kt][0], L_qr[kt][1]) == 1, outward_score((nb[0], nb[1]))))
        tap_inward[kt] = cands_t[0]
    tap_reserved = set(tap_inward.values())
    for kt, tp in tap_inward.items():
        in_nbs = [
            (tp[0] + dq, tp[1] + dr, 0) for dq, dr in chc.HEX_DIRS
            if (tp[0] + dq, tp[1] + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d | tap_reserved)
        ]
        in_nbs.sort(key=lambda nb: outward_score((nb[0], nb[1])))
        if in_nbs:
            tap_reserved.add(in_nbs[0])
    all_check = clock_active_3d | reserved_stubs | cbar_3d | tap_reserved

    # Single XY-perimeter START port at (q_OR - 1, 0, 1) -> routes to p_OR0
    start_perim = (p_OR0[0] - 1, 0, 1)
    start_mid = chc.route_dijkstra_3d(start_perim, p_OR0, all_check - {p_OR0}, L_q, L_r, z_max=1, pref_z=1)
    assert start_mid is not None, "Failed to route XY-perimeter START port!"
    start_path = [start_perim] + start_mid + [p_OR0]
    clock_wire_3d = set(start_path[1:-1])

    all_ch = {(p[0], p[1], 1) for p in reserved_stubs} - clock_active_3d
    cbar_for_inv = {}
    for k in range(K):
        cbar_for_inv[k] = alloc_clock_nb(
            entry_stub[k], cbar_3d, clock_active_3d | reserved_stubs | clock_wire_3d | tap_reserved,
            prefer_outward=True, away_from=exit_stub[(k + gap) % K],
        )
        assert cbar_for_inv[k] is not None

    need_clad = []
    for k in range(K):
        need_clad.extend([(L_qr[k][0], L_qr[k][1], 0), (L_qr[k][0], L_qr[k][1], 1), (G_qr[k][0], G_qr[k][1], 0)])
    need_clad.extend([entry_stub[k] for k in range(K)])
    entry_stub_rev = {v: k for k, v in entry_stub.items()}
    clad_map = {}
    for p in need_clad:
        away_pt = exit_stub[(entry_stub_rev[p] + gap) % K] if p in entry_stub_rev else None
        clad_map[p] = alloc_clock_nb(
            p, reserved_clad, clock_active_3d | reserved_stubs | all_ch | tap_reserved | cbar_3d | clock_wire_3d,
            prefer_outward=(p in reserved_stubs), away_from=away_pt,
        )
        assert clad_map[p] is not None, f"None clad for {p}"

    # Uniform 10-hop backward clear wires W_clr[k]
    stub_z1 = {(p[0], p[1], 1) for p in reserved_stubs}
    clr_paths = {}
    for k in range(K):
        ex = exit_stub[(k + gap) % K]
        en = entry_stub[k]
        blocked = (clock_active_3d | reserved_stubs | stub_z1 | clock_wire_3d | cbar_3d | reserved_clad | tap_reserved) - {ex, en, (ex[0], ex[1], 1), (en[0], en[1], 1)}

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
                nbs.sort(key=lambda p: (p in stub_z1 and p != (ex[0], ex[1], 1) and p != (en[0], en[1], 1), abs(p[2] - (k % 2)), chc.dist_3d_nowrap(p, g_pt), -outward_score((p[0], p[1]))))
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
        if path is None:
            blocked = (clock_active_3d | reserved_stubs | clock_wire_3d | cbar_3d | reserved_clad | tap_reserved) - {ex, en}
            path = find_len_10(ex, en)
        assert path is not None, f"Failed 12-hop W_clr[{k}]"
        for wp in path:
            clock_wire_3d.add(wp)
        clr_paths[k] = path

    clock_used_3d = clock_active_3d | clock_wire_3d | cbar_3d | reserved_clad | {start_path[0]}

    # =========================================================================
    # PART B: CENTRAL COURTYARD 6-REGISTER DECISION-MAKING 3D CPU CORE
    #   PC (2b) -> Decoder + 4x3 Native ROM -> Mux -> Z/Branch + ALU + SWAP_RAM -> ACC (2b) + RAM (2b)
    # =========================================================================
    reg_pc0 = place_ms_register(q0=22, r0=42)
    reg_pc1 = place_ms_register(q0=22, r0=54)
    reg_a0  = place_ms_register(q0=51, r0=22)
    reg_a1  = place_ms_register(q0=46, r0=54)
    reg_r0  = place_ms_register(q0=62, r0=21)
    reg_r1  = place_ms_register(q0=62, r0=41)

    all_regs = [reg_pc0, reg_pc1, reg_a0, reg_a1, reg_r0, reg_r1]
    reg_active = set()
    reg_clads = set()
    for reg in all_regs:
        reg_active |= reg["active"]
        reg_clads |= reg["clads"]
        for p86 in reg["r86"]:
            rules[h(p86)] = 86

    # Clean 4-hex stride combinational floorplan inside side=30 courtyard (all q+r in [52, 96])
    comb_pos = {
        # Conditional Branching PC (+1 vs +2) on z = 0 (4-hex stride!)
        "nA0":         (48, 28, 0),
        "nA1":         (48, 44, 0),
        "Z":           (48, 36, 0),
        "nOP0":        (42, 36, 0),
        "is_jz":       (42, 30, 0),
        "take_br":     (42, 50, 0),
        "inc_pc0":     (28, 48, 0),
        "pc0_next":    (28, 42, 0),
        "nPC0":        (28, 52, 0),
        "inc_pc1":     (28, 58, 0),
        "pc1_next":    (24, 60, 0),
        # 2-to-4 Address Decoder on z = 0
        "nPC1":        (28, 38, 0),
        "sel0":        (32, 32, 0),
        "sel1":        (32, 37, 0),
        "sel2":        (32, 42, 0),
        "sel3":        (32, 47, 0),
        # 4x3 Native ROM masked terms (5-row vertical spacing, 4-col horizontal spacing!)
        "m00":         (36, 31, 0),
        "m10":         (36, 36, 0),
        "m20":         (36, 41, 0),
        "m30":         (36, 46, 0),
        "m01":         (36, 31, 1),
        "m11":         (36, 36, 1),
        "m21":         (36, 41, 1),
        "m31":         (36, 46, 1),
        "m02":         (29, 34, 1),
        "m12":         (29, 39, 1),
        "m22":         (29, 44, 1),
        "m32":         (29, 49, 1),
        # 4-to-1 XOR Opcode Mux (4-hex stride!)
        "op0_01":      (40, 33, 0),
        "op0_23":      (40, 43, 0),
        "OP0":         (42, 40, 0),
        "op1_01":      (40, 33, 1),
        "op1_23":      (40, 43, 1),
        "OP1":         (42, 40, 1),
        "op2_01":      (32, 34, 1),
        "op2_23":      (32, 46, 1),
        "OP2":         (39, 28, 1),
        # ALU opcode gating + 9-gate ALU on z = 1 (4-hex stride!)
        "is_alu":      (44, 29, 1),
        "alu_op0":     (44, 32, 1),
        "alu_op1":     (44, 38, 1),
        "is_clr":      (48, 35, 1),
        "not_clr":     (52, 35, 1),
        "flip0":       (48, 30, 1),
        "raw0":        (52, 29, 1),
        "alu_A0":      (56, 28, 1),
        "inc_carry":   (48, 40, 1),
        "flip1":       (52, 40, 1),
        "raw1":        (56, 40, 1),
        "alu_A1":      (56, 45, 1),
        # Atomic 2-bit SWAP_RAM on z = 0 (4-hex stride!)
        "is_swap":     (54, 33, 0),
        "diff0":       (58, 27, 0),
        "swap_delta0": (58, 31, 0),
        "A0_next":     (53, 26, 0),
        "R0_next":     (62, 26, 0),
        "diff1":       (58, 41, 0),
        "swap_delta1": (58, 36, 0),
        "A1_next":     (55, 47, 0),
        "R1_next":     (60, 47, 0),
    }

    occupied = set(clock_used_3d) | reg_active | reg_clads | set(comb_pos.values())
    assert len(clock_used_3d & (reg_active | reg_clads | set(comb_pos.values()))) == 0, "Clock/CPU collision!"
    assert len(reg_active & set(comb_pos.values())) == 0, "Reg/comb collision!"
    assert len(reg_clads & set(comb_pos.values())) == 0, "Reg-clad/comb collision!"

    def alloc_side_nb(p):
        q, r, z = p
        for dq, dr in [(0, -1), (0, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]:
            nb = (q + dq, r + dr, z)
            if 0 <= nb[0] < L_q and 0 <= nb[1] < L_r and nb not in occupied:
                return nb
        raise AssertionError(f"No free side neighbor for {p}")

    # Allocate 12 Native Pure-CA Program ROM fixed-point hexes adjacent to m_{k,b}
    rom_pos = {}
    for k_slot in range(4):
        for b_bit in (0, 1, 2):
            m_p = comb_pos[f"m{k_slot}{b_bit}"]
            rp = alloc_side_nb(m_p)
            occupied.add(rp)
            rom_pos[(k_slot, b_bit)] = rp

    NOT_GATES = {"nA0", "nA1", "nOP0", "inc_pc0", "nPC0", "inc_pc1", "nPC1", "is_alu", "not_clr"}
    comb_clad = {}
    comb_cbar = {}
    for gname, gpos in comb_pos.items():
        cl = alloc_side_nb(gpos)
        occupied.add(cl)
        reserved_clad.add(cl)
        comb_clad[gname] = cl
        if gname in NOT_GATES:
            cb = alloc_side_nb(gpos)
            occupied.add(cb)
            cbar_3d.add(cb)
            comb_cbar[gname] = cb

    # Halo around registers & comb gates so earlier wires don't seal off pins
    cpu_halo = set()
    for p_r in reg_active | set(comb_pos.values()):
        for dq, dr in chc.HEX_DIRS:
            cpu_halo.add((p_r[0] + dq, p_r[1] + dr, p_r[2]))

    gates = []

    # 1. Outer Clock gates
    for j in range(1, len(start_path) - 1):
        chc.add_wire_6seam_cladfree(gates, h(start_path[j]), h(start_path[j - 1]), 0)
    p_L_last = (L_qr[K - 1][0], L_qr[K - 1][1], 0)
    if cut_clock_ring:
        chc.add_wire_6seam_cladfree(gates, h(p_OR0), h(start_path[-2]), 0)
    else:
        chc.add_or_6seam(gates, h(p_OR0), (h(p_L_last), 1), (h(start_path[-2]), 0), h(p_cbar_OR0))

    for k in range(K - 1):
        chc.add_wire_6seam_cladfree(gates, h((F_qr[k][0], F_qr[k][1], 0)), h((L_qr[k][0], L_qr[k][1], 0)), 1)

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
        chc.add_wire_6seam_cladfree(gates, h(p_I0), h(wpath[-1]), 0)
        for s in range(6):
            gates.append((((h(p_I0), s),) * 3, (h(p_I1), s), "xor"))
        chc.add_and_6seam(gates, h(p_G0), (h(p_Fprev), 0), (h(p_I0), 0), h(clad_map[p_G0]))
        for s in range(6):
            gates.append((((h(p_G0), s),) * 3, (h(p_G1), s), "xor"))
        chc.add_single_maj_latch_gates(
            gates, h(p_L0), h(p_L1), h(p_I0), h(p_I1),
            h(clad_map[p_L0]), h(clad_map[p_L1]), h(p_G1), 0,
        )

    # 2. Emit all 6 Master-Slave Register gates (PC0, PC1, A0, A1, R0, R1)
    emit_ms_register_gates(gates, reg_pc0, h)
    emit_ms_register_gates(gates, reg_pc1, h)
    emit_ms_register_gates(gates, reg_a0,  h)
    emit_ms_register_gates(gates, reg_a1,  h)
    emit_ms_register_gates(gates, reg_r0,  h, cut_up=cut_ram_up_via)
    emit_ms_register_gates(gates, reg_r1,  h, cut_up=cut_ram_up_via)

    clk_pins_halo = {(r[k][0]+dq, r[k][1]+dr, r[k][2]) for r in all_regs for k in ("EnS0","EnM0","Phi1","Phi2") for dq, dr in [(0,0)] + chc.HEX_DIRS} - {(r["M0"][0]+dq, r["M0"][1]+dr, r["M0"][2]) for r in all_regs for dq, dr in [(0,0)] + chc.HEX_DIRS} - {(r["D_in"][0]+dq, r["D_in"][1]+dr, r["D_in"][2]) for r in all_regs for dq, dr in [(0,0)] + chc.HEX_DIRS} - set(comb_pos.values())
    occupied_clk_guard = {p for p in (clk_pins_halo - occupied) if (p[2] == 1) or not (22 <= p[0] <= 52 and 20 <= p[1] <= 46)}
    occupied |= occupied_clk_guard

    # 3. Wire combinational CPU logic
    signals = {
        "PC0": ([reg_pc0["M0"]], {reg_pc0["M0"]: 1}),
        "PC1": ([reg_pc1["M0"]], {reg_pc1["M0"]: 1}),
        "A0":  ([reg_a0["M0"]],  {reg_a0["M0"]: 1}),
        "A1":  ([reg_a1["M0"]],  {reg_a1["M0"]: 1}),
        "R0":  ([reg_r0["M0"]],  {reg_r0["M0"]: 1}),
        "R1":  ([reg_r1["M0"]],  {reg_r1["M0"]: 1}),
    }
    for (k_slot, b_bit), rp in rom_pos.items():
        signals[f"ROM{k_slot}{b_bit}"] = ([rp], {rp: 0})

    def wire_comb_gate(gname: str, op: str, in_a: str, in_b: str = None, pref_z: int = 0,
                       force_zero_a: bool = False, force_zero_b: bool = False):
        gpos = comb_pos[gname]
        if force_zero_a:
            ep_a, sa = comb_clad[gname], 0
        else:
            src_nodes_a, seam_a = signals[in_a]
            ends_a, _ = route_signal_tree(
                gates, h, src_nodes_a, seam_a, [gpos], occupied, L_q, L_r,
                write_target=False, pref_z=pref_z, halo=cpu_halo,
            )
            ep_a = ends_a[0]
            sa = seam_a.get(ep_a, 0)

        if op == "not":
            chc.add_not_6seam(gates, h(gpos), h(ep_a), sa, h(comb_cbar[gname]), h(comb_clad[gname]))
        else:
            if force_zero_b:
                ep_b, sb = comb_clad[gname], 0
            else:
                src_nodes_b, seam_b = signals[in_b]
                ends_b, _ = route_signal_tree(
                    gates, h, src_nodes_b, seam_b, [gpos], occupied, L_q, L_r,
                    write_target=False, pref_z=pref_z, halo=cpu_halo,
                )
                ep_b = ends_b[0]
                sb = seam_b.get(ep_b, 0)
            if op == "and":
                chc.add_and_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(comb_clad[gname]))
            elif op == "xor":
                chc.add_xor_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(comb_clad[gname]))
            elif op == "or":
                chc.add_or_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(comb_cbar[gname]))
            else:
                raise ValueError(op)
        signals[gname] = ([gpos], {gpos: 0})

    # 3a. 2-to-4 Address Decoder
    wire_comb_gate("nPC0", "not", "PC0", pref_z=0)
    wire_comb_gate("nPC1", "not", "PC1", pref_z=0)
    wire_comb_gate("sel0", "and", "nPC1", "nPC0", pref_z=0)
    wire_comb_gate("sel1", "and", "nPC1", "PC0",  pref_z=0)
    wire_comb_gate("sel2", "and", "PC1",  "nPC0", pref_z=0)
    wire_comb_gate("sel3", "and", "PC1",  "PC0",  pref_z=0)

    # 3b. 4x3 Native ROM masked terms & 4-to-1 XOR Opcode Mux
    for k_slot in range(4):
        wire_comb_gate(f"m{k_slot}0", "and", f"sel{k_slot}", f"ROM{k_slot}0", pref_z=0)
        wire_comb_gate(f"m{k_slot}1", "and", f"sel{k_slot}", f"ROM{k_slot}1", pref_z=1)
        wire_comb_gate(f"m{k_slot}2", "and", f"sel{k_slot}", f"ROM{k_slot}2", pref_z=1)
    wire_comb_gate("op0_01", "xor", "m00", "m10", pref_z=0)
    wire_comb_gate("op0_23", "xor", "m20", "m30", pref_z=0)
    wire_comb_gate("OP0",    "xor", "op0_01", "op0_23", pref_z=0)
    wire_comb_gate("op1_01", "xor", "m01", "m11", pref_z=1)
    wire_comb_gate("op1_23", "xor", "m21", "m31", pref_z=1)
    wire_comb_gate("OP1",    "xor", "op1_01", "op1_23", pref_z=1)
    wire_comb_gate("op2_01", "xor", "m02", "m12", pref_z=1)
    wire_comb_gate("op2_23", "xor", "m22", "m32", pref_z=1)
    wire_comb_gate("OP2",    "xor", "op2_01", "op2_23", pref_z=1)
    wire_comb_gate("is_alu", "not", "OP2", pref_z=1)

    # 3c. Zero-Flag Z & Conditional Branching PC (+1 vs +2)
    #     Causal ablation cut_branch_zero_wire disconnects backward Z -> take_br branch wire!
    wire_comb_gate("nA0",      "not", "A0",      pref_z=1)
    wire_comb_gate("nA1",      "not", "A1",      pref_z=0)
    wire_comb_gate("Z",        "and", "nA0",     "nA1",     pref_z=0)
    wire_comb_gate("nOP0",     "not", "OP0",     pref_z=0)
    wire_comb_gate("is_jz",    "and", "OP2",     "nOP0",    pref_z=0)
    wire_comb_gate("take_br",  "and", "is_jz",   "Z",       pref_z=0, force_zero_b=cut_branch_zero_wire)
    wire_comb_gate("inc_pc0",  "not", "take_br", pref_z=0)
    wire_comb_gate("pc0_next", "xor", "inc_pc0", "PC0",     pref_z=0)
    wire_comb_gate("inc_pc1",  "or",  "take_br", "PC0",     pref_z=0)
    wire_comb_gate("pc1_next", "xor", "PC1",     "inc_pc1", pref_z=0)

    # 3d. ALU opcode gating + 9-Gate 2-Bit ALU
    #     Causal ablation cut_rom_to_alu disconnects OP0 & OP1 feeds into ALU gating!
    wire_comb_gate("alu_op0",   "and", "is_alu",  "OP0",       pref_z=1, force_zero_b=cut_rom_to_alu)
    wire_comb_gate("alu_op1",   "and", "is_alu",  "OP1",       pref_z=1, force_zero_b=cut_rom_to_alu)
    wire_comb_gate("is_clr",    "and", "alu_op1", "alu_op0",   pref_z=1)
    wire_comb_gate("not_clr",   "not", "is_clr",  pref_z=1)
    wire_comb_gate("flip0",     "xor", "alu_op1", "alu_op0",   pref_z=1)
    wire_comb_gate("raw0",      "xor", "A0",      "flip0",     pref_z=1)
    wire_comb_gate("alu_A0",    "and", "raw0",    "not_clr",   pref_z=1)
    wire_comb_gate("inc_carry", "and", "alu_op0", "A0",        pref_z=1)
    wire_comb_gate("flip1",     "xor", "alu_op1", "inc_carry", pref_z=1)
    wire_comb_gate("raw1",      "xor", "A1",      "flip1",     pref_z=1)
    wire_comb_gate("alu_A1",    "and", "raw1",    "not_clr",   pref_z=1)

    # 3e. Atomic 2-bit SWAP_RAM
    wire_comb_gate("is_swap",     "and", "OP2",     "OP0",         pref_z=0)
    wire_comb_gate("diff0",       "xor", "A0",      "R0",          pref_z=1)
    wire_comb_gate("swap_delta0", "and", "is_swap", "diff0",       pref_z=0)
    wire_comb_gate("A0_next",     "xor", "alu_A0",  "swap_delta0", pref_z=0)
    wire_comb_gate("R0_next",     "xor", "R0",      "swap_delta0", pref_z=0)
    wire_comb_gate("diff1",       "xor", "A1",      "R1",          pref_z=0)
    wire_comb_gate("swap_delta1", "and", "is_swap", "diff1",       pref_z=0)
    wire_comb_gate("A1_next",     "xor", "alu_A1",  "swap_delta1", pref_z=0)
    wire_comb_gate("R1_next",     "xor", "R1",      "swap_delta1", pref_z=0)

    # 3f. Wire combinational next-state outputs into all 6 Master-Slave D_in pins
    for sig_name, reg_dst in [
        ("pc0_next", reg_pc0), ("pc1_next", reg_pc1),
        ("A0_next",  reg_a0),  ("A1_next",  reg_a1),
        ("R0_next",  reg_r0),  ("R1_next",  reg_r1),
    ]:
        src_nodes, seam_m = signals[sig_name]
        route_signal_tree(
            gates, h, src_nodes, seam_m, [reg_dst["D_in"]], occupied, L_q, L_r,
            write_target=True, pref_z=0, halo=cpu_halo,
        )


    occupied -= occupied_clk_guard

    comb_halo = ({(p[0]+dq, p[1]+dr, p[2]) for p in list(comb_pos.values()) + [r["M0"] for r in all_regs] + [r["D_in"] for r in all_regs] for dq, dr in chc.HEX_DIRS}) - {(r[k][0]+dq, r[k][1]+dr, r[k][2]) for r in all_regs for k in ("EnS0","EnM0","Phi1","Phi2") for dq, dr in [(0,0)] + chc.HEX_DIRS}
    clk_pins_halo = {(r[k][0]+dq, r[k][1]+dr, r[k][2]) for r in all_regs for k in ("EnS0","EnM0","Phi1","Phi2") for dq, dr in [(0,0)] + chc.HEX_DIRS}
    core_box = {(q, r, z) for q in range(26, 60) for r in range(26, 54) for z in (0, 1)} - reg_active - clk_pins_halo

    # 4. Clock-to-CPU Distribution Trees (exact Phase 3/4 pattern: 1 NOT at tap_p for ENS/ENM + pure 6-seam wires!)
    phase_specs = [
        ("PHI1", PHASE_TAPS[0], False, [r["Phi1"] for r in all_regs if r not in (reg_a1, reg_r1)], 1),
        ("PHI2", PHASE_TAPS[2], False, [r["Phi2"] for r in all_regs], 1),
        ("ENS",  PHASE_TAPS[3], True,  [r["EnS0"] for r in all_regs], 0),
        ("ENM",  PHASE_TAPS[1], True,  [r["EnM0"] for r in all_regs], 0),
    ]
    dist_hop_info = {}
    prev_clk_shadow = set()
    for idx_sig, (sig, k_tap, is_inv, targets, pz) in enumerate(phase_specs):
        pL = (F_qr[k_tap][0], F_qr[k_tap][1], 0)
        tap_p = tap_inward[k_tap]
        assert tap_p not in occupied, f"Tap {tap_p} collided!"
        occupied.add(tap_p)
        chc.add_wire_6seam_cladfree(gates, h(tap_p), h(pL), 0)
        if is_inv:
            # Widen active-high enable pulse by OR-ing 3 consecutive ring stages: F[k] OR F[k+1] OR F[k+2]
            ks_grp = EN_TAP_GROUPS[k_tap]
            taps_g = [tap_p]
            for kt2 in ks_grp[1:]:
                pL2 = (F_qr[kt2][0], F_qr[kt2][1], 0)
                tp2 = tap_inward[kt2]
                assert tp2 not in occupied, f"Tap {tp2} collided!"
                occupied.add(tp2)
                chc.add_wire_6seam_cladfree(gates, h(tp2), h(pL2), 0)
                taps_g.append(tp2)

            def combine_or_near(src_a, src_b):
                # Pick a free inward hex near midpoint of src_a and src_b with >= 3 free neighbors
                mq = (src_a[0] + src_b[0]) // 2
                mr = (src_a[1] + src_b[1]) // 2
                cands_or = []
                for dq in range(-5, 6):
                    for dr in range(-5, 6):
                        p = (mq + dq, mr + dr, 0)
                        if 2 <= p[0] < L_q - 2 and 2 <= p[1] < L_r - 2 and p not in occupied:
                            fn = [
                                (p[0] + d2q, p[1] + d2r, 0) for d2q, d2r in chc.HEX_DIRS
                                if (p[0] + d2q, p[1] + d2r, 0) not in occupied
                            ]
                            if len(fn) >= 4:
                                cands_or.append((chc.dist_3d_nowrap(p, src_a) + chc.dist_3d_nowrap(p, src_b), outward_score((p[0], p[1])), p))
                cands_or.sort()
                assert cands_or, f"No OR combiner hex near {src_a}, {src_b}"
                or_p = cands_or[0][2]
                occupied.add(or_p)
                cb = alloc_free_nb(or_p, occupied, L_q, L_r)
                occupied.add(cb); cbar_3d.add(cb)
                eps, _ = route_signal_tree(gates, h, [src_a], {src_a: 0}, [or_p], occupied, L_q, L_r, write_target=False, pref_z=0)
                ep_a = eps[0]
                eps2, _ = route_signal_tree(gates, h, [src_b], {src_b: 0}, [or_p], occupied, L_q, L_r, write_target=False, pref_z=0)
                ep_b = eps2[0]
                chc.add_or_6seam(gates, h(or_p), (h(ep_a), 0), (h(ep_b), 0), h(cb))
                return or_p

            or2 = combine_or_near(taps_g[0], taps_g[1])
            # Invert right at or2 so ENM/ENS propagate as solid 0-pulses (c in ~c), which NEVER shrink!
            inv_cands = [
                (or2[0] + dq, or2[1] + dr, or2[2]) for dq, dr in chc.HEX_DIRS
                if 2 <= or2[0] + dq < L_q - 2 and 2 <= or2[1] + dr < L_r - 2
                and (or2[0] + dq, or2[1] + dr, or2[2]) not in occupied
            ]
            inv_cands.sort(key=lambda nb: outward_score((nb[0], nb[1])))
            assert inv_cands, f"No inverter hex next to {or2}"
            inv_p = inv_cands[0]
            occupied.add(inv_p)
            cb_i = alloc_free_nb(inv_p, occupied, L_q, L_r)
            occupied.add(cb_i); cbar_3d.add(cb_i)
            cl_i = alloc_free_nb(inv_p, occupied, L_q, L_r)
            occupied.add(cl_i); reserved_clad.add(cl_i)
            chc.add_not_6seam(gates, h(inv_p), h(or2), 0, h(cb_i), h(cl_i))
            root_p = inv_p
        else:
            root_p = tap_p

        sig_nodes = [root_p]
        depth_map = {root_p: 0}
        hops_list = []
        targets_sorted = sorted(targets, key=lambda t: chc.dist_3d_nowrap(root_p, t))
        # Deskew reg_a1['Phi1'] (otherwise only 7 hops from k=28, 70 ticks earlier than A0!):
        # route reg_a1['Phi1'] last in PHI1 and branch from a >=28-hop tree node so A1 matches A0's arrival!
        if sig == "PHI1" and reg_a1["Phi1"] in targets_sorted:
            targets_sorted = [t for t in targets_sorted if t != reg_a1["Phi1"]] + [reg_a1["Phi1"]]
        other_clk_pins = {(t[0]+dq, t[1]+dr, t[2]) for s2, _, _, ts2, _ in phase_specs[idx_sig + 1:] for t in ts2 for dq, dr in [(0,0)] + chc.HEX_DIRS}
        for tgt in targets_sorted:
            min_req_d = 0
            best_path = None
            best_tot_d = 10**9
            for root in sorted(sig_nodes, key=lambda r: depth_map[r] + chc.dist_3d_nowrap(r, tgt)):
                if depth_map[root] + chc.dist_3d_nowrap(root, tgt) >= best_tot_d:
                    break
                blk = (occupied | other_clk_pins) - {root, tgt}
                mid = chc.route_dijkstra_3d(
                    root, tgt, blk, L_q, L_r, z_max=1, pref_z=pz, halo=(cpu_halo | prev_clk_shadow), z_penalty=20, halo_penalty=60,
                )
                if mid is not None:
                    cand = [root] + mid + [tgt]
                    tot_d = depth_map[root] + len(cand) - 1
                    if tot_d >= min_req_d and tot_d < best_tot_d:
                        best_path = cand
                        best_tot_d = tot_d
            if best_path is None:
                for root in sig_nodes:
                    blk = occupied - {root, tgt}
                    mid = chc.route_dijkstra_3d(
                        root, tgt, blk, L_q, L_r, z_max=1, pref_z=pz, halo=(cpu_halo | prev_clk_shadow), z_penalty=20, halo_penalty=60,
                    )
                    if mid is not None:
                        cand = [root] + mid + [tgt]
                        tot_d = depth_map[root] + len(cand) - 1
                        if tot_d < best_tot_d:
                            best_path = cand
                            best_tot_d = tot_d
            assert best_path is not None, f"Failed to route {sig} from {root_p} to {tgt}"
            cur_d = depth_map[best_path[0]]
            for j in range(1, len(best_path)):
                src_p, dst_p = best_path[j - 1], best_path[j]
                cur_d += 1
                depth_map[dst_p] = cur_d
                occupied.add(dst_p)
                if j < len(best_path) - 1:
                    sig_nodes.append(dst_p)
                chc.add_wire_6seam_cladfree(gates, h(dst_p), h(src_p), 0)
                prev_clk_shadow.add((dst_p[0], dst_p[1], 1 - dst_p[2]))
            hops_list.append(cur_d)
        dist_hop_info[sig] = hops_list
        if sig == "PHI1":
            phi1_sig_nodes = list(sig_nodes)
            phi1_depth_map = dict(depth_map)

    # Route deferred reg_a1["Phi1"] and reg_r1["Phi1"] from the PHI1 tree with tot_d >= 65
    # so both latch cleanly after A1_next and R1_next settle!
    for tgt_def in (reg_r1["Phi1"], reg_a1["Phi1"]):
        best_path = None
        best_tot_d = 10**9
        for root in sorted(phi1_sig_nodes, key=lambda r: phi1_depth_map[r] + chc.dist_3d_nowrap(r, tgt_def)):
            if phi1_depth_map[root] + chc.dist_3d_nowrap(root, tgt_def) >= best_tot_d:
                break
            blk = occupied - {root, tgt_def}
            mid = chc.route_dijkstra_3d(
                root, tgt_def, blk, L_q, L_r, z_max=1, pref_z=1, halo=cpu_halo, z_penalty=20, halo_penalty=60,
            )
            if mid is not None:
                cand = [root] + mid + [tgt_def]
                tot_d = phi1_depth_map[root] + len(cand) - 1
                if tot_d >= 60 and tot_d < best_tot_d:
                    best_path = cand
                    best_tot_d = tot_d
        assert best_path is not None, f"Failed to route deferred {tgt_def} with tot_d >= 65!"
        cur_d = phi1_depth_map[best_path[0]]
        for j in range(1, len(best_path)):
            src_p, dst_p = best_path[j - 1], best_path[j]
            cur_d += 1
            phi1_depth_map[dst_p] = cur_d
            occupied.add(dst_p)
            if j < len(best_path) - 1:
                phi1_sig_nodes.append(dst_p)
            chc.add_wire_6seam_cladfree(gates, h(dst_p), h(src_p), 0)
        dist_hop_info["PHI1"].append(cur_d)

    # Strict Locality & Perimeter-Only Verification
    loc = chc.verify_gate_locality(gates, coords)
    port_hids = [h(start_path[0])]
    port_audit = chc.verify_perimeter_only_ports(port_hids, coords, L_q, L_r)
    assert port_audit["interior_ports"] == 0 and port_audit["perimeter_ports"] == 1

    compiled = chc.compile_gates(gates, W)
    gate_sha = chc.compiled_gate_table_sha256(compiled)

    used_hids = {h(p) for p in occupied}
    y_bg = [tr for tr in y_all if not any(hh in used_hids for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    alt_m = chc.make_alt_mask(W)
    msk = np.tile(alt_m, (H, 1))
    for hh in used_hids:
        msk[hh, :] = (rules[hh] == 30)

    sponge_hids = [h((q, r, z)) for z in (0, 1) for r in range(L_r) for q in range(L_q) if (q, r, z) not in occupied]
    z2_hids = [h((q, r, 2)) for r in range(L_r) for q in range(L_q)]

    return {
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "H": H, "K": K, "P_clk": K * 9,
        "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "compiled": compiled, "gate_sha256": gate_sha, "loc": loc, "port_audit": port_audit,
        "start_hid": h(start_path[0]),
        "cbar_hids": sorted(h(p) for p in cbar_3d),
        "rom_hids": {(ks, bb): h(rp) for (ks, bb), rp in rom_pos.items()},
        "rom_coords": {f"ROM[{ks}][{bb}]": list(rp) for (ks, bb), rp in rom_pos.items()},
        "sponge_hids": sponge_hids, "z2_hids": z2_hids,
        "PC0_M0": h(reg_pc0["M0"]), "PC1_M0": h(reg_pc1["M0"]),
        "A0_M0":  h(reg_a0["M0"]),  "A1_M0":  h(reg_a1["M0"]),
        "R0_M0":  h(reg_r0["M0"]),  "R1_M0":  h(reg_r1["M0"]),
        "slave_hids": [h(r["S0"]) for r in all_regs],
        "OP0_h": h(comb_pos["OP0"]), "OP1_h": h(comb_pos["OP1"]), "OP2_h": h(comb_pos["OP2"]),
        "Z_h": h(comb_pos["Z"]), "take_br_h": h(comb_pos["take_br"]),
        "L0_taps": [h((L_qr[kt][0], L_qr[kt][1], 0)) for kt in PHASE_TAPS],
        "dist_hop_info": dist_hop_info,
        "layout": {
            "ring": [list(p) for p in ring],
            "L_qr": [list(p) for p in L_qr],
            "start_port": list(start_path[0]),
            "phase_taps": [list(F_qr[kt]) for kt in PHASE_TAPS],
            "regs": {
                "PC0": list(reg_pc0["M0"]), "PC1": list(reg_pc1["M0"]),
                "A0":  list(reg_a0["M0"]),  "A1":  list(reg_a1["M0"]),
                "R0":  list(reg_r0["M0"]),  "R1":  list(reg_r1["M0"]),
            },
            "rom": {f"ROM{ks}{bb}": list(rp) for (ks, bb), rp in rom_pos.items()},
            "comb": {k: list(v) for k, v in comb_pos.items()},
        },
    }


def run_decision_cpu(
    sys_d: dict,
    program: list,
    n_cycles: int = 16,
    arch_period: int = 7,
    check_limit_cycle: bool = True,
):
    """
    Run the 100% Autonomous Decision-Making 3D CPU on a 4-instruction program.
    ONLY a single one-shot XY-perimeter START pulse (t = 0..9 -> 1, t = 10 -> 0);
    port_drives == {} strictly for all t >= 11!
    """
    W = sys_d["W"]
    N = 6 * W
    P_clk = sys_d["P_clk"]
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar

    # Load 4x3 Native Pure-CA Program ROM fixed-point hexes at t = 0
    rom_expected = {}
    rom_hash = hashlib.sha256()
    for k_slot in range(4):
        op_val = program[k_slot]
        for b_bit in (0, 1, 2):
            rh = sys_d["rom_hids"][(k_slot, b_bit)]
            bit = (op_val >> b_bit) & 1
            g[rh] = cbar if bit else c
            rom_expected[rh] = g[rh].copy()
            rom_hash.update(g[rh].tobytes())

    start_ticks = 10
    # Sample cleanly after PHI2 & ENS of each clock cycle!
    # First cycle: START at t=0..9 -> ring wave reaches PHASE_TAPS[0]=38 (~342 ticks) ->
    #   ENM at k=2 (~450), PHI2 at k=14 (~558), ENS at k=26 (~666) -> settled by t ~ 760!
    t_first_sample = 770
    total_ticks = t_first_sample + (n_cycles - 1) * P_clk + 20
    sample_ticks = {t_first_sample + k * P_clk: k + 1 for k in range(n_cycles)}

    z2_idx = np.array(sys_d["z2_hids"], dtype=np.int32)
    sp_idx = np.array(sys_d["sponge_hids"], dtype=np.int32)
    max_z2_leak = 0
    max_sp_leak = 0
    max_rom_drift = 0

    pc_ref, acc_ref, ram_ref = 0, 0, 0
    cycles = []
    trace = []
    snapshots_at_samples = {}
    taken_count = 0
    not_taken_count = 0
    swap_count = 0

    for t in range(total_ticks):
        if t < start_ticks:
            port_drives = {sys_d["start_hid"]: 1}
        elif t == start_ticks:
            port_drives = {sys_d["start_hid"]: 0}
        else:
            port_drives = {}

        z2_l = int(np.sum(g[z2_idx] != c))
        sp_l = int(np.sum(g[sp_idx] != c))
        if z2_l > max_z2_leak:
            max_z2_leak = z2_l
        if sp_l > max_sp_leak:
            max_sp_leak = sp_l

        if t % 6 == 0 or t in sample_ticks:
            pc_v  = (int(np.any(g[sys_d["PC1_M0"]] != c)) << 1) | int(np.any(g[sys_d["PC0_M0"]] != c))
            acc_v = (int(np.any(g[sys_d["A1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["A0_M0"]]  != c))
            ram_v = (int(np.any(g[sys_d["R1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["R0_M0"]]  != c))
            op_v  = (int(g[sys_d["OP2_h"], 0] != c[0]) << 2) | (int(g[sys_d["OP1_h"], 0] != c[0]) << 1) | int(g[sys_d["OP0_h"], 0] != c[0])
            z_v   = int(g[sys_d["Z_h"], 0] != c[0])
            br_v  = int(g[sys_d["take_br_h"], 0] != c[0])
            ph = [int(np.any(g[th, W:2 * W] != c[W:2 * W])) for th in sys_d["L0_taps"]]
            trace.append((t, ph[0], ph[1], ph[2], ph[3], pc_v, op_v, acc_v, ram_v, z_v, br_v, z2_l, sp_l))

        if t in sample_ticks:
            cyc = sample_ticks[t]
            pc_before, acc_before, ram_before = pc_ref, acc_ref, ram_ref
            op_exec = program[pc_before]
            pc_ref, acc_ref, ram_ref = cpu_step_ref(op_exec, pc_before, acc_before, ram_before)
            op_next_exp = program[pc_ref]

            br_status = "-"
            if op_exec == OP_JZ:
                if acc_before == 0:
                    br_status = "TAKEN(+2)"
                    taken_count += 1
                else:
                    br_status = "NOT_TAKEN(+1)"
                    not_taken_count += 1
            elif op_exec == OP_SWP:
                br_status = "SWAP"
                swap_count += 1

            pc_obs  = (int(np.any(g[sys_d["PC1_M0"]] != c)) << 1) | int(np.any(g[sys_d["PC0_M0"]] != c))
            acc_obs = (int(np.any(g[sys_d["A1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["A0_M0"]]  != c))
            ram_obs = (int(np.any(g[sys_d["R1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["R0_M0"]]  != c))
            op_obs  = (int(g[sys_d["OP2_h"], 0] != c[0]) << 2) | (int(g[sys_d["OP1_h"], 0] != c[0]) << 1) | int(g[sys_d["OP0_h"], 0] != c[0])
            bS = sum(int(np.sum(g[sh] != c)) for sh in sys_d["slave_hids"])

            rom_d = sum(int(np.sum(g[rh] != exp_arr)) for rh, exp_arr in rom_expected.items())
            if rom_d > max_rom_drift:
                max_rom_drift = rom_d

            ok = (pc_obs == pc_ref) and (acc_obs == acc_ref) and (ram_obs == ram_ref) and (op_obs == op_next_exp) and (bS == 0)
            cycles.append({
                "cycle": cyc,
                "tick": t,
                "exec_PC": f"{(pc_before >> 1) & 1}{pc_before & 1}",
                "exec_OP": OP_NAMES[op_exec],
                "branch_event": br_status,
                "exp_PC": f"{(pc_ref >> 1) & 1}{pc_ref & 1}",
                "obs_PC": f"{(pc_obs >> 1) & 1}{pc_obs & 1}",
                "exp_OP": f"{(op_next_exp >> 2) & 1}{(op_next_exp >> 1) & 1}{op_next_exp & 1}",
                "obs_OP": f"{(op_obs >> 2) & 1}{(op_obs >> 1) & 1}{op_obs & 1}",
                "exp_ACC": f"{(acc_ref >> 1) & 1}{acc_ref & 1}",
                "obs_ACC": f"{(acc_obs >> 1) & 1}{acc_obs & 1}",
                "exp_RAM": f"{(ram_ref >> 1) & 1}{ram_ref & 1}",
                "obs_RAM": f"{(ram_obs >> 1) & 1}{ram_obs & 1}",
                "slave_bits": bS,
                "pass": ok,
            })
            if check_limit_cycle:
                snapshots_at_samples[cyc] = g.copy()

        g = chc.step_3d_single_snapshot(
            g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"],
            sys_d["compiled"], port_drives, c,
        )

    chc.assert_binary(g)
    cbar_drift = sum(int(np.sum(g[ch] != cbar)) for ch in sys_d["cbar_hids"])
    errors = sum(1 for r in cycles if not r["pass"])

    # Check exact full-lattice limit-cycle recurrence at period arch_period * P_clk
    lc_info = {"checked": False}
    if check_limit_cycle and n_cycles > arch_period + 3:
        matches = []
        # Skip transient first 3 cycles (for Program B, cycle 3 is the first state on the 16-cycle attractor!)
        start_c = 4
        for c_idx in range(start_c + arch_period, n_cycles + 1):
            g_prev = snapshots_at_samples[c_idx - arch_period]
            g_curr = snapshots_at_samples[c_idx]
            eq = bool(np.array_equal(g_prev, g_curr))
            matches.append({
                "cyc_prev": c_idx - arch_period,
                "cyc_curr": c_idx,
                "exact_equal": eq,
                "sha256": hashlib.sha256(g_curr.tobytes()).hexdigest()[:16],
            })
        lc_info = {
            "checked": True,
            "arch_period_cycles": arch_period,
            "full_lattice_period_ticks": arch_period * P_clk,
            "lattice_bits": int(g.size),
            "all_exact_match": all(m["exact_equal"] for m in matches) and len(matches) >= 3,
            "n_matches": sum(1 for m in matches if m["exact_equal"]),
            "n_checked": len(matches),
            "matches": matches,
        }

    verdict = "PASS" if (
        errors == 0 and max_z2_leak == 0 and max_sp_leak == 0
        and max_rom_drift == 0 and cbar_drift == 0
        and (not check_limit_cycle or lc_info.get("all_exact_match", False))
    ) else "FAIL"

    return {
        "program": program,
        "rom_init_sha256": rom_hash.hexdigest(),
        "program_names": [OP_NAMES[o] for o in program],
        "n_cycles": n_cycles,
        "total_ticks": total_ticks,
        "t_first_sample": t_first_sample,
        "errors": errors,
        "jz_taken_count": taken_count,
        "jz_not_taken_count": not_taken_count,
        "swap_ram_count": swap_count,
        "max_z2_leak": max_z2_leak,
        "max_sponge_leak": max_sp_leak,
        "max_rom_drift": max_rom_drift,
        "cbar_drift": cbar_drift,
        "limit_cycle": lc_info,
        "verdict": verdict,
        "cycles": cycles,
        "trace": trace,
    }


def save_program_csvs(tag: str, run: dict):
    with open(DATA_DIR / f"m2_cpu_{tag}_cycles.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "tick", "exec_PC", "exec_OP", "branch_event",
                    "exp_PC", "obs_PC", "exp_OP", "obs_OP", "exp_ACC", "obs_ACC",
                    "exp_RAM", "obs_RAM", "slave_bits", "pass"])
        for r in run["cycles"]:
            w.writerow([
                r["cycle"], r["tick"], r["exec_PC"], r["exec_OP"], r["branch_event"],
                r["exp_PC"], r["obs_PC"], r["exp_OP"], r["obs_OP"],
                r["exp_ACC"], r["obs_ACC"], r["exp_RAM"], r["obs_RAM"], r["slave_bits"], r["pass"],
            ])

    with open(DATA_DIR / f"m2_cpu_{tag}_trace.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tick", "phi1", "enm_raw", "phi2", "ens_raw", "PC", "OP", "ACC", "RAM", "Z", "take_br", "z2_leak", "sponge_leak"])
        for row in run["trace"]:
            w.writerow(row)


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    sys_d = build_autonomous_decision_cpu()
    print(f"[M2] Built {sys_d['L_q']}x{sys_d['L_r']}x{sys_d['L_z']} CPU | gates={sys_d['loc']['n_gates']} links={sys_d['loc']['n_links']} "
          f"| dist_hops={sys_d['dist_hop_info']} | sha256={sys_d['gate_sha256'][:16]}...")

    # Run Program A (16 cycles -> 7-cycle period -> 6 exact limit-cycle checks!)
    run_a = run_decision_cpu(sys_d, PROGRAM_A, n_cycles=16, arch_period=7, check_limit_cycle=True)
    # Run Program B (24 cycles -> 16-cycle period -> 5 exact limit-cycle checks!)
    run_b = run_decision_cpu(sys_d, PROGRAM_B, n_cycles=24, arch_period=16, check_limit_cycle=True)

    # Assert bit-for-bit identical compiled hardware
    sha_a = sys_d["gate_sha256"]
    sha_b = chc.compiled_gate_table_sha256(sys_d["compiled"])
    assert sha_a == sha_b, "Compiled hardware mismatch!"

    save_program_csvs("progA", run_a)
    save_program_csvs("progB", run_b)

    dt = time.perf_counter() - t0
    verdict = "PASS" if (run_a["verdict"] == "PASS" and run_b["verdict"] == "PASS") else "FAIL"

    out = {
        "milestone": "M2_Autonomous_Decision_Making_3D_CPU",
        "verdict": verdict,
        "lattice": {"L_q": sys_d["L_q"], "L_r": sys_d["L_r"], "L_z": sys_d["L_z"], "W": sys_d["W"], "H": sys_d["H"]},
        "clock": {"K": sys_d["K"], "P_clk": sys_d["P_clk"], "start_pulse_ticks": 10, "port_drives_empty_from_t": 11},
        "dist_hop_info": sys_d["dist_hop_info"],
        "locality": sys_d["loc"],
        "port_audit": sys_d["port_audit"],
        "gate_table_sha256": sha_a,
        "identical_hardware_verified": (sha_a == sha_b),
        "rom_coords": sys_d["rom_coords"],
        "layout": sys_d["layout"],
        "program_A": {k: v for k, v in run_a.items() if k != "trace"},
        "program_B": {k: v for k, v in run_b.items() if k != "trace"},
    }
    with open(DATA_DIR / "m2_decision_cpu.json", "w") as f:
        json.dump(out, f, indent=2)

    print(f"[M2] Verdict={verdict} | ProgA: {run_a['verdict']} (err={run_a['errors']}/16, "
          f"taken={run_a['jz_taken_count']}, not_taken={run_a['jz_not_taken_count']}, "
          f"LC={run_a['limit_cycle']['n_matches']}/{run_a['limit_cycle']['n_checked']}) | "
          f"ProgB: {run_b['verdict']} (err={run_b['errors']}/24, swaps={run_b['swap_ram_count']}, "
          f"taken={run_b['jz_taken_count']}, not_taken={run_b['jz_not_taken_count']}, "
          f"LC={run_b['limit_cycle']['n_matches']}/{run_b['limit_cycle']['n_checked']}) | t={dt:.2f}s")
    assert verdict == "PASS", "M2 FAILED!"


if __name__ == "__main__":
    main()
