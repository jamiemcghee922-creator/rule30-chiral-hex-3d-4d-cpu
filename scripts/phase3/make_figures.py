#!/usr/bin/env python3
"""
make_figures.py — Publication-Grade Figures for Chiral Hex 3D/4D Phase 3
========================================================================
Author: Jamie McGhee

Generates 3 deterministic PNGs in images/ (total < 1.2 MB):
  1. images/fig1_m1_edge_counter.png   — M1 Edge-Only Perimeter Clock Tree & 10-Cycle+HOLD Trace
  2. images/fig2_m2_auto_clock.png     — M2 6-Fold Hexagonal Autonomous 3D Clock (P_clk=216) & Quadrature Phases
  3. images/fig3_m3_auto_counter.png   — M3 100% Autonomous Self-Clocked 2-Bit 3D Computer & Causal Ablations
"""

import os
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase3/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase3")).resolve()
DATA_DIR = PHASE_DATA
IMG_DIR = Path(os.environ.get("PAPER6_IMG_DIR", REPO_ROOT / "rebuilt_figures" / "phase3")).resolve()

plt.rcParams.update({
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0,
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "axes.grid": True,
    "grid.alpha": 0.28,
})


def load_csv(name):
    with open(DATA_DIR / name) as f:
        return list(csv.DictReader(f))


def load_json(name):
    with open(DATA_DIR / name) as f:
        return json.load(f)


def fig1_m1_edge_counter():
    m1 = load_json("m1_edge_counter.json")
    trace = load_csv("m1_edge_counter_trace.csv")
    cycles = load_csv("m1_edge_counter_cycles.csv")

    t = np.array([int(r["tick"]) for r in trace])
    q1 = np.array([int(int(r["q1_bits"]) > 0) for r in trace])
    q0 = np.array([int(int(r["q0_bits"]) > 0) for r in trace])
    b_c0 = np.array([int(r["carry_bits"]) for r in trace])
    z2 = np.array([int(r["z2_leak"]) for r in trace])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel (a): Live 10 Count + 2 HOLD waveform trace
    ax1.step(t, q1 + 2.4, where="post", color="#1f77b4", lw=1.6, label="Q1 (Bit 1, +2.4)")
    ax1.step(t, q0 + 1.15, where="post", color="#2ca02c", lw=1.6, label="Q0 (Bit 0, +1.15)")
    ax1.step(t, (b_c0 > 0).astype(int) * 0.75 + 0.15, where="post", color="#ff7f0e", lw=1.2, alpha=0.85, label="Carry C0 (>0)")
    ax1.plot(t, z2, color="#d62728", ls="--", lw=1.2, label="z=2 bystander leak (0)")

    # Shade HOLD cycles (cycles 11-12)
    ax1.axvspan(1800, 2160, color="#f0e68c", alpha=0.28, label="HOLD (EN_CNT=0)")
    # Annotate sampled states
    for row in cycles:
        st = int(row["cycle"]) * 180
        obs = row["state_observed"]
        ax1.text(st - 90, 3.55, obs, ha="center", va="bottom", fontsize=7.5, fontweight="bold", color="#222222")

    ax1.set_xlim(0, 2160)
    ax1.set_ylim(-0.25, 4.75)
    ax1.set_yticks([0.0, 0.5, 1.15, 2.15, 2.4, 3.4])
    ax1.set_yticklabels(["0", "C0", "Q0=0", "Q0=1", "Q1=0", "Q1=1"])
    ax1.set_xlabel("CA Tick")
    ax1.set_title("(a) M1 Edge-Only 2-Bit 3D Counter: 10 Count + 2 HOLD Cycles (0 Errors)")
    ax1.legend(loc="upper center", ncol=3, framealpha=0.95, fontsize=7.2)

    # Panel (b): Perimeter-Only Port Map on 12x8 XY plane
    L_q, L_r = 12, 8
    # Draw grid boundary
    ax2.plot([0, L_q - 1, L_q - 1, 0, 0], [0, 0, L_r - 1, L_r - 1, 0], color="#444444", lw=1.5, ls="-", label="XY outer perimeter")
    # Shade counter core bounding box
    ax2.add_patch(FancyBboxPatch((1.1, 1.1), 8.8, 5.2, boxstyle="round,pad=0.15",
                                 fc="#e8f1fa", ec="#1f77b4", lw=1.2, alpha=0.85))
    ax2.text(5.5, 3.7, "2-Bit 3D Counter Core\n(Slice 0 + Carry + Slice 1)\n0 interior host taps",
             ha="center", va="center", fontsize=8.3, color="#103b66", fontweight="bold")

    pcoords = m1["port_audit"]["perimeter_port_coords"]
    z0_pts = [p for p in pcoords if p[2] == 0]
    z1_pts = [p for p in pcoords if p[2] == 1]
    if z0_pts:
        ax2.scatter([p[0] for p in z0_pts], [p[1] for p in z0_pts], s=65, c="#2ca02c", marker="s",
                    edgecolors="black", zorder=5, label=f"Perimeter ports z=0 ({len(z0_pts)})")
    if z1_pts:
        ax2.scatter([p[0] for p in z1_pts], [p[1] for p in z1_pts], s=65, c="#d62728", marker="o",
                    edgecolors="black", zorder=5, label=f"Perimeter ports z=1 ({len(z1_pts)})")

    ax2.set_xlim(-0.8, L_q - 0.2)
    ax2.set_ylim(-0.8, L_r + 1.4)
    ax2.set_xlabel("Axial q (0..11)")
    ax2.set_ylabel("Axial r (0..7)")
    ax2.set_title(f"(b) Strictly Edge-Only Ports ({m1['port_audit']['perimeter_ports']}/10 Perim, 0 Interior)")
    ax2.legend(loc="upper center", ncol=2, framealpha=0.92, fontsize=7.5)

    fig.tight_layout()
    out = IMG_DIR / "fig1_m1_edge_counter.png"
    fig.savefig(out, metadata={"Creation Time": None})
    plt.close(fig)
    return out


