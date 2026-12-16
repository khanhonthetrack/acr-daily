# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-FileCopyrightText: 2026 iceone88
# SPDX-License-Identifier: GPL-3.0-or-later AND MIT

"""acr-stagegen command line.

python -m stagegen.cli generate --fake --length 10000 --seed 3 --out out/
python -m stagegen.cli generate --location WrcgEs --length 8000 --seed 1 --out out/
python -m stagegen.cli list
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from .connector import max_abs_grade
from .fake import fake_location, self_clear
from .layout import build_layout, to_json
from .search import SearchConfig, search


def plot_layout(*args, **kw):
    """PNG preview (matplotlib, optional: release builds leave it out; the GUI draws its own)."""
    try:
        from .plot import plot_layout as _p
    except ImportError:
        return
    _p(*args, **kw)


from .segments import CutConfig, cut_stage

# Real roads are twistier than the synthetic ones: accept cuts on gentler
# curves (R > 120 m) and slightly less steady grades.
REAL_CUT = CutConfig(max_curvature=1 / 120, max_grade_change=0.04, window_m=20.0)


def _list(a) -> int:
    from .extract.iostore import GameFS
    from .extract.real import DEFAULT_PAKS, find_levels

    fs = GameFS(a.paks or DEFAULT_PAKS, include_mods=True)
    for lv in find_levels(fs):
        c, _ = fs.index[lv]
        comp = "compressed" if any(b.method for b in c.blocks[:1]) else "uncompressed"
        print(f"{os.path.basename(lv)[:-5]:40s} {os.path.basename(c.utoc):34s} {comp}")
    return 0


# Single-level builds: shorter segments so a 6-7 km stage still recombines,
# with the opening/closing segments anchored to the real start and finish.
BUILD_CUT = CutConfig(
    max_curvature=1 / 90, max_grade_change=0.05, window_m=16.0, min_len=200.0, max_len=700.0, anchor_ends=True
)


def _segments(a) -> int:
    """The level's pieces between tile crossings, for --sequence."""
    import contextlib
    import io
    import json
    from .build import writers as W
    from .extract.iostore import base_game_fs
    from .extract.real import DEFAULT_PAKS, load_wp_source
    from .extract.zen import Package
    from .tiles import TileGrid, TileSearchConfig, find_cuts, make_ranges, segment_table

    def extract_table():
        fs = base_game_fs(a.paks or DEFAULT_PAKS)
        ws = load_wp_source(fs, a.level)
        meshes, *_ = W.read_baked_raw(Package(fs.read(ws.baked)))
        grid = TileGrid.from_baked(meshes)
        cuts = find_cuts(ws.stage, grid, 2.0)
        cfg = TileSearchConfig(min_len=_min_piece(a))
        ranges = make_ranges(ws.stage, grid, cuts, 2.0, cfg.min_len, cfg.max_len)
        return segment_table(ws.stage, ranges, cuts)

    if a.json:
        # GUI mode needs stdout to contain exactly one JSON document. The
        # extraction helpers print useful diagnostics for interactive CLI use;
        # keep those out of the machine-readable response (errors still surface).
        with contextlib.redirect_stdout(io.StringIO()):
            tab = extract_table()
        print(json.dumps(tab, separators=(",", ":")))
        return 0

    tab = extract_table()
    final_cut = len(tab["cuts"]) - 1
    print(
        f"{a.level}: cuts 0 (start) .. {final_cut} (finish); a sequence starts with 0-N and ends with N-"
        f"{final_cut}; 'r' drives a piece backwards"
    )
    for p in tab["pieces"]:
        print(f"  {p['id']:>7}  {p['length']:6.0f} m" + ("" if p["reversible"] else "   (start/finish, forwards only)"))
    return 0


# rallies where repeated pieces (copied cells) are new: one long test stage hung
# ACR on the loading screen, short ones load; see docs/IDEAS.md
REPEAT_CAUTION_RALLIES = ("Greece", "Sweden", "MonteCarlo")


def _short(level: str) -> str:
    """'WalesS3HafrenNorth' -> 'HafrenNorth' (the stage part of a level name)."""
    import re

    m = re.match(r"[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+(.*)$", level)
    return m.group(1) if m and m.group(1) else level


def _pretty(level: str) -> str:
    """WalesS4HafrenSouth -> Hafren South"""
    import re

    m = re.match(r"[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+(.*)$", level)
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", m.group(1) if m and m.group(1) else level)


def _own_name(a) -> str:
    """Level name of a generated stage: unique per source, seed and length; it
    must not end in digits (FNames store a trailing _N as a number) and must
    not contain the source level name (that gets renamed)."""
    import re

    m = re.match(r"[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+(.*)$", a.level)
    short = m.group(1) if m and m.group(1) else re.sub(r"\d", "", a.level)
    if getattr(a, "pacenotes", ""):  # a road written as pacenotes: by the notes
        return f"SGN{_fnv_tag(' '.join(a.pacenotes.lower().split()))}{short}"
    if getattr(a, "synthetic_middle", 0):  # generated road: by seed and its length
        return f"SGG{a.seed}L{int(a.synthetic_middle)}{short}"
    if getattr(a, "code", None):
        return f"SGC{_code_tag(a)}{short}"
    if getattr(a, "sequence", None):
        return f"SGQ{_seq_tag(a)}{short}"
    uses = getattr(a, "max_uses", 1)
    return f"SG{a.seed}L{int(a.length)}" + (f"U{uses}" if uses > 1 else "") + _piece_tag(a, "P") + short


def _min_piece(a) -> float:
    """Shortest piece (m) for the search: --min-piece, else the default (250 m)."""
    from .tiles import TileSearchConfig

    v = getattr(a, "min_piece", None)
    return TileSearchConfig.min_len if v is None else max(0.0, float(v))


def _piece_tag(a, sep: str) -> str:
    """Name/folder suffix of a search with a non-default shortest piece ("" for the default)."""
    from .tiles import TileSearchConfig

    m = _min_piece(a)
    return "" if m == TileSearchConfig.min_len else f"{sep}{int(round(m))}"


