#!/usr/bin/env python3
"""
chiral_hex_p4_core.py — Shared Pure 2-State {0, 1} Chiral Hex 3D Autonomous CA Engine (Phase 4)
===============================================================================================
Author: Jamie McGhee

HARD INVARIANTS ENFORCED:
  1. Pure 2-state binary dynamics: every cell state is strictly uint8 in {0, 1}.
  2. Pure Rule 30 (L ^ (g | R)) and Rule 86 (R ^ (g | L)) sector dynamics only.
  3. Single-snapshot synchronous parallel junction pass: ONE canonical compiled gate table
     per experiment. Every static local 3-arm XOR/MAJ gate reads ONLY from snap = nxt.copy()
     and writes to a unique (hex_id, seam) with ZERO write conflicts and ZERO intra-tick cascades.
  4. Strictly local non-wrapping links: every inter-hex read->write pair satisfies exact
     3D axial hex-stack distance d == 1 and |dz| <= 1 (zero torus wraps, zero teleports).
  5. ZERO interior host-driven control ports: verify_perimeter_only_ports() hard-asserts
     that 100% of host-driven hexes lie strictly on the XY outer perimeter
     (q == 0 or q == L_q - 1 or r == 0 or r == L_r - 1).
     Static autonomous ~c (101010...) reference hexes and ROM fixed-point cells are period-1
     fixed points of pure Rule 30 / Rule 86 initialized at t = 0 and never driven by the host.
  6. Live 3D stacked lattice with live horizontal background Y-junctions across all
     unused hexes including an untouched live bystander floor (z = Z - 1).
"""

import hashlib
import heapq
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
    """Static period-1 fixed point c = 010101... (logical 0)."""
    return np.array([i % 2 for i in range(N)], dtype=np.uint8)


def make_anticrystal(N: int) -> np.ndarray:
    """Static period-1 fixed point ~c = 101010... (logical 1) of pure Rule 30 / Rule 86."""
    return (make_crystal(N) ^ 1).astype(np.uint8)


def make_alt_mask(W: int, n_sectors: int = 6) -> np.ndarray:
    m = np.zeros(n_sectors * W, dtype=bool)
    for k in range(n_sectors):
        m[k * W:(k + 1) * W] = (k % 2 == 0)
    return m


def build_rect_3d_torus(L_q: int, L_r: int, Z: int):
    """Build Z stacked L_q x L_r hexagonal torus floors (H = Z * L_q * L_r)."""
    H_floor = L_q * L_r
    H = Z * H_floor

    def hid3(q: int, r: int, z: int) -> int:
        assert 0 <= q < L_q and 0 <= r < L_r and 0 <= z < Z, f"Out of bounds: {(q, r, z)}"
        return z * H_floor + q + L_q * r

    def hid3_wrap(q: int, r: int, z: int) -> int:
        assert 0 <= z < Z
        return z * H_floor + (q % L_q) + L_q * (r % L_r)

    coords = {hid3(q, r, z): (q, r, z) for z in range(Z) for r in range(L_r) for q in range(L_q)}
    y_all = []
    for z in range(Z):
        for r in range(L_r):
            for q in range(L_q):
                y_all.append(((hid3_wrap(q, r, z), 1), (hid3_wrap(q + 1, r, z), 3), (hid3_wrap(q, r + 1, z), 5)))
                y_all.append(((hid3_wrap(q, r, z), 2), (hid3_wrap(q, r + 1, z), 0), (hid3_wrap(q - 1, r + 1, z), 4)))
    return H, hid3, coords, y_all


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


def verify_perimeter_only_ports(port_hids: list, coords: dict, L_q: int, L_r: int) -> dict:
    """
    HARD ASSERTION: Every single host-driven port MUST lie strictly on the XY outer perimeter
    (q == 0 or q == L_q - 1 or r == 0 or r == L_r - 1). Zero interior taps permitted!
    """
    perim = []
    interior = []
    for h in sorted(set(port_hids)):
        q, r, z = coords[h]
        if q == 0 or q == L_q - 1 or r == 0 or r == L_r - 1:
            perim.append((q, r, z))
        else:
            interior.append((q, r, z))
    assert len(interior) == 0, f"INTERIOR HOST PORTS FORBIDDEN! Found {len(interior)}: {interior}"
    return {
        "total_host_ports": len(perim) + len(interior),
        "perimeter_ports": len(perim),
        "interior_ports": len(interior),
        "perimeter_port_coords": [list(p) for p in perim],
        "perimeter_only": True,
    }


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
    """Compile generalized 3-input -> 1-output local gates into vectorized NumPy index arrays."""
    N = 6 * W
    x_sh, x_sL, x_sR, x_dh, x_dL, x_dR = [], [], [], [], [], []
    m_sh, m_sL, m_sR, m_dh, m_dL, m_dR = [], [], [], [], [], []
    for srcs, dst, mode in gates:
        hs = [srcs[k][0] for k in range(3)]
        cL = [(srcs[k][1] * W - 1) % N for k in range(3)]
        cR = [(srcs[k][1] * W) % N for k in range(3)]
        hd, sd = dst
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


