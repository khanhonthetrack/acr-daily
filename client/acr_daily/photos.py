"""The photos behind the cards (as RaceRoom's tiles): real rally photos from Wikimedia Commons, each CC0 or CC BY (the
community's CC BY-SA), and ACR DAILY London's render (who took them and their licence: photos/photos.json, shown in
SETTINGS > About), cut to a card's size with a dark fade at the bottom for the words on it, a red one from the left on
the card on screen, and the stage's road drawn faintly.

card(widget, key, w, h, active, road) -> a Tk image (kept here), or None without Pillow or without that photo (the card
is then drawn flat, tiles.py). Keys: each rally ('wales', 'monte-carlo', 'alsace', 'greece', 'livigno') and each part
of the app ('dailies', 'tt', 'leagues', 'h2h', 'cups'); for_rally() names a rally's. A league's or a cup's banner (the
one its admins put on the website) is fetched by its address (fetch): its key is then good for card() and thumb() too.
"""
import io
import json
import os
import re
import threading
import urllib.request
from collections import OrderedDict

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:          # (an app built without Pillow: flat cards)
    Image = None

from .few import Few  # noqa: E402

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'photos')
SERIES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'series')   # the ranked series' logos (series/README.md)


def art_key(series):
    """The picture key of a series: a World Rally Series session's (wrs101a) is the series' own, 'wrs'."""
    s = str(series or '')
    return 'wrs' if len(s) == 7 and s.startswith('wrs') and s[3:6].isdigit() else s
RED = (227, 6, 19)
_meta = None
_raw = {}
_cache = OrderedDict()         # (Tk, key, w, h, active, road id) -> PhotoImage, the last few kept
KEEP = 32


def meta():
    """photos/photos.json: {key: {file, title, author, licence, url, focus: [x, y]}} (focus: the point kept in view, 0..1)."""
    global _meta
    if _meta is None:
        try:
            with open(os.path.join(DIR, 'photos.json'), encoding='utf-8') as f:
                _meta = json.load(f)
        except (OSError, ValueError):
            _meta = {}
    return _meta


def for_rally(rally):
    """A rally's photo key ('Monte Carlo' -> 'monte-carlo'), or None for one without a photo. An event across several
    places ('Sweden · Alsace · Greece', the server's PLACES_SEP): the first place's (the preseason's had none, 21 Dec 2026)."""
    first = str(rally or '').split(' · ')[0]
    key = re.sub('[’‘`´]', "'", first).strip().lower().replace(' ', '-')
    key = RALLY_ALIAS.get(key, key)
    return key if key in meta() else None


def for_stage(stage, rally=None):
    """A stage's photo key: its own when it has one (a community stage's, by its id: STAGE_PHOTOS), else its rally's.
    stage: a daily's, a time trial's or an event's stage (its stageId and rally), or a stage id (rally: its rally)."""
    if isinstance(stage, dict):
        stage, rally = stage.get('stageId'), stage.get('rally') or rally
    own = next((key for start, key in STAGE_PHOTOS if str(stage or '').startswith(start)), None)
    return own if own in meta() else for_rally(rally)


# (a rally whose photo has another key: Sweden's are numbered, sweden-2 to -5; sweden-3 leads ig_careerpages'. Until
# 21 Dec 2026 every Sweden event's card had none)
# (the community stages' places, 22 Dec 2026: an event on them had no picture; a place with several sets: one of them)
RALLY_ALIAS = {'sweden': 'sweden-3', 'finland': 'balti-ouninpohja', 'world:-finland': 'balti-ouninpohja',
               'world:-portugal': 'balti-fafe', 'poland': 'acrp-goworow', 'costa-brava': 'spain', 'costa-brava-rally': 'spain',
               'thiérache': 'thierache', "côte-d'opale": 'neyte-rallye-du-touquet', 'rallye-du-touquet': 'seby31-crequy',
               'polska': 'community', 'czechia': 'community', 'chile': 'community',                    # (Sando's BioBio: no photo of it yet, the community's own)
               'janvi-stages': 'janvi-demo', 'janvi': 'janvi-demo', 'contour-stages': 'contour-panuco',
               'portugal---pec-de-fafe': 'pf-fafe', 'giraglia-2006': 'vbrdjgreg-giraglia'}
