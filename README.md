# Paper 6: Autonomous 3D/4D Stored-Program Computing with Engineered Seam Junctions on 2-State Chiral Hexagonal Rule 30 / Rule 86 Lattices, and Automated Single-Writer Layout

**Author:** Jamie McGhee (`jamiemcghee922-creator`), Darwin, NT, Australia  
**Date:** 28 December 2026  
**Status:** Public preprint (companion extension to Paper 5), v1.1.2 (corrected version with errata)  
**Physical Claims:** None. Discrete deterministic two-state cellular automata on stacked hexagonal lattices.

---

## Errata (v1.1.1, 29 December 2026)

This version corrects the description of the Phase 1 update rule, reports a re-check of Phase 1 Test 1, fixes a version label in the paper source, and adds one note on limit cycles. The published simulation code and the published data are unchanged.

1. **Model description.** The single-snapshot junction pass with zero write conflicts holds for Phases 2–5 and the layout engine, and for Phase 1 Tests 2C and 3B. The shared Phase 1 step (`step_stacked_ops`, used by Tests 1, 2A, 2B and 3A) applies the junctions one after another.
2. **Phase 1 Test 1.** In the crossover circuit, 4 seam cells (hexes 43 and 75, ring indices 0 and 287) are each written by two junctions, a `MAJ` sink and a later vertical `XOR` via; each via circuit has 2 such cells. Along the published run, 33,428 of 81,600 steps differ from a true single-snapshot evaluation.
3. **Re-check.** `scripts/phase1/recheck_single_snapshot.py` re-runs Test 1 with all junctions reading one snapshot. If the later writer (the via) keeps a double-written cell, Test 1 still passes (`16/16` vias, `64/64` crossover), but the via-path arrival times are 1 tick later (`142–145` instead of `141–144`; crossover wire B `533–536` instead of `532–535`). If the earlier writer (the `MAJ` sink) keeps the cell instead, Test 1 fails (`8/16` vias, `32/64` crossover). Output: `data/phase1/errata_v1.1.1/test1_single_snapshot_recheck.json`.
4. **Unaffected results.** Phase 1 Tests 2A, 2B and 3A have no double-written cells and match the single-snapshot update on every step. The CPU results are unaffected.
5. **Version label.** The paper source status line said v1.0.0; the released version was v1.1.0. It now reads v1.1.1.
6. **Limit cycles.** An exact full-lattice limit cycle shows stability, not correctness. Correctness is shown by the separate comparison with the instruction-set reference.
7. **Archive DOI.** The v1.1.0 version DOI (`10.5281/zenodo.25704675`) and the concept DOI (`10.5281/zenodo.25702957`) are unchanged. A new version DOI for v1.1.1 will be assigned by Zenodo when this version is archived: [new version DOI to be assigned by Zenodo].

To run the re-check (about 5 minutes):

```bash
python3 scripts/phase1/recheck_single_snapshot.py
```

---

## Overview

