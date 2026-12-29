# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-FileCopyrightText: 2026 iceone88
# SPDX-License-Identifier: GPL-3.0-or-later AND MIT

"""Build a recombined base-game (World Partition) stage as a mod container.

What gets rewritten (everything else is still served by the game):
  * main level: streaming LoadingRange raised so every cell stays loaded
    (cells' actors no longer sit where the grid expects them); RVT volume
    moved over the new area.
  * every World Partition cell that holds a moved actor: root scene
    components get their piece's rigid transform. Track tiles move whole.
  * route cells (Forward/Reverse data layers): splines rebuilt along the new
    route, start/finish/split triggers re-placed.
  * the track tile meshes that are used: triangles outside the piece's road
    corridor are made degenerate, so no terrain sticks into other pieces.
  * DA_<Level>BakedData collision: tile triangles clipped with the same rule
    and transformed; props follow their piece.
  * DT_Pacenote<Name>Forward/Reverse.
"""

from __future__ import annotations

import collections
import os
import re
import struct
from dataclasses import dataclass, field

import numpy as np
from scipy.spatial import cKDTree

from ..extract.iostore import Container, GameFS, base_game_fs
from ..extract.real import WPSource
from ..extract.splines import level_splines, read_spline_points
from ..extract.zen import Package, read_name_batch
from ..geometry import arclength, headings, resample, rot_z
from ..layout import Layout
from ..pacenotes import generate
from ..tiles import Cut, TileGrid, TState

from . import writers as W
from .cityhash import name_hash
from . import container_header as CH
from .iostore_write import ChunkIn, container_header_chunk_id, retarget_container_header, write_container
from .rename import level_renamer, rename_package
from .level import decode_components, learn_rules, patched_payload
from .mesh_clip import (
    clip_mesh_payload,
    lower_under,
    displace_payload,
    find_lods,
    mesh_export_index,
    surface_over,
    warp_payload,
)
from .wp_hash import all_cells_in_top_level, drop_cells, widen_cell_data
from ..progress import progress, span
from .foliage import hide_instances, move_hism
from .hlod import mesh_world_bounds, transform_mesh
from .zen_write import rewrite_package
from ..mix import TILE_SRC, tile_key
from ..mix import tile_src as split_tile_key

SPLINES = ("CenterSpline", "IdealSpline", "LeftBorderSpline", "RightBorderSpline", "ContourSpline")
SKIP_OWNERS = (
    "InstancedFoliageActor",
    "PCG",
    "HLOD",
    "WorldDataLayers",
    "WorldSettings",
    "RespawnPlanes",
    "BC_ReplayCamerasActor",
    "SplinesActor",
)
# cliffs and banks made of meshes of their own (Greece, Monte Carlo, Hafren North): ground, on a generated stage
BANK_RE = re.compile(r"Rockface|Embankment")
SKIP_WORDS = ("Sky", "Weather", "Fog", "Cloud", "Atmosphere", "PostProcess", "Moon", "Sun")
GATE_KINDS_ = ("RaceSector", "BC_StartSequenceTrigger_C", "BC_CompleStartTargetPoint_C")  # (gates.py's)
STOP_KINDS_ = ("BC_EndSequenceTrigger_C", "BC_PostRaceCamera_C")  # (gates.py's STOP_KINDS: the stop control)
from .gates import is_gantry, kind_with_class  # noqa: E402 (the lines' gantries go with them)


@dataclass
class WPConfig:
    prop_lateral: float = 60.0  # m: props/decals this close to the route move with their piece
    terrain_clip: float = 2000.0  # m: tile terrain kept this far either side of its road (ownership
    # still decides; a narrow corridor looks like floating ribbons from afar)
    road_clip: float = 30.0
    range_ext: float = 80.0  # m: along-route slack at piece ends (tiles end at the grid line anyway)
    neighbour_tiles: float = 60.0  # m: a piece also takes free tiles this close to its road (0: off)
    end_radius: float = 400.0  # m: around the route ends (start/finish areas) keep everything this far
    margin: float = 1500.0  # m: gap between the original map and the new stage
    ctrl_spacing: float = 8.0
    loading_range_cm: float = 3.0e6
    tag: str = "Stagegen"
    debug_spawn_s: float | None = None  # test builds: spawn the car this far along the new route
    all_cells_loaded: bool = False  # experimental, hides HLODs (see build_wp_stage)
    hlod_visuals: bool = False  # experiment: tile cells never load (also hides the forest)
    hlod_hide: bool = True  # empty all HLOD proxy meshes (cells are always loaded)
    filler: bool = True  # backdrop terrain becomes ground under the whole new stage
    filler_below: float = 1.5  # m: filler sits this far below the stage terrain
    filler_extra: int = 24  # at most this many extra filler tiles (cloned backdrop actors, own level only)
    # experimental, off by default: spare backdrop tiles (clear of the tiles under
    # the stage) stay in place as surrounding landscape, height-blended towards
    # the stage within this distance, unchanged beyond. Munster's horizon gains
    # its lake and mountains, but Elatia shows tile edges hanging in the sky;
    # 0: hide them all
    filler_keep_far_m: float = 0.0
    # experimental (synthetic stages, first step): road and terrain collision
    # generated along the new route instead of the level's track tiles
    synthetic_ground: bool = False
    # the generated stretch of the route (start, end in m; --synthetic-middle):
    # trees that fit no piece are planted along it
    synthetic_range: tuple = ()
    # synthetic ground: the 2 km grid tiles of surrounding ground (off: only the road's strip)
    synthetic_surroundings: bool = True
    # experimental: the generated stretch shows real road, bent onto it (the host's
    # road tiles after the start piece; collision stays the generated strip)
    synthetic_bend: bool = False
    # synthetic stages with bent road: its width in m (median; 0: the stage's own)
    synthetic_road_width: float = 0.0
    own_level: str | None = None  # write the level under this name (/Game/Levels/<name>), not over the original
    display_name: str | None = None  # menu name of an own-level stage
    build_params: dict | None = None  # how it was built (stored with it: regenerate / load settings)
    join_shears: list | None = None  # per piece: join smoothing shears in the layout frame (from the search)
    # barrier tapes hang between two poles; poles of different pieces (or a
    # parked one) stretch them across the map. "hide": park every tape pole
    # (the tapes go with them); "move": move poles like props (stretches)
    tapes: str = "hide"
    debug_dup_cells: tuple = ()  # test builds (own level): duplicate these cells (source IDs), unmoved
    debug_dup_grid: bool = True  # test builds: register the duplicates in the streaming grid
    debug_dup_same_pkg: bool = False  # test builds: duplicates stream the source cell package (no copy)
    debug_dup_new_guid: bool = True  # test builds: duplicates get their own cell GUID
    # test builds (own level): also stream every cell (except its route cells)
    # of this other level, unmoved (mixing stages: can one level host another's cells?)
    debug_foreign_level: str | None = None
    giant_mesh_m: float = 400.0  # m: meshes wider than this are scenery, never moved as props
    # m: meshes longer than this (rockfaces, embankments) are split over
    # the pieces using them, like their collision, instead of moving whole with one
    split_mesh_m: float = 150.0
    # giant scenery left in place (distant mountains) is parked when its bottom
    # would hang above the new stage's ground or it reaches into the new stage
    park_floating_scenery: bool = True
    # at joins, leave terrain to the nearer piece only where its tile really has ground
    join_terrain_check: bool = True
    # ... found in that piece's source frame with its join smoothing undone
    # (False: its rigid move only, off by up to a few metres near joins)
    join_exact_inverse: bool = True
    # m: background (satellite map) mesh hidden this close to the new route. Hidden
    # entirely by default: it stays at the original heights, so beyond any radius its
    # hills float above or sink into the new ground (a plain horizon looks better)
    bg_clear: float = float("inf")
    service_park_radius: float = 150.0  # m around ServiceParkTargetPoint: collision kept unchanged
    # collision follows what is shown: a prop's baked collision goes where its
    # actor went (moved whole, like the actor) and goes away with a parked or
    # left-out actor; foliage instances' collision (rocks, logs, trunks) moves
    # with the instances. False: the earlier rule (each collision triangle
    # by itself, which left invisible walls and props without collision)
    collision_follows_actors: bool = True
    # a prop whose collision would stand on the new road (a long wall beside the
    # source road, at a join) is left out, shown and driven into alike
    props_off_road: bool = True
    # foliage, each "move" (follows the piece owning its spot) or "hide" (left out, faster)
    forest: str = "move"  # PCG forest trees (PCGPartitionActor HISMs)
    grass: str = "move"  # PCG grass, branches, rocks (PCGGrassContainer)
    foliage_tool: str = "move"  # foliage-tool grass (InstancedFoliageActor)
    hide_unused_tiles: bool = True  # tiles the layout does not use would float at the old location
    seam_width: float = 60.0  # m: terrain height blending either side of piece boundaries (0 = off)
    debug_skip_kinds: tuple = ()  # test builds: actor kinds left unmoved
    debug_no_backdrop: bool = False  # test builds: hide the coarse backdrop terrain entirely
    debug_no_clip: bool = False  # test builds: keep tile/backdrop meshes unclipped
    debug_offset_zero: bool = False  # test builds: build on top of the original map (piece 0 stays put)
    debug_offset: tuple | None = None  # test builds: explicit placement offset (m)


@dataclass
class WPReport:
    out_files: list = field(default_factory=list)
    moved: collections.Counter = field(default_factory=collections.Counter)
    relocated: list = field(default_factory=list)
    clipped: list = field(default_factory=list)
    baked_meshes: int = 0
    baked_tris: int = 0
    notes: dict = field(default_factory=dict)
    offset: tuple = (0, 0, 0)
    packages: int = 0
    checks: list = field(default_factory=list)


@dataclass
class PieceX:
    sa: float
    sb: float
    R: np.ndarray
    t: np.ndarray
    yaw: float
    tiles: frozenset
    layer: int = 0  # 0: the original cells; k: the k-th copy of its cells (repeated tiles)
    shears: list = field(default_factory=list)  # join smoothing (stagegen/joins.py), world frame
    src: int = 0  # source level (mixing; 0 = the host)
    extra: frozenset = frozenset()  # neighbour tiles (in tiles too): terrain beside the road only


class _Assign:
    """Source position -> piece (of one layer: within a layer every source
    stretch belongs to at most one piece). Mixed levels: positions are looked
    up on the route of the level the layer's cells come from (levels of one
    rally overlap, the other route may be nearer)."""

    def __init__(
        self,
        src_pts: np.ndarray,
        source_station: np.ndarray,
        pieces: list[PieceX],
        ext: float,
        pt_rng=None,
        layer_src=lambda layer: 0,
    ):
        self.rng = pt_rng or [(0, len(src_pts))]
        # XY is intentional for lateral ownership/clipping.
        self.trees = [cKDTree(src_pts[i0:i1, :2]) for i0, i1 in self.rng]
        self.tree = self.trees[0]
        self.station = np.asarray(source_station, dtype=np.float64)
        if self.station.shape != (len(src_pts),):
            raise ValueError("source station array does not match source points")
        self.p = pieces
        self.ext = ext
        self.layer_src = layer_src

    def query(self, xy: np.ndarray, src: int = 0):
        """(distance, index into the joined route) of the nearest point of level src's route."""
        d, i = self.trees[src].query(np.atleast_2d(xy)[:, :2])
        return d, i + self.rng[src][0]

    def __call__(self, xy: np.ndarray, ext: float | None = None, layer: int = 0):
        d, idx = self.query(xy, self.layer_src(layer))
        s = self.station[idx]
        k = np.full(len(s), -1)
        e = self.ext if ext is None else ext
        for j, pc in enumerate(self.p):  # exact ranges first
            if pc.layer == layer:
                k[(k < 0) & (s >= pc.sa) & (s <= pc.sb)] = j
        for j, pc in enumerate(self.p):
            if pc.layer == layer:
                k[(k < 0) & (s >= pc.sa - e) & (s <= pc.sb + e)] = j
        return k, d, s, idx


# the PCG forest's actors: PCGPartitionActor, or PCGPartitionGridActor in the
# Swedish levels (a prefix check for the first one doesn't match the second)
PCG_FOREST = ("PCGPartitionActor", "PCGPartitionGridActor")
# synthetic stages: how far beside the route the host's real road and terrain
# are bent onto the generated stretch (the strip takes the real cross-section
# out to here, so collision and the bent meshes agree)
BEND_LAT_M = 22.5
# synthetic stages: the strip of ground that goes along the road ends this far
# from it (a fine grid carries on). At 150 m its cross-sections, pulled in on
# the inside of corners, stood next to ones that were not: triangles 100 m long
# at neither's height, ledges where they ended
SYNTH_STRIP_M = 48.0
# synthetic stages: the generated surroundings are planted with the level's
# spare forest trees this far from the route, about this far apart
SYNTH_FOREST_M = 800.0
SYNTH_FOREST_GAP_M = 9.0
# synthetic stages: the templates' terrain materials' mask tile size (their
# own, e.g. 350 m, repeated the host's road across the generated ground).
# Huge, the ground shows one corner of each mask; negative, the opposite
# corner, which on Hafren South was grass on every template (positive: some
# showed a brown, dotted soil layer)
# (-1e6 m until 16 Dec 2026: so far apart, the material's depth effect broke up into a net of black cells, on Munster's
# banks the most. Tried in the running game: no net from 3e5 down; at 1e5 Bollene's dry banks turned to moss, 2e5 and 3e5
# still brown. The dotted soil was the net too)
SYNTH_MASK_TILE_M = -2.5e5
FOLIAGE_OWNERS = (*PCG_FOREST, "PCGGrassContainer", "InstancedFoliageActor", "PCGStamp")
# instanced trees in the main level whose root is the world origin (stored as
# default, so it isn't decoded): their instance positions are world positions
ROOTLESS_TREES = ("HLODTrees", "BP_TreelinesContainer")
# report label per kind of tree container moved like the forest
TREE_LABELS = {
    "HLODTrees": "distant (HLOD) trees",
    "BP_TreelinesContainer": "treelines (distant ridges)",
    "PCGStamp": "stamped trees",
}


def _unwarp_xy(shears, Q: np.ndarray, iters: int = 12) -> np.ndarray:
    """Points (N,2) m before a piece's join smoothing (stagegen/joins.py
    shears, applied in order) that it moves to Q: the inverse by fixed-point
    iteration (each shear moves points along its line by less than their
    distance changes, so this converges; a few iterations reach mm)."""
    Q = np.atleast_2d(np.asarray(Q, np.float64))[:, :2]
    if not shears or not len(Q):
        return Q.copy()

    def fwd(P):
        for sh in shears:
            P = sh.apply(P)
        return P

    U = Q.copy()
    for _ in range(iters):
        U = U - (fwd(U) - Q)
    bad = ~(np.linalg.norm(fwd(U) - Q, axis=1) < 0.05)  # not converged (or NaN): as before, Q itself
    U[bad] = Q[bad]
    return U


def _actor_of_soft(soft_sub: bytes) -> str:
    """Actor named by a baked collision mesh's source path (...PersistentLevel.<actor>)."""
    s = soft_sub[4:].decode("latin-1").rstrip("\x00")
    if "PersistentLevel." in s:
        return s.split("PersistentLevel.", 1)[1].split(".", 1)[0]
    return s.rsplit(".", 1)[-1]


def _tri_components(tri: np.ndarray, n_vert: int) -> np.ndarray:
    """Connected part (shared vertices) of each triangle (T,3): one per
    foliage instance in a merged collision mesh."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    tri = np.asarray(tri, np.int64).reshape(-1, 3)
    if not len(tri):
        return np.zeros(0, np.int64)
    a = np.r_[tri[:, 0], tri[:, 1]]
    b = np.r_[tri[:, 1], tri[:, 2]]
    g = coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(n_vert, n_vert))
    _, lab = connected_components(g, directed=False)
    return lab[tri[:, 0]]


def _move_parts(U: np.ndarray, indices: np.ndarray, rule):
    """Collision of instanced foliage (U (N,3) world m, triangle indices):
    each connected part goes where `rule` sends an instance standing at the
    part's centre: rule(P (K,3)) -> (keep (K,), new P (K,3), yaw delta (K,)
    rad), as the instances themselves are moved. Returns (new vertices,
    indices (uint32), kept triangles); hidden parts are left out."""
    tri = np.asarray(indices, np.int64).reshape(-1, 3)
    U = np.asarray(U, np.float64)
    lab = _tri_components(tri, len(U))
    n = int(lab.max()) + 1 if len(lab) else 0
    if not n:
        return np.zeros((0, 3)), np.zeros(0, np.uint32), 0
    cen = np.stack([np.bincount(lab, U[tri].mean(1)[:, a], minlength=n) for a in range(3)], 1)
    cen /= np.maximum(np.bincount(lab, minlength=n), 1)[:, None]
    keep, NW, yaw = rule(cen)
    sel_t = np.asarray(keep, bool)[lab]
    if not sel_t.any():
        return np.zeros((0, 3)), np.zeros(0, np.uint32), 0
    sel = tri[sel_t]
    used, inv = np.unique(sel, return_inverse=True)
    v_lab = np.empty(len(U), np.int64)
    v_lab[tri.ravel()] = np.repeat(lab, 3)
    L = v_lab[used]
    rel = U[used] - cen[L]
    c, s = np.cos(yaw[L]), np.sin(yaw[L])
    V = np.c_[c * rel[:, 0] - s * rel[:, 1], s * rel[:, 0] + c * rel[:, 1], rel[:, 2]] + NW[L]
    return V, inv.ravel().astype(np.uint32), len(sel)


def _with_vertices(m, V_world: np.ndarray, indices=None):
    """A baked collision mesh's copy with new vertices (world m, x y z up) and
    optionally new triangle indices."""
    return W.MeshOut(
        np.asarray(V_world, np.float64)[:, [0, 2, 1]],
        (m.indices if indices is None else indices).astype(np.uint32),
        m.material_ref,
        m.soft_pkg,
        m.soft_asset,
        m.soft_sub,
        m.extra,
        m.group,
    )


class ActorVisuals:
    """What became of each actor's visuals in a build, so its baked collision
    (DA_<Level>BakedData meshes name their source actor) does the same: moved
    with the actor's own transform, kept where the actor stays, left out with
    a parked or left-behind actor. Before, collision was decided per triangle
    (nearest piece, lateral limit, ownership) while the actor moved by its
    pivot: near joins and lateral limits part of a prop's collision went with
    another piece or stayed while the prop was parked (invisible walls) or
    was dropped while it was shown (props without collision)."""

    DROP = ("drop",)
    STAY = ("stay",)

    def __init__(self):
        self.place: dict = {}  # (source level, layer, actor) -> record
        self.known: set = set()  # (source level, actor): props with a record
        self.split: set = set()  # (source level, actor): split over pieces (per-triangle rule, like its clones)
        self.fol: dict = {}  # (source level, layer, actor) -> any instances moved (False: all hidden)
        self.fol_known: set = set()

    @staticmethod
    def moved(p_old_m, rot_old, p_new_m, rot_new) -> tuple:
        """Record of an actor moved from (p_old_m, rot_old) to (p_new_m, rot_new): the
        rotation maps old world offsets from the pivot to new ones (row vectors)."""
        D = _ue_rot(rot_old).T @ _ue_rot(rot_new)
        return ("move", D, np.asarray(p_old_m, np.float64).copy(), np.asarray(p_new_m, np.float64).copy())

    def note(self, src: int, layer: int, actor: str, rec: tuple) -> None:
        self.place[(src, layer, actor)] = rec
        self.known.add((src, actor))

    def foliage(self, src: int, layer: int, actor: str, moved: bool) -> None:
        k = (src, layer, actor)
        self.fol[k] = self.fol.get(k, False) or moved
        self.fol_known.add((src, actor))

    def record(self, src: int, layer: int, actor: str) -> tuple:
        """What the collision of `actor` does in `layer` (no visual there: dropped)."""
        return self.place.get((src, layer, actor), self.DROP)

    @staticmethod
    def apply(U: np.ndarray, rec: tuple) -> np.ndarray:
        """World points (N,3) m of a moved actor's collision -> their new place."""
        _, D, p_old, p_new = rec
        return (np.asarray(U, np.float64) - p_old) @ D + p_new


def _foliage_mode(cfg, owner: str, name: str):
    """'move' / 'hide' for an instanced foliage component, None for anything else."""
    if owner.startswith(PCG_FOREST):
        return cfg.forest if name.startswith(("HISM_", "ISM_")) else None
    if owner.startswith(ROOTLESS_TREES + ("PCGStamp",)):
        # more trees: the forest's distant HLOD stand-ins (one per real tree),
        # treelines on distant ridges, stamped groups: they follow the forest,
        # else they float where the terrain used to be
        return cfg.forest
    if owner.startswith("PCGGrassContainer"):
        return cfg.grass
    if owner.startswith("InstancedFoliageActor"):
        return cfg.foliage_tool
    return None


def _filler_height_field(
    surf,
    pieces,
    tree_new,
    tree_new_all,
    seam_dz,
    new_cl,
    mesh_list,
    bd_re_bytes,
    bd_piece,
    bd_keep,
    bd_xform,
    below,
    cell=20.0,
    pad=2500.0,
    erode_m=45.0,
):
    """Height (m) of the filler ground at new-layout xy: the stage's own terrain
    (owned samples, seam-corrected) lowered by `below`; the start/finish areas
    without track tiles at the exact (moved) backdrop height; elsewhere the
    nearest heights, smoothed, so the gaps between stretches get plausible hills."""
    from scipy.interpolate import RegularGridInterpolator
    from scipy.ndimage import distance_transform_edt, gaussian_filter

    pts, zs = [], []
    for j, (tr, z) in surf.items():
        P = np.c_[tr.data, z]
        d_j, _ = tree_new[j].query(P[:, :2])
        d_a, _ = tree_new_all.query(P[:, :2])
        P = P[d_j <= d_a + 2.0]
        P[:, 2] += seam_dz(j, P) - below
        pts.append(P[:, :2])
        zs.append(P[:, 2])
    if bd_piece is not None and bd_xform is not None:
        for U, sub in mesh_list:
            if re.search(bd_re_bytes, sub):
                k = bd_keep(U)
                if k.any():
                    V = bd_xform(U[k])
                    pts.append(V[:, :2])
                    zs.append(V[:, 2])
    P = np.vstack(pts)
    Z = np.concatenate(zs)
    # the road is a hard ceiling (below+1 m under it), spread over erode_m so
    # coarse filler triangles cannot span a road cut from hillside to hillside
    cl = resample(new_cl, 2.0)
    Rp, Rz = cl[:, :2], cl[:, 2] - below - 1.0
    lo = new_cl[:, :2].min(0) - pad
    hi = new_cl[:, :2].max(0) + pad
    gx = np.arange(lo[0], hi[0] + cell, cell)
    gy = np.arange(lo[1], hi[1] + cell, cell)
    ix = np.clip(((P[:, 0] - lo[0]) / cell).round().astype(int), 0, len(gx) - 1)
    iy = np.clip(((P[:, 1] - lo[1]) / cell).round().astype(int), 0, len(gy) - 1)
    # lowest sample per cell (the filler must stay under the detailed terrain)
    G = np.full((len(gx), len(gy)), np.inf)
    np.minimum.at(G, (ix, iy), Z)
    valid = np.isfinite(G)
    _, (nx, ny) = distance_transform_edt(~valid, return_indices=True)
    F = G[nx, ny]
    from scipy.ndimage import minimum_filter

    # the filler mesh is coarse (adaptive, up to ~100 m triangles): keep it under
    # the lowest stage height within erode_m so it does not form shelves in valleys
    E = minimum_filter(F, size=int(2 * erode_m / cell) + 1)
    # (continuing the edge heights outside the detailed terrain was tried: it
    # forms overhanging shelves over valleys, worse than the occasional gap)
    Ht = np.minimum(gaussian_filter(E, sigma=3), E)
    GR = np.full_like(G, np.inf)
    rx = np.clip(((Rp[:, 0] - lo[0]) / cell).round().astype(int), 0, len(gx) - 1)
    ry = np.clip(((Rp[:, 1] - lo[1]) / cell).round().astype(int), 0, len(gy) - 1)
    np.minimum.at(GR, (rx, ry), Rz)
    GR = minimum_filter(GR, size=int(2 * erode_m / cell) + 1)  # +inf away from the road
    H = np.minimum(Ht, GR)
    f = RegularGridInterpolator((gx, gy), H, bounds_error=False, fill_value=None)
    # beyond the grid the edge heights carry on flat (fill_value=None alone
    # extrapolates linearly: a far backdrop tile could rise with the last slope)
    lo_g, hi_g = np.array([gx[0], gy[0]]), np.array([gx[-1], gy[-1]])
    return lambda xy: f(np.clip(np.atleast_2d(xy)[:, :2], lo_g, hi_g))


_SMC_FIXED = {20: 1, 36: 4, 92: 1}  # StaticMeshComponent property index -> bytes


def _ue_rot(rot_deg) -> np.ndarray:
    """UE FRotator (pitch, yaw, roll in degrees) -> 3x3 matrix for row vectors:
    world = (local * scale) @ M + location (FRotationTranslationMatrix)."""
    p, y, r = np.radians(np.asarray(rot_deg if rot_deg is not None else np.zeros(3), np.float64))
    sp, sy, sr, cp, cy, cr = np.sin(p), np.sin(y), np.sin(r), np.cos(p), np.cos(y), np.cos(r)
    return np.array(
        [
            [cp * cy, cp * sy, sp],
            [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
            [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp],
        ]
    )


def _service_park_boxes(fs, pk_paths) -> list:
    """World footprints (lo (2,), hi (2,) in m) of the service park's terrain
    meshes placed in the given level packages. The service park is its own
    scene, left where it is; a new stage placed under it (Hafren South: a
    3.3 km terrain 30-370 m above a generated stage) saw its edges as sheets
    in the sky."""
    out = []
    for p in pk_paths:
        pk = Package(fs.read(p))
        giant = {e: m for e, m in _giant_mesh_components(fs, pk, 400.0).items() if "servicepark" in m.lower()}
        if not giant:
            continue
        comps = {c.export: c for c in decode_components(pk)}
        for e, m in giant.items():
            c = comps.get(e)
            mp = "acr/Content/" + m[len("/Game/") :] + ".uasset"
            if c is None or c.loc is None or mp not in fs.index:
                continue
            mpk = Package(fs.read(mp))
            wb = mesh_world_bounds(mpk.export_bytes(mpk.exports[mesh_export_index(mpk)]))
            if wb is None:
                continue
            S = np.asarray(c.scale if c.scale is not None else np.ones(3), float)
            yaw = float(c.rot[1]) if c.rot is not None else 0.0
            cx = (
                np.array([[wb[0][0], wb[0][1]], [wb[1][0], wb[0][1]], [wb[0][0], wb[1][1]], [wb[1][0], wb[1][1]]])
                * S[:2]
            )
            co, si = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
            W_ = (np.c_[co * cx[:, 0] - si * cx[:, 1], si * cx[:, 0] + co * cx[:, 1]] + c.loc[:2]) / 100
            out.append((W_.min(0), W_.max(0)))
    return out


def _component_transforms_for_mesh(pk: Package, mesh_pkg_path: str) -> list:
    """Every placement of the mesh package mesh_pkg_path by a StaticMeshComponent
    in pk (via imported package names -> import map): [(location cm, yaw deg,
    scale)]. StaticMeshComponent props here: 4 StaticMesh (i32), 42
    OverrideMaterials (i32 count + i32 each), 163 location, 164 rotation
    (pitch, yaw, roll), 165 scale (3 doubles each)."""
    from ..extract.unversioned import Reader
    from ..extract.zen import read_name_batch

    game = "/Game/" + mesh_pkg_path.split("/Content/", 1)[1].rsplit(".", 1)[0]
    names, _ = read_name_batch(pk.d, pk.imported_pkg_names_off)
    if game not in names:
        return []
    k = names.index(game)
    refs = {-(i + 1) for i, v in enumerate(pk.imports) if (v >> 62) == 2 and ((v >> 32) & 0x3FFFFFFF) == k}
    out = []
    for e in pk.exports:
        b = pk.export_bytes(e)
        r = Reader(pk.d, e.data_offset)
        try:
            pres, _ = r.header_full()
        except Exception:
            continue
        q = r.p - e.data_offset
        if not pres or pres[0] != 4 or q + 4 > len(b) or struct.unpack_from("<i", b, q)[0] not in refs:
            continue
        q += 4
        # fixed-size properties seen before the transform (Munster's backdrop
        # terrain: 20 a byte, 36 a float (250), 92 a bool); any other: skip
        before = [i for i in pres if 4 < i < 163]
        if any(i not in _SMC_FIXED and i != 42 for i in before):
            continue
        try:
            for i in before:
                if i == 42:
                    n_ov = struct.unpack_from("<i", b, q)[0]
                    if not 0 <= n_ov <= 256:
                        raise struct.error("override count")
                    q += 4 + 4 * n_ov
                else:
                    q += _SMC_FIXED[i]
            loc = np.array(struct.unpack_from("<3d", b, q)) if 163 in pres else np.zeros(3)
            q += 24 if 163 in pres else 0
            yaw = struct.unpack_from("<3d", b, q)[1] if 164 in pres else 0.0
            q += 24 if 164 in pres else 0
            scale = np.array(struct.unpack_from("<3d", b, q)) if 165 in pres else np.ones(3)
        except struct.error:
            continue
        if not (np.all(np.isfinite(loc)) and np.abs(loc).max() < 1e8 and np.all(np.isfinite(scale))):
            continue
        out.append((loc, float(yaw), scale))
    return out


def standing_on_road(V, tri, line_tree, line, half: float, lo: float = 0.15, hi: float = 2.0, grid: float = 0.25) -> float:
    """How far into a road a prop's collision stands: the metres from `half` (off the road's centre line) to its nearest
    point that is `lo` to `hi` above the road there; 0 when none is. V: its points (N, 3) m, tri: its triangles; line:
    the centre line's points and line_tree their KD tree (xy). Looked at every `grid` m over each triangle: a long wall
    has its corners far beside the road it crosses."""
    T = np.asarray(V, np.float64)[np.asarray(tri, np.int64).reshape(-1, 3)]
    if not len(T):
        return 0.0
    c = T.mean(1)
    rad = np.linalg.norm(T - c[:, None], axis=2).max(1)
    T = T[line_tree.query(c[:, :2])[0] <= rad + half]
    best = np.inf
    for a, b, d in T:
        n = max(1, int(np.ceil(max(np.linalg.norm(b - a), np.linalg.norm(d - a), np.linalg.norm(d - b)) / grid)))
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        k = i + j <= n
        P = a + (i[k][:, None] * (b - a) + j[k][:, None] * (d - a)) / n
        off, at = line_tree.query(P[:, :2])
        up = P[:, 2] - line[at, 2]
        hit = off[(up > lo) & (up < hi)]
        if len(hit):
            best = min(best, float(hit.min()))
    return max(0.0, half - best)


def _occupancy(xy: np.ndarray, tris: np.ndarray, cell: float = 20.0):
    """Raster (origin, cell, bool grid) of where a mesh has triangles (xy in m)."""
    tris = tris[(tris[:, 0] != tris[:, 1]) | (tris[:, 1] != tris[:, 2])]
    lo = xy.min(0) - cell
    shape = np.ceil((xy.max(0) - lo) / cell).astype(int) + 2
    occ = np.zeros(shape, bool)
    gx = lo[0] + (np.arange(shape[0]) + 0.5) * cell
    gy = lo[1] + (np.arange(shape[1]) + 0.5) * cell
    for t in tris:
        a, b, c = xy[t[0]], xy[t[1]], xy[t[2]]
        mn, mx = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        i0, i1 = np.searchsorted(gx, mn[0] - cell), np.searchsorted(gx, mx[0] + cell)
        j0, j1 = np.searchsorted(gy, mn[1] - cell), np.searchsorted(gy, mx[1] + cell)
        if i1 <= i0 or j1 <= j0:
            continue
        X, Y = np.meshgrid(gx[i0:i1], gy[j0:j1], indexing="ij")
        v0, v1 = c - a, b - a
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if den == 0:
            continue
        px, py = X - a[0], Y - a[1]
        u = (px * v1[1] - v1[0] * py) / den
        v = (v0[0] * py - px * v0[1]) / den
        # a cell counts if its centre is in the triangle (with half a cell of slack)
        slack = 0.5 * cell / max(np.linalg.norm(v0), np.linalg.norm(v1), 1e-6)
        occ[i0:i1, j0:j1] |= (u >= -slack) & (v >= -slack) & (u + v <= 1 + slack)
    return lo, cell, occ


def _occ_hit(raster, pts: np.ndarray) -> np.ndarray:
    lo, cell, occ = raster
    ij = np.floor((pts - lo) / cell).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 1] >= 0) & (ij[:, 0] < occ.shape[0]) & (ij[:, 1] < occ.shape[1])
    out = np.zeros(len(pts), bool)
    out[ok] = occ[ij[ok, 0], ij[ok, 1]]
    return out


