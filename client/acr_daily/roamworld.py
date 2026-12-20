"""FREE ROAM drawn in the world (the user, 17 Dec 2026: "continue on drawing the world, use unreal engine stuff", "put
images as well ... look at forza horizon"): what the game mod puts on the school's roads (world.lua) and floats over
them (hud.lua's marks), from roam.py's activities.

The props (the game's own rally props, no collision: world.lua MESH): at a SPEED TRAP its timing posts either side
(the open-world games' cameras on posts); a DRIFT ZONE lined either side with red and white poles every POLE_EVERY m
(Forza Horizon lines its drift zones with flags), cones at its two ends; a TIMED run's START signs, the HILL CLIMB's
flying-finish signs and the one before them; CAT AND MOUSE's circle ringed with cones.
The marks: over each activity, at its start, its badge (roamart.py), its name, my best and its stars, and how far
(hud.lua works out the distance from the game's camera); shown from FAR_M; the mouse marked for the cats.

All in the game's units: centimetres, x = the telemetry's x, y = its z (the map's y), z up; yaw in degrees.
"""
import math
import os

from . import catmouse, roamart
from .i18n import _
from .roam import BOARDS, fmt, icon, stars

EDGE_M = 7.5                  # a sign or post this far either side of the road's middle
POLE_EVERY = 25.0
FAR_M = 100.0                 # (the activities' boards: only this near, the user 17 Dec 2026: "only show them if in the range of
                              # 100 meters"; the mouse for the cats from further)
FINISH_FAR_M = 300.0          # (a climb's FINISH: from further, so its end is seen coming)
MARK_UP_M = 6.0
COLOURS = {'trap': 'FF8A00', 'drift': '2E9BFF', 'climb': '30D158', 'lap': '30D158', 'air': 'BF5AF2', 'catmouse': 'FFD60A',
           'daily': 'FF4655'}
VERSION = 3                    # (2: the runs' lines at the school's own gates, 17 Dec 2026; 3: the hill climb in two)


def _yaw(tx, tz):
    return round(math.degrees(math.atan2(tz, tx)), 1)


def _pair(road, s, m, edge=EDGE_M, turn=90.0, **o):
    """Two props of mesh m either side of the road s metres along, both facing the drivers coming along it: the game's
    rally signs and its timing post face the way their yaw + 90 points away from (seen in the game, 17 Dec 2026, with
    ACR_DAILY_WORLD_PROBE: a sign at the driver's yaw + 90 showed its face, one at the driver's yaw its edge)."""
    x, z, tx, tz = road.at(s)
    h = road.height(s)
    nx, nz = -tz, tx
    out = []
    for side in (-1, 1):
        out.append(dict({'m': m, 'x': round((x + nx * edge * side) * 100), 'y': round((z + nz * edge * side) * 100),
                         'z': round(h * 100), 'yaw': round(_yaw(tx, tz) + turn, 1)}, **o))
    return out


def objs(roam):
    """Every prop of the school's activities (made once per map: the same list every time)."""
    out = []
    for t in roam.traps:
        out += _pair(roam.roads[t['road']], t['at'], 'timer')
    for d in roam.drifts:
        road = roam.roads[d['road']]
        out += _pair(road, d['from'], 'cone', edge=6.0) + _pair(road, d['to'], 'cone', edge=6.0)
        s = d['from'] + POLE_EVERY
        while s < d['to'] - 5:
            out += _pair(road, s, 'pole', edge=6.5)
            s += POLE_EVERY
    for r in roam.runs:
        road = roam.roads[r['road']]
        out += _pair(road, r['a'].s, 'start')
        if not r.get('lap'):
            out += _pair(road, r['b'].s, 'finish') + _pair(road, r['b'].s - 100, 'prefinish')
    c = (roam.spawns or {}).get(catmouse.PLAZA)
    if c:
        for i in range(16):
            a = 2 * math.pi * i / 16
            out.append({'m': 'cone', 'x': round((c[0] + catmouse.CIRCLE_M * math.cos(a)) * 100),
                        'y': round((c[1] + catmouse.CIRCLE_M * math.sin(a)) * 100), 'z': round(c[2] * 100) if len(c) > 2 else 0,
                        'yaw': 0.0})
    return out


def _mark(x, z, h, text, kind, sub='', n_stars=-1, far=FAR_M):
    return {'x': round(x * 100), 'y': round(z * 100), 'z': round((h + MARK_UP_M) * 100), 'text': text, 'sub': sub,
            'img': roamart.path(kind) or '', 'colour': COLOURS.get(kind, 'FFFFFF'), 'stars': n_stars, 'far': far * 100}


