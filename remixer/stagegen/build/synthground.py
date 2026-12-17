# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-FileCopyrightText: 2026 ACR DAILY
# SPDX-License-Identifier: GPL-3.0-or-later

"""The ground of a stage made from pace notes, as it is drawn (ACR DAILY 16 Dec 2026).

The level's own start and finish stand at both ends of a generated road. Their houses, walls, signs, marshals and rocks
were put on generated ground there: the real cross-section out to 22 m, hills made up beyond it, the height each thing
had kept over "the piece's terrain" read from the track tiles alone. Where a start has no track tile (Hafren North: 267 m
of it lie on the backdrop terrain) that read another place's height, and every sign hung 3 m in the air (the cap); a
house 40 m from the road stood on a made-up hillside. And the backdrop drawn there lay at the same height as the
generated ground: grass and road through each other.

Here:
- OriginalGround: what the level draws (track tiles and backdrop), so a thing's height over its own ground is exact;
- real_field: the generated ground takes the level's real terrain around its start and finish, and runs into the
  generated hills only beside the generated road;
- stitched: the ground beside the road's strip joined to it at its own edge points, so there is no ledge to look under;
  the coarse ground around it kept below both;
- Drawn: the triangles drawn at the end, which everything is stood on.
"""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from ..extract.zen import Package
from .drivecheck import Collision, _size_classes, probe
from .mesh_clip import find_lods, mesh_export_index

FAR_UP = 1.0e5  # probe's "above": the topmost surface


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def as_col(tris: np.ndarray) -> Collision:
    n = len(tris)
    return Collision(np.asarray(tris, np.float64), np.zeros(n, np.int64), np.ones(n), ["ground"], ["ground"])


def top(col: Collision, xy, zref=None, above: float = FAR_UP) -> np.ndarray:
    """Height of the highest surface at xy (NaN: none), at most `above` over zref."""
    xy = np.atleast_2d(np.asarray(xy, np.float64))[:, :2]
    if not len(xy):
        return np.zeros(0)
    return probe(col, xy, np.zeros(len(xy)) if zref is None else np.asarray(zref, np.float64), above=above)[0]


