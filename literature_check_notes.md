# Paper 6 — Literature & Prior-Art Check Notes

**Date:** 28 December 2026 (ACST)  
**Confidentiality Protocol:** Strictly generic public academic queries only. Zero private project names, author names, unpublished framing, or local paths were included in any search query.

---

## 1. Search Queries Executed (Strictly Generic Public Terms)

### Batch 1 — Core Cellular Automata & Universality
1. `Wolfram 1983 "Statistical mechanics of cellular automata" Reviews of Modern Physics`
2. `Cook 2004 "Universality in Elementary Cellular Automata" Complex Systems Rule 110`
3. `Banks 1971 "Information Processing and Transmission in Cellular Automata" MIT`
4. `Rendell 2002 OR 2011 "Turing Machine" "Game of Life" universal`
5. `Bays 1987 "Candidates for the Game of Life in Three Dimensions" Complex Systems`
6. `Toffoli Margolus 1987 "Cellular Automata Machines" MIT Press`
7. `Fredkin Toffoli 1982 "Conservative Logic" International Journal of Theoretical Physics`
8. `Morita "Reversible Computing and Cellular Automata" OR "Computation-universal" reversible cellular automaton`

### Batch 2 — Classical Foundations, Non-Uniform CA, CAM-8, and FPGA Routing
9. `von Neumann 1966 "Theory of Self-Reproducing Automata" Burks`
10. `Codd 1968 "Cellular Automata" Academic Press`
11. `Sipper 1997 "Evolution of Parallel Cellular Machines" non-uniform cellular automata`
12. `Margolus 1993 OR 1996 "CAM-8" cellular automata machine`
13. `McMurchie Ebeling 1995 "PathFinder" "Negotiated Congestion" FPGA`
14. `Lee 1961 "An Algorithm for Path Connections and Its Applications" IRE Transactions`
15. `"stored-program" "cellular automaton" computer OR CPU`
16. `Wolfram 2002 "A New Kind of Science" "Rule 30" "Rule 86"`

### Batch 3 — Exact Metadata, Hexagonal CA, and Non-Uniform CA Surveys
17. `"Universality in Elementary Cellular Automata" "Complex Systems" "15" "2004" Cook`
18. `"Candidates for the Game of Life in Three Dimensions" "Complex Systems" Bays 1987`
19. `"An Algorithm for Path Connections and Its Applications" "EC-10" 1961 Lee`
20. `"Reversible computing and cellular automata" "Theoretical Computer Science" Morita 2008`
21. `"hexagonal" "cellular automaton" universal computation OR logic gates`
22. `"non-uniform cellular automata" computation survey`

---

## 2. Verified Bibliographic Entries (All Checked Live This Run)

1. **von Neumann, J. (1966).** *Theory of Self-Reproducing Automata* (edited and completed by A. W. Burks). University of Illinois Press.
   - Verified via Computer History Museum & Internet Archive (`https://archive.org/details/theoryofselfrepr0000vonn_x7g0`).
   - *Relevance:* Founding 29-state 2D homogeneous universal cellular automaton with self-reproduction and universal construction.

2. **Codd, E. F. (1968).** *Cellular Automata*. Academic Press, New York. ISBN 978-1-4832-0014-9.
   - Verified via ScienceDirect (`https://www.sciencedirect.com/book/monograph/9781483200149/cellular-automata`) and Library of Congress (`https://lccn.loc.gov/68-23486`).
   - *Relevance:* Reduced von Neumann's 29-state 2D universal CA to an 8-state 5-neighbour homogeneous CA.

3. **Banks, E. R. (1971).** *Information Processing and Transmission in Cellular Automata*. PhD Thesis / Technical Report AITR-233, Massachusetts Institute of Technology (issued January 1971).
   - Verified via MIT DSpace (`https://dspace.mit.edu/handle/1721.1/6891?show=full`).
   - *Relevance:* Proved computational universality in a homogeneous **2-state, 5-neighbour 2D** cellular automaton by constructing wires, signals, junctions, and universal logic primitives. Key benchmark for pure 2-state homogeneous CA universality.

4. **Fredkin, E., & Toffoli, T. (1982).** "Conservative Logic." *International Journal of Theoretical Physics*, 21(3–4), 219–253. DOI: `10.1007/BF01857727`.
   - Verified via Springer Nature Link (`https://link.springer.com/article/10.1007/BF01857727`).
   - *Relevance:* Introduced conservative/reversible logic gates and the Billiard Ball Model (BBM) for physical-style local universal computation.

