"""CAREER's own pages in the game, ROAD TO PRO (docs/career.md; server src/career.js), three tabs (the user, 15 Dec 2026:
"cut on management and focus more on rally. I like rivals (beat this rival) and target (set by sponsors btw)"):
NEXT RALLY (the rally open now and DRIVE, the sponsor's target and the rival, my car and its repairs, this rally's
money; the sponsor picked there once a season), STANDINGS (any championship, any group) and GARAGE (my cars: each part's
life and its price, the money, the showroom's numbered runs). Reached from them: the CALENDAR (the 13 weeks, the side
events, the feed for Google Calendar and Outlook), the AUCTION HOUSE (used cars as they are), the STORE (packs, for fun)
and the PRESS (interviews, for fun). Before a career: the ladder (a pyramid of groups of 30), and the way in: no licence needed.

The look (the user, 7 Dec 2026: "put some effort in graphics ... Images for sponsors, nice looking modern 2026 menu"):
LICENCES' black and white with hard edges and big numbers, the rally's photo behind, the game's own pictures of the
cars and their makers' logos, and the logos drawn for CAREER (careerart/: tools/career_art) for the championships and
the sponsors. Money is euros, the career's own (never ACR Daily's credits)."""
import os
import time

from . import career as careerdata
from .career import eur, part_name
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, BAD, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn,
                        chip, col, empty, img, kicker, line_row, link, picture, primary, quiet, row, sheet, size, sp, stack,
                        tab_id, tabs, txt)

TAB = 'career'
BLACK = '000000'
HERO_H = 214
LEFT_W, RIGHT_W, GAP = 1160, 660, 20
ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'careerart')
RALLY_PHOTO = {'Monte Carlo': 'monte-carlo', 'Greece': 'greece', 'Alsace': 'alsace', 'Wales': 'wales', 'Sweden': 'livigno'}
TIER_C = {'rookie': '30D158', 'club': '5BA8FF', 'national': 'BF5AF2', 'continental': 'FF9F0A', 'world': 'FFD60A'}
OWNED = ('new', 'auction', 'pack')              # (a car of the driver's own: theirs to sell)
SOURCE = {'new': _('BOUGHT NEW'), 'auction': _('BOUGHT AT AUCTION'), 'pack': _('FROM A PACK'), 'loan': _('SPONSOR\'S LOAN CAR'), 'rent': _('BORROWED')}
OFFER_C = {'safe': GOOD, 'fair': '5BA8FF', 'bold': ACC}
ORIGIN = {'dealer': _('DEALER-BUILT'), 'works': _('EX-WORKS'), 'house': _('FROM THE HOUSE')}
RESERVES = (('none', _('NO RESERVE')), ('lo', _('LOW ESTIMATE')), ('hi', _('HIGH ESTIMATE')))


def _cr(ig):
    return getattr(ig.app, 'career', None)


def _hex(c, d=ACC):
    c = str(c or '').lstrip('#')
    return c if len(c) == 6 else d


def _when(ms, fmt='%a %d %b'):
    return time.strftime(fmt, time.localtime((ms or 0) / 1000)).upper()


def _left(ms):
    """A time to go, as the game's clocks say it: 5 D 6 H, 3 H 12 MIN, 12 MIN."""
    m = max(0, int(ms // 60000))
    d, h = m // 1440, (m % 1440) // 60
    if d:
        return _('%d D %d H') % (d, h)
    if h:
        return _('%d H %d MIN') % (h, m % 60)
    return _('%d MIN') % max(1, m % 60) if ms > 0 else _('NOW')


def _n(n, one, many):
    """'1 rally', '3 rallies'."""
    return (one if n == 1 else many) % n


def _days(n):
    return _n(n or 1, _('%d day'), _('%d days'))


def _chassis(x):
    """'#7 of 40 · Winter 2027'; a car the house had from before the dealer numbered them: 'built Autumn 2026'."""
    c = x.get('chassis') or ''
    return c if not c or c.startswith('#') else _('built %s') % c


def art(name):
    """One of CAREER's logos (careerart/<name>: a sponsor's, a championship's), or None."""
    p = os.path.join(ART_DIR, name)
    return p if os.path.isfile(p) else None


def logo(kind, key, w, tile=False, **o):
    """A logo (3:1; tile: the logo on its colour, 16:9) w wide, or None when there's no picture of it."""
    p = art('%s-%s%s' % (kind, key, '-tile.jpg' if tile else '.png'))
    return img(p, w, w * 9 // 16 if tile else w // 3, **o) if p else None


def _panel(*c, w=None, p=None, bg=PANEL, **o):
    return size(box(col(*c), bg=bg, ol=LINE2, p=p or [22, 18, 22, 20]), w=w, **o)


def _head(label, right=None, fg=MUTED):
    return row(kicker(label, fg=fg), sp(fill=1), right, va='c', pad=[0, 0, 0, 10])


def _more(sub, label):
    return btn(tab_id(TAB, 'sub', sub), label, bg='-', fg=FG2, hfg=WHITE, sz=14, f='bold', sp=80)


def _stat(label, value, fg=WHITE, sub=None, w=None):
    return size(col(kicker(label), txt(value, 36, 'bold', fg, pad=[0, 2, 0, 0], sh=True),
                    txt(sub, 14, 'bold', SOFT, sp=60, sh=True) if sub else None), w=w)


def _bar(v, w=180, h=8, fg=None, of=100.0):
    v = max(0.0, min(float(of), float(v)))
    fg = fg or (GOOD if v / of >= 0.8 else SLOW if v / of >= 0.5 else BAD)
    on = int(round(w * v / of))
    return row(size(box(None, bg=fg), w=max(1, on), h=h), size(box(None, bg=LINE2), w=max(1, w - on), h=h))


def _parts(cond, w=220, label_w=110):
    """Each part's life as a bar (the parts not new; 'AS NEW' when none)."""
    rows = sorted((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95)
    if not rows:
        return txt(_('AS NEW'), 15, 'bold', GOOD, sp=80)
    return col(*[row(size(txt(part_name(k).upper(), 14, 'bold', FG2, sp=60), w=label_w), _bar(v, w),
                     txt(' %d %%' % round(v), 15, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0])
                 for i, (k, v) in enumerate(rows)])


def _car_pic(car_id, w, h, brand=True):
    """The game's own picture of a car (as CHANGE CAR shows it) on a dark plate, its maker's logo in a corner."""
    plate = size(box(None, bg=PANEL2), w=w, h=h)
    pic = img('ue:car:%s' % car_id, w, h) if car_id else None
    mark = None
    if brand and car_id:
        mark = col(row(box(img('ue:brand:%s' % car_id, 40, 40), bg=BLACK, a=0.55, p=[6, 6, 6, 6], r=2), pad=[10, 10, 0, 0]))
    return size(stack(plate, pic, mark), w=w, h=h)


def _say(cr):
    """The last action's word: red when the server said no."""
    if not cr.msg:
        return None
    return box(txt(cr.msg, 17, 'semi', WHITE, wrap=True), bg=ACC if cr.ok is False else PANEL2, p=[16, 8, 16, 8], pad=[0, 0, 0, 12])


def _tier(d, tid=None):
    rules = d.get('rules') or {}
    tid = tid or (d.get('me') or {}).get('tier')
    return next((t for t in rules.get('tiers') or [] if t['id'] == tid), {})


def _champ(d, key):
    return next((c for c in (d.get('rules') or {}).get('champs') or [] if c['key'] == key), {})


def _car_name(d, car):
    for c in (d.get('rules') or {}).get('champs') or []:
        for x in c.get('cars') or []:
            if x['id'] == car:
                return x['name']
    return car or ''


# ---------------------------------------------------------------------- the route: 20 stages, a tier drives a part
def _slots(rules):
    """The season's route (every rally's): [(no, day, service)], loops driven twice (rules.route: [4, 4, 2]): a
    Service Park before each loop's pass."""
    loops = ((rules.get('route') or {}).get('loops')) or [4, 4, 2]
    out, n = [], 0
    for day, k in enumerate(loops, 1):
        for _pass in range(2):
            for i in range(k):
                n += 1
                out.append((n, day, i == 0))
    return out


def _route_strip(rules, upto, colour, cell=40):
    """The 20 stages in a row, by day: mine (the first `upto`) in my tier's colour, a Service Park as a mark before
    its loop."""
    days, cur = [], None
    for no, day, service in _slots(rules):
        if day != cur:
            days.append((day, []))
            cur = day
        cells = days[-1][1]
        if service:
            cells.append(size(box(txt('S', 12, 'bold', MUTED, j=1), bg='-', ol=LINE2, p=[0, 9, 0, 0]), w=18, h=cell, pad=[0 if not cells else 4, 0, 0, 0]))
        mine = no <= upto
        cells.append(size(box(txt('%d' % no, 15, 'bold', BG if mine else MUTED, j=1), bg=colour if mine else PANEL2, p=[0, 9, 0, 0]),
                          w=cell, h=cell, pad=[4, 0, 0, 0]))
    out = []
    for i, (day, cells) in enumerate(days):
        out.append(col(kicker(_('day %d') % day, pad=[0, 0, 0, 6]), row(*cells), pad=[0 if i == 0 else 22, 0, 0, 0]))
    return row(*out, va='t')


# ---------------------------------------------------------------------- the banner
def hero(ig, d, subs, on):
    """The rally open now (or next) behind; the championship's logo, the season, the money and the place."""
    me, s = d.get('me') or {}, d.get('season') or {}
    rd = d.get('round') or s.get('next') or {}
    pic = picture(RALLY_PHOTO.get(rd.get('rally') or '', 'remix'), PAGE_W, HERO_H, fade=False)
    back = img(pic, PAGE_W, HERO_H) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=HERO_H)
    veil = box(None, bg=BLACK, a=0.68)
    stripe = size(box(None, bg=TIER_C.get(me.get('tier'), ACC)), w=PAGE_W, h=4, va='b')
    mine = next((r for r in d.get('standings') or [] if r.get('me')), None)
    place = ('P%d' % mine['pos']) if mine else '-'
    zone = (mine or {}).get('zone')
    no = s.get('rally')
    when = (_('RALLY %d OF %d') % (no, len(s.get('rallies') or []) or 5)) if no else \
        (_('NEXT: RALLY %d') % s['next']['no'] if s.get('next') else _('SEASON OVER'))
    mark = logo('champ', me.get('champ'), 390)
    words = col(txt(_('CAREER  ·  %s  ·  %s') % ((s.get('name') or '').upper(), when), 15, 'bold', ACC_TEXT, sp=200, sh=True),
                mark and size(mark, pad=[0, 8, 0, 0]) or txt((me.get('champName') or '').upper(), 54, 'bold', WHITE, sh=True),
                txt(_('%s  ·  %d STAGES A RALLY') % ((me.get('champName') or '').upper(), _tier(d).get('stages') or 0),
                    15, 'bold', SOFT, sp=160, sh=True, pad=[0, 4 if mark else 0, 0, 0]),
                pad=[34, 22, 0, 0])
    held = me.get('held') or 0
    stats = row(_stat(_('MONEY'), eur(me.get('money')), WHITE, _('%s HELD IN BIDS') % eur(held) if held else None, w=270),
                _stat(_('CHAMPIONSHIP'), place, GOOD if zone == 'up' else BAD if zone == 'down' else WHITE,
                      _('PROMOTION PLACE') if zone == 'up' else _('RELEGATION PLACE') if zone == 'down' else
                      (_('OF %d  ·  GROUP %s  ·  %d PTS') % (len(d.get('standings') or []), me.get('group') or 'A', (mine or {}).get('points', 0))
                       if len(d.get('groups') or []) > 1 else _('OF %d  ·  %d PTS') % (len(d.get('standings') or []), (mine or {}).get('points', 0))), w=230),
                pad=[0, 34, 34, 0], va='t')
    top = size(stack(back, veil, row(words, sp(fill=1), stats, va='t'), stripe), w=PAGE_W, h=HERO_H)
    return col(top, tabs(tab_id(TAB, 'sub'), subs, on, pad=[0, 12, 0, 16]))


# ---------------------------------------------------------------------- before a career
def start_page(ig, d, subs):
    rules = d.get('rules') or {}
    champs = {c['key']: c for c in rules.get('champs') or []}
    pic = picture('leagues', PAGE_W, 300, fade=False)
    back = img(pic, PAGE_W, 300) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=300)
    words = col(txt(_('CAREER'), 16, 'bold', ACC_TEXT, sp=240),
                txt(_('FROM ROOKIE TO WORLD'), 76, 'bold', WHITE, sh=True),
                txt(_('FIVE EVENTS A SEASON  ·  THE BEST FOUR COUNT  ·  YOUR OWN MONEY, YOUR OWN CARS'), 18, 'bold', SOFT, sp=200, sh=True),
                pad=[34, 44, 0, 0])
    top = size(stack(back, box(None, bg=BLACK, a=0.66), words), w=PAGE_W, h=300, pad=[0, 0, 0, 16])
    # the ladder: five tiers, a championship each and its groups, the stages they drive of the route, the historic class
    # of its off weeks
    hist = {h['tier']: h for h in rules.get('historic') or []}
    ladder = []
    for i, t in enumerate(rules.get('tiers') or []):
        colour = TIER_C.get(t['id'], ACC)
        c = champs.get('%s-m' % t['id'], {})
        h = hist.get(t['id']) or {}
        sides = [col(logo('champ', c.get('key'), 318) or txt(c.get('name', '').upper(), 20, 'bold', WHITE),
                     txt(', '.join(x['name'] for x in c.get('cars') or []) or ', '.join(c.get('classes') or []),
                         14, 'medium', MUTED, wrap=True, pad=[0, 2, 0, 6])),
                 kicker(_('%d groups of 30') % t['groups'] if t.get('groups') else _('everyone else, groups of 30'), fg=colour),
                 txt(_('Off weeks: %s') % (h.get('name') or ''), 14, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0])]
        ladder.append(size(box(col(row(txt('%d' % (i + 1), 44, 'bold', colour), sp(12),
                                       col(txt(t['name'].upper(), 22, 'bold', WHITE, sp=120),
                                           kicker(_('%d stages') % (t.get('stages') or 0) + '  ·  ' + _days(t.get('days')), fg=colour)),
                                       va='c'),
                                   sp(h=10), *sides),
                               bg=PANEL, ol=LINE2, p=[16, 14, 16, 16]),
                           w=356, pad=[0 if i == 0 else 15, 0, 0, 0]))
    how = [_('A season is 13 weeks: four rallies of two weeks (weeks 1-2, 4-5, 7-8 and 10-11) and the Season Finale in week 12, '
             'one day of stages: double the prize money, half as many points again. Week 13 is the off-season. The best 4 of the 5 count.'),
           _('Every rally is one 20-stage route over three days. Each tier drives a part of it: Rookie the first 8 '
             'stages, Club 12, National 16, Continental 18, World all 20. Everyone drives; some drive more.'),
           _('Every finisher scores: 60 points for the win, 22 for P10, down to 1 for P30, and 10 to 1 for the ten fastest on the '
             'Power Stage. Groups of 30: World one, Continental two, National four, Club eight, Rookie everyone else. Each '
             'group\'s top 5 go up at the season\'s end and its bottom 10 down. A season not driven: 0 points, and down.'),
           _('You start in Rookie with %s of savings; at the opening, drivers are seeded by driver rating, with the start money of '
             'their tier. Pick one sponsor for the season: before each rally it sets you a target and a rival to beat, and pays '
             'you for both. The car keeps its damage, and its repairs are your one bill. You can\'t go broke.') % eur(rules.get('startMoney'))]
    rm = champs.get('rookie-m', {})

    def way(c):
        cars = ', '.join(x['name'] for x in c.get('cars') or [])
        face = col(logo('champ', c.get('key'), 330) or txt(c.get('name', '').upper(), 30, 'bold', WHITE),
                   txt(cars, 15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 10]),
                   txt(_('START HERE  ›'), 18, 'bold', ACC_TEXT, sp=80))
        return size(btn(tab_id(TAB, 'start', 'rookie'), c=face, bg=PANEL, hov=PANEL2, p=[22, 16, 22, 18], ol=LINE2, r=2), w=380,
                    pad=[0, 0, 16, 0])
    # (no licence needed to start: the user, 14 Dec 2026; every medal pays the career instead)
    gate = _panel(_head(_('licences pay'), fg=ACC_TEXT),
                  txt(_('%s IN YOUR CAREER AS IT STARTS') % eur((d.get('medals') or {}).get('money')), 26, 'bold', GOOD) if (d.get('medals') or {}).get('money') else None,
                  txt(_('Every licence medal pays once, those you have won already too: bronze %s, silver %s, gold %s (more in the tiers above).')
                      % tuple(eur(((rules.get('econ') or {}).get('licenceMedals') or {}).get(k)) for k in ('bronze', 'silver', 'gold')),
                      17, 'semi', SOFT, wrap=True),
                  row(sp(fill=1), quiet(tab_id(TAB, 'sub', 'licences'), _('LICENCES  ›'), sz=15), pad=[0, 8, 0, 0]),
                  w=780, bg=PANEL2, pad=[0, 0, 0, 16])
    return col(top, row(*ladder, va='t'), sp(h=18),
               row(size(col(*[row(size(box(None, bg=ACC), w=4, h=18), sp(12), txt(x, 17, 'medium', SOFT, wrap=True, fill=1),
                                  va='t', pad=[0, 0, 0, 12]) for x in how]), w=980), sp(40),
                   col(gate, kicker(_('your first championship')), row(way(rm), pad=[0, 8, 0, 0], va='t')),
                   va='t'))


