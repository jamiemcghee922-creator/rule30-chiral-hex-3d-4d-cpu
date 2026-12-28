# Paper 6: Autonomous 3D/4D Stored-Program Computing and Automated Single-Writer Layout in Pure 2-State Chiral Hexagonal Rule 30 / Rule 86 Cellular Automata

**Author:** Jamie McGhee (`jamiemcghee922-creator`), Darwin, NT, Australia  
**Date:** 28 December 2026  
**Status:** Public preprint (companion extension to Paper 5)  
**Physical Claims:** None. Discrete deterministic two-state cellular automata on stacked hexagonal lattices.

---

## Overview

This repository is the **Paper 6** package. It extends [Paper 5](https://github.com/jamiemcghee922-creator/rule30-chiral-hex-universal-computing) from flat 2D combinational circuits to a self-running 3D stored-program computer, built only from pure two-state `{0, 1}` Rule 30 / Rule 86 dynamics on stacked hexagonal floors (`z = 0`, `z = 1`, and a strictly untouched guard floor `z = 2`).

Across five verified experimental phases, the paper establishes:

- **Phase 1:** Bidirectional 3D vertical vias, a `16x` more compact 3D wire crossover (`64/64`), a multi-floor 3D full adder (`8/8`), a 4D hyper-stack 4-way crossing (`16/16`), and an exact algebraic obstruction for 5-fold pentagonal curvature defects (`32/32` frustrated).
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

## Files

| Path | Contents |
| :--- | :--- |
| `Paper6_Chiral_Hex_3D_4D_Autonomous_CPU_and_Layout.pdf` | The paper (14 pages, 8 figures). |
| `Paper6_Chiral_Hex_3D_4D_Autonomous_CPU_and_Layout.md` | Markdown source of the paper. |
| `figures/` | The 8 figures used in the paper (PNG). |
| `literature_check_notes.md` | Literature and prior-art check notes, with the references used in the paper. |
| `viewer/ChiralHex_Layout_Viewer.html` | Standalone offline interactive 3D layout viewer. |
| `CITATION.cff` | Citation metadata. |
| `.zenodo.json` | Zenodo archive metadata. |
| `LICENSE` | MIT for the viewer; CC BY 4.0 for the paper, notes and figures. |
| `SHA256SUMS.txt` | SHA-256 checksums of the files in this repository. |

## Open the 3D Layout Viewer

Download or clone this repository, then open `viewer/ChiralHex_Layout_Viewer.html` in any web browser (double-click the file). It runs entirely offline and does not need a server or an internet connection.

## Verify checksums

```bash
sha256sum -c SHA256SUMS.txt
```