def _fnv_tag(text: str) -> str:
    """FNV-1a 32-bit of the text, as hex (the GUI computes the same)."""
    h = 0x811C9DC5
    for b in text.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08X}"


def _seq_tag(a) -> str:
    """Short stable tag of a piece sequence (for names and folders)."""
    return _fnv_tag(" ".join(a.sequence.replace(",", " ").split()))


def _code_tag(a) -> str:
    """Short stable tag of a share code (whitespace removed)."""
    return _fnv_tag("".join(a.code.split()))


def _out_dir(a) -> str:
    if getattr(a, "override", False):
        return os.path.join(a.out, f"{a.level}_seed{a.seed}")
    if getattr(a, "code", None):
        return os.path.join(a.out, f"{a.level}_code{_code_tag(a)}")
    if getattr(a, "pacenotes", ""):
        return os.path.join(a.out, f"{a.level}_notes{_fnv_tag(' '.join(a.pacenotes.lower().split()))}")
    if getattr(a, "synthetic_middle", 0):  # a generated road (the GUI's build_dir does the same)
        return os.path.join(a.out, f"{a.level}_gen{a.seed}L{int(a.synthetic_middle)}")
    # mixed stages: every level in the name (the GUI's build_dir does the same)
    lv = "+".join([a.level, *(getattr(a, "mix", None) or [])])
    if getattr(a, "concat", False):
        # every stage whole: no seed or length involved (and the sequence it
        # chose is set before this is called)
        return os.path.join(a.out, f"{lv}_concat")
    if getattr(a, "sequence", None):
        return os.path.join(a.out, f"{lv}_seq{_seq_tag(a)}")
    uses = getattr(a, "max_uses", 1)
    return os.path.join(
        a.out, f"{lv}_seed{a.seed}_{int(a.length)}m" + (f"_x{uses}" if uses > 1 else "") + _piece_tag(a, "_p")
    )


# A generated road's finish piece (--pacenotes, --synthetic-middle) at least this long: the finish line goes 10 m into
# it (build/gates.py gate_plan force), the stop control as far after it as on the real stage, then road to stop on.
# Fredriksberg's last piece is 59 m: its stop control came 9 m after the finish line, so every run braked too late and
# had the game's 5 s (ACR DAILY 14 Dec 2026). A shorter last piece takes the one before it too (Fredriksberg: 1182 m; the
# others' are 141-392 m, unchanged).
MIN_FINISH_PIECE_M = 100.0


def _finish_cut(cuts) -> int:
    """The cut a generated road's finish piece starts at: the level's last one, or an earlier one while the piece from
    it to the level's end is shorter than MIN_FINISH_PIECE_M (never the first piece's)."""
    k = len(cuts) - 2
    while k > 1 and cuts[-1].s - cuts[k].s < MIN_FINISH_PIECE_M:
        k -= 1
    return k


def _synthetic_middle(a, best):
    """Start piece, a generated road of a.synthetic_middle m, finish piece:
    the finish piece's state gets a new rigid transform (turned about its
    entry and moved to the generated road's end), the layout is the three
    together with pacenotes generated from the new road. Returns (layout,
    join shears per state: none, the joins are exact)."""
    import numpy as np

    from .build.synth import corner_mix, generate_middle, road_widths
    from .geometry import arclength
    from .layout import Layout
    from .model import Pacenote, Piece
    from .pacenotes import generate

    states = list(reversed(list(best.chain())))
    if len(states) != 2:
        raise ValueError("synthetic middle: a start and a finish piece expected")
    st0, st1 = states
    A = np.asarray(st0.piece.points, np.float64)
    B = np.asarray(st1.piece.points, np.float64)

    def dir_at(P, end):
        d = P[-1] - P[-4] if end else P[3] - P[0]
        return float(np.arctan2(d[1], d[0])), float(d[2] / max(np.linalg.norm(d[:2]), 1e-9))

    h0, g0 = dir_at(A, True)
    h1, g1 = dir_at(B, False)
    mix = corner_mix(getattr(a, "corners", "") or "")
    mid = generate_middle(
        A[-1],
        h0,
        g0,
        a.synthetic_middle,
        seed=a.seed,
        mix=mix,
        avoid=A,
        end_grade=g1,
        notes=getattr(a, "pacenotes", "") or None,
    )
    he, _ = dir_at(mid, True)
    dyaw = he - h1
    c, s = np.cos(dyaw), np.sin(dyaw)
    Rz = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    entry = B[0].copy()
    B2 = (B - entry) @ Rz.T + mid[-1]
    st1.piece.points = B2
    st1.piece.translation = (np.asarray(st1.piece.translation, np.float64) - entry) @ Rz.T + mid[-1]
    st1.piece.yaw = float(st1.piece.yaw) + dyaw
    w0 = float(np.asarray(st0.piece.widths)[-1])
    w1 = float(np.asarray(st1.piece.widths)[0])
    w_mean = getattr(a, "road_width", 0) or float(np.median(np.asarray(st0.piece.widths)))
    conn = Piece("connector", mid, road_widths(mid, w_mean, getattr(a, "road_width_var", 0.15), w0, w1, a.seed))
    pieces = [st0.piece, conn, st1.piece]
    cl = np.vstack([A, mid[1:], B2[1:]])
    widths = np.concatenate([np.asarray(st0.piece.widths), conn.widths[1:], np.asarray(st1.piece.widths)[1:]])
    ranges, s0 = [], 0.0
    for p in pieces:
        L = float(arclength(np.asarray(p.points))[-1])
        ranges.append((s0, s0 + L))
        s0 += L
    notes = [Pacenote(n.s, n.text, "generated") for n in generate(cl, 2.0)]
    return Layout(pieces, cl, widths, notes, ranges), [[], []]


