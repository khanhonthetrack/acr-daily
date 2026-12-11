# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""A level's track tile mesh as a template filled with generated geometry."""

import numpy as np
import pytest


@pytest.mark.game
def test_road_tile_filled_with_a_generated_strip(paks):
    from stagegen.build.mesh_clip import find_lods, mesh_export_index
    from stagegen.build.mesh_fill import capacity, fill_payload, strip_geom, vertex_layout
    from stagegen.build.synth import road_strip
    from stagegen.extract.iostore import base_game_fs
    from stagegen.extract.zen import Package

    fs = base_game_fs(paks)
    p = next(
        x for x in fs.index if "/WalesS4HafrenSouth/GeneratedSplits/" in x and x.endswith("Track0004_Road_0.uasset")
    )
    k = Package(fs.read(p))
    b = k.export_bytes(k.exports[mesh_export_index(k)])
    caps = capacity(b)
    s = np.linspace(0, 300, 151)
    st = road_strip(np.c_[s, 20 * np.sin(s / 50), 50 + 0 * s])
    g = strip_geom(st.road_v, st.road_t, st.road_uv, np.zeros(3))
    assert len(g.positions) <= caps[0][0] and len(g.tris) <= caps[0][1]
    nb = fill_payload(b, [g, None, None])
    assert len(nb) == len(b)  # buffers keep their size
    lods = find_lods(nb)
    P = np.frombuffer(nb, "<f4", 3 * lods[0].n, lods[0].pos_off).reshape(-1, 3)
    assert np.allclose(P[: len(g.positions)], g.positions, atol=0.01)
    for off, cnt, w in lods[0].index_bufs:  # our triangles first, then degenerate ones
        tri = np.frombuffer(nb, "<u4" if w == 4 else "<u2", cnt // w, off).reshape(-1, 3)
        assert (tri[: len(g.tris)] == g.tris).all()
        assert (tri[len(g.tris) :] == 0).all()
    lay = vertex_layout(nb, lods[0].pos_off, lods[0].n)
    dt = "<f2" if lay.uv_elem == 4 else "<f4"
    uv = np.frombuffer(nb, dt, 2 * lay.num_tex * lods[0].n, lay.uv_off).reshape(lods[0].n, lay.num_tex, 2)
    assert np.allclose(uv[: len(g.uvs), 0], g.uvs, atol=1e-2)