# ---------------------------------------------------------------------- NEXT RALLY
def _rally_card(ig, d, cr, w):
    """The rally open now: its photo, its name, my part of the route, how long it stays open, DRIVE. Between rallies:
    the next one, and when it opens."""
    now = time.time() * 1000
    s = d.get('season') or {}
    rd = d.get('round')
    me = d.get('me') or {}
    tier = _tier(d)
    colour = TIER_C.get(me.get('tier'), ACC)
    h = 340
    nxt = None if rd else s.get('next')
    shown = rd or nxt or {}
    pic = picture(RALLY_PHOTO.get(shown.get('rally') or '', 'remix'), w, h)
    back = img(pic, w, h) if pic else size(box(None, bg=PANEL2), w=w, h=h)
    if rd:
        mine = rd.get('me') or {}
        pts = mine.get('points') or {}
        status = mine.get('status')
        label = _('SEASON FINALE') if rd.get('finale') else _('RALLY %d OF %d') % (rd.get('no') or 1, len(s.get('rallies') or []) or 5)
        chips = row(chip(label, bg=ACC), sp(8),
                    chip(_('OPEN NOW'), fg=BG, bg=GOOD) if rd.get('status') == 'open' else chip(_('CLOSED'), bg=PANEL2))
        ev = cr.round_event()
        try:
            from . import ig_comp
            action = ig_comp.event_action(ig, ev, now) if ev else None
        except Exception:
            action = None
        if status == 'finished':
            result = col(kicker(_('your result'), fg=SOFT), txt('P%s' % (mine.get('pos') or '?'), 64, 'bold', WHITE, sh=True),
                         txt(_('%d PTS') % pts['pts'] + (_('  ·  POWER STAGE +%d') % pts['power'] if pts.get('power') else ''),
                             16, 'bold', GOOD, sp=80, sh=True) if pts else None, al='r')
        elif status == 'dnf':
            result = col(kicker(_('your result'), fg=SOFT), txt(_('DNF'), 64, 'bold', BAD, sh=True), al='r')
        elif status == 'running':
            result = col(kicker(_('in progress'), fg=SOFT), txt('%d / %d' % (mine.get('done', 0), rd.get('stages') or 0), 56, 'bold', WHITE, sh=True), al='r')
        else:
            result = None
        right = col(sp(h=1, fill=1), result, sp(h=10) if result else None,
                    col(action, al='r') if action else None if status in ('finished', 'dnf')
                    else txt(_('Open RALLIES to drive it'), 16, 'medium', SOFT, sh=True),
                    txt(_('CLOSES IN %s') % _left(rd['closes'] - now), 15, 'bold', SOFT, sp=120, sh=True, pad=[0, 8, 0, 0]),
                    al='r', va='f')
        words = col(chips, sp(h=1, fill=1), txt((rd.get('rally') or '').upper(), 78, 'bold', WHITE, sh=True),
                    txt(_('%d STAGES  ·  %s  ·  %s') % (rd.get('stages') or 0, _days(rd.get('days')).upper(),
                                                       _n(rd.get('drivers') or 0, _('%d DRIVER SO FAR'), _('%d DRIVERS SO FAR'))),
                        17, 'bold', SOFT, sp=120, sh=True),
                    va='f')
    else:
        label = _('NEXT RALLY') if nxt else _('THE SEASON IS OVER')
        side = next((x for x in d.get('sides') or [] if x.get('status') == 'open'), None)
        words = col(row(chip(label, bg=PANEL2), sp(8),
                        chip(_('THIS WEEK: %s') % (side.get('name') or '').upper(), fg=BG, bg=GOOD) if side else None),
                    sp(h=1, fill=1),
                    txt((nxt or {}).get('rally', '').upper() or _('SEE YOU NEXT SEASON'), 78, 'bold', WHITE, sh=True),
                    txt(_('RALLY %d  ·  OPENS %s') % (nxt['no'], _when(nxt['opens'], '%a %d %b %H:%M')) if nxt else '', 17, 'bold', SOFT, sp=120, sh=True),
                    va='f')
        right = col(sp(h=1, fill=1), kicker(_('opens in'), fg=SOFT),
                    txt(_left(nxt['opens'] - now), 48, 'bold', WHITE, sh=True), al='r', va='f') if nxt else None
    card = size(stack(back, row(words, sp(fill=1), right, pad=[28, 24, 28, 24], va='f')), w=w, h=h)
    upto = tier.get('stages') or 20
    strip = box(col(_head(_('your route  ·  %s drives ss1 to ss%d of %d') % ((me.get('tierName') or ''), upto,
                                                                             ((d.get('rules') or {}).get('route') or {}).get('stages', 20)),
                          txt(_('S: SERVICE PARK'), 13, 'bold', MUTED, sp=80)),
                    _route_strip(d.get('rules') or {}, upto, colour)),
                bg=PANEL, ol=LINE2, p=[22, 14, 22, 16])
    return col(card, size(strip, w=w))