def _build_wp(a, paks: str) -> int:
    """Base-game World Partition level: tile-aligned recombination."""
    from .build import writers as W
    from .build.wp import build_wp_stage
    from .extract.iostore import base_game_fs
    from .extract.real import load_wp_source
    from .extract.zen import Package
    from .progress import progress
    from .tiles import TileGrid, TileSearchConfig, find_cuts, make_ranges, tile_search

    progress(0.0, "reading the game files")
    fs = base_game_fs(paks)
    ws = load_wp_source(fs, a.level)
    progress(0.08, "searching a layout")
    st = ws.stage
    meshes, *_ = W.read_baked_raw(Package(fs.read(ws.baked)))
    grid = TileGrid.from_baked(meshes)
    cuts = find_cuts(st, grid, 2.0)
    cfg = TileSearchConfig(
        target_length=a.length, seed=a.seed, max_uses=max(1, getattr(a, "max_uses", 1)), min_len=_min_piece(a)
    )
    # a given sequence or share code may name any piece between two crossings
    # (shorter ones too: the player chose it, or it was built with a smaller
    # --min-piece); the search keeps the shortest piece
    named = bool(getattr(a, "share", None) or getattr(a, "sequence", None) or getattr(a, "concat", False))
    ranges = make_ranges(st, grid, cuts, 2.0, 0.0 if named else cfg.min_len, cfg.max_len)
    mix = None
    if getattr(a, "mix", None):
        # several levels of one rally as one source (experimental)
        from .mix import combine

        srcs = [ws] + [load_wp_source(fs, lv) for lv in a.mix]
        grids = [grid] + [TileGrid.from_baked(W.read_baked_raw(Package(fs.read(s.baked)))[0]) for s in srcs[1:]]
        mix = combine(srcs, grids, 2.0, 0.0, cfg.max_len)
        st, cuts, ranges = mix.stage, mix.cuts, mix.ranges
        if getattr(a, "concat", False):
            from .mix import best_concat
            from .tiles import sequence_state as _seq_state

            cfg.max_uses = 99  # as for any given sequence: a level may cross its own tiles
            seq, _, _, bounds = best_concat(mix, cfg, _seq_state)
            print(f"concatenation: each level from/to its cuts {list(bounds)} (gentlest hand-overs)")
            a.sequence = " ".join(
                ("" if mix.cut_src[x] == 0 else _short(mix.level_of_cut(x)) + ":")
                + f"{x - mix.cut_off[mix.cut_src[x]]}-{y - mix.cut_off[mix.cut_src[x]]}"
                for x, y, _ in seq
            )
        print(
            f"mixed levels: {', '.join(s.stage.name for s in srcs)} ({len(cuts)} cuts, {len(ranges)} pieces)"
            + (f"; sequence {a.sequence}" if getattr(a, "sequence", None) else "; searching a layout across them")
        )
    print(
        f"{st.name}: {(len(st.points) - 1) * 2 / 1000:.2f} km, {len(grid.tiles)} tiles of {grid.cell:.0f} m, "
        f"{len(cuts) - 2} usable tile crossings, {len(ranges)} candidate pieces"
    )
    t = time.time()
    if getattr(a, "share", None):
        from .sharecode import ShareCodeError, fingerprint, to_mixed_sequence, to_sequence

        srcs_ = [ws.stage] if mix is None else [s.stage for s in mix.sources]
        for s_, fp_ in zip(srcs_, (a.share.fingerprint, *a.share.mix_fingerprints)):
            if fingerprint(s_) != fp_:
                print(
                    f"warning: share code: {s_.name}'s data differs from where the code was made "
                    "(game update or different version); the result may differ"
                )
        try:
            if mix is None:
                seq = to_sequence(a.share.pieces, [c.s for c in cuts])
            else:
                seq = to_mixed_sequence(a.share, [c.s for c in cuts], mix.cut_src, mix.cut_off, mix.s_off)
        except ShareCodeError as e:
            print(f"error: share code: {e}")
            return 1

        def _tok(x, y, r):
            k = 0 if mix is None else mix.cut_src[x]
            o = 0 if mix is None else mix.cut_off[k]
            return (f"{mix.level_of_cut(x)}:" if k else "") + f"{x - o}-{y - o}{'r' if r else ''}"

        a.sequence = " ".join(_tok(*t) for t in seq)
        print(f"share code -> pieces {a.sequence}")
    if getattr(a, "synthetic_middle", 0) and not getattr(a, "sequence", None):
        # the level's first and last piece; the generated road goes in between (their start and finish lines are
        # brought onto them: build/gates.py)
        a.sequence = f"0-1 {_finish_cut(cuts)}-{len(cuts) - 1}"
    if getattr(a, "sequence", None):
        # a given piece sequence instead of the search (e.g. one hard piece many
        # times for practice): as many uses as the sequence needs
        from .tiles import parse_sequence, sequence_state

        cfg.max_uses = 99
        try:
            if mix is not None:
                from .mix import assign_layers, parse_mixed_sequence

                seq_ = parse_mixed_sequence(a.sequence, mix)
                best, warns = sequence_state(st, ranges, cuts, cfg, seq_, ends_inside=True)
                assign_layers(mix, list(best.chain()))
            else:
                seq_ = parse_sequence(a.sequence)
                best, warns = sequence_state(st, ranges, cuts, cfg, seq_)
        except ValueError as e:
            print(f"error: {e}")
            return 1
        for w in warns:
            print("warning:", w)
        short = [
            f"{x}-{y} ({cuts[y].s - cuts[x].s:.0f} m)"
            for x, y, _ in seq_
            if cuts[y].s - cuts[x].s < TileSearchConfig.min_len and cuts[x].kind == cuts[y].kind == "cross"
        ]
        if short:
            print(
                f"warning: pieces shorter than {TileSearchConfig.min_len:.0f} m are experimental "
                f"(joins close together): {', '.join(short)}"
            )
    else:
        # (mixed levels: from the host's start to the host's finish, the other
        # levels' pieces in between from crossing to crossing: their start and
        # finish areas, whose ground is in their main levels, stay out)
        best = tile_search(st, ranges, cuts, cfg, finish=None if mix is None else mix.cut_off[1] - 1)
        if best is not None and mix is not None:
            from .mix import assign_layers

            assign_layers(mix, list(best.chain()))
    if best is None:
        src_km = (len(st.points) - 1) * 2 / 1000
        uses = max(1, getattr(a, "max_uses", 1))
        hint = (
            f"{a.level} has only {src_km:.1f} km of road and every section is used at most {uses}x, "
            f"so stages are limited to about {0.9 * uses * src_km:.1f} km; use a lower --length, a higher "
            f"--max-uses or a bigger level"
            if a.length > 0.9 * uses * src_km * 1000
            else "try another --seed or a slightly different --length"
        )
        print(f"no layout found: {hint}")
        return 1
    # repeated pieces need copies of the level's cells: on these rallies a short
    # stage with one repeat loads, a 13 km one stayed on the loading screen
    # (cause not found yet, see docs/IDEAS.md)
    if a.level.startswith(REPEAT_CAUTION_RALLIES) and any(getattr(s, "layer", 0) for s in best.chain()):
        print(
            f"warning: repeated pieces on {_pretty(a.level)} are new: in one test a long stage with repeats "
            "on Greece did not finish loading in ACR (short ones load). If it hangs, try fewer repeats or "
            "a shorter stage, and please report it."
        )
    # smooth the joins (shear both sides of each kinked join) before the layout
    # is built; the pacenotes around smoothed joins are regenerated
    from .tiles import smooth_layout_points

    if getattr(a, "synthetic_middle", 0):
        layout, shears = _synthetic_middle(a, best)
        regen = {}
    else:
        shears, smoothed = smooth_layout_points(best, cfg)
        regen = {k: reach + 40.0 for k, reach in smoothed.items()}
        layout = build_layout(best, 2.0, regen)
    n_sm = len(regen)
    if n_sm:
        print(f"smoothed {n_sm} join(s); pacenotes there regenerated from the new road")
    if not getattr(a, "sequence", None) and abs(best.length - a.length) > cfg.length_tolerance * a.length:
        print(
            f"note: {a.length / 1000:.1f} km is not achievable from {a.level}; using the closest: "
            f"{best.length / 1000:.2f} km"
        )
    from .geometry import arclength

    order = " ".join(
        f"[generated {float(arclength(p.points)[-1]):.0f} m]"
        if p.segment_id is None
        else ("" if p.segment_id.split("#")[0] == a.level else _short(p.segment_id.split("#")[0]) + ":")
        + p.segment_id.split("#")[1]
        + ("r" if p.reversed else "")
        for p in layout.pieces
    )
    print(
        f"layout {layout.length / 1000:.2f} km in {time.time() - t:.1f}s: pieces {order}, "
        f"kinks {', '.join(f'{k:+.0f}' for k in best.kinks)} deg, {len(layout.pacenotes)} calls"
    )
    # the share code of exactly this stage (pieces by metres on the source route)
    from .sharecode import fingerprint, foliage_flags, from_states

    share_code = from_states(
        a.level,
        list(reversed(list(best.chain()))),
        cuts,
        foliage_flags(
            not getattr(a, "no_forest", False),
            not getattr(a, "no_grass", False),
            not getattr(a, "no_foliage", False),
        ),
        fingerprint(ws.stage),
        mix=mix,
        mix_fps=[fingerprint(s.stage) for s in mix.sources[1:]] if mix is not None else (),
    )
    if getattr(a, "synthetic_middle", 0):
        # a share code describes pieces of the level only: not this stage
        share_code = ""
        print(
            f"synthetic middle: {a.synthetic_middle:.0f} m generated between the start and finish pieces "
            f"(seed {a.seed}); no share code (rebuild with the same --synthetic-middle and --seed)"
        )
    else:
        print(f"share code: {share_code}")
    out = _out_dir(a)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "layout.json"), "w", encoding="utf-8") as f:
        f.write(to_json(layout, {"seed": a.seed, "source": "game", "level": a.level, "share_code": share_code}))
    plot_layout(
        layout, os.path.join(out, "layout.png"), f"{a.level} seed {a.seed}: {layout.length / 1000:.2f} km ({order})", 40
    )
    import ast
    import dataclasses
    from .build.wp import WPConfig

    cfg = WPConfig(
        debug_spawn_s=a.spawn_at,
        debug_no_clip=a.no_clip,
        debug_offset_zero=a.offset_zero,
        debug_offset=None if a.offset is None else tuple(float(v) for v in a.offset.split(",")),
    )
    if not getattr(a, "override", False):
        # its own level and menu entry next to the original stage
        cfg.own_level = _own_name(a)
        if getattr(a, "synthetic_middle", 0):
            kind = "from pacenotes" if getattr(a, "pacenotes", "") else f"generated seed {a.seed}"
        elif getattr(a, "code", None):
            kind = f"shared {_code_tag(a)}"
        elif getattr(a, "concat", False):
            kind = "one after the other"
        elif getattr(a, "sequence", None):
            kind = f"custom {_seq_tag(a)}"
        else:
            kind = f"seed {a.seed}"
        names = _pretty(a.level) + "".join(f" + {_pretty(lv)}" for lv in (getattr(a, "mix", None) or []))
        cfg.display_name = f"{names} · {kind} · {layout.length / 1000:.1f} km"
        # how to build it again (stored with the installed stage: regenerate / load settings)
        cfg.build_params = {
            "level": a.level,
            "length": a.length,
            "seed": a.seed,
            "max_uses": getattr(a, "max_uses", 1),
            "min_piece": _min_piece(a),
            "sequence": getattr(a, "sequence", None) or "",
            "forest": not getattr(a, "no_forest", False),
            "grass": not getattr(a, "no_grass", False),
            "foliage": not getattr(a, "no_foliage", False),
            "code": share_code,
            "mix": list(getattr(a, "mix", None) or []),
            "concat": bool(getattr(a, "concat", False)),
            "synthetic_middle": float(getattr(a, "synthetic_middle", 0) or 0),
        }
    if getattr(a, "synthetic_middle", 0):
        cfg.synthetic_ground = True  # the middle has no tiles: everything along the route is generated
        cfg.synthetic_range = tuple(float(v) for v in layout.piece_ranges[1])
        cfg.synthetic_bend = True  # real road bent onto it (--cfg synthetic_bend=false: the plain generated road)
        cfg.synthetic_road_width = float(getattr(a, "road_width", 0) or 0)  # the bent road scaled to it (0: own)
    if getattr(a, "no_forest", False):
        cfg.forest = "hide"
    if getattr(a, "no_grass", False):
        cfg.grass = "hide"
    if getattr(a, "no_foliage", False):
        cfg.foliage_tool = "hide"
    fields = {f.name for f in dataclasses.fields(WPConfig)}
    for kv in getattr(a, "cfg", []) or []:
        k, _, v = kv.partition("=")
        if k not in fields:
            raise SystemExit(f"--cfg: unknown option {k!r}; known: {', '.join(sorted(fields))}")
        try:
            val = ast.literal_eval({"true": "True", "false": "False"}.get(v.lower(), v))
        except (ValueError, SyntaxError):
            val = v
        setattr(cfg, k, val)
        print(f"  option {k} = {val!r}")
    cfg.join_shears = shears
    rep = build_wp_stage(layout, best, cuts, grid, ws, paks, out, cfg, mix=mix)
    progress(0.99, "finishing")
    try:
        from .build.preview import render_collision

        fwd = next(p for p, k in ws.route_cells.items() if k == "fwd")
        render_collision(
            rep.out_files[0],
            ws.baked,
            fwd,
            os.path.join(out, "collision.png"),
            f"{a.level} seed {a.seed}: built collision (start o, finish #)",
        )
    except Exception:  # noqa: BLE001
        pass  # no matplotlib (release build) / own level (renamed paths): a preview, never a reason to fail
    print(
        f"placed at offset {tuple(float(x) for x in rep.offset)} m; {rep.packages} packages rewritten; moved "
        + ", ".join(f"{k} {v}" for k, v in rep.moved.most_common(12))
    )
    for r in rep.relocated:
        print(f"  relocated {r[0][:40]} {r[1]} m -> {r[2]} m")
    dropped = sum(c[2] for c in rep.clipped)
    total = sum(c[3] for c in rep.clipped)
    print(
        f"tile meshes clipped: {len(rep.clipped)} ({dropped}/{total} triangles hidden); "
        f"baked: {rep.baked_meshes} meshes, {rep.baked_tris} triangles; pacenotes {rep.notes}"
    )
    for c in rep.checks:
        print("  check:", c)
    for f_ in rep.out_files:
        print("  wrote", f_)
    _print_drive_check(rep.out_files)
    return 0