def _rigid_groups(pieces, rep) -> list[list[int]]:
    """Pieces of one level placed with the same transform (e.g. a level
    chained whole, or consecutive pieces left where they were) are one rigid
    block: they get one layer, so a tile two of them pass is one copy that
    serves both. Kept apart (a copy per piece, each clipped to its own stretch
    of road), the strip beside one piece's road in a tile the other piece owned
    was dropped by both copies: holes next to the road. -> members per piece."""
    groups: dict = {}
    for j, pc in enumerate(pieces):
        key = (pc.src, round(float(pc.yaw), 6), tuple(np.round(pc.t, 3)))
        groups.setdefault(key, []).append(j)
    grp: list = [None] * len(pieces)
    merged = 0
    for members in groups.values():
        lay = min(pieces[k].layer for k in members)
        merged += sum(pieces[k].layer != lay for k in members)
        for k in members:
            pieces[k].layer = lay
            grp[k] = members
    big = [m for m in groups.values() if len(m) > 1]
    if big:
        rep.checks.append(
            f"rigid groups: {len(big)} (pieces {', '.join('-'.join(map(str, (m[0], m[-1]))) for m in big)}); "
            f"{merged} pieces moved into their group's layer"
        )
    return grp


def _add_neighbour_tiles(pieces, points, station, pt_rng, grids, mix, cfg, rep) -> None:
    """Pieces take only the tiles their road crosses; where the road runs along
    a tile edge, the terrain beyond it (a few metres from the road) is missing
    and only the coarse filler shows there. Give each piece the tiles within
    cfg.neighbour_tiles of its road that no piece of its layer uses (the closest
    piece wins); the usual clipping keeps only what is nearest that piece's road."""
    if cfg.neighbour_tiles <= 0:
        return
    r = cfg.neighbour_tiles
    ring = [np.array([r * f * np.cos(a), r * f * np.sin(a)]) for f in (0.5, 1.0) for a in np.arange(8) * np.pi / 4]
    used = {(pc.layer, t) for pc in pieces for t in pc.tiles}
    best: dict = {}  # (layer, tile) -> (distance, piece)
    for j, pc in enumerate(pieces):
        r0, r1 = pt_rng[pc.src]
        i0 = max(r0, int(np.searchsorted(station, pc.sa)))
        i1 = min(r1, int(np.searchsorted(station, pc.sb, side="right")))
        P = points[i0:i1, :2]
        if not len(P):
            continue
        g = grids[pc.src]
        for off in ring:
            for key in {tuple(k) for k in g.of(P + off)}:
                if key not in g.tiles:
                    continue
                t = tile_key(pc.src, key) if mix is not None else key
                if (pc.layer, t) in used:
                    continue
                c = g.lo(key) + g.cell / 2  # road to tile box (Chebyshev distance)
                d = float(np.max(np.abs(P - c), axis=1).min() - g.cell / 2)
                if (pc.layer, t) not in best or d < best[(pc.layer, t)][0]:
                    best[(pc.layer, t)] = (d, j)
    extra = collections.defaultdict(set)
    for (_, t), (_, j) in best.items():
        extra[j].add(t)
    for j, ts in extra.items():
        pieces[j].tiles = frozenset(pieces[j].tiles | ts)
        pieces[j].extra = frozenset(ts)
    if best:
        rep.checks.append(
            f"neighbour tiles: {len(best)} free tiles within {r:.0f} m of a road added to "
            f"{len(extra)} pieces (terrain beside roads along tile edges): "
            + ", ".join(f"{j}:{sorted((int(a), int(b)) for a, b in ts)}" for j, ts in sorted(extra.items()))
        )


def _level_tags(level: str) -> list[str]:
    """Names a level's assets carry: the level name, and for some rallies only
    the stage part (Alsace: RVT_Saverne, MI_..._RVT_Saverne, not
    ..._AlsaceS4Saverne)."""
    m = re.match(r"[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+(.+)$", level)
    return [level] + ([m.group(1)] if m and m.group(1) != level else [])


def _host_twin(fs, n: str, foreign: str, host: str) -> str | None:
    """The host level's twin of another level's runtime virtual texture or RVT
    grass material (they read the level's ground colours, filled by a volume
    in its main level, which a mixed stage does not have), None for others."""
    if not ("/VirtualTextures/" in n or "_RVT_" in n):
        return None
    for ft in _level_tags(foreign):
        if ft not in n:
            continue
        for ht in _level_tags(host):
            for cand in (n.replace(ft, ht), n.replace(ft, ht).replace("Mound", "")):
                if pkg_name_of_path_exists(fs, cand):
                    return cand
    return None


def _mesh_prefix(meshes, level: str) -> str:
    """The name its track tiles and backdrop meshes carry: SM_<prefix>Track...
    Usually the level name, but not always (Sweden Vargasen's are
    SM_SweedenS1Vargasen...): the most common prefix in its collision."""
    import collections

    fams = collections.Counter(
        f.group(1).decode() for m in meshes if (f := re.match(rb"SM_(.*?)Track\d{4}", m.soft_sub.rsplit(b".", 1)[-1]))
    )
    return fams.most_common(1)[0][0] if fams else level


def _is_rvt(n: str, level: str) -> bool:
    """A level's runtime virtual texture (…/VirtualTexture(s)/RVT_<level>)."""
    return "/VirtualTexture" in n and n.rsplit("/", 1)[-1] in {f"RVT_{t}" for t in _level_tags(level)}


def _rvt_swaps(fs, pk, foreign: str, host: str, host_rvt: str, own_level: str, mat_copies: dict) -> dict:
    """{package: package} for a cell of another level: its virtual texture and
    RVT grass materials point at the host's (filled by the host's volume).
    The host's twin when there is one (same rally); else the host's RVT
    itself, and for a grass material without a twin (other rallies: Greek
    grass in Wales) a copy of it reading the host's RVT (mat_copies:
    {material: copy}, written once by the caller)."""
    out = {}
    tags = _level_tags(foreign)
    for n in pk.names + pk.imported_package_names():
        if n in out or not any(t in n for t in tags):
            continue
        h = _host_twin(fs, n, foreign, host)
        if h:
            out[n] = h
        elif _is_rvt(n, foreign):
            out[n] = host_rvt
        elif "_RVT_" in n and any(n.endswith(f"_RVT_{t}") for t in tags) and n.startswith("/Game/"):
            out[n] = mat_copies.setdefault(n, f"/Game/Stagegen/{own_level}/RVT/" + n[len("/Game/") :])
    return out


def pkg_name_of_path_exists(fs, pkg_name: str) -> bool:
    """Is there a package with exactly this name (e.g. an un-numbered base)?"""
    rel = pkg_name[len("/Game/") :] if pkg_name.startswith("/Game/") else None
    return rel is not None and any(f"acr/Content/{rel}{ext}" in fs.index for ext in (".uasset", ".umap"))


_MESH_EXTENT: dict = {}


_MESH_VERTS: dict = {}


def _mesh_lod0_m(fs, mesh_path: str):
    """LOD0 vertex positions (m, mesh-local) of a mesh package, cached."""
    if mesh_path not in _MESH_VERTS:
        P = None
        ap = "acr/Content/" + mesh_path[len("/Game/") :] + ".uasset"
        if ap in fs.index:
            try:
                mp = Package(fs.read(ap))
                b = mp.export_bytes(mp.exports[mesh_export_index(mp)])
                l0 = find_lods(b)[0]
                P = np.frombuffer(b, "<f4", 3 * l0.n, l0.pos_off).reshape(-1, 3).astype(np.float64) / 100
            except Exception:
                P = None
        _MESH_VERTS[mesh_path] = P
    return _MESH_VERTS[mesh_path]


def _giant_mesh_components(fs, pk: Package, limit_m: float, numbered: bool = False) -> dict:
    """{export: mesh path} of pk's static mesh components drawing a mesh wider
    than limit_m (landscape pieces: service park terrain, mountains, towns).
    They are scenery unless the route runs over them (see build_wp_stage).
    numbered: meshes whose name ends in a number too (SM_..Rockface..Split_0),
    which are stored apart from it and not found otherwise."""
    from ..extract.unversioned import Reader
    from ..extract.zen import read_name_batch

    names = (
        [str(x) for x in pk.imported_package_names()]
        if numbered
        else read_name_batch(pk.d, pk.imported_pkg_names_off)[0]
    )
    giant_k = set()
    for k, n in enumerate(names):
        leaf = n.rsplit("/", 1)[-1]
        if not leaf.startswith("SM_"):
            continue
        if n not in _MESH_EXTENT:
            ext = 0.0
            ap = "acr/Content/" + n[len("/Game/") :] + ".uasset"
            if ap in fs.index:
                try:
                    mp = Package(fs.read(ap))
                    wb = mesh_world_bounds(mp.export_bytes(mp.exports[mesh_export_index(mp)]))
                    if wb is not None:
                        ext = float(((wb[1] - wb[0]) / 100)[:2].max())
                except Exception:
                    pass
            _MESH_EXTENT[n] = ext
        if _MESH_EXTENT[n] > limit_m:
            giant_k.add(k)
    if not giant_k:
        return {}
    ref_name = {
        -(i + 1): names[(v >> 32) & 0x3FFFFFFF]
        for i, v in enumerate(pk.imports)
        if (v >> 62) == 2 and ((v >> 32) & 0x3FFFFFFF) in giant_k
    }
    out = {}
    for i, e in enumerate(pk.exports):
        r = Reader(pk.d, e.data_offset)
        try:
            pres, _ = r.header_full()
        except Exception:
            continue
        q = r.p - e.data_offset
        if pres and pres[0] == 4 and q + 4 <= e.serial_size:
            ref = struct.unpack_from("<i", pk.d, e.data_offset + q)[0]
            if ref in ref_name:
                out[i] = ref_name[ref]
    return out


def _background_meshes(fs, main: Package, backdrop_too: bool = False) -> list[str]:
    """Background mesh packages placed by the main level: imported static meshes
    with BG in the name (SM_S4HafrensSouthBG2, SM_ElatiaExtraBG04, SM_BGSet7_new).
    backdrop_too: also the backdrop terrain (MeshesTerrain) when it is not
    recognised as filler (Alsace Munster: its actors are SM_Munster_Terrain_Piece_N,
    not named after the mesh): left where it was, it reached under the new
    stage, 1.5 km beside the original tiles, and lay over its finish area."""
    import re as _re
    from ..extract.zen import read_name_batch

    names, _ = read_name_batch(main.d, main.imported_pkg_names_off)
    out = []
    for n in names:
        leaf = n.rsplit("/", 1)[-1]
        if n.startswith("/Game/Environments/") and (
            _re.match(r"SM_.*BG", leaf, _re.I) or (backdrop_too and "/MeshesTerrain/" in n)
        ):  # BG, Bg
            p = "acr/Content/" + n[len("/Game/") :] + ".uasset"
            if p in fs.index:
                out.append(p)
    return out


def _ends_are_the_levels(layout: Layout, best, cuts, L_src: float, tol: float = 5.0) -> bool:
    """The stage's first piece is the level's own start (from 0 m, forwards) and its last the level's own end (to its
    last metre, forwards): a pace-notes stage (a connector between them) always; a remixed one when its search forced
    them (the start and end segments). gates.gate_plan reads the pieces' stations so. (ACR DAILY 13 Dec 2026)"""
    if any(getattr(p, "kind", None) == "connector" for p in layout.pieces):
        return True
    try:
        st = list(reversed(list(best.chain())))
        a, b = st[0], st[-1]
        return (
            not a.piece.reversed
            and float(cuts[a.rng.a].s) <= tol
            and not b.piece.reversed
            and float(cuts[b.rng.b].s) >= L_src - tol
        )
    except Exception:  # noqa: BLE001 (not understood: the lines as before)
        return False


