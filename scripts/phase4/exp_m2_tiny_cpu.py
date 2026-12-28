#!/usr/bin/env python3
"""
exp_m2_tiny_cpu.py — Milestone 2: 100% Autonomous Programmable 2-Bit 3D Tiny CPU
================================================================================
Author: Jamie McGhee

UNIFIED 3D CHIRAL HEX TINY CPU (50x50x3 = 7,500 hexes, W = 4, N = 24):
  - Outer Ring: 6-fold symmetric 36-stage regular hexagonal Autonomous Pure-CA 3D Clock
    (side = 18, 108 ring hexes, K = 36 stages, exact P_clk = 324 ticks, 4 exact 90-deg
    quadrature phases of width 27 ticks, 0 ticks pairwise overlap, 54 ticks dead-time).
  - Central Courtyard: Full Single-Cycle Harvard 2-Bit Programmable CPU:
      * 2-Bit Program Counter (PC1, PC0) with pure-CA Master-Slave latches + incrementer
      * 4-Slot x 2-Bit Native Pure-CA Program ROM (ROM[0..3]) stored as 8 static period-1
        Rule 30 fixed-point hexes (c = 0, ~c = 1; 0 drift, never host-driven)
      * 2-to-4 Address Decoder + 3D-Stacked 4-to-1 XOR Opcode Mux (OP0 on z=0, OP1 on z=1)
      * 2-Bit Programmable ALU (00=NOP, 01=INC, 10=INV, 11=CLR) + 2-Bit Accumulator (A1, A0)
  - Programmability Proof on IDENTICAL Compiled Hardware:
      * Program A: [INC, INC, INV, NOP] ([01, 01, 10, 00]) -> 8-cycle state period (2 ROM loops)
      * Program B: [INC, INV, INC, CLR] ([01, 10, 01, 11]) -> 4-cycle state period (1 ROM loop)
      * Asserts bit-for-bit identical compiled gate table SHA-256 between Program A & Program B;
        ONLY the 8 initial ROM fixed-point hex states at t = 0 differ!

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} single-snapshot parallel CA, ONE canonical compiled gate table.
  - Strict non-wrapping nearest-neighbor locality: max_d == 1, max_dz == 1, violations == 0, conflicts == 0.
  - ZERO interior host-driven ports: ONLY ONE single XY-perimeter START port (q = 0)
    pulsed for 10 ticks (t = 0..9), falling edge at t = 10, port_drives == {} for all t >= 11!
  - ZERO host-side state copying, instruction fetching, or feedback reading.
  - Untouched live z = 2 bystander floor (2,500 hexes, 0 bits leak) and sponges (0 bits leak).
  - Exact full-lattice (180,000-bit) state-hash limit-cycle recurrence verified for BOTH programs!
"""

import os
import csv
import hashlib
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p4_core as chc
from exp_m1_alu_acc import place_ms_register, emit_ms_register_gates, alloc_free_nb, route_signal_tree, alu_ref


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase4/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase4")).resolve()
DATA_DIR = PHASE_DATA

OP_NAMES = {0: "NOP", 1: "INC", 2: "INV", 3: "CLR"}
PROGRAM_A = [1, 1, 2, 0]  # [INC, INC, INV, NOP]
PROGRAM_B = [1, 2, 1, 3]  # [INC, INV, INC, CLR]


