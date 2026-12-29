# Paper 6: Autonomous 3D/4D Stored-Program Computing with Engineered Seam Junctions on 2-State Chiral Hexagonal Rule 30 / Rule 86 Lattices, and Automated Single-Writer Layout

**Author:** Jamie McGhee  
**Date:** 28 December 2026 (ACST)  
**Status:** Public Preprint (v1.1.2) — corrected version with errata  
**Repository / Archive Series:** Companion Extension to Published Paper 5 (*Universal Boolean Computing in Pure 2-State Chiral Hexagonal Rule 30 / Rule 86*)

---

## Errata (v1.1.2, 29 December 2026)

This version corrects the description of where the Phase 5 decision CPU does its computing, and changes the title to match. The published simulation code and the published data are unchanged. The new check is a separate script, `scripts/errata/bulk_swap_check.py`. The v1.1.1 errata below are kept as they were.

1. **Title.** Versions up to v1.1.1 were titled "Autonomous 3D/4D Stored-Program Computing and Automated Single-Writer Layout in Pure 2-State Chiral Hexagonal Rule 30 / Rule 86 Cellular Automata". Read on its own, "in Pure ... Rule 30 / Rule 86 Cellular Automata" suggests that the Rule 30 / Rule 86 dynamics do the computing. Item 2 shows that they do not. The title is now "Autonomous 3D/4D Stored-Program Computing with Engineered Seam Junctions on 2-State Chiral Hexagonal Rule 30 / Rule 86 Lattices, and Automated Single-Writer Layout".
2. **Where the Phase 5 CPU computes (Abstract, Section 6.2 and Section 6.3).** The Phase 5 decision CPU (`scripts/phase5/exp_m2_decision_cpu.py`) computes through the engineered `XOR`/`MAJ` seam-junction layer: `53,169` junction operations per tick (`37,161` background + `14,520` `XOR` + `1,488` `MAJ`), applied by the simulator. The only circuit primitive redesigned for this test is the single-MAJ latch (`add_single_maj_latch_gates`), which depends on Rule 30/86 transport; the bulk rule also affects the clock period. It hardcodes a hop from seam 0 to seam 1 or seam 5 through an undriven sector, and that hop relies on the Rule 30/86 transport inside the hex.
   - That latch was replaced by an equal-cost 12-`MAJ` latch that drives all 6 seams. `864` of the `1,488` `MAJ` rows change, and the link count goes from `47,100` to `47,532`. The background and `XOR` arrays, the ROM, the ports and the readout stay identical.
   - With the redesigned latch, each run was read on its own measured clock. Program A passes `8/8` cycles with a Rule 150 bulk (`P_clk = 600`, first read at `t = 850`), and `8/8` with an identity bulk, in which the bulk step leaves every cell unchanged and only the START port and the junctions change cells (`0` bulk cell changes over `2,545` ticks; `P_clk = 300`, first read at `t = 425`). In the identity run, the junction layer made `446,140` cell changes in total. Read on the Rule 150 schedule (`P_clk = 600`, first read at `t = 850`), the identity bulk passes `0/8` because of the clock mismatch. Rule 30/86 on the redesigned latch passes `0/8` (`P_clk = 420`, first read at `t = 595`). For comparison, Rule 30/86 with the original latch passes `8/8` (`P_clk = 540`).
   - An earlier check found that 11 alternative bulk configurations fail with the original table. Rule 150 is one of them, and it passes with the redesigned latch. The redesigned latch was not tested with the other ten.
   - So the computing is done by the junction layer. The Rule 30/86 bulk is not needed for the computation once the latch is redesigned; with the original table it provides the latch transport hop and affects the clock period. The redesigned latch is not neutral between rules: it works with Rule 150 and with the identity bulk, but not with Rule 30/86. This was tested on Program A only, at `W = 4` with all 6 seams driven.
   - The CPU results themselves (Programs A–D, and the repository verifier) are unaffected. What changes is the description of which part of the machine does the computing.
3. **Wording changes.** The Abstract sentence that described a "100% autonomous" CPU reached through "pure" Rule 30 / Rule 86 computing now says that the CPU's logic is performed by the engineered seam-junction layer on a 2-state Rule 30 / Rule 86 lattice, and that Program A also runs with a Rule 150 bulk or with no bulk update once the latch is redesigned. The matching sentences in Section 6.2 (the Banks (1971) and Toffoli & Margolus rows) and in Section 6.3, item 1, are corrected in the same way.
4. **Archive DOI.** The v1.1.0 version DOI (`10.5281/zenodo.25704675`) and the concept DOI (`10.5281/zenodo.25702957`) are unchanged. A new version DOI for v1.1.2 will be assigned by Zenodo when this version is archived.

To run the bulk-swap check: `python3 scripts/errata/bulk_swap_check.py`

---

## Errata (v1.1.1, 29 December 2026)

This version corrects the description of the Phase 1 update rule, reports a re-check of Phase 1 Test 1, fixes a version label, and adds one note on limit cycles. The published simulation code and the published data are unchanged. The re-check is a separate script, `scripts/phase1/recheck_single_snapshot.py`, and its output is in `data/phase1/errata_v1.1.1/`.

1. **Correction to the model description (Abstract and Section 2.1).** Version 1.1.0 said that every experiment uses a single synchronous snapshot read by the junction table, with zero write conflicts. That holds for Phases 2–5 and the automated layout engine, and for the Phase 1 memory latch (Test 2C) and polyhedral tests (Test 3B), which use their own single-snapshot code. It does not hold for the shared Phase 1 step (`step_stacked_ops`), which is used by Phase 1 Tests 1, 2A, 2B and 3A. That step applies the background junctions, then the specialised junctions, then the vertical vias one after another, and each junction reads the array as left by the junctions before it.
2. **Phase 1 Test 1 (3D vertical vias and 3D wire crossover).** In Test 1 some seam cells are written by two junctions: a `MAJ` sink and a vertical `XOR` via, and the via is applied later. The crossover circuit has 4 such cells (hexes 43 and 75, ring indices 0 and 287). The UP-via circuit has 2 (hex 83, indices 0 and 287) and the DOWN-via circuit has 2 (hex 19, indices 0 and 287). Along the published sequential run, 33,428 of the 81,600 steps give a different lattice from a true single-snapshot evaluation in which the later writer keeps the cell. The published Test 1 results were produced under the sequential update.
3. **Re-check of Test 1 under a single-snapshot, single-writer update.** All junctions read one snapshot taken after the Rule 30/86 step.
   - If the later writer in the published order (the vertical `XOR` via) keeps a double-written cell, Test 1 still passes: vias `16/16` and crossover `64/64`, with `0` back-propagation, `0` `z = 2` leak and bulk lock `1.00000`. The arrival times on the paths that use a via are 1 tick later: via arrivals `142–145` instead of `141–144`, and crossover wire B `533–536` instead of `532–535`. Wire A arrivals stay `191–194`.
   - If the earlier writer (the `MAJ` sink) keeps the cell instead, Test 1 fails: vias `8/16` and crossover `32/64`. Both via cases with input `1` fail (`0/4` each), and both crossover cases with `B = 1` fail (`0/16` each).
   - So the published PASS result for Test 1 still holds under a single-snapshot update only if the vertical via keeps the double-written cells, which is the writer that wins in the published sequential code. Under that rule the published arrival times on the via paths are 1 tick earlier than in the re-check. The result depends on which junction owns those cells.
