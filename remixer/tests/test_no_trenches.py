"""A trench between the road's wall and the ground behind it is filled; a slope or a drop stays."""

import numpy as np

from stagegen.build.synth import no_trenches

X = np.tile(np.arange(-30.0, 30.5, 0.5), (60, 1))
HALF = np.full(60, 3.0)


def flat():
    return np.where(np.abs(X) <= 3.0, 0.0, -0.5)


def test_a_trench_is_filled_to_under_the_road():
    D = flat()
    t = (X > 4) & (X < 8)
    D[20:40][t[20:40]] = -6.0
    out = no_trenches(D, X, HALF, 2.0)
    assert out[20:40][t[20:40]].min() > -1.6
    assert out.max() <= 0.0
    assert np.abs(np.diff(out, axis=0)).max() < 2.0  # (no new step along the road)
    assert (out[np.abs(X) <= 3.0] == 0.0).all()
    assert (out[X < -3.0] == D[X < -3.0]).all()


def test_a_drop_with_the_valley_under_it_stays():
    D = np.where(X > 4, -6.0 - 0.2 * np.maximum(X - 4, 0), flat())
    assert (no_trenches(D, X, HALF, 2.0) == D).all()


def test_a_ditch_and_a_bank_stay():
    D = np.where(np.abs(X) <= 3, 0.0, np.where(np.abs(X) < 5, -0.7, 2.0))
    assert (no_trenches(D, X, HALF, 2.0) == D).all()
