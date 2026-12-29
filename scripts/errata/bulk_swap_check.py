#!/usr/bin/env python3
"""bulk_swap_check.py - v1.1.2 errata check for the Phase 5 decision CPU.

Question: does the Phase 5 decision CPU (scripts/phase5/exp_m2_decision_cpu.py,
Program A) compute with the Rule 30 / Rule 86 bulk, or with the engineered
XOR/MAJ seam-junction layer that the simulator applies on every tick?

The original single-MAJ latch (add_single_maj_latch_gates) hardcodes a
seam-0 -> seam-1/5 hop through an undriven sector, which relies on the
Rule 30/86 intra-hex transport. This script replaces that latch with an
equal-cost 12-MAJ latch that drives all 6 seams, and runs Program A for
8 cycles with four combinations of bulk rule and latch:

  1. Rule 30/86 bulk, original latch      (the published CPU)   P_clk 540, t_first 770
  2. Rule 150 bulk,   redesigned latch                          P_clk 600, t_first 850
  3. Identity bulk,   redesigned latch    (bulk step changes no cells)  P_clk 300, t_first 425
  4. Rule 30/86 bulk, redesigned latch                          P_clk 420, t_first 595

Each run uses the same sampling rule as the published runner: the first
cycle is read at t_first and later cycles every P_clk ticks. A cycle passes
when PC, ACC, RAM, the next opcode and the slave bits all match the
instruction-set reference (cpu_step_ref).

The script uses only the repository's own Phase 5 code, writes no files,
and leaves the published data unchanged.

Usage (from the repository root):
    python3 scripts/errata/bulk_swap_check.py            # all four runs
    python3 scripts/errata/bulk_swap_check.py --skip-r30-redesigned
"""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PHASE5 = os.path.join(os.path.dirname(HERE), "phase5")
if PHASE5 not in sys.path:
    sys.path.insert(0, PHASE5)

import numpy as np  # noqa: E402
import chiral_hex_p5_core as chc  # noqa: E402
import exp_m2_decision_cpu as cpu  # noqa: E402

W = 4
N = 6 * W
TAB150 = np.array([(150 >> i) & 1 for i in range(8)], dtype=np.uint8)

RUNS = [
    # key, label, bulk, redesigned latch, P_clk, t_first
    ("r30_86_original", "Rule 30/86 bulk, original latch", "r30_86", False, 540, 770),
    ("r150_redesigned", "Rule 150 bulk, redesigned 6-seam latch", "r150", True, 600, 850),
    ("identity_redesigned", "Identity bulk, redesigned 6-seam latch", "identity", True, 300, 425),
    ("r30_86_redesigned", "Rule 30/86 bulk, redesigned 6-seam latch", "r30_86", True, 420, 595),
]


def latch_6seam(
    gates,
    h0,
    h1,
    h_en0,
    h_en1,
    h_clad0,
    h_clad1,
    h_set_src,
    set_src_seam=0,
    cut_up=False,
    cut_down=False,
):
    """Redesigned 12-MAJ latch that drives all 6 seams of h0 and of h1.

    Same gate count as add_single_maj_latch_gates and still local
    (d = 1, |dz| <= 1), but with different links. Instead of relying on the
    Rule 30/86 hop from seam 0 to seam 1 (Rule 30) or seam 5 (Rule 86)
    across one sector, both hexes are driven on every seam:
      h0 = MAJ(h1 seam 0, h0 seam 0, en0)       on seams 0..5
      h1 = MAJ(h0 seam 0, set_src, en1)        on seams 0..5
    """
    for s in range(6):
        if cut_down:
            gates.append((((h0, 0), (h_clad0, 0), (h_clad0, 1)), (h0, s), "maj"))
        else:
            gates.append((((h1, 0), (h0, 0), (h_en0, 0)), (h0, s), "maj"))
        if cut_up:
            gates.append((((h1, 0), (h_clad1, 0), (h_clad1, 1)), (h1, s), "maj"))
        else:
            gates.append((((h0, 0), (h_set_src, set_src_seam), (h_en1, 0)), (h1, s), "maj"))


def build(redesigned: bool) -> dict:
    if not redesigned:
        return cpu.build_autonomous_decision_cpu()
    saved = chc.add_single_maj_latch_gates
    chc.add_single_maj_latch_gates = latch_6seam
    try:
        return cpu.build_autonomous_decision_cpu()
    finally:
        chc.add_single_maj_latch_gates = saved


def _same(a, b) -> bool:
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return bool(np.array_equal(np.asarray(a), np.asarray(b)))
    return bool(a == b)


