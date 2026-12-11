# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Undoing a piece's join smoothing (ownership at joins looks up the source frame)."""

import numpy as np

from stagegen.build.wp import _unwarp_xy
from stagegen.joins import join_shears


def test_unwarp_inverts_join_smoothing():
    # a 15 deg kink crossing the tile line obliquely, both sides' shears
    prev, nxt = join_shears(
        np.array([100.0, 50.0]), np.radians(70.0), np.radians(10.0), np.radians(25.0), 0.02, -0.03, 120.0, 120.0
    )
    assert prev is not None
    rng = np.random.default_rng(2)
    U = np.array([100.0, 50.0]) + rng.uniform(-150, 150, (500, 2))
    for shears in ([prev], [nxt], [prev, nxt]):
        Q = U.copy()
        for sh in shears:
            Q = sh.apply(Q)
        assert np.abs(Q - U).max() > 0.5  # it does move points (metres near the join)
        assert np.allclose(_unwarp_xy(shears, Q), U, atol=1e-3)


def test_unwarp_without_shears_is_identity():
    Q = np.array([[1.0, 2.0], [3.0, 4.0]])
    assert np.array_equal(_unwarp_xy([], Q), Q)