def lod_tris(b: bytes, lod: int = 0):
    """(vertices cm, triangles) drawn at a LOD of a static mesh export, hidden triangles left out."""
    lods = find_lods(b)
    if lod >= len(lods) or not lods[lod].index_bufs:
        return None
    g = lods[lod]
    V = np.frombuffer(b, "<f4", 3 * g.n, g.pos_off).reshape(-1, 3).astype(np.float64)
    off, cnt, w = g.index_bufs[0]
    T = np.frombuffer(b, "<u4" if w == 4 else "<u2", cnt // w, off).reshape(-1, 3).astype(np.int64)
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    return V, T


class Surface:
    """Triangles (T,3,3) asked for their height many times (drivecheck.probe's answer, its search made once: a stage's
    things ask 2,000 times, and each made it again over millions of triangles, 5 minutes of a build)."""

    def __init__(self, tris: np.ndarray):
        T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        self.a = T[:, 0]
        self.v0, self.v1 = T[:, 2, :2] - T[:, 0, :2], T[:, 1, :2] - T[:, 0, :2]
        self.z0, self.z1 = T[:, 2, 2] - T[:, 0, 2], T[:, 1, 2] - T[:, 0, 2]
        self.den = self.v0[:, 0] * self.v1[:, 1] - self.v1[:, 0] * self.v0[:, 1]
        C = T[:, :, :2].mean(1)
        rad = np.linalg.norm(T[:, :, :2] - C[:, None, :], axis=2).max(1)
        self.classes = []
        for lo, hi in _size_classes(rad):
            sel = np.flatnonzero((rad > lo) & (rad <= hi) & (self.den != 0))
            if len(sel):
                self.classes.append((cKDTree(C[sel]), sel, float(rad[sel].max())))

    def top(self, xy, zref=None, above: float = FAR_UP) -> np.ndarray:
        """Height of the highest surface at xy (NaN: none), at most `above` over zref."""
        xy = np.atleast_2d(np.asarray(xy, np.float64))[:, :2]
        best = np.full(len(xy), -np.inf)
        for tree, sel, R in self.classes:
            for q0 in range(0, len(xy), 20000):
                q = xy[q0 : q0 + 20000]
                hits = tree.query_ball_point(q, R, workers=-1 if len(q) > 3000 else 1)
                n = np.fromiter(map(len, hits), np.int64, len(hits))
                if not n.sum():
                    continue
                qi = np.repeat(np.arange(q0, q0 + len(q)), n)
                ci = sel[np.concatenate([np.asarray(h, np.int64) for h in hits if h])]
                v2 = xy[qi] - self.a[ci, :2]
                v0, v1, den = self.v0[ci], self.v1[ci], self.den[ci]
                u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
                v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
                z = self.a[ci, 2] + u * self.z0[ci] + v * self.z1[ci]
                ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
                if zref is not None:
                    ok &= z <= np.asarray(zref, np.float64)[qi] + above
                np.maximum.at(best, qi[ok], z[ok])
        return np.where(np.isfinite(best), best, np.nan)


class OriginalGround:
    """The ground the level draws: its track tiles (those asked for), its backdrop, and its cliffs and embankments (the
    backdrop list carries them too), in the level's own world (m)."""

    def __init__(self, fs, tile_paths: dict, pivots: dict, backdrop: list):
        """tile_paths: tile key -> its mesh files; pivots: tile key -> where its actor stands (cm); backdrop: [(T,3,3)]."""
        parts = [t for t in backdrop if len(t)]
        self.n_tiles = 0
        for key, paths in tile_paths.items():
            if key not in pivots:
                continue
            pv = np.asarray(pivots[key], np.float64)
            self.n_tiles += 1
            for p in paths:
                try:
                    mp = Package(fs.read(p))
                    g = lod_tris(mp.export_bytes(mp.exports[mesh_export_index(mp)]))
                except Exception:  # noqa: BLE001 (a mesh not understood: the backdrop under it)
                    continue
                if g is not None and len(g[1]):
                    parts.append(((g[0] + pv) / 100)[g[1]])
        T = np.concatenate(parts) if parts else np.zeros((0, 3, 3))
        self.surf = Surface(T)
        # (its corners, for where it draws no ground: behind the walls of a village, under houses)
        P = T.reshape(-1, 3)
        if len(P):
            _, i = np.unique(np.round(P[:, :2]).astype(np.int64), axis=0, return_index=True)
            P = P[i]
        self.pts = P
        self.tree = cKDTree(P[:, :2]) if len(P) else None

    FILL_M = 120.0

    def top(self, xy) -> np.ndarray:
        """The topmost ground at xy; where there is none, that of the ground around (within FILL_M). Munster's start has
        no ground behind its garden walls: made-up hills there left walls 4 m in the air."""
        xy = np.atleast_2d(np.asarray(xy, np.float64))[:, :2]
        z = self.surf.top(xy)
        no = np.flatnonzero(~np.isfinite(z))
        if len(no) and self.tree is not None:
            d, i = self.tree.query(xy[no], k=min(8, len(self.pts)), workers=-1)
            w = 1.0 / np.maximum(d, 0.5) ** 2
            zf = (self.pts[i, 2] * w).sum(1) / w.sum(1)
            z[no] = np.where(d[:, 0] <= self.FILL_M, zf, np.nan)
        return z


def real_field(H, orig: OriginalGround, ends: list, all_road: np.ndarray, near: float = 450.0, far: float = 800.0,
               cross: float = 70.0):
    """The generated ground's height field with the level's real terrain around its start and finish.

    H(xy) -> z: the made-up hills. ends: [(R (3,3), t (3,), road (N,2))] of the first and last pieces (new = old R^T + t,
    R about z only). all_road: (M,2) the rest of the route per end: a list as long as ends. -> (G(xy), weight(xy))."""
    trees = [(R, t, cKDTree(road[:, :2]), cKDTree(rest[:, :2]) if len(rest) else None)
             for (R, t, road), rest in zip(ends, all_road)]

    def weights(xy):
        out = []
        for _R, _t, own, rest in trees:
            d, _ = own.query(xy, workers=-1)
            w = 1.0 - _smooth((d - near) / (far - near))
            if rest is not None:
                d2, _ = rest.query(xy, workers=-1)
                w = w * _smooth(0.5 + (d2 - d) / (2 * cross))
            out.append(w)
        return out

    def G(xy):
        xy = np.atleast_2d(np.asarray(xy, np.float64))[:, :2]
        z = np.asarray(H(xy), np.float64).copy()
        for (R, t, _o, _r), w in zip(trees, weights(xy)):
            k = np.flatnonzero(w > 1e-4)
            if not len(k):
                continue
            zr = orig.top((xy[k] - t[:2]) @ R[:2, :2]) + t[2]
            ok = np.isfinite(zr)
            z[k[ok]] += w[k[ok]] * (zr[ok] - z[k[ok]])
        return z

    return G, lambda xy: np.clip(np.sum(weights(np.atleast_2d(xy)[:, :2]), axis=0), 0.0, 1.0)


def _covering(V, T, xy):
    """The triangles (seen from above) over each point: (point, triangle, weights of its three corners)."""
    s = Surface(V[T])
    P, K, W = [], [], []
    for tree, sel, R in s.classes:
        for q0 in range(0, len(xy), 20000):
            q = xy[q0 : q0 + 20000]
            hits = tree.query_ball_point(q, R, workers=-1 if len(q) > 3000 else 1)
            n = np.fromiter(map(len, hits), np.int64, len(hits))
            if not n.sum():
                continue
            qi = np.repeat(np.arange(q0, q0 + len(q)), n)
            ci = sel[np.concatenate([np.asarray(h, np.int64) for h in hits if h])]
            v2 = xy[qi] - s.a[ci, :2]
            v0, v1, den = s.v0[ci], s.v1[ci], s.den[ci]
            u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
            v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
            ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            P.append(qi[ok])
            K.append(ci[ok])
            W.append(np.c_[1 - u - v, v, u][ok])  # (corners 0, 1, 2: Surface's v0 goes to corner 2)
    if not P:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros((0, 3))
    return np.concatenate(P), np.concatenate(K), np.concatenate(W)


def keep_under(V, T, pts, below: float, rounds: int = 6, movable=None):
    """A ground mesh kept `below` m under the points (N,3) it covers: the corners of a triangle over one go down by the
    difference (movable (N,) bool: these corners alone). -> new V. (What covers what is worked out once: only heights change.)"""
    V = np.array(V, np.float64)
    pts = np.asarray(pts, np.float64)
    if not len(pts) or not len(T):
        return V
    lo, hi = V[:, :2].min(0), V[:, :2].max(0)
    pts = pts[((pts[:, :2] >= lo) & (pts[:, :2] <= hi)).all(1)]
    if not len(pts):
        return V
    p, k, w = _covering(V, T, pts[:, :2])
    c = T[k]
    most = pts[p, 2] - below
    for _ in range(rounds):
        over = (V[c, 2] * w).sum(1) - most
        b = over > 1e-3
        if not b.any():
            break
        drop = np.zeros(len(V))
        for a in range(3):
            np.maximum.at(drop, c[b, a], over[b])
        if movable is not None:
            drop[~movable] = 0.0
            if not drop.any():
                break
        V[:, 2] -= drop
    return V


def on_street(V, street, road, most: float = 0.5, ramp: float = 10.0, reach: float = 9.0):
    """The driven surface's points (N,3) at the height of a village's street mesh (its triangles (T,3,3)) where that is
    what is seen there, up to `most` m over them: Bollene's streets lie 10 to 27 cm over the line its route follows, and
    the cars stood in the road up to their rims (the first 44 m, ACR DAILY 16 Dec 2026). Back to their own height over
    the last `ramp` m of the street along the road (N,3), nothing `reach` m beside it or farther. -> new V."""
    V = np.array(V, np.float64)
    if not len(street) or not len(V):
        return V
    sf = Surface(street)
    top = sf.top(np.c_[road[:, :2], road[:, 2] + most], road[:, 2] + most, 0.0) - road[:, 2]
    has = np.isfinite(top) & (top > 0.0)
    if not has.any():
        return V
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(road[:, :2], axis=0), axis=1))]
    end = s[np.flatnonzero(has)[-1]]
    d, i = cKDTree(road[:, :2]).query(V[:, :2])
    k = np.flatnonzero((d < reach) & (s[i] <= end))
    if not len(k):
        return V
    up = sf.top(V[k], V[k, 2], most) - V[k, 2]
    ok = np.isfinite(up) & (up > 0.0)
    if ok.any() and not ok.all():  # (where the street ends under a wall, by the car's left wheels: as beside it)
        dn, jn = cKDTree(V[k[ok], :2]).query(V[k[~ok], :2])
        near = (dn < 3.5) & (d[k[~ok]] < 5.0)
        fill = np.flatnonzero(~ok)[near]
        up[fill] = up[np.flatnonzero(ok)[jn[near]]]
        ok[fill] = True
    fade = np.clip((end - s[i[k]]) / max(ramp, 1e-6), 0.0, 1.0)
    V[k[ok], 2] += (up * fade)[ok]
    return V


