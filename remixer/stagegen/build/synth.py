# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Generated ground along a route: a road cross-section (crowned surface, verge,
ditch) and a strip of terrain either side, as triangle meshes in metres (world
x, y, z up). The first building block of synthetic stages: the road the car
drives on comes from this, not from a level's track tiles.

On the inside of tight corners the lateral offsets are limited to a fraction
of the corner radius, so the strip never folds over itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from ..geometry import resample


@dataclass
class Strip:
    road_v: np.ndarray  # (N, 3)
    road_t: np.ndarray  # (M, 3) indices into road_v
    terrain_v: np.ndarray
    terrain_t: np.ndarray
    road_uv: np.ndarray | None = None  # (N, 2): across the road 0..1, along it 1 per 7 m
    terrain_uv: np.ndarray | None = None  # (N, 2): world x, y / 20 m
    road_row: np.ndarray | None = None  # (M,) cross-section row of each triangle (for cutting into pieces)
    terrain_row: np.ndarray | None = None
    terrain_lat: np.ndarray | None = None  # (M,) farthest lateral offset of each terrain triangle's columns (m)
    terrain_edge: np.ndarray | None = None  # (N,) bool: a terrain vertex on the strip's outline
    terrain_vlat: np.ndarray | None = None  # (N,) each terrain vertex's lateral offset (m, unsigned)


TERRAIN_UV_M = 2048.0  # terrain and ground UVs: 0..1 over this many metres, like a game terrain tile
MAX_GRADE = 0.12  # steepest generated grade (rally roads reach 10-15 %)

# pacenote severity -> corner radius range (m): 1 slowest (plus hairpins), 6 fastest
SEVERITY_RADIUS = {
    1: (14.0, 25.0),
    2: (25.0, 40.0),
    3: (40.0, 60.0),
    4: (60.0, 100.0),
    5: (100.0, 160.0),
    6: (160.0, 280.0),
}
DEFAULT_MIX = {1: 0.08, 2: 0.14, 3: 0.22, 4: 0.24, 5: 0.18, 6: 0.14}


def corner_mix(spec: str) -> dict:
    """'slow:20,medium:50,fast:30' (slow = severity 1-2, medium 3-4, fast 5-6)
    or per severity '1:10,4:40,...' -> {severity: weight}; empty: the default."""
    if not spec.strip():
        return dict(DEFAULT_MIX)
    groups = {"slow": (1, 2), "medium": (3, 4), "fast": (5, 6)}
    out = {k: 0.0 for k in SEVERITY_RADIUS}
    for part in spec.replace(" ", "").split(","):
        name, _, val = part.partition(":")
        sevs = groups.get(name.lower()) or ((int(name),) if name.isdigit() and int(name) in out else None)
        if sevs is None or not val:
            raise ValueError(f"corner mix: {part!r} (use slow/medium/fast or 1-6, e.g. slow:20,medium:50,fast:30)")
        for s_ in sevs:
            out[s_] += float(val) / len(sevs)
    if sum(out.values()) <= 0:
        raise ValueError("corner mix: all shares are zero")
    return out


def road_widths(P: np.ndarray, mean: float, var: float, w_start: float, w_end: float, seed: int = 0) -> np.ndarray:
    """Width (m) at each point of a generated road: around `mean`, varying
    smoothly by about +-var, running from w_start at the start and into w_end
    at the end (over 60 m each)."""
    from scipy.ndimage import gaussian_filter1d

    n = len(P)
    rng = np.random.default_rng(seed + 11)
    v = gaussian_filter1d(rng.normal(0.0, 1.0, n), 75.0)  # ~150 m waves (points 2 m apart)
    v /= max(np.abs(v).max(), 1e-9)
    w = mean * (1.0 + var * v)
    a = np.clip(np.arange(n) * 2.0 / 60.0, 0.0, 1.0)
    b = np.clip((n - 1 - np.arange(n)) * 2.0 / 60.0, 0.0, 1.0)
    w = w * a + w_start * (1 - a)
    return w * b + w_end * (1 - b)


def pacenote_plan(text: str, ds: float = 2.0):
    """A road written as pacenotes -> (curvature every ds m (1/m, + = right in the game),
    height offsets every ds m). Notes: L1..L6 / R1..R6 (the severity sets the
    radius), modifiers long / short (how far it turns), tightens / opens (the
    radius changes through it), into (no straight to the next note), a number
    (a straight of that many metres), crest / dip (a rise / drop of 3 m over
    60 m). Without into or a number, notes are 40 m apart."""
    toks = text.replace(",", " ").split()
    kap: list = []
    dz: list = []
    gap = 40.0
    i = 0

    def straight(m):
        n = int(m / ds)
        kap.extend([0.0] * n)
        dz.extend([0.0] * n)

    pending = None  # crest / dip for the next stretch
    while i < len(toks):
        t = toks[i].lower()
        i += 1
        if t.replace(".", "", 1).isdigit():
            straight(float(t))
            gap = 0.0
            continue
        if t == "into":
            gap = 0.0
            continue
        if t in ("crest", "dip"):
            pending = 1.0 if t == "crest" else -1.0
            continue
        m = re.fullmatch(r"([lr])([1-6])", t)
        if not m:
            raise ValueError(f"pacenote {toks[i - 1]!r} not understood (e.g. L4 long into R2 tightens 100 crest R5)")
        if gap:
            straight(gap)
        gap = 40.0
        # the game's world is left-handed (y mirrored against these numbers):
        # positive curvature here is a right-hander there
        d = -1.0 if m.group(1) == "l" else 1.0
        sev = int(m.group(2))
        mods = set()
        while i < len(toks) and toks[i].lower() in ("long", "short", "tightens", "opens"):
            mods.add(toks[i].lower())
            i += 1
        r_lo, r_hi = SEVERITY_RADIUS[sev]
        r = (r_lo + r_hi) / 2
        ang = np.radians(110.0 if sev <= 2 else 60.0)
        ang *= 1.6 if "long" in mods else (0.5 if "short" in mods else 1.0)
        arc = r * ang
        ramp = min(max(0.25 * arc, 10.0), 60.0)
        n_r, n_c = max(int(ramp / ds), 1), max(int((arc - ramp) / ds), 1)
        f = np.linspace(1.0, 0.7 if "tightens" in mods else (1.4 if "opens" in mods else 1.0), n_c)
        seg = list(np.linspace(0.0, d / r, n_r)) + list(d / (r * f)) + list(np.linspace(d / (r * f[-1]), 0.0, n_r))
        kap.extend(seg)
        dz.extend([0.0] * len(seg))
        if pending is not None:  # the rise / drop right after the corner
            n = int(60.0 / ds)
            kap.extend([0.0] * n)
            dz.extend(list(pending * 3.0 * np.sin(np.linspace(0.0, np.pi, n))))
            pending = None
    straight(40.0)
    return np.array(kap), np.array(dz)


