"""CAREER's own pages in the game, ROAD TO PRO (docs/career.md; server src/career.js): HQ (a menu of tiles: the next
event, the calendar, the standings, management, the garage, the showroom, the auction house; the press waiting, the
news, the jobs), NEXT EVENT (the rally open now and DRIVE, my route through it, my car, this rally's money), CALENDAR
(the season's 13 weeks, what comes next, the feed for Google Calendar and Outlook), STANDINGS (any championship, any
group), GARAGE & SHOWROOM (my cars: chassis, story, each part's life, repairs, the crew, the insurance; the season's
numbered runs of new cars), AUCTION HOUSE (used cars as they are: bid, sell, the house's own lots), MANAGEMENT (the
sponsors, the team, the money, the image), and from them the SPONSOR MARKET (pitches for the brands' seats) and the
PRESS (multiple-choice interviews). Before a career: the ladder, the Rookie licence it needs, and the two ways in.

The look (the user, 7 Dec 2026: "put some effort in graphics ... Images for sponsors, nice looking modern 2026 menu"):
LICENCES' black and white with hard edges and big numbers, the rally's photo behind, the game's own pictures of the
cars and their makers' logos, and the logos drawn for CAREER (careerart/: tools/career_art) for the championships,
the sponsors and the teams. Money is euros, the career's own (never ACR Daily's credits)."""
import os
import time

from . import career as careerdata
from .career import eur, part_name
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, BAD, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn,
                        chip, col, empty, img, kicker, line_row, picture, primary, quiet, row, sheet, size, sp, stack,
                        tab_id, tabs, txt)

TAB = 'career'
BLACK = '000000'
HERO_H = 214
LEFT_W, RIGHT_W, GAP = 1160, 660, 20
ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'careerart')
RALLY_PHOTO = {'Monte Carlo': 'monte-carlo', 'Greece': 'greece', 'Alsace': 'alsace', 'Wales': 'wales', 'Sweden': 'livigno'}
TIER_C = {'rookie': '30D158', 'club': '5BA8FF', 'national': 'BF5AF2', 'continental': 'FF9F0A', 'world': 'FFD60A'}
SOURCE = {'new': _('BOUGHT NEW'), 'auction': _('BOUGHT AT AUCTION'), 'rent': _('RENTED'), 'works': _('WORKS CAR')}
ORIGIN = {'dealer': _('DEALER-BUILT'), 'works': _('EX-WORKS'), 'house': _('FROM THE HOUSE')}
CREW_NAMES = {'privateer': _('PRIVATEER'), 'semipro': _('SEMI-PRO CREW'), 'works': _('WORKS CREW')}
CREW_WORDS = {'privateer': _('You and a friend with a toolbox. Full price at the Service Park and in the garage.'),
              'semipro': _('Mechanics who know the car: service time costs a quarter less, the garage 15 %% less.') % (),
              'works': _('A full crew: service time at half price, the garage 30 %% less.') % ()}
SIDE = {'modern': _('MODERN'), 'historic': _('HISTORIC')}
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
    """One of CAREER's logos (careerart/<name>: a sponsor's, a team's, a championship's), or None."""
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
    """The rally open now (or next) behind; the championship's logo, the season, and the money, reputation and place."""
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
                txt(_('%s  ·  %d STAGES A RALLY  ·  %s') % ((me.get('champName') or '').upper(), _tier(d).get('stages') or 0,
                                                           CREW_NAMES.get(me.get('crew'), '')),
                    15, 'bold', SOFT, sp=160, sh=True, pad=[0, 4 if mark else 0, 0, 0]),
                pad=[34, 22, 0, 0])
    money_fg = BAD if (me.get('money') or 0) < 0 else WHITE
    held = me.get('held') or 0
    stats = row(_stat(_('MONEY'), eur(me.get('money')), money_fg,
                      _('%s HELD IN BIDS') % eur(held) if held else _('%s TO SPEND') % eur(me.get('spendable')), w=270),
                _stat(_('REPUTATION'), '%d' % (me.get('rep') or 0), WHITE, (me.get('repLevel') or '').upper(), w=210),
                _stat(_('CHAMPIONSHIP'), place, GOOD if zone == 'up' else BAD if zone == 'down' else WHITE,
                      _('PROMOTION PLACE') if zone == 'up' else _('RELEGATION PLACE') if zone == 'down' else
                      (_('OF %d  ·  GROUP %s  ·  %d PTS') % (len(d.get('standings') or []), me.get('group') or 'A', (mine or {}).get('points', 0))
                       if len(d.get('groups') or []) > 1 else _('OF %d  ·  %d PTS') % (len(d.get('standings') or []), (mine or {}).get('points', 0))), w=230),
                pad=[0, 34, 34, 0], va='t')
    top = size(stack(back, veil, row(words, sp(fill=1), stats, va='t'), stripe), w=PAGE_W, h=HERO_H)
    return col(top, tabs(tab_id(TAB, 'sub'), _counted(d, subs), on, pad=[0, 12, 0, 16]))


def _counted(d, subs):
    """The tabs, with what waits on them: team offers and an open pitch window on MANAGEMENT, lots of my tier on the
    AUCTION HOUSE, the press on HQ."""
    dl = d.get('deals') or {}
    offers = len(dl.get('teamOffers') or []) + (1 if (d.get('season') or {}).get('pitch') else 0)
    press = len(((d.get('press') or {}).get('open')) or [])
    tier = (d.get('me') or {}).get('tier')
    lots = sum(1 for x in (d.get('auction') or {}).get('lots') or [] if x.get('tier') == tier and not x.get('mine'))
    out = []
    for key, label in subs:
        n = offers if key == 'manage' else lots if key == 'auctions' else press if key == 'hq' else 0
        out.append((key, label, n) if n else (key, label))
    return out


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
    # the ladder: five tiers, a championship of each side in each, the stages they drive of the route
    ladder = []
    for i, t in enumerate(rules.get('tiers') or []):
        colour = TIER_C.get(t['id'], ACC)
        sides = []
        for side in ('m', 'h'):
            c = champs.get('%s-%s' % (t['id'], side), {})
            mark = logo('champ', c.get('key'), 318)
            sides.append(col(mark or txt(c.get('name', '').upper(), 20, 'bold', WHITE),
                             txt(', '.join(x['name'] for x in c.get('cars') or []) or ', '.join(c.get('classes') or []),
                                 14, 'medium', MUTED, wrap=True, pad=[0, 2, 0, 10])))
        ladder.append(size(box(col(row(txt('%d' % (i + 1), 44, 'bold', colour), sp(12),
                                       col(txt(t['name'].upper(), 22, 'bold', WHITE, sp=120),
                                           kicker(_('%d stages') % (t.get('stages') or 0) + '  ·  ' + _days(t.get('days')), fg=colour)),
                                       va='c'),
                                   sp(h=10), *sides,
                                   kicker(_('licence: %s') % (t.get('licence') or '').capitalize())),
                               bg=PANEL, ol=LINE2, p=[16, 14, 16, 16]),
                           w=356, pad=[0 if i == 0 else 15, 0, 0, 0]))
    how = [_('A season is 13 weeks: four rallies of two weeks (weeks 1-2, 4-5, 7-8 and 10-11) and the Season Finale in week 12, '
             'one day of stages: double the prize money, half as many points again. Week 13 is the off-season. The best 4 of the 5 count.'),
           _('Every rally is one 20-stage route over three days. Each tier drives a part of it: Rookie the first 8 '
             'stages, Club 12, National 16, Continental 18, World all 20. Everyone drives; some drive more.'),
           _('Points as the world championship: 25-18-15-12-10-8-6-4-2-1, and 5-4-3-2-1 on the Power Stage. Past 30 drivers a '
             'championship is split into even groups; the top 20 %% of a group go up a tier at the season\'s end (with its licence), '
             'the bottom 15 %% down.') % (),
           _('You start with %s of savings and a backer from home: a new Mini and four rallies. Buy from the showroom\'s numbered '
             'run, or used at the auction house, as it is; a tier\'s licence buys its cars. Pitch to sponsors against your group; '
             'the press shapes what they think of you.') % eur(rules.get('startMoney'))]
    lic = d.get('licence') or {}
    earned = lic.get('earned', True)
    rm, rh = champs.get('rookie-m', {}), champs.get('rookie-h', {})

    def way(side, c):
        cars = ', '.join(x['name'] for x in c.get('cars') or [])
        face = col(kicker(SIDE[side]), logo('champ', c.get('key'), 330) or txt(c.get('name', '').upper(), 30, 'bold', WHITE),
                   txt(cars, 15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 10]),
                   txt(_('START HERE  ›') if earned else _('NEEDS THE ROOKIE LICENCE'), 18, 'bold', ACC_TEXT if earned else MUTED, sp=80))
        return size(btn(tab_id(TAB, 'start', side), c=face, bg=PANEL, hov=PANEL2, p=[22, 16, 22, 18], ol=LINE2, r=2), w=380,
                    pad=[0, 0, 16, 0])
    gate = None
    if not earned:
        n, total = lic.get('medalled', 0), lic.get('total', 15) or 15
        gate = _panel(_head(_('first, the rookie licence'), fg=ACC_TEXT),
                      row(txt('%d / %d' % (n, total), 44, 'bold', WHITE), sp(18),
                          col(txt(_('A medal on each of its tests: bronze or better.'), 18, 'semi', SOFT),
                              _bar(n, 420, 10, fg=GOOD if n == total else SLOW, of=total), pad=[0, 6, 0, 0]),
                          sp(fill=1), primary(tab_id(TAB, 'sub', 'licences'), _('LICENCES  ›'), va='c'), va='c'),
                      txt(_('Gold on every test earns the gold licence too, and %s.') % eur(3000), 15, 'medium', MUTED,
                          pad=[0, 8, 0, 0]),
                      w=780, bg=PANEL2, pad=[0, 0, 0, 16])
    return col(top, row(*ladder, va='t'), sp(h=18),
               row(size(col(*[row(size(box(None, bg=ACC), w=4, h=18), sp(12), txt(x, 17, 'medium', SOFT, wrap=True, fill=1),
                                  va='t', pad=[0, 0, 0, 12]) for x in how]), w=980), sp(40),
                   col(gate, kicker(_('your first championship')), row(way('modern', rm), way('historic', rh), pad=[0, 8, 0, 0], va='t')),
                   va='t'))


# ---------------------------------------------------------------------- HQ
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


