"""A pace-notes stage's start and finish lines on its own first and last pieces (ACR DAILY, 12 Dec 2026).

A stage made from pace notes (--pacenotes / --synthetic-middle) keeps the level's first and last pieces between tile
crossings and puts a generated road between them. The start and finish lines (RaceSector actors, with the start
sequence's trigger and target point before the start line) moved only with a piece that holds them: left in the
original world, the car never crossed the start line where the first crossing comes before it (Bollene: crossing 57 m,
line 172 m; Elatia 68 / 214-318; Vargasen 61 / 228-290; Fredriksberg 121 / 254-374: the clock never started), nor the
finish line where the last piece begins after it (Bollene, Elatia, Saverne, Fredriksberg: the stage never finished).

Longer first and last pieces would hold them, but the generated road must keep 70 m from them and often could not.
Instead the lines outside those pieces are put on them: the start's actors (in their order, closer together if the
piece is short) just before the first piece's end, the finish's just after the last piece's start. Lines a piece
holds move with it, as before.
"""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

GATE_KINDS = ("RaceSector", "BC_StartSequenceTrigger_C", "BC_CompleStartTargetPoint_C")
NEAR_ROUTE_M = 15.0  # a timing actor this close to the forward route's centre line
ENDS_M = 1500.0  # the start's actors within this far of the route's start, the finish's of its end
GROUP_M = 250.0  # every variant's line at one end (Elatia: 214 and 318 m; Bollene's finish 18166 and 18282 m;
#                  not Hafren North's split at 448 m, 290 m past its first line)
MARGIN_M = 10.0  # the start line this far before the first piece's end (the finish after the last one's start)
RUN_OUT_M = 60.0  # road after the last finish line to stop on
MIN_RUN_OUT_M = 25.0  # ...at least this, on a short last piece
SPLIT_GAP_M = 15.0  # the splits no closer than this to the start and finish lines
SPAWN_GAP_M = 8.0  # the start's first actor at least this far past where the car is put
# the gantries over the road at the lines (BC_GantryWales_C, BC_GantryGreece_C...): what the driver sees as the
# start and the finish. They go with their line, as the timing actors do; left behind, the timing worked but no finish
# was to be seen (ACR DAILY 12 Dec 2026, the user: "I dont see the finish lines on these stages")
GANTRY_WORD = "Gantry"
GANTRY_AT_LINE_M = 10.0  # a gantry this close (along the road) to a start or finish group's line is that line's
# the stop control (gate_plan force: stop_plan): its trigger ends the stage; the post-race camera looks at it
STOP_KINDS = ("BC_EndSequenceTrigger_C", "BC_PostRaceCamera_C")
STOP_MIN_GAP_M = 120.0  # the stop at least this far after the finish line (where the road allows)
STOP_ROLL_M = 40.0  # road after the stop's trigger: the car rolls to a stop there (the real stages': 80-176 m)


def is_gantry(kind: str) -> bool:
    return GANTRY_WORD in kind


def class_leaf(pk, export: int, names: list | None = None) -> str:
    """The last part of the path of an export's class when it is a blueprint of another package
    ('/Game/Props/RallyProps/Gantries/BC_GantryAlsace' -> 'BC_GantryAlsace'), else ''. names: the package's
    imported package names (read_name_batch at imported_pkg_names_off), to read them once per package."""
    from ..extract.zen import read_name_batch

    if not 0 <= export < len(pk.exports):
        return ""
    v = pk.exports[export].class_index
    if v >> 62 != 2:  # (not a package import: an engine class, StaticMeshActor itself...)
        return ""
    if names is None:
        names, _ = read_name_batch(pk.d, pk.imported_pkg_names_off)
    i = (v >> 32) & 0x3FFFFFFF
    return names[i].rsplit("/", 1)[-1] if i < len(names) else ""