# s: the drive check after a build is a report; past this the build ends without it
DRIVE_CHECK_TIMEOUT = 600.0


def _print_drive_check(out_files, timeout: float | None = None) -> None:
    """Offline drive check of the container just written (see `check`).
    Runs beside the build's end with a time limit: the stage is written
    already, so a check that takes too long (or fails) is reported and the
    build still ends (a player's build stayed at "finishing" for good)."""
    import threading

    utoc = next((f for f in out_files if str(f).endswith(".utoc")), None)
    if utoc is None:
        return
    timeout = DRIVE_CHECK_TIMEOUT if timeout is None else timeout
    res: dict = {}

    def run():
        try:
            res["lines"] = _drive_check_lines(os.path.dirname(str(utoc)))
        except BaseException as e:  # noqa: BLE001 - a report, never a reason to lose the build (SystemExit too)
            res["error"] = e

    th = threading.Thread(target=run, name="drive-check", daemon=True)
    th.start()
    th.join(timeout)
    if th.is_alive():
        print(f"  check: DRIVE CHECK SKIPPED: not done after {timeout:.0f} s (the stage is written)", flush=True)
        return
    if "error" in res:
        e = res["error"]
        print(f"  check: DRIVE CHECK FAILED: {type(e).__name__}: {e}")
        return
    for line in res.get("lines", []):
        print("  check: drive:", line)


