"""RANKED in the game (ingamekit.py says how a page is made), as the window's page (liverallyui.py): SERIES (my session
once I'm registered in one: who else is, then from the hour its stages and each stage's queue; then the series by their
next session, with the car to register with and REGISTER) and RESULTS (the sessions over, ALL / MINE, each opening its
report: the stages and their fastest, the podium, my result, the classification). Only in the builds that have RANKED
(liverally.ON: ingameapp.TABS). Registering, withdrawing, the car and DRIVE are the window's own methods."""
import os
import re
import time

from . import avatars, i18n, liverally, photos, settings, tmtext
from .api import paced
from .i18n import _, local, n_
from .ingamekit import (BAD, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, PICS_DIR, SLOW, SOFT, WHITE, box, btn, chip,
                        col, empty, img, kicker, link, primary, quiet, row, rule, size, sp, tab_id, tabs, txt)

TAB = 'live'
LIVE = liverally.COLOUR.lstrip('#')
STRIPE = '101013'                       # (app.py: every other row)
MEDAL = {'1': 'FFD60A', '2': 'D4D4D8', '3': 'FF9F0A'}
TONE = {'good': GOOD, 'bad': BAD, 'slow': SLOW, 'live': LIVE, 'muted': MUTED}
INFO_EVERY_S = 60                       # (liverallyui.py: the series again, while the page is open)
WATCH_POLL_S = 15                       # a session under way that WATCH LIVE lists (who is on which stage)
RESULTS_ROWS = 200                      # (all of them: the page scrolls, the wheel steps down it)
SHOWN_ROWS = 200
CARS_A_ROW = 3


# ---------------------------------------------------------------------- what the page has to hand
def _key_arg(key):
    return '%s|%d' % (key[0], int(key[1]))


def _key_of(arg):
    s, _sep, t = (arg or '').partition('|')
    try:
        return s, int(t)
    except ValueError:
        return None


def _mem(ig):
    m = ig.mem(TAB)
    m.setdefault('tab', 'series')        # 'series' / 'results'
    m.setdefault('report', None)         # a report open: its (series, starts)
    m.setdefault('mine', False)          # RESULTS: only mine
    m.setdefault('cars', None)           # the series whose cars are listed to pick from
    m.setdefault('q', None)              # my session's queue shown: 0.. (None: as it goes)
    m.setdefault('mode', 'ranked')       # MULTIPLAYER's tab: 'ranked' / 'custom' (ig_custom.py) / 'codriver' (ig_casual.py)
    m.setdefault('cu', None)             # CUSTOM: an event open, its (series, starts)
    return m


def _watched_keys(a, m):
    """The sessions this page keeps fresh: mine (a CUSTOM crew's co-driver's too), a report open, a CUSTOM event open."""
    from . import ig_custom
    return {a._lr_registered(), m['report'], m.get('cu'), ig_custom.mine_now(a)} - {None}


def opened(ig):
    a = ig.app
    a._lr_ready()
    a.refresh_live_rallies()
    m = _mem(ig)
    from . import ig_custom
    ig_custom.refresh(a, force=True)
    cs = getattr(a, 'casual', None)               # (CODRIVER's casual lobbies: ig_casual.py)
    if cs is not None and m['mode'] == 'codriver':
        cs.refresh(force=True)
    for key in _watched_keys(a, m):
        a._lr_poll(key)


def _keep_fresh(ig, a, m):
    """While the page is on screen in the game, the data looked at again as the window's page does (_lr_tick does it only
    while the window's page is open): the series every INFO_EVERY_S, my session and a report open at their pollS."""
    if not getattr(ig, 'shown', False):
        return
    now = time.monotonic()
    at = a._lr_at
    if now - at.get('info', -1e9) >= paced(a, '/api/liverallies', INFO_EVERY_S):
        a.refresh_live_rallies()
    for key in _watched_keys(a, m):
        if now - at.get(key, -1e9) >= liverally.session_every(a, key):
            a._lr_poll(key)
    if m['tab'] == 'series' and not m['report']:      # (WATCH LIVE: the sessions under way, their stages and queues)
        for key in set(running_keys(a.lr_info)) - {a._lr_registered()}:
            if now - at.get(key, -1e9) >= liverally.session_every(a, key, WATCH_POLL_S):
                a._lr_poll(key)


_flags = {}                             # code -> (its PNG or None, when looked)


def flag_png(code):
    """A country's flag as a local PNG, made once (avatars.py fetches it, in a thread, the first time it is asked for:
    0.2 has no window that fetched it before, and no flag showed in the game, 22 Nov 2026). -> its path or None while
    it comes (the page then says the code). None set: the "?" flag."""
    code = str(code or '').lower() or avatars.NO_FLAG
    if code != avatars.NO_FLAG and (len(code) != 2 or not code.isalpha()):
        return None
    got = _flags.get(code)
    if got and (got[0] or time.monotonic() - got[1] < 5):
        return got[0]
    out = os.path.join(settings.DIR, PICS_DIR, 'flag-%s.png' % code)
    path = out if os.path.exists(out) else None
    if path is None:
        raw = avatars.no_flag() if code == avatars.NO_FLAG else avatars._raw_of(avatars.FLAG_URL % code)
        if raw:
            try:
                os.makedirs(os.path.dirname(out), exist_ok=True)
                raw.convert('RGBA').resize((54, 36)).save(out + '.tmp', 'PNG')
                os.replace(out + '.tmp', out)
                path = out
            except (OSError, ValueError, AttributeError):
                path = None
    _flags[code] = (path, time.monotonic())
    return path


def is_custom(series):
    """A CUSTOM event's session (server src/liverallies.js: 'cu<id>')."""
    s = str(series or '')
    return s.startswith('cu') and s[2:].isdigit()


def _hex(c, default):
    c = str(c or '').lstrip('#')
    return c if len(c) == 6 and all(ch in '0123456789abcdefABCDEF' for ch in c) else default


def driver(d, fg=SOFT, bold=False, sz=17, w=None):
    """A driver as the lists show one: their flag (or country code), [TAG] and name. With w: in a column w wide, the
    name cut to what is left of it."""
    d = d or {}
    code = d.get('country')
    f = flag_png(code)
    mark = img(f, 27, 18, va='c', pad=[0, 0, 8, 0]) if f else (
        txt(str(code).upper(), 13, 'bold', MUTED, va='c', pad=[0, 0, 8, 0]) if code else None)
    tag = tmtext.plain(tmtext.tag_of(d))
    team = txt(tag, sz - 1, 'bold', _hex((d.get('team') or {}).get('color'), FG2), va='c', pad=[0, 0, 6, 0]) if tag else None
    name = d.get('name') or '?'
    if w:
        left = w - (35 if mark else 0) - (_width(tag, sz - 1, 'bold') + 6 if tag else 0)
        name = fit(name, max(40, left), sz, 'bold' if bold else 'semi')
    return row(mark, team, txt(name, sz, 'bold' if bold else 'semi', fg, va='c'))


def _em(c):
    """About how wide a letter is in the game's font (Rajdhani), in em: on the wide side, so what's said to fit fits."""
    if '⺀' <= c <= '鿿' or '＀' <= c <= '￯' or '　' <= c <= '〿' or '가' <= c <= '힯':
        return 1.0                               # (Japanese, Chinese, Korean)
    if c in ' .,:;·\'!|il1jtfrI()[]':
        return 0.3
    if c in 'mwMW@%#&':
        return 0.8
    if c.isupper() or c.isdigit():
        return 0.58
    return 0.48


