"""WATCH's studio between cars: the leaders' runs taken apart (the user, 29 Nov 2026: "run some analysis on a graph or
whiteboard to show driving lines of the leaders, top 10 ... something nice to watch while waiting for people to drive
live").

The board's top runs' traces (api.run_trace: [clockMs, x, z, km/h, resets, ...] every ~100 ms) against the stage's
route (judge.Route):
  - key_sections(): the stretches of SECTION_M where the top drivers' times are furthest apart (where the rally is won),
  - section_png(): one of them drawn as a whiteboard, each driver's line in their colour over the road, their speed
    along it under the map,
  - sectors(): each driver's time between the splits, the fastest of each sector marked.
Pictures are made once with PIL and kept (hud/app/studio)."""
import hashlib
import json
import math
import os
import threading
import time

TOP = 10                      # the board's first this many
SECTION_M = 260.0              # a key section's length along the road
SECTIONS = 3                   # key sections shown, in turn
COLOURS = [(227, 6, 19), (255, 214, 10), (48, 209, 88), (91, 168, 255), (191, 90, 242), (255, 159, 67),
           (255, 122, 198), (100, 210, 255), (244, 244, 245), (150, 150, 160)]

_traces = {}                   # run id -> its trace (a list), or False (couldn't be had)
_busy = set()


def hexc(c):
    return '%02X%02X%02X' % c


# ---------------------------------------------------------------------- the traces
def traces_for(api, entries, top=TOP):
    """[(entry, trace)] for the board's first `top` entries whose trace is here; the missing ones fetched in a thread
    (once each)."""
    out, want = [], []
    for e in [e for e in entries if e.get('runId') and e.get('totalMs') is not None][:top]:
        tr = _traces.get(e['runId'])
        if tr:
            out.append((e, tr))
        elif tr is None and e['runId'] not in _busy:
            want.append(e['runId'])
    if want and api is not None:
        _busy.update(want)

        def go():
            for rid in want:
                try:
                    r = api.run_trace(rid) or {}
                    tr = r.get('trace')
                    _traces[rid] = tr if isinstance(tr, list) and len(tr) > 10 else False
                except Exception:
                    _traces[rid] = False
                finally:
                    _busy.discard(rid)
        threading.Thread(target=go, daemon=True).start()
    return out


def times_at(trace, route):
    """A run's clock at each route index (the first time it was nearest there; gaps filled from before), or None."""
    at = [None] * len(route.points)
    idx = None
    # (in a thread, TV's comparison: a breath now and then, so the app's own loop isn't starved meanwhile; a long
    # stage's runs held it whole seconds and the cars on TV stood still, 15 Dec 2026)
    bg = threading.current_thread() is not threading.main_thread()
    for k, s in enumerate(trace):
        if bg and k % 200 == 199:
            time.sleep(0.002)
        if not isinstance(s, (list, tuple)) or len(s) < 3:
            continue
        idx, _d = route.nearest(s[1], s[2], idx)
        if at[idx] is None:
            at[idx] = s[0]
    last = None
    for i, v in enumerate(at):
        if v is None:
            at[i] = last
        else:
            last = v
    return at if any(v is not None for v in at) else None


def _idx_at(route, m):
    return next((i for i, c in enumerate(route.cum) if c >= m), len(route.cum) - 1)


# ---------------------------------------------------------------------- the key sections
def key_sections(runs, route, n=SECTIONS, length=SECTION_M):
    """The stretches where the drivers' times are furthest apart: [{'i0', 'i1', 'km0', 'km1', 'times': [ms or None per
    run], 'spread'}], the biggest spread first, none overlapping. runs: [(entry, trace)]."""
    if len(runs) < 2 or not route.length or route.length < length * 2:
        return []
    ats = [times_at(tr, route) for _e, tr in runs]
    step = length / 2.0
    cands = []
    m = 120.0                                     # (not the first metres: the launch from the line)
    while m + length <= route.length - 30.0:
        i0, i1 = _idx_at(route, m), _idx_at(route, m + length)
        ts = []
        for at in ats:
            a, b = (at[i0], at[i1]) if at else (None, None)
            ts.append(b - a if a is not None and b is not None and b > a else None)
        good = [t for t in ts if t is not None]
        if len(good) >= 2:
            cands.append({'i0': i0, 'i1': i1, 'km0': route.cum[i0] / 1000.0, 'km1': route.cum[i1] / 1000.0,
                          'times': ts, 'spread': max(good) - min(good)})
        m += step
    cands.sort(key=lambda c: -c['spread'])
    out = []
    for c in cands:
        if all(c['i1'] <= o['i0'] or c['i0'] >= o['i1'] for o in out):
            out.append(c)
        if len(out) >= n:
            break
    return out