def _secs(ms):
    """A gap: '4.2 S', '1:04.2'."""
    s = abs(ms or 0) / 1000.0
    return '%d:%04.1f' % (int(s // 60), s % 60) if s >= 60 else _('%.1f S') % s


def _offers(d, w):
    """The season's three sponsor offers, side by side: what each asks (as the next rally would have it) and pays."""
    so = d.get('sponsor') or {}
    cw = (w - 44 - 2 * 14) // 3
    cards = []
    for i, o in enumerate(so.get('offers') or []):
        pay = o.get('pay') or {}
        colour = OFFER_C.get(o.get('offer'), ACC)
        face = col(row(logo('sponsor', o.get('key'), 190) or txt((o.get('name') or '').upper(), 20, 'bold', WHITE), sp(fill=1),
                       chip((o.get('offerName') or '').upper(), fg=BG, bg=colour), va='c'),
                   kicker(_('target, as you stand now'), pad=[0, 12, 0, 0]),
                   txt(_('P%d OR BETTER') % (o.get('target') or 1), 36, 'bold', WHITE),
                   row(txt(_('Target met'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('target'), True), 18, 'bold', GOOD), pad=[0, 10, 0, 0]),
                   row(txt(_('Rival beaten'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('rival'), True), 18, 'bold', GOOD), pad=[0, 4, 0, 0]),
                   row(txt(_('Each finish'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('finish'), True), 18, 'bold', GOOD), pad=[0, 4, 0, 12]),
                   txt(_('SIGN  ›'), 18, 'bold', ACC_TEXT, sp=80))
        cards.append(size(btn(tab_id(TAB, 'sign', o.get('key')), c=face, bg=BLACK, hov=PANEL2, ol=colour, p=[18, 14, 18, 14], r=2, al='f'), w=cw,
                          pad=[0 if i == 0 else 14, 0, 0, 0]))
    return _panel(row(txt(_('PICK YOUR SPONSOR'), 34, 'bold', WHITE), sp(16), kicker(_('one for the whole season  ·  %s') % (so.get('season') or '')), va='c',
                      pad=[0, 0, 0, 4]),
                  txt(_('It pays your entries. Before each rally it sets you a target and a rival: a harder target pays more, and a miss costs '
                        'nothing.'), 16, 'medium', FG2, wrap=True, pad=[0, 0, 0, 14]),
                  row(*cards, va='t'), w=w, bg=PANEL2, pad=[0, 0, 0, 14])


def _goals(d, w):
    """The sponsor's two goals for the rally: the target and the rival, what each pays, and how they went."""
    so = d.get('sponsor') or {}
    g = so.get('goal') or {}
    signed = so.get('signed') or {}
    pay = signed.get('pay') or {}
    last = so.get('last') or {}                  # (between rallies: how the last one's went)
    half = (w - GAP) // 2

    def mark(v):
        return None if v is None else chip(_('DONE'), fg=BG, bg=GOOD) if v else chip(_('MISSED'), bg=BAD)
    target = g.get('target')
    tbox = _panel(_head(_('your target'), logo('sponsor', signed.get('key'), 120) if signed else None),
                  row(txt(_('P%d OR BETTER') % target if target else _('SET AS THE RALLY OPENS') if signed else _('PICK A SPONSOR FIRST'),
                          44 if target else 28, 'bold', WHITE), sp(fill=1), mark(last.get('targetMet') if last else None), va='c'),
                  txt(_('Your pace says P%d of %d.') % (g.get('expected') or 1, g.get('field') or 1) if target else
                      _('Last rally: P%d or better.') % last['target'] if last.get('target') else
                      _('Worked out from your pace against your group.'), 16, 'semi', SOFT, pad=[0, 4, 0, 0]),
                  txt(_('%s when you do it') % eur(pay.get('target'), True) if signed else '', 17, 'bold', GOOD, pad=[0, 8, 0, 0]), w=half)
    rv = g.get('rival')
    if rv:
        sc = rv.get('score') or {}
        gap = g.get('gap')
        if last:
            line = _('Last rally: a draw.') if last.get('rivalBeaten') is None else \
                (_('Last rally they stayed away: the driver closest to your pace stood in.') if last.get('standIn') else
                 _('Last rally you finished ahead.') if last.get('rivalBeaten') else _('Last rally they finished ahead.'))
        elif gap:
            line = (_('You lead by %s after SS%d.') if gap['ms'] < 0 else _('You are %s behind after SS%d.')) % (_secs(gap['ms']).lower(), gap['stages'])
        elif rv.get('started'):
            line = _('They have set their times: go and beat them.')
        else:
            line = _('Not started yet. If they stay away, the driver closest to your pace stands in.')
        rbox = _panel(_head(_('your rival'), txt(_('THIS SEASON  %d - %d') % (sc.get('me', 0), sc.get('them', 0)), 16, 'bold', WHITE, sp=60)),
                      row(txt(_('BEAT %s') % (rv.get('name') or '').upper(), 44 if len(rv.get('name') or '') < 13 else 30, 'bold', WHITE, wrap=True, fill=1),
                          mark(last.get('rivalBeaten') if last else None), va='c'),
                      txt(line, 16, 'semi', (GOOD if gap['ms'] < 0 else SLOW) if gap and not last else SOFT, wrap=True, pad=[0, 4, 0, 0]),
                      txt(_('%s when you finish ahead') % eur(pay.get('rival'), True) if signed else '', 17, 'bold', GOOD, pad=[0, 8, 0, 0]), w=half)
    else:
        rbox = _panel(_head(_('your rival')), txt(_('NOBODY YET'), 28, 'bold', WHITE),
                      txt(_('The driver in your group closest to your pace, for the whole season.'), 16, 'semi', SOFT, wrap=True, pad=[0, 4, 0, 0]), w=half)
    return row(tbox, sp(GAP), rbox, va='t')


def _repairs(d, car, w=200, label_w=110):
    """A car's parts that aren't new: each one's life, and its price to mend it; all of them at once."""
    q = car.get('repair') or {}
    lines = sorted(q.get('lines') or [], key=lambda x: x.get('life') or 0)
    if not lines:
        return txt(_('AS NEW'), 18, 'bold', GOOD, sp=80)
    locked = bool(car.get('listed'))
    free = (d.get('me') or {}).get('spendable') or 0
    rows = []
    for i, x in enumerate(lines):
        pay = x.get('pay', x['cost'])                     # (less the garage cards in hand: the STORE's)
        can = not locked and pay <= free
        rows.append(row(size(txt(part_name(x['part']).upper(), 15, 'bold', FG2, sp=60), w=label_w), _bar(x['life'], w),
                        size(txt(' %d %%' % round(x['life']), 16, 'bold', WHITE), w=70),
                        quiet(tab_id(TAB, 'fix', '%s:%s' % (car['id'], x['part'])), _('MEND  ·  %s') % eur(pay), sz=14) if can else
                        txt(eur(pay), 15, 'bold', MUTED),
                        txt('  ' + _('card %s') % eur(pay - x['cost'], True), 14, 'bold', GOOD) if pay < x['cost'] else None, va='c', pad=[0, 0 if i == 0 else 8, 0, 0]))
    if len(lines) > 1 and not locked and q.get('pay', q.get('total') or 0) <= free:
        rows.append(row(quiet(tab_id(TAB, 'repair', car['id']), _('MEND IT ALL  ·  %s') % eur(q.get('pay', q.get('total'))), sz=15), pad=[0, 12, 0, 0]))
    if car.get('patch'):
        rows.append(txt(_('You can\'t pay for the worst of it, so the mechanics patch it up to %d %% for free as you start.')
                        % (((d.get('rules') or {}).get('econ') or {}).get('patch') or 40), 15, 'semi', SLOW, wrap=True, pad=[0, 10, 0, 0]))
    else:
        rows.append(txt(_('What you don\'t mend starts the next rally as it is. You can mend it at the Service Park too, by the minute.'), 14, 'medium',
                        MUTED, wrap=True, pad=[0, 10, 0, 0]))
    return col(*rows)


def _no_car(d, w):
    """No car to race: buy one, or the sponsor's loan car when there isn't the money."""
    loan = (d.get('me') or {}).get('loan')
    return _panel(_head(_('your car')), txt(_('NO CAR'), 34, 'bold', BAD),
                  txt(_('Your sponsor lends you the %s until you can buy one, or the season ends.') % _car_name(d, loan) if loan else
                      _('Buy one new from the showroom, or used at the auction house.'), 17, 'medium', FG2, wrap=True),
                  row(primary(tab_id(TAB, 'loan', '1'), _('TAKE THE LOAN CAR'), sz=16, p=[20, 8, 20, 8]) if loan else
                      primary(tab_id(TAB, 'sub', 'garage'), _('SHOWROOM'), sz=16, p=[20, 8, 20, 8]), sp(10),
                      quiet(tab_id(TAB, 'sub', 'auctions'), _('AUCTION HOUSE'), sz=16), pad=[0, 12, 0, 0]), w=w)


def next_event(ig, d, cr):
    """NEXT RALLY: the sponsor to pick (once a season), the rally open now (or next) with DRIVE, its target and rival, my
    car and its repairs; on the right this rally's money, where I stand, the season, the press and the news."""
    me = d.get('me') or {}
    tier = _tier(d)
    car = cr.active_car()
    so = d.get('sponsor') or {}
    left = [_offers(d, LEFT_W) if so.get('offers') else None, _rally_card(ig, d, cr, LEFT_W), sp(h=14), _goals(d, LEFT_W), sp(h=14)]
    if car:
        left.append(_panel(_head(_('your car'), _more('garage', _('GARAGE  ›'))),
                           row(_car_pic(car.get('car'), 360, 203), sp(22),
                               col(txt(car['name'].upper(), 26, 'bold', WHITE, wrap=True),
                                   txt(_chassis(car) or SOURCE.get(car.get('source'), ''), 14, 'bold', MUTED, sp=60, pad=[0, 2, 0, 12]),
                                   _repairs(d, car), fill=1), va='t'), w=LEFT_W))
    else:
        left.append(_no_car(d, LEFT_W))
    # the right: what the rally is worth, the press, where I stand, the season, the news
    rd = d.get('round') or {}
    pay = (so.get('signed') or {}).get('pay') or {}
    lines = [(_('Prize money, for the top fifteen'), eur(tier.get('finalePurse') if rd.get('finale') else tier.get('purse'))), (_('A finish'), eur(tier.get('finish'))),
             (_('The target'), eur(pay.get('target')) if pay else '-'), (_('The rival'), eur(pay.get('rival')) if pay else '-'),
             (_('Service Park'), _('%s a minute') % eur(tier.get('service'))), (_('The truck, if you retire'), eur(tier.get('recovery')))]
    why = ((cr.round_event() or {}).get('budget') or {}).get('why')
    right = [_panel(_head(_('this rally\'s money')),
                    *[row(txt(k, 16, 'semi', FG2, fill=1), txt(v, 16, 'bold', GOOD if i < 4 else WHITE), pad=[0, 0 if i == 0 else 6, 0, 0])
                      for i, (k, v) in enumerate(lines)],
                    txt(_('No entry fee: your sponsor pays it.'), 14, 'medium', MUTED, pad=[0, 8, 0, 0]),
                    txt(why, 15, 'semi', BAD, wrap=True, pad=[0, 8, 0, 0]) if why else None, w=RIGHT_W), sp(h=14)]
    perks = (d.get('store') or {}).get('perks') or []
    if perks:                                    # (the STORE's cards in hand: they work by themselves)
        right += [_panel(_head(_('your cards'), _more('store', _('STORE  ›'))), *_perk_rows(perks[:4]),
                         txt(_('and %d more') % (len(perks) - 4), 14, 'bold', MUTED, pad=[0, 8, 0, 0]) if len(perks) > 4 else None, w=RIGHT_W), sp(h=14)]
    pr = cr.open_press()
    if pr:
        right += [size(btn(tab_id(TAB, 'sub', 'press'), c=row(txt(_('THE PRESS HAS QUESTIONS'), 16, 'bold', WHITE, sp=80), sp(fill=1),
                                                              txt(_('ANSWER  ›'), 15, 'bold', FG2, sp=80), va='c'),
                           bg=PANEL2, hov=LINE2, ol=LINE2, p=[22, 12, 22, 12]), w=RIGHT_W), sp(h=14)]
    right += [_panel(_head(_('the championship'), _more('standings', _('ALL  ›'))), _standings_rows(d.get('standings') or [], 8, 'hqst'),
                     w=RIGHT_W), sp(h=14),
              _panel(_head(_('the season'), _more('calendar', _('CALENDAR  ›'))), _week_strip(d, RIGHT_W - 44), *_season_rows(d), w=RIGHT_W), sp(h=14)]
    news = d.get('news') or []
    right.append(_panel(_head(_('news')), *([row(size(txt(_when(n['at'], '%d %b'), 14, 'bold', MUTED), w=70),
                                                 txt(n['text'], 15, 'semi', SOFT, wrap=True, fill=1), sp(8),
                                                 txt(eur(n['amount'], True), 15, 'bold', GOOD if n['amount'] > 0 else BAD) if n.get('amount') else None,
                                                 pad=[0, 0 if i == 0 else 8, 0, 0], va='t') for i, n in enumerate(news[:5])]
                                            or [empty(_('Nothing yet.'))]), w=RIGHT_W))
    return row(col(*left), sp(GAP), col(*right), va='t')


SIDE_LABEL = {'test': _('TEST DAY'), 'fanshow': _('FAN SHOW'), 'sponsor': _('SPONSOR DAY'), 'weekend': _('WEEKEND WARRIORS')}


def _side_res(x):
    """A side event's line for me: (words, colour)."""
    mine = x.get('me') or {}
    if mine.get('earned'):
        return (('P%s  ·  ' % mine['pos']) if mine.get('pos') else '') + eur(mine['earned']), GOOD
    if mine.get('pos'):
        return 'P%s' % mine['pos'], WHITE
    if mine.get('status') == 'dnf':
        return _('DNF'), BAD
    if mine.get('status') in ('running', 'finished'):
        return _('RUNNING') if mine['status'] == 'running' else _('FINISHED'), GOOD
    return (_('NOW') if x.get('status') == 'open' else '-'), GOOD if x.get('status') == 'open' else WHITE


def _season_rows(d):
    out = []
    for x in d.get('sides') or []:                  # (the off weeks' side events, among the rallies by date)
        res, fg = _side_res(x)
        out.append((x['opens'], row(size(txt('·', 18, 'bold', MUTED), w=34),
                                   col(txt((x.get('name') or '').upper(), 15, 'bold', WHITE if x.get('status') == 'open' else FG2),
                                       txt(_when(x['opens'], '%d %b') + ' - ' + _when(x['closes'] - 1, '%d %b') + '  ·  ' + _('NO POINTS'),
                                           12, 'bold', MUTED, sp=40),
                                       fill=1),
                                   txt(res, 15, 'bold', fg), va='c', pad=[0, 8, 0, 0])))
    for i, c in enumerate(d.get('calendar') or []):
        mine = c.get('me') or {}
        pts = (mine.get('points') or {}).get('pts')
        res = ('P%s' % mine['pos']) if mine.get('pos') else _('DNF') if mine.get('status') == 'dnf' else \
            _('NOW') if c.get('status') == 'open' else '-'
        out.append((c['opens'], row(size(txt(_('F') if c.get('finale') else '%d' % c['no'], 18, 'bold', ACC_TEXT if c.get('finale') else MUTED), w=34),
                                    col(txt((c.get('rally') or '').upper(), 17, 'bold', WHITE if c.get('status') == 'open' else SOFT),
                                        txt(_when(c['opens'], '%d %b') + ' - ' + _when(c['closes'], '%d %b'), 13, 'bold', MUTED, sp=40), fill=1),
                                    txt(res, 18, 'bold', GOOD if c.get('status') == 'open' and not mine else WHITE), sp(14),
                                    size(txt(('%d' % pts) if pts is not None else '', 16, 'bold', SOFT, j=2), w=40),
                                    va='c', pad=[0, 8, 0, 0])))
    if not any(o for o in d.get('calendar') or []):
        return [empty(_('No rallies yet.'))]
    return [r for _at, r in sorted(out, key=lambda o: o[0])]


def _standings_rows(rows, n, sid):
    lines, pinned = [], None
    for r in rows:
        zone = r.get('zone')
        fg = WHITE if r.get('me') else SOFT
        line = row(size(box(None, bg=GOOD if zone == 'up' else BAD if zone == 'down' else '-'), w=4, h=24), sp(8),
                   size(txt('%d' % r['pos'], 17, 'bold', ACC_TEXT if r['pos'] == 1 else MUTED, j=2), w=34), sp(12),
                   txt(r.get('name') or '', 17, 'bold' if r.get('me') else 'semi', fg, fill=1),
                   size(txt(_('%d W') % r.get('wins', 0) if r.get('wins') else '', 15, 'bold', MUTED, j=2), w=50),
                   size(txt(_n(r.get('rounds', 0), _('%d rally'), _('%d rallies')), 15, 'semi', MUTED, j=2), w=90),
                   size(txt('%d' % r.get('points', 0), 18, 'bold', fg, j=2), w=60), va='c')
        lines.append(line_row(line, r.get('me'), fid='%s:%d' % (sid, r['pos'])))
        if r.get('me') and r['pos'] > n:
            pinned = line_row(line, True, fid='%s:me' % sid)
    if not lines:
        return empty(_('Nobody has driven a rally yet.'))
    return sheet(lines, n, sid, pinned)


def _side_cards(ig, d, cr, now):
    """The off weeks' side events, one card each: what it is, its week, what it pays, mine; Weekend Warriors' (open Friday to Sunday)
    with REGISTER (one of the two)."""
    sides = d.get('sides') or []
    if not sides:
        return None
    n = len(sides)
    cw, ph = (PAGE_W - 15 * (n - 1)) // n, 150
    cards = []
    for i, x in enumerate(sides):
        open_ = x.get('status') == 'open'
        sp_ = x.get('sponsor') or {}
        pic = picture(RALLY_PHOTO.get(x.get('rally') or '', 'remix'), cw, ph)
        back = img(pic, cw, ph) if pic else size(box(None, bg=PANEL2), w=cw, h=ph)
        top = row(chip(SIDE_LABEL.get(x.get('kind'), ''), bg=_hex(sp_.get('color')) if sp_ else (ACC if open_ else BLACK)), sp(fill=1),
                  chip(_('OPEN NOW'), fg=BG, bg=GOOD) if open_ else chip(_('WEEK %d') % x.get('week', 0), bg=BLACK))
        face = size(stack(back, col(top, sp(h=1, fill=1), txt((x.get('title') or '').upper(), 28, 'bold', WHITE, sh=True),
                                    txt((x.get('rally') or '').upper() + '  ·  ' + _when(x['opens'], '%d %b') + ' - ' + _when(x['closes'] - 1, '%d %b'),
                                        14, 'bold', SOFT, sp=80, sh=True), pad=[14, 12, 14, 12], va='f')), w=cw, h=ph)
        res, fg = _side_res(x)
        lines = [txt(x.get('about') or '', 14, 'medium', FG2, wrap=True),
                 txt(x.get('pay') or '', 14, 'bold', GOOD, wrap=True, pad=[0, 6, 0, 0])]
        if open_ and not (x.get('me') or {}).get('status'):
            lines.append(txt(_('Open RALLIES to drive it, in a historic car of your tier\'s class.'), 14, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]))
        elif x.get('status') == 'upcoming':
            lines.append(txt(_('OPENS IN %s') % _left(x['opens'] - now), 14, 'bold', MUTED, pad=[0, 6, 0, 0]))
        body = box(col(row(txt(res, 20, 'bold', fg), sp(fill=1), txt(_n(x.get('stages') or 0, _('%d stage'), _('%d stages')), 14, 'bold', MUTED),
                           va='c'), *lines),
                   bg=PANEL, ol=WHITE if open_ else LINE2, p=[14, 10, 14, 12])
        cards.append(size(col(face, body), w=cw, pad=[0 if i == 0 else 15, 0, 0, 0]))
    return col(row(kicker(_('the off weeks  ·  side events')), sp(fill=1),
                   txt(_('NO POINTS, ONLY MONEY. HARDCORE MODE, THE CAR\'S DAMAGE IN AND OUT.'), 13, 'bold', MUTED, sp=60),
                   va='c', pad=[0, 0, 0, 10]),
               row(*cards, va='t'))


# ---------------------------------------------------------------------- STANDINGS
def standings(ig, d, cr, m):
    rules = d.get('rules') or {}
    mine = (d.get('me') or {}).get('champ')
    pick = m.get('stchamp') or mine
    grid = []                                     # (the five championships, one a tier, World first)
    cells = []
    for c in reversed(rules.get('champs') or []):
        here = c['key'] == pick
        face = logo('champ', c['key'], 290) or txt(c['name'].upper(), 18, 'bold', WHITE if here else FG2, sp=60)
        cells.append(size(btn(tab_id(TAB, 'stchamp', c['key']), c=col(face, txt(_('YOURS') if c['key'] == mine else ' ', 12, 'bold', ACC_TEXT, sp=120, pad=[6, 0, 0, 0])),
                              bg=PANEL2 if here else '-', hov=PANEL2, ol=WHITE if here else LINE2, olw=2 if here else 1, p=[4, 4, 4, 6], r=2),
                          w=300, pad=[0 if not cells else 18, 0, 0, 0]))
    grid.append(row(*cells))
    # (a championship of more than 30: its groups, a tab each; mine opens on my group)
    me = d.get('me') or {}
    grp = m.get('stgrp') or (me.get('grp') if pick == mine else 1) or 1
    if pick == mine and grp == (me.get('grp') or 1):
        rows = d.get('standings') or []
        groups = d.get('groups') or []
    else:
        data = cr.standings_of(pick, grp) or {}
        rows = [dict(r, me=r.get('steamId') == me.get('steamId')) for r in data.get('standings') or []]
        groups = data.get('groups') or []
    gtabs = tabs(tab_id(TAB, 'stgrp'), [(str(g['grp']), _('GROUP %s') % g['name'], g['n']) for g in groups], str(grp), count_bg=LINE2,
                 pad=[0, 0, 0, 12]) if len(groups) > 1 else None
    z = d.get('zones') or {}
    c = _champ(d, pick)
    t = _tier(d, c.get('tier'))
    legend = col(_head(_('how it ends')),
                 txt(_('At the season\'s end, of everyone in the group (a season not driven: 0 points):'),
                     16, 'semi', SOFT, wrap=True, pad=[0, 0, 0, 8]),
                 row(size(box(None, bg=GOOD), w=4, h=20), txt(_('  the top 5 of a group go up') if t.get('groups') else _('  the top %d of the tier go up') % (t.get('up') or 0),
                                                              16, 'semi', SOFT), va='c') if t.get('up') else None,
                 row(size(box(None, bg=BAD), w=4, h=20), txt(_('  the bottom 10 of a group go down'),
                                                             16, 'semi', SOFT), va='c', pad=[0, 6, 0, 0]) if t.get('down') else None,
                 txt(_('No rally driven all season: a tier down. Empty seats go to the best of the tier below.') if t.get('down') else
                     _('Nobody goes down from Rookie.'), 15, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]),
                 txt(_('Points: %s, then one less a place to P%d: every finisher scores, a retirement nothing. The Power Stage: %s. '
                       'The Season Finale: half as many again. The best %d of %d count.') % (
                     '-'.join(str(x) for x in ((rules.get('points') or {}).get('table') or [])[:11]),
                     len((rules.get('points') or {}).get('table') or []),
                     '-'.join(str(x) for x in rules.get('power') or []),
                     rules.get('best') or 4, rules.get('rallies') or 5), 15, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                 txt(_('Groups of %d, dealt by driver rating each season; points, prize money, promotion, targets and rivals are a '
                       'group\'s.') % ((rules.get('groups') or {}).get('max') or 30),
                     15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]),
                 txt(_('Your group now: %d up, %d down, of %d.') % (z.get('up', 0), z.get('down', 0), z.get('classified', 0)),
                     15, 'bold', FG2, pad=[0, 10, 0, 0]) if pick == mine else None,
                 sp(h=16),
                 _head(_('the championship')),
                 txt((t.get('name') or '').upper(), 16, 'bold', TIER_C.get(c.get('tier'), ACC), sp=100),
                 txt(_('%d stages a rally  ·  cars: %s') % (t.get('stages') or 0, ', '.join(x['name'] for x in c.get('cars') or []) or '-'),
                     15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]))
    return col(*grid, sp(h=14), row(_panel(_head(_('the standings')), gtabs, _standings_rows(rows, 16, 'st:%s:%s' % (pick, grp)), w=LEFT_W),
                                     sp(GAP), _panel(legend, w=RIGHT_W), va='t'))


