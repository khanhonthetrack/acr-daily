# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Fill a cooked static mesh with new geometry (synthetic stages).

A level's own track tile meshes serve as templates: same package, material
and LOD structure, but every LOD gets new positions, tangent frames, UVs and
triangles. Vertex and triangle counts can't grow (the buffers keep their
size): unused vertices collapse onto the first one, unused triangles become
degenerate. The mesh bounds follow the new geometry.

Vertex data layout after a LOD's positions (as `mesh_clip._vertex_end`
reads it): strip flags (2 bytes), NumTexCoords, NumVertices, two precision
flags, the tangent bulk array (element 8: two int8x4 normals, TangentX and
TangentZ; or 16: two int16x4), the UV bulk array (element 4: half2, or 8:
float2; NumTexCoords per vertex), then colours.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

import numpy as np

from .mesh_clip import find_lods


@dataclass
class LodGeom:
    positions: np.ndarray  # (n, 3) cm, mesh-local
    normals: np.ndarray  # (n, 3) unit
    tangents: np.ndarray  # (n, 3) unit, along the U direction
    uvs: np.ndarray  # (n, 2)
    tris: np.ndarray  # (m, 3) indices into positions


@dataclass
class VertexLayout:
    tan_off: int
    tan_elem: int  # 8 or 16 bytes per vertex
    uv_off: int
    uv_elem: int  # 4 (half2) or 8 (float2) bytes per UV
    num_tex: int
    color_off: int = -1  # vertex colours (4 bytes each), -1: none


def vertex_layout(b: bytes, pos_off: int, n: int) -> VertexLayout | None:
    j = pos_off + 12 * n
    try:
        num_tex, nv, _, _ = struct.unpack_from("<IIII", b, j + 2)
        te, tc = struct.unpack_from("<iI", b, j + 18)
        if nv != n or tc != n or te not in (8, 16) or not 1 <= num_tex <= 8:
            return None
        tan_off = j + 26
        j = tan_off + te * tc
        ue, uc = struct.unpack_from("<iI", b, j)
        if ue not in (4, 8) or uc != n * num_tex:
            return None
        lay = VertexLayout(tan_off, te, j + 8, ue, num_tex)
        # colours: strip flags, (stride, count), then the bulk array (4 bytes each)
        k = j + 8 + ue * uc + 2
        _, cn = struct.unpack_from("<II", b, k)
        if cn == n:
            ce, cc = struct.unpack_from("<iI", b, k + 8)
            if ce == 4 and cc == n:
                lay.color_off = k + 16
        return lay
    except struct.error:
        return None