def _k(f):
    # (the game draws a size larger than its number: both names of #157, ~325 by the letters' widths, ran just over
    # their 380)
    return 1.25 * (1.06 if f == 'bold' else 1.0)


def _width(s, sz=17, f='semi'):
    """About how wide s is drawn at size sz (the game's units, on the wide side)."""
    return sz * _k(f) * sum(_em(c) for c in str(s or ''))


def fit(s, w, sz=17, f='semi'):
    """s cut to what fits w (the game's units) at size sz, ending in '…' when cut. The mod's words don't stop at their
    box, so a long event name ran over the next column (#157, strandedcomrade, 19 Dec 2026)."""
    s = '' if s is None else str(s)
    room = w / (sz * _k(f))
    if sum(_em(c) for c in s) <= room:
        return s
    out, used = '', _em('…')
    for c in s:
        if used + _em(c) > room:
            break
        out, used = out + c, used + _em(c)
    return out.rstrip(' ·,-') + '…'


def places(s, w, sz=17, f='semi'):
    """A list of places ("Alsace · Costa Brava · London") as it fits w: whole, or the first and how many more ("Alsace
    +5"), or that cut (#157)."""
    s = '' if s is None else str(s)
    if fit(s, w, sz, f) == s:
        return s
    parts = [p.strip() for p in s.split('·') if p.strip()]
    if len(parts) < 2:
        return fit(s, w, sz, f)
    more = '  +%d' % (len(parts) - 1)
    return fit(parts[0], w - 1.25 * sz * sum(_em(c) for c in more), sz, f) + more


def stage_note(s, w, sz=13, f='medium'):
    """A stage time's note ("P10  +5 s jump") as fits w beside the time: whole, or the place and the seconds ("P10  +5"),
    or the place, or nothing."""
    s = '' if s is None else str(s)
    if not s or _width(s, sz, f) <= w:
        return s
    parts = s.split('  ', 1)
    secs = re.search(r'\+\d+', s)
    two = len(parts) > 1 and secs and secs.start() >= len(parts[0])
    for short in (parts[0] + '  ' + secs.group(0) if two else None, parts[0] if len(parts) > 1 or not secs else None,
                  secs.group(0) if secs else None):
        if short and _width(short, sz, f) <= w:
            return short
    return ''


def cell(s, w, sz=17, f='semi', fg=SOFT, j=0, **o):
    """Words in a column w wide: cut to fit it (fit), and the box clips anything still over its edge."""
    if w:
        return size(txt(fit(s, w, sz, f), sz, f, fg, j=j), w=w, clip=True, **o)
    return size(txt(s, sz, f, fg, j=j), w=w, **o)


def place_cell(s, w, sz=17, f='semi', fg=SOFT, **o):
    """An event's places in a column w wide (places)."""
    return size(txt(places(s, w, sz, f), sz, f, fg), w=w, clip=True, **o)


def head_cell(s, w, j=0, **o):
    return size(kicker(s, j=j), w=w, **o) if w else kicker(s, j=j, fill=1, **o)


def heading(s, right=None):
    return col(row(kicker(s), sp(fill=1), kicker(right, fg=LIVE) if right else None), rule(pad=[0, 6, 0, 0]),
               pad=[0, 28, 0, 10])


def line_bg(i, mine):
    return PANEL2 if mine else (PANEL if i % 2 else STRIPE)


def logo(series, w, h, tile=False):
    """A series' logo (series/<key>-logo.png) or its tile (series/<key>.png), fitted in w x h, or None."""
    p = os.path.join(photos.SERIES_DIR, photos.art_key(series) + ('.png' if tile else '-logo.png')) if series else None
    return img(p, w, h, va='c') if p and os.path.isfile(p) else None


def hairline_chip(s, fg):
    return box(txt(s, 14, 'bold', fg, sp=60), bg='-', ol=fg, olw=1, p=[8, 2, 8, 2], r=2, va='c')


# ---------------------------------------------------------------------- the page
def page(ig):
    a = ig.app
    a._lr_ready()
    m = _mem(ig)
    _keep_fresh(ig, a, m)
    info = a.lr_info
    tab = m['tab']
    n = len((info or {}).get('recent') or [])
    # MULTIPLAYER: RANKED (the official sessions) and CUSTOM (the players' own: ig_custom.py), the user, 4 Dec 2026: "Mark
    # the tile RANKED into MULTIPLAYER. In multiplayer have two tabs, one is ranked and one is custom."
    # (11 Dec 2026, the user: CODRIVER's casual lobbies "moves to a page in multiplayer (next to ranked, custom events)":
    # ig_casual.py, up to four in a lobby)
    # (17 Dec 2026: PARTY, people taking turns on this PC: ig_party.py)
    custom = m['mode'] in ('custom', 'codriver', 'party')
    top = row(txt(_('MULTIPLAYER'), 34, 'bold', WHITE, va='c'), sp(28),
              tabs(tab_id(TAB, 'mode'), [('ranked', _('RANKED')), ('custom', _('CUSTOM')), ('codriver', _('CODRIVER')), ('party', _('PARTY'))],
                   m['mode'], va='c'),
              sp(28),
              None if custom else hairline_chip(_('NOT RATED YET'), LIVE),
              None if custom else sp(28),
              None if custom else tabs(tab_id(TAB, 'page'), [('series', _('SERIES')),
                                                             ('results', '%s  %d' % (_('RESULTS'), n) if n else _('RESULTS'))],
                                       None if m['report'] else tab, va='c'),
              pad=[0, 0, 0, 14])
    if m['report']:
        return col(top, report(ig, m['report']))
    if m['mode'] == 'codriver':
        from . import ig_casual
        return col(top, ig_casual.page(ig))
    if m['mode'] == 'party':
        from . import ig_party
        return col(top, ig_party.page(ig))
    if custom:
        from . import ig_custom
        return col(top, ig_custom.page(ig, m))
    if info is None or not info.get('on'):
        msg = a.lr_msg or (_('Loading…') if info is None else _('No ranked rallies on this server yet.'))
        return col(top, empty(msg, pad=[0, 10, 0, 0]))
    if tab == 'results':
        return col(top, results_list(ig, info))
    return col(top, series_page(ig, info))


# ---- SERIES
def series_page(ig, info):
    a = ig.app
    now = a.lr_clock.now_ms()
    out = [txt(_('A rally every hour, four series in turn. Register in the 30 minutes before; stages and weather are drawn on the hour.'), 17, 'medium', FG2, wrap=True)]
    specials = info.get('specials') or []
    shown = set(liverally.wrs_shown(info, [x['key'] for x in specials]))
    for spc in specials:                              # a special event: its own card, first
        if spc['key'] not in shown:                   # (a World Rally Series round: its next session's card only)
            continue
        out.append(wrs_card(ig, spc, now) if spc.get('wrs') else special_card(ig, spc, now))
    mine = a._lr_registered()
    if mine and not is_custom(mine[0]):               # (a CUSTOM event's: on CUSTOM)
        out.append(session(ig, mine, now))
    live = watch_part(ig, info, now)
    if live:
        out.append(live)
    out.append(heading(_('SERIES')))
    for s in info.get('series') or []:
        if not s.get('special'):
            out.append(series_row(ig, s, info, now))
    r = liverally.rules_of(info)
    out.append(heading(_('HOW IT WORKS')))
    # (four short lines, not a paragraph to read in the game, 22 Nov 2026)
    how = (_('Every hour, one car at a time.'), _('On your turn you have %d s to start.') % r['turnS'],
           _('Jump start: the time early is added.'), _('Restart, retiring or changed settings: DNF.'))
    for i, line in enumerate(how):
        out.append(txt(line, 17, 'medium', SOFT if i == 0 else MUTED, wrap=True, pad=[0, 0 if i == 0 else 4, 0, 0]))
    out.append(sp(h=10))
    return col(*out)