def _drive_check_lines(build_dir: str) -> list[str]:
    from .build.drivecheck import drive_check, load_build

    col, routes = load_build(build_dir)
    out = []
    for name, route in routes.items():
        rep = drive_check(col, route)
        out += [f"{name}: {line}" for line in rep.lines]
    return out


def _check(a) -> int:
    from .build.drivecheck import drive_check, load_build

    if getattr(a, "seen", None):  # what is drawn: the road on top, nothing in the air, no holes (visualcheck.py)
        from .build.visualcheck import audit
        from .extract.iostore import base_game_fs
        from .extract.real import DEFAULT_PAKS

        res = audit(a.build_dir, base_game_fs(a.paks or DEFAULT_PAKS), a.seen)
        for line in res["lines"]:
            print("  seen:", line)
        return 1 if res["road"] or res["over"] or res["floating"] else 0
    col, routes = load_build(a.build_dir)
    bad = False
    for name, route in routes.items():
        rep = drive_check(col, route, step=a.step)
        bad |= not rep.ok
        print(f"{name} ({rep.length:.0f} m):")
        for line in rep.lines:
            print("  check:", line)
        if a.surfaces:
            for s0, s1, mat, actor in rep.surfaces:
                print(f"    {s0:7.1f}-{s1:7.1f} m  {mat}  {actor}")
    return 1 if bad else 0


def _stop_game() -> None:
    """ACR keeps the mod container open; close it before overwriting."""
    import subprocess

    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq acr.exe"], capture_output=True, text=True).stdout
    if "acr.exe" in out.lower():
        print("closing ACR (it holds the installed container open)")
        subprocess.run(["taskkill", "/F", "/IM", "acr.exe"], capture_output=True)
        time.sleep(3)


