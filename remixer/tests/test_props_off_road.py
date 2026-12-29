"""A prop whose collision would stand on the new road (ACR DAILY issue #127): build/wp.py standing_on_road."""

import numpy as np
from scipy.spatial import cKDTree

from stagegen.build.wp import standing_on_road

LINE = np.c_[np.zeros(401), np.arange(0, 200.5, 0.5), np.full(401, 10.0)]  # a road straight on in y, 10 m up
TREE = cKDTree(LINE[:, :2])
HALF = 2.5


def wall(x0, y0, x1, y1, bottom=10.0, top=10.6):
    """A thin wall from one point to another: two triangles."""
    V = np.array([[x0, y0, bottom], [x1, y1, bottom], [x1, y1, top], [x0, y0, top]], float)
    return V, np.array([0, 1, 2, 0, 2, 3])


def on_road(*a, **k):
    return standing_on_road(*wall(*a, **k), TREE, LINE, HALF)


def test_a_wall_beside_the_road():
    assert on_road(3.5, 50, 3.5, 63) == 0


def test_a_wall_across_it_corners_far_off():
    assert on_road(-9, 50, 9, 62) > 2.3  # (no corner within 9 m of the road)


def test_only_its_end_on_the_edge():
    assert 0.4 < on_road(2.0, 50, 12, 55) < 0.7


def test_over_the_road_and_under_it():
    assert on_road(-9, 50, 9, 50, bottom=14.0, top=16.0) == 0  # (a gantry's beam)
    assert on_road(-9, 50, 9, 50, bottom=9.0, top=10.05) == 0  # (a drain, a kerb)
