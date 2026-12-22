"""Routes of the stages the app builds from .tcacr files (Marcin Steblej's Goworów and Spalona, 22 Dec 2026): the centre line of
the stage's own stage.json (acrxs/stage-ir), start line to finish line, put where the stage builder put the stage in the game
(its build.log: "placement: theta ... about DR2 (cx, cz), t = (tx, dy, tz) m"). On every PC the same: the same builder.

    python tcacr_routes.py <out.json> <whole lines.json> <"track name|stage id|stage.json|theta,cx,cz,tx,tz"> [...]

whole lines.json: the centre line past both ends too, for geo/fit_line.py."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_routes import G_thin  # noqa: E402


def placed(p, theta, cx, cz, tx, tz):
    """StageBuild.cs Placement.ToPhysics, in plan: the game's x, y in metres."""
    r = math.radians(theta)
    dx, dz = p[0] - cx, p[2] - cz
    return math.cos(r) * dx + math.sin(r) * dz + tx, -math.sin(r) * dx + math.cos(r) * dz + tz


def route(track, stage_id, path, where):
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    line, at = [placed(p, *where) for p in d['centreline']], [0.0]
    for a, b in zip(line, line[1:]):
        at.append(at[-1] + math.dist(a, b))
    ends = {}
    for t in d['timing']:                       # (the lines cross the road at the gate: its nearest point on the line)
        g = placed(t['position'], *where)
        near = min(range(len(line)), key=lambda i: math.dist(line[i], g) + (0 if abs(at[i] - t['distance']) < 300 else 1e6))
        ends[t['type']] = (near, g)
    (i, start), (j, finish) = ends['start'], ends['finish']
    pts = G_thin([start] + [line[k] for k in range(i + 1, j)] + [finish], 5.0)
    return {'track': track, 'stageId': stage_id, 'startAt': round(at[i]), 'endAt': round(at[j]),
            'lengthM': round(sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))),
            'points': [[round(x, 2), round(y, 2)] for x, y in pts]}, [[round(x, 2), round(y, 2)] for x, y in line]


if __name__ == '__main__':
    out, whole = [], {}
    for a in sys.argv[3:]:
        track, sid, path, where = a.split('|')
        r, whole[track] = route(track, sid, path, tuple(map(float, where.split(','))))
        out.append(r)
        print('%-34s %-34s %6d m  %d points  start %s finish %s' % (track, sid, r['lengthM'], len(r['points']), r['points'][0], r['points'][-1]))
    for p, v in ((sys.argv[1], out), (sys.argv[2], whole)):
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(v, f, ensure_ascii=False)