# ---------------------------------------------------------------------- GARAGE
def _story(c):
    st = c.get('story') or {}
    bits = [_('%d km') % (c.get('km') or 0), _n(c.get('rounds') or 0, _('%d rally'), _('%d rallies'))]
    if st.get('wins'):
        bits.append(_n(st['wins'], _('%d win'), _('%d wins')))
    if st.get('podiums'):
        bits.append(_n(st['podiums'], _('%d podium'), _('%d podiums')))
    return '  ·  '.join(bits)


def garage(ig, d, cr, m):
    """GARAGE: my cars (each part's life and price, race, sell), used cars, the money, my championship; the showroom under it."""
    me = d.get('me') or {}
    lots = {x['id']: x for x in (d.get('auction') or {}).get('lots') or []}
    cards = []
    for c in d.get('cars') or []:
        acts = []
        listed = c.get('listed')
        own = c.get('source') in OWNED
        if listed:
            lot = lots.get(listed) or {}
            acts.append(quiet(tab_id(TAB, 'sub', 'auctions'), _('SEE THE LOT  ›'), sz=15, pad=[0, 0, 8, 0]))
            if lot and not lot.get('bids'):
                acts.append(quiet(tab_id(TAB, 'withdraw', listed), _('WITHDRAW'), sz=15))
        else:
            if c.get('fits') and not c.get('active'):
                acts.append(quiet(tab_id(TAB, 'select', c['id']), _('RACE THIS CAR'), sz=15, pad=[0, 0, 8, 0]))
            if own:
                acts.append(quiet(tab_id(TAB, 'auctionit', c['id']), _('AUCTION IT'), sz=15, pad=[0, 0, 8, 0]))
                acts.append(quiet(tab_id(TAB, 'sell', c['id']), _('SELL NOW  ·  %s') % eur(c.get('house')), sz=15))
            elif c.get('source') == 'rent':
                acts.append(quiet(tab_id(TAB, 'return', c['id']), _('GIVE BACK'), sz=15))
        est = c.get('estimate') or {}
        chips = row(chip(_('RACING'), bg=ACC) if c.get('active') else None, sp(8) if c.get('active') else None,
                    chip(_('AT AUCTION'), fg=BG, bg=SLOW) if listed else None, sp(8) if listed else None,
                    chip(SOURCE.get(c.get('source'), ''), bg=PANEL2), sp(8),
                    chip(_('OFF WEEKS'), fg=BG, bg=GOOD) if c.get('historic') else chip(_('COLLECTION'), bg=PANEL2) if not c.get('fits') else None, va='c')
        worth = col(kicker(_('auction estimate')), txt('%s - %s' % (eur(est['lo']), eur(est['hi'])), 22, 'bold', WHITE), al='r') \
            if own and est.get('lo') else col(kicker(_('to borrow')), txt(_('%s an event') % eur(c.get('rent')), 22, 'bold', WHITE), al='r') if c.get('rent') else None
        body = col(row(col(txt(c['name'].upper(), 28, 'bold', WHITE), txt('  ·  '.join(x for x in (c.get('cls'), _chassis(c), _story(c)) if x), 14, 'bold',
                                                                           MUTED, sp=40)), sp(fill=1), worth, va='t'),
                   size(chips, pad=[0, 8, 0, 14]), _repairs(d, c),
                   row(*acts, pad=[0, 14, 0, 0]) if acts else None, fill=1)
        cards.append(_panel(row(_car_pic(c.get('car'), 400, 225), sp(22), body, va='t'), w=LEFT_W, pad=[0, 0, 0, 14]))
    if not cr.active_car():
        cards.append(size(_no_car(d, LEFT_W), pad=[0, 0, 0, 14]))
    # the money: what is in hand, the season's in and out
    money = d.get('money') or {}
    names = careerdata.LEDGER_NAMES
    sums = [(names.get(r['kind'], r['kind']), r.get('amount') or 0) for r in money.get('season') or [] if r.get('kind') not in ('start', 'adjust')]
    net = sum(v for _n2, v in sums)
    top = max([abs(v) for _n2, v in sums] or [1]) or 1

    def bars(xs, fg):
        return [row(size(txt(n, 15, 'semi', SOFT), w=210), _bar(abs(v), RIGHT_W - 44 - 330, 8, fg=fg, of=top), size(txt(eur(v, True), 15, 'bold', fg, j=2), w=110),
                    va='c', pad=[0, 6, 0, 0]) for n, v in xs[:6]]
    moneyp = _panel(_head(_('money')),
                    row(txt(eur(me.get('money')), 50, 'bold', WHITE), sp(14), kicker(_('%s this season') % eur(net, True), fg=GOOD if net >= 0 else BAD), va='c'),
                    *bars(sorted([x for x in sums if x[1] > 0], key=lambda x: -x[1]), GOOD), *bars(sorted([x for x in sums if x[1] < 0], key=lambda x: x[1]), BAD),
                    txt(_('Repairs are your one bill, and you never go below zero. What you keep buys your next car.'), 14, 'medium', MUTED, wrap=True,
                        pad=[0, 10, 0, 0]), w=RIGHT_W)
    mine_lots = [x for x in lots.values() if x.get('tier') == me.get('tier')]
    used = size(btn(tab_id(TAB, 'sub', 'auctions'), c=col(kicker(_('used cars  ·  damage and all')), txt(_('THE AUCTION HOUSE  ›'), 28, 'bold', WHITE),
                                                           txt(_n(len(mine_lots), _('%d lot in your tier now'), _('%d lots in your tier now')), 15, 'medium', FG2)),
                    bg=PANEL2, hov=LINE2, ol=LINE2, p=[22, 14, 22, 16], r=2, al='f'), w=RIGHT_W, pad=[0, 14, 0, 0])
    st = d.get('store') or {}
    packs = size(btn(tab_id(TAB, 'sub', 'store'), c=col(kicker(_('packs  ·  bronze, silver, gold')), txt(_('THE STORE  ›'), 28, 'bold', WHITE),
                                                         txt(_('Any car of the game, from %s a pack') % eur(min([p.get('price') or 0 for p in st.get('packs') or []] or [0])), 15, 'medium', FG2)),
                     bg=PANEL2, hov=LINE2, ol='FFD60A', p=[22, 14, 22, 16], r=2, al='f'), w=RIGHT_W, pad=[0, 14, 0, 0])
    # my championship (one a tier: it changes only by promotion and relegation) and my off weeks' historic class
    hist = me.get('historic') or {}
    champp = _panel(_head(_('your championship')),
                    row(logo('champ', me.get('champ'), 240) or txt((me.get('champName') or '').upper(), 20, 'bold', WHITE), sp(fill=1),
                        chip(_('GROUP %s') % (me.get('group') or 'A'), bg=PANEL2), va='c'),
                    txt(_('Off weeks: %s, in a historic car of your own, or one borrowed from the showroom below.') % (hist.get('name') or ''), 14,
                        'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]), w=RIGHT_W, pad=[0, 14, 0, 0])
    return row(col(*cards), sp(GAP), col(moneyp, packs, used, champp), va='t')


# ---------------------------------------------------------------------- the STORE (its packs; under GARAGE)
PACK_C = {'bronze': 'C8814A', 'silver': 'C9CED6', 'gold': 'FFD60A'}
GRADE_C = {'common': 'A1A1AA', 'rare': '5BA8FF', 'epic': 'BF5AF2'}
GRADE = {'common': _('COMMON'), 'rare': _('RARE'), 'epic': _('EPIC')}
STATE = {'new': _('BRAND NEW'), 'wreck': _('A WRECK'), 'worn': _('WORN'), 'good': _('IN GOOD SHAPE'), 'works': _('EX-WORKS')}
CARD_NAME = {'cash': _('CASH'), 'garage': _('GARAGE'), 'service': _('SERVICE PARK'), 'truck': _('RECOVERY TRUCK'), 'dealer': _('SHOWROOM'),
             'borrow': _('HISTORIC CAR'), 'contract': _('BETTER CONTRACT'), 'car': _('A CAR')}


def _card_words(c, m=1):
    """A card's big words and what it does. m: the tier's, for a card of the rules (its € before the tier)."""
    k, pct, left = c.get('kind'), c.get('pct') or 100, c.get('left') or 0
    if k == 'cash':
        return eur((c.get('amount') or 0) * m), _('Yours at once.')
    if k in ('garage', 'dealer'):
        return _('-%d %%') % pct, (_('Off your garage repairs, until it has saved you %s.') if k == 'garage' else
                                   _('Off new cars at the showroom, until it has saved you %s.')) % eur(left * m)
    if k == 'service':
        return _('%d MIN FREE') % left, _('The first minutes of repairs at your next Service Parks cost nothing.')
    if k == 'truck':
        return _('FREE'), _('Your next retirement\'s truck costs nothing.') if left == 1 else _('The trucks of your next %d retirements cost nothing.') % left
    if k == 'borrow':
        return _('FREE'), _('The next off-week event in a borrowed historic car costs nothing to start.') if left == 1 else \
            _('The next %d off-week events in a borrowed historic car cost nothing to start.') % left
    return '+%d %%' % pct, _('On all your sponsor pays, for the next rally you start and finish.') if left == 1 else \
        _('On all your sponsor pays, for the next %d rallies you start and finish.') % left


def _pack_card(c, w, h, turned, i):
    """One card of the pack just opened: face down (a click turns it), or what it is."""
    if not turned:
        back = col(sp(h=1, fill=1), txt('?', 110, 'bold', WHITE, j=1), txt(_('TURN IT'), 15, 'bold', FG2, sp=160, j=1), sp(h=1, fill=1), va='f', al='f')
        return size(btn(tab_id(TAB, 'turn', str(i)), c=back, bg=BLACK, hov=PANEL2, ol=WHITE, olw=2, p=[14, 14, 14, 14], r=2, al='f', va='f'), w=w, h=h)
    colour = GRADE_C.get(c.get('grade'), FG2)
    head = row(chip(GRADE.get(c.get('grade'), ''), fg=BG, bg=colour), sp(fill=1), kicker(CARD_NAME.get(c.get('kind'), '')), va='c')
    if c.get('kind') == 'car':
        face = col(head, sp(h=8), _car_pic(c.get('car'), w - 32, 130), txt((c.get('name') or '').upper(), 24, 'bold', WHITE, wrap=True, pad=[0, 8, 0, 0]),
                   txt(STATE.get(c.get('state'), '') + '  ·  ' + _('WORTH %s') % eur(c.get('guide')), 14, 'bold', BAD if c.get('state') == 'wreck' else GOOD, sp=40),
                   sp(h=8), _parts(c.get('condition'), w - 190, 90),
                   txt(_('To mend: %s. It is in your garage.') % eur(c['bill']) if c.get('bill') else _('It is in your garage.'), 14, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]))
    else:
        big, what = _card_words(c)
        face = col(head, sp(h=1, fill=1), txt(big, 54 if len(big) < 8 else 36, 'bold', WHITE), txt(what, 16, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]),
                   sp(h=1, fill=1), va='f')
    return size(box(face, bg=PANEL, ol=colour, olw=2, p=[16, 14, 16, 14]), w=w, h=h)


