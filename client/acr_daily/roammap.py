"""The school's map (the user, 17 Dec 2026: "Continue working. Start from world map"): drawn from its own roads
(school_roads.lua, roam.py's Road), the activities' badges on it (roamart.py), as the open-world games' maps show their
events. Two pictures:

  minimap   north up, PPM pixels a metre: the game mod shows a window of it round the car (hud.lua's minimap: the
            picture moved under it every frame, an arrow for me, dots for the others, the mouse red)
  page      the whole school turned on its side (it is 2.2 km long and 0.7 km wide), for the SCHOOL page

The minimap's place in the world, for the mod: map(roam) -> {img, x0, y0 (the picture's top left, in the game's cm),
ppm (pixels a metre), w, h}. The game's x is the picture's x, its y (the telemetry's z) the picture's y, down.
"""
import math
import os

from . import roamart, settings

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = ImageDraw = None

PPM = 1.0                     # the minimap's pixels a metre
MARGIN_M = 90.0
VERSION = 3
BG = (12, 18, 30, 235)
SURFACE = {'tarmac loop': (150, 156, 168), 'connector': (176, 182, 194), 'gravel loop': (196, 150, 96),
           'snow loop': (220, 236, 255)}
DRIFT = (46, 155, 255)
ICON_M = 46.0                 # a badge's size on the map, in metres (pixels at PPM 1)


def _bounds(roam):
    xs, zs = [], []
    for r in roam.roads.values():
        xs += r.x
        zs += r.z
    for p in (roam.spawns or {}).values():
        xs.append(p[0])
        zs.append(p[1])
    return min(xs) - MARGIN_M, min(zs) - MARGIN_M, max(xs) + MARGIN_M, max(zs) + MARGIN_M


def _key(roam):
    return '%d-%d' % (VERSION, round(sum(r.length for r in roam.roads.values())))


def _draw(roam, ppm, rotate, icon_px=None, daily=None):
    """The map at ppm pixels a metre (rotate: the school on its side, x across from z). -> (image, to_px)."""
    x0, z0, x1, z1 = _bounds(roam)
    if rotate:
        w, h = int((z1 - z0) * ppm), int((x1 - x0) * ppm)

        def px(x, z):
            return ((z - z0) * ppm, (x1 - x) * ppm)
    else:
        w, h = int((x1 - x0) * ppm), int((z1 - z0) * ppm)

        def px(x, z):
            return ((x - x0) * ppm, (z - z0) * ppm)
    k = 2                                                   # (drawn twice as big, then shrunk: smooth lines)
    im = Image.new('RGBA', (w * k, h * k), BG)
    d = ImageDraw.Draw(im)

    def K(p):
        return (p[0] * k, p[1] * k)
    width = max(3, int(9 * ppm)) * k
    for name, r in roam.roads.items():                       # (an outline first, then the road's colour)
        pts = [K(px(x, z)) for x, z in zip(r.x, r.z)]
        d.line(pts, fill=(0, 0, 0, 255), width=width + 4 * k, joint='curve')
    for name, r in roam.roads.items():
        pts = [K(px(x, z)) for x, z in zip(r.x, r.z)]
        d.line(pts, fill=SURFACE.get(name, (170, 170, 170)) + (255,), width=width, joint='curve')
    for dz in roam.drifts:                                   # (the drift zones: blue, as their flags in the games)
        r = roam.roads[dz['road']]
        pts, s = [], dz['from']
        while s <= dz['to']:
            x, z, _tx, _tz = r.at(s)
            pts.append(K(px(x, z)))
            s += 4.0
        d.line(pts, fill=DRIFT + (255,), width=width, joint='curve')
    # (no plazas' squares: "In the gps why is there some gray square around our car? Useless.", the user, 17 Dec 2026)
    from . import catmouse
    c = (roam.spawns or {}).get(catmouse.PLAZA)
    if c:                                                    # (CAT AND MOUSE's circle)
        cx, cy = K(px(c[0], c[1]))
        rr = catmouse.CIRCLE_M * ppm * k
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 214, 10, 255), width=3 * k)
    for t in roam.traps:                                     # (a speed trap's line across the road)
        g = t['gate']
        a, b = K(px(g.x - g.tz * 9, g.z + g.tx * 9)), K(px(g.x + g.tz * 9, g.z - g.tx * 9))
        d.line([a, b], fill=(255, 138, 0, 255), width=3 * k)
    for r in roam.runs:                                      # (the start lines: white, a run's finish too)
        for g in ((r['a'],) if r.get('lap') else (r['a'], r['b'])):
            a, b = K(px(g.x - g.tz * 9, g.z + g.tx * 9)), K(px(g.x + g.tz * 9, g.z - g.tx * 9))
            d.line([a, b], fill=(255, 255, 255, 255), width=3 * k)
    im = im.resize((w, h), Image.LANCZOS)
    # the badges over their places (each the size of ICON_M, at least 26 px)
    s = icon_px or max(26, int(ICON_M * ppm))
    for kind, x, z in places(roam, daily):
        p = roamart.path(kind)
        if not p:
            continue
        icon = Image.open(p).convert('RGBA').resize((s, s), Image.LANCZOS)
        cx, cy = px(x, z)
        im.alpha_composite(icon, (int(cx - s / 2), int(cy - s / 2)))
    return im, (x0, z0, x1, z1, w, h)


