#!/usr/bin/env python3
"""
exp_m3_ablations.py — Milestone 3: Causal Ablation Suite (4/4 Targeted Structural Cuts)
========================================================================================
Author: Jamie McGhee

Verifies 4 targeted single-mechanism structural ablations on the 88x88x3 Autonomous
Decision-Making 3D CPU (pure 2-state {0, 1} single-snapshot parallel CA, max_d = 1,
max_dz = 1, 0 violations/conflicts, 1/1 XY-perimeter START port, 0 interior ports,
0 z = 2 bystander / sponge / ROM / ~c leak across all 4 ablations):

  1. cut_clock_ring (Program A): cuts ring feedback L[K-1] -> p_OR0 -> clock pulse dies
     after initial single pass, CPU freezes cleanly (0 state transitions for cycles 2..10).
  2. cut_branch_zero_wire (Program A): cuts backward ACC -> ZERO_FLAG -> take_br wire ->
     JZ_SKIP loses conditional branching and degrades to PC + 1 on Cycle 7 (ACC == 00).
  3. cut_ram_up_via (Program B): cuts upward 3D retention vias in R0 & R1 latches ->
     writable 3D RAM fails to retain stored bits (RAM == 00 across all cycles).
  4. cut_rom_to_alu (Program A): cuts ROM opcode feeds OP0/OP1 into ALU gating ->
     programmed ALU opcodes stop executing (ACC == 00 across all cycles while PC advances).
"""

import os
import json
from pathlib import Path
import time

