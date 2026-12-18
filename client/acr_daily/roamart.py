"""FREE ROAM's pictures (the user, 17 Dec 2026: "Can you put images as well? Writing 'speed trap' and other text is just
boring. Look at forza horizon"): a badge for each kind of activity, as the open-world games mark theirs (Forza Horizon's
map: a speed camera for a speed trap, a sliding car in a diamond for a drift zone; its drift zones lined with blue
flags), drawn here (our own pictures, nothing of theirs): a round badge in the kind's colour, a white pictogram on it;
and the stars of a result (1 to 3, as the PR stunts' ratings). PNG files in the app's folder (hud/roam), made once; the
game loads them as textures (hudkit.lua K.texture), the pages show them (ingamekit img).
"""
import math
import os

from . import settings

try:
    from PIL import Image, ImageDraw
except ImportError:                       # (no Pillow: no pictures, the words stay)
    Image = ImageDraw = None

SIZE = 256
COLOURS = {'trap': (255, 138, 0), 'drift': (46, 155, 255), 'climb': (48, 209, 88), 'lap': (48, 209, 88),
           'air': (191, 90, 242), 'catmouse': (255, 214, 10), 'task': (255, 214, 10), 'daily': (227, 6, 19),
           'tick': (48, 209, 88)}
# a SCHOOL DAILY time's weather on its board, as the school names it (the user, 18 Dec 2026: "for leaderboard you could
# use icons to show weather"): white pictograms on nothing, as 'mic'
WEATHER_KINDS = ('wx_clear', 'wx_overcast', 'wx_drizzle', 'wx_rain', 'wx_fog')
KINDS = tuple(COLOURS) + ('star', 'star_off', 'mic') + WEATHER_KINDS
VERSION = 1                               # (a new drawing: a new file, the game's cached texture not reused)


def path(kind):
    """The PNG of a kind's badge (made on first ask) or None without Pillow."""
    if Image is None or kind not in KINDS:
        return None
    d = os.path.join(settings.DIR, 'hud', 'roam')
    p = os.path.join(d, '%s-v%d.png' % (kind, VERSION))
    if os.path.exists(p):
        return p
    try:
        os.makedirs(d, exist_ok=True)
        im = draw(kind)
        im.save(p + '.tmp.png')
        os.replace(p + '.tmp.png', p)
        return p
    except OSError:
        return None


def _badge(colour):
    """A round badge drawn 4x and shrunk (smooth edges): its colour, a dark ring, a light rim."""
    k = 4
    s = SIZE * k
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([6 * k, 6 * k, s - 6 * k, s - 6 * k], fill=(10, 20, 40, 235))
    d.ellipse([18 * k, 18 * k, s - 18 * k, s - 18 * k], fill=colour + (255,))
    d.ellipse([18 * k, 18 * k, s - 18 * k, s - 18 * k], outline=(255, 255, 255, 230), width=5 * k)
    return im, d, k


def _star(d, cx, cy, r, fill, k=1):
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.42
        pts.append((cx + rr * math.cos(a) * k, cy - rr * math.sin(a) * k))
    d.polygon(pts, fill=fill)


def weather_path(weather):
    """The icon of a weather as the school's log names it ('clear', 'overcast', 'drizzle', 'rain', 'fog'), or None."""
    return path('wx_' + weather) if weather and 'wx_' + str(weather) in WEATHER_KINDS else None