# An actor's kind is read from its name (BC_GantryWales_C_UAID_...), but a gantry placed as a mesh actor and changed
# to the gantry blueprint keeps the mesh actor's name: Saverne's start and finish arches are BC_GantryAlsace actors
# named StaticMeshActor_UAID_..., the finish's with only its truss legs as meshes of their own (narrower than the
# 3 m gantry_meshes asks for). Not taken for a gantry, the forward finish's arch stayed 8 km from the new road, and
# acrd.9 put the one gantry it found (the reversed stage's start arch, in the reverse's props layer: never shown
# driving forward) over the line: no arch at Saverne's finish (ACR DAILY 13 Dec 2026). The class says what it is.
def kind_with_class(kind: str, pk, export: int, names: list | None = None) -> str:
    """kind (from the actor's name), or '<class>_C' when the name says no gantry and its class is one."""
    if is_gantry(kind):
        return kind
    leaf = class_leaf(pk, export, names)
    return f"{leaf}_C" if leaf and is_gantry(leaf) else kind


# A finish moved onto the last piece (gate_plan) stands among what was after the level's own finish: its stop
# control's parked cars and marshals (Elatia: from 212 m after its finish; the last piece starts there, so the moved
# line had an SUV and a motorhome on the road 10 m after it and marshals on it; ACR DAILY 13 Dec 2026). Those near the
# road, from a little before the moved line to the road's end, are taken off (wp.py).
STOP_CLEAR_BEFORE_M = 50.0
STOP_CLEAR_AFTER_M = 1000.0  # (to the road's end)
STOP_VEHICLES = ("Suv", "Sedan", "Van", "Motorhome", "StationWagon", "Hatchback", "Mpv", "Tractor", "SecurityCar",
                 "Ambulance", "MediaVan", "Pickup", "Truck", "Camper")
STOP_VEHICLE_LAT_M = 10.0  # a parked vehicle's middle this close to the road's centre line
STOP_CROWD_LAT_M = 7.0  # a crowd spawner (marshals, people) this close


def stop_clear_lateral(kind: str) -> float | None:
    """How close to the road a prop of this kind may not stand near a moved finish (m), or None (any distance)."""
    if not kind.startswith("BC_"):
        return None
    name = kind[3:]
    if name.startswith("CrowdSystemSpawner"):
        return STOP_CROWD_LAT_M
    if any(name.startswith(v) for v in STOP_VEHICLES):
        return STOP_VEHICLE_LAT_M
    return None


