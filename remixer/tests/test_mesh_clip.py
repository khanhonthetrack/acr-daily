# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""find_lods / clip_mesh_payload on a synthetic cooked LOD layout."""

from __future__ import annotations

import struct

import numpy as np

from stagegen.build.mesh_clip import clip_mesh_payload, find_lods

NUM_TEX = 5  # Monte Carlo, Alsace and Sweden tiles carry 5 UV channels


def _lod(n_side: int) -> tuple[bytes, dict]:
    """One LOD of a flat grid: positions, tangents, 5 UV channels, colours, index + depth-only buffers.
    Returns the bytes and the offsets of its parts (relative to the start)."""
    xs = np.linspace(0, 1000, n_side)
    X, Y = np.meshgrid(xs, xs)
    P = np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)].astype("<f4")
    n = len(P)
    q = np.arange(n).reshape(n_side, n_side)
    a, b, c, d = q[:-1, :-1].ravel(), q[:-1, 1:].ravel(), q[1:, :-1].ravel(), q[1:, 1:].ravel()
    tri = np.c_[a, b, c, b, d, c].reshape(-1, 3).astype("<u4")
    tan = np.zeros((n, 8), np.int8)
    tan[:, 0] = tan[:, 6] = tan[:, 7] = 127
    uv = np.zeros((n, NUM_TEX, 2), "<f4")
    uv[:, 0] = P[:, :2] / 1000
    col = np.full((n, 4), 255, np.uint8)
    at = {}
    blob = struct.pack("<IIII", 12, n, 12, n)
    at["pos"] = len(blob)
    blob += P.tobytes()
    blob += b"\x05\x00" + struct.pack("<IIII", NUM_TEX, n, 1, 0) + struct.pack("<iI", 8, n) + tan.tobytes()
    blob += struct.pack("<iI", 8, NUM_TEX * n)
    at["uv"] = len(blob)
    blob += uv.tobytes()
    blob += b"\x00\x00" + struct.pack("<II", 4, n) + struct.pack("<iI", 4, n)
    at["col"] = len(blob)
    blob += col.tobytes()
    at["vend"] = len(blob)
    for _ in range(2):
        blob += struct.pack("<IIi", 1, 1, tri.nbytes) + tri.tobytes()
    return blob, at


def test_index_buffer_lookalike_in_uv_data_is_not_clipped():
    """With 5 UV channels the UV data can hold a run that reads like a small index buffer (b32, elem_size
    1, byte count, indices < n). Only the real buffers after the colours are clipped; clipping the
    lookalike overwrote vertex data and the colour buffer's header (the game then crashed loading)."""
    lod0, at = _lod(30)
    lod1, _ = _lod(15)
    pad = 32
    mesh = bytearray(b"\x00" * pad + lod0 + b"\x00" * 16 + lod1)
    fake = pad + at["uv"] + 8 * NUM_TEX * 10
    mesh[fake : fake + 24] = struct.pack("<IIi3I", 1, 1, 12, 0, 1, 2)
    mesh = bytes(mesh)
    lods = find_lods(mesh)
    assert [len(lod.index_bufs) for lod in lods] == [2, 2]
    assert lods[0].index_bufs[0][0] == pad + at["vend"] + 12
    out, st = clip_mesh_payload(mesh, lambda c: c[:, 0] < 500)
    assert st["dropped"] > 0
    v0, v1 = pad + at["pos"], pad + at["vend"]  # all of LOD0's vertex data
    assert out[v0:v1] == mesh[v0:v1]
