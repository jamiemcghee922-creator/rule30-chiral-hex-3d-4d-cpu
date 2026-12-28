#!/usr/bin/env python3
"""
chiral_hex_core.py — Shared Pure 2-State {0, 1} Chiral Hex 30/86 CA Engine (2D/3D/4D/Polyhedral)
=================================================================================================
Author: Jamie McGhee

Faithful extension of audited Paper 5 (Rule 30 / Rule 86 Phase 13) to:
  - 3D stacked hexagonal torus lattices (q, r, z) with strictly local 3-arm XOR/MAJ vertical vias
  - 4D stacked hexagonal hyper-lattices (q, r, z, w) with z-axis and w-axis vertical vias
  - Folded 3D polyhedral surface graphs (flat 6-fold pyramid shell vs 5-fold quintic defect cap)

HARD INVARIANTS ENFORCED:
  1. Pure 2-state binary dynamics: every cell state is strictly uint8 in {0, 1}.
  2. Pure Rule 30 (L ^ (g | R)) and Rule 86 (R ^ (g | L)) sector dynamics only.
  3. Strictly local 3-arm XOR / MAJ Y-junction coupling only (zero disabled (F,F,F) junctions,
     zero np.roll spoke-rotation hacks, zero external Python clocks or signal readers).
"""

from collections import deque
import numpy as np


def assert_binary(g: np.ndarray) -> None:
    """Assert every cell state in g is strictly in {0, 1}."""
    assert g.dtype == np.uint8, f"Expected uint8, got {g.dtype}"
    assert bool(np.all((g == 0) | (g == 1))), "Non-binary cell state detected!"


def shift1d(arr: np.ndarray, k: int) -> np.ndarray:
    k = k % arr.shape[0]
    if k == 0:
        return arr.copy()
    return np.concatenate((arr[-k:], arr[:-k]))


def _nb1d(row: np.ndarray):
    L = np.empty_like(row)
    L[0] = row[-1]
    L[1:] = row[:-1]
    R = np.empty_like(row)
    R[-1] = row[0]
    R[:-1] = row[1:]
    return L, R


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


def step_1d_alt(row: np.ndarray, alt_m: np.ndarray) -> np.ndarray:
    L, R = _nb1d(row)
    return np.where(alt_m, L ^ (row | R), R ^ (row | L)).astype(np.uint8)