def _curvature_plan(length: float, rng, mix: dict, ds: float):
    """Curvature along the road (1/m, + = left) every ds m: straights and
    corners in turn, each corner with linear entry and exit ramps (clothoids)
    and a constant middle; the severity from `mix` sets its radius."""
    sev = np.array(sorted(mix))
    p = np.array([mix[k] for k in sev], float)
    p /= p.sum()
    k_out = []
    last_dir = 1
    while len(k_out) * ds < length:
        k_out += [0.0] * int(rng.uniform(25.0, 160.0) / ds)  # straight
        s_ = int(rng.choice(sev, p=p))
        r = rng.uniform(*SEVERITY_RADIUS[s_])
        ang = np.radians(rng.uniform(25.0, 100.0) if s_ > 2 else rng.uniform(60.0, 170.0))
        d = -last_dir if rng.random() < 0.7 else last_dir  # mostly alternating
        last_dir = d
        arc = r * ang
        ramp = min(max(0.25 * arc, 10.0), 60.0)
        n_r, n_c = max(int(ramp / ds), 1), max(int((arc - ramp) / ds), 1)  # ramps turn half as much each
        k_out += list(np.linspace(0.0, d / r, n_r)) + [d / r] * n_c + list(np.linspace(d / r, 0.0, n_r))
    return np.array(k_out[: int(length / ds)])


def generate_middle(
    p0: np.ndarray,
    heading0: float,
    grade0: float,
    length: float,
    seed: int = 0,
    mix: dict | None = None,
    avoid: np.ndarray | None = None,
    end_grade: float = 0.0,
    clearance: float = 70.0,
    tries: int = 200,
    notes: str | None = None,
) -> np.ndarray:
    """A generated road from p0 (3,) heading heading0 (rad, x axis = 0) and
    grade grade0: about `length` m of straights and corners (see
    _curvature_plan), its height a smooth, grade-limited profile ending at
    end_grade. Layouts that come within `clearance` m of themselves (or of
    the points `avoid`) are rejected and drawn again. Returns (N, 3) every 2 m."""
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree

    ds = 2.0
    mix = mix or DEFAULT_MIX
    planned = pacenote_plan(notes, ds) if notes else None  # a road written as pacenotes
    for k in range(1 if planned is not None else tries):
        rng = np.random.default_rng(seed * 1000 + k)
        kap = planned[0] if planned is not None else _curvature_plan(length, rng, mix, ds)
        h = heading0 + np.r_[0.0, np.cumsum(kap[:-1] * ds)]
        xy = p0[:2] + np.r_[[np.zeros(2)], np.cumsum(np.c_[np.cos(h), np.sin(h)][:-1] * ds, axis=0)]
        # long climbs and descents (~120 m smoothing) with crests and dips on
        # them (~40 m smoothing); the long ones alone felt flat. The short ones
        # keep the vertical radius around 1 km (no jumps out of nowhere)
        g_long = gaussian_filter1d(rng.normal(0.0, 1.0, len(kap)), 60.0)
        g_short = gaussian_filter1d(rng.normal(0.0, 1.0, len(kap)), 20.0)
        g = g_long / max(float(g_long.std()), 1e-9) * 0.055 + g_short / max(float(g_short.std()), 1e-9) * 0.025
        g = np.clip(g, -MAX_GRADE, MAX_GRADE)
        n = len(g)
        w0 = np.clip(1.0 - np.arange(n) * ds / 80.0, 0.0, 1.0)  # starts with the incoming grade
        w1 = np.clip(1.0 - (n - 1 - np.arange(n)) * ds / 80.0, 0.0, 1.0)  # ends with the outgoing one
        g = g * (1 - w0) * (1 - w1) + grade0 * w0 + end_grade * w1
        z = p0[2] + np.r_[0.0, np.cumsum(g[:-1] * ds)]
        if planned is not None:
            z = z + planned[1][: len(z)]  # crests and dips
        P = np.c_[xy, z]
        # clearance from itself (points more than 3 clearances apart along the road)
        tree = cKDTree(P[:, :2])
        pairs = tree.query_pairs(clearance, output_type="ndarray")
        if len(pairs) and (np.abs(pairs[:, 0] - pairs[:, 1]) * ds > 3 * clearance).any():
            continue
        if avoid is not None and len(avoid):
            # not near where they meet: the end of `avoid` touches the start
            n_skip = int(3 * clearance / ds)
            av = np.asarray(avoid)[: max(len(avoid) - n_skip, 1), :2]
            d_, _ = cKDTree(av).query(P[n_skip:, :2])
            if len(d_) and d_.min() < clearance:
                continue
        return P
    if planned is not None:
        raise ValueError(
            "the pacenotes make a road that comes back near itself (within "
            f"{clearance:.0f} m): add straights (numbers) or turn the other way somewhere"
        )
    raise ValueError(f"no generated road of {length:.0f} m kept clear of itself in {tries} tries")