def sectors(runs, route, marks):
    """Each run's time between the splits: [{'entry', 'colour', 'sectors': [ms or None]}] and the fastest of each
    sector's index in that list ([i or None]). marks: [(route index, km)], the last at the finish."""
    bounds = [0] + [i for i, _km in marks]
    rows = []
    for k, (e, tr) in enumerate(runs):
        at = times_at(tr, route)
        secs = []
        for a, b in zip(bounds, bounds[1:]):
            t0 = 0 if a == 0 else (at[a] if at else None)
            t1 = (e.get('totalMs') if b == bounds[-1] and e.get('totalMs') is not None and not e.get('resets')
                  else (at[b] if at else None))
            secs.append(t1 - t0 if t0 is not None and t1 is not None and t1 > t0 else None)
        rows.append({'entry': e, 'colour': COLOURS[k % len(COLOURS)], 'sectors': secs})
    best = []
    for j in range(len(bounds) - 1):
        vals = [(r['sectors'][j], i) for i, r in enumerate(rows) if r['sectors'][j] is not None]
        best.append(min(vals)[1] if vals else None)
    return rows, best


# ---------------------------------------------------------------------- the whiteboard
JUMP_M = 25.0                  # two samples this far apart: a reset (the car put back on the road), not driven
WIDEN = 4.0                   # the lines' distance from the road's middle drawn this many times over (a metre or two
                               # between two drivers' lines is nothing on a 260 m stretch: seen in the game 29 Nov 2026)


def _widened(route, idx, x, z):
    """(x, z) moved away from the road's middle WIDEN times as far as it is (along the road where it is)."""
    pts = route.points
    a = pts[min(idx, len(pts) - 2)]
    b = pts[min(idx, len(pts) - 2) + 1]
    dx, dz = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dz * dz
    if L2 <= 1e-9:
        return (x, z)
    t = ((x - a[0]) * dx + (z - a[1]) * dz) / L2
    bx, bz = a[0] + t * dx, a[1] + t * dz
    return (bx + (x - bx) * WIDEN, bz + (z - bz) * WIDEN)


def section_png(route, runs, sec, w, h, out_dir):
    """A key section drawn: the road, each run's line in its colour (the fastest there on top), and under it their
    speed along it. -> the PNG's path, or None (no PIL)."""
    got = section_draw(route, runs, sec, w, h, out_dir)
    return got['path'] if got else None


