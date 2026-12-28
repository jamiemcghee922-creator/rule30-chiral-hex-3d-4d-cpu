#!/usr/bin/env python3
"""Run the three layout benchmarks, verifier, fault injection and simulation.

Author: Jamie McGhee
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # layout_engine/
REPO_ROOT = ROOT.parent
# Benchmark data directory: data/layout_engine/ in this repository (override with PAPER6_LAYOUT_OUT).
LAYOUT_DATA = Path(os.environ.get("PAPER6_LAYOUT_OUT", REPO_ROOT / "data" / "layout_engine")).resolve()
sys.path.insert(0, str(ROOT / "src"))

from netlists import BENCHMARKS  # noqa: E402
import hex_layout_engine as H  # noqa: E402
from verify_layout import (  # noqa: E402
    inject_and_check, simulate_clock_paths, simulate_combined_clock_trees, timing_budget, verify_layout,
)


def _cell(c):
    return [int(c[0]), int(c[1]), int(c[2])]


def export_layout(layout, timing, verify, sim, runtime):
    d = layout["design"]
    pl = layout["placer"]
    rt = layout["router"]
    modules = []
    for m in d.modules:
        cells = []
        for role, cell in sorted(m.cells.items()):
            if isinstance(cell, tuple) and len(cell) == 3:
                cells.append({"role": role, "q": cell[0], "r": cell[1], "z": cell[2]})
        modules.append({"name": m.name, "kind": m.kind, "group": m.group, "cells": cells})
    nets = []
    wire_count = 0
    via_count = 0
    paths = rt.sink_paths
    timing_by = {n["name"]: n for n in timing["nets"]}
    for n in d.nets:
        plist = paths.get(n.name, [])
        hops = []
        for p in plist:
            hops.append(max(0, len(p) - 1))
            for a, b in zip(p, p[1:]):
                wire_count += 1
                if a[2] != b[2]:
                    via_count += 1
        tb = timing_by.get(n.name, {})
        nets.append({
            "name": n.name,
            "cls": n.cls,
            "polarity": n.polarity,
            "paths": [[_cell(c) for c in p] for p in plist],
            "sink_hops": hops,
            "skew": tb.get("skew", 0),
            "skew_budget": tb.get("skew_budget"),
            "pulse_margin": tb.get("pulse_margin"),
        })
    active = set(pl.owner) | set(rt.occ)
    clock_cells = []
    if layout["clock"]:
        for p in sorted(layout["clock"]["cells"]):
            clock_cells.append(_cell(p))
    sim_margin = None
    if sim["paths"]:
        sim_margin = min(rec["solid_width"] for rec in sim["paths"]) - H.MIN_PULSE_TICKS
    return {
        "name": d.name,
        "title": d.title,
        "notes": d.notes,
        "footprint": [d.L_q, d.L_r, 3],
        "grid_pitch": d.grid_pitch,
        "clock_side": d.clock_side,
        "routed": bool(layout["routed"]),
        "message": layout["message"],
        "runtime_sec": round(runtime, 3),
        "active_sites": len(active),
        "wire_steps": wire_count,
        "via_steps": via_count,
        "wire_cells": len(rt.occ),
        "max_hop_skew": timing["max_hop_skew"],
        "min_pulse_width_margin": sim_margin if sim_margin is not None else timing["min_pulse_width_margin"],
        "violations": verify["violation_count"],
        "verify_ok": verify["ok"],
        "verify_counts": verify["counts"],
        "simulation_ok": sim["ok"],
        "combined_clock": sim.get("combined"),
        "simulation_checked": sim["checked"],
        "z2_leak_cells": sim["z2_leak_cells"],
        "iterations": rt.stats["iterations"],
        "modules": modules,
        "clock_cells": clock_cells,
        "nets": nets,
        "deskew": layout.get("deskew", {}),
    }


def main():
    out_dir = LAYOUT_DATA
    out_dir.mkdir(exist_ok=True)
    results = {"author": "Jamie McGhee", "benchmarks": [], "adversarial": None}
    rows = []
    injections = None
    for fn in BENCHMARKS:
        d = fn()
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
        results["benchmarks"].append(exported)
        if injections is None:
            injections = inject_and_check(layout)
        rows.append(exported)
        print(f"{d.name}: routed={layout['routed']} verify={verify['ok']} "
              f"violations={verify['violation_count']} sim={sim['ok']} "
              f"skew={timing['max_hop_skew']} margin={exported['min_pulse_width_margin']} "
              f"sec={runtime:.1f}", flush=True)
    results["adversarial"] = injections
    results["summary"] = {
        "benchmarks": len(rows),
        "routed_success": sum(1 for r in rows if r["routed"] and r["verify_ok"]),
        "routed_success_rate": sum(1 for r in rows if r["routed"] and r["verify_ok"]) / len(rows),
        "adversarial_passed": injections["passed"],
        "adversarial_total": injections["total"],
    }
    js = out_dir / "benchmark_results.json"
    js.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    csv_path = out_dir / "benchmark_summary.csv"
    fields = ["name", "routed", "footprint_w", "footprint_h", "footprint_z", "active_sites",
              "wire_steps", "via_steps", "max_hop_skew", "min_pulse_width_margin",
              "runtime_sec", "violations", "verify_ok", "simulation_ok", "z2_leak_cells"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({
                "name": r["name"],
                "routed": int(bool(r["routed"] and r["verify_ok"])),
                "footprint_w": r["footprint"][0],
                "footprint_h": r["footprint"][1],
                "footprint_z": r["footprint"][2],
                "active_sites": r["active_sites"],
                "wire_steps": r["wire_steps"],
                "via_steps": r["via_steps"],
                "max_hop_skew": r["max_hop_skew"],
                "min_pulse_width_margin": r["min_pulse_width_margin"],
                "runtime_sec": r["runtime_sec"],
                "violations": r["violations"],
                "verify_ok": int(r["verify_ok"]),
                "simulation_ok": int(r["simulation_ok"]),
                "z2_leak_cells": r["z2_leak_cells"],
            })
    print(f"adversarial {injections['passed']}/{injections['total']}", flush=True)
    if not all(r["routed"] and r["verify_ok"] and r["simulation_ok"] for r in rows) or not injections["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
