"""Steam avatars as small round images for the overlays (Steam serves JPEGs, which Tk can't read: Pillow does).

get(url, size) returns a Tk image once it has been downloaded (in a thread), None until then or without Pillow,
so the overlays draw a coloured dot instead.
"""
import base64
import io
import threading
import urllib.request

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:          # an app built without Pillow: plain dots
    Image = None

_raw = {}        # url -> PIL image (RGBA), or False when it failed
_tk = {}         # (url, size) -> PhotoImage
_busy = set()
_lock = threading.Lock()


def _fetch(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'ACR-Daily'})
        with urllib.request.urlopen(req, timeout=8) as r:
            img = Image.open(io.BytesIO(r.read())).convert('RGBA')
        with _lock:
            _raw[url] = img
    except Exception:
        with _lock:
            _raw[url] = False
    finally:
        with _lock:
            _busy.discard(url)


def round_image(img, size):
    """The picture cut to a circle, size x size pixels (drawn at 4x and scaled down for a smooth edge)."""
    big = img.resize((size * 4, size * 4), Image.LANCZOS)
    mask = Image.new('L', big.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big.size[0] - 1, big.size[1] - 1), fill=255)
    big.putalpha(mask)
    return big.resize((size, size), Image.LANCZOS)


def _raw_of(url):
    """The downloaded picture, or None (asked for once, in a thread, the first time)."""
    with _lock:
        raw = _raw.get(url)
        ask = raw is None and url not in _busy
        if ask:
            _busy.add(url)
    if ask:                    # (started outside the lock: a thread run at once, as in the tests, takes it itself)
        threading.Thread(target=_fetch, args=(url,), daemon=True).start()
    return raw or None


def get(url, size):
    """Tk image of the avatar at `url`, `size` px round; None while loading, on failure or without Pillow.
    Call on the Tk thread."""
    if not url or Image is None:
        return None
    key = (url, size)
    if key in _tk:
        return _tk[key]
    raw = _raw_of(url)
    if not raw:
        return None
    _tk[key] = ImageTk.PhotoImage(round_image(raw, size))
    return _tk[key]


FLAG_URL = 'https://flagcdn.com/w40/%s.png'      # (the website's flags, src/site.js: the same pictures)

# a driver who set no flag: a "?" (the user, 25 Dec 2026), the website's /brand/no-flag.png (brand/no-flag.png)
NO_FLAG = 'none'
_NO_FLAG_PNG = (
    'iVBORw0KGgoAAAANSUhEUgAAAHgAAABQBAMAAAAgtay6AAAAMFBMVEXv8/rn6/Lk5+7j5+7i5+7h5ezg5OvHzNOTmKBMUVsuND4tMz0sMjwr'
    'MTsmLDYfJTBy7KUQAAADUUlEQVR42u2YT2wUVRzHPzOzwYTgzpsuGhTYPygHWbbdpSZNFSUavAhCQgJoiEYOaEmM/EuQE4EDpB7k4AGJicaD'
    'oVGUQ0looiYqxIOBurWNCX+kHXe3J6TzZuegCd19HJaQ9rDtvMcJwtxe5n3m/eZ9f7/3+85YNzC/bB7BDwicmOtmEFjCM4LVuFMCdaNSajvF'
    'apdhzdEt02cl3mvuZUdowqqy9suJ4HKi5OW23a4KvbBHN3zycejlpr8NFkz0rNZ756kN/Ue2NmVgdXcs6u8TU0WNsJUzcPjd8t3BMz/sPlrV'
    'gOXSp3eO3BulLh3uzMaHK7/WyjOGXafr1dhwI50szErD6Q+TxbjpWfsiPVvz7PWu2Llt3VzXetk13S2FJ0+k44bdTOYzAM41ycokgFU5lRHx'
    'dFZuHYCFfZ66EvmAej30i/HCdsqt5a70HPyoZ/CueHEzLBx2AZbtyH+ntl+t+kA4tSnmhv0zXQTsoQ+iNd2/PDsCIG+5cXNbplJATQko9O4T'
    'gKXiF8bnAE/VAeVZeieJu6QfwA5nShoXTpcEQNMHrEABKCGteLB13QdwisBYrRPATYQxk4RU6l6+5C5kfUB4cZNkpmrPnfQBQiF0Ts9WbS7+'
    'dMwH7NHJULdjqMlvjvmtaUntdjPa+/s7AOSPX9SFGxsPnR8BcAbSQrdX/fXTyZckwKr1L9fR27Bm+s2OEYAVgwOqqLly9P1vywGcH4+vjXT7'
    'c3jtDQB74e69Y5pdEvX4CwKgc+izRkm3PzfdqgCc06fyjratsAMXYNWBHZG+J6n/7AL20PPnhL6tkDczEpS9sWrghkIlgGXvnTOyUlIAQtyH'
    'D/vTFWY+zF6B5WMIn5FYCWFk4sRj77c97eevqpZxDMy85/iMR2jvttf01cRc7FxhN55wpTds5nqZ/GNCduwqZ40sc2/fVyKU++smcPXr87uk'
    'OLGySxj47fSiTT4U0ptN4OXJAmDXKhV9qaKzLUsUKAOd5a3MfXwaqbkMxTywSISzH6IDu6+E8y3cXudGLgTIr6+0x5097UKK1OL//k8Nb5FL'
    'DAojvPpWKjPeO9he5vYrs6CQTf799jopjEpSls7IJ1+MzOqZ8qv8GwlDmKkwB6bwox8ODw18BxpRFdw9lRRnAAAAAElFTkSuQmCC')


def no_flag():
    """The "?" flag as a PIL image, None without Pillow."""
    if Image is None:
        return None
    if NO_FLAG not in _raw:
        _raw[NO_FLAG] = Image.open(io.BytesIO(base64.b64decode(_NO_FLAG_PNG))).convert('RGBA')
    return _raw[NO_FLAG]


def flag(code, w=18, h=12):
    """Tk image of a country's flag (ISO code, 'pl'; none set: the "?"), w x h px; None while loading, on failure or
    without Pillow."""
    code = str(code or '').lower()
    if not code and Image is not None:
        key = (NO_FLAG, w, h)
        if key not in _tk:
            _tk[key] = ImageTk.PhotoImage(no_flag().resize((w, h), Image.LANCZOS))
        return _tk[key]
    if len(code) != 2 or not code.isalpha() or Image is None:
        return None
    url = FLAG_URL % code
    key = (url, w, h)
    if key in _tk:
        return _tk[key]
    raw = _raw_of(url)
    if not raw:
        return None
    _tk[key] = ImageTk.PhotoImage(raw.resize((w, h), Image.LANCZOS))
    return _tk[key]


def loading():
    """Is a picture still on its way? (a page drawn meanwhile draws itself again once they are in)"""
    with _lock:
        return bool(_busy)