def timing_stations(fs, ws) -> dict | None:
    """The level's start and finish groups along ws.stage's centre line (m): {'start': (first, line), 'finish':
    (line, last), 'spawn': s or None}; a group None where none is found. The start group: every timing actor within
    GROUP_M after the first RaceSector near the start (target points before it included); the finish group: the
    RaceSectors within GROUP_M before the last one near the end. The reversed route's cells are left out (the stage
    driven backwards has its own lines: Hafren South's 322 m)."""
    from ..extract.zen import Package
    from .wp import decode_components, learn_rules

    pts = np.asarray(ws.stage.points, np.float64)
    station = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))]
    L = float(station[-1])
    tree = cKDTree(pts[:, :2])
    pkgs, paths = [], []
    for p in list(ws.cells) + [ws.main]:
        if ws.route_cells.get(p) == "rev":
            continue
        try:
            pkgs.append(Package(fs.read(p)))
            paths.append(p)
        except Exception:  # noqa: BLE001 (a package that does not read: no gates in it)
            continue
    rules = learn_rules(pkgs)
    start, lines, finish, spawn, gantries, stops = [], [], [], [], [], []
    fwd_lines = []                               # (the forward variant's own lines: by their cells' data layers)
    variant_of = _cell_variants(fs, ws)
    from ..extract.zen import read_name_batch

    for p, pk in zip(paths, pkgs):
        ex = pk.exports
        fwd_cell = variant_of(p) == "fwd"
        imp_names = read_name_batch(pk.d, pk.imported_pkg_names_off)[0]
        for c in decode_components(pk, rules):
            if not (c.root and c.loc is not None):
                continue
            owner = ex[c.owner].name if c.owner < len(ex) else ""
            kind = kind_with_class(owner.split("_UAID")[0].rstrip("0123456789_"), pk, c.owner, imp_names)
            d, i = tree.query(np.asarray(c.loc, np.float64)[:2] / 100)
            s = float(station[i])
            if "PlayerStart" in owner and d < 300:
                spawn.append(s)
                continue
            if is_gantry(kind) and d <= NEAR_ROUTE_M:
                gantries.append(s)
                continue
            if kind in STOP_KINDS and d <= 2 * NEAR_ROUTE_M and s >= L - ENDS_M and variant_of(p) != "rev":
                stops.append((s, kind))
                continue
            if kind not in GATE_KINDS or d > NEAR_ROUTE_M:
                continue
            if s <= ENDS_M:
                start.append(s)
                if kind == "RaceSector":
                    lines.append(s)
                    if fwd_cell:
                        fwd_lines.append(s)
            if kind == "RaceSector" and s >= L - ENDS_M:
                finish.append(s)
    out = {"start": None, "finish": None, "spawn": min(spawn) if spawn else None, "L": L, "gantries": sorted(gantries),
           "start_line": None}
    if lines:
        first = min(lines)
        grp = [s for s in start if s <= first + GROUP_M]
        out["start"] = (min(grp), max(grp))
        # (the forward stage's own start line in the group, by its cell's data layer: the group holds the reversed
        # stage's finish too, after it (Saverne 112 / 262 m, Munster 194 / 402) or before it (Bollene 174 / 172))
        mine = [s for s in fwd_lines if min(grp) <= s <= max(grp)]
        out["start_line"] = max(mine) if mine else None
    if finish:
        last = max(finish)
        grp = [s for s in finish if s >= last - GROUP_M]
        out["finish"] = (min(grp), max(grp))
    trig = [s for s, k in stops if k == "BC_EndSequenceTrigger_C"]
    if trig and out["finish"] and max(trig) > out["finish"][0]:
        t = max(trig)       # (its camera and the arch over the stop: within GROUP_M of it)
        near = [s for s, _k in stops if abs(s - t) <= GROUP_M / 5] + [g for g in gantries if abs(g - t) <= GANTRY_AT_LINE_M]
        out["stop"] = {"trigger": t, "lo": min(near), "hi": max(near)}
    return out


def _cell_variants(fs, ws):
    """path -> 'fwd' (a cell only in the forward route's data layers), 'rev' (only the reversed one's) or None (in
    none, or both): from the main level's cell records (DataLayer_<GUID> names, wp_dup.data_layer_cells' reading)."""
    import re
    import struct

    from ..extract.zen import Package

    try:
        main = Package(fs.read(ws.main))
    except Exception:  # noqa: BLE001
        return lambda p: None
    names = {i: n for i, n in enumerate(main.names) if n.startswith("DataLayer_")}
    layers = {}
    for e in main.exports:
        if re.fullmatch(r"[0-9A-Z]{25}", e.name):
            b = main.export_bytes(e)
            layers[e.name] = {names[a] for q in range(0, len(b) - 7)
                              for a, z in [struct.unpack_from("<ii", b, q)] if z == 0 and a in names}

    def cid(p):
        return p.rsplit("/", 1)[-1].split(".")[0]

    fwd = set().union(*[layers.get(cid(c), set()) for c, k in ws.route_cells.items() if k == "fwd"] or [set()])
    rev = set().union(*[layers.get(cid(c), set()) for c, k in ws.route_cells.items() if k == "rev"] or [set()])

    def variant(p):
        ly = layers.get(cid(p), set())
        if ly & fwd and not ly & rev:
            return "fwd"
        if ly & rev and not ly & fwd:
            return "rev"
        return None
    return variant


