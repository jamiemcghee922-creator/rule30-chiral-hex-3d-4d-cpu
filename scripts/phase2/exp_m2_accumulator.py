#!/usr/bin/env python3
"""
exp_m2_accumulator.py — Milestone 2: Live Coupled 3D 1-Bit Accumulator
(Strictly Local 3D Half Adder + Master-Slave 3D Memory Latch Closed Loop)
==========================================================================
Author: Jamie McGhee

HARD INVARIANTS:
  - Strictly pure 2-state {0, 1} CA (Rule 30 / Rule 86 + static local 3-arm XOR/MAJ).
  - Single-snapshot synchronous parallel update (zero pre/post-step mixing, 0 write conflicts).
  - Strictly local non-wrapping links (max_link_dist == 1, max_dz == 1, locality_violations == 0).
  - ZERO host-side state copying between cycles! Host drives ONLY fixed, data-independent
    global clock/enable signals (phi1, enM, phi2, enS) and external input X at 7 local control
    hexes adjacent (d = 1) to their target gates/latches (4/7 XY-interior, 2 strictly 3D-interior
    on z = 1; 3/7 on XY perimeter; perimeter-routed CA clock trees deferred to Phase 3).
  - Live 7x7x3 3D stacked chiral hex torus with untouched live z=2 bystander floor.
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


def build_accumulator_3d(
    cut_feedback_xor: bool = False,
    cut_writeback: bool = False,
    cut_master_up_via: bool = False,
):
    L, Z, W = 7, 3, 4
    N = 6 * W
    H, hid3, coords, y_all = chc.build_stacked_3d_torus(L, Z)
    c = chc.make_crystal(N)
    alt_m = chc.make_alt_mask(W)

    # Active 3D coordinates (all on z=0, z=1; z=2 is 100% untouched live bystander floor!)
    p_M0 = (2, 2, 0); p_M1 = (2, 2, 1)       # Master 3D Latch (holds Q)
    p_S0 = (1, 3, 0); p_S1 = (1, 3, 1)       # Slave 3D Latch  (holds Q_next during write-back)
    p_X  = (3, 2, 0)                         # Local control hex for external input X (d=1 to M0, XOR, AND)
    p_XOR = (2, 3, 0)                        # Half Adder Sum:   Q_next = Q XOR X
    p_AND = (3, 1, 0)                        # Half Adder Carry: C_out  = Q AND X
    p_G1  = (2, 3, 1)                        # Capture gate:     Q_next AND phi1 -> S1
    p_G2  = (1, 2, 1)                        # Write-back gate:  S1 AND phi2     -> M1

    # Local clock / enable control hexes (all d=1 from their targets; 4/7 XY-interior)
    p_EnM0 = (2, 1, 0); p_EnM1 = (2, 1, 1)
    p_EnS0 = (0, 3, 0); p_EnS1 = (0, 3, 1)
    p_Phi1 = (3, 3, 1)                       # d=1 from G1=(2,3,1)
    p_Phi2 = (0, 2, 1)                       # d=1 from G2=(1,2,1)

    # Quiescent crystal claddings (untouched, all d=1 from their gates!)
    p_Clad0    = (1, 2, 0)                   # d=1 from M0=(2,2,0) and S0=(1,3,0)
    p_CladM1   = (3, 2, 1)                   # d=1 from M1=(2,2,1)
    p_CladS1   = (1, 4, 1)                   # d=1 from S1=(1,3,1)
    p_CladXor  = (3, 3, 0)                   # d=1 from XOR=(2,3,0)
    p_CladAnd  = (4, 1, 0)                   # d=1 from AND=(3,1,0)
    p_CladG1   = (2, 4, 1)                   # d=1 from G1=(2,3,1)
    p_CladG2   = (1, 1, 1)                   # d=1 from G2=(1,2,1)

    h = lambda p: hid3(*p)
    M0, M1 = h(p_M0), h(p_M1)
    S0, S1 = h(p_S0), h(p_S1)
    hX, hXOR, hAND = h(p_X), h(p_XOR), h(p_AND)
    hG1, hG2 = h(p_G1), h(p_G2)
    hEnM0, hEnM1 = h(p_EnM0), h(p_EnM1)
    hEnS0, hEnS1 = h(p_EnS0), h(p_EnS1)
    hPhi1, hPhi2 = h(p_Phi1), h(p_Phi2)
    hClad0, hCladM1, hCladS1 = h(p_Clad0), h(p_CladM1), h(p_CladS1)
    hCladXor, hCladAnd = h(p_CladXor), h(p_CladAnd)
    hCladG1, hCladG2 = h(p_CladG1), h(p_CladG2)

    gates = []
    # 1. Master 3D Latch M (SET driven by G2 write-back gate, or cut in ablation)
    chc.add_single_maj_latch_gates(
        gates, M0, M1, hEnM0, hEnM1, hClad0, hCladM1,
        hCladM1 if cut_writeback else hG2, 0,
        cut_up=cut_master_up_via,
    )
    # 2. Slave 3D Latch S (SET driven by G1 capture gate)
    chc.add_single_maj_latch_gates(
        gates, S0, S1, hEnS0, hEnS1, hClad0, hCladS1, hG1, 0,
    )
    # 3. Half Adder Sum: hXOR_s0 = XOR(M0_s1, hX_s0, hCladXor_s0)
    xor_src_q = (hCladXor, 0) if cut_feedback_xor else (M0, 1)
    gates.append(((xor_src_q, (hX, 0), (hCladXor, 0)), (hXOR, 0), "xor"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hXOR, s), (hCladXor, 0), (hCladXor, 1)), (hXOR, s), "maj"))

    # 4. Half Adder Carry: hAND_s0 = MAJ(M0_s1, hX_s0, hCladAnd_s0)
    and_src_q = (hCladAnd, 0) if cut_feedback_xor else (M0, 1)
    gates.append(((and_src_q, (hX, 0), (hCladAnd, 0)), (hAND, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hAND, s), (hCladAnd, 0), (hCladAnd, 1)), (hAND, s), "maj"))

    # 5. Clock phi1 capture gate: hG1_s0 = MAJ(hXOR_s0, hPhi1_s0, hCladG1_s0) [z=0->z=1 via!]
    gates.append((((hXOR, 0), (hPhi1, 0), (hCladG1, 0)), (hG1, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG1, s), (hCladG1, 0), (hCladG1, 1)), (hG1, s), "maj"))

    # 6. Clock phi2 write-back gate: hG2_s0 = MAJ(S1_s0, hPhi2_s0, hCladG2_s0)
    gates.append((((S1, 0), (hPhi2, 0), (hCladG2, 0)), (hG2, 0), "maj"))
    for s in (1, 2, 3, 4, 5):
        gates.append((((hG2, s), (hCladG2, 0), (hCladG2, 1)), (hG2, s), "maj"))

    loc = chc.verify_gate_locality(gates, coords)
    comp = chc.compile_gates(gates, W)

    active_ports = {M0, M1, S0, S1, hX, hXOR, hAND, hG1, hG2, hEnM0, hEnM1, hEnS0, hEnS1, hPhi1, hPhi2}
    y_bg = [tr for tr in y_all if not any(hh in active_ports for hh, _ in tr)]
    hs_bg, cL_bg, cR_bg = chc.make_y_arrays(y_bg, W, 0)

    msk = np.tile(alt_m, (H, 1))
    msk[M0, :] = True; msk[M1, :] = False
    msk[S0, :] = True; msk[S1, :] = False
    for hh in (hXOR, hAND, hG1, hG2):
        msk[hh, :] = True

    z2_hexes = [hid3(q, r, 2) for r in range(L) for q in range(L)]
    sponge_hexes = [hh for hh in range(H) if hh not in active_ports and hh not in z2_hexes]

    return {
        "L": L, "Z": Z, "W": W, "N": N, "H": H,
        "c": c, "msk": msk, "comp": comp,
        "hs_bg": hs_bg, "cL_bg": cL_bg, "cR_bg": cR_bg,
        "n_bg_junctions": len(y_bg),
        "M0": M0, "M1": M1, "S0": S0, "S1": S1,
        "hX": hX, "hXOR": hXOR, "hAND": hAND, "hG1": hG1, "hG2": hG2,
        "hEnM0": hEnM0, "hEnM1": hEnM1, "hEnS0": hEnS0, "hEnS1": hEnS1,
        "hPhi1": hPhi1, "hPhi2": hPhi2,
        "z2_hexes": z2_hexes, "sponge_hexes": sponge_hexes,
        "locality": loc,
    }


def run_one_clock_cycle(circ: dict, g: np.ndarray, x_bit: int, trace: list = None, cyc_idx: int = 0, tick_start: int = 0):
    """
    Execute ONE fixed, data-independent 2-phase non-overlapping clock cycle inside the pure CA:
      Phase 1 (CAPTURE, 12 ticks):    enM=1, enS=1, phi1=1 (5<=t<11), phi2=0, X=x_bit
                                      -> Half Adder computes Q_next = Q XOR X, C_out = Q AND X
                                      -> Slave Latch S captures Q_next; C_out sampled at hAND_s0
      Phase 2 (SETTLE_S, 20 ticks):   enM=1, enS=1, phi1=0, phi2=0, X=0 -> S locks into P=2 (or 0)
      Phase 3 (CLEAR_M, 25 ticks):    enM=0, enS=1, phi1=0, phi2=0, X=0 -> Master M erases to exact 0
      Phase 4 (TRANSFER, 10 ticks):   enM=1, enS=1, phi1=0, phi2=1 (t<=6), X=0 -> S writes Q_next -> M
      Phase 5 (CLEAR_S, 25 ticks):    enM=1, enS=0, phi1=0, phi2=0, X=0 -> Slave S erases to exact 0
      Phase 6 (HOLD, 40 ticks):       enM=1, enS=1, phi1=0, phi2=0, X=0 -> Master M holds Q_next autonomously!
    Total = 132 ticks/cycle. ZERO host reading/copying of Q or Q_next!
    """
    c = circ["c"]
    M0, M1, S0, S1 = circ["M0"], circ["M1"], circ["S0"], circ["S1"]
    hAND = circ["hAND"]
    z2_hexes, sponge_hexes = circ["z2_hexes"], circ["sponge_hexes"]

    def do_step(g_cur, x_v, p1, p2, em, es):
        drives = {
            circ["hX"]: x_v, circ["hPhi1"]: p1, circ["hPhi2"]: p2,
            circ["hEnM0"]: em, circ["hEnM1"]: em,
            circ["hEnS0"]: es, circ["hEnS1"]: es,
        }
        return chc.step_3d_single_snapshot(
            g_cur, circ["msk"], circ["hs_bg"], circ["cL_bg"], circ["cR_bg"],
            circ["comp"], drives, c, check_binary=False
        )

    max_z2 = 0; max_sp = 0
    cout_observed = None
    tick = tick_start

    schedule = (
        [("CAPTURE",  x_bit, 1 if 5 <= t < 11 else 0, 0, 1, 1) for t in range(12)] +
        [("SETTLE_S", 0,     0,                 0, 1, 1) for _ in range(20)] +
        [("CLEAR_M",  0,     0,                 0, 0, 1) for _ in range(25)] +
        [("TRANSFER", 0,     0, 1 if t < 6 else 0, 1, 1) for t in range(10)] +
        [("CLEAR_S",  0,     0,                 0, 1, 0) for _ in range(25)] +
        [("HOLD",     0,     0,                 0, 1, 1) for _ in range(40)]
    )

    for step_i, (phase, xv, p1, p2, em, es) in enumerate(schedule):
        g = do_step(g, xv, p1, p2, em, es)
        tick += 1
        # Observe C_out passively on tick 3 of CAPTURE (pure readout, never fed back!)
        if step_i == 3:
            cout_observed = int(g[hAND, 0] != c[0])
        z2_l = int(np.sum(g[z2_hexes] != c))
        sp_l = int(np.sum(g[sponge_hexes] != c))
        max_z2 = max(max_z2, z2_l); max_sp = max(max_sp, sp_l)
        if trace is not None:
            trace.append({
                "tick": tick, "cycle": cyc_idx, "phase": phase, "X_in": xv,
                "master_bits": int(np.sum(g[[M0, M1]] != c)),
                "slave_bits": int(np.sum(g[[S0, S1]] != c)),
                "cout_bit": int(g[hAND, 0] != c[0]),
                "z2_leak": z2_l, "sponge_leak": sp_l,
            })

    chc.assert_binary(g)
    q_final = 1 if int(np.sum(g[[M0, M1]] != c)) > 0 else 0
    s_residual = int(np.sum(g[[S0, S1]] != c))
    return g, q_final, cout_observed, s_residual, max_z2, max_sp, tick


def main():
    t0 = time.time()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Milestone 2: Live Coupled 3D 1-Bit Accumulator (Zero Host Copying) ===")
    circ = build_accumulator_3d()
    loc = circ["locality"]
    c = circ["c"]

    # 1. Exhaustive 4/4 (Q, X) state transition table
    #    To prepare Q=1 naturally inside the CA (zero state injection hack!), run one cycle with X=1 from Q=0!
    tt_rows = []
    tt_errors = 0
    for q_init in (0, 1):
        for x_in in (0, 1):
            g = np.tile(c, (circ["H"], 1))
            if q_init == 1:
                g, q_prep, _, _, _, _, _ = run_one_clock_cycle(circ, g, 1)
                assert q_prep == 1
            g, q_obs, c_obs, s_res, z2_l, sp_l, _ = run_one_clock_cycle(circ, g, x_in)
            q_exp = q_init ^ x_in
            c_exp = q_init & x_in
            ok = (q_obs == q_exp and c_obs == c_exp and s_res == 0 and z2_l == 0 and sp_l == 0)
            if not ok:
                tt_errors += 1
            tt_rows.append({
                "Q_init": q_init, "X_in": x_in,
                "Q_next_exp": q_exp, "Q_next_obs": q_obs,
                "Cout_exp": c_exp, "Cout_obs": c_obs,
                "master_bits": int(np.sum(g[[circ["M0"], circ["M1"]]] != c)),
                "slave_residual_bits": s_res,
                "z2_leak": z2_l, "sponge_leak": sp_l,
                "verdict": "PASS" if ok else "FAIL",
            })
    assert tt_errors == 0

    # 2. Continuous 8-cycle live accumulation trace (ZERO host copying between cycles!)
    #    Sequence: X = [1, 0, 1, 1, 1, 0, 1, 1] starting from Q=0:
    #    0 +1->1(C=0) +0->1(C=0) +1->0(C=1) +1->1(C=0) +1->0(C=1) +0->0(C=0) +1->1(C=0) +1->0(C=1)
    x_seq = [1, 0, 1, 1, 1, 0, 1, 1]
    g = np.tile(c, (circ["H"], 1))
    trace = []
    cyc_rows = []
    q_ref = 0
    tick = 0
    seq_errors = 0
    max_z2_seq = 0; max_sp_seq = 0
    for idx, x_in in enumerate(x_seq, 1):
        q_before = q_ref
        g, q_obs, c_obs, s_res, z2_l, sp_l, tick = run_one_clock_cycle(
            circ, g, x_in, trace=trace, cyc_idx=idx, tick_start=tick
        )
        q_exp = q_before ^ x_in
        c_exp = q_before & x_in
        ok = (q_obs == q_exp and c_obs == c_exp and s_res == 0 and z2_l == 0 and sp_l == 0)
        if not ok:
            seq_errors += 1
        max_z2_seq = max(max_z2_seq, z2_l); max_sp_seq = max(max_sp_seq, sp_l)
        cyc_rows.append({
            "cycle": idx, "Q_before": q_before, "X_in": x_in,
            "Q_next_exp": q_exp, "Q_next_obs": q_obs,
            "Cout_exp": c_exp, "Cout_obs": c_obs,
            "master_bits": int(np.sum(g[[circ["M0"], circ["M1"]]] != c)),
            "slave_residual_bits": s_res,
            "z2_leak": z2_l, "sponge_leak": sp_l,
            "verdict": "PASS" if ok else "FAIL",
        })
        q_ref = q_exp
    assert seq_errors == 0 and max_z2_seq == 0 and max_sp_seq == 0

    # 3. Causal Ablation Tests (prove live internal CA loop is genuinely doing the work!)
    ablations = {}
    for abl_name, kwargs in [
        ("cut_Q_feedback_wire", {"cut_feedback_xor": True}),
        ("cut_S_to_M_writeback", {"cut_writeback": True}),
        ("cut_Master_UP_via", {"cut_master_up_via": True}),
    ]:
        c_abl = build_accumulator_3d(**kwargs)
        g_a = np.tile(c_abl["c"], (c_abl["H"], 1))
        obs_q = []; obs_c = []
        for x_in in x_seq:
            g_a, qo, co, _, _, _, _ = run_one_clock_cycle(c_abl, g_a, x_in)
            obs_q.append(qo); obs_c.append(co)
        exp_q = [1, 1, 0, 1, 0, 0, 1, 0]
        exp_c = [0, 0, 1, 0, 1, 0, 0, 1]
        mismatches = sum(int(obs_q[i] != exp_q[i] or obs_c[i] != exp_c[i]) for i in range(len(x_seq)))
        assert mismatches > 0, f"Ablation {abl_name} did not break accumulation!"
        ablations[abl_name] = {
            "observed_Q_seq": obs_q, "observed_Cout_seq": obs_c,
            "expected_Q_seq": exp_q, "expected_Cout_seq": exp_c,
            "cycle_mismatches": int(mismatches),
            "breaks_accumulation": True,
        }

    print(f"  4/4 Transition Table: PASS (0 errors)")
    print(f"  8-Cycle Continuous Live Trace ({tick} ticks, 0 host copying): PASS (0 errors, z2_leak=0, sp_leak=0)")
    print(f"  Locality: {loc['n_links']} links ({loc['n_horiz_links']} horiz + {loc['n_z_via_links']} z-vias), "
          f"max_d={loc['max_link_dist']}, max_dz={loc['max_dz']}, violations={loc['locality_violations']}, conflicts={loc['write_conflicts']}")
    for k, v in ablations.items():
        print(f"  Ablation ({k}): {v['cycle_mismatches']}/8 cycles broken -> CAUSAL PASS")

    with open(DATA_DIR / "m2_accumulator_truth_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tt_rows[0].keys())); w.writeheader(); w.writerows(tt_rows)
    with open(DATA_DIR / "m2_accumulator_cycles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cyc_rows[0].keys())); w.writeheader(); w.writerows(cyc_rows)
    with open(DATA_DIR / "m2_accumulator_trace.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0].keys())); w.writeheader(); w.writerows(trace)

    out = {
        "experiment": "Milestone 2: Live Coupled 3D 1-Bit Accumulator",
        "lattice": "7x7x3 (147 hexes, W=4, N=24, live z=2 bystander floor)",
        "horizontal_bg_junctions_live": circ["n_bg_junctions"],
        "locality": loc,
        "ticks_per_clock_cycle": 132,
        "truth_table_passed": "4/4",
        "truth_table_errors": int(tt_errors),
        "live_trace_cycles": len(x_seq),
        "live_trace_total_ticks": tick,
        "live_trace_errors": int(seq_errors),
        "host_state_copying": False,
        "control_port_geometry": "4/7 XY-interior (2 strictly 3D-interior on z=1), 3/7 XY-perimeter",
        "bystander_z2_leak_bits": int(max_z2_seq),
        "adjacent_sponge_leak_bits": int(max_sp_seq),
        "truth_table": tt_rows,
        "live_cycles": cyc_rows,
        "ablations": ablations,
        "verdict": "PASS",
    }
    with open(DATA_DIR / "m2_accumulator.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Milestone 2 complete in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