4. **Unaffected results.** Phase 1 Tests 2A, 2B and 3A use the same sequential step, but no cell in them is written by more than one junction, and every step matches the single-snapshot update (checked on `6,160`, `32,000` and `14,400` step calls). Phases 2–5 and the layout engine use single-snapshot cores. The CPU results are unaffected.
5. **Version label.** The status line of the paper source said "Public Preprint (v1.0.0)", but the released version was v1.1.0. It now reads v1.1.1.
6. **Limit cycles (note).** An exact full-lattice limit cycle shows that the lattice returns to an earlier state. It shows stability, not correctness: in a check with all junction writes removed, the limit cycle still matched even though the CPU no longer computed correctly (`0/16` cycles). Correctness is shown by the separate comparison with the instruction-set reference.
7. **Archive DOI.** The v1.1.0 version DOI (`10.5281/zenodo.25704675`) and the concept DOI (`10.5281/zenodo.25702957`) are unchanged. A new version DOI for v1.1.1 will be assigned by Zenodo when this version is archived: [new version DOI to be assigned by Zenodo].

---

## Abstract

We extend 2-state `{0, 1}` chiral hexagonal Rule 30 / Rule 86 cellular-automaton (CA) computing from flat 2D combinational circuits (Paper 5) into three-dimensional and four-dimensional stacked hexagonal architectures, culminating in an **autonomous, programmable, decision-making 3D stored-program CPU** and an **automated 3D single-writer layout and routing engine**. The CPU's logic is performed by the engineered seam-junction layer on a 2-state Rule 30 / Rule 86 lattice, and, at `W = 4` with a redesigned latch that drives all 6 seams, Program A also runs with a Rule 150 bulk or with no bulk update at all, when read on each run's own clock (see the Errata, v1.1.2). All dynamic cells remain strictly binary (`uint8` in `{0, 1}`), evolving under parallel bulk Rule 30 / Rule 86 dynamics followed by a junction pass over one canonical compiled table of static local 3-arm `XOR`/`MAJ` seam junctions, with strict non-wrapping nearest-neighbour locality (`max_d = 1`, `max_dz = 1`). In Phases 2–5 and the layout engine this junction pass reads a single synchronous snapshot (`snap = nxt.copy()`), with zero write conflicts and zero intra-tick cascades; in Phase 1 Test 1 the junctions are applied one after another and 4 seam cells of the crossover circuit are written by two junctions (see the Errata). The lattice also has an untouched live `z = 2` bystander ceiling.

Across five verified experimental phases, we establish: (i) bidirectional 3D vertical vias, a `16x` more compact 3D wire crossover (`64/64` orthogonal-array pass; Phase 1 Test 1, sequential update, see the Errata), a multi-floor 3D full adder (`8/8`), a 4D hyper-stack 4-way crossing (`16/16`), and an exact algebraic obstruction proof for 5-fold pentagonal curvature defects (`32/32` frustrated); (ii) a pure-CA `W = 48 <-> W = 4` width bridge and `P = 2` Single-MAJ 3D memory latch driving a live 1-bit accumulator and 2-bit binary counter with zero host-side state copying; (iii) an autonomous internal pure-CA hexagonal ring clock (`P_clk = 216` ticks) with `100%` XY-perimeter host ports (`0` interior ports); (iv) an autonomous `50 x 50 x 3` programmable 2-bit Harvard Tiny CPU; and (v) an autonomous `88 x 88 x 3` (`557,568`-bit, `16,008`-gate, `47,100`-link) decision-making 3D CPU with conditional branching (`JZ_SKIP`), a Zero-Flag, native Rule 30/86 fixed-point ROM, and writable 2-bit 3D RAM (`SWAP_RAM`). Driven solely by a single 10-tick XY-perimeter `START` pulse (`port_drives == {}` for all `t >= 11`), the **bit-for-bit identical compiled hardware** (SHA-256 `7a81207a626be4cc...`) executes **four distinct programs** (Programs A–D) with `0` ISA errors, `0` `z = 2` bystander leakage, exact `557,568`-bit full-lattice limit-cycle recurrence (`P = 3,780`, `8,640`, `2,160`, and `8,640` ticks), and `4/4` targeted causal ablations. Finally, we present an offline PathFinder-style 3D layout and routing engine that automatically routes all three CPU benchmarks (`66 x 66 x 3`, `120 x 120 x 3`, and compact `108 x 108 x 3`) as strict single-writer directed trees (`12/12` clock/reset trees compiled and verified via combined-tree 2-state CA simulation with `0` `z = 2` leak every tick, `10/10` + `11/11` adversarial verifier fault-injection catches). We explicitly classify this architecture as a **spatially non-uniform (site-compiled) pure-2-state CA** rather than a homogeneous single-rule CA, and compare it honestly against prior art in universal cellular automata and FPGA routing.

---

## Plain-English Overview

Imagine a three-storey hexagonal honeycomb where every tiny cell can hold only a `0` or a `1`, and every cell can only talk to its immediate next-door neighbours—never across the room, never wrapping around the edges, and never getting help from an outside computer once it starts.

In earlier work (Paper 5), we showed that engineered seam junctions coupled to Rule 30 and Rule 86 rings on a flat 2D honeycomb make clean logic gates. Here, we stack those honeycombs into three floors (`z = 0`, `z = 1`, and a strictly untouched top guard floor `z = 2`) and build a complete, self-running 3D computer from the ground up:

1. **Vertical lifts and bridges (Phases 1–2):** Signals ride up and down between floors so wires cross without colliding, and two-floor feedback loops hold memory bits solidly with zero outside copying.
2. **Self-running heartbeat (Phase 3):** A large hexagonal ring around the outside acts like an internal pendulum clock, firing timing pulses on its own after a single push of a `START` button on the outer rim.
3. **Autonomous stored-program CPU with decisions and RAM (Phases 4–5):** Inside an `88 x 88 x 3` lattice (`557,568` binary cells), the machine fetches instructions stored inside the cellular automaton itself, does arithmetic, makes `if-zero` branching decisions (`JZ_SKIP`), and reads and writes 2-bit 3D RAM (`SWAP_RAM`). Changing only 12 frozen program cells at `t = 0`—without changing a single wire or gate—runs **four completely different programs** cleanly to exact repeating cycles, with zero stray bits ever touching the `z = 2` ceiling.
4. **Automated 3D circuit wiring (Layout Engine):** Because wiring an `88 x 88 x 3` 3D hex CPU by hand is slow and congested, we built an offline automated 3D router that lays out the clock and data tracks as strict one-way branching trees (so two branches never collide on the same cell) and proves every clock tree in live 2-state simulation.

