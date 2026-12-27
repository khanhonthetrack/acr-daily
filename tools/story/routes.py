"""The story's stages for the app: client/acr_daily/story/routes.json, {stage id: {track, menuName, lengthM, modelS,
points: [[x, z], ...]}}, a point about every 10 m, from the routes tools/gamefiles made of the game's own files
(routes-<stage>.json, a list of a stage's variants).

    python tools/story/routes.py <the folder with the routes-*.json>
"""
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client'))
from acr_daily import storyscript  # noqa: E402

OUT = os.path.join(ROOT, 'client', 'acr_daily', 'story', 'routes.json')
STEP = 10.0
GROUND = {'M': (0.33, 150), 'S': (0.42, 185), 'G': (0.62, 175), 'W': (0.55, 175)}     # the grip, the top speed (km/h)


def model_s(p, mu, vmax, step=5.0):
    """How long a quick car is on a road of this shape, s: as fast as each bend lets it, braking and pulling between them
    (storybots.py puts it right for the conditions and the player)."""
    c = [0.0]
    for a, b in zip(p, p[1:]):
        c.append(c[-1] + math.dist(a, b))
    n = int(c[-1] // step)
    k, at = 1, []
    for i in range(-2, n + 4):                       # (the road every step metres)
        s = max(0.0, min(c[-1], i * step))
        k = 1 if s <= 0 else k
        while k < len(c) - 1 and c[k] < s:
            k += 1
        t = (s - c[k - 1]) / max(1e-6, c[k] - c[k - 1])
        at.append((p[k - 1][0] + (p[k][0] - p[k - 1][0]) * t, p[k - 1][1] + (p[k][1] - p[k - 1][1]) * t))
    head = [math.atan2(at[i + 4][1] - at[i][1], at[i + 4][0] - at[i][0]) for i in range(n + 1)]
    v = []
    for i in range(n + 1):
        lo, hi = max(0, i - 1), min(n, i + 1)
        d = abs((head[hi] - head[lo] + math.pi) % (2 * math.pi) - math.pi) / (step * (hi - lo))
        v.append(min(vmax / 3.6, math.sqrt(mu * 9.81 / max(d, 1e-5))))
    v[0] = 1.0
    for i in range(1, n + 1):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * step * min(mu * 9.81 * 0.8, 260 / max(v[i - 1], 8))))
    for i in range(n - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * step * mu * 9.81 * 0.85))
    return round(sum(step / max(1.0, (v[i] + v[i + 1]) / 2) for i in range(n)), 1)


def thin(points):
    """A point every STEP metres or so, the ends as they are."""
    out, since = [points[0]], 0.0
    for a, b in zip(points, points[1:]):
        since += math.dist(a, b)
        if since >= STEP - 0.01:
            out.append(b)
            since = 0.0
    if out[-1] != points[-1]:
        out.append(points[-1])
    return [[round(x, 1), round(z, 1)] for x, z in out]


def main(folder):
    want = [s['stageId'] for c in storyscript.CHAPTERS for s in c['stages']]
    found = {}
    for path in glob.glob(os.path.join(folder, 'routes-*.json')):
        with open(path, encoding='utf-8') as f:
            for r in json.load(f):
                if r['stageId'] in want:
                    found[r['stageId']] = {'track': r['track'], 'menuName': r.get('menuName') or r['track'],
                                           'lengthM': round(r['lengthM']), 'modelS': model_s(r['points'], *GROUND[r['stageId'][0]]),
                                           'points': thin(r['points'])}
    missing = sorted(set(want) - set(found))
    if missing:
        raise SystemExit('no route for ' + ', '.join(missing))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(found, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('%d stages, %d kB' % (len(found), os.path.getsize(OUT) // 1024))


if __name__ == '__main__':
    main(sys.argv[1])