def _build(a) -> int:
    if getattr(a, "code", None):
        # a share code fixes the level, the pieces (snapped to cuts once the
        # level is read, in _build_wp) and the foliage
        from .sharecode import ShareCodeError, decode

        try:
            a.share = decode(a.code)
        except ShareCodeError as e:
            print(f"error: share code: {e}")
            return 1
        a.level = a.share.level
        a.mix = list(a.share.mix) or None
        a.concat = False
        a.no_forest, a.no_grass, a.no_foliage = (not a.share.forest, not a.share.grass, not a.share.foliage_tool)
        a.sequence = None
    rc = _build_impl(a)
    if rc == 0 and (a.install or a.launch):
        from .progress import progress

        progress(1.0, "installing into the game")
        _stop_game()
        a.build_dir = _out_dir(a)
        rc = _install(a)
        if rc == 0 and a.launch:
            os.startfile("steam://rungameid/3917090")
            print("launched ACR")
    return rc


def _build_impl(a) -> int:
    from .build.stage import build_stage
    from .extract.iostore import base_game_fs
    from .extract.real import DEFAULT_PAKS, load_location

    paks = a.paks or DEFAULT_PAKS
    fs = base_game_fs(paks)
    if any(p.startswith(f"acr/Content/Levels/{a.level}/_Generated_/") for p in fs.index):
        return _build_wp(a, paks)
    stages = [s for s in load_location(a.level, paks) if s.name == a.level]
    if not stages:
        print(f"level {a.level!r} not found or not readable (try `list`)")
        return 1
    st = stages[0]
    segs = cut_stage(st, BUILD_CUT)
    print(f"{st.name}: {(len(st.points) - 1) * 2 / 1000:.2f} km, {len(segs)} segments")
    cfg = SearchConfig(
        target_length=a.length,
        seed=a.seed,
        corridor_half_width=a.corridor,
        start_segment=segs[0].id,
        end_segment=segs[-1].id,
        novelty=25,
        variety=25,
    )
    t = time.time()
    best = search(segs, cfg)
    if best is None:
        print("no layout found; try another --seed or --length")
        return 1
    layout = build_layout(best, cfg.step)
    order = " ".join(
        p.segment_id.split("#")[1] + ("r" if p.reversed else "") for p in layout.pieces if p.kind == "segment"
    )
    print(
        f"layout {layout.length / 1000:.2f} km in {time.time() - t:.1f}s: segments {order}, "
        f"{layout.synthetic_share:.1%} connector, {len(layout.pacenotes)} calls"
    )
    out = os.path.join(a.out, f"{a.level}_seed{a.seed}")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "layout.json"), "w", encoding="utf-8") as f:
        f.write(to_json(layout, {"seed": a.seed, "source": "game", "level": a.level}))
    plot_layout(
        layout,
        os.path.join(out, "layout.png"),
        f"{a.level} seed {a.seed}: {layout.length / 1000:.2f} km ({order})",
        a.corridor,
    )
    rep = build_stage(layout, st, {s.id: s for s in segs}, a.level, paks, out)
    print(
        f"placed at offset {tuple(float(x) for x in rep.offset)} m; moved {sum(rep.moved.values())} actors: "
        + ", ".join(f"{k} {v}" for k, v in rep.moved.most_common(10))
        + f" ... RVT volumes {rep.moved.get('RVT volume', 0)}"
    )
    for r in rep.relocated:
        print(f"  relocated {r[0][:40]} {r[1]} m -> {r[2]} m")
    print(
        f"baked: {rep.baked_meshes} meshes, {rep.baked_tris} triangles + {rep.connector_tris} connector triangles; "
        f"{rep.notes} pacenotes"
    )
    for c in rep.checks:
        print("  check:", c)
    for f_ in rep.out_files:
        print("  wrote", f_)
    _print_drive_check(rep.out_files)
    return 0


def _mods_dir(paks: str | None) -> str:
    from .extract.real import DEFAULT_PAKS

    return os.path.normpath(os.path.join(paks or DEFAULT_PAKS, "~mods"))


def ensure_mods_dir(mods: str) -> None:
    """Create the game's ~mods folder if it is missing (fresh installs have
    none). Earlier versions then copied every file onto a *file* named ~mods
    (issue #2) and failed on every later install; such a file is moved aside
    (it only holds a copy of our own last file)."""
    if os.path.isfile(mods):
        k, aside = 1, mods + ".broken"
        while os.path.exists(aside):
            k += 1
            aside = f"{mods}.broken{k}"
        os.replace(mods, aside)
        print(f"note: a file named ~mods (left by an earlier failed install) was moved to {aside}")
    os.makedirs(mods, exist_ok=True)


def _install(a) -> int:
    import glob
    import shutil

    src = glob.glob(os.path.join(a.build_dir, "*_Stagegen_9_P.utoc"))
    if not src:
        print(f"no built container in {a.build_dir}")
        return 1
    mods = _mods_dir(a.paks)
    ensure_mods_dir(mods)
    base = src[0][:-5]
    name = os.path.basename(base)
    # replace an earlier install of the same stage (same container name)
    for p in glob.glob(os.path.join(mods, name + ".*")):
        os.remove(p)
    for ext in (".utoc", ".ucas", ".pak", ".stagegen.json"):
        if os.path.exists(base + ext):
            # the full target path: copying "into" a missing folder made a file of it
            shutil.copy2(base + ext, os.path.join(mods, name + ext))
            print("installed", os.path.join(mods, name + ext))
    # the map of the stage, for the GUI's list of installed stages (the game ignores it)
    lay = os.path.join(a.build_dir, "layout.json")
    if os.path.exists(lay) and os.path.exists(base + ".stagegen.json"):
        shutil.copy2(lay, os.path.join(mods, name + ".layout.json"))
    return _refresh_tables(a)


def _refresh_tables(a) -> int:
    from .build.tables import write_tables_container
    from .extract.real import DEFAULT_PAKS

    for n in write_tables_container(os.path.normpath(a.paks or DEFAULT_PAKS)):
        print("menu:", n)
    return 0


