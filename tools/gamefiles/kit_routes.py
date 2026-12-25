"""Routes of the stages a maker's kit builds on the player's PC with ACR Extra Stages (Hattori Rally's Lousã, 18 Nov 2026; the
Fafe of 25 Dec 2026): the kit has no built stage to read, but its stage.json (acrxs/stage-ir) and the builder's own placement
(StageBuild.cs Solve / SolveBounds, in the kit's licenses folder) give it: the same on every PC. Checked on Lousã, whose route
read from its built level it gives: the start and the finish to the centimetre.

    python kit_routes.py <out.json> <whole lines.json> <"track name|stage id|stage.json"> [...]     (as tcacr_routes.py)"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcacr_routes import route  # noqa: E402

HOST = (-2048, 802, -964, 2048)          # Hafren South's world box, x and z (StageBuild.cs World.Host), its y 305..534
SAFE = (-1950, 802, -964, 2048)
FLOOR_Y, TOP_Y, SLACK = 333, 534, 100


def placement(ir, margin):
    """(theta, cx, cz, tx, tz): in the host's own region when the route fits it with 100 m to spare, else turned to the
    smallest box around the host's centre (--bounds 1: margin metres around the route)."""
    pts = [(p[0], p[2]) for g in ir['gates'] for p in (g['crossing'], g['left'], g['right'])]
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    cx, cz = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2

    def box(deg):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        px = [c * (x - cx) + s * (z - cz) for x, z in pts]
        pz = [-s * (x - cx) + c * (z - cz) for x, z in pts]
        return max(px) - min(px), max(pz) - min(pz), (min(px) + max(px)) / 2, (min(pz) + max(pz)) / 2

    def middle(b, deg, area):
        return deg, cx, cz, (area[0] + area[1]) / 2 - b[2], (area[2] + area[3]) / 2 - b[3]
    low, high = (ir['collision']['bounds'][k][1] for k in ('min', 'max'))
    if FLOOR_Y + high - low + 10 <= TOP_Y:
        best = (-1e9, 0, None)
        for deg in range(360):
            b = box(deg)
            slack = min((SAFE[1] - SAFE[0] - b[0]) / 2, (SAFE[3] - SAFE[2] - b[1]) / 2)
            if slack > best[0] + 1e-6:
                best = (slack, deg, b)
        if best[0] >= SLACK:
            return middle(best[2], best[1], SAFE)
    best = (1e18, 0, None)
    for deg in range(180):
        b = box(deg)
        area = (b[0] + 2 * margin) * (b[1] + 2 * margin)
        if area < best[0] - 1e-6:
            best = (area, deg, b)
    return middle(best[2], best[1], HOST)


MARGIN = 640           # (the builder's own number is not in the kit; both kits get the same place with 0 to 2000 m)


if __name__ == '__main__':
    out, whole = [], {}
    for a in sys.argv[3:]:
        track, sid, path = a.split('|')
        with open(path, encoding='utf-8') as f:
            where = placement(json.load(f), MARGIN)
        r, whole[track] = route(track, sid, path, where)
        out.append(r)
        print('%-32s %-28s %6d m  theta %d about (%.1f, %.1f), t (%.1f, %.1f)  start %s finish %s' % (
            track, sid, r['lengthM'], *where, r['points'][0], r['points'][-1]))
    for p, v in ((sys.argv[1], out), (sys.argv[2], whole)):
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(v, f, ensure_ascii=False)