def ground_field(cl: np.ndarray, seed: int = 0, hill_amp: float = 60.0, near_amp: float = 15.0):
    """Height of the surrounding ground, H(xy (N, 2)) -> z (N,) in metres: at
    the road's height along the route (smoothly averaged), with relief from
    20 m out, full by 80 m (near_amp: typical height of hillsides and hollows beside the
    road, ~150 m across) and gentle hills further out (low-frequency value
    noise, growing with distance)."""
    from scipy.ndimage import gaussian_filter
    from scipy.interpolate import RegularGridInterpolator
    from scipy.spatial import cKDTree

    R = resample(np.asarray(cl, np.float64), 10.0)
    tree = cKDTree(R[:, :2])
    rng = np.random.default_rng(seed + 7)
    lo, hi = R[:, :2].min(0) - 8000.0, R[:, :2].max(0) + 8000.0
    cell = 250.0
    gx, gy = np.arange(lo[0], hi[0] + cell, cell), np.arange(lo[1], hi[1] + cell, cell)
    noise = gaussian_filter(rng.normal(0.0, 1.0, (len(gx), len(gy))), 3.0)
    noise /= max(np.abs(noise).max(), 1e-9)
    hills = RegularGridInterpolator((gx, gy), noise, bounds_error=False, fill_value=0.0)
    # relief near the road (hillsides rising on one side, falling on the
    # other): at road height out to 200 m, the land around felt flat
    lo2, hi2 = R[:, :2].min(0) - 600.0, R[:, :2].max(0) + 600.0
    cell2 = 40.0
    gx2, gy2 = np.arange(lo2[0], hi2[0] + cell2, cell2), np.arange(lo2[1], hi2[1] + cell2, cell2)
    near_noise = gaussian_filter(rng.normal(0.0, 1.0, (len(gx2), len(gy2))), 2.5)
    near_noise /= max(float(near_noise.std()), 1e-9)
    relief = RegularGridInterpolator((gx2, gy2), near_noise, bounds_error=False, fill_value=0.0)

    def H(xy):
        xy = np.atleast_2d(xy)[:, :2]
        d, idx = tree.query(xy, k=8)
        w = 1.0 / np.maximum(d, 1.0) ** 2
        z_near = (R[idx, 2] * w).sum(1) / w.sum(1)
        near = np.clip((d[:, 0] - 20.0) / 60.0, 0.0, 1.0)
        far = np.clip((d[:, 0] - 200.0) / 1500.0, 0.0, 1.0)
        return (
            z_near
            + near_amp * near * relief(xy)
            + hill_amp * far * (0.6 + hills(xy))
            + 0.02 * np.maximum(d[:, 0] - 200.0, 0.0) * far
        )

    return H


def ground_tiles(
    cl: np.ndarray, H, margin: float = 2500.0, spacing: float = 30.0, n_side: int = 70, sink_m: float = 150.0
):
    """The surrounding ground as square grid tiles (n_side x n_side vertices,
    `spacing` apart) over the route's surroundings: [(V (N, 3), T (M, 3), uv)].
    Under the road's own strip (within sink_m of the route) the grid sinks
    by up to 3 m, so it never shows through the strip's terrain."""
    from scipy.spatial import cKDTree

    R = resample(np.asarray(cl, np.float64), 10.0)
    tree = cKDTree(R[:, :2])
    lo, hi = R[:, :2].min(0) - margin, R[:, :2].max(0) + margin
    size = spacing * (n_side - 1)
    tiles = []
    i = np.arange(n_side)
    gi, gj = np.meshgrid(i, i, indexing="ij")
    T = []
    for a in range(n_side - 1):
        for b in range(n_side - 1):
            v0 = a * n_side + b
            T.append([v0, v0 + n_side, v0 + 1])
            T.append([v0 + 1, v0 + n_side, v0 + n_side + 1])
    T = np.array(T)
    for x0 in np.arange(lo[0], hi[0], size):
        for y0 in np.arange(lo[1], hi[1], size):
            XY = np.c_[x0 + gi.ravel() * spacing, y0 + gj.ravel() * spacing]
            Z = H(XY)
            d, _ = tree.query(XY)
            s = np.clip(1.0 - d / sink_m, 0.0, 1.0)
            Z = Z - 3.0 * s * s * (3 - 2 * s)
            tiles.append((np.c_[XY, Z], T.copy(), XY / TERRAIN_UV_M))
    return tiles


def coarse(V: np.ndarray, uv: np.ndarray, n_side: int, k: int):
    """A ground tile at every k-th grid point (for the template's lower LODs)."""
    idx = np.arange(0, n_side, k)
    if idx[-1] != n_side - 1:
        idx = np.r_[idx, n_side - 1]
    m = len(idx)
    sel = (idx[:, None] * n_side + idx[None, :]).ravel()
    T = []
    for a in range(m - 1):
        for b in range(m - 1):
            v0 = a * m + b
            T.append([v0, v0 + m, v0 + 1])
            T.append([v0 + 1, v0 + m, v0 + m + 1])
    return V[sel], np.array(T), uv[sel]


