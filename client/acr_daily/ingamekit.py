"""The building blocks of ACR DAILY's pages in the game (ingameapp.py; drawn by mod/ACRDailyGhosts/Scripts/appui.lua).

A page is a tree of nodes, plain dicts the mod draws with the game's own widgets:

    col(*children, gap=)       a column           row(*children, gap=)    a row
    stack(*children)           layered, first at the back
    box(child, bg=, a=, r=, ol=, olw=, p=, al=, va=)   a panel: fill colour (hex, '-' none), alpha, corner radius,
                               outline colour / width, padding [l, t, r, b]; al / va: how its child sits
    txt(s, sz, f, fg, wrap=, j=, sp=, sh=)   words: size, face (light regular medium semi bold), colour, wrap,
                               justify (0 left 1 centre 2 right), letter spacing (1/1000 em), shadow
    img(path, w, h)            a picture file (PNG/JPG), fitted in w x h
    sp(w, h)                   empty room (fill=1: takes what's left in its row / column)
    size(child, w=, h=, minw=, minh=, maxw=)   a fixed / least / most size around a child
    btn(id, s) / btn(id, c=child)   a button (bg, hov: its colour under the mouse; fg, hfg: its words' colours)
    primary(id, s), quiet(id, s), link(id, s)   the app's buttons: solid white / hairline / words only
    edit(id, s, hint, w=)      a box to type in; what's typed comes back to the page's text() when Enter is pressed
                               or the box is left
    scroll(*children, id=)     a list that scrolls (the mouse wheel); the mod keeps where it was scrolled to

Every node takes its place in its parent: fill (a share of what's left), al (l c r f), va (t c b f), pad [l, t, r, b].

A page module (ig_<tab>.py) has:

    page(ig) -> node                the tab's body (under the header; the mod scrolls it)
    click(ig, action, arg)          a button whose id is '<tab>.<action>[:<arg>]' (tab_id() makes them)
    text(ig, field, words)          (optional) an edit node with id '<tab>.<field>' was typed in
    opened(ig)                      (optional) the tab opened in the game: fetch its data, as the window's tab does

ig (ingameapp.InGameApp) gives the app (ig.app), a dict per tab for the page's own state (ig.mem(tab)), ig.ask(title,
lines, go_label, fn) / ig.say(title, lines) for a question / a note over the page, and ig.window(tab) for what stays in
the app's window (picking a file). The app's own questions (messagebox.askyesno, simpledialog.askstring...) asked while
a click is done are put in the game by ig itself: call the app's methods as its window does.

Words: short and plain, the app's own where it has them (its _() strings), no explaining.
"""
import os

from . import photos, settings
from .i18n import _, n_
from .judge import fmt_ms  # noqa: F401  (the pages' times)

try:
    from PIL import Image
except ImportError:                     # (an app built without Pillow: no pictures in the game)
    Image = None

PICS_DIR = os.path.join('hud', 'app')   # (in settings.DIR) the pictures cut for the game's pages
PAGE_W = 1840                           # a page's width in the game's units (1080 tall)

# the look: the app's colours (app.py), in the game's font (Rajdhani)
BG, PANEL, PANEL2, LINE, LINE2 = '0A0A0B', '141417', '1C1C21', '1F1F23', '2B2B31'
WHITE, SOFT, FG2, MUTED = 'F4F4F5', 'D4D4D8', 'A1A1AA', '85858E'
ACC, ACC_TEXT, GOOD, BAD, SLOW = 'E30613', 'FF4655', '30D158', 'FF453A', 'FF9F0A'
# each part's colour, as the app's tabs and the website (tabsui.TABS)
COLOUR = {'daily': WHITE, 'tt': 'BF5AF2', 'league': '5BA8FF', 'h2h': 'FF9F43', 'cup': 'FFD60A', 'event': 'FF7AC6',
          'community': '30D158', 'live': 'FF4655'}


# ---------------------------------------------------------------------- nodes
def _place(n, o):
    n.update({k: v for k, v in o.items() if v is not None})
    return n


