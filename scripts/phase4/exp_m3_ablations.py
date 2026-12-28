#!/usr/bin/env python3
"""
exp_m3_ablations.py — Milestone 3: Causal Ablation Suite (4/4) on 3D Tiny CPU
=============================================================================
Author: Jamie McGhee

Runs 4 targeted causal ablations on Program A ([INC, INC, INV, NOP])
over 8 continuous autonomous fetch-decode-execute cycles (port_drives == {} for
all t >= 11, 0 interior ports, max_d == 1, max_dz == 1, 0 z=2 / sponge leak):

  1. cut_clock_ring  : sever clock-ring loop at p_OR0 -> clock halts after 1st pass,
                       CPU freezes cleanly (PC & ACC stall instead of cycling).
  2. cut_pc_to_rom   : disconnect 2-bit PC address bus (PC0 & PC1) into 2-to-4 Address Decoder ->
                       ROM locks to slot 0 (CPU fails to advance through ROM slots).
  3. cut_rom_to_alu  : disconnect 2-bit decoded opcode bus (OP0 & OP1) into 2-Bit ALU ->
                       ALU stops executing programmed opcodes (INC/INV/CLR collapse to NOP).
  4. cut_acc1_up_via : sever ACC bit-1 Master UP vertical z-via ->
                       A1 latch/carry breaks cleanly.
"""

import os
import csv
import json
from pathlib import Path
import time

from exp_m2_tiny_cpu import PROGRAM_A, build_autonomous_tiny_cpu, run_tiny_cpu

REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase4/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase4")).resolve()
DATA_DIR = PHASE_DATA


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    n_cycles = 8

    ablation_specs = [
        (
            "cut_clock_ring",
            {"cut_clock_ring": True},
            "Sever autonomous hexagonal clock ring loop at p_OR0",
        ),
        (
            "cut_pc_to_rom",
            {"cut_pc_to_rom": True},
            "Disconnect 2-bit PC address bus (PC0 & PC1) into 2-to-4 ROM Address Decoder",
        ),
        (
            "cut_rom_to_alu",
            {"cut_rom_to_alu": True},
            "Disconnect 2-bit decoded opcode bus (OP0 & OP1) from 4-to-1 ROM Mux into 2-Bit ALU",
        ),
        (
            "cut_acc1_up_via",
            {"cut_acc1_up_via": True},
            "Sever ACC bit-1 Master UP vertical z-via (M0 -> M1)",
        ),
    ]

    results = {}
    summary_rows = []
    all_pass = True

    for name, kwargs, desc in ablation_specs:
        ta = time.perf_counter()
        sys_d = build_autonomous_tiny_cpu(**kwargs)
        run = run_tiny_cpu(sys_d, PROGRAM_A, n_cycles=n_cycles, check_limit_cycle=False)
        dt = time.perf_counter() - ta

        pc_seq = [r["obs_PC"] for r in run["cycles"]]
        op_seq = [r["obs_OP"] for r in run["cycles"]]
        acc_seq = [r["obs_ACC"] for r in run["cycles"]]
        exp_pc = [r["exp_PC"] for r in run["cycles"]]
        exp_op = [r["exp_OP"] for r in run["cycles"]]
        exp_acc = [r["exp_ACC"] for r in run["cycles"]]

        # Verify expected causal breakdown + strict 0 leak invariants
        if name == "cut_clock_ring":
            # Clock stops after initial transient; PC and ACC never cycle through all 4 states
            causal_ok = (len(set(pc_seq[1:])) == 1) and (len(set(acc_seq[1:])) == 1) and (run["errors"] >= 6)
            effect = f"CPU frozen after cycle 1 (PC stuck at {pc_seq[-1]}, ACC stuck at {acc_seq[-1]})"
        elif name == "cut_pc_to_rom":
            # PC still increments, but decoder sees 00 (PC0 & PC1 disconnected) -> ROM locks to slot 0
            op_mismatches = sum(1 for o, e in zip(op_seq, exp_op) if o != e)
            causal_ok = (pc_seq == exp_pc) and (op_mismatches >= 2) and (acc_seq != exp_acc)
            effect = f"PC still counts 01..00, but ROM locked to slot 0 ({op_mismatches}/{n_cycles} OP mismatches, ACC diverges)"
        elif name == "cut_rom_to_alu":
            # PC & ROM still work, but ALU sees 00 (OP0 & OP1 disconnected) -> all opcodes collapse to NOP!
            causal_ok = (pc_seq == exp_pc) and (op_seq == exp_op) and (acc_seq != exp_acc)
            effect = f"PC & ROM intact, but ALU ignores OP0 & OP1 (ACC={acc_seq}, expected={exp_acc})"
        elif name == "cut_acc1_up_via":
            # PC & ROM & A0 intact, but A1 Master UP via severed -> A1 latch/carry breaks!
            a1_obs = [s[0] for s in acc_seq]
            a1_exp = [s[0] for s in exp_acc]
            causal_ok = (pc_seq == exp_pc) and (op_seq == exp_op) and (a1_obs != a1_exp)
            effect = f"PC & ROM intact, A1 latch/carry broken (A1 obs={''.join(a1_obs)} vs exp={''.join(a1_exp)})"
        else:
            causal_ok = False
            effect = "unknown"

        leak_ok = (
            run["max_z2_leak"] == 0
            and run["max_sponge_leak"] == 0
            and run["max_rom_drift"] == 0
            and run["cbar_drift"] == 0
            and sys_d["loc"]["strictly_local"]
            and sys_d["port_audit"]["perimeter_only"]
        )
        passed = causal_ok and leak_ok
        if not passed:
            all_pass = False

        results[name] = {
            "description": desc,
            "verdict": "PASS" if passed else "FAIL",
            "causal_effect_verified": causal_ok,
            "effect_summary": effect,
            "n_cycles": n_cycles,
            "total_ticks": run["total_ticks"],
            "cycle_errors_vs_intact": run["errors"],
            "obs_PC_seq": pc_seq,
            "exp_PC_seq": exp_pc,
            "obs_OP_seq": op_seq,
            "exp_OP_seq": exp_op,
            "obs_ACC_seq": acc_seq,
            "exp_ACC_seq": exp_acc,
            "max_z2_leak": run["max_z2_leak"],
            "max_sponge_leak": run["max_sponge_leak"],
            "max_rom_drift": run["max_rom_drift"],
            "cbar_drift": run["cbar_drift"],
            "locality": sys_d["loc"],
            "port_audit": sys_d["port_audit"],
            "gate_table_sha256": sys_d["gate_sha256"],
        }
        summary_rows.append({
            "ablation": name,
            "verdict": "PASS" if passed else "FAIL",
            "errors_vs_intact": run["errors"],
            "obs_PC_seq": " ".join(pc_seq),
            "obs_OP_seq": " ".join(op_seq),
            "obs_ACC_seq": " ".join(acc_seq),
            "max_z2_leak": run["max_z2_leak"],
            "max_sponge_leak": run["max_sponge_leak"],
            "max_rom_drift": run["max_rom_drift"],
        })
        print(f"  [M3 {name:16s}] {'PASS' if passed else 'FAIL'} | err={run['errors']}/{n_cycles} | z2={run['max_z2_leak']} sp={run['max_sponge_leak']} rom_d={run['max_rom_drift']} | {effect} ({dt:.2f}s)")

    out_json = {
        "milestone": "M3_causal_ablation_suite",
        "verdict": "PASS" if all_pass else "FAIL",
        "program_tested": "Program A [INC, INC, INV, NOP]",
        "n_ablations_passed": sum(1 for v in results.values() if v["verdict"] == "PASS"),
        "n_ablations_total": len(ablation_specs),
        "ablations": results,
    }
    with open(DATA_DIR / "m3_ablations.json", "w") as f:
        json.dump(out_json, f, indent=2)

    with open(DATA_DIR / "m3_ablations_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    print(f"[M3] Verdict: {out_json['verdict']} ({out_json['n_ablations_passed']}/{out_json['n_ablations_total']}) | Total runtime: {time.perf_counter() - t0:.2f}s")
    assert all_pass, "M3 causal ablation suite FAILED!"


if __name__ == "__main__":
    main()
