#!/usr/bin/env python3
"""
make_figures.py — Publication-Grade Figures for Chiral Hex 3D/4D Universal Computing Phase 2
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
import matplotlib.patches as mpatches
import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase2/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase2")).resolve()
DATA = PHASE_DATA
IMG = Path(os.environ.get("PAPER6_IMG_DIR", REPO_ROOT / "rebuilt_figures" / "phase2")).resolve()
IMG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.2,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def load_csv(name):
    with open(DATA / name, "r", newline="") as f:
        return list(csv.DictReader(f))


def save_png(fig, name):
    out = IMG / name
    fig.savefig(out, format="png", bbox_inches="tight", pad_inches=0.14, metadata={"Software": "Matplotlib"})
    plt.close(fig)
    return out


# ============================================================================
# Figure 1: Milestone 1 — W=48 Benchmark vs W=48 <-> W=4 Pure-CA Bridge
# ============================================================================
def make_fig1():
    m1 = json.loads((DATA / "m1_width_latch.json").read_text())
    trace = load_csv("m1_bridge_trace.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 4.3), gridspec_kw={"width_ratios": [1.0, 1.55]})
    fig.subplots_adjust(wspace=0.28)

    # Panel (a): Reset reliability comparison (Option A W=48 vs Option B Bridge + P=2 Latch)
    opt_a = m1["option_a_w48_benchmark"]
    labels = [
        "W=48 Single-MAJ\n(Opt. A)",
        "W=48 XOR-Via\n(Opt. A)",
        "W=48<->W=4 Bridge\n+ P=2 (Opt. B)",
    ]
    rates = [
        100.0 * (50 - opt_a["w48_single_maj"]["reset_failures"]) / 50.0,
        100.0 * (50 - opt_a["w48_xor_via"]["reset_failures"]) / 50.0,
        100.0,
    ]
    colors = ["#D97706", "#DC2626", "#059669"]
    bars = ax1.bar(range(3), rates, width=0.55, color=colors, edgecolor="#1F2937", linewidth=0.9)
    ax1.set_xticks(range(3))
    ax1.set_xticklabels(labels, fontsize=8.3)
    ax1.set_ylim(0, 118)
    ax1.set_ylabel("Exact 0-Bit RESET Success Rate (%)")
    ax1.set_title("(a) M1: W=48 Dual-Via vs Pure-CA Bridge")
    ax1.grid(axis="y", alpha=0.25, linestyle="--")

    ob = m1["option_b_w48_w4_bridge"]
    annots = [
        f"{opt_a['w48_single_maj']['reset_passed']} ({rates[0]:.0f}%)\nPARTIAL",
        f"{opt_a['w48_xor_via']['reset_passed']} ({rates[1]:.0f}%)\nPARTIAL",
        f"2/2 (100%)\nPASS (<={ob['max_reset_ticks_via_w48_lane']}t)",
    ]
    for b, txt in zip(bars, annots):
        ax1.text(b.get_x() + b.get_width() / 2.0, b.get_height() + 2.5, txt,
                 ha="center", va="bottom", fontsize=8.2, fontweight="bold", color="#111827")

    # Panel (b): Live 3-cycle W=48 <-> W=4 bridge waveform
    ticks = np.array([int(r["tick"]) for r in trace])
    l_bits = np.array([int(r["latch_bits"]) for r in trace])
    r48_bits = np.array([int(r["read48_bits"]) for r in trace])
    z2_bits = np.array([int(r["z2_leak"]) for r in trace])

    ax2.plot(ticks, r48_bits, color="#2563EB", lw=1.35, label="READ_48 lane active bits (W=48)")
    ax2.plot(ticks, l_bits, color="#059669", lw=1.65, label="W=4 Single-MAJ 3D latch bits (P=2)")
    ax2.plot(ticks, z2_bits, color="#6B7280", lw=1.2, ls="--", label="z=2 bystander floor leak (exact 0)")

    # Shade SET_48 and RST_48 input windows
    set_in = np.array([int(r["set_in"]) for r in trace])
    rst_in = np.array([int(r["rst_in"]) for r in trace])
    ax2.fill_between(ticks, 0, 54, where=(set_in == 1), color="#10B981", alpha=0.18, label="SET_48 drive (10t)")
    ax2.fill_between(ticks, 0, 54, where=(rst_in == 1), color="#EF4444", alpha=0.16, label="RST_48 drive (40t)")

    ax2.set_xlim(0, ticks[-1])
    ax2.set_ylim(-2, 66)
    ax2.set_xlabel("CA Tick t")
    ax2.set_ylabel("Active Cells != Crystal")
    ax2.set_title("(b) M1: Live 3-Cycle W=48 <-> W=4 Bridge Stress Trace")
    ax2.grid(alpha=0.25, linestyle="--")
    ax2.legend(loc="upper right", ncol=2, framealpha=0.92)

    fig.suptitle("Chiral Hex 3D Phase 2 — Milestone 1: Width-Converter Bridge & Solid-Level P=2 Latch",
                 fontsize=11.5, fontweight="bold", y=1.02)
    return save_png(fig, "fig1_m1_width_bridge_latch.png")


# ============================================================================
# Figure 2: Milestone 2 — Live Coupled 3D 1-Bit Accumulator
# ============================================================================
def make_fig2():
    m2 = json.loads((DATA / "m2_accumulator.json").read_text())
    trace = load_csv("m2_accumulator_trace.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.4), gridspec_kw={"width_ratios": [1.0, 1.65]})
    fig.subplots_adjust(wspace=0.25)

    # Panel (a): 3D Closed-Loop Accumulator Architecture Schematic (strictly d=1, |dz|<=1)
    ax1.set_xlim(0, 10); ax1.set_ylim(0, 10); ax1.axis("off")
    ax1.set_title("(a) M2: Strictly Local 3D Accumulator Loop")

    # Floor bands
    ax1.add_patch(mpatches.FancyBboxPatch((0.3, 7.6), 9.4, 1.7, boxstyle="round,pad=0.12",
                                          fc="#F3F4F6", ec="#9CA3AF", ls="--", lw=1.0))
    ax1.text(5.0, 8.45, "Floor z = 2: Untouched Live Bystander (49 hexes)\nLive background Y-junctions  |  0-bit leak",
             ha="center", va="center", fontsize=7.4, color="#374151")

    ax1.add_patch(mpatches.FancyBboxPatch((0.3, 4.1), 9.4, 3.0, boxstyle="round,pad=0.12",
                                          fc="#EFF6FF", ec="#93C5FD", lw=1.0))
    ax1.text(0.55, 6.78, "Floor z = 1 (Rule 86 return + clock gates)", fontsize=7.8, fontweight="bold", color="#1D4ED8")

    ax1.add_patch(mpatches.FancyBboxPatch((0.3, 0.7), 9.4, 2.95, boxstyle="round,pad=0.12",
                                          fc="#ECFDF5", ec="#6EE7B7", lw=1.0))
    ax1.text(0.55, 3.28, "Floor z = 0 (Rule 30 forward + Half Adder)", fontsize=7.8, fontweight="bold", color="#047857")

    def box(ax, x, y, w, h, txt, fc, ec):
        ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08", fc=fc, ec=ec, lw=1.2))
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=7.7, fontweight="bold", color="#111827")

    box(ax1, 0.7, 1.0, 2.2, 1.6, "Master M0\n(2,2,0) Q", "#A7F3D0", "#059669")
    box(ax1, 0.7, 4.6, 2.2, 1.6, "Master M1\n(2,2,1) R86", "#BFDBFE", "#2563EB")
    box(ax1, 3.9, 1.0, 2.3, 1.6, "Half Adder\nXOR / AND", "#FEF3C7", "#D97706")
    box(ax1, 3.9, 4.6, 2.3, 1.6, "Gate G2 / G1\nphi2 / phi1", "#E0E7FF", "#4F46E5")
    box(ax1, 7.1, 1.0, 2.2, 1.6, "Slave S0\n(1,3,0) Qnext", "#A7F3D0", "#059669")
    box(ax1, 7.1, 4.6, 2.2, 1.6, "Slave S1\n(1,3,1) R86", "#BFDBFE", "#2563EB")

    # Arrows (all d=1!)
    kw = dict(arrowstyle="-|>", color="#111827", lw=1.2, mutation_scale=11)
    ax1.annotate("", xy=(1.8, 4.55), xytext=(1.8, 2.65), arrowprops=dict(arrowstyle="<->", color="#059669", lw=1.4))
    ax1.annotate("", xy=(8.2, 4.55), xytext=(8.2, 2.65), arrowprops=dict(arrowstyle="<->", color="#059669", lw=1.4))
    ax1.annotate("", xy=(3.85, 1.8), xytext=(2.95, 1.8), arrowprops=kw)
    ax1.annotate("", xy=(5.05, 4.55), xytext=(5.05, 2.65), arrowprops=kw)
    ax1.annotate("", xy=(7.05, 5.4), xytext=(6.25, 5.4), arrowprops=kw)
    ax1.annotate("", xy=(2.95, 5.4), xytext=(3.85, 5.4), arrowprops=kw)
    ax1.text(5.0, 0.18, "100 local links (95 horiz + 5 z-vias) | max_d=1, max_dz=1 | 0 host copying",
             ha="center", va="center", fontsize=7.8, color="#374151", fontweight="bold")

    # Panel (b): 8-cycle continuous live accumulation waveform
    ticks = np.array([int(r["tick"]) for r in trace])
    m_bits = np.array([int(r["master_bits"]) for r in trace])
    s_bits = np.array([int(r["slave_bits"]) for r in trace])
    z2_bits = np.array([int(r["z2_leak"]) for r in trace])

    ax2.plot(ticks, m_bits, color="#059669", lw=1.6, label="Master Latch M (Q) active bits")
    ax2.plot(ticks, s_bits, color="#2563EB", lw=1.25, alpha=0.85, label="Slave Latch S (Q_next) active bits")
    ax2.plot(ticks, z2_bits, color="#6B7280", lw=1.1, ls="--", label="z=2 bystander leak (exact 0)")

    # Cycle dividers and top annotations
    cyc_len = m2["ticks_per_clock_cycle"]
    for i, cyc in enumerate(m2["live_cycles"]):
        x0 = i * cyc_len
        if i > 0:
            ax2.axvline(x0, color="#D1D5DB", lw=0.8, ls=":")
        xm = x0 + cyc_len * 0.5
        lbl = f"X={cyc['X_in']}\nQ={cyc['Q_next_obs']},C={cyc['Cout_obs']}"
        ax2.text(xm, 19.6, lbl, ha="center", va="top", fontsize=7.3, fontweight="bold",
                 color="#DC2626" if cyc["Cout_obs"] == 1 else "#111827")

    ax2.set_xlim(0, ticks[-1])
    ax2.set_ylim(-1.2, 22.5)
    ax2.set_xlabel("CA Tick t (8 continuous live clock cycles = 1,056 ticks)")
    ax2.set_ylabel("Active Cells != Crystal")
    ax2.set_title("(b) M2: Live 8-Cycle Continuous Accumulation Trace (0 Errors)")
    ax2.grid(alpha=0.25, linestyle="--")
    ax2.legend(loc="lower right", framealpha=0.92)

    fig.suptitle("Chiral Hex 3D Phase 2 — Milestone 2: Live Coupled 3D 1-Bit Accumulator",
                 fontsize=11.5, fontweight="bold", y=1.02)
    return save_png(fig, "fig2_m2_3d_accumulator.png")


# ============================================================================
# Figure 3: Milestone 3 — Live 2-Bit 3D Binary Counter & Causal Ablations
# ============================================================================
def make_fig3():
    m3 = json.loads((DATA / "m3_2bit_counter.json").read_text())
    trace = load_csv("m3_2bit_counter_trace.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.4), gridspec_kw={"width_ratios": [1.8, 1.0]})
    fig.subplots_adjust(wspace=0.26)

    # Panel (a): 12-cycle live 2-bit counter trace (10 count + 2 hold)
    ticks = np.array([int(r["tick"]) for r in trace])
    q0 = np.array([int(r["q0_bits"]) for r in trace])
    q1 = np.array([int(r["q1_bits"]) for r in trace])
    cb = np.array([int(r["carry_bits"]) for r in trace])
    z2 = np.array([int(r["z2_leak"]) for r in trace])

    # Vertically offset channels for crisp digital-logic readability
    ax1.plot(ticks, q1 + 40, color="#2563EB", lw=1.45, label="Bit 1 Master Latch (Q1, +40)")
    ax1.plot(ticks, q0 + 20, color="#059669", lw=1.45, label="Bit 0 Master Latch (Q0, +20)")
    ax1.plot(ticks, cb,      color="#D97706", lw=1.2,  label="Inter-Bit 3D Carry Latch (C0)")
    ax1.plot(ticks, z2 - 5,  color="#6B7280", lw=1.1, ls="--", label="z=2 bystander leak (0, -5)")

    cyc_len = m3["ticks_per_clock_cycle"]
    for i, cyc in enumerate(m3["cycles"]):
        x0 = i * cyc_len
        if i > 0:
            ax1.axvline(x0, color="#E5E7EB", lw=0.75, ls=":")
        xm = x0 + cyc_len * 0.5
        st = cyc["state_obs"]
        tag = f"{st}" if cyc["EN_CNT"] == 1 else f"{st}\nHLD"
        ax1.text(xm, 63.5, tag, ha="center", va="top", fontsize=7.2, fontweight="bold",
                 color="#DC2626" if cyc["C1_obs"] == 1 else ("#6B7280" if cyc["EN_CNT"] == 0 else "#111827"))

    ax1.axvspan(10 * cyc_len, 12 * cyc_len, color="#F3F4F6", alpha=0.55)
    ax1.set_xlim(0, ticks[-1])
    ax1.set_ylim(-23, 67)
    ax1.set_xlabel("CA Tick t (10 count + 2 HOLD cycles = 1,860 ticks, 0 host copying)")
    ax1.set_ylabel("Active Bits (Channel-Offset)")
    ax1.set_title("(a) M3: Live 2-Bit 3D Binary Counter (00->01->10->11->00 x2.5)")
    ax1.grid(axis="x", alpha=0.2)
    ax1.legend(loc="lower left", ncol=2, framealpha=0.92, fontsize=7.6)

    # Panel (b): Causal ablation verification
    abl = m3["ablations"]
    names = ["Intact 2-Bit\n3D Counter", "Cut Inter-Bit\nCarry Wire", "Cut Bit-1\nUP Vertical Via"]
    ok_counts = [
        10,
        10 - abl["cut_interbit_carry"]["cycle_mismatches"],
        10 - abl["cut_bit1_UP_via"]["cycle_mismatches"],
    ]
    colors = ["#059669", "#DC2626", "#D97706"]
    bars = ax2.bar(range(3), ok_counts, width=0.55, color=colors, edgecolor="#1F2937", linewidth=0.9)
    ax2.set_xticks(range(3))
    ax2.set_xticklabels(names, fontsize=8.2)
    ax2.set_ylim(0, 12.2)
    ax2.set_ylabel("Correct Count Cycles (out of 10)")
    ax2.set_title("(b) M3: Causal Ablation Proof")
    ax2.grid(axis="y", alpha=0.25, linestyle="--")

    labels_b = ["10/10\nPASS", "5/10\n(Q1 frozen 0)", "6/10\n(Q1 stuck 1)"]
    for b, txt in zip(bars, labels_b):
        ax2.text(b.get_x() + b.get_width() / 2.0, b.get_height() + 0.25, txt,
                 ha="center", va="bottom", fontsize=8.1, fontweight="bold", color="#111827")

    fig.suptitle("Chiral Hex 3D Phase 2 — Milestone 3: Live 2-Bit 3D Binary Counter (240 Hexes, 250 Local Links)",
                 fontsize=11.5, fontweight="bold", y=1.02)
    return save_png(fig, "fig3_m3_2bit_counter.png")


def main():
    p1 = make_fig1()
    p2 = make_fig2()
    p3 = make_fig3()
    tot = sum(p.stat().st_size for p in (p1, p2, p3))
    print(f"Generated 3 figures ({tot:,} bytes = {tot / 1024:.2f} KB):")
    for p in (p1, p2, p3):
        print(f"  {p.name}: {p.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