def col(*c, **o):
    return _place(dict(t='col', c=[x for x in c if x]), o)


def row(*c, **o):
    return _place(dict(t='row', c=[x for x in c if x]), o)


def stack(*c, **o):
    return _place(dict(t='stack', c=[x for x in c if x]), o)


def box(c=None, **o):
    # (a pad on the panel's content is the panel's own padding: the mod places pads only in rows / columns, so it was
    # lost there and words sat on the panel's edge: the user, 21 Nov 2026)
    if isinstance(c, dict) and c.get('pad') is not None and o.get('p') is None:
        c = dict(c)
        o['p'] = c.pop('pad')
    return _place(dict(t='box', c=c), o)


def txt(s, sz=18, f='semi', fg=SOFT, **o):
    return _place(dict(t='txt', s='' if s is None else str(s), sz=sz, f=f, fg=fg), o)


def img(src, w, h, **o):
    return _place(dict(t='img', src=src, w=w, h=h), o) if src else _place(dict(t='sp', w=w, h=h), o)


def banner(stage_id, w, h, fallback=None, **o):
    """A banner w x h: the game's own picture of the stage (its stage picker's: appui.lua "ue:stage:"), cropped to fill
    it and darkened towards the bottom for words on it; the picture file `fallback` where the game has none (the user,
    21 Nov 2026: "use pictures which are already in-game"). No stage (hidden): the fallback alone."""
    if not stage_id:
        return img(fallback, w, h, **o)
    pic = _place(dict(t='img', src='ue:stage:%s' % stage_id, w=w, h=h, fill_crop=True), {})
    if fallback:
        pic['alt'] = fallback
    fade = shade_png(w, h)
    if fade:                            # (one smooth fade: three boxes made bands, a review, 22 Nov 2026)
        return stack(pic, img(fade, w, h), **o)
    shade = [box(None, bg='000000', a=0.12)] + [
        size(box(None, bg='000000', a=a), h=int(h * f), va='b', al='f') for f, a in ((0.6, 0.18), (0.4, 0.22), (0.22, 0.25))]
    return stack(pic, *shade, **o)


def shade_png(w, h):
    """A black fade w x h, clear at the top and dark at the bottom (as picture()'s), for words over the game's own
    pictures -> the PNG's path (made once), or None (no Pillow)."""
    if Image is None:
        return None
    out_dir = os.path.join(settings.DIR, PICS_DIR)
    out = os.path.join(out_dir, 'shade-%dx%d.png' % (w, h))
    if os.path.exists(out):
        return out
    try:
        alpha = Image.new('L', (1, h))
        for i in range(h):
            alpha.putpixel((0, i), round(235 * max(0.0, (i / h - 0.35) / 0.65) ** 1.4))
        im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        im.putalpha(alpha.resize((w, h)))
        os.makedirs(out_dir, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError):
        return None


def sp(w=None, h=None, **o):
    return _place(dict(t='sp', w=w, h=h), o)


def size(c, **o):
    return _place(dict(t='size', c=c), o)


def scroll(*c, **o):
    return _place(dict(t='scroll', c=[x for x in c if x]), o)


def rule(**o):
    """A hairline across."""
    return _place(dict(t='size', h=1, c=box(None, bg=LINE)), o)


def btn(id_, s=None, c=None, **o):
    n = dict(t='btn', id=id_)
    if c is not None:
        n['c'] = c
    else:
        n['s'] = s
    # (the wheel's / pad's focus is drawn in foc, else in hov: where hov is its own fill, a focus no one could see, as
    # the tab on screen or a choice that's on: red on a light one, grey on a dark one; a review, 22 Nov 2026)
    bg = o.get('bg') or '-'
    if o.get('foc') is None and (o.get('hov') or bg) == bg:
        o['foc'] = ACC if _light(bg) and bg != ACC else FOCUS
    return _place(n, o)