def _opened(st, m):
    """The pack just opened, its cards to turn one by one; None when there is none on the table."""
    last = st.get('last') or {}
    if not last or m.get('pack') != last.get('id'):
        return None
    cards = last.get('cards') or []
    turned = m.setdefault('turned', [])
    n = max(4, len(cards))
    cw, h = (PAGE_W - 44 - (n - 1) * 16) // n, 390
    done = all(i in turned for i in range(len(cards)))
    return _panel(row(txt(_('YOUR %s PACK') % (last.get('pack') or '').upper(), 38, 'bold', PACK_C.get(last.get('pack'), WHITE)), sp(fill=1),
                      primary(tab_id(TAB, 'packdone', '1'), _('DONE'), sz=16, p=[22, 8, 22, 8]) if done else
                      quiet(tab_id(TAB, 'turn', 'all'), _('TURN THEM ALL'), sz=15), va='c', pad=[0, 0, 0, 14]),
                  row(*[size(_pack_card(c, cw, h, i in turned, i), pad=[0 if i == 0 else 16, 0, 0, 0]) for i, c in enumerate(cards)], va='t'),
                  w=PAGE_W, bg=PANEL2, pad=[0, 0, 0, 16])


def _perk_rows(perks):
    """The cards in hand: what each is, what it does and how much of it is left."""
    out = []
    for i, p in enumerate(perks):
        big, what = _card_words(p)
        out.append(row(size(box(None, bg=GRADE_C.get(p.get('grade'), FG2)), w=4, h=38), sp(12),
                       col(txt(CARD_NAME.get(p.get('kind'), '') + '  ·  ' + big, 17, 'bold', WHITE), txt(what, 14, 'medium', FG2, wrap=True), fill=1),
                       va='c', pad=[0, 0 if i == 0 else 10, 0, 0]))
    return out


def store(ig, d, cr, m):
    """The STORE (the user, 17 Dec 2026: packs "Bronze, silver or gold (with money euro) ... Its for fun"): the three packs with
    their price and odds, the pack just opened, the cards in hand, every card there is (server src/careerpacks.js)."""
    st = d.get('store') or {}
    rules = (d.get('rules') or {}).get('store') or {}
    info = {p['key']: p for p in rules.get('packs') or []}
    free, mult = (d.get('me') or {}).get('spendable') or 0, _tier(d).get('m') or 1
    head = _panel(row(col(kicker(_('the store'), fg=ACC_TEXT), txt(_('OPEN A PACK'), 38, 'bold', WHITE),
                          size(txt(_('Any car of the game, new or used, modern or historic, or a wreck; money off your bills; a better contract. A gamble, '
                                     'for fun: on average a pack gives back less than it costs. Career euros only, never real money.'), 16, 'medium', FG2, wrap=True), w=1000, pad=[0, 4, 0, 0])),
                      sp(fill=1), _stat(_('FREE TO SPEND'), eur(free), WHITE, w=250), va='t'), w=PAGE_W, pad=[0, 0, 0, 16])
    cw = (PAGE_W - 2 * GAP) // 3
    cards = []
    for i, p in enumerate(st.get('packs') or []):
        r, colour = info.get(p['key']) or {}, PACK_C.get(p['key'], WHITE)
        short = (p.get('price') or 0) - free
        if short > 0:
            act = box(txt(_('%s SHORT') % eur(short), 15, 'bold', MUTED, sp=60), ol=LINE2, p=[16, 8, 16, 8])
        else:
            act = primary(tab_id(TAB, 'pack', p['key']), _('OPEN  ·  %s') % eur(p.get('price')), sz=17, p=[22, 9, 22, 9])
        car = round(100 * (r.get('car') or 0))
        odds = [(_('A car in it'), _('ALWAYS') if car >= 100 else '%d %%' % car, WHITE)] + \
               [(_('Other cards: %s') % GRADE[g].lower(), '%d %%' % ((r.get('odds') or {}).get(g) or 0), GRADE_C[g]) for g in ('common', 'rare', 'epic')]
        face = size(box(col(row(txt((p.get('name') or '').upper(), 60, 'bold', BG), sp(fill=1), txt('%d' % (r.get('cards') or 0), 60, 'bold', BG), va='c'),
                            row(txt(_('PACK'), 16, 'bold', '3F3F46', sp=240), sp(fill=1), txt(_('CARDS'), 16, 'bold', '3F3F46', sp=160))),
                        bg=colour, p=[22, 16, 22, 16]), w=cw)
        body = box(col(*[row(txt(k, 16, 'semi', SOFT, fill=1), txt(v, 18, 'bold', fg), pad=[0, 0 if j == 0 else 6, 0, 0]) for j, (k, v, fg) in enumerate(odds)],
                       txt(_('One card at least is rare or better.') if r.get('sure') else ' ', 14, 'medium', MUTED, pad=[0, 8, 0, 12]), row(act)),
                   bg=PANEL, ol=LINE2, p=[22, 16, 22, 18])
        cards.append(size(col(face, body), w=cw, pad=[0 if i == 0 else GAP, 0, 0, 0]))
    perks = st.get('perks') or []
    mine = _panel(_head(_('your cards')), *(_perk_rows(perks) or [empty(_('None yet. A card works by itself, at the next bill or rally it is for.'))]), w=RIGHT_W)
    each = (LEFT_W - 44 - 2 * 20) // 3
    cols = []
    for i, g in enumerate(('common', 'rare', 'epic')):
        lines = []
        for c in (rules.get('cards') or {}).get(g) or []:
            big, what = _card_words(c, mult)
            lines.append(col(txt(CARD_NAME.get(c.get('kind'), '') + '  ·  ' + big, 15, 'bold', WHITE), txt(what, 13, 'medium', MUTED, wrap=True), pad=[0, 8, 0, 0]))
        cols.append(size(col(kicker(GRADE[g], fg=GRADE_C[g]), *lines), w=each, pad=[0 if i == 0 else 20, 0, 0, 0]))
    cars = rules.get('cars') or {}
    state, tiers = cars.get('state') or {}, (d.get('rules') or {}).get('tiers') or []
    odds = '  ·  '.join('%s %g %%' % (t['name'], w) for t, w in zip(tiers, (cars.get('tier') or {}).get(st.get('tier')) or []))
    inside = _panel(_head(_('what can be in them')), row(*cols, va='t'),
                    txt(_('The car is any of the game\'s, modern or historic evenly. New %d %%, used %d %%, a wreck %d %%. Its tier: %s.') % (
                        state.get('new') or 0, sum(state.get(k) or 0 for k in ('works', 'good', 'worn')), state.get('wreck') or 0, odds),
                        15, 'semi', SOFT, wrap=True, pad=[0, 16, 0, 0]),
                    txt(_('Race it if it is of your class, keep it, mend it or sell it.'), 15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]), w=LEFT_W)
    return col(_opened(st, m), head, row(*cards, va='t'), row(inside, sp(GAP), mine, va='t', pad=[0, 16, 0, 0]))


