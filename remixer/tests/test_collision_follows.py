# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Baked collision follows its actor's visuals (moved, kept or left out with it)."""

import numpy as np

from stagegen.build.wp import ActorVisuals, _actor_of_soft, _tri_components, _ue_rot
from stagegen.geometry import rot_z


def _world(local_cm, loc_cm, rot, scale=np.ones(3)):
    """A mesh's vertices in the world (m), as the engine places them."""
    return ((local_cm * scale) @ _ue_rot(rot) + loc_cm) / 100


def test_moved_actor_takes_its_collision_along():
    rng = np.random.default_rng(3)
    local = rng.uniform(-300, 300, (40, 3))  # a log stack, cm
    S = np.array([1.2, 0.8, 1.0])
    loc0, rot0 = np.array([12_000.0, -4_500.0, 230.0]), np.array([3.0, 40.0, -2.0])
    # a piece's rigid move (yaw + translation) plus join smoothing's extra yaw
    yaw, t = np.radians(-73.0), np.array([5_310.0, 870.0, -12.5])
    loc1 = rot_z(yaw) @ (loc0 / 100) + t + np.array([0.4, -0.2, 0.3])
    rot1 = rot0 + np.array([0.0, np.degrees(yaw) + 1.5, 0.0])
    rec = ActorVisuals.moved(loc0 / 100, rot0, loc1, rot1)
    before = _world(local, loc0, rot0, S)  # its collision where the prop stood
    after = _world(local, loc1 * 100, rot1, S)  # the prop where it stands now
    assert np.allclose(ActorVisuals.apply(before, rec), after, atol=1e-6)


def test_unrotated_actor_moves_like_a_piece():
    # pitch and roll zero, yaw added: the same as moving the collision with
    # the piece's own rotation (as the tiles' collision is moved)
    yaw, t = np.radians(121.0), np.array([100.0, -50.0, 3.0])
    p0 = np.array([30.0, 40.0, 5.0])
    rec = ActorVisuals.moved(p0, None, rot_z(yaw) @ p0 + t, np.array([0.0, np.degrees(yaw), 0.0]))
    V = p0 + np.array([[1.0, 2.0, 0.5], [-3.0, 0.0, 1.0]])
    assert np.allclose(ActorVisuals.apply(V, rec), V @ rot_z(yaw).T + t)


def test_records_default_to_dropped():
    vis = ActorVisuals()
    vis.note(0, 0, "SM_LogStack_UAID_1", ActorVisuals.DROP)
    vis.note(0, 0, "SM_LogStack_UAID_1", ActorVisuals.moved(np.zeros(3), None, np.ones(3), None))
    assert (0, "SM_LogStack_UAID_1") in vis.known
    assert vis.record(0, 0, "SM_LogStack_UAID_1")[0] == "move"  # the move replaces the default
    # a layer whose cells don't show it (main level, route cells: not copied)
    assert vis.record(0, 1, "SM_LogStack_UAID_1") == ActorVisuals.DROP
    assert (1, "SM_LogStack_UAID_1") not in vis.known  # another level's actor of that name


def test_foliage_moved_if_any_instances_moved():
    vis = ActorVisuals()
    vis.foliage(0, 0, "PCGGrassContainer_3", False)
    assert not vis.fol[(0, 0, "PCGGrassContainer_3")]
    vis.foliage(0, 0, "PCGGrassContainer_3", True)
    vis.foliage(0, 0, "PCGGrassContainer_3", False)
    assert vis.fol[(0, 0, "PCGGrassContainer_3")]
    assert (0, "PCGGrassContainer_3") in vis.fol_known


def test_actor_of_soft_path():
    sub = b"\x2a\x00\x00\x00PersistentLevel.StaticMeshActor_UAID_0123\x00"
    assert _actor_of_soft(sub) == "StaticMeshActor_UAID_0123"
    sub = b"\x2a\x00\x00\x00PersistentLevel.BP_Logs_C_7.StaticMeshComponent0\x00"
    assert _actor_of_soft(sub) == "BP_Logs_C_7"
    assert _actor_of_soft(b"\x00\x00\x00\x00.SM_LevelTrack0101_GEN") == "SM_LevelTrack0101_GEN"


def test_tri_components_one_per_instance():
    # two separate boxes' worth of triangles merged into one mesh, a third
    # part sharing a vertex with the first
    tri = np.array([[0, 1, 2], [2, 1, 3], [4, 5, 6], [6, 5, 7], [3, 8, 9]])
    lab = _tri_components(tri, 10)
    assert lab[0] == lab[1] == lab[4] and lab[2] == lab[3] and lab[0] != lab[2]
    assert len(_tri_components(np.zeros((0, 3), int), 0)) == 0


def test_foliage_parts_move_like_their_instances():
    from stagegen.build.wp import _move_parts

    rng = np.random.default_rng(5)
    # three rocks (tetrahedra) merged into one collision mesh
    V, T = [], []
    for k, c in enumerate([(0, 0, 0), (40, 5, 1), (90, -20, 2)]):
        V += list(np.asarray(c, float) + rng.uniform(-1, 1, (4, 3)))
        T += [[4 * k + a, 4 * k + b, 4 * k + d] for a, b, d in ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))]
    V, T = np.array(V), np.array(T)
    yaw, t = np.radians(35.0), np.array([1000.0, 200.0, 5.0])

    def rule(P):  # a piece's rigid move; the rock near x = 40 is hidden
        return np.abs(P[:, 0] - 40) > 10, P @ rot_z(yaw).T + t, np.full(len(P), yaw)

    Vn, idx, n_t = _move_parts(V, T.ravel(), rule)
    assert n_t == 8 and len(Vn) == 8  # two rocks kept, whole
    keep_v = np.r_[0:4, 8:12]
    assert np.allclose(np.sort(Vn, 0), np.sort(V[keep_v] @ rot_z(yaw).T + t, 0))
    # triangles still index their own rock's corners
    assert np.allclose(Vn[idx.reshape(-1, 3)], (V[T[np.r_[0:4, 8:12]]] @ rot_z(yaw).T + t))


def test_with_vertices_writes_the_baked_frame():
    from stagegen.build.wp import _with_vertices
    from stagegen.build.writers import MeshOut

    m = MeshOut(np.zeros((3, 3), np.float32), np.array([0, 1, 2], np.uint32), -4, (1, 0), (2, 0), b"x", np.zeros(4))
    out = _with_vertices(m, np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0], [7.0, 8.0, 9.0]]))
    assert np.allclose(out.vertices[0], [1.0, 3.0, 2.0])  # (x, up, y)
    assert out.material_ref == -4 and out.soft_sub == b"x" and out.indices.dtype == np.uint32
