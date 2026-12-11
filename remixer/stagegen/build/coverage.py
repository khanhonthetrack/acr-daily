# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Coverage of the built stage seen from above: is there detailed ground
beside the road, and does the coarse filler stay under it?

The build knows where every visible terrain triangle ends up (clipped and
warped track tiles, split rockfaces, the filler). Rasterising them from above
on a 1 m grid along the route finds, without the game:

- holes: no detailed ground right beside the road (the filler or the sky
  shows through: the "blurry ground" seen at Monte Carlo joins);
- filler on top: the coarse background above the detailed ground there.

`coverage.png` (top down) shows it: grey-green detailed ground, blue filler,
red holes, orange filler on top, the road in black.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Grid:
    """Highest surface per cell (m), -inf where nothing covers it."""

    lo: np.ndarray  # (2,) world xy of cell (0, 0)'s corner
    cell: float
    z: np.ndarray  # (nx, ny)

    @classmethod
    def empty(cls, lo, hi, cell: float = 1.0) -> Grid:
        lo = np.floor(np.asarray(lo, float) / cell) * cell
        n = np.ceil((np.asarray(hi, float) - lo) / cell).astype(int) + 1
        return cls(lo, cell, np.full((int(n[0]), int(n[1])), -np.inf))

    def splat(self, P: np.ndarray) -> None:
        """Raise cells to the points' heights (P (N,3) world m)."""
        ij = np.floor((P[:, :2] - self.lo) / self.cell).astype(np.int64)
        ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < self.z.shape[0]) & (ij[:, 1] < self.z.shape[1])
        np.maximum.at(self.z, (ij[ok, 0], ij[ok, 1]), P[ok, 2])

    def add_tris(self, T: np.ndarray) -> None:
        """Rasterise triangles (T (N,3,3) world m) by sampling them densely
        enough for the cell size (small ones: corners and centre; bigger
        ones: a barycentric lattice with about half a cell spacing)."""
        if not len(T):
            return
        edge = np.max(np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2), axis=1)
        n = np.clip(np.ceil(edge / (0.5 * self.cell)).astype(int), 1, 256)
        for k in np.unique(n):
            S = T[n == k]
            if k == 1:
                self.splat(S.reshape(-1, 3))
                self.splat(S.mean(1))
                continue
            a, b = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
            keep = a + b <= k
            u, v = a[keep] / k, b[keep] / k
            w = 1.0 - u - v
            for c in range(0, len(S), max(1, 200_000 // len(u))):  # bounded memory
                Sc = S[c : c + max(1, 200_000 // len(u))]
                P = (
                    w[None, :, None] * Sc[:, None, 0]
                    + u[None, :, None] * Sc[:, None, 1]
                    + v[None, :, None] * Sc[:, None, 2]
                )
                self.splat(P.reshape(-1, 3))

    def centres(self) -> tuple[np.ndarray, np.ndarray]:
        gx = self.lo[0] + (np.arange(self.z.shape[0]) + 0.5) * self.cell
        gy = self.lo[1] + (np.arange(self.z.shape[1]) + 0.5) * self.cell
        return gx, gy


@dataclass
class Coverage:
    holes: list = field(default_factory=list)  # [(s0, s1, side, d0, d1)]
    filler_on_top: list = field(default_factory=list)
    hole_cells: int = 0
    over_cells: int = 0
    near_cells: int = 0


def _runs(s, side, d, gap: float = 6.0, min_len: float = 4.0):
    """Group flagged cells into runs along the route per side."""
    out = []
    for sd in ("L", "R"):
        m = side == sd
        if not m.any():
            continue
        o = np.argsort(s[m])
        ss, dd = s[m][o], d[m][o]
        a = 0
        for i in range(1, len(ss) + 1):
            if i == len(ss) or ss[i] - ss[i - 1] > gap:
                if ss[i - 1] - ss[a] >= min_len:
                    out.append((float(ss[a]), float(ss[i - 1]), sd, float(dd[a:i].min()), float(dd[a:i].max())))
                a = i
    return sorted(out)


def analyse(
    detail: Grid,
    filler: Grid,
    route: np.ndarray,
    near: float = 25.0,
    road_half: float = 4.0,
    over_m: float = 0.5,
    backdrop_route: np.ndarray | None = None,
    min_width: float = 5.0,
) -> tuple[Coverage, np.ndarray, np.ndarray]:
    """Cells between road_half and `near` m from the route (route (N,3),
    densely sampled): holes (no detailed ground) and filler more than over_m
    above the detailed ground. backdrop_route (M,2): route points whose ground
    is the backdrop itself (start areas without track tiles): the filler
    there is the ground, not a hole. Returns the result and the two masks."""
    from scipy.spatial import cKDTree

    from ..geometry import arclength

    gx, gy = detail.centres()
    X, Y = np.meshgrid(gx, gy, indexing="ij")
    C = np.c_[X.ravel(), Y.ravel()]
    tree = cKDTree(route[:, :2])
    d, i = tree.query(C, distance_upper_bound=near)
    band = np.isfinite(d) & (d >= road_half)
    s_all = arclength(route)
    zd, zf = detail.z.ravel(), filler.z.ravel()
    hole = band & ~np.isfinite(zd)
    if backdrop_route is not None and len(backdrop_route) and hole.any():
        db, _ = cKDTree(np.asarray(backdrop_route)[:, :2]).query(C[hole], distance_upper_bound=near + 5.0)
        hi = np.flatnonzero(hole)
        hole[hi[(db <= d[hole] + 2.0) & np.isfinite(zf[hole])]] = False
    # narrow strips (a few metres wide, mostly right at the road edge) are verges
    # and ditches made of spline meshes, which this does not rasterise: only
    # patches wider than min_width count (a morphological opening)
    if min_width > 1 and hole.any():
        from scipy.ndimage import binary_opening

        k = int(round(min_width / detail.cell))
        hole = binary_opening(hole.reshape(X.shape), structure=np.ones((k, k), bool)).ravel()
    over = band & np.isfinite(zd) & np.isfinite(zf) & (zf > zd + over_m)
    res = Coverage(hole_cells=int(hole.sum()), over_cells=int(over.sum()), near_cells=int(band.sum()))
    for mask, dst in ((hole, res.holes), (over, res.filler_on_top)):
        if not mask.any():
            continue
        ii = i[mask]
        tang = route[np.minimum(ii + 1, len(route) - 1), :2] - route[np.maximum(ii - 1, 0), :2]
        rel = C[mask] - route[ii, :2]
        side = np.where(tang[:, 0] * rel[:, 1] - tang[:, 1] * rel[:, 0] > 0, "L", "R")
        dst.extend(_runs(s_all[ii], side, d[mask]))
    return res, hole.reshape(X.shape), over.reshape(X.shape)


def floating_trees(
    detail: Grid, filler: Grid, trees: np.ndarray, route: np.ndarray, near: float = 30.0, up: float = 1.0
) -> tuple[list, int, float]:
    """Trees (positions (N,3) world m, their base) within `near` m of the
    route whose base is more than `up` m above the highest ground under them
    (detailed ground, else the filler): [(s0, s1, side, d0, d1)], count, worst
    height."""
    from scipy.spatial import cKDTree

    from ..geometry import arclength

    if not len(trees):
        return [], 0, 0.0
    d, i = cKDTree(route[:, :2]).query(trees[:, :2], distance_upper_bound=near)
    m = np.isfinite(d)
    T, d, i = trees[m], d[m], i[m]
    ij = np.floor((T[:, :2] - detail.lo) / detail.cell).astype(np.int64)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < detail.z.shape[0]) & (ij[:, 1] < detail.z.shape[1])
    T, d, i, ij = T[ok], d[ok], i[ok], ij[ok]
    zg = detail.z[ij[:, 0], ij[:, 1]]
    zf = filler.z[ij[:, 0], ij[:, 1]]
    ground = np.where(np.isfinite(zg), zg, zf)
    rise = T[:, 2] - ground
    bad = np.isfinite(ground) & (rise > up)
    if not bad.any():
        return [], 0, 0.0
    tang = route[np.minimum(i + 1, len(route) - 1), :2] - route[np.maximum(i - 1, 0), :2]
    rel = T[:, :2] - route[i, :2]
    side = np.where(tang[:, 0] * rel[:, 1] - tang[:, 1] * rel[:, 0] > 0, "L", "R")
    s = arclength(route)[i]
    return _runs(s[bad], side[bad], d[bad], gap=15.0, min_len=0.0), int(bad.sum()), float(rise[bad].max())


def report_lines(res: Coverage, n: int = 8) -> list[str]:
    def fmt(runs):
        return ", ".join(f"{a:.0f}-{b:.0f} m ({sd}, {d0:.0f}-{d1:.0f} m)" for a, b, sd, d0, d1 in runs[:n]) + (
            f" ... ({len(runs)} in all)" if len(runs) > n else ""
        )

    # hints, not verdicts: spline-mesh verges, small rocks and scatter are not
    # counted as ground (Loutraki: reported gaps looked fine in the game)
    out = []
    if res.holes:
        out.append("coverage: possible gaps in the detailed ground beside the road at " + fmt(res.holes))
    if res.filler_on_top:
        out.append("coverage: possibly filler above the detailed ground at " + fmt(res.filler_on_top))
    if not out:
        out.append(f"coverage: detailed ground everywhere beside the road ({res.near_cells} cells of 1 m checked)")
    return out


def render_png(path: str, detail: Grid, filler: Grid, hole, over, route: np.ndarray, max_px: int = 2400) -> None:
    """Top-down picture: detailed ground shaded by height, filler blue, holes
    red, filler on top orange, the road black."""
    from PIL import Image

    zd, zf = detail.z, filler.z
    img = np.zeros(zd.shape + (3,), np.uint8)
    img[:] = (20, 20, 24)
    fin = np.isfinite(zd)
    if fin.any():
        lo, hi = np.percentile(zd[fin], [2, 98])
        t = np.clip((zd - lo) / max(hi - lo, 1.0), 0, 1)
        g = (90 + 110 * t).astype(np.uint8)
        img[fin] = np.stack([g * 0.85, g, g * 0.75], -1)[fin].astype(np.uint8)
    fill_only = np.isfinite(zf) & ~fin
    img[fill_only] = (60, 90, 170)
    img[hole] = (230, 40, 40)
    img[over] = (250, 150, 30)
    ij = np.floor((route[:, :2] - detail.lo) / detail.cell).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < zd.shape[0]) & (ij[:, 1] < zd.shape[1])
    img[ij[ok, 0], ij[ok, 1]] = (0, 0, 0)
    im = Image.fromarray(np.transpose(img, (1, 0, 2))[::-1])  # x right, y up
    s = max(im.size) / max_px
    if s > 1:
        im = im.resize((int(im.size[0] / s), int(im.size[1] / s)), Image.NEAREST)
    else:
        s = 1.0
    # distance marks along the route every 500 m (as in the report)
    from PIL import ImageDraw

    from ..geometry import arclength

    dr = ImageDraw.Draw(im)
    st = arclength(route)
    ny = zd.shape[1]
    for m in np.arange(0.0, st[-1] + 1, 500.0):
        k = int(np.searchsorted(st, m))
        if k >= len(route):
            continue
        cx = (route[k, 0] - detail.lo[0]) / detail.cell / s
        cy = (ny - 1 - (route[k, 1] - detail.lo[1]) / detail.cell) / s
        dr.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(255, 255, 255), outline=(0, 0, 0))
        dr.text((cx + 6, cy - 6), f"{m:.0f} m", fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path)