def under_route(V: np.ndarray, T: np.ndarray, cl: np.ndarray, below: float = 2.0,
                lats=(0.0, 4.0, -4.0, 8.0, -8.0, 15.0, -15.0), step: float = 2.0, rounds: int = 4) -> np.ndarray:
    """A ground mesh (V (N, 3), T (M, 3)) kept `below` m under the route: wherever its surface comes within that of the
    route line (along it every `step` m, and at the lateral offsets `lats`), the corners of the triangle there go
    down by the difference. -> the new V (a copy).

    The surrounding ground's coarse LODs (coarse: every 2nd / 4th point of the 30 m grid) span 60-120 m per
    triangle: where the road runs in a dip, a triangle with its corners on both slopes passed over it. On Elatia's
    start road the 60 m LOD lay 1 m over it from 14 to 38 m and the 120 m one up to 12 m: the game drew them close
    up, the car under a grid of ground (ACR DAILY 13 Dec 2026, R6 "underworld"). The 30 m grid itself sinks 3 m
    under the route (ground_tiles)."""
    from scipy.spatial import cKDTree

    V = np.array(V, np.float64)
    T = np.asarray(T, np.int64)
    C = resample(np.asarray(cl, np.float64), step)
    t = np.gradient(C[:, :2], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.c_[-t[:, 1], t[:, 0]]
    Q = np.concatenate([C[:, :2] + n * lat for lat in lats])
    zq = np.tile(C[:, 2], len(lats)) - below
    for _ in range(rounds):
        A = V[T]
        cen = A[:, :, :2].mean(1)
        rad = np.linalg.norm(A[:, :, :2] - cen[:, None, :], axis=2).max(1)
        tree = cKDTree(cen)
        cand = tree.query_ball_point(Q, r=float(rad.max()) + 1e-6)
        drop = np.zeros(len(V))
        any_ = False
        for qi, cs in enumerate(cand):
            if not cs:
                continue
            cs = np.asarray(cs)
            a, b, c = A[cs, 0], A[cs, 1], A[cs, 2]
            v0, v1, v2 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], Q[qi] - a[:, :2]
            d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
            d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
            den = d00 * d11 - d01 * d01
            with np.errstate(divide="ignore", invalid="ignore"):
                w1 = (d11 * d20 - d01 * d21) / den
                w2 = (d00 * d21 - d01 * d20) / den
            w0 = 1.0 - w1 - w2
            ins = (den != 0) & (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
            for j in np.flatnonzero(ins):
                z = w0[j] * a[j, 2] + w1[j] * b[j, 2] + w2[j] * c[j, 2]
                over = z - zq[qi]
                if over > 1e-3:
                    tri = T[cs[j]]
                    drop[tri] = np.maximum(drop[tri], over)
                    any_ = True
        if not any_:
            break
        V[:, 2] -= drop
    return V


class Bend:
    """Bends real road onto a generated one: a point of the source road given
    as (distance along the source route s, lateral offset l, height above it)
    goes to the same values on the generated road. Source distances
    [s_a, s_b] land on the new route from new_a on."""

    def __init__(self, src_pts, src_s, s_a, s_b, new_cl, new_a, lim):
        from scipy.spatial import cKDTree

        s = np.arange(max(s_a - 20.0, src_s[0]), min(s_b + 20.0, src_s[-1]), 1.0)
        self.C = np.c_[[np.interp(s, src_s, src_pts[:, k]) for k in range(3)]].T
        self.s = s
        t = np.gradient(self.C[:, :2], axis=0)
        self.t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        self.tree = cKDTree(self.C[:, :2])
        self.s_a, self.s_b, self.lim = s_a, s_b, lim
        self.new = np.asarray(new_cl, np.float64)
        self.new_s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(self.new[:, :2], axis=0), axis=1))]
        tn = np.gradient(self.new[:, :2], axis=0)
        self.new_t = tn / np.maximum(np.linalg.norm(tn, axis=1, keepdims=True), 1e-9)
        self.new_a = new_a
        self.k, self.hw = 1.0, None  # see widen()

    def widen(self, k: float, hw):
        """Road k times as wide: lateral offsets within the road's half width
        hw(s) (s: source distance) scaled by k, those beyond moved out by
        (k - 1) hw."""
        self.k, self.hw = float(k), hw

    def lat_out(self, lat, s):
        """A source lateral offset -> the new road's (with the widening)."""
        if self.k == 1.0 or self.hw is None:
            return lat
        hw = self.hw(s)
        return np.where(np.abs(lat) <= hw, lat * self.k, lat + np.sign(lat) * (self.k - 1.0) * hw)

    def lat_in(self, lat, s):
        """The inverse of lat_out: a new road's lateral offset -> the source's."""
        if self.k == 1.0 or self.hw is None:
            return lat
        hw = self.hw(s)
        return np.where(np.abs(lat) <= self.k * hw, lat / self.k, lat - np.sign(lat) * (self.k - 1.0) * hw)

    def __call__(self, P, lim=None):
        """World points (N, 3) m -> (new points (N, 3), inside (N,) bool);
        lim: lateral limit for `inside` (default: the one given)."""
        lim = self.lim if lim is None else lim
        P = np.atleast_2d(np.asarray(P, np.float64))
        _, i = self.tree.query(P[:, :2])
        d = P[:, :2] - self.C[i, :2]
        n = np.c_[-self.t[i, 1], self.t[i, 0]]
        s = self.s[i] + (d * self.t[i]).sum(1)
        lat = (d * n).sum(1)
        dz = P[:, 2] - self.C[i, 2]
        inside = (s >= self.s_a) & (s <= self.s_b) & (np.abs(lat) <= lim)
        sn = np.clip(self.new_a + (s - self.s_a), 0.0, self.new_s[-1])
        cx = np.interp(sn, self.new_s, self.new[:, 0])
        cy = np.interp(sn, self.new_s, self.new[:, 1])
        cz = np.interp(sn, self.new_s, self.new[:, 2])
        tx = np.interp(sn, self.new_s, self.new_t[:, 0])
        ty = np.interp(sn, self.new_s, self.new_t[:, 1])
        nrm = np.hypot(tx, ty)
        tx, ty = tx / nrm, ty / nrm
        lat = self.lat_out(lat, s)
        return np.c_[cx - ty * lat, cy + tx * lat, cz + dz], inside


