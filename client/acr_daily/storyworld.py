"""Who stands on the story's roads: the figures of the stage being driven (story.Run.near) as things of the game's own for
the mod to put there (story.lua): its crowd's people or the story's own (cinesets.LOOKS), its parked cars, its marshals'
tent, lamps, and a red board made of a plain block. No collision on any of it: something to see, nothing to hit.

A figure: {key, x, y, show, gone, parts: [{m or sk, x, y, up, yaw, s, col, glow, text, act, cols}], lamps: [{x, y, up, col, i, r, blink}]}. The mod
makes it out of sight, shows it once the car is within `show` metres and takes it away within `gone`; it finds the ground
itself. The game's units: centimetres, x = the telemetry's x, y = its z; yaw in degrees.
"""
import math

from . import cinesets

WINTER = ('otto', 'philip', 'corey_w', 'carla_w', 'isabelle_w', 'tori')
AUTUMN = ('simon', 'ryo', 'corey', 'christine', 'paige', 'janet')
SUMMER = ('james', 'nathan', 'amit', 'carla', 'isabelle', 'rin')
CROWD = {'mc': WINTER, 'se': WINTER, 'gr': SUMMER, 'wa': AUTUMN, 'w93': AUTUMN}
# who they are, where the story knows them (as its scenes dress them)
PERSON = {'c4s2': 'signe', 'c6s2': 'gareth93', 'c7s1': 'ava', 'c7s2': 'gareth'}
FACES = -90.0                    # a person's yaw for facing the way of an angle: the game's people look along their y
RED, AMBER, WARM = 'C80A12', 'FF9A1E', 'FFB45A'
# what people wear on a stage: jacket, trousers. Who isn't really there is left as the game's crowd is undyed: white
WEAR = (('2B3140', '1B1D22'), ('3A2F28', '23252A'), ('4A1F22', '1D1E22'), ('2F3B30', '24221F'), ('55565A', '1E2026'), ('26282D', '303745'))
BOARD_UP, BOARD_OFF = 117, 0.44   # the board's middle over the ground, cm (their hands are up behind it: hands.lua), and how far before them, m


def _at(run, s):
    """The road s metres along: (x, z, the way it goes there, a unit vector)."""
    pts, cum = run.route.points, run.route.cum
    s = max(0.0, min(run.route.length - 0.1, s))
    i = next((k for k in range(1, len(cum)) if cum[k] >= s), len(cum) - 1)
    (ax, az), (bx, bz) = pts[i - 1], pts[i]
    d = max(1e-6, cum[i] - cum[i - 1])
    t = (s - cum[i - 1]) / d
    lo, hi = pts[max(0, i - 2)], pts[min(len(pts) - 1, i + 1)]
    L = max(1e-6, math.dist(lo, hi))
    return ax + (bx - ax) * t, az + (bz - az) * t, (hi[0] - lo[0]) / L, (hi[1] - lo[1]) / L


def _deg(x, y):
    return math.degrees(math.atan2(y, x))


def _part(m, x, y, yaw, **o):
    return dict({'m': m, 'x': round(x * 100), 'y': round(y * 100), 'yaw': round((yaw + 180.0) % 360.0 - 180.0, 1)}, **o)


def _lamp(x, y, up, col, i, r, blink=0):
    return {'x': round(x * 100), 'y': round(y * 100), 'up': up, 'col': col, 'i': i, 'r': r, 'blink': blink}