# the community stages' own photos: (how their stage ids start, the photo), the first that fits
STAGE_PHOTOS = (('RSFafeFade', 'balti-fafe'), ('RSOuninpohjaFade', 'balti-ouninpohja'), ('RsgLaukaa', 'lari-laukaa'),
                ('AcrXsVt99', 'acrp-goworow'), ('AcrXsVp53', 'acrp-spalona'), ('AcrXsYf39', 'acrp-spalona-1983'),
                ('AcrXsLf27', 'acrp-goworow-gravel'), ('AcrXsSx31', 'acrp-goworow-snow'), ('AcrXsZr31', 'acrp-jaszkowa'),
                ('AcrXsRx73', 'acrp-czarna-gora'),
                ('Semetin', 'community'),                 # (Albert Palahí's: none of its own yet)
                # (generaljudas' Contour stages, 25 Dec 2026)
                ('ContourLidar83d59aac2cc7', 'contour-el-habal'), ('ContourLidar50fc9107d53d', 'contour-panuco'),
                ('ContourLidar7d9337491888', 'contour-kuri-bush'), ('ContourLidarebbcea16b100', 'contour-free-draw-hairpin'), ('AcrMgGiraglia', 'vbrdjgreg-giraglia'),
                ('AcrXsLB00', 'community'), ('AcrXsOL01', 'community'), ('AcrXsPlDobka', 'community'),   # (SKNN's Olecko, old and new: no picture of its own yet, as its card)
                # (Neyte's pack: the new versions first, their ids start as the old ones')
                ('FrencqWidehemV2', 'neyte-rallye-du-touquet'), ('CamiersLongvilliersSisteron', 'neyte-camiers-longvilliers-2'),
                ('BernieullesRollezV2', 'neyte-bernieulles-rollez-2'), ('VerlincthunHalinghen', 'neyte-verlincthun-halinghen'),
                ('VerchocqErgny', 'neyte-verchocq-ergny'), ('LebiezCrequy', 'neyte-rallye-du-touquet'),
                ('BimontEmbry', 'neyte-rallye-du-touquet'), ('AixEnIssartSempy', 'neyte-rallye-du-touquet'),   # (the three: none of their own yet)
                ('FrencqWidehem', 'neyte-frencq-widehem'), ('CamiersLongvilliers', 'neyte-camiers-longvilliers'),
                ('BernieullesRollez', 'neyte-bernieulles-rollez'), ('Crequy', 'seby31-crequy'),
                ('Fafe', 'janvi-demo'), ('Bassacutena', 'janvi-demo'), ('Bessenay', 'janvi-demo'), ('Ouninpohja', 'janvi-demo'),
                ('AcrXsThi04', 'thierache'), ('AcrXsThi', 'chemin-erables'), ('AcrXsLn', 'london'), ('AcrXsPtFafe', 'pf-fafe'),
                ('AcrXsPt', 'portugal'), ('SandoChl', 'community'),
                ('WrcgTossa', 'spain'), ('WrcgEs', 'spain'), ('WrcgFr', 'corsica'), ('WrcgGr', 'greece'), ('WrcgIt', 'italy'),
                ('WrcgKe', 'kenya'), ('WrcgMx', 'mexico'), ('WrcgDe', 'germany'), ('WrcgPt', 'portugal'), ('WrcgSe', 'livigno'))


def credits():
    """[(what, title, author, licence, url)] of every photo, for the About panel."""
    return [(k, m.get('title', ''), m.get('author', ''), m.get('licence', ''), m.get('url', '')) for k, m in sorted(meta().items())]


def has(key):
    """Is there a picture for this key (a photo of the app's, a ranked series' tile 'series:<key>', or a banner fetched
    already)?"""
    if key and key.startswith('series:'):
        return os.path.exists(os.path.join(SERIES_DIR, art_key(key[7:]) + '.png'))
    return bool(key) and (key in meta() or bool(_raw.get(key)))


def logo(widget, series, w, h):
    """A ranked series' logo alone (series/<key>-logo.png, its transparency kept), fitted in w x h, as a Tk image (kept
    here), or None."""
    if Image is None or not series or w < 2 or h < 2:
        return None
    ck = (id(widget.tk), 'logo', series, w, h)
    if ck not in _cache:
        try:
            src = Image.open(os.path.join(SERIES_DIR, art_key(series) + '-logo.png')).convert('RGBA')
        except (OSError, ValueError):
            return None
        k = min(w / src.width, h / src.height)
        _cache[ck] = ImageTk.PhotoImage(src.resize((max(1, round(src.width * k)), max(1, round(src.height * k))), Image.LANCZOS),
                                        master=widget)
        while len(_cache) > KEEP:
            _cache.popitem(last=False)
    return _cache[ck]


_busy = set()


def fetch(url, then=None):
    """A league's or a cup's banner from the website (its full address): its key once it is here, else None while it
    downloads (in a thread; then() called after, from that thread) or if it can't be had. Asked for once."""
    if not url or Image is None:
        return None
    key = 'url:' + url
    if _raw.get(key):
        return key
    if key in _raw or key in _busy:              # (failed, or on its way)
        return None
    _busy.add(key)

    def go():
        from . import USER_AGENT
        try:
            req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=10) as r:
                _raw[key] = Image.open(io.BytesIO(r.read())).convert('RGB')
        except Exception:                        # (any trouble: the rally's photo stays)
            _raw[key] = None
        finally:
            _busy.discard(key)
        if _raw.get(key) and then is not None:
            then()
    _few.put(go)                                 # (four at a time: few.py)
    return None