def track_at(track, t):
    """Where a run is on the picture at its section clock t (ms): (x, y, metres into the section) between its samples,
    held at its end once through. track: [(t, x, y, m)]."""
    if not track:
        return None
    if t <= track[0][0]:
        return track[0][1:]
    for a, b in zip(track, track[1:]):
        if b[0] >= t:
            u = (t - a[0]) / float(b[0] - a[0]) if b[0] > a[0] else 0.0
            return tuple(a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
    return track[-1][1:]


def section_draw(route, runs, sec, w, h, out_dir, faded=False, colours=None):
    """section_png's picture and, for playing the section back over it, each run's track on the picture: {'path',
    'tracks': [[(t ms from its own entry, x, y, metres in)] per run], 'dur': the slowest one's time through}, or None.
    faded: the lines drawn dim (the cars played over them stand out). colours: each run's own (RGB), else COLOURS."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    ids = [e.get('runId') for e, _t in runs]
    key = hashlib.sha1(json.dumps([ids, sec['i0'], sec['i1'], w, h, 'v4', WIDEN, faded, colours,
                                   [len(t) for _e, t in runs]]).encode()).hexdigest()[:16]
    path = os.path.join(out_dir, 'sec-%s.png' % key)
    i0, i1 = sec['i0'], sec['i1']
    pal = [tuple(c) for c in colours] if colours else COLOURS
    road = [route.points[i] for i in range(max(0, i0 - 3), min(len(route.points), i1 + 4))]
    lines, raw = [], []
    for k, (e, tr) in enumerate(runs):
        idx, pts, sp, tk = None, [], [], []
        prev = None
        for s in tr:
            if not isinstance(s, (list, tuple)) or len(s) < 4:
                continue
            idx, _d = route.nearest(s[1], s[2], idx)
            if i0 - 1 <= idx <= i1 + 1:
                p = _widened(route, idx, float(s[1]), float(s[2]))
                # (a reset puts the car back on the road: a jump, not a line across the map; drawn as a break, the TV
                # watch of 3 Dec 2026)
                if prev is not None and math.hypot(float(s[1]) - prev[0], float(s[2]) - prev[1]) > JUMP_M:
                    pts.append(None)
                prev = (float(s[1]), float(s[2]))
                pts.append(p)
                if i0 <= idx <= i1:
                    tk.append((float(s[0]), p, route.cum[idx] - route.cum[i0]))
                if not sp or route.cum[idx] > sp[-1][0]:      # (one speed a point of the road: no upright jumps)
                    sp.append((route.cum[idx], float(s[3])))
            elif idx > i1 + 1:
                break
        lines.append((k, pts, sp))
        raw.append(tk)
    allp = [p for p in road] + [p for _k, pts, _s in lines for p in pts if p is not None]
    if len(allp) < 2:
        return None
    n = len(allp)
    mx, mz = sum(p[0] for p in allp) / n, sum(p[1] for p in allp) / n
    sxx = sum((p[0] - mx) ** 2 for p in allp)
    szz = sum((p[1] - mz) ** 2 for p in allp)
    sxz = sum((p[0] - mx) * (p[1] - mz) for p in allp)
    an = -0.5 * math.atan2(2 * sxz, sxx - szz)
    c, s_ = math.cos(an), math.sin(an)
    rot0 = lambda p: (-(p[0] - mx) * c + (p[1] - mz) * s_, (p[0] - mx) * s_ + (p[1] - mz) * c)
    # (read from left to right: the section's start on the left; turned half round if not)
    flip = -1.0 if rot0(route.points[i0])[0] > rot0(route.points[i1])[0] else 1.0
    rot = lambda p: (rot0(p)[0] * flip, rot0(p)[1] * flip)
    k3 = 2
    W, H = w * k3, h * k3
    map_h = int(H * 0.68)
    pad = 30 * k3
    rp = [rot(p) for p in allp]
    x0, x1 = min(p[0] for p in rp), max(p[0] for p in rp)
    y0, y1 = min(p[1] for p in rp), max(p[1] for p in rp)
    sc = min((W - 2 * pad) / ((x1 - x0) or 1), (map_h - 2 * pad) / ((y1 - y0) or 1))
    ox, oy = (W - (x1 - x0) * sc) / 2 - x0 * sc, (map_h - (y1 - y0) * sc) / 2 - y0 * sc
    to = lambda p: (rot(p)[0] * sc + ox, rot(p)[1] * sc + oy)
    tracks = []
    times = sec.get('times') or []
    for k, tk in enumerate(raw):                  # (on the picture as shown: w x h; each from its own entry)
        t0 = tk[0][0] if tk else 0.0
        end = times[k] if k < len(times) and times[k] else None
        # (to its own time through the section: samples past its end still nearest the end's point are not driving it)
        tracks.append([(t - t0, to(p)[0] / k3, to(p)[1] / k3, m) for t, p, m in tk
                       if end is None or t - t0 <= end + 100])
    dur = max([t for t in times if t] or [tk[-1][0] for tk in tracks if tk] or [0.0])
    out = {'path': path, 'tracks': tracks, 'dur': dur, 'map_h': map_h / k3}
    if os.path.exists(path):
        return out
    os.makedirs(out_dir, exist_ok=True)
    im = Image.new('RGBA', (W, H), (10, 18, 36, 235))
    g = ImageDraw.Draw(im)
    # (the whiteboard's grid, every 10 m)
    gstep = 10.0 * sc
    if gstep > 6:
        x = ox % gstep
        while x < W:
            g.line([(x, 0), (x, map_h)], fill=(30, 42, 66, 255), width=1)
            x += gstep
        y = oy % gstep
        while y < map_h:
            g.line([(0, y), (W, y)], fill=(30, 42, 66, 255), width=1)
            y += gstep
    rw = max(6, int(7.0 * WIDEN * sc))            # (the road: about 7 m wide, widened as the lines are)
    g.line([to(p) for p in road], fill=(52, 64, 88, 255), width=rw, joint='curve')
    order = sorted(range(len(lines)), key=lambda k: -(sec['times'][k] if sec['times'][k] is not None else 1e12))
    for k in order:                               # (the slowest first: the fastest drawn on top)
        _kk, pts, _sp = lines[k]
        segs, cur = [], []
        for p in pts + [None]:
            if p is None:
                if len(cur) >= 2:
                    segs.append(cur)
                cur = []
            else:
                cur.append(p)
        for seg in segs:
            g.line([to(p) for p in seg], fill=tuple(pal[k % len(pal)]) + ((120,) if faded else (255,)),
                   width=(2 * k3 if faded else 3 * k3) if k else (3 * k3 if faded else 4 * k3), joint='curve')
    # where the section starts and ends
    for i, col in ((i0, (43, 217, 107, 255)), (i1, (255, 255, 255, 255))):
        x, y = to(route.points[i])
        g.ellipse([x - 7 * k3, y - 7 * k3, x + 7 * k3, y + 7 * k3], fill=col, outline=(8, 14, 28, 255), width=2 * k3)
    # their speed along it, under the map
    top, bot = map_h + 14 * k3, H - 12 * k3
    g.line([(pad, bot), (W - pad, bot)], fill=(60, 72, 98, 255), width=k3)
    sps = [v for _k, _p, sp in lines for _m, v in sp]
    if sps:
        lo, hi = max(0.0, min(sps) - 5), max(sps) + 5
        m0, m1 = route.cum[i0], route.cum[i1]
        for k in order:
            sp = lines[k][2]
            pts = [(pad + (m - m0) / ((m1 - m0) or 1) * (W - 2 * pad), bot - (v - lo) / ((hi - lo) or 1) * (bot - top))
                   for m, v in sp if m0 <= m <= m1]
            if len(pts) >= 2:
                g.line(pts, fill=tuple(pal[k % len(pal)]) + (255,), width=2 * k3 if k else 3 * k3, joint='curve')
        try:                                      # (the speed's range, small at the graph's left)
            from PIL import ImageFont
            f = ImageFont.load_default(size=max(16, int(13 * k3 * min(1.0, w / 700.0))))
            for v, y in ((hi, top - 16 * k3), (lo, bot - 16 * k3)):
                g.text((pad + 4 * k3, y), '%d km/h' % round(v), fill=(140, 152, 176, 255), font=f)
        except Exception:
            pass
    im.resize((w, h), Image.LANCZOS).save(path + '.tmp', 'PNG')
    os.replace(path + '.tmp', path)
    return out


# ---------------------------------------------------------------------- a live driver against the leader
def live_trace(d):
    """A relay driver's run (livelink.LiveDriver: samples (clock, x, y, z, ...)) as a trace like the board's: [[ms, x,
    z, km/h, 0]], the speed from how far they went over about half a second."""
    s = list(getattr(getattr(d, 'trace', None), 's', None) or ())
    out = []
    for i, a in enumerate(s):
        j0, j1 = max(0, i - 12), min(len(s) - 1, i + 12)
        dt = (s[j1][0] - s[j0][0]) / 1000.0
        dist = sum(math.hypot(s[j + 1][1] - s[j][1], s[j + 1][3] - s[j][3]) for j in range(j0, j1)) if dt > 0 else 0
        out.append([a[0], a[1], a[3], dist / dt * 3.6 if dt > 0 else 0.0, 0])
    return out


def section_vs_leader(route, leader, live, sec):
    """A live driver's time through a key section against the leader's: {'times': [leader ms, theirs ms], 'gap',
    'vmin': [leader, theirs] (the slowest point: the corner's speed)}, or None (not through it yet, or not known)."""
    out = {'times': [], 'vmin': []}
    for tr in (leader, live):
        at = times_at(tr, route)
        a, b = (at[sec['i0']], at[sec['i1']]) if at else (None, None)
        if a is None or b is None or b <= a:
            return None
        out['times'].append(b - a)
        vs = []
        idx = None
        for s in tr:
            idx, _d = route.nearest(s[1], s[2], idx)
            if sec['i0'] <= idx <= sec['i1']:
                vs.append(s[3])
        out['vmin'].append(min(vs) if vs else None)
    out['gap'] = out['times'][1] - out['times'][0]
    return out
