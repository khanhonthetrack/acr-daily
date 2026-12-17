"""A community stage's whole road on the real roads, faster than fit.py: every rotation (1 degree) and every position in
the square at once (an FFT of the roads' distance map with the road's own points), mirrored in x as every map of the game
is, then refined on the roads themselves. python fit_line.py <lines.json> <name>=<lat>,<lon>,<km> ...   (lines.json:
{name: [[x, y], ...]}, game metres: a route of community_routes.py, or the whole centre line when the stage is a part of
it) -> geofits.js entries; second best too, to see that the best one stands alone."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402
from scipy.optimize import minimize  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402
import fit  # noqa: E402

CELL, CAP = 20.0, 120.0


def fit_line(line, lat, lon, km, rots=(0, 360)):
    roads = fit.road_points(fit.osm_roads(lat, lon, km), lat, lon)
    tree = cKDTree(roads)
    R = km * 1000
    n = int(2 * R / CELL)
    grid = np.ones((n, n), bool)
    ij = ((roads + R) / CELL).astype(int)
    ok = (ij >= 0).all(1) & (ij < n).all(1)
    grid[ij[ok, 1], ij[ok, 0]] = False
    field = CAP - np.minimum(distance_transform_edt(grid) * CELL, CAP)        # (near a road: high)
    N = 2 * n
    F = np.fft.rfft2(field, (N, N))
    P = fit.resample(np.array(line, float), 500)
    c0 = P.mean(0)
    cands = []
    for rot in np.arange(rots[0], rots[1], 1.0):
        a = fit.transform(P - c0, rot, 'x', 0, 0)
        k = np.round(a / CELL).astype(int)
        m = np.zeros((N, N), np.float32)
        np.add.at(m, (k[:, 1] % N, k[:, 0] % N), 1.0)
        s = np.fft.irfft2(F * np.conj(np.fft.rfft2(m)), (N, N))[:n, :n]
        for _ in range(2):
            j = np.unravel_index(int(s.argmax()), s.shape)
            cands.append((float(s[j]) / len(P), rot, j[1] * CELL - R, j[0] * CELL - R))
            s[max(0, j[0] - 20):j[0] + 21, max(0, j[1] - 20):j[1] + 21] = 0
    cands.sort(reverse=True)
    out = []
    for _s, rot, e, nn in cands[:14]:
        def cost(v):
            d, _ = tree.query(fit.transform(P - c0, v[0], 'x', v[1], v[2]))
            return float(np.minimum(d, 60).mean())
        v = np.array([rot, e, nn])
        for size in (30.0, 6.0):
            sim = np.array([v, v + [1.0 * size / 30, 0, 0], v + [0, size, 0], v + [0, 0, size]])
            v = minimize(cost, v, method='Nelder-Mead', options={'initial_simplex': sim, 'xatol': 0.005, 'fatol': 0.002}).x
        d, _ = tree.query(fit.transform(P - c0, v[0], 'x', v[1], v[2]))
        if all(abs((v[0] - o[2][0] + 180) % 360 - 180) > 2 or math.hypot(v[1] - o[2][1], v[2] - o[2][2]) > 60 for o in out):
            out.append((float(np.median(d)), float(np.percentile(d, 90)), v))
    out.sort(key=lambda o: o[0] + 0.3 * o[1])
    med, p90, v = out[0]
    o0 = fit.transform(-c0[None], v[0], 'x', v[1], v[2])[0]                    # (the game's 0, 0)
    g = {'lat': round(lat + o0[1] / fit.M_LAT, 7), 'lon': round(lon + o0[0] / fit.m_lon(lat), 7),
         'rotDeg': round(float(v[0]) % 360, 2), 'mirror': 'x', 'medianM': round(med, 1), 'p90M': round(p90, 1), 'ok': p90 < 40}
    return g, [(round(a, 1), round(b, 1), round(float(w[0]) % 360, 1)) for a, b, w in out[1:3]]


if __name__ == '__main__':
    lines = json.load(open(sys.argv[1], encoding='utf-8'))
    for arg in sys.argv[2:]:
        name, where = arg.split('=')
        la, lo, km, *rots = where.split(',')      # (a rotation known from a neighbour: two more, from and to)
        try:
            g, rest = fit_line(lines[name], float(la), float(lo), int(km), tuple(map(float, rots)) or (0, 360))
            print(name, json.dumps(g), 'next best (median, 90 %, rot):', rest, flush=True)
        except (SystemExit, Exception) as e:
            print(name, 'FAILED', type(e).__name__, e, flush=True)
