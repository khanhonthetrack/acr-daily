# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Coverage from above (synthetic): holes beside the road, filler on top."""

from __future__ import annotations

import numpy as np

from stagegen.build.coverage import Grid, analyse, report_lines


def quad_tris(x0, x1, y0, y1, z):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return np.array([[a, b, c], [a, c, d]], float)


def ground(skip=None, step=2.0, z=0.0):
    """Detailed ground of small quads over x 0..200, y -40..40, without the
    rectangle skip=(x0, x1, y0, y1)."""
    T = []
    for x in np.arange(0, 200, step):
        for y in np.arange(-40, 40, step):
            if skip and skip[0] <= x < skip[1] and skip[2] <= y < skip[3]:
                continue
            T.append(quad_tris(x, x + step, y, y + step, z))
    return np.vstack(T)


ROUTE = np.c_[np.arange(0, 200.5, 0.5), np.zeros(401), np.zeros(401)]  # along +x: left is +y


def grids():
    lo, hi = (-5, -50), (205, 50)
    return Grid.empty(lo, hi), Grid.empty(lo, hi)


def test_full_ground_has_no_findings():
    det, fil = grids()
    det.add_tris(ground())
    res, hole, over = analyse(det, fil, ROUTE)
    assert not res.holes and not res.filler_on_top and res.near_cells > 0
    assert report_lines(res)[0].startswith("coverage: detailed ground everywhere")


def test_hole_on_the_right_is_found_where_it_is():
    det, fil = grids()
    det.add_tris(ground(skip=(80, 110, -20, -6)))  # right of the road (y < 0), 6-20 m out
    res, _, _ = analyse(det, fil, ROUTE)
    assert len(res.holes) == 1
    s0, s1, side, d0, d1 = res.holes[0]
    assert side == "R" and 78 <= s0 <= 82 and 106 <= s1 <= 111 and 5 <= d0 <= 8 and 18 <= d1 <= 21
    assert "possible gaps" in report_lines(res)[0]


def test_narrow_strip_at_the_road_edge_is_not_a_hole():
    det, fil = grids()
    det.add_tris(ground(skip=(20, 180, 4, 7)))  # a 3 m band along the left verge (spline meshes there)
    res, _, _ = analyse(det, fil, ROUTE)
    assert not res.holes


def test_filler_above_the_ground_is_found():
    det, fil = grids()
    det.add_tris(ground())
    fil.add_tris(quad_tris(-5, 205, -50, 50, -1.5))  # under the ground: fine
    fil.add_tris(quad_tris(30, 60, 8, 30, 3.0))  # a slab on the left
    res, _, _ = analyse(det, fil, ROUTE)
    assert not res.holes and len(res.filler_on_top) == 1
    assert res.filler_on_top[0][2] == "L"


def test_big_triangles_leave_no_false_gaps():
    det, fil = grids()
    det.add_tris(quad_tris(-5, 205, -50, 50, 0.0))  # two triangles over everything
    res, _, _ = analyse(det, fil, ROUTE)
    assert not res.holes