5. **Wolfram, S. (1983).** "Statistical mechanics of cellular automata." *Reviews of Modern Physics*, 55(3), 601–644. DOI: `10.1103/RevModPhys.55.601`.
   - Verified via APS (`https://link.aps.org/doi/10.1103/RevModPhys.55.601`).
   - *Relevance:* Foundational classification of 1D elementary cellular automata (ECA), including Rule 30 and its mirror-symmetric chiral partner Rule 86.

6. **Bays, C. (1987).** "Candidates for the Game of Life in Three Dimensions." *Complex Systems*, 1(3), 373–400.
   - Verified via Complex Systems (`https://www.complex-systems.com/abstracts/v01_i03_a01/`).
   - *Relevance:* Early demonstration of 3D 2-state totalistic cellular automata supporting gliders, oscillators, and embedded 2D planes of Conway's Life.

7. **Toffoli, T., & Margolus, N. (1987).** *Cellular Automata Machines: A New Environment for Modeling*. MIT Press, Cambridge, MA.
   - Verified via MIT Press (`https://direct.mit.edu/books/monograph/4258/Cellular-Automata-MachinesA-New-Environment-for`).
   - *Relevance:* Established hardware-grounded cellular automata machines, partitioned CA rules, and local-interconnect physical computation models.

8. **Margolus, N. (1993/1995).** "CAM-8: A Computer Architecture Based on Cellular Automata." MIT Laboratory for Computer Science (dated Dec 1993; arXiv: `comp-gas/9509001`, Sep 1995).
   - Verified via arXiv (`https://arxiv.org/abs/comp-gas/9509001`).
   - *Relevance:* Fine-grained uniform local-interconnect 3D cellular automata hardware architecture showing how local site-level state machines achieve high computational density.

9. **Sipper, M. (1997).** *Evolution of Parallel Cellular Machines: The Cellular Programming Approach*. Lecture Notes in Computer Science, Vol. 1194, Springer. DOI: `10.1007/3-540-62613-1`.
   - Verified via Springer Nature Link (`https://link.springer.com/book/10.1007/3-540-62613-1`).
   - *Relevance:* Formalised **non-uniform (spatially inhomogeneous) cellular automata**, where each cell holds a fixed local transition rule chosen from a small rule set rather than a single global rule. Directly relevant to honestly classifying Paper 6's compiled site-specific junction architecture.

10. **Morita, K., Margenstern, M., & Imai, K. (1999).** "Universality of Reversible Hexagonal Cellular Automata." *RAIRO — Theoretical Informatics and Applications*, 33(6), 535–550. DOI: `10.1051/ita:1999131`.
    - Verified via Cambridge Core (`https://www.cambridge.org/core/journals/rairo-theoretical-informatics-and-applications/article/abs/universality-of-reversible-hexagonal-cellular-automata/4424E75E5F945D7BA2CC9C0B964A2B45`).
    - *Relevance:* Established computational universality specifically on **hexagonal** cellular automata using reversible partitioned rules (higher state count per cell, 2D hexagonal lattice).

11. **Wolfram, S. (2002).** *A New Kind of Science*. Wolfram Media, Champaign, IL.
    - Verified via live search references (including Cook 2004 citation and Wolfram Rule 30 literature).
    - *Relevance:* Popularised Rule 30 randomness, Rule 110 universality conjecture, and simple-rule computational equivalence.

12. **Cook, M. (2004).** "Universality in Elementary Cellular Automata." *Complex Systems*, 15(1), 1–40. DOI: `10.25088/ComplexSystems.15.1.1`.
    - Verified via Complex Systems (`https://www.complex-systems.com/abstracts/v15_i01_a01/`).
    - *Relevance:* Proved that the 1D homogeneous 2-state elementary cellular automaton Rule 110 is Turing-universal via cyclic tag system simulation.

13. **Morita, K. (2008).** "Reversible computing and cellular automata—A survey." *Theoretical Computer Science*, 395(1), 101–131. DOI: `10.1016/j.tcs.2008.01.041`.
    - Verified via ScienceDirect & ACM DL (`https://www.sciencedirect.com/science/article/pii/S030439750800100X`).
    - *Relevance:* Comprehensive survey of reversible and partitioned cellular automata capable of universal computation, including 2D/3D and hexagonal lattices.