def compare_tables(orig: dict, new: dict) -> dict:
    co, cn = orig["compiled"], new["compiled"]
    diff = np.zeros(len(co["maj_dh"]), dtype=bool)
    for k in co:
        if k.startswith("maj_"):
            d = co[k] != cn[k]
            if d.ndim > 1:
                d = np.any(d, axis=tuple(range(1, d.ndim)))
            diff |= d

    return {
        "background_identical": all(_same(orig[k], new[k]) for k in ("hs_bg", "cL_bg", "cR_bg")),
        "xor_identical": all(_same(co[k], cn[k]) for k in co if k.startswith("xor_")),
        "rom_identical": _same(orig["rom_hids"], new["rom_hids"]) and _same(orig["cbar_hids"], new["cbar_hids"]),
        "port_identical": _same(orig["start_hid"], new["start_hid"]) and _same(orig["port_audit"], new["port_audit"]),
        "readout_identical": all(_same(orig[k], new[k]) for k in (
            "PC0_M0", "PC1_M0", "A0_M0", "A1_M0", "R0_M0", "R1_M0", "slave_hids", "OP0_h", "OP1_h", "OP2_h")),
        "mask_identical": _same(orig["msk"], new["msk"]),
        "maj_rows_total": int(len(diff)),
        "maj_rows_differing": int(diff.sum()),
        "links_original": int(orig["loc"]["n_links"]),
        "links_redesigned": int(new["loc"]["n_links"]),
        "gates_original": int(orig["loc"]["n_gates"]),
        "gates_redesigned": int(new["loc"]["n_gates"]),
        "strictly_local_redesigned": bool(new["loc"]["strictly_local"]),
    }


def bulk_step(g, bulk, msk):
    if bulk == "r30_86":
        L, R = chc._nb2d(g)
        return np.where(msk, L ^ (g | R), R ^ (g | L)).astype(np.uint8)
    if bulk == "r150":
        L, R = chc._nb2d(g)
        idx = (L.astype(np.uint8) << 2) | (g.astype(np.uint8) << 1) | R.astype(np.uint8)
        return TAB150[idx]
    if bulk == "identity":
        return g.copy()
    raise ValueError(bulk)


def junction_pass(nxt, sys_d):
    """Single-snapshot junction pass, identical to step_3d_single_snapshot."""
    hs_bg, cL_bg, cR_bg = sys_d["hs_bg"], sys_d["cL_bg"], sys_d["cR_bg"]
    comp = sys_d["compiled"]
    snap = nxt.copy()
    if hs_bg.shape[0] > 0:
        bL = snap[hs_bg, cL_bg]
        bR = snap[hs_bg, cR_bg]
        nxt[hs_bg, cL_bg] = (bL[:, 0] ^ bL[:, 1] ^ bL[:, 2])[:, None]
        nxt[hs_bg, cR_bg] = (bR[:, 0] ^ bR[:, 1] ^ bR[:, 2])[:, None]
    if comp["xor_dh"].shape[0] > 0:
        bL = snap[comp["xor_sh"], comp["xor_sL"]]
        bR = snap[comp["xor_sh"], comp["xor_sR"]]
        nxt[comp["xor_dh"], comp["xor_dL"]] = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        nxt[comp["xor_dh"], comp["xor_dR"]] = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]
    if comp["maj_dh"].shape[0] > 0:
        bL = snap[comp["maj_sh"], comp["maj_sL"]]
        bR = snap[comp["maj_sh"], comp["maj_sR"]]
        nxt[comp["maj_dh"], comp["maj_dL"]] = (bL[:, 0] & bL[:, 1]) | (bL[:, 1] & bL[:, 2]) | (bL[:, 0] & bL[:, 2])
        nxt[comp["maj_dh"], comp["maj_dR"]] = (bR[:, 0] & bR[:, 1]) | (bR[:, 1] & bR[:, 2]) | (bR[:, 0] & bR[:, 2])
    return nxt


