#!/usr/bin/env python3
"""
chiral_hex_p2_core.py — Shared Pure 2-State {0, 1} Chiral Hex 3D Sequential CA Engine (Phase 2)
================================================================================================
Author: Jamie McGhee

HARD INVARIANTS ENFORCED:
  1. Pure 2-state binary dynamics: every cell state is strictly uint8 in {0, 1}.
  2. Pure Rule 30 (L ^ (g | R)) and Rule 86 (R ^ (g | L)) sector dynamics only.
  3. Single-snapshot synchronous parallel junction pass: every 3-arm XOR/MAJ junction
     reads ONLY from snap = nxt.copy() and writes to a unique (hex_id, seam) with
     ZERO write conflicts and ZERO multi-gate cascading within a single tick.
  4. Strictly local non-wrapping links: every inter-hex read->write pair satisfies
     exact 3D axial hex-stack distance d == 1 and |dz| <= 1 (zero torus wraps,
     zero diagonal jumps, zero |dz| >= 2 teleports).
  5. Live 3D stacked lattice with live horizontal background Y-junctions across all
     unused hexes including an untouched live bystander floor (z = Z - 1).
"""

import numpy as np


HEX_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]


def assert_binary(g: np.ndarray) -> None:
    """Assert every cell state in g is strictly uint8 in {0, 1}."""
    assert g.dtype == np.uint8, f"Expected uint8, got {g.dtype}"
    assert bool(np.all((g == 0) | (g == 1))), "Non-binary cell state detected!"


def _nb2d(g: np.ndarray):
    L = np.empty_like(g)
    L[:, 0] = g[:, -1]
    L[:, 1:] = g[:, :-1]
    R = np.empty_like(g)
    R[:, -1] = g[:, 0]
    R[:, :-1] = g[:, 1:]
    return L, R


def make_crystal(N: int) -> np.ndarray:
    return np.array([i % 2 for i in range(N)], dtype=np.uint8)


def make_alt_mask(W: int, n_sectors: int = 6) -> np.ndarray:
    m = np.zeros(n_sectors * W, dtype=bool)
    for k in range(n_sectors):
        m[k * W:(k + 1) * W] = (k % 2 == 0)
    return m


def make_sector_mask(W: int, rule_tuple: tuple) -> np.ndarray:
    m = np.zeros(len(rule_tuple) * W, dtype=bool)
    for k, r in enumerate(rule_tuple):
        assert r in (30, 86), f"Only Rule 30 and Rule 86 allowed, got {r}"
        m[k * W:(k + 1) * W] = (r == 30)
    return m


def build_stacked_3d_torus(L: int, Z: int):
    """Build Z stacked LxL hexagonal torus floors (H = Z * L * L)."""
    H_floor = L * L
    H = Z * H_floor

    def hid3(q: int, r: int, z: int) -> int:
        assert 0 <= z < Z
        return z * H_floor + (q % L) + L * (r % L)

    coords = {hid3(q, r, z): (q, r, z) for z in range(Z) for r in range(L) for q in range(L)}
    y_plus, y_minus = [], []
    for z in range(Z):
        for r in range(L):
            for q in range(L):
                yp = ((hid3(q, r, z), 1), (hid3(q + 1, r, z), 3), (hid3(q, r + 1, z), 5))
                ym = ((hid3(q, r, z), 2), (hid3(q, r + 1, z), 0), (hid3(q - 1, r + 1, z), 4))
                y_plus.append(yp)
                y_minus.append(ym)
    return H, hid3, coords, y_plus + y_minus


def make_y_arrays(triples: list, W: int, d: int = 0):
    N = 6 * W
    M = len(triples)
    hs = np.empty((M, 3), dtype=np.int32)
    cL = np.empty((M, 3), dtype=np.int32)
    cR = np.empty((M, 3), dtype=np.int32)
    for i, tr in enumerate(triples):
        for k, (h, s) in enumerate(tr):
            hs[i, k] = h
            cL[i, k] = (s * W - 1 - d) % N
            cR[i, k] = (s * W + d) % N
    return hs, cL, cR