class RealSection:
    """The source stage's real cross-section along its route, from its
    collision triangles (metres, world, z up): the ground's height above the
    route line at (distance along the route s, lateral offset lat, + = left),
    and the road's half width (where its surface material runs out)."""

    def __init__(self, tris, road_tri, src_pts, src_s):
        from .drivecheck import Collision

        self.col = Collision(
            tris=np.asarray(tris, np.float64),
            mesh=np.asarray(road_tri, np.int64),
            up=np.ones(len(tris)),
            materials=[],
            actors=[],
        )
        self.road_tri = np.asarray(road_tri, bool)
        self.pts, self.src_s = np.asarray(src_pts, np.float64), np.asarray(src_s, np.float64)
        t = np.gradient(self.pts[:, :2], axis=0)
        self.t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)

    def _frame(self, s):
        c = np.c_[[np.interp(s, self.src_s, self.pts[:, k]) for k in range(3)]].T
        tx, ty = np.interp(s, self.src_s, self.t[:, 0]), np.interp(s, self.src_s, self.t[:, 1])
        nrm = np.maximum(np.hypot(tx, ty), 1e-9)
        return c, np.c_[-ty / nrm, tx / nrm]

    def _probe(self, s, lat):
        from .drivecheck import probe

        s, lat = np.broadcast_arrays(np.asarray(s, np.float64), np.asarray(lat, np.float64))
        c, n = self._frame(s.ravel())
        Q = c[:, :2] + n * lat.ravel()[:, None]
        # the highest surface up to 15 m over the route line (embankments),
        # nothing higher (bridges, other roads above)
        z, ti = probe(self.col, Q, c[:, 2], above=15.0)
        return (z - c[:, 2]).reshape(s.shape), ti.reshape(s.shape)

    def dz(self, s, lat):
        """Ground height above the route line (NaN where there is none)."""
        return self._probe(s, lat)[0]

    def half_width(self, s, step: float = 0.25, reach: float = 10.0):
        """The road's half width at each s: the farther edge of the run of road
        surface around the route line (median over ~25 m)."""
        s = np.asarray(s, np.float64)
        lat = np.arange(-reach, reach + step / 2, step)
        _, ti = self._probe(s[:, None], lat[None, :])
        road = (ti >= 0) & self.road_tri[np.maximum(ti, 0)]
        mid = len(lat) // 2
        hw = np.full(len(s), np.nan)
        for k in range(len(s)):
            r = road[k]
            if not r[mid - 2 : mid + 3].any():
                continue
            lo = mid
            while lo > 0 and r[lo - 1]:
                lo -= 1
            hi = mid
            while hi < len(lat) - 1 and r[hi + 1]:
                hi += 1
            hw[k] = max(-lat[lo], lat[hi]) + step / 2
        ok = np.isfinite(hw)
        if not ok.any():
            return hw
        hw = np.interp(s, s[ok], hw[ok])
        k = max(1, int(round(25.0 / max(np.median(np.diff(s)) if len(s) > 1 else 25.0, 1e-6))))
        from scipy.ndimage import median_filter

        return median_filter(hw, size=k, mode="nearest")


def sub_mesh(V, T, uv, rows, r0: int, r1: int):
    """The triangles of cross-section rows [r0, r1), with their own vertices."""
    sel = (rows >= r0) & (rows < r1)
    used, inv = np.unique(T[sel], return_inverse=True)
    return V[used], inv.reshape(-1, 3), uv[used]


def cut_plan(strip, caps: list) -> list[tuple[int, int]]:
    """Cut a strip along the route into consecutive row ranges, one per
    template. strip: one Strip, or one per LOD (each LOD's rows twice as far
    apart as the one before); caps[k] = (road caps, terrain caps) of the k-th
    template, each (vertices, triangles) or a list of them per LOD. Every
    LOD must fit (with only LOD0 checked, a template's coarse LODs stayed
    empty and the coarse filler showed through at a distance). Raises
    ValueError if the templates can't hold the whole strip."""
    strips = strip if isinstance(strip, (list, tuple)) else [strip]
    s0_ = strips[0]
    n_rows = int(max(s0_.road_row.max(), s0_.terrain_row.max())) + 1
    out, r0 = [], 0
    for road_c, terr_c in caps:
        if r0 >= n_rows:
            break
        road_c = road_c if isinstance(road_c, list) else [road_c]
        terr_c = terr_c if isinstance(terr_c, list) else [terr_c]

        def fits(r1):
            for k, st in enumerate(strips[: min(len(road_c), len(terr_c))]):
                f = 2**k  # LOD k's rows are f times as far apart
                a_, b_ = r0 // f, -(-r1 // f)
                a = sub_mesh(st.road_v, st.road_t, st.road_uv, st.road_row, a_, b_)
                b = sub_mesh(st.terrain_v, st.terrain_t, st.terrain_uv, st.terrain_row, a_, b_)
                (rv, rt), (tv, tt) = road_c[k], terr_c[k]
                if not (len(a[0]) <= rv and len(a[1]) <= rt and len(b[0]) <= tv and len(b[1]) <= tt):
                    return False
            return True

        lo, hi = r0, n_rows  # largest r1 that fits (binary search)
        if not fits(r0 + 1):
            continue
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if fits(mid):
                lo = mid
            else:
                hi = mid - 1
        out.append((r0, lo))
        r0 = lo
    if r0 < n_rows:
        raise ValueError(f"templates hold {r0} of {n_rows} cross-section rows")
    return out


# the columns beside the road with more of them where the real terrain is followed out there (profile's fine)
FINE_COLS = np.array([5.5, 7.0, 10.0, 13.0, 17.0, 22.0, 27.0, 32.0, 38.0, 45.0, 52.0, 60.0, 70.0, 80.0, 100.0, 125.0])


