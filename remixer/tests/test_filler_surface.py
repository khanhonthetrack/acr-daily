# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The filler's surface over the road: its triangles are big, so a triangle
with its corners on two slopes can lie above the road in the dip between
them although no corner is near the road."""

import numpy as np

from stagegen.build.mesh_clip import surface_over, tris_above

# one 100 m triangle: corners at 20 m height, road point in the middle at 5 m
T = np.array([[[0.0, 0.0, 20.0], [100.0, 0.0, 20.0], [0.0, 100.0, 20.0]]])


def test_triangle_above_a_road_point_inside_it():
    road = np.array([[30.0, 30.0, 5.0]])
    assert surface_over(T, road)[0] == 15.0
    assert tris_above(T, road, 1.0)[0]


def test_triangle_below_the_road_is_kept():
    road = np.array([[30.0, 30.0, 25.0]])
    assert surface_over(T, road)[0] == -5.0
    assert not tris_above(T, road, 1.0)[0]


def test_points_outside_do_not_count():
    road = np.array([[90.0, 90.0, 0.0]])  # beyond the hypotenuse
    assert surface_over(T, road)[0] == -np.inf
    assert not tris_above(T, road, 1.0)[0]
