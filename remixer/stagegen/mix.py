# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Several base-game levels as one source (mixing stages).

The levels' routes are joined into one route (the host's first), so a
position along it (station) says which level a piece comes from. Everything
of a foreign level is told apart from the host's by:

  * stations: each level's stations shifted by its offset (the jump between
    the routes counts as distance, so they never overlap)
  * cut indices: each level's cuts follow the previous level's
  * tile keys: (iy + 1000 * source, ix), since levels of one rally share the
    tile grid and its keys
  * layers: a foreign level's pieces live in layers after the host's (layer
    = a set of cells; the host's are its own cells and their copies)

Levels keep their own coordinates and tile grids (one rally shares them;
other rallies differ): each piece is moved from its own level's frame.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

import numpy as np

from .model import SourceStage
from .tiles import Cut, Range, TileGrid, find_cuts, make_ranges

TILE_SRC = 1000  # tile key row offset per source


def tile_key(src: int, key) -> tuple:
    return (int(key[0]) + TILE_SRC * src, int(key[1]))


def tile_src(key) -> tuple[int, tuple]:
    """(source, plain tile key) of a mixed tile key."""
    s = (int(key[0]) + TILE_SRC // 2) // TILE_SRC
    return s, (int(key[0]) - TILE_SRC * s, int(key[1]))


@dataclass
class Mix:
    stage: SourceStage  # the joined route (host first); name = the host level's
    sources: list  # WPSource per level
    grids: list  # TileGrid per level (equal for one rally)
    starts: list[int]  # first point of each level in stage.points
    s_off: list[float]  # station offset of each level
    s_end: list[float]  # last station of each level (joined frame)
    cuts: list[Cut]
    cut_src: list[int]
    cut_off: list[int]  # first cut index of each level
    ranges: list[Range] = field(default_factory=list)
    layer_src: dict = field(default_factory=dict)  # layer -> source (set when a layout is chosen)

    def src_of_station(self, s) -> np.ndarray:
        return np.searchsorted(np.asarray(self.s_off[1:]), np.asarray(s), side="right")

    def level_of_cut(self, i: int) -> str:
        return self.sources[self.cut_src[i]].stage.name


def combine(sources, grids, step: float, min_len: float, max_len: float) -> Mix:
    """Join the levels (WPSource, host first) into one source with cuts and ranges."""
    for g in grids[1:]:
        # each level keeps its own grid (origins differ between rallies); joins
        # only need the same tile size (pieces turn in steps of 90 degrees)
        if g.cell != grids[0].cell:
            raise ValueError(f"mixed levels need the same tile size ({g.cell:.0f} m vs {grids[0].cell:.0f} m)")
    pts = np.vstack([ws.stage.points for ws in sources])
    wid = np.concatenate([ws.stage.width for ws in sources])
    host = sources[0].stage
    stage = SourceStage(host.name, host.location, host.surface, pts, wid, [], host.source_id)
    starts = list(np.cumsum([0] + [len(ws.stage.points) for ws in sources[:-1]]))
    s_off = [float(stage.station[i0]) for i0 in starts]
    s_end = [s_off[k] + float(ws.stage.station[-1]) for k, ws in enumerate(sources)]
    cuts, cut_src, cut_off, ranges = [], [], [], []
    for k, (ws, g) in enumerate(zip(sources, grids)):
        c_k = find_cuts(ws.stage, g, step)
        r_k = make_ranges(ws.stage, g, c_k, step, min_len, max_len)
        off = len(cuts)
        cut_off.append(off)
        cuts += [dataclasses.replace(c, s=c.s + s_off[k]) for c in c_k]
        cut_src += [k] * len(c_k)
        for r in r_k:
            ranges.append(Range(r.id, r.a + off, r.b + off, frozenset(tile_key(k, t) for t in r.tiles), r.seg))
    return Mix(stage, list(sources), list(grids), starts, s_off, s_end, cuts, cut_src, cut_off, ranges)


def concat_sequence(mix: Mix, max_len: float, bounds=None) -> list[tuple[int, int, bool]]:
    """Every level whole, one after the other: consecutive cuts merged into
    pieces of up to max_len (fewer joins). bounds: per level (first cut, last
    cut) as indices of that level's own cuts (None: start and finish)."""
    have = {(r.a, r.b) for r in mix.ranges}
    seq = []
    for k in range(len(mix.sources)):
        lo = mix.cut_off[k]
        hi = (mix.cut_off[k + 1] if k + 1 < len(mix.cut_off) else len(mix.cuts)) - 1
        if bounds and bounds[k]:
            lo, hi = mix.cut_off[k] + bounds[k][0], mix.cut_off[k] + bounds[k][1]
        a = lo
        while a < hi:
            b = a + 1
            while b < hi and (a, b + 1) in have and mix.cuts[b + 1].s - mix.cuts[a].s <= max_len:
                b += 1
            if (a, b) not in have:
                raise ValueError(f"{mix.sources[k].stage.name}: no piece for cuts {a - lo}-{b - lo}")
            seq.append((a, b, False))
            a = b
    return seq


def best_concat(mix: Mix, cfg, sequence_state, tries: int = 6):
    """The concatenation with the gentlest hand-overs between the levels: each
    level may end a few cuts before its finish and the next start a few cuts
    after its start (pieces turn only in steps of 90 degrees to keep the tile
    grids aligned, so the kink there depends on these cuts; starting past a
    level's start piece also leaves out its start area, which lies on the
    level's backdrop terrain, which is not brought along). -> (sequence, state,
    warnings, chosen bounds)."""
    import itertools

    n = len(mix.sources)
    n_cuts = [(mix.cut_off[k + 1] if k + 1 < n else len(mix.cuts)) - mix.cut_off[k] for k in range(n)]
    options = []
    for k in range(n):
        firsts = [0] if k == 0 else list(range(1, min(1 + tries, n_cuts[k] - 2)))
        lasts = [n_cuts[k] - 1] if k == n - 1 else list(range(n_cuts[k] - 1, max(n_cuts[k] - 1 - tries, 1), -1))
        options.append([(f, la) for f in firsts for la in lasts if la - f >= 2])
    best = None
    for bounds in itertools.product(*options):
        try:
            seq = concat_sequence(mix, cfg.max_len, list(bounds))
            st, warns = sequence_state(mix.stage, mix.ranges, mix.cuts, cfg, seq, ends_inside=True)
        except ValueError:
            continue
        close = sum("comes within" in w for w in warns)
        sharp = sum("stays sharp" in w for w in warns)
        grade = sum("gradient step" in w for w in warns)  # beyond smoothing: the terrain drifts apart
        width = sum("width step" in w for w in warns)
        dropped = sum(b[0] + (n_cuts[k] - 1 - b[1]) for k, b in enumerate(bounds))
        score = (
            sum(abs(x) for x in st.kinks) + 200.0 * close + 150.0 * sharp + 150.0 * grade + 20.0 * width + 5.0 * dropped
        )
        if best is None or score < best[0]:
            best = (score, seq, st, warns, bounds)
    if best is None:
        raise ValueError("no way to chain these levels")
    return best[1:]


def parse_mixed_sequence(text: str, mix: Mix) -> list[tuple[int, int, bool]]:
    """'0-1 7-11 North:0-3 North:3-8r 18-19': a token 'X:a-b' takes cuts a, b
    of the level whose name contains X (case-insensitive), plain tokens the
    host's."""
    out = []
    for tok in text.replace(",", " ").split():
        lvl, colon, rest = tok.rpartition(":")
        k = 0
        if colon:
            hits = [i for i, ws in enumerate(mix.sources) if lvl.lower() in ws.stage.name.lower()]
            if len(hits) != 1:
                raise ValueError(f"sequence: {tok!r}: {lvl!r} matches {len(hits)} of the mixed levels")
            k = hits[0]
        rev = rest.endswith("r")
        a, _, b = rest.rstrip("r").partition("-")
        if not (a.isdigit() and b.isdigit()):
            raise ValueError(f"sequence: {tok!r} is not like 7-11, 2-7r or North:2-7")
        out.append((int(a) + mix.cut_off[k], int(b) + mix.cut_off[k], rev))
    return out


def assign_layers(mix: Mix, states) -> None:
    """Foreign pieces into layers after the host's (their tiles are their own
    level's cells): layer = host layers + the piece's layer among its level's."""
    host_layers = 1 + max((s.layer for s in states if mix.cut_src[s.rng.a] == 0), default=0)
    base = {0: 0}
    nxt = host_layers
    for k in range(1, len(mix.sources)):
        mine = [s for s in states if mix.cut_src[s.rng.a] == k]
        base[k] = nxt
        nxt += 1 + max((s.layer for s in mine), default=-1) if mine else 0
    for s in states:
        k = mix.cut_src[s.rng.a]
        s.layer = base[k] + s.layer
        mix.layer_src[s.layer] = k
    for lay in range(nxt):
        mix.layer_src.setdefault(lay, 0)


def _import_keys(pk) -> list:
    """Per import of a zen package: (imported package name, public export hash),
    comparable across packages (the import values index per-package tables)."""
    import struct

    ipn = pk.imported_package_names()
    hs = struct.unpack_from(f"<{(pk.import_map_off - pk.imported_hashes_off) // 8}Q", pk.d, pk.imported_hashes_off)
    out = []
    for imp in pk.imports:
        if imp >> 62 == 2:  # package import: (imported package index << 32) | hash index
            out.append((ipn[(imp >> 32) & 0x3FFFFFFF], hs[imp & 0xFFFFFFFF]))
        else:
            out.append((f"t{imp >> 62}", imp & ((1 << 62) - 1)))
    return out


def remap_baked_meshes(fpk, hpk, meshes, host_level: str, host_groups: set, default_group: int):
    """Collision meshes of another level's baked data, referencing the host's
    package: physical material imports (same asset, else same name, else the
    host's PM_WallBasic), the soft path to their actor (the host level: the
    actor's cell is renamed into the new level with it), collision group
    (kept if the host has it). -> (meshes, materials not in the host)."""
    fk, hk = _import_keys(fpk), _import_keys(hpk)
    by_key = {k: i for i, k in enumerate(hk)}
    by_name = {k[0].rsplit("/", 1)[-1]: i for i, k in enumerate(hk) if k[0].startswith("/Game/")}
    fallback = by_name.get("PM_WallBasic", next(iter(by_name.values()), 0))
    lp = (hpk.names.index(f"/Game/Levels/{host_level}"), 0)
    ln = (hpk.names.index(host_level), 0)
    out, missing = [], set()
    for m in meshes:
        ref = m.material_ref
        if ref < 0:
            key = fk[-ref - 1]
            i = by_key.get(key)
            if i is None:
                i = by_name.get(key[0].rsplit("/", 1)[-1])
            if i is None:
                missing.add(key[0].rsplit("/", 1)[-1])
                i = fallback
            ref = -(i + 1)
        group = m.group if m.group in host_groups else default_group
        out.append(dataclasses.replace(m, material_ref=ref, soft_pkg=lp, soft_asset=ln, group=group))
    return out, missing


__all__ = ["Mix", "TileGrid", "assign_layers", "combine", "concat_sequence", "parse_mixed_sequence", "tile_key"]
