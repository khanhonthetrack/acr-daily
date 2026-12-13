# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Generated ground along a route (synthetic stages, first step)."""

import numpy as np

from stagegen.build.synth import MAX_GRADE, road_strip


def flipped(V, T):
    A = V[T]
    cr = (A[:, 1, 0] - A[:, 0, 0]) * (A[:, 2, 1] - A[:, 0, 1]) - (A[:, 1, 1] - A[:, 0, 1]) * (A[:, 2, 0] - A[:, 0, 0])
    return int((cr <= 0).sum())


def s_curves():
    s = np.linspace(0, 600, 301)
    return np.c_[s, 25 * np.sin(s / 40), 100 + 5 * np.sin(s / 90)]


def test_no_folds_on_smooth_corners():
    st = road_strip(s_curves())
    assert flipped(st.road_v, st.road_t) == 0
    assert flipped(st.terrain_v, st.terrain_t) == 0


def test_road_follows_the_route_and_has_its_width():
    cl = s_curves()
    st = road_strip(cl, half_road=3.5, extend=0)
    # every road vertex within the half width of the centreline, at its height (crown 2 %)
    from scipy.spatial import cKDTree

    d, i = cKDTree(cl[:, :2]).query(st.road_v[:, :2])
    assert d.max() < 3.5 + 0.3
    assert np.abs(st.road_v[:, 2] - cl[i, 2]).max() < 0.15


def test_strip_runs_past_both_ends():
    cl = s_curves()
    st = road_strip(cl, extend=40.0)
    x = st.road_v[:, 0]
    assert x.min() < cl[0, 0] - 35 and x.max() > cl[-1, 0] + 30


def test_tight_corner_does_not_fold_the_road():
    th = np.linspace(0, np.pi, 80)
    hair = np.c_[15 * np.cos(th), 15 * np.sin(th), np.zeros(80)]  # R = 15 m
    lead = np.c_[np.full(40, 15.0), np.linspace(-60, 0, 40), np.zeros(40)]
    out = np.c_[np.full(40, -15.0), np.linspace(0, -60, 40), np.zeros(40)]
    cl = np.vstack([lead[:-1], hair, out[1:]])
    st = road_strip(cl)
    assert flipped(st.road_v, st.road_t) == 0


def test_terrain_vertices_carry_their_offset():
    from scipy.spatial import cKDTree

    s = np.linspace(0, 600, 301)
    cl = np.c_[s, np.zeros_like(s), 100 + 0 * s]  # straight: offsets are |y|
    st = road_strip(cl, half_road=3.0, extend=0)
    assert len(st.terrain_vlat) == len(st.terrain_v)
    d, _ = cKDTree(cl[:, :2]).query(st.terrain_v[:, :2])
    assert np.abs(st.terrain_vlat - d).max() < 0.05


def test_variable_road_width():
    from scipy.spatial import cKDTree

    s = np.linspace(0, 600, 301)
    cl = np.c_[s, np.zeros_like(s), 100 + 0 * s]  # straight: distances are exact
    hw = 3.0 + 1.0 * (s > 300)  # 6 m wide, then 8 m
    st = road_strip(cl, half_road=hw, extend=0)
    d, i = cKDTree(cl[:, :2]).query(st.road_v[:, :2])
    assert abs(d[cl[i, 0] < 280].max() - 3.0) < 0.05
    assert abs(d[cl[i, 0] > 320].max() - 4.0) < 0.05


