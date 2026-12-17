# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""0.4.5-acrd.17's faster versions of four loops give what the loops gave, to the last bit: the same stage must come out
on every PC, whichever version made it (licence tests share one board)."""

import struct

import numpy as np
import pytest
from stagegen.build import foliage
from stagegen.build.mesh_clip import surface_over
from stagegen.build.scatter import poisson_disk


@pytest.mark.parametrize("seed,radius", [(1, 0.05), (7, 0.02), (423, 0.0131), (5, 0.3)])
def test_scattered_points_are_scipys(seed, radius):
    from scipy.stats import qmc

    a, b = np.random.default_rng(seed), np.random.default_rng(seed)
    want = qmc.PoissonDisk(2, radius=radius, seed=a).fill_space()
    assert np.array_equal(want, poisson_disk(radius, b))
    assert a.random() == b.random()  # the generator goes on from the same place


def _over_one_by_one(T, pts):
    out = np.full(len(pts), -np.inf)
    for a, b, c in T:
        v0, v1, v2 = b[:2] - a[:2], c[:2] - a[:2], pts[:, :2] - a[:2]
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if den == 0:
            continue
        u = (v2[:, 0] * v1[1] - v1[0] * v2[:, 1]) / den
        v = (v0[0] * v2[:, 1] - v2[:, 0] * v0[1]) / den
        k = np.flatnonzero((u >= 0) & (v >= 0) & (u + v <= 1))
        z = a[2] + u[k] * (b[2] - a[2]) + v[k] * (c[2] - a[2])
        out[k] = np.maximum(out[k], z - pts[k, 2])
    return out


def test_surface_over_points():
    rng = np.random.default_rng(3)
    T = rng.uniform(0, 60, (400, 1, 3)) + rng.normal(0, 4, (400, 3, 3))
    T[0], T[1, 2] = T[0, 0], T[1, 1]  # a point and a line: no surface
    P = rng.uniform(0, 60, (900, 3))
    assert np.array_equal(surface_over(T, P), _over_one_by_one(T, P))
    assert (surface_over(T[:0], P) == -np.inf).all()


def _component(P, nodes, box):
    """A HISM component's bytes as foliage.py reads them: an FBox, the instances, the cluster tree."""
    M = np.tile(np.eye(4), (len(P), 1, 1))
    M[:, 3, :3] = P
    head = b"\0" * 64 + struct.pack("<6dB", *box[0], *box[1], 1) + b"\0" * 15
    tree = b"".join(struct.pack("<3fi3fi2i6f", *lo, 0, *hi, 0, a, b, *[1.0] * 6) for a, b, lo, hi in nodes)
    return head + struct.pack("<Ii", 128, len(P)) + M.tobytes() + struct.pack("<Ii", 64, len(nodes)) + tree


def test_tree_boxes_follow_their_instances():
    rng = np.random.default_rng(8)
    P = rng.uniform(-4000, 4000, (50, 3))
    spans = [(0, 49), (0, 24), (25, 49), (10, 10), (49, 49), (7, 3), (40, 60)]  # (the last two: not a node's range)
    nodes = [
        (a, b, P[a : b + 1].min(0) - 30 if a <= b else P[0], P[a : b + 1].max(0) + 30 if a <= b else P[0])
        for a, b in spans
    ]
    b = _component(P, nodes, (P.min(0) - 30, P.max(0) + 30))
    move = rng.normal(0, 20, P.shape)
    out, st = foliage.move_hism(b, np.zeros(3), lambda W, yaw: (np.ones(len(W), bool), W + move, np.zeros(len(W))))
    assert st["nodes"] == 5
    NP = (P / 100 + move) * 100
    t0 = len(b) - 64 * len(nodes)
    for q, (lo_i, hi_i) in enumerate(spans):
        p = t0 + 64 * q
        got = np.r_[struct.unpack_from("<3f", out, p), struct.unpack_from("<3f", out, p + 16)]
        if q >= 5:
            assert out[p : p + 64] == b[p : p + 64]
            continue
        own = NP[lo_i : hi_i + 1]
        assert (got[:3] <= own.min(0) - 29).all() and (got[3:] >= own.max(0) + 29).all()
        assert (got[:3] >= own.min(0) - 31).all() and (got[3:] <= own.max(0) + 31).all()
