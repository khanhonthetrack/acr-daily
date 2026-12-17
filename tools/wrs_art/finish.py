"""render.ps1's screenshots into the files used: python finish.py <screenshots> <brand/wrs> <client series folder>.
Posters and banners as JPEG (the website loads them from GitHub), the logos as PNG with their transparency, the app's
tile and logo as its other series' are (client/acr_daily/series/README.md)."""
import os
import sys

from PIL import Image

src, brand, series = sys.argv[1:4]


def have(name):
    return os.path.isfile(os.path.join(src, name + '.png'))


for name in os.listdir(src):
    if not name.endswith('.png'):
        continue
    key = name[:-4]
    im = Image.open(os.path.join(src, name))
    if key in ('logo', 'logo-light'):
        im.convert('RGBA').save(os.path.join(brand, key + '.png'), optimize=True)
        if key == 'logo':
            im.convert('RGBA').save(os.path.join(series, 'wrs-logo.png'), optimize=True)
    elif key == 'tile':
        im.convert('RGB').save(os.path.join(series, 'wrs.png'), optimize=True)
        im.convert('RGB').save(os.path.join(brand, 'tile.jpg'), quality=86, optimize=True, progressive=True)
    else:
        im.convert('RGB').save(os.path.join(brand, key + '.jpg'), quality=84, optimize=True, progressive=True)
    print(key, 'done')