def profile(half_road: float, reach: float, fine: bool = False):
    """Lateral offsets (m, + = left) and heights relative to the route line:
    2 % crown on the road, a verge falling to a 0.6 m ditch, then a bank rising
    gently out to `reach`."""
    out = FINE_COLS if fine else np.array([5.5, 7.0, 10.0, 15.0, 22.0, 32.0, 45.0, 60.0, 80.0, 100.0])
    out = out[(out > half_road + 2.0 + 1e-6) & (out < reach - 1e-6)]
    side = np.r_[half_road + 1.0, half_road + 2.0, out, reach]
    road = np.linspace(-half_road, half_road, 7)
    lat = np.r_[-side[::-1], road, side]
    a = np.abs(lat)
    dz = np.where(
        a <= half_road,
        -0.02 * a,
        np.where(
            a <= half_road + 1.0,
            -0.02 * half_road - 0.5 * (a - half_road),
            np.where(
                a <= half_road + 2.0, -0.6, -0.6 + 0.04 * (a - half_road - 2.0) + 0.0008 * (a - half_road - 2.0) ** 2
            ),
        ),
    )
    return lat, dz


def _turn_radius(P: np.ndarray) -> np.ndarray:
    """Signed radius (m, + = turning left) along a polyline (large where straight)."""
    t = np.gradient(P[:, :2], axis=0)
    ds = np.maximum(np.linalg.norm(t, axis=1), 1e-9)
    h = np.unwrap(np.arctan2(t[:, 1], t[:, 0]))
    k = np.gradient(h) / ds
    k = np.convolve(k, np.ones(5) / 5, mode="same")
    return 1.0 / np.where(np.abs(k) < 1e-5, 1e-5 * np.sign(k + 1e-12), k)