def next_event(ig, d, cr):
    """NEXT EVENT: the rally open now (or next) with DRIVE, my part of the route, my car and its repairs, this rally's
    money; where I stand, the season, the deals, the jobs."""
    me = d.get('me') or {}
    tier = _tier(d)
    car = cr.active_car()
    left = [_rally_card(ig, d, cr, LEFT_W), sp(h=14)]
    # my car and this rally's money
    if car:
        est = car.get('estimate') or {}
        car_box = _panel(_head(_('your car'), _more('garage', _('GARAGE  ›'))),
                         row(_car_pic(car.get('car'), 260, 146), sp(18),
                             col(txt(car['name'].upper(), 22, 'bold', WHITE, wrap=True),
                                 txt(car.get('chassis') or SOURCE.get(car.get('source'), ''), 14, 'bold', MUTED, sp=60, pad=[0, 2, 0, 10]),
                                 _parts(car.get('condition'), 150, 96), fill=1), va='t'),
                         txt(_('Worth %s to %s at auction.') % (eur(est.get('lo')), eur(est.get('hi'))), 14, 'medium', MUTED, pad=[0, 10, 0, 0])
                         if est.get('lo') and car.get('source') in ('new', 'auction') else None,
                         w=700)
    else:
        car_box = _panel(_head(_('your car')), txt(_('NO CAR'), 30, 'bold', BAD),
                         txt(_('Buy one new at the SHOWROOM, used at the AUCTION HOUSE, or rent one by the rally.'), 16, 'medium', FG2, wrap=True),
                         row(primary(tab_id(TAB, 'sub', 'garage'), _('SHOWROOM'), sz=16, p=[20, 8, 20, 8]), sp(10),
                             quiet(tab_id(TAB, 'sub', 'auctions'), _('AUCTION HOUSE'), sz=16), pad=[0, 12, 0, 0]), w=700)
    ev = cr.round_event() or {}
    b = ev.get('budget') or {}
    rd = d.get('round') or {}
    fee = (tier.get('finaleEntry') if rd.get('finale') else tier.get('entry'))
    crew = (tier.get('crew') or {}).get(me.get('crew'), 0)
    money_lines = [(_('Entry'), eur(fee)), (_('Service Park'), _('%s a minute') % eur((tier.get('service') or {}).get(me.get('crew'), 0))),
                   (_('Crew'), eur(crew) if crew else _('none')), (_('Insurance'), eur(tier.get('insurance')) if me.get('insured') else _('none')),
                   (_('Your backer'), eur(tier.get('backer'))),
                   (_('Prize money'), eur(tier.get('finalePurse') if rd.get('finale') else tier.get('purse'))
                    + ('  ·  ' + _('x2, the Finale') if rd.get('finale') else ''))]
    money_box = _panel(_head(_('this rally\'s money')),
                       *[row(txt(k, 16, 'semi', FG2, fill=1), txt(v, 16, 'bold', WHITE), pad=[0, 0 if i == 0 else 6, 0, 0])
                         for i, (k, v) in enumerate(money_lines)],
                       txt(b.get('why'), 15, 'semi', BAD, wrap=True, pad=[0, 8, 0, 0]) if b.get('why') else None, w=440)
    left += [row(car_box, sp(GAP), money_box, va='t'), sp(h=14)]
    news = d.get('news') or []
    left.append(_panel(_head(_('news')), *[row(size(txt(_when(n['at'], '%d %b'), 15, 'bold', MUTED), w=90),
                                               txt(n['text'], 17, 'semi', SOFT, wrap=True, fill=1),
                                               txt(eur(n['amount'], True), 17, 'bold', GOOD if n['amount'] > 0 else BAD) if n.get('amount') else None,
                                               pad=[0, 0 if i == 0 else 8, 0, 0], va='t') for i, n in enumerate(news[:7])]
                       or [empty(_('Nothing yet.'))], w=LEFT_W))
    # the right: a promotion waiting, where I stand, the season, the deals, the jobs
    right = []
    if me.get('promo'):
        pr = me['promo']
        right += [_panel(kicker(_('promotion waiting'), fg=GOOD),
                         txt(_('Earn the %s licence to move up to the %s.') % (pr['licence'].capitalize(), pr['toName']), 18, 'semi',
                             WHITE, wrap=True),
                         txt(_('Earned before the season\'s second rally, you move up at once; later, at the season\'s end (%s at the latest).')
                             % pr['until'], 15, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]), w=RIGHT_W, bg=PANEL2), sp(h=14)]
    right += [_panel(_head(_('the championship'), _more('standings', _('ALL  ›'))), _standings_rows(d.get('standings') or [], 8, 'hqst'),
                     w=RIGHT_W), sp(h=14)]
    right += [_panel(_head(_('the season'), _more('season', _('SEASON  ›'))), *_season_rows(d), w=RIGHT_W), sp(h=14)]
    dl = d.get('deals') or {}
    offers = len(dl.get('teamOffers') or [])
    marks = []
    for c in dl.get('contracts') or []:
        m = logo(c['kind'], c.get('key'), 192)
        marks.append(size(box(m or txt((c.get('name') or '').upper(), 16, 'bold', WHITE), bg=BLACK, ol=LINE2, p=[4, 4, 4, 4]),
                          pad=[0 if not marks else 10, 0, 0, 0]))
    right += [_panel(_head(_('your deals'), _more('manage', (_n(offers, _('%d OFFER  ›'), _('%d OFFERS  ›'))) if offers else _('MANAGEMENT  ›'))),
                     row(*marks) if marks else txt(_('Your backer only: pitch to the brands in the sponsor market.'), 17, 'medium', MUTED), w=RIGHT_W), sp(h=14)]
    right.append(_panel(_head(_('this week\'s jobs')), *_jobs(d.get('jobs') or []), w=RIGHT_W))
    return row(col(*left), sp(GAP), col(*right), va='t')


SIDE_LABEL = {'test': _('TEST DAY'), 'fanshow': _('FAN SHOW'), 'sponsor': _('SPONSOR DAY'), 'friendly': _('WEEKEND FRIENDLY')}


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
    if x.get('kind') == 'friendly' and any(y.get('registered') for y in x.get('slots') or []):
        return _('REGISTERED'), GOOD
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


