#!/usr/bin/env python3
"""
exp_m1_branch_ram.py — Milestone 1: Conditional Branching PC + Zero-Flag + Writable 2-Bit RAM
=============================================================================================
Author: Jamie McGhee

ARCHITECTURE (34x28x3 = 2,856 hexes, W = 4, N = 24):
  - Six live P = 2 Single-MAJ Master-Slave 3D registers on floors z = 0, 1:
      PC (PC1, PC0), ACC (A1, A0), RAM (R1, R0)
  - Strictly local pure-CA combinational datapath (33 static local 3-arm XOR/MAJ gates):
      * Zero-flag Z = (~A0) & (~A1) + Conditional Branching PC (+2 on JZ_SKIP & Z, else +1)
      * 3-bit Opcode ALU gating + 9-gate 2-bit ALU (NOP, INC, INV, CLR)
      * Atomic 2-bit Writable 3D RAM exchange SWAP_RAM (ACC <-> RAM)
  - 100% XY-perimeter host-driven ports (7 ports: OP0, OP1, OP2, PHI1, ENM, PHI2, ENS;
    0 interior ports), routed strictly via d = 1, dz <= 1 pure-CA wires.
  - Live untouched z = 2 bystander floor (952 hexes, 0 bits leak) and sponges (0 bits leak).
  - Continuous 24-cycle live run (zero host-side state resets) verifying:
      * 8/8 JZ_SKIP (PC, ACC==00) branch transitions (4 TAKEN +2, 4 NOT-TAKEN +1)
      * 8 atomic SWAP_RAM exchanges across distinct 2-bit values
      * NOP / INC / INV / CLR sanity
"""

import os
import csv
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p5_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase5/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase5")).resolve()
DATA_DIR = PHASE_DATA

OP_NOP = 0
OP_INC = 1
OP_INV = 2
OP_CLR = 3
OP_JZ  = 4
OP_SWP = 5

OP_NAMES = {
    OP_NOP: "NOP",
    OP_INC: "INC",
    OP_INV: "INV",
    OP_CLR: "CLR",
    OP_JZ:  "JZ_SKIP",
    OP_SWP: "SWAP_RAM",
}


def cpu_step_ref(op: int, pc: int, acc: int, ram: int):
    """Exact architectural reference for the 6-opcode Phase 5 ISA."""
    if op == OP_NOP:
        return (pc + 1) & 3, acc, ram
    if op == OP_INC:
        return (pc + 1) & 3, (acc + 1) & 3, ram
    if op == OP_INV:
        return (pc + 1) & 3, (~acc) & 3, ram
    if op == OP_CLR:
        return (pc + 1) & 3, 0, ram
    if op == OP_JZ:
        step = 2 if acc == 0 else 1
        return (pc + step) & 3, acc, ram
    if op == OP_SWP:
        return (pc + 1) & 3, ram, acc
    raise ValueError(f"Invalid opcode {op}")


def place_ms_register(q0: int, r0: int) -> dict:
    """Place a compact 1-bit Master-Slave 3D latch block anchored at (q0, r0)."""
    sh = lambda dq, dr, z: (q0 + dq, r0 + dr, z)
    reg = {
        "M0":     sh(1, 1, 0),
        "M1":     sh(1, 1, 1),
        "S0":     sh(0, 2, 0),
        "S1":     sh(0, 2, 1),
        "EnM0":   sh(1, 0, 0),
        "EnM1":   sh(1, 0, 1),
        "EnS0":   sh(-1, 2, 0),
        "EnS1":   sh(-1, 2, 1),
        "G2":     sh(0, 1, 1),
        "Phi2":   sh(-1, 1, 1),
        "G1":     sh(1, 2, 1),
        "Phi1":   sh(2, 2, 1),
        "D_in":   sh(1, 2, 0),
        "Clad0":  sh(0, 1, 0),
        "CladM1": sh(2, 1, 1),
        "CladS1": sh(0, 3, 1),
        "CladG1": sh(1, 3, 1),
        "CladG2": sh(0, 0, 1),
    }
    reg["active"] = {
        reg[k] for k in (
            "M0", "M1", "S0", "S1", "EnM0", "EnM1", "EnS0", "EnS1",
            "G2", "Phi2", "G1", "Phi1", "D_in",
        )
    }
    reg["clads"] = {reg[k] for k in ("Clad0", "CladM1", "CladS1", "CladG1", "CladG2")}
    reg["r86"] = {reg["M1"], reg["S1"]}
    return reg


