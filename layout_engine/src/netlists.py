#!/usr/bin/env python3
"""
netlists.py - Chiral Hex 3D benchmark netlists grounded in the Phase 4 and
Phase 5 CPU architectures (Author: Jamie McGhee).

Each netlist lists modules (master-slave registers, combinational gates, ROM
fixed-point cells) and nets (driver pin -> sink pins) with the connectivity of
the reference designs:
  * Phase 4 M2 tiny CPU: PC incrementer, 2-to-4 decoder, 4x2 ROM, XOR opcode
    mux, 9-gate ALU, 4 registers, clock/reset nets PHI1, PHI2, ENM, ENS.
  * Phase 5 M2 decision CPU: adds 3-bit opcodes, zero flag, JZ_SKIP branch
    logic, SWAP_RAM and writable RAM registers.
"""

from hex_layout_engine import Design, Net, Module, make_register, make_gate, make_rom


def _clock_nets(regs, pulse_phi, pulse_en, polarity_en, max_skew):
    nets = []
    for sig, pin, pol, pw in (("PHI1", "Phi1", "high", pulse_phi),
                              ("PHI2", "Phi2", "high", pulse_phi),
                              ("ENM", "EnM0", polarity_en, pulse_en),
                              ("ENS", "EnS0", polarity_en, pulse_en)):
        nets.append(Net(name=sig, cls="clock", source=("CLK_" + sig, "Y"),
                        sinks=[(r, pin) for r in regs], polarity=pol, pulse_ticks=pw,
                        max_skew=max_skew, deskew=True))
    return nets


def _tap_modules(design_mods):
    for sig in ("PHI1", "PHI2", "ENM", "ENS"):
        m = Module(name="CLK_" + sig, kind="tap", cells={}, pins={"Y": "Y"}, group="clock")
        design_mods.append(m)


def phase4_cpu():
    mods = []
    for r in ("PC0", "PC1", "A0", "A1"):
        mods.append(make_register(r, group="data"))
    gates = [
        ("pc0_next", "not", 0), ("pc1_next", "xor", 0),
        ("nPC0", "not", 0), ("nPC1", "not", 0),
        ("sel0", "and", 0), ("sel1", "and", 0), ("sel2", "and", 0), ("sel3", "and", 0),
        ("m00", "and", 0), ("m10", "and", 0), ("m20", "and", 0), ("m30", "and", 0),
        ("m01", "and", 1), ("m11", "and", 1), ("m21", "and", 1), ("m31", "and", 1),
        ("op0_01", "xor", 0), ("op0_23", "xor", 0), ("OP0", "xor", 0),
        ("op1_01", "xor", 1), ("op1_23", "xor", 1), ("OP1", "xor", 1),
        ("is_clr", "and", 0), ("not_clr", "not", 0), ("flip0", "xor", 0),
        ("raw0", "xor", 0), ("A0_next", "and", 0),
        ("inc_carry", "and", 0), ("flip1", "xor", 0), ("raw1", "xor", 0), ("A1_next", "and", 0),
    ]
    for g, op, z in gates:
        mods.append(make_gate(g, op, z))
    for k in range(4):
        mods.append(make_rom(f"ROM{k}0", 0))
        mods.append(make_rom(f"ROM{k}1", 1))
    _tap_modules(mods)

    nets = []
    def N(name, cls, src, sinks):
        nets.append(Net(name=name, cls=cls, source=src, sinks=sinks))

    N("PC0", "data", ("PC0", "M0"), [("pc0_next", "A"), ("pc1_next", "B"), ("nPC0", "A"),
                                     ("sel1", "B"), ("sel3", "B")])
    N("PC1", "data", ("PC1", "M0"), [("pc1_next", "A"), ("nPC1", "A"), ("sel2", "A"), ("sel3", "A")])
    N("A0", "data", ("A0", "M0"), [("raw0", "A"), ("inc_carry", "B")])
    N("A1", "data", ("A1", "M0"), [("raw1", "A")])
    N("nPC0", "data", ("nPC0", "Y"), [("sel0", "B"), ("sel2", "B")])
    N("nPC1", "data", ("nPC1", "Y"), [("sel0", "A"), ("sel1", "A")])
    for k in range(4):
        N(f"sel{k}", "data", (f"sel{k}", "Y"), [(f"m{k}0", "A"), (f"m{k}1", "A")])
        for b in (0, 1):
            N(f"ROM{k}{b}", "data", (f"ROM{k}{b}", "Y"), [(f"m{k}{b}", "B")])
            N(f"m{k}{b}", "data", (f"m{k}{b}", "Y"), [(f"op{b}_{'01' if k < 2 else '23'}", "A" if k % 2 == 0 else "B")])
    for b in (0, 1):
        N(f"op{b}_01", "data", (f"op{b}_01", "Y"), [(f"OP{b}", "A")])
        N(f"op{b}_23", "data", (f"op{b}_23", "Y"), [(f"OP{b}", "B")])
    N("OP0", "data", ("OP0", "Y"), [("is_clr", "B"), ("flip0", "B"), ("inc_carry", "A")])
    N("OP1", "data", ("OP1", "Y"), [("is_clr", "A"), ("flip0", "A"), ("flip1", "A")])
    N("is_clr", "data", ("is_clr", "Y"), [("not_clr", "A")])
    N("not_clr", "data", ("not_clr", "Y"), [("A0_next", "B"), ("A1_next", "B")])
    N("flip0", "data", ("flip0", "Y"), [("raw0", "B")])
    N("raw0", "data", ("raw0", "Y"), [("A0_next", "A")])
    N("inc_carry", "data", ("inc_carry", "Y"), [("flip1", "B")])
    N("flip1", "data", ("flip1", "Y"), [("raw1", "B")])
    N("raw1", "data", ("raw1", "Y"), [("A1_next", "A")])
    N("pc0_next", "data", ("pc0_next", "Y"), [("PC0", "D_in")])
    N("pc1_next", "data", ("pc1_next", "Y"), [("PC1", "D_in")])
    N("A0_next", "data", ("A0_next", "Y"), [("A0", "D_in")])
    N("A1_next", "data", ("A1_next", "Y"), [("A1", "D_in")])
    nets += _clock_nets(["PC0", "PC1", "A0", "A1"], 27, 27, "low", 12)
    d = Design(name="phase4_cpu", title="Phase 4-scale 3D Tiny CPU", L_q=66, L_r=66,
                  modules=mods, nets=nets, clock_side=18, P_clk=324, host_ports=["START"],
                  notes="Phase 4 M2 autonomous tiny CPU netlist, placed on a slot grid with routing channels.")
    d.clock_side = 25
    d.grid_pitch = 6
    return d


