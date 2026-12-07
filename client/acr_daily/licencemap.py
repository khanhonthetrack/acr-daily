"""A licence test's road drawn from its pace notes, and the licences' emblems, as pictures for the game's CAREER page
(ig_career.py; the user, 7 Dec 2026: "some shots of the stages for each challenge ... the licence banner is a bit too
basic ... put some effort in presentation"). The website draws the same as SVG (server src/licencemap.js).

The road: ACR Remixer's own shape for it (its pacenote_plan, stagegen/build/synth.py, 0.4.5: each corner's radius from
its number, long / short, tightens / opens, ramps in and out, 40 m between notes unless "into" or a number), turned to
fill the picture: the timed section in white, the run-up and run-out dashed, the start in green, the finish chequered,
the crests in yellow. Drawn at 3x and shrunk (smooth lines), on a solid background (the game's pictures carry no see-
through parts here), into the app's folder once (hud/app/lc-...png).
"""
import hashlib
import math
import os

from . import settings

try:
    from PIL import Image, ImageDraw
except ImportError:                     # (an app built without Pillow: no pictures)
    Image = None

SEVERITY_RADIUS = {1: (14.0, 25.0), 2: (25.0, 40.0), 3: (40.0, 60.0), 4: (60.0, 100.0), 5: (100.0, 160.0), 6: (160.0, 280.0)}
DS = 2.0
SS = 3                                  # (drawn this many times larger, then shrunk)