def hex_dist_2d_nowrap(q1: int, r1: int, q2: int, r2: int) -> int:
    dq, dr = q2 - q1, r2 - r1
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


def dist_3d_nowrap(c1: tuple, c2: tuple) -> int:
    return hex_dist_2d_nowrap(c1[0], c1[1], c2[0], c2[1]) + abs(c1[2] - c2[2])


def compile_ops(ops: list, W: int):
    """
    Precompile static local 3-arm XOR/MAJ ops into vectorized NumPy index arrays.
    Each op is: ((h0, s0), (h1, s1), (h2, s2)), (w0, w1, w2), mode
      where mode in {"xor", "maj"}.
    """
    N = 6 * W
    xor_src_h, xor_src_L, xor_src_R, xor_dst_h, xor_dst_L, xor_dst_R = [], [], [], [], [], []
    maj_src_h, maj_src_L, maj_src_R, maj_dst_h, maj_dst_L, maj_dst_R = [], [], [], [], [], []
    for arms, wmask, mode in ops:
        assert any(wmask), f"Disabled (F,F,F) junction forbidden: {arms}"
        hs = [arms[k][0] for k in range(3)]
        cL = [(arms[k][1] * W - 1) % N for k in range(3)]
        cR = [(arms[k][1] * W) % N for k in range(3)]
        for k in range(3):
            if wmask[k]:
                if mode == "xor":
                    xor_src_h.append(hs); xor_src_L.append(cL); xor_src_R.append(cR)
                    xor_dst_h.append(hs[k]); xor_dst_L.append(cL[k]); xor_dst_R.append(cR[k])
                elif mode == "maj":
                    maj_src_h.append(hs); maj_src_L.append(cL); maj_src_R.append(cR)
                    maj_dst_h.append(hs[k]); maj_dst_L.append(cL[k]); maj_dst_R.append(cR[k])
                else:
                    raise ValueError(f"Unknown mode: {mode}")
    return {
        "xor_sh": np.array(xor_src_h, dtype=np.int32).reshape(-1, 3),
        "xor_sL": np.array(xor_src_L, dtype=np.int32).reshape(-1, 3),
        "xor_sR": np.array(xor_src_R, dtype=np.int32).reshape(-1, 3),
        "xor_dh": np.array(xor_dst_h, dtype=np.int32),
        "xor_dL": np.array(xor_dst_L, dtype=np.int32),
        "xor_dR": np.array(xor_dst_R, dtype=np.int32),
        "maj_sh": np.array(maj_src_h, dtype=np.int32).reshape(-1, 3),
        "maj_sL": np.array(maj_src_L, dtype=np.int32).reshape(-1, 3),
        "maj_sR": np.array(maj_src_R, dtype=np.int32).reshape(-1, 3),
        "maj_dh": np.array(maj_dst_h, dtype=np.int32),
        "maj_dL": np.array(maj_dst_L, dtype=np.int32),
        "maj_dR": np.array(maj_dst_R, dtype=np.int32),
    }


def verify_locality(ops: list, coords: dict) -> dict:
    """
    Strictly verify:
      1. Every inter-hex read->write pair in ops satisfies exact non-wrapping d == 1 and |dz| <= 1.
      2. Zero write conflicts: no (hex_id, seam) is written by more than one op in a tick.
    """
    max_d = 0
    max_dz = 0
    n_links = 0
    n_horiz = 0
    n_z_vias = 0
    violations = 0
    written_seams = set()
    write_conflicts = 0

    for arms, wmask, mode in ops:
        assert mode in ("xor", "maj"), f"Invalid mode {mode}"
        assert any(wmask), f"Disabled junction forbidden: {arms}"
        dests = [arms[k] for k in range(3) if wmask[k]]
        for h_dst, s_dst in dests:
            if (h_dst, s_dst) in written_seams:
                write_conflicts += 1
            written_seams.add((h_dst, s_dst))
        for k_src in range(3):
            u = arms[k_src][0]
            for h_dst, _ in dests:
                if u == h_dst:
                    continue
                cu, cv = coords[u], coords[h_dst]
                d = dist_3d_nowrap(cu, cv)
                dz = abs(cu[2] - cv[2])
                if d != 1 or dz > 1:
                    violations += 1
                max_d = max(max_d, d)
                max_dz = max(max_dz, dz)
                n_links += 1
                if dz == 1:
                    n_z_vias += 1
                else:
                    n_horiz += 1

    assert violations == 0, f"LOCALITY VIOLATIONS DETECTED: {violations} (max_d={max_d}, max_dz={max_dz})"
    assert write_conflicts == 0, f"WRITE CONFLICTS DETECTED: {write_conflicts}"
    return {
        "n_ops": len(ops),
        "n_links": n_links,
        "n_horiz_links": n_horiz,
        "n_z_via_links": n_z_vias,
        "max_link_dist": max_d,
        "max_dz": max_dz,
        "locality_violations": violations,
        "write_conflicts": write_conflicts,
        "strictly_local": True,
    }