def _light(c):
    """A fill the eye takes for light (WHITE, a choice's green...), not the page's greys ('-': none)."""
    try:
        return c != '-' and max(int(c[i:i + 2], 16) for i in (0, 2, 4)) >= 0x80
    except (TypeError, ValueError):
        return False


def primary(id_, s, **o):
    """The page's main button (DRIVE, JOIN): solid white, red under the mouse."""
    return btn(id_, s, **dict(dict(bg=WHITE, hov=ACC, fg=BG, hfg=WHITE, sz=20, f='bold', sp=60, p=[28, 10, 28, 10], r=2),
                              **o))


def quiet(id_, s, **o):
    """A plain button: a hairline, white under the mouse."""
    return btn(id_, s, **dict(dict(bg='-', hov=WHITE, fg=SOFT, hfg=BG, sz=17, f='semi', sp=40, p=[20, 8, 20, 8], r=2,
                                   ol=LINE2), **o))


def link(id_, s, **o):
    """Words that act as a button: quiet until the mouse is on them."""
    return btn(id_, s, **dict(dict(bg='-', hov='-', fg=FG2, hfg=WHITE, sz=17, f='semi', p=[0, 2, 0, 2], cal='l'), **o))


def chip(s, fg=WHITE, bg=ACC, **o):
    return box(txt(s, 14, 'bold', fg, sp=60), **dict(dict(bg=bg, p=[8, 2, 8, 2], r=2), **o))


def kicker(s, fg=MUTED, **o):
    """A small spaced-out uppercase label (as the app's and the website's)."""
    return txt((s or '').upper(), 14, 'bold', fg, sp=120, **o)


def edit(id_, s='', hint='', **o):
    """A box to type in (one line; multi=True: several). Its words come back to the page's text() once typed."""
    return _place(dict(t='edit', id=id_, s=s or '', hint=hint or '', sz=o.pop('sz', 18)), o)


PICK_FOC = 'D4D4D8'                     # the tab on screen with the focus on it: a light grey, its letters are dark (dark on
#                                         FOCUS, unreadable: seen in the game, 22 Dec 2026)


def ems(s):
    """How wide words are in the game's font, in ems (its size): capitals and figures 0.68, small letters 0.63, a space or a
    thin sign 0.3, Japanese and Chinese 1 (measured in the game, 22 Dec 2026, a little over)."""
    return sum(1.0 if ord(c) >= 0x2E80 else 0.3 if c in " .,:;'|!()·-" else 0.68 if c.isupper() or c.isdigit() else 0.63 for c in s or '')


def fit(s, w, sz, least=None):
    """(words, size): s on one line of w: its size made smaller down to `least` (default 3/4 of sz), then cut with '…'. The
    mod can't clip words: a long car's name ran out of its box (the user, 22 Dec 2026)."""
    s = s or ''
    least = least or max(11, round(sz * 0.75))
    while sz > least and ems(s) * sz > w:
        sz -= 1
    if ems(s) * sz > w:
        while s and ems(s + '…') * sz > w:
            s = s[:-1]
        s = s.rstrip(' -') + '…'
    return s, sz


def tabs(prefix, items, on, count_bg=ACC, **o):
    """A row of sub-tabs (the app's COMPETITIONS: RALLIES / 1V1 / CUPS): items [(key, label)] or [(key, label, n)] (n:
    a count in a chip after it), on the key shown: white with dark letters, as the top line's tab (eremo33, 11 Dec
    2026: the dark grey one was hard to see, three levels deep above all; each level's own in white shows the path)."""
    out = []
    for key, label, *n in items:
        here = key == on
        out.append(btn('%s:%s' % (prefix, key), label, bg=WHITE if here else '-', hov=WHITE if here else PANEL2,
                       foc=PICK_FOC if here else FOCUS, fg=BG if here else FG2, hfg=BG if here else WHITE, sz=16, f='bold', sp=80,
                       p=[14, 6, 14, 6], pad=[0 if not out else 6, 0, 0, 0]))
        if n and n[0]:
            out.append(count_chip(n[0], bg=count_bg, pad=[4, 0, 0, 0]))
    return row(*out, **o)