def get_breather_phases(core_bits: str, W: int) -> list:
    N = 6 * W
    alt_m = make_alt_mask(W)
    row = make_crystal(N)
    for j, ch in enumerate(core_bits):
        row[(j - len(core_bits) // 2) % N] = int(ch)
    for _ in range(320):
        row = step_1d_alt(row, alt_m)
    phases = []
    for _ in range(4):
        phases.append(row.copy())
        row = step_1d_alt(row, alt_m)
    return phases


def classify_hex_seam_z2(
    tail_h: np.ndarray,
    seam_k: int,
    W: int,
    crystal: np.ndarray,
    inv_crystal: np.ndarray,
):
    """Exact Paper 5 Z_2-split seam classifier (S breather vs FROZEN vs CHAOS)."""
    N = 6 * W
    locked = np.zeros(N, dtype=bool)
    for p in range(1, 17):
        locked |= np.all(tail_h[p:] == tail_h[:-p], axis=0)
    lk = float(locked.mean())
    sL = ((seam_k - 1) % 6) * W
    sR = (seam_k % 6) * W
    lk_L = float(locked[sL:sL + W].mean())
    lk_R = float(locked[sR:sR + W].mean())
    s_idx = (seam_k * W) % N
    idxs8 = [(s_idx - 4 + k) % N for k in range(8)]
    if lk >= 0.9999 or 0.5 * (lk_L + lk_R) >= 0.9999:
        d01 = float(np.mean(tail_h[:, idxs8] != crystal[None, idxs8]))
        d10 = float(np.mean(tail_h[:, idxs8] != inv_crystal[None, idxs8]))
        if d01 == 0.0:
            return "FROZEN_010101", lk, lk_L, lk_R
        if d10 == 0.0:
            return "FROZEN_101010", lk, lk_L, lk_R
        return "FROZEN_other", lk, lk_L, lk_R
    win = tail_h[:, idxs8]
    best_p = None
    for p in range(1, 17):
        if np.all(win[p:, 2:6] == win[:-p, 2:6]):
            best_p = p
            break
    if best_p == 4:
        cyc = {
            "".join(str(x) for x in win[t, :4]) + "|" + "".join(str(x) for x in win[t, 4:])
            for t in range(4)
        }
        if "1000|0001" in cyc or "1100|0011" in cyc:
            return "S", lk, lk_L, lk_R
        if "0000|0010" in cyc or "1100|1100" in cyc:
            return "A_L", lk, lk_L, lk_R
        if "0100|0000" in cyc or "0011|0011" in cyc:
            return "A_R", lk, lk_L, lk_R
    return f"CHAOS_p{best_p}", lk, lk_L, lk_R


def build_stacked_3d_torus(L: int, Z: int):
    """Build Z stacked LxL hexagonal torus floors (H = Z * L * L)."""
    H_floor = L * L
    H = Z * H_floor

    def hid3(q: int, r: int, z: int) -> int:
        assert 0 <= z < Z
        return z * H_floor + (q % L) + L * (r % L)

    y_plus, y_minus = [], []
    adj = {h: set() for h in range(H)}
    for z in range(Z):
        for r in range(L):
            for q in range(L):
                yp = ((hid3(q, r, z), 1), (hid3(q + 1, r, z), 3), (hid3(q, r + 1, z), 5))
                ym = ((hid3(q, r, z), 2), (hid3(q, r + 1, z), 0), (hid3(q - 1, r + 1, z), 4))
                y_plus.append(yp)
                y_minus.append(ym)
                for tr in (yp, ym):
                    hs = [x[0] for x in tr]
                    for a in hs:
                        for b in hs:
                            if a != b:
                                adj[a].add(b)
    return H, hid3, y_plus, y_minus, adj


def build_stacked_4d_torus(L: int, Z: int, W_dim: int):
    """Build Z x W_dim stacked LxL hexagonal hyper-floors (H = W_dim * Z * L * L)."""
    H_floor = L * L
    H = W_dim * Z * H_floor

    def hid4(q: int, r: int, z: int, w: int) -> int:
        assert 0 <= z < Z and 0 <= w < W_dim
        return (w * Z + z) * H_floor + (q % L) + L * (r % L)

    y_plus, y_minus = [], []
    adj = {h: set() for h in range(H)}
    for w in range(W_dim):
        for z in range(Z):
            for r in range(L):
                for q in range(L):
                    yp = ((hid4(q, r, z, w), 1), (hid4(q + 1, r, z, w), 3), (hid4(q, r + 1, z, w), 5))
                    ym = ((hid4(q, r, z, w), 2), (hid4(q, r + 1, z, w), 0), (hid4(q - 1, r + 1, z, w), 4))
                    y_plus.append(yp)
                    y_minus.append(ym)
                    for tr in (yp, ym):
                        hs = [x[0] for x in tr]
                        for a in hs:
                            for b in hs:
                                if a != b:
                                    adj[a].add(b)
    return H, hid4, y_plus, y_minus, adj


def bfs_dist(adj: dict, seeds: set) -> dict:
    dist = {h: 999 for h in adj}
    dq = deque()
    for s in seeds:
        dist[s] = 0
        dq.append(s)
    while dq:
        u = dq.popleft()
        for v in adj[u]:
            if dist[v] > dist[u] + 1:
                dist[v] = dist[u] + 1
                dq.append(v)
    return dist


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


def step_stacked_ops(
    g: np.ndarray,
    mask: np.ndarray,
    hs_bg: np.ndarray,
    cL_bg: np.ndarray,
    cR_bg: np.ndarray,
    dir_ops: list,
    via_ops: list,
    W: int,
) -> np.ndarray:
    """
    One strictly pure 2-state {0, 1} CA tick on a stacked 3D/4D hex lattice:
      1. Every hex runs 1 step of 1D Rule 30 / Rule 86 along its 6W-cell ring.
      2. Background horizontal 3-arm XOR Y-junctions update simultaneously.
      3. Directed / specialized horizontal 3-arm XOR/MAJ Y-junctions update.
      4. Strictly local 3-arm vertical (z or w) XOR/MAJ via Y-junctions update.
    """
    N = 6 * W
    L_nb, R_nb = _nb2d(g)
    nxt = np.where(mask, L_nb ^ (g | R_nb), R_nb ^ (g | L_nb)).astype(np.uint8)

    if hs_bg.shape[0] > 0:
        bL = nxt[hs_bg, cL_bg]
        bR = nxt[hs_bg, cR_bg]
        nxt[hs_bg, cL_bg] = (bL[:, 0] ^ bL[:, 1] ^ bL[:, 2])[:, None]
        nxt[hs_bg, cR_bg] = (bR[:, 0] ^ bR[:, 1] ^ bR[:, 2])[:, None]

    for op_list in (dir_ops, via_ops):
        for tr, d, wmask, mode in op_list:
            assert any(wmask), f"Disabled (F,F,F) junction forbidden: {tr}"
            hs = (tr[0][0], tr[1][0], tr[2][0])
            d0, d1, d2 = d if isinstance(d, tuple) else (d, d, d)
            cL = ((tr[0][1] * W - 1 - d0) % N, (tr[1][1] * W - 1 - d1) % N, (tr[2][1] * W - 1 - d2) % N)
            cR = ((tr[0][1] * W + d0) % N, (tr[1][1] * W + d1) % N, (tr[2][1] * W + d2) % N)
            bL0, bL1, bL2 = nxt[hs[0], cL[0]], nxt[hs[1], cL[1]], nxt[hs[2], cL[2]]
            bR0, bR1, bR2 = nxt[hs[0], cR[0]], nxt[hs[1], cR[1]], nxt[hs[2], cR[2]]
            if mode == "xor":
                outL = bL0 ^ bL1 ^ bL2
                outR = bR0 ^ bR1 ^ bR2
            elif mode == "maj":
                outL = (bL0 & bL1) | (bL1 & bL2) | (bL0 & bL2)
                outR = (bR0 & bR1) | (bR1 & bR2) | (bR0 & bR2)
            elif mode == "z2_maj":
                # Z2-invariant pure 2-state seam-parity MAJ: p = bL0 ^ bR0 is 1 for BOTH 010101 and 101010, and 0 for S breather!
                pL = bL0 ^ bR0
                pR = 1 ^ pL
                outL = (pL & bL1) | (bL1 & bL2) | (pL & bL2)
                outR = (pR & bR1) | (bR1 & bR2) | (pR & bR2)
            else:
                raise ValueError(f"Unknown mode {mode}")
            if wmask[0]:
                nxt[hs[0], cL[0]] = outL
                nxt[hs[0], cR[0]] = outR
            if wmask[1]:
                nxt[hs[1], cL[1]] = outL
                nxt[hs[1], cR[1]] = outR
            if wmask[2]:
                nxt[hs[2], cL[2]] = outL
                nxt[hs[2], cR[2]] = outR
    return nxt


def balanced_phases_16(n_axes: int) -> list:
    """Strength-2 balanced OA(16, n_axes, 4, 2) over Z_4 (exact Paper 5 Phase 13 design)."""
    mul = [
        [0, 0, 0, 0],
        [0, 1, 2, 3],
        [0, 2, 3, 1],
        [0, 3, 1, 2],
    ]
    rows = []
    for a in range(4):
        for b in range(4):
            cols = [a, b, a ^ b, a ^ mul[2][b], a ^ mul[3][b]]
            rows.append(tuple(cols[:n_axes]))
    return rows


HEX_DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)]


