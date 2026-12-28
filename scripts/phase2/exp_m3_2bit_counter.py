#!/usr/bin/env python3
"""
exp_m3_2bit_counter.py — Milestone 3: Live 2-Bit 3D Binary Counter
(Two Coupled 3D Accumulator Slices + Strictly Local 3D Inter-Bit Carry Latch)
=============================================================================
Author: Jamie McGhee

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} CA (Rule 30 / Rule 86 + static local 3-arm XOR/MAJ).
  - Single-snapshot synchronous parallel update (zero pre/post-step mixing, 0 write conflicts).
  - Strictly local non-wrapping links (max_link_dist == 1, max_dz == 1, locality_violations == 0).
  - ZERO host-side state copying between cycles! Host drives ONLY fixed, data-independent
    global clock/enable signals (phi1, enM, phi2, enS) and count-enable EN_CNT at 15 local
    control hexes adjacent (d = 1) to their target gates/latches (11/15 XY-interior, 6 strictly
    3D-interior on z = 1; 4/15 on XY perimeter; perimeter-routed CA clock trees deferred to Phase 3).
  - Live 10x8x3 3D stacked chiral hex torus (240 hexes) with untouched live z=2 bystander floor.
"""

import os
import csv
import json
from pathlib import Path
import time
import numpy as np

import chiral_hex_p2_core as chc


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase2/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase2")).resolve()
DATA_DIR = PHASE_DATA