def phase5_cpu(L=120, side=48, pitch=12, name="phase5_cpu", title="Phase 5-scale Branching + RAM 3D CPU",
               extra_banks=1):
    mods = []
    regs = ["PC0", "PC1", "A0", "A1", "R0", "R1"]
    for b in range(extra_banks):
        regs += [f"R{2 + 2 * b}", f"R{3 + 2 * b}"]
    for r in regs:
        mods.append(make_register(r, group="ram" if r.startswith("R") else "data"))
    gates = [
        ("nPC0", "not", 0), ("nPC1", "not", 0),
        ("sel0", "and", 0), ("sel1", "and", 0), ("sel2", "and", 0), ("sel3", "and", 0),
        ("m00", "and", 0), ("m10", "and", 0), ("m20", "and", 0), ("m30", "and", 0),
        ("m01", "and", 1), ("m11", "and", 1), ("m21", "and", 1), ("m31", "and", 1),
        ("m02", "and", 1), ("m12", "and", 1), ("m22", "and", 1), ("m32", "and", 1),
        ("op0_01", "xor", 0), ("op0_23", "xor", 0), ("OP0", "xor", 0),
        ("op1_01", "xor", 1), ("op1_23", "xor", 1), ("OP1", "xor", 1),
        ("op2_01", "xor", 1), ("op2_23", "xor", 1), ("OP2", "xor", 1),
        ("is_alu", "not", 1),
        ("nA0", "not", 1), ("nA1", "not", 0), ("Z", "and", 0), ("nOP0", "not", 0),
        ("is_jz", "and", 0), ("take_br", "and", 0), ("inc_pc0", "not", 0),
        ("pc0_next", "xor", 0), ("inc_pc1", "or", 0), ("pc1_next", "xor", 0),
        ("alu_op0", "and", 1), ("alu_op1", "and", 1), ("is_clr", "and", 1),
        ("not_clr", "not", 1), ("flip0", "xor", 1), ("raw0", "xor", 1), ("alu_A0", "and", 1),
        ("inc_carry", "and", 1), ("flip1", "xor", 1), ("raw1", "xor", 1), ("alu_A1", "and", 1),
        ("is_swap", "and", 0),
    ]
    banks = 1 + extra_banks
    for b in range(banks):
        gates += [(f"diff{b}_0", "xor", 1), (f"swap_delta{b}_0", "and", 0),
                  (f"R{2*b}_next", "xor", 0),
                  (f"diff{b}_1", "xor", 0), (f"swap_delta{b}_1", "and", 0),
                  (f"R{2*b+1}_next", "xor", 0)]
    gates += [("A0_next", "xor", 0), ("A1_next", "xor", 0)]
    for g, op, z in gates:
        mods.append(make_gate(g, op, z, group="branch" if g in (
            "nA0", "nA1", "Z", "nOP0", "is_jz", "take_br", "inc_pc0", "inc_pc1") else (
            "ram" if ("swap" in g or "diff" in g or g.startswith("R")) else "data")))
    for k in range(4):
        for b in range(3):
            mods.append(make_rom(f"ROM{k}{b}", 0 if b == 0 else 1))
    _tap_modules(mods)

    nets = []
    def N(name, cls, src, sinks):
        nets.append(Net(name=name, cls=cls, source=src, sinks=sinks))

    N("PC0", "data", ("PC0", "M0"), [("pc0_next", "B"), ("inc_pc1", "B"), ("nPC0", "A"),
                                     ("sel1", "B"), ("sel3", "B")])
    N("PC1", "data", ("PC1", "M0"), [("pc1_next", "A"), ("nPC1", "A"), ("sel2", "A"), ("sel3", "A")])
    acc_sinks0 = [("nA0", "A"), ("raw0", "A"), ("inc_carry", "B")] + [(f"diff{b}_0", "A") for b in range(banks)]
    acc_sinks1 = [("nA1", "A"), ("raw1", "A")] + [(f"diff{b}_1", "A") for b in range(banks)]
    N("A0", "data", ("A0", "M0"), acc_sinks0)
    N("A1", "data", ("A1", "M0"), acc_sinks1)
    for b in range(banks):
        N(f"R{2*b}", "ram", (f"R{2*b}", "M0"), [(f"diff{b}_0", "B"), (f"R{2*b}_next", "A")])
        N(f"R{2*b+1}", "ram", (f"R{2*b+1}", "M0"), [(f"diff{b}_1", "B"), (f"R{2*b+1}_next", "A")])
    N("nPC0", "data", ("nPC0", "Y"), [("sel0", "B"), ("sel2", "B")])
    N("nPC1", "data", ("nPC1", "Y"), [("sel0", "A"), ("sel1", "A")])
    for k in range(4):
        N(f"sel{k}", "data", (f"sel{k}", "Y"), [(f"m{k}0", "A"), (f"m{k}1", "A"), (f"m{k}2", "A")])
        for b in range(3):
            N(f"ROM{k}{b}", "data", (f"ROM{k}{b}", "Y"), [(f"m{k}{b}", "B")])
            N(f"m{k}{b}", "data", (f"m{k}{b}", "Y"), [(f"op{b}_{'01' if k < 2 else '23'}", "A" if k % 2 == 0 else "B")])
    for b in range(3):
        N(f"op{b}_01", "data", (f"op{b}_01", "Y"), [(f"OP{b}", "A")])
        N(f"op{b}_23", "data", (f"op{b}_23", "Y"), [(f"OP{b}", "B")])
    N("OP0", "data", ("OP0", "Y"), [("nOP0", "A"), ("alu_op0", "B"), ("is_swap", "B")])
    N("OP1", "data", ("OP1", "Y"), [("alu_op1", "B")])
    N("OP2", "data", ("OP2", "Y"), [("is_alu", "A"), ("is_jz", "A"), ("is_swap", "A")])
    N("is_alu", "data", ("is_alu", "Y"), [("alu_op0", "A"), ("alu_op1", "A")])
    # branch unit
    N("nA0", "branch", ("nA0", "Y"), [("Z", "A")])
    N("nA1", "branch", ("nA1", "Y"), [("Z", "B")])
    N("Z", "branch", ("Z", "Y"), [("take_br", "B")])
    N("nOP0", "branch", ("nOP0", "Y"), [("is_jz", "B")])
    N("is_jz", "branch", ("is_jz", "Y"), [("take_br", "A")])
    N("take_br", "branch", ("take_br", "Y"), [("inc_pc0", "A"), ("inc_pc1", "A")])
    N("inc_pc0", "branch", ("inc_pc0", "Y"), [("pc0_next", "A")])
    N("inc_pc1", "branch", ("inc_pc1", "Y"), [("pc1_next", "B")])
    # ALU
    N("alu_op0", "data", ("alu_op0", "Y"), [("is_clr", "B"), ("flip0", "B"), ("inc_carry", "A")])
    N("alu_op1", "data", ("alu_op1", "Y"), [("is_clr", "A"), ("flip0", "A"), ("flip1", "A")])
    N("is_clr", "data", ("is_clr", "Y"), [("not_clr", "A")])
    N("not_clr", "data", ("not_clr", "Y"), [("alu_A0", "B"), ("alu_A1", "B")])
    N("flip0", "data", ("flip0", "Y"), [("raw0", "B")])
    N("raw0", "data", ("raw0", "Y"), [("alu_A0", "A")])
    N("inc_carry", "data", ("inc_carry", "Y"), [("flip1", "B")])
    N("flip1", "data", ("flip1", "Y"), [("raw1", "B")])
    N("raw1", "data", ("raw1", "Y"), [("alu_A1", "A")])
    # swap
    N("is_swap", "ram", ("is_swap", "Y"), [(f"swap_delta{b}_{i}", "A") for b in range(banks) for i in (0, 1)])
    for b in range(banks):
        for i in (0, 1):
            N(f"diff{b}_{i}", "ram", (f"diff{b}_{i}", "Y"), [(f"swap_delta{b}_{i}", "B")])
    # A_next = alu_A xor swap_delta of bank 0 (extra banks are written from ACC the same way;
    # their deltas also feed A_next through the bank-0 path only, matching 2-bit ACC width)
    N("alu_A0", "data", ("alu_A0", "Y"), [("A0_next", "A")])
    N("alu_A1", "data", ("alu_A1", "Y"), [("A1_next", "A")])
    N("swap_delta0_0", "ram", ("swap_delta0_0", "Y"), [("A0_next", "B"), ("R0_next", "B")])
    N("swap_delta0_1", "ram", ("swap_delta0_1", "Y"), [("A1_next", "B"), ("R1_next", "B")])
    for b in range(1, banks):
        N(f"swap_delta{b}_0", "ram", (f"swap_delta{b}_0", "Y"), [(f"R{2*b}_next", "B")])
        N(f"swap_delta{b}_1", "ram", (f"swap_delta{b}_1", "Y"), [(f"R{2*b+1}_next", "B")])
    N("pc0_next", "branch", ("pc0_next", "Y"), [("PC0", "D_in")])
    N("pc1_next", "branch", ("pc1_next", "Y"), [("PC1", "D_in")])
    N("A0_next", "data", ("A0_next", "Y"), [("A0", "D_in")])
    N("A1_next", "data", ("A1_next", "Y"), [("A1", "D_in")])
    for b in range(banks):
        N(f"R{2*b}_next", "ram", (f"R{2*b}_next", "Y"), [(f"R{2*b}", "D_in")])
        N(f"R{2*b+1}_next", "ram", (f"R{2*b+1}_next", "Y"), [(f"R{2*b+1}", "D_in")])
    nets += _clock_nets(regs, 27, 36, "low", 16)
    d = Design(name=name, title=title, L_q=L, L_r=L, modules=mods, nets=nets,
                  clock_side=side, P_clk=9 * 2 * side, host_ports=["START"],
                  notes="Phase 5 M2 decision CPU netlist (branch unit, SWAP_RAM) with "
                        f"{banks} writable 2-bit RAM bank(s).")
    d.grid_pitch = pitch
    return d


def compact_stress():
    d = phase5_cpu(L=108, side=48, pitch=12, name="compact_stress",
                   title="Compact-Footprint Stress Test (Phase 5 CPU squeezed)", extra_banks=1)
    d.notes = ("Phase 5 branching + 2-bank RAM netlist on the tightest confirmed clean lattice "
               "(108x108x3, side-48 clock ring, slot pitch 12), smaller than the phase5_cpu footprint.")
    return d


BENCHMARKS = [phase4_cpu, phase5_cpu, compact_stress]