def marks(roam, cm=None, me=None):
    """The boards over the activities, with my bests and stars; the mouse for the cats (cm: catmouse's, me: my id)."""
    out = []

    def board(bid, road, s, name):
        x, z, _tx, _tz = road.at(s)
        best = roam.best(bid)
        kind = BOARDS[bid][0]
        out.append(_mark(x, z, road.height(s), name, icon(bid), fmt(kind, best) if best is not None else '',
                         stars(bid, best) if best is not None else 0))
    for t in roam.traps:
        board(t['id'], roam.roads[t['road']], t['at'], t['name'])
    for d in roam.drifts:
        board(d['id'], roam.roads[d['road']], d['from'], d['name'])
    ds = roam.daily() if hasattr(roam, 'daily') else None
    for r in roam.runs:
        road = roam.roads[r['road']]
        if ds is not None and r['id'] == ds['run']:          # (today's SCHOOL DAILY: its START arch says so)
            x, z, _tx, _tz = road.at(r['a'].s)
            # (its own name on it, SCHOOL DAILY's badge: "there should be a sign 'snow loop' at the start", the user)
            out.append(_mark(x, z, road.height(r['a'].s), r['name'], 'daily',
                             _('SCHOOL DAILY') + '  ·  ' + ds['car_name'] + ('  ·  ' + ds['when'] if ds['when'] else '') +
                             ('  ·  ' + fmt('ms', ds['mine']) if ds.get('mine') else '')))
        else:
            board(r['id'], road, r['a'].s, r['name'])
        if not r.get('lap'):
            # (its run named on it, seen from further: "unclear where it ends", the user 20 Dec 2026)
            x, z, _tx, _tz = road.at(r['b'].s)
            out.append(_mark(x, z, road.height(r['b'].s), 'FINISH', 'climb', r['name'], far=FINISH_FAR_M))
    c = (roam.spawns or {}).get(catmouse.PLAZA)
    if c:
        out.append(_mark(c[0], c[1], c[2] if len(c) > 2 else 0, 'CAT AND MOUSE', 'catmouse'))
    st = getattr(cm, 'state', None) if cm is not None else None
    if st and st.get('ph') == 'run' and me in (st.get('cats') or ()):     # (the cats see where the mouse is)
        p = cm.positions_cache.get(st.get('mouse')) if hasattr(cm, 'positions_cache') else None
        if p:
            m = _mark(p[0], p[1], p[3] if len(p) > 3 else 0, 'MOUSE', 'catmouse')   # (within FAR_M too, the user 17 Dec 2026)
            m['colour'], m['z'] = 'FF2D3A', m['z'] - round((MARK_UP_M - 2.5) * 100)
            out.append(m)
    return out


def probe(roam, ahead=22.0, gap=5.0):
    """(ACR_DAILY_WORLD_PROBE, for working on it) every prop in a row across the view of a car on the TARMAC PLAZA's
    spawn (its yaw 257), twice: turned as the car (back row), turned a quarter more (front row): which way each faces."""
    c = (roam.spawns or {}).get('tarmac_plaza')
    if not c:
        return []
    yaw = 257.0 - 270.0                     # (the school's spawn yaw is the game's + 270: the car faces -13 there)
    fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    rx, ry = -fy, fx
    out = []
    kinds = ('start', 'finish', 'prefinish', 'timer', 'pole', 'cone', 'banner')
    for i, m in enumerate(kinds):
        off = (i - (len(kinds) - 1) / 2) * gap
        for row_, turn in ((0, 0.0), (1, 90.0)):
            d = ahead - row_ * 8.0
            out.append({'m': m, 'x': round((c[0] + fx * d + rx * off) * 100), 'y': round((c[1] + fy * d + ry * off) * 100),
                        'z': round(c[2] * 100), 'yaw': yaw + turn})
    return out


def in_lesson(app):
    """A lesson (or a time attack) running in the school now, or the school's replay of one playing (its briefing
    before the lesson), as its log says (school.Lessons)."""
    from . import school
    try:
        if school._lesson(app):
            return True
        return bool(getattr(app.__dict__.get('_school_lessons'), 'replay', False))
    except Exception:
        return False