def build_2bit_counter_3d(
    cut_interbit_carry: bool = False,
    cut_bit1_up_via: bool = False,
):
    L_q, L_r, Z, W = 10, 8, 3, 4
    N = 6 * W
    H_floor = L_q * L_r
    H = Z * H_floor

    def hid3(q: int, r: int, z: int) -> int:
        assert 0 <= z < Z
        return z * H_floor + (q % L_q) + L_q * (r % L_r)

    coords = {hid3(q, r, z): (q, r, z) for z in range(Z) for r in range(L_r) for q in range(L_q)}
    y_all = []
    for z in range(Z):
        for r in range(L_r):
            for q in range(L_q):
                y_all.append(((hid3(q, r, z), 1), (hid3(q + 1, r, z), 3), (hid3(q, r + 1, z), 5)))
                y_all.append(((hid3(q, r, z), 2), (hid3(q, r + 1, z), 0), (hid3(q - 1, r + 1, z), 4)))

    c = chc.make_crystal(N)
    alt_m = chc.make_alt_mask(W)
    h = lambda p: hid3(*p)

    # --- Slice 0 (Bit 0: Q0) ---
    p_M0a, p_M1a = (2, 3, 0), (2, 3, 1)
    p_S0a, p_S1a = (1, 4, 0), (1, 4, 1)
    p_X0         = (3, 3, 0)
    p_XOR0       = (2, 4, 0)
    p_AND0       = (3, 2, 0)
    p_G1a, p_G2a = (2, 4, 1), (1, 3, 1)
    p_EnM0a, p_EnM1a = (2, 2, 0), (2, 2, 1)
    p_EnS0a, p_EnS1a = (0, 4, 0), (0, 4, 1)
    p_Phi1a, p_Phi2a = (3, 4, 1), (0, 3, 1)
    p_Clad0a    = (1, 3, 0)
    p_CladM1a   = (3, 3, 1)
    p_CladS1a   = (1, 5, 1)
    p_CladXora  = (3, 4, 0)
    p_CladAnda  = (3, 1, 0)
    p_CladG1a   = (2, 5, 1)
    p_CladG2a   = (1, 2, 1)

    # --- Strictly Local 3D Inter-Bit Carry Repeater Latch C: AND0 -> Chop -> Cvia -> C1 <-> C0 ---
    p_Chop      = (4, 2, 0)
    p_Cvia      = (4, 2, 1)
    p_C0, p_C1  = (5, 2, 0), (5, 2, 1)
    p_EnC0, p_EnC1 = (5, 1, 0), (5, 1, 1)
    p_CladChop  = (4, 1, 0)
    p_CladCvia  = (4, 1, 1)
    p_CladC0    = (4, 3, 0)
    p_CladC1    = (4, 3, 1)

    # --- Slice 1 (Bit 1: Q1) ---
    p_M0b, p_M1b = (6, 2, 0), (6, 2, 1)
    p_XOR1       = (6, 1, 0)
    p_AND1       = (5, 3, 0)
    p_S0b, p_S1b = (7, 1, 0), (7, 1, 1)
    p_G1b        = (6, 1, 1)
    p_G2b        = (7, 2, 1)
    p_EnM0b, p_EnM1b = (6, 3, 0), (6, 3, 1)
    p_EnS0b, p_EnS1b = (8, 1, 0), (8, 1, 1)
    p_Phi1b      = (6, 0, 1)
    p_Phi2b      = (8, 2, 1)
    p_Clad0b     = (7, 2, 0)
    p_CladM1b    = (5, 3, 1)
    p_CladS1b    = (8, 0, 1)
    p_CladXorb   = (6, 0, 0)
    p_CladAndb   = (5, 4, 0)
    p_CladG1b    = (7, 0, 1)
    p_CladG2b    = (7, 3, 1)

    all_named = [
        p_M0a, p_M1a, p_S0a, p_S1a, p_X0, p_XOR0, p_AND0, p_G1a, p_G2a,
        p_EnM0a, p_EnM1a, p_EnS0a, p_EnS1a, p_Phi1a, p_Phi2a,
        p_Clad0a, p_CladM1a, p_CladS1a, p_CladXora, p_CladAnda, p_CladG1a, p_CladG2a,
        p_Chop, p_Cvia, p_C0, p_C1, p_EnC0, p_EnC1, p_CladChop, p_CladCvia, p_CladC0, p_CladC1,
        p_M0b, p_M1b, p_XOR1, p_AND1, p_S0b, p_S1b, p_G1b, p_G2b,
        p_EnM0b, p_EnM1b, p_EnS0b, p_EnS1b, p_Phi1b, p_Phi2b,
        p_Clad0b, p_CladM1b, p_CladS1b, p_CladXorb, p_CladAndb, p_CladG1b, p_CladG2b,
    ]
    assert len(all_named) == len(set(all_named)), "Coordinate collision!"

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

    gates = []

    # --- Slice 0 ---
    chc.add_single_maj_latch_gates(gates, M0a, M1a, hEnM0a, hEnM1a, hClad0a, hCladM1a, hG2a, 0)
    chc.add_single_maj_latch_gates(gates, S0a, S1a, hEnS0a, hEnS1a, hClad0a, hCladS1a, hG1a, 0)
    gates.append((((M0a, 1), (hX0, 0), (hCladXora, 0)), (hXOR0, 0), "xor"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hXOR0, s), (hCladXora, 0), (hCladXora, 1)), (hXOR0, s), "maj"))
    gates.append((((M0a, 1), (hX0, 0), (hCladAnda, 0)), (hAND0, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hAND0, s), (hCladAnda, 0), (hCladAnda, 1)), (hAND0, s), "maj"))
    gates.append((((hXOR0, 0), (hPhi1a, 0), (hCladG1a, 0)), (hG1a, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG1a, s), (hCladG1a, 0), (hCladG1a, 1)), (hG1a, s), "maj"))
    gates.append((((S1a, 0), (hPhi2a, 0), (hCladG2a, 0)), (hG2a, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG2a, s), (hCladG2a, 0), (hCladG2a, 1)), (hG2a, s), "maj"))

    # --- Inter-Bit 3D Carry Repeater Latch C: AND0 -> Chop -> Cvia -> C1 <-> C0 ---
    c_src = (hCladChop, 0) if cut_interbit_carry else (hAND0, 0)
    gates.append(((c_src, (hCladChop, 0), (hCladChop, 1)), (hChop, 0), "xor"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hChop, s), (hCladChop, 0), (hCladChop, 1)), (hChop, s), "maj"))
    gates.append((((hChop, 0), (hCladCvia, 0), (hCladCvia, 1)), (hCvia, 0), "xor"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hCvia, s), (hCladCvia, 0), (hCladCvia, 1)), (hCvia, s), "maj"))
    chc.add_single_maj_latch_gates(gates, C0, C1, hEnC0, hEnC1, hCladC0, hCladC1, hCvia, 0)

    # --- Slice 1 (Bit 1: Q1) driven by C0_s1 (solid 2/2 P=2 carry level!) ---
    chc.add_single_maj_latch_gates(gates, M0b, M1b, hEnM0b, hEnM1b, hClad0b, hCladM1b, hG2b, 0, cut_up=cut_bit1_up_via)
    chc.add_single_maj_latch_gates(gates, S0b, S1b, hEnS0b, hEnS1b, hClad0b, hCladS1b, hG1b, 0)
    gates.append((((M0b, 1), (C0, 1), (hCladXorb, 0)), (hXOR1, 0), "xor"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hXOR1, s), (hCladXorb, 0), (hCladXorb, 1)), (hXOR1, s), "maj"))
    gates.append((((M0b, 1), (C0, 1), (hCladAndb, 0)), (hAND1, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hAND1, s), (hCladAndb, 0), (hCladAndb, 1)), (hAND1, s), "maj"))
    gates.append((((hXOR1, 0), (hPhi1b, 0), (hCladG1b, 0)), (hG1b, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG1b, s), (hCladG1b, 0), (hCladG1b, 1)), (hG1b, s), "maj"))
    gates.append((((S1b, 0), (hPhi2b, 0), (hCladG2b, 0)), (hG2b, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG2b, s), (hCladG2b, 0), (hCladG2b, 1)), (hG2b, s), "maj"))

    loc = chc.verify_gate_locality(gates, coords)
    comp = chc.compile_gates(gates, W)

    active_ports = {
        M0a, M1a, S0a, S1a, hX0, hXOR0, hAND0, hG1a, hG2a,
        hEnM0a, hEnM1a, hEnS0a, hEnS1a, hPhi1a, hPhi2a,
        hChop, hCvia, C0, C1, hEnC0, hEnC1,
        M0b, M1b, S0b, S1b, hXOR1, hAND1, hG1b, hG2b,
        hEnM0b, hEnM1b, hEnS0b, hEnS1b, hPhi1b, hPhi2b,
    }
    y_bg = [tr for tr in y_all if not any(hh in active_ports for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    msk = np.tile(alt_m, (H, 1))
    msk[M0a, :] = True; msk[M1a, :] = False
    msk[S0a, :] = True; msk[S1a, :] = False
    msk[C0, :]  = True; msk[C1, :]  = False
    msk[M0b, :] = True; msk[M1b, :] = False
    msk[S0b, :] = True; msk[S1b, :] = False
    for hh in (hXOR0, hAND0, hG1a, hG2a, hChop, hCvia, hXOR1, hAND1, hG1b, hG2b):
        msk[hh, :] = True

    z2_hexes = [hid3(q, r, 2) for r in range(L_r) for q in range(L_q)]
    sponge_hexes = [hh for hh in range(H) if hh not in active_ports and hh not in z2_hexes]

    return {
        "L_q": L_q, "L_r": L_r, "Z": Z, "W": W, "N": N, "H": H,
        "c": c, "msk": msk, "comp": comp,
        "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "n_bg_junctions": len(y_bg),
        "M0a": M0a, "M1a": M1a, "S0a": S0a, "S1a": S1a,
        "C0": C0, "C1": C1,
        "M0b": M0b, "M1b": M1b, "S0b": S0b, "S1b": S1b,
        "hX0": hX0, "hAND0": hAND0, "hAND1": hAND1,
        "hEnM": (hEnM0a, hEnM1a, hEnM0b, hEnM1b),
        "hEnS": (hEnS0a, hEnS1a, hEnS0b, hEnS1b, hEnC0, hEnC1),
        "hPhi1": (hPhi1a, hPhi1b),
        "hPhi2": (hPhi2a, hPhi2b),
        "z2_hexes": z2_hexes, "sponge_hexes": sponge_hexes,
        "locality": loc,
    }


def run_counter_cycle(circ: dict, g: np.ndarray, en_cnt: int, trace: list = None, cyc_idx: int = 0, tick_start: int = 0):
    """
    One fixed, data-independent global clock cycle across Bit 0, Carry Latch C, and Bit 1:
      Phase 1 (CARRY_SETTLE, 25t): EN_CNT=en_cnt, phi1=0 -> Carry Latch C locks into P=2 solid (1,1) if Q0&EN_CNT=1
      Phase 2 (CAPTURE, 10t):      EN_CNT=en_cnt, phi1=1 (t<6) -> S0 captures Q0^EN_CNT, S1 captures Q1^C0 simultaneously!
      Phase 3 (SETTLE_S, 20t):     S0 and S1 lock into P=2 (or 0)
      Phase 4 (CLEAR_M, 25t):      M0 and M1 erase to exact 0
      Phase 5 (TRANSFER, 10t):     phi2=1 (t<6) -> S0 writes Q0_next -> M0; S1 writes Q1_next -> M1
      Phase 6 (CLEAR_S, 25t):      S0, S1, and Carry Latch C erase to exact 0
      Phase 7 (HOLD, 40t):         M0 and M1 hold (Q1, Q0) autonomously!
    Total = 155 ticks/cycle. ZERO host-side state copying!
    """
    c = circ["c"]
    M0a, M1a, S0a, S1a = circ["M0a"], circ["M1a"], circ["S0a"], circ["S1a"]
    C0, C1 = circ["C0"], circ["C1"]
    M0b, M1b, S0b, S1b = circ["M0b"], circ["M1b"], circ["S0b"], circ["S1b"]
    hAND0, hAND1 = circ["hAND0"], circ["hAND1"]
    z2_hexes, sponge_hexes = circ["z2_hexes"], circ["sponge_hexes"]

    def do_step(g_cur, xv, p1, p2, em, es):
        drives = {circ["hX0"]: xv}
        for hh in circ["hPhi1"]: drives[hh] = p1
        for hh in circ["hPhi2"]: drives[hh] = p2
        for hh in circ["hEnM"]: drives[hh] = em
        for hh in circ["hEnS"]: drives[hh] = es
        return chc.step_3d_single_snapshot(
            g_cur, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
            circ["comp"], drives, c, check_binary=False
        )

    schedule = (
        [("CARRY_SETTLE", en_cnt, 0,                 0, 1, 1) for _ in range(25)] +
        [("CAPTURE",      en_cnt, 1 if t < 6 else 0, 0, 1, 1) for t in range(10)] +
        [("SETTLE_S",     0,      0,                 0, 1, 1) for _ in range(20)] +
        [("CLEAR_M",      0,      0,                 0, 0, 1) for _ in range(25)] +
        [("TRANSFER",     0,      0, 1 if t < 6 else 0, 1, 1) for t in range(10)] +
        [("CLEAR_S",      0,      0,                 0, 1, 0) for _ in range(25)] +
        [("HOLD",         0,      0,                 0, 1, 1) for _ in range(40)]
    )

    max_z2 = 0; max_sp = 0
    c0_obs = c1_obs = None
    tick = tick_start
    for step_i, (phase, xv, p1, p2, em, es) in enumerate(schedule):
        g = do_step(g, xv, p1, p2, em, es)
        tick += 1
        if step_i == 26:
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
                "c1_bit": int(g[hAND1, 0] != c[0]),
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
    print("=== Milestone 3: Live 2-Bit 3D Binary Counter (Zero Host Copying) ===")
    circ = build_2bit_counter_3d()
    loc = circ["locality"]
    c = circ["c"]

    # 10 consecutive live count cycles (2.5 full wrap-around periods: 00->01->10->11->00 x2.5) + 2 HOLD cycles (EN_CNT=0)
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
        g, q1_o, q0_o, c0_o, c1_o, s_res, z2_l, sp_l, tick = run_counter_cycle(
            circ, g, en, trace=trace, cyc_idx=idx, tick_start=tick
        )
        nxt_exp = (before + en) % 4
        q1_e, q0_e = (nxt_exp >> 1) & 1, nxt_exp & 1
        c0_e = q0_b & en
        c1_e = q1_b & c0_e
        ok = (q1_o == q1_e and q0_o == q0_e and c0_o == c0_e and c1_o == c1_e and s_res == 0 and z2_l == 0 and sp_l == 0)
        if not ok:
            errors += 1
        max_z2 = max(max_z2, z2_l); max_sp = max(max_sp, sp_l)
        cyc_rows.append({
            "cycle": idx, "EN_CNT": en,
            "state_before": f"{q1_b}{q0_b}",
            "state_exp": f"{q1_e}{q0_e}", "state_obs": f"{q1_o}{q0_o}",
            "C0_exp": c0_e, "C0_obs": c0_o,
            "C1_exp": c1_e, "C1_obs": c1_o,
            "q0_bits": int(np.sum(g[[circ["M0a"], circ["M1a"]]] != c)),
            "q1_bits": int(np.sum(g[[circ["M0b"], circ["M1b"]]] != c)),
            "slave_carry_residual_bits": s_res,
            "z2_leak": z2_l, "sponge_leak": sp_l,
            "verdict": "PASS" if ok else "FAIL",
        })
        val_ref = nxt_exp
    assert errors == 0 and max_z2 == 0 and max_sp == 0

    # Causal Ablations
    ablations = {}
    exp_states = ["01", "10", "11", "00", "01", "10", "11", "00", "01", "10"]
    for abl_name, kwargs in [
        ("cut_interbit_carry", {"cut_interbit_carry": True}),
        ("cut_bit1_UP_via", {"cut_bit1_up_via": True}),
    ]:
        c_abl = build_2bit_counter_3d(**kwargs)
        g_a = np.tile(c_abl["c"], (c_abl["H"], 1))
        obs_st = []
        for _ in range(10):
            g_a, q1_o, q0_o, *_ = run_counter_cycle(c_abl, g_a, 1)
            obs_st.append(f"{q1_o}{q0_o}")
        mism = sum(int(obs_st[i] != exp_states[i]) for i in range(10))
        assert mism > 0
        ablations[abl_name] = {
            "observed_states": obs_st, "expected_states": exp_states,
            "cycle_mismatches": int(mism), "breaks_counter": True,
        }

    print(f"  10-Cycle Live 2-Bit Binary Counter (00->01->10->11->00 x2.5) + 2 HOLD cycles ({tick} ticks, 0 host copying): PASS (0 errors)")
    print(f"  Locality: {loc['n_links']} links ({loc['n_horiz_links']} horiz + {loc['n_z_via_links']} z-vias), "
          f"max_d={loc['max_link_dist']}, max_dz={loc['max_dz']}, violations={loc['locality_violations']}, conflicts={loc['write_conflicts']}")
    print(f"  Bystander z=2 leak: {max_z2} bits (80 hexes), Sponge leak: {max_sp} bits")
    for k, v in ablations.items():
        print(f"  Ablation ({k}): {v['cycle_mismatches']}/10 cycles broken -> {v['observed_states'][:6]}... CAUSAL PASS")

    with open(DATA_DIR / "m3_2bit_counter_cycles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cyc_rows[0].keys())); w.writeheader(); w.writerows(cyc_rows)
    with open(DATA_DIR / "m3_2bit_counter_trace.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0].keys())); w.writeheader(); w.writerows(trace)

    out = {
        "experiment": "Milestone 3: Live 2-Bit 3D Binary Counter",
        "lattice": "10x8x3 (240 hexes, W=4, N=24, live z=2 bystander floor)",
        "horizontal_bg_junctions_live": circ["n_bg_junctions"],
        "locality": loc,
        "ticks_per_clock_cycle": 155,
        "count_cycles_verified": 10,
        "hold_cycles_verified": 2,
        "total_cycles": 12,
        "total_ticks": tick,
        "bit_errors": int(errors),
        "host_state_copying": False,
        "control_port_geometry": "11/15 XY-interior (6 strictly 3D-interior on z=1), 4/15 XY-perimeter",
        "bystander_z2_leak_bits": int(max_z2),
        "adjacent_sponge_leak_bits": int(max_sp),
        "cycles": cyc_rows,
        "ablations": ablations,
        "verdict": "PASS",
    }
    with open(DATA_DIR / "m3_2bit_counter.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Milestone 3 complete in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