def test_corner_mix_and_generated_road():
    from stagegen.build.synth import corner_mix, generate_middle, road_widths

    assert corner_mix("fast:100") == {1: 0, 2: 0, 3: 0, 4: 0, 5: 50.0, 6: 50.0}
    P = generate_middle(np.array([0, 0, 300.0]), 0.0, 0.0, 2000, seed=4, mix=corner_mix("medium:1"))
    seg = np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)
    assert abs(seg.sum() - 2000) < 10
    assert np.abs(np.diff(P[:, 2]) / seg).max() <= MAX_GRADE + 0.001  # grade limit
    w = road_widths(P, 7.0, 0.15, 5.0, 6.0, seed=1)
    assert abs(w[0] - 5.0) < 1e-6 and abs(w[-1] - 6.0) < 1e-6 and 5.9 < w[len(w) // 2] / 1.0 < 8.1


def test_pacenotes_in_stage_out():
    """A road written as pacenotes reads back as the same calls (directions in the game's frame)."""
    from stagegen.build.synth import generate_middle
    from stagegen.pacenotes import generate

    txt = "L4 long into R2 100 crest R5 50 L3 R6 long 150 L2"
    P = generate_middle(np.array([0, 0, 300.0]), 0.0, 0.0, 0, seed=1, notes=txt)
    calls = [n.text for n in generate(P, 2.0)]
    corner = lambda t: next((w for w in t.split() if w.startswith(("Left", "Right"))), None)  # noqa: E731
    want = ["Left4", "Right2", "Right5", "Left3", "Right6", "Left2"]
    got = [corner(t) for t in calls if corner(t)]
    assert got == want, calls
    assert any("OverCrest" in t.split() for t in calls), calls
    # the gaps written in the notes come back as the co-driver's distance calls
    assert any(t.startswith("Dist") for t in calls), calls


def test_pacenote_calls_are_the_games_words():
    """Every generated word is one the co-driver has (the game's tables)."""
    from stagegen.pacenotes import generate

    words = {"And", "Into", "Caution", "Long", "VeryLong", "Short", "OverCrest", "Tightens", "Opens", "Dip"}
    words |= {f"{s}{c}" for s in ("Left", "Right") for c in ("1", "2", "3", "4", "5", "6", "HP")}
    words |= {f"Dist{d}" for d in (40, 50, 60, 70, 80, 90, 100, 130, 150, 170, 200, 250, 300, 350)}
    s = np.linspace(0, 3000, 1501)
    P = np.c_[s, 120 * np.sin(s / 150) + 30 * np.sin(s / 37), 300 + 20 * np.sin(s / 200)]
    used = {w for n in generate(P, 2.0) for w in n.text.split()}
    assert used and used <= words, used - words


def test_bend_maps_road_onto_the_generated_route():
    from stagegen.build.synth import Bend

    s = np.arange(0, 501, 1.0)
    src = np.c_[s, np.zeros_like(s), 100 + 0.02 * s]  # straight source road, rising
    new = np.c_[200 * np.sin(s / 200), 200 - 200 * np.cos(s / 200), 50 + 0 * s]  # an arc
    b = Bend(src, s, 100.0, 300.0, new, 50.0, lim=6.0)
    P, inside = b(np.array([[150.0, 2.0, 100 + 3 + 0.1], [400.0, 0.0, 108.0], [150.0, 9.0, 103.0]]))
    assert inside.tolist() == [True, False, False]  # outside the stretch / too far out
    # s=150 on the source -> 100 m along the new arc, 2 m to the left, 0.1 m above the road
    sn = 50.0 + 50.0
    c = np.array([200 * np.sin(sn / 200), 200 - 200 * np.cos(sn / 200)])
    assert abs(np.linalg.norm(P[0, :2] - c) - 2.0) < 0.05
    assert abs(P[0, 2] - 50.1) < 0.05


def test_bend_widen_scales_the_road_and_shifts_the_rest():
    from stagegen.build.synth import Bend

    src = np.c_[np.linspace(0, 500, 251), np.zeros(251), np.zeros(251)]
    s = np.linspace(0, 500, 251)
    b = Bend(src, s, 100.0, 400.0, src, 100.0, lim=22.5)
    b.widen(1.5, lambda s_: np.full(np.shape(s_), 3.0))
    lat = np.array([-10.0, -3.0, 0.0, 2.0, 3.0, 8.0])
    out = b.lat_out(lat, np.full(len(lat), 200.0))
    assert np.allclose(out, [-11.5, -4.5, 0.0, 3.0, 4.5, 9.5])
    assert np.allclose(b.lat_in(out, np.full(len(lat), 200.0)), lat)
    P, inside = b(np.c_[np.full(3, 200.0), [2.0, 0.0, 8.0], np.zeros(3)])
    assert inside.all() and np.allclose(P[:, 1], [3.0, 0.0, 9.5])


def test_coarse_ground_kept_under_a_road_in_a_dip():
    # (Elatia R6, 13 Dec 2026: the surrounding ground's 60 m LOD lay 1 m over the start road, which runs in a dip; the
    # car drove under a grid of ground). A valley 30 m grid, the road along its floor: every 2nd/4th point bridges it.
    from stagegen.build.synth import coarse, under_route

    n, sp = 70, 30.0
    i = np.arange(n)
    gi, gj = np.meshgrid(i, i, indexing="ij")
    X, Y = gi.ravel() * sp, gj.ravel() * sp
    road_y = 1005.0  # between grid lines: no grid point on the valley floor
    Z = 0.05 * np.abs(Y - road_y) ** 1.3  # steep valley sides
    V = np.c_[X, Y, Z]
    uv = V[:, :2] / 2048.0
    cl = np.c_[np.linspace(100, 1900, 200), np.full(200, road_y), np.zeros(200)]
    for k in (2, 4):
        Vc, Tc, _ = coarse(V, uv, n, k)
        # the coarse triangles bridge the valley: well above the road somewhere along it
        before = _surface_over_route(Vc, Tc, cl)
        assert before.max() > 1.0
        V2 = under_route(Vc, Tc, cl, below=2.0)
        after = _surface_over_route(V2, Tc, cl)
        assert after.max() <= -2.0 + 1e-6
        assert np.all(V2[:, 2] <= Vc[:, 2] + 1e-9)  # only ever lowered
        far = np.abs(Vc[:, 1] - road_y) > 400.0  # the ground far from the road keeps its shape
        assert np.allclose(V2[far, 2], Vc[far, 2])


def _surface_over_route(V, T, cl):
    """Height of the mesh over each route point (NaN where none)."""
    out = np.full(len(cl), np.nan)
    A = V[T]
    for k, p in enumerate(cl):
        a, b, c = A[:, 0], A[:, 1], A[:, 2]
        v0, v1, v2 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], p[:2] - a[:, :2]
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = d00 * d11 - d01 * d01
        with np.errstate(divide="ignore", invalid="ignore"):
            w1 = (d11 * d20 - d01 * d21) / den
            w2 = (d00 * d21 - d01 * d20) / den
        w0 = 1 - w1 - w2
        ins = (den != 0) & (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        if ins.any():
            j = np.flatnonzero(ins)[0]
            out[k] = w0[j] * a[j, 2] + w1[j] * b[j, 2] + w2[j] * c[j, 2] - p[2]
    return out