14. **Rendell, P. (2015).** *Turing Machine Universality of the Game of Life*. Emergence, Complexity and Computation, Vol. 18, Springer. DOI: `10.1007/978-3-319-19842-2`.
    - Verified via Springer Nature Link (`https://link.springer.com/book/10.1007/978-3-319-19842-2`).
    - *Relevance:* Explicit construction of a universal Turing machine inside Conway's homogeneous 2-state 2D Game of Life.

15. **Bhattacharjee, K., Naskar, N., Roy, S., & Das, S. (2016/2018).** "A Survey of Cellular Automata: Types, Dynamics, Non-uniformity and Applications." *arXiv:1607.02291* (v3, May 2018).
    - Verified via arXiv (`https://arxiv.org/abs/1607.02291`).
    - *Relevance:* Modern taxonomy covering uniform vs non-uniform (hybrid/inhomogeneous) cellular automata and their computational properties.

16. **Lee, C. Y. (1961).** "An Algorithm for Path Connections and Its Applications." *IRE Transactions on Electronic Computers*, EC-10(3), 346–365. DOI: `10.1109/TEC.1961.5219222`.
    - Verified via IEEE / CiteDrive (`https://ieeexplore.ieee.org/document/5219222/`).
    - *Relevance:* Classic wave-expansion maze routing algorithm on discrete grids; foundation for A* grid routing.

17. **McMurchie, L., & Ebeling, C. (1995).** "PathFinder: A Negotiation-Based Performance-Driven Router for FPGAs." *Proceedings of the 1995 ACM Third International Symposium on Field-Programmable Gate Arrays (FPGA '95)*, 111–117. DOI: `10.1145/201310.201328`.
    - Verified via ACM DL / IEEE Computer Society (`https://www.computer.org/csdl/proceedings-article/fpga/1995/25500111/12OmNxxvAHx`).
    - *Relevance:* Standard negotiated-congestion rip-up-and-reroute algorithm for FPGA fabrics; directly adapted in Paper 6's automated 3D hexagonal layout and routing engine.

---

## 3. Honest Prior-Art & Overlap Assessment

1. **Homogeneous vs Non-Uniform (Compiled) Cellular Automata (Critical Distinction):**
   - Classic universality proofs (von Neumann 1966, Codd 1968, Banks 1971, Cook 2004, Rendell 2015, Morita et al. 1999) use **homogeneous** (spatially uniform) transition rules where every cell applies the identical local function and all circuit structure is encoded in the initial state configuration.
   - Paper 6's architecture is **not** a homogeneous single-rule CA. Every dynamic cell holds strictly pure binary states `{0, 1}`, runs bulk Rule 30 / Rule 86 locally, and obeys strict non-wrapping nearest-neighbour locality (`max_d = 1, max_dz = 1`), **but** the spatial pattern of Rule 30 vs Rule 86 chirality and the static 3-arm `XOR`/`MAJ` seam-junction table are **spatially inhomogeneous (non-uniform)** — fixed at `t = 0` like a compiled FPGA fabric or non-uniform CA (Sipper 1997; Bhattacharjee et al. 2016/2018).
   - **Honest framing:** Paper 6 must state this distinction up front and never claim homogeneous single-rule universality. Its concrete contribution is demonstrating an end-to-end **autonomous, stored-program, branching, writable-RAM 3D CPU** (running 4 distinct programs on bit-for-bit identical compiled hardware) inside a pure 2-state `{0, 1}` Rule 30/86 non-uniform hexagonal CA under strict single-snapshot, non-wrapping nearest-neighbour locality and zero interior host ports, paired with an automated single-writer 3D PathFinder-style routing and verification engine.

2. **Hexagonal & 3D CA Prior Art:**
   - Reversible hexagonal CA universality (Morita, Margenstern & Imai 1999) and 3D 2-state totalistic Life candidates (Bays 1987) are well established. Paper 6 differs in using irreversible chaotic elementary rules (Rule 30 / Rule 86) coupled via static binary seam junctions on 3D stacked hexagonal floors with an untouched live `z = 2` bystander ceiling, and demonstrating a concrete autonomous stored-program CPU rather than abstract glider/Turing-tape constructions.

3. **Routing Prior Art:**
   - Paper 6's 3D router explicitly builds on Lee's maze routing (1961) and McMurchie & Ebeling's PathFinder negotiated-congestion algorithm (1995). Its specific domain adaptation is enforcing **single-writer directed tree legality** (zero intra-net multi-parent conflicts required by single-snapshot CA gate tables) combined with **honest tree-skew pulse-width absorption** verified directly by 2-state CA re-simulation.
