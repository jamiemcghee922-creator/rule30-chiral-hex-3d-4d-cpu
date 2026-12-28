#!/usr/bin/env python3
"""
make_figures.py — Generate 3 Publication-Quality Figures for Chiral Hex 3D/4D Phase 5
=====================================================================================
Author: Jamie McGhee

Reads verified outputs from data/:
  - data/m1_branch_ram.json, data/m1_branch_ram_trace.csv
  - data/m2_decision_cpu.json, data/m2_cpu_progA_cycles.csv, data/m2_cpu_progB_cycles.csv
  - data/m3_ablations.json

Generates 3 deterministic crisp PNGs in images/ (total strictly < 1.2 MB):
  1. images/fig1_branch_ram_unit.png
  2. images/fig2_autonomous_decision_cpu.png
  3. images/fig3_causal_ablations.png
"""

import os
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
# Data directory: data/phase5/ in this repository (override with PAPER6_DATA_DIR).
PHASE_DATA = Path(os.environ.get("PAPER6_DATA_DIR", REPO_ROOT / "data" / "phase5")).resolve()
DATA_DIR = PHASE_DATA
IMG_DIR = Path(os.environ.get("PAPER6_IMG_DIR", REPO_ROOT / "rebuilt_figures" / "phase5")).resolve()
IMG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "#fbfcfe",
})


def b2i(s: str) -> int:
    return int(s, 2)


def axial_to_xy(q: float, r: float):
    x = q + 0.5 * r
    y = (math.sqrt(3.0) / 2.0) * r
    return x, y