from exp_m2_decision_cpu import (
    PROGRAM_A,
    PROGRAM_B,
    build_autonomous_decision_cpu,
    run_decision_cpu,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase5/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase5")).resolve()
DATA_DIR = PHASE_DATA


def compact_cycles(cycles: list) -> list:
    return [
        {
            "cycle": r["cycle"],
            "tick": r["tick"],
            "exec_PC": r["exec_PC"],
            "exec_OP": r["exec_OP"],
            "exp_PC": r["exp_PC"],
            "obs_PC": r["obs_PC"],
            "exp_ACC": r["exp_ACC"],
            "obs_ACC": r["obs_ACC"],
            "exp_RAM": r["exp_RAM"],
            "obs_RAM": r["obs_RAM"],
            "pass_vs_baseline": r["pass"],
        }
        for r in cycles
    ]


def main():
    t0 = time.perf_counter()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    n_cycles = 10

    # Load baseline reference SHA-256 from M2 JSON if present, else compute
    m2_path = DATA_DIR / "m2_decision_cpu.json"
    baseline_sha = None
    if m2_path.exists():
        with open(m2_path) as f:
            baseline_sha = json.load(f)["gate_table_sha256"]

    specs = [
        {
            "name": "cut_clock_ring",
            "program_label": "Program A",
            "program": PROGRAM_A,
            "kwargs": {"cut_clock_ring": True},
            "mechanism": "Cut outer hexagonal clock ring feedback (L[59] -> p_OR0); single START wave executes once then ring dies.",
        },
        {
            "name": "cut_branch_zero_wire",
            "program_label": "Program A",
            "program": PROGRAM_A,
            "kwargs": {"cut_branch_zero_wire": True},
            "mechanism": "Cut backward Zero-Flag branch wire (Z -> take_br forced 0); JZ_SKIP degrades from PC+2 to PC+1 when ACC == 00.",
        },
        {
            "name": "cut_ram_up_via",
            "program_label": "Program B",
            "program": PROGRAM_B,
            "kwargs": {"cut_ram_up_via": True},
            "mechanism": "Cut upward 3D retention vias in R0 & R1 P=2 latches; writable 3D RAM fails to retain/return stored bits.",
        },
        {
            "name": "cut_rom_to_alu",
            "program_label": "Program A",
            "program": PROGRAM_A,
            "kwargs": {"cut_rom_to_alu": True},
            "mechanism": "Cut ROM opcode feeds (OP0, OP1) into ALU gating; programmed ALU opcodes stop executing while PC still advances.",
        },
    ]

    results = {}
    all_pass = True

    for sp in specs:
        name = sp["name"]
        sys_d = build_autonomous_decision_cpu(**sp["kwargs"])
        run = run_decision_cpu(
            sys_d, sp["program"], n_cycles=n_cycles, arch_period=7, check_limit_cycle=False
        )
        cycs = run["cycles"]

        # Common hard invariants
        inv_ok = (
            sys_d["loc"]["strictly_local"]
            and sys_d["loc"]["max_link_dist"] == 1
            and sys_d["loc"]["max_dz"] == 1
            and sys_d["loc"]["locality_violations"] == 0
            and sys_d["loc"]["write_conflicts"] == 0
            and sys_d["port_audit"]["perimeter_ports"] == 1
            and sys_d["port_audit"]["interior_ports"] == 0
            and run["max_z2_leak"] == 0
            and run["max_sponge_leak"] == 0
            and run["max_rom_drift"] == 0
            and run["cbar_drift"] == 0
        )

        obs_pcs  = [r["obs_PC"]  for r in cycs]
        obs_accs = [r["obs_ACC"] for r in cycs]
        obs_rams = [r["obs_RAM"] for r in cycs]
        n_div = sum(1 for r in cycs if not r["pass"])

        # Ablation-specific causal assertions
        if name == "cut_clock_ring":
            # After initial single-pass wave, CPU must freeze (0 state changes for cycles 2..10)
            states = [(r["obs_PC"], r["obs_ACC"], r["obs_RAM"]) for r in cycs]
            post_c1_changes = sum(1 for i in range(1, len(states)) if states[i] != states[i - 1])
            causal_ok = (post_c1_changes == 0) and (n_div >= 8)
            diag = {
                "frozen_state": {"PC": obs_pcs[-1], "ACC": obs_accs[-1], "RAM": obs_rams[-1]},
                "post_cycle1_transitions": post_c1_changes,
                "divergent_cycles_vs_baseline": n_div,
            }
        elif name == "cut_branch_zero_wire":
            # Cycles 1..6 match baseline; Cycle 7 (JZ_SKIP with ACC==00) MUST degrade from PC=00 to PC=11!
            c1_6_match = all(r["pass"] for r in cycs[:6])
            c7_pc = cycs[6]["obs_PC"]
            c7_exp_baseline_pc = cycs[6]["exp_PC"]
            causal_ok = c1_6_match and (c7_exp_baseline_pc == "00") and (c7_pc == "11")
            diag = {
                "cycles_1_to_6_match_baseline": c1_6_match,
                "cycle7_baseline_exp_PC": c7_exp_baseline_pc,
                "cycle7_ablated_obs_PC": c7_pc,
                "divergent_cycles_vs_baseline": n_div,
            }
        elif name == "cut_ram_up_via":
            # RAM must fail to retain stored bits (obs_RAM == "00" on all 10 cycles, diverging on Cycle 2!)
            ram_nonzero = sum(1 for v in obs_rams if v != "00")
            c2_ram_exp = cycs[1]["exp_RAM"]
            c2_ram_obs = cycs[1]["obs_RAM"]
            causal_ok = (ram_nonzero == 0) and (c2_ram_exp == "01") and (c2_ram_obs == "00") and (n_div >= 8)
            diag = {
                "ram_nonzero_cycles": ram_nonzero,
                "cycle2_baseline_exp_RAM": c2_ram_exp,
                "cycle2_ablated_obs_RAM": c2_ram_obs,
                "divergent_cycles_vs_baseline": n_div,
            }
        elif name == "cut_rom_to_alu":
            # ACC stays "00" across all 10 cycles while PC continues advancing!
            acc_nonzero = sum(1 for v in obs_accs if v != "00")
            pc_transitions = sum(1 for i in range(1, len(obs_pcs)) if obs_pcs[i] != obs_pcs[i - 1])
            causal_ok = (acc_nonzero == 0) and (pc_transitions >= 8) and (n_div >= 8)
            diag = {
                "acc_nonzero_cycles": acc_nonzero,
                "pc_transitions": pc_transitions,
                "divergent_cycles_vs_baseline": n_div,
            }
        else:
            raise ValueError(name)

        verdict = "PASS" if (inv_ok and causal_ok) else "FAIL"
        if verdict != "PASS":
            all_pass = False

        results[name] = {
            "verdict": verdict,
            "program_label": sp["program_label"],
            "program_names": run["program_names"],
            "mechanism": sp["mechanism"],
            "n_cycles": n_cycles,
            "gate_table_sha256": sys_d["gate_sha256"],
            "distinct_from_baseline": (baseline_sha is None or sys_d["gate_sha256"] != baseline_sha),
            "locality": sys_d["loc"],
            "port_audit": sys_d["port_audit"],
            "max_z2_leak": run["max_z2_leak"],
            "max_sponge_leak": run["max_sponge_leak"],
            "max_rom_drift": run["max_rom_drift"],
            "cbar_drift": run["cbar_drift"],
            "diagnostics": diag,
            "cycles": compact_cycles(cycs),
        }
        print(
            f"[M3] {name:22s} | {verdict} | gates={sys_d['loc']['n_gates']} links={sys_d['loc']['n_links']} "
            f"| z2={run['max_z2_leak']} sp={run['max_sponge_leak']} rom={run['max_rom_drift']} "
            f"| diag={diag}"
        )

    dt = time.perf_counter() - t0
    overall = "PASS" if all_pass else "FAIL"
    out = {
        "milestone": "M3_Causal_Ablation_Suite",
        "verdict": overall,
        "n_passed": sum(1 for r in results.values() if r["verdict"] == "PASS"),
        "n_total": len(results),
        "baseline_gate_table_sha256": baseline_sha,
        "max_z2_leak_all": max(r["max_z2_leak"] for r in results.values()),
        "max_sponge_leak_all": max(r["max_sponge_leak"] for r in results.values()),
        "ablations": results,
    }
    with open(DATA_DIR / "m3_ablations.json", "w") as f:
        json.dump(out, f, indent=2)

    print(f"[M3] Overall={overall} ({out['n_passed']}/{out['n_total']}) | max_z2_leak={out['max_z2_leak_all']} | t={dt:.2f}s")
    assert overall == "PASS", "M3 FAILED!"


if __name__ == "__main__":
    main()
