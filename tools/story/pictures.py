"""The story's pictures: the papers one can read, drawn here; and the photographs of its places, taken in the game.

    python tools/story/pictures.py papers            the papers -> story/pics/paper-*.png
    python tools/story/pictures.py stills <folder>   <folder>/<set>.png -> story/pics/<set>.jpg, and HOME's tile of the cover

A still is the engine's own picture (its HighResShot, 1840x1035) of a set's first shot, with the set standing in the game
(client/acr_daily/cinesets.py): what the page shows until the set stands, or where it can't. Only cut to the page's shape
here, nothing painted. Needs Pillow and numpy; the papers use Windows' own fonts."""
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client'))
PICS = os.path.join(ROOT, 'client', 'acr_daily', 'story', 'pics')
FONTS = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
PAGE, TILE = (1840, 850), (1280, 591)      # the page's picture; a photo of the app's cards (photos.py)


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
    names = storybots.SIGNED_93                       # (in the order they went past him; who drove, and nobody else)
    inks = ((26, 34, 84), (24, 24, 30), (34, 42, 110), (20, 26, 60))
    for i, n in enumerate(names):
        c, r = i // 14, i % 14
        x, y = 84 + c * 246, 376 + r * 48
        d.line((x, y + 34, x + 214, y + 34), fill=(150, 138, 112), width=1)
        typed(im, (x - 26 if i > 8 else x - 18, y + 14), str(i + 1), 12, rng, ink=(90, 84, 74))
        parts = n.split()
        scrawl(im, x + 4, y + 4, n if rng.random() < 0.45 else parts[0][0] + '. ' + ' '.join(parts[1:]), rng, rng.randint(19, 25), rng.choice(inks))
    typed(im, (84, 1082), 'Witnessed:', 16, rng)
    scrawl(im, 204, 1074, storybots.WITNESSED_93[0], rng, 26, (20, 24, 40))
    scrawl(im, 452, 1074, 'R. ' + storybots.WITNESSED_93[1].split()[1], rng, 25, inks[1])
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
    # (yes: Daniel's, about Signe's night; no: one of the forty-one there are of his own, the night after)
    day = 'Sunday 15 November 2026' if kind == 'no' else 'Saturday 14 November 2026'
    for i, (k, v) in enumerate((('Stage', 'HAFREN (Cwmbiga)'), ('Date', day))):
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


def papers():
    statement()
    notebook()
    form('yes')
    form('no')


# ---------------------------------------------------------------------- the places
def cut(im, size):
    """The middle of a picture in this shape."""
    k = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x, y, x + size[0], y + size[1]))


def stills(folder):
    from acr_daily import cinesets
    for name in cinesets.SETS:
        p = os.path.join(folder, name + '.png')
        if not os.path.exists(p):
            print(name, 'has no picture')
            continue
        im = Image.open(p).convert('RGB')
        q = os.path.join(PICS, name + '.jpg')
        cut(im, PAGE).save(q, quality=84, optimize=True, progressive=True)
        print('%s: %d kB' % (name, os.path.getsize(q) // 1024))
        if name == 'cover':
            cut(im, TILE).save(os.path.join(ROOT, 'client', 'acr_daily', 'photos', 'story.jpg'), quality=86, optimize=True)


def main():
    a = sys.argv[1:]
    if a == ['papers']:
        papers()
    elif a[:1] == ['stills'] and len(a) == 2:
        stills(a[1])
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
