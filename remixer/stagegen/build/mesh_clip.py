# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Hide triangles of a cooked (non-Nanite) UStaticMesh without changing any
buffer size: dropped triangles are rewritten as degenerate (all three indices
equal), which the GPU skips.

Per LOD the cooked render data holds, inline: position buffer (stride 12,
float32 cm) -> tangents -> UVs -> colours -> index buffer -> depth-only index
buffer. Index buffers are serialised as `u32 b32Bit` + bulk array
(`u32 elem_size=1`, `i32 byte_count`, bytes). Every index buffer found after a
LOD's positions is clipped by triangle centroid, so the depth prepass and
shadows match what is drawn.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

import numpy as np

from ..extract.zen import Package


@dataclass
class Lod:
    pos_off: int  # offset of the vertex data inside the export
    n: int
    index_bufs: list  # [(data_offset, byte_count, width)]


def _vertex_end(b: bytes, p0: int, n: int) -> int:
    """Where a LOD's vertex data (positions, tangents, UVs, colours) ends, from the buffers' own headers;
    the positions' end if the headers don't add up. Index buffers are searched from here: with many UV
    channels (Monte Carlo: 5) the UV and colour data hold runs that look like small index buffers, and
    clipping those would overwrite vertex data and the colour buffer's header."""
    j = p0 + 12 * n
    try:
        num_tex, nv, _, _ = struct.unpack_from("<IIII", b, j + 2)
        te, tc = struct.unpack_from("<iI", b, j + 18)
        if nv != n or tc != n or te not in (8, 16) or not 1 <= num_tex <= 8:
            return j
        j += 26 + te * tc
        ue, uc = struct.unpack_from("<iI", b, j)
        if ue not in (4, 8) or uc != n * num_tex:
            return p0 + 12 * n
        j += 8 + ue * uc + 2
        _, cn = struct.unpack_from("<II", b, j)
        j += 8
        if cn:
            ce, cc = struct.unpack_from("<iI", b, j)
            if ce != 4 or cc != cn:
                return p0 + 12 * n
            j += 8 + ce * cc
    except struct.error:
        return p0 + 12 * n
    return j if j <= len(b) else p0 + 12 * n