def _weather(w):
    """A weather pictogram: the sun, a cloud, a cloud with a few drops or many, lines of fog; white with a dark edge
    (readable over the game's pictures), drawn 4x and shrunk."""
    k = 4
    s = SIZE * k
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    EDGE, W, SUN, DROP = (10, 20, 40, 210), (255, 255, 255, 255), (255, 214, 10, 255), (100, 190, 255, 255)

    def P(*xy):
        return [(x * k, y * k) for x, y in zip(xy[::2], xy[1::2])]

    def cloud(dy, fill, grow=0):
        for x0, y0, x1, y1 in ((52, 104, 132, 184), (96, 72, 196, 172), (150, 112, 218, 180)):
            d.ellipse(P(x0 - grow, y0 + dy - grow, x1 + grow, y1 + dy + grow), fill=fill)
        d.rounded_rectangle(P(52 - grow, 140 + dy - grow, 218 + grow, 184 + dy + grow), radius=(22 + grow) * k, fill=fill)
    if w == 'clear':
        for a in range(0, 360, 45):
            r = math.radians(a)
            x0, y0 = 128 + 62 * math.cos(r), 128 + 62 * math.sin(r)
            x1, y1 = 128 + 104 * math.cos(r), 128 + 104 * math.sin(r)
            d.line(P(x0, y0, x1, y1), fill=EDGE, width=26 * k)
            d.line(P(x0, y0, x1, y1), fill=SUN, width=14 * k)
        d.ellipse(P(78, 78, 178, 178), fill=EDGE)
        d.ellipse(P(86, 86, 170, 170), fill=SUN)
    elif w in ('overcast', 'drizzle', 'rain'):
        dy = 0 if w == 'overcast' else -26
        cloud(dy, EDGE, grow=8)
        cloud(dy, W)
        drops = {'drizzle': ((96, 186), (150, 196)), 'rain': ((80, 180), (118, 196), (156, 180), (194, 196))}.get(w, ())
        for x, y in drops:
            d.line(P(x + 8, y, x - 6, y + 40), fill=EDGE, width=22 * k)
            d.line(P(x + 8, y, x - 6, y + 40), fill=DROP, width=12 * k)
    elif w == 'fog':
        # (a cloud low over lines of mist: lines alone looked like a menu button)
        cloud(-40, EDGE, grow=8)
        cloud(-40, (205, 214, 224, 255))
        for x0, x1, y in ((44, 196, 178), (70, 222, 210)):
            d.rounded_rectangle(P(x0 - 6, y - 14, x1 + 6, y + 14), radius=14 * k, fill=EDGE)
            d.rounded_rectangle(P(x0, y - 8, x1, y + 8), radius=8 * k, fill=W)
    return im.resize((SIZE, SIZE), Image.LANCZOS)