def _jobs(jobs):
    # (a tick as a square, filled when done: the game's font has no check mark, test_ingame_glyphs.py)
    return [row(size(box(None, bg=GOOD if j.get('done') else PANEL2, ol=GOOD if j.get('done') else LINE2), w=14, h=14), sp(12),
                txt(j['name'], 17, 'semi', SOFT if not j.get('done') else MUTED, fill=1), txt(eur(j['pay']), 17, 'bold', GOOD),
                pad=[0, 6, 0, 0], va='c') for j in jobs] or [empty(_('None this week.'))]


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
    """The off weeks' side events, one card each: what it is, its week, what it pays, mine; the friendly's two sessions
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
        if x.get('kind') == 'friendly':
            mine = next((y for y in x.get('slots') or [] if y.get('registered')), None)
            for y in x.get('slots') or []:
                when = _when(y['starts'], '%a %d %b  %H:%M') + ' UTC'
                if y.get('registered'):
                    act = chip(_('REGISTERED'), fg=BG, bg=GOOD)
                elif mine or now >= y['starts']:
                    act = None
                elif y.get('series'):
                    act = primary(tab_id(TAB, 'friendly', '%s:%d' % (y['series'], y['starts'])), _('REGISTER'), sz=14, p=[14, 5, 14, 5])
                else:
                    act = txt(_('registration soon'), 13, 'semi', MUTED)
                lines.append(row(col(txt(y.get('name', '').upper(), 15, 'bold', WHITE), txt(when, 13, 'bold', MUTED, sp=40), fill=1),
                                 txt(_n(y.get('signups') or 0, _('%d in'), _('%d in')), 13, 'bold', MUTED), sp(10), act,
                                 va='c', pad=[0, 8, 0, 0]))
            lines.append(txt(_('One of the two: live, one car at a time, in your career car. RALLIES has it at its start.'),
                             13, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]))
        elif open_ and not (x.get('me') or {}).get('status'):
            lines.append(txt(_('Open RALLIES to drive it: your career car, nothing to pay.'), 14, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]))
        elif x.get('status') == 'upcoming':
            lines.append(txt(_('OPENS IN %s') % _left(x['opens'] - now), 14, 'bold', MUTED, pad=[0, 6, 0, 0]))
        body = box(col(row(txt(res, 20, 'bold', fg), sp(fill=1), txt(_n(x.get('stages') or 0, _('%d stage'), _('%d stages')), 14, 'bold', MUTED),
                           va='c'), *lines),
                   bg=PANEL, ol=WHITE if open_ else LINE2, p=[14, 10, 14, 12])
        cards.append(size(col(face, body), w=cw, pad=[0 if i == 0 else 15, 0, 0, 0]))
    return col(row(kicker(_('the off weeks  ·  side events')), sp(fill=1),
                   txt(_('NO POINTS: MONEY, REPUTATION, A SPONSOR. HARDCORE MODE, THE CAR\'S DAMAGE IN AND OUT.'), 13, 'bold', MUTED, sp=60),
                   va='c', pad=[0, 0, 0, 10]),
               row(*cards, va='t'))


# ---------------------------------------------------------------------- STANDINGS
def standings(ig, d, cr, m):
    rules = d.get('rules') or {}
    mine = (d.get('me') or {}).get('champ')
    pick = m.get('stchamp') or mine
    grid = []
    for side in ('modern', 'historic'):
        cells = []
        for c in rules.get('champs') or []:
            if c.get('side') != side:
                continue
            here = c['key'] == pick
            face = logo('champ', c['key'], 324) or txt(c['name'].upper(), 18, 'bold', WHITE if here else FG2, sp=60)
            cells.append(size(btn(tab_id(TAB, 'stchamp', c['key']), c=col(face, txt(_('YOURS') if c['key'] == mine else ' ', 12, 'bold', ACC_TEXT, sp=120, pad=[6, 0, 0, 0])),
                                  bg=PANEL2 if here else '-', hov=PANEL2, ol=WHITE if here else LINE2, olw=2 if here else 1, p=[4, 4, 4, 6], r=2),
                              w=348, pad=[0 if not cells else 25, 0, 0, 0]))
        grid.append(row(*cells, pad=[0, 0 if not grid else 10, 0, 0]))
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
                 txt(_('At the season\'s end, of the drivers who started %d rallies or more:') % rules.get('minRounds', 3), 16, 'semi',
                     SOFT, wrap=True, pad=[0, 0, 0, 8]),
                 row(size(box(None, bg=GOOD), w=4, h=20), txt(_('  the top %d %% go up a tier (with its licence)') % round((rules.get('up') or 0.2) * 100),
                                                              16, 'semi', SOFT), va='c'),
                 row(size(box(None, bg=BAD), w=4, h=20), txt(_('  the bottom %d %% go down') % round((rules.get('down') or 0.15) * 100), 16, 'semi', SOFT),
                     va='c', pad=[0, 6, 0, 0]),
                 txt(_('Points: %s; the Power Stage %s. The Season Finale: %s. The best %d of %d count.') % (
                     '-'.join(str(x) for x in (rules.get('points') or {}).get('table') or []),
                     '-'.join(str(x) for x in rules.get('power') or []),
                     '-'.join(str(x) for x in ((rules.get('finale') or {}).get('points') or {}).get('table') or []),
                     rules.get('best') or 4, rules.get('rallies') or 5), 15, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                 txt(_('Groups: more than %d drivers in a championship are split into even groups, dealt by driver rating each season; '
                       'points, prize money and promotion are a group\'s.') % ((rules.get('groups') or {}).get('max') or 30),
                     15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]),
                 txt(_('Now: %d up, %d down, of %d classified.') % (z.get('up', 0), z.get('down', 0), z.get('classified', 0)),
                     15, 'bold', FG2, pad=[0, 10, 0, 0]) if pick == mine else None,
                 sp(h=16),
                 _head(_('the championship')),
                 txt('%s  ·  %s' % ((t.get('name') or '').upper(), SIDE.get(c.get('side'), '')), 16, 'bold', TIER_C.get(c.get('tier'), ACC), sp=100),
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
    me = d.get('me') or {}
    rules = d.get('rules') or {}
    tier = _tier(d)
    cars = d.get('cars') or []
    lots = {x['id']: x for x in (d.get('auction') or {}).get('lots') or []}
    cards = []
    for c in cars:
        acts = []
        listed = c.get('listed')
        q = c.get('repair') or {}
        if listed:
            lot = lots.get(listed) or {}
            acts.append(quiet(tab_id(TAB, 'sub', 'auctions'), _('SEE THE LOT  ›'), sz=15, pad=[0, 0, 8, 0]))
            if lot and not lot.get('bids'):
                acts.append(quiet(tab_id(TAB, 'withdraw', listed), _('WITHDRAW'), sz=15))
        else:
            if not c.get('active'):
                acts.append(quiet(tab_id(TAB, 'select', c['id']), _('RACE THIS CAR'), sz=15, pad=[0, 0, 8, 0]))
            if q.get('lines'):
                acts.append(quiet(tab_id(TAB, 'repair', c['id']), _('REPAIR  ·  %s') % eur(q.get('total')), sz=15, pad=[0, 0, 8, 0]))
            if c.get('source') in ('new', 'auction'):
                acts.append(quiet(tab_id(TAB, 'auctionit', c['id']), _('AUCTION IT'), sz=15, pad=[0, 0, 8, 0]))
                acts.append(quiet(tab_id(TAB, 'sell', c['id']), _('SELL NOW  ·  %s') % eur(c.get('house')), sz=15))
            elif c.get('source') == 'rent':
                acts.append(quiet(tab_id(TAB, 'return', c['id']), _('GIVE BACK'), sz=15))
        est = c.get('estimate') or {}
        chips = row(chip(_('RACING'), bg=ACC) if c.get('active') else None, sp(8) if c.get('active') else None,
                    chip(_('AT AUCTION'), fg=BG, bg=SLOW) if listed else None, sp(8) if listed else None,
                    chip(SOURCE.get(c.get('source'), ''), bg=PANEL2), sp(8),
                    chip(_('NOT YOUR CLASS'), fg=BG, bg=SLOW) if not c.get('fits') else None, va='c')
        plate = box(row(col(kicker(_('chassis')), txt(_chassis(c) or '-', 17, 'bold', WHITE)), sp(26),
                        col(kicker(_('origin')), txt(ORIGIN.get(c.get('origin'), '-'), 17, 'bold', SOFT)), sp(26),
                        col(kicker(_('story')), txt(_story(c), 17, 'bold', SOFT)), va='t'),
                    bg=BLACK, ol=LINE2, p=[14, 8, 14, 10])
        worth = None
        if c.get('source') in ('new', 'auction') and est.get('lo'):
            worth = col(kicker(_('auction estimate')), txt('%s - %s' % (eur(est['lo']), eur(est['hi'])), 22, 'bold', WHITE),
                        txt(_('the house pays %s now') % eur(c.get('house')), 14, 'bold', MUTED, sp=40), al='r')
        elif c.get('rent'):
            worth = col(kicker(_('rent')), txt(_('%s a rally') % eur(c.get('rent')), 22, 'bold', WHITE), al='r')
        body = col(row(col(txt(c['name'].upper(), 28, 'bold', WHITE), txt(c.get('cls') or '', 15, 'bold', MUTED, sp=80)), sp(fill=1), worth, va='t'),
                   size(chips, pad=[0, 8, 0, 10]), plate,
                   row(col(kicker(_('condition'), pad=[0, 0, 0, 6]), _parts(c.get('condition'), 200)), sp(fill=1),
                       col(kicker(_('the garage bill'), pad=[0, 0, 0, 6]), txt(eur(q.get('total')) if q.get('lines') else _('nothing to mend'), 20, 'bold', WHITE),
                           txt(_('the insurer pays %s') % eur(q.get('insurer')) if q.get('insurer') else '', 14, 'bold', GOOD), al='r'),
                       va='t', pad=[0, 12, 0, 0]),
                   row(*acts, pad=[0, 14, 0, 0]) if acts else None, fill=1)
        cards.append(_panel(row(_car_pic(c.get('car'), 400, 225), sp(22), body, va='t'), w=LEFT_W, pad=[0, 0, 0, 14]))
    if not cars:
        cards.append(_panel(txt(_('NO CAR YET'), 30, 'bold', WHITE),
                            txt(_('Buy one new at the SHOWROOM below, used at the AUCTION HOUSE (as it is), or rent one by the rally.'), 17, 'medium', FG2),
                            row(quiet(tab_id(TAB, 'sub', 'auctions'), _('AUCTION HOUSE'), sz=16), pad=[0, 12, 0, 0]),
                            w=LEFT_W, pad=[0, 0, 0, 14]))
    # the crew and the insurance
    crews = []
    for k in careerdata.CREWS:
        here = me.get('crew') == k
        fee = (tier.get('crew') or {}).get(k, 0)
        crews.append(size(btn(tab_id(TAB, 'crew', k), c=col(txt(CREW_NAMES[k], 15, 'bold', BG if here else WHITE, sp=60),
                                                            txt((_('%s a rally') % eur(fee)) if fee else _('free'), 15, 'bold', BG if here else FG2),
                                                            txt(_('service %s/min') % eur((tier.get('service') or {}).get(k)), 14, 'semi', BG if here else MUTED)),
                              bg=WHITE if here else PANEL2, hov=PANEL2, p=[12, 10, 12, 10], r=2), w=196, pad=[0 if not crews else 8, 0, 0, 0]))
    ins = me.get('insured')
    setup = _panel(_head(_('your crew')), row(*crews),
                   txt(CREW_WORDS.get(me.get('crew'), ''), 15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 14]),
                   _head(_('insurance')),
                   row(btn(tab_id(TAB, 'insure', 'off' if ins else 'on'), _('INSURED  ·  %s A RALLY') % eur(tier.get('insurance'))
                           if ins else _('NOT INSURED  ·  INSURE FOR %s A RALLY') % eur(tier.get('insurance')),
                           bg=GOOD if ins else PANEL2, hov=PANEL2, fg=BG if ins else WHITE, hfg=WHITE, sz=15, f='bold', p=[14, 8, 14, 8], r=2)),
                   txt(_('The insurer pays 75 %% of a garage bill above %s.') % eur((rules.get('insurance') or {}).get('excess', 150) * (tier.get('m') or 1)),
                       15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]), w=RIGHT_W)
    where = _panel(_head(_('more cars')),
                   txt(_('New: the SHOWROOM below, this season\'s numbered runs. Used: the AUCTION HOUSE, as they are.'), 15, 'medium', FG2, wrap=True),
                   row(btn(tab_id(TAB, 'sub', 'auctions'), c=col(kicker(_('used')), txt(_('THE AUCTION HOUSE'), 24, 'bold', WHITE),
                                                                   txt(_('As they are: damage and all'), 14, 'medium', FG2)),
                           bg=PANEL2, hov=LINE2, p=[16, 12, 16, 14], r=2, fill=1), pad=[0, 10, 0, 0]),
                   w=RIGHT_W, pad=[0, 14, 0, 0])
    return row(col(*cards), sp(GAP), col(setup, where), va='t')


# ---------------------------------------------------------------------- AUCTIONS
def _lot(d, x, now, w):
    me = d.get('me') or {}
    fits = me.get('champ') in (x.get('champs') or [])
    # (the house, the only AI seller: its lot's story; a driver's lot: theirs)
    origin = (_('THE HOUSE  ·  %s') % x['tale'].upper() if x.get('tale') else _('THE HOUSE')) if x.get('house') else \
        (_('YOUR LOT') if x.get('mine') else _('A DRIVER\'S: %s') % (x.get('seller') or '?'))
    locked = bool(x.get('tier')) and x['tier'] not in (me.get('licences') or [x['tier']])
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
    elif locked:                                 # (a tier's licence buys its cars)
        act = box(txt(_('NEEDS THE %s LICENCE') % x['tier'].upper(), 14, 'bold', TIER_C.get(x['tier'], MUTED), sp=60),
                  ol=TIER_C.get(x['tier'], LINE2), p=[14, 8, 14, 8])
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
                                     'held from your own money until you are outbid or the lot closes; a bid in the last %d minutes moves the '
                                     'close on. The house takes %d %% of a sale, and buys any car at once for %d %% of its value.')
                                   % ((rules.get('snipeMs') or 300000) // 60000, round((rules.get('commission') or 0.05) * 100),
                                      round((rules.get('houseShare') or 0.6) * 100)), 15, 'medium', FG2, wrap=True), w=1100, pad=[0, 4, 0, 0])),
                      sp(fill=1),
                      _stat(_('HELD IN YOUR BIDS'), eur(me.get('held') or 0), SOFT, w=250),
                      _stat(_('FREE TO BID'), eur(max(0, free)), WHITE if free > 0 else BAD, _('YOUR OWN MONEY ONLY'), w=250), va='t'),
                  w=PAGE_W, pad=[0, 0, 0, 14])
    bar = row(tabs(tab_id(TAB, 'auf'), [('tier', _('YOUR TIER'), counts['tier']), ('all', _('ALL TIERS'), counts['all']),
                                         ('drivers', _('FROM DRIVERS'), counts['drivers']), ('house', _('FROM THE HOUSE'), counts['house']),
                                         ('mine', _('LEADING  ·  YOUR LOTS'), counts['mine'])], f, count_bg=LINE2), pad=[0, 0, 0, 12])
    # selling: a car of mine up for auction, or to the house now
    mine_cars = [c for c in d.get('cars') or [] if c.get('source') in ('new', 'auction') and not c.get('listed')]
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



def _offer(d, kind, o, label, lines, w=RIGHT_W):
    face = logo(kind, o.get('key'), 270)
    return _panel(row(size(box(None, bg=_hex(o.get('color'))), w=6, h=90), sp(14),
                      col(face or txt((o.get('name') or '').upper(), 22, 'bold', WHITE), row(chip(label, bg=PANEL2), pad=[0, 4, 0, 8]),
                          *[txt(x, 15, 'medium', FG2, wrap=True, pad=[0, 2, 0, 0]) for x in lines], fill=1), va='t'),
                  row(sp(fill=1), quiet(tab_id(TAB, 'decline', '%s:%s' % (kind, o['key'])), _('NO THANKS'), sz=14, pad=[0, 0, 8, 0]),
                      primary(tab_id(TAB, 'sign', '%s:%s' % (kind, o['key'])), _('SIGN'), sz=16, p=[22, 7, 22, 7]), pad=[0, 12, 0, 0]),
                  w=w, pad=[0, 0, 0, 14])


# ====================================================================== ROAD TO PRO (the user, 14 Dec 2026)
# "a special HQ menu: calendar (downloadable, synced with Gmail or Outlook), auction house, next (current) event,
# saloon/dealers, standings, management (sponsors, money)... make use of the tiles, tabs": HQ is a menu of tiles, each
# a page's door with what waits there; the design canvas (claude.ai/artifact/5HyCQPA9uRwTRa4VMDKMdS) has every page.
TILE_GAP = 16
TILE_W = (PAGE_W - 4 * TILE_GAP) // 5
TILE_H = 300
WEEK_MS = 7 * 86400000
TRAIT_C = {'showman': SLOW, 'professional': '5BA8FF', 'fans': GOOD}
TRAIT_NAMES = {'showman': _('SHOWMAN'), 'professional': _('PROFESSIONAL'), 'fans': _('FAN FAVOURITE')}


def _tile(sub, kick, parts, w=TILE_W, h=TILE_H, fg=MUTED):
    """A tile of the HQ menu: a page's door, what waits there on it."""
    face = col(kicker(kick, fg=fg), *parts, pad=[22, 18, 22, 18], al='f', va='f')
    return size(btn(tab_id(TAB, 'sub', sub), c=face, bg=PANEL, hov=PANEL2, ol=LINE2, p=[0, 0, 0, 0], al='f', va='f'), w=w, h=h)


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
        if x.get('kind') == 'friendly':
            for y in x.get('slots') or []:
                if y['starts'] > now:
                    out.append((y['starts'], _('LIVE'), _('WEEKEND FRIENDLY  ·  %s') % y.get('name', '').upper(),
                                _when(y['starts'], '%a %d %b %H:%M'), _('REGISTERED') if y.get('registered') else _('REGISTER')))
            continue
        out.append((x['opens'], _('WEEK %d') % x.get('week', 0), (x.get('name') or '').upper(),
                    _when(x['opens'], '%a %d %b') + ' - ' + _when(x['closes'] - 1, '%a %d %b'), x.get('pay') or ''))
    p = s.get('pitch') or s.get('nextPitch')
    if p and p.get('closes', 0) > now:
        out.append((p['opens'], _('MARKET'), _('SPONSOR PITCH WINDOW'), _when(p['opens'], '%a %d %b') + ' - ' + _when(p['closes'] - 1, '%a %d %b'),
                    _('FOR NEXT SEASON') if p.get('win') == 0 else _('FOR THE REST OF THE SEASON')))
    off = s.get('offSeason') or {}
    if off.get('closes', 0) > now:
        out.append((off['opens'], _('WEEK 13'), _('OFF-SEASON'), _when(off['opens'], '%a %d %b') + ' - ' + _when(off['closes'] - 1, '%a %d %b'),
                    _('NEW BATCH  ·  MEDIA DAY  ·  NO EVENTS')))
    return sorted(out, key=lambda o: o[0])


