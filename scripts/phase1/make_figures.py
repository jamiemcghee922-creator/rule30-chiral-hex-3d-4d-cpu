#!/usr/bin/env python3
"""
make_figures.py — Publication-Grade Figures for Chiral Hex 3D/4D Universal Computing Phase 1
============================================================================================
Author: Jamie McGhee
"""

import os
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase1/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase1")).resolve()
DATA = PHASE_DATA
IMG = Path(os.environ.get("PAPER6_IMG_DIR", REPO_ROOT / "rebuilt_figures" / "phase1")).resolve()
IMG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.3,
    "figure.facecolor": "white",
    "axes.facecolor": "#fafafa",
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})

PNG_KW = dict(dpi=150, bbox_inches="tight", metadata={"Software": "Matplotlib"})


def make_fig1():
    d1 = json.loads((DATA / "test1_3d_via_crossover.json").read_text())
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.3))
    fig.suptitle(
        "Test 1 — Pure 2-State {0, 1} 3D Vertical Vias & True 3D Wire Crossover (8x8x3, W=48)",
        fontsize=11.5, fontweight="bold", y=1.02,
    )

    ax = axes[0]
    ax.set_title("(a) 3D Wire Crossover Floor Plan")
    ax.set_xlim(-0.5, 7.5)
    ax.set_ylim(-0.5, 8.4)
    ax.set_aspect("equal")
    ax.set_xlabel("Hex column q")
    ax.set_ylabel("Hex row r")
    ax.set_xticks(range(8))
    ax.set_yticks(range(8))

    ax.plot([1, 2, 3, 4, 5], [3, 3, 3, 3, 3], "-o", color="#1f77b4", lw=3.0, ms=8, label="Wire A (Floor z=0)", zorder=3)
    ax.scatter([1, 5], [2, 4], color="#1f77b4", marker="s", s=85, zorder=4)
    ax.text(0.18, 1.95, "hA", fontsize=8.5, fontweight="bold", color="#1f77b4")
    ax.text(5.22, 4.05, "hOutA", fontsize=8.5, fontweight="bold", color="#1f77b4")

    ax.plot([3, 3, 3, 3, 3], [1, 2, 3, 4, 5], "--s", color="#d62728", lw=2.6, ms=7.5, label="Wire B overpass (z=1)", zorder=5)
    ax.scatter([3, 3], [0, 6], color="#d62728", marker="s", s=85, zorder=6)
    ax.text(3.28, -0.05, "hB (z=0)", fontsize=8.2, fontweight="bold", color="#d62728")
    ax.text(3.28, 6.0, "hOutB (z=0)", fontsize=8.2, fontweight="bold", color="#d62728")

    ax.scatter([3, 3], [1, 5], facecolors="none", edgecolors="#2ca02c", s=220, lw=2.2, zorder=7, label="3-arm XOR Vias (z=0<->1)")
    ax.annotate("UP via", xy=(3.0, 1.0), xytext=(4.4, 1.0),
                arrowprops=dict(arrowstyle="->", color="#2ca02c", lw=1.2), fontsize=8, color="#2ca02c", fontweight="bold")
    ax.annotate("DOWN via", xy=(3.0, 5.0), xytext=(4.3, 5.0),
                arrowprops=dict(arrowstyle="->", color="#2ca02c", lw=1.2), fontsize=8, color="#2ca02c", fontweight="bold")
    ax.annotate("3D Crossing\nA@z=0, B@z=1", xy=(3.0, 3.0), xytext=(4.55, 2.05),
                arrowprops=dict(arrowstyle="->", color="#333333", lw=1.2), fontsize=7.8,
                bbox=dict(boxstyle="round,pad=0.25", fc="#fff8dc", ec="#666666", lw=0.8))
    ax.legend(loc="upper right", framealpha=0.92, fontsize=7.0, labelspacing=0.6)

    ax = axes[1]
    ax.set_title("(b) 3D Crossover Truth Table (64/64 OA)")
    rows = d1["crossover_truth_table"]
    labels = [f"({r['A_in']},{r['B_in']})" for r in rows]
    x = np.arange(len(labels))
    w = 0.34
    tA = [r["t_arr_A_max"] or 0 for r in rows]
    tB = [r["t_arr_B_max"] or 0 for r in rows]
    b1 = ax.bar(x - w / 2, tA, w, color="#1f77b4", label="Wire A arrival (z=0)")
    b2 = ax.bar(x + w / 2, tB, w, color="#d62728", label="Wire B arrival (z=0->1->0)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlabel("Input (A, B) — all 16/16 OA phases PASS")
    ax.set_ylabel("Signal Arrival Latency (ticks)")
    ax.set_ylim(0, 830)
    for bar, val in zip(b1, tA):
        txt = f"{val}" if val > 0 else "0"
        ax.text(bar.get_x() + bar.get_width() / 2, val + 14, txt, ha="center", va="bottom", fontsize=8.0, color="#1f77b4", fontweight="bold")
    for bar, val in zip(b2, tB):
        txt = f"{val}" if val > 0 else "0"
        ax.text(bar.get_x() + bar.get_width() / 2, val + 14, txt, ha="center", va="bottom", fontsize=8.0, color="#d62728", fontweight="bold")
    ax.text(
        0.5, 0.95, "0 bit errors | max_bp = 0.0 | z=2 leak = 0 bits",
        transform=ax.transAxes, ha="center", va="top", fontsize=7.9,
        bbox=dict(boxstyle="round,pad=0.25", fc="#e8f5e9", ec="#2e7d32", lw=0.8),
    )
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.87), framealpha=0.92, fontsize=7.8)

    ax = axes[2]
    ax.set_title("(c) 2D Footprint vs Audited Paper 5")
    cats = [
        "Phase 1\n3D Crossover\n(8x8, 2 active z)",
        "Paper 5\n2D 3-NOR AND\n(16x16)",
        "Paper 5\n2D 5-NOR XOR\n(>=20x20 bound)",
        "2D Planar\n3-XOR Crossover\n(>=32x32 proj.)",
    ]
    hex_2d = [64, 256, 400, 1024]
    colors = ["#2ca02c", "#1f77b4", "#ff7f0e", "#7f7f7f"]
    y = np.arange(len(cats))
    bars = ax.barh(y, hex_2d, color=colors, height=0.58)
    ax.set_yticks(y)
    ax.set_yticklabels(cats, fontsize=8.0)
    ax.invert_yaxis()
    ax.set_xlabel("2D Floor Footprint (hexes per floor)")
    ax.set_xlim(0, 1450)
    for bar, val in zip(bars, hex_2d):
        ax.text(val + 20, bar.get_y() + bar.get_height() / 2, f"{val} hexes", va="center", fontsize=8.2, fontweight="bold")
    ax.annotate("16x smaller\n2D footprint", xy=(64, 0), xytext=(580, 0.3),
                arrowprops=dict(arrowstyle="->", color="#2ca02c", lw=1.4),
                fontsize=8.2, fontweight="bold", color="#2e7d32")

    fig.tight_layout()
    fig.savefig(IMG / "fig1_test1_3d_via_crossover.png", **PNG_KW)
    plt.close(fig)