def plan_of(text):
    """The notes -> (curvature every 2 m (+ = right), corners [(index at its apex, severity, 'L'/'R')], crests [index])."""
    toks = str(text or '').replace(',', ' ').split()
    k, corners, crests = [], [], []
    gap, i, pending = 40.0, 0, None

    def straight(m):
        k.extend([0.0] * int(m / DS))
    while i < len(toks):
        t = toks[i].lower()
        i += 1
        if t.replace('.', '', 1).isdigit():
            straight(float(t))
            gap = 0.0
            continue
        if t == 'into':
            gap = 0.0
            continue
        if t in ('crest', 'dip'):
            pending = t
            continue
        if len(t) != 2 or t[0] not in 'lr' or t[1] not in '123456':
            continue
        if gap:
            straight(gap)
        gap = 40.0
        d, sev = (-1.0 if t[0] == 'l' else 1.0), int(t[1])
        mods = set()
        while i < len(toks) and toks[i].lower() in ('long', 'short', 'tightens', 'opens'):
            mods.add(toks[i].lower())
            i += 1
        lo, hi = SEVERITY_RADIUS[sev]
        r = (lo + hi) / 2
        ang = math.radians(110.0 if sev <= 2 else 60.0) * (1.6 if 'long' in mods else 0.5 if 'short' in mods else 1.0)
        arc = r * ang
        ramp = min(max(0.25 * arc, 10.0), 60.0)
        n_r, n_c = max(int(ramp / DS), 1), max(int((arc - ramp) / DS), 1)
        f1 = 0.7 if 'tightens' in mods else 1.4 if 'opens' in mods else 1.0
        f = [1.0 + (f1 - 1.0) * j / (n_c - 1) if n_c > 1 else 1.0 for j in range(n_c)]
        start = len(k)
        k.extend([d / r * j / (n_r - 1) if n_r > 1 else 0.0 for j in range(n_r)])
        k.extend([d / (r * x) for x in f])
        k.extend([d / (r * f1) * (1 - j / (n_r - 1)) if n_r > 1 else 0.0 for j in range(n_r)])
        corners.append(((start + len(k)) // 2, sev, t[0].upper()))
        if pending:
            straight(60.0)
            crests.append(len(k) - 15)
            pending = None
    straight(40.0)
    return k, corners, crests


def length_of(text):
    return len(plan_of(text)[0]) * DS


def line_of(k):
    pts, h, x, y = [(0.0, 0.0)], -math.pi / 2, 0.0, 0.0
    for c in k:
        h += c * DS
        x += math.cos(h) * DS
        y += math.sin(h) * DS
        pts.append((x, y))
    return pts


def fit(pts, w, h, pad, lead):
    """The line turned and scaled to fill w x h, with a run-up and a run-out `lead` m long -> (pre, line, post)."""
    def unit(p, q):
        dx, dy = p[0] - q[0], p[1] - q[1]
        n = math.hypot(dx, dy) or 1.0
        return dx / n, dy / n
    ua = unit(pts[0], pts[min(5, len(pts) - 1)])
    ub = unit(pts[-1], pts[max(0, len(pts) - 6)])
    pre = (pts[0][0] + ua[0] * lead, pts[0][1] + ua[1] * lead)
    post = (pts[-1][0] + ub[0] * lead, pts[-1][1] + ub[1] * lead)
    allp = [pre] + pts + [post]
    best = None
    for deg in range(0, 180, 3):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        q = [(x * c - y * s, x * s + y * c) for x, y in allp]
        xs, ys = [p[0] for p in q], [p[1] for p in q]
        bw, bh = (max(xs) - min(xs)) or 1.0, (max(ys) - min(ys)) or 1.0
        sc = min((w - 2 * pad) / bw, (h - 2 * pad) / bh)
        score = sc * (1.0 if q[0][0] <= q[-1][0] else 0.97)
        if best is None or score > best[0]:
            best = (score, sc, q, min(xs), min(ys), bw, bh)
    _s, sc, q, mx, my, bw, bh = best
    ox, oy = (w - bw * sc) / 2, (h - bh * sc) / 2
    tr = [(ox + (x - mx) * sc, oy + (y - my) * sc) for x, y in q]
    return tr[0], tr[1:-1], tr[-1]


def _hex(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _out(kind, key, w, h):
    d = os.path.join(settings.DIR, 'hud', 'app')
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, 'lc-%s-%s-%dx%d.png' % (kind, hashlib.md5(key.encode('utf-8')).hexdigest()[:12], w, h))


def _save(im, out, w, h):
    im = im.resize((w, h), Image.LANCZOS)
    im.save(out + '.tmp', 'PNG')
    os.replace(out + '.tmp', out)
    return out


def _dashed(dr, a, b, width, fill, dash):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    if n < 1:
        return
    steps = int(n / (dash * 2)) + 1
    for i in range(steps):
        t0, t1 = i * 2 * dash / n, min(1.0, (i * 2 + 1) * dash / n)
        if t0 >= 1:
            break
        dr.line([(a[0] + dx * t0, a[1] + dy * t0), (a[0] + dx * t1, a[1] + dy * t1)], fill=fill, width=width)


def road(notes, w, h, bg='000000', fg='F4F4F5', faint=False, grid=False):
    """The test's road as a picture w x h on bg -> its file, or None (no Pillow). faint: the line alone, dim (a tile's
    background); else the whole map: section, run-up / run-out, start, finish, crests."""
    if Image is None or not notes:
        return None
    out = _out('road', '%s|%s|%s|%s|%s' % (notes, bg, fg, faint, grid), w, h)
    if os.path.exists(out):
        return out
    try:
        k, corners, crests = plan_of(notes)
        W, H = w * SS, h * SS
        im = Image.new('RGB', (W, H), _hex(bg))
        dr = ImageDraw.Draw(im)
        if grid:
            g = tuple(min(255, c + 12) for c in _hex(bg))
            for x in range(0, W, 24 * SS):
                dr.line([(x, 0), (x, H)], fill=g, width=1)
            for y in range(0, H, 24 * SS):
                dr.line([(0, y), (W, y)], fill=g, width=1)
        pad = min(W, H) * (0.10 if faint else 0.14)
        pre, line, post = fit(line_of(k), W, H, pad, max(30.0, len(k) * DS * 0.14))
        sw = max(2, round(min(W, H) / (30 if faint else 38)))
        col = _hex(fg)
        if faint:
            bgc = _hex(bg)
            col = tuple(round(b + (c - b) * 0.22) for b, c in zip(bgc, col))
            dr.line(line, fill=col, width=sw, joint='curve')
        else:
            grey = (133, 133, 142)
            _dashed(dr, pre, line[0], max(2, sw * 2 // 3), grey, sw * 1.4)
            _dashed(dr, line[-1], post, max(2, sw * 2 // 3), grey, sw * 1.4)
            dr.line(line, fill=(0, 0, 0), width=sw + 4 * SS, joint='curve')
            dr.line(line, fill=col, width=sw, joint='curve')
            for p in (line[0], line[-1]):
                dr.ellipse([p[0] - sw / 2, p[1] - sw / 2, p[0] + sw / 2, p[1] + sw / 2], fill=col)
            # the start: a green bar across the road
            a, b = line[0], line[min(3, len(line) - 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / n * sw * 2.2, dx / n * sw * 2.2
            dr.line([(a[0] - nx, a[1] - ny), (a[0] + nx, a[1] + ny)], fill=(48, 209, 88), width=max(2, sw))
            # the finish: a chequered square
            e, c = line[-1], max(3, round(sw * 1.4))
            dr.rectangle([e[0] - c, e[1] - c, e[0] + c, e[1] + c], fill=(255, 255, 255), outline=(0, 0, 0), width=SS)
            dr.rectangle([e[0] - c, e[1] - c, e[0], e[1]], fill=(0, 0, 0))
            dr.rectangle([e[0], e[1], e[0] + c, e[1] + c], fill=(0, 0, 0))
            for ci in crests:
                p = line[min(ci, len(line) - 1)]
                t = 6 * SS
                dr.polygon([(p[0] - t, p[1] + t * 0.7), (p[0], p[1] - t), (p[0] + t, p[1] + t * 0.7)], fill=(255, 214, 10),
                           outline=(0, 0, 0))
        return _save(im, out, w, h)
    except Exception:
        return None


def emblem(tier, size_, fg='F4F4F5', bg='000000', fill=None, ch=None):
    """A licence's emblem: a shield with one chevron per tier (1 Rookie .. 5 World), size_ x size_ on bg -> its file,
    or None. fill: the shield's inside (bg's when None); ch: the chevrons' colour (fg's when None)."""
    if Image is None:
        return None
    out = _out('emblem', '%s|%s|%s|%s|%s' % (tier, fg, bg, fill, ch), size_, size_)
    if os.path.exists(out):
        return out
    try:
        W = size_ * SS
        im = Image.new('RGB', (W, W), _hex(bg))
        dr = ImageDraw.Draw(im)
        k = W / 72.0                     # (the website's viewBox 64 x 72, centred in a square)
        ox = (W - 64 * k) / 2

        def P(x, y):
            return ox + x * k, y * k
        shield = [P(7, 5), P(57, 5), P(57, 39)]
        for i in range(1, 13):           # (the curved bottom, as a few points)
            t = i / 12
            shield.append(P(57 - 25 * t, 39 + 30 * math.sin(t * math.pi / 2)))
        for i in range(1, 13):
            t = i / 12
            shield.append(P(32 - 25 * t, 69 - 30 * (1 - math.cos(t * math.pi / 2))))
        dr.polygon(shield, fill=_hex(fill or bg), outline=_hex(fg))
        dr.line(shield + [shield[0]], fill=_hex(fg), width=max(2, round(3 * k)), joint='curve')
        for i in range(int(tier)):
            y = 55 - i * 8.5
            dr.line([P(19, y), P(32, y - 7), P(45, y)], fill=_hex(ch or fg), width=max(2, round(4.2 * k)), joint='curve')
        return _save(im, out, size_, size_)
    except Exception:
        return None