def build_wp_stage(
    layout: Layout,
    best: TState,
    cuts: list[Cut],
    grid: TileGrid,
    ws: WPSource,
    paks_dir: str,
    out_dir: str,
    cfg: WPConfig | None = None,
    mix=None,
) -> WPReport:
    """mix (stagegen.mix.Mix): pieces from several levels of one rally; ws is
    the host (main level, route, tables), cuts and stations are mix's."""
    cfg = cfg or WPConfig()
    rep = WPReport()
    fs = base_game_fs(paks_dir)
    src = ws.stage if mix is None else mix.stage
    source_station = src.station
    L_src = float(source_station[-1])
    lvl = src.name
    # per source level (one without mixing): route point index range, station
    # range, and which source each layer's cells come from
    srcs = [ws] if mix is None else mix.sources
    pt_rng = (
        [(0, len(src.points))] if mix is None else [(i0, i0 + len(s.stage.points)) for i0, s in zip(mix.starts, srcs)]
    )
    s_ends = [(0.0, L_src)] if mix is None else list(zip(mix.s_off, mix.s_end))
    L_host = s_ends[0][1]
    # a pace-notes stage (a generated connector between the level's first and last pieces): its start and finish
    # lines onto those pieces (ACR DAILY, gates.py). A remixed stage too (its first and last pieces the level's own
    # start and end): its splits, outside those pieces, in the level's order along the new road. Left with the pieces
    # (or where they were, when no piece holds them), the game, which times sector by sector in order, took no finish:
    # the REMIX daily of 12 Dec 2026 (Fredriksberg, seed 716978) had its 2330 m split 8 km from the new road and its
    # 4866 m one on a piece driven backwards; the clock ran on past the finish line to the road's end, and 27 of 104
    # drivers finished (ACR DAILY 13 Dec 2026, Discord: "no finishing box on remix daily (12/12)")
    gate_s = None
    fin_new = None  # the finish line's new station when gates.py moved it onto the last piece (else None)
    if mix is None and _ends_are_the_levels(layout, best, cuts, L_src):
        from .gates import gate_plan, timing_stations

        try:
            _gst = timing_stations(fs, ws)
            # (a pace-notes stage (a licence test): its lines at the ends of its own road, the whole stage timed by the
            # game's clock; a remixed one: only the lines its pieces don't hold)
            pacenotes = any(getattr(p, "kind", None) == "connector" for p in layout.pieces)
            gate_s = gate_plan(_gst, layout.piece_ranges, force=pacenotes)
            rep.checks.append(
                f"start/finish lines: start group {_gst['start']} (forward start line {_gst.get('start_line')}), "
                f"finish group {_gst['finish']}, spawn {_gst['spawn']}"
                + (" (onto the first / last pieces)" if gate_s else " (held by the pieces)")
            )
            if gate_s is not None and _gst.get("finish"):
                fin_new = gate_s(float(_gst["finish"][0]), "RaceSector")
        except Exception as e:  # noqa: BLE001 (left as before)
            rep.checks.append(f"start/finish lines: not read ({e})")

    def lsrc(layer: int) -> int:
        return 0 if mix is None else mix.layer_src.get(layer, 0)

    fws = None
    if cfg.debug_foreign_level:
        from ..extract.real import load_wp_source

        fws = load_wp_source(fs, cfg.debug_foreign_level)

    # ---- placement of the new stage
    xs = [grid.x0 + grid.cell * k[1] for k in grid.tiles]
    ys = [grid.y0 + grid.cell * k[0] for k in grid.tiles]
    old_max_x, old_min_y = max(xs) + grid.cell, min(ys)
    cl = layout.centreline
    offset = np.array([old_max_x + cfg.margin - cl[:, 0].min(), old_min_y - cl[:, 1].min(), 0.0])
    # not under the service park (its own scene, left where it is): further east
    sp_boxes = _service_park_boxes(fs, [ws.main] + ws.cells)
    pad = 300.0  # m: the stage's surroundings
    for _ in range(len(sp_boxes)):
        lo_s, hi_s = cl[:, :2].min(0) + offset[:2] - pad, cl[:, :2].max(0) + offset[:2] + pad
        hit = [hi_b for lo_b, hi_b in sp_boxes if (lo_s < hi_b).all() and (hi_s > lo_b).all()]
        if not hit:
            break
        offset[0] = max(h[0] for h in hit) + pad - cl[:, 0].min()
        rep.checks.append(f"placement: moved east past the service park's terrain (to x {offset[0]:.0f} m)")
    if cfg.debug_offset_zero:
        offset = np.zeros(3)
    if cfg.debug_offset is not None:
        offset = np.asarray(cfg.debug_offset, float)
    rep.offset = tuple(np.round(offset, 1))
    states = list(reversed(list(best.chain())))
    js = cfg.join_shears or [[] for _ in states]
    pieces = [
        PieceX(
            cuts[s.rng.a].s,
            cuts[s.rng.b].s,
            rot_z(s.piece.yaw),
            np.asarray(s.piece.translation) + offset,
            float(s.piece.yaw),
            s.rng.tiles,
            getattr(s, "layer", 0),
            [sh.shifted(offset) for sh in js[k]],
            lsrc(getattr(s, "layer", 0)),
        )
        for k, s in enumerate(states)
    ]
    grp = _rigid_groups(pieces, rep)
    group_list = list({id(g): g for g in grp}.values())  # each rigid group once
    level_grids = mix.grids if mix else [grid]  # tile grid per source level
    _add_neighbour_tiles(pieces, src.points, source_station, pt_rng, level_grids, mix, cfg, rep)

    def warp(j, P):
        """Join smoothing of piece j applied to world points (N,2|3), metres."""
        P = np.atleast_2d(np.asarray(P, np.float64))
        for sh in pieces[j].shears:
            P = sh.apply(P)
        return P

    def warp_yaw(j, xy, heading):
        """Yaw delta (rad) of a specified direction through the full shear map.

        Each shear is differentiated at the point produced by all previous
        shears, so the result is the direction of the composed transform.
        """
        P = np.atleast_2d(np.asarray(xy, dtype=np.float64)).copy()
        h = np.broadcast_to(np.asarray(heading, dtype=np.float64), (len(P),)).copy()
        h0 = h.copy()
        for sh in pieces[j].shears:
            h += sh.yaw(P, h)
            P = sh.apply(P)
        return np.arctan2(np.sin(h - h0), np.cos(h - h0))

    def to_new(j, P_src):
        """Source points (N,3) -> new world: piece j's rigid transform + join smoothing."""
        pc = pieces[j]
        return warp(j, np.atleast_2d(P_src) @ pc.R.T + pc.t)

    n_layers = 1 + max(pc.layer for pc in pieces)
    if n_layers > 1 and not cfg.own_level:
        raise ValueError("repeated tiles need an own level (copies of cells); not available with --override")
    assign = _Assign(src.points, source_station, pieces, cfg.range_ext, pt_rng, lsrc)
    tile_pieces = {(pc.layer, t): j for j, pc in enumerate(pieces) for t in pc.tiles}  # (layer, tile) -> piece
    tile_piece = {t: j for (lay, t), j in tile_pieces.items() if lay == 0}
    new_cl = cl + offset
    new_s = arclength(new_cl)
    new_head = headings(new_cl, new_s)
    # the finish moved onto the last piece (gates.py) lands among what stood after the level's own finish: its stop
    # control's parked cars, campers and marshals, then right after the line or before it, in the braking zone (Elatia:
    # an SUV and a motorhome on the road 10 m from the finish, ACR DAILY 13 Dec 2026). Those near the road go.
    stop_zone = None
    if fin_new is not None:
        from .gates import STOP_CLEAR_AFTER_M, STOP_CLEAR_BEFORE_M

        stop_zone = (cKDTree(new_cl[:, :2]), fin_new - STOP_CLEAR_BEFORE_M, fin_new + STOP_CLEAR_AFTER_M, [0, 0])
    src_head = headings(src.points, source_station)

    def lat_ok(s, d, base):
        """Lateral limit; widened at the route ends, where start/finish areas sit off the spline."""
        s = np.asarray(s)
        end = np.zeros(s.shape, bool)
        for s0, s1 in s_ends:  # every level's start and finish
            end |= (np.abs(s - s0) <= 50) | (np.abs(s - s1) <= 50)
        return np.asarray(d) <= np.where(end, max(base, cfg.end_radius), base)

    # Voronoi ownership on the *new* layout: after moving, a triangle/prop of
    # piece j is kept only if j's road is (about) the nearest road to it, so
    # no piece reaches over another piece's road.
    piece_new = []
    piece_new_z = []  # road height at those points (the road surface is kept out of seam blending)
    for j, pc in enumerate(pieces):
        r0, r1 = pt_rng[pc.src]  # within the piece's own level (mixing: never the previous level's end)
        i0 = max(r0, int(np.searchsorted(source_station, pc.sa, side="left")) - 1)
        i1 = min(r1 - 1, int(np.searchsorted(source_station, pc.sb, side="right")))
        P_road = to_new(j, src.points[i0 : i1 + 1])
        piece_new.append(P_road[:, :2])
        piece_new_z.append(P_road[:, 2])
    ROAD_HALF = float(np.median(src.width)) / 2 + 1.0
    tree_new_all = cKDTree(np.vstack(piece_new))
    tree_new = [cKDTree(p) for p in piece_new]
    # per rigid group: one tree over all its members' roads, the member of each
    # point and the group's box. Built once here; pieces and their roads do not
    # change afterwards, so nothing to invalidate.
    grp_road: dict = {}
    for g in group_list:
        P_g = np.vstack([piece_new[k] for k in g])
        own_g = np.repeat(np.asarray(g), [len(piece_new[k]) for k in g])
        grp_road[id(g)] = (cKDTree(P_g), own_g, P_g.min(0), P_g.max(0))

    def group_dist(j, xy, bound=np.inf):
        """(distance to the nearest road of j's rigid group, that road's piece)."""
        t, own, _, _ = grp_road[id(grp[j])]
        d, i = t.query(np.atleast_2d(xy)[:, :2], distance_upper_bound=bound, workers=-1)
        return d, own[np.minimum(i, len(own) - 1)]

    piece_of_all = np.repeat(np.arange(len(pieces)), [len(p) for p in piece_new])  # tree_new_all index -> piece
    tile_code = [np.array([int(iy) * 100_000 + int(ix) for iy, ix in pc.tiles], np.int64) for pc in pieces]
    group_tile_code = [np.unique(np.concatenate([tile_code[k] for k in grp[j]])) for j in range(len(pieces))]

    _tile_terr: dict = {}

    def tile_terrain_tree(k_src: int):
        """KD tree (source xy) of the track tiles' collision vertices of a level,
        road surface included: where its tiles really have ground (their
        triangles are small: median edge 0.5 m at Monte Carlo and Wales).
        Without the road a piece's own road counted as "no ground" and the
        neighbour's terrain stayed over it (steps of 1.5 m at a Bollene join)."""
        if k_src not in _tile_terr:
            V = []
            for ks_, m in src_meshes:
                if ks_ != k_src or len(m.indices) < 3 or mesh_tile(ks_, m) is None:
                    continue
                U2 = m.vertices[:, [0, 2]].astype(np.float64)
                V.append(U2)
                # big triangles (road strips: long and thin, corners far apart):
                # points inside them every ~2 m, so the middle of a road counts
                T2 = U2[m.indices.reshape(-1, 3)]
                edge = np.max(np.linalg.norm(T2 - np.roll(T2, 1, axis=1), axis=2), axis=1)
                for k in np.unique(np.clip(np.ceil(edge[edge > 3.0] / 2.0).astype(int), 2, 64)):
                    S = T2[(edge > 3.0) & (np.clip(np.ceil(edge / 2.0).astype(int), 2, 64) == k)]
                    a, b = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
                    keep = a + b <= k
                    u, v = a[keep] / k, b[keep] / k
                    w = 1.0 - u - v
                    P2 = (
                        w[None, :, None] * S[:, None, 0]
                        + u[None, :, None] * S[:, None, 1]
                        + v[None, :, None] * S[:, None, 2]
                    )
                    V.append(P2.reshape(-1, 2))
            _tile_terr[k_src] = cKDTree(np.vstack(V) if V else np.zeros((1, 2)) + 1e9)
        return _tile_terr[k_src]

    def owns(j, src_pts_m, margin: float = 2.0, terrain: bool = False, fill: bool = True):
        """Is piece j's road (about) the nearest road to these source points
        once they are moved? terrain=True (tile triangles): also when the
        nearer piece has no tile there. At a join the two pieces' tiles meet
        along grid lines, which cross the road at an angle, so the nearest-
        road boundary leaves a wedge of one piece's tile on the other's side
        that the other cannot fill: dropping it left holes at the joins."""
        q = np.atleast_2d(src_pts_m)
        q = to_new(j, q if q.shape[1] == 3 else np.c_[q[:, :2], np.zeros(len(q))])[:, :2]
        d_own, _ = group_dist(j, q)  # any road of j's rigid group
        d_all, i_all = tree_new_all.query(q, workers=-1)
        ok = d_own <= d_all + margin
        if terrain and not ok.all():
            k_near = piece_of_all[i_all]
            for k in np.unique(k_near[~ok]):
                pk_ = pieces[k]
                if pk_.src != pieces[j].src:
                    # another level: its ground there may be its backdrop, not
                    # tiles (start/finish areas); filling the wedge with this
                    # level's terrain left a raised slab with a cliff edge
                    continue
                m_ = ~ok & (k_near == k)
                # in k's source frame: undo k's join smoothing, then its rigid
                # move. (The rigid part alone missed by up to a few metres near
                # a join, where the smoothing moves most: spots were taken for
                # k's ground that k's moved tiles no longer cover, and both
                # pieces left them out, a gap beside the road at the join.)
                q_k = _unwarp_xy(pk_.shears, q[m_]) if cfg.join_exact_inverse else q[m_]
                src_xy = (q_k - pk_.t[:2]) @ pk_.R[:2, :2]
                g = level_grids[pk_.src].of(src_xy)  # k's own level's grid (rallies differ)
                g[:, 0] += TILE_SRC * pk_.src  # mixed levels: tile keys carry the source
                # k's rigid group's tiles: a tile the group shares fills that spot
                # even if another member brought it
                has_ = np.isin(g[:, 0] * 100_000 + g[:, 1], group_tile_code[k])
                # ... and only if k keeps it: there k's tile may belong to a part
                # of k's source road outside k's stretch, which k clips; both
                # dropped it and the coarse filler showed through right beside
                # the road (Monte Carlo Bollene, both sides of a join)
                if has_.any():
                    _, ix_k = assign.query(src_xy[has_], pk_.src)
                    has_[has_] = in_stretch(k, source_station[ix_k])
                # ... and if that tile has terrain there at all: tile meshes have
                # gaps where other meshes are the ground (Monte Carlo rockfaces
                # beside the road); both pieces dropped it, the filler showed
                # (fill=False: the seam surfaces; filling there pulled the
                # neighbour's height under props by the road, 1.5 m steps)
                if has_.any() and cfg.join_terrain_check and fill:
                    near_t = tile_terrain_tree(pk_.src).query(src_xy[has_], distance_upper_bound=3.0)[0]
                    # never on the other piece's road: there the gap is its road,
                    # and a rockface named after a tile (SM_..RockfaceTrack0114b)
                    # filled it with rock under the wheels (steps of 1.5 m)
                    on_road = d_all[m_][has_] <= ROAD_HALF + 1.5
                    has_[has_] = np.isfinite(near_t) | on_road
                ok[np.flatnonzero(m_)] = ~has_
        return ok

    def in_stretch(j, s):
        """Stations s on the stretch of road of piece j's rigid group (with the
        along-route slack at piece ends)."""
        s = np.asarray(s)
        ok = np.zeros(s.shape, bool)
        for k in grp[j]:
            ok |= (s >= pieces[k].sa - cfg.range_ext) & (s <= pieces[k].sb + cfg.range_ext)
        return ok

    def nearest_member(j, P_new_m) -> np.ndarray:
        """Per new-layout point: the piece of j's rigid group whose road is
        nearest (its join smoothing and seam heights apply there)."""
        P = np.atleast_2d(P_new_m)
        if len(grp[j]) == 1:
            return np.full(len(P), j)
        return group_dist(j, P)[1]

    def rigid_raw(j, p_m, rot):
        """Piece j's rigid transform only (tile and backdrop actors: their meshes
        carry the join smoothing in their vertices)."""
        pc = pieces[j]
        r = (rot if rot is not None else np.zeros(3)) + np.array([0, np.degrees(pc.yaw), 0])
        r[1] = (r[1] + 180.0) % 360.0 - 180.0  # piece yaws add up (repeats, reversals)
        return pc.R @ p_m + pc.t, r

    def rigid(j, p_m, rot):
        """Rigid transform + join smoothing (props, start/finish actors)."""
        loc, r = rigid_raw(j, p_m, rot)
        if pieces[j].shears:
            loc_raw = loc.copy()
            delta_yaw = warp_yaw(j, loc_raw[None], np.radians(r[1]))[0]
            loc = warp(j, loc_raw[None])[0]
            r[1] = (r[1] + np.degrees(delta_yaw) + 180.0) % 360.0 - 180.0
        return loc, r

    def at_station(p_m, rot, idx, s_new):
        """Put at s_new on the new route as it stood at source point idx (beside the road and facing as there)."""
        loc, r, _ = along(p_m, rot, idx, s_new)
        return loc, r

    def along(p_m, rot, idx, s_new=None):
        """Keep the relative position along the route (fraction of length), facing the same way."""
        if s_new is None:
            s_new = source_station[idx] / L_host * new_s[-1]  # the host's route actors (start .. finish)
        j = min(int(np.searchsorted(new_s, s_new)), len(new_cl) - 1)
        dh = new_head[j] - src_head[idx]
        off = (p_m[:2] - src.points[idx, :2]) @ rot_z(dh)[:2, :2].T
        loc = np.r_[new_cl[j, :2] + off, new_cl[j, 2] + (p_m[2] - src.points[idx, 2])]
        r = (rot if rot is not None else np.zeros(3)) + np.array([0, np.degrees(dh), 0])
        r[1] = (r[1] + 180.0) % 360.0 - 180.0
        return loc, r, s_new

    # ---- route stretches no track tile covers (start areas etc.) live on the
    # coarse backdrop terrain (SM_<Level>TerrainYYXX); it follows the piece
    # that owns most of them, clipped to those stretches.
    bpk = Package(fs.read(ws.baked))
    bf = W.read_baked_full(bpk)
    meshes = bf.meshes
    # collision meshes of every level, (source, mesh); the other levels'
    # reference the host's package (they are written into its baked data)
    src_meshes = [(0, m) for m in meshes]
    if mix is not None:
        from ..mix import _import_keys, remap_baked_meshes
        from .rename import export_hash
        from .zen_clone import add_imports

        # physical materials of the other levels the host lacks (other rallies:
        # their grass, tarmac, barriers): imported into the host's baked data,
        # so surfaces keep their grip and sound (before: PM_WallBasic)
        f_baked = {k: Package(fs.read(srcs[k].baked)) for k in range(1, len(srcs))}
        host_keys = set(_import_keys(bpk))
        host_names = {k[0].rsplit("/", 1)[-1] for k in host_keys if k[0].startswith("/Game/")}
        need = []
        for fpk_ in f_baked.values():
            fk_ = _import_keys(fpk_)
            for m in W.read_baked_full(fpk_).meshes:
                if m.material_ref < 0:
                    key = fk_[-m.material_ref - 1]
                    obj = key[0].rsplit("/", 1)[-1]
                    if (
                        key[0].startswith("/Game/")
                        and key not in host_keys
                        and obj not in host_names
                        and key not in need
                        and export_hash(obj) == key[1]
                    ):
                        need.append(key)
        if need:
            bpk = Package(add_imports(bpk.d, [(p, p.rsplit("/", 1)[-1]) for p, _ in need])[0])
            bf = W.read_baked_full(bpk)
            meshes = bf.meshes
            src_meshes = [(0, m) for m in meshes]
            rep.checks.append(
                f"mixed: {len(need)} physical materials of the other level(s) imported: "
                + ", ".join(sorted(p.rsplit("/", 1)[-1] for p, _ in need))
            )
        groups = {k for k, _, _ in bf.list0_hdr}
        for k_src in range(1, len(srcs)):
            fpk_ = f_baked[k_src]
            fm_, miss_ = remap_baked_meshes(
                fpk_, bpk, W.read_baked_full(fpk_).meshes, lvl, groups, bf.list0_hdr[0][0] if bf.list0_hdr else 8
            )
            src_meshes += [(k_src, m) for m in fm_]
            rep.checks.append(
                f"mixed: {len(fm_)} collision meshes of {srcs[k_src].stage.name}"
                + (f"; physical materials the host lacks (PM_WallBasic instead): {sorted(miss_)}" if miss_ else "")
            )

    def mesh_tile(k_src, m):
        """Mixed tile key of a track tile's collision mesh, None for others."""
        mt_ = re.search(rb"Track(\d\d)(\d\d)", m.soft_sub)
        return tile_key(k_src, (int(mt_.group(1)), int(mt_.group(2)))) if mt_ else None

    # covered = a track tile's collision lies under the route point (near its
    # height). A track vertex within 15 m was taken as covered before: at
    # Hafren North's start the road ran on the backdrop for 60 m past where a
    # tile edge came that close, and the filler lowered that road 7.5 m.
    rtree_ = cKDTree(src.points[:, :2])
    tile_t = []
    for m in meshes:
        if not (re.search(rb"Track\d{4}", m.soft_sub) and len(m.indices) >= 3):
            continue
        T_ = np.asarray(m.vertices, np.float64)[:, [0, 2, 1]][np.asarray(m.indices, np.int64).reshape(-1, 3)]
        near_ = rtree_.query(T_.mean(1)[:, :2], distance_upper_bound=12.0)[0] < np.inf
        tile_t.append(T_[near_])
    over_ = surface_over(np.vstack(tile_t), src.points) if tile_t else np.full(len(src.points), -np.inf)
    uncovered = ~((over_ > -3.0) & (over_ < 5.0))
    for i0_, i1_ in pt_rng[1:]:
        uncovered[i0_:i1_] = False  # other levels: their start areas' backdrop is not brought along
    # Dilate uncovered samples by a physical +/-40 m station window.
    lo_idx = np.searchsorted(source_station, source_station - 40.0, side="left")
    hi_idx = np.searchsorted(source_station, source_station + 40.0, side="right")
    prefix = np.r_[0, np.cumsum(uncovered.astype(np.int64))]
    unc_ext = (prefix[hi_idx] - prefix[lo_idx]) > 0
    s_all = source_station
    # Approximate each sample's represented station cell for a length estimate.
    sample_span = np.empty(len(source_station), dtype=np.float64)
    sample_span[0] = (source_station[1] - source_station[0]) / 2
    sample_span[-1] = (source_station[-1] - source_station[-2]) / 2
    if len(source_station) > 2:
        sample_span[1:-1] = (source_station[2:] - source_station[:-2]) / 2
    # (the backdrop lives in the main level, which exists once: layer-0 pieces only)
    unc_len = [
        float(sample_span[uncovered & (s_all >= pc.sa) & (s_all <= pc.sb)].sum()) if pc.layer == 0 else 0.0
        for pc in pieces
    ]
    bd_piece = int(np.argmax(unc_len)) if max(unc_len) > 20 else None
    if bd_piece is not None:
        rep.checks.append(
            f"backdrop terrain follows piece {bd_piece} ({unc_len[bd_piece]:.0f} m without track tiles)"
            + "".join(
                f"; piece {j}: {u:.0f} m uncovered (no ground)"
                for j, u in enumerate(unc_len)
                if j != bd_piece and u > 20
            )
        )
    # ---- seam blending: neighbouring pieces' terrain meets at different heights
    # beside the road (one source spot is a hillside, the other a valley). Near
    # each ownership boundary, vertices are pulled towards the mean of both
    # surfaces (weight 1 at the boundary, 0 at seam_width into the own piece).
    # terrain of each piece (new layout): its rigid group's tiles, each member's
    # stretch with that member's join smoothing; shared by the group (a tile the
    # group shares is clipped for all members, so a piece's seam blending must
    # see the group's terrain, not only the tiles it brought itself)
    surf = {}
    by_group: dict = {}
    for j, pc in enumerate(pieces):
        key = tuple(grp[j])
        if key in by_group:
            if by_group[key] is not None:
                surf[j] = by_group[key]
            continue
        g_tiles = frozenset().union(*(pieces[k].tiles for k in grp[j]))
        pts = []
        for k_src, m in src_meshes:
            if k_src != pc.src or not len(m.vertices) or mesh_tile(k_src, m) not in g_tiles:
                continue
            U = m.vertices[:, [0, 2, 1]].astype(np.float64)
            _, ix = assign.query(U[:, :2], k_src)
            s_ = source_station[ix]
            for k in grp[j]:
                # only terrain the clip keeps (stretch with slack, nearest road):
                # seam blending aimed at clipped-away terrain (beyond a level's
                # start, at another height) dug a trench along the other road
                sel = (s_ >= pieces[k].sa - cfg.range_ext) & (s_ <= pieces[k].sb + cfg.range_ext)
                if sel.any():
                    idx = np.flatnonzero(sel)
                    idx = idx[owns(k, U[idx], terrain=True, fill=False)]
                    if len(idx):
                        pts.append(to_new(k, U[idx]))
        by_group[key] = None
        if pts:
            P = np.vstack(pts)
            by_group[key] = surf[j] = (cKDTree(P[:, :2]), P[:, 2])

    # continuous height of each piece's terrain: mean height per 4 m cell, gaps
    # filled from the nearest cell, bilinear in between; plus the (bilinear)
    # distance to real data for the confidence. (IDW over the k nearest
    # vertices jumped when a neighbour swapped: up to 0.7 m steps on the road.)
    from scipy.interpolate import RegularGridInterpolator
    from scipy.ndimage import distance_transform_edt

    surf_grid = {}
    GC = 4.0
    grid_of_sample: dict = {}  # a rigid group's members share one sample: one grid
    for j, (tr, z) in surf.items():
        if id(tr) in grid_of_sample:
            surf_grid[j] = grid_of_sample[id(tr)]
            continue
        XY = tr.data
        lo_ = XY.min(0) - 48.0
        nx, ny = np.ceil((XY.max(0) + 48.0 - lo_) / GC).astype(int) + 1
        ix = np.clip(((XY[:, 0] - lo_[0]) / GC).round().astype(int), 0, nx - 1)
        iy = np.clip(((XY[:, 1] - lo_[1]) / GC).round().astype(int), 0, ny - 1)
        S_ = np.zeros((nx, ny))
        N_ = np.zeros((nx, ny))
        np.add.at(S_, (ix, iy), z)
        np.add.at(N_, (ix, iy), 1.0)
        valid = N_ > 0
        dist, (jx, jy) = distance_transform_edt(~valid, return_indices=True)
        Zg = np.where(valid, S_ / np.maximum(N_, 1.0), 0.0)[jx, jy]
        gx = lo_[0] + GC * np.arange(nx)
        gy = lo_[1] + GC * np.arange(ny)
        surf_grid[j] = grid_of_sample[id(tr)] = (
            RegularGridInterpolator((gx, gy), Zg, bounds_error=False, fill_value=np.nan),
            RegularGridInterpolator((gx, gy), dist * GC, bounds_error=False, fill_value=1e9),
        )

    def surface_z(j, xy):
        """(height, confidence) of piece j's terrain at xy, continuous; confidence
        fades from 1 (data within 12 m) to 0 (none within 40 m)."""
        if j not in surf_grid:
            return np.full(len(xy), np.nan), np.zeros(len(xy))
        hz, hd = surf_grid[j]
        q = np.atleast_2d(xy)[:, :2]
        h = hz(q)
        conf = np.clip((40.0 - hd(q)) / 28.0, 0.0, 1.0)
        return np.where(conf > 0, h, np.nan), conf

    def seam_dz(j, P_new_m):
        """Vertical correction (m) for points of piece j at new-layout positions:
        blended towards every piece whose road is about as near (Voronoi edge).

        Limiting this to the tile edge two consecutive pieces share (tried in
        8f750d9) left terrain of a neighbouring tile 9 m above the road 90-160 m
        before a join (Hafren South, pieces 0-5 9-11 11-14 15-19): undrivable.
        Blending by road proximity pulls that terrain down, as before."""
        P = np.atleast_2d(P_new_m)
        dz = np.zeros(len(P))
        if cfg.seam_width <= 0:
            return dz
        d_j, _ = group_dist(j, P)  # j's group's nearest road
        # w > 0 needs d_b < d_j + 2 seam_width: pieces whose road is farther from
        # every point contribute nothing (skipped), and queries stop at that bound
        # (an infinite distance gives w = 0, as the exact one would)
        reach = float(d_j.max()) + 2.0 * cfg.seam_width
        lo_p, hi_p = P[:, :2].min(0), P[:, :2].max(0)
        # once per other rigid group (its members share one terrain; blending
        # towards each member counted it several times), at its nearest road;
        # j's own group has the same terrain: nothing to blend
        for g in group_list:
            if j in g:
                continue
            t_g, _, lo_b, hi_b = grp_road[id(g)]
            if np.any(lo_b - reach > hi_p) or np.any(hi_b + reach < lo_p):
                continue
            d_b, _ = t_g.query(P[:, :2], distance_upper_bound=reach, workers=-1)
            if not np.isfinite(d_b).any():
                continue
            b = g[0]  # the group's terrain (shared sample)
            w = np.clip(1.0 - (d_b - d_j) / 2.0 / cfg.seam_width, 0.0, 1.0)
            near = w > 0
            if not near.any():
                continue
            w = w * w * (3 - 2 * w)
            zb, conf = surface_z(b, P[near, :2])
            ok = np.isfinite(zb)
            idx = np.flatnonzero(near)[ok]
            dz[idx] += w[idx] * conf[ok] * (zb[ok] - P[idx, 2]) / 2.0
        # the road surface itself stays where the route is (the spline does not
        # move): pulling it towards the other piece's terrain (which beyond its
        # end follows its own road on) lifted the road up to 7 m after a join
        # between two levels; full blending from 10 m beside the road. Terrain
        # above or below the road there (not road surface) is blended as before.
        dz_road, i_road = tree_new[j].query(P[:, :2])
        on_road = np.abs(P[:, 2] - piece_new_z[j][i_road]) < 0.6
        keep_road = np.clip((dz_road - ROAD_HALF) / 10.0, 0.0, 1.0)
        return np.where(on_road, dz * keep_road, dz)

    # mesh name prefix per source level (not always the level name)
    mprefix = [_mesh_prefix(meshes, lvl)] + [
        _mesh_prefix(W.read_baked_raw(Package(fs.read(srcs[k].baked)))[0], srcs[k].stage.name)
        for k in range(1, len(srcs))
    ]
    if mprefix[0] != lvl:
        rep.checks.append(f"meshes of {lvl} are named SM_{mprefix[0]}...")
    bd_re = re.compile(rf"SM_{re.escape(mprefix[0])}Terrain\d{{4}}$")
    bd_pivot: dict[str, np.ndarray] = {}

    # ---- packages
    pk_paths = [ws.main] + ws.cells
    pkgs = {p: Package(fs.read(p)) for p in pk_paths}
    # backdrop tile actors are named after their mesh (SM_<prefix>TerrainXXYY),
    # except on Munster (SM_Munster_Terrain_Piece_4_7): there they went unseen,
    # stayed where they were as distant scenery and showed as landscape in the
    # sky. Tiles are keyed by their mesh name; bd_key maps an actor to its tile.
    bd_tile: dict[str, str] = {}
    main_pk0 = pkgs[ws.main]
    for e_, mesh_ in _giant_mesh_components(fs, main_pk0, cfg.giant_mesh_m).items():
        if "/MeshesTerrain/" in mesh_ and bd_re.match(mesh_.rsplit("/", 1)[-1]):
            bd_tile[main_pk0.exports[main_pk0.exports[e_].outer].name] = mesh_.rsplit("/", 1)[-1]
    bd_actor = {t: a for a, t in bd_tile.items()}  # tile -> its actor (when named otherwise)

    def bd_key(actor: str):
        return actor if bd_re.match(actor) else bd_tile.get(actor)

    pkg_src = {p: 0 for p in pk_paths}
    # other levels: their cells that belong to no data layer (terrain, trees,
    # scenery; a variant's gameplay actors and rally props stay behind)
    foreign_cells: dict[int, list] = {}
    foreign_actors: dict[int, set] = {}  # export names in those cells (their props' collision is kept)
    if mix is not None:
        from .wp_dup import data_layer_cells

        for k_src in range(1, len(srcs)):
            fw_ = srcs[k_src]
            layered_ = data_layer_cells(fs.read(fw_.main))
            foreign_cells[k_src] = [
                c for c in fw_.cells if c not in fw_.route_cells and c.rsplit("/", 1)[1].split(".")[0] not in layered_
            ]
            for c in foreign_cells[k_src]:
                pkgs[c] = Package(fs.read(c))
                pkg_src[c] = k_src
            foreign_actors[k_src] = {e.name for c in foreign_cells[k_src] for e in pkgs[c].exports}
    rules = learn_rules(pkgs.values())
    tile_re = re.compile(rf"SM_(?:{'|'.join(re.escape(p) for p in mprefix)})Track(\d\d)(\d\d)_GEN")
    # filler ground: the coarse backdrop terrain tiles become ground under the
    # whole new stage (reshaped below to its height field). Tiles that carry a
    # route stretch without track tiles (start/finish areas, roads attached to
    # the backdrop) stay rigid with that piece; every other tile is laid out
    # afresh in a grid under the new route (nearest cells first); spare tiles
    # are hidden. Without full coverage, clipped stage terrain floats in the air.
    # footprints from the visual meshes (most backdrop tiles have no collision):
    # LOD0 vertices + the tile actor's location, in source metres
    tile_src: dict = {}
    tile_occ: dict = {}  # name -> occupancy raster (the meshes have holes)
    tile_tris: dict = {}  # name -> its LOD0 triangles (into tile_src)
    main_pk = pkgs[ws.main]
    for c in decode_components(main_pk, rules):
        own = bd_key(main_pk.exports[c.owner].name if c.owner < len(main_pk.exports) else "")
        if not (c.root and c.loc is not None and own):
            continue
        mp = next((x for x in fs.index if x.endswith(f"/{own}.uasset") and "/MeshesTerrain/" in x), None)
        if mp is None:
            continue
        mpk_ = Package(fs.read(mp))
        mb_ = mpk_.export_bytes(mpk_.exports[mesh_export_index(mpk_)])
        lods_ = find_lods(mb_)
        if not lods_:
            continue
        P_ = np.frombuffer(mb_, "<f4", 3 * lods_[0].n, lods_[0].pos_off).reshape(-1, 3).astype(np.float64)
        tile_src[own] = (P_ + c.loc) / 100
        tris_ = [
            np.frombuffer(mb_, "<u4" if w_ == 4 else "<u2", cnt_ // w_, off_).reshape(-1, 3)
            for off_, cnt_, w_ in lods_[0].index_bufs
        ]
        tile_occ[own] = _occupancy(tile_src[own][:, :2], np.vstack(tris_) if tris_ else np.empty((0, 3), int))
        tile_tris[own] = tris_[0].astype(np.int64) if tris_ else np.empty((0, 3), np.int64)
    filler_plan: dict = {}  # name -> None (rigid with bd_piece) | shift (2,) | "hide"
    filler_clones: list = []  # [(backdrop tile name, shift (2,))]: extra tiles as cloned actors
    filler_clone_pkgs: list = []  # [(out key, new path, package data, source path)]: their meshes
    if cfg.filler and tile_src:
        rigid_keep = set()
        if bd_piece is not None and uncovered.any():
            ut = cKDTree(src.points[uncovered][:, :2])
            rigid_keep = {n for n, U in tile_src.items() if (ut.query(U[:, :2])[0] < 80.0).any()}
        # full-size tiles only: the map's edge tiles are narrow strips
        ext = {n: np.ptp(U[:, :2], axis=0) for n, U in tile_src.items()}
        size = float(max(e.max() for e in ext.values()))
        full = {n for n, e in ext.items() if e.min() > 0.8 * size}
        # greedy cover on the real tile shapes (occupancy rasters: the backdrop
        # has holes where the original track tiles were): sample points along
        # the route and 200 m either side; each step places the free tile and
        # position that covers the most still-uncovered points
        rq = resample(new_cl, 20.0)
        tq = np.gradient(rq[:, :2], axis=0)
        tq /= np.maximum(np.linalg.norm(tq, axis=1, keepdims=True), 1e-9)
        nq = np.c_[-tq[:, 1], tq[:, 0]]
        Q = np.vstack([rq[:, :2] + nq * off for off in (-200.0, 0.0, 200.0)])
        todo = np.ones(len(Q), bool)
        if rigid_keep:
            pc0 = pieces[bd_piece]
            for n in rigid_keep:  # source xy of the query points for that tile
                Qs = (Q - pc0.t[:2]) @ pc0.R[:2, :2]
                todo &= ~_occ_hit(tile_occ[n], Qs)
        placed: dict = {}
        free_t = sorted(n for n in tile_src if n not in rigid_keep and n in full)
        while todo.any():
            cand = Q[todo][:: max(1, int(todo.sum()) // 120)]
            best = (0, None, None)
            for n in free_t:
                if n in placed:
                    continue
                ctr_n = (tile_src[n][:, :2].min(0) + tile_src[n][:, :2].max(0)) / 2
                for cxy in cand:
                    sh = cxy - ctr_n
                    hit = todo & _occ_hit(tile_occ[n], Q - sh)
                    k_ = int(hit.sum())
                    if k_ > best[0]:
                        best = (k_, n, sh)
            if best[1] is None:
                break
            _, n, sh = best
            placed[n] = sh
            todo &= ~_occ_hit(tile_occ[n], Q - sh)
        # more ground than the level has backdrop tiles (long or spread-out
        # stages, other levels' stretches): clones of backdrop actors in the
        # main level, each with its own reshaped copy of a backdrop mesh
        if cfg.own_level:
            full_t = sorted(n for n in tile_src if n in full)
            while todo.any() and len(filler_clones) < cfg.filler_extra:
                cand = Q[todo][:: max(1, int(todo.sum()) // 120)]
                best = (0, None, None)
                for n in full_t:
                    ctr_n = (tile_src[n][:, :2].min(0) + tile_src[n][:, :2].max(0)) / 2
                    for cxy in cand:
                        sh = cxy - ctr_n
                        k_ = int((todo & _occ_hit(tile_occ[n], Q - sh)).sum())
                        if k_ > best[0]:
                            best = (k_, n, sh)
                if best[1] is None or best[0] < 3:
                    break
                _, n, sh = best
                filler_clones.append((n, sh))
                todo &= ~_occ_hit(tile_occ[n], Q - sh)
        cells = list(placed.values())
        free_t = list(placed) + [n for n in free_t if n not in placed]
        for n in tile_src:
            if n not in rigid_keep and n not in full:
                filler_plan[n] = "hide"
        for n in rigid_keep:
            filler_plan[n] = None
        for n, sh in placed.items():
            filler_plan[n] = sh
        for n in free_t[len(cells) :]:
            filler_plan[n] = "hide"
        # spare tiles stay where they are as the surrounding landscape (Munster's
        # valley and lake; hidden, the horizon was empty or showed voids): their
        # height blends from the stage's height field near the new road to their
        # own beyond filler_keep_far_m ("blend"; unchanged beyond: "keep"), so the
        # ground runs on without gaps or hanging edges (kept unchanged near the
        # stage, a tile's edge hung 175 m above the finish, seen from below as
        # upside-down landscape). Not where a tile now lies under the stage.
        used_boxes = [
            (tile_src[n][:, :2].min(0) + filler_plan[n], tile_src[n][:, :2].max(0) + filler_plan[n]) for n in placed
        ] + [(tile_src[n][:, :2].min(0) + sh, tile_src[n][:, :2].max(0) + sh) for n, sh in filler_clones]
        if rigid_keep:
            for n in rigid_keep:
                W_ = tile_src[n] @ pieces[bd_piece].R.T + pieces[bd_piece].t
                used_boxes.append((W_[:, :2].min(0), W_[:, :2].max(0)))
        kept_far = 0
        rq_tree = cKDTree(rq[:, :2])
        for n in tile_src:
            if not (isinstance(filler_plan.get(n), str) and filler_plan[n] == "hide") or not cfg.filler_keep_far_m:
                continue
            lo_, hi_ = tile_src[n][:, :2].min(0), tile_src[n][:, :2].max(0)
            if any((lo_ < b_hi).all() and (hi_ > b_lo).all() for b_lo, b_hi in used_boxes):
                continue
            d_q, _ = rq_tree.query(tile_src[n][::7, :2])
            filler_plan[n] = "keep" if d_q.min() >= cfg.filler_keep_far_m else "blend"
            kept_far += 1
        rep.checks.append(
            f"filler ground: {len(tile_src)} backdrop tiles of ~{size:.0f} m: {len(rigid_keep)} stay with "
            f"piece {bd_piece}, {min(len(free_t), len(cells))} laid out under the route, "
            f"{max(0, len(free_t) - len(cells))} spare ({kept_far} stay as surrounding landscape, "
            f"{sum(1 for v in filler_plan.values() if isinstance(v, str) and v == 'blend')} of them height-blended "
            f"towards the stage; the rest hidden); "
            f"{len(cells)} cells needed" + (f"; {len(filler_clones)} more as clones" if filler_clones else "")
        )
    elif cfg.filler:
        cfg.filler = False
        rep.checks.append("filler ground: no backdrop tiles, off")

    payloads: dict[str, dict[int, bytes]] = collections.defaultdict(dict)
    tile_pivot: dict[tuple, np.ndarray] = {}
    cov_trees: list = []  # kept trees' new positions (world m), for the coverage check
    cov_props: list = []  # big props moved: (mesh path, new loc m, rot deg, scale), for the coverage check
    cov_tree_on = [False]  # set per component: is it the forest (PCG trees)?

    # synthetic ground: the visible ground's height (the strip's final terrain,
    # the surrounding ground field beyond it), set once the strip is known
    synth_z_: list = [None, None, None]  # (the ground drawn, the level's own ground, how much of it is the real terrain)

    def synth_reground(P_old, P_new):
        """Synthetic stages: heights (N,) for things that stood at P_old (the
        level's own world, m, (N,3)) and go to P_new: each as high above the
        ground drawn there as it stood above the ground the level draws (track
        tiles and backdrop: synthground.OriginalGround). Before 16 Dec 2026 the
        old height was read from the track tiles' collision alone: where a
        start has none (Hafren North) every sign hung 3 m in the air."""
        P_new = np.atleast_2d(np.asarray(P_new, np.float64))
        if synth_z_[0] is None or not len(P_new):
            return P_new[:, 2]
        P_old = np.atleast_2d(np.asarray(P_old, np.float64))
        # (the topmost ground of both: the foot of a wall that holds a street up is under it, and stays as far under)
        up_ = P_old[:, 2] - synth_z_[1].top(P_old)
        z_ = synth_z_[0](P_new[:, :2]) + np.clip(up_, -30.0, 60.0)
        return np.where(np.isfinite(up_), z_, P_new[:, 2])

    def synth_unfit(mesh, c, loc, rot, limit=1.0):
        """A prop with a part of its foot `limit` m further over the ground at its new place than over its own."""
        P_ = _mesh_lod0_m(fs, mesh)
        if P_ is None or not len(P_):
            return False
        sc_ = c.scale if c.scale is not None else np.ones(3)
        F_ = P_ * sc_
        F_ = F_[F_[:, 2] <= F_[:, 2].min() + 0.4]
        F_ = F_[:: max(1, len(F_) // 40)]
        old_ = F_ @ _ue_rot(c.rot) + c.loc / 100
        new_ = F_ @ _ue_rot(rot) + loc
        up_o = np.maximum(old_[:, 2] - synth_z_[1].top(old_), 0.0)
        up_n = new_[:, 2] - synth_z_[0](new_)
        return bool(np.nanmax(up_n - up_o, initial=0.0) > limit)

    hw_new_ = np.asarray(layout.widths, np.float64) / 2
    hw_new_ = hw_new_ if len(hw_new_) == len(new_cl) else np.full(len(new_cl), float(np.max(hw_new_)))
    src_1m_ = resample(src.points, 1.0)
    road_new_, road_src_ = cKDTree(new_cl[:, :2]), cKDTree(src_1m_[:, :2])

    def on_new_road(W, NW):
        """What would stand on the new road and did not stand there on its own: what grew over or under it (nine trees on
        the hill over Bollene's tunnel, 13 m up, came down onto the road, ACR DAILY 16 Dec 2026), or beside it."""
        d_, i_ = road_new_.query(NW[:, :2])
        beside = d_ - hw_new_[i_]
        near = beside < 2.0
        if near.any():
            d_s, i_s = road_src_.query(W[near, :2])
            near[near] = ((beside[near] < 0.6) & (d_s > d_[near] + 0.4)) | (np.abs(W[near, 2] - src_1m_[i_s, 2]) > 3.0)
        return near

    def instance_rule(W, source_yaw, layer=0):
        """Where foliage instances (world m) go: (keep, new world m, yaw
        delta rad); place_trees' rule without the synthetic stretch, shared
        with the instances' collision."""
        k, d, s, _ = assign(W, layer=layer)
        keep = (k >= 0) & lat_ok(s, d, cfg.terrain_clip)
        NW = W.copy()
        yaw = np.zeros(len(W))
        for kk in np.unique(k[k >= 0]):
            m_ = k == kk
            pc = pieces[int(kk)]
            keep[m_] &= owns(int(kk), W[m_])
            raw_new = W[m_] @ pc.R.T + pc.t
            NW[m_] = warp(int(kk), raw_new) if pc.shears else raw_new
            NW[m_, 2] += seam_dz(int(kk), NW[m_])
            yaw[m_] = pc.yaw
            if pc.shears:
                yaw[m_] += warp_yaw(int(kk), raw_new, source_yaw[m_] + pc.yaw)
            if synth_z_[2] is not None and layer == 0:  # (where the ground is the piece's own, its backdrop too)
                keep[m_] &= synth_z_[2](NW[m_, :2]) > 0.5
            elif int(kk) in surf:  # only where the piece's terrain is
                dd, _ = surf[int(kk)][0].query(NW[m_, :2], distance_upper_bound=15.0)
                keep[np.flatnonzero(m_)] &= np.isfinite(dd)
            if layer == 0 and synth_z_[0] is not None:
                g_ = np.flatnonzero(m_)[keep[m_]]
                NW[g_, 2] = synth_reground(W[g_], NW[g_])
        if layer == 0 and keep.any():
            keep[np.flatnonzero(keep)[on_new_road(W[keep], NW[keep])]] = False
        return keep, NW, yaw

    def place_trees(W, source_yaw, layer=0, plant=False):
        """Move foliage and compute its orientation from its actual forward axis.
        plant: real forest trees that fit no piece go to a generated stretch's
        free spots (not distant stand-ins, grass or stamps)."""
        keep, NW, yaw = instance_rule(W, source_yaw, layer)
        if synth_mid_tree is not None and keep.any():  # the pieces' own trees keep off the generated road
            d_m, _ = synth_mid_tree.query(NW[keep, :2])
            keep[np.flatnonzero(keep)[d_m < 6.0]] = False
        if layer == 0 and synth_bend.get("map") is not None and (~keep).any():
            # the bent stretch: instances on the real terrain bent onto it go
            # with it (grass, branches and rocks on the verges, trees by the road)
            idx = np.flatnonzero(~keep)
            P_b, in_b = synth_bend["map"](W[idx], lim=BEND_LAT_M - 1.0)
            if in_b.any():
                idx, P_b = idx[in_b], P_b[in_b]
                ex_, _ = synth_bend["map"](W[idx] + [1.0, 0.0, 0.0])
                if "z" in synth_bend:  # on the ground drawn there, as high as on its own
                    P_b[:, 2] = synth_reground(W[idx], P_b)
                NW[idx] = P_b
                yaw[idx] = np.arctan2(ex_[:, 1] - P_b[:, 1], ex_[:, 0] - P_b[:, 0])
                keep[idx] = ~on_new_road(W[idx], P_b)
                rep.moved["instances bent onto the generated stretch"] += len(idx)
        if plant and layer == 0 and synth_slots["P"] is not None and (~keep).any():
            # a generated stretch: trees that fit no piece go to its free slots
            i0 = synth_slots["next"]
            idx = np.flatnonzero(~keep)[: max(len(synth_slots["P"]) - i0, 0)]
            if len(idx):
                NW[idx] = synth_slots["P"][i0 : i0 + len(idx)]
                yaw[idx] = synth_slots["yaw"][i0 : i0 + len(idx)]
                keep[idx] = True
                synth_slots["next"] = i0 + len(idx)
        if keep.any():  # park hidden ones among the kept (tight bounds)
            if cov_tree_on[0]:
                cov_trees.append(NW[keep].copy())  # for the coverage check (floating trees)
            NW[~keep] = NW[keep].mean(0)
            yaw[~keep] = 0.0
        return keep, NW, yaw

    forest_nobox = [0]
    giant_split: list = []  # giant meshes carrying the route: (package path, component, mesh path)
    # synthetic ground: the generated strip at three detail levels (one per
    # mesh LOD) and the host's own track tiles as templates for its visible
    # mesh: each template actor stands at the origin and its road and terrain
    # meshes are filled with one stretch of the strip; other tile actors are
    # parked underground
    synth_strips: list = []
    synth_fill: dict = {}  # tile key -> (road mesh path, terrain mesh path, (r0, r1) rows of LOD0)
    synth_ground: dict = {}  # tile key -> (road mesh path, terrain mesh path, ground grid tile)
    synth_slots = {"P": None, "yaw": None, "next": 0}  # tree positions along a generated stretch
    synth_mid_tree = None  # the generated stretch of the route (props and trees keep off it)
    synth_bend: dict = {}  # "map": Bend, "range": (start, end) on the new route, "keys": bent tiles
    if cfg.synthetic_ground and cfg.synthetic_range:
        _s = arclength(new_cl)
        _m = (_s >= cfg.synthetic_range[0] + 5.0) & (_s <= cfg.synthetic_range[1] - 5.0)
        synth_mid_tree = cKDTree(new_cl[_m, :2]) if _m.any() else None
    if cfg.synthetic_ground:
        from .mesh_fill import capacity
        from .mesh_fill import fill_payload as fill_payload_
        from .synth import TERRAIN_UV_M, cut_plan, ground_tiles, road_strip

        half_ = np.asarray(layout.widths, np.float64) / 2  # per point: variable width
        # wide: beyond the road the generated terrain runs into the surrounding
        # ground (the filler's height field, once known; heights don't change
        # the counts the plan depends on). Narrow, the backdrop's holes where
        # the original track tiles were showed sky under the strip.
        # bent real road on the generated stretch: the host's road after the
        # start piece, as long as the stretch (its tiles stay where they are and
        # their road and nearby terrain meshes are bent; they are not templates).
        # The strip takes the real cross-section there (camber, verges, ditches,
        # the real road width), so collision and the bent meshes agree.
        synth_section = None
        if cfg.synthetic_bend and cfg.synthetic_range:
            from .synth import Bend, RealSection

            a_s, b_s = cfg.synthetic_range
            s_a = float(pieces[0].sb)
            s_b = min(s_a + (b_s - a_s), float(pieces[-1].sa) - 5.0)
            if s_b > s_a + 50.0:
                synth_bend["map"] = Bend(src.points, source_station, s_a, s_b, new_cl, a_s, lim=BEND_LAT_M)
                synth_bend["range"] = (a_s, a_s + (s_b - s_a))
                pts_ = src.points[(source_station >= s_a) & (source_station <= s_b)]
                # the road meshes drawn: from the level's start to the bent
                # stretch's end in one go (the start piece is not bent: the
                # same road), and the finish piece's. (Only the middle's were,
                # before 16 Dec 2026: the start and the finish had a plain
                # generated road.) A tile is one actor: one of the two
                s_f = float(pieces[-1].sa)
                roads_ = [
                    (Bend(src.points, source_station, 0.0, s_b, new_cl, a_s - s_a, lim=BEND_LAT_M), 0.0, s_b),
                    (Bend(src.points, source_station, s_f, L_src, new_cl, float(b_s), lim=BEND_LAT_M), s_f, L_src),
                ]
                key_bend: dict = {}
                for bend_r, r_a, r_b in roads_:
                    pr_ = src.points[(source_station >= r_a) & (source_station <= r_b)]
                    cnt_k = collections.Counter(tuple(k_) for k_ in grid.of(pr_[:, :2]))
                    for k_, c_k in cnt_k.items():
                        if k_ not in key_bend or c_k > key_bend[k_][1]:
                            key_bend[k_] = (bend_r, c_k)
                mid_keys = {tuple(k_) for k_ in grid.of(pts_[:, :2])}
                if cfg.synthetic_road_width > 0:  # (a widened road: the bent stretch alone, as before)
                    key_bend = {k_: (synth_bend["map"], 1) for k_ in mid_keys}
                synth_bend["key_bend"] = {k_: v_[0] for k_, v_ in key_bend.items()}
                synth_bend["keys"] = set(key_bend)
                synth_bend["mid"] = (s_a, s_b)
                # the host's collision along its route: road surface = the
                # material under its route line
                # (terrain tiles too: the track tiles reach only a few metres
                # beyond the road, and missing readings built terraces)
                trk_ = [
                    m
                    for s_, m in src_meshes
                    if s_ == 0 and re.search(rb"Track\d{4}|Terrain\d{4}", m.soft_sub) and len(m.indices)
                ]
                rt_ = cKDTree(src.points[:, :2])
                tris_, ref_ = [], []
                on_ = collections.Counter()
                for m in trk_:
                    A_ = m.vertices[:, [0, 2, 1]][m.indices.reshape(-1, 3)]
                    d_, _ = rt_.query(A_.mean(1)[:, :2])
                    on_[m.material_ref] += int((d_ < 1.5).sum())
                    tris_.append(A_)
                    ref_.append(np.full(len(A_), m.material_ref))
                road_ref_ = on_.most_common(1)[0][0] if on_ else None
                sec_ = RealSection(np.concatenate(tris_), np.concatenate(ref_) == road_ref_, src.points, source_station)
                a_new, b_new = synth_bend["range"]
                # new route distance -> host route distance: the start piece and
                # the bent stretch run on from the host's start; the finish
                # piece (moved rigidly) from its own start; none in between
                s_fin_new, s_fin_src = float(b_s), float(pieces[-1].sa)

                def to_src(s, s_a=s_a, a_new=a_new, b_new=b_new, s_fin_new=s_fin_new, s_fin_src=s_fin_src):
                    s = np.asarray(s, np.float64)
                    out = np.where(s <= b_new, s_a + (s - a_new), np.nan)
                    out = np.where(s >= s_fin_new, s_fin_src + (s - s_fin_new), out)
                    return np.where((out >= source_station[0]) & (out <= source_station[-1]), out, np.nan)

                bend_ = synth_bend["map"]

                def synth_section(s_rows, lat, sec_=sec_, to_src=to_src, bend_=bend_):
                    ss = np.broadcast_to(to_src(s_rows)[:, None], np.shape(lat))
                    D = np.full(np.shape(lat), np.nan)
                    ok = np.isfinite(ss)
                    if ok.any():  # (a widened road: read where the source has it)
                        D[ok] = sec_.dz(ss[ok], bend_.lat_in(np.asarray(lat)[ok], ss[ok]))
                    return D

                # the real road's half width along the route
                s_new_ = arclength(new_cl)
                inb_ = np.isfinite(to_src(s_new_))
                hw_real = sec_.half_width(to_src(s_new_[inb_]))
                if np.isfinite(hw_real).any():
                    half_ = half_.copy()
                    half_[inb_] = np.clip(np.nan_to_num(hw_real, nan=float(np.median(half_))), 2.5, 7.5)
                    # a chosen road width (0: the stage's own): the real road
                    # scaled sideways to it, everything beside it moved out
                    if cfg.synthetic_road_width > 0:
                        k_w = float(np.clip(cfg.synthetic_road_width / (2 * np.median(half_[inb_])), 0.6, 2.0))
                        s_src_w, hw_w = to_src(s_new_[inb_]), half_[inb_].copy()
                        bend_.widen(k_w, lambda s, s_src_w=s_src_w, hw_w=hw_w: np.interp(s, s_src_w, hw_w))
                        half_ = half_ * k_w
                        rep.checks.append(
                            f"synthetic ground: road widened x{k_w:.2f} to {cfg.synthetic_road_width:.1f} m (median)"
                        )
                    rep.checks.append(
                        f"synthetic ground: the real road's half width "
                        f"{np.nanmin(hw_real):.1f}-{np.nanmax(hw_real):.1f} m (median {np.nanmedian(hw_real):.1f} m); "
                        f"its cross-section (camber, verges) out to 22 m"
                    )
        # ---- the ground as it is drawn, worked out before anything is put on it
        # (synthground.py; ACR DAILY 16 Dec 2026): the level's real terrain
        # around its start and finish, made-up hills around the generated road
        from .synth import ground_field
        from .synthground import Drawn, OriginalGround, Surface, coarse_tiles, keep_under, lod_tris, on_street, parts_of, real_field, stitched

        synth_bend["half"] = half_
        synth_bend["section"] = synth_section
        a_syn, b_syn = cfg.synthetic_range if cfg.synthetic_range else (0.0, float(new_s[-1]))
        gen_h = f"/{srcs[0].stage.name}/GeneratedSplits/"
        tile_files: dict = collections.defaultdict(list)  # tile key -> its mesh files
        for x in sorted(fs.index):
            m_ = (
                re.match(rf"SM_{re.escape(mprefix[0])}Track(\d\d)(\d\d)_", x.rsplit("/", 1)[-1])
                if gen_h in x and x.endswith(".uasset")
                else None
            )
            if m_:
                tile_files[tile_key(0, (int(m_.group(1)), int(m_.group(2))))].append(x)
        tile_pv0: dict = {}  # tile key -> where its actor stands (cm)
        bank_tris: list = []  # the level's cliffs and embankments (world m)
        for p_, pk_ in pkgs.items():
            if pkg_src[p_]:
                continue
            banks_ = {e_: m_ for e_, m_ in _giant_mesh_components(fs, pk_, 3.0, True).items() if BANK_RE.search(m_.rsplit("/", 1)[-1])}
            if not banks_ and not any(e_.name.startswith("SM_") and "Track" in e_.name for e_ in pk_.exports):
                continue
            dec_ = decode_components(pk_, rules)
            root_ = {c_.owner: c_ for c_ in dec_ if c_.root and c_.loc is not None}
            for e_, m_ in banks_.items():
                c_ = root_.get(pk_.exports[e_].outer)
                mp_ = "acr/Content/" + m_[len("/Game/") :] + ".uasset"
                if c_ is None or mp_ not in fs.index:
                    continue
                mpk_ = Package(fs.read(mp_))
                g_ = lod_tris(mpk_.export_bytes(mpk_.exports[mesh_export_index(mpk_)]))
                if g_ is not None:
                    sc_ = c_.scale if c_.scale is not None else np.ones(3)
                    bank_tris.append((((g_[0] * sc_) @ _ue_rot(c_.rot) + c_.loc) / 100)[g_[1]])
            for c_ in dec_:
                m_ = tile_re.match(pk_.exports[c_.owner].name) if c_.root and c_.owner < len(pk_.exports) else None
                if m_ and c_.loc is not None:
                    tile_pv0[tile_key(0, (int(m_.group(1)), int(m_.group(2))))] = c_.loc.copy()
        near_src = [
            (cKDTree(src.points[(source_station >= pc_.sa) & (source_station <= pc_.sb)][:, :2]), 900.0)
            for pc_ in (pieces[0], pieces[-1])
        ]
        if "map" in synth_bend:
            near_src.append((cKDTree(synth_bend["map"].C[:, :2]), 300.0))

        def _near_src(k_):
            ctr = grid.lo(split_tile_key(k_)[1]) + grid.cell / 2
            return any(tr_.query(ctr)[0] <= r_ for tr_, r_ in near_src)

        orig_ = OriginalGround(
            fs,
            {k_: v_ for k_, v_ in tile_files.items() if k_ in tile_pv0 and _near_src(k_)},
            tile_pv0,
            [tile_src[n_][tile_tris[n_]] for n_ in tile_src if len(tile_tris.get(n_, ()))] + bank_tris,
        )
        H_hills = ground_field(new_cl)
        ends_ = [(pieces[k_].R, pieces[k_].t, piece_new[k_]) for k_ in (0, -1)]
        G_, real_w = real_field(
            H_hills, orig_, ends_, [new_cl[new_s > a_syn + 1.0], new_cl[new_s < b_syn - 1.0]]
        )

        def _blend(s_rows):
            """Where a cross-section runs into the ground around it (from, to; m beside the road): right where the
            real cross-section ends at the start and the finish (real terrain on both sides of it), by 45 m along
            the generated road."""
            e_ = np.clip(np.maximum((a_syn - s_rows) / 40.0, (s_rows - b_syn) / 40.0), 0.0, 1.0)
            return 25.0 - 3.0 * e_, 45.0 - 11.0 * e_

        synth_strips = [
            road_strip(
                new_cl, half_road=half_, reach=SYNTH_STRIP_M, step=2.0 * 2**k_, ground=G_, blend=_blend, section=synth_section,
                fine=True, made=lambda s: (s > a_syn) & (s < b_syn),
            )
            for k_ in range(3)
        ]
        # the real road's meshes onto the route (bent along the generated
        # stretch, as they are at the start and the finish)
        bent_pay: dict = {}  # mesh file -> (its package, export, payload)
        bent_tris: list = [[], [], []]  # per LOD: what they draw (world m)
        n_sliver = [0]
        s_mid = synth_bend.get("mid", (np.inf, -np.inf))  # the generated stretch, along the source road

        def _bent_tile(key_):
            """A tile's meshes as drawn -> ({file: (package, export, payload)}, per LOD its road's triangles)."""
            pv_, bend_k = tile_pv0[key_], synth_bend["key_bend"][key_]
            pay_, tris_l = {}, [[], [], []]
            for p_ in tile_files.get(key_, ()):
                mpk = Package(fs.read(p_))
                mi = mesh_export_index(mpk)
                b_ = mpk.export_bytes(mpk.exports[mi])
                # Only the road meshes (gravel and verges) show: the terrain's
                # materials take their blend masks by position, per tile, and
                # off their own tile some showed a dark netted layer, which
                # the grass read its colour from. The strip's terrain, a copy
                # of the real cross-section, shows instead.
                if "_Road_" not in p_:
                    pay_[p_] = (mpk, mi, fill_payload_(b_, [None] * len(find_lods(b_))))
                    continue

                # A kept triangle's corners are bent each to its own nearest
                # source road point: on the coarse LODs (big triangles) one
                # could be nearer another stretch of the source road and go
                # there, the triangle drawn out into a sliver across the sky.
                # Those whose edges bending stretches far go.
                def keep_bent(T_cm):
                    T_m = (T_cm + pv_) / 100
                    cen_ = T_m.mean(1)
                    ok_ = bend_k(cen_)[1]
                    Q_ = bend_k(T_m.reshape(-1, 3))[0].reshape(T_m.shape)
                    e0_ = np.linalg.norm(T_m - np.roll(T_m, 1, axis=1), axis=2).max(1)
                    e1_ = np.linalg.norm(Q_ - np.roll(Q_, 1, axis=1), axis=2).max(1)
                    long_ = e1_ > 1.5 * e0_ + 2.0
                    n_sliver[0] += int((ok_ & long_).sum())
                    # along the generated stretch the road and the level part
                    # of its edge: the verge on top of a wall, or at the foot
                    # of one, hung in the air where the wall is not brought
                    # along (Bollene: ribbons 3 m up beside the road, ACR
                    # DAILY 16 Dec 2026). The strip's ground has that shape.
                    _, i_c = bend_k.tree.query(cen_[:, :2])
                    d_c = np.linalg.norm(cen_[:, :2] - bend_k.C[i_c, :2], axis=1)
                    s_c = bend_k.s[i_c]
                    hang_ = (s_c > s_mid[0]) & (s_c < s_mid[1]) & (d_c > 4.0)
                    hang_ &= np.abs(T_m[:, :, 2] - bend_k.C[i_c, 2][:, None]).max(1) > 0.9
                    return ok_ & ~long_ & ~hang_

                nb, _ = clip_mesh_payload(b_, keep_bent, whole=True)
                nb, _ = warp_payload(nb, lambda P: bend_k((P + pv_) / 100)[0] * 100 - pv_)
                pay_[p_] = (mpk, mi, nb)
                for k_ in range(3):
                    g_ = lod_tris(nb, k_)
                    if g_ is not None and len(g_[1]):
                        tris_l[k_].append(((g_[0] + pv_) / 100)[g_[1]])
            return pay_, tris_l

        for key_ in sorted(synth_bend.get("keys", ())):
            if key_ not in tile_pv0:
                continue
            try:
                pay_, tris_l = _bent_tile(key_)
            except ValueError as e_:  # a mesh not understood: the tile parked, the generated road there
                synth_bend["keys"].discard(key_)
                tile_files[key_] = []  # (no template either)
                rep.checks.append(f"synthetic ground: tile {split_tile_key(key_)[1]} left out ({e_})")
                continue
            bent_pay.update(pay_)
            for k_ in range(3):
                bent_tris[k_] += tris_l[k_]
        T_road_b = np.concatenate(bent_tris[0]) if bent_tris[0] else np.empty((0, 3, 3))
        if "map" in synth_bend:
            rep.checks.append(
                f"synthetic ground: real road on the whole route where the level has it, bent along the generated "
                f"stretch ({sum('_Road_' in p_ for p_ in bent_pay)} road meshes of {len(synth_bend['keys'])} tiles; "
                f"{n_sliver[0]} triangles stretched by the bend dropped)"
            )
        # the generated terrain and road 30 cm under the real road wherever it
        # lies over them, at every detail level: the generated road carries on
        # under it (hidden there before: a triangle the coarser level or the
        # bend left out was a hole to look through), and shows where the level
        # has no road mesh
        road_seen = np.vstack([T_road_b.reshape(-1, 3), T_road_b.mean(1)]) if len(T_road_b) else np.empty((0, 3))
        if len(road_seen):  # (one point a 40 cm cell: the lowest)
            c_ = np.round(road_seen[:, :2] / 0.4).astype(np.int64)
            o_ = np.lexsort((road_seen[:, 2], c_[:, 1], c_[:, 0]))
            road_seen = road_seen[o_][np.r_[True, (np.diff(c_[o_], axis=0) != 0).any(1)]]
        synth_drawn_v: list = []  # per LOD: (road vertices, terrain vertices) as drawn
        for k_, st_ in enumerate(synth_strips):
            V_r, V_u = st_.road_v.copy(), st_.terrain_v.copy()
            hidden_: list = []  # (the road's, the terrain's)
            for V_, near_ in ((V_r, np.ones(len(V_r), bool)), (V_u, st_.terrain_vlat <= BEND_LAT_M + 2.0)):
                ov_ = surface_over(T_road_b, V_[near_])
                set_ = np.isfinite(ov_) & (ov_ < 20.0)
                V_[np.flatnonzero(near_)[set_], 2] += ov_[set_] - 0.3
                hid_ = np.zeros(len(V_), bool)  # (wholly under the real road: every triangle round it)
                hid_[np.flatnonzero(near_)[set_]] = True
                T_ = st_.road_t if V_ is V_r else st_.terrain_t
                hid_[T_[~hid_[T_].all(1)].ravel()] = False
                hidden_.append(hid_)
            # ...and between its own points too, 3 to 5 m apart: on a bank the real verge is hollower than that, and the
            # generated ground came through it, a net of dark triangles (Munster, 240 m, ACR DAILY 16 Dec 2026). Only
            # what is wholly hidden goes further down: its edge is where the ground beside it begins
            if len(road_seen):
                V_u = keep_under(V_u, st_.terrain_t, road_seen, 0.12, movable=hidden_[1])
                V_r = keep_under(V_r, st_.road_t, road_seen, 0.12, movable=hidden_[0])
            synth_drawn_v.append((V_r, V_u))
        # the outer edge of the real verge, where the ground beside it begins and its 3 to 5 m triangles still cross it:
        # what the ground comes through there isn't drawn (the ground is on top of it already). Never where the car drives
        if len(road_seen):
            ground0_ = Surface(synth_drawn_v[0][1][synth_strips[0].terrain_t])
            hw_tree = cKDTree(new_cl[:, :2])
            w4_ = np.array([[1, 1, 1], [4, 1, 1], [1, 4, 1], [1, 1, 4]], np.float64)
            w4_ /= w4_.sum(1, keepdims=True)
            for p_, (mpk, mi, nb) in list(bent_pay.items()):
                if "_Road_" not in p_:
                    continue
                m_ = re.search(r"Track(\d\d)(\d\d)_", p_)
                pv_ = tile_pv0[tile_key(0, (int(m_.group(1)), int(m_.group(2))))]

                def clear_(T_cm, pv_=pv_):
                    T_m = (T_cm + pv_) / 100
                    d_, _ = hw_tree.query(T_m.mean(1)[:, :2])
                    far_ = np.flatnonzero((d_ > 2.6) & (d_ < BEND_LAT_M + 3.0))
                    ok_ = np.ones(len(T_m), bool)
                    if len(far_):
                        through = np.zeros(len(far_), bool)
                        for w_ in w4_:
                            Q_ = np.einsum("k,tkj->tj", w_, T_m[far_])
                            z_ = ground0_.top(Q_)
                            through |= np.isfinite(z_) & (z_ > Q_[:, 2] - 0.02) & (z_ < Q_[:, 2] + 3.0)
                        ok_[far_[through]] = False
                    return ok_

                nb, _ = clip_mesh_payload(nb, clear_, whole=True)
                bent_pay[p_] = (mpk, mi, nb)
        st0_ = synth_strips[0]
        strip_tris = np.concatenate([synth_drawn_v[0][0][st0_.road_t], synth_drawn_v[0][1][st0_.terrain_t]])
        strip_pts = np.vstack([synth_drawn_v[0][0], synth_drawn_v[0][1], strip_tris.mean(1)])

        from .mesh_fill import ROAD_SLOT, find_slot, slot_names

        cands = []
        road_kind: dict = {}  # tile key -> its road's material slot: Gravel, Asphalt
        # every track tile of the host can be a template (each has its actor in
        # the level), not only those of the layout's pieces
        for key_ in sorted(tile_files):
            if key_ in synth_bend.get("keys", ()):
                continue
            ps_ = tile_files[key_]
            road_p = next((x for x in ps_ if "_Road_" in x), None)
            terr_p = next((x for x in ps_ if "_Terrain_" in x), None)
            if not road_p or not terr_p:
                continue
            caps_ = []
            for x in (road_p, terr_p):
                mpk_ = Package(fs.read(x))
                caps_.append(capacity(mpk_.export_bytes(mpk_.exports[mesh_export_index(mpk_)])))
            # (all its other meshes are emptied: one that can't be (Vargasen) would hang about)
            try:
                for x in ps_:
                    if x not in (road_p, terr_p):
                        mpk_ = Package(fs.read(x))
                        b_ = mpk_.export_bytes(mpk_.exports[mesh_export_index(mpk_)])
                        fill_payload_(b_, [None] * len(find_lods(b_)))
            except ValueError:
                continue
            if len(caps_[0]) < 3 or len(caps_[1]) < 3:
                continue
            mpk_ = Package(fs.read(road_p))
            b_ = mpk_.export_bytes(mpk_.exports[mesh_export_index(mpk_)])
            k_ = find_slot(b_, mpk_.names, ROAD_SLOT)
            road_kind[key_] = re.sub(r"_?\d+$", "", slot_names(b_, mpk_.names)[k_]) if k_ is not None else ""
            cands.append((key_, road_p, terr_p, caps_))
        # the biggest first, of the level's usual road (Elatia: gravel, a few tiles asphalt)
        usual_ = collections.Counter(road_kind.values()).most_common(1)[0][0] if road_kind else ""
        cands.sort(key=lambda c_: (road_kind[c_[0]] != usual_, -(c_[3][0][0][1] + c_[3][1][0][1])))
        plan_ = cut_plan(synth_strips, [(list(c_[3][0][:3]), list(c_[3][1][:3])) for c_ in cands])
        for (key_, road_p, terr_p, _caps), rr in zip(cands, plan_):
            if rr[1] > rr[0]:
                synth_fill[key_] = (road_p, terr_p, rr)
        # the ground around the strip, in the remaining templates' terrain
        # meshes (their road meshes emptied): a fine grid beside it, the
        # coarse one out to 2.5 km
        g_tiles = ground_tiles(new_cl, lambda xy: np.zeros(len(xy)))
        ctr_ = new_cl[:, :2].mean(0)
        order_ = sorted(range(len(g_tiles)), key=lambda i_: float(np.linalg.norm(g_tiles[i_][0][:, :2].mean(0) - ctr_)))
        free_ = [
            c_
            for c_ in cands
            if c_[0] not in synth_fill and c_[3][1][0][0] >= 70 * 70 and c_[3][1][0][1] >= 2 * 69 * 69
        ]
        # (the level's ends and the road's surroundings first: coarse tiles beyond them give way)
        room_ = max(len(free_) - min(len(g_tiles), max(len(free_) - 6, 0)), 0)
        caps_f = tuple(
            (min(c_[3][1][k_][0] for c_ in free_), min(c_[3][1][k_][1] for c_ in free_)) for k_ in range(3)
        ) if free_ else ()
        blocks_, sp_ = None, 0.0
        road_10 = resample(new_cl, 10.0)
        if cfg.synthetic_surroundings and room_:
            for sp_ in (8.0, 10.0, 12.0, 15.0, 20.0, 28.0):
                rings_ = [
                    stitched(road_10, G_, synth_drawn_v[k_][1], st_.terrain_t, st_.terrain_edge, sp_ * 2**k_,
                             under=(synth_drawn_v[k_][0], st_.road_t))
                    for k_, st_ in enumerate(synth_strips)
                ]
                blocks_ = parts_of(rings_, caps_f, room_)
                if blocks_ is not None:
                    break
        blocks_ = blocks_ or []
        near_tris = np.concatenate([strip_tris] + [b_[0][0][b_[0][1]] for b_ in blocks_])
        near_pts = np.vstack([strip_pts] + [b_[0][0] for b_ in blocks_])
        n_coarse = min(len(g_tiles), len(free_) - len(blocks_))
        c_final = coarse_tiles([g_tiles[i_] for i_ in order_[:n_coarse]], G_, near_tris, near_pts) if n_coarse > 0 else []
        for c_, what_ in zip(free_ if cfg.synthetic_surroundings else [], list(blocks_) + c_final):
            synth_ground[c_[0]] = (c_[1], c_[2], what_)
        under_all = near_pts
        rep.checks.append(
            f"synthetic ground: visible mesh in {len(synth_fill)} of the host's track tiles "
            f"(of {len(cands)} usable as templates); surrounding ground: {len(blocks_)} blocks joined to the road's ({sp_:.0f} m) and "
            f"{len(c_final)} of {len(g_tiles)} coarse ones of {29 * 70 / 1000:.1f} km (templates "
            + " ".join("%02d%02d" % split_tile_key(k_)[1] for k_ in list(synth_fill) + list(synth_ground))
            + f"); the level's own ground read from {orig_.n_tiles} track tiles and {len(tile_src)} backdrop tiles"
        )
        drawn_ = Drawn([T_road_b, near_tris] + [V_[T_] for V_, T_, _uv in c_final], G_)
        synth_z_[0], synth_z_[1], synth_z_[2] = drawn_, orig_, real_w
        if "map" in synth_bend:
            synth_bend["z"] = drawn_
        if cfg.synthetic_range:  # tree spots, on the ground drawn
            from .scatter import poisson_disk

            a_s, b_s = cfg.synthetic_range
            mid_ = new_cl[(new_s >= a_s) & (new_s <= b_s)]
            lo_, hi_ = mid_[:, :2].min(0) - 70.0, mid_[:, :2].max(0) + 70.0
            rng_ = np.random.default_rng(int(cfg.synthetic_range[1]) % 9973)
            Q = poisson_disk(6.0 / float(max(hi_ - lo_)), rng_)
            Q = lo_ + Q * float(max(hi_ - lo_))
            d_all, _ = cKDTree(resample(new_cl, 2.0)[:, :2]).query(Q)
            d_mid, _ = cKDTree(mid_[:, :2]).query(Q)
            ok_ = (d_all >= 7.0) & (d_mid <= 60.0) & (d_mid <= d_all + 1.0)
            ok_ &= rng_.random(len(Q)) < np.clip((d_all - 7.0) / 25.0, 0.15, 1.0)  # sparser near the road
            ok_ &= real_w(Q) <= 0.5  # (not where the piece's own trees and houses stand)
            Q = Q[ok_]
            n_near = len(Q)
            # ...and a forest over the generated surroundings (out to
            # SYNTH_FOREST_M from the whole route, beyond the spots above),
            # filled in a random order with what trees are left: bare, the
            # surrounding ground showed past where grass is drawn as grey
            # hillsides standing up against the sky (ACR DAILY 12 Dec 2026:
            # Hafren South, a grey wall at the end of the first straight)
            all_ = resample(new_cl, 10.0)
            lo2, hi2 = all_[:, :2].min(0) - SYNTH_FOREST_M, all_[:, :2].max(0) + SYNTH_FOREST_M
            span2 = float(max(hi2 - lo2))
            Q2 = poisson_disk(SYNTH_FOREST_GAP_M / span2, rng_)
            Q2 = lo2 + Q2 * span2
            d2_all, _ = cKDTree(all_[:, :2]).query(Q2)
            d2_mid, _ = cKDTree(mid_[:, :2]).query(Q2)
            ok2_ = (d2_all <= SYNTH_FOREST_M) & (d2_all >= 25.0) & ~((d2_mid <= 60.0) & (d2_mid <= d2_all + 1.0))
            ok2_ &= rng_.random(len(Q2)) < np.clip((d2_all - 25.0) / 50.0, 0.3, 1.0)  # thinner by the road
            ok2_ &= real_w(Q2) <= 0.5  # not on a kept piece's own ground (its forest, houses and props)
            Q2 = Q2[ok2_]
            Q2 = Q2[rng_.permutation(len(Q2))]
            Q = np.vstack([Q, Q2])
            synth_slots = {
                "P": np.c_[Q, drawn_(Q) - 0.1], "yaw": rng_.uniform(-np.pi, np.pi, len(Q)), "next": 0,
            }
            rep.checks.append(
                f"synthetic ground: {n_near} tree spots along the generated stretch, {len(Q2)} over the "
                f"surroundings (out to {SYNTH_FOREST_M:.0f} m)"
            )
    route_pts_new = resample(new_cl, 10.0)
    route_tree_new = cKDTree(route_pts_new[:, :2])  # scenery near the new road
    route_z_max = float(new_cl[:, 2].max())
    scenery_log: list = []  # giant scenery left in place or parked (report)
    PARK_M = 5000.0  # copies: actors no piece of their layer wants go this far underground
    # what became of each actor's visuals, for its baked collision (which names
    # the actor): (layer, actor) -> ("move", rotation (3,3), old pivot m, new
    # pivot m) | ("stay",) left where it is | ("drop",) parked, hidden or left
    # behind; (source level, actor) of every prop recorded; giant meshes split
    # over the pieces (their collision is split with the same rule); foliage
    # actors (layer, actor) -> instances moved or hidden
    vis = ActorVisuals()
    post_cams: dict = {"at": None, "others": []}  # (a generated stage's post-race cameras)

    # a prop goes with the piece its pivot is nearest to, whole: a long wall beside the source road stood across the new
    # one behind a join (Bollene, seed 420488: 60 cm of rock over the whole road at 1083 m, nobody finished event 405's
    # SS7, ACR DAILY issue #127). One that stands on the new road, and didn't on its own, is left out.
    prop_col: dict = {}
    if cfg.props_off_road:
        for s_, m in src_meshes:
            if len(m.indices) >= 3 and not re.search(rb"Track\d{4}|Terrain\d{4}|OriginQuad", m.soft_sub):
                prop_col.setdefault((s_, _actor_of_soft(m.soft_sub)), []).append(m)
        road_new = resample(new_cl, 0.5)
        road_old = resample(src.points, 0.5)
        road_new_tree, road_old_tree = cKDTree(road_new[:, :2]), cKDTree(road_old[:, :2])
        drive_half = max(1.5, ROAD_HALF - 1.5)  # (half a metre in from the road's edge)

    def across_road(actor: str, src_: int, rec: tuple) -> bool:
        for m in prop_col.get((src_, actor), ()):
            U = m.vertices[:, [0, 2, 1]]
            if standing_on_road(ActorVisuals.apply(U, rec), m.indices, road_new_tree, road_new, drive_half) > 0 and not (
                standing_on_road(U, m.indices, road_old_tree, road_old, drive_half + 0.5) > 0
            ):
                return True
        return False

    def process(path, pk, layer, payl):
        """Move the actors of one package for the pieces of one layer (layer 0:
        the original package; k > 0: a copy of a cell for the k-th use of its
        tiles; there, anything unused is parked underground and gameplay-only
        actors stay in layer 0). Returns the number of moved actors/trees."""
        n_moved = 0
        touched: set = set()
        ex = pk.exports
        route = ws.route_cells.get(path)
        # foliage left out ("hide"): zero-scaled; unmoved it would float at the
        # original location in the void left by the moved tiles
        for i, e in enumerate(ex):
            own = ex[e.outer].name if 0 <= e.outer < len(ex) else ""
            mode = _foliage_mode(cfg, own, e.name)
            if mode == "hide":
                nb, nh = hide_instances(pk.export_bytes(e))
                if nh:
                    payl[i] = nb
                    vis.foliage(pkg_src[path], layer, own, False)
                    if layer == 0:
                        rep.moved["foliage instances left out"] += nh
        comps = [c for c in decode_components(pk, rules) if c.root and c.loc is not None]
        pcg_roots: dict[int, np.ndarray] = {}
        pcg_root_comp: dict[int, int] = {}  # foliage owner actor -> its root component export
        giant = _giant_mesh_components(fs, pk, cfg.giant_mesh_m)
        # long meshes (rockfaces 200 m long; main level and cells): split over pieces
        long_ = (
            {k: v for k, v in _giant_mesh_components(fs, pk, cfg.split_mesh_m).items() if k not in giant}
            if cfg.split_mesh_m > 0 and (not layer or (cfg.collision_follows_actors and not pkg_src[path]))
            else {}
        )

        # big props (rockfaces, embankments, walls) are ground too, for the coverage check
        cov_big = _giant_mesh_components(fs, pk, 10.0)
        synth_big = _giant_mesh_components(fs, pk, 1.5, True) if synth_z_[0] is not None and not layer else {}
        # gantries over the road made of plain meshes (no gantry actor): they go with their line (gates.py)
        gantry_meshes = (
            {x: m for x, m in _giant_mesh_components(fs, pk, 3.0).items() if is_gantry(m.rsplit("/", 1)[-1])}
            if gate_s is not None
            else {}
        )
        imp_names_ = read_name_batch(pk.d, pk.imported_pkg_names_off)[0] if gate_s is not None else []

        src_ = pkg_src[path]

        def actor_of(c):
            return ex[c.owner].name if c.owner < len(ex) else ""

        def note(c, rec):
            """Record what became of a prop actor's visuals (not tiles or backdrop: own handling)."""
            a_ = actor_of(c)
            if a_ and not (tile_re.match(a_) or bd_key(a_)):
                vis.note(src_, layer, a_, rec)

        def put(c, loc, rot, kind=None):
            nonlocal n_moved
            payl[c.export] = patched_payload(pk, c, loc * 100, rot)
            touched.add(c.export)
            n_moved += 1
            note(c, ActorVisuals.moved(c.loc / 100, c.rot, loc, rot))
            if kind:
                rep.moved[kind if layer == 0 else f"{kind} (copies)"] += 1
                if c.export in cov_big and kind not in ("track tile", "backdrop terrain", "filler ground"):
                    sc_ = getattr(c, "scale", None)
                    cov_props.append(
                        (cov_big[c.export], np.asarray(loc, float).copy(), rot, np.ones(3) if sc_ is None else sc_)
                    )

        def park(c):
            """Underground, out of sight; its collision goes too."""
            put(c, c.loc / 100 - np.array([0, 0, PARK_M]), c.rot if c.rot is not None else np.zeros(3))
            note(c, ActorVisuals.DROP)

        for c in comps:
            own_ = ex[c.owner].name if c.owner < len(ex) else ""
            if cfg.tapes == "hide" and own_.startswith(("TapePoleActor", "BC_TapeHandleActor")):
                p_m = c.loc / 100
                payl[c.export] = patched_payload(
                    pk, c, (p_m - np.array([0, 0, PARK_M])) * 100, c.rot if c.rot is not None else np.zeros(3)
                )
                touched.add(c.export)
                note(c, ActorVisuals.DROP)
                if layer == 0:
                    rep.moved["tape poles hidden (with their tapes)"] += 1
                continue
            if layer and (c.export in giant or bd_key(own_) or c.rule.L == 26 or "PlayerStart" in own_):
                continue  # exists once (layer 0); parked below
            if c.export in giant and not (bd_key(own_) or tile_re.match(own_)):  # tiles: own handling
                # scenery stays, unless the route runs over it (e.g. the ground
                # of a start/finish area): then it moves like any prop
                P_ = _mesh_lod0_m(fs, giant[c.export])
                carries = False
                if P_ is not None:
                    S_ = c.scale if getattr(c, "scale", None) is not None else np.ones(3)
                    Wg = P_ * S_ + c.loc / 100  # rotation of such meshes is ~0
                    dg, ig = cKDTree(Wg[:, :2]).query(src.points[:, :2], distance_upper_bound=15.0)
                    ok_ = np.isfinite(dg)
                    carries = bool(ok_.any() and (np.abs(Wg[ig[ok_], 2] - src.points[ok_, 2]) < 3.0).sum() >= 5)
                if not carries:
                    # distant mountains stood on the original surroundings: their
                    # lowest edge hangs in the air where the new stage's ground is
                    # lower (Loutraki: a mountain 8 m from the new road, its bottom
                    # above the whole route, seen as a sheet in the sky); such
                    # scenery, and scenery reaching into the new stage, is parked
                    if (
                        P_ is not None
                        and not layer
                        and cfg.park_floating_scenery
                        and "servicepark" not in giant[c.export].lower()  # its own scene
                    ):
                        d_r, _ = route_tree_new.query(Wg[:, :2])
                        nm_ = giant[c.export].rsplit("/", 1)[-1]
                        # its lowest edge against the route nearest to that edge
                        # (Elatia: a mountain 1.8 km away whose bottom is below the
                        # route's highest point but 150 m above the road near it)
                        low = Wg[Wg[:, 2] <= Wg[:, 2].min() + 20.0]
                        _, i_low = route_tree_new.query(low[:, :2].mean(0))
                        z_near = float(route_pts_new[i_low, 2])
                        if (
                            Wg[:, 2].min() > route_z_max - 10.0
                            or Wg[:, 2].min() > z_near + 40.0
                            or d_r.min() < 500.0
                            or cfg.synthetic_ground  # the generated ground replaces the surroundings
                        ):
                            park(c)
                            rep.moved["giant scenery parked (would float or cut through)"] += 1
                            scenery_log.append(f"{nm_} parked (bottom {Wg[:, 2].min():.0f} m, {d_r.min():.0f} m away)")
                            continue
                        scenery_log.append(f"{nm_} kept (bottom {Wg[:, 2].min():.0f} m, {d_r.min():.0f} m away)")
                    rep.moved["giant scenery mesh left in place"] += 1
                    note(c, ActorVisuals.STAY)  # its collision stays with it, not beside the new road
                    continue
                if not layer:
                    # several pieces may use parts of it (Monte Carlo rockfaces
                    # carrying the ground beside the road at a village): one
                    # clipped copy per piece, like its collision (split per
                    # triangle); moved whole with one piece, the others' part
                    # was missing (the filler showed through beside the road)
                    giant_split.append((path, c, giant[c.export]))
                    park(c)
                    vis.split.add((src_, actor_of(c)))
                    continue
                rep.checks.append(f"giant mesh {giant[c.export].rsplit('/', 1)[-1]} carries the route: moved")
            if c.export in long_ and not (bd_key(own_) or tile_re.match(own_)):
                if not layer:
                    giant_split.append((path, c, long_[c.export]))
                    vis.split.add((src_, actor_of(c)))
                # copies of the host's cells: the clipped clones of the
                # original (one per piece of every layer) show it; moved whole
                # as well, it stood twice, a whole rockface without collision
                park(c)
                continue
            owner = ex[c.owner].name if c.owner < len(ex) else ""
            p_m = c.loc / 100
            if c.rule.L == 26:  # runtime virtual texture volume
                cover = new_cl if fws is None else np.vstack([new_cl, fws.stage.points])  # test: unmoved foreign cells
                lo = np.r_[cover[:, :2].min(0) - 300, cover[:, 2].min() - 150]
                hi = np.r_[cover[:, :2].max(0) + 300, cover[:, 2].max() + 300]
                pl = patched_payload(pk, c, lo * 100, c.rot if c.rot is not None else np.zeros(3), (hi - lo) * 100)
                pl, dropped = _drop_streaming_mips(pl, pk.names)
                payl[c.export] = pl
                touched.add(c.export)
                rep.moved["RVT volume"] += 1
                rep.checks.append(
                    "RVT: "
                    + (
                        "baked streaming low mips disabled (rendered live from the moved geometry)"
                        if dropped
                        else "no streaming mips found"
                    )
                )
                continue
            m = tile_re.match(owner)
            if m:
                key = tile_key(pkg_src[path], (int(m.group(1)), int(m.group(2))))
                tile_pivot[key] = c.loc.copy()
                if cfg.synthetic_ground:  # templates at the origin (mesh = world), the rest underground
                    if layer == 0 and key in synth_bend.get("keys", ()):
                        continue  # bent in place (its meshes)
                    if layer == 0 and (key in synth_fill or key in synth_ground):
                        put(c, np.zeros(3), np.zeros(3), "synthetic ground tile")
                    else:
                        put(c, c.loc / 100 - np.array([0, 0, PARK_M]), c.rot if c.rot is not None else np.zeros(3))
                    continue
                if (layer, key) in tile_pieces:
                    loc, rot = rigid_raw(tile_pieces[(layer, key)], p_m, c.rot)
                    put(c, loc, rot, "track tile")
                continue
            if bd_key(owner):
                bd_pivot[bd_key(owner)] = c.loc.copy()
                plan = filler_plan.get(bd_key(owner)) if cfg.filler else None
                if isinstance(plan, np.ndarray):
                    loc = p_m + np.r_[plan, 0.0]
                    put(c, loc, c.rot if c.rot is not None else np.zeros(3), "filler ground")
                elif isinstance(plan, str):
                    pass  # spare tile: its mesh is hidden below
                elif bd_piece is not None:
                    loc, rot = rigid_raw(bd_piece, p_m, c.rot)
                    put(c, loc, rot, "backdrop terrain")
                continue
            if c.root and owner.startswith(FOLIAGE_OWNERS):
                pcg_roots[c.owner] = c.loc.copy()
                pcg_root_comp[c.owner] = c.export
            if owner.startswith(SKIP_OWNERS) or any(w in owner for w in SKIP_WORDS):
                continue
            kind = owner.split("_UAID")[0].rstrip("0123456789_")
            if gate_s is not None:  # (a gantry blueprint under a mesh actor's name: gates.kind_with_class)
                kind = kind_with_class(kind, pk, c.owner, imp_names_)
            if kind in cfg.debug_skip_kinds:
                continue
            # left where it is (no piece wants it: in the emptied original
            # place, or a variant's cut cell): no collision beside the new road.
            # Moving it below replaces this.
            note(c, ActorVisuals.DROP)
            if "PlayerStart" in owner:
                # where the car is spawned (sits behind the start line, often
                # far from the route spline): always with the opening piece
                loc, rot = rigid(0, p_m, c.rot)
                if cfg.debug_spawn_s is not None:  # test builds: spawn anywhere on the route
                    j = min(int(np.searchsorted(new_s, cfg.debug_spawn_s)), len(new_cl) - 1)
                    loc = new_cl[j] + np.array([0, 0, 1.0])
                    rot = np.array([0.0, np.degrees(new_head[j]), 0.0])
                    rep.checks.append(f"DEBUG: car spawns at {cfg.debug_spawn_s:.0f} m on the new route")
                put(c, loc, rot, kind)
                continue
            k, d, s, idx = (v[0] for v in assign(p_m[None], layer=layer))
            if kind == "BC_PostRaceCamera_C" and gate_s is not None and layer == 0 and synth_z_[0] is not None:
                # a level may have one for each of its variants' ends, in no
                # variant's cells (Hafren North: four): the game took one left
                # in the emptied original place for the results, trees in an
                # empty sky (ACR DAILY 16 Dec 2026). All of them where the
                # forward one goes
                s_c = gate_s(float(source_station[idx]), kind) if d <= 15.0 else None
                if s_c is None:
                    post_cams["others"].append((path, c))
                else:
                    post_cams["at"] = at_station(p_m, c.rot, idx, s_c)
                    put(c, *post_cams["at"], kind)
                    rep.relocated.append((f"line:{kind}", round(float(source_station[idx])), round(s_c)))
                continue
            if route == "cut":
                continue
            if route:
                # start/finish areas travel with the first/last piece; intermediate
                # splits are re-spaced along the new route so they stay in order
                if kind.startswith("RaceSector") and k not in (0, len(pieces) - 1):
                    k = -1
                if cfg.debug_spawn_s is not None and route == "fwd" and "StartTargetPoint" in kind:
                    j = min(int(np.searchsorted(new_s, cfg.debug_spawn_s)), len(new_cl) - 1)
                    put(c, new_cl[j] + np.array([0, 0, 0.5]), np.array([0.0, np.degrees(new_head[j]), 0.0]))
                    rep.checks.append(f"DEBUG: start target point at {cfg.debug_spawn_s:.0f} m")
                    continue
                s_g = None
                if gate_s is not None and route == "fwd" and d <= 15.0 and (kind in GATE_KINDS_ or kind in STOP_KINDS_ or is_gantry(kind)):
                    s_g = gate_s(float(source_station[idx]), kind)
                if s_g is not None:  # (the forward route's own lines, as the variants' below: gates.py)
                    loc, rot = at_station(p_m, c.rot, idx, s_g)
                    put(c, loc, rot, kind)
                    rep.relocated.append((f"line:{kind}", round(float(source_station[idx])), round(s_g)))
                elif k >= 0 and d < 150:
                    loc, rot = rigid(k, p_m, c.rot)
                    if synth_z_[0] is not None and kind.startswith("BC_") and not (
                        kind in GATE_KINDS_ or kind in STOP_KINDS_ or is_gantry(kind)
                    ):
                        loc[2] = synth_reground(p_m[None], loc[None])[0]
                    put(c, loc, rot, kind)
                else:
                    loc, rot, s_new = along(p_m, c.rot, idx)
                    rep.relocated.append((f"{route}:{kind}", round(s), round(s_new)))
                    put(c, loc, rot)
                continue
            if gate_s is not None and d <= 15.0 and c.export in gantry_meshes:
                kind = "StaticMeshActor (Gantry)"  # (Munster's and Bollene's: two SM_RallyGantryHalf7m)
            if gate_s is not None and d <= 15.0 and (kind in GATE_KINDS_ or kind in STOP_KINDS_ or is_gantry(kind)):
                s_new = gate_s(float(source_station[idx]), kind)
                if s_new is not None:  # a start / finish group a piece does not hold: onto it, in order (gates.py)
                    loc, rot = at_station(p_m, c.rot, idx, s_new)
                    put(c, loc, rot, kind)
                    rep.relocated.append((f"line:{kind}", round(float(source_station[idx])), round(s_new)))
                    continue
            if k >= 0 and lat_ok(s, d, cfg.prop_lateral) and owns(k, p_m[None])[0]:
                loc, rot = rigid(k, p_m, c.rot)
                loc[2] += seam_dz(k, loc[None])[0]
                if layer == 0 and synth_z_[0] is not None:
                    if BANK_RE.search(owner) or BANK_RE.search(synth_big.get(c.export, "").rsplit("/", 1)[-1]):
                        park(c)  # (the generated ground has its shape: both drawn, rock and grass came through each other)
                        continue
                    loc[2] = synth_reground(p_m[None], loc[None])[0]
                    if c.export in synth_big and synth_unfit(synth_big[c.export], c, loc, rot):
                        park(c)  # (a join: its ground is another shape there, a shed with a corner 4 m up)
                        rep.moved["props left out (their ground is not there)"] += 1
                        continue
                if synth_mid_tree is not None and synth_mid_tree.query(loc[:2])[0] < 12.0:
                    # a start/finish piece's prop reaching onto the generated road
                    # (Bollene: a house of the start village stood on it)
                    park(c)
                    continue
                if stop_zone is not None and k == len(pieces) - 1:
                    from .gates import stop_clear_lateral

                    lat = stop_clear_lateral(kind)
                    if lat is not None:
                        d_, i_ = stop_zone[0].query(loc[:2])
                        if d_ < lat and stop_zone[1] <= new_s[min(int(i_), len(new_s) - 1)] <= stop_zone[2]:
                            park(c)  # (gates.py: the stop control's cars and marshals, off the moved finish)
                            stop_zone[3][0 if lat > 8 else 1] += 1
                            continue
                if prop_col and across_road(owner, src_, ActorVisuals.moved(p_m, c.rot, loc, rot)):
                    # a long one keeps what is beside its own road: cut up over the pieces as the rockfaces are
                    cut = not layer and c.export in cov_big
                    if cut:
                        giant_split.append((path, c, cov_big[c.export]))
                    park(c)
                    if cut:
                        vis.split.add((src_, owner))
                    rep.moved["props left out or cut (they stood on the new road)"] += 1
                    rep.checks.append(f"prop on the new road, {'only what is beside its own road kept' if cut else 'left out'}: {owner[:60]}")
                    continue
                put(c, loc, rot, kind)

        # PCG forest (HISM trees on PCGPartitionActors, positions relative to the
        # actor root): each tree moves with the piece owning its spot, if that
        # piece's terrain is under it; the rest are hidden. The distant HLOD
        # trees (HLODTrees actors in the main level) are the same trees: root at
        # the origin (stored as default, so not decoded), world positions
        if True:
            for i, e in enumerate(ex):
                own_name = ex[e.outer].name if 0 <= e.outer < len(ex) else ""
                root = pcg_roots.get(e.outer)
                if root is None and own_name.startswith(ROOTLESS_TREES):
                    root = np.zeros(3)
                if root is None or _foliage_mode(cfg, own_name, e.name) != "move":
                    continue
                label = next((v for k, v in TREE_LABELS.items() if own_name.startswith(k)), None)
                # coverage check: real trees only (not distant stand-ins or ridge treelines)
                cov_tree_on[0] = label is None and not own_name.startswith(("PCGGrass", "InstancedFoliage"))
                try:
                    nb, st = move_hism(
                        pk.export_bytes(e),
                        root,
                        lambda W, source_yaw, layer=layer, own_name=own_name: place_trees(
                            W, source_yaw, layer, plant=own_name.startswith(PCG_FOREST)
                        ),
                    )
                except Exception as ex_:  # layout not understood: hide instead
                    nb, _ = hide_instances(pk.export_bytes(e))
                    rep.checks.append(f"forest {e.name}: hidden ({ex_})")
                    vis.foliage(src_, layer, own_name, False)
                    st = {"n": 0}
                if st.get("n"):
                    vis.foliage(src_, layer, own_name, True)
                    payl[i] = nb
                    n_moved += st["kept"]
                    if st["kept"] and e.outer in pcg_root_comp:
                        # instances are relative to the owner's root: in a copy
                        # it must stay where it is, not be parked with the unused
                        touched.add(pcg_root_comp[e.outer])
                    if label:
                        rep.moved[label] += st["kept"]
                        rep.moved[f"{label} hidden"] += st["n"] - st["kept"]
                    else:
                        rep.moved["forest trees" if layer == 0 else "forest trees (copies)"] += st["kept"]
                        if layer == 0:
                            rep.moved["forest trees hidden"] += st["n"] - st["kept"]
                    if st.get("boxes", 0) == 0:
                        forest_nobox[0] += 1
        if layer:
            # a copy: whatever its layer does not use is a duplicate of an
            # original actor; park it underground instead of leaving it twice
            for c in comps:
                if c.export not in touched and c.rule.L != 26:
                    p_m = c.loc / 100
                    payl[c.export] = patched_payload(
                        pk, c, (p_m - np.array([0, 0, PARK_M])) * 100, c.rot if c.rot is not None else np.zeros(3)
                    )
        return n_moved

    for k_pkg, path in enumerate(pk_paths):  # the host's own cells (layer 0)
        span(0.12, 0.45, k_pkg, len(pk_paths), "moving actors and foliage")
        process(path, pkgs[path], 0, payloads[path])
    if post_cams["at"] is not None:
        for p_, c_ in post_cams["others"]:
            payloads[p_][c_.export] = patched_payload(pkgs[p_], c_, post_cams["at"][0] * 100, post_cams["at"][1])
        if post_cams["others"]:
            rep.checks.append(f"stop control: {len(post_cams['others'])} more post-race cameras brought to it")
    if scenery_log:
        rep.checks.append(f"scenery: route up to {route_z_max:.0f} m; " + "; ".join(scenery_log))
    # repeated tiles: every cell with something for a layer-k piece gets a copy
    # (not the main level, not the route/gameplay cells: those exist once)
    dup_payloads: dict[tuple, dict] = {}  # (cell path, layer) -> payloads
    dup_cells_ = [p for p in ws.cells if p not in ws.route_cells]
    for lay in range(1, n_layers):
        # a layer's cells: copies of the host's, or (mixing) another level's
        cells_ = dup_cells_ if lsrc(lay) == 0 else foreign_cells[lsrc(lay)]
        for k_pkg, path in enumerate(cells_):
            span(
                0.45,
                0.55,
                (lay - 1) * len(cells_) + k_pkg,
                (n_layers - 1) * len(cells_),
                "copying cells for repeated tiles" if lsrc(lay) == 0 else "taking over the other level's cells",
            )
            payl: dict = {}
            if process(path, pkgs[path], lay, payl):
                dup_payloads[(path, lay)] = payl
    if n_layers > 1:
        rep.checks.append(
            f"repeated tiles: {n_layers - 1} extra layer(s), {len(dup_payloads)} cell copies "
            f"({sum(1 for pc in pieces if pc.layer)} of {len(pieces)} pieces repeat tiles)"
        )

    if gate_s is not None:
        g_ = [(a, b) for k_, a, b in rep.relocated if k_.startswith("line:") and "Gantry" in k_]
        rep.checks.append(f"start/finish lines: {len(g_)} gantries moved with them " + str(g_[:8]))
    if stop_zone is not None:
        rep.checks.append(
            f"stop control: {stop_zone[3][0]} vehicles and {stop_zone[3][1]} crowds near the road taken off "
            f"({stop_zone[1]:.0f}-{stop_zone[2]:.0f} m, the moved finish at {fin_new:.0f} m)"
        )
    if "move" in (cfg.forest, cfg.grass, cfg.foliage_tool):
        rep.checks.append(
            f"forest: {rep.moved['forest trees']} trees moved, {rep.moved['forest trees hidden']} "
            f"hidden; {forest_nobox[0]} components without cached bounds found"
        )

    # ---- route splines (per variant direction)
    ctrl = resample(new_cl, cfg.ctrl_spacing)
    w_ctrl = np.interp(arclength(ctrl), new_s, layout.widths)
    for path, kind in ws.route_cells.items():
        if kind == "cut":
            continue
        pk = pkgs[path]
        C, Wd = (ctrl, w_ctrl) if kind == "fwd" else (ctrl[::-1].copy(), w_ctrl[::-1].copy())
        t = np.gradient(C[:, :2], axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        n_left = np.c_[t[:, 1], -t[:, 0]]
        _, sc_P, _, _ = read_spline_points(pk, "CenterSpline")
        _, co_P, _, _ = read_spline_points(pk, "ContourSpline")
        dc, _ = cKDTree(sc_P[:, :2]).query(co_P[:, :2])
        margin = max(1.0, float(np.median(dc) / 100 - np.median(src.width) / 2))
        left = np.c_[C[:, :2] + n_left * (Wd / 2)[:, None], C[:, 2]]
        right = np.c_[C[:, :2] - n_left * (Wd / 2)[:, None], C[:, 2]]
        cleft = np.c_[C[:, :2] + n_left * (Wd / 2 + margin)[:, None], C[:, 2]]
        cright = np.c_[C[:, :2] - n_left * (Wd / 2 + margin)[:, None], C[:, 2]]
        pts = {
            "CenterSpline": C,
            "IdealSpline": C,
            "LeftBorderSpline": left,
            "RightBorderSpline": right,
            "ContourSpline": np.vstack([cleft, cright[::-1], cleft[:1]]),
        }
        for name in SPLINES:
            i = next((i for i, e in enumerate(pk.exports) if e.name == name), None)
            if i is not None:
                payloads[path][i] = W.spline_payload(pk, name, pts[name] * 100)

    # ---- keep every cell loaded
    main = pkgs[ws.main]
    hi_ = next(i for i, e in enumerate(main.exports) if e.name.startswith("WorldPartitionRuntimeSpatialHash"))
    e = main.exports[hi_]
    b = bytearray(payloads[ws.main].get(hi_, main.export_bytes(e)))
    # grid settings: i32 CellSize (cm) then f32 LoadingRange (cm). Their offset
    # varies (some levels store a grid origin vector in front), so find the
    # first plausible pair after the property header.
    k_cell = next(
        (
            k
            for k in range(2, min(len(b) - 8, 256))
            if 1000 <= struct.unpack_from("<i", b, k)[0] <= 10_000_000
            and struct.unpack_from("<i", b, k)[0] % 100 == 0
            and 1000.0 <= struct.unpack_from("<f", b, k + 4)[0] <= 10_000_000.0
        ),
        None,
    )
    if k_cell is None:
        raise ValueError("streaming grid settings not found in the spatial hash")
    cell_size, rng = struct.unpack_from("<if", b, k_cell)
    struct.pack_into("<f", b, k_cell + 4, cfg.loading_range_cm)
    payloads[ws.main][hi_] = bytes(b)
    if cfg.hlod_visuals:
        # track tiles do not render once moved; keep their cells unloaded so the
        # (moved) HLOD track meshes in the main level are what is drawn
        tile_cell_names = {
            p.rsplit("/", 1)[-1][:-5]
            for p, pk in pkgs.items()
            if p != ws.main and any(tile_re.match(e.name) for e in pk.exports)
        }
        refs = {i + 1 for i, e in enumerate(main.exports) if e.name in tile_cell_names}
        nb2, ndrop = drop_cells(payloads[ws.main][hi_], refs)
        payloads[ws.main][hi_] = nb2
        rep.checks.append(f"streaming: {ndrop} track-tile cells never load (HLOD visuals)")
    if cfg.all_cells_loaded:
        # experimental: register every cell in the top-level cell and widen its
        # record. NOTE: this hides the HLODs, which are the visible track in ACR.
        nb, hst = all_cells_in_top_level(bytes(b))
        payloads[ws.main][hi_] = nb
        for i, e in enumerate(main.exports):
            if e.name.startswith("WorldPartitionRuntimeCellDataSpatialHash"):
                nbp = widen_cell_data(main.export_bytes(e), hst["level"])
                if nbp is not None:
                    payloads[ws.main][i] = nbp
        rep.checks.append(f"streaming: all {hst['cells']} cells in grid level {hst['level']}, records widened")

    # ---- HLOD track meshes: the visible road/terrain in ACR. World-space
    # meshes (one per track tile) in the main level; move + clip them in place.
    moved_hlod = 0
    for i, e in enumerate(main.exports):
        if not e.name.startswith("StaticMesh_"):
            continue
        mb = main.export_bytes(e)
        wb = mesh_world_bounds(mb)
        if wb is None:
            continue
        lo, hi = wb
        if np.any((hi - lo)[:2] > grid.cell * 100 * 1.2):
            continue
        key = tuple(grid.of(((lo + hi) / 2 / 100)[None, :2])[0])
        if cfg.hlod_hide:
            # every cell stays loaded, so the full-detail geometry is always drawn;
            # the HLOD proxies (clipped to the corridor) only showed up as slabs
            # floating in the distance. Empty them (same size, all triangles degenerate).
            try:
                nbm, _ = clip_mesh_payload(mb, lambda cen: np.zeros(len(cen), bool))
            except ValueError:
                continue
            payloads[ws.main][i] = nbm
            moved_hlod += 1
            continue
        if key not in tile_piece:
            continue
        j = tile_piece[key]
        pc = pieces[j]

        def keep(cen_cm, pc=pc, j=j):
            d, idx = assign.tree.query(cen_cm[:, :2] / 100)
            s = source_station[idx]
            return in_stretch(j, s) & lat_ok(s, d, cfg.terrain_clip) & owns(j, cen_cm / 100)

        nbm, hs = transform_mesh(mb, pc.R, pc.t * 100, None if cfg.debug_no_clip else keep)
        payloads[ws.main][i] = nbm
        moved_hlod += 1
    rep.moved["HLOD mesh " + ("hidden" if cfg.hlod_hide else "moved")] += moved_hlod
    rep.checks.append(
        f"streaming grid: cell {cell_size / 100:.0f} m, loading range {rng / 100:.0f} m -> "
        f"{cfg.loading_range_cm / 100:.0f} m"
    )

    new_pkgs: dict[str, bytes] = {p: rewrite_package(pkgs[p], pl) for p, pl in payloads.items() if pl}
    dup_pkgs: dict[tuple, bytes] = {key: rewrite_package(pkgs[key[0]], pl) for key, pl in dup_payloads.items()}

    # ---- clip the used tiles' meshes
    def keeper(pivot_cm, j, lim):
        pc = pieces[j]

        def keep(cen_cm):
            w = (cen_cm + pivot_cm) / 100
            d, idx = assign.query(w[:, :2], pc.src)
            s = source_station[idx]
            return in_stretch(j, s) & lat_ok(s, d, lim) & owns(j, w, terrain=True)

        return keep

    # visible detailed ground near the road (world m triangles) for the coverage check
    cov_tree = cKDTree(resample(new_cl, 2.0)[:, :2])
    cov_detail: list = []

    def collect_ground(nb_, to_world, near_m: float = 40.0):
        """LOD0 triangles of a finished mesh payload, in world metres, those near
        the road (hidden ones, collapsed by the clip, skipped)."""
        lod = find_lods(nb_)[0]
        Wv = to_world(np.frombuffer(nb_, "<f4", 3 * lod.n, lod.pos_off).reshape(-1, 3).astype(np.float64))
        for off_, cnt_, w_ in lod.index_bufs:
            tri_ = np.frombuffer(nb_, "<u4" if w_ == 4 else "<u2", cnt_ // w_, off_).reshape(-1, 3)
            tri_ = tri_[(tri_[:, 0] != tri_[:, 1]) & (tri_[:, 1] != tri_[:, 2]) & (tri_[:, 0] != tri_[:, 2])]
            if not len(tri_):
                continue
            T_ = Wv[tri_]
            cen_ = T_.mean(1)
            rad_ = np.linalg.norm(T_ - cen_[:, None], axis=2).max(1)
            d_, _ = cov_tree.query(cen_[:, :2], distance_upper_bound=near_m + 50.0)
            keep_ = d_ < near_m + rad_
            if keep_.any():
                cov_detail.append(T_[keep_])

    gen_dir = f"/{lvl}/GeneratedSplits/"
    seam_max = 0.0
    # every (layer, tile) gets its own clipped meshes: layer 0 in place, layer k
    # as copies (layer_assets; the cell copies are pointed at them)
    layer_assets: dict[tuple, bytes] = {}  # (layer, mesh path) -> package bytes
    clip_items = [] if (cfg.debug_no_clip or cfg.synthetic_ground) else sorted(tile_pieces.items())
    for k_clip, ((lay, key), j) in enumerate(clip_items):
        span(0.55, 0.75, k_clip, len(clip_items), "clipping and blending terrain")
        if key not in tile_pivot:
            rep.checks.append(f"tile {key} has no actor")
            continue
        k_src, (ty, tx) = split_tile_key(key)
        lvl_k = srcs[k_src].stage.name  # the tile's own level (mixing)
        gen_k = f"/{lvl_k}/GeneratedSplits/"
        stem = f"SM_{mprefix[k_src]}Track{ty:02d}{tx:02d}_"
        for p in sorted(
            x for x in fs.index if gen_k in x and x.rsplit("/", 1)[-1].startswith(stem) and x.endswith(".uasset")
        ):
            mpk = Package(fs.read(p))
            mi = mesh_export_index(mpk)
            lim = cfg.road_clip if "_Road_" in p else cfg.terrain_clip
            nb, st = clip_mesh_payload(mpk.export_bytes(mpk.exports[mi]), keeper(tile_pivot[key], j, lim))
            pc_, pv_ = pieces[j], tile_pivot[key]

            def local_fn(P, pc_=pc_, pv_=pv_, j=j):
                # mesh-local cm -> new world (rigid + join smoothing + seam height) -> mesh-local cm;
                # smoothing and seam height of the group member nearest each vertex
                Wn = ((P + pv_) / 100) @ pc_.R.T + pc_.t
                near = nearest_member(j, Wn)
                for k in np.unique(near):
                    m_ = near == k
                    if pieces[k].shears:
                        Wn[m_] = warp(int(k), Wn[m_])
                    Wn[m_, 2] += seam_dz(int(k), Wn[m_])
                return ((Wn - pc_.t) @ pc_.R) * 100 - pv_

            nb, mx = warp_payload(nb, local_fn)
            seam_max = max(seam_max, mx / 100)
            collect_ground(nb, lambda P, pc_=pc_, pv_=pv_: ((P + pv_) / 100) @ pc_.R.T + pc_.t)
            if lay == 0:
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
            else:
                layer_assets[(lay, p)] = rewrite_package(mpk, {mi: nb})
            rep.clipped.append(
                (p.rsplit("/", 1)[-1] + (f" (layer {lay})" if lay else ""), st["lods"], st["dropped"], st["tris"])
            )

    # ---- background meshes (satellite-map terrain around the original region,
    # world space): near the new stage they cut through or float above it
    if cfg.bg_clear > 0:
        cl_tree = cKDTree(new_cl[:, :2])
        bg_road = resample(new_cl, 4.0)
        n_bg = bg_lowered = 0
        for p in _background_meshes(fs, main, backdrop_too=not cfg.filler):
            places = _component_transforms_for_mesh(main, p)
            if not places:
                continue
            mpk = Package(fs.read(p))
            mi = mesh_export_index(mpk)
            mb = mpk.export_bytes(mpk.exports[mi])
            if "/MeshesTerrain/" in p and len(places) == 1:
                # backdrop terrain is the horizon: hiding it left holes of sky in
                # the distant hills (Munster); keep it and only push what lies over
                # the new road under it
                L, yaw, S = places[0]
                c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))

                def to_world(P, L=L, c=c, s=s, S=S):
                    Q = P * S
                    return (
                        np.c_[c * Q[:, 0] - s * Q[:, 1] + L[0], s * Q[:, 0] + c * Q[:, 1] + L[1], Q[:, 2] + L[2]] / 100
                    )

                try:
                    nb, n_low = lower_under(
                        mb, to_world, lambda zw, P, L=L, S=S: (zw * 100 - L[2]) / S[2], bg_road, cfg.filler_below
                    )
                except ValueError:
                    continue
                if n_low:
                    new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                    n_bg += 1
                    bg_lowered += n_low
                continue

            def far_everywhere(cen, places=places):
                keep = np.ones(len(cen), bool)
                for L, yaw, S in places:  # hidden if near the route in any placement
                    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
                    P = cen * S
                    w = np.c_[c * P[:, 0] - s * P[:, 1], s * P[:, 0] + c * P[:, 1]] + L[:2]
                    keep &= cl_tree.query(w / 100)[0] > cfg.bg_clear
                return keep

            try:
                nb, st = clip_mesh_payload(mb, far_everywhere)
            except ValueError:
                continue
            if st["dropped"]:
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                n_bg += 1
                rep.checks.append(
                    f"background {p.rsplit('/', 1)[-1]} ({len(places)} placed): "
                    f"{st['dropped']}/{st['tris']} triangles hidden"
                    + (f" (within {cfg.bg_clear:.0f} m)" if cfg.bg_clear != float("inf") else "")
                )
        if not n_bg:
            rep.checks.append("background: nothing near the new route")
        if bg_lowered:
            rep.checks.append(f"background terrain: {bg_lowered} corners lowered under the new road")

    if cfg.hide_unused_tiles and not cfg.debug_no_clip:
        n_un = 0
        for key in sorted(k for k in set(tile_pivot) - set(tile_piece) if split_tile_key(k)[0] == 0):  # the host's
            stem = f"SM_{mprefix[0]}Track{key[0]:02d}{key[1]:02d}_"
            for p in sorted(
                x for x in fs.index if gen_dir in x and x.rsplit("/", 1)[-1].startswith(stem) and x.endswith(".uasset")
            ):
                mpk = Package(fs.read(p))
                mi = mesh_export_index(mpk)
                try:
                    nb, _ = clip_mesh_payload(mpk.export_bytes(mpk.exports[mi]), lambda c: np.zeros(len(c), bool))
                except ValueError:
                    continue
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                n_un += 1
        rep.checks.append(f"unused tiles: {n_un} meshes hidden ({len(set(tile_pivot) - set(tile_piece))} tiles)")
    n_sh = sum(len(pc.shears) for pc in pieces) // 2
    rep.checks.append(
        f"seams: tile vertices moved up to {seam_max:.1f} m (height blending within "
        f"{cfg.seam_width:.0f} m of piece boundaries" + (f", {n_sh} join(s) smoothed)" if n_sh else ")")
    )

    def bd_keep_world(w_m):
        if cfg.debug_no_backdrop:
            return np.zeros(len(w_m), bool)
        pc = pieces[bd_piece]
        d, idx = assign.tree.query(w_m[:, :2])
        s = source_station[idx]
        return (
            unc_ext[idx] & (s >= pc.sa - 40) & (s <= pc.sb + 40) & lat_ok(s, d, cfg.terrain_clip) & owns(bd_piece, w_m)
        )

    progress(0.76, "shaping the ground")
    unc_s = s_all[unc_ext]

    def bd_weight(src_m):
        """1 where the backdrop *is* the stage (route stretches without track
        tiles, e.g. start areas): keep its exact heights there; fades to 0 (pure
        filler) within 60 m along the route."""
        if bd_piece is None or not len(unc_s):
            return np.zeros(len(src_m))
        d, idx = assign.tree.query(src_m[:, :2])
        s = source_station[idx]
        j = np.clip(np.searchsorted(unc_s, s), 1, len(unc_s) - 1)
        ds = np.minimum(np.abs(s - unc_s[j - 1]), np.abs(s - unc_s[j]))
        pc0 = pieces[bd_piece]
        w = np.clip(1.0 - ds / 60.0, 0.0, 1.0) * ((s >= pc0.sa - 40) & (s <= pc0.sb + 40))
        if w.any():
            w = w * owns(bd_piece, src_m)
        return w

    filler_h = None
    filler_vis = []
    filler_tris = []
    filler_tris3 = []  # the same triangles in 3D (world m): the filler surface over the road
    if cfg.filler:
        filler_h = _filler_height_field(
            surf,
            pieces,
            tree_new,
            tree_new_all,
            seam_dz,
            new_cl,
            [(m.vertices[:, [0, 2, 1]].astype(np.float64), m.soft_sub) for m in meshes if len(m.vertices)],
            bd_re_bytes=rb"Terrain\d{4}",
            bd_piece=bd_piece,
            bd_keep=bd_keep_world,
            bd_xform=(lambda U: U @ pieces[bd_piece].R.T + pieces[bd_piece].t) if bd_piece is not None else None,
            below=cfg.filler_below,
        )
        if cfg.synthetic_ground:
            # nothing of the original terrain's shape: the filler lies hidden
            # under the generated ground everywhere, only writing the ground
            # colours (runtime virtual texture); with the original's height
            # field it rose as brown slabs beside a generated middle stretch
            from .synth import ground_field

            synth_field_ = ground_field(new_cl)
            # well below (it only writes the colours): 1.5 m down, its coarse
            # faces came up through the strip in places
            filler_h = lambda xy: synth_field_(xy) - 4.0  # noqa: E731

        # the filler is coarse (triangles up to ~100 m): a triangle can span a
        # dip with its corners on both slopes and its face above the road
        # between them (seen as a smooth green hill over the road): such
        # triangles' corners are lowered under the road (dropping them left
        # gaps with sky behind)
        road_pts = resample(new_cl, 4.0)
        filler_up = 0
        n_bd_low = 0

        def _filler_lower(nb_, pv, sh):
            return lower_under(
                nb_,
                lambda P: (P + pv) / 100 + np.r_[sh, 0.0],
                lambda zw, P: zw * 100 - pv[2],
                road_pts,
                cfg.filler_below,
            )

        n_hid = 0
        for name, pivot in bd_pivot.items():
            p = next((x for x in fs.index if x.endswith(f"/{name}.uasset") and "/MeshesTerrain/" in x), None)
            if p is None:
                rep.checks.append(f"backdrop mesh for {name} not found")
                continue
            mpk = Package(fs.read(p))
            mi = mesh_export_index(mpk)
            plan = filler_plan.get(name)
            if isinstance(plan, str) and plan == "keep":  # far spare tile: original landscape, unchanged
                continue
            if isinstance(plan, str) and plan == "blend":  # nearer spare tile: towards the stage height

                def to_h_b(P, pv=pivot):
                    src = (P + pv) / 100
                    d_, _ = rq_tree.query(src[:, :2])
                    w_ = np.clip((d_ - 300.0) / max(cfg.filler_keep_far_m - 300.0, 1.0), 0.0, 1.0)
                    w_ = w_ * w_ * (3 - 2 * w_)  # smooth start and end
                    return (1.0 - w_) * (filler_h(src[:, :2]) * 100 - pv[2] - P[:, 2])

                nb, _ = displace_payload(mpk.export_bytes(mpk.exports[mi]), to_h_b)
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                continue
            if isinstance(plan, str):  # spare tile
                nb, _ = clip_mesh_payload(mpk.export_bytes(mpk.exports[mi]), lambda c: np.zeros(len(c), bool))
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                continue

            def to_h(P, pv=pivot, plan=plan):
                # laid-out tile: world = P + pivot + shift; rigid tile: world = R (P + pivot) + t
                src = (P + pv) / 100
                if isinstance(plan, np.ndarray):
                    return filler_h(src[:, :2] + plan) * 100 - pv[2] - P[:, 2]
                if bd_piece is not None:
                    pc0 = pieces[bd_piece]
                    xy = (src @ pc0.R.T + pc0.t)[:, :2]
                    dz = (filler_h(xy) - pc0.t[2]) * 100 - pv[2] - P[:, 2]
                    return (1.0 - bd_weight(src)) * dz  # start/finish areas keep their ground
                return np.zeros(len(P))

            if cfg.synthetic_ground:
                # nothing of the backdrop drawn: the generated ground takes its
                # heights (synthground.real_field). The tile that moves with the
                # start piece lay at the same height as the generated road
                # there, grass and road through each other (ACR DAILY 16 Dec
                # 2026: Hafren North, 0-171 m); laid out under the generated
                # stretch, a tile painted its own old spot's ground colours
                nb, _ = clip_mesh_payload(mpk.export_bytes(mpk.exports[mi]), lambda c: np.zeros(len(c), bool))
                new_pkgs[p] = rewrite_package(mpk, {mi: nb})
                n_hid += 1
                continue

            nb, mx = displace_payload(mpk.export_bytes(mpk.exports[mi]), to_h)
            nb_out = nb
            if isinstance(plan, np.ndarray):  # laid-out tile (a rigid one carries start-area road)
                nb, n_up = _filler_lower(nb, pivot, plan)
                filler_up += n_up
                nb_out = nb
            new_pkgs[p] = rewrite_package(mpk, {mi: nb_out})
            # visual check: final filler vertices (LOD0) in world space
            lod0 = find_lods(nb)[0]
            Pn = np.frombuffer(nb, "<f4", 3 * lod0.n, lod0.pos_off).reshape(-1, 3).astype(np.float64)
            srcn = (Pn + pivot) / 100
            if isinstance(plan, np.ndarray):
                Wn = srcn.copy()
                Wn[:, :2] += plan
            else:
                Wn = srcn @ pieces[bd_piece].R.T + pieces[bd_piece].t
            filler_vis.append(Wn)
            for off_, cnt_, w_ in lod0.index_bufs:  # every section's triangles
                tri_ = np.frombuffer(nb, "<u4" if w_ == 4 else "<u2", cnt_ // w_, off_).reshape(-1, 3)
                tri_ = tri_[(tri_[:, 0] != tri_[:, 1]) | (tri_[:, 1] != tri_[:, 2])]  # skip hidden ones
                if len(tri_):
                    filler_tris.append(Wn[tri_][:, :, :2])
                    filler_tris3.append(Wn[tri_])
        # extra tiles: a reshaped copy of the backdrop mesh each (own package),
        # shown by a clone of its actor in the main level
        if filler_clones:
            from .zen_clone import add_imports, clone_static_mesh_actors

            main0 = pkgs[ws.main]
            lvl_i = next(i for i, e in enumerate(main0.exports) if e.name == "PersistentLevel")
            by_tile = collections.defaultdict(list)
            for k_c, (name, sh) in enumerate(filler_clones, 1):
                p = next((x for x in fs.index if x.endswith(f"/{name}.uasset") and "/MeshesTerrain/" in x), None)
                if p is None or name not in bd_pivot:
                    continue
                pivot = bd_pivot[name]
                mpk = Package(fs.read(p))
                mi = mesh_export_index(mpk)

                def to_h_c(P, pv=pivot, plan=sh):  # as a laid-out tile: world = P + pivot + shift
                    return filler_h(((P + pv) / 100)[:, :2] + plan) * 100 - pv[2] - P[:, 2]

                nb, _ = displace_payload(mpk.export_bytes(mpk.exports[mi]), to_h_c)
                nb, n_up = _filler_lower(nb, pivot, sh)
                filler_up += n_up
                nb_out = nb
                if cfg.synthetic_ground:  # as the laid-out tiles above
                    nb_out, _ = clip_mesh_payload(nb, lambda c: np.zeros(len(c), bool))
                    n_hid += 1
                old_pkg = "/Game/" + p[len("acr/Content/") :].rsplit(".", 1)[0]
                new_pkg = f"/Game/Stagegen/{cfg.own_level}/F{k_c}/" + old_pkg[len("/Game/") :]
                data = rename_package(
                    rewrite_package(mpk, {mi: nb_out}), lambda s, o=old_pkg, n=new_pkg: n if s == o else s
                )
                filler_clone_pkgs.append(
                    (f"{p}#F{k_c}", p.replace("/Content/", f"/Content/Stagegen/{cfg.own_level}/F{k_c}/", 1), data, p)
                )
                by_tile[name].append((new_pkg, pivot + np.r_[sh * 100, 0.0]))
                lod0 = find_lods(nb)[0]  # coverage check: final vertices
                Wn = (np.frombuffer(nb, "<f4", 3 * lod0.n, lod0.pos_off).reshape(-1, 3) + pivot) / 100
                Wn[:, :2] += sh
                filler_vis.append(Wn)
                for off_, cnt_, w_ in lod0.index_bufs:
                    tri_ = np.frombuffer(nb, "<u4" if w_ == 4 else "<u2", cnt_ // w_, off_).reshape(-1, 3)
                    tri_ = tri_[(tri_[:, 0] != tri_[:, 1]) | (tri_[:, 1] != tri_[:, 2])]
                    if len(tri_):
                        filler_tris.append(Wn[tri_][:, :, :2])
                        filler_tris3.append(Wn[tri_])
            md = new_pkgs.get(ws.main) or fs.read(ws.main)
            for name, items in by_tile.items():
                act_i = next(i for i, e in enumerate(main0.exports) if e.name == bd_actor.get(name, name))
                comp_i = next(
                    i
                    for i, e in enumerate(main0.exports)
                    if e.outer == act_i and e.name.startswith("StaticMeshComponent")
                )
                md, imps = add_imports(md, [(pkg, name) for pkg, _ in items])
                md = clone_static_mesh_actors(
                    md,
                    lvl_i,
                    act_i,
                    comp_i,
                    [(imp, loc) for imp, (_, loc) in zip(imps, items)],
                    bd_pivot[name],
                    main0.export_bytes(main0.exports[act_i]),
                    main0.export_bytes(main0.exports[comp_i]),
                )
            new_pkgs[ws.main] = md
        rep.checks.append(
            f"filler ground: {len(bd_pivot)} tiles reshaped to the stage height field "
            f"({cfg.filler_below:.1f} m below the stage terrain)"
            + (f", {len(filler_clone_pkgs)} more as cloned actors" if filler_clone_pkgs else "")
            + (f"; {filler_up} corners lowered under the road" if filler_up else "")
            + (f"; {n_hid} hidden (the generated ground has their heights)" if n_hid else "")
            + (f"; the start piece's tile: {n_bd_low} corners lowered under the generated road" if n_bd_low else "")
        )
    street_tris: list = []  # the village streets shown on the route (world m)
    if giant_split:
        # giant meshes carrying the route (main level or cells): per piece a
        # clipped copy (same rule as their baked collision: nearest piece, prop
        # lateral limit, ownership), moved with that piece like a tile, shown
        # by a clone of the actor in the same package (the original is parked
        # underground)
        from .zen_clone import add_imports, clone_static_mesh_actors

        n_split = 0
        mds: dict = {}
        for path_g, c, mesh_game in giant_split:
            main0 = pkgs[path_g]
            lvl_i = next(i for i, e in enumerate(main0.exports) if e.name == "PersistentLevel")
            md = mds.get(path_g) or new_pkgs.get(path_g) or fs.read(path_g)
            p = "acr/Content/" + mesh_game[len("/Game/") :] + ".uasset"
            if p not in fs.index:
                vis.split.discard((pkg_src[path_g], main0.exports[c.owner].name))
                continue
            mpk = Package(fs.read(p))
            mi = mesh_export_index(mpk)
            mb = mpk.export_bytes(mpk.exports[mi])
            L_ = c.loc.astype(np.float64)
            S_ = np.asarray(getattr(c, "scale", None) if getattr(c, "scale", None) is not None else np.ones(3), float)
            M_ = _ue_rot(c.rot)  # rockfaces are often turned
            items = []
            for j in range(len(pieces)):
                pc_ = pieces[j]

                def keep_j(cen_cm, j=j, lay=pc_.layer):
                    w = ((cen_cm * S_) @ M_ + L_) / 100
                    k, d, s, _ = assign(w, layer=lay)
                    ok = (k == j) & lat_ok(s, d, cfg.prop_lateral)
                    if ok.any():
                        ok[ok] = owns(j, w[ok])
                    return ok

                nb, st = clip_mesh_payload(mb, keep_j)
                if st["dropped"] >= st["tris"]:
                    continue

                def local_fn(P, pc_=pc_, j=j):
                    Wn = (((P * S_) @ M_ + L_) / 100) @ pc_.R.T + pc_.t
                    if pc_.shears:
                        Wn = warp(j, Wn)
                    Wn[:, 2] += seam_dz(j, Wn)
                    return ((Wn * 100 - L_) @ M_.T) / S_

                nb, _ = warp_payload(nb, local_fn)
                n_cov = len(cov_detail)
                collect_ground(nb, lambda P: ((P * S_) @ M_ + L_) / 100)  # the clone stays at L_
                if "Street" in mesh_game.rsplit("/", 1)[-1]:
                    street_tris += cov_detail[n_cov:]  # (the car drives on it: the collision, below)
                tag = f"G{n_split + len(items) + 1}"
                old_pkg = mesh_game
                new_pkg = f"/Game/Stagegen/{cfg.own_level}/{tag}/" + old_pkg[len("/Game/") :]
                data = rename_package(
                    rewrite_package(mpk, {mi: nb}), lambda s_, o=old_pkg, n=new_pkg: n if s_ == o else s_
                )
                filler_clone_pkgs.append(
                    (f"{p}#{tag}", p.replace("/Content/", f"/Content/Stagegen/{cfg.own_level}/{tag}/", 1), data, p)
                )
                items.append((new_pkg, j, st["tris"] - st["dropped"]))
            if not items:
                # nothing of it shown (no part near a piece, or its mesh not
                # found): no collision either
                vis.split.discard((pkg_src[path_g], main0.exports[c.owner].name))
                continue
            n_split += len(items)

            md, imps = add_imports(md, [(pkg, pkg.rsplit("/", 1)[-1]) for pkg, _, _ in items])
            md = clone_static_mesh_actors(
                md,
                lvl_i,
                c.owner,
                c.export,
                [(imp, L_) for imp in imps],
                L_,
                main0.export_bytes(main0.exports[c.owner]),
                main0.export_bytes(main0.exports[c.export]),
            )
            rep.checks.append(
                f"giant mesh {mesh_game.rsplit('/', 1)[-1]} carries the route: split over pieces "
                + ", ".join(f"{j} ({n} tris)" for _, j, n in items)
            )
            mds[path_g] = md
        new_pkgs.update(mds)
    # ---- coverage from above: detailed ground beside the road, filler under it
    # big props moved with the pieces (rockfaces, embankments, walls): ground too
    if cov_props and cov_detail:
        mesh_cache: dict = {}
        for mesh_game, loc_, rot_, sc_ in cov_props:
            if mesh_game not in mesh_cache:
                ap_ = "acr/Content/" + mesh_game[len("/Game/") :] + ".uasset"
                try:
                    mp_ = Package(fs.read(ap_))
                    mesh_cache[mesh_game] = mp_.export_bytes(mp_.exports[mesh_export_index(mp_)])
                except Exception:
                    mesh_cache[mesh_game] = None
            mb_ = mesh_cache[mesh_game]
            if mb_ is None:
                continue
            M_ = _ue_rot(rot_)
            try:
                collect_ground(mb_, lambda P, M_=M_, L_=loc_, S_=sc_: ((P * S_) @ M_) / 100 + L_)
            except Exception:
                continue

    if cov_detail and not cfg.debug_no_clip:
        from .coverage import Grid, analyse, render_png, report_lines

        lo_c, hi_c = new_cl[:, :2].min(0) - 45.0, new_cl[:, :2].max(0) + 45.0
        g_det, g_fil = Grid.empty(lo_c, hi_c), Grid.empty(lo_c, hi_c)
        g_det.add_tris(np.vstack(cov_detail))
        if filler_tris3:
            g_fil.add_tris(np.vstack(filler_tris3))
        route_c = resample(new_cl, 0.5)
        # start areas without track tiles: the backdrop is the ground there
        bd_route = []
        for j_, pc_ in enumerate(pieces):
            r0_, r1_ = pt_rng[pc_.src]
            i0_ = max(r0_, int(np.searchsorted(source_station, pc_.sa, side="left")) - 1)
            i1_ = min(r1_ - 1, int(np.searchsorted(source_station, pc_.sb, side="right")))
            m_ = unc_ext[i0_ : i1_ + 1]
            if m_.any() and len(piece_new[j_]) == len(m_):
                bd_route.append(piece_new[j_][m_])
        cov, hole_m, over_m = analyse(g_det, g_fil, route_c, backdrop_route=np.vstack(bd_route) if bd_route else None)
        rep.checks.extend(report_lines(cov))
        if cov_trees:
            from .coverage import floating_trees

            runs_t, n_t, top_t = floating_trees(g_det, g_fil, np.vstack(cov_trees), route_c)
            if n_t:
                rep.checks.append(
                    f"coverage: {n_t} trees within 30 m of the road possibly above the ground (up to {top_t:.0f} m) at "
                    + ", ".join(f"{a:.0f}-{b:.0f} m ({sd})" for a, b, sd, _, _ in runs_t[:10])
                    + (f" ... ({len(runs_t)} places)" if len(runs_t) > 10 else "")
                )
            else:
                rep.checks.append("coverage: no floating trees within 30 m of the road")
        try:
            png = os.path.join(out_dir, "coverage.png")
            render_png(png, g_det, g_fil, hole_m, over_m, route_c)
            rep.checks.append(f"coverage picture: {png}")
        except Exception as e_:  # a picture, never a reason to lose the build
            rep.checks.append(f"coverage picture not written: {e_}")
        del g_det, g_fil, cov_detail[:]

    if filler_vis:
        rp = resample(new_cl, 10.0)
        rp_s = arclength(rp)
        # the filler's surface over each route point (its triangles are big:
        # corners near the road say little)
        over = surface_over(np.vstack(filler_tris3), rp) if filler_tris3 else np.full(len(rp), -np.inf)
        above = [(float(rp_s[k_r]), float(over[k_r])) for k_r in np.flatnonzero(over > 1.0)]
        if above:
            runs, a0, mx_ = [], above[0][0], 0.0
            for (x0, h0), nxt in zip(above, above[1:] + [(None, 0)]):
                mx_ = max(mx_, h0)
                if nxt[0] is None or nxt[0] - x0 > 10.0:
                    runs.append((a0, x0, mx_))
                    a0, mx_ = nxt[0], 0.0
            rep.checks.append(
                "FILLER ABOVE ROAD (visual): "
                + ", ".join(f"{r0:.0f}-{r1:.0f} m (+{h:.0f} m)" for r0, r1, h in runs[:8])
            )
        else:
            rep.checks.append("filler ground: below the road everywhere")
        # slabs beside the road: filler rising steeply over the nearest road
        # (seen as dark cliffs in the sky; Hafren North near its finish)
        Vf = np.vstack(filler_vis)
        rtree = cKDTree(rp[:, :2])
        d_r, i_r = rtree.query(Vf[:, :2], distance_upper_bound=600.0)
        ok_r = np.isfinite(d_r)
        if ok_r.any():
            rise = Vf[ok_r, 2] - rp[i_r[ok_r], 2]
            steep = rise / np.maximum(d_r[ok_r], 20.0)  # over the distance from the road
            bad = np.flatnonzero((rise > 40.0) & (steep > 0.5))
            if len(bad):
                w_ = bad[np.argmax(rise[bad])]
                rep.checks.append(
                    f"FILLER SLAB (visual): {len(bad)} filler corners rise >40 m at >1:2 from the road; "
                    f"highest +{rise[w_]:.0f} m at {d_r[ok_r][w_]:.0f} m from {rp_s[i_r[ok_r][w_]]:.0f} m"
                )
            else:
                rep.checks.append("filler ground: no slabs over the road within 600 m")
        # coverage: the filler must reach under the whole stage, or the stage's
        # clipped terrain edges hang in the air (seen from below: floating strips)
        # (inside a filler triangle; the backdrop meshes are coarse, so vertex
        # distance says little)
        far = np.ones(len(rp), bool)
        if filler_tris:
            T = np.vstack(filler_tris)
            cen = T.mean(1)
            rad = np.linalg.norm(T - cen[:, None, :], axis=2).max()
            ctree = cKDTree(cen)
            for k_r, p_r in enumerate(rp[:, :2]):
                for ti in ctree.query_ball_point(p_r, rad):
                    a, b_, c_ = T[ti]
                    v0, v1, v2 = c_ - a, b_ - a, p_r - a
                    den = v0[0] * v1[1] - v1[0] * v0[1]
                    if den == 0:
                        continue
                    u = (v2[0] * v1[1] - v1[0] * v2[1]) / den
                    v = (v0[0] * v2[1] - v2[0] * v0[1]) / den
                    if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                        far[k_r] = False
                        break
        if far.any():
            idx = np.flatnonzero(far)
            rep.checks.append(
                f"FILLER COVERAGE: {far.mean():.0%} of the route has no filler ground under it "
                f"(between {rp_s[idx[0]]:.0f} and {rp_s[idx[-1]]:.0f} m)"
            )
        else:
            rep.checks.append("filler coverage: under the whole route")
    if cfg.filler:
        pass
    elif bd_piece is not None and not cfg.debug_no_clip:
        for name, pivot in bd_pivot.items():
            p = next((x for x in fs.index if x.endswith(f"/{name}.uasset") and "/MeshesTerrain/" in x), None)
            if p is None:
                rep.checks.append(f"backdrop mesh for {name} not found")
                continue
            mpk = Package(fs.read(p))
            mi = mesh_export_index(mpk)
            nb, st = clip_mesh_payload(
                mpk.export_bytes(mpk.exports[mi]), lambda cen, pv=pivot: bd_keep_world((cen + pv) / 100)
            )
            new_pkgs[p] = rewrite_package(mpk, {mi: nb})
            rep.clipped.append((p.rsplit("/", 1)[-1], st["lods"], st["dropped"], st["tris"]))

    # ---- synthetic ground: the template meshes filled with the ground worked
    # out above (before anything was put on it)
    if cfg.synthetic_ground:
        from .mesh_fill import GROUND_SLOT, ROAD_SLOT, fill_payload, find_slot, strip_geom
        from .synth import coarse, sub_mesh
        from .synthground import keep_under

        # every other mesh of a template tile (some tiles have several road and
        # terrain meshes) shows nothing: its actor stands at the origin, so its
        # original geometry would hang shifted by the tile's position (ribbons
        # of terrain in the sky)
        used_ = {p for r_, t_, _ in list(synth_fill.values()) + list(synth_ground.values()) for p in (r_, t_)}
        n_emptied = 0
        for key_ in set(synth_fill) | set(synth_ground):
            for p_ in tile_files.get(key_, ()):
                if p_ in used_:
                    continue
                mpk = Package(fs.read(p_))
                mi = mesh_export_index(mpk)
                b_ = mpk.export_bytes(mpk.exports[mi])
                new_pkgs[p_] = rewrite_package(mpk, {mi: fill_payload(b_, [None] * len(find_lods(b_)))})
                n_emptied += 1
        if n_emptied:
            rep.checks.append(f"synthetic ground: {n_emptied} other meshes of template tiles emptied")
        for p_, (mpk, mi, nb) in bent_pay.items():  # the real road (its tiles' other meshes empty)
            new_pkgs[p_] = rewrite_package(mpk, {mi: nb})
        if len(T_road_b):  # bent road far above the route: sheets in the sky (and their shadows)
            rt_ = cKDTree(new_cl[:, :2])
            cz_ = T_road_b.reshape(-1, 3)
            d_r, i_r = rt_.query(cz_[:, :2])
            hi_v = (cz_[:, 2] - new_cl[i_r, 2] > 20.0) | (d_r > 60.0)
            if hi_v.any():
                w_ = np.flatnonzero(hi_v)
                rep.checks.append(
                    f"SYNTHETIC BENT ROAD ASTRAY: {len(w_)} vertices >20 m above or >60 m from the route "
                    f"(e.g. {cz_[w_[0]].round(0).tolist()}, {d_r[w_[0]]:.0f} m off)"
                )
            s_q = np.arange(0.0, float(new_s[-1]), 1.0)
            P_q = np.c_[tuple(np.interp(s_q, new_s, new_cl[:, k]) for k in range(3))]
            ov_q = surface_over(T_road_b, P_q)
            miss_ = ~(np.isfinite(ov_q) & (np.abs(ov_q) < 1.5))
            from .drivecheck import _fmt_runs, _runs

            rep.checks.append(
                "synthetic ground: the level's road meshes under the whole route"
                if not miss_.any()
                else f"synthetic ground: no road mesh of the level's over {int(miss_.sum())} m "
                f"({_fmt_runs(_runs(s_q, miss_, 2.0))}): the generated road shows there"
            )
        n_filled = 0
        for key_, (road_p, terr_p, what_) in synth_ground.items():
            for p_ in (road_p, terr_p):
                mpk = Package(fs.read(p_))
                mi = mesh_export_index(mpk)
                n_lods = len(find_lods(mpk.export_bytes(mpk.exports[mi])))
                slot_ = find_slot(mpk.export_bytes(mpk.exports[mi]), mpk.names, GROUND_SLOT)
                if p_ == road_p:  # the road mesh of a ground template shows nothing
                    geoms = [None] * n_lods
                else:
                    if isinstance(what_, list):  # (the ground joined to the road's strip: a mesh per detail level)
                        geoms = [
                            None if g_ is None else strip_geom(g_[0], g_[1], g_[0][:, :2] / TERRAIN_UV_M, np.zeros(3))
                            for g_ in (what_ + [None] * n_lods)[:n_lods]
                        ]
                        nb = fill_payload(mpk.export_bytes(mpk.exports[mi]), geoms, slot_)
                        new_pkgs[p_] = rewrite_package(mpk, {mi: nb})
                        continue
                    V_g, T_g, uv_g = what_
                    geoms = [strip_geom(V_g, T_g, uv_g, np.zeros(3))]
                    for k_ in (2, 4)[: n_lods - 1]:
                        # (the coarse LODs' big triangles bridged dips: kept under what is drawn over them)
                        V_c, T_c, uv_c = coarse(V_g, uv_g, 70, k_)
                        geoms.append(strip_geom(keep_under(V_c, T_c, under_all, 0.4), T_c, uv_c, np.zeros(3)))
                nb = fill_payload(mpk.export_bytes(mpk.exports[mi]), geoms, slot_)
                new_pkgs[p_] = rewrite_package(mpk, {mi: nb})
            n_filled += 1
        n_slot = [0, 0]  # generated road and ground meshes: (material slot not told, told)
        for key_, (road_p, terr_p, (r0, r1)) in synth_fill.items():
            s0, s1 = r0 * 2.0, r1 * 2.0  # LOD0 rows are 2 m apart
            for p_, part in ((road_p, "road"), (terr_p, "terrain")):
                mpk = Package(fs.read(p_))
                mi = mesh_export_index(mpk)
                geoms = []
                for k_, st_ in enumerate(synth_strips):
                    stp = 2.0 * 2**k_
                    a_, b_ = int(np.floor(s0 / stp)), int(np.ceil(s1 / stp))
                    if part == "road":
                        V_, T_, uv_ = sub_mesh(synth_drawn_v[k_][0], st_.road_t, st_.road_uv, st_.road_row, a_, b_)
                    else:
                        V_, T_, uv_ = sub_mesh(
                            synth_drawn_v[k_][1], st_.terrain_t, st_.terrain_uv, st_.terrain_row, a_, b_
                        )
                    geoms.append(strip_geom(V_, T_, uv_, np.zeros(3)) if len(T_) else None)
                # the whole of it in the template's road (or ground) material: shared out over its sections by their
                # triangle counts, part of the road was drawn as its roadside, whose moss is placed by position
                # (Elatia, where the level has no road mesh: mossy from 234 m to 1 km, ACR DAILY 16 Dec 2026)
                b_ = mpk.export_bytes(mpk.exports[mi])
                slot_ = find_slot(b_, mpk.names, ROAD_SLOT if part == "road" else GROUND_SLOT)
                n_slot[slot_ is not None] += 1
                try:
                    nb = fill_payload(b_, geoms, slot_)
                except ValueError:  # a coarse LOD doesn't fit: the finest level only
                    nb = fill_payload(b_, [geoms[0], None, None], slot_)
                new_pkgs[p_] = rewrite_package(mpk, {mi: nb})
                n_filled += 1
        # The terrain materials place their blend masks (grass, gravel, mud,
        # ...) by position, one mask per tile of TileSize(meters): on the
        # templates (at the origin) the mask of one host tile repeated every
        # tile size across the generated ground, its stretch of road as
        # gravel roads everywhere. With a huge tile size the generated
        # ground shows one spot of the mask (its grass) all over. (The bent
        # tiles' terrain doesn't show, see above.)
        from .matinst import set_scalar

        def terrain_mis(p_):
            out_ = []
            for imp in Package(fs.read(p_)).imported_package_names():
                imp = str(imp)
                if "/TerrainMaterialInstances/" in imp and imp.startswith("/Game/"):
                    out_.append("acr/Content/" + imp[len("/Game/") :] + ".uasset")
            return out_

        n_mi, mi_old = 0, set()
        for _k, (_r, terr_p, _x) in list(synth_fill.items()) + list(synth_ground.items()):
            for mp in terrain_mis(terr_p):
                if mp in new_pkgs or mp not in fs.index:
                    continue
                mipk = Package(fs.read(mp))
                try:
                    eb, old_, _n = set_scalar(
                        mipk.export_bytes(mipk.exports[0]),
                        [str(n) for n in mipk.names],
                        "TileSize(meters)",
                        SYNTH_MASK_TILE_M,
                    )
                except KeyError:
                    continue
                new_pkgs[mp] = rewrite_package(mipk, {0: eb})
                n_mi += 1
                mi_old.add(round(old_, 1))
        rep.checks.append(
            f"synthetic ground: {n_mi} template terrain materials show one spot of their mask (tile size "
            f"{'/'.join(f'{v:g}' for v in sorted(mi_old)) or '-'} m -> {SYNTH_MASK_TILE_M:g} m)"
        )
        rep.checks.append(
            f"synthetic ground: {n_filled} template meshes filled with the generated road, terrain and "
            f"surrounding ground"
            + (f"; {n_slot[0]} of {sum(n_slot)} KEPT THE TEMPLATE'S MIX OF MATERIALS" if n_slot[0] else "")
        )

    # ---- baked collision
    progress(0.8, "building collision")
    out_meshes: list[W.MeshOut] = []
    # the service park (its own spot in the level, usually far from the route)
    # stays where it is with everything in it, so its collision must stay too:
    # without it the car shown there falls through the ground and the camera
    # looks at the park from below
    sp_xy = next(
        (
            c.loc[:2] / 100
            for c in decode_components(pkgs[ws.main], rules)
            if c.root and c.loc is not None and pkgs[ws.main].exports[c.owner].name.startswith("ServiceParkTargetPoint")
        ),
        None,
    )
    n_sp = 0
    n_follow: collections.Counter = collections.Counter()
    if cfg.synthetic_ground:
        # synthetic ground (first step of synthetic stages): the route's road and
        # terrain are generated along the new route; the level's track tiles and
        # backdrop give no collision, only their material and source fields
        from .drivecheck import material_names

        # one physical material per collision mesh: the host's most used road
        # surface and ground among its track tiles (by triangles)
        track_ms = [m for s_, m in src_meshes if s_ == 0 and re.search(rb"Track\d{4}", m.soft_sub) and len(m.indices)]
        pm_name = material_names(bpk, [m.material_ref for m in track_ms])
        use = collections.Counter()
        for m in track_ms:
            use[m.material_ref] += len(m.indices) // 3

        # what lies under the host's own route line is its road surface, what
        # lies 8-40 m beside it its ground (by name, Vargasen's snow banks
        # passed for the road and Bollene's gravel verges for its tarmac)
        rt_tree = cKDTree(src.points[:, :2])
        on_road, beside = collections.Counter(), collections.Counter()
        for m in track_ms:
            Um = m.vertices[:, [0, 2, 1]]
            cen_ = Um[m.indices.reshape(-1, 3)].mean(1)
            d_, _ = rt_tree.query(cen_[:, :2])
            on_road[m.material_ref] += int((d_ < 1.5).sum())
            beside[m.material_ref] += int(((d_ > 8.0) & (d_ < 40.0)).sum())

        def first(counter):
            r_ = next((r for r, c in counter.most_common() if c > 0), None)
            return next((m for m in track_ms if m.material_ref == r_), None)

        road_m = first(on_road)
        beside_ = collections.Counter({r: c for r, c in beside.items() if not road_m or r != road_m.material_ref})
        terr_m = first(beside_) or road_m
        rep.checks.append(
            "synthetic ground: road surface "
            + (pm_name.get(road_m.material_ref, "?") if road_m else "none found")
            + ", ground "
            + (pm_name.get(terr_m.material_ref, "?") if terr_m else "none found")
        )
        strip = synth_strips[0]  # the visible strip's finest level: the car drives on what is shown
        road_v_, terr_v_ = strip.road_v, strip.terrain_v
        if street_tris:
            st_ = np.concatenate(street_tris)
            road_v_, terr_v_ = on_street(road_v_, st_, new_cl), on_street(terr_v_, st_, new_cl)
            up_ = road_v_[:, 2] - strip.road_v[:, 2]
            rep.checks.append(
                f"synthetic ground: driven at the height of the village's street on {int((up_ > 0).sum())} road points "
                f"(up to {up_.max() * 100:.0f} cm)"
            )
        parts_ = [(road_m, road_v_, strip.road_t), (terr_m, terr_v_, strip.terrain_t)]
        for _r, _t, what_ in synth_ground.values():  # off the road too
            parts_.append((terr_m, *(what_[0] if isinstance(what_, list) else what_[:2])))
        for ref, V, T in parts_:
            if ref is None:
                continue
            A = V[T]
            up = (A[:, 1, 0] - A[:, 0, 0]) * (A[:, 2, 1] - A[:, 0, 1]) - (A[:, 1, 1] - A[:, 0, 1]) * (
                A[:, 2, 0] - A[:, 0, 0]
            ) > 0
            T = T[up]  # folded triangles (tight corners) left out
            # baked collision winding: as the level's own meshes (engine frame:
            # y/z swapped, which mirrors, so the order is reversed)
            out_meshes.append(
                W.MeshOut(
                    V[:, [0, 2, 1]],
                    T[:, [0, 2, 1]].ravel().astype(np.uint32),
                    ref.material_ref,
                    ref.soft_pkg,
                    ref.soft_asset,
                    ref.soft_sub,
                    ref.extra,
                    ref.group,
                )
            )
            rep.baked_tris += len(T)
        rep.checks.append(
            f"synthetic ground: road {len(strip.road_t)} and terrain {len(strip.terrain_t)} triangles along the route "
            f"(the level's track tiles and backdrop give no collision)"
        )
    for m_src, m in src_meshes:
        if cfg.synthetic_ground and re.search(rb"Track\d{4}|Terrain\d{4}", m.soft_sub):
            continue
        # mixing: another level's meshes only for its own layers (no origin
        # quad, service park or backdrop: those exist once, the host's)
        my_layers = [lay for lay in range(n_layers) if lsrc(lay) == m_src]
        if m_src and (b"OriginQuad" in m.soft_sub or re.search(rb"Terrain\d{4}", m.soft_sub)):
            continue
        if b"OriginQuad" in m.soft_sub:
            out_meshes.append(m)
            continue
        if len(m.indices) < 3:
            continue
        if m_src and not re.search(rb"Track\d{4}", m.soft_sub):
            # its actor must be in a cell that was taken over (not in a left-out data-layer cell)
            actor = m.soft_sub[4:].decode("latin-1").rstrip("\x00").rsplit(".", 1)[-1]
            if actor not in foreign_actors[m_src]:
                continue
        U = m.vertices[:, [0, 2, 1]]
        if (
            m_src == 0
            and sp_xy is not None
            and not re.search(rb"Track\d{4}|Terrain\d{4}", m.soft_sub)
            and np.min(np.linalg.norm(U[:, :2] - sp_xy, axis=1)) < cfg.service_park_radius
        ):
            out_meshes.append(m)  # unchanged, at the original place
            n_sp += 1
            rep.baked_tris += len(m.indices) // 3
            # a service park prop a piece took along (a park beside the start):
            # its collision goes along too (the park keeps its own)
            rec = vis.record(0, 0, _actor_of_soft(m.soft_sub)) if cfg.collision_follows_actors else vis.DROP
            if rec[0] == "move":
                out_meshes.append(_with_vertices(m, ActorVisuals.apply(U, rec)))
                rep.baked_tris += len(m.indices) // 3
                n_follow["service park props: moved with their actor too"] += 1
            continue
        # collision follows the actor's visuals (moved, kept or left out with it)
        actor_ = _actor_of_soft(m.soft_sub) if cfg.collision_follows_actors else ""
        split_ = (m_src, actor_) in vis.split  # clipped clones per piece: the prop rule below, per triangle
        if not split_ and (m_src, actor_) in vis.known:
            for lay in my_layers:
                rec = vis.record(m_src, lay, actor_)
                if rec[0] == "stay" and lay == 0:
                    out_meshes.append(m)
                    rep.baked_tris += len(m.indices) // 3
                    n_follow["kept in place with its actor"] += 1
                elif rec[0] == "move":
                    out_meshes.append(_with_vertices(m, ActorVisuals.apply(U, rec)))
                    rep.baked_tris += len(m.indices) // 3
                    n_follow["moved with its actor"] += 1
                else:
                    n_follow["left out with its actor"] += 1
            continue
        if not split_ and not cfg.synthetic_ground and (m_src, actor_) in vis.fol_known:
            # foliage (rocks, logs, trunks): each connected part goes where the
            # instance at its spot went (the instances' rule), or away with it
            for lay in my_layers:
                if not vis.fol.get((m_src, lay, actor_), False):
                    n_follow["foliage left out with its instances"] += 1
                    continue
                V, idx_f, n_t = _move_parts(U, m.indices, lambda P, lay=lay: instance_rule(P, np.zeros(len(P)), lay))
                if not n_t:
                    continue
                out_meshes.append(_with_vertices(m, V, idx_f))
                rep.baked_tris += n_t
                n_follow["foliage moved with its instances"] += 1
            continue
        tri = m.indices.reshape(-1, 3)
        cen = U[tri].mean(1)
        mt = None if split_ else re.search(rb"Track(\d\d)(\d\d)", m.soft_sub)
        ks = []  # per layer: triangle -> piece (-1: none)
        if mt:
            key = mesh_tile(m_src, m)
            d, idx = assign.query(cen[:, :2], m_src)
            s = source_station[idx]
            lim = cfg.road_clip if b"Road" in m.soft_sub else cfg.terrain_clip
            for lay in my_layers:
                j = tile_pieces.get((lay, key))
                if j is None:
                    continue
                pc = pieces[j]
                keep = in_stretch(j, s) & lat_ok(s, d, lim) & owns(j, cen, terrain=True)
                kk_ = np.where(keep, j, -1)
                if keep.any() and len(grp[j]) > 1:  # each triangle with its nearest group member
                    kk_[keep] = nearest_member(j, cen[keep] @ pc.R.T + pc.t)
                ks.append(kk_)
        elif not split_ and re.search(rb"Terrain\d{4}", m.soft_sub):
            if filler_h is not None:
                mt_ = re.search(rb"Terrain(\d{4})", m.soft_sub)
                bd_name = f"SM_{mprefix[0]}Terrain{mt_.group(1).decode()}"
                for c_name, c_sh in filler_clones:  # extra filler tiles (cloned actors): same ground
                    if c_name != bd_name:
                        continue
                    Vc = U.astype(np.float64).copy()
                    Vc[:, :2] += c_sh
                    Vc[:, 2] = filler_h(Vc[:, :2])
                    out_meshes.append(
                        W.MeshOut(
                            Vc[:, [0, 2, 1]],
                            m.indices.astype(np.uint32),
                            m.material_ref,
                            m.soft_pkg,
                            m.soft_asset,
                            m.soft_sub,
                            m.extra,
                            m.group,
                        )
                    )
                    rep.baked_tris += len(tri)
                plan = filler_plan.get(bd_name)
                if isinstance(plan, str):
                    continue  # spare tile: no collision
                V = U.astype(np.float64).copy()
                if isinstance(plan, np.ndarray):
                    V[:, :2] += plan
                    w_bd = np.zeros(len(V))
                else:
                    w_bd = bd_weight(V)
                    V = V @ pieces[bd_piece].R.T + pieces[bd_piece].t
                V[:, 2] = w_bd * V[:, 2] + (1.0 - w_bd) * filler_h(V[:, :2])
                out_meshes.append(
                    W.MeshOut(
                        V[:, [0, 2, 1]],
                        m.indices.astype(np.uint32),
                        m.material_ref,
                        m.soft_pkg,
                        m.soft_asset,
                        m.soft_sub,
                        m.extra,
                        m.group,
                    )
                )
                rep.baked_tris += len(tri)
                continue
            if bd_piece is None:
                continue
            ks.append(np.where(bd_keep_world(cen), bd_piece, -1))
        elif not split_ and b"PCGGrass" in m.soft_sub:
            continue  # grass/rock instances whose instances were not seen moving: left out
        else:
            for lay in my_layers:  # props: once per layer that uses their spot
                k, d, s, _ = assign(cen, layer=lay)
                k[~lat_ok(s, d, cfg.prop_lateral)] = -1
                for kk in np.unique(k[k >= 0]):
                    m_ = k == kk
                    k[np.flatnonzero(m_)[~owns(int(kk), cen[m_])]] = -1
                ks.append(k)
        for k in ks:
            for kk in np.unique(k[k >= 0]):
                sel = tri[k == kk]
                used, inv = np.unique(sel, return_inverse=True)
                pc = pieces[int(kk)]
                V = U[used] @ pc.R.T + pc.t
                if pc.shears and not re.search(rb"Terrain\d{4}", m.soft_sub):  # backdrop: rigid like its mesh
                    V = warp(int(kk), V)
                V[:, 2] += seam_dz(int(kk), V)
                if (
                    synth_mid_tree is not None
                    and not re.search(rb"Track\d{4}|Terrain\d{4}", m.soft_sub)
                    and synth_mid_tree.query(V[:, :2])[0].min() < 12.0
                ):
                    continue  # a start/finish prop reaching onto the generated road (its actor is parked)
                V = V[:, [0, 2, 1]]
                out_meshes.append(
                    W.MeshOut(
                        V,
                        inv.ravel().astype(np.uint32),
                        m.material_ref,
                        m.soft_pkg,
                        m.soft_asset,
                        m.soft_sub,
                        m.extra,
                        m.group,
                    )
                )
                rep.baked_tris += len(sel)
    rep.baked_meshes = len(out_meshes)
    if cfg.collision_follows_actors:
        rep.checks.append(
            "collision follows the actors: "
            + (", ".join(f"{v} {k}" for k, v in sorted(n_follow.items())) or "no actor named by the collision found")
        )
    rep.checks.append(
        f"service park: {n_sp} collision meshes kept in place"
        if sp_xy is not None
        else "service park: no ServiceParkTargetPoint in the level"
    )
    # drivability: collision under the route must sit just below the route line
    # (catches lowered/missing ground, e.g. a start area on reshaped terrain)
    gv = np.vstack([mo.vertices[:, [0, 2, 1]] for mo in out_meshes if len(mo.vertices)])
    gtree = cKDTree(gv[:, :2])
    rp = resample(new_cl, 10.0)
    rp_s = arclength(rp)
    bad_s = []
    for k_r, p_r in enumerate(rp):
        ii = gtree.query_ball_point(p_r[:2], 4.0)
        z = gv[ii, 2] if ii else np.empty(0)
        z = z[z <= p_r[2] + 1.5]
        if not len(z) or p_r[2] - z.max() > 2.0:
            bad_s.append(float(rp_s[k_r]))
    if bad_s:
        runs, a0 = [], bad_s[0]
        for x0, x1 in zip(bad_s, bad_s[1:] + [None]):
            if x1 is None or x1 - x0 > 10.0:
                runs.append((a0, x0))
                a0 = x1
        rep.checks.append(
            "DRIVABILITY: no ground at the road surface at "
            + ", ".join(f"{r0:.0f}-{r1:.0f} m" for r0, r1 in runs[:8])
            + (" ..." if len(runs) > 8 else "")
        )
    else:
        rep.checks.append("drivability: ground at the road surface along the whole route")
    steps = _road_steps(out_meshes, new_cl)
    if steps:
        rep.checks.append(
            "STEPS ON THE ROAD (collision jumps > 0.4 m within 1 m): "
            + ", ".join(f"{s_:.0f} m ({lat:+.0f} m: {dz:+.1f} m)" for s_, lat, dz in steps[:8])
            + (" ..." if len(steps) > 8 else "")
        )
    else:
        rep.checks.append("road surface: no steps (checked every 1 m at the centre and 2 m either side)")
    # seams: where terrain of two pieces meets at different heights (shows as
    # floating sheets, the lower side is culled from below)
    seam_pts = collections.defaultdict(list)
    for mo in out_meshes:
        if not (re.search(rb"Track\d{4}", mo.soft_sub) and len(mo.indices)):  # not the filler
            continue
        V = mo.vertices[:, [0, 2, 1]]
        cen = V[mo.indices.reshape(-1, 3)].mean(1)
        jj = int(np.argmin(np.array([np.linalg.norm(tree_new[j].query(cen[:50, :2])[0]) for j in range(len(pieces))])))
        seam_pts[jj].append(cen)
    rep.seams = []
    P = {j: np.vstack(v) for j, v in seam_pts.items()}
    for a in P:
        ta = cKDTree(P[a][:, :2])
        for b_ in P:
            if b_ <= a:
                continue
            d, ii = ta.query(P[b_][:, :2], distance_upper_bound=6.0)
            ok = np.isfinite(d)
            if not ok.any():
                continue
            dz = P[b_][ok, 2] - P[a][ii[ok], 2]
            big = np.abs(dz) > 3.0
            if big.any():
                q = P[b_][ok][big]
                ds, _ = cKDTree(new_cl[:, :2]).query(q[:, :2])
                rep.checks.append(
                    f"seam pieces {a}/{b_}: {int(big.sum())} spots with height step >3 m "
                    f"(max {np.abs(dz).max():.0f} m, {np.median(ds):.0f} m from the road)"
                )
    new_pkgs[ws.baked] = rewrite_package(bpk, {0: W.baked_payload_full(bf, out_meshes)})

    # ---- pacenotes
    progress(0.86, "pacenotes and mod files")
    for key, path in ws.tables.items():
        tpk = Package(fs.read(path))
        if key == "forward":
            notes = [
                W.NoteOut(float(n.s), float(getattr(n, "length", 30.0)), n.text.split())
                for n in layout.pacenotes
                if n.text.strip()
            ]
        else:
            notes = [
                W.NoteOut(float(n.s), 30.0, n.text.split()) for n in generate(new_cl[::-1].copy()) if n.text.strip()
            ]
        pay, names = W.pacenote_payload(tpk, notes)
        new_pkgs[path] = rewrite_package(tpk, {0: pay}, names)
        rep.notes[key] = len(notes)

    # ---- container
    os.makedirs(out_dir, exist_ok=True)
    lvl_container, _ = fs.index[ws.main]
    pak_name = f"pakchunk99-{cfg.own_level or lvl}_{cfg.tag}_9_P"
    cid = name_hash(pak_name)
    hdr_idx = next(i for i, x in enumerate(lvl_container.chunk_ids) if x[11] == 6)
    chunks = []
    if cfg.own_level:
        # the level under its own name: main + every cell (changed or not)
        # renamed, other changed packages as they are; fresh container header
        # every other changed asset (tile meshes, backdrop, backgrounds,
        # collision, pacenotes) gets its own copy under /Game/Stagegen/<name>/,
        # keeping its file name (so object names and export hashes stay valid),
        # so the original stage stays untouched
        lvl_ren = level_renamer(lvl, cfg.own_level)
        level_paths = set([ws.main] + ws.cells)

        def pkg_name_of(path):
            return "/Game/" + path.split("/Content/", 1)[1].rsplit(".", 1)[0]

        asset_map = {
            pkg_name_of(p): f"/Game/Stagegen/{cfg.own_level}/" + pkg_name_of(p)[len("/Game/") :]
            for p in new_pkgs
            if p not in level_paths
        }
        # names are stored as base + number ("..._Terrain" #2 = "..._Terrain_1"):
        # map a base name too, if every numbered package with that base is copied
        by_base = collections.defaultdict(set)
        for p in fs.index:
            if p.endswith((".uasset", ".umap")) and "/Content/" in p:
                nm = pkg_name_of(p)
                m_ = re.match(r"(.*)_(\d+)$", nm)
                if m_:
                    by_base[m_.group(1)].add(nm)
        for base, variants in by_base.items():
            if (
                base not in asset_map
                and variants
                and all(v in asset_map for v in variants)
                and pkg_name_of_path_exists(fs, base) is False
            ):
                asset_map[base] = f"/Game/Stagegen/{cfg.own_level}/" + base[len("/Game/") :]

        def ren(n: str) -> str:
            if n in asset_map:
                return asset_map[n]
            head, dot, tail = n.partition(".")
            if dot and head in asset_map:  # object path pkg.object
                return asset_map[head] + "." + tail
            return lvl_ren(n)

        out_pkgs = {}
        for path in [ws.main] + ws.cells:
            data = new_pkgs.get(path) or fs.read(path)
            new_path = path.replace(f"/Levels/{lvl}.umap", f"/Levels/{cfg.own_level}.umap").replace(
                f"/Levels/{lvl}/", f"/Levels/{cfg.own_level}/"
            )
            out_pkgs[path] = (new_path, rename_package(data, ren))
        for path, data in new_pkgs.items():
            if path not in out_pkgs:
                new_path = path.replace("/Content/", f"/Content/Stagegen/{cfg.own_level}/", 1)
                out_pkgs[path] = (new_path, rename_package(data, ren))
        rep.checks.append(
            f"own level: {sum(1 for p in new_pkgs if p not in level_paths)} changed assets copied to "
            f"/Game/Stagegen/{cfg.own_level}/"
        )
        src_of = {}  # out_pkgs key -> source file (for chunk ids)
        for key, new_path, data, src_p in filler_clone_pkgs:  # extra filler tiles' meshes
            out_pkgs[key] = (new_path, rename_package(data, ren))
            src_of[key] = src_p
        if cfg.debug_dup_cells:
            from .wp_dup import copy_cell_package, duplicate_cells, new_cell_id

            new_lp = f"/Game/Levels/{cfg.own_level}"
            copies = [(src, new_cell_id(src, k)) for k, src in enumerate(cfg.debug_dup_cells)]
            mp, md = out_pkgs[ws.main]
            out_pkgs[ws.main] = (
                mp,
                duplicate_cells(md, new_lp, copies, cfg.debug_dup_grid, cfg.debug_dup_same_pkg, cfg.debug_dup_new_guid),
            )
            for src, new in [] if cfg.debug_dup_same_pkg else copies:
                cp = next(p for p in ws.cells if p.rsplit("/", 1)[1].split(".")[0] == src)
                np_, cd = out_pkgs[cp]
                key = f"{cp}#dup#{new}"
                out_pkgs[key] = (np_.replace(src, new), copy_cell_package(cd, new_lp, src, new))
                src_of[key] = cp
            rep.checks.append(f"debug: duplicated cells {copies}")
        if cfg.debug_foreign_level:
            # the other level's cells, renamed into this level; their records in
            # the main level are clones of one of this level's cells (the
            # loading range covers the whole map, so where they sit in the
            # streaming grid does not matter)
            from .wp_dup import copy_foreign_cell_package, data_layer_cells, duplicate_cells, new_cell_id

            fl = cfg.debug_foreign_level
            # cells of a data layer hold one variant's gameplay actors (start,
            # finish, triggers, respawn planes) or rally props: left out (the
            # clone of a host cell record would make every variant active)
            layered = data_layer_cells(fs.read(fws.main))
            tmpl = next(p for p in ws.cells if p not in ws.route_cells).rsplit("/", 1)[1].split(".")[0]

            copies, swapped = [], set()
            for k, cp in enumerate(c for c in fws.cells if c not in fws.route_cells):
                fid = cp.rsplit("/", 1)[1].split(".")[0]
                if fid in layered:
                    continue
                data = fs.read(cp)
                fpk = Package(data)  # imports are by package name + object hash, not in the name map
                swap = {n: h for n in fpk.names + fpk.imported_package_names() if (h := _host_twin(fs, n, fl, lvl))}
                swapped |= set(swap)
                new = new_cell_id(f"{fl}/{fid}", k)
                key = f"{cp}#foreign"
                out_pkgs[key] = (
                    f"acr/Content/Levels/{cfg.own_level}/_Generated_/{new}.umap",
                    copy_foreign_cell_package(data, fl, fid, cfg.own_level, new, swap),
                )
                src_of[key] = cp
                copies.append((tmpl, new))
            mp, md = out_pkgs[ws.main]
            out_pkgs[ws.main] = (mp, duplicate_cells(md, f"/Game/Levels/{cfg.own_level}", copies))
            rep.checks.append(
                f"debug: {len(copies)} cells of {fl} streamed unmoved, {len(layered)} data-layer cells left out "
                f"(template cell {tmpl}); swapped for the host's: {', '.join(sorted(s.rsplit('/', 1)[1] for s in swapped))}"
            )
        if dup_pkgs:
            # repeated tiles: layer k's clipped tile meshes as copies under
            # /Game/Stagegen/<name>/L<k>/, and the cell copies (new IDs,
            # registered in the main level) pointing at them
            from .wp_dup import copy_cell_package, copy_foreign_cell_package, duplicate_cells, new_cell_id

            new_lp = f"/Game/Levels/{cfg.own_level}"
            ren_of = {}
            for lay in range(1, n_layers):
                lay_map = {
                    pkg_name_of(p): f"/Game/Stagegen/{cfg.own_level}/L{lay}/" + pkg_name_of(p)[len("/Game/") :]
                    for (l_, p) in layer_assets
                    if l_ == lay
                }
                for base, variants in by_base.items():
                    if (
                        base not in lay_map
                        and variants
                        and all(v in lay_map for v in variants)
                        and pkg_name_of_path_exists(fs, base) is False
                    ):
                        lay_map[base] = f"/Game/Stagegen/{cfg.own_level}/L{lay}/" + base[len("/Game/") :]

                def ren_k(n: str, lay_map=lay_map) -> str:
                    if n in lay_map:
                        return lay_map[n]
                    head, dot, tail = n.partition(".")
                    if dot and head in lay_map:
                        return lay_map[head] + "." + tail
                    return ren(n)

                ren_of[lay] = ren_k
            for (lay, p), data in layer_assets.items():
                key = f"{p}#L{lay}"
                out_pkgs[key] = (
                    p.replace("/Content/", f"/Content/Stagegen/{cfg.own_level}/L{lay}/", 1),
                    rename_package(data, ren_of[lay]),
                )
                src_of[key] = p
            copies = []
            # another level's cells (mixing): registered with a clone of one
            # of the host's cell records (all cells stay loaded, so where a
            # record sits in the streaming grid does not matter)
            tmpl = next(p for p in ws.cells if p not in ws.route_cells).rsplit("/", 1)[1].split(".")[0]
            n_foreign, swapped = 0, set()
            host_rvt = next((n for n in Package(fs.read(ws.main)).imported_package_names() if _is_rvt(n, lvl)), None)
            mat_copies: dict = {}
            for (cp, lay), data in sorted(dup_pkgs.items()):
                src_id = cp.rsplit("/", 1)[1].split(".")[0]
                new_id = new_cell_id(src_id, 100 + lay)
                key = f"{cp}#dup#{new_id}"
                k_src = lsrc(lay)
                if k_src:
                    fl = srcs[k_src].stage.name
                    d_ = rename_package(data, ren_of[lay])
                    fpk = Package(d_)  # imports are by package name + object hash, not in the name map
                    if host_rvt:
                        swap = _rvt_swaps(fs, fpk, fl, lvl, host_rvt, cfg.own_level, mat_copies)
                    else:
                        swap = {
                            n: h for n in fpk.names + fpk.imported_package_names() if (h := _host_twin(fs, n, fl, lvl))
                        }
                    swapped |= set(swap)
                    out_pkgs[key] = (
                        f"acr/Content/Levels/{cfg.own_level}/_Generated_/{new_id}.umap",
                        copy_foreign_cell_package(d_, fl, src_id, cfg.own_level, new_id, swap),
                    )
                    copies.append((tmpl, new_id))
                    n_foreign += 1
                else:
                    np_ = out_pkgs[cp][0].replace(src_id, new_id)
                    out_pkgs[key] = (np_, copy_cell_package(rename_package(data, ren_of[lay]), new_lp, src_id, new_id))
                    copies.append((src_id, new_id))
                src_of[key] = cp
            # grass materials of other rallies, reading the host's virtual texture
            for mat, copy in sorted(mat_copies.items()):
                mpath = "acr/Content/" + mat[len("/Game/") :] + ".uasset"
                if mpath not in fs.index:
                    continue
                mdata = fs.read(mpath)
                f_rvt = next(
                    (n for n in Package(mdata).imported_package_names() if "/VirtualTexture" in n and "/RVT_" in n),
                    None,
                )
                objs = {f_rvt.rsplit("/", 1)[-1]: host_rvt.rsplit("/", 1)[-1]} if f_rvt else None

                def ren_mat(s, mat=mat, copy=copy, f_rvt=f_rvt):
                    return copy if s == mat else host_rvt if s == f_rvt else s

                out_pkgs[f"{mpath}#RVT"] = (
                    "acr/Content/" + copy[len("/Game/") :] + ".uasset",
                    rename_package(mdata, ren_mat, objs),
                )
                src_of[f"{mpath}#RVT"] = mpath
            if mat_copies:
                rep.checks.append(
                    f"mixed: {len(mat_copies)} grass materials of other rallies copied to read the host's "
                    f"virtual texture: {', '.join(sorted(m.rsplit('/', 1)[-1] for m in mat_copies))}"
                )
            mp, md = out_pkgs[ws.main]
            out_pkgs[ws.main] = (mp, duplicate_cells(md, new_lp, copies))
            rep.checks.append(
                f"repeated tiles: {len(copies) - n_foreign} cell copies registered, "
                f"{len(layer_assets)} tile meshes copied for layers 1..{n_layers - 1}"
            )
            if n_foreign:
                rep.checks.append(
                    f"mixed: {n_foreign} cells of the other level(s) taken over; their "
                    f"{', '.join(sorted(s.rsplit('/', 1)[1] for s in swapped))} swapped for the host's"
                )
        # menu entries: not in this container; installing writes one shared
        # table container for all installed stages from this metadata.
        # Dry run here so a stage that cannot get rows fails at build time.
        import json
        from .tables import STAGE_META, stage_entries

        # the stage menu's route map and elevation profile, drawn from the new
        # route (the copied menu rows showed the original stage's)
        menu_tex: dict = {}
        try:
            from .menu_map import ELEV_TEMPLATE, MAP_TEMPLATE, elevation_profile, route_map, texture_package

            for suffix, R in (("FullForward", new_cl), ("FullReverse", new_cl[::-1].copy())):
                folder = f"/Game/Stagegen/{cfg.own_level}/UI/{suffix}"
                entry = {}
                for kind, tpl, img in (
                    ("map", MAP_TEMPLATE, route_map(R[:, :2])),
                    ("elevation", ELEV_TEMPLATE, elevation_profile(arclength(R), R[:, 2])),
                ):
                    pkg, data = texture_package(fs, tpl, img, folder)
                    key = f"{tpl}#{suffix}-{kind}"
                    out_pkgs[key] = ("acr/Content/" + pkg[len("/Game/") :] + ".uasset", data)
                    src_of[key] = tpl
                    entry[kind] = [pkg, pkg.rsplit("/", 1)[1]]
                menu_tex[suffix] = entry
            rep.checks.append("menu: route map and elevation profile drawn for both directions")
        except Exception as e_:  # the menu then shows the original stage's pictures
            menu_tex = {}
            rep.checks.append(f"menu: route map not drawn ({e_})")

        meta = {
            "level": lvl,
            "name": cfg.own_level,
            "display": cfg.display_name or f"Stagegen {cfg.own_level}",
            "length_km": round(layout.length / 1000, 2),
            "params": cfg.build_params or {},
            "menu_textures": menu_tex,
            "elevation": [round(float(new_cl[:, 2].min())), round(float(new_cl[:, 2].max()))],
        }
        _, tnotes = stage_entries(
            GameFS(paks_dir, include_mods=True),
            lvl,
            meta["name"],
            meta["display"],
            meta["length_km"],
            textures=menu_tex,
            elevation=meta["elevation"],
        )
        with open(os.path.join(out_dir, pak_name + STAGE_META), "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=1)
        rep.checks += [f"menu: {n}" for n in tnotes]
        src_headers: dict = {}
        entries = {}
        for path, (new_path, data) in out_pkgs.items():
            c, i = fs.index[src_of.get(path, path)]
            if id(c) not in src_headers:
                h_i = next(k for k, x in enumerate(c.chunk_ids) if x[11] == 6)
                src_headers[id(c)] = CH.parse(c.read_entry(h_i))
            old_id = struct.unpack_from("<Q", c.chunk_ids[i], 0)[0]
            pkg_name = "/Game/" + new_path.split("/Content/", 1)[1].rsplit(".", 1)[0]
            pid = CH.package_id(pkg_name)
            orig = src_headers[id(c)].entries.get(old_id, CH.StoreEntry())
            entries[pid] = CH.StoreEntry(
                [CH.package_id(n) for n in Package(data).imported_package_names()], orig.shader_maps
            )
            chunks.append(ChunkIn(struct.pack("<Q", pid) + c.chunk_ids[i][8:], data, new_path))
        chunks.append(ChunkIn(container_header_chunk_id(cid), CH.build(CH.ContainerHeader(cid, entries))))
        rep.checks.append(
            f"own level: /Game/Levels/{cfg.own_level} ({len(ws.cells)} cells renamed with it); "
            f"open it with the console command 'open {cfg.own_level}'"
        )
    else:
        for path, data in new_pkgs.items():
            c, i = fs.index[path]
            chunks.append(ChunkIn(c.chunk_ids[i], data, path))
        chunks.append(
            ChunkIn(container_header_chunk_id(cid), retarget_container_header(lvl_container.read_entry(hdr_idx), cid))
        )
    with open(os.path.join(os.path.dirname(__file__), "empty_mod.pak"), "rb") as f:
        pak_template = f.read()
    base = os.path.join(out_dir, pak_name)
    write_container(base, cid, chunks, pak_template)
    rep.out_files = [base + ext for ext in (".utoc", ".ucas", ".pak")] + (
        [base + ".stagegen.json"] if cfg.own_level else []
    )
    rep.packages = len(new_pkgs)
    progress(0.93, "checking the result")
    rep.checks += verify_wp(
        base + ".utoc",
        ws,
        new_pkgs,
        payloads,
        rules,
        {p: np_ for p, (np_, _) in out_pkgs.items() if "#" not in p} if cfg.own_level else None,
    )
    return rep


def _road_steps(out_meshes, new_cl, lats=(-2.0, 0.0, 2.0), max_jump=0.4, step=1.0):
    """Steps in the collision under the road: the ground height (highest
    triangle at most 1.5 m above the route) every `step` m along the route at
    the given lateral offsets; jumps larger than max_jump between neighbouring
    samples. Returns [(s m, lateral m, jump m)], one per spot (s rounded)."""
    P = resample(new_cl, step)
    s = arclength(P)
    t = np.gradient(P[:, :2], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.c_[-t[:, 1], t[:, 0]]
    route_tree = cKDTree(P[:, :2])
    lat_max = max(abs(x) for x in lats)
    tris = []
    for mo in out_meshes:
        # road and terrain only (track tiles, backdrop/filler): props such as
        # bales or barriers by the road are meant to stand up
        if len(mo.indices) < 3 or not re.search(rb"Track\d{4}|Terrain\d{4}", mo.soft_sub):
            continue
        V = np.asarray(mo.vertices, np.float64)[:, [0, 2, 1]]
        # skip meshes nowhere near the road before expanding them into triangles
        lo, hi = V[:, :2].min(0), V[:, :2].max(0)
        if not route_tree.query_ball_point((lo + hi) / 2, float(np.linalg.norm(hi - lo)) / 2 + lat_max + 1.0):
            continue
        T = V[np.asarray(mo.indices).reshape(-1, 3)]
        c = T[:, :, :2].mean(1)
        r = np.linalg.norm(T[:, :, :2] - c[:, None, :], axis=2).max(1)
        d, _ = route_tree.query(c)
        tris.append(T[d <= lat_max + 1.0 + r])
    if not tris:
        return []
    T = np.vstack(tris)
    del tris
    C = T[:, :, :2].mean(1)
    rad = np.linalg.norm(T[:, :, :2] - C[:, None, :], axis=2).max(1)
    a, b, c3 = T[:, 0], T[:, 1], T[:, 2]
    v0, v1 = c3[:, :2] - a[:, :2], b[:, :2] - a[:, :2]
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    # triangles in size classes, each searched with its own radius (one radius
    # from the largest, 50 m background triangles gave thousands of candidates
    # per sample for the 1-2 m road triangles)
    # (classes doubling in size: one open-ended class made every sample find
    # every big triangle once a huge one was near the road)
    from .drivecheck import _size_classes

    classes = []
    for lo_r, hi_r in _size_classes(rad):
        sel = np.flatnonzero((rad > lo_r) & (rad <= hi_r))
        if len(sel):
            classes.append((cKDTree(C[sel]), sel, float(rad[sel].max())))
    found = {}
    for lat in lats:
        Q = P[:, :2] + n * lat
        # highest ground at most 1.5 m above the route at each sample, all
        # (sample, candidate triangle) pairs at once, in chunks to bound memory
        zmax = np.full(len(Q), -np.inf)
        for (ctree, sel, R), q0 in ((cl, q0) for cl in classes for q0 in range(0, len(Q), 2000)):
            cands = ctree.query_ball_point(Q[q0 : q0 + 2000], R, workers=-1)
            lens = np.fromiter((len(cc) for cc in cands), int, len(cands))
            if not lens.sum():
                continue
            qi = np.repeat(np.arange(q0, q0 + len(cands)), lens)
            ci = sel[np.fromiter((x for cc in cands for x in cc), int, int(lens.sum()))]
            ok = den[ci] != 0
            qi, ci = qi[ok], ci[ok]
            v2 = Q[qi] - a[ci, :2]
            u = (v2[:, 0] * v1[ci, 1] - v1[ci, 0] * v2[:, 1]) / den[ci]
            v = (v0[ci, 0] * v2[:, 1] - v2[:, 0] * v0[ci, 1]) / den[ci]
            inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            qi, ci, u, v = qi[inside], ci[inside], u[inside], v[inside]
            zz = a[ci, 2] + u * (c3[ci, 2] - a[ci, 2]) + v * (b[ci, 2] - a[ci, 2])
            low = zz <= P[qi, 2] + 1.5
            np.maximum.at(zmax, qi[low], zz[low])
        z = np.where(np.isfinite(zmax), zmax, np.nan)
        # a jump between two neighbouring samples that both have ground
        jump = np.abs(np.diff(z)) > max_jump
        for i in np.flatnonzero(jump) + 1:
            key = round(s[i] / 5)
            if key not in found:
                found[key] = (float(s[i]), lat, float(z[i] - z[i - 1]))
    return sorted(found.values())


def _drop_streaming_mips(payload: bytes, names) -> tuple[bytes, bool]:
    """RuntimeVirtualTextureComponent: remove StreamingTexture (12) and
    StreamLowMips (13). The streaming texture is baked for the original map;
    without it the whole RVT is rendered at runtime from the moved writers."""
    from ..extract.unversioned import Reader
    from .writers import _hdr_for

    r = Reader(payload, 0)
    h = r.header()
    if not {12, 13} <= set(h) or [x for x in h if x < 12] != [0, 4]:
        return payload, False
    p = r.p
    p += 16  # soft object path: two FNames
    n = struct.unpack_from("<i", payload, p)[0]
    p += 4 + n  # + sub-path string
    p += 4  # [4] VirtualTexture (object ref)
    body = payload[r.p : p] + payload[p + 8 :]  # skip [12] and [13] (4 bytes each)
    return _hdr_for([x for x in h if x not in (12, 13)]) + body, True


def verify_wp(
    utoc: str, ws: WPSource, new_pkgs: dict, payloads: dict, rules, path_map: dict | None = None
) -> list[str]:
    from ..extract.bakeddata import read_baked
    from ..extract.pacenote_table import read_pacenote_table

    out = []
    c_ = Container(utoc)
    c_.keep_open = True  # (hundreds of reads; closed with it)

    class _C:  # reads by original path (own level: renamed in the container)
        @staticmethod
        def read(p):
            return c_.read((path_map or {}).get(p, p))

    c = _C()
    bad = 0
    n_patched = 0
    bad_names = collections.Counter()
    for path, pl in payloads.items():
        pk = Package(c.read(path))
        comps = {cc.export for cc in decode_components(pk, rules)}
        want = [
            i
            for i in pl
            if pk.exports[i].name not in SPLINES
            and not pk.exports[i].name.startswith(
                ("WorldPartitionRuntimeSpatialHash", "WorldPartitionRuntimeCellData", "StaticMesh_", "HISM_", "ISM_")
            )  # instance data, no transform
            and not (
                0 <= pk.exports[i].outer < len(pk.exports)
                and pk.exports[pk.exports[i].outer].name.startswith(
                    ("InstancedFoliageActor", "PCGGrassContainer", *PCG_FOREST, "PCGStamp", *ROOTLESS_TREES)
                )
            )
        ]
        n_patched += len(want)
        bad += sum(i not in comps for i in want)
        bad_names.update(
            re.sub(r"(_UAID_\w+|_\d+)+$", "", pk.exports[i].name)
            + " < "
            + re.sub(
                r"(_UAID_\w+|_\d+)+$",
                "",
                pk.exports[pk.exports[i].outer].name if 0 <= pk.exports[i].outer < len(pk.exports) else "-",
            )
            for i in want
            if i not in comps
        )
    out.append(
        f"level: {n_patched} patched components in {len(payloads)} packages, {bad} fail to re-decode"
        + (f" ({', '.join(f'{k} x{v}' for k, v in bad_names.most_common(5))})" if bad else "")
    )
    for path, kind in ws.route_cells.items():
        if kind == "cut":
            continue
        sp = level_splines(Package(c.read(path)))
        out.append(f"route {kind}: " + ", ".join(f"{k}={float(arclength(v)[-1]):.0f}m" for k, v in sp.items()))
    bpk = Package(c.read(ws.baked))
    meshes = read_baked(bpk)
    out.append(
        f"baked: {W.check_baked(bpk)}; triangle indices in range: "
        f"{all((m.indices.max() < len(m.vertices)) if len(m.indices) else True for m in meshes)}"
    )
    for key, path in ws.tables.items():
        out.append(f"pacenotes {key}: {len(read_pacenote_table(Package(c.read(path))))} rows")
    return out