def _tables(a) -> int:
    """Our menu tables hold a copy of other mods' menu rows: rewrite them when those mods
    changed (added, updated, removed), so we never show another mod's stale state."""
    import subprocess

    from .build.tables import tables_stale
    from .extract.real import DEFAULT_PAKS

    paks = os.path.normpath(a.paks or DEFAULT_PAKS)
    if not (a.force or tables_stale(paks)):
        print("menu tables: up to date")
        return 0
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq acr.exe"], capture_output=True, text=True).stdout
    if "acr.exe" in out.lower():  # it holds the container open; never close the game for this
        print("menu tables: other mods changed, but ACR is running: they are rewritten next time")
        return 0
    print("menu tables: other mods' menu tables changed, rewriting ours")
    return _refresh_tables(a)


def installed_stages(paks: str | None) -> list[str]:
    """Container names of installed generated stages (without the menu tables)."""
    import glob
    from .build.tables import TABLES_PAK

    return sorted(
        os.path.basename(p)[:-5]
        for p in glob.glob(os.path.join(_mods_dir(paks), "*_Stagegen_9_P.utoc"))
        if os.path.basename(p)[:-5] != TABLES_PAK
    )


def _uninstall(a, quiet: bool = False) -> int:
    """Remove one installed stage (a.stage: level name or container name) or all."""
    import glob
    from .build.tables import OLD_TABLES_PAKS, TABLES_PAK

    want = getattr(a, "stage", None)
    removed = 0
    for name in installed_stages(a.paks):
        if want and want not in (name, name.removeprefix("pakchunk99-").removesuffix("_Stagegen_9_P")):
            continue
        for p in glob.glob(os.path.join(_mods_dir(a.paks), name + ".*")):
            os.remove(p)
            removed += 1
            if not quiet:
                print("removed", p)
    if not want:
        for t in (TABLES_PAK, *OLD_TABLES_PAKS):
            for p in glob.glob(os.path.join(_mods_dir(a.paks), t + ".*")):
                os.remove(p)
    if not quiet and not removed:
        print("nothing to remove")
    return _refresh_tables(a) if want else 0