def emit_ms_register_gates(gates: list, reg: dict, h, cut_up: bool = False):
    """Append all Master-Slave latch, capture/transfer AND, and EnM/EnS z-via gates."""
    chc.add_single_maj_latch_gates(
        gates, h(reg["M0"]), h(reg["M1"]), h(reg["EnM0"]), h(reg["EnM1"]),
        h(reg["Clad0"]), h(reg["CladM1"]), h(reg["G2"]), 0, cut_up=cut_up,
    )
    chc.add_single_maj_latch_gates(
        gates, h(reg["S0"]), h(reg["S1"]), h(reg["EnS0"]), h(reg["EnS1"]),
        h(reg["Clad0"]), h(reg["CladS1"]), h(reg["G1"]), 0,
    )
    gates.append((((h(reg["D_in"]), 0), (h(reg["Phi1"]), 0), (h(reg["CladG1"]), 0)), (h(reg["G1"]), 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((h(reg["G1"]), s), (h(reg["CladG1"]), 0), (h(reg["CladG1"]), 1)), (h(reg["G1"]), s), "maj"))
    gates.append((((h(reg["S1"]), 0), (h(reg["Phi2"]), 0), (h(reg["CladG2"]), 0)), (h(reg["G2"]), 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((h(reg["G2"]), s), (h(reg["CladG2"]), 0), (h(reg["CladG2"]), 1)), (h(reg["G2"]), s), "maj"))
    for src_k, dst_k in (("EnM0", "EnM1"), ("EnS0", "EnS1")):
        for s in range(6):
            gates.append((((h(reg[src_k]), s),) * 3, (h(reg[dst_k]), s), "xor"))


def alloc_free_nb(p: tuple, occupied: set, L_q: int, L_r: int, prefer_set: set = None):
    """Find a free in-bounds horizontal d=1 neighbor of p=(q,r,z)."""
    q, r, z = p
    cands = [
        (q + dq, r + dr, z) for dq, dr in chc.HEX_DIRS
        if 0 <= q + dq < L_q and 0 <= r + dr < L_r and (q + dq, r + dr, z) not in occupied
    ]
    if prefer_set is not None:
        for nb in cands:
            if nb in prefer_set:
                return nb
    assert cands, f"No free d=1 neighbor for {p}"
    return cands[0]


def route_signal_tree(
    gates: list,
    h,
    source_nodes: list,
    source_seam_map: dict,
    targets: list,
    occupied: set,
    L_q: int,
    L_r: int,
    write_target: bool = True,
    pref_z: int = 0,
    halo: set = None,
):
    """Route a signal from existing source_nodes to each target via d=1, dz<=1 clad-free wires."""
    sig_nodes = source_nodes
    endpoints = []
    hops_list = []

    for tgt in targets:
        if not write_target:
            adj = [sn for sn in sig_nodes if chc.dist_3d_nowrap(sn, tgt) == 1]
            if adj:
                endpoints.append(adj[0])
                hops_list.append(0)
                continue

        best_path = None
        for root in sig_nodes:
            blk = occupied - {root, tgt}
            mid = chc.route_dijkstra_3d(
                root, tgt, blk, L_q, L_r, z_max=1, pref_z=pref_z, halo=halo, z_penalty=2, halo_penalty=8,
            )
            if mid is not None:
                cand = [root] + mid + [tgt]
                if best_path is None or len(cand) < len(best_path):
                    best_path = cand
        assert best_path is not None, f"Failed to route signal from {sig_nodes[0]} to {tgt}"

        limit = len(best_path) if write_target else len(best_path) - 1
        for j in range(1, limit):
            src_p, dst_p = best_path[j - 1], best_path[j]
            src_s = source_seam_map.get(src_p, 0)
            chc.add_wire_6seam_cladfree(gates, h(dst_p), h(src_p), src_s)
            occupied.add(dst_p)
            sig_nodes.append(dst_p)
        end_p = best_path[limit - 1]
        endpoints.append(end_p)
        hops_list.append(limit - 1)
    return endpoints, hops_list


def build_m1_branch_ram():
    """
    Build Milestone 1: Conditional Branching PC + Zero-Flag + ALU + Writable 2-Bit RAM
    on a 30x26x3 lattice with 7 XY-perimeter host ports (0 interior ports).
    """
    L_q, L_r, L_z = 34, 28, 3
    W = 4
    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    # 6 Master-Slave registers (spaced generously across 3 columns x 2 rows)
    reg_pc0 = place_ms_register(q0=4,  r0=4)
    reg_pc1 = place_ms_register(q0=4,  r0=20)
    reg_a0  = place_ms_register(q0=17, r0=4)
    reg_a1  = place_ms_register(q0=17, r0=20)
    reg_r0  = place_ms_register(q0=29, r0=4)
    reg_r1  = place_ms_register(q0=29, r0=20)
    all_regs = [reg_pc0, reg_pc1, reg_a0, reg_a1, reg_r0, reg_r1]

    # 33 Combinational gates on z = 0 (and z = 1 where helpful)
    comb_pos = {
        # Zero flag & Conditional Branching PC (12 gates, z=0)
        "nA0":         (14, 8,  0),
        "nA1":         (14, 18, 0),
        "Z":           (12, 13, 0),
        "nOP0":        (3,  11, 0),
        "is_jz":       (6,  11, 0),
        "take_br":     (9,  12, 0),
        "inc_pc0":     (9,  9,  0),
        "pc0_next":    (6,  8,  0),
        "nPC0":        (6,  14, 0),
        "hold_pc1":    (9,  15, 0),
        "inc_pc1":     (9,  18, 0),
        "pc1_next":    (9,  21, 0),
        # ALU opcode gating + 9-gate ALU (12 gates, z=1)
        "is_alu":      (10, 14, 1),
        "alu_op0":     (13, 10, 1),
        "alu_op1":     (13, 15, 1),
        "is_clr":      (16, 12, 1),
        "not_clr":     (19, 12, 1),
        "flip0":       (16, 9,  1),
        "raw0":        (19, 9,  1),
        "alu_A0":      (22, 9,  1),
        "inc_carry":   (16, 16, 1),
        "flip1":       (19, 16, 1),
        "raw1":        (22, 16, 1),
        "alu_A1":      (22, 19, 1),
        # Atomic 2-bit SWAP_RAM (9 gates, z=0)
        "is_swap":     (22, 13, 0),
        "diff0":       (26, 9,  0),
        "swap_delta0": (25, 12, 0),
        "A0_next":     (22, 6,  0),
        "R0_next":     (26, 6,  0),
        "diff1":       (26, 18, 0),
        "swap_delta1": (25, 15, 0),
        "A1_next":     (22, 22, 0),
        "R1_next":     (26, 22, 0),
    }

    # 7 XY-perimeter host ports (strictly on q in {0, 29} or r in {0, 25})
    ports = {
        "OP0":  (0,  9,  0),
        "OP1":  (0,  13, 0),
        "OP2":  (0,  17, 0),
        "PHI1": (33, 10, 1),
        "ENM":  (16, 0,  0),
        "PHI2": (0,  27, 1),
        "ENS":  (16, 27, 0),
    }

    occupied = set(ports.values()) | set(comb_pos.values())
    clads_3d = set()
    for reg in all_regs:
        assert len(occupied & (reg["active"] | reg["clads"])) == 0, f"Register collision!"
        occupied |= reg["active"] | reg["clads"]
        clads_3d |= reg["clads"]
        for p86 in reg["r86"]:
            rules[h(p86)] = 86

    gates = []
    cbar_3d = set()
    for reg in all_regs:
        emit_ms_register_gates(gates, reg, h)

    NOT_GATES = {"nA0", "nA1", "nOP0", "inc_pc0", "nPC0", "inc_pc1", "is_alu", "not_clr"}
    comb_clad = {}
    comb_cbar = {}
    for gname, gpos in comb_pos.items():
        cl = alloc_free_nb(gpos, occupied, L_q, L_r)
        occupied.add(cl)
        clads_3d.add(cl)
        comb_clad[gname] = cl
        if gname in NOT_GATES:
            cb = alloc_free_nb(gpos, occupied, L_q, L_r)
            occupied.add(cb)
            cbar_3d.add(cb)
            comb_cbar[gname] = cb

    # Signal registry: name -> (list of source_nodes, source_seam_map)
    signals = {
        "OP0": ([ports["OP0"]], {ports["OP0"]: 0}),
        "OP1": ([ports["OP1"]], {ports["OP1"]: 0}),
        "OP2": ([ports["OP2"]], {ports["OP2"]: 0}),
        "PC0": ([reg_pc0["M0"]], {reg_pc0["M0"]: 1}),
        "PC1": ([reg_pc1["M0"]], {reg_pc1["M0"]: 1}),
        "A0":  ([reg_a0["M0"]],  {reg_a0["M0"]: 1}),
        "A1":  ([reg_a1["M0"]],  {reg_a1["M0"]: 1}),
        "R0":  ([reg_r0["M0"]],  {reg_r0["M0"]: 1}),
        "R1":  ([reg_r1["M0"]],  {reg_r1["M0"]: 1}),
    }

    # Reserve halo around register pins & comb gates so earlier wires don't seal off D_in / EnM / EnS / Phi pins
    cpu_halo = set()
    pin_pts = list(comb_pos.values())
    for reg in all_regs:
        for pk in ("M0", "D_in", "EnM0", "EnS0", "Phi1", "Phi2"):
            pin_pts.append(reg[pk])
    for qp, rp, zp in pin_pts:
        for dq, dr in chc.HEX_DIRS:
            nb = (qp + dq, rp + dr, zp)
            if 0 <= nb[0] < L_q and 0 <= nb[1] < L_r:
                cpu_halo.add(nb)

    def wire_gate(gname, op, src_a, src_b=None, pref_z=0):
        gpos = comb_pos[gname]
        na, sma = signals[src_a]
        eps_a, _ = route_signal_tree(gates, h, na, sma, [gpos], occupied, L_q, L_r, write_target=False, pref_z=pref_z, halo=cpu_halo)
        ep_a = eps_a[0]
        sa = sma.get(ep_a, 0)
        if op == "not":
            chc.add_not_6seam(gates, h(gpos), h(ep_a), sa, h(comb_cbar[gname]), h(comb_clad[gname]))
        else:
            nb, smb = signals[src_b]
            eps_b, _ = route_signal_tree(gates, h, nb, smb, [gpos], occupied, L_q, L_r, write_target=False, pref_z=pref_z, halo=cpu_halo)
            ep_b = eps_b[0]
            sb = smb.get(ep_b, 0)
            if op == "and":
                chc.add_and_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(comb_clad[gname]))
            elif op == "xor":
                chc.add_xor_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(comb_clad[gname]))
            else:
                raise ValueError(op)
        signals[gname] = ([gpos], {gpos: 0})

    # 1. Zero-flag & Conditional Branching PC
    wire_gate("nA0",      "not", "A0",      pref_z=0)
    wire_gate("nA1",      "not", "A1",      pref_z=0)
    wire_gate("Z",        "and", "nA0",     "nA1",     pref_z=0)
    wire_gate("nOP0",     "not", "OP0",     pref_z=0)
    wire_gate("is_jz",    "and", "OP2",     "nOP0",    pref_z=0)
    wire_gate("take_br",  "and", "is_jz",   "Z",       pref_z=0)
    wire_gate("inc_pc0",  "not", "take_br", pref_z=0)
    wire_gate("pc0_next", "xor", "PC0",     "inc_pc0", pref_z=0)
    wire_gate("nPC0",     "not", "PC0",     pref_z=0)
    wire_gate("hold_pc1", "and", "inc_pc0", "nPC0",    pref_z=0)
    wire_gate("inc_pc1",  "not", "hold_pc1", pref_z=0)
    wire_gate("pc1_next", "xor", "PC1",     "inc_pc1", pref_z=0)

    # 2. ALU opcode gating + 9-gate ALU
    wire_gate("is_alu",    "not", "OP2",     pref_z=1)
    wire_gate("alu_op0",   "and", "is_alu",  "OP0",       pref_z=1)
    wire_gate("alu_op1",   "and", "is_alu",  "OP1",       pref_z=1)
    wire_gate("is_clr",    "and", "alu_op1", "alu_op0",   pref_z=1)
    wire_gate("not_clr",   "not", "is_clr",  pref_z=1)
    wire_gate("flip0",     "xor", "alu_op1", "alu_op0",   pref_z=1)
    wire_gate("raw0",      "xor", "A0",      "flip0",     pref_z=1)
    wire_gate("alu_A0",    "and", "raw0",    "not_clr",   pref_z=1)
    wire_gate("inc_carry", "and", "alu_op0", "A0",        pref_z=1)
    wire_gate("flip1",     "xor", "alu_op1", "inc_carry", pref_z=1)
    wire_gate("raw1",      "xor", "A1",      "flip1",     pref_z=1)
    wire_gate("alu_A1",    "and", "raw1",    "not_clr",   pref_z=1)

    # 3. Atomic 2-bit SWAP_RAM
    wire_gate("is_swap",     "and", "OP2",     "OP0",         pref_z=0)
    wire_gate("diff0",       "xor", "A0",      "R0",          pref_z=0)
    wire_gate("swap_delta0", "and", "is_swap", "diff0",       pref_z=0)
    wire_gate("A0_next",     "xor", "alu_A0",  "swap_delta0", pref_z=0)
    wire_gate("R0_next",     "xor", "R0",      "swap_delta0", pref_z=0)
    wire_gate("diff1",       "xor", "A1",      "R1",          pref_z=0)
    wire_gate("swap_delta1", "and", "is_swap", "diff1",       pref_z=0)
    wire_gate("A1_next",     "xor", "alu_A1",  "swap_delta1", pref_z=0)
    wire_gate("R1_next",     "xor", "R1",      "swap_delta1", pref_z=0)

    # 4. Route next-state signals to all 6 register D_in pins
    for sname, reg in [
        ("pc0_next", reg_pc0), ("pc1_next", reg_pc1),
        ("A0_next",  reg_a0),  ("A1_next",  reg_a1),
        ("R0_next",  reg_r0),  ("R1_next",  reg_r1),
    ]:
        sn, sm = signals[sname]
        route_signal_tree(gates, h, sn, sm, [reg["D_in"]], occupied, L_q, L_r, write_target=True, pref_z=0, halo=cpu_halo)

    # 5. Route 4 XY-perimeter clock/enable trees to all 6 registers (z=0 enables first, sorted by distance)
    for sig, pin_k, pz in [
        ("ENS",  "EnS0", 0),
        ("ENM",  "EnM0", 0),
        ("PHI1", "Phi1", 1),
        ("PHI2", "Phi2", 1),
    ]:
        pt = ports[sig]
        tgts = sorted([r[pin_k] for r in all_regs], key=lambda t: chc.dist_3d_nowrap(pt, t))
        route_signal_tree(
            gates, h, [pt], {pt: 0}, tgts,
            occupied, L_q, L_r, write_target=True, pref_z=pz, halo=cpu_halo,
        )

    loc = chc.verify_gate_locality(gates, coords)
    port_audit = chc.verify_perimeter_only_ports([h(p) for p in ports.values()], coords, L_q, L_r)
    assert port_audit["interior_ports"] == 0 and port_audit["perimeter_ports"] == 7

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
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "H": H,
        "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "compiled": compiled, "gate_sha256": gate_sha, "loc": loc, "port_audit": port_audit,
        "ports_h": {k: h(v) for k, v in ports.items()},
        "cbar_hids": sorted(h(p) for p in cbar_3d),
        "sponge_hids": sponge_hids, "z2_hids": z2_hids,
        "PC0_M0": h(reg_pc0["M0"]), "PC1_M0": h(reg_pc1["M0"]),
        "A0_M0":  h(reg_a0["M0"]),  "A1_M0":  h(reg_a1["M0"]),
        "R0_M0":  h(reg_r0["M0"]),  "R1_M0":  h(reg_r1["M0"]),
        "slave_M0s": [h(r["S0"]) for r in all_regs],
        "Z_h": h(comb_pos["Z"]),
        "take_br_h": h(comb_pos["take_br"]),
    }