def _keep_to_own_stretch(C, n, L, half_road, reach, step):
    """Where the route comes back near itself (switchbacks, loops), a cross-
    section's terrain would lie over the other stretch's road: on each side it
    reaches out only while its points are nearer to their own stretch than to
    any other (the offsets beyond the verge are compressed to that, so the
    vertex counts stay the same)."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    from scipy.spatial import cKDTree

    edge = half_road + 2.0
    P = C[:, None, :2] + n[:, None, :] * L[:, :, None]
    _, own = cKDTree(C[:, :2]).query(P.reshape(-1, 2))
    own = own.reshape(L.shape)
    rows = np.arange(len(C))[:, None]
    foreign = np.abs(own - rows) * step > np.abs(L) * 1.5 + 10.0
    out = L.copy()
    for side in (-1, 1):
        cols = np.flatnonzero(np.sign(L[0]) == side)
        cols = cols[np.argsort(np.abs(L[0, cols]))]  # outward
        allowed = np.full(len(C), reach)
        for c in cols:
            hit = foreign[:, c] & (allowed == reach)
            allowed[hit] = np.maximum(np.abs(L[hit, c]) * 0.45, edge + 0.5)  # stop well short of the other road
        allowed = uniform_filter1d(minimum_filter1d(allowed, 15), 9)
        for c in cols:
            a = np.abs(L[:, c])
            beyond = a > edge
            scaled = edge + (a - edge) * (allowed - edge) / max(reach - edge, 1e-6)
            out[:, c] = np.where(beyond, side * np.minimum(a, scaled), L[:, c])
    return out


def no_spikes(D, cols, rise: float = 0.8):
    """Heights (cross-sections, columns) without the peaks narrower than three cross-sections or three columns, where
    they stand over `rise` m: one or two cross-sections reading the top of a cliff or a wall stood up as a pyramid of
    ground beside the road (Bollene, 3 m high at 95 m, ACR DAILY 16 Dec 2026). A bank or a cliff is wider: it stays.
    cols (columns,) bool: the columns looked at (never the road's)."""
    from scipy.ndimage import grey_opening

    if min(D.shape) < 3:
        return D
    low = grey_opening(D, size=(3, 3), mode="nearest")
    return np.where(cols[None, :] & (D - low > rise), low, D)


def no_trenches(D, X, half, step, deep: float = 0.8, reach: float = 14.0):
    """Heights over the route line (cross-sections, columns) with the trenches beside the road filled. A road on top of a
    wall has the drop beside it in its real cross-section; on the inside of a corner the ground farther out comes back
    to the surrounding ground's height, and between the two lay a trench 6 m deep and 3 m wide, 4 m from the road
    (Bollene, 1850 m: a car going wide fell into it and did not get out, ACR DAILY 16 Dec 2026). Filled up to `deep` m
    under the lower of its two sides; ground that goes on down (a slope, a wall with the valley under it) stays.
    X: the offsets (m, + = left), half (cross-sections,): the road's half width; `reach`: how far out from the road's
    edge its outer side is looked for."""
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d

    fill, cap = np.zeros_like(D), np.full_like(D, np.inf)
    mid = np.abs(X).argmin(1)
    for i in range(len(D)):
        for cols in (np.arange(mid[i], D.shape[1]), np.arange(mid[i], -1, -1)):
            a = np.abs(X[i, cols])
            edge = a <= half[i] + 1e-6
            near = a <= half[i] + reach
            z = D[i, cols]
            level = float(z[edge][-1]) if edge.any() else float(z[0])
            inner = np.minimum(np.maximum.accumulate(np.where(edge, level, z)), level)
            outer = np.maximum.accumulate(np.where(near, z, -np.inf)[::-1])[::-1]
            beside = near & ~edge
            fill[i, cols] = np.where(beside, np.maximum(np.minimum(inner, outer) - deep - z, 0.0), 0.0)
            cap[i, cols] = np.where(beside, np.maximum(level - deep - z, 0.0), 0.0)
    if not fill.any():
        return D
    # running out along the road (~15 m), not a step where the trench ends; never over the road's edge
    k = max(int(round(8.0 / step)), 1)
    run = gaussian_filter1d(maximum_filter1d(fill, 2 * k + 1, axis=0, mode="nearest"), 5.0 / step, axis=0, mode="nearest")
    return D + np.maximum(fill, np.minimum(run, cap))


def road_strip(
    cl: np.ndarray,
    half_road: float = 3.5,
    reach: float = 40.0,
    step: float = 2.0,
    seed: int = 0,
    extend: float = 40.0,
    ground=None,
    blend_from: float = 25.0,
    blend_to: float | None = None,
    section=None,
    section_lat: tuple[float, float] = (22.0, 32.0),
    blend=None,
    fine: bool = False,
    made=None,
) -> Strip:
    """Road and terrain along centreline `cl` (N, 3) in metres, running on
    `extend` m straight past both ends (the start and finish areas reach beyond
    the route's ends). section(s (R,), lat (R, C)) -> height above the route
    line (NaN where it has none): a real cross-section (camber, verges,
    ditches) out to section_lat[0], fading into the generated one by
    section_lat[1]; s is the distance along `cl`. blend(s (R,)) -> (from (R,), to (R,)):
    blend_from and blend_to per cross-section; fine: more columns beside the road;
    made(s (R,)) -> (R,) bool: where the road is a generated one (trenches beside it are filled)."""
    cl = np.asarray(cl, np.float64)
    cl_in = cl  # before the extension: the per-point widths refer to it
    if extend > 0:
        a = cl[0] - cl[min(5, len(cl) - 1)]
        b = cl[-1] - cl[max(-6, -len(cl))]
        a[2] = b[2] = 0.0
        a /= max(np.linalg.norm(a), 1e-9)
        b /= max(np.linalg.norm(b), 1e-9)
        cl = np.vstack([cl[0] + a * extend, cl, cl[-1] + b * extend])
    C = resample(cl, step)
    t = np.gradient(C[:, :2], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.c_[-t[:, 1], t[:, 0]]  # left
    # road half width: one value, or one per point of the given centreline
    # (variable width): the cross-section is laid out for the median and each
    # row's road scaled to its own width at the end (the vertex counts stay)
    hw = np.atleast_1d(np.asarray(half_road, np.float64))
    half_road = float(np.median(hw))
    s_rows = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C[:, :2], axis=0), axis=1))] - (extend if extend > 0 else 0)
    if hw.size > 1:
        s_in = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.asarray(cl_in)[:, :2], axis=0), axis=1))]
        hw_rows = np.interp(s_rows, s_in, hw[: len(s_in)] if len(hw) >= len(s_in) else np.resize(hw, len(s_in)))
    else:
        hw_rows = np.full(len(C), half_road)
    lat, dz = profile(half_road, reach, fine)
    R = _turn_radius(C)
    # inside of a corner: offsets beyond the road shrink to <= 0.7 R (no folding)
    L = np.repeat(lat[None, :], len(C), axis=0)
    inside = np.sign(L) == np.sign(R)[:, None]
    if fine:  # (changing gently along the road: next to each other, a pulled in cross-section and a wide one fold)
        from scipy.ndimage import minimum_filter1d, uniform_filter1d

        R_ = np.minimum(np.abs(R), 400.0)
        k_ = max(int(round(12.0 / step)), 1)
        lims = [uniform_filter1d(minimum_filter1d(np.where(sg * R > 0, R_, 400.0), 2 * k_ + 1), k_ + 1) for sg in (1, -1)]
        lim = np.maximum(0.7 * np.where(np.sign(L) > 0, lims[0][:, None], lims[1][:, None]), half_road + 2.5)
        inside = lim < reach
    else:
        lim = np.maximum(0.7 * np.abs(R)[:, None], half_road + 2.5)
    over = inside & (np.abs(L) > half_road + 2.0)
    L = np.where(
        over,
        np.sign(L)
        * np.minimum(
            np.abs(L),
            half_road
            + 2.0
            + (lim - half_road - 2.0) * (np.abs(L) - half_road - 2.0) / max(reach - half_road - 2.0, 1e-6),
        ),
        L,
    )
    L = _keep_to_own_stretch(C, n, L, half_road, reach, step)
    from scipy.ndimage import gaussian_filter

    rng = np.random.default_rng(seed)
    # gentle undulation beside the road, smooth along it (~30 m) and across
    # the columns (smoothed along the road only, neighbouring columns moved
    # independently by up to ~1.5 m: a jagged ground)
    noise = gaussian_filter(rng.normal(0.0, 1.0, L.shape), (15.0 / step, 2.0), mode="nearest")
    noise *= 0.6 / max(float(noise.std()), 1e-9)
    noise *= np.clip((np.abs(lat) - (half_road + 3.0)) / 25.0, 0.0, 1.0)[None, :]
    # each row's own road width: the road columns scaled, everything outside
    # them shifted by the difference (heights and UVs keep the median layout)
    scale_ = (hw_rows / half_road)[:, None]
    Lw = np.where(np.abs(L) <= half_road + 1e-6, L * scale_, L + np.sign(L) * (hw_rows - half_road)[:, None])
    P = C[:, None, :2] + n[:, None, :] * Lw[:, :, None]
    # heights from the actual distance to the road (compressed offsets near
    # another stretch must not squeeze the bank's rise into a wall)
    lat_s = np.sort(lat)
    pulled = None
    Z = C[:, None, 2] + np.interp(L, lat_s, dz[np.argsort(lat)]) + noise
    if ground is not None:  # beyond blend_from the terrain runs into the surrounding ground (by blend_to)
        b_to = reach if blend_to is None else blend_to
        if blend is not None:
            b_from, b_to = (np.asarray(x, np.float64)[:, None] for x in blend(s_rows))
            # pulled in on the inside of a corner (above), the strip ends 10-40 m
            # from the road: at the surrounding ground's height there too. It
            # ended at its own, up to 10 m over the ground beyond it, 3 m from
            # the road: a ledge to look under (ACR DAILY 16 Dec 2026, "underworld")
            side_ = np.sign(L)
            ends_ = np.where(side_ < 0, np.abs(L[:, :1]), np.abs(L[:, -1:]))
            edge_ = half_road + 2.0
            b_to = np.minimum(b_to, np.maximum(0.93 * ends_, edge_ + 1.0))
            b_from = np.minimum(b_from, edge_ + 0.35 * (b_to - edge_))
            pulled = ends_ < 0.6 * reach
            w = np.clip((np.abs(L) - b_from) / np.maximum(b_to - b_from, 1e-6), 0.0, 1.0)
        else:
            w = np.clip((np.abs(L) - blend_from) / max(b_to - blend_from, 1e-6), 0.0, 1.0)
        w = w * w * (3 - 2 * w)
        w_out = w
        G = np.asarray(ground(P.reshape(-1, 2)), np.float64).reshape(Z.shape)
        Z = (1 - w) * Z + w * G
    if section is not None:  # the real cross-section near the road
        D = np.asarray(section(s_rows, Lw), np.float64)
        # smoothed along the road (~4 m), and faded out where readings are
        # missing: switching between real and generated heights row by row
        # built terraces beside the road, and rows 2 m apart sampled the
        # real road's ruts into ripples
        # Beside the road a median over ~25 m first: readings on the inside
        # of the source road's tight corners land elsewhere in its terrain
        # (dips of ~3 m, 15-100 m long, that are no real feature there), and
        # smoothing grows with the distance (~10 m from the verge out)
        from scipy.ndimage import median_filter

        ok = np.isfinite(D)
        far_c = np.abs(lat) > half_road + 2.0
        if far_c.any() and ok.any():
            Df = np.where(ok, D, np.nanmedian(D) if np.isfinite(D).any() else 0.0)
            Df[:, far_c] = median_filter(Df[:, far_c], size=(max(int(round(25.0 / step)) | 1, 3), 1), mode="nearest")
            D = np.where(ok, Df, np.nan)
        den = np.empty_like(D)
        Ds = np.empty_like(D)
        for cols_, sig_m in ((~far_c, 4.0), (far_c, 10.0)):
            if not cols_.any():
                continue
            sig = (max(sig_m / step, 0.5), 0.0)
            den[:, cols_] = gaussian_filter(ok[:, cols_].astype(np.float64), sig, mode="nearest")
            Ds[:, cols_] = gaussian_filter(np.where(ok, D, 0.0)[:, cols_], sig, mode="nearest") / np.maximum(
                den[:, cols_], 1e-9
            )
        cover = np.clip((den - 0.5) / 0.4, 0.0, 1.0)
        w = np.clip((section_lat[1] - np.abs(Lw)) / max(section_lat[1] - section_lat[0], 1e-6), 0.0, 1.0)
        w = w * w * (3 - 2 * w) * cover * cover * (3 - 2 * cover)
        if pulled is not None:
            w = np.where(pulled, w * (1.0 - w_out), w)
        Z = (1 - w) * Z + w * (C[:, None, 2] + Ds)
    if fine:
        Z = C[:, None, 2] + no_spikes(Z - C[:, None, 2], np.abs(lat) > half_road + 0.5)
    if made is not None:
        D_ = Z - C[:, None, 2]
        Z = np.where(np.asarray(made(s_rows), bool)[:, None], C[:, None, 2] + no_trenches(D_, Lw, hw_rows, step), Z)
    V = np.c_[P.reshape(-1, 2), Z.reshape(-1)]
    cols = len(lat)
    road_cols = np.flatnonzero(np.abs(lat) <= half_road + 1e-6)
    i = np.arange(len(C) - 1)[:, None]
    j = np.arange(cols - 1)[None, :]
    a, b = i * cols + j, i * cols + j + 1
    c, d = a + cols, b + cols
    quads_road = np.isin(j, road_cols) & np.isin(j + 1, road_cols)
    quads_road = np.broadcast_to(quads_road, a.shape)

    def tris(mask):  # counter-clockwise seen from above
        return np.r_[np.c_[a[mask], c[mask], b[mask]], np.c_[b[mask], c[mask], d[mask]]]

    T_road, T_terr = tris(quads_road), tris(~quads_road)
    rows = np.broadcast_to(i, a.shape)
    row_road, row_terr = np.r_[rows[quads_road], rows[quads_road]], np.r_[rows[~quads_road], rows[~quads_road]]
    lat_q = np.broadcast_to(np.maximum(np.abs(lat[:-1]), np.abs(lat[1:]))[None, :], a.shape)
    lat_terr = np.r_[lat_q[~quads_road], lat_q[~quads_road]]
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C[:, :2], axis=0), axis=1))]
    uv_road = np.c_[((L + half_road) / (2 * half_road)).reshape(-1), np.repeat(s / 7.0, cols)]
    # like the game's terrain tiles: UV 0..1 over 2048 m (their materials read
    # blend masks by UV; at 1 per 20 m the masks repeated every 20 m and drew
    # triangles and patches)
    uv_terr = V[:, :2] / TERRAIN_UV_M

    def compact(T, uv):
        used, inv = np.unique(T, return_inverse=True)
        return V[used], inv.reshape(-1, 3), uv[used], used

    rv, rt, ruv, _ = compact(T_road, uv_road)
    tv, tt, tuv, t_used = compact(T_terr, uv_terr)
    return Strip(
        rv,
        rt,
        tv,
        tt,
        ruv,
        tuv,
        row_road,
        row_terr,
        lat_terr,
        np.isin(t_used % cols, (0, cols - 1)) | np.isin(t_used // cols, (0, len(C) - 1)),
        np.abs(Lw).reshape(-1)[t_used],
    )