def world(ig):
    """The mod's data.world while driving freely in the school (world.lua), or None (all taken away)."""
    a = ig.app
    roam = getattr(a, 'roam', None)
    from . import school
    # (in the school, driving freely or in a lesson or WATCHing it with FREE CAM: its activities are there to see)
    if roam is None or not roam.roads or not school.on_stage(a):
        return None
    # (a lesson on, from its "SCHOOL <id> count (<n> cones laid)" to its "ended": the plazas and roads are the lesson's,
    # nothing of ours on them, the cat and mouse ring's cones neither: uzu, 18 Dec 2026; all back once it ends)
    if in_lesson(a):
        return None
    # (the runs' props: the day's, the whole HILL CLIMB's only on a day of before roam.SPLIT_FROM that is its daily)
    key = 'school-%d-%d-%d' % (VERSION, len(roam.roads), len(roam.runs))
    cache = roam.__dict__.setdefault('_world_objs', {})
    if key not in cache:
        cache.clear()
        cache[key] = objs(roam)
    if os.environ.get('ACR_DAILY_WORLD_PROBE') and 'probe' not in cache:
        cache['probe'] = probe(roam)
    cm = getattr(a, 'catmouse', None)
    # the boards over the road and the minimap: in the free drive only (the user, 17 Dec 2026: "When in the menu of the
    # school, hide all our menus ... Only show in the free drive mode"); WATCHing it, the boards (not my minimap); the
    # props stay in the world throughout (the scenery: taking them away and back costs a spawn each time)
    free = getattr(roam, 'on', False) is True
    w = getattr(a, 'watch', None)
    watching = bool(w is not None and getattr(w, 'kind', None) == 'school' and getattr(w, 'on', False)) \
        and not school.menu_open(a)
    return {'key': key + ('-probe' + os.environ.get('ACR_DAILY_WORLD_PROBE', '') if 'probe' in cache else ''), 'objs': cache[key] + cache['probe'] if 'probe' in cache else cache[key],
            'marks': marks(roam, cm, str(a.s.get('steamId') or '')) if free or watching else [],
            'stars': [roamart.path('star') or '', roamart.path('star_off') or ''],
            'map': _minimap(roam, a) if free else None}


PLAYERS_S = 2.0               # (the whole map's dots: taken again this often. The world goes to the mod whole, its
                              # props too, read again each time it changes: not every frame for cars moving)


def players(app, now=None):
    """[{x, y} (cm)]: everyone else driving freely in the school now, wherever they are (the relay's room), for the
    whole map, M (the user, 20 Dec 2026: "the map (in game by clicking M) should show players currently freeroaming":
    its dots were the name tags' only, the cars drawn near me). The same list for PLAYERS_S."""
    import time
    now = time.monotonic() if now is None else now
    keep = app.__dict__.setdefault('_roam_players', {}) if hasattr(app, '__dict__') else {}
    if keep.get('at') is not None and now - keep['at'] < PLAYERS_S:
        return keep['list']
    from . import roamtalk
    try:
        others = roamtalk.others(app, now)
    except Exception:
        others = {}
    out = [{'x': round(d['x'] * 100), 'y': round(d['z'] * 100)} for d in others.values()
           if isinstance(d, dict) and d.get('x') is not None and d.get('z') is not None]
    keep.update(at=now, list=out)
    return out


def daily_spot(roam):
    """Where today's SCHOOL DAILY starts: {x, y} (cm), or None (the user, 20 Dec 2026: the map should show "where the
    daily is")."""
    ds = roam.daily() if hasattr(roam, 'daily') else None
    if ds is None:
        return None
    for r in roam.runs:
        if r['id'] == ds['run']:
            x, z, _tx, _tz = roam.roads[r['road']].at(r['a'].s)
            return {'x': round(x * 100), 'y': round(z * 100)}
    return None


def _minimap(roam, app=None):
    """The minimap for hud.lua (roammap.py): its picture and place, my arrow, the dots' pictures, everyone driving
    freely (players) and today's SCHOOL DAILY's start (daily, its badge: on the minimap's rim when further); None
    without Pillow."""
    from . import roammap
    m = roammap.minimap(roam)
    if m is None:
        return None
    return dict(m, arrow=roammap.arrow_path() or '', dot=roammap.dot_path('green') or '', mouse=roammap.dot_path('red') or '',
                ring=roammap.ring_path() or '', north=roammap.north_path() or '',
                players=players(app) if app is not None else [], daily=daily_spot(roam),
                daily_img=roamart.path('daily') or '')
