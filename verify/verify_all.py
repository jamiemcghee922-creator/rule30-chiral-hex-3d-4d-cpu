#!/usr/bin/env python3
"""Live verification of the Paper 6 results.

Default mode (python3 verify/verify_all.py):
  * cross-checks the published Phase 1-5 and layout-engine metrics in data/,
  * exhaustively checks the Phase 5 algebraic gate equations over all 384 states,
  * re-runs live simulations for every phase (Phase 1 Test 3, all of Phases 2 and 3,
    Phase 4 M1, Phase 5 M1) in a temporary directory and compares the freshly
    produced data with the published data/,
  * re-runs the 3D layout engine live on the phase4_cpu benchmark, including the
    10 built-in fault-injection tests, layout verification and the combined
    clock/reset tree simulation, and compares with the published benchmark data.

Full mode (python3 verify/verify_all.py --full) additionally:
  * re-runs every Phase 1-5 experiment and figure script,
  * re-runs Phase 5 Programs C and D on the identical compiled hardware,
  * re-runs all three layout benchmarks, the layout figure and the viewer build.

All re-runs write only into a temporary directory; the published data/ is never modified.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
FULL = "--full" in sys.argv[1:]

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" ({detail})" if detail else ""), flush=True)
    return bool(ok)


def load(rel: str):
    return json.loads((DATA / rel).read_text(encoding="utf-8"))


def strip_runtime(o):
    if isinstance(o, dict):
        return {k: strip_runtime(v) for k, v in o.items() if k not in ("runtime_sec", "elapsed_sec")}
    if isinstance(o, list):
        return [strip_runtime(v) for v in o]
    return o


def csv_strip_runtime(path: Path):
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    for r in rows:
        r.pop("runtime_sec", None)
    return rows


def compare_dirs(label: str, fresh: Path, published: Path, names: list[str] | None = None) -> None:
    files = sorted(p.name for p in published.iterdir() if p.suffix in (".json", ".csv"))
    if names is not None:
        files = [f for f in files if f in names]
    same = 0
    diffs = []
    for f in files:
        a, b = fresh / f, published / f
        if not a.exists():
            diffs.append(f"{f} (not produced)")
            continue
        if f.endswith(".json"):
            eq = strip_runtime(json.loads(a.read_text())) == strip_runtime(json.loads(b.read_text()))
        else:
            eq = csv_strip_runtime(a) == csv_strip_runtime(b)
        if eq:
            same += 1
        else:
            diffs.append(f)
    check(f"{label}: fresh output matches published data ({same}/{len(files)} files)",
          not diffs and len(files) > 0, "differs: " + ", ".join(diffs) if diffs else "identical, ignoring wall-clock runtime_sec")


def run_script(script: Path, env_extra: dict, label: str) -> bool:
    env = dict(os.environ)
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "MPLBACKEND": "Agg"})
    env.update(env_extra)
    t = time.time()
    proc = subprocess.run([sys.executable, "-B", str(script)], cwd=str(REPO), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ok = proc.returncode == 0
    if not ok:
        print(proc.stdout[-3000:])
    return check(f"{label}: live run of {script.relative_to(REPO)}", ok,
                 f"exit {proc.returncode}, {time.time() - t:.1f} s")


def check_published_metrics() -> None:
    print("\n== Published Phase 1-5 and layout metrics in data/ ==")
    t1 = load("phase1/test1_3d_via_crossover.json")
    check("Phase 1 Test 1: 3D vias and 3D crossover verdicts PASS",
          t1["verdict_via"] == "PASS" and t1["verdict_crossover"] == "PASS")
    check("Phase 1 Test 1: crossover truth table 4/4 (64/64 OA phases)",
          t1["paper5_comparison"]["phase1_3d_crossover"]["truth_table_passed"] == "4/4 (64/64 OA phases)")
    t2 = load("phase1/test2_3d_adder_latch.json")
    check("Phase 1 Test 2: primitives, full adder (8/8), memory latch PASS",
          t2["verdict_primitives"] == "PASS" and t2["verdict_full_adder"] == "PASS"
          and t2["full_adder_meta"]["truth_table_passed"] == "8/8" and t2["verdict_memory_latch"] == "PASS")
    t3 = load("phase1/test3_4d_polyhedral.json")
    check("Phase 1 Test 3: 4D hyper-stack crossing 16/16 PASS",
          t3["test3a_4d_hyperstack"]["truth_table_passed"] == "16/16" and t3["test3a_4d_hyperstack"]["verdict"] == "PASS")
    alg = t3["test3b_polyhedral"].get("algebraic_obstructions", {})
    check("Phase 1 Test 3: 5-fold algebraic obstruction recorded (32 assignments)",
          "32" in json.dumps(alg), "algebraic_obstructions present" if alg else "missing")

    m1 = load("phase2/m1_width_latch.json")
    check("Phase 2 M1: W=48 <-> W=4 bridge PASS", m1["option_b_w48_w4_bridge"]["verdict"] == "PASS")
    m2 = load("phase2/m2_accumulator.json")
    check("Phase 2 M2: accumulator truth table 4/4, verdict PASS",
          m2["truth_table_passed"] == "4/4" and m2["verdict"] == "PASS")
    check("Phase 2 M3: 2-bit counter verdict PASS", load("phase2/m3_2bit_counter.json")["verdict"] == "PASS")

    for rel in ("phase3/m1_edge_counter.json", "phase3/m2_auto_clock.json", "phase3/m3_auto_counter.json"):
        check(f"Phase 3 {Path(rel).stem}: verdict PASS", load(rel)["verdict"] == "PASS")

    check("Phase 4 M1: ALU + accumulator verdict PASS", load("phase4/m1_alu_acc.json")["verdict"] == "PASS")
    p4 = load("phase4/m2_tiny_cpu.json")
    check("Phase 4 M2: tiny CPU Programs A and B PASS on identical hardware",
          p4["verdict"] == "PASS" and p4["progA"]["verdict"] == "PASS" and p4["progB"]["verdict"] == "PASS"
          and p4["identical_hardware_verified"] is True
          and p4["compiled_gate_table_sha256_progA"] == p4["compiled_gate_table_sha256_progB"])
    p4m3 = load("phase4/m3_ablations.json")
    check("Phase 4 M3: causal ablations 4/4 PASS",
          p4m3["verdict"] == "PASS" and p4m3["n_ablations_passed"] == 4 and p4m3["n_ablations_total"] == 4)

    p5m1 = load("phase5/m1_branch_ram.json")
    check("Phase 5 M1: branch + RAM unit PASS, 8/8 JZ_SKIP cases, 0 errors",
          p5m1["verdict"] == "PASS" and str(p5m1["jz_branch_cases_verified"]).startswith("8")
          and p5m1["errors"] == 0 and p5m1["max_z2_leak"] == 0,
          f"jz={p5m1['jz_branch_cases_verified']}, errors={p5m1['errors']}")
    p5 = load("phase5/m2_decision_cpu.json")
    sha = p5["gate_table_sha256"]
    check("Phase 5 M2: compiled hardware SHA-256 7a81207a626be4cc...",
          sha == "7a81207a626be4ccb217492cd744390fd180305401ee5e51c678795d1b9022b2", sha[:16])
    lat = p5["lattice"]
    check("Phase 5 M2: lattice 88 x 88 x 3", (lat["L_q"], lat["L_r"], lat["L_z"]) == (88, 88, 3), str(lat))
    loc = p5["locality"]
    check("Phase 5 M2: 16,008 gates / 47,100 links, strictly local",
          loc["n_gates"] == 16008 and loc["n_links"] == 47100 and loc["strictly_local"] is True)
    for prog, rom, ncyc, taken, not_taken in (
        ("program_A", "7e5e5ed3cef36a91", 16, 2, 2),
        ("program_B", "140063c68e22f1dc", 24, 1, 5),
    ):
        pr = p5[prog]
        lc = pr["limit_cycle"]
        check(f"Phase 5 M2 {prog}: PASS, {ncyc} cycles, 0 errors, JZ {taken}/{not_taken}, exact limit cycle",
              pr["verdict"] == "PASS" and pr["n_cycles"] == ncyc and pr["errors"] == 0
              and pr["jz_taken_count"] == taken and pr["jz_not_taken_count"] == not_taken
              and pr["rom_init_sha256"].startswith(rom) and lc["all_exact_match"] is True
              and pr["max_z2_leak"] == 0,
              f"lc {lc['n_matches']}/{lc['n_checked']}")
    p5m3 = load("phase5/m3_ablations.json")
    check("Phase 5 M3: causal ablations 4/4 PASS",
          p5m3["verdict"] == "PASS" and p5m3["n_passed"] == 4 and p5m3["n_total"] == 4
          and p5m3["baseline_gate_table_sha256"] == sha)

    lb = load("layout_engine/benchmark_results.json")
    names = [b["name"] for b in lb["benchmarks"]]
    check("Layout engine: 3/3 benchmarks routed, verified, simulated, 0 violations, 0 z=2 leak",
          names == ["phase4_cpu", "phase5_cpu", "compact_stress"]
          and all(b["routed"] and b["verify_ok"] and b["simulation_ok"] and b["violations"] == 0
                  and b["z2_leak_cells"] == 0 for b in lb["benchmarks"]), ", ".join(names))
    fps = {b["name"]: tuple(b["footprint"]) for b in lb["benchmarks"]}
    check("Layout engine: footprints 66x66x3, 120x120x3, 108x108x3",
          fps == {"phase4_cpu": (66, 66, 3), "phase5_cpu": (120, 120, 3), "compact_stress": (108, 108, 3)}, str(fps))
    adv = lb["adversarial"]
    check("Layout engine: built-in fault-injection tests 10/10 caught",
          adv["passed"] == 10 and adv["total"] == 10 and adv["ok"] is True and all(c["caught"] for c in adv["cases"]))
    trees = 0
    sw = True
    for b in lb["benchmarks"]:
        cc = b["combined_clock"]
        trees += len([n for n in cc["nets"] if n["net"] != "START"])
        if not cc["ok"] or cc["z2_leak_cells"] != 0:
            sw = False
        for n in b["deskew"]["nets"].values():
            if not n.get("single_writer", False):
                sw = False
    check("Layout engine: 12/12 combined clock/reset trees simulated OK, single-writer, 0 z=2 leak",
          trees == 12 and sw, f"trees={trees}")
    rows = list(csv.DictReader((DATA / "layout_engine/benchmark_summary.csv").open(newline="")))
    parity = all(
        int(r["routed"]) == 1 and int(r["verify_ok"]) == 1 and int(r["simulation_ok"]) == 1
        and int(r["violations"]) == 0 and int(r["z2_leak_cells"]) == 0
        and [int(r["footprint_w"]), int(r["footprint_h"]), int(r["footprint_z"])] == list(fps[r["name"]])
        and int(r["max_hop_skew"]) == next(b["max_hop_skew"] for b in lb["benchmarks"] if b["name"] == r["name"])
        for r in rows
    )
    check("Layout engine: benchmark_summary.csv agrees with benchmark_results.json", parity and len(rows) == 3)


def check_algebra_384() -> None:
    print("\n== Phase 5 algebraic gate equations, exhaustive over 6 opcodes x 64 states ==")
    errors = 0
    total = 0
    for op in range(6):
        op2, op1, op0 = (op >> 2) & 1, (op >> 1) & 1, op & 1
        for pc in range(4):
            pc1, pc0 = (pc >> 1) & 1, pc & 1
            for acc in range(4):
                a1, a0 = (acc >> 1) & 1, acc & 1
                for ram in range(4):
                    r1, r0 = (ram >> 1) & 1, ram & 1
                    total += 1
                    Z = (1 - a0) & (1 - a1)
                    is_jz = op2 & (1 - op0)
                    take_br = is_jz & Z
                    pc0_n = pc0 ^ (1 - take_br)
                    pc1_n = pc1 ^ (take_br | pc0)
                    is_alu = 1 - op2
                    alu_op0 = is_alu & op0
                    alu_op1 = is_alu & op1
                    is_clr = alu_op1 & alu_op0
                    not_clr = 1 - is_clr
                    flip0 = alu_op1 ^ alu_op0
                    alu_a0 = (a0 ^ flip0) & not_clr
                    inc_carry = alu_op0 & a0
                    flip1 = alu_op1 ^ inc_carry
                    alu_a1 = (a1 ^ flip1) & not_clr
                    is_swap = op2 & op0
                    sd0 = is_swap & (a0 ^ r0)
                    sd1 = is_swap & (a1 ^ r1)
                    got = ((pc1_n << 1) | pc0_n, ((alu_a1 ^ sd1) << 1) | (alu_a0 ^ sd0), ((r1 ^ sd1) << 1) | (r0 ^ sd0))
                    if op == 0:
                        exp = ((pc + 1) % 4, acc, ram)
                    elif op == 1:
                        exp = ((pc + 1) % 4, (acc + 1) % 4, ram)
                    elif op == 2:
                        exp = ((pc + 1) % 4, (~acc) & 3, ram)
                    elif op == 3:
                        exp = ((pc + 1) % 4, 0, ram)
                    elif op == 4:
                        exp = ((pc + (2 if acc == 0 else 1)) % 4, acc, ram)
                    else:
                        exp = ((pc + 1) % 4, ram, acc)
                    if got != exp:
                        errors += 1
    check(f"Phase 5 algebraic gate equations exhaustive {total - errors}/{total}", errors == 0 and total == 384,
          f"errors={errors}")


PHASE_RUNS_DEFAULT = {
    1: ["exp_test3_4d_polyhedral.py"],
    2: ["exp_m1_width_latch.py", "exp_m2_accumulator.py", "exp_m3_2bit_counter.py"],
    3: ["exp_m1_edge_counter.py", "exp_m2_auto_clock.py", "exp_m3_auto_counter.py"],
    4: ["exp_m1_alu_acc.py"],
    5: ["exp_m1_branch_ram.py"],
}
PHASE_RUNS_FULL = {
    1: ["exp_test1_3d_via_crossover.py", "exp_test2_3d_adder_latch.py", "exp_test3_4d_polyhedral.py", "make_figures.py"],
    2: ["exp_m1_width_latch.py", "exp_m2_accumulator.py", "exp_m3_2bit_counter.py", "make_figures.py"],
    3: ["exp_m1_edge_counter.py", "exp_m2_auto_clock.py", "exp_m3_auto_counter.py", "make_figures.py"],
    4: ["exp_m1_alu_acc.py", "exp_m2_tiny_cpu.py", "exp_m3_ablations.py", "make_figures.py"],
    5: ["exp_m1_branch_ram.py", "exp_m2_decision_cpu.py", "exp_m3_ablations.py", "make_figures.py"],
}
OUTPUTS = {
    (1, "exp_test1_3d_via_crossover.py"): ["test1_3d_crossover.csv", "test1_3d_via_crossover.json", "test1_via_verification.csv"],
    (1, "exp_test2_3d_adder_latch.py"): ["test2_3d_adder_latch.json", "test2_3d_full_adder.csv", "test2_latch_stress_trace.csv", "test2_memory_latch.csv", "test2_primitives.csv"],
    (1, "exp_test3_4d_polyhedral.py"): ["test3_4d_crossing.csv", "test3_4d_polyhedral.json", "test3_polyhedral_defects.csv"],
    (2, "exp_m1_width_latch.py"): ["m1_bridge_trace.csv", "m1_bridge_transitions.csv", "m1_width_latch.json"],
    (2, "exp_m2_accumulator.py"): ["m2_accumulator.json", "m2_accumulator_cycles.csv", "m2_accumulator_trace.csv", "m2_accumulator_truth_table.csv"],
    (2, "exp_m3_2bit_counter.py"): ["m3_2bit_counter.json", "m3_2bit_counter_cycles.csv", "m3_2bit_counter_trace.csv"],
    (3, "exp_m1_edge_counter.py"): ["m1_edge_counter.json", "m1_edge_counter_cycles.csv", "m1_edge_counter_trace.csv"],
    (3, "exp_m2_auto_clock.py"): ["m2_auto_clock.json", "m2_auto_clock_phases.csv", "m2_auto_clock_trace.csv"],
    (3, "exp_m3_auto_counter.py"): ["m3_auto_counter.json", "m3_auto_counter_cycles.csv", "m3_auto_counter_trace.csv"],
    (4, "exp_m1_alu_acc.py"): ["m1_alu_acc.json", "m1_alu_acc_cycles.csv", "m1_alu_acc_trace.csv"],
    (4, "exp_m2_tiny_cpu.py"): ["m2_cpu_progA_cycles.csv", "m2_cpu_progA_trace.csv", "m2_cpu_progB_cycles.csv", "m2_cpu_progB_trace.csv", "m2_tiny_cpu.json"],
    (4, "exp_m3_ablations.py"): ["m3_ablations.json", "m3_ablations_summary.csv"],
    (5, "exp_m1_branch_ram.py"): ["m1_branch_ram.json", "m1_branch_ram_cycles.csv", "m1_branch_ram_trace.csv"],
    (5, "exp_m2_decision_cpu.py"): ["m2_cpu_progA_cycles.csv", "m2_cpu_progA_trace.csv", "m2_cpu_progB_cycles.csv", "m2_cpu_progB_trace.csv", "m2_decision_cpu.json"],
    (5, "exp_m3_ablations.py"): ["m3_ablations.json"],
}


def rerun_phases(tmp: Path) -> None:
    plan = PHASE_RUNS_FULL if FULL else PHASE_RUNS_DEFAULT
    print("\n== Live re-runs of Phase 1-5 simulations (" + ("full" if FULL else "default") + " mode) ==")
    for phase, scripts in plan.items():
        out = tmp / f"phase{phase}"
        out.mkdir(parents=True, exist_ok=True)
        img = tmp / "figures" / f"phase{phase}"
        for s in scripts:
            ok = run_script(REPO / "scripts" / f"phase{phase}" / s,
                            {"PAPER6_DATA_DIR": str(out), "PAPER6_IMG_DIR": str(img)}, f"Phase {phase}")
            if ok and (phase, s) in OUTPUTS:
                compare_dirs(f"Phase {phase} {s}", out, DATA / f"phase{phase}", OUTPUTS[(phase, s)])
        if FULL:
            pngs = sorted(img.glob("*.png")) if img.exists() else []
            check(f"Phase {phase}: figure script produced {len(pngs)} PNG file(s)", len(pngs) == 3)


def layout_live_default(tmp: Path) -> None:
    print("\n== Live 3D layout engine check: phase4_cpu benchmark ==")
    code = r'''
import json, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from netlists import BENCHMARKS
import hex_layout_engine as H
from verify_layout import (inject_and_check, simulate_clock_paths, simulate_combined_clock_trees,
                           timing_budget, verify_layout)
sys.path.insert(0, sys.argv[3])
from run_benchmarks import export_layout
d = BENCHMARKS[0]()
t0 = time.time()
layout = H.build_layout(d, max_iter=20)
runtime = time.time() - t0
sim = simulate_clock_paths(layout, max_sinks_per_net=None)
combined = simulate_combined_clock_trees(layout)
sim["combined"] = combined
if not combined["ok"]:
    sim["ok"] = False
sim["z2_leak_cells"] = sim.get("z2_leak_cells", 0) + combined.get("z2_leak_cells", 0)
timing = timing_budget(layout, sim)
verify = verify_layout(layout, timing)
exported = export_layout(layout, timing, verify, sim, runtime)
inj = inject_and_check(layout)
Path(sys.argv[2]).write_text(json.dumps({"benchmark": exported, "adversarial": inj}, sort_keys=True))
'''
    out = tmp / "layout_default.json"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    t = time.time()
    proc = subprocess.run([sys.executable, "-B", "-c", code, str(REPO / "layout_engine" / "src"), str(out),
                           str(REPO / "layout_engine" / "scripts")], env=env, cwd=str(REPO),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        print(proc.stdout[-3000:])
        check("Layout engine: live phase4_cpu build, verify, simulate, fault injection", False, f"exit {proc.returncode}")
        return
    res = json.loads(out.read_text())
    b = res["benchmark"]
    inj = res["adversarial"]
    check("Layout engine: live phase4_cpu routed, verified, 0 violations",
          b["routed"] and b["verify_ok"] and b["violations"] == 0, f"{time.time() - t:.1f} s")
    check("Layout engine: live phase4_cpu combined clock/reset trees simulated, 0 z=2 leak",
          b["simulation_ok"] and b["combined_clock"]["ok"] and b["z2_leak_cells"] == 0)
    check("Layout engine: live phase4_cpu clock/reset trees are single-writer",
          all(n.get("single_writer", False) for n in b["deskew"]["nets"].values()),
          ", ".join(sorted(b["deskew"]["nets"])))
    check(f"Layout engine: live built-in fault-injection tests {inj['passed']}/{inj['total']} caught",
          inj["passed"] == 10 and inj["total"] == 10 and inj["ok"] is True)
    pub = next(x for x in load("layout_engine/benchmark_results.json")["benchmarks"] if x["name"] == "phase4_cpu")
    same = strip_runtime(b) == strip_runtime(pub)
    check("Layout engine: live phase4_cpu result matches published benchmark_results.json", same,
          "identical, ignoring wall-clock runtime_sec" if same else "differs")
    row = next(r for r in csv.DictReader((DATA / "layout_engine/benchmark_summary.csv").open(newline="")) if r["name"] == "phase4_cpu")
    check("Layout engine: live phase4_cpu skew and pulse margin match benchmark_summary.csv",
          int(row["max_hop_skew"]) == b["max_hop_skew"] and int(row["min_pulse_width_margin"]) == b["min_pulse_width_margin"],
          f"skew={b['max_hop_skew']}, margin={b['min_pulse_width_margin']}")


def layout_full(tmp: Path) -> None:
    print("\n== Full 3D layout engine rebuild: all three benchmarks ==")
    out = tmp / "layout"
    out.mkdir(parents=True, exist_ok=True)
    env = {"PAPER6_LAYOUT_OUT": str(out), "PAPER6_IMG_DIR": str(tmp / "figures" / "layout_engine"),
           "PAPER6_VIEWER_OUT": str(tmp / "viewer" / "ChiralHex_Layout_Viewer.html")}
    if not run_script(REPO / "layout_engine" / "scripts" / "run_benchmarks.py", env, "Layout engine"):
        return
    compare_dirs("Layout engine benchmarks", out, DATA / "layout_engine",
                 ["benchmark_results.json", "benchmark_summary.csv"])
    fresh = json.loads((out / "benchmark_results.json").read_text())
    adv = fresh["adversarial"]
    check(f"Layout engine: rebuilt fault-injection tests {adv['passed']}/{adv['total']} caught",
          adv["passed"] == 10 and adv["total"] == 10)
    run_script(REPO / "layout_engine" / "scripts" / "make_figure.py", env, "Layout engine")
    run_script(REPO / "layout_engine" / "scripts" / "build_viewer.py", env, "Layout engine")
    viewer = tmp / "viewer" / "ChiralHex_Layout_Viewer.html"
    if viewer.exists():
        import re
        a = re.sub(r'"runtime_sec":\s*[0-9.]+', '"runtime_sec":0', viewer.read_text(encoding="utf-8"))
        b = re.sub(r'"runtime_sec":\s*[0-9.]+', '"runtime_sec":0',
                   (REPO / "viewer" / "ChiralHex_Layout_Viewer.html").read_text(encoding="utf-8"))
        check("Layout engine: rebuilt viewer HTML matches published viewer (ignoring runtime_sec)", a == b)
    else:
        check("Layout engine: rebuilt viewer HTML produced", False)


def programs_cd_full() -> None:
    print("\n== Phase 5 Programs C and D on the identical compiled hardware ==")
    sys.path.insert(0, str(REPO / "scripts" / "phase5"))
    import exp_m2_decision_cpu as m2  # noqa: E402
    published_sha = load("phase5/m2_decision_cpu.json")["gate_table_sha256"]
    sys_d = m2.build_autonomous_decision_cpu()
    check("Phase 5: freshly compiled hardware SHA-256 equals published SHA-256",
          sys_d["gate_sha256"] == published_sha, sys_d["gate_sha256"][:16])
    expect = {
        "Program C": ([2, 5, 4, 3], 16, 4, "1088c2b1bbdae382", 1, 3, 4),
        "Program D": ([4, 2, 5, 1], 22, 16, "cb4af3e2c866020c", 1, 5, 6),
    }
    for name, (prog, n_cycles, period, rom, taken, not_taken, swaps) in expect.items():
        t = time.time()
        r = m2.run_decision_cpu(sys_d, prog, n_cycles=n_cycles, arch_period=period, check_limit_cycle=True)
        lc = r["limit_cycle"]
        check(f"Phase 5 {name} {r['program_names']}: PASS, 0 ISA errors, JZ {taken}/{not_taken}, "
              f"{swaps} SWAP_RAM, exact limit cycle",
              r["verdict"] == "PASS" and r["errors"] == 0 and r["jz_taken_count"] == taken
              and r["jz_not_taken_count"] == not_taken and r["swap_ram_count"] == swaps
              and r["rom_init_sha256"].startswith(rom) and lc["all_exact_match"] is True
              and r["max_z2_leak"] == 0,
              f"lc {lc['n_matches']}/{lc['n_checked']}, {time.time() - t:.1f} s")
    check("Phase 5: compiled hardware SHA-256 unchanged after Programs C and D",
          m2.chc.compiled_gate_table_sha256(sys_d["compiled"]) == published_sha)


def main() -> int:
    t0 = time.time()
    print("Paper 6 verification - mode:", "FULL" if FULL else "DEFAULT")
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in DATA.rglob("*") if p.is_file()}
    check_published_metrics()
    check_algebra_384()
    tmp = Path(tempfile.mkdtemp(prefix="paper6_verify_"))
    try:
        rerun_phases(tmp)
        if FULL:
            layout_full(tmp)
            programs_cd_full()
        else:
            layout_live_default(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in DATA.rglob("*") if p.is_file()}
    check("Published data/ unchanged by verification", before == after)
    leftovers = [str(p.relative_to(REPO)) for p in REPO.rglob("__pycache__")]
    check("No __pycache__ left in the repository", not leftovers)
    n = len(RESULTS)
    failed = [r for r in RESULTS if not r[1]]
    print(f"\nVerification checks: {n - len(failed)}/{n} PASS, {time.time() - t0:.1f} s")
    if failed:
        for name, _, detail in failed:
            print("  FAILED:", name, detail)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
