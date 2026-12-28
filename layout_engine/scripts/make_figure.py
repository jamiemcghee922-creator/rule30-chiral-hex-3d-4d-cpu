#!/usr/bin/env python3
"""Publication summary figure. Author: Jamie McGhee."""
from __future__ import annotations

import os

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import RegularPolygon
import numpy as np

ROOT = Path(__file__).resolve().parents[1]  # layout_engine/
REPO_ROOT = ROOT.parent
# Benchmark data directory: data/layout_engine/ in this repository (override with PAPER6_LAYOUT_OUT).
LAYOUT_DATA = Path(os.environ.get("PAPER6_LAYOUT_OUT", REPO_ROOT / "data" / "layout_engine")).resolve()
COLORS = {"clock": "#d4a017", "data": "#2b7de9", "branch": "#c44fbd", "ram": "#1f9d6a"}
CLOCK_NETS = ("PHI1", "PHI2", "ENM", "ENS")


def axial_xy(q, r):
    return np.sqrt(3) * (q + r / 2.0), 1.5 * r


def draw_layout(ax, b, z):
    Lq = b["footprint"][0]
    for c in b.get("clock_cells", []):
        if c[2] != z:
            continue
        x, y = axial_xy(c[0], c[1])
        ax.add_patch(RegularPolygon((x, y), 6, radius=0.55, orientation=np.pi / 6, color="#8a7040", lw=0))
    for m in b["modules"]:
        for c in m["cells"]:
            if c["z"] != z:
                continue
            x, y = axial_xy(c["q"], c["r"])
            ax.add_patch(RegularPolygon((x, y), 6, radius=0.55, orientation=np.pi / 6, color="#222222", lw=0))
    for n in b["nets"]:
        col = COLORS.get(n["cls"], "#888")
        for path in n["paths"]:
            for c in path:
                if c[2] != z:
                    continue
                x, y = axial_xy(c[0], c[1])
                ax.plot(x, y, marker="o", markersize=2.2 if Lq > 70 else 2.6, color=col, lw=0)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(f"{b['name']} | {b['footprint'][0]}x{b['footprint'][1]}x3 | z={z}", fontsize=9)
    ax.invert_yaxis()


def clock_rows(b):
    comb = {n["net"]: n for n in (b.get("combined_clock") or {}).get("nets", [])}
    rows = []
    for n in b["nets"]:
        if n["name"] in CLOCK_NETS:
            c = comb.get(n["name"], {})
            rows.append((n["name"], n["skew"], c.get("pulse_ticks"), c.get("simultaneous_overlap_ticks")))
    return rows


def main():
    data = json.loads((LAYOUT_DATA / "benchmark_results.json").read_text(encoding="utf-8"))
    bs = data["benchmarks"]
    fig = plt.figure(figsize=(15, 9.5), dpi=140)
    gs = fig.add_gridspec(2, 3, height_ratios=[1.3, 1.0], hspace=0.28, wspace=0.25)
    for i, b in enumerate(bs):
        ax = fig.add_subplot(gs[0, i])
        draw_layout(ax, b, 0)
    names = [b["name"] for b in bs]
    x = np.arange(len(bs))

    axb = fig.add_subplot(gs[1, 0])
    axb.bar(x - 0.18, [b["wire_steps"] for b in bs], 0.36, label="wire steps", color="#2b7de9")
    axb.bar(x + 0.18, [b["via_steps"] for b in bs], 0.36, label="via steps", color="#5ddea0")
    for i, b in enumerate(bs):
        axb.text(i - 0.18, b["wire_steps"] + 250, str(b["wire_steps"]), ha="center", fontsize=7)
        axb.text(i + 0.18, b["via_steps"] + 250, str(b["via_steps"]), ha="center", fontsize=7)
    axb.set_ylim(0, max(b["wire_steps"] for b in bs) * 1.18)
    axb.set_xticks(x)
    axb.set_xticklabels(names, fontsize=8)
    axb.set_title("Wire and via counts", fontsize=10)
    axb.legend(fontsize=8, loc="upper left")

    axc = fig.add_subplot(gs[1, 1])
    w = 0.2
    for k, net in enumerate(CLOCK_NETS):
        vals = [dict((r[0], r[1]) for r in clock_rows(b)).get(net, 0) for b in bs]
        bars = axc.bar(x + (k - 1.5) * w, vals, w, label=net)
        for bb, v in zip(bars, vals):
            axc.text(bb.get_x() + bb.get_width() / 2, v + 3, str(v), ha="center", fontsize=6.5)
    axc.set_ylim(0, max(b["max_hop_skew"] for b in bs) * 1.25)
    axc.set_xticks(x)
    axc.set_xticklabels(names, fontsize=8)
    axc.set_title("Honest single-writer clock tree hop skew", fontsize=10)
    axc.set_ylabel("hops (max - min sink depth)", fontsize=8)
    axc.legend(fontsize=7, ncol=4, loc="upper left")

    axt = fig.add_subplot(gs[1, 2])
    axt.axis("off")
    cols = ["benchmark", "net", "skew", "pulse", "overlap", "z=2 leak"]
    cells = []
    for b in bs:
        comb = {n["net"]: n for n in (b.get("combined_clock") or {}).get("nets", [])}
        for j, (net, skew, pulse, overlap) in enumerate(clock_rows(b)):
            cells.append([b["name"] if j == 0 else "", net, str(skew), str(pulse), str(overlap),
                          str(comb.get(net, {}).get("z2_leak_cells"))])
    tbl = axt.table(cellText=cells, colLabels=cols, loc="center", cellLoc="center",
                    colWidths=[0.30, 0.13, 0.13, 0.14, 0.17, 0.15], bbox=[0.0, 0.02, 1.0, 0.92])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(7.5)
    axt.set_title("Combined-tree CA: pulse ticks and\nsimultaneous sink overlap ticks", fontsize=10)

    fig.suptitle("Chiral Hex 3D Layout Benchmarks - Author: Jamie McGhee", fontsize=13)
    out = Path(os.environ.get("PAPER6_IMG_DIR", REPO_ROOT / "rebuilt_figures" / "layout_engine")) / "layout_benchmark_summary.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, metadata={"Software": None})
    print(out.name, out.stat().st_size)


if __name__ == "__main__":
    main()