def count_chip(n, bg=ACC, **o):
    """How many, in a small chip after a tab's label (INBOX, RALLIES: one look everywhere, 22 Nov 2026)."""
    return box(txt('%d' % n, 13, 'bold', WHITE), **dict(dict(bg=bg, p=[6, 0, 6, 0], r=2, va='c'), **o))


def empty(s, **o):
    """What a page says when it has nothing to show."""
    return txt(s, 20, 'medium', MUTED, wrap=True, **o)


def pick_list(tab, action, labels, on, w, h=340, sid=None):
    """A list to pick from, opened under a ‹ name › cycler by a click on the name (the user, 29 Nov 2026: "if you
    click on hyundai, there should be a scrollable list so you can pick quickly"): labels [str], the one at index `on`
    white; each a button '<tab>.<action>:p<index>'; past h it scrolls."""
    rows = []
    for i, label in enumerate(labels):
        here = i == on
        rows.append(btn(tab_id(tab, action, 'p%d' % i), label, bg=WHITE if here else '-', hov=PANEL2, foc=FOCUS,
                        fg=BG if here else SOFT, hfg=WHITE, sz=17, f='semi', p=[14, 7, 14, 7], cal='l', al='f'))
    body = scroll(col(*rows), id=sid or 'pick:%s.%s' % (tab, action), fill=1)
    return size(box(body, bg=PANEL, ol=LINE2, p=[4, 4, 4, 4], r=2), w=w, h=min(h, 12 + 46 * max(1, len(labels))))     # (a row is 46 high as the game draws it)


def tab_id(tab, action, arg=None):
    """A page's button id: '<tab>.<action>[:<arg>]' (ingameapp sends it to that page's click())."""
    return '%s.%s%s' % (tab, action, '' if arg is None else ':%s' % arg)


KINDS = {'col', 'row', 'stack', 'box', 'txt', 'img', 'sp', 'size', 'scroll', 'btn', 'edit'}
FACES = {'light', 'regular', 'medium', 'semi', 'bold'}