def run(key: str) -> dict:
    _, label, bulk, redesigned, P_clk, t_first = next(r for r in RUNS if r[0] == key)
    t0 = time.time()
    sys_d = build(redesigned)
    c = chc.make_crystal(N)
    cbar = chc.make_anticrystal(N)
    g = np.tile(c, (sys_d["H"], 1))
    for ch in sys_d["cbar_hids"]:
        g[ch] = cbar
    for k_slot in range(4):
        op_val = cpu.PROGRAM_A[k_slot]
        for b_bit in (0, 1, 2):
            rh = sys_d["rom_hids"][(k_slot, b_bit)]
            g[rh] = cbar if ((op_val >> b_bit) & 1) else c

    comp = sys_d["compiled"]
    n_junc = int(sys_d["hs_bg"].shape[0] + comp["xor_dh"].shape[0] + comp["maj_dh"].shape[0])
    n_cycles = 8
    total_ticks = t_first + (n_cycles - 1) * P_clk + 20
    sample_ticks = {t_first + k * P_clk: k + 1 for k in range(n_cycles)}

    pc_ref, acc_ref, ram_ref = 0, 0, 0
    cycles = []
    bulk_changes = 0
    start_writes = 0
    for t in range(total_ticks):
        if t in sample_ticks:
            op_exec = cpu.PROGRAM_A[pc_ref]
            pc_ref, acc_ref, ram_ref = cpu.cpu_step_ref(op_exec, pc_ref, acc_ref, ram_ref)
            op_next_exp = cpu.PROGRAM_A[pc_ref]
            pc_obs = (int(np.any(g[sys_d["PC1_M0"]] != c)) << 1) | int(np.any(g[sys_d["PC0_M0"]] != c))
            acc_obs = (int(np.any(g[sys_d["A1_M0"]] != c)) << 1) | int(np.any(g[sys_d["A0_M0"]] != c))
            ram_obs = (int(np.any(g[sys_d["R1_M0"]] != c)) << 1) | int(np.any(g[sys_d["R0_M0"]] != c))
            op_obs = ((int(g[sys_d["OP2_h"], 0] != c[0]) << 2)
                      | (int(g[sys_d["OP1_h"], 0] != c[0]) << 1)
                      | int(g[sys_d["OP0_h"], 0] != c[0]))
            bS = sum(int(np.sum(g[sh] != c)) for sh in sys_d["slave_hids"])
            ok = bool(pc_obs == pc_ref and acc_obs == acc_ref and ram_obs == ram_ref
                      and op_obs == op_next_exp and bS == 0)
            cycles.append({"cycle": sample_ticks[t], "tick": t, "pass": ok,
                           "exp": (pc_ref, acc_ref, ram_ref), "obs": (pc_obs, acc_obs, ram_obs)})

        if bulk == "r30_86" and not redesigned:
            # Published path: the repository's own single-snapshot step.
            if t < 10:
                pd = {sys_d["start_hid"]: 1}
            elif t == 10:
                pd = {sys_d["start_hid"]: 0}
            else:
                pd = {}
            start_writes += len(pd)
            before = g
            g = chc.step_3d_single_snapshot(g, sys_d["msk"], sys_d["hs_bg"], sys_d["cL_bg"],
                                            sys_d["cR_bg"], comp, pd, c)
            continue

        nxt = bulk_step(g, bulk, sys_d["msk"])
        bulk_changes += int(np.count_nonzero(nxt != g))
        if t < 10:
            pd = {sys_d["start_hid"]: 1}
        elif t == 10:
            pd = {sys_d["start_hid"]: 0}
        else:
            pd = {}
        start_writes += len(pd)
        for h_port, bit_val in pd.items():
            nxt[h_port] = c
            if bit_val:
                nxt[h_port, N - 1] ^= 1
                nxt[h_port, 0] ^= 1
        g = junction_pass(nxt, sys_d)

    chc.assert_binary(g)
    n_pass = sum(1 for x in cycles if x["pass"])
    return {
        "key": key, "label": label, "P_clk": P_clk, "t_first": t_first,
        "total_ticks": total_ticks, "cycles_passed": n_pass, "cycles_total": len(cycles),
        "cycle_pass": [x["pass"] for x in cycles],
        "first_fail": next(((x["cycle"], x["tick"], x["exp"], x["obs"]) for x in cycles if not x["pass"]), None),
        "bulk_cells_changed": None if (bulk == "r30_86" and not redesigned) else bulk_changes,
        "junction_ops_per_tick": n_junc,
        "start_writes": start_writes,
        "runtime_sec": round(time.time() - t0, 1),
    }


def main() -> int:
    skip = "--skip-r30-redesigned" in sys.argv[1:]
    keys = [r[0] for r in RUNS if not (skip and r[0] == "r30_86_redesigned")]

    cmp = compare_tables(build(False), build(True))
    print("Redesigned latch vs original latch (compiled tables):")
    for k, v in cmp.items():
        print(f"  {k}: {v}")
    print(flush=True)

    workers = min(len(keys), os.cpu_count() or 1)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(run, keys))

    print("Program A, 8 cycles:")
    for r in results:
        extra = "" if r["bulk_cells_changed"] is None else f", bulk cells changed {r['bulk_cells_changed']:,}"
        ff = "" if r["first_fail"] is None else f", first failure cycle {r['first_fail'][0]} (t={r['first_fail'][1]})"
        print(f"  {r['label']}: {r['cycles_passed']}/{r['cycles_total']} "
              f"(P_clk {r['P_clk']}, t_first {r['t_first']}, {r['total_ticks']} ticks, "
              f"{r['junction_ops_per_tick']:,} junction ops/tick, {r['start_writes']} START writes{extra}{ff})")
        print(f"      per-cycle pass: {r['cycle_pass']}")

    expect = {"r30_86_original": 8, "r150_redesigned": 8, "identity_redesigned": 8, "r30_86_redesigned": 0}
    ok = all(r["cycles_passed"] == expect[r["key"]] for r in results)
    print("RESULT:", "as expected" if ok else "UNEXPECTED - see counts above")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