def gate_plan(st: dict | None, piece_ranges, margin=MARGIN_M, force=False):
    """s_src -> s_new for a timing actor outside the first and last pieces (st: timing_stations; piece_ranges: the
    new layout's, the first piece unmoved along the route, the last one ending at the new route's end), or None for
    one this does not move. -> a function, or None when there is nothing to move.

    force (a licence test, ACR DAILY 13 Dec 2026): the start and finish lines go to the ends of the road between the
    pieces even where a piece holds them, the forward start line `margin` before it, the finish `margin` after it: the
    game's own clock is then the test's time (the user: "modify the licence stages so that the time on the whole stage
    matters, not just a particular turn"; a run-up timed by the app alone, the clock running on it, was confusing)."""
    if not st or len(piece_ranges) < 2:
        return None
    L_src, L_new = float(st["L"]), float(piece_ranges[-1][1])
    p0_end = float(piece_ranges[0][1])
    last_new = float(piece_ranges[-1][0])
    last_src = L_src - (L_new - last_new)
    rules = []
    anchor = None                     # (the start line put at the end of the first piece: forced, the forward stage's)
    if st.get("start") and (st["start"][1] > p0_end or force):
        lo, line = st["start"]
        anchor = st.get("start_line") if force and st.get("start_line") is not None else line
        w1 = p0_end - margin
        w0 = max(3.0, (st["spawn"] + SPAWN_GAP_M) if st.get("spawn") is not None and st["spawn"] < w1 else 3.0)
        if w1 > w0:
            k = min(1.0, (w1 - w0) / max(anchor - lo, 1e-6))
            # (what is after the forward start line in the group, the reversed stage's finish: as far after it)
            rules.append((lambda s, lo=lo, line=line: lo - 1e-6 <= s <= line + 1e-6,
                          lambda s, a=anchor, k=k, w1=w1: w1 - (a - s) * k if s <= a else w1 + (s - a), lo, line))
    fin_snap = None  # (the finish group's one gantry, away from the line the clock stops at: its source station, new one)
    if st.get("finish") and (st["finish"][0] < last_src or force):
        line, hi = st["finish"]
        # (a short last piece, less than the margin and the run-out: the lines on it all the same, with less road to
        # stop on; left where they were, a finish near the level's start ended the stage on the generated road:
        # Fredriksberg's last piece 59 m, its finish crossed at 371 m of 642, 12 Dec 2026)
        v0 = min(last_new + margin, L_new - MIN_RUN_OUT_M)
        v1 = max(v0, L_new - RUN_OUT_M)
        if v0 > last_new - 1e-6:
            k2 = min(1.0, (v1 - v0) / max(hi - line, 1e-6))
            rules.append((lambda s, line=line, hi=hi: line - 1e-6 <= s <= hi + 1e-6,
                          lambda s, line=line, k2=k2, v0=v0: v0 + (s - line) * k2, line, hi))
            # the clock stops at the group's first line; a group whose one gantry stands on a later line (Saverne: lines
            # at 9180 and 9240 m, its gantry over the second) showed no finish where the clock stopped, the arch 60 m
            # on (ACR DAILY 13 Dec 2026): that gantry goes over the first line
            g_in = [g for g in st.get("gantries") or () if line - GANTRY_AT_LINE_M <= g <= hi + GANTRY_AT_LINE_M]
            if len(g_in) == 1 and abs(g_in[0] - line) > GANTRY_AT_LINE_M:
                fin_snap = (g_in[0], v0)
            stop = stop_plan(st, line, v0, L_new) if force else None
            if stop is not None:
                rules.append(stop)
    # the splits between (RaceSector, the game's Index 1..n-1 between the start's 0 and the finish's n), none of which
    # the pieces hold: left where they were, kilometres from the new road, the car never crossed them, and the game,
    # which times sector by sector in order, then sometimes took no finish at all (Bollene C14, Saverne N8, Munster
    # N9: the finish crossed, the clock running on; the HUD's length 2-5 km, 12 Dec 2026). Spread over the generated
    # road in their order, as the remixer does for the route cells' splits.
    s_line = (anchor if anchor is not None else st["start"][1]) if st.get("start") else None
    s_fin = st["finish"][0] if st.get("finish") else None
    if s_line is not None and s_fin is not None and s_fin > s_line:
        a = _first(rules, s_line, s_line) + SPLIT_GAP_M
        b = _first(rules, s_fin, last_new + (s_fin - last_src)) - SPLIT_GAP_M
        # (forced, the finish line is at the start of the last piece: a split of the level's in that piece before its
        # own finish would come after the line, the game's sectors out of order. Spread with the others; a long last
        # piece, Fredriksberg's 1182 m from acrd.15 on, may hold one)
        lo_src, hi_src = max(s_line, p0_end), (s_fin if force else min(s_fin, last_src))
        if b > a and hi_src > lo_src:
            rules.append(("split", lambda s, lo=lo_src, hi=hi_src: lo + 1e-6 < s < hi - 1e-6,
                          lambda s, lo=s_line, hi=s_fin, a=a, b=b: a + (s - lo) / (hi - lo) * (b - a)))
    if not rules:
        return None

    def plan(s, kind="RaceSector"):
        if is_gantry(kind) and fin_snap is not None and abs(s - fin_snap[0]) < 1.5:
            return float(fin_snap[1])  # (over the line the clock stops at, not a later one)
        if is_gantry(kind):  # a gantry at a moved start or finish line goes with it (the nearest line's place)
            best = None
            for r in rules:
                if len(r) in (4, 5):
                    _ok, f, lo, hi = r[-4:]
                    gap = max(lo - s, s - hi, 0.0)
                    if gap <= GANTRY_AT_LINE_M and (best is None or gap < best[0]):
                        best = (gap, float(f(min(max(s, lo), hi))))
            return best[1] if best else None
        if kind in STOP_KINDS:  # the stop control: with the moved finish, or where its piece puts it
            for r in rules:
                if len(r) == 5 and r[1](s):
                    return float(r[2](s))
            return None
        for r in rules:
            if len(r) == 5:
                continue
            if len(r) == 3:
                if kind == "RaceSector" and r[1](s):
                    return float(r[2](s))
                continue
            ok, f = r[0], r[1]
            if ok(s):
                return float(f(s))
        return None

    return plan