def signing(a, key):
    """A REGISTER on its way to the server: its button is off meanwhile (liverallyui.lr_signup)."""
    return key in (getattr(a, '_lr_signing', None) or ())


NEXT_W, ACT_W = 320, 260               # the series rows' right-hand columns: as wide on every row (the times aligned)


def series_row(ig, s, info, now):
    a = ig.app
    m = _mem(ig)
    nxt = liverally.next_session(info, s['key'], now)
    key = (s['key'], nxt['starts']) if nxt else None
    mine = bool(nxt and nxt.get('signedUp'))
    cars = [c['name'] for c in s.get('cars') or []]
    title = row(box(txt(s.get('carClass') or '', 15, 'bold', BG, sp=40), bg=WHITE, p=[8, 1, 8, 1], va='c'),
                txt((s.get('name') or '').upper(), 28, 'bold', WHITE, va='c', pad=[12, 0, 0, 0]))
    car_line = None
    if mine:
        car = nxt.get('car') or ((a.lr_data.get(key) or {}).get('me') or {}).get('car') or a._lr_car(s['key']) or ''
        car_line = txt(_('Registered with the %s') % car, 16, 'bold', GOOD)
    elif nxt and nxt['phase'] in ('signup', 'upcoming') and cars:
        car = a._lr_car(s['key']) or ''
        car_line = row(kicker(_('CAR'), va='c', pad=[0, 0, 10, 0]),
                       btn(tab_id(TAB, 'cars', s['key']), car + '   ›', bg=BG, hov=PANEL2, fg=WHITE, hfg=WHITE, sz=16,
                           f='semi', p=[12, 4, 12, 4], r=2, ol=LINE2))
    mid = col(title,
              txt('  ·  '.join(cars), 16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]),
              txt(_('This week  %s   ·   next week  %s') % (s.get('rally') or '', s.get('nextRally') or ''), 16, 'medium',
                  SOFT, wrap=True, pad=[0, 2, 0, 0]),
              car_line and size(car_line, pad=[0, 10, 0, 0]),
              fill=1, va='c', pad=[20, 14, 20, 14])
    when = col(kicker(_('NEXT SESSION'), j=2),
               txt(liverally.hm(nxt['starts']) if nxt else '–', 40, 'bold', WHITE, j=2),
               txt(liverally.row_line(nxt, now), 15, 'medium', FG2, j=2, wrap=True) if nxt else None,
               va='c')
    if not nxt:
        act = None
    elif mine:
        act = hairline_chip(_('REGISTERED'), GOOD)
    elif nxt['phase'] == 'signup' and signing(a, key):
        act = hairline_chip(_('PLEASE WAIT…'), MUTED)
    elif nxt['phase'] == 'signup':
        act = primary(tab_id(TAB, 'register', _key_arg(key)), _('REGISTER  ›'))
    elif nxt['phase'] == 'upcoming':
        act = hairline_chip(_('OPENS %s') % liverally.hm(nxt['signupOpens']), MUTED)
    else:
        act = hairline_chip(_('UNDER WAY'), MUTED)
    line = row(size(box(None, bg=LIVE if mine else LINE2), w=5),
               logo(s['key'], 224, 126, tile=True) and size(logo(s['key'], 224, 126, tile=True), pad=[14, 10, 0, 10], va='c'),
               mid,
               size(when, w=NEXT_W, va='c'),
               size(row(sp(fill=1), act, va='c'), w=ACT_W, va='c', pad=[20, 0, 20, 0]))
    picker = None
    if m['cars'] == s['key'] and not mine and cars:
        picked = a._lr_car(s['key'])
        lines = []
        for i in range(0, len(cars), CARS_A_ROW):
            lines.append(row(*[size(btn(tab_id(TAB, 'car', '%s|%d' % (s['key'], k)), name,
                                        bg=WHITE if name == picked else '-', hov=WHITE, fg=BG if name == picked else SOFT,
                                        hfg=BG, sz=16, f='semi', p=[14, 6, 14, 6], r=2, ol=None if name == picked else LINE2),
                                    w=360, pad=[0 if k == i else 8, 0, 0, 0])
                               for k, name in enumerate(cars[i:i + CARS_A_ROW], start=i)], pad=[0, 0 if not lines else 8, 0, 0]))
        picker = col(*lines, pad=[25, 0, 20, 14])
    return box(col(line, picker), bg=PANEL, pad=[0, 8, 0, 0])


# ---- a special event (the server's SPECIALS: the Skoda Saturday Challenge)
SP_COLOUR = '78FAAE'
SP_INK = '04140E'