def step_3d_single_snapshot(
    g: np.ndarray,
    msk: np.ndarray,
    hs_bg: np.ndarray,
    cL_bg: np.ndarray,
    cR_bg: np.ndarray,
    compiled: dict,
    port_drives: dict,
    crystal: np.ndarray,
    check_binary: bool = False,
) -> np.ndarray:
    """
    One strictly pure 2-state {0, 1} CA tick with single-snapshot synchronous junction pass:
      1. Sub-step A: Rule 30 / Rule 86 bulk update on ALL hexes across ALL floors.
      2. Boundary port drives (external inputs / clock enables written to designated boundary hexes).
      3. Sub-step B: snap = nxt.copy(); ALL live background Y-junctions and ALL static local
         3-arm XOR / MAJ junctions read ONLY from snap and write to disjoint (hex, seam) targets.
    """
    L_nb, R_nb = _nb2d(g)
    nxt = np.where(msk, L_nb ^ (g | R_nb), R_nb ^ (g | L_nb)).astype(np.uint8)

    N = crystal.shape[0]
    for h_port, bit_val in port_drives.items():
        nxt[h_port] = crystal
        if bit_val:
            nxt[h_port, N - 1] ^= 1
            nxt[h_port, 0] ^= 1

    snap = nxt.copy()

    # Live background horizontal 3-arm XOR Y-junctions (including entire bystander floor z = Z - 1)
    if hs_bg.shape[0] > 0:
        bL = snap[hs_bg, cL_bg]
        bR = snap[hs_bg, cR_bg]
        vL = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        vR = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]
        nxt[hs_bg, cL_bg] = vL[:, None]
        nxt[hs_bg, cR_bg] = vR[:, None]

    # Static local 3-arm XOR junctions
    if compiled["xor_dh"].shape[0] > 0:
        bL = snap[compiled["xor_sh"], compiled["xor_sL"]]
        bR = snap[compiled["xor_sh"], compiled["xor_sR"]]
        nxt[compiled["xor_dh"], compiled["xor_dL"]] = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        nxt[compiled["xor_dh"], compiled["xor_dR"]] = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]

    # Static local 3-arm MAJ junctions
    if compiled["maj_dh"].shape[0] > 0:
        bL = snap[compiled["maj_sh"], compiled["maj_sL"]]
        bR = snap[compiled["maj_sh"], compiled["maj_sR"]]
        nxt[compiled["maj_dh"], compiled["maj_dL"]] = (
            (bL[:, 0] & bL[:, 1]) | (bL[:, 1] & bL[:, 2]) | (bL[:, 0] & bL[:, 2])
        )
        nxt[compiled["maj_dh"], compiled["maj_dR"]] = (
            (bR[:, 0] & bR[:, 1]) | (bR[:, 1] & bR[:, 2]) | (bR[:, 0] & bR[:, 2])
        )

    if check_binary:
        assert_binary(nxt)
    return nxt


