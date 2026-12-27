"""The story's pictures: scenes.py rendered by Blender, graded here (dark, grain, a glow round the lights), and the papers
one can read, drawn here.

    python tools/story/pictures.py papers                                       the papers -> story/pics/paper-*.png
    python tools/story/pictures.py render <assets> <work> <blender.exe> [names]  Blender's renders -> <work>/<name>.png
    python tools/story/pictures.py grade <work> [names]                          -> story/pics/<name>.jpg

<assets>: Poly Haven's CC0 models and panoramas, each in a folder of its name (client/acr_daily/story/CREDITS.txt).
--small: a quick look (half size, few samples). --jobs N: so many Blenders at a time (2). Needs Pillow and numpy; the papers
use Windows' own fonts."""
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client'))
PICS = os.path.join(ROOT, 'client', 'acr_daily', 'story', 'pics')
FONTS = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
QUALITY = 84

# name: how it is graded: gain, contrast (around its middle), colour kept, the shadows' and the lights' tint, glow, grain
LOOK = {
    None: dict(gain=1.0, con=1.35, mid=0.40, sat=0.75, lo=(0.90, 0.98, 1.16), hi=(1.04, 1.0, 0.95), glow=0.55, grain=0.030, vig=0.55),
    'service_snow': dict(gain=0.55, con=1.7, mid=0.34, sat=0.8),
    'service_rain': dict(gain=0.6, con=1.6, mid=0.34, sat=0.8),
    'sospel': dict(gain=1.1, con=1.3),
    'corridor': dict(gain=1.15, con=1.25, sat=0.85),
    'title': dict(gain=0.74, con=1.75, mid=0.36, sat=1.15),
    'board': dict(gain=0.9, con=1.5, sat=1.0),
    'corner': dict(gain=0.95, con=1.5),
    'trees': dict(gain=0.8, con=1.7),
    'hazards': dict(gain=1.15, con=1.35, sat=0.82),
    'road42': dict(gain=0.75, con=1.9, mid=0.42, sat=1.2),
    'wreck': dict(gain=1.0, con=1.45),
    'tent12': dict(gain=1.0, con=1.4, sat=0.9),
    'dawn': dict(gain=1.18, con=1.25, sat=0.85, lo=(0.96, 0.98, 1.06), hi=(1.06, 1.0, 0.92), vig=0.35),
    'rain93': dict(gain=1.0, con=1.35, sat=0.7, lo=(1.0, 0.98, 0.98), hi=(1.10, 1.0, 0.84), grain=0.045),
    'typewriter': dict(sat=0.6, lo=(1.0, 0.98, 0.95), hi=(1.10, 1.0, 0.84), grain=0.045),
    'morning': dict(gain=1.0, con=1.25, sat=0.55, vig=0.4),
    'police': dict(gain=1.1, con=1.35, sat=0.7),
    'room': dict(gain=0.62, con=1.3, sat=0.55, lo=(0.80, 0.95, 1.30), hi=(1.10, 0.98, 0.82), glow=0.8, vig=0.8),
    'hospital': dict(gain=0.78, con=1.35, sat=0.45, lo=(0.82, 1.02, 1.12), hi=(0.96, 1.04, 1.0), glow=0.7, vig=0.75),
    'seafront': dict(gain=0.85, con=1.15, sat=0.95, lo=(0.98, 0.96, 1.08), hi=(1.10, 1.0, 0.86), vig=0.35),
}
NAMES = ('title', 'sospel', 'service_snow', 'corridor', 'room', 'morning', 'list', 'trees', 'hazards', 'seafront', 'steam', 'service_rain', 'board',
         'corner', 'police', 'form', 'hospital', 'tent12', 'tape', 'rain93', 'typewriter', 'wreck', 'road42', 'dawn')