def fig2_m2_auto_clock():
    m2 = load_json("m2_auto_clock.json")
    trace = load_csv("m2_auto_clock_trace.csv")

    t = np.array([int(r["tick"]) for r in trace])
    p0 = np.array([int(r["CAPTURE_phi1"]) for r in trace])
    p1 = np.array([int(r["CLEAR_M_raw"]) for r in trace])
    p2 = np.array([int(r["TRANSFER_phi2"]) for r in trace])
    p3 = np.array([int(r["CLEAR_S_raw"]) for r in trace])
    z2 = np.array([int(r["z2_bystander_leak"]) for r in trace])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1.5, 1.0]})

    # Panel (a): 4-Phase Autonomous Quadrature Timing (t = 280..980, >3 full periods P_clk=216)
    mask = (t >= 280) & (t <= 980)
    tm = t[mask]
    ax1.fill_between(tm, 3.6, 3.6 + 0.72 * p0[mask], step="post", color="#1f77b4", alpha=0.85, label="CAPTURE (L0[0], w=27)")
    ax1.fill_between(tm, 2.5, 2.5 + 0.72 * p1[mask], step="post", color="#ff7f0e", alpha=0.85, label="CLEAR_M (L0[6], w=27)")
    ax1.fill_between(tm, 1.4, 1.4 + 0.72 * p2[mask], step="post", color="#2ca02c", alpha=0.85, label="TRANSFER (L0[12], w=27)")
    ax1.fill_between(tm, 0.3, 0.3 + 0.72 * p3[mask], step="post", color="#9467bd", alpha=0.85, label="CLEAR_S (L0[18], w=27)")
    ax1.plot(tm, z2[mask], color="#d62728", ls="--", lw=1.2, label="z=2 bystander leak (0)")

    # Period bracket
    ax1.annotate("", xy=(740, 4.55), xytext=(524, 4.55),
                 arrowprops=dict(arrowstyle="<->", color="#222222", lw=1.3))
    ax1.text(632, 4.63, "Exact P_clk = 216 ticks (SHA-256 b699e15497653885)", ha="center", va="bottom",
             fontsize=8.0, fontweight="bold")

    ax1.set_xlim(280, 980)
    ax1.set_ylim(-0.25, 5.85)
    ax1.set_yticks([0.0, 0.66, 1.76, 2.86, 3.96])
    ax1.set_yticklabels(["Leak", "CLEAR_S", "TRANSFER", "CLEAR_M", "CAPTURE"])
    ax1.set_xlabel("Free-Running CA Tick (0 external signals after t = 9)")
    ax1.set_title("(a) Autonomous 4-Phase Quadrature Output (0 Ticks Pairwise Overlap)")
    ax1.legend(loc="upper center", ncol=3, framealpha=0.95, fontsize=7.1)

    # Panel (b): Regular 6-Fold Hexagonal Clock Ring Geometry (38x38)
    dirs = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    ring_q, ring_r = [], []
    qh, rh = 18, 6
    for dq, dr in dirs:
        for _ in range(12):
            ring_q.append(qh); ring_r.append(rh)
            qh += dq; rh += dr
    ring_q.append(ring_q[0]); ring_r.append(ring_r[0])

    ax2.plot([0, 37, 37, 0, 0], [0, 0, 37, 37, 0], color="#666666", lw=1.2, ls=":")
    ax2.plot(ring_q, ring_r, color="#1f77b4", lw=2.2, label="24-stage 3D Hex Ring (72 hexes)")
    taps = [
        ("L0[0]\nCAPTURE", ring_q[0], ring_r[0], "#1f77b4", (0, -3.5)),
        ("L0[6]\nCLEAR_M", ring_q[18], ring_r[18], "#ff7f0e", (-5.5, 0)),
        ("L0[12]\nTRANSFER", ring_q[36], ring_r[36], "#2ca02c", (0, 3.5)),
        ("L0[18]\nCLEAR_S", ring_q[54], ring_r[54], "#9467bd", (5.5, 0)),
    ]
    for lbl, x, y, col, (dx, dy) in taps:
        ax2.scatter([x], [y], s=70, c=col, edgecolors="black", zorder=6)
        ax2.text(x + dx, y + dy, lbl, ha="center", va="center", fontsize=7.5, fontweight="bold", color=col)

    # Single XY-perimeter START port
    sp = m2["port_audit"]["perimeter_port_coords"][0]
    ax2.scatter([sp[0]], [sp[1]], s=90, c="#d62728", marker="*", edgecolors="black", zorder=7,
                label="Single START port (0,8,1)")
    ax2.plot([sp[0], 16], [sp[1], 8], color="#d62728", lw=1.3, ls="--")

    ax2.text(18, 18, "Empty Courtyard\n(available for M3\n2-Bit 3D Counter)", ha="center", va="center",
             fontsize=8.0, color="#555555", style="italic")

    ax2.set_xlim(-1.5, 38.5)
    ax2.set_ylim(-1.5, 39.5)
    ax2.set_xlabel("Axial q (0..37)")
    ax2.set_ylabel("Axial r (0..37)")
    ax2.set_title("(b) 38x38x3 Regular Hexagonal Clock Ring (1 Perim Port)")
    ax2.legend(loc="upper left", framealpha=0.92, fontsize=7.3)

    fig.tight_layout()
    out = IMG_DIR / "fig2_m2_auto_clock.png"
    fig.savefig(out, metadata={"Creation Time": None})
    plt.close(fig)
    return out