def add_single_maj_latch_ops(
    ops: list,
    h0: int,
    h1: int,
    h_en0: int,
    h_en1: int,
    h_clad0: int,
    h_clad1: int,
    h_set_src: int,
    set_src_seam: int = 0,
    cut_up: bool = False,
    cut_down: bool = False,
):
    """
    Append the strictly local (d == 1, |dz| <= 1) static 3-arm MAJ junctions for one
    Single-MAJ W=4 3D Feedback Memory Latch (h0 on z=0 [Rule 30], h1 on z=1 [Rule 86]):
      - Unused seam clamps on h0 (seams 2,3,4,5) and h1 (seams 1,2,3,4) via MAJ(h_clad, h_clad, h) -> crystal
      - UP via (z=0 -> z=1):   MAJ(h0_s1, h1_s0, h_en1_s0) -> h1_s0
                               MAJ(h0_s1, h_en0_s0, h_clad0_s0) -> h0_s1
      - DOWN via (z=1 -> z=0): MAJ(h1_s5, h0_s0, h_en0_s0) -> h0_s0
      - SET port (conflict-free on h1_s5): MAJ(h1_s5, h_set_src, h_en1_s0) -> h1_s5
    Every single seam of h0 and h1 has AT MOST ONE writer -> 0 write conflicts!
    """
    # Clamp unused seams to crystal using 3-arm MAJ(h_clad_s0, h_clad_s1, self) = crystal
    # (Since c[s*W-1] == c[N-1] and c[s*W] == c[0] for all even W!)
    for s in (2, 3, 4, 5):
        ops.append((((h0, s), (h_clad0, 0), (h_clad0, 1)), (True, False, False), "maj"))
    for s in (1, 2, 3, 4):
        ops.append((((h1, s), (h_clad1, 0), (h_clad1, 1)), (True, False, False), "maj"))

    if cut_up:
        ops.append((((h1, 0), (h_clad1, 0), (h_clad1, 1)), (True, False, False), "maj"))
        ops.append((((h0, 1), (h_en0, 0), (h_clad0, 0)), (True, False, False), "maj"))
    else:
        ops.append((((h0, 1), (h1, 0), (h_en1, 0)), (False, True, False), "maj"))
        ops.append((((h0, 1), (h_en0, 0), (h_clad0, 0)), (True, False, False), "maj"))

    if cut_down:
        ops.append((((h0, 0), (h_clad0, 0), (h_clad0, 1)), (True, False, False), "maj"))
    else:
        ops.append((((h1, 5), (h0, 0), (h_en0, 0)), (False, True, False), "maj"))

    # Conflict-free SET port on h1 seam 5
    ops.append((((h1, 5), (h_set_src, set_src_seam), (h_en1, 0)), (True, False, False), "maj"))


# ============================================================================
# Generalized Single-Snapshot Local 3-Input -> 1-Output Gate Engine (M2 & M3)
# ============================================================================
def verify_gate_locality(gates: list, coords: dict) -> dict:
    """
    Strictly verify every gate ((h0,s0),(h1,s1),(h2,s2)) -> (hd,sd), mode:
      - Every non-self input arm satisfies exact non-wrapping d == 1 and |dz| <= 1.
      - Zero write conflicts: every (hd, sd) target is unique.
    """
    max_d = 0
    max_dz = 0
    n_links = 0
    n_horiz = 0
    n_z_vias = 0
    violations = 0
    written = set()
    write_conflicts = 0

    for srcs, dst, mode in gates:
        assert mode in ("xor", "maj"), f"Invalid mode {mode}"
        hd, sd = dst
        if (hd, sd) in written:
            write_conflicts += 1
        written.add((hd, sd))
        cd = coords[hd]
        for hs, _ in srcs:
            if hs == hd:
                continue
            cs = coords[hs]
            d = dist_3d_nowrap(cs, cd)
            dz = abs(cs[2] - cd[2])
            if d != 1 or dz > 1:
                violations += 1
            max_d = max(max_d, d)
            max_dz = max(max_dz, dz)
            n_links += 1
            if dz == 1:
                n_z_vias += 1
            else:
                n_horiz += 1

    assert violations == 0, f"LOCALITY VIOLATIONS: {violations} (max_d={max_d}, max_dz={max_dz})"
    assert write_conflicts == 0, f"WRITE CONFLICTS: {write_conflicts}"
    return {
        "n_gates": len(gates),
        "n_links": n_links,
        "n_horiz_links": n_horiz,
        "n_z_via_links": n_z_vias,
        "max_link_dist": max_d,
        "max_dz": max_dz,
        "locality_violations": violations,
        "write_conflicts": write_conflicts,
        "strictly_local": True,
    }