def places(roam, daily=None):
    """[(badge kind, x, z)]: each activity where it starts, a little off its road so the line stays seen (daily: the run
    id of today's SCHOOL DAILY, its badge instead of the lap's)."""
    from .roam import icon
    out = []
    for t in roam.traps:
        g = t['gate']
        out.append((icon(t['id']), g.x - g.tz * 34, g.z + g.tx * 34))       # (traps one side, drift zones the other:
        #                                                                        the tarmac's are 21 m apart)
    for dz in roam.drifts:
        g = dz['a']
        out.append((icon(dz['id']), g.x + g.tz * 34, g.z - g.tx * 34))
    for r in roam.runs:
        g = r['a']
        out.append(('daily' if r['id'] == daily else icon(r['id']), g.x - g.tz * 30, g.z + g.tx * 30))
    from . import catmouse
    c = (roam.spawns or {}).get(catmouse.PLAZA)
    if c:
        out.append(('catmouse', c[0], c[1]))
    return out


def _path(name, roam):
    return os.path.join(settings.DIR, 'hud', 'roam', 'map-%s-%s.png' % (name, _key(roam)))


def _made(name, roam, ppm, rotate, icon_px=None, daily=None):
    if Image is None or not roam.roads:
        return None, None
    p = _path(name, roam)
    cache = roam.__dict__.setdefault('_maps', {})
    if p in cache and os.path.exists(p):
        return p, cache[p]
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im, b = _draw(roam, ppm, rotate, icon_px, daily)
        im.save(p + '.tmp.png')
        os.replace(p + '.tmp.png', p)
    except OSError:
        return None, None
    cache[p] = b
    return p, b


def minimap(roam):
    """The mod's minimap: {img, x0, y0 (cm), ppm, w, h} or None."""
    p, b = _made('mini', roam, PPM, False)
    if not p:
        return None
    x0, z0, _x1, _z1, w, h = b
    return {'img': p, 'x0': round(x0 * 100), 'y0': round(z0 * 100), 'ppm': PPM, 'w': w, 'h': h}


def page_map(roam, ppm=0.5):
    """The SCHOOL page's map (on its side), its badges big enough to read, today's SCHOOL DAILY marked on it: (png
    path, w, h) or None."""
    ds = roam.daily() if hasattr(roam, 'daily') else None
    p, b = _made('page-' + (ds['board'] if ds else 'x'), roam, ppm, True, icon_px=44, daily=ds['run'] if ds else None)
    if not p:
        return None
    return p, b[4], b[5]


def page_px(roam, x, z, ppm=0.5):
    """Where (x, z) is on the page's map, in its pixels (for the page's own marks over it)."""
    x0, z0, x1, z1 = _bounds(roam)
    return (z - z0) * ppm, (x1 - x) * ppm