# ---------------------------------------------------------------------- the grading
def drops(im, seed=7):
    """Rain on the glass: each drop a small lens, the picture upside down in it."""
    rng = random.Random(seed)
    w, h = im.size
    soft = im.filter(ImageFilter.GaussianBlur(w / 260))
    small = soft.resize((w // 4, h // 4))
    lum = np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(w / 40)), float)
    out = soft.copy()
    k = w / 1840
    for _i in range(1500):
        x, y = rng.uniform(0, w - 1), rng.uniform(0, h - 1)
        if lum[int(y), int(x)] < 26:
            continue
        r = k * (rng.uniform(2, 5) if rng.random() < 0.8 else rng.uniform(5, 15))
        rw, rh = max(2, round(r)), max(2, round(r * rng.uniform(1.0, 1.7)))
        sx, sy = rng.uniform(5, 9), rng.uniform(5, 9)
        a, b = int((x - rw * sx) / 4), int((y - rh * sy) / 4)
        c, d = int((x + rw * sx) / 4) + 2, int((y + rh * sy) / 4) + 2
        lens = small.crop((a, b, c, d)).transpose(Image.ROTATE_180).resize((rw * 2, rh * 2), Image.BICUBIC)
        lens = lens.point(lambda v: min(255, round(v * 1.25 + 3)))
        m = Image.new('L', (rw * 8, rh * 8))
        ImageDraw.Draw(m).ellipse((2, 2, rw * 8 - 3, rh * 8 - 3), fill=235)
        m = m.resize((rw * 2, rh * 2), Image.LANCZOS)
        rim = ImageChops.subtract(m, m.filter(ImageFilter.GaussianBlur(max(1, rw / 3))))
        lens = Image.composite(Image.new('RGB', lens.size, (0, 0, 0)), lens, rim)
        out.paste(lens, (round(x - rw), round(y - rh)), m)
        if rw > 7 * k and rng.random() < 0.5:                 # (one that has run down, its track behind it)
            t = Image.new('L', (rw, round(rng.uniform(40, 150) * k)), 90)
            t = t.filter(ImageFilter.GaussianBlur(max(1, rw / 4)))
            out.paste(im.crop((round(x), round(y - rh - t.height), round(x) + t.width, round(y - rh))), (round(x - rw / 2), round(y - rh - t.height)), t)
    return out