def find_lods(b: bytes) -> list[Lod]:
    pos = []
    i = 0
    while True:
        i = b.find(b"\x0c\x00\x00\x00", i)
        if i < 0 or i + 16 > len(b):
            break
        st, n, es, n2 = struct.unpack_from("<IIII", b, i)
        # LODs shrink but never below a few dozen vertices; tiny matches are
        # coincidences inside tangent/UV data
        if (
            st == 12
            and es == 12
            and n == n2
            and (3 if not pos else 24) <= n < 20_000_000
            and i + 16 + 12 * n <= len(b)
            and (not pos or n <= pos[-1][1])
        ):
            pos.append((i + 16, n))
            i += 16 + 12 * n
            continue
        i += 1
    lods = []
    for k, (p0, n) in enumerate(pos):
        end = pos[k + 1][0] - 16 if k + 1 < len(pos) else len(b)
        j = _vertex_end(b, p0, n)
        if j > end:
            j = p0 + 12 * n
        bufs = []
        while True:
            q = b.find(b"\x01\x00\x00\x00", j + 4, end - 8)  # elem_size == 1
            if q < 0:
                break
            j = q - 4
            b32, es, cnt = struct.unpack_from("<IIi", b, j)
            if b32 in (0, 1) and cnt > 0 and j + 12 + cnt <= end:
                w = 4 if b32 else 2
                if cnt % (3 * w) == 0:
                    a = np.frombuffer(b, "<u4" if w == 4 else "<u2", cnt // w, j + 12)
                    if len(a) and int(a.max()) < n:
                        bufs.append((j + 12, cnt, w))
                        j += 12 + cnt - 4
                        continue
            j += 1
        lods.append(Lod(p0, n, bufs))
    return lods


def clip_mesh_payload(b: bytes, keep_fn, whole: bool = False) -> tuple[bytes, dict]:
    """keep_fn(centroids_cm (T,3) in mesh-local space) -> bool mask (T,);
    whole: keep_fn gets the triangles' corners (T,3,3) instead."""
    out = bytearray(b)
    stats = {"lods": 0, "tris": 0, "dropped": 0, "bufs": 0}
    lods = find_lods(b)
    if not lods or any(len(l.index_bufs) == 0 for l in lods):
        raise ValueError(f"mesh layout not understood: LODs {[(l.n, len(l.index_bufs)) for l in lods]}")
    for lod in lods:
        P = np.frombuffer(b, "<f4", 3 * lod.n, lod.pos_off).reshape(-1, 3).astype(np.float64)
        stats["lods"] += 1
        for off, cnt, w in lod.index_bufs:
            dt = "<u4" if w == 4 else "<u2"
            tri = np.frombuffer(b, dt, cnt // w, off).reshape(-1, 3).copy()
            keep = np.asarray(keep_fn(P[tri] if whole else P[tri].mean(1)), bool)
            tri[~keep] = tri[~keep][:, :1]
            out[off : off + cnt] = tri.astype(dt).tobytes()
            stats["bufs"] += 1
            stats["tris"] += len(tri)
            stats["dropped"] += int((~keep).sum())
    return bytes(out), stats


def tris_above(T: np.ndarray, pts: np.ndarray, margin: float) -> np.ndarray:
    """Triangles (T,3,3) whose surface lies above any of the points (N,3) by
    more than -margin (i.e. higher than point z - margin) where the point is
    inside the triangle seen from above. Units as given."""
    from scipy.spatial import cKDTree

    bad = np.zeros(len(T), bool)
    if not len(T) or not len(pts):
        return bad
    C = T[:, :, :2].mean(1)
    R = np.linalg.norm(T[:, :, :2] - C[:, None], axis=2).max(1)
    tree = cKDTree(pts[:, :2])
    for i in np.flatnonzero(R > 0):
        ii = tree.query_ball_point(C[i], R[i])
        if not ii:
            continue
        q = pts[ii]
        a, b_, c = T[i]
        v0, v1, v2 = b_[:2] - a[:2], c[:2] - a[:2], q[:, :2] - a[:2]
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if den == 0:
            continue
        u = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den
        v = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        if inside.any():
            z = a[2] + u * (b_[2] - a[2]) + v * (c[2] - a[2])
            bad[i] = bool((z[inside] > q[inside, 2] - margin).any())
    return bad


def lower_under(b: bytes, to_world, z_to_local, pts: np.ndarray, margin: float) -> tuple[bytes, int]:
    """Lower the corners of every triangle whose surface lies above one of
    the points (N,3, world) until it is `margin` below the lowest point it
    covers (all LODs). Lowering only moves surfaces down, so no triangle ends
    up above a point; unlike dropping triangles it leaves no gaps.
    to_world(P local (N,3)) -> world (N,3); z_to_local(z world, P local) ->
    local z. Returns (payload, corners lowered)."""
    from scipy.spatial import cKDTree

    out = bytearray(b)
    moved = 0
    tree = cKDTree(pts[:, :2]) if len(pts) else None
    for lod in find_lods(b):
        P = np.frombuffer(b, "<f4", 3 * lod.n, lod.pos_off).reshape(-1, 3).astype(np.float64)
        Wp = to_world(P)
        ceil = np.full(len(P), np.inf)
        for off, cnt, w in lod.index_bufs:
            tri = np.frombuffer(b, "<u4" if w == 4 else "<u2", cnt // w, off).reshape(-1, 3)
            tri = tri[(tri[:, 0] != tri[:, 1]) | (tri[:, 1] != tri[:, 2])]
            if tree is None or not len(tri):
                continue
            T = Wp[tri]
            C = T[:, :, :2].mean(1)
            R = np.linalg.norm(T[:, :, :2] - C[:, None], axis=2).max(1)
            for i in np.flatnonzero(R > 0):
                ii = np.asarray(tree.query_ball_point(C[i], R[i]), int)
                if not len(ii):
                    continue
                a, b_, c = T[i]
                v0, v1, v2 = b_[:2] - a[:2], c[:2] - a[:2], pts[ii, :2] - a[:2]
                den = v0[0] * v1[1] - v1[0] * v0[1]
                if den == 0:
                    continue
                u = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den
                v = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
                inside = (u >= 0) & (v >= 0) & (u + v <= 1)
                if not inside.any():
                    continue
                z = a[2] + u * (b_[2] - a[2]) + v * (c[2] - a[2])
                q = pts[ii[inside], 2]
                if (z[inside] > q - margin).any():
                    lim = float(q.min()) - margin
                    for vi in tri[i]:
                        ceil[vi] = min(ceil[vi], lim)
        low = Wp[:, 2] > ceil
        if low.any():
            Wp[low, 2] = ceil[low]
            P[low, 2] = z_to_local(Wp[low, 2], P[low])
            out[lod.pos_off : lod.pos_off + 12 * lod.n] = P.astype("<f4").tobytes()
            moved += int(low.sum())
    return bytes(out), moved


def surface_over(T: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Per point (N,3): the most a triangle (T,3,3) above it (seen from above)
    lies over the point's z; -inf where no triangle covers it."""
    from scipy.spatial import cKDTree

    out = np.full(len(pts), -np.inf)
    if not len(T) or not len(pts):
        return out
    C = T[:, :, :2].mean(1)
    R = np.linalg.norm(T[:, :, :2] - C[:, None], axis=2).max(1)
    tree = cKDTree(pts[:, :2])
    # (many triangles at a time, each step as it was for one: the same numbers to the last bit)
    v0, v1 = T[:, 1, :2] - T[:, 0, :2], T[:, 2, :2] - T[:, 0, :2]
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    todo = np.flatnonzero((R > 0) & (den != 0))
    for at in range(0, len(todo), 20000):
        tri = todo[at : at + 20000]
        hits = tree.query_ball_point(C[tri], R[tri])
        n = np.fromiter(map(len, hits), np.int64, len(hits))
        if not n.sum():
            continue
        ii = np.fromiter((x for h in hits for x in h), np.int64, int(n.sum()))
        t = np.repeat(tri, n)
        a, e0, e1, dt = T[t, 0], v0[t], v1[t], den[t]
        v2 = pts[ii, :2] - a[:, :2]
        u = (v2[:, 0] * e1[:, 1] - e1[:, 0] * v2[:, 1]) / dt
        v = (e0[:, 0] * v2[:, 1] - v2[:, 0] * e0[:, 1]) / dt
        inside = (u >= 0) & (v >= 0) & (u + v <= 1)
        z = a[:, 2] + u * (T[t, 1, 2] - a[:, 2]) + v * (T[t, 2, 2] - a[:, 2])
        k = ii[inside]
        np.maximum.at(out, k, z[inside] - pts[k, 2])
    return out


def displace_payload(b: bytes, dz_fn) -> tuple[bytes, float]:
    """Move vertices vertically in every LOD: dz_fn(positions_cm (N,3) mesh-local) -> dz_cm (N,).
    Returns the payload and the largest |dz| applied (cm)."""
    out = bytearray(b)
    mx = 0.0
    for lod in find_lods(b):
        P = np.frombuffer(b, "<f4", 3 * lod.n, lod.pos_off).reshape(-1, 3).astype(np.float64)
        dz = np.asarray(dz_fn(P), np.float64)
        if not np.any(dz):
            continue
        mx = max(mx, float(np.abs(dz).max()))
        P[:, 2] += dz
        out[lod.pos_off : lod.pos_off + 12 * lod.n] = P.astype("<f4").tobytes()
    return bytes(out), mx


def warp_payload(b: bytes, fn) -> tuple[bytes, float]:
    """Move vertices in every LOD: fn(positions_cm (N,3) mesh-local) -> new
    positions (N,3). The mesh bounds (FBoxSphereBounds copies) grow to contain
    the moved vertices. Returns the payload and the largest move (cm)."""
    from .hlod import _bounds_offsets, _extent_only_offsets

    out = bytearray(b)
    mx = 0.0
    lods = find_lods(b)
    lo0 = hi0 = lo1 = hi1 = None
    for li, lod in enumerate(lods):
        P = np.frombuffer(b, "<f4", 3 * lod.n, lod.pos_off).reshape(-1, 3).astype(np.float64)
        Q = np.asarray(fn(P), np.float64)
        d = np.linalg.norm(Q - P, axis=1)
        if not len(d) or not np.any(d):
            continue
        mx = max(mx, float(d.max()))
        out[lod.pos_off : lod.pos_off + 12 * lod.n] = Q.astype("<f4").tobytes()
        if li == 0:
            lo0, hi0, lo1, hi1 = P.min(0), P.max(0), Q.min(0), Q.max(0)
    if lo0 is not None and lods:
        nlo, nhi = np.minimum(lo0, lo1), np.maximum(hi0, hi1)
        full = _bounds_offsets(b, lo0, hi0, lods[0].pos_off)
        for k in full:
            ctr, ext = (nlo + nhi) / 2, (nhi - nlo) / 2
            struct.pack_into("<3d", out, k, *ctr)
            struct.pack_into("<3d", out, k + 24, *ext)
            struct.pack_into("<d", out, k + 48, float(np.linalg.norm(ext)))
        for k in _extent_only_offsets(b, lo0, hi0, lods[0].pos_off, full):
            ext = np.maximum(np.abs(nlo), np.abs(nhi))  # the origin stays 0: a box centred on it
            struct.pack_into("<3d", out, k, *ext)
            struct.pack_into("<d", out, k + 24, float(np.linalg.norm(ext)))
    return bytes(out), mx


def mesh_export_index(pk: Package) -> int:
    """The UStaticMesh export (the largest one that is not the BodySetup)."""
    cands = [(e.serial_size, i) for i, e in enumerate(pk.exports) if not e.name.startswith("BodySetup")]
    return max(cands)[1]