def compiled_gate_table_sha256(compiled: dict) -> str:
    """Compute a deterministic SHA-256 fingerprint over the entire compiled gate table."""
    h = hashlib.sha256()
    for key in sorted(compiled.keys()):
        arr = np.ascontiguousarray(compiled[key])
        h.update(key.encode("ascii"))
        h.update(str(arr.shape).encode("ascii"))
        h.update(arr.tobytes())
    return h.hexdigest()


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
      2. Perimeter port drives (ONLY XY-perimeter ports; empty dict during autonomous run).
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

    if hs_bg.shape[0] > 0:
        bL = snap[hs_bg, cL_bg]
        bR = snap[hs_bg, cR_bg]
        vL = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        vR = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]
        nxt[hs_bg, cL_bg] = vL[:, None]
        nxt[hs_bg, cR_bg] = vR[:, None]

    if compiled["xor_dh"].shape[0] > 0:
        bL = snap[compiled["xor_sh"], compiled["xor_sL"]]
        bR = snap[compiled["xor_sh"], compiled["xor_sR"]]
        nxt[compiled["xor_dh"], compiled["xor_dL"]] = bL[:, 0] ^ bL[:, 1] ^ bL[:, 2]
        nxt[compiled["xor_dh"], compiled["xor_dR"]] = bR[:, 0] ^ bR[:, 1] ^ bR[:, 2]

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


def add_wire_6seam_cladfree(gates: list, dst_h: int, src_h: int, src_seam: int = 0):
    """Copy (src_h, src_seam) to all 6 seams of dst_h via XOR(a, a, a) = a (zero cladding)."""
    for s in range(6):
        gates.append((((src_h, src_seam),) * 3, (dst_h, s), "xor"))


def add_wire_6seam(gates: list, dst_h: int, src_h: int, src_seam: int, clad_h: int):
    """Copy (src_h, src_seam) to all 6 seams of dst_h via XOR(src, clad_0, clad_1)."""
    for s in range(6):
        gates.append((((src_h, src_seam), (clad_h, 0), (clad_h, 1)), (dst_h, s), "xor"))


def add_not_6seam(gates: list, dst_h: int, src_h: int, src_seam: int, cbar_h: int, clad_h: int):
    """Invert (src_h, src_seam) to all 6 seams of dst_h via XOR(src, ~c, c)."""
    for s in range(6):
        gates.append((((src_h, src_seam), (cbar_h, 0), (clad_h, 0)), (dst_h, s), "xor"))


def add_and_6seam(gates: list, dst_h: int, src_a: tuple, src_b: tuple, clad_h: int):
    """Compute AND(src_a, src_b) = MAJ(src_a, src_b, c) on all 6 seams of dst_h."""
    for s in range(6):
        gates.append(((src_a, src_b, (clad_h, 0)), (dst_h, s), "maj"))


def add_or_6seam(gates: list, dst_h: int, src_a: tuple, src_b: tuple, cbar_h: int):
    """Compute OR(src_a, src_b) = MAJ(src_a, src_b, ~c) on all 6 seams of dst_h."""
    for s in range(6):
        gates.append(((src_a, src_b, (cbar_h, 0)), (dst_h, s), "maj"))


def add_xor_6seam(gates: list, dst_h: int, src_a: tuple, src_b: tuple, clad_h: int):
    """Compute XOR(src_a, src_b) = XOR(src_a, src_b, c) on all 6 seams of dst_h."""
    for s in range(6):
        gates.append(((src_a, src_b, (clad_h, 0)), (dst_h, s), "xor"))


def route_dijkstra_3d(
    start: tuple,
    goal: tuple,
    blocked: set,
    L_q: int,
    L_r: int,
    z_max: int = 1,
    pref_z: int = 0,
    halo: set = None,
    z_penalty: int = 0,
    halo_penalty: int = 0,
):
    """Deterministic strictly-local (d=1, dz<=1) 3D Dijkstra router on floors z in {0..z_max}."""
    halo = halo or set()
    pq = [(0, 0, start, [])]
    best = {start: 0}
    while pq:
        cost, hops, cur, path = heapq.heappop(pq)
        if cost > best.get(cur, 10**9):
            continue
        q, r, z = cur
        nbs = []
        for dq, dr in HEX_DIRS:
            nq, nr = q + dq, r + dr
            if 0 <= nq < L_q and 0 <= nr < L_r:
                nbs.append((nq, nr, z))
        for dz in (-1, 1):
            nz = z + dz
            if 0 <= nz <= z_max:
                nbs.append((q, r, nz))
        for nb in nbs:
            if nb == goal:
                return path
            if nb in blocked:
                continue
            sc = 1 + (halo_penalty if nb in halo else 0) + (z_penalty if nb[2] != pref_z else 0)
            nc = cost + sc
            if nc < best.get(nb, 10**9):
                best[nb] = nc
                heapq.heappush(pq, (nc, hops + 1, nb, path + [nb]))
    return None


def make_regular_hexagon(q0: int, r0: int, side: int):
    """
    Build a closed (6 * side)-hex d=1 regular hexagonal ring.
    Every corner has a gentle 120-deg hex bend (zero acute 60-deg corners).
    """
    dirs = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    ring = []
    q, r = q0, r0
    for dq, dr in dirs:
        for _ in range(side):
            ring.append((q, r))
            q += dq
            r += dr
    assert len(ring) == 6 * side and (q, r) == (q0, r0)
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        assert hex_dist_2d_nowrap(a[0], a[1], b[0], b[1]) == 1, f"Non-d1 step {a}->{b}"
    return ring