def fig3_m3_auto_counter():
    m3 = load_json("m3_auto_counter.json")
    trace = load_csv("m3_auto_counter_trace.csv")
    cycles = load_csv("m3_auto_counter_cycles.csv")

    t = np.array([int(r["tick"]) for r in trace])
    q1 = np.array([int(r["Q1"]) for r in trace])
    q0 = np.array([int(r["Q0"]) for r in trace])
    z2 = np.array([int(r["z2_bystander_leak"]) for r in trace])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel (a): 10-Cycle 100% Autonomous Binary Counting Trace (ZERO external signals after t=9!)
    ax1.axvspan(0, 10, color="#d62728", alpha=0.45, label="One-shot START (t=0..9)")
    ax1.step(t, q1 + 2.2, where="post", color="#1f77b4", lw=1.6, label="Q1 (Bit 1, +2.2)")
    ax1.step(t, q0 + 0.85, where="post", color="#2ca02c", lw=1.6, label="Q0 (Bit 0, +0.85)")
    ax1.plot(t, z2, color="#d62728", ls="--", lw=1.2, label="z=2 bystander leak (0)")

    for row in cycles:
        st = int(row["sample_tick"])
        obs = row["observed"]
        ax1.axvline(st, color="#aaaaaa", lw=0.6, ls=":")
        ax1.text(st, 3.38, obs, ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#111111")

    ax1.set_xlim(0, 2440)
    ax1.set_ylim(-0.25, 4.45)
    ax1.set_yticks([0.0, 0.85, 1.85, 2.2, 3.2])
    ax1.set_yticklabels(["Leak=0", "Q0=0", "Q0=1", "Q1=0", "Q1=1"])
    ax1.set_xlabel("Free-Running Autonomous CA Tick (ZERO external clock/enable after t = 9)")
    ax1.set_title("(a) M3 100% Autonomous 2-Bit 3D Counter: 10/10 Cycles (0 Errors, 0 Leaks)")
    ax1.legend(loc="upper center", ncol=2, framealpha=0.95, fontsize=7.3)

    # Panel (b): Causal Ablations Comparison (Observed vs Expected decimal state 0..3 over 8 cycles)
    cyc_idx = np.arange(1, 9)
    exp_dec = [int(s, 2) for s in m3["autonomous_run"]["expected_seq"][:8]]
    intact_dec = [int(s, 2) for s in m3["autonomous_run"]["observed_seq"][:8]]
    cut_clk_dec = [int(s, 2) for s in m3["ablations"]["cut_clock_ring"]["observed_seq"]]
    cut_cry_dec = [int(s, 2) for s in m3["ablations"]["cut_interbit_carry"]["observed_seq"]]
    cut_up_dec = [int(s, 2) for s in m3["ablations"]["cut_bit1_up_via"]["observed_seq"]]

    ax2.plot(cyc_idx, intact_dec, "o-", color="#1f77b4", lw=2.0, ms=6, label="Intact (0/10 err)")
    ax2.plot(cyc_idx, cut_clk_dec, "s--", color="#d62728", lw=1.5, ms=5.5, label="Cut clock ring (freezes 01)")
    ax2.plot(cyc_idx, cut_cry_dec, "^:", color="#ff7f0e", lw=1.6, ms=6, label="Cut carry (Q1=0, Q0 toggles)")
    ax2.plot(cyc_idx, [v + 0.08 for v in cut_up_dec], "x-.", color="#9467bd", lw=1.3, ms=6, label="Cut Bit-1 UP via (Q1=0)")

    ax2.set_xlim(0.7, 8.3)
    ax2.set_ylim(-0.35, 3.95)
    ax2.set_xticks(cyc_idx)
    ax2.set_yticks([0, 1, 2, 3])
    ax2.set_yticklabels(["00 (0)", "01 (1)", "10 (2)", "11 (3)"])
    ax2.set_xlabel("Autonomous Clock Cycle (1..8)")
    ax2.set_ylabel("Observed Counter State (Q1 Q0)")
    ax2.set_title("(b) Causal Ablations (3/3 PASS)")
    ax2.legend(loc="upper right", framealpha=0.92, fontsize=7.3)

    fig.tight_layout()
    out = IMG_DIR / "fig3_m3_auto_counter.png"
    fig.savefig(out, metadata={"Creation Time": None})
    plt.close(fig)
    return out


def main():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    outs = [fig1_m1_edge_counter(), fig2_m2_auto_clock(), fig3_m3_auto_counter()]
    total_b = sum(p.stat().st_size for p in outs)
    for p in outs:
        print(f"Wrote {p.name}: {p.stat().st_size:,} B")
    print(f"Total PNG size: {total_b:,} B ({total_b / 1024:.2f} KB)")
    assert total_b < 1_200_000, f"Combined PNG size {total_b} exceeds 1.2 MB!"


if __name__ == "__main__":
    main()