def stitched(road: np.ndarray, G, strip_v, strip_t, edge, spacing: float = 8.0, reach: float = 190.0, skirt: float = 6.0,
             under=None):
    """The ground around the road's strip, out to `reach` m from the road, joined to the strip at its own edge points:
    (V, T). Points every `spacing` m (half that within 12 m of the strip), at G's height, and the strip's edge vertices
    as they are, triangulated together; what lies over the strip left out. A regular grid beside the strip could only
    pass over or under its edge: a ledge on the inside of corners, 10 m from the road, up to 10 m high. under: the
    (vertices, triangles) of the road in the middle of the strip."""
    from scipy.spatial import Delaunay

    S = np.concatenate([strip_v[strip_t]] + ([under[0][under[1]]] if under is not None else []))
    # (what the game draws of it: a part folded over in a tight corner faces down, and is not drawn)
    up = (S[:, 1, 0] - S[:, 0, 0]) * (S[:, 2, 1] - S[:, 0, 1]) - (S[:, 1, 1] - S[:, 0, 1]) * (S[:, 2, 0] - S[:, 0, 0]) > 0
    foot = Surface(S[up])
    tree = cKDTree(road[:, :2])
    E = strip_v[edge]
    # (an edge vertex under another part of the strip, where cross-sections meet on the inside of a corner: no edge)
    lo, hi = road[:, :2].min(0) - reach, road[:, :2].max(0) + reach

    def lattice(h, keep):
        X, Y = np.meshgrid(np.arange(lo[0], hi[0] + h, h), np.arange(lo[1], hi[1] + h, h), indexing="ij")
        Q = np.c_[X.ravel(), Y.ravel()]
        Q = Q[tree.query(Q, distance_upper_bound=reach, workers=-1)[0] < reach]
        return Q[keep(Q)]

    e_tree = cKDTree(E[:, :2])
    h2 = spacing / 2

    def free(Q):
        return ~np.isfinite(foot.top(Q))

    def far_pts(Q):
        d = e_tree.query(Q, workers=-1)[0]
        return (d >= 12.0) & free(Q)

    def near_pts(Q):
        d = e_tree.query(Q, workers=-1)[0]
        return (d < 12.0) & (d > 0.45 * h2) & free(Q)

    Q = np.vstack([lattice(spacing, far_pts), lattice(h2, near_pts)])
    XY = np.vstack([E[:, :2], Q])
    z = np.r_[E[:, 2], G(Q)]
    org = XY.mean(0)
    T = Delaunay(XY - org).simplices.astype(np.int64)
    A = XY[T]
    area = (A[:, 1, 0] - A[:, 0, 0]) * (A[:, 2, 1] - A[:, 0, 1]) - (A[:, 1, 1] - A[:, 0, 1]) * (A[:, 2, 0] - A[:, 0, 0])
    T = np.where((area < 0)[:, None], T[:, [0, 2, 1]], T)
    T = T[np.abs(area) > 1e-3]
    cen = XY[T].mean(1)
    ok = tree.query(cen, workers=-1)[0] < reach - 0.5 * spacing
    ok &= np.linalg.norm(XY[T] - cen[:, None], axis=2).max(1) < 4 * spacing
    # (over the strip: all of it. One partly over it stays, at about the strip's height there: left out, it was a slit to
    # look through)
    w7 = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4], [4, 4, 1], [4, 1, 4], [1, 4, 4]], np.float64)
    w7 /= w7.sum(1, keepdims=True)
    on = sum(np.isfinite(foot.top(np.einsum("k,tkj->tj", w, XY[T]))).astype(int) for w in w7)
    T = T[ok & (on <= 6)]
    used, inv = np.unique(T, return_inverse=True)
    T = inv.reshape(-1, 3)
    V = np.c_[XY[used], z[used]]
    is_e = used < len(E)
    # its outer edge dips under the coarse ground
    ed = np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    u, cnt = np.unique(ed, axis=0, return_counts=True)
    rim = np.zeros(len(V), bool)
    rim[u[cnt == 1].ravel()] = True
    rim &= ~is_e & (tree.query(V[:, :2], workers=-1)[0] > reach - 2.5 * spacing)
    V[rim, 2] -= skirt
    return V, T