# ---------------------------------------------------------------------- AUCTIONS
def _lot(d, x, now, w):
    me = d.get('me') or {}
    fits = me.get('champ') in (x.get('champs') or [])
    # (the house, the only AI seller: its lot's story; a driver's lot: theirs)
    origin = (_('THE HOUSE  ·  %s') % x['tale'].upper() if x.get('tale') else _('THE HOUSE')) if x.get('house') else \
        (_('YOUR LOT') if x.get('mine') else _('A DRIVER\'S: %s') % (x.get('seller') or '?'))
    chips = row(chip(origin, bg=ACC if x.get('mine') else PANEL2), sp(8),
                chip(_('EX-WORKS'), fg=BG, bg='FFD60A') if x.get('origin') == 'works' else None,
                sp(8) if x.get('origin') == 'works' else None,
                chip(_('YOUR CLASS'), fg=BG, bg=GOOD) if fits else chip((x.get('tier') or '').upper(), fg=BG, bg=TIER_C.get(x.get('tier'), FG2)), va='c')
    if x.get('top'):
        bid = col(kicker(_('top bid  ·  %d') % (x.get('bids') or 0)), txt(eur(x['top']), 30, 'bold', GOOD if x.get('leading') else WHITE), al='r')
    else:
        bid = col(kicker(_('opening bid')), txt(eur(x.get('start')), 30, 'bold', WHITE), al='r')
    if x.get('mine'):
        res = _('your reserve: %s') % eur(x['reserve']) if x.get('reserve') else _('no reserve')
    else:
        res = _('reserve met') if x.get('reserveMet') else _('reserve not met yet') if x.get('top') else ''
    if x.get('mine'):
        act = quiet(tab_id(TAB, 'withdraw', x['id']), _('WITHDRAW'), sz=15) if not x.get('bids') else \
            box(txt(_('BIDS IN: IT RUNS TO THE CLOSE'), 14, 'bold', MUTED, sp=60), ol=LINE2, p=[14, 8, 14, 8])
    elif x.get('leading'):
        act = row(chip(_('YOU LEAD'), fg=BG, bg=GOOD, va='c'), sp(10), quiet(tab_id(TAB, 'bid', x['id']), _('RAISE  ·  %s') % eur(x.get('next')), sz=15))
    else:
        act = row(primary(tab_id(TAB, 'bid', x['id']), _('BID  ·  %s') % eur(x.get('next')), sz=16, p=[18, 7, 18, 7]),
                  sp(8) if (x.get('next') or 0) < (x.get('lo') or 0) else None,
                  quiet(tab_id(TAB, 'bidlo', x['id']), _('%s  ·  LOW EST.') % eur(x.get('lo')), sz=15) if (x.get('next') or 0) < (x.get('lo') or 0) else None)
    body = col(row(col(txt(x['name'].upper(), 22, 'bold', WHITE, wrap=True), txt(_chassis(x), 14, 'bold', MUTED, sp=60)), sp(fill=1), bid, va='t'),
               size(chips, pad=[0, 8, 0, 10]),
               row(col(_parts(x.get('condition'), 130, 90), txt(_story(x), 14, 'bold', FG2, pad=[0, 8, 0, 0])), sp(fill=1),
                   col(kicker(_('estimate')), txt('%s - %s' % (eur(x.get('lo')), eur(x.get('hi'))), 17, 'bold', SOFT),
                       txt(_('to mend: %s') % eur(x.get('bill')) if x.get('bill') else _('nothing to mend'), 14, 'bold', MUTED), al='r'), va='t'),
               row(act, sp(fill=1), col(txt(_('CLOSES IN %s') % _left((x.get('closes') or 0) - now), 15, 'bold', SLOW if (x.get('closes') or 0) - now < 3600000 else SOFT, sp=80),
                                       txt(res, 13, 'bold', MUTED, sp=40), al='r'), va='c', pad=[0, 12, 0, 0]), fill=1)
    return _panel(row(_car_pic(x.get('car'), 300, 169), sp(18), body, va='t'), w=w, p=[16, 14, 18, 16],
                  bg=PANEL2 if x.get('leading') else PANEL)


def auctions(ig, d, cr, m):
    now = time.time() * 1000
    me = d.get('me') or {}
    au = d.get('auction') or {}
    rules = au.get('rules') or {}
    lots = au.get('lots') or []
    f = m.get('auf', 'tier')
    pick = {'tier': lambda x: x.get('tier') == me.get('tier'), 'all': lambda x: True,
            'drivers': lambda x: not x.get('house'), 'house': lambda x: bool(x.get('house')),
            'mine': lambda x: bool(x.get('mine') or x.get('leading'))}
    f = f if f in pick else 'tier'
    counts = {k: sum(1 for x in lots if fn(x)) for k, fn in pick.items()}
    shown = [x for x in lots if pick[f](x)]
    shown.sort(key=lambda x: (not x.get('leading'), not x.get('mine'), me.get('champ') not in (x.get('champs') or []), x.get('closes') or 0))
    w = (PAGE_W - GAP) // 2
    grid = []
    for i in range(0, len(shown), 2):
        grid.append(row(*[size(_lot(d, x, now, w), pad=[0 if j == 0 else GAP, 0, 0, 0]) for j, x in enumerate(shown[i:i + 2])],
                        va='t', pad=[0, 0 if i == 0 else 14, 0, 0]))
    free = (me.get('money') or 0) - (me.get('held') or 0)
    head = _panel(row(col(kicker(_('the auction house'), fg=ACC_TEXT), txt(_('USED CARS, AS THEY ARE'), 38, 'bold', WHITE),
                          size(txt(_('Each car keeps its condition, its kilometres and its story: some are wrecks. Drivers put cars up; the '
                                     'house puts up its own every week (barn finds, ex-works cars, write-offs). Nobody but drivers bids. A bid is '
                                     'held from your money until you are outbid or the lot closes; a bid in the last %d minutes moves the '
                                     'close on. The house takes %d %% of a sale, and buys any car at once for %d %% of its value.')
                                   % ((rules.get('snipeMs') or 300000) // 60000, round((rules.get('commission') or 0.05) * 100),
                                      round((rules.get('houseShare') or 0.6) * 100)), 15, 'medium', FG2, wrap=True), w=1100, pad=[0, 4, 0, 0])),
                      sp(fill=1),
                      _stat(_('HELD IN YOUR BIDS'), eur(me.get('held') or 0), SOFT, w=250),
                      _stat(_('FREE TO BID'), eur(max(0, free)), WHITE if free > 0 else BAD, w=250), va='t'),
                  w=PAGE_W, pad=[0, 0, 0, 14])
    bar = row(tabs(tab_id(TAB, 'auf'), [('tier', _('YOUR TIER'), counts['tier']), ('all', _('ALL TIERS'), counts['all']),
                                         ('drivers', _('FROM DRIVERS'), counts['drivers']), ('house', _('FROM THE HOUSE'), counts['house']),
                                         ('mine', _('LEADING  ·  YOUR LOTS'), counts['mine'])], f, count_bg=LINE2), pad=[0, 0, 0, 12])
    # selling: a car of mine up for auction, or to the house now
    mine_cars = [c for c in d.get('cars') or [] if c.get('source') in OWNED and not c.get('listed')]
    sell = []
    if mine_cars:
        hours = m.get('lh', 48)
        res = m.get('lr', 'lo')
        car_id = m.get('lcar') if any(c['id'] == m.get('lcar') for c in mine_cars) else mine_cars[0]['id']
        c = next(c for c in mine_cars if c['id'] == car_id)
        est = c.get('estimate') or {}
        picks = row(*[btn(tab_id(TAB, 'lcar', x['id']), x['name'].upper(), bg=WHITE if x['id'] == car_id else '-', hov=PANEL2,
                          fg=BG if x['id'] == car_id else FG2, hfg=WHITE, sz=14, f='bold', sp=60, p=[12, 5, 12, 5], ol=LINE2, r=2,
                          pad=[0 if i == 0 else 6, 0, 0, 0]) for i, x in enumerate(mine_cars)])
        reserve = 0 if res == 'none' else est.get('hi') if res == 'hi' else est.get('lo')
        sell = [_panel(_head(_('sell a car')), picks,
                       row(col(kicker(_('estimate')), txt('%s - %s' % (eur(est.get('lo')), eur(est.get('hi'))), 26, 'bold', WHITE)), sp(30),
                           col(kicker(_('runs for')), tabs(tab_id(TAB, 'lh'), [(str(h), _('%d H') % h) for h in rules.get('hours') or [24, 48, 72]], str(hours))),
                           sp(30),
                           col(kicker(_('reserve')), tabs(tab_id(TAB, 'lr'), list(RESERVES), res)),
                           va='t', pad=[0, 14, 0, 0]),
                       row(primary(tab_id(TAB, 'list', car_id), _('PUT IT UP  ·  RESERVE %s') % (eur(reserve) if reserve else _('NONE')), sz=16,
                                   p=[20, 8, 20, 8]), sp(12),
                           quiet(tab_id(TAB, 'sell', car_id), _('SELL TO THE HOUSE NOW  ·  %s') % eur(c.get('house')), sz=15), sp(fill=1),
                           txt(_('up to %d lots at once') % (rules.get('listings') or 3), 14, 'bold', MUTED, sp=40), va='c', pad=[0, 16, 0, 0]),
                       w=LEFT_W)]
    recent = au.get('recent') or []
    sold = _panel(_head(_('recent sales')),
                  *[row(txt(r.get('name') or '', 16, 'semi', SOFT, fill=1), txt(_('est. %s') % eur(r.get('lo')), 14, 'bold', MUTED), sp(14),
                        txt(eur(r.get('price')), 17, 'bold', WHITE), pad=[0, 0 if i == 0 else 6, 0, 0], va='c') for i, r in enumerate(recent[:8])]
                  or [empty(_('No sales yet.'))], w=RIGHT_W if sell else PAGE_W)
    lower = row(*(sell + [sp(GAP)] if sell else []), sold, va='t', pad=[0, 16, 0, 0])
    return col(head, bar, *(grid or [_panel(empty(_('No lots here now. The house puts up new ones every week.')), w=PAGE_W)]), lower)


# ---------------------------------------------------------------------- CALENDAR
WEEK_MS = 7 * 86400000


def _weeks(d):
    """The season's 13 weeks: [(week, kind ('rally', 'finale', 'side', 'off', 'free'), its start)]."""
    s = d.get('season') or {}
    rules = d.get('rules') or {}
    starts = s.get('starts') or 0
    rallies = s.get('rallies') or []
    off_weeks = rules.get('offWeeks') or [3, 6, 9]
    out = []
    for w in range(1, (s.get('weeks') or 13) + 1):
        ws = starts + (w - 1) * WEEK_MS
        r = next((x for x in rallies if x['opens'] <= ws < x['closes']), None)
        kind = ('finale' if r.get('finale') or r.get('no') == len(rallies) else 'rally') if r else \
            'side' if w in off_weeks else 'off' if w == (rules.get('offWeek') or 13) else 'free'
        out.append((w, kind, ws))
    return out