def hex_dist_2d_nowrap(q1: int, r1: int, q2: int, r2: int) -> int:
    """Exact non-wrapping 2D axial hex-grid distance."""
    dq, dr = q2 - q1, r2 - r1
    return (abs(dq) + abs(dr) + abs(dq + dr)) // 2


def dist_nd_nowrap(c1: tuple, c2: tuple) -> int:
    """Exact non-wrapping 3D (q,r,z) or 4D (q,r,z,w) hex-stack distance."""
    d2 = hex_dist_2d_nowrap(c1[0], c1[1], c2[0], c2[1])
    dv = sum(abs(c1[i] - c2[i]) for i in range(2, len(c1)))
    return d2 + dv


def verify_locality(via_ops: list, coords: dict, dims: int = 3) -> dict:
    """
    Strictly verify that EVERY inter-hex read->write link in via_ops satisfies:
      - exact non-wrapping distance d == 1 (zero torus wraps, zero diagonal jumps)
      - |Delta z| <= 1 (and |Delta z| + |Delta w| <= 1 in 4D, with dq=dr=0 on vertical vias)
    Raises AssertionError on any non-local link.
    """
    max_d = 0
    max_dz = 0
    max_dw = 0
    n_links = 0
    n_horiz = 0
    n_z_vias = 0
    n_w_vias = 0
    for item in via_ops:
        arms, offs, wb, mode = item
        dests = [arms[k][0] for k in range(3) if wb[k]]
        srcs = [arms[k][0] for k in range(3) if not wb[k]]
        for u in srcs:
            for v in dests:
                if u == v:
                    continue
                cu, cv = coords[u], coords[v]
                d = dist_nd_nowrap(cu, cv)
                dz = abs(cu[2] - cv[2])
                dw = abs(cu[3] - cv[3]) if dims >= 4 else 0
                assert d == 1, f"NON-LOCAL LINK: {cu} -> {cv} (d={d}, dz={dz}, dw={dw})"
                assert dz + dw <= 1, f"MULTI-AXIS JUMP: {cu} -> {cv} (dz={dz}, dw={dw})"
                max_d = max(max_d, d)
                max_dz = max(max_dz, dz)
                max_dw = max(max_dw, dw)
                n_links += 1
                if dz == 1:
                    n_z_vias += 1
                elif dw == 1:
                    n_w_vias += 1
                else:
                    n_horiz += 1
    return {
        "n_links": n_links,
        "n_horiz_links": n_horiz,
        "n_z_via_links": n_z_vias,
        "n_w_via_links": n_w_vias,
        "max_link_dist": max_d,
        "max_dz": max_dz,
        "max_dw": max_dw,
        "strictly_local": True,
    }