def arrow_path():
    """My arrow on the minimap (pointing right: the game's yaw 0), made once."""
    if Image is None:
        return None
    p = os.path.join(settings.DIR, 'hud', 'roam', 'arrow-v%d.png' % VERSION)
    if os.path.exists(p):
        return p
    k, s = 4, 64
    im = Image.new('RGBA', (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(58, 32), (10, 10), (20, 32), (10, 54)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=(10, 20, 40, 255))
    pts = [(52, 32), (16, 16), (24, 32), (16, 48)]
    d.polygon([(x * k, y * k) for x, y in pts], fill=(255, 255, 255, 255))
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.resize((s, s), Image.LANCZOS).save(p)
    except OSError:
        return None
    return p


def ring_path(size=332, inner=300):
    """The minimap's border (the user, 17 Dec 2026: "a circular map ... add a nice border around the minimap"): a ring
    over the round map, `inner` its hole's width, `size` the whole: a dark band, a thin white line inside it, a red
    line outside it (ACR DAILY's red), small ticks every 30 degrees. Made once."""
    if Image is None:
        return None
    p = os.path.join(settings.DIR, 'hud', 'roam', 'ring-%d-%d-v%d.png' % (size, inner, VERSION))
    if os.path.exists(p):
        return p
    k = 4
    S, c = size * k, size * k / 2
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r_out, r_in = c - 1 * k, inner * k / 2
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], fill=(10, 20, 40, 255))          # (the band)
    d.ellipse([c - r_in, c - r_in, c + r_in, c + r_in], fill=(0, 0, 0, 0))                     # (its hole)
    d.ellipse([c - r_out, c - r_out, c + r_out, c + r_out], outline=(227, 6, 19, 255), width=3 * k)
    rr = r_in + 1.5 * k
    d.ellipse([c - rr, c - rr, c + rr, c + rr], outline=(255, 255, 255, 230), width=2 * k)
    for i in range(12):                                     # (ticks in the band)
        a = math.radians(i * 30)
        r1, r2 = r_in + 4 * k, r_out - (5 if i % 3 else 2) * k
        d.line([(c + r1 * math.cos(a), c + r1 * math.sin(a)), (c + r2 * math.cos(a), c + r2 * math.sin(a))],
               fill=(255, 255, 255, 160 if i % 3 else 230), width=2 * k)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.resize((size, size), Image.LANCZOS).save(p)
    except OSError:
        return None
    return p


def north_path():
    """The minimap's north: a red badge with a white N (drawn as lines: no font needed), made once."""
    if Image is None:
        return None
    p = os.path.join(settings.DIR, 'hud', 'roam', 'north-v%d.png' % VERSION)
    if os.path.exists(p):
        return p
    k, s = 4, 40
    im = Image.new('RGBA', (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([1 * k, 1 * k, 39 * k, 39 * k], fill=(10, 20, 40, 255))
    d.ellipse([4 * k, 4 * k, 36 * k, 36 * k], fill=(227, 6, 19, 255))
    d.line([(13 * k, 28 * k), (13 * k, 12 * k), (27 * k, 28 * k), (27 * k, 12 * k)], fill=(255, 255, 255, 255),
           width=4 * k, joint='curve')
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.resize((s, s), Image.LANCZOS).save(p)
    except OSError:
        return None
    return p


def dot_path(colour):
    """A driver's dot on the minimap ('green' the others, 'red' the mouse), made once."""
    if Image is None:
        return None
    rgb = {'green': (48, 209, 88), 'red': (255, 45, 58)}.get(colour, (255, 255, 255))
    p = os.path.join(settings.DIR, 'hud', 'roam', 'dot-%s-v%d.png' % (colour, VERSION))
    if os.path.exists(p):
        return p
    k, s = 4, 32
    im = Image.new('RGBA', (s * k, s * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2 * k, 2 * k, 30 * k, 30 * k], fill=(10, 20, 40, 255))
    d.ellipse([6 * k, 6 * k, 26 * k, 26 * k], fill=rgb + (255,))
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        im.resize((s, s), Image.LANCZOS).save(p)
    except OSError:
        return None
    return p