def parts_of(meshes: list, caps: tuple, room: int):
    """The stitched ground (one mesh per detail level) cut into blocks that fit a template each: [[(V, T) per level]], or
    None when `room` templates can't hold it. caps: per level (vertices, triangles)."""
    V0, T0 = meshes[0]
    cens = [V[T][:, :, :2].mean(1) for V, T in meshes]

    def cut(V, T, k):
        used, inv = np.unique(T[k], return_inverse=True)
        return V[used], inv.reshape(-1, 3)

    out = []
    todo = [(V0[:, :2].min(0) - 1e6, V0[:, :2].max(0) + 1e6)]
    while todo:
        lo, hi = todo.pop()
        k = [np.flatnonzero(((c >= lo) & (c < hi)).all(1)) for c in cens]
        if not len(k[0]):
            continue
        g = [cut(V, T, q) if len(q) else None for (V, T), q in zip(meshes, k)]
        if all(x is None or (len(x[0]) <= c[0] and len(x[1]) <= c[1]) for x, c in zip(g, caps)):
            out.append(g)
            if len(out) > room:
                return None
            continue
        c0 = cens[0][k[0]]
        ax = int(np.argmax(np.ptp(c0, axis=0)))
        m = float(np.median(c0[:, ax]))
        a, b = hi.copy(), lo.copy()
        a[ax] = b[ax] = m
        todo += [(lo, a), (b, hi)]
    return out