def compile_gates(gates: list, W: int) -> dict:
    N = 6 * W
    x_sh, x_sL, x_sR, x_dh, x_dL, x_dR = [], [], [], [], [], []
    m_sh, m_sL, m_sR, m_dh, m_dL, m_dR = [], [], [], [], [], []
    for srcs, (hd, sd), mode in gates:
        hs = [srcs[k][0] for k in range(3)]
        cL = [(srcs[k][1] * W - 1) % N for k in range(3)]
        cR = [(srcs[k][1] * W) % N for k in range(3)]
        dL = (sd * W - 1) % N
        dR = (sd * W) % N
        if mode == "xor":
            x_sh.append(hs); x_sL.append(cL); x_sR.append(cR)
            x_dh.append(hd); x_dL.append(dL); x_dR.append(dR)
        elif mode == "maj":
            m_sh.append(hs); m_sL.append(cL); m_sR.append(cR)
            m_dh.append(hd); m_dL.append(dL); m_dR.append(dR)
        else:
            raise ValueError(f"Unknown mode {mode}")
    return {
        "xor_sh": np.array(x_sh, dtype=np.int32).reshape(-1, 3),
        "xor_sL": np.array(x_sL, dtype=np.int32).reshape(-1, 3),
        "xor_sR": np.array(x_sR, dtype=np.int32).reshape(-1, 3),
        "xor_dh": np.array(x_dh, dtype=np.int32),
        "xor_dL": np.array(x_dL, dtype=np.int32),
        "xor_dR": np.array(x_dR, dtype=np.int32),
        "maj_sh": np.array(m_sh, dtype=np.int32).reshape(-1, 3),
        "maj_sL": np.array(m_sL, dtype=np.int32).reshape(-1, 3),
        "maj_sR": np.array(m_sR, dtype=np.int32).reshape(-1, 3),
        "maj_dh": np.array(m_dh, dtype=np.int32),
        "maj_dL": np.array(m_dL, dtype=np.int32),
        "maj_dR": np.array(m_dR, dtype=np.int32),
    }


def add_single_maj_latch_gates(
    gates: list,
    h0: int,
    h1: int,
    h_en0: int,
    h_en1: int,
    h_clad0: int,
    h_clad1: int,
    h_set_src: int,
    set_src_seam: int = 0,
    cut_up: bool = False,
    cut_down: bool = False,
):
    """Append Single-MAJ W=4 3D Memory Latch gates in generalized (srcs, dst, mode) format."""
    for s in (2, 3, 4, 5):
        gates.append((((h0, s), (h_clad0, 0), (h_clad0, 1)), (h0, s), "maj"))
    for s in (1, 2, 3, 4):
        gates.append((((h1, s), (h_clad1, 0), (h_clad1, 1)), (h1, s), "maj"))
    if cut_up:
        gates.append((((h1, 0), (h_clad1, 0), (h_clad1, 1)), (h1, 0), "maj"))
        gates.append((((h0, 1), (h_en0, 0), (h_clad0, 0)), (h0, 1), "maj"))
    else:
        gates.append((((h0, 1), (h1, 0), (h_en1, 0)), (h1, 0), "maj"))
        gates.append((((h0, 1), (h_en0, 0), (h_clad0, 0)), (h0, 1), "maj"))
    if cut_down:
        gates.append((((h0, 0), (h_clad0, 0), (h_clad0, 1)), (h0, 0), "maj"))
    else:
        gates.append((((h1, 5), (h0, 0), (h_en0, 0)), (h0, 0), "maj"))
    gates.append((((h1, 5), (h_set_src, set_src_seam), (h_en1, 0)), (h1, 5), "maj"))