def check(n, path='page'):
    """A page's tree as the mod can draw it -> the faults found, [str] (tests: every page, every state). Plain JSON
    only, known node kinds, buttons and boxes to type in with ids, pictures as files."""
    import json
    out = []

    def walk(x, p):
        if x is None:
            return
        if not isinstance(x, dict) or x.get('t') not in KINDS:
            out.append('%s: not a node: %r' % (p, x if not isinstance(x, dict) else x.get('t')))
            return
        t = x['t']
        if t in ('btn', 'edit') and not (x.get('id') or (t == 'btn' and x.get('fid'))):
            out.append('%s: a %s without an id' % (p, t))         # (a list's row: no action, its fid)
        if t == 'txt' and x.get('f', 'semi') not in FACES:
            out.append('%s: face %r' % (p, x.get('f')))
        src = x.get('src')
        if t == 'img' and not (isinstance(src, str) and (os.path.isfile(src) or src.startswith('ue:'))):
            out.append('%s: picture not a file: %r' % (p, src))      # (ue:...: the game's own, appui.lua)
        if t == 'img' and x.get('alt') is not None and not os.path.isfile(str(x['alt'])):
            out.append('%s: fallback picture not a file: %r' % (p, x.get('alt')))
        for k in ('fg', 'bg', 'hov', 'hfg', 'ol', 'foc'):
            v = x.get(k)
            if v is not None and v != '-' and not (isinstance(v, str) and len(v) in (6, 8)
                                                   and all(ch in '0123456789abcdefABCDEF' for ch in v)):
                out.append('%s: colour %s=%r (hex without #)' % (p, k, v))
        kids = x.get('c')
        if isinstance(kids, list):
            for i, c in enumerate(kids):
                walk(c, '%s/%s[%d]' % (p, t, i))
        elif kids is not None:
            walk(kids, '%s/%s' % (p, t))
    walk(n, path)
    try:
        json.dumps(n, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        out.append('%s: not plain JSON: %s' % (path, e))
    return out


# ---------------------------------------------------------------------- pictures, cut for the game
def picture(key, w, h, fade=True):
    """One of the app's photos (photos.py: a rally's, a part's, a league's banner fetched already) cut to w x h (its
    focus point kept), darkened towards its bottom for the words on it -> the PNG's path (made once), or None."""
    if Image is None or not key:
        return None
    import hashlib
    m = photos.meta().get(key)
    # (the file's name: a photo's key as it is; a series' or a fetched banner's ('url:...': GitHub's all start alike)
    # by a hash of the whole key)
    name = key if m else 'k-' + hashlib.md5(key.encode('utf-8')).hexdigest()[:16]
    if m and m.get('file'):                      # (and its file's size: a photo drawn anew in an update is cut anew, not the
        try:                                     # old cut shown for good: CAREER's tile, seen in the game 17 Dec 2026)
            name += '.%x' % os.path.getsize(os.path.join(photos.DIR, m['file']))
        except OSError:
            pass
    out_dir = os.path.join(settings.DIR, PICS_DIR)
    out = os.path.join(out_dir, '%s-%dx%d%s.png' % (name, w, h, '-f' if fade else ''))
    if os.path.exists(out):
        return out
    try:
        src = photos._photo(key)                 # (photos.py's own: a photo, a series' tile, a banner fetched already)
    except Exception:
        src = None
    if src is None:
        return None
    try:
        im = src.convert('RGB')
        fx, fy = ((m or {}).get('focus') or [0.5, 0.5])[:2]
        sw, sh = im.size
        k = max(w / sw, h / sh)
        im = im.resize((max(w, round(sw * k)), max(h, round(sh * k))), Image.LANCZOS)
        sw, sh = im.size
        x = min(max(0, round(fx * sw - w / 2)), sw - w)
        y = min(max(0, round(fy * sh - h / 2)), sh - h)
        im = im.crop((x, y, x + w, y + h))
        if fade:
            shade = Image.new('L', (1, h))
            for i in range(h):
                a = max(0.0, (i / h - 0.35) / 0.65)
                shade.putpixel((0, i), round(235 * a ** 1.4))
            dark = Image.new('RGB', (w, h), (10, 10, 11))
            im = Image.composite(dark, im, shade.resize((w, h)))
        os.makedirs(out_dir, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError, KeyError):
        return None


def png_of(path_or_none):
    """A picture file the game can load (PNG / JPG / BMP) or None: anything else (WEBP...) converted once."""
    p = path_or_none
    if not p or not os.path.exists(p):
        return None
    if p.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')) or Image is None:
        return p
    out = os.path.join(settings.DIR, PICS_DIR, 'conv-%x.png' % (hash(p) & 0xFFFFFFFF))
    if not os.path.exists(out):
        try:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            Image.open(p).convert('RGBA').save(out, 'PNG')
        except (OSError, ValueError):
            return None
    return out


# ---------------------------------------------------------------------- the app's words for a stage (app.py's own)
def stage_name(ch, short=False):
    from . import app as app_mod
    return app_mod.stage_name(ch, short)


def conditions(ch):
    from . import app as app_mod
    return app_mod.conditions(ch)


def set_by(ch):
    from . import app as app_mod
    return app_mod.set_by(ch)


def shown_name(e):
    from . import app as app_mod
    return app_mod.shown_name(e)


ROW_H = 36                              # a results row's height in the game's units (sheet())
FOCUS = '3A3A44'                        # a button the wheel / pad / keyboard is on, where its hover look wouldn't show


def line_row(line, me=False, fid=None, h=ROW_H):
    """A row of a results list: a button with no action, so the wheel's / pad's arrows (and the keyboard's) can step
    through a long list and its scroll follows (the user, 21 Nov 2026: "options to scroll through results"); mine
    stands out. fid: its name for the mod to keep the focus on it when the page is drawn again. h: its height, ROW_H
    (a list's rows as tall as sheet() counts them: a half row showed at its foot, 22 Nov 2026); None: as tall as its
    words."""
    b = btn(None, c=line, bg=PANEL if me else '-', hov=PANEL2, foc=FOCUS, fid=fid, p=[8, 3, 8, 3], r=2)
    return size(b, h=h) if h else b


def sheet(lines, rows, sid, pinned=None):
    """Result rows (line_row()s): all of them, in a list of their own that scrolls once there are more than `rows`;
    pinned (my own row, when it's further down) under it."""
    if len(lines) > rows:
        body = size(scroll(*lines, id=sid), h=rows * ROW_H)
    else:
        body = col(*lines)
    return col(body, pinned)


MOST_ROWS = 100                         # a board's rows in the game at first: four hundred on a page were most of what it cost there
WHOLE = set()                           # the boards (their sid) all of whose rows were asked for: 'whole:<sid>' (InGameApp.click)


def board(b, me, rows=12, title=None, sid='board'):
    """A timing sheet: its title, then every time in a list that scrolls (my own row pinned under it when I'm further
    down than it shows at first). b: the server's board ({'entries': [{name, steamId, totalMs}]}), None while
    loading. An entry's 'icon' (a picture's path) and 'note' (a few words) go before its time: SCHOOL DAILY's weather
    and time of day it was driven in (ig_practice._daily_card)."""
    title = title or _('Today\'s times')
    entries = [e for e in (b or {}).get('entries', []) if e.get('totalMs') is not None]
    if b is None:
        return col(kicker(title), txt(_('Loading…'), 17, 'medium', MUTED, pad=[0, 8, 0, 0]))
    if not entries:
        return col(kicker(title), txt(_('No times yet. Be the first.'), 17, 'medium', MUTED, pad=[0, 8, 0, 0]))
    # (n_: "1 DRIVERS" on a board of one, seen in the game 14 Dec 2026)
    head = row(kicker(title), sp(fill=1), kicker(n_('%d driver', '%d drivers', len(entries)) % len(entries)), pad=[0, 0, 0, 6])
    lines, pinned = [], None
    most = len(entries) if sid in WHOLE or len(entries) <= MOST_ROWS + 10 else MOST_ROWS
    for pos, e in enumerate(entries, 1):
        is_me = e.get('steamId') == me
        if pos > most and not is_me:
            continue
        fg = WHITE if is_me else SOFT
        extra = []
        if e.get('icon'):
            extra += [img(e['icon'], 24, 24, va='c'), sp(6)]
        if e.get('note'):
            extra += [size(txt(e['note'], 15, 'semi', MUTED, va='c'), w=56), sp(10)]
        line = row(size(txt('%d' % pos, 17, 'bold', ACC_TEXT if pos == 1 else MUTED, j=2), w=40),
                   sp(14),
                   txt(shown_name(e), 17, 'bold' if is_me else 'semi', fg, fill=1),
                   *extra,
                   txt(fmt_ms(e['totalMs']), 17, 'semi', fg, j=2), va='c')
        if pos <= most:
            lines.append(line_row(line, is_me, fid='%s:%d' % (sid, pos)))
        if is_me and pos > rows:
            pinned = line_row(line, True, fid='%s:me' % sid)
    if most < len(entries):
        lines.append(size(btn('whole:' + sid, c=row(txt(_('SHOW ALL') + '  (%d)' % len(entries), 16, 'semi', FG2, va='c'), va='c'), bg='-', hov=PANEL2,
                              foc=FOCUS, p=[8, 3, 8, 3], r=2), h=ROW_H))
    return col(head, sheet(lines, rows, sid, pinned))


def bar(frac, w, h=8, fg=COLOUR['community'], **o):
    """How far: a track, the done part over it (a box in a size node as wide as the fraction)."""
    f = min(1.0, max(0.0, float(frac or 0)))
    done = int(round(w * f))
    return stack(size(box(None, bg=LINE2), w=w, h=h), size(box(None, bg=fg), w=done, h=h, al='l', lv=True), **o)