def hq(ig, d, cr):
    """HQ: the menu. The next event as the big tile, the six doors around it (calendar, standings, management, garage,
    showroom, auction house), the press waiting, the news, this week's jobs."""
    now = time.time() * 1000
    me, s = d.get('me') or {}, d.get('season') or {}
    rules = d.get('rules') or {}
    tier = _tier(d)
    rd = d.get('round')
    nxt = None if rd else s.get('next')
    shown = rd or nxt or {}
    big_w, big_h = 2 * TILE_W + TILE_GAP, 2 * TILE_H + TILE_GAP
    pic = picture(RALLY_PHOTO.get(shown.get('rally') or '', 'remix'), big_w, big_h)
    back = img(pic, big_w, big_h) if pic else size(box(None, bg=PANEL2), w=big_w, h=big_h)
    stages = (tier.get('finaleStages') if shown.get('finale') else tier.get('stages')) or 0
    if rd:
        label = _('SEASON FINALE') if rd.get('finale') else _('RALLY %d OF %d') % (rd.get('no') or 1, len(s.get('rallies') or []) or 5)
        mine = rd.get('me') or {}
        state = chip(_('OPEN NOW'), fg=BG, bg=GOOD) if not mine.get('status') else \
            chip(_('P%s') % mine['pos'], fg=BG, bg=WHITE) if mine.get('pos') else chip(_('DNF'), bg=BAD) if mine.get('status') == 'dnf' else \
            chip(_('IN PROGRESS'), fg=BG, bg=SLOW)
        line = _('SS1 TO SS%d  ·  %s  ·  CLOSES IN %s') % (stages, _days(rd.get('days')).upper(), _left(rd['closes'] - now))
    elif nxt:
        label, state = _('NEXT  ·  RALLY %d') % nxt['no'], chip(_('OPENS IN %s') % _left(nxt['opens'] - now), bg=BLACK)
        line = _('OPENS %s') % _when(nxt['opens'], '%a %d %b %H:%M')
    else:
        off = s.get('offSeason') or {}
        label, state = _('OFF-SEASON'), chip(_('%s STARTS IN %s') % ((off.get('next') or '').upper(), _left((off.get('nextStarts') or now) - now)), bg=BLACK)
        line = _('THE SHOWROOM\'S NEW BATCH, THE MEDIA DAY, THE SPONSOR PITCHES')
    title = (shown.get('rally') or _('SEE YOU NEXT SEASON')).upper()
    big = size(btn(tab_id(TAB, 'sub', 'event'), c=stack(back, box(None, bg=BLACK, a=0.45),
                                                        col(row(chip(label, bg=ACC), sp(8), state, va='c'), sp(h=1, fill=1),
                                                            txt(title, 110 if len(title) < 12 else 80, 'bold', WHITE, sh=True),
                                                            txt(line, 17, 'bold', SOFT, sp=120, sh=True),
                                                            row(box(txt(_('DRIVE  ›') if rd and not (rd.get('me') or {}).get('status') else _('OPEN  ›'),
                                                                        28, 'bold', BG), bg=WHITE, p=[30, 10, 30, 10]), sp(18),
                                                                txt(_('ENTRY %s  ·  PRIZE MONEY %s') % (
                                                                    eur(tier.get('finaleEntry') if shown.get('finale') else tier.get('entry')),
                                                                    eur(tier.get('finalePurse') if shown.get('finale') else tier.get('purse'))),
                                                                    15, 'bold', SOFT, sp=100, sh=True), va='c', pad=[0, 18, 0, 0]),
                                                            pad=[30, 26, 30, 26], al='f', va='f')),
                   bg=BG, hov=LINE2, p=[2, 2, 2, 2], al='f', va='f'), w=big_w, h=big_h)
    # the calendar
    coming = [c for c in _coming(d, now) if c[0] > now]
    cal = _tile('calendar', _('calendar'), [
        txt(_('WEEK %d / %d') % (s.get('week') or 1, s.get('weeks') or 13), 40, 'bold', WHITE, pad=[0, 8, 0, 14]),
        _week_strip(d, TILE_W - 44), sp(h=1, fill=1),
        txt(_('Next: %s, %s') % (coming[0][2].title(), coming[0][3]) if coming else _('Nothing more this season.'), 15, 'semi', SOFT, wrap=True),
        txt(_('SYNC TO GOOGLE / OUTLOOK  ›'), 13, 'bold', ACC_TEXT, sp=120, pad=[0, 8, 0, 0])])
    # the standings
    st = d.get('standings') or []
    mine = next((r for r in st if r.get('me')), None)
    shown_rows = st[:3] + ([mine] if mine and mine['pos'] > 3 else [])
    groups = d.get('groups') or []
    stand = _tile('standings', _('standings') + ('  ·  ' + _('group %s') % me.get('group') if len(groups) > 1 else ''), [
        sp(h=8)] + [row(size(txt('%d' % r['pos'], 16, 'bold', GOOD if r.get('zone') == 'up' else BAD if r.get('zone') == 'down' else MUTED), w=30),
                        txt(_('You') if r.get('me') else r.get('name') or '', 16, 'bold' if r.get('me') else 'semi', WHITE if r.get('me') else SOFT, fill=1),
                        txt('%d' % r.get('points', 0), 16, 'bold', WHITE), va='c', pad=[0, 6, 0, 0]) for r in shown_rows] + [
        sp(h=1, fill=1) if shown_rows else txt(_('Nobody has driven a rally yet.'), 15, 'semi', MUTED, wrap=True, pad=[0, 10, 0, 0]),
        sp(h=1, fill=1) if not shown_rows else None,
        txt(_('TOP %d %% GO UP  ·  BEST %d OF %d COUNT') % (round((rules.get('up') or 0.2) * 100), rules.get('best') or 4,
                                                              rules.get('rallies') or 5), 12, 'bold', MUTED, sp=80)])
    # management: sponsors, money
    dl = d.get('deals') or {}
    marks = []
    for c in [x for x in dl.get('contracts') or [] if x.get('state', 'active') == 'active'][:2]:
        m_ = logo(c['kind'], c.get('key'), 140)
        marks.append(size(box(m_ or txt((c.get('name') or '').upper(), 13, 'bold', WHITE), bg=BLACK, ol=LINE2, p=[3, 3, 3, 3]),
                          pad=[0 if not marks else 8, 0, 0, 0]))
    net = sum((r.get('own') or 0) + (r.get('team') or 0) for r in (d.get('money') or {}).get('season') or [] if r.get('kind') not in ('start', 'adjust'))
    mk = d.get('market') or {}
    window = (s.get('pitch') or {})
    mgmt = _tile('manage', _('management'), [
        size(row(*marks) if marks else txt(_('BACKER ONLY'), 16, 'bold', SOFT, sp=80), pad=[0, 10, 0, 0]),
        txt(eur(net, True), 38, 'bold', GOOD if net >= 0 else BAD, pad=[0, 12, 0, 0]),
        kicker(_('this season, in minus out'), fg=SOFT), sp(h=1, fill=1),
        txt(_('PITCH WINDOW OPEN: %s LEFT') % _left(window['closes'] - now) if window else
            _('Backer %s a rally  ·  %s') % (eur((mk.get('backer') or {}).get('retainer')), _n(len(dl.get('teamOffers') or []), _('%d team offer'), _('%d team offers'))),
            14, 'bold', GOOD if window else FG2, wrap=True)])
    # the garage
    car = cr.active_car()
    if car:
        rows_ = sorted(((k, v) for k, v in (car.get('condition') or {}).items() if isinstance(v, (int, float)) and v < 99.95), key=lambda kv: kv[1])[:2]
        q = car.get('repair') or {}
        gar = _tile('garage', _('garage'), [
            txt(car['name'].upper(), 30, 'bold', WHITE, wrap=True, pad=[0, 8, 0, 0]),
            txt(_chassis(car) or SOURCE.get(car.get('source'), ''), 13, 'bold', MUTED, sp=60, pad=[0, 4, 0, 12]),
            col(*[row(size(txt(part_name(k).upper(), 13, 'bold', FG2), w=96), _bar(v, TILE_W - 44 - 150), txt(' %d %%' % round(v), 14, 'bold', WHITE),
                      va='c', pad=[0, 0 if i == 0 else 6, 0, 0]) for i, (k, v) in enumerate(rows_)]) if rows_ else txt(_('AS NEW'), 15, 'bold', GOOD, sp=80),
            sp(h=1, fill=1),
            txt(_('REPAIRS %s') % eur(q.get('total')) if q.get('lines') else _('READY TO RACE'), 13, 'bold', SLOW if q.get('lines') else GOOD, sp=100)])
    else:
        gar = _tile('garage', _('garage'), [txt(_('NO CAR'), 40, 'bold', BAD, pad=[0, 8, 0, 0]),
                                            txt(_('Buy one at the showroom, used at the auction house, or rent one by the rally.'), 15, 'semi', SOFT, wrap=True),
                                            sp(h=1, fill=1), txt(_('TO THE SHOWROOM  ›'), 13, 'bold', ACC_TEXT, sp=120)])
    # the showroom
    new = (d.get('dealer') or {}).get('new') or []
    mine_cars = [c for c in new if me.get('champ') in (c.get('champs') or [])]
    show = _tile('garage', _('showroom'), [
        txt(_('THE %s BATCH') % ((d.get('dealer') or {}).get('batch') or '').upper(), 30, 'bold', WHITE, wrap=True, pad=[0, 8, 0, 8]),
        *[row(txt(c['name'], 15, 'semi', SOFT, fill=1), txt(_('%d / %d LEFT') % (c.get('left', 0), c.get('run', 0)), 13, 'bold',
                                                         WHITE if c.get('left', 0) > (c.get('run') or 1) // 4 else SLOW, sp=60), va='c', pad=[0, 4, 0, 0])
          for c in mine_cars[:3]],
        sp(h=1, fill=1),
        txt(_n(sum(1 for c in new if c.get('locked')), _('%d car needs a higher licence'), _('%d cars need a higher licence')), 13, 'bold', MUTED, sp=60)])
    # the auction house
    lots = (d.get('auction') or {}).get('lots') or []
    mine_lots = [x for x in lots if x.get('tier') == me.get('tier')]
    soon = sum(1 for x in mine_lots if (x.get('closes') or 0) - now < 86400000)
    lead = sum(1 for x in lots if x.get('leading'))
    auc = _tile('auctions', _('auction house'), [
        txt(_n(len(mine_lots), _('%d LOT'), _('%d LOTS')), 40, 'bold', WHITE, pad=[0, 8, 0, 8]),
        txt(_('%d from drivers, %d from the house. %d close today.') % (sum(1 for x in mine_lots if not x.get('house')),
                                                                        sum(1 for x in mine_lots if x.get('house')), soon), 15, 'semi', SOFT, wrap=True),
        sp(h=1, fill=1),
        txt(_('YOU LEAD ON %d') % lead if lead else _('IN YOUR TIER'), 13, 'bold', GOOD if lead else MUTED, sp=100)])
    grid = row(big, sp(TILE_GAP),
               col(row(cal, sp(TILE_GAP), stand, sp(TILE_GAP), mgmt), sp(h=TILE_GAP), row(gar, sp(TILE_GAP), show, sp(TILE_GAP), auc)), va='t')
    # the press, the news, the jobs
    pr = cr.open_press()
    press = btn(tab_id(TAB, 'sub', 'press'), c=row(txt(_('PRESS IS WAITING'), 15, 'bold', WHITE, sp=120), sp(12),
                                                    txt(pr.get('title') or '', 15, 'semi', WHITE), sp(12),
                                                    txt(_n(len(pr.get('questions') or []), _('%d QUESTION  ›'), _('%d QUESTIONS  ›')), 15, 'bold', WHITE, sp=80), va='c'),
                bg=ACC, hov=BAD, p=[18, 12, 18, 12]) if pr else None
    news = d.get('news') or []
    news_row = _panel(row(kicker(_('news')), sp(20),
                          *[row(txt(n['text'], 15, 'semi', SOFT), sp(8),
                                txt(eur(n['amount'], True), 15, 'bold', GOOD if n['amount'] > 0 else BAD) if n.get('amount') else None, sp(28), va='c')
                            for n in news[:2]] or [txt(_('Nothing yet.'), 15, 'semi', MUTED)], va='c'), p=[22, 14, 22, 14])
    jobs = d.get('jobs') or []
    jobs_row = _panel(row(kicker(_('this week\'s jobs')), sp(16),
                          *[row(size(box(None, bg=GOOD if j.get('done') else PANEL2, ol=GOOD if j.get('done') else LINE2), w=12, h=12), sp(8),
                                txt(j['name'], 14, 'semi', MUTED if j.get('done') else SOFT), sp(18), va='c') for j in jobs[:3]], va='c'),
                      p=[22, 14, 22, 14])
    return col(grid, sp(h=TILE_GAP), row(press, sp(TILE_GAP) if press else None, size(news_row, fill=1), sp(TILE_GAP), jobs_row, va='t'))


# ---------------------------------------------------------------------- CALENDAR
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
    sides = {x.get('week'): x for x in d.get('sides') or [] if x.get('kind') != 'friendly'}
    friendly = next((x for x in d.get('sides') or [] if x.get('kind') == 'friendly'), None)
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
    if friendly:
        fi = next((k for k, (wk, _k2, _ws) in enumerate(weeks) if wk == friendly.get('week')), None)
        if fi is not None:
            fr = row(size(sp(), w=fi * (cw + gap)), size(box(col(txt(_('FRIENDLY'), 11, 'bold', GOOD, sp=100),
                                                                  txt(_('SAT  ·  SUN'), 13, 'bold', WHITE)), bg=BLACK, ol=GOOD, p=[8, 6, 8, 6]),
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
    return col(row(col(timeline, upcoming), sp(GAP), col(sync, size(_panel(_head(_('this week\'s jobs')), *_jobs(d.get('jobs') or []), w=RIGHT_W),
                                                                      pad=[0, 14, 0, 0])), va='t'),
               sp(h=16), side_cards)


# ---------------------------------------------------------------------- MANAGEMENT
def _image_bars(image, w=360):
    return col(*[row(size(txt(TRAIT_NAMES[k], 14, 'bold', TRAIT_C[k], sp=60), w=170), _bar(image.get(k, 50), w, 10, fg=TRAIT_C[k]),
                     txt('  %d' % image.get(k, 50), 16, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 8, 0, 0])
                 for i, k in enumerate(('showman', 'professional', 'fans'))])


def management(ig, d, cr):
    """MANAGEMENT: the sponsors (the backer, the brands' contracts, the market), the team, the money, the crew, the
    insurance, the reputation and the image."""
    me = d.get('me') or {}
    rules = d.get('rules') or {}
    tier = _tier(d)
    dl = d.get('deals') or {}
    mk = d.get('market') or {}
    cw = (PAGE_W - 2 * GAP) // 3
    # sponsors
    cards = []
    for c in [x for x in dl.get('contracts') or [] if x['kind'] == 'sponsor']:
        t = c.get('terms') or {}
        p = c.get('progress') or {}
        face = logo('sponsor', c.get('key'), 150)
        state = chip(_('ENDED'), bg=BAD) if c.get('state') == 'dropped' else chip(_('WARNED'), fg=BG, bg=SLOW) if c.get('warned') else None
        cards.append(box(col(row(face or txt((c.get('name') or '').upper(), 18, 'bold', WHITE), sp(fill=1), state, va='c'),
                             txt(_('%s a rally  ·  %s: %s') % (eur(t.get('retainer')), c.get('objective') or '', eur(t.get('bonus'))), 15, 'semi', SOFT,
                                 wrap=True, pad=[0, 6, 0, 0]),
                             txt(_('Goal: %s (%s)') % (c.get('goalText') or '', eur(t.get('goalBonus'))), 14, 'semi', FG2, wrap=True, pad=[0, 4, 0, 0]),
                             row(kicker(_('wants %s') % (c.get('wantsName') or '').lower(), fg=TRAIT_C.get(c.get('wants'), MUTED)), sp(fill=1),
                                 txt(_('fit %d  ·  met %d of %d') % (c.get('fit') or 0, p.get('met', 0), p.get('rounds', 0)), 14, 'bold', WHITE), va='c',
                                 pad=[0, 8, 0, 0])),
                         bg=BLACK, ol=WHITE if c.get('state') != 'dropped' else LINE2, p=[14, 10, 14, 12], pad=[0, 0 if not cards else 10, 0, 0]))
    window = (d.get('season') or {}).get('pitch')
    sponsors = _panel(_head(_('sponsors  ·  %d of %d slots') % (dl.get('sponsors', 0), dl.get('slots', 1))),
                      *cards,
                      box(row(col(txt(_('YOUR BACKER'), 15, 'bold', WHITE, sp=80), txt(_('A garage in your home town: always yours, no slot used.'), 14, 'semi', FG2)),
                              sp(fill=1), txt(_('%s A RALLY') % eur((mk.get('backer') or {}).get('retainer')), 18, 'bold', GOOD), va='c'),
                          bg='-', ol=LINE2, p=[14, 10, 14, 10], pad=[0, 10 if cards else 0, 0, 0]),
                      size(btn(tab_id(TAB, 'sub', 'market'), _('SPONSOR MARKET  ·  PITCH NOW  ›') if window else _('SPONSOR MARKET  ›'),
                               bg=WHITE, hov=ACC, fg=BG, hfg=WHITE, sz=17, f='bold', sp=80, p=[18, 12, 18, 12]), pad=[0, 12, 0, 0]),
                      txt(_('Brands have a few seats in your group: drivers pitch for them, the best pitches win them (your results, '
                            'reputation and image). Miss a brand\'s objective three rallies running, or let its image slip, and it warns you, '
                            'then leaves.'), 14, 'medium', MUTED, wrap=True, pad=[0, 10, 0, 0]),
                      _head(_('reputation  ·  %d  ·  %s') % (me.get('rep') or 0, (me.get('repLevel') or '').lower())),
                      _bar(min(300, me.get('rep') or 0), cw - 44, 10, fg=WHITE, of=300),
                      sp(h=12), _head(_('your image  ·  the press'), _more('press', _('PRESS  ›'))),
                      _image_bars(me.get('image') or {}, cw - 44 - 230), w=cw)
    # the team, the crew and the insurance
    team = [c for c in dl.get('contracts') or [] if c['kind'] == 'team']
    tcol = []
    for c in team:
        t = c.get('terms') or {}
        ch = c.get('challenge')
        tcol.append(box(col(row(logo('team', c.get('key'), 180) or txt((c.get('name') or '').upper(), 20, 'bold', WHITE), sp(fill=1),
                                chip((t.get('type') or '').upper(), bg=PANEL2), va='c'),
                            txt(_('Budget left %s  ·  target: %s') % (eur(c.get('budgetLeft')), c.get('targetText') or ''), 15, 'semi', SOFT, wrap=True,
                                pad=[0, 6, 0, 0]),
                            txt(_('This rally\'s challenge: %s (%s)') % (ch['text'], eur(ch['pay'])), 14, 'bold', GOOD, pad=[0, 4, 0, 0]) if ch else None,
                            row(sp(fill=1), quiet(tab_id(TAB, 'release', c['id']), _('RELEASE'), sz=14), pad=[0, 6, 0, 0])),
                        bg=BLACK, ol=WHITE, p=[14, 10, 14, 12]))
    for o in dl.get('teamOffers') or []:
        car = _('its car lent: %s') % _car_name(d, o.get('car')) if o.get('car') else _('your own car of its make')
        tcol.append(size(_offer(d, 'team', o, _('%s TEAM') % (o.get('type') or '').upper(), [
            _('%s  ·  a budget of %s that pays your costs first  ·  %s') % (o.get('make', ''), eur(o.get('budget')), car),
            (_('salary %s a rally finished, a quarter of the budget left as a bonus') % eur(o.get('salary'))
             if o.get('type') == 'works' else _('%s for each podium') % eur(o.get('podium'))),
            _('target: %s') % (_('the top %d %% of your group') % round(o['target'] * 100) if o.get('target', 1) < 1 else _('the top %s') % o.get('target'))],
            w=cw - 44), pad=[0, 10 if tcol else 0, 0, 0]))
    if not tcol:
        tcol.append(txt(_('No team yet. Teams look at your reputation (from %d in your tier) and last season\'s place.')
                        % ((rules.get('teamTerms') or {}).get('supported', {}).get('rep', [20])[0]), 16, 'semi', MUTED, wrap=True))
    crews = []
    for k in careerdata.CREWS:
        here = me.get('crew') == k
        fee = (tier.get('crew') or {}).get(k, 0)
        crews.append(size(btn(tab_id(TAB, 'crew', k), c=col(txt(CREW_NAMES[k], 14, 'bold', BG if here else WHITE, sp=60),
                                                            txt((_('%s a rally') % eur(fee)) if fee else _('free'), 14, 'bold', BG if here else FG2),
                                                            txt(_('%s/min') % eur((tier.get('service') or {}).get(k)), 13, 'semi', BG if here else MUTED)),
                              bg=WHITE if here else PANEL2, hov=PANEL2, p=[12, 10, 12, 10], r=2, fill=1), fill=1, pad=[0 if not crews else 8, 0, 0, 0]))
    ins = me.get('insured')
    # my championship: Modern or Historic, switched only at the beginning of a season (the off-season week, or week 1
    # before my first rally; the user, 14 Dec 2026)
    sw = me.get('switchWindow') or {}
    other = next((_champ(d, k) for k in me.get('canChange') or []), None)
    if sw.get('open') and other:
        switch = row(primary(tab_id(TAB, 'champ', other['key']), _('SWITCH TO THE %s') % (other.get('name') or '').upper(), sz=15, p=[16, 7, 16, 7]),
                     sp(12), txt(_('until %s') % _when(sw.get('closes'), '%a %d %b'), 14, 'bold', MUTED), va='c', pad=[0, 8, 0, 0])
    else:
        switch = txt(_('Modern and Historic switch only at a season\'s beginning: the off-season week, or the first week before your '
                       'first rally.') + (' ' + _('Next: %s.') % _when(sw['next'], '%a %d %b') if sw.get('next') else ''),
                     14, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0])
    champp = col(_head(_('your championship')),
                 row(logo('champ', me.get('champ'), 240) or txt((me.get('champName') or '').upper(), 20, 'bold', WHITE), sp(fill=1),
                     chip(SIDE.get(me.get('side'), ''), bg=PANEL2), va='c'),
                 switch, sp(h=14))
    teamp = _panel(champp, _head(_('team')), *tcol,
                   _head(_('crew')), row(*crews), txt(CREW_WORDS.get(me.get('crew'), ''), 14, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 12]),
                   _head(_('insurance')),
                   btn(tab_id(TAB, 'insure', 'off' if ins else 'on'), _('INSURED  ·  %s A RALLY') % eur(tier.get('insurance'))
                       if ins else _('NOT INSURED  ·  INSURE FOR %s A RALLY') % eur(tier.get('insurance')),
                       bg=GOOD if ins else PANEL2, hov=PANEL2, fg=BG if ins else WHITE, hfg=WHITE, sz=15, f='bold', p=[14, 8, 14, 8], r=2), w=cw)
    # the money
    money = d.get('money') or {}
    names = careerdata.LEDGER_NAMES
    sums = [(names.get(r['kind'], r['kind']), (r.get('own') or 0) + (r.get('team') or 0)) for r in money.get('season') or []
            if r.get('kind') not in ('start', 'adjust')]
    ins_ = sorted([x for x in sums if x[1] > 0], key=lambda x: -x[1])
    outs = sorted([x for x in sums if x[1] < 0], key=lambda x: x[1])
    top = max([abs(v) for _n2, v in sums] or [1])
    net = sum(v for _n2, v in sums)

    def bars(xs, fg):
        return [row(size(txt(n, 15, 'semi', SOFT), w=170), _bar(abs(v), cw - 44 - 290, 8, fg=fg, of=top), size(txt(eur(v, True), 15, 'bold', fg, j=2), w=110),
                    va='c', pad=[0, 6, 0, 0]) for n, v in xs[:5]] or [txt(_('Nothing yet.'), 14, 'semi', MUTED)]
    led = [row(size(txt(_when(r['at'], '%d %b'), 14, 'semi', MUTED), w=70), txt(names.get(r['kind'], r['kind']) + ('  ·  ' + r['note'] if r.get('note') else ''),
                                                                            14, 'semi', SOFT, fill=1),
               txt(eur(r['amount'], True), 15, 'bold', GOOD if r['amount'] > 0 else BAD), va='c', pad=[0, 0 if i == 0 else 6, 0, 0])
           for i, r in enumerate((money.get('ledger') or [])[:8])]
    over = (me.get('money') or 0) < 0
    moneyp = _panel(_head(_('money')),
                    row(txt(eur(me.get('money')), 56, 'bold', BAD if over else WHITE), sp(14), kicker(_('%s this season') % eur(net, True), fg=GOOD if net >= 0 else BAD),
                        va='c'),
                    txt(_('Overdraft to %s for entries and repairs (4 %% a week); cars need money in hand.') % eur(-(me.get('overdraft') or 0)),
                        14, 'medium', BAD if over else MUTED, wrap=True, pad=[0, 4, 0, 10]),
                    kicker(_('in')), *bars(ins_, GOOD), sp(h=10), kicker(_('out')), *bars(outs, BAD), sp(h=12),
                    _head(_('every euro')), *(led or [empty(_('Nothing yet.'))]), w=cw)
    return row(sponsors, sp(GAP), teamp, sp(GAP), moneyp, va='t')


# ---------------------------------------------------------------------- the sponsor market
def market(ig, d, cr, m):
    """The sponsor market: the brands of my tier with their seats in my group, who pitches, my score and place; up to 3
    pitches in my order, sent in the window (server src/careermarket.js)."""
    now = time.time() * 1000
    mk = d.get('market') or {}
    win = mk.get('window')
    brands = mk.get('brands') or []
    picks = m.get('pitch')
    if picks is None or m.get('pitch_season') != (mk.get('season'), (win or {}).get('win')):
        picks = m['pitch'] = list(mk.get('pitches') or [])
        m['pitch_season'] = (mk.get('season'), (win or {}).get('win'))
    if win:
        banner = row(col(kicker(_('pitch window  ·  %s') % (_('for %s') % mk.get('season') if win.get('win') == 0 else _('the seats still free this season')), fg=GOOD),
                         txt(_('PICK UP TO %d BRANDS, IN YOUR ORDER') % (mk.get('max') or 3), 34, 'bold', WHITE)), sp(fill=1),
                     col(kicker(_('closes in')), txt(_left(win['closes'] - now), 40, 'bold', WHITE), al='r'), va='c')
    else:
        nxt = mk.get('next') or {}
        banner = row(col(kicker(_('the sponsor market is closed'), fg=MUTED), txt(_('THE NEXT WINDOW OPENS %s') % _when(nxt.get('opens'), '%a %d %b').upper()
                                                                                   if nxt else _('NO WINDOW SOON'), 34, 'bold', WHITE)), va='c')
    head = _panel(banner, txt(_('Each brand has %d seats in your group (group %s). When the window closes it takes the best pitches: %d %% your results, '
                                '%d %% your reputation, %d %% the image it wants. You get your first choice that will have you; everyone keeps '
                                'their backer.') % ((brands[0] if brands else {}).get('seats', 2), mk.get('group') or 'A',
                                                    round((mk.get('weights') or {}).get('results', 0.4) * 100),
                                                    round((mk.get('weights') or {}).get('rep', 0.3) * 100),
                                                    round((mk.get('weights') or {}).get('fit', 0.3) * 100)), 15, 'medium', FG2, wrap=True,
                                pad=[0, 10, 0, 0]), w=PAGE_W, bg=PANEL2 if win else PANEL, pad=[0, 0, 0, 14])
    cw = (LEFT_W - 3 * 14) // 4
    cards = []
    for b in brands:
        pref = picks.index(b['key']) + 1 if b['key'] in picks else None
        seats = b.get('seats') or 0
        taken = b.get('taken') or 0
        seat_row = row(*[size(box(None, bg=ACC if k < taken else '-', ol=LINE2), w=20, h=20, pad=[0 if k == 0 else 4, 0, 0, 0]) for k in range(seats)],
                       sp(10), txt(_('%d LEFT  ·  %d PITCHING') % (max(0, seats - taken), b.get('pitching') or 0), 12, 'bold', MUTED, sp=60), va='c')
        rank = b.get('rank')
        place = _('%s  ·  %d') % (('#%d' % rank) if rank else _('YOUR SCORE'), b.get('score') or 0)
        state = chip(_('CHOICE %d') % pref, fg=BG, bg=WHITE) if pref else chip(b['why'].upper(), bg=PANEL2) if b.get('why') else None
        face = col(row(logo('sponsor', b['key'], 130) or txt(b['name'].upper(), 16, 'bold', WHITE), sp(fill=1), state, va='c'),
                   row(chip(_('WANTS %s') % TRAIT_NAMES.get(b.get('wants'), '').upper(), fg=BG, bg=TRAIT_C.get(b.get('wants'), FG2)), pad=[0, 8, 0, 6]),
                   txt(_('%s a rally  ·  %s') % (eur((b.get('terms') or {}).get('retainer')), b.get('objective') or ''), 14, 'semi', SOFT, wrap=True),
                   size(seat_row, pad=[0, 8, 0, 0]),
                   row(kicker(_('fit %d') % (b.get('fit') or 0)), sp(fill=1),
                       txt(place, 15, 'bold', GOOD if rank and rank <= max(0, seats - taken) else SLOW if rank else WHITE), va='c', pad=[0, 8, 0, 0]))
        can = bool(win) and (b.get('eligible') or pref)
        cards.append(size(btn(tab_id(TAB, 'pitchpick', b['key']), c=face, bg=PANEL2 if pref else PANEL, hov=PANEL2,
                              ol=WHITE if pref else LINE2, olw=2 if pref else 1, p=[14, 12, 14, 12], al='f')
                          if can else box(face, bg=PANEL, ol=LINE2, p=[14, 12, 14, 12]), w=cw))
    grid = []
    for i in range(0, len(cards), 4):
        grid.append(row(*[size(x, pad=[0 if j == 0 else 14, 0, 0, 0]) for j, x in enumerate(cards[i:i + 4])], va='t', pad=[0, 0 if i == 0 else 14, 0, 0]))
    first = next((b for b in brands if picks and b['key'] == picks[0]), None)
    basis = mk.get('basis') or {}
    side = _panel(_head(_('your pitch')),
                  row(txt(_('Results'), 16, 'semi', SOFT, fill=1), txt('%d' % basis.get('results', 50), 16, 'bold', WHITE)),
                  row(txt(_('Reputation'), 16, 'semi', SOFT, fill=1), txt('%d' % basis.get('rep', 0), 16, 'bold', WHITE), pad=[0, 6, 0, 0]),
                  row(txt(_('Image fit (%s)') % (first['name'] if first else _('your first choice')), 16, 'semi', SOFT, fill=1),
                      txt('%d' % (first or {}).get('fit', 0) if first else '-', 16, 'bold', WHITE), pad=[0, 6, 0, 0]),
                  sp(h=12),
                  _head(_('pitching for %s') % first['name'] if first else _('the board')),
                  *([row(size(txt('%d' % (i + 1), 15, 'bold', GOOD if i < max(0, first.get('seats', 0) - first.get('taken', 0)) else MUTED), w=30),
                         txt(_('You') if x.get('me') else x.get('name') or '', 15, 'bold' if x.get('me') else 'semi', WHITE if x.get('me') else SOFT, fill=1),
                         txt('%d' % x.get('score', 0), 15, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0])
                     for i, x in enumerate((first or {}).get('board') or [])] or [txt(_('Pick a brand to see who pitches for it.'), 15, 'semi', MUTED, wrap=True)]),
                  sp(h=14),
                  row(primary(tab_id(TAB, 'pitchsend', '1'), _('SEND MY PITCHES  ·  %d') % len(picks), sz=17, p=[22, 9, 22, 9]) if win else None,
                      sp(10) if win and picks else None, quiet(tab_id(TAB, 'pitchclear', '1'), _('CLEAR'), sz=15) if win and picks else None, va='c'),
                  txt(_('Pitches and their scores are public and move until the close: interviews change your image.'), 14, 'medium', MUTED,
                      wrap=True, pad=[0, 10, 0, 0]), w=RIGHT_W)
    return col(head, row(col(*(grid or [empty(_('No brand sponsors your tier.'))])), sp(GAP), side, va='t'))


# ---------------------------------------------------------------------- the press
def press(ig, d, cr, m):
    """The press: an interview's questions one at a time, each answer's effect on the image shown; sent at the end. The
    answers are public quotes (server src/careerpress.js)."""
    me = d.get('me') or {}
    pr = cr.open_press()
    quotes = (d.get('press') or {}).get('quotes') or []
    image = me.get('image') or {}
    contracts = [c for c in (d.get('deals') or {}).get('contracts') or [] if c['kind'] == 'sponsor']
    likes = _panel(_head(_('your image')), _image_bars(image, RIGHT_W - 44 - 230),
                   sp(h=12), _head(_('your sponsors want')),
                   *([row(txt(c.get('name') or '', 15, 'semi', SOFT, fill=1), txt(TRAIT_NAMES.get(c.get('wants'), ''), 13, 'bold', TRAIT_C.get(c.get('wants'), MUTED), sp=60),
                         sp(10), txt('%d' % image.get(c.get('wants'), 50), 15, 'bold', WHITE), va='c', pad=[0, 4, 0, 0]) for c in contracts]
                     or [txt(_('No brand yet: the market looks at your image.'), 14, 'semi', MUTED, wrap=True)]),
                   sp(h=12), _head(_('your quotes')),
                   *([box(col(txt('"%s"' % q['t'], 15, 'semi', SOFT, wrap=True), kicker(q.get('title') or '', pad=[0, 4, 0, 0])),
                          bg=BLACK, p=[12, 8, 12, 8], pad=[0, 0 if i == 0 else 8, 0, 0]) for i, q in enumerate(quotes[:3])]
                     or [txt(_('Nothing said yet.'), 14, 'semi', MUTED)]), w=RIGHT_W)
    if not pr:
        return row(_panel(txt(_('NO QUESTIONS NOW'), 40, 'bold', WHITE),
                          txt(_('The press waits for you after every championship rally, and at the media day before each season. '
                                'Your answers move your image (Showman, Professional, Fan favourite), and the brands each look for one.'),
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
        fx = a.get('fx') or {}
        chips = [chip('%s %+d' % (TRAIT_NAMES.get(t, t), v), fg=BG, bg=TRAIT_C.get(t, FG2)) if v > 0 else chip('%s %d' % (TRAIT_NAMES.get(t, t), v), bg=PANEL2)
                 for t, v in fx.items() if v]
        if a.get('rival'):
            chips.append(chip(_('CALLS OUT A RIVAL'), bg=BAD))
        face = row(size(txt(letters[i], 36, 'bold', WHITE if on else MUTED), w=50),
                   txt('"%s"' % a.get('t', ''), 19, 'semi', WHITE, wrap=True, fill=1), sp(14),
                   col(*[size(c_, pad=[0, 0 if j == 0 else 4, 0, 0]) for j, c_ in enumerate(chips)], al='r'), va='c')
        answers.append(size(btn(tab_id(TAB, 'answer', '%d:%d' % (k, i)), c=face, bg=PANEL2 if on else PANEL, hov=PANEL2, ol=WHITE if on else LINE2,
                                olw=2 if on else 1, p=[18, 14, 18, 14], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    nocom = store[k] == -1
    answers.append(size(btn(tab_id(TAB, 'answer', '%d:-1' % k), c=row(size(txt('-', 30, 'bold', MUTED), w=50), txt(_('No comment.'), 17, 'semi', FG2, fill=1),
                                                                     chip(_('FAN FAVOURITE -2'), bg=PANEL2), va='c'),
                            bg=PANEL2 if nocom else PANEL, hov=PANEL2, ol=WHITE if nocom else LINE2, p=[18, 10, 18, 10], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    last = k == len(qs) - 1
    done = all(x is not None for x in store)
    nav = row(quiet(tab_id(TAB, 'pq', str(k - 1)), _('‹  BACK'), sz=15) if k else None, sp(fill=1),
              txt(_('Your answer is a public quote: on your driver page and in WATCH › INTERVIEWS.'), 14, 'medium', MUTED), sp(16),
              primary(tab_id(TAB, 'presssend', str(pr['id'])), _('SEND MY ANSWERS'), sz=17, p=[22, 9, 22, 9]) if last and done else
              primary(tab_id(TAB, 'pq', str(k + 1)), _('NEXT QUESTION  ›'), sz=17, p=[22, 9, 22, 9]) if store[k] is not None and not last else None,
              va='c', pad=[0, 14, 0, 0])
    return row(col(top, *answers, size(nav, w=LEFT_W)), sp(GAP), likes, va='t')


# ---------------------------------------------------------------------- the showroom (GARAGE & SHOWROOM)
def showroom(ig, d, cr, m):
    """The showroom: the batch on sale (the off-season: the next season's), each model's numbered run and how many are
    left; my tier's, the tier below's and the tier above's (that one locked without its licence)."""
    me = d.get('me') or {}
    dl = d.get('dealer') or {}
    new = sorted(dl.get('new') or [], key=lambda c: (bool(c.get('locked')), me.get('champ') not in (c.get('champs') or []), c.get('price') or 0))
    n = 4
    cw = (PAGE_W - (n - 1) * GAP) // n
    cards = []
    free = max(0, me.get('carMoney') if me.get('carMoney') is not None else (me.get('money') or 0) - (me.get('held') or 0))
    for c in new:
        fits = me.get('champ') in (c.get('champs') or [])
        left, run = c.get('left', 0), c.get('run') or 1
        gone, locked = left <= 0, bool(c.get('locked'))
        colour = TIER_C.get(c.get('tier'), ACC)
        if locked:
            acts = box(txt(_('NEEDS THE %s LICENCE') % (c.get('licence') or '').upper(), 15, 'bold', colour, sp=80), ol=colour, p=[16, 8, 16, 8])
        elif gone:
            acts = box(txt(_('SOLD OUT'), 15, 'bold', MUTED, sp=80), ol=LINE2, p=[16, 8, 16, 8])
        else:
            short = (c.get('price') or 0) - free
            acts = row(primary(tab_id(TAB, 'buy', c['car']), _('BUY  ·  %s') % eur(c.get('price')), sz=15, p=[16, 7, 16, 7]) if short <= 0 else
                       box(txt(_('%s SHORT') % eur(short), 15, 'bold', MUTED, sp=60), ol=LINE2, p=[16, 7, 16, 7]),
                       sp(8), quiet(tab_id(TAB, 'rent', c['car']), _('RENT  ·  %s') % eur(c.get('rent')), sz=14))
        body = box(col(row(kicker((c.get('tier') or '') + '  ·  ' + (c.get('cls') or ''), fg=colour), sp(fill=1), kicker(c.get('make') or ''), va='c'),
                       txt(c['name'].upper(), 26, 'bold', WHITE, wrap=True, pad=[0, 4, 0, 0]),
                       txt(eur(c.get('price')), 24, 'bold', SOFT),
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
               kicker(_('the %s batch  ·  numbered runs: %s  ·  a tier\'s licence buys its cars') % (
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
        side = 'historic' if arg == 'historic' else 'modern'
        lic = d.get('licence') or {}
        if lic and not lic.get('earned'):
            m['sub'] = 'licences'
            cr.msg, cr.ok = _('First the Rookie licence: a medal, bronze or better, on each of its tests (%d of %d so far).') % (
                lic.get('medalled', 0), lic.get('total', 15)), False
            return True
        c = next((x for x in (d.get('rules') or {}).get('champs') or [] if x['key'] == ('rookie-h' if side == 'historic' else 'rookie-m')), {})
        ig.ask(_('START YOUR CAREER'), [_('Your career starts in the %s, with %s of savings and a backer from your home town.') % (
                                           c.get('name', ''), eur((d.get('rules') or {}).get('startMoney'))),
                                       _('Then buy a car (the SHOWROOM, the AUCTION HOUSE) or rent one, answer the press at the media day, '
                                         'and drive the rally open now.')],
               _('START'), lambda: cr.act('start', {'side': side}, _('Done: welcome to the %s.') % c.get('name', '')))
    elif action == 'buy':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('BUY'), [_('%s, new: %s.') % (car['name'], eur(car['price'])),
                              _('Number %d of the %s run of %d.') % (car.get('run', 0) - car.get('left', 0) + 1, car.get('batch') or '', car.get('run', 0))
                              if car.get('run') else ''],
                   _('BUY'), lambda: cr.act('car/buy', {'car': arg}, _('Done: the %s is yours.') % car['name']))
    elif action == 'rent':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('RENT'), [_('%s: %s each rally you start in it. Given back, its damage is paid.') % (car['name'], eur(car['rent']))],
                   _('RENT'), lambda: cr.act('car/rent', {'car': arg}, _('Done: the %s is in your garage.') % car['name']))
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
            ig.ask(_('REPAIR'), [_('%s: %s back to new.') % (c['name'], ', '.join(part_name(x['part']) for x in q.get('lines') or [])),
                                 _('%s (the work %s, the crew\'s discount %s, the insurer %s).') % (
                                     eur(q.get('total')), eur(q.get('gross')), eur(q.get('crew')), eur(q.get('insurer')))],
                   _('REPAIR'), lambda: cr.act('car/repair', {'id': c['id']}, _('Done: the %s is as new.') % c['name']))
        elif action == 'sell':
            ig.ask(_('SELL TO THE HOUSE'), [_('Sell the %s to the auction house now for %s, as it is?') % (c['name'], eur(c.get('house'))),
                                            _('At auction it is estimated at %s to %s.') % (eur((c.get('estimate') or {}).get('lo')),
                                                                                           eur((c.get('estimate') or {}).get('hi')))],
                   _('SELL'), lambda: cr.act('car/sell', {'id': c['id']}, _('Done: sold to the house.')), safe=True)
        elif action == 'auctionit':
            m['sub'], m['lcar'] = 'auctions', c['id']
        else:
            q = c.get('repair') or {}
            ig.ask(_('GIVE BACK'), [_('Give the %s back? Its damage is paid: %s.') % (c['name'], eur(q.get('total')))], _('GIVE BACK'),
                   lambda: cr.act('car/return', {'id': c['id']}, _('Done: given back.')), safe=True)
    elif action == 'crew':
        cr.act('settings', {'crew': arg}, _('Done: %s.') % CREW_NAMES.get(arg, arg).lower())
    elif action == 'insure':
        cr.act('settings', {'insured': arg == 'on'}, _('Done: insured.') if arg == 'on' else _('Done: no insurance.'))
    elif action in ('sign', 'decline'):
        kind, _sep, key = str(arg or '').partition(':')
        cr.act(action, {'kind': kind, 'key': key}, _('Done: signed.') if action == 'sign' else _('Done.'))
    elif action == 'release':
        ig.ask(_('RELEASE'), [_('End this contract now? It pays nothing more (a works car goes back to its team).')], _('RELEASE'),
               lambda: cr.act('release', {'id': int(arg)}, _('Done: released.')), safe=True)
    elif action == 'friendly':
        series, _sep, starts = str(arg or '').partition(':')
        car = cr.active_car()
        if not car:
            cr.msg, cr.ok = _('Buy or rent a car for your championship first (GARAGE).'), False
        elif starts.isdigit():
            cr.live_signup(series, int(starts), car.get('name'))
    elif action == 'champ':                      # (Modern <-> Historic, at a season's beginning only)
        c = _champ(d, arg)
        if c:
            ig.ask(_('SWITCH CHAMPIONSHIP'), [_('Race the %s this season instead?') % c.get('name', ''),
                                              _('It is for the whole season: the next switch is at the next season\'s beginning. You need a '
                                                'car of its class (%s): your garage keeps the ones you have.') % ', '.join(
                                                  x['name'] for x in c.get('cars') or [])],
                   _('SWITCH'), lambda: cr.act('champ', {'champ': arg}, _('Done: you race the %s this season.') % c.get('name', '')), safe=True)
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
    elif action == 'pitchpick':                  # (the sponsor market: up to 3 brands, in the order picked)
        picks = m.setdefault('pitch', [])
        if arg in picks:
            picks.remove(arg)
        elif len(picks) < (((d.get('market') or {}).get('max')) or 3):
            picks.append(arg)
        else:
            cr.msg, cr.ok = _('Three brands at most: take one off first.'), False
    elif action == 'pitchclear':
        m['pitch'] = []
    elif action == 'pitchsend':
        picks = list(m.get('pitch') or [])
        names = [b['name'] for k in picks for b in (d.get('market') or {}).get('brands') or [] if b['key'] == k]
        ig.ask(_('SEND MY PITCHES'), [_('In this order: %s.') % ', '.join(names) if names else _('No pitch: take them all back?'),
                                      _('Until the window closes you can change them; the scores move with your results and your interviews.')],
               _('SEND'), lambda: cr.act('pitch', {'brands': picks}, _('Done: your pitches are in.')), safe=True)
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
            cr.act('press', {'id': pr['id'], 'answers': store}, _('Done: your answers are out. The sponsors read them too.'))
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
                   empty(_('CAREER opens soon. Meanwhile, the LICENCES are open: start with the Rookie licence, a career needs it.')))
    if not d.get('started'):
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]), _say(cr), start_page(ig, d, subs))
    m = ig.mem(TAB)
    # (ROAD TO PRO's pages; the tabs of before sent to theirs: ig_career.OLD_SUBS)
    sub = {'season': 'calendar', 'dealer': 'garage', 'deals': 'manage', 'money': 'manage'}.get(sub, sub)
    body = {'hq': hq, 'event': next_event, 'calendar': calendar, 'manage': management}.get(sub)
    if body is not None:
        inner = body(ig, d, cr)
    elif sub == 'garage':
        inner = col(garage(ig, d, cr, m), showroom(ig, d, cr, m))
    else:
        inner = {'standings': standings, 'auctions': auctions, 'market': market, 'press': press}.get(sub, standings)(ig, d, cr, m)
    on = {'market': 'manage', 'press': 'hq'}.get(sub, sub)
    return col(hero(ig, d, subs, on), _say(cr), inner)