def make_fig2():
    d2 = json.loads((DATA / "test2_3d_adder_latch.json").read_text())
    trace = []
    with open(DATA / "test2_latch_stress_trace.csv") as f:
        r = csv.DictReader(f)
        for row in r:
            trace.append((int(row["tick"]), int(row["active_bits"]), row["command"]))

    fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.4))
    fig.suptitle(
        "Test 2 — Multi-Floor 3D Full Adder (8/8 PASS) & Closed 3D Feedback Memory Latch (Exact P = 71 Limit Cycle)",
        fontsize=11.3, fontweight="bold", y=1.02,
    )

    ax = axes[0]
    ax.set_title("(a) Local 3D Full Adder (14x14x4, 9 NOR, 8/8)")
    fa = d2["full_adder_truth_table"]
    mat = np.array([[r["A"], r["B"], r["Cin"], r["Sum_observed"], r["Cout_observed"]] for r in fa], dtype=float)
    ax.imshow(mat, cmap="YlGnBu", aspect="auto", vmin=0, vmax=1.25)
    ax.set_xticks(range(5))
    ax.set_xticklabels(["A", "B", "Cin", "Sum", "Cout"], fontweight="bold")
    ax.set_yticks(range(8))
    ax.set_yticklabels([f"({r['A']},{r['B']},{r['Cin']})" for r in fa], fontsize=8.3)
    ax.set_ylabel("Input Vector (A, B, Cin)")
    for i in range(8):
        for j in range(5):
            val = int(mat[i, j])
            txt_c = "white" if val == 1 else "#222222"
            ax.text(j, i, str(val), ha="center", va="center", color=txt_c, fontweight="bold", fontsize=9.2)
    ax.axvline(2.5, color="#d62728", lw=2.0)
    ax.text(0.5, -0.17, "0 err | max_d=1, max_dz=1 | z=3 leak=0 | T=4000",
            transform=ax.transAxes, ha="center", fontsize=7.9, color="#2e7d32", fontweight="bold")

    ax = axes[1]
    ax.set_title("(b) 3D Feedback Latch: 5-Cycle Stress Test")
    ts = [x[0] for x in trace]
    bits = [x[1] for x in trace]
    cmds = [x[2] for x in trace]
    ax.plot(ts, bits, color="#1f77b4", lw=1.35, label="Active bits != crystal (F0+F1)")
    for idx, (t, b, cmd) in enumerate(trace):
        if cmd == "SET":
            ax.axvline(t, color="#2ca02c", lw=1.0, alpha=0.65)
        elif cmd == "RESET" and (idx == 0 or cmds[idx - 1] != "RESET"):
            ax.axvspan(t, t + 20, color="#d62728", alpha=0.18)
    ax.plot([], [], color="#2ca02c", lw=1.4, label="SET pulse (1 tick)")
    ax.axvspan(-10, -9, color="#d62728", alpha=0.25, label="RESET window (20 ticks)")
    ax.set_xlabel("CA Tick t")
    ax.set_ylabel("Active Loop Bits (out of 48)")
    ax.set_xlim(0, max(ts))
    ax.set_ylim(-0.6, max(bits) + 4.5)
    ax.legend(loc="upper right", framealpha=0.92, fontsize=7.4)

    ax = axes[2]
    ax.set_title("(c) Exact P = 71 Limit Cycle & Phase Audit")
    t_sub = [t for t, b, c in trace if 1 <= t <= 151]
    b_sub = [b for t, b, c in trace if 1 <= t <= 151]
    ax.plot(t_sub, b_sub, color="#1f77b4", lw=1.6, label="Cycle 1 HOLD trajectory")
    ax.axvline(58, color="#ff7f0e", ls="--", lw=1.3, label="True first entry (t=58)")
    ax.set_xlabel("CA Tick t (Cycle 1)")
    ax.set_ylabel("Active Loop Bits")
    ax.set_ylim(-0.5, max(b_sub) + 8.5)
    summary_txt = (
        "4x4x3 Torus: R30 (z=0) + R86 (z=1), live z=2\n"
        "Exact Period: P = 71 (10xP verified)\n"
        "0 -> HOLD: 0 residual bits (fp)\n"
        "1 -> SET -> 1: 0/71 kills\n"
        "1 -> RESET -> 0: 0/71 fail (<=17 ticks)\n"
        "SET=1, RST=1: 0/71 (RESET-dom.)\n"
        "Ablation: 0/71 retain P=71 (UP 52/71, DN 31/71 -> 0)"
    )
    ax.text(
        0.97, 0.97, summary_txt, transform=ax.transAxes,
        ha="right", va="top", fontsize=7.3, family="monospace",
        bbox=dict(boxstyle="round,pad=0.30", fc="#f1f8e9", ec="#33691e", lw=0.9),
    )
    ax.legend(loc="lower left", framealpha=0.92, fontsize=7.4)

    fig.tight_layout()
    fig.savefig(IMG / "fig2_test2_3d_adder_latch.png", **PNG_KW)
    plt.close(fig)