def stop_plan(st: dict, line: float, fin_new: float, L_new: float):
    """The stop control after a finish line forced to fin_new (st['stop']: the level's, timing_stations): its trigger
    (BC_EndSequenceTrigger_C: crossing it ends the stage, the results and SERVICE PARK come), the post-race camera and
    the arch over it, as far after the finish as on the real stage where the road allows, at least STOP_MIN_GAP_M, and
    STOP_ROLL_M before the road's end. -> ('stop', ok, f, lo, hi), or None (no stop control found).

    Left with the level's last piece, it was 0-152 m after the moved finish, or before it: Elatia's 4 m before the
    piece, so before the finish line (the stage never ended: no results, no SERVICE PARK), Bollene's 16 m before (the
    stage ended the moment the line was crossed), Vargasen's 15 m after it; and every run had 5 s ("Respawn - Respawn
    margin") as it ended (ACR DAILY 13 Dec 2026, the user: "SERVICE PARK IS TOO CLOSE TO THE FINISH. SO EVERYONE GETS A
    PENALTY!!"). On the real stages the stop is 212-350 m after the finish."""
    sp = st.get("stop")
    if not sp:
        return None
    trig, lo, hi = sp["trigger"], sp["lo"], sp["hi"]
    room = L_new - STOP_ROLL_M - fin_new
    gap = max(min(trig - line, room), min(STOP_MIN_GAP_M, room))
    if gap <= 0:
        return None
    new_trig = fin_new + gap
    top = L_new - 3.0

    def f(s, trig=trig, new_trig=new_trig, top=top):
        return min(new_trig + (s - trig), top)
    return ("stop", lambda s, lo=lo, hi=hi: lo - 1e-6 <= s <= hi + 1e-6, f, lo, hi)


def _first(rules, s, default):
    """Where the start / finish rules put station s (the line itself), or default (a piece holds it)."""
    for r in rules:
        if len(r) == 4 and r[0](s):
            return float(r[1](s))
    return float(default)
