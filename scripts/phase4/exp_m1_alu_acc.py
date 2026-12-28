#!/usr/bin/env python3
"""
exp_m1_alu_acc.py — Milestone 1: Programmable 2-Bit 3D ALU + Accumulator (ACC)
==============================================================================
Author: Jamie McGhee

ARCHITECTURE (22x18x3 = 1,188 hexes, W = 4, N = 24):
  - 2-bit Accumulator (A1, A0) built from two verified P = 2 Single-MAJ Master-Slave
    3D memory latches on floors z = 0, 1 (Rule 30 on z = 0, Rule 86 on latch z = 1).
  - Strictly local pure-CA 2-bit Programmable ALU supporting 4 opcodes (OP1, OP0):
      00 = NOP  (ACC <- ACC)
      01 = INC  (ACC <- ACC + 1 mod 4)
      10 = INV  (ACC <- ~ACC)
      11 = CLR  (ACC <- 00)
    Boolean equations (9 static local 3-arm XOR/MAJ gates, depth 4):
      is_clr    = MAJ(OP1, OP0, c)
      not_clr   = XOR(is_clr, ~c, c)
      flip0     = XOR(OP1, OP0, c)
      raw0      = XOR(A0, flip0, c)
      A0_next   = MAJ(raw0, not_clr, c)
      inc_carry = MAJ(OP0, A0, c)
      flip1     = XOR(OP1, inc_carry, c)
      raw1      = XOR(A1, flip1, c)
      A1_next   = MAJ(raw1, not_clr, c)
  - 100% XY-perimeter host-driven ports (6 ports: OP0, OP1, PHI1, ENM, PHI2, ENS;
    0 interior ports), routed strictly via d = 1, dz <= 1 pure-CA wires.
  - Live untouched z = 2 bystander floor (396 hexes, 0 bits leak) and sponges (0 bits leak).
  - Exhaustive 16/16 (OP, ACC) truth-table verification in one continuous 20-cycle live run
    (zero host-side state copying or resets).
"""

import os
import csv
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p4_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase4/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase4")).resolve()
DATA_DIR = PHASE_DATA