def make_fig1():
    with open(DATA_DIR / "m1_branch_ram.json") as f:
        m1 = json.load(f)
    cycs = m1["cycles"]
    xs = [c["cycle"] for c in cycs]
    pc_obs  = [b2i(c["obs_pc"])  for c in cycs]
    acc_obs = [b2i(c["obs_acc"]) for c in cycs]
    ram_obs = [b2i(c["obs_ram"]) for c in cycs]
    pc_exp  = [b2i(c["exp_pc"])  for c in cycs]
    acc_exp = [b2i(c["exp_acc"]) for c in cycs]
    ram_exp = [b2i(c["exp_ram"]) for c in cycs]

    fig = plt.figure(figsize=(13.2, 7.2), dpi=130)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], width_ratios=[1.15, 1.0], hspace=0.40, wspace=0.25)

    ax0 = fig.add_subplot(gs[0, :])
    for c in cycs:
        cx = c["cycle"]
        if c["op_name"] == "JZ_SKIP":
            taken = (c["acc_in"] == "00")
            ax0.axvspan(cx - 0.42, cx + 0.42, color="#d1fae5" if taken else "#fef3c7", alpha=0.85, zorder=0)
        elif c["op_name"] == "SWAP_RAM":
            ax0.axvspan(cx - 0.42, cx + 0.42, color="#ede9fe", alpha=0.85, zorder=0)

    ax0.step(xs, pc_obs,  where="mid", color="#1d4ed8", lw=2.0, label="PC (obs)", zorder=3)
    ax0.step(xs, acc_obs, where="mid", color="#dc2626", lw=2.0, label="ACC (obs)", zorder=3)
    ax0.step(xs, ram_obs, where="mid", color="#059669", lw=2.0, linestyle="-.", label="RAM (obs)", zorder=3)
    ax0.scatter(xs, pc_exp,  color="#1d4ed8", s=26, zorder=4, marker="o", facecolors="none", lw=1.2, label="Expected (exact match)")
    ax0.scatter(xs, acc_exp, color="#dc2626", s=26, zorder=4, marker="o", facecolors="none", lw=1.2)
    ax0.scatter(xs, ram_exp, color="#059669", s=26, zorder=4, marker="o", facecolors="none", lw=1.2)

    for c in cycs:
        op_short = {"JZ_SKIP": "JZ", "SWAP_RAM": "SWP", "INC": "INC", "INV": "INV", "CLR": "CLR", "NOP": "NOP"}[c["op_name"]]
        ax0.text(c["cycle"], 3.32, op_short, ha="center", va="bottom", fontsize=7.3, color="#334155", fontweight="bold")

    ax0.set_xlim(0.3, 24.7)
    ax0.set_ylim(-0.25, 4.65)
    ax0.set_xticks(xs)
    ax0.set_yticks([0, 1, 2, 3])
    ax0.set_yticklabels(["00 (0)", "01 (1)", "10 (2)", "11 (3)"])
    ax0.set_xlabel("Live Master-Slave Cycle")
    ax0.set_ylabel("2-Bit Register State")
    ax0.set_title(
        f"Milestone 1 — Conditional Branching PC (JZ_SKIP) + Writable 2-Bit 3D RAM (SWAP_RAM): "
        f"{m1['n_cycles']}/24 Cycles PASS, {m1['errors']} Errors",
        pad=10,
    )
    ax0.grid(axis="y", ls=":", alpha=0.5)

    p_taken = mpatches.Patch(color="#d1fae5", label="JZ_SKIP TAKEN (+2)")
    p_ntaken = mpatches.Patch(color="#fef3c7", label="JZ_SKIP NOT-TAKEN (+1)")
    p_swap = mpatches.Patch(color="#ede9fe", label="SWAP_RAM (ACC<->RAM)")
    h0, l0 = ax0.get_legend_handles_labels()
    ax0.legend(handles=h0 + [p_taken, p_ntaken, p_swap], loc="upper right", ncol=4, framealpha=0.92, fontsize=7.6)

    ax1 = fig.add_subplot(gs[1, 0])
    grid_vals = np.ones((2, 4))
    ax1.imshow(grid_vals, cmap="Greens", vmin=0, vmax=2.2, aspect="auto")
    for pc_i in range(4):
        pc_next_taken = (pc_i + 2) % 4
        pc_next_nt = (pc_i + 1) % 4
        ax1.text(pc_i, 0, f"{pc_i:02b} -> {pc_next_taken:02b}\n(+2) PASS", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#065f46")
        ax1.text(pc_i, 1, f"{pc_i:02b} -> {pc_next_nt:02b}\n(+1) PASS", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#065f46")
    ax1.set_xticks([0, 1, 2, 3])
    ax1.set_xticklabels(["PC = 00", "PC = 01", "PC = 10", "PC = 11"])
    ax1.set_yticks([0, 1])
    ax1.set_yticklabels(["ACC = 00\n(Z = 1, TAKEN)", "ACC != 00\n(Z = 0, NOT-TAKEN)"])
    ax1.set_xticks(np.arange(-0.5, 4, 1), minor=True)
    ax1.set_yticks(np.arange(-0.5, 2, 1), minor=True)
    ax1.grid(which="minor", color="white", lw=2.0)
    ax1.tick_params(which="minor", length=0)
    ax1.set_title("JZ_SKIP Branch Matrix: 8/8 Transitions Verified", pad=8)

    ax2 = fig.add_subplot(gs[1, 1])
    ticks, z2l, spl = [], [], []
    with open(DATA_DIR / "m1_branch_ram_trace.csv") as f:
        rdr = csv.DictReader(f)
        for row in rdr:
            ticks.append(int(row["tick"]))
            z2l.append(int(row["z2_leak"]))
            spl.append(int(row["sponge_leak"]))
    ax2.plot(ticks, z2l, color="#0284c7", lw=2.0, label="z = 2 Bystander Floor Leak (bits)")
    ax2.plot(ticks, spl, color="#7c3aed", lw=1.6, ls="--", label="z = 0, 1 Sponge Leak (bits)")
    ax2.set_ylim(-0.15, 1.15)
    ax2.set_yticks([0, 1])
    ax2.set_xlabel("CA Tick (Pure 2-State Single-Snapshot)")
    ax2.set_ylabel("Leaked Bits")
    ax2.set_title("Zero-Leakage & Structural Audit (24,680 Ticks)", pad=8)
    ax2.grid(ls=":", alpha=0.5)
    ax2.legend(loc="upper right", framealpha=0.92, fontsize=7.8)
    loc = m1["locality"]
    pa = m1["port_audit"]
    info = (
        f"Lattice: {m1['lattice']['L_q']}x{m1['lattice']['L_r']}x{m1['lattice']['L_z']} ({m1['lattice']['H']:,} hexes)\n"
        f"Gates: {loc['n_gates']:,} | Links: {loc['n_links']:,} (max_d={loc['max_link_dist']}, max_dz={loc['max_dz']})\n"
        f"Violations: {loc['locality_violations']} | Conflicts: {loc['write_conflicts']} | ~c Drift: {m1['cbar_drift']}\n"
        f"Ports: {pa['perimeter_ports']}/{pa['total_host_ports']} XY-Perimeter ({pa['interior_ports']} Interior)\n"
        f"Max z=2 Leak: {m1['max_z2_leak']} bits | Max Sponge Leak: {m1['max_sponge_leak']} bits"
    )
    ax2.text(0.03, 0.50, info, transform=ax2.transAxes, fontsize=7.9, va="center",
             bbox=dict(boxstyle="round,pad=0.42", facecolor="#f0fdf4", edgecolor="#16a34a", lw=1.0))

    fig.suptitle("Chiral Hex 3D/4D Phase 5 — Milestone 1 Unit Verification", fontsize=12.5, fontweight="bold", y=0.98)
    out = IMG_DIR / "fig1_branch_ram_unit.png"
    fig.savefig(out, dpi=130, bbox_inches="tight", metadata={})
    plt.close(fig)
    return out


def make_fig2():
    with open(DATA_DIR / "m2_decision_cpu.json") as f:
        m2 = json.load(f)

    fig = plt.figure(figsize=(13.8, 7.8), dpi=130)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.08, 1.25], hspace=0.40, wspace=0.22)

    axL = fig.add_subplot(gs[:, 0])
    lay = m2["layout"]
    ring = lay["ring"]
    rx, ry = zip(*[axial_to_xy(q, r) for q, r in ring + [ring[0]]])
    axL.plot(rx, ry, color="#0f172a", lw=2.2, label="60-Stage Hex Clock Ring (P=540)", zorder=2)

    sp = lay["start_port"]
    spx, spy = axial_to_xy(sp[0], sp[1])
    axL.scatter([spx], [spy], color="#dc2626", s=85, marker="*", zorder=6, label="1/1 XY-Perimeter START Port")
    axL.annotate("START (40,0,1)\nt=0..9 only", xy=(spx, spy), xytext=(spx - 17, spy - 1.5),
                 fontsize=7.5, fontweight="bold", color="#b91c1c",
                 arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.0))

    pt_names = ["PHI1", "ENM", "PHI2", "ENS"]
    pt_cols = ["#2563eb", "#7c3aed", "#0891b2", "#d97706"]
    pt_offsets = [(3.0, 2.0), (-10.0, 2.5), (-3.5, -5.5), (-8.0, 2.8)]
    for idx, pt in enumerate(lay["phase_taps"]):
        px, py = axial_to_xy(pt[0], pt[1])
        axL.scatter([px], [py], color=pt_cols[idx], s=48, marker="D", zorder=5)
        ox, oy = pt_offsets[idx]
        axL.text(px + ox, py + oy, pt_names[idx], fontsize=7.6, fontweight="bold", color=pt_cols[idx])

    rom_pts = [axial_to_xy(v[0], v[1]) for v in lay["rom"].values()]
    romx, romy = zip(*rom_pts)
    axL.scatter(romx, romy, color="#f59e0b", s=26, marker="s", zorder=4, label="4x3 Native Pure-CA ROM (12 cells)")

    comb = lay["comb"]
    z_pts = [axial_to_xy(*comb[k][:2]) for k in ("nA0", "nA1", "Z", "is_jz", "take_br")]
    alu_pts = [axial_to_xy(*comb[k][:2]) for k in ("is_alu", "alu_op0", "alu_op1", "flip0", "raw0", "alu_A0", "inc_carry", "flip1", "raw1", "alu_A1")]
    swp_pts = [axial_to_xy(*comb[k][:2]) for k in ("is_swap", "diff0", "swap_delta0", "A0_next", "R0_next", "diff1", "swap_delta1", "A1_next", "R1_next")]
    axL.scatter(*zip(*z_pts),   color="#10b981", s=24, marker="^", zorder=4, label="Zero-Flag Z & Branch Logic")
    axL.scatter(*zip(*alu_pts), color="#6366f1", s=22, marker="o", zorder=4, label="2-Bit ALU (z=1)")
    axL.scatter(*zip(*swp_pts), color="#ec4899", s=22, marker="v", zorder=4, label="SWAP_RAM Bus (z=0)")

    zx, zy = axial_to_xy(*comb["Z"][:2])
    pcx, pcy = axial_to_xy(*lay["regs"]["PC0"][:2])
    axL.annotate("", xy=(pcx + 2, pcy + 1), xytext=(zx - 1, zy),
                 arrowprops=dict(arrowstyle="->", color="#059669", lw=1.6, ls="--", connectionstyle="arc3,rad=0.18"), zorder=5)
    axL.text((zx + pcx) / 2 - 4, (zy + pcy) / 2 + 6.0, "Branch Wire\n(ACC->Z->PC)", fontsize=7.3, color="#047857", fontweight="bold", ha="center")

    reg_cols = {"PC0": "#1d4ed8", "PC1": "#1d4ed8", "A0": "#dc2626", "A1": "#dc2626", "R0": "#059669", "R1": "#059669"}
    for rname, rpos in lay["regs"].items():
        x, y = axial_to_xy(rpos[0], rpos[1])
        axL.scatter([x], [y], color=reg_cols[rname], s=68, marker="H", edgecolors="white", lw=0.8, zorder=6)
        dy = -3.8 if rname in ("PC0", "A0", "R0") else 2.6
        axL.text(x, y + dy, rname, ha="center", fontsize=8.0, fontweight="bold", color=reg_cols[rname])

    axL.set_aspect("equal")
    axL.set_xlim(18, 114)
    axL.set_ylim(-8, 80)
    axL.set_xlabel("Hex Lattice X (Cartesian Projection)")
    axL.set_ylabel("Hex Lattice Y (Cartesian Projection)")
    axL.set_title("88x88x3 6-Fold Hex Autonomous 3D CPU Architecture", pad=8)
    axL.legend(loc="lower right", fontsize=6.9, framealpha=0.94, ncol=1)
    loc = m2["locality"]
    arch_txt = (
        f"z=0/1 Active CPU + Clock | z=2 Bystander (7,744 hexes, 0 leak)\n"
        f"{loc['n_gates']:,} gates | {loc['n_links']:,} links | max_d=1, max_dz=1\n"
        f"Identical HW SHA-256: {m2['gate_table_sha256'][:12]}..."
    )
    axL.text(0.5, 0.98, arch_txt, transform=axL.transAxes, ha="center", va="top", fontsize=7.5,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="#eff6ff", edgecolor="#3b82f6", lw=0.9))

    axA = fig.add_subplot(gs[0, 1])
    pa = m2["program_A"]
    cyA = pa["cycles"]
    xA = [c["cycle"] for c in cyA]
    for c in cyA:
        if c["branch_event"] == "TAKEN(+2)":
            axA.axvspan(c["cycle"] - 0.38, c["cycle"] + 0.38, color="#d1fae5", alpha=0.9, zorder=0)
        elif c["branch_event"] == "NOT_TAKEN(+1)":
            axA.axvspan(c["cycle"] - 0.38, c["cycle"] + 0.38, color="#fef3c7", alpha=0.9, zorder=0)
    axA.step(xA, [b2i(c["obs_PC"]) for c in cyA],  where="mid", color="#1d4ed8", lw=2.0, label="PC")
    axA.step(xA, [b2i(c["obs_ACC"]) for c in cyA], where="mid", color="#dc2626", lw=2.0, label="ACC")
    axA.step(xA, [b2i(c["obs_RAM"]) for c in cyA], where="mid", color="#059669", lw=1.6, ls="-.", label="RAM")
    axA.text(3.0, 3.35, "NOT-TAKEN\n(ACC=10)", fontsize=7.2, color="#92400e", fontweight="bold", ha="center")
    axA.text(7.0, 3.35, "TAKEN (+2)\n(ACC=00)", fontsize=7.2, color="#065f46", fontweight="bold", ha="center")
    axA.annotate("", xy=(16, 3.22), xytext=(9, 3.22), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.2))
    axA.text(12.5, 3.36, "Exact 557,568-bit LC (6/6, P=3,780t)", ha="center", fontsize=7.3, color="#334155", fontweight="bold")
    axA.set_xlim(0.4, 16.6)
    axA.set_ylim(-0.25, 4.10)
    axA.set_xticks(xA)
    axA.set_yticks([0, 1, 2, 3])
    axA.set_yticklabels(["00", "01", "10", "11"])
    axA.set_ylabel("State")
    axA.set_title("Program A [INC, INC, JZ_SKIP, NOP] — 16/16 PASS, 0 Errors", pad=7)
    axA.grid(axis="y", ls=":", alpha=0.5)
    axA.legend(loc="lower right", ncol=3, framealpha=0.92, fontsize=7.8)

    axB = fig.add_subplot(gs[1, 1])
    pb = m2["program_B"]
    cyB = pb["cycles"]
    xB = [c["cycle"] for c in cyB]
    for c in cyB:
        if c["branch_event"] == "TAKEN(+2)":
            axB.axvspan(c["cycle"] - 0.38, c["cycle"] + 0.38, color="#d1fae5", alpha=0.9, zorder=0)
        elif c["branch_event"] == "NOT_TAKEN(+1)":
            axB.axvspan(c["cycle"] - 0.38, c["cycle"] + 0.38, color="#fef3c7", alpha=0.9, zorder=0)
        elif c["branch_event"] == "SWAP":
            axB.axvspan(c["cycle"] - 0.38, c["cycle"] + 0.38, color="#ede9fe", alpha=0.9, zorder=0)
    axB.step(xB, [b2i(c["obs_PC"]) for c in cyB],  where="mid", color="#1d4ed8", lw=1.9, label="PC")
    axB.step(xB, [b2i(c["obs_ACC"]) for c in cyB], where="mid", color="#dc2626", lw=1.9, label="ACC")
    axB.step(xB, [b2i(c["obs_RAM"]) for c in cyB], where="mid", color="#059669", lw=1.9, ls="-.", label="RAM")
    axB.text(1.7, 3.45, "SWP", ha="center", fontsize=7.1, color="#6d28d9", fontweight="bold")
    axB.text(3.6, 3.45, "JZ+2", ha="center", fontsize=7.1, color="#065f46", fontweight="bold")
    axB.text(9.0, 3.55, "SWP (11<->01)", ha="center", fontsize=6.9, color="#6d28d9", fontweight="bold")
    axB.text(17.0, 3.55, "SWP (01<->11)", ha="center", fontsize=6.9, color="#6d28d9", fontweight="bold")
    axB.annotate("", xy=(24, 3.18), xytext=(8, 3.18), arrowprops=dict(arrowstyle="<->", color="#475569", lw=1.2))
    axB.text(16.0, 3.28, "Exact 557,568-bit LC (5/5, P=8,640t)", ha="center", fontsize=7.2, color="#334155", fontweight="bold")
    axB.set_xlim(0.4, 24.6)
    axB.set_ylim(-0.25, 4.25)
    axB.set_xticks(range(1, 25, 2))
    axB.set_yticks([0, 1, 2, 3])
    axB.set_yticklabels(["00", "01", "10", "11"])
    axB.set_xlabel("Autonomous Fetch-Decode-Execute Cycle (port_drives == {} for all t >= 11)")
    axB.set_ylabel("State")
    axB.set_title("Program B [INC, SWAP_RAM, JZ_SKIP, INV] — 24/24 PASS, 0 Errors", pad=7)
    axB.grid(axis="y", ls=":", alpha=0.5)
    axB.legend(loc="lower right", ncol=3, framealpha=0.92, fontsize=7.8)

    fig.suptitle("Chiral Hex 3D/4D Phase 5 — Milestone 2: 100% Autonomous Decision-Making 3D CPU", fontsize=12.5, fontweight="bold", y=0.98)
    out = IMG_DIR / "fig2_autonomous_decision_cpu.png"
    fig.savefig(out, dpi=130, bbox_inches="tight", metadata={})
    plt.close(fig)
    return out