def run_m1(sys_d: dict):
    W = sys_d["W"]
    N = 6 * W
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar

    # Continuous 24-cycle live sequence covering:
    #   - All 4 JZ_SKIP TAKEN (+2) cases: PC in {00, 10, 01, 11} with ACC == 00
    #   - All 4 JZ_SKIP NOT-TAKEN (+1) cases: PC in {10, 11, 00, 01} with ACC == 01
    #   - 8 atomic SWAP_RAM exchanges across distinct (ACC, RAM) pairs + INC/INV/CLR/NOP
    op_seq = [
        # 4 JZ_SKIP TAKEN (+2): PC 00->10, 10->00, NOP 00->01, JZ 01->11, JZ 11->01
        OP_JZ, OP_JZ, OP_NOP, OP_JZ, OP_JZ,
        # INC (ACC=01, PC=10), then 4 JZ_SKIP NOT-TAKEN (+1): PC 10->11, 11->00, 00->01, 01->10
        OP_INC, OP_JZ, OP_JZ, OP_JZ, OP_JZ,
        # SWAP_RAM suite across distinct 2-bit values:
        # (01,00)->(00,01)->(01,00)->(00,01)
        OP_SWP, OP_SWP, OP_SWP,
        # INC, INC -> (10,01); SWAP -> (01,10); SWAP -> (10,01)
        OP_INC, OP_INC, OP_SWP, OP_SWP,
        # INC -> (11,01); SWAP -> (01,11); INV -> (10,11); SWAP -> (11,10); SWAP -> (10,11)
        OP_INC, OP_SWP, OP_INV, OP_SWP, OP_SWP,
        # CLR -> (00,11); SWAP -> (11,00)
        OP_CLR, OP_SWP,
    ]

    T_CYC = 1020
    p = sys_d["ports_h"]
    z2_idx = np.array(sys_d["z2_hids"], dtype=np.int32)
    sp_idx = np.array(sys_d["sponge_hids"], dtype=np.int32)
    max_z2_leak = 0
    max_sp_leak = 0

    t_global = 0
    # 200-tick warm-up with ENM=1, ENS=1 so internal control wires settle to 1
    for _ in range(200):
        drives = {p["OP0"]: 0, p["OP1"]: 0, p["OP2"]: 0, p["PHI1"]: 0, p["ENM"]: 1, p["PHI2"]: 0, p["ENS"]: 1}
        g = chc.step_3d_single_snapshot(
            g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"],
            sys_d["compiled"], drives, c,
        )
        t_global += 1

    pc_ref, acc_ref, ram_ref = 0, 0, 0
    jz_cases_seen = set()
    swap_pairs_seen = set()
    cycles = []
    trace = []

    for cyc_idx, op in enumerate(op_seq, start=1):
        op0 = op & 1
        op1 = (op >> 1) & 1
        op2 = (op >> 2) & 1
        pc_in, acc_in, ram_in = pc_ref, acc_ref, ram_ref
        pc_exp, acc_exp, ram_exp = cpu_step_ref(op, pc_in, acc_in, ram_in)

        if op == OP_JZ:
            jz_cases_seen.add((pc_in, int(acc_in == 0)))
        if op == OP_SWP and acc_in != ram_in:
            swap_pairs_seen.add((acc_in, ram_in))

        for dt in range(T_CYC):
            phi1 = 1 if 220 <= dt < 250 else 0
            enm  = 0 if 390 <= dt < 460 else 1
            phi2 = 1 if 580 <= dt < 610 else 0
            ens  = 0 if 740 <= dt < 820 else 1
            drives = {
                p["OP0"]: op0, p["OP1"]: op1, p["OP2"]: op2,
                p["PHI1"]: phi1, p["ENM"]: enm, p["PHI2"]: phi2, p["ENS"]: ens,
            }
            g = chc.step_3d_single_snapshot(
                g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"],
                sys_d["compiled"], drives, c,
            )
            z2_l = int(np.sum(g[z2_idx] != c))
            sp_l = int(np.sum(g[sp_idx] != c))
            if z2_l > max_z2_leak:
                max_z2_leak = z2_l
            if sp_l > max_sp_leak:
                max_sp_leak = sp_l

            if dt % 6 == 0 or dt == T_CYC - 1:
                pc_v  = (int(np.any(g[sys_d["PC1_M0"]] != c)) << 1) | int(np.any(g[sys_d["PC0_M0"]] != c))
                acc_v = (int(np.any(g[sys_d["A1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["A0_M0"]]  != c))
                ram_v = (int(np.any(g[sys_d["R1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["R0_M0"]]  != c))
                z_v   = int(g[sys_d["Z_h"], 0] != c[0])
                br_v  = int(g[sys_d["take_br_h"], 0] != c[0])
                trace.append((t_global, cyc_idx, op, phi1, enm, phi2, ens, pc_v, acc_v, ram_v, z_v, br_v, z2_l, sp_l))
            t_global += 1

        pc_obs  = (int(np.any(g[sys_d["PC1_M0"]] != c)) << 1) | int(np.any(g[sys_d["PC0_M0"]] != c))
        acc_obs = (int(np.any(g[sys_d["A1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["A0_M0"]]  != c))
        ram_obs = (int(np.any(g[sys_d["R1_M0"]]  != c)) << 1) | int(np.any(g[sys_d["R0_M0"]]  != c))
        slave_bits = sum(int(np.sum(g[sh] != c)) for sh in sys_d["slave_M0s"])
        ok = (pc_obs == pc_exp) and (acc_obs == acc_exp) and (ram_obs == ram_exp) and (slave_bits == 0)
        cycles.append({
            "cycle": cyc_idx,
            "sample_tick": t_global - 1,
            "op_code": f"{op2}{op1}{op0}",
            "op_name": OP_NAMES[op],
            "pc_in": f"{(pc_in >> 1) & 1}{pc_in & 1}",
            "acc_in": f"{(acc_in >> 1) & 1}{acc_in & 1}",
            "ram_in": f"{(ram_in >> 1) & 1}{ram_in & 1}",
            "exp_pc": f"{(pc_exp >> 1) & 1}{pc_exp & 1}",
            "obs_pc": f"{(pc_obs >> 1) & 1}{pc_obs & 1}",
            "exp_acc": f"{(acc_exp >> 1) & 1}{acc_exp & 1}",
            "obs_acc": f"{(acc_obs >> 1) & 1}{acc_obs & 1}",
            "exp_ram": f"{(ram_exp >> 1) & 1}{ram_exp & 1}",
            "obs_ram": f"{(ram_obs >> 1) & 1}{ram_obs & 1}",
            "slave_residual_bits": slave_bits,
            "pass": ok,
        })
        pc_ref, acc_ref, ram_ref = pc_exp, acc_exp, ram_exp

    chc.assert_binary(g)
    cbar_drift = sum(int(np.sum(g[ch] != cbar)) for ch in sys_d["cbar_hids"])
    errors = sum(1 for r in cycles if not r["pass"])
    assert len(jz_cases_seen) == 8, f"Expected 8/8 JZ_SKIP cases, got {len(jz_cases_seen)}"

    return {
        "total_ticks": t_global,
        "ticks_per_cycle": T_CYC,
        "n_cycles": len(op_seq),
        "jz_branch_cases_verified": len(jz_cases_seen),
        "distinct_swap_pairs_verified": len(swap_pairs_seen),
        "errors": errors,
        "max_z2_leak": max_z2_leak,
        "max_sponge_leak": max_sp_leak,
        "cbar_drift": cbar_drift,
        "verdict": "PASS" if (errors == 0 and max_z2_leak == 0 and max_sp_leak == 0 and cbar_drift == 0) else "FAIL",
        "cycles": cycles,
        "trace": trace,
    }


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    sys_d = build_m1_branch_ram()
    res = run_m1(sys_d)
    dt = time.perf_counter() - t0

    with open(DATA_DIR / "m1_branch_ram_cycles.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "sample_tick", "op_code", "op_name", "pc_in", "acc_in", "ram_in",
                    "exp_pc", "obs_pc", "exp_acc", "obs_acc", "exp_ram", "obs_ram", "slave_residual_bits", "pass"])
        for r in res["cycles"]:
            w.writerow([
                r["cycle"], r["sample_tick"], r["op_code"], r["op_name"], r["pc_in"], r["acc_in"], r["ram_in"],
                r["exp_pc"], r["obs_pc"], r["exp_acc"], r["obs_acc"], r["exp_ram"], r["obs_ram"],
                r["slave_residual_bits"], r["pass"],
            ])

    with open(DATA_DIR / "m1_branch_ram_trace.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tick", "cycle", "op", "phi1", "enm", "phi2", "ens", "PC", "ACC", "RAM", "Z", "take_br", "z2_leak", "sponge_leak"])
        for row in res["trace"]:
            w.writerow(row)

    out = {
        "milestone": "M1_Branch_PC_ZeroFlag_Writable_2Bit_RAM",
        "verdict": res["verdict"],
        "lattice": {"L_q": sys_d["L_q"], "L_r": sys_d["L_r"], "L_z": sys_d["L_z"], "W": sys_d["W"], "H": sys_d["H"]},
        "locality": sys_d["loc"],
        "port_audit": sys_d["port_audit"],
        "gate_table_sha256": sys_d["gate_sha256"],
        "total_ticks": res["total_ticks"],
        "ticks_per_cycle": res["ticks_per_cycle"],
        "n_cycles": res["n_cycles"],
        "jz_branch_cases_verified": res["jz_branch_cases_verified"],
        "distinct_swap_pairs_verified": res["distinct_swap_pairs_verified"],
        "errors": res["errors"],
        "max_z2_leak": res["max_z2_leak"],
        "max_sponge_leak": res["max_sponge_leak"],
        "cbar_drift": res["cbar_drift"],
        "runtime_sec": round(dt, 3),
        "cycles": res["cycles"],
    }
    with open(DATA_DIR / "m1_branch_ram.json", "w") as f:
        json.dump(out, f, indent=2)

    print(f"[M1] Verdict={res['verdict']} | JZ_cases={res['jz_branch_cases_verified']}/8 | "
          f"distinct_swaps={res['distinct_swap_pairs_verified']} | errors={res['errors']}/{res['n_cycles']} | "
          f"gates={sys_d['loc']['n_gates']} links={sys_d['loc']['n_links']} "
          f"(max_d={sys_d['loc']['max_dz']}, max_dz={sys_d['loc']['max_dz']}) | "
          f"ports={sys_d['port_audit']['perimeter_ports']} perim / {sys_d['port_audit']['interior_ports']} int | "
          f"z2_leak={res['max_z2_leak']} sp_leak={res['max_sponge_leak']} cbar_drift={res['cbar_drift']} | "
          f"t={dt:.2f}s")
    assert res["verdict"] == "PASS", "M1 FAILED!"


if __name__ == "__main__":
    main()