def place_ms_register(q0: int, r0: int) -> dict:
    """
    Place a compact 1-bit Master-Slave 3D latch block anchored at (q0, r0).
    Returns named 3D coordinates for active hexes, cladding hexes, and R86 hexes.
    """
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
    # G1 = AND(D_in, Phi1) on seam 0, clamp seams 1..5
    gates.append((((h(reg["D_in"]), 0), (h(reg["Phi1"]), 0), (h(reg["CladG1"]), 0)), (h(reg["G1"]), 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((h(reg["G1"]), s), (h(reg["CladG1"]), 0), (h(reg["CladG1"]), 1)), (h(reg["G1"]), s), "maj"))
    # G2 = AND(S1, Phi2) on seam 0, clamp seams 1..5
    gates.append((((h(reg["S1"]), 0), (h(reg["Phi2"]), 0), (h(reg["CladG2"]), 0)), (h(reg["G2"]), 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((h(reg["G2"]), s), (h(reg["CladG2"]), 0), (h(reg["CladG2"]), 1)), (h(reg["G2"]), s), "maj"))
    # Vertical z-vias EnM0 -> EnM1 and EnS0 -> EnS1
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
    """
    Route a signal from existing source_nodes (list of 3D coords) to each target in targets.
    If write_target is True, writes the final hop into target (6-seam clad-free wire).
    If write_target is False, stops at a free d=1 neighbor of target and returns that neighbor!
    Returns (list of endpoint coords, list of hop counts).
    """
    sig_nodes = source_nodes
    endpoints = []
    hops_list = []

    for tgt in targets:
        if not write_target:
            # Check if any existing signal node is already at d=1 from tgt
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


def build_m1_alu_acc():
    """
    Build the Milestone 1 Programmable 2-Bit 3D ALU + Accumulator on a 20x18x3 lattice.
    ALL 6 host ports lie strictly on the XY outer perimeter (0 interior ports).
    """
    L_q, L_r, L_z = 22, 18, 3
    W = 4
    H, hid3, coords, y_all = chc.build_rect_3d_torus(L_q, L_r, L_z)
    rules = np.full(H, 30, dtype=np.int32)
    h = lambda p: hid3(p[0], p[1], p[2])

    # Place ACC0 (bit 0) and ACC1 (bit 1) Master-Slave registers on the right half
    reg_a0 = place_ms_register(q0=15, r0=3)
    reg_a1 = place_ms_register(q0=15, r0=11)

    # Place the 9 ALU combinational gate hexes on z = 0 (spaced cleanly)
    # Note: A0_next writes directly to reg_a0["D_in"], A1_next writes directly to reg_a1["D_in"]!
    alu_pos = {
        "is_clr":    (5, 4, 0),
        "not_clr":   (8, 4, 0),
        "flip0":     (5, 7, 0),
        "raw0":      (9, 7, 0),
        "A0_next":   reg_a0["D_in"],   # (14, 6, 0)
        "inc_carry": (6, 11, 0),
        "flip1":     (9, 11, 0),
        "raw1":      (10, 13, 0),
        "A1_next":   reg_a1["D_in"],   # (14, 13, 0)
    }

    # 6 XY-perimeter host ports (all strictly on q == 0 or r == 0 or r == L_r - 1!)
    ports = {
        "OP0":  (0, 6, 0),
        "OP1":  (0, 10, 0),
        "PHI1": (21, 6, 1),
        "ENM":  (16, 0, 0),
        "PHI2": (0, 17, 1),
        "ENS":  (11, 17, 0),
    }

    occupied = set()
    occupied |= reg_a0["active"] | reg_a0["clads"]
    occupied |= reg_a1["active"] | reg_a1["clads"]
    occupied |= set(alu_pos.values())
    occupied |= set(ports.values())

    for p86 in reg_a0["r86"] | reg_a1["r86"]:
        rules[h(p86)] = 86

    gates = []
    cbar_3d = set()
    clads_3d = set(reg_a0["clads"]) | set(reg_a1["clads"])

    # Emit Master-Slave register gates for A0 and A1
    emit_ms_register_gates(gates, reg_a0, h)
    emit_ms_register_gates(gates, reg_a1, h)

    # Reserve cladding / ~c neighbors for each ALU gate BEFORE routing wires
    alu_clad = {}
    alu_cbar = {}
    for gname, gpos in alu_pos.items():
        cl = alloc_free_nb(gpos, occupied, L_q, L_r)
        occupied.add(cl)
        clads_3d.add(cl)
        alu_clad[gname] = cl
        if gname == "not_clr":
            cb = alloc_free_nb(gpos, occupied, L_q, L_r)
            occupied.add(cb)
            cbar_3d.add(cb)
            alu_cbar[gname] = cb

    reg_halo = set()
    for p_r in reg_a0["active"] | reg_a1["active"]:
        for dq, dr in chc.HEX_DIRS:
            reg_halo.add((p_r[0] + dq, p_r[1] + dr, p_r[2]))

    # Signal registry: maps signal name -> (list of source 3D coords, seam_map)
    signals = {
        "OP0": ([ports["OP0"]], {ports["OP0"]: 0}),
        "OP1": ([ports["OP1"]], {ports["OP1"]: 0}),
        "A0":  ([reg_a0["M0"]], {reg_a0["M0"]: 1}),
        "A1":  ([reg_a1["M0"]], {reg_a1["M0"]: 1}),
    }

    def wire_alu_gate(gname: str, op: str, in_a: str, in_b: str = None):
        gpos = alu_pos[gname]
        # Route in_a to a d=1 neighbor of gpos
        src_nodes_a, seam_a = signals[in_a]
        ends_a, _ = route_signal_tree(
            gates, h, src_nodes_a, seam_a, [gpos], occupied, L_q, L_r, write_target=False, pref_z=0, halo=reg_halo,
        )
        ep_a = ends_a[0]
        sa = seam_a.get(ep_a, 0)

        if op == "not":
            chc.add_not_6seam(gates, h(gpos), h(ep_a), sa, h(alu_cbar[gname]), h(alu_clad[gname]))
        else:
            src_nodes_b, seam_b = signals[in_b]
            ends_b, _ = route_signal_tree(
                gates, h, src_nodes_b, seam_b, [gpos], occupied, L_q, L_r, write_target=False, pref_z=0, halo=reg_halo,
            )
            ep_b = ends_b[0]
            sb = seam_b.get(ep_b, 0)
            if op == "and":
                chc.add_and_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(alu_clad[gname]))
            elif op == "xor":
                chc.add_xor_6seam(gates, h(gpos), (h(ep_a), sa), (h(ep_b), sb), h(alu_clad[gname]))
            else:
                raise ValueError(op)

        signals[gname] = ([gpos], {gpos: 0})

    # Wire the 9 ALU gates in topological order
    wire_alu_gate("is_clr",    "and", "OP1", "OP0")
    wire_alu_gate("not_clr",   "not", "is_clr")
    wire_alu_gate("flip0",     "xor", "OP1", "OP0")
    wire_alu_gate("raw0",      "xor", "A0",  "flip0")
    wire_alu_gate("A0_next",   "and", "raw0", "not_clr")
    wire_alu_gate("inc_carry", "and", "OP0", "A0")
    wire_alu_gate("flip1",     "xor", "OP1", "inc_carry")
    wire_alu_gate("raw1",      "xor", "A1",  "flip1")
    wire_alu_gate("A1_next",   "and", "raw1", "not_clr")

    # Route the 4 perimeter clock/enable lines to both registers
    clk_hops = {}
    for sig, targets, pz in [
        ("PHI1", [reg_a0["Phi1"], reg_a1["Phi1"]], 1),
        ("ENM",  [reg_a0["EnM0"], reg_a1["EnM0"]], 0),
        ("PHI2", [reg_a0["Phi2"], reg_a1["Phi2"]], 1),
        ("ENS",  [reg_a0["EnS0"], reg_a1["EnS0"]], 0),
    ]:
        _, hops = route_signal_tree(
            gates, h, [ports[sig]], {ports[sig]: 0}, targets, occupied, L_q, L_r, write_target=True, pref_z=pz,
        )
        clk_hops[sig] = hops

    # Strict Locality & Perimeter-Only Audits
    loc = chc.verify_gate_locality(gates, coords)
    port_hids = [h(p) for p in ports.values()]
    port_audit = chc.verify_perimeter_only_ports(port_hids, coords, L_q, L_r)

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
        "L_q": L_q, "L_r": L_r, "L_z": L_z, "W": W, "H": H,
        "coords": coords, "msk": msk, "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "compiled": compiled, "gate_sha256": gate_sha, "loc": loc, "port_audit": port_audit,
        "ports": {k: h(v) for k, v in ports.items()},
        "cbar_hids": sorted(h(p) for p in cbar_3d),
        "A0_M0": h(reg_a0["M0"]), "A0_M1": h(reg_a0["M1"]),
        "A0_S0": h(reg_a0["S0"]), "A0_S1": h(reg_a0["S1"]),
        "A1_M0": h(reg_a1["M0"]), "A1_M1": h(reg_a1["M1"]),
        "A1_S0": h(reg_a1["S0"]), "A1_S1": h(reg_a1["S1"]),
        "sponge_hids": sponge_hids, "z2_hids": z2_hids,
        "active_count": len(occupied), "clk_hops": clk_hops,
    }


