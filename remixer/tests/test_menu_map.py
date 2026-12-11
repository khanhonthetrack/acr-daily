# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The stage menu's route map and elevation profile (synthetic)."""

from __future__ import annotations

import numpy as np

from stagegen.build.menu_map import ELEV_SIZE, MAP_SIZE, elevation_profile, route_map, simplify


def test_simplify_keeps_corners_and_drops_straight_runs():
    P = np.r_[np.c_[np.linspace(0, 100, 201), np.zeros(201)], np.c_[np.full(200, 100.0), np.linspace(0.5, 100, 200)]]
    Q = simplify(P, 0.1)
    assert len(Q) == 3
    assert np.allclose(Q, [[0, 0], [100, 0], [100, 100]])


def test_route_map_draws_red_route_on_transparent_ground():
    t = np.linspace(0, 2 * np.pi, 500)
    xy = np.c_[1000 * np.cos(t), 600 * np.sin(t)] + 5000
    im = route_map(xy)
    assert im.size == MAP_SIZE and im.mode == "RGBA"
    a = np.asarray(im)
    red = (a[..., 0] > 180) & (a[..., 1] < 80) & (a[..., 3] > 200)
    assert red.sum() > 1000  # the line
    assert (a[..., 3] == 0).mean() > 0.8  # mostly transparent


def test_elevation_profile_spans_the_picture():
    s = np.linspace(0, 5000, 1000)
    im = elevation_profile(s, 300 + 50 * np.sin(s / 700))
    assert im.size == ELEV_SIZE
    a = np.asarray(im)
    cols = np.flatnonzero((a[..., 3] > 100).any(0))
    assert cols.min() < 15 and cols.max() > ELEV_SIZE[0] - 15