def draw(kind):
    """The picture of a kind (SIZE x SIZE, RGBA)."""
    W = (255, 255, 255, 255)
    if kind in ('star', 'star_off'):
        k = 4
        im = Image.new('RGBA', (SIZE * k, SIZE * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        _star(d, SIZE * k / 2, SIZE * k / 2 + 6 * k, 118 * k, (10, 20, 40, 220))
        _star(d, SIZE * k / 2, SIZE * k / 2 + 6 * k, 100 * k, (255, 214, 10, 255) if kind == 'star' else (90, 96, 110, 255))
        return im.resize((SIZE, SIZE), Image.LANCZOS)
    if kind == 'mic':
        # a microphone, white on nothing, beside a name over a car while its driver talks (the user, 17 Dec 2026:
        # "the nickname of the person is like 'MaybeIWill <mic emoji>'"): the game's font has no emoji
        k = 4
        im = Image.new('RGBA', (SIZE * k, SIZE * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        G = (48, 209, 88, 255)
        for wdt, col in ((30, (10, 20, 40, 200)), (0, G)):           # (a dark edge, then the green mic over it)
            d.rounded_rectangle([(88 - wdt / 3) * k, (28 - wdt / 3) * k, (168 + wdt / 3) * k, (156 + wdt / 3) * k],
                                radius=40 * k, fill=col)
            d.arc([(56 - wdt / 3) * k, (70 - wdt / 3) * k, (200 + wdt / 3) * k, (190 + wdt / 3) * k], 0, 180, fill=col,
                  width=int((14 + wdt / 2) * k))
            d.rectangle([(120 - wdt / 3) * k, 188 * k, (136 + wdt / 3) * k, (224 + wdt / 3) * k], fill=col)
            d.rounded_rectangle([(84 - wdt / 3) * k, (216 - wdt / 3) * k, (172 + wdt / 3) * k, (232 + wdt / 3) * k],
                                radius=8 * k, fill=col)
        return im.resize((SIZE, SIZE), Image.LANCZOS)
    if kind in WEATHER_KINDS:
        return _weather(kind[3:])
    im, d, k = _badge(COLOURS[kind])

    def P(*xy):                                   # (points on a 256 grid, drawn at 4x)
        return [(x * k, y * k) for x, y in zip(xy[::2], xy[1::2])]
    if kind == 'trap':
        # a speed camera on its post, its lens, and the lines of a car going by fast
        d.rounded_rectangle(P(86, 86, 186, 146), radius=10 * k, fill=W)
        d.polygon(P(186, 98, 206, 92, 206, 140, 186, 134), fill=W)
        d.ellipse(P(100, 98, 136, 134), fill=COLOURS[kind] + (255,))
        d.ellipse(P(110, 108, 126, 124), fill=(10, 20, 40, 255))
        d.rectangle(P(126, 146, 146, 200), fill=W)
        for y, x0 in ((176, 52), (192, 66), (208, 52)):
            d.rounded_rectangle(P(x0, y - 4, x0 + 50, y + 4), radius=4 * k, fill=W)
    elif kind == 'drift':
        # a car seen from above, turned against its way, smoke lines behind, in a diamond
        d.polygon(P(128, 46, 210, 128, 128, 210, 46, 128), outline=W, width=8 * k)
        car = Image.new('RGBA', (SIZE * k, SIZE * k), (0, 0, 0, 0))
        cd = ImageDraw.Draw(car)
        cd.rounded_rectangle(P(108, 84, 148, 160), radius=14 * k, fill=W)
        cd.rectangle(P(114, 98, 142, 112), fill=COLOURS[kind] + (255,))
        cd.rectangle(P(114, 136, 142, 146), fill=COLOURS[kind] + (255,))
        car = car.rotate(-35, resample=Image.BICUBIC, center=(128 * k, 122 * k))
        im.alpha_composite(car)
        for i, y in enumerate((150, 166, 182)):
            d.arc(P(70 + i * 6, y - 30, 130 + i * 6, y + 30), 100, 170, fill=W, width=6 * k)
    elif kind == 'climb':
        # a mountain, a flag on its top
        d.polygon(P(44, 196, 118, 92, 150, 136, 168, 116, 212, 196), fill=W)
        d.polygon(P(118, 92, 134, 116, 102, 116), fill=(220, 240, 255, 255))
        d.rectangle(P(117, 46, 123, 94), fill=W)
        d.polygon(P(123, 48, 160, 60, 123, 72), fill=W)
    elif kind == 'lap':
        # a chequered flag on its pole
        d.rectangle(P(70, 52, 78, 206), fill=W)
        n = 4
        for r in range(n):
            for c in range(5):
                x0, y0 = 78 + c * 24, 56 + r * 20
                if (r + c) % 2 == 0:
                    d.rectangle(P(x0, y0, x0 + 24, y0 + 20), fill=W)
                else:
                    d.rectangle(P(x0, y0, x0 + 24, y0 + 20), fill=(10, 20, 40, 255))
        d.rectangle(P(78, 56, 198, 136), outline=W, width=3 * k)
    elif kind == 'air':
        # a ramp, a car's arc through the air
        d.polygon(P(40, 200, 120, 200, 120, 150), fill=W)
        d.arc(P(110, 70, 230, 230), 190, 300, fill=W, width=7 * k)
        d.rounded_rectangle(P(170, 74, 214, 96), radius=8 * k, fill=W)
        d.ellipse(P(174, 92, 186, 104), fill=W)
        d.ellipse(P(198, 92, 210, 104), fill=W)
    elif kind == 'catmouse':
        # a cat's head (ears, eyes) on the left, a mouse's round ears and tail on the right
        d.polygon(P(52, 112, 66, 70, 88, 100), fill=W)
        d.polygon(P(118, 100, 140, 70, 152, 112), fill=W)
        d.ellipse(P(52, 92, 152, 182), fill=W)
        d.ellipse(P(78, 122, 94, 140), fill=(10, 20, 40, 255))
        d.ellipse(P(110, 122, 126, 140), fill=(10, 20, 40, 255))
        d.ellipse(P(160, 120, 184, 144), fill=W)
        d.ellipse(P(186, 120, 210, 144), fill=W)
        d.ellipse(P(164, 136, 206, 176), fill=W)
        d.arc(P(150, 160, 214, 214), 30, 150, fill=W, width=5 * k)
    elif kind == 'daily':
        # SCHOOL DAILY: a stopwatch, its hand at the top right, on ACR DAILY's red
        d.ellipse(P(62, 76, 194, 208), outline=W, width=12 * k)
        d.rounded_rectangle(P(110, 44, 146, 62), radius=5 * k, fill=W)
        d.rectangle(P(122, 58, 134, 78), fill=W)
        d.line(P(128, 142, 128, 100), fill=W, width=10 * k)
        d.line(P(128, 142, 160, 118), fill=W, width=10 * k)
        d.ellipse(P(118, 132, 138, 152), fill=W)
    elif kind == 'tick':
        # a big tick: a daily task done (the user, 17 Dec 2026: "the name of the daily task and some TICK")
        d.line(P(74, 132, 112, 170, 184, 92), fill=W, width=26 * k, joint='curve')
    elif kind == 'task':
        # a ticked box: the day's tasks
        d.rounded_rectangle(P(66, 66, 190, 190), radius=16 * k, outline=W, width=10 * k)
        d.line(P(88, 130, 120, 162, 172, 94), fill=W, width=14 * k, joint='curve')
    return im.resize((SIZE, SIZE), Image.LANCZOS)