def _seal(grids, n):
    """Corners two neighbouring grids share at one height (each was lowered by what it covers)."""
    at: dict = {}
    for k, (V, *_r) in enumerate(grids):
        ij = np.arange(n * n)
        e = np.flatnonzero((ij // n == 0) | (ij // n == n - 1) | (ij % n == 0) | (ij % n == n - 1))
        for v in e:
            at.setdefault((round(V[v, 0] * 4), round(V[v, 1] * 4)), []).append((k, v))
    for same in at.values():
        if len(same) > 1:
            z = min(grids[k][0][v, 2] for k, v in same)
            for k, v in same:
                grids[k][0][v, 2] = z


def coarse_tiles(tiles, G, over: np.ndarray, pts: np.ndarray, n: int = 70):
    """The surrounding ground's tiles (synth.ground_tiles' [(V, T, uv)]) at the height field G, kept under the finer
    ground over them (its triangles, its points)."""
    fine = Surface(over)
    out = []
    for V, T, uv in tiles:
        V = np.array(V, np.float64)
        V[:, 2] = G(V[:, :2])
        z = fine.top(V)
        k = np.isfinite(z)
        V[k, 2] = np.minimum(V[k, 2], z[k]) - 2.0
        V = keep_under(V, T, pts, 0.5, rounds=4)
        out.append((V, T, uv))
    _seal([(V, T) for V, T, _ in out], n)
    return out


class Drawn:
    """The ground drawn at the end: z(xy), its height there (the height field where nothing is drawn)."""

    def __init__(self, tris: list, G):
        self.surf = Surface(np.concatenate([t for t in tris if len(t)]))
        self.G = G

    def __call__(self, xy) -> np.ndarray:
        xy = np.atleast_2d(np.asarray(xy, np.float64))[:, :2]
        z = self.surf.top(xy)
        no = ~np.isfinite(z)
        if no.any():
            z[no] = self.G(xy[no])
        return z