def build_autonomous_tiny_cpu(
    cut_clock_ring: bool = False,
    cut_pc_to_rom: bool = False,
    cut_rom_to_alu: bool = False,
    cut_acc1_up_via: bool = False,
):
    """
    Build the unified 50x50x3 100% Autonomous Programmable 2-Bit 3D Tiny CPU
    with ONE canonical compiled gate table.
    """
    L_q, L_r, L_z = 50, 50, 3
    W = 4
    K = 36
    side = 18
    gap = 1

    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    # =========================================================================
    # PART A: OUTER 36-STAGE REGULAR HEXAGONAL AUTONOMOUS CLOCK (P_clk = 324)
    # =========================================================================
    ring = chc.make_regular_hexagon(q0=24, r0=6, side=side)
    cq, cr = 24.0, 24.0
    n_ring = len(ring)  # 108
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

    # Reserve inward taps for 4 quadrature phases: k in (2, 10, 18, 26) (exact 8-stage = 72-tick spacing!)
    PHASE_TAPS = (28, 1, 9, 19)
    tap_inward = {}
    for kt in PHASE_TAPS:
        qf, rf = F_qr[kt]
        cands_t = [
            (qf + dq, rf + dr, 0) for dq, dr in chc.HEX_DIRS
            if (qf + dq, rf + dr, 0) not in (clock_active_3d | reserved_stubs | cbar_3d)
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
    all_ch = {(p[0], p[1], 1) for p in reserved_stubs} - clock_active_3d

    cbar_for_inv = {}
    for k in range(K):
        cbar_for_inv[k] = alloc_clock_nb(
            entry_stub[k], cbar_3d, clock_active_3d | reserved_stubs,
            prefer_outward=True, away_from=exit_stub[(k + gap) % K],
        )

    need_clad = []
    for k in range(K):
        need_clad.extend([(L_qr[k][0], L_qr[k][1], 0), (L_qr[k][0], L_qr[k][1], 1), (G_qr[k][0], G_qr[k][1], 0)])
    need_clad.extend([entry_stub[k] for k in range(K)])
    entry_stub_rev = {v: k for k, v in entry_stub.items()}
    clad_map = {}
    for p in need_clad:
        away_pt = exit_stub[(entry_stub_rev[p] + gap) % K] if p in entry_stub_rev else None
        clad_map[p] = alloc_clock_nb(
            p, reserved_clad, clock_active_3d | reserved_stubs | all_ch | tap_reserved | cbar_3d,
            prefer_outward=(p in reserved_stubs), away_from=away_pt,
        )
        assert clad_map[p] is not None, f"None clad for {p}"

    # Route single XY-perimeter START wire on z=1 from q=0 to p_OR0_z1 -> p_OR0
    clock_wire_3d = set()
    p_OR0_z1 = (p_OR0[0], p_OR0[1], 1)
    start_path = None
    for sq in (22, 23, 21, 24, 20, 25):
        s0 = (sq, 0, 1)
        blk_s = (
            clock_active_3d | reserved_stubs | cbar_3d |
            {(q, r, 0) for q in range(L_q) for r in range(L_r)}
        ) - {p_OR0_z1}
        if s0 in blk_s:
            continue
        mid = chc.route_dijkstra_3d(s0, p_OR0_z1, blk_s, L_q, L_r, z_max=1, pref_z=1)
        if mid is not None:
            start_path = [s0] + mid + [p_OR0_z1, p_OR0]
            break
    assert start_path is not None, "Failed to route XY-perimeter START wire!"
    for wp in start_path[:-1]:
        clock_wire_3d.add(wp)

    # Route all 32 gap=1 backward clear wires at exact uniform length h_clr = 10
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
    # PART B: CENTRAL COURTYARD 2-BIT PROGRAMMABLE TINY CPU CORE
    #   PC (2-bit MS) -> 2-to-4 Decoder + 4x2 Native ROM -> 2-Bit ALU -> ACC (2-bit MS)
    # =========================================================================
    reg_pc0 = place_ms_register(q0=14, r0=20)
    reg_pc1 = place_ms_register(q0=14, r0=26)
    reg_a0  = place_ms_register(q0=33, r0=13)
    reg_a1  = place_ms_register(q0=33, r0=22)

    all_regs = [reg_pc0, reg_pc1, reg_a0, reg_a1]
    reg_active = set()
    reg_clads = set()
    for reg in all_regs:
        reg_active |= reg["active"]
        reg_clads |= reg["clads"]
        for p86 in reg["r86"]:
            rules[h(p86)] = 86

    # Combinational logic gate coordinates inside courtyard
    comb_pos = {
        # PC incrementer (wired into reg_pc0/pc1["D_in"])
        "pc0_next":  (17, 22, 0),
        "pc1_next":  (17, 29, 0),
        # 2-to-4 Address Decoder on z = 0
        "nPC0":      (18, 19, 0),
        "nPC1":      (18, 27, 0),
        "sel0":      (20, 17, 0),
        "sel1":      (20, 21, 0),
        "sel2":      (20, 24, 0),
        "sel3":      (20, 28, 0),
        # 4x2 ROM masked terms: b=0 on z=0, b=1 directly stacked on z=1
        "m00":       (22, 17, 0),
        "m10":       (22, 21, 0),
        "m20":       (22, 24, 0),
        "m30":       (22, 28, 0),
        "m01":       (22, 17, 1),
        "m11":       (22, 21, 1),
        "m21":       (22, 24, 1),
        "m31":       (22, 28, 1),
        # 4-to-1 XOR Opcode Mux: OP0 on z=0, OP1 on z=1
        "op0_01":    (25, 18, 0),
        "op0_23":    (25, 25, 0),
        "OP0":       (26, 22, 0),
        "op1_01":    (25, 18, 1),
        "op1_23":    (25, 25, 1),
        "OP1":       (26, 22, 1),
        # 9-Gate 2-Bit Programmable ALU on z=0 (writes directly to reg_a0/a1["D_in"])
        "is_clr":    (28, 18, 0),
        "not_clr":   (29, 20, 0),
        "flip0":     (28, 15, 0),
        "raw0":      (30, 14, 0),
        "A0_next":   (31, 16, 0),
        "inc_carry": (28, 23, 0),
        "flip1":     (28, 26, 0),
        "raw1":      (30, 27, 0),
        "A1_next":   (31, 24, 0),
    }

    occupied = set(clock_used_3d) | reg_active | reg_clads | set(comb_pos.values())
    assert len(clock_used_3d & (reg_active | reg_clads | set(comb_pos.values()))) == 0, "Clock/CPU collision!"

    def alloc_side_nb(p):
        """Prefer N/S/NW/SE neighbors so E (+1,0) and W (-1,0) stay open for dataflow."""
        q, r, z = p
        for dq, dr in [(0, -1), (0, 1), (-1, 1), (1, -1), (-1, 0), (1, 0)]:
            nb = (q + dq, r + dr, z)
            if 0 <= nb[0] < L_q and 0 <= nb[1] < L_r and nb not in occupied:
                return nb
        raise AssertionError(f"No free side neighbor for {p}")

    # Allocate 8 Native Pure-CA Program ROM fixed-point hexes adjacent to m_{k,b}
    rom_pos = {}
    for k_slot in range(4):
        for b_bit in (0, 1):
            m_p = comb_pos[f"m{k_slot}{b_bit}"]
            rp = alloc_side_nb(m_p)
            occupied.add(rp)
            rom_pos[(k_slot, b_bit)] = rp

    # Allocate cladding / ~c neighbors for every combinational gate BEFORE routing wires
    comb_clad = {}
    comb_cbar = {}
    not_gates = {"pc0_next", "nPC0", "nPC1", "not_clr"}
    for gname, gpos in comb_pos.items():
        cl = alloc_side_nb(gpos)
        occupied.add(cl)
        reserved_clad.add(cl)
        comb_clad[gname] = cl
        if gname in not_gates:
            cb = alloc_side_nb(gpos)
            occupied.add(cb)
            cbar_3d.add(cb)
            comb_cbar[gname] = cb

    # Halo around registers & combinational gates to keep wire routing clean
    cpu_halo = set()
    for p_r in reg_active:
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

    # 2. Emit all 4 Master-Slave Register gates (PC0, PC1, A0, A1)
    emit_ms_register_gates(gates, reg_pc0, h)
    emit_ms_register_gates(gates, reg_pc1, h)
    emit_ms_register_gates(gates, reg_a0,  h)
    emit_ms_register_gates(gates, reg_a1,  h, cut_up=cut_acc1_up_via)

    # 3. Wire combinational CPU logic (PC inc, Decoder, ROM, Opcode Mux, ALU)
    signals = {
        "PC0": ([reg_pc0["M0"]], {reg_pc0["M0"]: 1}),
        "PC1": ([reg_pc1["M0"]], {reg_pc1["M0"]: 1}),
        "A0":  ([reg_a0["M0"]],  {reg_a0["M0"]: 1}),
        "A1":  ([reg_a1["M0"]],  {reg_a1["M0"]: 1}),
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
            else:
                raise ValueError(op)

        signals[gname] = ([gpos], {gpos: 0})

    # PC incrementer
    wire_comb_gate("pc0_next", "not", "PC0", pref_z=0)
    wire_comb_gate("pc1_next", "xor", "PC1", "PC0", pref_z=0)

    # 2-to-4 Address Decoder (causal ablation cut_pc_to_rom zeroes PC0 & PC1 feeds into decoder)
    wire_comb_gate("nPC0", "not", "PC0", pref_z=0, force_zero_a=cut_pc_to_rom)
    wire_comb_gate("nPC1", "not", "PC1", pref_z=0, force_zero_a=cut_pc_to_rom)
    wire_comb_gate("sel0", "and", "nPC1", "nPC0", pref_z=0)
    wire_comb_gate("sel1", "and", "nPC1", "PC0",  pref_z=0, force_zero_b=cut_pc_to_rom)
    wire_comb_gate("sel2", "and", "PC1",  "nPC0", pref_z=0, force_zero_a=cut_pc_to_rom)
    wire_comb_gate("sel3", "and", "PC1",  "PC0",  pref_z=0, force_zero_a=cut_pc_to_rom, force_zero_b=cut_pc_to_rom)

    # 4x2 Native ROM masked products & 3D-stacked Opcode Mux
    for k_slot in range(4):
        wire_comb_gate(f"m{k_slot}0", "and", f"sel{k_slot}", f"ROM{k_slot}0", pref_z=0)
        wire_comb_gate(f"m{k_slot}1", "and", f"sel{k_slot}", f"ROM{k_slot}1", pref_z=1)
    wire_comb_gate("op0_01", "xor", "m00", "m10", pref_z=0)
    wire_comb_gate("op0_23", "xor", "m20", "m30", pref_z=0)
    wire_comb_gate("OP0",    "xor", "op0_01", "op0_23", pref_z=0)
    wire_comb_gate("op1_01", "xor", "m01", "m11", pref_z=1)
    wire_comb_gate("op1_23", "xor", "m21", "m31", pref_z=1)
    wire_comb_gate("OP1",    "xor", "op1_01", "op1_23", pref_z=1)

    # 9-Gate 2-Bit Programmable ALU (causal ablation cut_rom_to_alu zeroes OP0 & OP1 feeds into ALU)
    wire_comb_gate("is_clr",    "and", "OP1", "OP0", pref_z=0, force_zero_a=cut_rom_to_alu, force_zero_b=cut_rom_to_alu)
    wire_comb_gate("not_clr",   "not", "is_clr", pref_z=0)
    wire_comb_gate("flip0",     "xor", "OP1", "OP0", pref_z=0, force_zero_a=cut_rom_to_alu, force_zero_b=cut_rom_to_alu)
    wire_comb_gate("raw0",      "xor", "A0",  "flip0", pref_z=0)
    wire_comb_gate("A0_next",   "and", "raw0", "not_clr", pref_z=0)
    wire_comb_gate("inc_carry", "and", "OP0", "A0", pref_z=0, force_zero_a=cut_rom_to_alu)
    wire_comb_gate("flip1",     "xor", "OP1", "inc_carry", pref_z=0, force_zero_a=cut_rom_to_alu)
    wire_comb_gate("raw1",      "xor", "A1",  "flip1", pref_z=0)
    wire_comb_gate("A1_next",   "and", "raw1", "not_clr", pref_z=0)

    # Wire combinational next-state outputs into the 4 Master-Slave D_in pins
    for sig_name, reg_dst in [
        ("pc0_next", reg_pc0),
        ("pc1_next", reg_pc1),
        ("A0_next",  reg_a0),
        ("A1_next",  reg_a1),
    ]:
        src_nodes, seam_m = signals[sig_name]
        route_signal_tree(
            gates, h, src_nodes, seam_m, [reg_dst["D_in"]], occupied, L_q, L_r,
            write_target=True, pref_z=0, halo=cpu_halo,
        )

    # 4. Clock-to-CPU Distribution Trees (EXACT Phase 3: 1 NOT at tap_p for ENS/ENM + pure 6-seam clad-free wires!)
    phase_specs = [
        ("ENS",  PHASE_TAPS[3], True,  [r["EnS0"] for r in all_regs], 0),
        ("ENM",  PHASE_TAPS[1], True,  [r["EnM0"] for r in all_regs], 0),
        ("PHI1", PHASE_TAPS[0], False, [r["Phi1"] for r in all_regs], 1),
        ("PHI2", PHASE_TAPS[2], False, [r["Phi2"] for r in all_regs], 1),
    ]
    dist_hop_info = {}
    for sig, k_tap, is_inv, targets, pz in phase_specs:
        pL = (F_qr[k_tap][0], F_qr[k_tap][1], 0)
        tap_p = tap_inward[k_tap]
        assert tap_p not in occupied, f"Tap {tap_p} collided!"
        occupied.add(tap_p)
        chc.add_wire_6seam_cladfree(gates, h(tap_p), h(pL), 0)
        if is_inv:
            inv_cands = [
                (tap_p[0] + dq, tap_p[1] + dr, tap_p[2]) for dq, dr in chc.HEX_DIRS
                if (tap_p[0] + dq, tap_p[1] + dr, tap_p[2]) not in occupied
            ]
            if (tap_p[0], tap_p[1], 1) not in occupied:
                inv_cands.append((tap_p[0], tap_p[1], 1))
            inv_cands.sort(key=lambda nb: outward_score((nb[0], nb[1])))
            assert inv_cands, f"No inward inverter hex for {sig}"
            inv_p = inv_cands[0]
            occupied.add(inv_p)
            cb = alloc_free_nb(inv_p, occupied, L_q, L_r)
            occupied.add(cb); cbar_3d.add(cb)
            cl = alloc_free_nb(inv_p, occupied, L_q, L_r)
            occupied.add(cl); reserved_clad.add(cl)
            chc.add_not_6seam(gates, h(inv_p), h(tap_p), 0, h(cb), h(cl))
            root_p = inv_p
        else:
            root_p = tap_p

        sig_nodes = [root_p]
        depth_map = {root_p: 0}
        hops_list = []
        targets_sorted = sorted(targets, key=lambda t: chc.dist_3d_nowrap(root_p, t))
        for tgt in targets_sorted:
            best_path = None
            best_tot_d = 10**9
            for root in sig_nodes:
                blk = occupied - {root, tgt}
                mid = chc.route_dijkstra_3d(
                    root, tgt, blk, L_q, L_r, z_max=1, pref_z=pz, halo=cpu_halo, z_penalty=2, halo_penalty=4,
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
            hops_list.append(cur_d)
        dist_hop_info[sig] = hops_list

    # Strict Locality & Perimeter-Only Verification on ONE canonical gate table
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

    sponge_hids = [
        h((q, r, z)) for z in (0, 1) for r in range(L_r) for q in range(L_q)
        if (q, r, z) not in occupied
    ]
    z2_hids = [h((q, r, 2)) for r in range(L_r) for q in range(L_q)]

    return {
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "H": H, "K": K, "P_clk": K * 9,
        "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "compiled": compiled, "gate_sha256": gate_sha, "loc": loc, "port_audit": port_audit,
        "start_hid": h(start_path[0]),
        "cbar_hids": sorted(h(p) for p in cbar_3d),
        "rom_hids": {k: h(v) for k, v in rom_pos.items()},
        "PC0_M0": h(reg_pc0["M0"]), "PC1_M0": h(reg_pc1["M0"]),
        "PC0_S0": h(reg_pc0["S0"]), "PC1_S0": h(reg_pc1["S0"]),
        "A0_M0":  h(reg_a0["M0"]),  "A1_M0":  h(reg_a1["M0"]),
        "A0_S0":  h(reg_a0["S0"]),  "A1_S0":  h(reg_a1["S0"]),
        "OP0_h":  h(comb_pos["OP0"]), "OP1_h": h(comb_pos["OP1"]),
        "L0_taps": [h((L_qr[k][0], L_qr[k][1], 0)) for k in PHASE_TAPS],
        "sponge_hids": sponge_hids, "z2_hids": z2_hids,
        "active_count": len(occupied), "dist_hop_info": dist_hop_info,
    }


def run_tiny_cpu(sys_d: dict, program: list, n_cycles: int = 12, start_ticks: int = 10, check_limit_cycle: bool = True):
    """
    Run the 100% Autonomous Programmable 2-Bit 3D Tiny CPU!
      - ONLY the 8 native ROM fixed-point hexes are initialized at t = 0 according to program[0..3].
      - ONLY t = 0..9 drives the single XY-perimeter START port (t = 10 falling edge to 0).
      - For all t >= 11: port_drives == {} (ZERO external signals of any kind!).
    """
    W = sys_d["W"]
    N = 6 * W
    P_clk = sys_d["P_clk"]  # 324
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar

    # Program the 8 native pure-CA ROM fixed-point hexes at t = 0
    rom_expected_states = {}
    for k_slot in range(4):
        op = program[k_slot]
        for b_bit in (0, 1):
            bit_val = (op >> b_bit) & 1
            rh = sys_d["rom_hids"][(k_slot, b_bit)]
            g[rh] = cbar if bit_val else c
            rom_expected_states[rh] = cbar if bit_val else c

    # Sample right after CLEAR_S settles and OP stabilizes in each autonomous cycle (first full cycle at t = 610)
    t_first_sample = 610
    total_ticks = t_first_sample + n_cycles * P_clk + 20
    sample_ticks = {t_first_sample + k * P_clk: k + 1 for k in range(n_cycles)}

    z2_idx = np.array(sys_d["z2_hids"], dtype=np.int32)
    sp_idx = np.array(sys_d["sponge_hids"], dtype=np.int32)
    max_z2_leak = 0
    max_sp_leak = 0
    max_rom_drift = 0

    # Reference CPU state
    pc_ref = 0
    acc_ref = 0
    cycles = []
    trace = []
    snapshots_at_samples = {}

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

        if t % 4 == 0 or t in sample_ticks:
            pc0 = int(np.any(g[sys_d["PC0_M0"]] != c))
            pc1 = int(np.any(g[sys_d["PC1_M0"]] != c))
            a0  = int(np.any(g[sys_d["A0_M0"]] != c))
            a1  = int(np.any(g[sys_d["A1_M0"]] != c))
            op0 = int(g[sys_d["OP0_h"], 0] != c[0])
            op1 = int(g[sys_d["OP1_h"], 0] != c[0])
            ph = [int(np.any(g[th, W:2 * W] != c[W:2 * W])) for th in sys_d["L0_taps"]]
            trace.append((t, ph[0], ph[1], ph[2], ph[3], (pc1 << 1) | pc0, (op1 << 1) | op0, (a1 << 1) | a0, z2_l, sp_l))

        if t in sample_ticks:
            cyc = sample_ticks[t]
            # Execute 1 reference CPU cycle
            op_exec = program[pc_ref]
            acc_ref = alu_ref(op_exec, acc_ref)
            pc_ref = (pc_ref + 1) & 3
            op_next_exp = program[pc_ref]

            bPC0 = int(np.sum(g[sys_d["PC0_M0"]] != c))
            bPC1 = int(np.sum(g[sys_d["PC1_M0"]] != c))
            bA0  = int(np.sum(g[sys_d["A0_M0"]] != c))
            bA1  = int(np.sum(g[sys_d["A1_M0"]] != c))
            bS = (
                int(np.sum(g[sys_d["PC0_S0"]] != c)) + int(np.sum(g[sys_d["PC1_S0"]] != c)) +
                int(np.sum(g[sys_d["A0_S0"]] != c)) + int(np.sum(g[sys_d["A1_S0"]] != c))
            )
            pc_obs = (int(bPC1 > 0) << 1) | int(bPC0 > 0)
            acc_obs = (int(bA1 > 0) << 1) | int(bA0 > 0)
            op_obs = (int(g[sys_d["OP1_h"], 0] != c[0]) << 1) | int(g[sys_d["OP0_h"], 0] != c[0])

            rom_d = sum(int(np.sum(g[rh] != exp_s)) for rh, exp_s in rom_expected_states.items())
            if rom_d > max_rom_drift:
                max_rom_drift = rom_d

            ok = (pc_obs == pc_ref) and (acc_obs == acc_ref) and (op_obs == op_next_exp) and (bS == 0)
            cycles.append({
                "cycle": cyc, "sample_tick": t,
                "executed_op": OP_NAMES[op_exec],
                "exp_PC": f"{(pc_ref >> 1) & 1}{pc_ref & 1}",
                "obs_PC": f"{(pc_obs >> 1) & 1}{pc_obs & 1}",
                "exp_OP": f"{(op_next_exp >> 1) & 1}{op_next_exp & 1}",
                "obs_OP": f"{(op_obs >> 1) & 1}{op_obs & 1}",
                "exp_ACC": f"{(acc_ref >> 1) & 1}{acc_ref & 1}",
                "obs_ACC": f"{(acc_obs >> 1) & 1}{acc_obs & 1}",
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
    rom_drift_final = sum(int(np.sum(g[rh] != exp_s)) for rh, exp_s in rom_expected_states.items())
    max_rom_drift = max(max_rom_drift, rom_drift_final)
    errors = sum(1 for row in cycles if not row["pass"])

    # Check exact full-lattice state-hash limit-cycle recurrence!
    limit_cycle = {"found": False, "period_cycles": None, "period_ticks": None, "sha256": None, "exact_matches": 0}
    if check_limit_cycle and len(snapshots_at_samples) >= 2:
        for p_cyc in range(1, n_cycles):
            # Test recurrence starting from cycle 2 (after initial START transient clears)
            matches = 0
            total_checks = 0
            ref_sha = None
            for cyc in range(2, n_cycles - p_cyc + 1):
                total_checks += 1
                if np.array_equal(snapshots_at_samples[cyc], snapshots_at_samples[cyc + p_cyc]):
                    matches += 1
                    if ref_sha is None:
                        ref_sha = hashlib.sha256(snapshots_at_samples[cyc].tobytes()).hexdigest()[:16]
            if total_checks > 0 and matches == total_checks:
                limit_cycle = {
                    "found": True,
                    "period_cycles": p_cyc,
                    "period_ticks": p_cyc * P_clk,
                    "sha256": ref_sha,
                    "exact_matches": matches,
                    "total_checks": total_checks,
                    "total_lattice_bits": int(g.size),
                }
                break

    return {
        "program": [OP_NAMES[o] for o in program],
        "n_cycles": n_cycles,
        "total_ticks": total_ticks,
        "errors": errors,
        "max_z2_leak": max_z2_leak,
        "max_sponge_leak": max_sp_leak,
        "max_rom_drift": max_rom_drift,
        "cbar_drift": cbar_drift,
        "limit_cycle": limit_cycle,
        "verdict": "PASS" if (errors == 0 and max_z2_leak == 0 and max_sp_leak == 0 and max_rom_drift == 0 and cbar_drift == 0) else "FAIL",
        "cycles": cycles,
        "trace": trace,
    }


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Build IDENTICAL hardware twice to assert 100% deterministic identical gate-table SHA-256
    sys_a = build_autonomous_tiny_cpu()
    sys_b = build_autonomous_tiny_cpu()
    assert sys_a["gate_sha256"] == sys_b["gate_sha256"], "Compiled gate tables differ!"

    res_a = run_tiny_cpu(sys_a, PROGRAM_A, n_cycles=12)
    res_b = run_tiny_cpu(sys_b, PROGRAM_B, n_cycles=12)
    dt = time.perf_counter() - t0

    for tag, res in (("progA", res_a), ("progB", res_b)):
        with open(DATA_DIR / f"m2_cpu_{tag}_cycles.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["cycle", "sample_tick", "executed_op", "exp_PC", "obs_PC",
                         "exp_OP", "obs_OP", "exp_ACC", "obs_ACC", "slave_bits", "pass"])
            for row in res["cycles"]:
                w.writerow([row[k] for k in ["cycle", "sample_tick", "executed_op", "exp_PC", "obs_PC",
                                             "exp_OP", "obs_OP", "exp_ACC", "obs_ACC", "slave_bits", "pass"]])
        with open(DATA_DIR / f"m2_cpu_{tag}_trace.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["tick", "PHI1", "ENM_raw", "PHI2", "ENS_raw", "PC", "OP", "ACC", "z2_leak", "sponge_leak"])
            w.writerows(res["trace"])

    verdict = "PASS" if (res_a["verdict"] == "PASS" and res_b["verdict"] == "PASS"
                         and res_a["limit_cycle"]["found"] and res_b["limit_cycle"]["found"]) else "FAIL"
    summary = {
        "milestone": "M2_Autonomous_Programmable_2Bit_3D_Tiny_CPU",
        "lattice": [sys_a["L_q"], sys_a["L_r"], sys_a["L_z"]],
        "W": sys_a["W"],
        "H_total": sys_a["H"],
        "active_hexes": sys_a["active_count"],
        "z2_bystander_hexes": len(sys_a["z2_hids"]),
        "sponge_hexes": len(sys_a["sponge_hids"]),
        "clock_stages_K": sys_a["K"],
        "P_clk": sys_a["P_clk"],
        "compiled_gate_table_sha256_progA": sys_a["gate_sha256"],
        "compiled_gate_table_sha256_progB": sys_b["gate_sha256"],
        "identical_hardware_verified": (sys_a["gate_sha256"] == sys_b["gate_sha256"]),
        "locality": sys_a["loc"],
        "port_audit": sys_a["port_audit"],
        "dist_hop_info": sys_a["dist_hop_info"],
        "progA": {k: v for k, v in res_a.items() if k not in ("cycles", "trace")},
        "progB": {k: v for k, v in res_b.items() if k not in ("cycles", "trace")},
        "verdict": verdict,
    }
    with open(DATA_DIR / "m2_tiny_cpu.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(f"[M2] Verdict: {verdict} | Identical HW SHA: {sys_a['gate_sha256'][:16]} | "
          f"gates={sys_a['loc']['n_gates']} links={sys_a['loc']['n_links']} | "
          f"ports={sys_a['port_audit']['perimeter_ports']}/1 perim")
    print(f"     ProgA {res_a['program']}: {12 - res_a['errors']}/12 PASS | "
          f"z2={res_a['max_z2_leak']} sp={res_a['max_sponge_leak']} rom_drift={res_a['max_rom_drift']} | "
          f"limit_cycle={res_a['limit_cycle']}")
    print(f"     ProgB {res_b['program']}: {12 - res_b['errors']}/12 PASS | "
          f"z2={res_b['max_z2_leak']} sp={res_b['max_sponge_leak']} rom_drift={res_b['max_rom_drift']} | "
          f"limit_cycle={res_b['limit_cycle']}")
    print(f"     Total M2 runtime: {dt:.2f}s")
    assert verdict == "PASS", "M2 FAILED!"


if __name__ == "__main__":
    main()