def figure(run, g):
    """One of the run's figures (story.Run.near) for the mod."""
    x, y, tx, ty = _at(run, g['s'])
    # (the game's y grows to the right of x in its own left-handed world: the driver's right is (-ty, tx))
    rx, ry = -ty, tx
    px, py = x + rx * g['off'], y + ry * g['off']
    crowd = CROWD.get(run.chapter['rally'], AUTUMN)
    n = sum(ord(c) for c in g['key'])
    known = PERSON.get(run.sid) if g['keep'] else None
    who = crowd[n % len(crowd)]
    kind, parts, lamps = g['kind'], [], []
    if kind == 'board' and known:                        # (a body, a head, its hair: one person, moving as one)
        for i, m in enumerate(cinesets.LOOKS[known]):
            parts.append(_part('sk', px, py, _deg(-tx, -ty) + FACES, sk=m, act='hold', cols=cinesets.COLS.get(known) if i == 0 else None))
    elif kind in ('face', 'board'):
        parts.append(_part(who, px, py, _deg(-tx, -ty) + FACES, act='hold' if kind == 'board' else 'stand',
                           cols=list(WEAR[n % len(WEAR)]) if kind == 'board' or g['keep'] else None))
    elif kind == 'back':
        parts.append(_part(who, px, py, _deg(tx, ty) + FACES))
    if kind == 'board':                                  # (held out in front of them, across the road)
        bx, by = px - tx * BOARD_OFF, py - ty * BOARD_OFF
        parts.append(_part('block', bx, by, _deg(-tx, -ty) + FACES, up=BOARD_UP, s=[0.62, 0.035, 0.44], col=RED))
        parts.append(_part('words', bx - tx * 0.05, by - ty * 0.05, _deg(-tx, -ty), up=BOARD_UP, text='SOS'))
        if g['light']:
            lamps.append(_lamp(px - tx * 1.3, py - ty * 1.3, 150, RED, 1400, 900))
    elif kind == 'line':                                 # (either side, a few metres apart, looking away from the road)
        for k in range(10):
            side = -1 if k % 2 else 1
            d = (k // 2 - 2) * 4.2 + (1.4 if side < 0 else 0.0)
            qx, qy, ux, uy = _at(run, g['s'] + d)
            ox, oy = -uy * side, ux * side
            parts.append(_part(crowd[(n + k) % len(crowd)], qx + ox * abs(g['off']), qy + oy * abs(g['off']), _deg(ox, oy) + FACES,
                               act='stand', cols=list(WEAR[(n + k * 5) % len(WEAR)])))
    elif kind in ('car', 'cardead'):
        yaw = _deg(tx, ty) + (0.0 if kind == 'car' else 180.0)      # (the same car, met from the other side)
        parts.append(_part('wagon', px, py, yaw))
        if kind == 'car':
            for side in (-0.75, 0.75):
                lamps.append(_lamp(px - tx * 2.5 + rx * side, py - ty * 2.5 + ry * side, 85, AMBER, 2600, 1100, 0.72))
    elif kind == 'tent':
        parts.append(_part('tent', px, py, _deg(tx, ty)))
        parts.append(_part('radio', px - tx * 4.0 - rx * 1.6, py - ty * 4.0 - ry * 1.6, _deg(tx, ty) + 90.0))
        lamps.append(_lamp(px, py, 140, WARM, 1900, 900))
    elif kind == 'candles':
        for k in range(12):
            a = 2 * math.pi * k / 12
            q = 0.5 + 0.55 * (k % 3)
            parts.append(_part('block', px + math.cos(a) * q, py + math.sin(a) * q, 30.0 * k, up=6, s=[0.05, 0.05, 0.12 + 0.03 * (k % 4)],
                               col='FFE9C0'))
            tall = 100 * (0.12 + 0.03 * (k % 4))             # (its flame: a bright drop on top)
            parts.append(_part('ball', px + math.cos(a) * q, py + math.sin(a) * q, 0.0, up=round(6 + tall / 2 + 3, 1), s=[0.022, 0.022, 0.05],
                               col='FFB45A', glow=40.0))
        lamps.append(_lamp(px, py, 60, WARM, 1500, 800))
        lamps.append(_lamp(px + tx * 1.2, py + ty * 1.2, 40, WARM, 900, 500))
    return {'key': g['key'], 'x': round(px * 100), 'y': round(py * 100), 'show': g['show'], 'gone': g['gone'] or 0,
            'parts': parts, 'lamps': lamps}


def world(story):
    """What the mod is to do on the stage now ({key, dark, slow, figs}), or None (no story stage on: all taken away)."""
    if not story.on() or story.run.ended or not story.run.was_on:
        return None
    run = story.run
    dark, slow = run.dark()
    return {'key': run.sid, 'dark': dark, 'slow': 1 if slow else 0, 'figs': [figure(run, g) for g in run.near()]}
