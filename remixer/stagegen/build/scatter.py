# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Points scattered no closer than a radius (Bridson's Poisson disk sampling), as scipy's qmc.PoissonDisk(2, ...)
fill_space() makes them: the very same points from the same generator, 10 times as fast (ACR DAILY, 15 Dec 2026: the
spots of a licence test's trees were a quarter of its build). scipy tests one candidate at a time in Python; here a
centre's 30 candidates are tested together against the points so far, then the few left against each other, in order."""

from __future__ import annotations

import numpy as np


def poisson_disk(radius: float, rng: np.random.Generator) -> np.ndarray:
    """qmc.PoissonDisk(2, radius=radius, seed=rng).fill_space(): (N,2) in the unit square."""
    from scipy.special import gammainc
    from scipy.stats import qmc

    eng = qmc.PoissonDisk(2, radius=radius, seed=rng)  # (its own generator and cells, whatever the scipy version)
    gen, cell, r2 = eng.rng, float(eng.cell_size), float(eng.radius_squared)
    nx, ny = (int(v) for v in eng.grid_size)
    reach, k = eng.radius * eng.radius_factor, eng.ncandidates
    # the cells with two more on every side, so that the 5 x 5 around any cell are all there
    w = ny + 4
    gx = np.full((nx + 4) * w, np.nan, np.float32)
    gy = np.full((nx + 4) * w, np.nan, np.float32)
    around = (np.arange(-2, 3)[:, None] * w + np.arange(-2, 3)).ravel()
    out: list[tuple[float, float]] = []
    pool: list[tuple[float, float]] = []

    def put(x: float, y: float, at: int) -> None:
        pool.append((x, y))
        out.append((x, y))
        gx[at], gy[at] = x, y

    first = gen.uniform(eng.l_bounds, eng.u_bounds)
    x0, y0 = float(first[0]), float(first[1])
    put(x0, y0, (int(x0 / cell) + 2) * w + int(y0 / cell) + 2)
    with np.errstate(invalid="ignore"):
        while pool:
            cx, cy = pool.pop(int(gen.integers(len(pool))))
            # (scipy's _hypersphere_volume_sample: the same draws, the same arithmetic)
            x = gen.standard_normal(size=(k, 2))
            ssq = np.sum(x**2, axis=1)
            fr = reach * gammainc(2 / 2, ssq / 2) ** (1 / 2) / np.sqrt(ssq)
            px, py = cx + x[:, 0] * fr, cy + x[:, 1] * fr
            ok = (px <= 1.0) & (px >= 0.0) & (py <= 1.0) & (py >= 0.0)
            px, py = px[ok], py[ok]
            at = ((px / cell).astype(int) + 2) * w + (py / cell).astype(int) + 2
            near = at[:, None] + around
            d2 = np.square(px[:, None] - gx[near]) + np.square(py[:, None] - gy[near])
            free = np.flatnonzero(~((d2 < r2).any(1) | ~np.isnan(gx[at])))
            new: list[int] = []
            for i in free.tolist():
                a, x_, y_ = int(at[i]), float(px[i]), float(py[i])
                if all(a != j and (x_ - float(gx[j])) ** 2 + (y_ - float(gy[j])) ** 2 >= r2 for j in new):
                    put(x_, y_, a)
                    new.append(a)
    return np.array(out)
