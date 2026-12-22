"""Routes of the community stages whose levels are cooked with tagged properties (Balti Racing's Fafe and
Ouninpohja, Lari Hoppula's Laukaa, 22 Dec 2026): community_routes.py reads the game's own packed splines, these
hold the same CenterSpline as named properties. Only the stage's line in the game's own metres is kept.

    python tagged_routes.py <cells dir> <level> <out.json> <"track name|stage id|actor suffix|metres from the finish
    to the end trigger"> [...]          (cells dir\\<level>\\*.umap: iostore.py's extract)

The suffix picks the variant's own cell (RS_Lines<suffix>, RS_StartTrigger<suffix>); - = the level's only stage."""
import json
import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geometry as G  # noqa: E402
import numpy as np  # noqa: E402
from build_routes import G_thin, hermite  # noqa: E402

# a tagged FVector (24 bytes) / FQuat (32): property name, StructProperty, the struct's name, its package, size, flag 8
HEAD = re.compile(rb'(?=(.{4})\0{4}.{4}\0{4}\x01\0\0\0.{4}\0{4}\x01\0\0\0.{4}\0{8}([\x18\x20])\0\0\0\x08)', re.S)


def tagged(b):
    """[(property's name index, size, (x, y, z))]"""
    out = []
    for m in HEAD.finditer(b):
        o = m.start() + 49
        if o + 24 <= len(b):
            out.append((struct.unpack('<I', m[1])[0], m[2][0], struct.unpack_from('<3d', b, o)))
    return out


def records(b):
    """The Position curve of a tagged spline: [(position, arrive tangent, leave tangent)] in metres."""
    t = tagged(b)
    t = t[:next((i for i, x in enumerate(t) if x[1] == 0x20), len(t))]     # (then Rotation's quaternions, then Scale)
    names = [x[0] for x in t[:3]]
    if len(t) % 3 or any([x[0] for x in t[i:i + 3]] != names for i in range(0, len(t), 3)):
        raise ValueError('not whole position / arrive / leave points')
    v = [np.array(x[2]) / 100 for x in t]
    return [tuple(v[i:i + 3]) for i in range(0, len(v), 3)]


def level(folder):
    """[(spline actor, records, [(trigger actor, (x, y))])] of every cell with a centre line."""
    out = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith('.umap'):
            continue
        ex = G.exports(open(os.path.join(folder, f), 'rb').read())
        for name, b, actor in ex:
            if name == 'CenterSpline':
                trig = [(a, (x[2][0] / 100, x[2][1] / 100)) for _n, d, a in ex
                        if re.search('(Start|End)(Sequence)?Trigger', a) for x in tagged(d)]
                out.append((actor, records(b), trig))
    return out


def route(lv, cells, track, stage_id, suffix, runout):
    suffix = '' if suffix == '-' else suffix
    own = [c for c in cells if c[0] == 'RS_Lines' + suffix] or (cells if len(cells) == 1 else [])
    (_actor, recs, trig), = own
    line = hermite(recs)
    A = G.arc([(x, y, 0) for x, y in line])
    L = np.array(line)

    def at(kind):
        c = []
        for a, v in trig:
            if kind in a:
                d = np.hypot(L[:, 0] - v[0], L[:, 1] - v[1])
                i = int(d.argmin())
                if d[i] < 40:
                    c.append(A[i])
        return c
    s, e = max(at('Start')), max(at('End'))    # (Laukaa: a host trigger is left at the start as well)
    pts = G_thin([line[i] for i, a in enumerate(A) if s <= a <= e - runout], 5.0)
    return {'track': track, 'stageId': stage_id, 'level': lv, 'startAt': round(s), 'endTriggerAt': round(e),
            'lengthM': round(sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))),
            'points': [[round(x, 2), round(y, 2)] for x, y in pts]}


if __name__ == '__main__':
    cells = level(os.path.join(sys.argv[1], sys.argv[2]))
    out = []
    for a in sys.argv[4:]:
        track, sid, suffix, runout = a.split('|')
        out.append(route(sys.argv[2], cells, track, sid, suffix, float(runout)))
        print('%-34s %-34s %6d m  %d points' % (track, sid, out[-1]['lengthM'], len(out[-1]['points'])))
    json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False)