This repository is the **Paper 6** package. It extends [Paper 5](https://github.com/jamiemcghee922-creator/rule30-chiral-hex-universal-computing) from flat 2D combinational circuits to a self-running 3D stored-program computer, built from two-state `{0, 1}` cells and an engineered seam-junction layer on stacked hexagonal Rule 30 / Rule 86 floors (`z = 0`, `z = 1`, and a strictly untouched guard floor `z = 2`).

Version 1.1.2 corrects the description of where the Phase 5 CPU computes: its logic is performed by the engineered seam-junction layer, and, at `W = 4` with a redesigned latch that drives all 6 seams, Program A also runs with a Rule 150 bulk or with no bulk update at all, when read on each run's own clock (see the Errata in the paper). The check is `scripts/errata/bulk_swap_check.py`, and it is not part of `bash run_all.sh`.

Version 1.1.0 adds the reproducible verification code: the Phase 1–5 Python simulation scripts, the 3D layout and routing engine, the published benchmark data, and a one-command verifier (`bash run_all.sh`).

Across five verified experimental phases, the paper establishes:

- **Phase 1:** Bidirectional 3D vertical vias, a `16x` more compact 3D wire crossover (`64/64`; Test 1 was produced by the sequential Phase 1 update, see the Errata), a multi-floor 3D full adder (`8/8`), a 4D hyper-stack 4-way crossing (`16/16`), and an exact algebraic obstruction for 5-fold pentagonal curvature defects (`32/32` frustrated).
- **Phase 2:** A pure-CA width bridge and a `P = 2` Single-MAJ 3D memory latch driving a live accumulator and binary counter, with zero host-side state copying.
- **Phase 3:** An autonomous internal pure-CA hexagonal ring clock, with host ports only on the XY perimeter (`0` interior ports).
- **Phase 4:** An autonomous `50 x 50 x 3` programmable 2-bit Harvard Tiny CPU.
- **Phase 5:** An autonomous `88 x 88 x 3` (`557,568`-bit, `16,008`-gate, `47,100`-link) decision-making 3D CPU with conditional branching (`JZ_SKIP`), a Zero-Flag, native Rule 30/86 fixed-point ROM, and writable 2-bit 3D RAM (`SWAP_RAM`). Started by a single 10-tick perimeter `START` pulse, the bit-for-bit identical compiled hardware executes four distinct programs (Programs A–D) with `0` ISA errors, `0` `z = 2` leakage, exact full-lattice limit cycles, and `4/4` targeted causal ablations.
- **Automated layout:** An offline PathFinder-style 3D layout and routing engine that routes all three CPU benchmarks (`66 x 66 x 3`, `120 x 120 x 3`, and compact `108 x 108 x 3`) as strict single-writer directed trees (`12/12` combined clock/reset trees compiled and verified with `0` `z = 2` leak on every tick).

## Honest Scope

1. **Spatially non-uniform (site-compiled) CA, not a homogeneous single-rule CA.** The chirality map and the static 3-arm `XOR`/`MAJ` seam-junction table are fixed per site at `t = 0`.
2. **Finite 2-bit proof of concept, not unbounded Turing completeness.** The Phase 5 CPU has a 2-bit datapath, a 4-slot ROM, and 2-bit writable RAM inside a finite lattice.
3. **Combined-tree router verification, not full end-to-end auto-routed CPU execution.** The layout engine verifies the combined clock/reset trees by full 2-state CA simulation, but does not yet re-simulate the full auto-routed CPU datapath and latches end to end.
4. **Does not claim to solve Wolfram's 1D Rule 30 problems.** This is a coupled Rule 30 / Rule 86 computing architecture.

## Quickstart: verify everything

Requires Python 3.9 or later and `sha256sum` (standard on Linux; on macOS use `shasum -a 256 -c SHA256SUMS.txt` or install GNU coreutils).

```bash
pip install -r requirements.txt
bash run_all.sh
```

`bash run_all.sh` (default mode) takes roughly 1.5 minutes on a typical laptop. It:

1. checks `SHA256SUMS.txt` (file integrity of every tracked file);
2. runs a hygiene self-check (no local absolute paths or internal names, no `__pycache__`/`.pyc`, valid UTF-8, valid JSON and CSV);
3. cross-checks the published Phase 1–5 and layout-engine metrics stored in `data/`;
4. exhaustively checks the Phase 5 algebraic gate equations over all `384/384` valid `(OP, PC, ACC, RAM)` states;
5. re-runs live simulations in a temporary directory and compares the fresh output with `data/`: Phase 1 Test 3 (4D crossing and 5-fold obstruction), all of Phase 2, all of Phase 3, Phase 4 M1, and Phase 5 M1 (branching + RAM unit);
6. re-runs the 3D layout engine live on the `phase4_cpu` benchmark, including layout verification, the combined clock/reset tree simulation, the single-writer check, and the `10/10` built-in fault-injection tests, and compares the result with the published benchmark data.

For the complete rebuild, run:

```bash
bash run_all.sh --full
```

`--full` re-runs every Phase 1–5 experiment and figure script, re-runs Phase 5 Programs C and D on the identical compiled hardware, and rebuilds all three layout benchmarks, the layout summary figure and the viewer. It takes on the order of 25–35 minutes. Fresh outputs are compared with the published data, ignoring wall-clock `runtime_sec` values.

All re-runs write only to a temporary directory, so the published `data/` is never modified. The verifier exits with a non-zero status if any check fails.

### Re-running a single experiment yourself

Each experiment script writes its results to `data/phaseN/` by default. To avoid overwriting the published data, point it at another directory:

```bash
mkdir -p /tmp/p6/phase2
PAPER6_DATA_DIR=/tmp/p6/phase2 python3 scripts/phase2/exp_m2_accumulator.py
```

The layout benchmark runner writes to `data/layout_engine/` by default; override with `PAPER6_LAYOUT_OUT`. Figure scripts write to `rebuilt_figures/` (override with `PAPER6_IMG_DIR`), and the viewer builder writes to `rebuilt_figures/layout_engine/` (override with `PAPER6_VIEWER_OUT`).

## Files

| Path | Contents |
| :--- | :--- |
| `Paper6_Chiral_Hex_3D_4D_Autonomous_CPU_and_Layout.pdf` | The paper (14 pages, 8 figures). |
| `Paper6_Chiral_Hex_3D_4D_Autonomous_CPU_and_Layout.md` | Markdown source of the paper. |
| `figures/` | The 8 figures used in the paper (PNG). |
| `literature_check_notes.md` | Literature and prior-art check notes, with the references used in the paper. |
| `viewer/ChiralHex_Layout_Viewer.html` | Standalone offline interactive 3D layout viewer. |
| `scripts/phase1/` … `scripts/phase5/` | Phase 1–5 simulation, CPU and figure scripts. |
| `scripts/phase1/recheck_single_snapshot.py` | v1.1.1 errata re-check of Phase 1 Test 1 under a single-snapshot, single-writer update. |
| `scripts/errata/bulk_swap_check.py` | v1.1.2 errata check: Program A of the Phase 5 decision CPU with the original latch and with a redesigned 6-seam latch, swapping the bulk rule (Rule 30/86, Rule 150, identity). |
| `data/phase1/errata_v1.1.1/` | Output of the v1.1.1 re-check. |
| `layout_engine/src/` | 3D layout and routing engine: CA core, netlists, router, and verifier with the built-in fault-injection tests. |
| `layout_engine/scripts/` | Layout benchmark runner, summary figure script, and viewer builder. |
| `data/phase1/` … `data/phase5/` | Published Phase 1–5 result data (JSON and CSV). |
| `data/layout_engine/` | Layout benchmark results (JSON), summary (CSV), and viewer browser-check report (JSON). |
| `verify/verify_all.py` | Live verification checks (default and `--full`). |
| `verify/hygiene_scan.py` | Hygiene self-check. |
| `run_all.sh` | One-command verification. |
| `requirements.txt` | Python dependencies (`numpy`, `matplotlib`). |
| `CITATION.cff` | Citation metadata. |
| `.zenodo.json` | Zenodo archive metadata. |
| `LICENSE` | MIT for the software and viewer; CC BY 4.0 for the paper, notes, figures and data. |
| `SHA256SUMS.txt` | SHA-256 checksums of the files in this repository. |

## Open the 3D Layout Viewer

Download or clone this repository, then open `viewer/ChiralHex_Layout_Viewer.html` in any web browser (double-click the file). It runs entirely offline and does not need a server or an internet connection.

## Verify checksums only

```bash
sha256sum -c SHA256SUMS.txt
```

## License

The software (`scripts/`, `layout_engine/`, `verify/`, `run_all.sh` and `viewer/`) is released under the MIT License. The paper, literature notes, figures and data are released under CC BY 4.0. See `LICENSE`.