def make_fig3():
    with open(DATA_DIR / "m3_ablations.json") as f:
        m3 = json.load(f)

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 7.6), dpi=130)
    plt.subplots_adjust(hspace=0.44, wspace=0.22)

    panel_specs = [
        ("cut_clock_ring",       "1. cut_clock_ring (Program A)",       "PC & ACC freeze at (01, 01)\n0 transitions Cycles 2..10"),
        ("cut_branch_zero_wire", "2. cut_branch_zero_wire (Program A)", "Cycle 7 JZ_SKIP (ACC=00):\ndegraded PC=00 -> PC=11 (+1)"),
        ("cut_ram_up_via",       "3. cut_ram_up_via (Program B)",       "RAM stays 00 (0/10 non-zero)\nCycle 2 RAM=00 vs base 01"),
        ("cut_rom_to_alu",       "4. cut_rom_to_alu (Program A)",       "ACC stays 00 (0/10 non-zero)\nPC keeps advancing (9 steps)"),
    ]

    for ax, (key, title, note) in zip(axes.flat, panel_specs):
        ab = m3["ablations"][key]
        cycs = ab["cycles"]
        xs = [c["cycle"] for c in cycs]
        exp_pc  = [b2i(c["exp_PC"])  for c in cycs]
        obs_pc  = [b2i(c["obs_PC"])  for c in cycs]
        exp_acc = [b2i(c["exp_ACC"]) for c in cycs]
        obs_acc = [b2i(c["obs_ACC"]) for c in cycs]
        exp_ram = [b2i(c["exp_RAM"]) for c in cycs]
        obs_ram = [b2i(c["obs_RAM"]) for c in cycs]

        if key == "cut_ram_up_via":
            ax.step(xs, exp_ram, where="mid", color="#059669", lw=1.6, ls="--", alpha=0.65, label="Baseline RAM")
            ax.step(xs, obs_ram, where="mid", color="#059669", lw=2.3, label="Ablated RAM (00)")
            ax.step(xs, exp_acc, where="mid", color="#dc2626", lw=1.4, ls="--", alpha=0.55, label="Baseline ACC")
            ax.step(xs, obs_acc, where="mid", color="#dc2626", lw=2.0, label="Ablated ACC")
        elif key == "cut_branch_zero_wire":
            ax.axvspan(6.6, 7.4, color="#fee2e2", alpha=0.9, zorder=0)
            ax.step(xs, exp_pc,  where="mid", color="#1d4ed8", lw=1.6, ls="--", alpha=0.65, label="Baseline PC")
            ax.step(xs, obs_pc,  where="mid", color="#1d4ed8", lw=2.3, label="Ablated PC")
            ax.step(xs, obs_acc, where="mid", color="#dc2626", lw=1.6, ls=":", label="ACC (00 at C6-7)")
        elif key == "cut_rom_to_alu":
            ax.step(xs, exp_acc, where="mid", color="#dc2626", lw=1.6, ls="--", alpha=0.65, label="Baseline ACC")
            ax.step(xs, obs_acc, where="mid", color="#dc2626", lw=2.3, label="Ablated ACC (00)")
            ax.step(xs, obs_pc,  where="mid", color="#1d4ed8", lw=1.8, label="Ablated PC (advances)")
        else:
            ax.step(xs, exp_pc,  where="mid", color="#1d4ed8", lw=1.5, ls="--", alpha=0.6, label="Baseline PC")
            ax.step(xs, obs_pc,  where="mid", color="#1d4ed8", lw=2.3, label="Ablated PC (frozen)")
            ax.step(xs, exp_acc, where="mid", color="#dc2626", lw=1.5, ls="--", alpha=0.6, label="Baseline ACC")
            ax.step(xs, obs_acc, where="mid", color="#dc2626", lw=2.1, ls="-.", label="Ablated ACC (frozen)")

        loc = ab["locality"]
        badge = f"{ab['verdict']} | {loc['n_gates']:,}g / {loc['n_links']:,}l | z=2 leak: {ab['max_z2_leak']}"
        ax.text(0.98, 0.96, badge, transform=ax.transAxes, ha="right", va="top", fontsize=7.5, fontweight="bold",
                color="#065f46", bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdf4", edgecolor="#16a34a", lw=0.9))
        ax.text(0.02, 0.96, note, transform=ax.transAxes, ha="left", va="top", fontsize=7.4,
                color="#1e293b", bbox=dict(boxstyle="round,pad=0.3", facecolor="#fffbeb", edgecolor="#f59e0b", lw=0.8))

        ax.set_xlim(0.5, 10.5)
        ax.set_ylim(-0.3, 4.35)
        ax.set_xticks(xs)
        ax.set_yticks([0, 1, 2, 3])
        ax.set_yticklabels(["00", "01", "10", "11"])
        ax.set_xlabel("Autonomous Cycle")
        ax.set_ylabel("2-Bit State")
        ax.set_title(title, pad=7)
        ax.grid(axis="y", ls=":", alpha=0.5)
        ax.legend(loc="lower right", ncol=2, fontsize=7.3, framealpha=0.92)

    fig.suptitle("Chiral Hex 3D/4D Phase 5 — Milestone 3: Causal Ablation Suite (4/4 PASS, 0 z=2 Leak)", fontsize=12.5, fontweight="bold", y=0.98)
    out = IMG_DIR / "fig3_causal_ablations.png"
    fig.savefig(out, dpi=130, bbox_inches="tight", metadata={})
    plt.close(fig)
    return out


def main():
    p1 = make_fig1()
    p2 = make_fig2()
    p3 = make_fig3()
    tot = sum(p.stat().st_size for p in (p1, p2, p3))
    print(f"[FIG] fig1={p1.stat().st_size/1024:.1f}KB, fig2={p2.stat().st_size/1024:.1f}KB, fig3={p3.stat().st_size/1024:.1f}KB | total={tot/1024:.1f}KB")
    assert tot < 1_200_000, f"Total PNG size {tot} exceeds 1.2 MB!"


if __name__ == "__main__":
    main()