def capacity(b: bytes) -> list[tuple[int, int]]:
    """Per LOD: (vertices, triangles) a template can take (the smallest index buffer)."""
    return [(lod.n, min(cnt // (3 * w) for _, cnt, w in lod.index_bufs)) for lod in find_lods(b) if lod.index_bufs]


def _pack_tangents(N: np.ndarray, T: np.ndarray, elem: int) -> bytes:
    n = len(N)
    if elem == 8:
        out = np.zeros((n, 8), np.int8)
        out[:, 0:3] = np.clip(np.round(T * 127), -127, 127)
        out[:, 4:7] = np.clip(np.round(N * 127), -127, 127)
        out[:, 7] = 127  # binormal sign
        return out.tobytes()
    out = np.zeros((n, 8), "<i2")
    out[:, 0:3] = np.clip(np.round(T * 32767), -32767, 32767)
    out[:, 4:7] = np.clip(np.round(N * 32767), -32767, 32767)
    out[:, 7] = 32767
    return out.tobytes()


def fill_payload(b: bytes, geoms: list[LodGeom | None]) -> bytes:
    """New geometry for every LOD of mesh export `b` (None: that LOD shows
    nothing). Raises ValueError when a LOD's geometry doesn't fit."""
    from .hlod import _bounds_offsets, _extent_only_offsets

    lods = find_lods(b)
    if not lods or any(not lod.index_bufs for lod in lods):
        raise ValueError("mesh layout not understood")
    if len(geoms) != len(lods):
        raise ValueError(f"{len(geoms)} geometries for {len(lods)} LODs")
    out = bytearray(b)
    P0 = np.frombuffer(b, "<f4", 3 * lods[0].n, lods[0].pos_off).reshape(-1, 3).astype(np.float64)
    lo0, hi0 = P0.min(0), P0.max(0)
    new_lo = new_hi = None
    for li, (lod, g) in enumerate(zip(lods, geoms)):
        lay = vertex_layout(b, lod.pos_off, lod.n)
        empty = g is None or not len(g.tris)
        # (a LOD that shows nothing needs only its positions and indices: one point, no triangles. Tangents, UVs and
        # colours of a layout not understood are left as they were, never drawn. Fredriksberg's template tiles for a
        # long finish piece, ACR DAILY 14 Dec 2026: "LOD 1: vertex data layout not understood" stopped the build)
        if lay is None and not empty:
            raise ValueError(f"LOD {li}: vertex data layout not understood")
        n = lod.n
        if empty:
            P = np.repeat(np.frombuffer(b, "<f4", 3, lod.pos_off).astype(np.float64)[None], n, axis=0)
            g = LodGeom(
                P, np.tile([0, 0, 1.0], (n, 1)), np.tile([1.0, 0, 0], (n, 1)), np.zeros((n, 2)), np.zeros((0, 3), int)
            )
        k = len(g.positions)
        if k > n:
            raise ValueError(f"LOD {li}: {k} vertices, the template has {n}")
        pad = n - k
        P = np.vstack([g.positions, np.repeat(g.positions[:1], pad, axis=0)])
        N = np.vstack([g.normals, np.repeat(g.normals[:1], pad, axis=0)])
        T = np.vstack([g.tangents, np.repeat(g.tangents[:1], pad, axis=0)])
        UV = np.vstack([g.uvs, np.repeat(g.uvs[:1], pad, axis=0)])
        out[lod.pos_off : lod.pos_off + 12 * n] = P.astype("<f4").tobytes()
        if lay is not None:
            out[lay.tan_off : lay.tan_off + lay.tan_elem * n] = _pack_tangents(N, T, lay.tan_elem)
            uv_all = np.repeat(UV[:, None, :], lay.num_tex, axis=1)  # every channel: the same UVs
            dt = "<f2" if lay.uv_elem == 4 else "<f4"
            out[lay.uv_off : lay.uv_off + lay.uv_elem * n * lay.num_tex] = uv_all.astype(dt).tobytes()
        if lay is not None and lay.color_off >= 0:
            # every vertex the original's most common colour: left as they were,
            # each vertex got some original vertex's colour (Sweden's snow
            # material reads them: a pattern of triangles in the snow)
            col = np.frombuffer(b, "<u4", n, lay.color_off)
            vals, counts = np.unique(col, return_counts=True)
            out[lay.color_off : lay.color_off + 4 * n] = np.full(n, vals[counts.argmax()], "<u4").tobytes()
        for off, cnt, w in lod.index_bufs:
            cap = cnt // (3 * w)
            if len(g.tris) > cap:
                raise ValueError(f"LOD {li}: {len(g.tris)} triangles, an index buffer holds {cap}")
            tri = np.zeros((cap, 3), np.int64)
            tri[: len(g.tris)] = g.tris
            out[off : off + cnt] = tri.astype("<u4" if w == 4 else "<u2").tobytes()
        if li == 0:
            new_lo, new_hi = g.positions.min(0), g.positions.max(0)
    full = _bounds_offsets(b, lo0, hi0, lods[0].pos_off)
    for k_ in full:
        ctr, ext = (new_lo + new_hi) / 2, (new_hi - new_lo) / 2
        struct.pack_into("<3d", out, k_, *ctr)
        struct.pack_into("<3d", out, k_ + 24, *ext)
        struct.pack_into("<d", out, k_ + 48, float(np.linalg.norm(ext)))
    for k_ in _extent_only_offsets(b, lo0, hi0, lods[0].pos_off, full):
        ext = np.maximum(np.abs(new_lo), np.abs(new_hi))
        struct.pack_into("<3d", out, k_, *ext)
        struct.pack_into("<d", out, k_ + 24, float(np.linalg.norm(ext)))
    return bytes(out)


def strip_geom(V_m: np.ndarray, T: np.ndarray, uv: np.ndarray, origin_cm: np.ndarray) -> LodGeom:
    """A LodGeom from world-space triangles in metres (x, y, z up, counter-
    clockwise from above), mesh-local around `origin_cm` (UE frame: y mirrored
    against ours is already the game's world frame; winding reversed)."""
    P = V_m * 100.0 - origin_cm
    tri = np.asarray(T, np.int64)
    A, B, C = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
    fn = np.cross(B - A, C - A)
    N = np.zeros_like(P)
    for i in range(3):
        np.add.at(N, tri[:, i], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    N[N[:, 2] < 0] *= -1
    Tg = np.cross(np.array([0.0, 1.0, 0.0]), N)  # roughly along x, in the surface
    Tg /= np.maximum(np.linalg.norm(Tg, axis=1, keepdims=True), 1e-9)
    return LodGeom(P, N, Tg, np.asarray(uv, np.float64), tri[:, [0, 2, 1]])