Just as importantly, we are completely upfront about what this **is** and **is not**: every cell is strictly binary `{0, 1}` and strictly local, but the wiring pattern of Rule 30/86 tiles and seam junctions is fixed ahead of time (a *non-uniform* or *compiled* cellular automaton, closer in spirit to a local binary FPGA fabric than to a single-rule uniform universe like Conway's Game of Life).

---

## 1. Introduction & Context

Published Paper 5 (*Universal Boolean Computing in Pure 2-State Chiral Hexagonal Rule 30 / Rule 86*) established that engineered seam junctions coupled to hexagonal rings of elementary Rule 30 and its mirror-symmetric chiral partner Rule 86 yield deterministic, phase-robust Boolean combinational primitives (`NOT`, `NOR`, `AND`, `FANOUT`, and planar 3-XOR crossovers) using strictly binary `{0, 1}` states. However, flat 2D circuits face four fundamental bottlenecks when scaling to full sequential computation:

1. **Planar crossing overhead:** A 2D planar 3-XOR crossover requires a `>= 32 x 32` footprint and tight phase alignment.
2. **State retention without host assistance:** Combinational gates have no native memory; sequential computing requires closed-loop latches that hold and reset cleanly without trapping chaotic Rule 30 pockets.
3. **Host-driven clocking and interior ports:** Driving interior cells from an external host violates physical locality and blurs the boundary between the cellular automaton and the simulator.
4. **Manual 3D routing congestion:** Hand-routing tens of thousands of nearest-neighbour links across `z = 0` and `z = 1` becomes brittle as conditional branching and writable RAM are added.

Paper 6 unifies five audited research phases (Phases 1–5) and a clean-room audited automated 3D layout and routing engine that resolve these four bottlenecks end to end under strict, programmatically enforced physical invariants.

---

## 2. Hard-Mode Architectural Model & Formal Invariants

Every experiment across Phases 1–5 and the automated layout engine operates on a 3D stacked axial hexagonal lattice `(q, r, z)` with `0 <= q < L_q`, `0 <= r < L_r`, and `z in {0, 1, 2}` (extended to `z = 3` in the Phase 1 full adder and to `(q, r, z, w)` in the Phase 1 4D crossing test). Each hexagonal tile `h` is a 1D periodic ring of `N = 6W` binary cells (`W = 48, N = 288` for Paper 5-compatible lanes; `W = 4, N = 24` for compact sequential latches and CPUs).

### 2.1 Pure 2-State Single-Snapshot Parallel Dynamics

At every discrete tick `t -> t + 1`, the entire lattice advances in two strictly synchronous sub-steps:

1. **Bulk Chiral Elementary CA Update (`g -> nxt`):** Every hex tile updates its `N` binary cells in parallel under its static assigned chirality:
   - **Rule 30 (eastbound):** `s_i(t+1) = s_{i-1}(t) XOR (s_i(t) OR s_{i+1}(t))`
   - **Rule 86 (westbound mirror):** `s_i(t+1) = s_{i+1}(t) XOR (s_i(t) OR s_{i-1}(t))`
2. **Single-Snapshot Synchronous Seam-Junction Pass:** A single frozen snapshot `snap = nxt.copy()` is read simultaneously by **one canonical compiled table** of static local 3-arm `XOR` and `MAJ` seam junctions (plus background Y-junctions on unused tiles). No junction reads a value written earlier in the same tick (**zero intra-tick cascades**), and every target cell has at most one writer (**zero write conflicts**). This single-snapshot, single-writer description applies to Phases 2–5 and the automated layout engine. In Phase 1, the shared step used by Tests 1, 2A, 2B and 3A (`step_stacked_ops`) instead applies the background junctions, then the specialised junctions, then the vertical vias one after another. In Phase 1 Test 1, 4 seam cells of the crossover circuit (and 2 in each via circuit) are each written by two junctions, a `MAJ` sink and a later vertical `XOR` via. Test 1 was re-checked under a single-snapshot update; see the Errata, items 1–4.

### 2.2 Six Non-Negotiable Physical Invariants

Every milestone in Phases 3–5 and the automated router is audited programmatically against six hard invariants:

| # | Invariant | Programmatic Enforcement |
| :---: | :--- | :--- |
| **1** | **Pure 2-state binary state space** | Every cell is `uint8` in `{0, 1}` (`assert_binary`); zero extra states, zero analog weights. |
| **2** | **Single-snapshot compiled gate table** | One canonical compiled table per experiment reads `snap = nxt.copy()`; zero intra-tick cascades, zero write conflicts. True for Phases 2–5, the layout engine and Phase 1 Tests 2C and 3B; not for the shared Phase 1 step used by Tests 1, 2A, 2B and 3A (see the Errata, item 1). |
| **3** | **Strict non-wrapping nearest-neighbour locality** | Every inter-hex link satisfies exact 3D axial distance `max_d = 1` and `max_dz = 1` with `0` torus wraps and `0` locality violations. |
| **4** | **Zero interior host-driven ports** | `100%` of host ports lie on the XY outer perimeter (`q in {0, L_q - 1}` or `r in {0, L_r - 1}`); autonomous CPU runs use `1/1` `START` port pulsed for `t = 0..10` and `port_drives == {}` strictly for all `t >= 11`. |
| **5** | **Native pure-CA ROM & writable 3D RAM** | Program ROM bits reside natively as period-1 fixed points of pure Rule 30 / Rule 86 (`c = 010101...` for `0`, `~c = 101010...` for `1`; `0` drift, never host-driven); RAM resides in live 3D latches. |
| **6** | **Live untouched bystander floor & sponges** | Floor `z = 2` and unused `z = 0, 1` sponges run live bulk Rule 30/86 + background junctions every tick with `0` leaked bits. |

---

## 3. Phases 1–3: 3D/4D Building Blocks, Live Sequential Memory & Autonomous Clock

Before constructing a stored-program CPU, Phases 1–3 systematically built and verified the 3D interconnect, memory, and timing primitives.

### 3.1 Phase 1 — 3D Vias, Crossovers, Full Adder, 4D Crossing & Polyhedral Obstruction

Phase 1 extended Paper 5's flat 2D circuits into 3D stacked floors, a 4D hyper-stack, and curved polyhedral patches while enforcing `max_d = 1, max_dz <= 1, max_dw <= 1`:

| Sub-Study | Geometry / Scale | Verified Outcome | Key Quantitative Metrics |
| :--- | :--- | :---: | :--- |
| **Test 1A — 3D Vertical Vias** | `z = 0 <-> z = 1` (`W = 48`) | **PASS** | Bidirectional UP & DOWN: `4/4` for `0`, `4/4` for `1`, `0` errors, `arr = 141–144` ticks (sequential Phase 1 update; under a single-snapshot update the PASS holds only if the via keeps the double-written cells, and the arrivals are `142–145`; see the Errata, item 3), `z = 2` leak = `0`. |
| **Test 1B — 3D Wire Crossover** | `8 x 8 x 3` (`W = 48`) | **PASS** | `4/4` truth table across `16` `OA(16,4,4,2)` phases = **`64/64` PASS** (sequential Phase 1 update; re-checked under a single-snapshot update, see Errata item 3), `0` errors, **`16x` smaller 2D footprint** than planar `>= 32 x 32` 3-XOR crossover. |
| **Test 2A — 3D Combinational Primitives** | `6x6x3` to `8x8x4` | **PASS** | `3D_NOT` (`2/2`), `3D_NOR` (`4/4`), `3D_FANOUT` (`2/2`), `3D_AND` (`4/4`), `3D_CROSSOVER` (`64/64`); `0` leak. |
| **Test 2B — Multi-Floor 3D Full Adder** | `14 x 14 x 4` (`9` NOR, `6` stages) | **PASS** | Exhaustive **`8/8`** `(A, B, Cin) -> (Sum, Cout)`, `173` active hexes, `1,020` local links (`max_d = 1, max_dz = 1`), `T = 4,000`, `0` errors, `z = 3` leak = `0`. |
| **Test 2C — 3D Feedback Memory Latch** | `4 x 4 x 3` (`W = 4`) | **PASS** | Exact `0` fixed point + exact `P = 71` limit cycle (`t_enter = 58`, SHA-256 `f9c921449ee3a6d1`, `10 x P = 710` ticks); `0/71` SET kills; `0/71` RESET failures (`<= 17` ticks); `0` leak. |
| **Test 2C (Ctrl) — `W = 48` Loop Control** | `4`-hex `W = 48` | **PARTIAL** | Holds `1` for `>= 2,000` ticks, but wide `W = 48` sectors trap chaotic pockets (`102` residual bits after 150-tick reset). |
| **Test 3A — 4D Hyper-Stack Crossing** | `8 x 8 x 3 x 2` (`W = 48`) | **PASS** | Exhaustive **`16/16` (`2^4`)** simultaneous 4-way crossing at column `(3, 3)`, `max_d = max_dz = max_dw = 1`, `0` errors, `0` leak across `128` bystander hexes. |
| **Test 3B — 6-Fold vs 5-Fold Polyhedra** | Flat `K = 0` vs `K = +pi/3` | **PASS / KILLED** | Flat 6-fold: `4/4` pinning, `8/8` `180 deg` traversal. Curved 5-fold: **exact algebraic obstruction**—`32/32` `{30, 86}^5` chirality assignments have `>= 1` frustrated seam (`5 mod 2 = 1`); symmetric `30|30` and `86|86` seams annihilate the breather (`0/240` bits). Bypass via degree-6 collar succeeds (`8/8`, `+2` hops), while closed encircling loops incur `+60 deg` holonomy. |

![Phase 1 3D Vertical Vias and 3D Wire Crossover](figures/fig1_phase1_3d_via_crossover.png)
*Figure 1: Phase 1 verified bidirectional 3D vertical vias (`z = 0 <-> z = 1`) and `8 x 8 x 3` true 3D wire crossover achieving `64/64` orthogonal-array pass with a `16x` 2D area reduction over planar 3-XOR crossings. These Test 1 results were produced by the sequential Phase 1 update; see the Errata, items 2–3.*

![Phase 1 4D Hyper-Stack 4-Way Crossing and Polyhedral Shells](figures/fig2_phase1_4d_polyhedral.png)
*Figure 2: Phase 1 exhaustive `16/16` 4D hyper-stack 4-way crossing (`8 x 8 x 3 x 2`) and exact algebraic frustration proof contrasting flat 6-fold (`K = 0`) vs curved 5-fold (`K = +pi/3`) polyhedral shells.*

### 3.2 Phase 2 — Width-Converter Bridge, `P = 2` Latch, Live Accumulator & 2-Bit Counter

Phase 2 resolved the Phase 1 `W = 48` trapped-pocket limitation by replacing XOR vertical vias in the `W = 4` (`N = 24`) 3D latch with unnested **Single-MAJ vertical vias**:

- **Exact `P = 2` Single-MAJ 3D Latch & `W = 48 <-> W = 4` Pure-CA Bridge (M1, PASS):** The `W = 4` Single-MAJ 3D latch settles onto an exact **period-2 limit cycle** (SHA-256 `e970ac821a02b929`) whose seam outputs are `100%` solid, phase-independent digital levels (`2/2, max_gap = 0`), with `2/2` UP and `2/2` DOWN via ablations collapsing cleanly to `0` bits. Coupled via a compiled `37`-gate / `77`-link pure-CA `W = 48 <-> W = 4` bridge on a `4 x 4 x 3` torus, standard `W = 48` logic lanes pass `7/7` transition/stress tests (`<= 92` ticks reset to exact `0` bits, `0` leak). (By contrast, direct `W = 48` latches remained `PARTIAL`, clearing only `34/50` and `41/50` phases due to interior chaotic pockets.)
- **Live 3D 1-Bit Accumulator (M2, PASS):** On a `7 x 7 x 3` (`147`-hex, `W = 4`) lattice (`100` local links = `95` horiz + `5` z-vias), a 3D Half Adder drives a Master-Slave pair of `P = 2` latches through `4/4` exhaustive transitions and an `8`-cycle continuous accumulation trace (`1,056` ticks, `0` host-side state copying, `0` errors, `3/3` causal ablations verified, `0` leak).
- **Live 2-Bit 3D Binary Counter (M3, PASS):** On a `10 x 8 x 3` (`240`-hex, `W = 4`) lattice (`250` local links = `237` horiz + `13` z-vias), two accumulator slices linked by a 3D carry repeater execute `10` consecutive count cycles (`00 -> 01 -> 10 -> 11 -> 00` x2.5) plus `2` `HOLD` cycles in `1,860` ticks (`0` host copying, `0` errors, `2/2` ablations, `0` leak).

### 3.3 Phase 3 — Edge-Only Perimeter Ports & Autonomous Pure-CA Hexagonal Clock

Phase 2 still injected clock/enable signals at interior hexes (`4/7` interior in M2; `11/15` interior in M3). Phase 3 eliminated every interior host port and replaced the external host clock with an internal pure-CA oscillator:

| Milestone | Lattice (`W = 4`) | Gates / Links (`horiz + z-via`) | Host Ports (Perim / Int) | Verified Result | Ablations | Verdict |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: |
| **M1 — Edge-Only 2-Bit Counter** | `12 x 8 x 3` (`288` hex) | `288` / `754` (`711 + 43`) | `10 / 0` | `10` Count + `2` HOLD cycles (`2,160` ticks, `0` err, `0` leak) | `3/3` PASS | **PASS** |
| **M2 — Autonomous Pure-CA Clock** | `38 x 38 x 3` (`4,332` hex) | `2,544` / `7,344` (`5,910 + 1,434`) | `1 / 0` | Exact `P_clk = 216` ticks (`11+` cycles, `0` phase overlap, `0` leak) | `1/1` PASS | **PASS** |
| **M3 — Autonomous 2-Bit Counter** | `38 x 38 x 3` (`4,332` hex) | `3,432` / `9,898` (`8,217 + 1,681`) | `1 / 0` | `10/10` autonomous count cycles (`2,440` ticks, `0` err, `0` leak) | `3/3` PASS | **PASS** |

![Phase 3 Autonomous 2-Bit 3D Counter with Internal Hexagonal Clock](figures/fig3_phase3_auto_counter.png)
*Figure 3: Phase 3 100% autonomous 2-bit 3D counter (`38 x 38 x 3`, `1/1` XY-perimeter `START` port) driven by an internal hexagonal ring clock built from the lattice and its seam junctions (`P_clk = 216` ticks) with `0` errors and `0` `z = 2` leakage.*

---

## 4. Phases 4–5: Autonomous Programmable 3D/4D Stored-Program CPU

### 4.1 Phase 4 — Autonomous 2-Bit Harvard Tiny CPU (`50 x 50 x 3`)

Phase 4 embedded a 4-slot native pure-CA Program ROM (`4 x 2` bits stored as Rule 30 period-1 fixed-point hexes `c` and `~c`), a 9-gate 2-bit ALU (`NOP`, `INC`, `INV`, `CLR`), and Master-Slave `PC` + `ACC` registers inside an autonomous hexagonal clock courtyard:

- **M1 (2-Bit ALU + ACC, `22 x 18 x 3`):** `1,248` gates / `3,676` links (`3,270` horiz + `406` z-vias), `6/0` perimeter ports; passes `16/16` exhaustive `(OP, ACC)` states and `20/20` live cycles with `0` leak.
- **M2 (Autonomous Tiny CPU, `50 x 50 x 3`, `7,500` hexes):** `7,158` gates / `20,906` links (`18,198` horiz + `2,708` z-vias), `1/0` perimeter `START` port at `(22, 0, 1)` (`port_drives == {}` for `t >= 11`). On **bit-for-bit identical compiled hardware**, Program A passes `12/12` cycles (exact full-lattice period `P_cpu = 2,592` ticks) and Program B passes `12/12` cycles (`P_cpu = 1,296` ticks), with `0` ROM drift and `0` `z = 2` leak.
- **M3 (Causal Ablations):** `4/4` structural cuts causally diverge as predicted (`8/8`, `6/8`, `6/8`, and `3/8` errors vs intact baseline) with `0` `z = 2` leak.

![Phase 4 Autonomous 2-Bit 3D Tiny CPU](figures/fig4_phase4_tiny_cpu.png)
*Figure 4: Phase 4 autonomous `50 x 50 x 3` Harvard Tiny CPU executing two distinct native-ROM programs on bit-for-bit identical compiled hardware from a single XY-perimeter `START` pulse.*

### 4.2 Phase 5 — Autonomous Decision-Making 3D CPU with Conditional Branching & Writable 3D RAM (`88 x 88 x 3`)

Phase 5 upgrades the fixed-sequence Harvard machine into a **decision-making 3D CPU** supporting **data-dependent conditional branching (`JZ_SKIP`)**, a **Zero-Flag (`Z`)**, and **writable 2-bit 3D RAM (`SWAP_RAM`)**, using a 6-instruction 3-bit ISA over `PC = (PC1, PC0)`, `ACC = (A1, A0)`, and `RAM = (R1, R0)`:

| Opcode (`OP2 OP1 OP0`) | Mnemonic | Exact Architectural State Transition |
| :---: | :--- | :--- |
| `000` | `NOP` | `ACC <- ACC`, `RAM <- RAM`, `PC <- (PC + 1) mod 4` |
| `001` | `INC` | `ACC <- (ACC + 1) mod 4`, `RAM <- RAM`, `PC <- (PC + 1) mod 4` |
| `010` | `INV` | `ACC <- ~ACC`, `RAM <- RAM`, `PC <- (PC + 1) mod 4` |
| `011` | `CLR` | `ACC <- 00`, `RAM <- RAM`, `PC <- (PC + 1) mod 4` |
| `100` | `JZ_SKIP` | `Z = (~A0) & (~A1)`; if `Z = 1` (`ACC == 00`): `PC <- (PC + 2) mod 4` (**TAKEN**); else `PC <- (PC + 1) mod 4` (**NOT-TAKEN**); `ACC`, `RAM` hold |
| `101` | `SWAP_RAM` | `ACC <-> RAM` atomic 2-bit exchange via Master-Slave `P = 2` 3D latches; `PC <- (PC + 1) mod 4` |

**Exact Algebraic Gate Equations (Proved over `{0, 1}`):**
- **Zero-Flag & Conditional Branch:** `Z = (~A0) & (~A1)`, `is_jz = OP2 & (~OP0)`, `take_br = is_jz & Z`, `PC0_next = PC0 XOR (~take_br)`, `PC1_next = PC1 XOR (take_br OR PC0)`.
- **Gated 2-Bit ALU (`is_alu = ~OP2`):** `alu_op0 = is_alu & OP0`, `alu_op1 = is_alu & OP1`, `is_clr = alu_op1 & alu_op0`, `not_clr = ~is_clr`, `flip0 = alu_op1 XOR alu_op0`, `alu_A0 = (A0 XOR flip0) & not_clr`, `inc_carry = alu_op0 & A0`, `flip1 = alu_op1 XOR inc_carry`, `alu_A1 = (A1 XOR flip1) & not_clr`.
- **Atomic 2-Bit `SWAP_RAM`:** `is_swap = OP2 & OP0`, `diff_i = A_i XOR R_i`, `swap_delta_i = is_swap & diff_i`, `A_i_next = alu_A_i XOR swap_delta_i`, `R_i_next = R_i XOR swap_delta_i` for `i in {0, 1}`.

#### Phase 5 Hardware Architecture & Clock Specification
- **M1 Unit Verification (`34 x 28 x 3`, `2,856` hexes):** `5,418` gates / `16,050` links (`14,436` horiz + `1,614` z-vias), `7/7` XY-perimeter ports (`0` interior), SHA-256 `1342447ae599bd23...`. Passes `24/24` live cycles (`24,680` ticks), `8/8` `JZ_SKIP` transitions, and `8` distinct `SWAP_RAM` exchanges with `0` errors and `0` leak.
- **M2 Autonomous CPU Lattice:** `88 x 88 x 3` (`H = 23,232` hexes, `W = 4`, **`557,568` binary cells total**), **`16,008` gates**, **`47,100` links** (`41,442` horizontal + `5,658` vertical z-vias), `max_d = 1`, `max_dz = 1`, `0` violations, `0` write conflicts, `10/10` zero-overlap disjointness across gate targets, background junctions, ROM, `~c`, ports, sponges, and `z = 2`.
- **Autonomous Hexagonal Clock Ring:** 6-fold symmetric outer ring (`side = 30`, **`180` ring hexes**, `K = 60` stages, exact period **`P_clk = 540` ticks**). Four phase taps `PHASE_TAPS = (28, 37, 50, 1)` (stage spacings `9, 13, 11, 27`) generate `PHI1`, `ENM`, `PHI2`, and `ENS`, with **2-stage OR pulse widening** (`[37, 38]` for `ENM` and `[1, 2]` for `ENS`) plus local tap inversion so active-low enables do not shrink over long wires, and deskewed `PHI1` hop depths (`[30, 60, 42, 42, 60, 60]`).
- **Single-Shot Perimeter Autonomy:** `1/1` XY-perimeter `START` port at `(40, 0, 1)` (`0` interior ports): drives `1` for `t = 0..9`, falling edge `0` at `t = 10`, and `port_drives == {}` strictly for all `t >= 11` (`0` post-`t=10` drift).

#### Four Distinct Programs on Bit-for-Bit Identical Compiled Hardware

All four programs below—Programs A and B from the primary verification suite and Programs C and D from independent clean-room adversarial testing—executed on the **exact, bit-for-bit identical compiled M2 hardware** (compiled gate table SHA-256 `7a81207a626be4ccb217492cd744390fd180305401ee5e51c678795d1b9022b2`), modifying **only the 12 native Rule 30/86 ROM fixed-point cells at `t = 0`**:

| Program | 4-Slot Native ROM Program | ROM Init SHA-256 (prefix) | Autonomous Cycles (Ticks) | ISA Errors | `JZ_SKIP` (Taken / Not-Taken) | `SWAP_RAM` (Total / Nonzero) | Exact `557,568`-Bit Limit Cycle (stability, not correctness) | Leak / Drift (`z2/sp/ROM/~c`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: |
| **Program A** | `[INC, INC, JZ_SKIP, NOP]` | `7e5e5ed3cef36a91` | `16` (`8,890`) | `0` | `2 / 2` | `0 / 0` | `6/6` exact, **`P = 3,780`t** (`7 x 540`, `d6269128b190019c`) | `0 / 0 / 0 / 0` |
| **Program B** | `[INC, SWAP_RAM, JZ_SKIP, INV]` | `140063c68e22f1dc` | `24` (`13,210`) | `0` | `1 / 5` | `6 / 3` | `5/5` exact, **`P = 8,640`t** (`16 x 540`, `06acacd661911f5b`) | `0 / 0 / 0 / 0` |
| **Program C** | `[INV, SWAP_RAM, JZ_SKIP, CLR]` | `1088c2b1bbdae382` | `16` (`8,890`) | `0` | `1 / 3` | `4 / 1` (`11<->00`) | `9/9` exact, **`P = 2,160`t** (`4 x 540`, `4381a70c4f2b0798`) | `0 / 0 / 0 / 0` |
| **Program D** | `[JZ_SKIP, INV, SWAP_RAM, INC]` | `cb4af3e2c866020c` | `22` (`12,130`) | `0` | `1 / 5` | `6 / 3` | `3/3` exact, **`P = 8,640`t** (`16 x 540`, `8c9443f3ac91fd58`) | `0 / 0 / 0 / 0` |

![Phase 5 Autonomous Decision-Making 3D CPU](figures/fig5_phase5_decision_cpu.png)
*Figure 5: Phase 5 autonomous `88 x 88 x 3` (`557,568`-bit) decision-making 3D CPU showing Program A and Program B execution traces, conditional `JZ_SKIP` branch decisions, atomic `SWAP_RAM` exchanges, and exact full-lattice limit cycles.*

#### Phase 5 Milestone 3 — Causal Ablation Suite (`4/4` PASS)

Every ablation preserves `max_d = 1, max_dz = 1`, `0` violations/conflicts, `1/1` perimeter `START` port, and `0` `z = 2` leak across `10` autonomous cycles:

| Ablation | Program | Gates / Links | Compiled SHA-256 (prefix) | Observed Causal Divergence vs Intact Baseline | `z = 2` Leak | Verdict |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: |
| `cut_clock_ring` | Prog A | `16,008` / `47,100` | `a08230c8045653cd` | Single `START` wave executes once then ring dies; CPU freezes at `PC=01, ACC=01, RAM=00` (`0` transitions Cycles 2–10). | `0` | **PASS** |
| `cut_branch_zero_wire` | Prog A | `15,942` / `46,902` | `8abef5f3fab39602` | Cycles 1–6 match baseline; Cycle 7 `JZ_SKIP` (`ACC=00`) degrades from `PC=00` (`+2`) to `PC=11` (`+1`). | `0` | **PASS** |
| `cut_ram_up_via` | Prog B | `16,008` / `47,100` | `91013d435f31f0b9` | Upward 3D retention vias cut in `R0` & `R1`; `RAM` stays `00` on `10/10` cycles (Cycle 2 `RAM=00` vs baseline `01`). | `0` | **PASS** |
| `cut_rom_to_alu` | Prog A | `15,978` / `47,010` | `a548050468169f01` | ROM opcode feeds to ALU cut; `ACC` stays `00` on `10/10` cycles while `PC` continues advancing (`9` transitions). | `0` | **PASS** |

![Phase 5 Causal Ablation Suite](figures/fig6_phase5_ablations.png)
*Figure 6: Phase 5 `4/4` targeted causal ablation suite confirming that the autonomous clock ring, conditional zero-branch wire, 3D RAM retention vias, and native ROM-to-ALU feeds are each strictly causal for CPU execution.*

---

## 5. Automated 3D Circuit Layout & Routing Engine

Manual routing of the `88 x 88 x 3` Phase 5 CPU highlighted two structural challenges for scaling to larger designs: (i) congested routing corridors on `z = 0, 1`, and (ii) pulse shrinkage on long active-high lines. To automate placement, routing, and verification while preserving every hard invariant, we built a strictly offline **3D Chiral Hex Circuit Layout & Routing Engine** (`src/hex_layout_engine.py`, `src/verify_layout.py`, and `ChiralHex_Layout_Viewer.html`).

### 5.1 Negotiated-Congestion 3D A* Routing & Single-Writer Tree Legality

1. **Multi-Layer 3D A* + PathFinder Rip-Up-and-Reroute:** Modules (registers, combinational logic, ROM, and the autonomous clock ring) are placed on a slot grid on `z = 0, 1` while keeping `z = 2` strictly untouched and host ports on the XY perimeter. Multi-layer 3D A* routing enforces `max_d = 1`, `max_dz = 1`, and zero torus wraps. Shared-site and planar pin-halo conflicts are resolved iteratively via PathFinder-style negotiated congestion (McMurchie & Ebeling, 1995) until zero conflicts remain.
2. **Single-Writer Directed Tree Invariant (Key Adversarial Discovery):** An earlier deskew prototype attempted to match arrival times by independently padding each sink's path. Independent clean-room auditing revealed that independent per-sink detours created hidden **intra-net write conflicts** (multiple branches of the same net writing into the same cell), which cannot compile into a legal single-snapshot CA gate table.
3. **Honest Tree Skew + Pulse-Width Absorption:** The audited engine enforces **strict single-writer directed trees** across every net (every cell has at most one predecessor, zero bidirectional edges, zero cycles). Short sinks may only lengthen along private unoccupied leaf tails. Where free space cannot eliminate hop skew, the legal single-writer tree is preserved and the source pulse width is widened to `pulse_ticks = max(skew + 10, 4 * skew + 40)` (with `ENM`/`ENS` transported active-low to prevent pulse erosion), guaranteeing simultaneous overlap across all sinks without breaking single-writer legality.

### 5.2 Audited Benchmark Results & Combined-Tree 2-State CA Verification

All three benchmarks routed cleanly (`3/3`, `0` violations) and were verified by compiling every combined clock/reset tree (`12/12` trees across `PHI1`, `PHI2`, `ENM`, `ENS`) through `ca.compile_gates()` and running full 2-state Rule 30 / Rule 86 single-snapshot simulation checking `z = 2` on **every** tick:

| Benchmark | Footprint | Clock Side / Pitch | Active Sites | Wire Steps | Via Steps | Max Clock Tree Skew (hops) | Min Pulse Margin | Violations | `z = 2` Leak (every tick) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `phase4_cpu` | `66 x 66 x 3` | `25 / 6` | `2,712` | `3,190` | `237` | `112` | `13` | `0` | `0` |
| `phase5_cpu` | `120 x 120 x 3` | `48 / 12` | `11,288` | `14,371` | `970` | `198` | `7` | `0` | `0` |
| `compact_stress` | `108 x 108 x 3` | `48 / 12` | `11,282` | `14,365` | `970` | `198` | `11` | `0` | `0` |

Notably, `compact_stress` routes the full Phase 5 branching + 2-bank RAM netlist inside `108 x 108 x 3`—a **`19%` footprint area reduction** relative to `120 x 120 x 3`—with virtually identical wire count (`14,365` vs `14,371`) and identical simultaneous overlap margins.

| Benchmark | Net | Sinks | Honest Tree Skew (hops) | Arrival Spread (ticks) | `pulse_ticks` | Simultaneous Overlap (ticks) | Compiled (`ca.compile_gates`) | `z = 2` Leak |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `phase4_cpu` | `PHI1` / `PHI2` | `4 / 4` | `37 / 65` | `74 / 130` | `188 / 300` | **`49 / 129`** | yes / yes | `0 / 0` |
| `phase4_cpu` | `ENM` / `ENS` | `4 / 4` | `104 / 112` | `174 / 185` | `456 / 488` | **`315 / 324`** | yes / yes | `0 / 0` |
| `phase5_cpu` | `PHI1` / `PHI2` | `8 / 8` | `184 / 198` | `366 / 394` | `776 / 832` | **`320 / 339`** | yes / yes | `0 / 0` |
| `phase5_cpu` | `ENM` / `ENS` | `8 / 8` | `111 / 123` | `185 / 205` | `484 / 532` | **`347 / 364`** | yes / yes | `0 / 0` |
| `compact_stress` | `PHI1` / `PHI2` | `8 / 8` | `184 / 198` | `366 / 394` | `776 / 832` | **`320 / 339`** | yes / yes | `0 / 0` |
| `compact_stress` | `ENM` / `ENS` | `8 / 8` | `111 / 123` | `185 / 205` | `484 / 532` | **`347 / 364`** | yes / yes | `0 / 0` |

In addition, all three single-sink `START` trees compiled and verified cleanly (overlaps `21`, `15`, and `19` ticks; `0` `z = 2` leak), and isolated sink-path re-simulation checked all `17` (`phase4_cpu`) and `33` (`phase5_cpu`, `compact_stress`) clock/reset paths with no sink cap.

### 5.3 Adversarial Verifier Fault-Injection & Offline Interactive Viewer

- **Verifier Hardening:** `src/verify_layout.py` passed `10/10` built-in fault-injection checks AND `11/11` independent adversarial bypasses (covering step distance `> 1`, `|dz| > 1`, torus wrap-around, non-hex diagonal, interior host port, `z = 2` touch, planar pin-halo collision, inter-net write conflict, intra-net multi-parent conflict, bidirectional edge, 3-node cycle, truncated sink endpoint, missing sink, out-of-bounds wire, and pulse-width failure).
- **Offline Interactive Viewer (`ChiralHex_Layout_Viewer.html`, `427,377` B):** Single self-contained offline HTML file with zero external URLs/CDNs/network calls, translucent empty `z = 1, 2` hexes in default stacked `z = 0/1/2` mode, CSS-scaled hover inspection, and `12/12` headless browser checks passing with `0` console or page errors.

![Automated 3D Layout Engine Benchmark Summary](figures/fig7_layout_benchmark_summary.png)
*Figure 7: Automated 3D Circuit Layout & Routing Engine benchmark summary comparing `phase4_cpu` (`66 x 66 x 3`), `phase5_cpu` (`120 x 120 x 3`), and `compact_stress` (`108 x 108 x 3`), honest single-writer clock-tree skews, and combined-tree 2-state CA overlap margins.*

![Offline Interactive 3D Chiral Hex Layout Viewer](figures/fig8_layout_viewer_default.png)
*Figure 8: Offline `ChiralHex_Layout_Viewer.html` default stacked `z = 0/1/2` view showing translucent empty upper floors, gold clock/reset trees, blue data/branch/RAM traces, and live invariant status badges.*

---

## 6. Literature & Prior-Art Comparison

To position Paper 6 honestly within the established cellular-automata and hardware-routing literature, we compare our architecture against five bodies of verified prior art.

### 6.1 Crucial Taxonomic Distinction: Homogeneous vs Non-Uniform (Site-Compiled) CA

Classical universality proofs—von Neumann's 29-state 2D CA (von Neumann, 1966), Codd's 8-state CA (Codd, 1968), Banks's 2-state 5-neighbour 2D CA (Banks, 1971), Cook's proof of 1D Rule 110 universality (Cook, 2004), and Rendell's universal Turing machine in Conway's Game of Life (Rendell, 2015)—operate in **spatially homogeneous (uniform)** cellular automata: every cell executes the exact same local transition function, and the entire computer is encoded solely in the initial cell pattern.

**Paper 6 does NOT use a spatially homogeneous single-rule CA.** Although every dynamic cell holds strictly binary `{0, 1}` states, runs elementary Rule 30 / Rule 86 locally, and obeys strict non-wrapping nearest-neighbour locality (`max_d = 1, max_dz = 1`), the spatial assignment of Rule 30 vs Rule 86 chirality and the static 3-arm `XOR`/`MAJ` seam-junction table are **spatially inhomogeneous (non-uniform)**, compiled at `t = 0` and fixed for all `t >= 0`. In the formal CA taxonomy, this places Paper 6 within **non-uniform (hybrid/inhomogeneous) cellular automata** (Sipper, 1997; Bhattacharjee et al., 2018) and fine-grained local-interconnect cellular hardware architectures such as MIT's CAM-8 (Toffoli & Margolus, 1987; Margolus, 1995).

### 6.2 Structured Comparison Against Prior Art

| Prior Work | Lattice / Dim | States / Cell | Rule Uniformity | Key Achievement | Honest Relationship to Paper 6 |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **von Neumann (1966); Codd (1968)** | 2D square | 29 / 8 | Homogeneous | Universal construction & computation | Foundational homogeneous universality; much higher state count than Paper 6's 2-state cells. |
| **Banks (1971)** | 2D square (5-nbhd) | 2 | Homogeneous | 2-state homogeneous universal CA via wires & junctions | Stronger rule uniformity than Paper 6; Paper 6 trades rule uniformity for a compact, concrete autonomous 3D stored-program CPU on a 2-state chiral hexagonal Rule 30/86 lattice, whose logic is performed by the engineered seam-junction layer (see the Errata, v1.1.2). |
| **Wolfram (1983, 2002); Cook (2004)** | 1D line | 2 | Homogeneous | ECA classification (Rule 30/86) & Rule 110 universality | Paper 6 uses Wolfram's chaotic Rule 30 and mirror Rule 86 as local bulk transport/dynamics inside 3D hexagonal rings rather than 1D glider tag systems. |
| **Fredkin & Toffoli (1982); Morita et al. (1999); Morita (2008)** | 2D square & **hexagonal** | Multi-state / partitioned | Homogeneous (reversible) | Conservative logic, Billiard Ball Model, **reversible hexagonal CA universality** | Establishes hexagonal CA universality using reversible partitioned rules; Paper 6 uses irreversible binary Rule 30/86 + static seam junctions in 3D with a live `z = 2` guard floor. |
| **Bays (1987); Rendell (2015)** | 3D cubic / 2D square | 2 | Homogeneous (totalistic) | 3D Game of Life candidates; explicit UTM in 2D Life | Demonstrates 2-state homogeneous 2D/3D computing; Paper 6 focuses on deterministic synchronous clocked Harvard CPU execution + writable RAM + causal ablations. |
| **Toffoli & Margolus (1987); Margolus (1995)** | 2D/3D lattice | Binary / bit-sliced | Uniform / partitioned HW | Cellular Automata Machines & CAM-8 local-interconnect architecture | Closely aligned in physical-locality philosophy; Paper 6 demonstrates a complete autonomous stored-program CPU + automated 3D single-writer router on a binary CA lattice, with the CPU logic performed by the engineered seam-junction layer (see the Errata, v1.1.2). |
| **Sipper (1997); Bhattacharjee et al. (2018)** | 1D/2D lattices | 2+ | **Non-uniform** | Formalised non-uniform (cell-programmed) CA computation | **Direct taxonomic match** for Paper 6's compiled site-specific junction architecture; Paper 6 contributes an explicit 3D hexagonal autonomous branching CPU + automated router. |
| **Lee (1961); McMurchie & Ebeling (1995)** | Discrete grids / FPGAs | N/A | Routing algorithms | Wave maze routing & PathFinder negotiated-congestion FPGA routing | Paper 6 directly adapts PathFinder + 3D A* to enforce **single-writer directed tree legality** and pulse-width skew absorption verified by 2-state CA simulation. |

### 6.3 Concrete Contribution Summary

Stripping away any overstatement, Paper 6's verified, concrete contributions are:
1. **End-to-end 3D autonomous stored-program CPU with an engineered seam-junction layer on a 2-state Rule 30/86 non-uniform hexagonal lattice:** Demonstrating conditional branching (`JZ_SKIP`), writable 3D RAM (`SWAP_RAM`), native Rule 30/86 fixed-point ROM, internal autonomous hexagonal clocking, `1/1` perimeter `START` autonomy, `4/4` distinct programs on bit-for-bit identical compiled hardware, exact `557,568`-bit limit-cycle recurrence, `0` `z = 2` bystander leakage, and `4/4` causal ablations.
2. **Exact polyhedral curvature obstruction:** Proving algebraically that `32/32` `{30, 86}^5` chirality assignments around a 5-fold pentagonal vertex contain a frustrated seam that annihilates symmetric breathers, while degree-6 collar detours restore transport with `+60 deg` closed-loop holonomy.
3. **Single-writer 3D CA layout & verification discipline:** Demonstrating that independent per-sink deskew breaks single-snapshot CA gate-table legality, and solving it via PathFinder-style single-writer directed trees + pulse-width skew absorption verified on `12/12` combined trees in live 2-state CA simulation.

---

## 7. Honest Limitations, Scope Boundaries & Future Work

We record four clear scope boundaries so readers can evaluate the work without ambiguity:

1. **Non-Uniform Compiled Fabric vs Homogeneous CA:** The chirality map and static 3-arm `XOR`/`MAJ` seam-junction table are fixed per site at `t = 0`. Converting this architecture into a homogeneous single-rule CA (where wiring is encoded purely in initial cell states) remains an open problem.
2. **Finite 2-Bit Proof-of-Concept vs Unbounded Turing Completeness:** The Phase 5 CPU implements a 2-bit datapath, 4-slot ROM (`4 x 3` bits), and 2-bit writable RAM inside a finite `88 x 88 x 3` lattice. It proves autonomous conditional control flow, read/write memory, and hardware programmability within a finite 3D volume, not unbounded-tape Turing completeness.
3. **Automated Router Scope & Pulse-Width Trade-Off:** The automated 3D layout engine verifies all `12/12` combined clock/reset trees (and `3/3` `START` trees) via full 2-state CA simulation, but does **not** yet re-simulate the full auto-routed CPU datapath and latches end to end. Furthermore, data/branch/RAM nets are not delay-matched, pin-halo isolation is planar (`wire_halo = False`), and honest single-writer clock skews (`37–198` hops) are absorbed via wide clock pulses (`188–832` ticks) rather than short-pulse length-matched H-trees.
4. **4D Routing & Higher-Dimensional Extensions:** Phase 1 verified a 4D hyper-stack 4-way crossing (`8 x 8 x 3 x 2`), whereas Phases 2–5 and the automated router operate on 3D stacked floors (`z in {0, 1, 2}`). Automated 4D routing and wider word-size (4-bit/8-bit) auto-routed CPUs remain future work.

---

## 8. Reproducibility, Clean-Room Audit Provenance & Artifact Checksums

Every result in Phases 1–5 and the 3D Layout Engine passed independent read-only clean-room verification under `PYTHONDONTWRITEBYTECODE=1` and `PYTHONHASHSEED=0` with zero blocking issues remaining.

### 8.1 Deterministic Reproduction Commands

- **Phase 5 Autonomous Decision-Making 3D CPU:** From the Phase 5 archive directory, run `PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 bash run_all.sh` (clean-room verified in `565.23 s`, exit `0`; `11/12` data/image files bit-for-bit identical, `m1_branch_ram.json` bit-for-bit identical excluding wall-clock `runtime_sec`).
- **Automated 3D Layout & Routing Engine:** From the Layout Engine archive directory, run `PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 bash run_all.sh` (clean-room verified in `880.7 s` across back-to-back determinism passes, exit `0`; canonical JSON/CSV/HTML identical excluding `runtime_sec`, PNG byte-identical).

### 8.2 Verified Key Deliverable Checksums (SHA-256)

| Subsystem | Artifact (Relative Name) | Bytes | Verified SHA-256 (or Prefix) |
| :--- | :--- | :---: | :--- |
| **Phase 5 M1** | Compiled Gate Table (`34 x 28 x 3`, `5,418` gates) | — | `1342447ae599bd23d200a3aafb915f1b3a7fe309aea1b7a6c4ee6a3a050f2981` |
| **Phase 5 M2** | Compiled Gate Table (`88 x 88 x 3`, `16,008` gates, Prog A–D) | — | `7a81207a626be4ccb217492cd744390fd180305401ee5e51c678795d1b9022b2` |
| **Phase 5 M2** | `images/fig2_autonomous_decision_cpu.png` | `211,884` | `1a6b5e76d776a1c2...` |
| **Phase 5 M3** | `images/fig3_causal_ablations.png` | `182,728` | `fdb9b65a07478f91...` |
| **Layout Engine** | `src/hex_layout_engine.py` | `50,048` | `84040c00b48933f715acf591297402f8df30f707c3c81bab9c89e22cf7c9d73e` |
| **Layout Engine** | `src/verify_layout.py` | `26,364` | `db814176a1ebdcfd817c330efe8f48f712c7580e477e4431419fe3fe84eb7982` |
| **Layout Engine** | `ChiralHex_Layout_Viewer.html` | `427,377` | `65403c10ee9970e68cafaba62e765360d108a4c05a83c5691b4600b34f7cc09d` |
| **Layout Engine** | `images/layout_benchmark_summary.png` | `345,913` | `ad9df02a1c78f2233623c679fc8659c4905782be13e8912e10255b021aa9e6b7` |
| **Layout Engine** | `data/benchmark_results.json` | `3,266,515` | `044b39de080b41ef643d7d06232cd219086af10e7b1f6bf9567d0ac1f3458c0d` |
| **Layout Engine** | `data/benchmark_summary.csv` | `364` | `b1fdb8364394d07421e03d5c997c30767ffb70ac8436aec7cb19189e086a81c8` |

---

## References

1. Banks, E. R. (1971). *Information Processing and Transmission in Cellular Automata*. PhD Thesis / Technical Report AITR-233, Massachusetts Institute of Technology. Available at: `https://dspace.mit.edu/handle/1721.1/6891`
2. Bays, C. (1987). Candidates for the Game of Life in Three Dimensions. *Complex Systems*, 1(3), 373–400. Available at: `https://www.complex-systems.com/abstracts/v01_i03_a01/`
3. Bhattacharjee, K., Naskar, N., Roy, S., & Das, S. (2018). A Survey of Cellular Automata: Types, Dynamics, Non-uniformity and Applications. *arXiv:1607.02291v3*. Available at: `https://arxiv.org/abs/1607.02291`
4. Codd, E. F. (1968). *Cellular Automata*. Academic Press, New York. ISBN 978-1-4832-0014-9.
5. Cook, M. (2004). Universality in Elementary Cellular Automata. *Complex Systems*, 15(1), 1–40. DOI: `10.25088/ComplexSystems.15.1.1`
6. Fredkin, E., & Toffoli, T. (1982). Conservative Logic. *International Journal of Theoretical Physics*, 21(3–4), 219–253. DOI: `10.1007/BF01857727`
7. Lee, C. Y. (1961). An Algorithm for Path Connections and Its Applications. *IRE Transactions on Electronic Computers*, EC-10(3), 346–365. DOI: `10.1109/TEC.1961.5219222`
8. Margolus, N. (1995). CAM-8: A Computer Architecture Based on Cellular Automata. MIT Laboratory for Computer Science (Dec 1993); *arXiv:comp-gas/9509001*. Available at: `https://arxiv.org/abs/comp-gas/9509001`
9. McMurchie, L., & Ebeling, C. (1995). PathFinder: A Negotiation-Based Performance-Driven Router for FPGAs. *Proceedings of the 1995 ACM Third International Symposium on Field-Programmable Gate Arrays (FPGA '95)*, 111–117. DOI: `10.1145/201310.201328`
10. Morita, K. (2008). Reversible computing and cellular automata—A survey. *Theoretical Computer Science*, 395(1), 101–131. DOI: `10.1016/j.tcs.2008.01.041`
11. Morita, K., Margenstern, M., & Imai, K. (1999). Universality of Reversible Hexagonal Cellular Automata. *RAIRO — Theoretical Informatics and Applications*, 33(6), 535–550. DOI: `10.1051/ita:1999131`
12. Rendell, P. (2015). *Turing Machine Universality of the Game of Life*. Emergence, Complexity and Computation, Vol. 18, Springer. DOI: `10.1007/978-3-319-19842-2`
13. Sipper, M. (1997). *Evolution of Parallel Cellular Machines: The Cellular Programming Approach*. Lecture Notes in Computer Science, Vol. 1194, Springer. DOI: `10.1007/3-540-62613-1`
14. Toffoli, T., & Margolus, N. (1987). *Cellular Automata Machines: A New Environment for Modeling*. MIT Press, Cambridge, MA.
15. von Neumann, J. (1966). *Theory of Self-Reproducing Automata* (edited and completed by A. W. Burks). University of Illinois Press, Urbana, IL.
16. Wolfram, S. (1983). Statistical mechanics of cellular automata. *Reviews of Modern Physics*, 55(3), 601–644. DOI: `10.1103/RevModPhys.55.601`
17. Wolfram, S. (2002). *A New Kind of Science*. Wolfram Media, Champaign, IL.
