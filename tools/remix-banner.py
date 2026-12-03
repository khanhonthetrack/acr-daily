"""The ACR-REMIXER banner: tour shots of remixed stages (different countries) cut into slanted slices and joined with red
seams, as the remixer joins pieces of road; a small 'join' label on each seam, as on its contact sheets.
usage: python banner.py out.webp label1=shot1.jpg label2=shot2.jpg ..."""
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 2000, 560
SLANT = 120
RED = (200, 16, 46)


def crop_fill(im, w, h, cx=0.5, cy=0.55):
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = int((im.width - w) * cx)
    y = int((im.height - h) * cy)
    return im.crop((x, y, x + w, y + h))


def main():
    out, items = sys.argv[1], [a.split('=', 1) for a in sys.argv[2:]]
    n = len(items)
    canvas = Image.new('RGB', (W, H), (11, 11, 13))
    step = (W + SLANT) / n
    try:
        font = ImageFont.truetype('consola.ttf', 22)
    except OSError:
        font = ImageFont.load_default()
    edges = []
    for i, (label, path) in enumerate(items):
        im = Image.open(path).convert('RGB')
        # the game's frame: black side bars cut off (a 4:3 window in a 16:9 grab)
        bbox = im.convert('L').point(lambda v: 255 if v > 12 else 0).getbbox()
        if bbox:
            im = im.crop(bbox)
        im = im.crop((0, int(im.height * 0.08), int(im.width * 0.86), im.height))   # (the HUD: compass bottom right)
        x0 = round(i * step - SLANT)
        x1 = round((i + 1) * step)
        tile = crop_fill(im, x1 - x0 + SLANT, H)
        mask = Image.new('L', tile.size, 0)
        ImageDraw.Draw(mask).polygon([(SLANT, 0), (tile.width, 0), (tile.width - SLANT, H), (0, H)], fill=255)
        canvas.paste(tile, (x0, 0), mask)
        edges.append((x0, label))
    d = ImageDraw.Draw(canvas)
    for k, (x0, label) in enumerate(edges):
        if k:
            d.line([(x0 + SLANT, 0), (x0, H)], fill=RED, width=7)
        tx = max(x0 + SLANT + 18, 14)
        d.text((tx, 16), label, font=font, fill=(255, 214, 10))
    canvas = canvas.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    canvas.save(out, 'WEBP', quality=70, method=6)
    print(out, canvas.size)


if __name__ == '__main__':
    main()