def special_card(ig, spc, now):
    """A special event's card: its logo, when (this PC's day and time), its country, stages, car, entry and prize,
    who registered, a countdown, and REGISTER / WITHDRAW (its one car: nothing to pick). Once under way: DRIVE is in
    YOUR SESSION, WATCH under WATCH LIVE."""
    a = ig.app
    key = (spc['key'], int(spc['starts']))
    phase = spc.get('phase')
    when = i18n.strftime(_('%A %d %B · %H:%M'), time.localtime(spc['starts'] / 1000))
    car = ((spc.get('cars') or [{}])[0] or {}).get('name') or ''
    facts = '   ·   '.join(x for x in (_('%d stages of %s, drawn at the start') % (spc.get('stages') or 0, spc.get('rally') or ''),
                                       car, _('free entry')) if x)
    prize = (_('%d credits for every driver who finishes') % spc['prize']) if spc.get('prize') else None
    n = spc.get('signups') or 0
    if phase == 'signup' and spc.get('signedUp'):
        act = row(hairline_chip(_('REGISTERED'), GOOD), sp(12), quiet(tab_id(TAB, 'withdraw', _key_arg(key)), _('WITHDRAW'), va='c'),
                  va='c')
    elif phase == 'signup' and signing(a, key):
        act = hairline_chip(_('PLEASE WAIT…'), SP_COLOUR)
    elif phase == 'signup':
        act = btn(tab_id(TAB, 'register', _key_arg(key)), _('REGISTER  ›'), bg=SP_COLOUR, hov=WHITE, fg=SP_INK, hfg=BG, sz=20,
                  f='bold', p=[22, 8, 22, 8], r=2)
    elif phase == 'running':
        act = hairline_chip(_('UNDER WAY'), SP_COLOUR)
    else:
        act = hairline_chip(_('RESULTS SOON') if phase == 'over' else _('OPENS SOON'), MUTED)
    clock = col(kicker(_('STARTS IN') if phase in ('signup', 'upcoming') else _('STARTED'), j=2),
                txt(liverally.left(spc['starts'] - now) if phase in ('signup', 'upcoming') else liverally.hm(spc['starts']), 34,
                    'bold', WHITE, j=2), va='c')
    lg = logo(spc['key'], 320, 180, tile=True)
    body = col(row(box(txt(_('SPECIAL EVENT'), 14, 'bold', SP_INK, sp=80), bg=SP_COLOUR, p=[8, 2, 8, 2], va='c'),
                   txt(when, 17, 'semi', SOFT, va='c', pad=[12, 0, 0, 0])),
               txt((spc.get('name') or '').upper(), 34, 'bold', WHITE, pad=[0, 8, 0, 0]),
               txt(facts, 17, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
               txt(prize, 17, 'semi', SP_COLOUR, pad=[0, 4, 0, 0]) if prize else None,
               txt(n_('%d driver registered', '%d drivers registered', n) % n, 16, 'medium', FG2, pad=[0, 4, 0, 0]),
               fill=1, va='c', pad=[22, 14, 22, 14])
    return box(col(size(box(None, bg=SP_COLOUR), h=4),
                   row(lg and size(lg, pad=[16, 14, 0, 14], va='c'), body, size(clock, w=260, va='c'),
                       size(row(sp(fill=1), act, va='c'), w=ACT_W + 40, va='c', pad=[10, 0, 24, 0]))),
               bg=PANEL, pad=[0, 18, 0, 0])


# ---- a World Rally Series round (the server's src/wrs.js): its next session's card; the car picked once for the series
WRS_COLOUR = 'FF5B1F'


def wrs_card(ig, spc, now):
    """A World Rally Series session's card: the series' tile, the round, this session's day and time, the format (6
    stages, the service park after SS3, Hardcore with no ABS or TC), both WRCs to pick from, REGISTER / WITHDRAW, and
    the round's other sessions this weekend in one line."""
    a = ig.app
    w = spc.get('wrs') or {}
    key = (spc['key'], int(spc['starts']))
    phase = spc.get('phase')
    when = i18n.strftime(_('%A %d %B · %H:%M'), time.localtime(spc['starts'] / 1000))
    cars = [c['name'] for c in spc.get('cars') or []]
    picked = a._lr_car(spc['key'])
    n = spc.get('signups') or 0
    if phase == 'signup' and spc.get('signedUp'):
        act = row(hairline_chip(_('REGISTERED'), GOOD), sp(12), quiet(tab_id(TAB, 'withdraw', _key_arg(key)), _('WITHDRAW'), va='c'),
                  va='c')
    elif phase == 'signup' and signing(a, key):
        act = hairline_chip(_('PLEASE WAIT…'), WRS_COLOUR)
    elif phase == 'signup':
        act = btn(tab_id(TAB, 'register', _key_arg(key)), _('REGISTER  ›'), bg=WRS_COLOUR, hov=WHITE, fg=WHITE, hfg=BG, sz=20,
                  f='bold', p=[22, 8, 22, 8], r=2)
    elif phase == 'running':
        act = hairline_chip(_('UNDER WAY'), WRS_COLOUR)
    else:
        opens = spc.get('signupOpens') or spc['starts']      # (days ahead: its day too, 'OPENS Fri 11:30')
        day = lambda ms: time.localtime(ms / 1000)[:3]
        act = hairline_chip(_('OPENS %s') % (liverally.hm(opens) if day(opens) == day(now)
                                             else i18n.strftime('%a %H:%M', time.localtime(opens / 1000))), MUTED)
    clock = col(kicker(_('STARTS IN') if phase in ('signup', 'upcoming') else _('STARTED'), j=2),
                txt(liverally.left(spc['starts'] - now) if phase in ('signup', 'upcoming') else liverally.hm(spc['starts']), 34,
                    'bold', WHITE, j=2), va='c')
    others = [s for s in (ig.app.lr_info or {}).get('sessions') or []
              if liverally.wrs_round(s.get('series')) == liverally.wrs_round(spc['key']) and s.get('phase') in ('signup', 'upcoming')
              and s['series'] != spc['key']]
    later = '   '.join(i18n.strftime('%a %H:%M', time.localtime(s['starts'] / 1000)) for s in sorted(others, key=lambda s: s['starts']))
    pick = None
    if phase in ('signup', 'upcoming') and not spc.get('signedUp') and cars:
        pick = row(kicker(_('CAR'), va='c', pad=[0, 0, 10, 0]),
                   *[size(btn(tab_id(TAB, 'car', '%s|%d' % (spc['key'], k)), name,
                              bg=WHITE if name == picked else '-', hov=WHITE, fg=BG if name == picked else SOFT, hfg=BG, sz=16,
                              f='semi', p=[14, 5, 14, 5], r=2, ol=None if name == picked else LINE2), pad=[0 if k == 0 else 8, 0, 0, 0])
                     for k, name in enumerate(cars)], pad=[0, 10, 0, 0])
    tag = _('WORLD RALLY SERIES') + ('' if w.get('counts') else '  ·  ' + _('PRESEASON'))
    body = col(row(box(txt(tag, 14, 'bold', WHITE, sp=80), bg=WRS_COLOUR, p=[8, 2, 8, 2], va='c'),
                   txt(when, 17, 'semi', SOFT, va='c', pad=[12, 0, 0, 0])),
               txt((w.get('name') or spc.get('name') or '').upper(), 34, 'bold', WHITE, pad=[0, 8, 0, 0]),
               txt('   ·   '.join((spc.get('rally') or '', _('3 days, 6 stages, SS6 the power stage'), _('Hardcore · no ABS · no TC'))),
                   17, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
               txt((_('%d credits for every driver who finishes') % spc['prize']) if spc.get('prize') else '', 17, 'semi', WRS_COLOUR,
                   pad=[0, 4, 0, 0]) if spc.get('prize') else None,
               txt(n_('%d driver registered', '%d drivers registered', n) % n + (('   ·   ' + _('Later this weekend: %s') % later) if later else ''),
                   16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]),
               pick,
               fill=1, va='c', pad=[22, 14, 22, 14])
    lg = logo(spc['key'], 320, 180, tile=True)
    return box(col(size(box(None, bg=WRS_COLOUR), h=4),
                   row(lg and size(lg, pad=[16, 14, 0, 14], va='c'), body, size(clock, w=260, va='c'),
                       size(row(sp(fill=1), act, va='c'), w=ACT_W + 40, va='c', pad=[10, 0, 24, 0]))),
               bg=PANEL, pad=[0, 18, 0, 0])


# ---- WATCH LIVE: every session under way, a WATCH for each of its stages (the user, 25 Nov 2026: "For ranked games,
# introduce an option to watch the ranked game (which allows to join and spectate any of the stages of the ranked game
# (only))"). A driver of the session watches only the stages they have driven: a start on a stage of theirs before
# their run on it is a DNF (liverallyui._lr_watch), and watching sets that stage up in the game.
def running_keys(info):
    return [(s['series'], int(s['starts'])) for s in (info or {}).get('sessions') or []
            if s.get('phase') == 'running' and s.get('eventId')]


def watchable(v, no):
    """Whether I may watch stage no (1..) of a session view: not one of mine still to drive. -> (ok, why)."""
    me = (v or {}).get('me') or {}
    if not me.get('signedUp'):
        return True, ''
    e = ((v or {}).get('event') or {}).get('entry') or {}
    if e.get('status') in ('finished', 'dnf', 'dsq') or me.get('out'):
        return True, ''
    if (e.get('done') or 0) >= no:
        return True, ''
    return False, _('not driven yet')


def watch_part(ig, info, now):
    a = ig.app
    keys = running_keys(info)
    if not keys:
        return None
    out = [heading(_('WATCH LIVE'), _('%d UNDER WAY') % len(keys))]
    for i, key in enumerate(keys):
        v = a.lr_data.get(key) or {}
        ev = v.get('event') or {}
        stages = ev.get('stages') or []
        queues = v.get('queues') or []
        name = a._lr_series_name(key[0]).upper()
        head = row(logo(key[0], 112, 63) and size(logo(key[0], 112, 63), pad=[0, 0, 16, 0], va='c'),
                   col(txt('%s  ·  %s' % (name, (v.get('rally') or '').upper()), 22, 'bold', WHITE),
                       txt(_('Started at %s') % liverally.hm(key[1]) + ('   ·   ' + n_('%d driver', '%d drivers', v['entrants']) % v['entrants']
                                                                       if isinstance(v.get('entrants'), int) else ''),
                           15, 'medium', FG2, pad=[0, 2, 0, 0]), va='c', fill=1))
        btns = []
        if not stages:
            btns.append(txt(_('Loading the session…'), 16, 'medium', MUTED, va='c'))
        for k, s in enumerate(stages):
            no = k + 1
            on = sum(1 for x in (queues[k] if k < len(queues) else []) if x.get('state') == 'driving')
            ok, why = watchable(v, no)
            label = 'SS%d  ·  %s' % (no, n_('%d on it', '%d on it', on) % on) if on else 'SS%d' % no
            sub = txt(s.get('name') or '' if ok else '%s  ·  %s' % (s.get('name') or '', why), 13, 'medium',
                      FG2 if ok else MUTED, pad=[0, 4, 0, 0])
            # (one still to drive: WATCH all the same, asked first: the user, 28 Nov 2026 "add an option to watch a
            # ranked EVEN THOUGH you are registered"; start_watch says what a start meanwhile does)
            b = btn(tab_id(TAB, 'watch', '%s|%d|%d' % (key[0], key[1], no)), _('WATCH  %s') % label,
                    bg=LIVE if on and ok else PANEL2, hov=WHITE, fg=BG if on and ok else (WHITE if ok else SOFT), hfg=BG,
                    sz=16, f='bold', p=[14, 6, 14, 6], r=2, ol=None if on and ok else LINE2)
            btns.append(col(b, sub, pad=[0 if k == 0 else 10, 0, 0, 0]))
        out.append(box(col(head, row(*btns, pad=[0, 12, 0, 0])), bg=PANEL if i % 2 == 0 else STRIPE, p=[20, 14, 20, 14]))
    return col(*out)


def start_watch(ig, key, no, sure=False):
    """WATCH on stage no (1..) of a ranked session under way: its stage set up in the game, the camera on its drivers
    (only the session's: its relay room, watch.py room). One of mine still to drive: asked first (watching counts for
    nothing; driving off the start line meanwhile is a start before my turn: a DNF, liverallyui._lr_watch)."""
    a = ig.app
    v = a.lr_data.get(key) or {}
    ev = v.get('event') or {}
    stages = ev.get('stages') or []
    if not (1 <= no <= len(stages)):
        return
    ok, _why = watchable(v, no)
    if not ok and not sure:
        ig.ask(_('WATCH'), [_('You have not driven SS%d yet. You can watch it, but stay on the start line: driving off '
                              'while watching is a start before your turn, a DNF.') % no,
                            _('Leave WATCH (Esc, then back to the menu) before your turn.')],
               _('WATCH ANYWAY'), lambda: start_watch(ig, key, no, sure=True), safe=True)
        return
    # (a full TV of the session: its stages in turn, the entry list, its conclusion: the user, 1 Dec 2026, "when people
    # click watch on ranked i want a full tv mode for ranked", ig_rtv.py)
    from . import ig_rtv
    ig_rtv.start(ig, key, no)


# ---- my session
def session(ig, key, now):
    a = ig.app
    v = a.lr_data.get(key)
    s_row = next((s for s in (a.lr_info or {}).get('sessions') or [] if (s['series'], s['starts']) == key), None)
    rally = (v or s_row or {}).get('rally') or ''
    phase = (v or s_row or {}).get('phase')
    chip_s = {'signup': _('REGISTRATION OPEN'), 'running': _('UNDER WAY'), 'over': _('OVER')}.get(phase, '')
    me = (v or {}).get('me') or {}
    car = me.get('car') or (s_row or {}).get('car') or ''
    if v is not None and v.get('event'):
        right = (primary if v.get('resultsOut') else quiet)(
            tab_id(TAB, 'report', _key_arg(key)), _('RESULTS') + '  ›',
            va='c')
    elif phase == 'signup':
        right = col(kicker(_('STARTS IN'), j=2), txt(liverally.left(key[1] - now), 40, 'bold', WHITE, j=2), va='c')
    else:
        right = None
    head = row(logo(key[0], 160, 90) and size(logo(key[0], 160, 90), pad=[0, 0, 18, 0], va='c'),
               col(txt('%s  ·  %s' % (a._lr_series_name(key[0]).upper(), rally.upper()), 28, 'bold', WHITE),
                   txt(_('Starts at %s') % liverally.hm(key[1]) + ('   ·   ' + car if car else ''), 16, 'medium', FG2,
                       pad=[0, 2, 0, 0]), va='c'),
               sp(fill=1), right)
    if v is None:
        body = txt(a.lr_msg or _('Loading the session…'), 17, 'medium', SOFT, pad=[0, 10, 0, 0])
    elif phase in ('upcoming', 'signup') or (v.get('publishing') and not v.get('event')):
        body = signup_part(ig, key, v)
    elif v.get('event'):
        body = rally_part(ig, key, v, me, now)
    else:
        body = txt(_('No drivers registered for this session.'), 17, 'medium', SOFT, pad=[0, 10, 0, 0])
    return col(heading(_('YOUR SESSION'), chip_s),
               box(col(size(box(None, bg=LIVE), h=4), col(head, body, pad=[24, 16, 24, 20])), bg=PANEL))
    # (its chat is on the stage, over the game: ig_chat.py; the user, 22 Nov 2026, not on this page)


def signup_part(ig, key, v):
    a = ig.app
    if v.get('publishing'):
        words = _('Drawing the rally and the start list…')
    else:
        words = _('The stages, the weather and the start list come out at %s. Car 1 starts at %s.') % (
            liverally.hm(v.get('starts') or key[1]), liverally.hm(v.get('firstStart') or key[1]))
    withdraw = quiet(tab_id(TAB, 'withdraw', _key_arg(key)), _('WITHDRAW'), va='c') \
        if (v.get('me') or {}).get('signedUp') and v.get('phase') == 'signup' else None
    ents = v.get('entrants') or []
    sid = a.s.get('steamId')
    from .customcrew import crew_name          # (a crew event: 'Driver / Co-driver')
    out = [row(txt(words, 17, 'medium', SOFT, wrap=True, fill=1, va='c'), withdraw, pad=[0, 14, 0, 8]),
           kicker(n_('%d DRIVER REGISTERED', '%d DRIVERS REGISTERED', len(ents)) % len(ents), pad=[0, 8, 0, 6])]
    if liverally.rank_line(v):
        out.insert(1, txt(liverally.rank_line(v), 16, 'medium', FG2, wrap=True, pad=[0, 0, 0, 8]))
    if not ents:
        out.append(txt(_('Nobody yet.'), 16, 'medium', MUTED))
        return col(*out)
    out.append(box(row(head_cell(_('#'), 60, j=2), sp(16), head_cell(_('DRIVER'), None), head_cell(_('RATING'), 140, j=2),
                       head_cell(_('WORLD RANK'), 180, j=2), sp(24), head_cell(_('CAR'), 340)),
                   bg=PANEL2, p=[10, 6, 10, 6]))
    for i, e in enumerate(ents[:SHOWN_ROWS]):
        mine = bool(sid) and e.get('steamId') == sid
        fg = WHITE if mine else SOFT
        out.append(box(row(cell(str(i + 1), 60, fg=WHITE if mine else MUTED, f='bold', j=2), sp(16),
                           size(driver(dict(e, name=crew_name(e, v)), fg, bold=mine), fill=1),
                           cell(str(e['rating']) if e.get('rating') is not None else '–', 140, fg=fg, j=2),
                           cell('#%d' % e['rank'] if e.get('rank') else _('not rated'), 180,
                                fg=fg if e.get('rank') else MUTED, j=2),
                           sp(24), cell(e.get('car') or '', 340, sz=16, fg=FG2), va='c'),
                       bg=line_bg(i, mine), p=[10, 6, 10, 6]))
    return col(*out)


def _in_menus(a):
    try:
        return bool(a._pulse().in_menus())
    except Exception:
        return False


def _following(a, v):
    """The app follows this session's event (a stage of it next)."""
    run = getattr(a, 'league_run', None)
    ev = v.get('event') or {}
    return bool(run and not run.get('over') and run['ev'].get('id') == ev.get('id') and a.drive_target == 'league')


def rally_part(ig, key, v, me, now):
    """From the hour: the stages, my place as it stands (with DRIVE when the rally is out and the app not on it yet),
    each stage's queue (SS1's: the start list)."""
    a = ig.app
    m = _mem(ig)
    ev = v['event']
    widths = (90, 520, 160, 280, 280)
    out = [row(*[head_cell(h, w) for h, w in zip((_('SS'), _('STAGE'), _('LENGTH'), _('WEATHER'), _('TIME OF DAY')),
                                                  widths)], pad=[0, 14, 0, 4])]
    if me.get('rejoin'):                                # (retired: back for the World Rally Series' power stage, the server's rejoin)
        out.insert(0, box(row(col(txt(_('BACK FOR SS%d') % me['rejoin'], 22, 'bold', WHITE),
                                  txt(_('You missed your start, but you can still drive the power stage. You can '
                                        'rejoin its queue once.') if me.get('missed') else
                                      _('You retired, but you can still drive the power stage. The car is '
                                        'repaired in the long service park, and each missed stage counts as '
                                        '30:00.'), 16, 'medium', SOFT, wrap=True,
                                      pad=[0, 4, 0, 0]), fill=1, va='c'),
                              primary(tab_id(TAB, 'rejoin', _key_arg(key)), _('BACK FOR SS%d') % me['rejoin'] + '  ›', va='c',
                                      pad=[20, 0, 0, 0])),
                          bg=PANEL2, ol=WRS_COLOUR, olw=2, p=[18, 12, 18, 12], pad=[0, 14, 0, 0]))
    for s in ev.get('stages') or []:
        vals = ('SS%d' % s['no'], s.get('name') or '', '%.1f km' % ((s.get('lengthM') or 0) / 1000),
                i18n.data(s.get('weatherLabel') or s.get('weather') or ''), s.get('time') or '')
        out.append(row(*[cell(t, w, fg=WHITE if i == 1 else SOFT) for i, (t, w) in enumerate(zip(vals, widths))],
                       pad=[0, 3, 0, 0]))
    out.append(txt((ev.get('carClass') or '') + '  ·  ' + liverally.service_note(ev), 15,
                   'medium', MUTED, pad=[0, 6, 0, 0]))
    st = a._lr_bar_state() if me.get('signedUp') else None
    if st and st['key'] == key:                         # my place in it: as the window's bar says, with its button
        tone = {'good': GOOD, 'bad': BAD, 'slow': SLOW}.get(st['tone'], WHITE)
        words = i18n.cap((st.get('words') or '').split('  ·  ', 1)[-1])
        act = None
        if st['button'] and st['button'][1] == 'drive':
            act = primary(tab_id(TAB, 'drive', _key_arg(key)), st['button'][0] + '  ›', va='c', pad=[20, 0, 0, 0])
        elif st['button'] and st['button'][1] == 'withdraw':
            act = quiet(tab_id(TAB, 'withdraw', _key_arg(key)), st['button'][0], va='c', pad=[20, 0, 0, 0])
        elif not st['button'] and _in_menus(a) and _following(a, v):
            # back in the game's menu between stages: CONTINUE takes the game back to the next one (drive.lua)
            act = primary(tab_id(TAB, 'drive', _key_arg(key)), _('CONTINUE  ›'), va='c', pad=[20, 0, 0, 0])
        out.append(box(row(chip(st['chip'], fg=BG if st['tone'] in ('good', 'slow') else WHITE,
                                bg=tone if st['tone'] != 'soft' else LIVE, va='c'),
                           txt(words, 22, 'bold', LIVE, va='c', fill=1, pad=[14, 0, 0, 0]),
                           kicker(st.get('label'), va='c', pad=[0, 0, 10, 0]) if st.get('label') else None,
                           txt(st.get('time'), 30, 'bold', tone, va='c') if st.get('time') else None,
                           act),
                       bg=PANEL2, p=[16, 10, 16, 10], pad=[0, 14, 0, 4]))
    n = len(ev.get('stages') or [])
    q_no = m['q']
    if q_no is None:                                    # (as it goes: my next stage's queue, else the one under way)
        s2 = liverally.my_start(v, now)
        busy = [k for k, q in enumerate(v.get('queues') or []) if any(x.get('state') in liverally.QUEUED for x in q)]
        q_no = s2['no'] if s2 else busy[0] if busy else 0
    q_no = min(q_no, max(0, n - 1))
    out.append(tabs(tab_id(TAB, 'queue'), [(k, _('START LIST') if k == 0 else _('SS%d QUEUE') % (k + 1)) for k in range(n)],
                    q_no, pad=[0, 18, 0, 8]))
    sid = a.s.get('steamId')
    rows = liverally.queue_rows(v, q_no, sid)
    people = (v.get('queues') or [])[q_no] if q_no < len(v.get('queues') or []) else []
    out.append(box(row(head_cell(_('START'), 170), head_cell(_('DRIVER'), None), head_cell(_('CAR'), 320),
                       head_cell(_('STATE'), 380)), bg=PANEL2, p=[10, 6, 10, 6]))
    if not rows:
        out.append(txt(_('The queue is empty. Drivers join it %d minutes after finishing the previous stage.') % round(
            liverally.rules_of(v)['breakS'] / 60) if q_no else _('Nobody yet.'), 16, 'medium', MUTED, pad=[10, 8, 0, 0]))
    for i, ((at, _nm, car, what, colour, mine), q) in enumerate(zip(rows[:SHOWN_ROWS], people)):
        fg = WHITE if mine else SOFT
        out.append(box(row(cell(at, 170, fg=fg), size(driver(q, fg, bold=mine), fill=1), cell(car, 320, sz=16, fg=FG2),
                           cell(what, 380, sz=16, f='bold' if mine else 'semi', fg=TONE.get(colour, SOFT)), va='c'),
                       bg=line_bg(i, mine), p=[10, 6, 10, 6]))
    return col(*out)


# ---- RESULTS
def results_list(ig, info):
    a = ig.app
    m = _mem(ig)
    every = info.get('recent') or []
    rows = [s for s in every if s.get('mine')] if m['mine'] else every
    n_mine = sum(1 for s in every if s.get('mine'))
    filt = tabs(tab_id(TAB, 'filter'), [('all', '%s  %d' % (_('ALL RESULTS'), len(every))),
                                        ('mine', '%s  %d' % (_('MY RESULTS'), n_mine))],
                'mine' if m['mine'] else 'all', pad=[0, 12, 0, 12])
    out = [txt(_('Ranked rallies from the last 7 days. Open one for the full report.'), 17, 'medium', FG2, wrap=True), filt]
    if not rows:
        out.append(box(txt(_('No ranked rallies from you in the last 7 days.')
                           if m['mine'] and every else _('No results yet. A session\'s results show here once it is over.'),
                           18, 'medium', SOFT, wrap=True), bg=PANEL, p=[22, 18, 22, 18]))
        return col(*out)
    out.append(box(row(head_cell(_('WHEN'), 200), head_cell(_('SERIES'), 320), head_cell(_('COUNTRY'), 200),
                       head_cell(_('DRIVERS'), 120, j=2), sp(30), head_cell(_('WINNER'), None), head_cell(_('YOU'), 180),
                       sp(200)), bg=PANEL2, p=[12, 6, 12, 6]))
    for i, s in enumerate(rows[:RESULTS_ROWS]):
        key = (s['series'], s['starts'])
        mine = bool(s.get('mine'))
        when = liverally.day_hm(s['starts'])
        w = s.get('winner')
        win = row(driver(w, WHITE, sz=17), txt(liverally.fmt_time(w.get('totalMs')), 16, 'semi', FG2, va='c',
                                                 pad=[12, 0, 0, 0])) if w else txt(_('no finishers'), 16, 'medium', MUTED)
        me = s.get('me')
        if me and me.get('rank'):
            you, fg = _('P%d of %d') % (me['rank'], s.get('drivers') or 0), LIVE
        elif me:
            you, fg = {'dnf': _('DNF'), 'dsq': _('DSQ')}.get(me.get('status'), '–'), BAD
        else:
            you, fg = '–', MUTED
        pic = logo(s['series'], 64, 36)
        series = row(pic and size(pic, pad=[0, 0, 10, 0]),
                     txt(fit(a._lr_series_name(s['series']), 320 - (74 if pic else 0) - 10), 17, 'semi', SOFT, va='c'))
        out.append(box(row(cell(('• ' if mine else '') + when, 200, f='bold', fg=GOOD if mine else WHITE),
                           size(series, w=320, clip=True), place_cell(s.get('rally') or '', 200),
                           cell(str(s.get('drivers') or 0), 120, j=2), sp(30), size(win, fill=1),
                           cell(you, 180, f='bold', fg=fg),
                           size(row(sp(fill=1), quiet(tab_id(TAB, 'report', _key_arg(key)), _('RESULTS  ›'))), w=200),
                           va='c'),
                       bg=line_bg(i, mine), p=[12, 6, 12, 6]))
    return col(*out)


# ---- a session's report
def report(ig, key):
    a = ig.app
    m = _mem(ig)
    v = a.lr_data.get(key) or {}
    back = link(tab_id(TAB, 'back'), '‹  ' + (_('CUSTOM') if m['mode'] == 'custom' else
                                              _('RESULTS') if m['tab'] == 'results' else _('SERIES')), pad=[0, 0, 0, 10])
    ev = v.get('event') or {}
    stages = ev.get('stages') or []
    when = i18n.strftime(_('%a %d %b %H:%M'), time.localtime(key[1] / 1000))
    n = len(v.get('standings') or [])
    bits = [when, ev.get('carClass') or '', n_('%d driver', '%d drivers', n) % n if n else '']
    final = v.get('resultsOut')
    band = box(col(size(box(None, bg=LIVE), h=4),
                   row(logo(key[0], 224, 126) and size(logo(key[0], 224, 126), pad=[0, 0, 24, 0], va='c'),
                       col(txt('%s  ·  %s' % (a._lr_series_name(key[0]).upper(), (v.get('rally') or '').upper()), 38,
                               'bold', WHITE),
                           txt('   ·   '.join(b for b in bits if b), 17, 'medium', FG2, pad=[0, 2, 0, 0]), va='c', fill=1),
                       hairline_chip(_('FINAL') if final else _('PROVISIONAL · STILL RUNNING'), GOOD if final else SLOW),
                       pad=[24, 18, 24, 18])),
               bg=PANEL)
    out = [back, band]
    if not v:
        out.append(txt(a.lr_msg or _('Loading the results…'), 18, 'medium', SOFT, pad=[0, 14, 0, 0]))
        return col(*out)
    if stages:                                          # the stages, each with its fastest
        fast = liverally.stage_winners(v)
        cards = []
        for k, s in enumerate(stages):
            f = fast[k] if k < len(fast) else None
            cards.append(box(col(kicker('SS%d' % s['no']),
                                 txt(s.get('name') or '', 24, 'bold', WHITE, wrap=True),
                                 txt('   ·   '.join(x for x in ('%.1f km' % ((s.get('lengthM') or 0) / 1000),
                                                              s.get('weatherLabel') or s.get('weather') or '',
                                                              s.get('time') or '') if x), 15, 'medium', FG2,
                                     pad=[0, 2, 0, 8]),
                                 row(kicker(_('FASTEST'), va='c', pad=[0, 0, 10, 0]),
                                     txt(liverally.fmt_time(f[2]) if f else '–', 22, 'bold', WHITE if f else MUTED)),
                                 driver({'name': f[0], 'country': f[1]}, SOFT, sz=16) if f else None),
                             bg=PANEL, p=[18, 14, 18, 16], fill=1, pad=[0 if k == 0 else 10, 0, 0, 0]))
        out += [heading(_('STAGES')), row(*cards)]
    sid = a.s.get('steamId')
    rows = liverally.results_rows(v, sid)
    top = [x for x in rows if x['pos'] in ('1', '2', '3')][:3]
    if top:                                             # the podium
        cards = []
        for k, x in enumerate(top):
            medal = MEDAL[x['pos']]
            cards.append(box(col(size(box(None, bg=medal), h=4),
                                 row(txt('P' + x['pos'], 44, 'bold', medal, va='c', pad=[0, 0, 18, 0]),
                                     col(driver(x, WHITE, bold=True, sz=20),
                                         txt(x['total'] + ('   ' + x['gap'] if x['gap'] else ''), 20, 'semi', SOFT,
                                             pad=[0, 4, 0, 0]),
                                         txt(x['car'], 15, 'medium', FG2), va='c', fill=1),
                                     pad=[18, 14, 18, 16])),
                             bg=PANEL2 if x['mine'] else PANEL, fill=1, pad=[0 if k == 0 else 10, 0, 0, 0]))
        out += [heading(_('PODIUM')), row(*cards)]
    mine = liverally.my_result(v, sid)
    if mine:
        out.append(box(row(size(box(None, bg=LIVE), w=5),
                           kicker(_('YOUR RESULT'), va='c', pad=[20, 0, 24, 0]),
                           txt(mine[0], 38, 'bold', WHITE, va='c'),
                           txt(local(mine[1]), 26, 'semi', SOFT, va='c', pad=[24, 0, 0, 0])),
                       bg=PANEL2, pad=[0, 18, 0, 0], p=[0, 12, 20, 12]))
    out.append(heading(_('CLASSIFICATION')))
    k = len(stages) or 3
    car = k <= 4                                         # (many stages: no car column; it is on the podium)
    # (each stage 230 wide left the driver nothing at 6 stages: SS1 and the names drawn over each other, 19 Dec 2026.
    # The stages share what is left once the driver has DRIVER_W; a narrow one keeps its time, its place as fits)
    DRIVER_W = 330
    fixed = 20 + 24 + 80 + 20 + (260 if car else 0) + 170 + 150      # (the line's sides, the scroll bar, POS…GAP)
    SS_W = max(110, min(230, (PAGE_W - fixed - DRIVER_W) // k))
    drv_w = max(160, PAGE_W - fixed - SS_W * k)
    out.append(box(row(head_cell(_('POS'), 80, j=2), sp(20), head_cell(_('DRIVER'), drv_w),
                       head_cell(_('CAR'), 260) if car else None,
                       *[head_cell('SS%d' % (i + 1), SS_W) for i in range(k)],
                       head_cell(_('TOTAL'), 170), head_cell(_('GAP'), 150)), bg=PANEL2, p=[10, 6, 10, 6]))
    if not rows:
        out.append(txt(_('No times yet.'), 16, 'medium', MUTED, pad=[10, 8, 0, 0]))
    for i, x in enumerate(rows):
        bad = x['state'] in ('dnf', 'dsq')
        fg = WHITE if x['mine'] else SOFT
        cells = []
        for j in range(k):
            t, note, jump = x['stages'][j] if j < len(x['stages']) else ('', '', False)
            note = stage_note(note, SS_W - 10 - _width(t, 17, 'semi'))
            cells.append(size(row(txt(t, 17, 'semi', SOFT if t != '–' else MUTED, va='c'),
                                  txt(note, 13, 'medium', SLOW if jump else MUTED, va='c', pad=[6, 0, 0, 0]) if note else None),
                              w=SS_W, clip=True))
        line = row(cell(x['pos'], 80, sz=19, f='bold', fg=LIVE if x['mine'] else WHITE, j=2), sp(20),
                   size(driver(x, fg, bold=x['mine'], w=drv_w - 10), w=drv_w, clip=True),
                   cell(x['car'], 260, sz=15, f='medium', fg=FG2) if car else None,
                   *cells,
                   cell(x['total'], 170, sz=18, f='bold' if x['mine'] else 'semi', fg=BAD if bad else WHITE),
                   cell(x['gap'], 150, sz=16, fg=FG2), va='c')
        why = txt(local(x['reason']), 14, 'medium', MUTED, pad=[100, 2, 0, 0]) if bad and x['reason'] else None
        out.append(box(col(line, why), bg=line_bg(i, x['mine']), p=[10, 6, 10, 6]))
    for cls in liverally.classes_of(v):                 # (several classes: each its own results, the user, 4 Dec 2026)
        mine_cls = [x for x in rows if x['cls'] == cls]
        mine_cls.sort(key=lambda x: (x['clsPos'] == '–', int(x['clsPos']) if x['clsPos'] != '–' else 0))
        out.append(heading(_('CLASS %s') % cls, n_('%d driver', '%d drivers', len(mine_cls)) % len(mine_cls)))
        if not mine_cls:
            out.append(txt(_('No drivers in this class.'), 16, 'medium', MUTED, pad=[10, 8, 0, 0]))
        for i, x in enumerate(mine_cls):
            bad = x['state'] in ('dnf', 'dsq')
            out.append(box(row(cell(x['clsPos'], 80, sz=19, f='bold', fg=LIVE if x['mine'] else WHITE, j=2), sp(20),
                               size(driver(x, WHITE if x['mine'] else SOFT, bold=x['mine']), fill=1),
                               cell(x['car'], 260, sz=15, f='medium', fg=FG2),
                               cell(x['total'], 170, sz=18, f='bold' if x['mine'] else 'semi', fg=BAD if bad else WHITE),
                               cell(x['clsGap'], 150, sz=16, fg=FG2), va='c'),
                           bg=line_bg(i, x['mine']), p=[10, 6, 10, 6]))
    out.append(txt(_('Stage times include the jump starts\' seconds. Ranked rallies are not rated yet.'), 15, 'medium',
                   MUTED, pad=[0, 10, 0, 10]))
    return col(*out)


# ---------------------------------------------------------------------- the buttons
def click(ig, action, arg):
    a = ig.app
    a._lr_ready()
    m = _mem(ig)
    from . import ig_custom
    if action == 'mode':                    # MULTIPLAYER: RANKED / CUSTOM
        m['mode'], m['report'] = (arg if arg in ('ranked', 'custom', 'codriver', 'party') else 'ranked'), None
        if m['mode'] == 'custom':
            ig_custom.refresh(a, force=True)
        elif m['mode'] == 'codriver':
            cs = getattr(a, 'casual', None)
            if cs is not None:
                cs.refresh(force=True)
        elif m['mode'] == 'party':
            from . import ig_party
            ig_party.opened(ig)
    elif action.startswith('cu_'):          # CUSTOM's own (ig_custom.py)
        ig_custom.click(ig, m, action, arg)
    elif action == 'page':                  # SERIES / RESULTS
        m['tab'], m['report'] = (arg if arg in ('series', 'results') else 'series'), None
    elif action == 'filter':                # RESULTS: ALL / MINE
        m['mine'] = arg == 'mine'
    elif action == 'report':
        key = _key_of(arg)
        if key:
            m['report'] = key
            a._lr_poll(key)
    elif action == 'back':
        m['report'] = None
    elif action == 'queue':                 # my session: the START LIST / SSn QUEUE shown
        try:
            m['q'] = int(arg)
        except (TypeError, ValueError):
            m['q'] = None
    elif action == 'cars':                  # the cars to pick from, shown / put away
        m['cars'] = None if m['cars'] == arg else arg
    elif action == 'car':
        series, _sep, k = (arg or '').partition('|')
        s = a._lr_series(series) or {}
        cars = [c['name'] for c in s.get('cars') or []]
        if k.isdigit() and int(k) < len(cars):
            a.lr_pick_car(series, cars[int(k)])
        m['cars'] = None
    elif action in ('register', 'withdraw'):
        key = _key_of(arg)
        if key:
            m['cars'] = None
            a.lr_signup(key, withdraw=action == 'withdraw')
    elif action == 'drive':
        key = _key_of(arg)
        if key:
            a.lr_drive(key)
    elif action == 'rejoin':                # BACK FOR SS6 (the World Rally Series' power stage, after retiring)
        key = _key_of(arg)
        if key:
            a.lr_rejoin(key)
    elif action == 'watch':                 # WATCH LIVE: a stage of a session under way
        series, _sep, rest = (arg or '').partition('|')
        starts, _sep, no = rest.partition('|')
        if starts.isdigit() and no.isdigit():
            start_watch(ig, (series, int(starts)), int(no))


def text(ig, field, words):
    """A box typed in: CUSTOM's code."""
    if field == 'cu_code':
        m = _mem(ig)
        m['cu_code'], m['cu_msg'] = words, ''