def make_fig3():
    d3 = json.loads((DATA / "test3_4d_polyhedral.json").read_text())
    fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.4))
    fig.suptitle(
        "Test 3 — 4D Hyper-Stack 4-Channel Crossing (16/16 PASS) & Folded 3D Polyhedral / 5-Fold Defect Audit",
        fontsize=11.3, fontweight="bold", y=1.02,
    )

    ax = axes[0]
    ax.set_title("(a) 4D 4-Way Crossing at Column (3, 3)")
    m4 = d3["test3a_4d_hyperstack"]
    chs = ["C0\n(0,0)\n0 vias", "C1\n(1,0)\n2 z-vias", "C2\n(0,1)\n2 w-vias", "C3\n(1,1)\n2z+2w"]
    arrs = [m4["arrival_ticks_max"][k] for k in ("C0", "C1", "C2", "C3")]
    hops = [m4["path_lengths_hexes"][k] for k in ("C0", "C1", "C2", "C3")]
    cols = ["#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd"]
    bars = ax.bar(range(4), arrs, color=cols, width=0.58)
    ax.set_xticks(range(4))
    ax.set_xticklabels(chs, fontsize=8.0)
    ax.set_ylabel("Arrival Latency (ticks)")
    ax.set_ylim(0, 650)
    for bar, val, hp in zip(bars, arrs, hops):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 14, f"{val} t\n({hp} hex)", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax.text(
        0.5, 0.96, "16/16 (2^4) PASS | 0 bit errors | 0 leak on (2,0) & (2,1)",
        transform=ax.transAxes, ha="center", va="top", fontsize=7.4,
        bbox=dict(boxstyle="round,pad=0.24", fc="#e8f5e9", ec="#2e7d32", lw=0.8),
    )

    ax = axes[1]
    ax.set_title("(b) Folded Polyhedral 6-Fold vs 5-Fold Defect")
    cases = d3["test3b_polyhedral_cases"]
    labels = [
        "6-fold alt (86|30)\nbreather pin",
        "5-fold frust (30|30)\nbreather pin",
        "5-fold frust (86|86)\nbreather pin",
        "6-fold 180°\nantipodal wire",
        "5-fold -36° bend\n(no 180° exit)",
        "5-fold +36° bend\n(no 180° exit)",
        "5-fold deg-6\ncollar detour",
    ]
    pass_rates = []
    for c in cases:
        num, den = c["trials_passed"].split("/")
        pass_rates.append(float(num) / float(den) * 100.0)
    colors = ["#2ca02c", "#d62728", "#d62728", "#2ca02c", "#ff7f0e", "#ff7f0e", "#1f77b4"]
    y_pos = np.arange(len(labels))
    ax.barh(y_pos, pass_rates, color=colors, height=0.58)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=7.3)
    ax.invert_yaxis()
    ax.set_xlim(0, 148)
    tags = [
        "PASS (49 bits)",
        "KILLED (0/240)",
        "KILLED (0/240)",
        "PASS (155t, 180°)",
        "PARTIAL (-36°)",
        "PARTIAL (+36°)",
        "PASS (+2 hops)",
    ]
    for i, (r, tag) in enumerate(zip(pass_rates, tags)):
        ax.text(r + 2.5, i, tag, va="center", fontsize=7.3, fontweight="bold")
    ax.set_xlabel("Truth-Table Accuracy (%)")
    ax.set_xlim(0, 152)

    ax = axes[2]
    ax.set_title("(c) 5-Fold Frustration & +60° Holonomy")
    ax.set_xlim(-1.55, 1.55)
    ax.set_ylim(-1.50, 1.45)
    ax.set_aspect("equal")
    ax.axis("off")

    angles = np.linspace(np.pi / 2, np.pi / 2 + 2 * np.pi, 6)
    r_pent = 0.62
    rules5 = ["30", "86", "30", "86", "30"]
    sec_cols = ["#cfe2ff", "#f8d7da", "#cfe2ff", "#f8d7da", "#cfe2ff"]
    for k in range(5):
        a0, a1 = angles[k], angles[k + 1]
        poly = patches.Polygon(
            [(0, 0), (r_pent * np.cos(a0), r_pent * np.sin(a0)), (r_pent * np.cos(a1), r_pent * np.sin(a1))],
            closed=True, facecolor=sec_cols[k], edgecolor="#333333", lw=1.2,
        )
        ax.add_patch(poly)
        am = 0.5 * (a0 + a1)
        ax.text(0.36 * np.cos(am), 0.36 * np.sin(am), rules5[k], ha="center", va="center", fontsize=8.5, fontweight="bold")
    ax.plot([0, 0], [0, r_pent], color="#d62728", lw=3.0, zorder=5)
    ax.text(0.0, r_pent + 0.14, "Frustrated 30|30 seam\n(5 mod 2 = 1 != 0)", ha="center", va="bottom",
            fontsize=8.0, color="#b71c1c", fontweight="bold")

    arc_ang = np.linspace(-np.pi * 0.85, -np.pi * 0.15, 60)
    r_arc = 1.00
    ax.plot(r_arc * np.cos(arc_ang), r_arc * np.sin(arc_ang), color="#1f77b4", lw=2.6)
    ax.annotate("", xy=(r_arc * np.cos(-np.pi * 0.15), r_arc * np.sin(-np.pi * 0.15)),
                xytext=(r_arc * np.cos(-np.pi * 0.22), r_arc * np.sin(-np.pi * 0.22)),
                arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=2.4))
    ax.text(0.0, -1.30, "Deg-6 collar detour: 0 err (+2 hops, +2t vs 180°)\nClosed loop holonomy: +60° (alt -> ~alt)",
            ha="center", va="center", fontsize=7.6,
            bbox=dict(boxstyle="round,pad=0.28", fc="#e3f2fd", ec="#1565c0", lw=0.8))

    fig.tight_layout()
    fig.savefig(IMG / "fig3_test3_4d_polyhedral.png", **PNG_KW)
    plt.close(fig)


def main():
    make_fig1()
    make_fig2()
    make_fig3()
    total = 0
    for name in [
        "fig1_test1_3d_via_crossover.png",
        "fig2_test2_3d_adder_latch.png",
        "fig3_test3_4d_polyhedral.png",
    ]:
        p = IMG / name
        sz = p.stat().st_size
        total += sz
        print(f"  {name}: {sz:,} B ({sz/1024:.2f} KB)")
    print(f"Total PNG size: {total:,} B ({total/1024:.2f} KB)")
    assert total < 1_200_000, f"Combined PNG size {total} exceeds 1.2 MB!"


if __name__ == "__main__":
    main()
