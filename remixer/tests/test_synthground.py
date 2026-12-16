# SPDX-License-Identifier: GPL-3.0-or-later
"""The ground of a pace-notes stage as it is drawn (build/synthground.py): no triangles missing between the road's strip
and the ground beside it, things kept at their height."""

import numpy as np
from scipy.spatial import cKDTree

from stagegen.build.drivecheck import probe
from stagegen.build.synth import ground_field, road_strip
from stagegen.build.synthground import OriginalGround, Surface, as_col, keep_under, on_street, parts_of, real_field, stitched
from stagegen.geometry import resample


def hairpin():
    """A 400 m road with a tight hairpin (12 m radius) in it, climbing."""
    a = np.linspace(0, np.pi, 40)
    P = np.vstack([np.c_[np.linspace(0, 180, 90), np.zeros(90)], np.c_[180 + 12 * np.sin(a), 12 - 12 * np.cos(a)][1:],
                   np.c_[np.linspace(180, 0, 90), np.full(90, 24.0)][1:]])
    return resample(np.c_[P, np.linspace(0, 20, len(P))], 2.0)


def test_surface_is_probe():
    rng = np.random.default_rng(1)
    c = rng.uniform(0, 100, (800, 1, 3))
    T = c + rng.normal(0, 1, (800, 3, 3)) * rng.choice([0.5, 3, 20], (800, 1, 1))
    Q = rng.uniform(0, 100, (3000, 2))
    z = probe(as_col(T), Q, np.full(len(Q), 40.0), above=5.0)[0]
    np.testing.assert_allclose(Surface(T).top(Q, np.full(len(Q), 40.0), 5.0), z)


def test_ground_and_strip_leave_no_gap_and_no_ledge():
    cl = hairpin()
    H = ground_field(cl)
    st = road_strip(cl, half_road=3.0, reach=48.0, ground=H, fine=True, blend=lambda s: (np.full(len(s), 25.0), np.full(len(s), 45.0)))
    V, T = stitched(resample(cl, 10.0), H, st.terrain_v, st.terrain_t, st.terrain_edge, under=(st.road_v, st.road_t))
    tris = np.concatenate([st.terrain_v[st.terrain_t], st.road_v[st.road_t], V[T]])
    e0, e1 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    up = e0[:, 0] * e1[:, 1] - e0[:, 1] * e1[:, 0] > 0  # (what the game draws)
    surf = Surface(tris[up])
    g = np.stack(np.meshgrid(np.arange(-60, 260, 0.5), np.arange(-80, 110, 0.5), indexing="ij"), -1).reshape(-1, 2)
    d, i = cKDTree(cl[:, :2]).query(g)
    near = (d < 46) & (i > 5) & (i < len(cl) - 6)  # (beside the road, not past its ends)
    z = surf.top(g)
    assert np.isfinite(z[near]).all(), "a gap to look through"
    Z = np.where(near, z, np.nan).reshape(640, 380)
    jump = np.nanmax(np.abs(np.diff(Z, axis=0)))
    assert jump < 2.0, f"a ledge of {jump:.1f} m"


def test_blocks_hold_every_triangle():
    cl = hairpin()
    H = ground_field(cl)
    st = road_strip(cl, half_road=3.0, reach=48.0, ground=H, fine=True, blend=lambda s: (np.full(len(s), 25.0), np.full(len(s), 45.0)))
    m = stitched(resample(cl, 10.0), H, st.terrain_v, st.terrain_t, st.terrain_edge)
    parts = parts_of([m], ((600, 1100),), 100)
    assert sum(len(p[0][1]) for p in parts) == len(m[1])
    assert all(len(p[0][0]) <= 600 and len(p[0][1]) <= 1100 for p in parts)
    assert parts_of([m], ((600, 1100),), 2) is None


def orig(tris):
    o = OriginalGround(None, {}, {}, [np.asarray(tris, float)])
    return o


def test_where_the_level_draws_no_ground_the_ground_around_it():
    o = orig([[[0, 0, 5], [50, 0, 5], [0, 50, 5]]])
    assert o.top([[10, 10]])[0] == 5
    assert abs(o.top([[60, 5]])[0] - 5) < 1e-6  # (beside it)
    assert np.isnan(o.top([[900, 900]])[0])


def test_real_terrain_at_the_start_hills_along_the_generated_road():
    o = orig([[[-900, -900, 30], [900, -900, 30], [0, 1500, 30]]])
    R, t = np.eye(3), np.array([1000.0, 0, 2.0])
    start, rest = np.c_[np.linspace(1000, 1200, 50), np.zeros(50)], np.c_[np.linspace(1200, 3000, 400), np.zeros(400)]
    G, w = real_field(lambda xy: np.zeros(len(xy)), o, [(R, t, start)], [rest])
    np.testing.assert_allclose(G([[1020, 60]]), [32.0])  # (its own terrain, moved with it)
    np.testing.assert_allclose(G([[2500, 60]]), [0.0])
    assert w([[1020, 60]])[0] == 1 and w([[2500, 60]])[0] == 0


def test_keep_under():
    V = np.array([[0, 0, 5.0], [10, 0, 5], [0, 10, 5]])
    out = keep_under(V, np.array([[0, 1, 2]]), np.array([[2, 2, 4.0]]), 0.5)
    assert Surface(out[None]).top([[2, 2]])[0] <= 3.5 + 1e-6


def test_spikes_of_ground_go_and_banks_stay():
    import numpy as np

    from stagegen.build.synth import no_spikes

    cols = np.array([False] * 4 + [True] * 12)
    D = np.zeros((30, 16))
    D[:, 10:] = 5.0  # a cliff all along
    D[12:14, 5:8] = 3.0  # two cross-sections that read its top
    D[20:22, 1:3] = 3.0  # (on the road: not looked at)
    out = no_spikes(D, cols)
    assert (out[12:14, 5:8] == 0).all()
    assert (out[:, 10:] == 5.0).all()
    assert (out[20:22, 1:3] == 3.0).all()


def test_the_car_on_the_street_not_in_it():
    road = np.c_[np.arange(0.0, 101.0), np.zeros(101), np.arange(0.0, 101.0) * 0.05]
    q = lambda x, y, up: [x, y, x * 0.05 + up]  # noqa: E731
    street = np.array([[q(-5, -6, 0.2), q(44, -6, 0.2), q(44, 6, 0.2)], [q(-5, -6, 0.2), q(44, 6, 0.2), q(-5, 6, 0.2)],
                       [q(0, 3, 1.4), q(20, 3, 1.4), q(20, 5, 1.4)]])  # (a wall's top over it: not the street)
    V = np.array([[x, y, x * 0.05] for x in np.arange(0.0, 100.0, 2.0) for y in (-20.0, -4.0, 0.0, 4.0)])
    up = on_street(V, street, road)[:, 2] - V[:, 2]
    near, x = np.abs(V[:, 1]) < 9, V[:, 0]
    np.testing.assert_allclose(up[near & (x < 33)], 0.2, atol=1e-6)
    assert (up[~near] == 0).all() and (up[x > 44] == 0).all()
    along = up[(V[:, 1] == 0)]
    assert np.abs(np.diff(along)).max() < 0.05  # (no step where the street ends)