def main(argv=None):
    # stage names contain "·": a console or pipe in a code page that lacks it
    # (cp932 on Japanese Windows, issue #3) would fail on the first print
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="acr-stagegen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate a new stage layout")
    src = g.add_mutually_exclusive_group(required=True)
    src.add_argument("--fake", action="store_true", help="use synthetic source stages")
    src.add_argument("--location", help="level name prefix to recombine, e.g. WrcgEs")
    g.add_argument("--paks", help="path to acr/Content/Paks (default: the install this tool lives in)")
    g.add_argument("--length", type=float, default=10_000)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--no-reverse", action="store_true")
    g.add_argument("--corridor", type=float, default=35.0, help="scanned corridor half-width (m)")
    g.add_argument("--out", default="out")
    ls = sub.add_parser("list", help="list stage levels found in the install")
    ls.add_argument("--paks")
    b = sub.add_parser("build", help="generate a stage from one level and build an installable mod container")
    b.add_argument("--level", default="WrcgEsSS1", help="stage level to recombine and replace")
    b.add_argument("--paks")
    b.add_argument("--length", type=float, default=5500)
    b.add_argument(
        "--max-uses",
        type=int,
        default=1,
        help="how often a tile may appear (>1: repeated tiles for stages longer than the source)",
    )
    b.add_argument(
        "--sequence",
        default=None,
        metavar="PIECES",
        help="build exactly these pieces instead of searching, e.g. '0-1 7-11 7-11 7-11 18-19' "
        "(cut indices from `segments`; 'r' = backwards); repeats allowed",
    )
    b.add_argument(
        "--synthetic-middle",
        type=float,
        default=0.0,
        metavar="METRES",
        help="experimental: the level's start and finish pieces with a generated road of this length in between "
        "(straights and corners drawn by --seed, pacenotes from the new road; ground, collision and the visible "
        "road generated)",
    )
    b.add_argument(
        "--pacenotes",
        default="",
        metavar="NOTES",
        help="experimental: the generated road written as pacenotes, e.g. 'L4 long into R2 tightens 100 crest R5' "
        "(L/R 1-6, long, short, tightens, opens, into, straights in m, crest, dip); sets --synthetic-middle",
    )
    b.add_argument(
        "--road-width",
        type=float,
        default=0.0,
        metavar="M",
        help="generated road: mean width (default: the stage's own road, bent onto it)",
    )
    b.add_argument(
        "--road-width-var",
        type=float,
        default=0.15,
        metavar="FRACTION",
        help="generated road: how much its width varies along the road (0.15 = about +-15 %%)",
    )
    b.add_argument(
        "--corners",
        default="",
        metavar="MIX",
        help="generated road: share of corners, e.g. slow:20,medium:50,fast:30 (slow 1-2, medium 3-4, fast 5-6)",
    )
    b.add_argument(
        "--code",
        default=None,
        metavar="R2:...",
        help="rebuild the stage of a share code (sets the level, pieces and foliage; every build prints its own code)",
    )
    b.add_argument(
        "--mix",
        action="append",
        default=None,
        metavar="LEVEL",
        help="experimental: also take pieces from this level of the same rally (pieces 'North:3-6' in --sequence)",
    )
    b.add_argument(
        "--concat", action="store_true", help="experimental (with --mix): drive every level whole, one after the other"
    )
    sg = sub.add_parser("segments", help="list a level's pieces (for --sequence); --json for tools")
    sg.add_argument("--level", required=True)
    sg.add_argument("--paks")
    sg.add_argument("--json", action="store_true")
    for p in (b, sg):
        p.add_argument(
            "--min-piece",
            type=float,
            default=None,
            metavar="M",
            help="experimental: shortest piece the search uses, in m (default 250); "
            "shorter pieces give more joins close together",
        )
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--corridor", type=float, default=35.0)
    b.add_argument("--out", default="out")
    b.add_argument(
        "--spawn-at", type=float, default=None, help="test builds: spawn the car this many metres along the route"
    )
    b.add_argument("--install", action="store_true", help="install into ~mods after building (closes ACR if running)")
    b.add_argument("--launch", action="store_true", help="install and start ACR through Steam")
    b.add_argument("--no-clip", action="store_true", help="test builds: leave track meshes unclipped")
    b.add_argument("--offset-zero", action="store_true", help="test builds: build on top of the original map")
    b.add_argument("--offset", default=None, help="test builds: placement offset x,y,z in metres")
    for kind, what in (
        ("forest", "forest trees"),
        ("grass", "grass, branches and rocks"),
        ("foliage", "foliage-tool grass"),
    ):
        b.add_argument(f"--no-{kind}", action="store_true", help=f"leave out the {what} (performance)")
    b.add_argument(
        "--cfg",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="set any build option (see WPConfig), e.g. --cfg seam_width=40 --cfg filler=False",
    )
    ins = sub.add_parser("install", help="copy a built stage container into acr/Content/Paks/~mods")
    ins.add_argument("build_dir", help="folder written by `build`, e.g. out/WrcgEsSS1_seed0")
    ins.add_argument("--paks")
    uni = sub.add_parser("uninstall", help="remove installed generated stages (all, or --stage NAME)")
    uni.add_argument("--paks")
    uni.add_argument("--stage", help="level name of one installed stage, e.g. SG1L4500HafrenSouth")
    lsi = sub.add_parser("installed", help="list installed generated stages")
    lsi.add_argument("--paks")
    tbl = sub.add_parser(
        "tables", help="rewrite the menu tables if other mods' menu tables changed since (the GUI does this at start)"
    )
    tbl.add_argument("--paks")
    tbl.add_argument("--force", action="store_true", help="rewrite them in any case")
    chk = sub.add_parser(
        "check", help="offline drive check of a built stage: holes, steps and surface under the wheels (no game needed)"
    )
    chk.add_argument("build_dir", help="folder written by `build`")
    chk.add_argument("--step", type=float, default=0.25, help="probe spacing along the route (m)")
    chk.add_argument("--seen", default=None, metavar="LEVEL", help="check what is drawn instead, against the level it was made from")
    chk.add_argument("--paks", default=None)
    chk.add_argument("--surfaces", action="store_true", help="also list the surface runs under the route line")
    b.add_argument(
        "--override", action="store_true", help="replace the original stage instead of adding a new one (old behaviour)"
    )
    a = ap.parse_args(argv)
    if getattr(a, "pacenotes", ""):
        # a road written as pacenotes: its length follows from them
        from .build.synth import pacenote_plan

        try:
            a.synthetic_middle = float(len(pacenote_plan(a.pacenotes)[0]) * 2.0)
        except ValueError as e:
            raise SystemExit(f"--pacenotes: {e}") from None
    if a.cmd == "install":
        return _install(a)
    if a.cmd == "check":
        return _check(a)
    if a.cmd == "uninstall":
        _stop_game()
        return _uninstall(a)
    if a.cmd == "tables":
        return _tables(a)
    if a.cmd == "installed":
        import json

        for name in installed_stages(a.paks):
            meta = os.path.join(_mods_dir(a.paks), name + ".stagegen.json")
            info = json.load(open(meta, encoding="utf-8")) if os.path.exists(meta) else {}
            print(
                name.removeprefix("pakchunk99-").removesuffix("_Stagegen_9_P"),
                "|",
                info.get("display", "replaces the original stage"),
            )
        return 0

    if a.cmd == "list":
        return _list(a)
    if a.cmd == "segments":
        return _segments(a)
    if a.cmd == "build":
        return _build(a)

    if a.fake:
        stages, cut, source = fake_location(), CutConfig(), "fake"
    else:
        from .extract.real import DEFAULT_PAKS, load_location

        stages = load_location(a.location, a.paks or DEFAULT_PAKS)
        if not stages:
            ap.error(f"no readable levels start with {a.location!r} (try `list`)")
        cut, source = REAL_CUT, "game"
    segments = [s for st in stages for s in cut_stage(st, cut)]
    print(
        f"{len(stages)} source stages ({', '.join(s.name for s in stages)}), {len(segments)} segments "
        f"({sum(s.length for s in segments) / 1000:.1f} km of reusable road)"
    )

    cfg = SearchConfig(
        target_length=a.length, seed=a.seed, allow_reversed=not a.no_reverse, corridor_half_width=a.corridor
    )
    t = time.time()
    best = search(segments, cfg)
    if best is None:
        print("no layout found; try a shorter --length, smaller --corridor, or another --seed")
        return 1
    layout = build_layout(best, cfg.step)
    print(
        f"found {layout.length / 1000:.2f} km layout in {time.time() - t:.1f}s; "
        f"{sum(p.kind == 'segment' for p in layout.pieces)} segments, "
        f"{layout.synthetic_share:.1%} generated connector road, "
        f"{len(layout.pacenotes)} calls "
        f"({sum(n.origin == 'original' for n in layout.pacenotes)} carried over)"
    )

    clear = self_clear(layout.centreline, 2 * a.corridor * 0.95, cfg.step)
    print(f"check: corridors clear={clear}, max grade={max_abs_grade(layout.centreline[::5]):.1%}")

    os.makedirs(a.out, exist_ok=True)
    tag = "fake" if a.fake else a.location
    base = os.path.join(a.out, f"stage_{tag}_seed{a.seed}")
    with open(base + ".json", "w", encoding="utf-8") as f:
        f.write(
            to_json(
                layout,
                {
                    "seed": a.seed,
                    "source": source,
                    "location": stages[0].location,
                    "surface": stages[0].surface,
                    "source_stages": [s.name for s in stages],
                },
            )
        )
    plot_layout(
        layout,
        base + ".png",
        f"Generated stage ({tag}), seed {a.seed}: {layout.length / 1000:.2f} km, "
        f"{layout.synthetic_share:.0%} connector",
        a.corridor,
    )
    print(f"wrote {base}.json, {base}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