def _week_strip(d, w, h=26, gap=3):
    """The 13 weeks as squares: a rally red (grey once over), the Finale yellow, a side week dark, the off-season open;
    this week outlined."""
    now = time.time() * 1000
    weeks = _weeks(d)
    cw = max(4, (w - gap * (len(weeks) - 1)) // max(1, len(weeks)))
    cells = []
    for i, (wk, kind, ws) in enumerate(weeks):
        past = ws + WEEK_MS <= now
        cur = ws <= now < ws + WEEK_MS
        bg = {'rally': LINE2 if past else ACC, 'finale': 'FFD60A', 'side': PANEL2, 'off': BLACK, 'free': BLACK}[kind]
        cells.append(size(box(None, bg=bg, ol=WHITE if cur else (LINE2 if kind in ('side', 'off', 'free') else None), olw=2 if cur else 1),
                          w=cw, h=h, pad=[0 if i == 0 else gap, 0, 0, 0]))
    return row(*cells)


def _coming(d, now):
    """What comes next on the calendar: [(at, label, name, when, tail)] in time order, the open ones first."""
    s = d.get('season') or {}
    out = []
    for c in d.get('calendar') or s.get('rallies') or []:
        if c.get('closes', 0) <= now:
            continue
        open_ = c['opens'] <= now
        out.append((c['opens'], _('OPEN') if open_ else _('WEEK %d') % (1 + (c['opens'] - (s.get('starts') or 0)) // WEEK_MS),
                    (_('SEASON FINALE') if c.get('finale') else _('RALLY %d') % c['no']) + '  ·  ' + (c.get('rally') or '').upper(),
                    (_('closes %s') % _when(c['closes'], '%a %d %b %H:%M')) if open_ else (_('opens %s') % _when(c['opens'], '%a %d %b %H:%M')),
                    _('CLOSES IN %s') % _left(c['closes'] - now) if open_ else _('%d STAGES') % (c.get('stages') or 0) if c.get('stages') else ''))
    for x in d.get('sides') or []:
        if x.get('closes', 0) <= now:
            continue
        out.append((x['opens'], _('WEEK %d') % x.get('week', 0), (x.get('name') or '').upper(),
                    _when(x['opens'], '%a %d %b') + ' - ' + _when(x['closes'] - 1, '%a %d %b'), x.get('pay') or ''))
    off = s.get('offSeason') or {}
    if off.get('closes', 0) > now:
        out.append((off['opens'], _('WEEK 13'), _('OFF-SEASON'), _when(off['opens'], '%a %d %b') + ' - ' + _when(off['closes'] - 1, '%a %d %b'),
                    _('NEW CARS  ·  SPONSOR OFFERS  ·  NO EVENTS')))
    return sorted(out, key=lambda o: o[0])


CAL_LINKS = (('google', _('ADD TO GOOGLE CALENDAR')), ('outlook', _('ADD TO OUTLOOK')), ('webcal', _('APPLE CALENDAR AND OTHERS')),
             ('download', _('DOWNLOAD .ICS')))


def calendar(ig, d, cr):
    """The season's 13 weeks (the rallies, the side events, the Finale, the off-season), what comes next, and the
    calendar for Google Calendar, Outlook and the rest (server src/careercal.js: a feed that follows the career)."""
    now = time.time() * 1000
    s = d.get('season') or {}
    rules = d.get('rules') or {}
    weeks = _weeks(d)
    w = LEFT_W - 44
    gap = 4
    cw = (w - gap * 12) // 13
    head = row(*[size(col(txt('W%d' % wk, 13, 'bold', WHITE if ws <= now < ws + WEEK_MS else MUTED, sp=100),
                          txt(_when(ws, '%d %b'), 12, 'semi', MUTED)), w=cw, pad=[0 if i == 0 else gap, 0, 0, 6])
                 for i, (wk, _k, ws) in enumerate(weeks)])
    # (Weekend Warriors shares its week with that week's side event: a strip of its own under it)
    sides = {x.get('week'): x for x in d.get('sides') or [] if x.get('kind') != 'weekend'}
    warriors = next((x for x in d.get('sides') or [] if x.get('kind') == 'weekend'), None)
    bars, i = [], 0
    cal = {c.get('no'): c for c in d.get('calendar') or []}
    while i < len(weeks):
        wk, kind, ws = weeks[i]
        span = 1
        if kind in ('rally', 'finale'):
            r = next((x for x in s.get('rallies') or [] if x['opens'] <= ws < x['closes']), {})
            span = max(1, round((r.get('closes', ws) - r.get('opens', ws)) / WEEK_MS))
            c = cal.get(r.get('no')) or {}
            past, open_ = r.get('closes', 0) <= now, r.get('opens', 0) <= now < r.get('closes', 0)
            res = (c.get('me') or {}).get('pos')
            bg = 'FFD60A' if kind == 'finale' else LINE2 if past else ACC if open_ else '7A0A12'
            fg = BG if kind == 'finale' else WHITE
            face = col(txt((_('FINALE') if kind == 'finale' else _('RALLY %d') % r.get('no', 0)) + ('  ·  P%s' % res if res else ''),
                           12, 'bold', fg, sp=100), txt((r.get('rally') or '').upper(), 22, 'bold', fg, wrap=True))
            bars.append(size(box(face, bg=bg, p=[10, 8, 10, 8]), w=span * cw + (span - 1) * gap, h=78, pad=[0 if not bars else gap, 0, 0, 0]))
        else:
            x = sides.get(wk)
            words = (SIDE_LABEL.get(x.get('kind')) if x else _('OFF-SEASON') if kind == 'off' else '')
            bars.append(size(box(col(txt(_('SIDE') if x else _('WEEK 13') if kind == 'off' else '', 11, 'bold', MUTED, sp=100),
                                     txt(words, 15, 'bold', WHITE, wrap=True)),
                                 bg=PANEL2 if x else BLACK, ol=LINE2, p=[8, 8, 8, 8]), w=cw, h=78, pad=[0 if not bars else gap, 0, 0, 0]))
        i += span
    fr = None
    if warriors:
        fi = next((k for k, (wk, _k2, _ws) in enumerate(weeks) if wk == warriors.get('week')), None)
        if fi is not None:
            fr = row(size(sp(), w=fi * (cw + gap)), size(box(col(txt(_('WARRIORS'), 11, 'bold', GOOD, sp=100),
                                                                  txt(_('FRI - SUN'), 13, 'bold', WHITE)), bg=BLACK, ol=GOOD, p=[8, 6, 8, 6]),
                                                          w=cw), pad=[0, gap, 0, 0])
    legend = txt(_('Rallies open two weeks, the Finale one: prize money x2, points x1.5. The best %d of %d count. Side events: money, no points. '
                   'Week 13: the off-season.') % (rules.get('best') or 4, rules.get('rallies') or 5), 14, 'semi', MUTED, wrap=True, pad=[0, 12, 0, 0])
    timeline = _panel(row(txt((s.get('name') or '').upper(), 44, 'bold', WHITE), sp(16),
                          kicker(_('13 weeks  ·  each starts tuesday 00:00 utc')), va='c', pad=[0, 0, 0, 12]),
                      head, row(*bars, va='t'), fr, legend, w=LEFT_W)
    items = _coming(d, now)[:8]
    rows_ = [row(size(txt(lab, 13, 'bold', GOOD if lab in (_('OPEN'), _('LIVE')) else MUTED, sp=100), w=110),
                 size(txt(name, 17, 'bold', WHITE, wrap=True), w=420), txt(when, 15, 'semi', SOFT, fill=1),
                 txt(tail, 13, 'bold', MUTED, sp=60), va='c', pad=[0, 0 if i == 0 else 10, 0, 0]) for i, (_at, lab, name, when, tail) in enumerate(items)]
    upcoming = _panel(_head(_('coming up  ·  your times')), *(rows_ or [empty(_('Nothing more this season.'))]), w=LEFT_W, pad=[0, 14, 0, 0])
    links = d.get('calendarLinks') or {}
    sync = _panel(kicker(_('put it in your calendar'), fg=WHITE),
                  txt(_('One calendar that follows your career: your championship\'s rallies, its side events and the Finale, '
                        'and the next season\'s. Promoted or relegated, it changes with you.'), 16, 'semi', SOFT, wrap=True, pad=[0, 8, 0, 12]),
                  *[size(btn(tab_id(TAB, 'cal', k), label, bg=WHITE if k == 'download' else PANEL2, hov=LINE2, fg=BG if k == 'download' else WHITE,
                             hfg=WHITE, sz=16, f='bold', sp=80, p=[18, 12, 18, 12], ol=LINE2, cal='l'), pad=[0, 0 if i == 0 else 8, 0, 0])
                    for i, (k, label) in enumerate(CAL_LINKS) if links.get(k)],
                  txt(_('Google and Outlook look at a calendar they follow every few hours, so a change can take a while to show. '
                        'The download is a copy that never changes.'), 14, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                  w=RIGHT_W, bg=PANEL2)
    side_cards = _side_cards(ig, d, cr, now)
    return col(row(col(timeline, upcoming), sp(GAP), sync, va='t'),
               sp(h=16), side_cards)


# ---------------------------------------------------------------------- the press
def press(ig, d, cr, m):
    """The press: an interview's questions one at a time, sent at the end; for fun, and the answers are public quotes
    (server src/careerpress.js)."""
    pr = cr.open_press()
    quotes = (d.get('press') or {}).get('quotes') or []
    likes = _panel(_head(_('your quotes')),
                   *([box(col(txt('"%s"' % q['t'], 15, 'semi', SOFT, wrap=True), kicker(q.get('title') or '', pad=[0, 4, 0, 0])),
                          bg=BLACK, p=[12, 8, 12, 8], pad=[0, 0 if i == 0 else 8, 0, 0]) for i, q in enumerate(quotes[:3])]
                     or [txt(_('Nothing said yet.'), 14, 'semi', MUTED)]), w=RIGHT_W)
    if not pr:
        return row(_panel(txt(_('NO QUESTIONS NOW'), 40, 'bold', WHITE),
                          txt(_('The press waits for you after every championship rally, and before each season. Answer if you like: '
                                'your words are public, and a rival you call out hears them.'),
                              17, 'medium', FG2, wrap=True, pad=[0, 8, 0, 0]), w=LEFT_W), sp(GAP), likes, va='t')
    qs = pr.get('questions') or []
    store = m.setdefault('answers', {}).setdefault(str(pr['id']), [None] * len(qs))
    if len(store) != len(qs):
        store[:] = [None] * len(qs)
    k = min(m.get('pq', 0), len(qs) - 1) if qs else 0
    q = qs[k] if qs else {}
    rd = d.get('round') or (d.get('season') or {}).get('next') or {}
    pic = picture(RALLY_PHOTO.get(rd.get('rally') or '', 'remix'), LEFT_W, 230)
    back = img(pic, LEFT_W, 230) if pic else size(box(None, bg=PANEL2), w=LEFT_W, h=230)
    top = size(stack(back, box(None, bg=BLACK, a=0.7),
                     col(row(chip(_('PRESS'), bg=ACC), sp(8), chip((pr.get('title') or '').upper(), bg=BLACK), sp(8),
                             chip(_('QUESTION %d OF %d') % (k + 1, len(qs)), bg=BLACK), va='c'),
                         sp(h=1, fill=1), txt('"%s"' % (q.get('q') or '').upper(), 44, 'bold', WHITE, wrap=True, sh=True),
                         pad=[26, 20, 26, 20], al='f', va='f')), w=LEFT_W, h=230)
    answers = []
    letters = 'ABCD'
    for i, a in enumerate(q.get('answers') or []):
        on = store[k] == i
        chips = []
        if a.get('rival'):
            chips.append(chip(_('CALLS OUT A RIVAL'), bg=BAD))
        face = row(size(txt(letters[i], 36, 'bold', WHITE if on else MUTED), w=50),
                   txt('"%s"' % a.get('t', ''), 19, 'semi', WHITE, wrap=True, fill=1), sp(14),
                   col(*[size(c_, pad=[0, 0 if j == 0 else 4, 0, 0]) for j, c_ in enumerate(chips)], al='r'), va='c')
        answers.append(size(btn(tab_id(TAB, 'answer', '%d:%d' % (k, i)), c=face, bg=PANEL2 if on else PANEL, hov=PANEL2, ol=WHITE if on else LINE2,
                                olw=2 if on else 1, p=[18, 14, 18, 14], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    nocom = store[k] == -1
    answers.append(size(btn(tab_id(TAB, 'answer', '%d:-1' % k), c=row(size(txt('-', 30, 'bold', MUTED), w=50), txt(_('No comment.'), 17, 'semi', FG2, fill=1), va='c'),
                            bg=PANEL2 if nocom else PANEL, hov=PANEL2, ol=WHITE if nocom else LINE2, p=[18, 10, 18, 10], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    last = k == len(qs) - 1
    done = all(x is not None for x in store)
    nav = row(quiet(tab_id(TAB, 'pq', str(k - 1)), _('‹  BACK'), sz=15) if k else None, sp(fill=1),
              txt(_('Your answer is a public quote: on your driver page and in WATCH › INTERVIEWS.'), 14, 'medium', MUTED), sp(16),
              primary(tab_id(TAB, 'presssend', str(pr['id'])), _('SEND MY ANSWERS'), sz=17, p=[22, 9, 22, 9]) if last and done else
              primary(tab_id(TAB, 'pq', str(k + 1)), _('NEXT QUESTION  ›'), sz=17, p=[22, 9, 22, 9]) if store[k] is not None and not last else None,
              va='c', pad=[0, 14, 0, 0])
    return row(col(top, *answers, size(nav, w=LEFT_W)), sp(GAP), likes, va='t')


# ---------------------------------------------------------------------- the showroom (under GARAGE)
def showroom(ig, d, cr, m):
    """The showroom: the batch on sale (the off-season: the next season's), each model's numbered run and how many are
    left; every tier's (my championship's cars first, then my off weeks' historic ones, to buy or to borrow; the rest for a
    collection, bought but never raced: the user, 14 Dec 2026)."""
    me = d.get('me') or {}
    dl = d.get('dealer') or {}
    new = sorted(dl.get('new') or [], key=lambda c: (me.get('champ') not in (c.get('champs') or []), c.get('historic') != me.get('tier'), c.get('price') or 0))
    n = 4
    cw = (PAGE_W - (n - 1) * GAP) // n
    cards = []
    free = me.get('spendable') or 0
    for c in new:
        fits = me.get('champ') in (c.get('champs') or [])
        left, run = c.get('left', 0), c.get('run') or 1
        gone, hist = left <= 0, c.get('historic') == me.get('tier')
        colour = TIER_C.get(c.get('tier'), ACC)
        pay = c.get('pay', c.get('price') or 0)          # (less the showroom cards in hand)
        short = pay - free
        acts = row(box(txt(_('SOLD OUT'), 15, 'bold', MUTED, sp=80), ol=LINE2, p=[16, 8, 16, 8]) if gone else
                   primary(tab_id(TAB, 'buy', c['car']), _('BUY  ·  %s') % eur(pay), sz=15, p=[16, 7, 16, 7]) if short <= 0 else
                   box(txt(_('%s SHORT') % eur(short), 15, 'bold', MUTED, sp=60), ol=LINE2, p=[16, 7, 16, 7]), sp(8),
                   quiet(tab_id(TAB, 'borrow', c['car']), _('BORROW  ·  %s') % eur(c.get('rent')), sz=14) if hist else
                   None if fits else kicker(_('for your collection')), va='c')
        body = box(col(row(kicker((c.get('tier') or '') + '  ·  ' + (c.get('cls') or ''), fg=colour), sp(fill=1), kicker(c.get('make') or ''), va='c'),
                       txt(c['name'].upper(), 26, 'bold', WHITE, wrap=True, pad=[0, 4, 0, 0]),
                       row(txt(eur(c.get('price')), 24, 'bold', SOFT), txt('  ' + _('card %s') % eur(pay - c['price'], True), 16, 'bold', GOOD)
                           if pay < (c.get('price') or 0) else None, va='c'),
                       size(_bar(left, cw - 36, 6, fg=WHITE if left > run // 4 else SLOW, of=run), pad=[0, 8, 0, 4]),
                       txt(_('%d OF %d LEFT  ·  THE %s RUN') % (left, run, (c.get('batch') or dl.get('batch') or '').upper()), 12, 'bold',
                           GOOD if fits else MUTED, sp=60, pad=[0, 0, 0, 10]),
                       acts),
                   bg=PANEL, ol=LINE2, p=[18, 14, 18, 16])
        cards.append(size(col(_car_pic(c['car'], cw, 170), body), w=cw))
    grid = []
    for i in range(0, len(cards), n):
        grid.append(row(*[size(x, pad=[0 if j == 0 else GAP, 0, 0, 0]) for j, x in enumerate(cards[i:i + n])], va='t', pad=[0, 0 if i == 0 else GAP, 0, 0]))
    prod = (d.get('rules') or {}).get('production') or {}
    head = row(txt(_('SHOWROOM'), 44, 'bold', WHITE), sp(16),
               kicker(_('the %s batch  ·  numbered runs: %s') % (
                   (dl.get('batch') or '').lower(), ', '.join('%s %d' % (k, v) for k, v in prod.items()))), va='c', pad=[0, 18, 0, 12])
    return col(head, *(grid or [empty(_('Nothing at the showroom for your tier.'))]))


# ---------------------------------------------------------------------- clicks
def click(ig, action, arg):
    """CAREER's actions (ig_career.click sends them here). -> True when it was one of them."""
    cr = _cr(ig)
    if cr is None:
        return False
    m = ig.mem(TAB)
    d = cr.data or {}
    if action == 'start':
        c = next((x for x in (d.get('rules') or {}).get('champs') or [] if x['key'] == 'rookie-m'), {})
        ig.ask(_('START YOUR CAREER'), [_('Your career starts in the %s, with %s of savings.') % (
                                           c.get('name', ''), eur((d.get('rules') or {}).get('startMoney'))),
                                       _('Then pick your sponsor, buy a car, and drive the rally open now.')],
               _('START'), lambda: cr.act('start', {}, _('Done: welcome to the %s.') % c.get('name', '')))
    elif action == 'buy':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('BUY'), [_('%s, new: %s.') % (car['name'], eur(car.get('pay', car['price']))),
                              _('Number %d of the %s run of %d.') % (car.get('run', 0) - car.get('left', 0) + 1, car.get('batch') or '', car.get('run', 0))
                              if car.get('run') else '',
                              '' if (d.get('me') or {}).get('champ') in (car.get('champs') or []) else
                              _('It doesn\'t race in your championship: for your collection, or the off weeks if it is of their class.')],
                   _('BUY'), lambda: cr.act('car/buy', {'car': arg}, _('Done: the %s is yours.') % car['name']))
    elif action == 'borrow':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('BORROW'), [_('%s, for the off weeks: %s each event you start in it.') % (car['name'], eur(car.get('rent'))),
                                 _('It goes back once its repairs are paid.')],
                   _('BORROW'), lambda: cr.act('car/borrow', {'car': arg}, _('Done: the %s is in your garage.') % car['name']))
    elif action == 'loan':
        cr.act('car/loan', {}, _('Done: the loan car is in your garage.'))
    elif action == 'sign':                       # (one of the season's three sponsor offers)
        o = next((x for x in (d.get('sponsor') or {}).get('offers') or [] if x.get('key') == arg), None)
        if o:
            pay = o.get('pay') or {}
            ig.ask(_('SIGN'), [_('%s, for the whole season?') % o['name'],
                               _('It asks about P%d or better as you stand now: %s each time, %s for beating your rival, %s for each finish.') % (
                                   o.get('target') or 1, eur(pay.get('target')), eur(pay.get('rival')), eur(pay.get('finish')))],
                   _('SIGN'), lambda: cr.act('sign', {'key': arg}, _('Done: %s is your sponsor.') % o['name']))
    elif action == 'fix':                        # (one part: '<car id>:<part>')
        cid, _sep, part = str(arg or '').partition(':')
        c = cr.car(int(cid)) if cid.isdigit() else None
        line = next((x for x in ((c or {}).get('repair') or {}).get('lines') or [] if x['part'] == part), None)
        if line:
            ig.ask(_('MEND'), [_('%s: the %s back to new for %s.') % (c['name'], part_name(part).lower(), eur(line.get('pay', line['cost'])))],
                   _('MEND'), lambda: cr.act('car/repair', {'id': c['id'], 'parts': [part]}, _('Done: the %s is as new.') % part_name(part).lower()))
    elif action in ('bid', 'bidlo'):
        lot = next((x for x in (d.get('auction') or {}).get('lots') or [] if str(x['id']) == str(arg)), None)
        if lot:
            amount = max(lot.get('next') or 0, lot.get('lo') or 0) if action == 'bidlo' else lot.get('next')
            ig.ask(_('BID'), [_('%s for the %s (%s)?') % (eur(amount), lot['name'], _chassis(lot)),
                              _('Estimate %s to %s; to mend: %s.') % (eur(lot.get('lo')), eur(lot.get('hi')), eur(lot.get('bill') or 0)),
                              _('It is held from your money until you are outbid or the lot closes; won, the car is yours as it is.')],
                   _('BID'), lambda: cr.act('auction/bid', {'id': lot['id'], 'amount': amount}, _('Done: you lead at %s.') % eur(amount)))
    elif action == 'withdraw':
        ig.ask(_('WITHDRAW'), [_('Take this car out of the auction? (Only while nobody has bid.)')], _('WITHDRAW'),
               lambda: cr.act('auction/withdraw', {'id': int(arg)}, _('Done: back in your garage.')), safe=True)
    elif action == 'list':
        c = cr.car(int(arg)) if str(arg or '').isdigit() else None
        if c:
            hours = int(m.get('lh', 48))
            res = m.get('lr', 'lo')
            est = c.get('estimate') or {}
            reserve = 0 if res == 'none' else est.get('hi') if res == 'hi' else est.get('lo')
            ig.ask(_('PUT IT UP'), [_('The %s at auction for %d hours, as it is: estimate %s to %s.') % (c['name'], hours, eur(est.get('lo')), eur(est.get('hi'))),
                                    _('Reserve: %s. The house takes %d %% of the sale; it is locked until the close.') % (
                                        eur(reserve) if reserve else _('none'), round(((d.get('auction') or {}).get('rules') or {}).get('commission', 0.05) * 100))],
                   _('PUT IT UP'), lambda: cr.act('auction/list', {'id': c['id'], 'hours': hours, 'reserve': reserve}, _('Done: it is up for auction.')),
                   safe=True)
    elif action in ('select', 'repair', 'sell', 'return', 'auctionit'):
        c = cr.car(int(arg)) if str(arg or '').isdigit() else None
        if not c:
            return True
        if action == 'select':
            cr.act('car/select', {'id': c['id']}, _('Done: you race the %s.') % c['name'])
        elif action == 'repair':
            q = c.get('repair') or {}
            ig.ask(_('MEND IT ALL'), [_('%s: %s back to new for %s.') % (c['name'], ', '.join(part_name(x['part']).lower() for x in q.get('lines') or []),
                                                                         eur(q.get('pay', q.get('total'))))],
                   _('MEND'), lambda: cr.act('car/repair', {'id': c['id']}, _('Done: the %s is as new.') % c['name']))
        elif action == 'sell':
            ig.ask(_('SELL TO THE HOUSE'), [_('Sell the %s to the auction house now for %s, as it is?') % (c['name'], eur(c.get('house'))),
                                            _('At auction it is estimated at %s to %s.') % (eur((c.get('estimate') or {}).get('lo')),
                                                                                           eur((c.get('estimate') or {}).get('hi')))],
                   _('SELL'), lambda: cr.act('car/sell', {'id': c['id']}, _('Done: sold to the house.')), safe=True)
        elif action == 'return':
            q = c.get('repair') or {}
            ig.ask(_('GIVE BACK'), [_('Give the %s back? Its damage is paid: %s.') % (c['name'], eur(q.get('pay', q.get('total'))))], _('GIVE BACK'),
                   lambda: cr.act('car/return', {'id': c['id']}, _('Done: given back.')), safe=True)
        else:
            m['sub'], m['lcar'] = 'auctions', c['id']
    elif action == 'pack':                       # (a pack of the STORE: asked, paid, its cards face down on the table)
        p = next((x for x in (d.get('store') or {}).get('packs') or [] if x['key'] == arg), None)
        if p:
            def table():
                m['pack'], m['turned'] = (((cr.data or {}).get('store') or {}).get('last') or {}).get('id'), []
            ig.ask(_('OPEN A PACK'), [_('A %s pack for %s?') % (p['name'].lower(), eur(p['price'])),
                                      _('What is in it is luck: on average less than it costs.')],
                   _('OPEN'), lambda: cr.act('pack', {'pack': arg}, _('Your pack is on the table: turn the cards.'), table))
    elif action == 'turn':
        cards = ((d.get('store') or {}).get('last') or {}).get('cards') or []
        turned = m.setdefault('turned', [])
        for i in range(len(cards)) if arg == 'all' else [int(arg)] if str(arg).isdigit() else []:
            if i < len(cards) and i not in turned:
                turned.append(i)
        cr.msg = ''
    elif action == 'packdone':
        m['pack'], m['turned'] = None, []
    elif action == 'stchamp':
        m['stchamp'], m['stgrp'] = arg, None
    elif action == 'stgrp':
        m['stgrp'] = int(arg) if str(arg).isdigit() else None
    elif action == 'cal':                        # (the calendar in Google, Outlook, Apple's or a file: the browser)
        url = (d.get('calendarLinks') or {}).get(arg)
        if url:
            import webbrowser
            webbrowser.open(url)
            cr.msg, cr.ok = _('Opened in your browser: confirm it there.'), True
    elif action == 'answer':                     # (the press: an answer picked, then the next question)
        pr = cr.open_press()
        k, _sep, i = str(arg or '').partition(':')
        if pr and k.lstrip('-').isdigit() and i.lstrip('-').isdigit():
            qs = pr.get('questions') or []
            store = m.setdefault('answers', {}).setdefault(str(pr['id']), [None] * len(qs))
            if 0 <= int(k) < len(store):
                store[int(k)] = int(i)
                if int(k) < len(qs) - 1:
                    m['pq'] = int(k) + 1
    elif action == 'pq':
        m['pq'] = max(0, int(arg)) if str(arg).lstrip('-').isdigit() else 0
    elif action == 'presssend':
        pr = cr.open_press()
        if pr and str(pr['id']) == str(arg):
            store = [x if x is not None else -1 for x in (m.get('answers') or {}).get(str(pr['id'])) or []]
            m['pq'] = 0
            cr.act('press', {'id': pr['id'], 'answers': store}, _('Done: your answers are out.'))
    elif action == 'auf':
        m['auf'] = arg if arg in ('tier', 'all', 'drivers', 'house', 'mine') else 'tier'
    elif action == 'lh':
        m['lh'] = int(arg) if str(arg).isdigit() else 48
    elif action == 'lr':
        m['lr'] = arg if arg in ('none', 'lo', 'hi') else 'lo'
    elif action == 'lcar':
        m['lcar'] = int(arg) if str(arg).isdigit() else None
    else:
        return False
    return True


def page(ig, sub, subs):
    """A CAREER page (not LICENCES: ig_career.py's own)."""
    cr = _cr(ig)
    if cr is None:
        return empty(_('Loading…'))
    cr.refresh()
    d = cr.data
    if not d:
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]), empty(_('Loading your career…')))
    if d.get('closed'):
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]),
                   empty(_('CAREER opens soon. Meanwhile, the LICENCES are open.')))
    if not d.get('started'):
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]), _say(cr), start_page(ig, d, subs))
    m = ig.mem(TAB)
    if sub == 'garage':
        inner = col(garage(ig, d, cr, m), showroom(ig, d, cr, m))
    elif sub in ('event', 'calendar'):
        inner = (next_event if sub == 'event' else calendar)(ig, d, cr)
    else:
        inner = {'auctions': auctions, 'press': press, 'store': store}.get(sub, standings)(ig, d, cr, m)
    on = {'press': 'event', 'calendar': 'event', 'auctions': 'garage', 'store': 'garage'}.get(sub, sub)
    back = row(link(tab_id(TAB, 'sub', on), '‹  ' + dict(subs)[on]), pad=[0, 0, 0, 12]) if on != sub else None
    inner = col(back, inner) if back else inner
    return col(hero(ig, d, subs, on), _say(cr), inner)