def grade(src, name):
    look = {**LOOK[None], **LOOK.get(name, {})}
    im = Image.open(src).convert('RGB')
    if im.width != 1840:
        im = im.resize((1840, 850), Image.LANCZOS)
    if name == 'rain93':
        im = drops(im)
    a = np.asarray(im, np.float32) / 255
    a = a * look['gain']
    bright = Image.fromarray((np.clip(a - 0.45, 0, 1) * 255 / 0.55).astype('uint8'))
    glow = sum(np.asarray(bright.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255 * k for r, k in ((10, 0.4), (36, 0.35), (110, 0.25)))
    a = 1 - (1 - np.clip(a, 0, 1)) * (1 - np.clip(glow * look['glow'], 0, 1))
    a = np.clip((a - look['mid']) * look['con'] + look['mid'] - 0.06, 0, 1)
    y = (a @ np.array([0.30, 0.59, 0.11], np.float32))[..., None]
    a = y + (a - y) * look['sat']
    a = a * (np.array(look['lo'], np.float32) * (1 - y) + np.array(look['hi'], np.float32) * y)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx / w - 0.5) / 0.72) ** 2 + ((yy / h - 0.5) / 0.72) ** 2)
    a = a * (1 - look['vig'] * np.clip(d - 0.25, 0, 1) ** 1.6)[..., None]
    rs = np.random.RandomState(sum(map(ord, name)))
    n = np.asarray(Image.fromarray((rs.normal(0.5, 0.18, (h, w)).clip(0, 1) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255 - 0.5
    a = a + (n * look['grain'] * 4.2)[..., None] * (0.35 + 0.65 * (1 - np.abs(2 * y - 0.8).clip(0, 1)))
    a = np.maximum(a, np.array([0.012, 0.013, 0.017], np.float32))
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype('uint8'))


# ---------------------------------------------------------------------- the papers
def font(names, size):
    for n in names:
        p = os.path.join(FONTS, n)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise SystemExit('No font of %s here.' % (names,))


def typed(im, xy, text, size, rng, ink=(28, 26, 30), bold=False, step=None):
    """A typewriter's line: every letter a little off, inked a little differently."""
    f = font(('courbd.ttf',) if bold else ('cour.ttf', 'courbd.ttf'), size)
    step = step or f.getlength('M')
    x, y = xy
    for ch in text:
        if ch != ' ':
            t = Image.new('L', (size * 2, size * 2))
            ImageDraw.Draw(t).text((size // 2, size // 2), ch, font=f, fill=rng.randint(165, 255), stroke_width=1 if size > 24 else 0,
                                   stroke_fill=rng.randint(60, 120))
            t = t.rotate(rng.uniform(-1.4, 1.4), Image.BICUBIC).filter(ImageFilter.GaussianBlur(0.55))
            im.paste(ink, (round(x - size / 2 + rng.uniform(-0.6, 0.6)), round(y - size / 2 + rng.uniform(-1.1, 1.1))), t)
        x += step
    return x


def hand(im, xy, text, size, rng, ink=(30, 38, 92), names=('Inkfree.ttf', 'segoepr.ttf', 'segoesc.ttf'), slope=0.0, strong=0):
    """Handwriting: a script font, each word set down on its own; strong: its first letter pressed a little harder."""
    f = font(names, size)
    x, y = xy
    for k, word in enumerate(text.split(' ')):
        w = int(f.getlength(word)) + size
        t = Image.new('L', (w + size, size * 3))
        d = ImageDraw.Draw(t)
        d.text((size // 2, size), word, font=f, fill=225)
        if k == 0 and strong:
            d.text((size // 2 + 1, size), word[0], font=f, fill=250)
        t = t.rotate(rng.uniform(-1.6, 1.6) - slope, Image.BICUBIC)
        im.paste(ink, (round(x - size / 2), round(y - size + rng.uniform(-2, 2))), t)
        x += f.getlength(word + ' ') + rng.uniform(-2, 3)
        y += slope * 0.5
    return x


def scrawl(im, x, y, name, rng, size, ink):
    """A signature: a script font, squeezed, slanted, a stroke under it."""
    f = font(rng.choice((('segoesc.ttf',), ('Inkfree.ttf', 'segoesc.ttf'), ('segoepr.ttf',), ('LHANDW.TTF', 'segoesc.ttf'), ('BRADHITC.TTF', 'segoesc.ttf'))), size)
    w = int(f.getlength(name)) + size
    t = Image.new('L', (w + size * 2, size * 3))
    d = ImageDraw.Draw(t)
    d.text((size, size * 0.8), name, font=f, fill=230)
    if rng.random() < 0.55:
        q = size * 2.15
        d.line([(size * 0.8 + i * w / 12, q + rng.uniform(-3, 3) - i * 0.5) for i in range(rng.randint(8, 13))], fill=190, width=max(1, size // 16), joint='curve')
    s = rng.uniform(0.0, 0.45)
    t = t.transform(t.size, Image.AFFINE, (1, s, -s * size * 1.5, 0, 1, 0), Image.BICUBIC)
    t = t.resize((round(t.width * rng.uniform(0.62, 0.9)), t.height), Image.LANCZOS).rotate(rng.uniform(-1, 5), Image.BICUBIC)
    im.paste(ink, (round(x - size * 0.6), round(y - size)), t)


def sheet(w, h, tone, rng, seed, old=0.0, fold=False):
    """An empty sheet: its fibres, stains with age, where it was folded."""
    rs = np.random.RandomState(seed)

    def cloud(cells, k):
        n = Image.fromarray((rs.rand(cells * h // w + 2, cells + 2) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)
        return (np.asarray(n, np.float32) / 255 - 0.5) * k
    a = np.ones((h, w, 3), np.float32) * np.array(tone, np.float32)
    a *= (1 + cloud(5, 0.05 + 0.10 * old) + cloud(24, 0.03 + 0.04 * old) + cloud(200, 0.02))[..., None]
    if old:
        yy, xx = np.mgrid[0:h, 0:w]
        e = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / w
        a *= (1 - old * 0.32 * np.exp(-e / 0.035) * (1 + 6 * cloud(9, 0.12)))[..., None] ** np.array([0.6, 1.0, 1.7], np.float32)
    if fold:
        for q in (1 / 3, 2 / 3):
            y = int(h * q) + rng.randint(-4, 4)
            for i, k in ((-3, 0.985), (-2, 0.96), (-1, 0.90), (0, 0.86), (1, 1.05), (2, 1.03)):
                a[y + i] *= k
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'))


def save(im, name):
    os.makedirs(PICS, exist_ok=True)
    p = os.path.join(PICS, 'paper-%s.png' % name)
    im.convert('RGB').quantize(160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(p, optimize=True)
    print('%s: %dx%d, %d kB' % (os.path.basename(p), im.width, im.height, os.path.getsize(p) // 1024))
    return p


def statement():
    from acr_daily import storybots
    rng = random.Random(1993)
    W, H = 860, 1180
    im = sheet(W, H, (226, 214, 186), rng, 3, old=1.0, fold=True)
    d = ImageDraw.Draw(im)
    typed(im, (84, 70), 'RALLY OF WALES 1993', 26, rng, bold=True)
    typed(im, (84, 106), 'Rally Control, Llanidloes', 19, rng)
    typed(im, (84, 162), 'STATEMENT', 26, rng, bold=True)
    typed(im, (84, 200), 'Special Stage 22, HAFREN (Cwmbiga). Sunday 21 November 1993.', 17, rng)
    typed(im, (84, 248), 'Car 7, O. Pryce / G. Pryce, left the road on the above stage.', 17, rng)
    typed(im, (84, 274), 'Dr P. Amory attended. Death was immediate.', 17, rng)
    typed(im, (84, 322), 'The undersigned state that no board was shown.', 21, rng, bold=True)
    names = ['Alastair Kerr', 'Roland Brandt'] + [c[0] for c in storybots.CREWS_93 if c[0] not in ('Owen Pryce', 'Alastair Kerr', 'Roland Brandt')]
    names = names[:41]
    inks = ((26, 34, 84), (24, 24, 30), (34, 42, 110), (20, 26, 60))
    for i, n in enumerate(names):
        c, r = i // 14, i % 14
        x, y = 84 + c * 246, 376 + r * 48
        d.line((x, y + 34, x + 214, y + 34), fill=(150, 138, 112), width=1)
        typed(im, (x - 26 if i > 8 else x - 18, y + 14), str(i + 1), 12, rng, ink=(90, 84, 74))
        parts = n.split()
        scrawl(im, x + 4, y + 4, n if rng.random() < 0.45 else parts[0][0] + '. ' + ' '.join(parts[1:]), rng, rng.randint(19, 25), rng.choice(inks))
    typed(im, (84, 1082), 'Witnessed:', 16, rng)
    scrawl(im, 204, 1074, 'Philip Amory', rng, 26, (20, 24, 40))
    typed(im, (84, 1122), 'RB/hm', 14, rng, ink=(80, 76, 70))
    assert len(names) == 41, len(names)
    return save(im, 'statement')


def notebook():
    from acr_daily import storyscript  # noqa: F401  (the page is told in docs/story-mode.md)
    rng = random.Random(26)
    W, H = 800, 1100
    im = sheet(W, H, (238, 235, 224), rng, 9, old=0.25)
    d = ImageDraw.Draw(im)
    for y in range(176, H - 30, 74):
        d.line((0, y, W, y), fill=(176, 196, 214), width=2)
    d.line((104, 0, 104, H), fill=(222, 150, 150), width=2)
    for i in range(16):
        x = 34 + i * 49
        d.ellipse((x, 20, x + 20, 40), fill=(20, 20, 22))
        d.arc((x + 2, -26, x + 18, 34), 0, 360, fill=(120, 120, 126), width=4)
    hand(im, (330, 98), 'Daniel', 50, rng, ink=(40, 44, 58))
    rows = ('Always late left four', 'Very long right five', 'And crest', 'Into left two', 'Slows sixty', "Open right", "Wide don't", 'Eighty', 'Narrows', 'Stop')
    assert ''.join(r[0] for r in rows) == 'AVAISOWENS'
    for i, r in enumerate(rows):
        hand(im, (126, 176 + 74 * (i + 1) - 62), r, 50, rng, ink=(40, 44, 58), strong=2)
    rs = np.random.RandomState(4)                     # (the rain got at it)
    a = np.asarray(im, np.float32)
    n = Image.fromarray((rs.rand(9, 7) * 255).astype('uint8')).resize((W, H), Image.BICUBIC)
    m = (np.asarray(n, np.float32) / 255)[..., None]
    blur = np.asarray(im.filter(ImageFilter.GaussianBlur(2.2)), np.float32)
    k = np.clip((m - 0.62) * 5, 0, 0.8)
    im = Image.fromarray(np.clip((a * (1 - k) + blur * k) * (1 - 0.10 * k), 0, 255).astype('uint8'))
    return save(im, 'notebook')


def form(kind):
    rng = random.Random({'yes': 5, 'no': 6, 'blank': 7}[kind])
    W, H = 800, 1100
    im = sheet(W, H, (240, 241, 238), rng, 12)
    d = ImageDraw.Draw(im)
    ink = (24, 26, 30)
    head, bold, text = font(('arialbd.ttf',), 32), font(('arialbd.ttf',), 25), font(('arial.ttf',), 21)
    d.rectangle((60, 56, W - 60, 118), fill=ink)
    d.text((80, 70), 'RALLY OF WALES 2026', font=head, fill=(240, 240, 238))
    d.text((60, 146), "COMPETITOR'S STATEMENT TO THE STEWARDS", font=bold, fill=ink)
    d.text((60, 184), 'To be returned to the Rally Director. One form for each crew.', font=text, fill=(90, 92, 96))
    for i, (k, v) in enumerate((('Stage', 'HAFREN (Cwmbiga)'), ('Date', 'Saturday 14 November 2026'))):
        y = 246 + i * 52
        d.text((60, y), k, font=text, fill=(90, 92, 96))
        d.text((190, y), v, font=text, fill=ink)
        d.line((186, y + 32, W - 60, y + 32), fill=(160, 162, 166), width=1)
    d.text((60, 350), 'Driver', font=text, fill=(90, 92, 96))
    d.line((186, 382, W - 60, 382), fill=(160, 162, 166), width=1)
    d.rectangle((60, 440, W - 60, 760), outline=ink, width=3)
    d.text((W // 2, 500), 'DID YOU SEE AN SOS BOARD', font=head, fill=ink, anchor='mm')
    d.text((W // 2, 544), 'ON THIS STAGE?', font=head, fill=ink, anchor='mm')
    for x, w in ((200, 'YES'), (470, 'NO')):
        d.rectangle((x, 630, x + 62, 692), outline=ink, width=4)
        d.text((x + 82, 642), w, font=head, fill=ink)
    d.text((60, 800), 'If YES, state where, and what you did.', font=text, fill=(90, 92, 96))
    for y in (860, 906, 952):
        d.line((60, y, W - 60, y), fill=(160, 162, 166), width=1)
    d.text((60, 1012), 'Signed', font=text, fill=(90, 92, 96))
    d.line((150, 1040, 500, 1040), fill=(160, 162, 166), width=1)
    blue = (28, 40, 120)
    if kind != 'blank':
        x = 200 if kind == 'yes' else 470
        t = Image.new('L', (W, H))
        q = ImageDraw.Draw(t)
        q.line([(x + 10, 662), (x + 26, 684), (x + 40, 650), (x + 78, 606)], fill=240, width=7, joint='curve')
        im.paste(blue, (0, 0), t.filter(ImageFilter.GaussianBlur(0.8)))
    if kind == 'yes':
        hand(im, (196, 350), 'D. Kerr', 34, rng, ink=blue)
        hand(im, (72, 838), 'Cwmbiga. Left four tightens, on the crest.', 30, rng, ink=blue)
        hand(im, (72, 884), 'There was a board. It was her.', 30, rng, ink=blue)
        scrawl(im, 170, 1000, 'Daniel Kerr', rng, 36, blue)
    if kind == 'no':
        scrawl(im, 170, 1000, 'M', rng, 40, blue)
        q = ImageDraw.Draw(im)
        q.line([(196 + i * 11, 1016 + (9 if i % 2 else -9) * (1 - i / 26) + rng.uniform(-2, 2)) for i in range(22)], fill=blue, width=3, joint='curve')
    return save(im, 'form_' + kind)


def half_typed(folder):
    """The sheet in the typewriter, in the middle of its sentence (only in the picture)."""
    rng = random.Random(21)
    W, H = 1470, 1050
    im = sheet(W, H, (232, 222, 198), rng, 15, old=0.3)
    typed(im, (150, 150), 'RALLY OF WALES 1993', 44, rng, bold=True)
    typed(im, (150, 260), 'STATEMENT', 44, rng, bold=True)
    typed(im, (150, 420), 'Dr P. Amory attended. Death was immediate.', 36, rng, step=25)
    typed(im, (150, 600), 'The undersigned state that', 42, rng, bold=True, step=30)
    typed(im, (150, 690), 'no board was sh', 42, rng, bold=True, step=30)
    im.save(os.path.join(folder, 'paper-typed.png'))


def papers():
    statement()
    notebook()
    form('yes')
    form('no')


# ----------------------------------------------------------------------
def render(assets, work, blender, names, small, jobs):
    os.makedirs(work, exist_ok=True)
    half_typed(work)
    keep = globals()['PICS']
    globals()['PICS'] = work                       # (the empty form is only on the table; the statement lies there too)
    try:
        form('blank')
        statement()
    finally:
        globals()['PICS'] = keep
    size, samples = ('920', '12') if small else ('1840', '48')
    todo = [names[i::jobs] for i in range(jobs) if names[i::jobs]]
    runs = [subprocess.Popen([blender, '-b', '--factory-startup', '-t', str(max(1, (os.cpu_count() or 4) // len(todo))), '-P', os.path.join(HERE, 'scenes.py'), '--',
                              assets, work, size, samples] + t, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
            for t in todo]
    done = set()
    for r in runs:
        out = r.communicate()[0]
        got = [x.split()[1] for x in out.splitlines() if x.startswith('DONE ')]
        done |= set(got)
        if r.returncode or 'Error' in out:
            print('\n'.join(x for x in out.splitlines() if 'Deprecat' not in x and 'use_nodes' not in x)[-2500:])
    print('rendered:', ' '.join(sorted(done)), '| missing:', ' '.join(sorted(set(names) - done)) or 'none')


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    small, jobs = '--small' in sys.argv, next((int(x.split('=')[1]) for x in sys.argv if x.startswith('--jobs=')), 2)
    if a[:1] == ['papers']:
        papers()
    elif a[:1] == ['render'] and len(a) >= 4:
        render(a[1], a[2], a[3], list(a[4:] or NAMES), small, jobs)
    elif a[:1] == ['grade'] and len(a) >= 2:
        out = a[1] if small else PICS                # (a quick look stays out of the app)
        os.makedirs(out, exist_ok=True)
        for n in a[2:] or NAMES:
            p = os.path.join(a[1], n + '.png')
            if not os.path.exists(p):
                print(n, 'not rendered')
                continue
            q = os.path.join(out, n + '.jpg')
            grade(p, n).save(q, quality=QUALITY, optimize=True, progressive=True)
            print('%s: %d kB' % (n, os.path.getsize(q) // 1024))
            if n == 'title' and not small:           # (HOME's tile: the same picture, among the app's photos)
                grade(p, n).resize((1280, 591), Image.LANCZOS).save(os.path.join(ROOT, 'client', 'acr_daily', 'photos', 'story.jpg'), quality=86, optimize=True)
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