_few = Few(4)


def thumb(widget, key, w, h):
    """A picture as it is, cut to w x h around its middle (a cup's banner beside its name), as a Tk image (kept here),
    or None."""
    src = _photo(key) if Image is not None and key else None
    if src is None or w < 2 or h < 2:
        return None
    ck = (id(widget.tk), 'thumb', key, w, h)
    if ck not in _cache:
        k = max(w / src.width, h / src.height)
        img = src.resize((max(w, round(src.width * k)), max(h, round(src.height * k))), Image.LANCZOS, reducing_gap=2.0)
        left, top = (img.width - w) // 2, (img.height - h) // 2
        _cache[ck] = ImageTk.PhotoImage(img.crop((left, top, left + w, top + h)), master=widget)
        while len(_cache) > KEEP:
            _cache.popitem(last=False)
    return _cache[ck]


def _photo(key):
    if key.startswith('url:'):                   # (a banner: only once fetch() has it)
        return _raw.get(key)
    if key.startswith('file:'):                  # (a picture the app made: the school's, ig_practice.school_art)
        if key not in _raw:
            try:
                _raw[key] = Image.open(key[5:]).convert('RGB')
            except (OSError, ValueError):
                _raw[key] = None
        return _raw[key]
    if key.startswith('series:'):                # (a ranked series' tile)
        if key not in _raw:
            try:
                _raw[key] = Image.open(os.path.join(SERIES_DIR, art_key(key[7:]) + '.png')).convert('RGB')
            except (OSError, ValueError):
                _raw[key] = None
        return _raw[key]
    if key not in _raw:
        m = meta().get(key) or {}
        try:
            _raw[key] = Image.open(os.path.join(DIR, m['file'])).convert('RGB')
        except (KeyError, OSError, ValueError):
            _raw[key] = None
    return _raw[key]


def compose(key, w, h, active=False, road=None, fit=None):
    """The card's picture (a PIL image w x h): the photo cut to its size around its focus, darker at the bottom and a
    little at the top, washed red from the left when active, the road (canvas points from fit) drawn on it faintly."""
    src = _photo(key) if Image is not None else None
    if src is None or w < 2 or h < 2:
        return None
    fx, fy = (meta().get(key) or {}).get('focus') or (0.5, 0.5)
    k = max(w / src.width, h / src.height)
    sw, sh = max(w, round(src.width * k)), max(h, round(src.height * k))
    img = src.resize((sw, sh), Image.LANCZOS)
    left = min(max(0, round(fx * sw - w / 2)), sw - w)
    top = min(max(0, round(fy * sh - h / 2)), sh - h)
    img = img.crop((left, top, left + w, top + h)).convert('RGBA')
    shade = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(shade)
    for y in range(h):                             # the fades: dark at the bottom (the words), a little at the top (chips)
        t = y / max(1, h - 1)
        a = 70 + 170 * max(0.0, (t - 0.35) / 0.65) ** 1.4 if t > 0.35 else 70 * (1 - t / 0.35) * 0.9 + 40
        d.line([(0, y), (w, y)], fill=(8, 8, 10, int(min(235, a))))
    img = Image.alpha_composite(img, shade)
    if active:                                     # the card on screen: red from the left
        wash = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(wash)
        for x in range(w):
            t = x / max(1, w - 1)
            if t < 0.75:
                d.line([(x, 0), (x, h)], fill=RED + (int(200 * (1 - t / 0.75) ** 1.3),))
        img = Image.alpha_composite(img, wash)
    if road and len(road) >= 4:                    # the stage's road, faint
        over = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(over).line([(road[i], road[i + 1]) for i in range(0, len(road) - 1, 2)], fill=(255, 255, 255, 70),
                                  width=max(2, round(h / 110)), joint='curve')
        img = Image.alpha_composite(img, over)
    return img.convert('RGB')


def card(widget, key, w, h, active=False, road=None):
    """compose() as a Tk image, made once for each size (the last few kept: the cards are drawn again as the window
    changes)."""
    if Image is None or not key:
        return None
    ck = (id(widget.tk), key, w, h, bool(active), len(road or ()), tuple(road[:4]) if road else None)   # (its Tk's)
    if ck in _cache:
        _cache.move_to_end(ck)
        return _cache[ck]
    img = compose(key, w, h, active, road)
    tk_img = ImageTk.PhotoImage(img, master=widget) if img is not None else None
    _cache[ck] = tk_img
    while len(_cache) > KEEP:
        _cache.popitem(last=False)
    return tk_img