def alu_ref(op: int, acc: int) -> int:
    if op == 0:
        return acc
    if op == 1:
        return (acc + 1) & 3
    if op == 2:
        return (~acc) & 3
    if op == 3:
        return 0
    raise ValueError(op)


def run_m1_exhaustive(sys_d: dict):
    """
    Continuous 20-cycle live run (zero host-side resets or state copying) that hits all
    16/16 unique (OP, ACC) pairs in {00, 01, 10, 11} x {00, 01, 10, 11}.
    """
    W = sys_d["W"]
    N = 6 * W
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar

    # 20-opcode continuous sequence visiting all 16/16 (OP, ACC) pairs from initial ACC=00
    OP_NAMES = {0: "NOP", 1: "INC", 2: "INV", 3: "CLR"}
    op_seq = [
        0, 3, 1, 0, 2, 0, 1, 0, 2, 2,
        1, 1, 1, 2, 3, 1, 1, 3, 2, 3,
    ]

    # Cycle timing: 320 ticks/cycle (full propagation margin for perimeter wires + 9-gate ALU)
    #   [0..89]    SETUP     (OP held steady, ENM=1, ENS=1, PHI1=0, PHI2=0)
    #   [90..119]  CAPTURE   (PHI1=1)
    #   [120..139] GUARD1    (all idle)
    #   [140..164] CLEAR_M   (ENM=0)
    #   [165..189] GUARD2    (all idle)
    #   [190..219] TRANSFER  (PHI2=1)
    #   [220..244] GUARD3    (all idle)
    #   [245..269] CLEAR_S   (ENS=0)
    #   [270..319] SETTLE    (all idle; sample at dt = 319)
    T_CYC = 320

    p = sys_d["ports"]
    z2_idx = np.array(sys_d["z2_hids"], dtype=np.int32)
    sp_idx = np.array(sys_d["sponge_hids"], dtype=np.int32)
    max_z2_leak = 0
    max_sp_leak = 0

    cycles = []
    trace = []
    seen_pairs = set()
    acc_ref = 0
    t_global = 0

    # 50-tick warm-up with ENM=1, ENS=1 so internal control wires settle to 1 before Cycle 1
    for _ in range(50):
        drives = {p["OP0"]: 0, p["OP1"]: 0, p["PHI1"]: 0, p["ENM"]: 1, p["PHI2"]: 0, p["ENS"]: 1}
        g = chc.step_3d_single_snapshot(
            g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"],
            sys_d["compiled"], drives, c,
        )
        t_global += 1

    for cyc_idx, op in enumerate(op_seq, start=1):
        op0 = op & 1
        op1 = (op >> 1) & 1
        acc_in = acc_ref
        acc_exp = alu_ref(op, acc_in)
        seen_pairs.add((op, acc_in))

        for dt in range(T_CYC):
            phi1 = 1 if 90 <= dt < 120 else 0
            enm  = 0 if 140 <= dt < 165 else 1
            phi2 = 1 if 190 <= dt < 220 else 0
            ens  = 0 if 245 <= dt < 270 else 1
            drives = {
                p["OP0"]: op0, p["OP1"]: op1,
                p["PHI1"]: phi1, p["ENM"]: enm,
                p["PHI2"]: phi2, p["ENS"]: ens,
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

            if dt % 4 == 0 or dt == T_CYC - 1:
                bA0 = int(np.sum(g[sys_d["A0_M0"]] != c))
                bA1 = int(np.sum(g[sys_d["A1_M0"]] != c))
                trace.append((t_global, cyc_idx, op1, op0, phi1, enm, phi2, ens, int(bA1 > 0), int(bA0 > 0), bA1, bA0, z2_l, sp_l))
            t_global += 1

        bA0_M0 = int(np.sum(g[sys_d["A0_M0"]] != c))
        bA1_M0 = int(np.sum(g[sys_d["A1_M0"]] != c))
        bA0_S0 = int(np.sum(g[sys_d["A0_S0"]] != c))
        bA1_S0 = int(np.sum(g[sys_d["A1_S0"]] != c))
        obs = (int(bA1_M0 > 0) << 1) | int(bA0_M0 > 0)
        ok = (obs == acc_exp) and (bA0_S0 == 0) and (bA1_S0 == 0)
        cycles.append({
            "cycle": cyc_idx,
            "sample_tick": t_global - 1,
            "op_code": f"{op1}{op0}",
            "op_name": OP_NAMES[op],
            "acc_in": f"{(acc_in >> 1) & 1}{acc_in & 1}",
            "expected": f"{(acc_exp >> 1) & 1}{acc_exp & 1}",
            "observed": f"{(obs >> 1) & 1}{obs & 1}",
            "bA1_M0": bA1_M0, "bA0_M0": bA0_M0,
            "bA1_S0": bA1_S0, "bA0_S0": bA0_S0,
            "pass": ok,
        })
        acc_ref = acc_exp

    chc.assert_binary(g)
    # Check ~c fixed point drift
    cbar_drift = sum(int(np.sum(g[ch] != cbar)) for ch in sys_d["cbar_hids"])
    errors = sum(1 for row in cycles if not row["pass"])
    assert len(seen_pairs) == 16, f"Only covered {len(seen_pairs)}/16 pairs!"

    return {
        "total_ticks": t_global,
        "ticks_per_cycle": T_CYC,
        "n_cycles": len(op_seq),
        "unique_pairs_tested": len(seen_pairs),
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
    sys_d = build_m1_alu_acc()
    res = run_m1_exhaustive(sys_d)
    dt = time.perf_counter() - t0

    with open(DATA_DIR / "m1_alu_acc_cycles.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cycle", "sample_tick", "op_code", "op_name", "acc_in", "expected", "observed",
                    "bA1_M0", "bA0_M0", "bA1_S0", "bA0_S0", "pass"])
        for r in res["cycles"]:
            w.writerow([
                r["cycle"], r["sample_tick"], r["op_code"], r["op_name"], r["acc_in"],
                r["expected"], r["observed"], r["bA1_M0"], r["bA0_M0"], r["bA1_S0"], r["bA0_S0"], r["pass"],
            ])

    with open(DATA_DIR / "m1_alu_acc_trace.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tick", "cycle", "op1", "op0", "phi1", "enm", "phi2", "ens", "A1", "A0", "bA1", "bA0", "z2_leak", "sponge_leak"])
        for row in res["trace"]:
            w.writerow(row)

    out = {
        "milestone": "M1_Programmable_2Bit_3D_ALU_ACC",
        "lattice": [sys_d["L_q"], sys_d["L_r"], sys_d["L_z"]],
        "W": sys_d["W"],
        "H_total": sys_d["H"],
        "active_hexes": sys_d["active_count"],
        "z2_bystander_hexes": len(sys_d["z2_hids"]),
        "sponge_hexes": len(sys_d["sponge_hids"]),
        "compiled_gate_table_sha256": sys_d["gate_sha256"],
        "locality": sys_d["loc"],
        "port_audit": sys_d["port_audit"],
        "clk_hops": sys_d["clk_hops"],
        "ticks_per_cycle": res["ticks_per_cycle"],
        "total_ticks": res["total_ticks"],
        "n_cycles": res["n_cycles"],
        "unique_pairs_tested": res["unique_pairs_tested"],
        "errors": res["errors"],
        "max_z2_leak": res["max_z2_leak"],
        "max_sponge_leak": res["max_sponge_leak"],
        "cbar_drift": res["cbar_drift"],
        "verdict": res["verdict"],
    }
    with open(DATA_DIR / "m1_alu_acc.json", "w") as f:
        json.dump(out, f, indent=2)

    print(f"[M1] Verdict: {res['verdict']} | {res['unique_pairs_tested']}/16 unique (OP,ACC) pairs, "
          f"{res['n_cycles'] - res['errors']}/{res['n_cycles']} cycles | "
          f"gates={sys_d['loc']['n_gates']} links={sys_d['loc']['n_links']} | "
          f"ports={sys_d['port_audit']['perimeter_ports']}/6 perim | "
          f"z2={res['max_z2_leak']} sp={res['max_sponge_leak']} cbar_d={res['cbar_drift']} ({dt:.2f}s)")
    assert res["verdict"] == "PASS", "M1 FAILED!"


if __name__ == "__main__":
    main()
