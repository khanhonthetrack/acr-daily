"""CAREER's own pages in the game, ROAD TO PRO (docs/career.md; server src/career.js), the rally first (the user, 15 Dec
2026: "cut on management and focus more on rally. I like rivals (beat this rival) and target (set by sponsors btw)"), and a
place each for what is mine, what is new and what is used (the user, 17 Dec 2026):
NEXT RALLY (the rally open now and DRIVE, the sponsor's target and the rival, my car and its repairs, this rally's
money; the sponsor picked there once a season), STANDINGS (any championship, any group), GARAGE (my cars and nothing else:
each part's life and its price, the money), DEALER (its new cars' numbered runs), PACKS (for fun) and AUCTION HOUSE (used
cars as they are, to buy and to sell); the two shops with filters, a sort, a page for each car or lot, and a watchlist of
car models (the user, 22 Dec 2026). Reached from NEXT RALLY: the CALENDAR (the 13 weeks, the side events, the feed for
Google Calendar and Outlook) and the PRESS (interviews, for fun). ABOUT, the last tab: how all of it works. Everyone has a
career (the user, 22 Dec 2026): it begins by itself, no licence needed.

The look (the user, 7 Dec 2026: "put some effort in graphics ... Images for sponsors, nice looking modern 2026 menu"):
LICENCES' black and white with hard edges and big numbers, the rally's photo behind, the game's own pictures of the
cars and their makers' logos, and the logos drawn for CAREER (careerart/: tools/career_art) for the championships and
the sponsors. Money is euros, the career's own (never ACR Daily's credits)."""
import os
import time

from . import career as careerdata
from . import ig_packs, ingamekit
from .career import eur, part_name
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, BAD, BG, FG2, GOOD, LINE2, MUTED, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn,
                        col, empty, fit, img, kicker, line_row, link, picture, primary, quiet, sheet, size, sp, stack,
                        tab_id, tabs, txt)

TAB = 'career'
BLACK = '000000'
HERO_H = 132
STRIP_X, STRIP_W, STRIP_BG = 520, 880, '0D0D10'     # (the strip's picture: where it starts, how wide)
# (the page is 1840 wide less its scroll bar: a panel to 1840 lost its right edge under it, seen in the game 17 Dec 2026)
PAGE_W = 1826
LEFT_W, RIGHT_W, GAP = 1150, 656, 20
ART_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'careerart')
# Pictures (photos/CREDITS.md): several of each rally and of each kind of page, so that no two pages of a week show the
# same one (the user, 17 Dec 2026: "make many more banners, otherwise you just repeat the same picture").
RALLY_PHOTOS = {'Monte Carlo': ('monte-carlo', 'monte-2', 'monte-4', 'monte-5', 'monte-3'),
                'Greece': ('greece', 'h2h', 'side-1'),
                'Alsace': ('alsace', 'alsace-2', 'alsace-4', 'alsace-3'),
                'Wales': ('wales', 'wales-2', 'wales-3', 'wales-5', 'wales-4'),
                'Sweden': ('sweden-3', 'sweden-2', 'sweden-4', 'sweden-5', 'livigno')}
PAGE_PHOTOS = {'standings': ('podium-1', 'podium-3'), 'garage': ('garage-2', 'service-1', 'garage-3'), 'auctions': ('auction-3', 'auction-2', 'auction-4', 'auction-1'),
               'cars': ('showroom-1', 'showroom-2'), 'packs': ('podium-2',), 'press': ('press-1',), 'calendar': ('fans-1',),
    'preseason': ('sweden-2', 'sweden-3', 'sweden-4')}
# (the side events are driven in historic cars; a test day is a team's work, a sponsor's day its guests)
SIDE_PHOTOS = {'test': ('test-1', 'test-3'), 'weekend': ('historic-1', 'historic-3'), 'fanshow': ('historic-2', 'test-2'), 'sponsor': ('historic-4', 'auction-1')}
TIER_C = {'rookie': '30D158', 'club': '5BA8FF', 'national': 'BF5AF2', 'continental': 'FF9F0A', 'world': 'FFD60A'}
PRESEASON_C = '64D2FF'                          # (the Warm-Up's badge's ice blue, tools/career_art/render.cjs)
OWNED = ('new', 'auction', 'pack')              # (a car of the driver's own: theirs to sell)
SOURCE = {'new': _('BOUGHT NEW'), 'auction': _('BOUGHT AT AUCTION'), 'pack': _('FROM A PACK'), 'loan': _('SPONSOR\'S LOAN CAR'), 'rent': _('BORROWED'),
          'preseason': _('LENT FOR THE WARM-UP')}
OFFER_C = {'safe': GOOD, 'fair': '5BA8FF', 'bold': ACC}
ORIGIN = {'dealer': _('DEALER-BUILT'), 'works': _('EX-WORKS'), 'house': _('FROM THE HOUSE')}
RESERVES = (('none', _('NO RESERVE')), ('lo', _('LOW ESTIMATE')), ('hi', _('HIGH ESTIMATE')))


def row(*c, **o):
    """A row whose va is its children's too: the mod's own places each child by the child's va, so a row said to be centred
    had its chips stretched and its words at the top (seen in the game, 17 Dec 2026)."""
    va = o.get('va')
    if va in ('c', 't', 'b'):
        c = [dict(x, va=va) if isinstance(x, dict) and x.get('va') is None else x for x in c]
    return ingamekit.row(*c, **o)


def chip(s, **o):
    return ingamekit.chip(s, **dict({'va': 'c'}, **o))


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


MOST = 4


def _parts(cond, w=220, label_w=110):
    """Each part's life as a bar (the parts not new; 'AS NEW' when none)."""
    rows = sorted(((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95), key=lambda r: r[1])
    if not rows:
        return txt(_('AS NEW'), 15, 'bold', GOOD, sp=80)
    more = len(rows) - MOST if len(rows) > MOST else 0     # (a wreck has eighteen: the worst, and how many more)
    rows = sorted(rows[:MOST - 1], key=lambda r: r[0]) if more else sorted(rows)
    return col(*[row(size(txt(part_name(k).upper(), 14, 'bold', FG2, sp=60), w=label_w), _bar(v, w),
                     txt(' %d %%' % round(v), 15, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0])
                 for i, (k, v) in enumerate(rows)],
               txt(_('and %d more parts') % (more + 1), 14, 'semi', MUTED, pad=[0, 6, 0, 0]) if more else None)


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


# ---------------------------------------------------------------------- the pictures
def _turn(keys, n):
    """The n-th of a list of photo keys, round and round, those this app has only; 'remix' for none."""
    from . import photos
    have = [k for k in keys or () if k in photos.meta()]
    return have[n % len(have)] if have else 'remix'


def rally_photo(d, rally, turn=0):
    """A rally's picture: another each season, and another for each place it is shown in (turn)."""
    return _turn(RALLY_PHOTOS.get(rally or ''), ((d.get('season') or {}).get('index') or 0) + turn)


def page_photo(d, sub):
    """The strip's picture over a page: the page's own kind (the garage, the podium), another each rally; NEXT RALLY's is
    the rally's."""
    s = d.get('season') or {}
    if sub in PAGE_PHOTOS:
        return _turn(PAGE_PHOTOS[sub], (s.get('index') or 0) + (s.get('rally') or 0))
    return rally_photo(d, (d.get('round') or s.get('next') or {}).get('rally'), 1)


def side_photo(d, x):
    return _turn(SIDE_PHOTOS.get(x.get('kind')), (d.get('season') or {}).get('index') or 0)


# ---------------------------------------------------------------------- the banner
def hero(ig, d, subs, on, sub=None):
    """A strip over every page: the championship's logo, the season, the money and the place, over the rally's photo."""
    me, s = d.get('me') or {}, d.get('season') or {}
    # (the picture stands between the words on both sides, faded into the black: across the whole page it was a 14:1 cut,
    # a car's door; careerart/strip-veil.png is its two faded ends)
    pic = picture(page_photo(d, sub or on), STRIP_W, HERO_H, fade=False)
    back = size(box(None, bg=STRIP_BG), w=PAGE_W, h=HERO_H)
    veil = row(size(sp(), w=STRIP_X), size(stack(img(pic, STRIP_W, HERO_H), img(os.path.join(ART_DIR, 'strip-veil.png'), STRIP_W, HERO_H)), w=STRIP_W, h=HERO_H)) \
        if pic else None
    colour = TIER_C.get(me.get('tier'), ACC)
    from . import ig_career
    if ig_career.preseason_on(ig.app):           # (no championship yet: the Warm-Up and the money)
        ps = d.get('preseason') or {}
        res = ps.get('me') or {}
        held = me.get('held') or 0
        # (its own badge, as a championship's: careerart/champ-preseason.png, tools/career_art render-one.cjs)
        mark = logo('champ', 'preseason', 330)
        words = row(size(box(None, bg=PRESEASON_C), w=6, h=HERO_H), sp(20),
                    mark, sp(30) if mark else None,
                    col(txt(_('PRESEASON'), 24, 'bold', WHITE), txt((ps.get('name') or '').upper(), 16, 'bold', ACC_TEXT, sp=80),
                        txt(_('SEASON 1 STARTS %s') % _when(_racing(d)).upper() if _racing(d) else '', 14, 'bold', MUTED, sp=60)),
                    sp(fill=1),
                    col(kicker(_('money')), txt(eur(me.get('money')), 40, 'bold', WHITE),
                        txt(_('%s HELD IN BIDS') % eur(held) if held else ' ', 14, 'bold', MUTED)), sp(60),
                    col(kicker(_('warm-up')), txt(('P%d' % res['pos']) if res.get('pos') else _('DNF') if res.get('status') == 'dnf' else '-', 40, 'bold', WHITE),
                        txt(_('EARNED %s') % eur(res['earned']) if res.get('earned') else _('NOT DRIVEN YET') if not res else ' ', 14, 'bold', SOFT)), sp(34), va='c')
        top = size(stack(back, veil, dict(words, al='f', va='f')), w=PAGE_W, h=HERO_H, clip=True)
        return col(top, tabs(tab_id(TAB, 'sub'), subs, on, pad=[0, 12, 0, 16]))
    mine = next((r for r in d.get('standings') or [] if r.get('me')), None)
    zone = (mine or {}).get('zone') if (mine or {}).get('rounds') else None
    no = s.get('rally')
    when = (_('RALLY %d OF %d') % (no, len(s.get('rallies') or []) or 5)) if no else \
        (_('NEXT: RALLY %d') % s['next']['no'] if s.get('next') else _('SEASON OVER'))
    mark = logo('champ', me.get('champ'), 330)
    held = me.get('held') or 0
    pts = (mine or {}).get('points', 0)
    # (nobody has a point before the first rally is settled: no place yet, let alone a promotion)
    scored = any(r.get('points') for r in d.get('standings') or [])
    words = row(size(box(None, bg=colour), w=6, h=HERO_H), sp(20),
                mark or txt((me.get('champName') or '').upper(), 40, 'bold', WHITE), sp(30),
                col(txt((s.get('name') or '').upper(), 24, 'bold', WHITE), txt(when, 16, 'bold', ACC_TEXT, sp=80),
                    txt(_('%d STAGES A RALLY') % (_tier(d).get('stages') or 0), 14, 'bold', MUTED, sp=60)),
                sp(fill=1),
                col(kicker(_('money')), txt(eur(me.get('money')), 40, 'bold', WHITE),
                    txt(_('%s HELD IN BIDS') % eur(held) if held else ' ', 14, 'bold', MUTED)), sp(60),
                col(kicker(_('championship')), txt(('P%d' % mine['pos']) if mine and scored else '-', 40, 'bold', GOOD if zone == 'up' else BAD if zone == 'down' else WHITE),
                    txt(_('NO POINTS YET') if not scored else (_('PROMOTION PLACE') if zone == 'up' else _('RELEGATION PLACE') if zone == 'down' else _('OF %d') % ((d.get('zones') or {}).get('classified') or len(d.get('standings') or [])))   # (Rookie's list: cut short)
                        + '  ·  ' + _('%d PTS') % pts, 14, 'bold', SOFT)), sp(34), va='c')
    top = size(stack(back, veil, dict(words, al='f', va='f')), w=PAGE_W, h=HERO_H, clip=True)
    return col(top, tabs(tab_id(TAB, 'sub'), subs, on, pad=[0, 12, 0, 16]))


def _racing(d):
    """When the first season starts, Rally 1 with it (Tuesday 5 January 2027): days after the career opens with its tiers,
    money and shops (`epoch`, 1 January; a server from before 23 Dec 2026 says that one only)."""
    return d.get('racing') or d.get('epoch')


# ---------------------------------------------------------------------- ABOUT
def about(ig, d):
    """ABOUT: how CAREER works, all of it (the user, 22 Dec 2026: "this page would explain everything"): the ladder of five
    tiers, then a card for each part, in the order a driver meets them."""
    rules = d.get('rules') or {}
    econ, me = rules.get('econ') or {}, d.get('me') or {}
    early = (d.get('now') or 0) < (d.get('epoch') or 0)
    champs = {c['key']: c for c in rules.get('champs') or []}
    pic = picture('leagues', PAGE_W, 210, fade=False)
    back = img(pic, PAGE_W, 210) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=210)
    words = col(txt(_('CAREER'), 16, 'bold', ACC_TEXT, sp=240),
                txt(_('ROAD TO PRO'), 64, 'bold', WHITE, sh=True),
                txt(_('FIVE EVENTS A SEASON  ·  BEST FOUR COUNT'), 18, 'bold', SOFT, sp=200, sh=True),
                pad=[34, 26, 0, 0])
    top = size(stack(back, size(box(None, bg=BLACK, a=0.66), w=PAGE_W, h=210), words), w=PAGE_W, h=210, pad=[0, 0, 0, 16])
    # the ladder: five tiers, a championship each and its groups, the stages they drive of the route, what they start with
    n, gap = len(rules.get('tiers') or []) or 5, 14
    w = (PAGE_W - (n - 1) * gap) // n
    ladder = []
    for i, t in enumerate(rules.get('tiers') or []):
        colour = TIER_C.get(t['id'], ACC)
        c = champs.get('%s-m' % t['id'], {})
        mine = me.get('tier') == t['id'] and not early
        ladder.append(size(box(col(row(txt('%d' % (i + 1), 44, 'bold', colour), sp(12),
                                       col(txt(t['name'].upper(), 22, 'bold', WHITE, sp=120),
                                           kicker(_('%d stages') % (t.get('stages') or 0) + '  ·  ' + _days(t.get('days')), fg=colour)),
                                       sp(fill=1), chip(_('YOU'), fg=BG, bg=GOOD) if mine else None, va='c'),
                                   sp(h=10),
                                   logo('champ', c.get('key'), w - 36) or txt(c.get('name', '').upper(), 20, 'bold', WHITE),
                                   txt(', '.join(x['name'] for x in c.get('cars') or []) or ', '.join(c.get('classes') or []),
                                       14, 'medium', MUTED, wrap=True, pad=[0, 2, 0, 6]),
                                   kicker(_n(t['groups'], _('%d group of 30'), _('%d groups of 30')) if t.get('groups') else _('everyone else, one group'), fg=colour),
                                   txt(_('Start money: %s') % eur(t['startMoney']), 14, 'semi', SOFT, pad=[0, 6, 0, 0]) if t.get('startMoney') else None),
                               bg=PANEL, ol=colour if mine else LINE2, p=[16, 14, 16, 16]),
                           w=w, pad=[0 if i == 0 else gap, 0, 0, 0]))
    medals = econ.get('licenceMedals') or {}
    rents = [t.get('rent') for t in rules.get('tiers') or [] if t.get('rent')]
    warm = [(_('the warm-up'), _('A rally before the first season, in a car lent to you. Repairs are free and it pays money. The first season starts on %s.')
             % _when(_racing(d), '%d %b %Y'))] if early else []
    parts = warm + [
        (_('your tier'), _('Everyone\'s in. On 1 January 2027 the daily ranking decided your tier: the top 30 went to World, the next 60 to Continental, then 120 to National and 240 to Club. Everyone else starts in Rookie, and so do new drivers.')),
        (_('a season'), _('Four rallies, two weeks each, then the Finale in week 12 with double prize money and 1.5x points. Your best 4 of 5 count.')),
        (_('a rally'), _('8 stages in Rookie, 12 in Club, 16 in National, 18 in Continental and 20 in World. Start whenever you want while it\'s live, take a break and carry on later. It\'s Hardcore Mode, respawn allowed.') + ' '
         + _('If you retire, you can come back once, at the next Service Park. Every stage you miss counts 30 minutes.')),
        (_('points and promotion'), _('From Club up, a win is 60 points, P10 gets 22 and P30 gets 1. The ten fastest on the Power Stage get 10 to 1 more. You race in a group of 30: the top 5 go up, the bottom 10 go down. If you don\'t drive all season, you go down too.')),
        ('Rookie', _('Everyone in one big group. A win is 500 points, P11 gets 400, then it\'s one less per place. The top half of the finishers win money. After the season the top 80 go up to Club, and nobody goes down.')),
        (_('your sponsor and your rival'), _('Pick one for the season. They pay for every finish, for hitting your target and for beating your rival. If you miss, it costs you nothing.')),
        (_('your car and its damage'), _('You race your own car. Damage stays until you pay to fix it, in the garage or at the Service Park. If you retire, you pay the recovery truck too.')),
        (_('money'), _('You get it from prize money, your sponsor, side events and licence medals. You can\'t go below zero. No car and no money? Your sponsor lends you one.')),
        (_('the off weeks'), _('Side events in old rally cars, between the rallies. The car is picked for you: use your own, or borrow one for up to %s in Rookie. You win money, no points.')
         % eur(rents[0] if rents else 1400)),
        (_('new cars, packs and used cars'), _('The dealer gets a limited number of new cars each season. Packs can have cars, cash and discounts in them. At the auction house you buy used cars and sell yours.')),
        (_('licence bonuses'), _('Every licence medal pays once, old ones too: bronze %s, silver %s, gold %s. Higher licences pay more.')
         % tuple(eur(medals.get(k)) for k in ('bronze', 'silver', 'gold'))),
        (_('interviews'), _('After each rally you get three questions. Everyone can read your answers, and they change what your sponsor pays next rally.')),
    ]
    cw = (PAGE_W - 2 * GAP) // 3
    cards = [_panel(kicker(k, fg=ACC_TEXT), txt(x, 17, 'medium', SOFT, wrap=True, pad=[0, 6, 0, 0]), w=cw, p=[20, 14, 20, 16]) for k, x in parts]
    columns = [[], [], []]                       # (down each column in turn: the reading order kept, the lengths evened out)
    heights = [0, 0, 0]
    for (_k, x), c in zip(parts, cards):
        i = heights.index(min(heights))
        columns[i].append(size(c, w=cw, pad=[0, 0 if not columns[i] else 14, 0, 0]))
        heights[i] += 70 + 24 * (1 + int(ingamekit.ems(x) * 17 / (cw - 40)))
    return col(top, row(*ladder, va='t'), sp(h=16),
               row(*[size(col(*c), w=cw, pad=[0 if i == 0 else GAP, 0, 0, 0]) for i, c in enumerate(columns)], va='t'),
               row(sp(fill=1), quiet(tab_id(TAB, 'sub', 'licences'), _('LICENCES  ›'), sz=15), pad=[0, 14, 0, 0]))


# ---------------------------------------------------------------------- THE PRESEASON
def preseason(ig, d, cr):
    """WARM-UP (the server's src/careerpreseason.js): the one rally before the first season, in a car lent for it, with
    DRIVE; its route a day a country, what it pays, and what the money is for until the season starts."""
    now = time.time() * 1000
    ps = d.get('preseason') or {}
    if not ps:
        return empty(_('No preseason rally now.'))
    ev = cr.preseason_event()
    mine = cr.run_of(ps.get('me'), ev)
    status = mine.get('status')
    h = 340
    pic = picture(_turn(PAGE_PHOTOS['preseason'], 0), LEFT_W, h)
    back = img(pic, LEFT_W, h) if pic else size(box(None, bg=PANEL2), w=LEFT_W, h=h)
    open_ = ps.get('status') == 'open'
    chips = row(chip(_('PRESEASON'), bg=ACC), sp(8),
                chip(_('OPEN NOW'), fg=BG, bg=GOOD) if open_ else chip(_('CLOSED') if ps.get('status') == 'closed' else _('SOON'), bg=PANEL2))
    try:
        from . import ig_comp
        action = ig_comp.event_action(ig, ev, now) if ev and open_ else None
    except Exception:
        action = None
    if status == 'finished':
        result = col(kicker(_('your result'), fg=SOFT), txt('P%s' % (mine.get('pos') or '?'), 64, 'bold', WHITE, sh=True),
                     txt(_('EARNED %s') % eur(mine['earned']), 16, 'bold', GOOD, sp=80, sh=True) if mine.get('earned') else
                     txt(_('PAID WHEN IT CLOSES'), 16, 'bold', SOFT, sp=80, sh=True), al='r')
    elif status == 'dnf':
        result = col(kicker(_('your result'), fg=SOFT), txt(_('DNF'), 64, 'bold', BAD, sh=True), al='r')
    elif status == 'running':
        result = col(kicker(_('in progress'), fg=SOFT), txt('%d / %d' % (mine.get('done', 0), ps.get('stages') or 0), 56, 'bold', WHITE, sh=True), al='r')
    else:
        result = None
    right = col(sp(h=1, fill=1), result, sp(h=10) if result else None,
                col(action, al='r') if action else None if status in ('finished', 'dnf') or not open_
                else txt(_('Drive it from RALLIES'), 16, 'medium', SOFT, sh=True),
                txt(_('CLOSES IN %s') % _left(ps['closes'] - now), 15, 'bold', SOFT, sp=120, sh=True, pad=[0, 8, 0, 0]) if open_ else None,
                al='r', va='f')
    words = col(chips, sp(h=1, fill=1), txt((ps.get('name') or '').upper(), 72, 'bold', WHITE, sh=True),
                txt(_('%d STAGES  ·  %s  ·  %s') % (ps.get('stages') or 0, _days(ps.get('days')).upper(),
                                                   _n(ps.get('drivers') or 0, _('%d DRIVER SO FAR'), _('%d DRIVERS SO FAR'))),
                    17, 'bold', SOFT, sp=120, sh=True),
                va='f')
    card = size(stack(back, dict(ingamekit.row(words, sp(fill=1), right), pad=[28, 24, 28, 24], al='f', va='f')), w=LEFT_W, h=h, clip=True)
    # the route: a day a country, the Service Park before it, the Power Stage last
    days = []
    for x in ps.get('route') or []:
        what = _('POWER STAGE: ITS LONGEST ROAD') if x.get('power') and x.get('longest') else \
            _('POWER STAGE') if x.get('power') else _n(x.get('stages') or 0, _('%d STAGE'), _('%d STAGES'))
        days.append(row(size(txt(_('DAY %d') % x['day'], 20, 'bold', ACC_TEXT, sp=80), w=110),
                        size(txt((x.get('rally') or '').upper(), 26, 'bold', WHITE), w=300),
                        txt(what, 16, 'bold', SOFT, sp=80, fill=1),
                        txt(_('SERVICE PARK %d MIN') % x['park'] if x.get('park') else '', 15, 'bold', MUTED, sp=80),
                        va='c', pad=[0, 0 if not days else 12, 0, 0]))
    rules = ps.get('rules') or {}
    route = _panel(_head(_('the route')), *days,
                   txt(_('Hardcore Mode, no respawn. Retire and you can rejoin once, at the next Service Park: each stage missed counts %d minutes. Repairs are free.')
                       % (rules.get('superrally') or 30), 15, 'medium', SOFT, wrap=True, pad=[0, 14, 0, 0]),
                   w=LEFT_W)
    car = ps.get('car') or {}
    lent = _panel(_head(_('your car')),
                  row(_car_pic(car.get('id'), 360, 203), sp(22),
                      col(txt((car.get('name') or '').upper(), 26, 'bold', WHITE, wrap=True),
                          txt(_('LENT FOR THE WARM-UP'), 14, 'bold', MUTED, sp=60, pad=[0, 2, 0, 12]),
                          txt(_('Everyone drives the same car. It goes back when the rally ends: it is not yours to keep, sell or repair.'),
                              16, 'medium', SOFT, wrap=True), fill=1), va='t'), w=LEFT_W)
    # the right: what it pays, and the money until the season starts
    pay = ps.get('pay') or {}
    top, pw = pay.get('top') or {}, pay.get('power') or {}

    def at(t, p):
        return t.get('first', 0) - (p - 1) * t.get('step', 0)

    def ladder(t):                               # ("P1 €10,000 · P2 €9,900 · P3 €9,800 … P100 €100")
        n = t.get('places') or 1
        return ' · '.join('P%d %s' % (p, eur(at(t, p))) for p in (1, 2, 3)) + ' … P%d %s' % (n, eur(at(t, n)))
    # (the finish, then each bonus by place spelled out, and an example: the user, 21 Dec 2026, "could be explained more
    # clearly. how much is finish. and then how much is bonus")
    pays = _panel(_head(_('payouts'), fg=ACC_TEXT),
                  row(txt(_('Finish the rally'), 17, 'semi', SOFT, fill=1), txt(eur(pay.get('finish')), 22, 'bold', WHITE), va='c'),
                  txt(_('Bonus for your overall place'), 17, 'semi', SOFT, pad=[0, 14, 0, 2]),
                  txt(ladder(top), 18, 'bold', WHITE),
                  txt(_('Bonus for your Power Stage place'), 17, 'semi', SOFT, pad=[0, 14, 0, 2]),
                  txt(ladder(pw), 18, 'bold', WHITE),
                  txt(_('Example: win the rally and the Power Stage = %s. Finish 50th = %s.')
                      % (eur((pay.get('finish') or 0) + at(top, 1) + at(pw, 1)), eur((pay.get('finish') or 0) + at(top, 50))),
                      14, 'medium', MUTED, wrap=True, pad=[0, 14, 0, 0]),
                  w=RIGHT_W)
    me = d.get('me') or {}
    starts = (d.get('rules') or {}).get('startMoneys') or {}
    money = _panel(_head(_('your money')),
                   txt(eur(me.get('money')), 40, 'bold', WHITE),
                   txt(_('Until %s you have what you earn: your licence medals and the Warm-Up. Then you get your start money: %s in Rookie, more if your place in the daily ranking puts you in a higher tier (up to %s in World).')
                       % (_when(d.get('epoch')), eur(starts.get('rookie') or (d.get('rules') or {}).get('startMoney')), eur(starts.get('world'))),
                       16, 'medium', SOFT, wrap=True, pad=[0, 6, 0, 12]),
                   row(quiet(tab_id(TAB, 'sub', 'dealer'), _('DEALER  ›'), sz=15), sp(10),
                       quiet(tab_id(TAB, 'sub', 'auctions'), _('AUCTION HOUSE  ›'), sz=15), sp(10),
                       quiet(tab_id(TAB, 'sub', 'licences'), _('LICENCES  ›'), sz=15)),
                   w=RIGHT_W)
    return row(size(col(card, sp(h=14), route, sp(h=14), lent), w=LEFT_W), sp(GAP),
               size(col(pays, sp(h=14), money), w=RIGHT_W), va='t')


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
    pic = picture(rally_photo(d, shown.get('rally')), w, h)
    back = img(pic, w, h) if pic else size(box(None, bg=PANEL2), w=w, h=h)
    if rd:
        ev = cr.round_event()
        mine = cr.run_of(rd.get('me'), ev)
        pts = mine.get('points') or {}
        status = mine.get('status')
        label = _('SEASON FINALE') if rd.get('finale') else _('RALLY %d OF %d') % (rd.get('no') or 1, len(s.get('rallies') or []) or 5)
        chips = row(chip(label, bg=ACC), sp(8),
                    chip(_('OPEN NOW'), fg=BG, bg=GOOD) if rd.get('status') == 'open' else chip(_('CLOSED'), bg=PANEL2))
        try:
            from . import ig_comp
            action = ig_comp.event_action(ig, ev, now) if ev else None
            skip = ig_comp.skip_button(ev) if ev else None
        except Exception:
            action = skip = None
        # (the shakedown first, free and in no total: server career.js drawShakedown; SS1 not started: `warming`, or none yet)
        warm = rd.get('shakedown') and status in (None, 'running') and not mine.get('done') and rd.get('status') == 'open'
        warm = None if not warm else _('SHAKEDOWN DONE. SS1 IS NEXT') if mine.get('warming') == 'over' else _('A FREE SHAKEDOWN FIRST')
        if mine.get('warming'):
            status = None                        # (nothing of the rally itself driven)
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
                    txt(warm, 15, 'bold', GOOD, sp=100, sh=True, pad=[0, 0, 0, 10]) if warm else None,
                    col(action, al='r') if action else None if status in ('finished', 'dnf')
                    else txt(_('Drive it from RALLIES'), 16, 'medium', SOFT, sh=True),
                    col(sp(h=8), skip, al='r') if skip else None,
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
                        chip(_('THIS WEEK: %s') % (side.get('title') or side.get('name') or '').upper(), fg=BG, bg=GOOD) if side else None),
                    sp(h=1, fill=1),
                    txt((nxt or {}).get('rally', '').upper() or _('OFF-SEASON'), 78, 'bold', WHITE, sh=True),
                    txt(_('RALLY %d  ·  OPENS %s') % (nxt['no'], _when(nxt['opens'], '%a %d %b %H:%M')) if nxt else '', 17, 'bold', SOFT, sp=120, sh=True),
                    va='f')
        right = col(sp(h=1, fill=1), kicker(_('opens in'), fg=SOFT),
                    txt(_left(nxt['opens'] - now), 48, 'bold', WHITE, sh=True), al='r', va='f') if nxt else None
    card = size(stack(back, dict(ingamekit.row(words, sp(fill=1), right), pad=[28, 24, 28, 24], al='f', va='f')), w=w, h=h, clip=True)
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
                       chip((o.get('offerName') or '').upper(), fg=WHITE if o.get('offer') == 'bold' else BG, bg=colour), va='c'),
                   kicker(_('target now'), pad=[0, 12, 0, 0]),
                   txt(_('P%d OR BETTER') % (o.get('target') or 1), 36, 'bold', WHITE),
                   row(txt(_('Target met'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('target'), True), 18, 'bold', GOOD), pad=[0, 10, 0, 0]),
                   row(txt(_('Rival beaten'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('rival'), True), 18, 'bold', GOOD), pad=[0, 4, 0, 0]),
                   row(txt(_('Each finish'), 16, 'semi', SOFT, fill=1), txt(eur(pay.get('finish'), True), 18, 'bold', GOOD), pad=[0, 4, 0, 12]),
                   txt(_('SIGN  ›'), 18, 'bold', ACC_TEXT, sp=80))
        cards.append(size(btn(tab_id(TAB, 'sign', o.get('key')), c=face, bg=BLACK, hov=PANEL2, ol=colour, p=[18, 14, 18, 14], r=2, al='f'), w=cw,
                          pad=[0 if i == 0 else 14, 0, 0, 0]))
    return _panel(row(txt(_('PICK YOUR SPONSOR'), 34, 'bold', WHITE), sp(16), kicker(_('for the whole season  ·  %s') % (so.get('season') or '')), va='c',
                      pad=[0, 0, 0, 4]),
                  txt(_('You get a target and a rival for every rally. Harder targets pay more, and missing one costs nothing.'), 16, 'medium', FG2, wrap=True, pad=[0, 0, 0, 14]),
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
                  row(txt(_('P%d OR BETTER') % target if target else _('SET WHEN THE RALLY OPENS') if signed else _('PICK A SPONSOR FIRST'),
                          44 if target else 28, 'bold', WHITE), sp(fill=1), mark(last.get('targetMet') if last else None), va='c'),
                  txt(_('Your pace is good for P%d of %d.') % (g.get('expected') or 1, g.get('field') or 1) if target else
                      _('Last rally: P%d or better.') % last['target'] if last.get('target') else
                      _('It depends on your pace.'), 16, 'semi', SOFT, pad=[0, 4, 0, 0]),
                  txt(_('%s if you make it') % eur(pay.get('target'), True) if signed else '', 17, 'bold', GOOD, pad=[0, 8, 0, 0]), w=half)
    rv = g.get('rival')
    if rv:
        sc = rv.get('score') or {}
        gap = g.get('gap')
        if last:
            # (one rival all season, no one standing in: the user, 21 Dec 2026, "if you win a rally where the other driver
            # doesnt take part, youre lucky ansd u get money")
            line = _('Last rally: a draw.') if last.get('rivalBeaten') is None else \
                (_('They didn\'t drive the last rally, so you won that one.') if last.get('rivalAway') else
                 _('You beat them last rally.') if last.get('rivalBeaten') else _('They beat you last rally.'))
        elif gap:
            line = (_('You lead by %s after SS%d.') if gap['ms'] < 0 else _('You are %s behind after SS%d.')) % (_secs(gap['ms']).lower(), gap['stages'])
        elif rv.get('started'):
            line = _('They\'re already driving.')
        else:
            line = _('Hasn\'t started yet. If they don\'t drive, you just have to finish.')
        rbox = _panel(_head(_('your rival'), txt(_('THIS SEASON  %d - %d') % (sc.get('me', 0), sc.get('them', 0)), 16, 'bold', WHITE, sp=60)),
                      row(txt(_('BEAT %s') % (rv.get('name') or '').upper(), 44 if len(rv.get('name') or '') < 13 else 30, 'bold', WHITE, wrap=True, fill=1),
                          mark(last.get('rivalBeaten') if last else None), va='c'),
                      txt(line, 16, 'semi', (GOOD if gap['ms'] < 0 else SLOW) if gap and not last else SOFT, wrap=True, pad=[0, 4, 0, 0]),
                      txt(_('%s if you finish ahead') % eur(pay.get('rival'), True) if signed else '', 17, 'bold', GOOD, pad=[0, 8, 0, 0]), w=half)
    else:
        rbox = _panel(_head(_('your rival')), txt(_('NOBODY YET'), 28, 'bold', WHITE),
                      txt(_('You\'ll get someone about as fast as you, for the whole season.'), 16, 'semi', SOFT, wrap=True, pad=[0, 4, 0, 0]), w=half)
    return row(tbox, sp(GAP), rbox, va='t')


def _repairs(d, car, w=200, label_w=150, wide=False):
    """A car's parts that aren't new: each one's life, and its price to mend it; all of them at once. wide: with room for
    two columns (the garage), for a car with more than six of them; else the six worst."""
    q = car.get('repair') or {}
    lines = sorted(q.get('lines') or [], key=lambda x: x.get('life') or 0)
    if not lines:
        return txt(_('AS NEW'), 18, 'bold', GOOD, sp=80)
    locked = bool(car.get('listed'))
    free = (d.get('me') or {}).get('spendable') or 0
    rows = []
    two = wide and len(lines) > 6
    more = len(lines) - 6 if len(lines) > 6 and not wide else 0
    if two:
        w = 80
    for i, x in enumerate(lines[:6] if more else lines):
        pay = x.get('pay', x['cost'])                     # (less the garage cards in hand: a pack's)
        can = not locked and pay <= free
        rows.append(row(size(txt(part_name(x['part']).upper(), 15, 'bold', FG2, sp=60), w=label_w), _bar(x['life'], w),
                        size(txt(' %d %%' % round(x['life']), 16, 'bold', WHITE), w=70),
                        quiet(tab_id(TAB, 'fix', '%s:%s' % (car['id'], x['part'])), eur(pay) if two else _('REPAIR  ·  %s') % eur(pay), sz=14) if can else
                        txt(eur(pay), 15, 'bold', MUTED),
                        None if two else txt('  ' + _('card %s') % eur(pay - x['cost'], True), 14, 'bold', GOOD) if pay < x['cost'] else None, va='c', pad=[0, 0 if i == 0 else 8, 0, 0]))
    if two:
        half = (len(rows) + 1) // 2
        rows[half] = dict(rows[half], pad=[0, 0, 0, 0])
        rows = [row(size(col(*rows[:half]), w=400), sp(30), size(col(*rows[half:]), w=400), va='t')]
    if more:
        rows.append(link(tab_id(TAB, 'sub', 'garage'), _('and %d more parts  ›') % more, pad=[0, 8, 0, 0]))
    if len(lines) > 1 and not locked and q.get('pay', q.get('total') or 0) <= free:
        rows.append(row(quiet(tab_id(TAB, 'repair', car['id']), _('REPAIR ALL  ·  %s') % eur(q.get('pay', q.get('total'))), sz=15), pad=[0, 12, 0, 0]))
    if car.get('patch'):
        rows.append(txt(_('You can\'t pay for the worst part, so the mechanics fix it to %d %% for free at the start.')
                        % (((d.get('rules') or {}).get('econ') or {}).get('patch') or 40), 15, 'semi', SLOW, wrap=True, pad=[0, 10, 0, 0]))
    else:
        rows.append(txt(_('You can also repair at the Service Park. Until then the damage stays.'), 14, 'medium',
                        MUTED, wrap=True, pad=[0, 10, 0, 0]))
    return col(*rows)


def _no_car(d, w):
    """No car to race: buy one, or the sponsor's loan car when there isn't the money."""
    loan = (d.get('me') or {}).get('loan')
    return _panel(_head(_('your car')), txt(_('NO CAR'), 34, 'bold', BAD),
                  txt(_('Your sponsor lends you a %s until you buy a car or the season ends.') % _car_name(d, loan) if loan else
                      _('Buy one at the dealer or the auction house.'), 17, 'medium', FG2, wrap=True),
                  row(primary(tab_id(TAB, 'loan', '1'), _('TAKE THE LOAN CAR'), sz=16, p=[20, 8, 20, 8]) if loan else
                      primary(tab_id(TAB, 'sub', 'dealer'), _('DEALER'), sz=16, p=[20, 8, 20, 8]), sp(10),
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
    lines = [(_('Prize money (top 15)'), eur(tier.get('finalePurse') if rd.get('finale') else tier.get('purse'))), (_('Finishing'), eur(tier.get('finish'))),
             (_('Target'), eur(pay.get('target')) if pay else '-'), (_('Rival'), eur(pay.get('rival')) if pay else '-'),
             (_('Service Park'), _('%s a minute') % eur(tier.get('service'))), (_('Recovery truck, if you retire'), eur(tier.get('recovery')))]
    # (what was said to the press: its share of the sponsor's pay at this rally)
    said = (d.get('press') or {}).get('next') or {}
    talk = [(_('Interview: reach your target'), said['target'], True)] if said.get('target') else []
    talk += [(_('Interview: beat %s') % b.get('name', ''), b.get('pct') or 0, True) for b in said.get('beat') or []]
    talk += [(_('Interview'), said['sure'], False)] if said.get('sure') else []
    why = ((cr.round_event() or {}).get('budget') or {}).get('why')
    right = [_panel(_head(_('this rally\'s money')),
                    *[row(txt(k, 16, 'semi', FG2, fill=1), txt(v, 16, 'bold', GOOD if i < 4 else WHITE), pad=[0, 0 if i == 0 else 6, 0, 0])
                      for i, (k, v) in enumerate(lines)],
                    *[row(txt(k, 16, 'semi', FG2, fill=1), txt('+%d %%' % v, 16, 'bold', GOOD), txt('  /  -%d %%' % v, 16, 'bold', BAD) if both else None, pad=[0, 6, 0, 0])
                      for k, v, both in talk],
                    txt(_('No entry fee.'), 14, 'medium', MUTED, pad=[0, 8, 0, 0]),
                    txt(why, 15, 'semi', BAD, wrap=True, pad=[0, 8, 0, 0]) if why else None, w=RIGHT_W), sp(h=14)]
    perks = (d.get('store') or {}).get('perks') or []
    if perks:                                    # (the packs' cards in hand: they work by themselves)
        right += [_panel(_head(_('your cards'), _more('packs', _('PACKS  ›'))), *ig_packs.hand(perks, RIGHT_W - 44, 4),
                         txt(_('and %d more') % (len(perks) - 4), 14, 'bold', MUTED, pad=[0, 8, 0, 0]) if len(perks) > 4 else None, w=RIGHT_W), sp(h=14)]
    else:
        right += [ig_packs.tile(d, RIGHT_W), sp(h=14)]
    if rd.get('shakedownResults'):               # (its times in my group: they count for nothing)
        from . import ig_comp
        right += [_panel(_head(_('shakedown'), txt(_('counts for nothing'), 13, 'bold', MUTED, sp=60)),
                         *ig_comp.shakedown_rows(rd['shakedownResults'], None, 'career', title=False), w=RIGHT_W), sp(h=14)]
    pr = cr.open_press()
    if pr:
        right += [size(btn(tab_id(TAB, 'sub', 'press'), c=row(txt(_('PRESS INTERVIEW'), 16, 'bold', WHITE, sp=80), sp(fill=1),
                                                              txt(_('ANSWER  ›'), 15, 'bold', FG2, sp=80), va='c'),
                           bg=PANEL2, hov=LINE2, ol=LINE2, p=[22, 12, 22, 12]), w=RIGHT_W), sp(h=14)]
    right += [_panel(_head(_('the championship'), _more('standings', _('ALL  ›'))), _standings_rows(d.get('standings') or [], 8, 'hqst'),
                     w=RIGHT_W), sp(h=14),
              _panel(_head(_('the season'), _more('calendar', _('CALENDAR  ›'))), _week_strip(d, RIGHT_W - 44), *_season_rows(d), w=RIGHT_W), sp(h=14)]
    news = d.get('news') or []
    right.append(_panel(_head(_('news')), *([_news_row(n, i) for i, n in enumerate(news[:5])] or [empty(_('Nothing yet.'))]), w=RIGHT_W))
    return row(col(*left), sp(GAP), col(*right), va='t')


# (the watchlist's news, server careerwatch.js: a car watched is listed, gets bids, ends soon, the dealer runs low or has
# new ones; marked in WATCH's colour, with the way to its page)
NEWS_KINDS = {'watch-auction': (_('watched  ·  auction house'), 'auctions'), 'watch-dealer': (_('watched  ·  dealer'), 'dealer')}


def _news_row(n, i):
    """A line of CAREER's news: its date, its words, its money; a watched car's, marked, with the way to its shop."""
    kind = NEWS_KINDS.get(n.get('kind'))
    words = txt(n.get('text') or '', 15, 'semi', SOFT, wrap=True, fill=1)
    if kind:
        words = col(row(kicker(kind[0], fg=WATCH_C), sp(fill=1), link(tab_id(TAB, 'sub', kind[1]), _('SEE  ›'), sz=13), va='c'),
                    txt(n.get('text') or '', 15, 'semi', WHITE, wrap=True), fill=1)
    return row(size(txt(_when(n.get('at'), '%d %b'), 14, 'bold', MUTED), w=70),
               size(box(None, bg=WATCH_C), w=3, h=40, pad=[0, 0, 10, 0]) if kind else None,
               words, sp(8),
               txt(eur(n['amount'], True), 15, 'bold', GOOD if n['amount'] > 0 else BAD) if n.get('amount') else None,
               pad=[0, 0 if i == 0 else 8, 0, 0], va='t')


# (each across two or three countries since 21 Dec 2026, the server's careerdata.js SIDES: the user, "similar to gravel
# shakedown ... 2 here, 2 there, more experimental")
SIDE_LABEL = {'test': _('SURFACE TEST'), 'fanshow': _('NIGHT SHOW'), 'sponsor': _('SPONSOR TOUR'), 'weekend': _('WEEKEND DOUBLE')}
TWIST_LABEL = {'reverse': _('REVERSE RUN'), 'gamble': _('WEATHER GAMBLE'), 'dusk': _('DAWN TO DUSK')}
TWIST_ABOUT = {'reverse': _('The same road driven both ways.'), 'gamble': _('The same stage twice: dry, then turning wet on the way.'),
               'dusk': _('The same stage at 07:00, 13:00 and 19:00.')}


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
                   size(txt('%d' % r['pos'] if r.get('pos') and r.get('rounds') else '–', 17, 'bold', ACC_TEXT if r.get('pos') == 1 and r.get('rounds') else MUTED, j=2), w=46), sp(12),   # (no place before a first rally)
                   txt(r.get('name') or '', 17, 'bold' if r.get('me') else 'semi', fg, fill=1),
                   size(txt(_('%d W') % r.get('wins', 0) if r.get('wins') else '', 15, 'bold', MUTED, j=2), w=50),
                   size(txt(_n(r.get('rounds', 0), _('%d rally'), _('%d rallies')) if r.get('rounds') else '', 15, 'semi', MUTED, j=2), w=90),
                   size(txt('%d' % r.get('points', 0), 18, 'bold', fg, j=2), w=60), va='c')
        lines.append(line_row(line, r.get('me'), fid='%s:%s' % (sid, r.get('steamId') or r.get('pos'))))
        if r.get('me') and len(lines) > n:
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
        pic = picture(side_photo(d, x), cw, ph)
        back = img(pic, cw, ph) if pic else size(box(None, bg=PANEL2), w=cw, h=ph)
        top = row(chip(SIDE_LABEL.get(x.get('kind'), ''), bg=_hex(sp_.get('color')) if sp_ else (ACC if open_ else BLACK)), sp(fill=1),
                  chip(_('OPEN NOW'), fg=BG, bg=GOOD) if open_ else chip(_('WEEK %d') % x.get('week', 0), bg=BLACK))
        face = size(stack(back, col(top, sp(h=1, fill=1), txt((x.get('title') or '').upper(), 28, 'bold', WHITE, sh=True),
                                    txt((x.get('rally') or '').upper() + '  ·  ' + _when(x['opens'], '%d %b') + ' - ' + _when(x['closes'] - 1, '%d %b'),
                                        14, 'bold', SOFT, sp=80, sh=True), pad=[14, 12, 14, 12], al='f', va='f')), w=cw, h=ph, clip=True)
        res, fg = _side_res(x)
        tw = (x.get('twist') or {}).get('key')
        lines = [txt(_('SPECIAL RULE: %s') % TWIST_LABEL.get(tw, ''), 14, 'bold', SLOW, pad=[0, 0, 0, 2]) if tw else None,
                 txt(TWIST_ABOUT.get(tw, ''), 14, 'medium', SOFT, wrap=True, pad=[0, 0, 0, 6]) if tw else None,
                 txt(x.get('about') or '', 14, 'medium', FG2, wrap=True),
                 txt(x.get('pay') or '', 14, 'bold', GOOD, wrap=True, pad=[0, 6, 0, 0])]
        lines = [y for y in lines if y]
        car = x.get('car') or {}                 # (the historic car drawn for it: my own, or borrowed here)
        if car and x.get('status') != 'closed':
            lines.append(txt(car.get('name') or '', 17, 'bold', WHITE, wrap=True, pad=[0, 8, 0, 0]))
            if not (x.get('me') or {}).get('status'):
                lines.append(txt(_('In your garage'), 14, 'bold', GOOD) if car.get('have') else
                             row(quiet(tab_id(TAB, 'borrow', car.get('id')), _('BORROW  ·  %s') % eur(car.get('rent')), sz=14), pad=[0, 6, 0, 0]))
        if open_ and not (x.get('me') or {}).get('status'):
            lines.append(txt(_('Drive it from RALLIES'), 14, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]))
        elif x.get('status') == 'upcoming':
            lines.append(txt(_('OPENS IN %s') % _left(x['opens'] - now), 14, 'bold', MUTED, pad=[0, 6, 0, 0]))
        body = box(col(row(txt(res, 20, 'bold', fg) if res != '-' else None, sp(fill=1), txt(_n(x.get('stages') or 0, _('%d stage'), _('%d stages')), 14, 'bold', MUTED),
                           va='c'), *lines),
                   bg=PANEL, ol=WHITE if open_ else LINE2, p=[14, 10, 14, 12])
        cards.append(size(col(face, body), w=cw, pad=[0 if i == 0 else 15, 0, 0, 0]))
    return col(row(kicker(_('the off weeks  ·  side events')), sp(fill=1),
                   txt(_('MONEY, NO POINTS  ·  HARDCORE MODE  ·  DAMAGE CARRIES OVER'), 13, 'bold', MUTED, sp=60),
                   va='c', pad=[0, 0, 0, 10]),
               row(*cards, va='t'))


# ---------------------------------------------------------------------- STANDINGS
def _who_look(on):
    """ALL / ME / MY TEAM: a tab's look (ingamekit.tabs)."""
    return dict(bg=WHITE if on else '-', hov=WHITE if on else PANEL2, foc=ingamekit.FOCUS, fg=BG if on else FG2, hfg=BG if on else WHITE, sz=16, f='bold', sp=80, p=[14, 6, 14, 6])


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
    # (30 a page with ALL / ME / MY TEAM, as the dailies' on the website; every driver of the group, before the first rally too: the user,
    # 2 Jan 2027. STARRED is the website's alone: the stars are kept in the browser)
    page, who = m.get('stpage') or 1, m.get('stwho') or 'all'
    data = cr.standings_of(pick, grp, page, who)
    at_mine = pick == mine and grp == (me.get('grp') or 1)
    if data is None and at_mine and page == 1 and who == 'all':       # (mine is here already, the page comes)
        rows, groups = d.get('standings') or [], d.get('groups') or []
    else:
        rows = [dict(r, me=r.get('steamId') == me.get('steamId')) for r in (data or {}).get('standings') or []]
        groups = (data or {}).get('groups') or (d.get('groups') if pick == mine else None) or []
    data = data or {}
    here = data.get('me') or {}
    who_tabs = row(btn(tab_id(TAB, 'stwho', 'all'), _('ALL'), **_who_look(who == 'all')),
                   btn(tab_id(TAB, 'stwho', 'me'), _('ME') + ('  ·  P%d' % here['pos'] if here.get('pos') else ''), pad=[6, 0, 0, 0], **_who_look(False)) if mine else None,
                   btn(tab_id(TAB, 'stwho', 'team'), _('MY TEAM'), pad=[6, 0, 0, 0], **_who_look(who == 'team')), pad=[0, 0, 0, 10])
    no, last, per = data.get('page') or 1, data.get('pages') or 1, data.get('per') or 30
    turn = row(quiet(tab_id(TAB, 'stpage', str(no - 1)), '‹', p=[16, 6, 16, 6]) if no > 1 else sp(46),
               size(txt('%d–%d  /  %d' % ((no - 1) * per + 1, min(data.get('found') or 0, no * per), data.get('found') or 0), 16, 'bold', FG2, j=1, va='c'), w=220, va='c'),
               quiet(tab_id(TAB, 'stpage', str(no + 1)), '›', p=[16, 6, 16, 6]) if no < last else None, pad=[0, 10, 0, 0]) if last > 1 else None
    table = _standings_rows(rows, 15 if turn else 16, 'st:%s:%s:%s:%s' % (pick, grp, who, no)) if rows else \
        empty(_('Loading…') if not data else _('No drivers from your team in this group.') if who == 'team' else _('Nobody has driven a rally yet.'))
    gtabs = tabs(tab_id(TAB, 'stgrp'), [(str(g['grp']), _('GROUP %s') % g['name'], g['n']) for g in groups], str(grp), count_bg=LINE2,
                 pad=[0, 0, 0, 12]) if len(groups) > 1 else None
    z = d.get('zones') or {}
    c = _champ(d, pick)
    t = _tier(d, c.get('tier'))
    legend = col(_head(_('promotion and relegation')),
                 txt(_('At the end of the season:'),
                     16, 'semi', SOFT, wrap=True, pad=[0, 0, 0, 8]),
                 row(size(box(None, bg=GOOD), w=4, h=20), txt(_('  the top 5 of a group go up') if t.get('groups') else _('  the top %d of the tier go up') % (t.get('up') or 0),
                                                              16, 'semi', SOFT), va='c') if t.get('up') else None,
                 row(size(box(None, bg=BAD), w=4, h=20), txt(_('  the bottom 10 of a group go down'),
                                                             16, 'semi', SOFT), va='c', pad=[0, 6, 0, 0]) if t.get('down') else None,
                 txt(_('If you don\'t drive all season, you go down. Free places go to the best from the tier below.') if t.get('down') else
                     _('Nobody goes down from Rookie.'), 15, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]),
                 txt(_('Points: %s, then one less per place down to P%d. Retiring scores 0. Power Stage: %s. Season Finale: 1.5x points. Your best %d of %d count.') % (
                     '-'.join(str(x) for x in ((rules.get('points') or {}).get('table') or [])[:11]),
                     len((rules.get('points') or {}).get('table') or []),
                     '-'.join(str(x) for x in rules.get('power') or []),
                     rules.get('best') or 4, rules.get('rallies') or 5), 15, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                 txt(_('Groups of %d, made by the daily ranking each season.') % ((rules.get('groups') or {}).get('max') or 30) if t.get('groups') else
                     _('All Rookies are in one group.'),
                     15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]),
                 txt(_('Your group now: %d up, %d down, of %d.') % (z.get('up', 0), z.get('down', 0), z.get('classified', 0)),
                     15, 'bold', FG2, pad=[0, 10, 0, 0]) if pick == mine else None,
                 sp(h=16),
                 _head(_('the championship')),
                 txt((t.get('name') or '').upper(), 16, 'bold', TIER_C.get(c.get('tier'), ACC), sp=100),
                 txt(_('%d stages a rally  ·  cars: %s') % (t.get('stages') or 0, ', '.join(x['name'] for x in c.get('cars') or []) or '-'),
                     15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]))
    return col(*grid, sp(h=14), row(_panel(_head(_('the standings')), gtabs, who_tabs, table, turn, w=LEFT_W),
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
    """GARAGE: the car picked (each part's life and price, race, sell) and all my cars as cards under it, to pick from; the
    money, the cards in hand for its repairs, my championship. Nothing is bought here: that is the DEALER and the AUCTION
    HOUSE, each its own tab."""
    me = d.get('me') or {}
    lots = {x['id']: x for x in (d.get('auction') or {}).get('lots') or []}
    cards = []
    mine = sorted(d.get('cars') or [], key=lambda c: (not c.get('active'), not c.get('fits'), not c.get('offWeek'), -(c.get('rating') or 0)))
    pick = next((c for c in mine if str(c['id']) == str(m.get('gcar'))), mine[0] if mine else None)
    for c in [pick] if pick else []:
        acts = []
        listed = c.get('listed')
        own = c.get('source') in OWNED
        if listed:
            lot = lots.get(listed) or {}
            acts.append(quiet(tab_id(TAB, 'mylots', '1'), _('SEE THE LOT  ›'), sz=15, pad=[0, 0, 8, 0]))
            if lot and not lot.get('bids'):
                acts.append(quiet(tab_id(TAB, 'withdraw', listed), _('WITHDRAW'), sz=15))
        else:
            if c.get('fits') and not c.get('active') and c.get('source') != 'preseason':   # (the Warm-Up's: lent for it only)
                acts.append(quiet(tab_id(TAB, 'select', c['id']), _('RACE THIS CAR'), sz=15, pad=[0, 0, 8, 0]))
            if own:
                acts.append(quiet(tab_id(TAB, 'auctionit', c['id']), _('SELL IT  ›'), sz=15))     # (at the auction house)
            elif c.get('source') == 'rent':
                acts.append(quiet(tab_id(TAB, 'return', c['id']), _('RETURN') + bill(c), sz=15))
        est = c.get('estimate') or {}
        chips = row(chip(_('RACING'), bg=ACC) if c.get('active') else None, sp(8) if c.get('active') else None,
                    chip(_('AT AUCTION'), fg=BG, bg=SLOW) if listed else None, sp(8) if listed else None,
                    chip(SOURCE.get(c.get('source'), ''), bg=PANEL2), sp(8),
                    chip(_('OFF WEEKS'), fg=BG, bg=GOOD) if c.get('offWeek') or c.get('source') == 'rent' else chip(_('COLLECTION'), bg=PANEL2) if not c.get('fits') else None, va='c')
        worth = col(kicker(_('auction estimate')), txt('%s - %s' % (eur(est['lo']), eur(est['hi'])), 22, 'bold', WHITE), al='r') \
            if own and est.get('lo') else col(kicker(_('to borrow')), txt(_('%s an event') % eur(c.get('rent')), 22, 'bold', WHITE), al='r') if c.get('rent') else None
        name, nsz = fit(c['name'].upper(), LEFT_W - 44 - 262 - (260 if worth else 0), 28)
        body = col(row(col(txt(name, nsz, 'bold', WHITE), txt('  ·  '.join(x for x in (c.get('cls'), _chassis(c), _story(c)) if x), 14, 'bold',
                                                                           MUTED, sp=40)), sp(fill=1), worth, va='t'),
                   size(chips, pad=[0, 8, 0, 14]),
                   txt(_('Lent for the Warm-Up: repairs are free and it goes back when the rally ends.'), 16, 'medium', SOFT, wrap=True)
                   if c.get('source') == 'preseason' else _repairs(d, c, wide=True),
                   row(*acts, pad=[0, 14, 0, 0]) if acts else None, fill=1)
        cards.append(_panel(row(ig_packs.card(ig_packs.of_car(c), 236), sp(26), body, va='t'), w=LEFT_W, pad=[0, 0, 0, 14]))
    if not cr.active_car():
        cards.insert(0, size(_no_car(d, LEFT_W), pad=[0, 0, 0, 14]))
    if len(mine) > 1:                            # (my cars, a card each: the one picked shows above)
        n, gap = 4, 14
        cw = (LEFT_W - 44 - (n - 1) * gap - n * 8) // n
        grid = []
        for i in range(0, len(mine), n):
            grid.append(row(*[size(btn(tab_id(TAB, 'gcar', c['id']), c=ig_packs.card(ig_packs.of_car(c), cw), bg=LINE2 if c is pick else '-', hov=LINE2,
                                       foc=LINE2, ol=WHITE if c is pick else None, p=[4, 4, 4, 4], r=2), w=cw + 8, pad=[0 if j == 0 else gap, 0, 0, 0])
                              for j, c in enumerate(mine[i:i + n])], va='t', pad=[0, 0 if i == 0 else gap, 0, 0]))
        cards.append(_panel(_head(_('your cars'), txt(_n(len(mine), _('%d car'), _('%d cars')), 15, 'bold', FG2)), *grid, w=LEFT_W))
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
                    *bars(sorted([x for x in sums if x[1] > 0], key=lambda x: -x[1]), GOOD), *bars(sorted([x for x in sums if x[1] < 0], key=lambda x: x[1]), BAD), w=RIGHT_W)
    cuts = [p for p in (d.get('store') or {}).get('perks') or [] if p.get('kind') == 'garage']     # (they come off these bills)
    cutp = _panel(_head(_('repair cards')), *ig_packs.hand(cuts, RIGHT_W - 44, 4), w=RIGHT_W, pad=[0, 14, 0, 0]) if cuts else None
    # my championship (one a tier: it changes only by promotion and relegation) and my next off week's car
    ow = me.get('offWeek') or {}                 # (the next side event, with the historic car drawn for it)
    champp = _panel(_head(_('your championship')),
                    row(logo('champ', me.get('champ'), 240) or txt((me.get('champName') or '').upper(), 20, 'bold', WHITE), sp(fill=1),
                        chip(_('GROUP %s') % (me.get('group') or 'A'), bg=PANEL2), va='c'),
                    txt(_('Next off week, from %s: %s in the %s.') % (_when(ow.get('opens'), '%d %b'), ow.get('title') or '', ow.get('carName') or ''), 14,
                        'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]) if ow else None, w=RIGHT_W, pad=[0, 14, 0, 0])
    return row(col(*cards), sp(GAP), col(moneyp, cutp, champp), va='t')


# ---------------------------------------------------------------------- the shops: filters, sort, WATCH
# (the user, 22 Dec 2026: the AUCTION HOUSE and the DEALER laid out as the big shops online are: filters down the left, a
# sort bar over the results, a page of its own for each lot and each car; and a watchlist of car MODELS, told in CAREER's
# news and the inbox when one is listed, gets bids, ends soon, or runs low at the dealer: server src/careerwatch.js)
FILTER_W = 330
RES_W = PAGE_W - FILTER_W - GAP
WATCH_C = 'FFD60A'
TIER_ORDER = ('rookie', 'club', 'national', 'continental', 'world')
PRICES = ((0, 20000), (20000, 50000), (50000, 100000), (100000, 250000), (250000, None))
CONDS = (('good', _('GOOD: %d %% AND UP') % 85), ('worn', _('WORN: %d TO %d %%') % (50, 85)), ('rough', _('NEEDS WORK: UNDER %d %%') % 50))
SELLERS = (('house', _('THE HOUSE')), ('drivers', _('DRIVERS')))
AU_SORTS = (('end', _('ENDING SOONEST')), ('new', _('NEWLY LISTED')), ('lo', _('PRICE: LOW')), ('hi', _('PRICE: HIGH')), ('bids', _('MOST BIDS')))
DL_SORTS = (('mine', _('YOUR CLASS FIRST')), ('lo', _('PRICE: LOW')), ('hi', _('PRICE: HIGH')), ('rating', _('RATING')))
AU_VIEWS = ('all', 'mine', 'sell', 'sold')
CMP_MAX = 3


def _num(v):
    """A count the server sends (a number; a list: how many)."""
    return len(v) if isinstance(v, (list, tuple)) else int(v or 0) if isinstance(v, (int, float)) else 0


def _counted(d, subs):
    """The tabs, AUCTION HOUSE and DEALER with how many of the models watched are there now."""
    w = d.get('watch') or {}
    n = {'auctions': _num(w.get('lots')), 'dealer': _num(w.get('dealer'))}
    return [(k, label, n[k]) if n.get(k) else (k, label) for k, label in subs]


def _model(d, car):
    """A car model's name, from whatever of the career's has it."""
    for x in ((d.get('auction') or {}).get('lots') or []) + ((d.get('dealer') or {}).get('new') or []) + ((d.get('auction') or {}).get('recent') or []):
        if x.get('car') == car and x.get('name'):
            return x['name']
    for c in ((d.get('rules') or {}).get('champs') or []) + ((d.get('rules') or {}).get('historic') or []):
        for x in c.get('cars') or []:
            if x.get('id') == car:
                return x.get('name') or car
    return car or ''


def _tier_name(d, tid):
    return (_tier(d, tid).get('name') or tid or '').upper()


def _watch(car, on, sz=14):
    """WATCH (a car model: its lots and the dealer's run), or WATCHING to stop."""
    if on:
        return btn(tab_id(TAB, 'watch', car), _('WATCHING'), bg=WATCH_C, hov='FFE566', fg=BG, hfg=BG, sz=sz, f='bold', sp=60, p=[14, 6, 14, 6], r=2)
    return quiet(tab_id(TAB, 'watch', car), _('+ WATCH'), sz=sz, p=[14, 6, 14, 6])


def _price(x):
    """A lot's price now: its top bid, or its opening bid."""
    return x.get('top') or x.get('start') or 0


def _price_key(v):
    for lo, hi in PRICES:
        if v >= lo and (hi is None or v < hi):
            return str(lo)
    return '0'


def _price_label(key):
    lo = int(key)
    hi = dict(PRICES).get(lo)
    return _('UNDER %s') % eur(hi) if lo == 0 else _('%s AND UP') % eur(lo) if hi is None else '%s - %s' % (eur(lo), eur(hi))


def _cond_key(x):
    w = careerdata.worst(x.get('condition'))
    return 'good' if w >= 85 else 'worn' if w >= 50 else 'rough'


def _facets(items, keys, f):
    """items with every filter of f on, and each filter's values counted among the items the others leave: {key:
    {value: n}}. keys: {key: value_of(item)}."""
    on = {k: v for k, v in (f or {}).items() if k in keys and v not in (None, '')}

    def ok(x, skip=None):
        return all(str(keys[k](x)) == str(v) for k, v in on.items() if k != skip)
    counts = {}
    for k, fn in keys.items():
        c = counts.setdefault(k, {})
        for x in items:
            if ok(x, k):
                v = str(fn(x))
                c[v] = c.get(v, 0) + 1
    return [x for x in items if ok(x)], counts


def _filter_col(action, groups, f, counts, extra=None):
    """The filters down the left: a group each (its options with how many of each), the one picked white; another click on
    it takes it off. groups: [(key, title, [(value, label)])]."""
    w = FILTER_W - 44
    out = [row(kicker(_('filter'), fg=WHITE), sp(fill=1),
               link(tab_id(TAB, action, 'clear'), _('CLEAR ALL'), sz=14) if any(v not in (None, '') for v in (f or {}).values()) else None,
               va='c', pad=[0, 0, 0, 6])]
    for key, title, options in groups:
        c = counts.get(key) or {}
        rows = []
        for value, label in options:
            here = str((f or {}).get(key)) == str(value)
            n = c.get(str(value), 0)
            if not n and not here:
                continue
            face = row(txt(label, 15, 'bold', BG if here else SOFT, sp=40, fill=1), txt('%d' % n, 14, 'bold', '3F3F46' if here else MUTED), va='c')
            rows.append(size(btn(tab_id(TAB, action, '%s=%s' % (key, value)), c=face, bg=WHITE if here else '-', hov='D4D4D8' if here else PANEL2,
                                 foc='D4D4D8' if here else None, p=[10, 5, 10, 5], r=2, al='f'), w=w, pad=[0, 2, 0, 0]))
        if rows:
            out.append(col(kicker(title, pad=[0, 14, 0, 4]), *rows))
    return _panel(*out, extra, w=FILTER_W, p=[22, 16, 22, 18])


def _set_filter(m, name, arg):
    """A filter's click ('<key>=<value>'; 'clear'): on, or off when it was on already."""
    f = m.setdefault(name, {})
    if arg == 'clear':
        f.clear()
        return
    k, _sep, v = str(arg or '').partition('=')
    if not k:
        return
    if not v or str(f.get(k)) == v:
        f.pop(k, None)
    else:
        f[k] = v


def _struck(s, sz, fg=MUTED):
    """A price crossed out (the price before the cards in hand)."""
    w = int(len(s) * sz * 0.56)
    return size(stack(txt(s, sz, 'bold', fg), dict(size(box(None, bg=fg), w=w, h=2), al='l', va='c')), w=w)


def _sort_bar(action, sorts, on, n_words):
    return row(txt(n_words, 20, 'bold', WHITE), sp(fill=1), kicker(_('sort'), pad=[0, 0, 10, 0]), tabs(tab_id(TAB, action), sorts, on),
               va='c', pad=[0, 0, 0, 12])


def _parts_all(cond, w=230, label_w=170):
    """Every part that isn't new as a bar, in two columns (the lot's own page: all of them)."""
    rows = sorted(((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95), key=lambda r: r[1])
    if not rows:
        return txt(_('AS NEW'), 18, 'bold', GOOD, sp=80)
    lines = [row(size(txt(part_name(k).upper(), 14, 'bold', FG2, sp=60), w=label_w), _bar(v, w), size(txt(' %d %%' % round(v), 15, 'bold', WHITE), w=64),
                 va='c', pad=[0, 0 if i in (0, (len(rows) + 1) // 2) else 8, 0, 0]) for i, (k, v) in enumerate(rows)]
    half = (len(lines) + 1) // 2
    return row(size(col(*lines[:half]), w=label_w + w + 64), sp(40), size(col(*lines[half:]), w=label_w + w + 64), va='t')


def _cond_line(cond):
    """A lot's condition in a line: its worst part's bar, and how many are worn."""
    rows = sorted(((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95), key=lambda r: r[1])
    if not rows:
        return txt(_('AS NEW'), 14, 'bold', GOOD, sp=60)
    k, v = rows[0]
    fg = GOOD if v >= 80 else SLOW if v >= 50 else BAD
    more = _n(len(rows) - 1, _('+%d more part'), _('+%d more parts')) if len(rows) > 1 else ''
    return row(_bar(v, 120, 6), txt('  %s %d %%' % (part_name(k).upper(), round(v)), 14, 'bold', fg, sp=40),
               txt('  ' + more, 14, 'semi', MUTED) if more else None, va='c')


# ---------------------------------------------------------------------- AUCTION HOUSE
def _lot_act(x, sz=15):
    """A lot's button: BID (and one at the low estimate), RAISE when leading, WITHDRAW for my own."""
    if x.get('mine'):
        return quiet(tab_id(TAB, 'withdraw', x['id']), _('WITHDRAW'), sz=sz) if not x.get('bids') else \
            box(txt(_('HAS BIDS: CAN\'T WITHDRAW'), 14, 'bold', MUTED, sp=60), ol=LINE2, p=[14, 8, 14, 8])
    if x.get('leading'):
        return row(chip(_('YOU LEAD'), fg=BG, bg=GOOD, va='c'), sp(10), quiet(tab_id(TAB, 'bid', x['id']), _('RAISE  ·  %s') % eur(x.get('next')), sz=sz), va='c')
    low = (x.get('next') or 0) < (x.get('lo') or 0)
    return row(primary(tab_id(TAB, 'bid', x['id']), _('BID  ·  %s') % eur(x.get('next')), sz=sz + 1, p=[18, 7, 18, 7]),
               sp(8) if low else None,
               quiet(tab_id(TAB, 'bidlo', x['id']), _('%s  ·  LOW EST.') % eur(x.get('lo')), sz=sz) if low else None, va='c')


def _origin(x):
    """Who sells it: the house (and its story), a driver, me."""
    return (_('THE HOUSE  ·  %s') % x['tale'].upper() if x.get('tale') and x.get('origin') != 'works' else _('THE HOUSE')) if x.get('house') else \
        (_('YOUR LOT') if x.get('mine') else _('A DRIVER\'S: %s') % (x.get('seller') or '?'))


def _lot_chips(d, x):
    fits = (d.get('me') or {}).get('champ') in (x.get('champs') or [])
    return row(chip(_origin(x), bg=ACC if x.get('mine') else PANEL2), sp(8),
               chip(_('EX-WORKS'), fg=BG, bg='FFD60A') if x.get('origin') == 'works' else None,
               sp(8) if x.get('origin') == 'works' else None,
               chip(_('YOUR CLASS'), fg=BG, bg=GOOD) if fits else chip((x.get('tier') or '').upper(), fg=BG, bg=TIER_C.get(x.get('tier'), FG2)), va='c')


def _ends(x, now, sz=18):
    """The time left, red in its last hour."""
    left = (x.get('closes') or 0) - now
    return txt(_('%s LEFT') % _left(left), sz, 'bold', BAD if left < 3600000 else SOFT, sp=60)


def _lot_row(d, x, now, w, watched):
    """A lot in the results: its picture, name, chassis and km, condition, its price, bids and time left, BID and WATCH; the
    picture or the name opens its page."""
    pw, ph = 288, 162
    pic = size(btn(tab_id(TAB, 'lot', x['id']), c=_car_pic(x.get('car'), pw, ph), bg='-', hov=LINE2, p=[2, 2, 2, 2], r=2), w=pw + 4, h=ph + 4)
    meta = '  ·  '.join(s for s in (_chassis(x), _('%s km') % ('{:,}'.format(int(x.get('km') or 0))), x.get('cls') or '') if s)
    name, nsz = fit(x['name'].upper(), w - 32 - pw - 4 - 20 - 14 - 250, 22)
    mid = col(link(tab_id(TAB, 'lot', x['id']), name, sz=nsz, f='bold', fg=WHITE, hfg=ACC_TEXT),
              txt(meta, 14, 'bold', MUTED, sp=40, pad=[0, 2, 0, 0]),
              size(_lot_chips(d, x), pad=[0, 8, 0, 8]),
              _cond_line(x.get('condition')),
              row(_lot_act(x), sp(10), _watch(x.get('car'), x.get('car') in watched), va='c', pad=[0, 12, 0, 0]), fill=1)
    if x.get('top'):
        top = col(kicker(_('top bid')), txt(eur(x['top']), 32, 'bold', GOOD if x.get('leading') else WHITE))
    else:
        top = col(kicker(_('opening bid')), txt(eur(x.get('start')), 32, 'bold', WHITE))
    right = col(top, txt(_n(x.get('bids') or 0, _('%d bid'), _('%d bids')), 15, 'bold', FG2),
                txt(_('est. %s - %s') % (eur(x.get('lo')), eur(x.get('hi'))), 14, 'bold', MUTED, pad=[0, 2, 0, 10]),
                _ends(x, now), al='r')
    return _panel(row(pic, sp(20), mid, sp(14), size(right, w=250), va='t'), w=w, p=[14, 12, 18, 14],
                  bg=PANEL2 if x.get('leading') else PANEL, pad=[0, 0, 0, 10])


AU_KEYS = {'tier': lambda x: x.get('tier') or '', 'cls': lambda x: x.get('cls') or '', 'make': lambda x: x.get('make') or '',
           'price': lambda x: _price_key(_price(x)), 'cond': _cond_key, 'seller': lambda x: 'house' if x.get('house') else 'drivers',
           'works': lambda x: '1' if x.get('origin') == 'works' else ''}


def _auf(m, me):
    """The AUCTION HOUSE's view (BROWSE, LEADING · YOUR LOTS, SELL A CAR, RECENTLY SOLD); the filters of before (YOUR TIER,
    FROM DRIVERS, FROM THE HOUSE) as filters of the list now."""
    v = m.get('auf') or 'all'
    if v in ('tier', 'drivers', 'house'):
        f = m.setdefault('af', {})
        if v == 'tier':
            f['tier'] = me.get('tier') or 'rookie'
        else:
            f['seller'] = v
        v = m['auf'] = 'all'
    return v if v in AU_VIEWS else 'all'


def auctions(ig, d, cr, m):
    """AUCTION HOUSE: BROWSE (filters on the left, a sort bar, the lots as a list; a lot opens its own page), LEADING · YOUR
    LOTS, SELL A CAR (a view of its own) and RECENTLY SOLD."""
    now = time.time() * 1000
    me = d.get('me') or {}
    au = d.get('auction') or {}
    rules = au.get('rules') or {}
    lots = au.get('lots') or []
    watched = cr.watching()
    if m.get('lot') is not None:
        x = next((l for l in lots if str(l['id']) == str(m['lot'])), None)
        return lot_page(ig, d, cr, m, x, now, watched)
    f = _auf(m, me)
    mine_cars = [c for c in d.get('cars') or [] if c.get('source') in OWNED and not c.get('listed')]
    mine_lots = [x for x in lots if x.get('mine') or x.get('leading')]
    free = (me.get('money') or 0) - (me.get('held') or 0)
    head = _panel(row(col(txt(_('USED CARS'), 38, 'bold', WHITE),
                          size(txt(_('Your money is locked until someone bids more. A bid in the last %d minutes adds extra time. The house keeps %d %% of each sale. In a hurry? It buys your car right away for %d %% of its value.')
                                   % ((rules.get('snipeMs') or 300000) // 60000, round((rules.get('commission') or 0.05) * 100),
                                      round((rules.get('houseShare') or 0.6) * 100)), 15, 'medium', FG2, wrap=True), w=1100, pad=[0, 4, 0, 0])),
                      sp(fill=1),
                      _stat(_('HELD IN YOUR BIDS'), eur(me.get('held') or 0), SOFT, w=250),
                      _stat(_('FREE TO BID'), eur(max(0, free)), WHITE if free > 0 else BAD, w=250), va='t'),
                  w=PAGE_W, pad=[0, 0, 0, 14])
    bar = row(tabs(tab_id(TAB, 'auf'), [('all', _('BROWSE'), len(lots)), ('mine', _('LEADING  ·  YOUR LOTS'), len(mine_lots)),
                                         ('sell', _('SELL A CAR'), len(mine_cars)), ('sold', _('RECENTLY SOLD'))], f, count_bg=LINE2),
              sp(fill=1),
              txt(_n(len(watched), _('%d CAR WATCHED'), _('%d CARS WATCHED')), 14, 'bold', WATCH_C, sp=60) if watched else None,
              va='c', pad=[0, 0, 0, 12])
    if f == 'sell':
        return col(head, bar, row(_sell(d, m, mine_cars, rules), sp(GAP), _recent(d, RIGHT_W, 8), va='t'))
    if f == 'sold':
        return col(head, bar, _sold_page(d))
    if f == 'mine':
        shown = sorted(mine_lots, key=lambda x: (not x.get('leading'), x.get('closes') or 0))
        return col(head, bar, *([_lot_row(d, x, now, PAGE_W, watched) for x in shown] or
                                [_panel(empty(_('You have no bids or auctions right now. Bid on a car, or sell one of yours.')), w=PAGE_W)]))
    # BROWSE: the filters, the sort, the list
    af = m.setdefault('af', {})
    keys = dict(AU_KEYS, watched=lambda x: '1' if x.get('car') in watched else '')
    shown, counts = _facets(lots, keys, af)
    sort = m.get('aus') if m.get('aus') in dict(AU_SORTS) else 'end'
    order = {'end': lambda x: x.get('closes') or 0, 'new': lambda x: -(x.get('id') or 0), 'lo': _price, 'hi': lambda x: -_price(x),
             'bids': lambda x: (-(x.get('bids') or 0), x.get('closes') or 0)}[sort]
    shown = sorted(shown, key=order)
    present = sorted({x.get('tier') for x in lots if x.get('tier')}, key=lambda t: TIER_ORDER.index(t) if t in TIER_ORDER else 9)
    groups = [('watched', _('watching'), [('1', _('MODELS YOU WATCH'))]),
              ('tier', _('tier'), [(t, _tier_name(d, t)) for t in present]),
              ('cls', _('class'), [(c, c.upper()) for c in sorted({x.get('cls') for x in lots if x.get('cls')})]),
              ('make', _('make'), [(c, c.upper()) for c in sorted({x.get('make') for x in lots if x.get('make')})]),
              ('price', _('price now'), [(str(lo), _price_label(str(lo))) for lo, _hi in PRICES]),
              ('cond', _('condition: worst part'), list(CONDS)),
              ('works', _('origin'), [('1', _('EX-WORKS ONLY'))]),
              ('seller', _('seller'), list(SELLERS))]
    left = _filter_col('af', groups, af, counts)
    results = [_sort_bar('aus', AU_SORTS, sort, _n(len(shown), _('%d car'), _('%d cars')))]
    results += [_lot_row(d, x, now, RES_W, watched) for x in shown] or \
        [_panel(empty(_('No cars match these filters.') if any(af.values()) else _('Nothing here right now. New cars come every week.')), w=RES_W)]
    return col(head, bar, row(col(left, sp(h=14), _recent(d, FILTER_W, 5, more=True)), sp(GAP), size(col(*results), w=RES_W), va='t'))


def _recent(d, w, n, more=False):
    """The last sales: the car, its estimate, its price."""
    recent = (d.get('auction') or {}).get('recent') or []
    narrow = w < 500
    lines = []
    for i, r in enumerate(recent[:n]):
        if narrow:
            price = eur(r.get('price'))          # (the name in what the price leaves)
            name, nsz = fit(r.get('name'), w - 44 - 12 - ingamekit.ems(price) * 15, 14, 12)
            lines.append(row(txt(name, nsz, 'semi', SOFT, fill=1), sp(12), txt(price, 15, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0]))
        else:
            name, nsz = fit(r.get('name'), w - 52 - 220, 16)
            lines.append(row(txt(name, nsz, 'semi', SOFT, fill=1), txt(_('est. %s') % eur(r.get('lo')), 14, 'bold', MUTED), sp(14),
                             txt(eur(r.get('price')), 17, 'bold', WHITE), pad=[0, 0 if i == 0 else 6, 0, 0], va='c'))
    return _panel(_head(_('recently sold'), link(tab_id(TAB, 'auf', 'sold'), _('ALL  ›'), sz=14) if more and recent else None),
                  *(lines or [empty(_('No sales yet.'))]), w=w, p=[22, 16, 22, 18] if narrow else None)


def _sold_page(d):
    """RECENTLY SOLD: every sale of late, and each model's prices over the last 90 days."""
    au = d.get('auction') or {}
    recent = au.get('recent') or []
    lines = [row(size(txt(_when(r.get('at'), '%d %b'), 14, 'bold', MUTED), w=80), txt((r.get('name') or '').upper(), 17, 'bold', WHITE, fill=1),
                 txt(_chassis(r), 14, 'bold', MUTED, sp=40), sp(20), size(txt(_('est. %s - %s') % (eur(r.get('lo')), eur(r.get('hi'))), 14, 'bold', MUTED, j=2), w=230),
                 size(txt(eur(r.get('price')), 18, 'bold', GOOD if (r.get('price') or 0) >= (r.get('hi') or 0) else WHITE, j=2), w=130),
                 va='c', pad=[0, 0 if i == 0 else 10, 0, 0]) for i, r in enumerate(recent)]
    left = _panel(_head(_('recent sales')), *(lines or [empty(_('No sales yet.'))]), w=LEFT_W)
    by = sorted((au.get('soldBy') or {}).items(), key=lambda kv: -((kv[1] or {}).get('last') or 0))
    rows = [row(txt(_model(d, car), 15, 'bold', SOFT, fill=1), txt(_('%d sold') % (s.get('n') or 0), 13, 'bold', MUTED), sp(12),
                size(txt(eur(s.get('avg')), 16, 'bold', WHITE, j=2), w=110), va='c', pad=[0, 0 if i == 0 else 4, 0, 0]) for i, (car, s) in enumerate(by)]
    lows = [row(sp(fill=1), txt('%s - %s' % (eur(s.get('lo')), eur(s.get('hi'))), 13, 'bold', MUTED), pad=[0, 0, 0, 6]) for car, s in by]
    both = []
    for a, b in zip(rows, lows):
        both += [a, b]
    right = _panel(_head(_('by model  ·  last 90 days'), kicker(_('average'))), *(both or [empty(_('No sales yet.'))]), w=RIGHT_W)
    return row(left, sp(GAP), right, va='t')


def _sell(d, m, mine_cars, rules):
    """SELL A CAR: a car of mine up for auction, or to the house now."""
    if not mine_cars:
        return _panel(_head(_('sell a car')), empty(_('You have no car to sell. Borrowed and loan cars can\'t be sold.')), w=LEFT_W)
    hours = m.get('lh', 48)
    res = m.get('lr', 'lo')
    car_id = m.get('lcar') if any(c['id'] == m.get('lcar') for c in mine_cars) else mine_cars[0]['id']
    c = next(c for c in mine_cars if c['id'] == car_id)
    est = c.get('estimate') or {}
    lines, room = [[]], LEFT_W - 52              # (my cars, as many a line as fit: one row of all ran out of the panel)
    for x in mine_cars:
        wide = ingamekit.ems(x['name'].upper()) * 14 * 1.1 + 32
        if lines[-1] and room < wide:
            lines.append([])
            room = LEFT_W - 52
        room -= wide
        lines[-1].append(btn(tab_id(TAB, 'lcar', x['id']), x['name'].upper(), bg=WHITE if x['id'] == car_id else '-', hov=PANEL2,
                             fg=BG if x['id'] == car_id else FG2, hfg=WHITE, sz=14, f='bold', sp=60, p=[12, 5, 12, 5], ol=LINE2, r=2,
                             pad=[0 if not lines[-1] else 6, 0, 0, 0]))
    picks = col(*[row(*line, pad=[0, 0 if i == 0 else 6, 0, 0]) for i, line in enumerate(lines)])
    reserve = 0 if res == 'none' else est.get('hi') if res == 'hi' else est.get('lo')
    return _panel(_head(_('sell a car')), picks,
                  row(size(ig_packs.card(ig_packs.of_car(c), 236), pad=[0, 0, 26, 0]), col(
                      col(kicker(_('estimate')), txt('%s - %s' % (eur(est.get('lo')), eur(est.get('hi'))), 30, 'bold', WHITE)),
                      row(col(kicker(_('duration')), tabs(tab_id(TAB, 'lh'), [(str(h), _('%d H') % h) for h in rules.get('hours') or [24, 48, 72]], str(hours))),
                          sp(30),
                          col(kicker(_('reserve')), tabs(tab_id(TAB, 'lr'), list(RESERVES), res)),
                          va='t', pad=[0, 14, 0, 0]),
                      row(primary(tab_id(TAB, 'list', car_id), _('START AUCTION  ·  RESERVE %s') % (eur(reserve) if reserve else _('NONE')), sz=16,
                                  p=[20, 8, 20, 8]), sp(12),
                          quiet(tab_id(TAB, 'sell', car_id), _('SELL NOW  ·  %s') % eur(c.get('house')), sz=15),
                          va='c', pad=[0, 22, 0, 0]),
                      txt(_('You can\'t drive it while it\'s up for auction. Up to %d auctions at a time.') % (rules.get('listings') or 3),
                          15, 'medium', MUTED, wrap=True, pad=[0, 18, 0, 0]), fill=1), va='t', pad=[0, 16, 0, 0]),
                  w=LEFT_W)


def _spec(label, value, fg=WHITE, i=1):
    return row(size(kicker(label), w=220), txt(value, 17, 'bold', fg, wrap=True, fill=1), va='c', pad=[0, 0 if i == 0 else 8, 0, 0])


def lot_page(ig, d, cr, m, x, now, watched):
    """A lot's own page: its big picture, every part's condition, the estimate and the repairs, its story, the bids (names
    hidden but mine), the BID box, WATCH, and what its model sold for of late."""
    back = row(link(tab_id(TAB, 'lot', ''), '‹  ' + _('AUCTION HOUSE')), pad=[0, 0, 0, 12])
    if not x:
        return col(back, _panel(txt(_('THIS AUCTION HAS ENDED'), 34, 'bold', WHITE),
                                txt(_('See what it sold for in RECENTLY SOLD.'), 17, 'medium', FG2, pad=[0, 6, 0, 12]),
                                row(quiet(tab_id(TAB, 'auf', 'sold'), _('RECENTLY SOLD  ›'), sz=15)), w=LEFT_W))
    me = d.get('me') or {}
    rules = (d.get('auction') or {}).get('rules') or {}
    detail = cr.lot_of(x['id']) or {}
    car = x.get('car')
    name = x.get('name') or _model(d, car)
    st = x.get('story') or {}
    top = _panel(row(_car_pic(car, 640, 360), sp(26),
                     col(size(_lot_chips(d, x), pad=[0, 0, 0, 12]),
                         txt(name.upper(), 36, 'bold', WHITE, wrap=True),
                         txt('  ·  '.join(s for s in (x.get('cls'), _chassis(x), ORIGIN.get(x.get('origin'), '')) if s), 15, 'bold', MUTED, sp=40, wrap=True,
                             pad=[0, 4, 0, 16]),
                         row(_stat(_('RATING'), '%d' % (x.get('rating') or 0), w=150), _stat(_('KM'), '{:,}'.format(int(x.get('km') or 0)), w=170),
                             _stat(_('RALLIES'), '%d' % (x.get('rounds') or 0), w=150), va='t'),
                         col(kicker(_('estimate'), pad=[0, 14, 0, 0]), txt('%s - %s' % (eur(x.get('lo')), eur(x.get('hi'))), 26, 'bold', SOFT)),
                         fill=1), va='t'), w=LEFT_W)
    cond = _panel(_head(_('condition, part by part'), txt(_('REPAIRS TO AS NEW: %s') % eur(x.get('bill')) if x.get('bill') else _('NO REPAIRS NEEDED'),
                                                         15, 'bold', SLOW if x.get('bill') else GOOD, sp=60)),
                  _parts_all(x.get('condition')),
                  txt(_('Repairs are on you once it\'s yours, in the garage or at the Service Park.'), 14, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                  w=LEFT_W, pad=[0, 14, 0, 0])
    champs = ', '.join(_champ(d, k).get('name') or k for k in x.get('champs') or [])
    story = [_spec(_('seller'), _origin(x), i=0),
             _spec(_('built'), _chassis(x) or '-'),
             _spec(_('its rallies'), _story(x) if (x.get('rounds') or st.get('wins') or st.get('podiums')) else _('Never raced')),
             _spec(_('races in'), champs or _('Not eligible for your championship: collection only'), WHITE if champs else MUTED)]
    about = _panel(_head(_('history')), *story, w=LEFT_W, pad=[0, 14, 0, 0])
    bids = detail.get('bids')
    if bids is None:
        hist = [empty(_('Loading the bids…'))]
    elif not bids:
        hist = [empty(_('No bids yet. The opening bid is %s.') % eur(x.get('start')))]
    else:
        hist = [row(size(txt(eur(b.get('amount')), 18, 'bold', GOOD if b.get('me') else WHITE), w=160),
                    txt(_('YOU') if b.get('me') else (b.get('who') or '?'), 16, 'bold', GOOD if b.get('me') else SOFT, sp=40, fill=1),
                    txt(_when(b.get('at'), '%a %d %b %H:%M'), 14, 'bold', MUTED), va='c', pad=[0, 0 if i == 0 else 8, 0, 0]) for i, b in enumerate(bids[:12])]
        if len(bids) > 12:
            hist.append(txt(_('and %d earlier bids') % (len(bids) - 12), 14, 'semi', MUTED, pad=[0, 8, 0, 0]))
    history = _panel(_head(_('bids'), txt(_n(x.get('bids') or 0, _('%d BID'), _('%d BIDS')), 15, 'bold', FG2, sp=60)), *hist,
                     txt(_('Other drivers\' names are hidden.'), 13, 'medium', MUTED, pad=[0, 10, 0, 0]) if bids else None, w=LEFT_W, pad=[0, 14, 0, 0])
    # the right: the BID box, then what its model sold for
    free = (me.get('money') or 0) - (me.get('held') or 0)
    if x.get('mine'):
        res = _('Your reserve: %s.') % eur(x['reserve']) if x.get('reserve') else _('No reserve.')
    else:
        res = _('The reserve is met.') if x.get('reserveMet') else _('The reserve is not met yet.') if x.get('top') else ''
    left_ms = (x.get('closes') or 0) - now
    buy = _panel(kicker(_('top bid') if x.get('top') else _('opening bid')),
                 txt(eur(x.get('top') or x.get('start')), 52, 'bold', GOOD if x.get('leading') else WHITE),
                 txt(_n(x.get('bids') or 0, _('%d bid'), _('%d bids')) + ('  ·  ' + res if res else ''), 15, 'bold', FG2, wrap=True),
                 kicker(_('ends in'), pad=[0, 16, 0, 0]),
                 txt(_left(left_ms), 34, 'bold', BAD if left_ms < 3600000 else WHITE),
                 txt(_when(x.get('closes'), '%a %d %b %H:%M'), 14, 'bold', MUTED, sp=40),
                 row(_lot_act(x, 16), pad=[0, 18, 0, 0]),
                 txt(_('Free to bid: %s.') % eur(max(0, free)), 15, 'semi', SOFT if free > 0 else BAD, pad=[0, 12, 0, 0]) if not x.get('mine') else None,
                 row(_watch(car, car in watched, 15), sp(12), txt(_('We\'ll tell you about new bids, when it ends and when new '
                                                                    'ones turn up.'), 13, 'medium', MUTED, wrap=True, fill=1),
                     va='c', pad=[0, 16, 0, 0]),
                 txt(_('A bid in the last %d minutes adds extra time.') % ((rules.get('snipeMs') or 300000) // 60000), 13, 'medium', MUTED, wrap=True,
                     pad=[0, 12, 0, 0]),
                 w=RIGHT_W, bg=PANEL2)
    by = ((d.get('auction') or {}).get('soldBy') or {}).get(car) or {}
    sold = detail.get('sold')
    lines = []
    if by.get('n'):
        lines.append(row(_stat(_('AVERAGE'), eur(by.get('avg')), w=200), _stat(_('LOWEST'), eur(by.get('lo')), SOFT, w=190),
                         _stat(_('HIGHEST'), eur(by.get('hi')), SOFT, w=190), va='t'))
        lines.append(txt(_('%d sold in the last 90 days.') % by['n'], 14, 'semi', MUTED, pad=[0, 6, 0, 10]))
    if sold:
        lines += [row(size(txt(_when(s.get('at'), '%d %b'), 14, 'bold', MUTED), w=80), txt(_('%s km') % '{:,}'.format(int(s.get('km') or 0)), 14, 'bold', FG2, fill=1),
                      txt(eur(s.get('price')), 17, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0]) for i, s in enumerate(sold[:8])]
    elif sold is None and not by.get('n'):
        lines.append(empty(_('Loading…')))
    if not lines:
        lines.append(empty(_('No recent sales.')))
    past = _panel(_head(_('recently sold: %s') % name), *lines, w=RIGHT_W, pad=[0, 14, 0, 0])
    return col(back, row(col(top, cond, about, history), sp(GAP), col(buy, past), va='t'))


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


def _begins(d, wk, ws):
    """From when a week is the current one: its Tuesday, but the first of all from the career's opening (Friday 1 January
    2027, 01:00 UTC). Its date on the page stays its Tuesday, the day its rally starts."""
    o = (d.get('season') or {}).get('opens')
    return o if wk == 1 and o and o < ws else ws


def _week_strip(d, w, h=26, gap=3):
    """The 13 weeks as squares: a rally red (grey once over), the Finale yellow, a side week dark, the off-season open;
    this week outlined."""
    now = time.time() * 1000
    weeks = _weeks(d)
    cw = max(4, (w - gap * (len(weeks) - 1)) // max(1, len(weeks)))
    cells = []
    for i, (wk, kind, ws) in enumerate(weeks):
        past = ws + WEEK_MS <= now
        cur = _begins(d, wk, ws) <= now < ws + WEEK_MS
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
        out.append((c['opens'], _('OPEN') if open_ else _('WEEK %d') % max(1, 1 + (c['opens'] - (s.get('starts') or 0)) // WEEK_MS),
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
    head = row(*[size(col(txt('W%d' % wk, 13, 'bold', WHITE if _begins(d, wk, ws) <= now < ws + WEEK_MS else MUTED, sp=100),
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
                           12, 'bold', fg, sp=100), txt((r.get('rally') or '').upper(), max(12, min(22, int((span * cw - 22) * 1.5 / max(1, len(r.get('rally') or ''))))), 'bold', fg))
            bw, pad = span * cw + (span - 1) * gap, [0 if not bars else gap, 0, 0, 0]
            pic = picture(rally_photo(d, r.get('rally'), 2), bw, 118)
            # (its picture over its name in its colour)
            bars.append(size(col(size(img(pic, bw, 118) if pic else box(None, bg=PANEL2), w=bw, h=118), size(box(face, bg=bg, p=[10, 8, 10, 8]), w=bw, h=62)),
                             w=bw, h=180, pad=pad))
        else:
            x = sides.get(wk)
            words = (SIDE_LABEL.get(x.get('kind')) if x else _('OFF-SEASON') if kind == 'off' else '')
            bars.append(size(box(col(txt(_('SIDE') if x else _('WEEK 13') if kind == 'off' else '', 11, 'bold', MUTED, sp=100),
                                     txt(words, 13, 'bold', WHITE, wrap=True)),
                                 bg=PANEL2 if x else BLACK, ol=LINE2, p=[8, 8, 8, 8]), w=cw, h=180, pad=[0 if not bars else gap, 0, 0, 0]))
        i += span
    fr = None
    if warriors:
        fi = next((k for k, (wk, _k2, _ws) in enumerate(weeks) if wk == warriors.get('week')), None)
        if fi is not None:
            fr = row(size(sp(), w=fi * (cw + gap)), size(box(col(txt(_('WEEKEND'), 11, 'bold', GOOD, sp=100),
                                                                  txt(_('FRI - SUN'), 13, 'bold', WHITE)), bg=BLACK, ol=GOOD, p=[8, 6, 8, 6]),
                                                          w=cw), pad=[0, gap, 0, 0])
    legend = txt(_('Rallies are live for two weeks, the Finale for one. The Finale pays double prize money and 1.5x points. Your best %d of %d count. Side events pay money, no points.') % (rules.get('best') or 4, rules.get('rallies') or 5), 14, 'semi', MUTED, wrap=True, pad=[0, 12, 0, 0])
    timeline = _panel(row(txt((s.get('name') or '').upper(), 44, 'bold', WHITE), sp(16),
                          kicker(_('13 weeks')), va='c', pad=[0, 0, 0, 12]),
                      head, row(*bars, va='t'), fr, legend, w=LEFT_W)
    items = _coming(d, now)[:8]
    rows_ = [row(size(txt(lab, 13, 'bold', GOOD if lab in (_('OPEN'), _('LIVE')) else MUTED, sp=100), w=110),
                 size(txt(name, 17, 'bold', WHITE, wrap=True), w=358), sp(12), size(txt(when, 15, 'semi', SOFT), w=280), sp(10),
                 size(txt(tail, 13, 'bold', MUTED, wrap=True, j=2), w=LEFT_W - 44 - 110 - 370 - 290), va='c', pad=[0, 0 if i == 0 else 10, 0, 0]) for i, (_at, lab, name, when, tail) in enumerate(items)]
    upcoming = _panel(_head(_('coming up  ·  your times')), *(rows_ or [empty(_('No further events this season.'))]), w=LEFT_W, pad=[0, 14, 0, 0])
    links = d.get('calendarLinks') or {}
    sync = _panel(kicker(_('add to your calendar'), fg=WHITE),
                  txt(_('Your rallies, side events and the Finale. It updates when you change tier.'), 16, 'semi', SOFT, wrap=True, pad=[0, 8, 0, 12]),
                  *[size(btn(tab_id(TAB, 'cal', k), label, bg=WHITE if k == 'google' else PANEL2, hov=LINE2, fg=BG if k == 'google' else WHITE,
                             hfg=WHITE, sz=16, f='bold', sp=80, p=[18, 12, 18, 12], ol=LINE2, cal='l'), pad=[0, 0 if i == 0 else 8, 0, 0])
                    for i, (k, label) in enumerate(CAL_LINKS) if links.get(k)],
                  txt(_('Google and Outlook can take a few hours to show a change. The downloaded file doesn\'t update.'), 14, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
                  w=RIGHT_W, bg=PANEL2)
    side_cards = _side_cards(ig, d, cr, now)
    return col(row(col(timeline, upcoming), sp(GAP), sync, va='t'),
               sp(h=16), side_cards)


# ---------------------------------------------------------------------- the press
def press(ig, d, cr, m):
    """The press: an interview's questions one at a time, sent at the end; each answer says what it does to the sponsor's pay
    at the next rally, and is a public quote (server src/careerpress.js)."""
    pr = cr.open_press()
    quotes = (d.get('press') or {}).get('quotes') or []
    likes = _panel(_head(_('your answers')),
                   *([box(col(txt('"%s"' % q['t'], 15, 'semi', SOFT, wrap=True), kicker(q.get('title') or '', pad=[0, 4, 0, 0])),
                          bg=BLACK, p=[12, 8, 12, 8], pad=[0, 0 if i == 0 else 8, 0, 0]) for i, q in enumerate(quotes[:3])]
                     or [txt(_('No answers yet.'), 14, 'semi', MUTED)]), w=RIGHT_W)
    if not pr:
        return row(_panel(txt(_('NO INTERVIEW NOW'), 40, 'bold', WHITE),
                          txt(_('You get an interview after each rally and before each season. Everyone can read your '
                                'answers. If you call out a rival, they get a message.'),
                              17, 'medium', FG2, wrap=True, pad=[0, 8, 0, 0]), w=LEFT_W), sp(GAP), likes, va='t')
    qs = pr.get('questions') or []
    store = m.setdefault('answers', {}).setdefault(str(pr['id']), [None] * len(qs))
    if len(store) != len(qs):
        store[:] = [None] * len(qs)
    k = min(m.get('pq', 0), len(qs) - 1) if qs else 0
    q = qs[k] if qs else {}
    # (plain, with a newspaper: over a photo the question couldn't be read; the user, 17 Dec 2026)
    icon = art('icon-press.png')
    top = _panel(row(img(icon, 126, 120) if icon else None, sp(26) if icon else None,
                     col(kicker('%s  ·  %s' % (pr.get('title') or '', _('question %d of %d') % (k + 1, len(qs)))),
                         txt(q.get('q') or '', 34, 'bold', WHITE, wrap=True, pad=[0, 8, 0, 0]),
                         txt(_('Your answers change what your sponsor pays next rally.'), 15, 'semi', FG2, pad=[0, 8, 0, 0]), fill=1), va='c'), w=LEFT_W, p=[26, 24, 26, 24])
    answers = []
    letters = 'ABCD'
    for i, a in enumerate(q.get('answers') or []):
        on = store[k] == i
        chips = []
        if a.get('rival'):
            chips.append(size(row(chip(_('CHALLENGES A RIVAL'), bg=BAD)), pad=[0, 0, 0, 4]))
        e = a.get('effect') or {}
        pct = e.get('pct') or 0
        if e.get('on') == 'sure':
            pays = [txt('+%d %%' % pct, 15, 'bold', GOOD)]
        elif e:
            pays = [txt((_('+%d %% if you beat %s') % (pct, e.get('name') or '')) if e.get('on') == 'beat' else _('+%d %% if you reach your target') % pct, 15, 'bold', GOOD),
                    txt(_('-%d %% if you don\'t') % pct, 15, 'bold', BAD, pad=[0, 2, 0, 0])]
        else:
            pays = []
        face = row(size(txt(letters[i], 36, 'bold', WHITE if on else MUTED), w=50),
                   txt('"%s"' % a.get('t', ''), 19, 'semi', WHITE, wrap=True, fill=1), sp(14),
                   size(col(*chips, *pays), w=330), va='c')
        answers.append(size(btn(tab_id(TAB, 'answer', '%d:%d' % (k, i)), c=face, bg=PANEL2 if on else PANEL, hov=PANEL2, ol=WHITE if on else LINE2,
                                olw=2 if on else 1, p=[18, 14, 18, 14], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    nocom = store[k] == -1
    answers.append(size(btn(tab_id(TAB, 'answer', '%d:-1' % k), c=row(size(txt('-', 30, 'bold', MUTED), w=50), txt(_('No comment.'), 17, 'semi', FG2, fill=1), va='c'),
                            bg=PANEL2 if nocom else PANEL, hov=PANEL2, ol=WHITE if nocom else LINE2, p=[18, 10, 18, 10], al='f'), w=LEFT_W, pad=[0, 10, 0, 0]))
    last = k == len(qs) - 1
    done = all(x is not None for x in store)
    nav = row(quiet(tab_id(TAB, 'pq', str(k - 1)), _('‹  BACK'), sz=15) if k else None, sp(fill=1),
              txt(_('Everyone can read your answers, on your driver page and in WATCH › INTERVIEWS.'), 14, 'medium', MUTED), sp(16),
              primary(tab_id(TAB, 'presssend', str(pr['id'])), _('SEND MY ANSWERS'), sz=17, p=[22, 9, 22, 9]) if last and done else
              primary(tab_id(TAB, 'pq', str(k + 1)), _('NEXT QUESTION  ›'), sz=17, p=[22, 9, 22, 9]) if store[k] is not None and not last else None,
              va='c', pad=[0, 14, 0, 0])
    return row(col(top, *answers, size(nav, w=LEFT_W)), sp(GAP), likes, va='t')


# ---------------------------------------------------------------------- DEALER
def _low_at(run):
    """'Only a few left' from this many (the server's watch alert's own: careerwatch.js lowAt)."""
    return max(2, -(-int(run or 0) // 10))


def _dl_price(c, sz=28, struck_sz=18):
    """Its price: what I pay (less the dealer cards in hand), the price before crossed out."""
    pay, price = c.get('pay', c.get('price') or 0), c.get('price') or 0
    return row(txt(eur(pay), sz, 'bold', WHITE), sp(12) if pay < price else None, _struck(eur(price), struck_sz) if pay < price else None,
               txt('  ' + _('card %s') % eur(pay - price, True), 15, 'bold', GOOD) if pay < price else None, va='c')


def _stock(c, w):
    """Its run: how many are left of it this season, a bar; ONLY N LEFT when few."""
    left, run = c.get('left', 0), c.get('run') or 1
    low = 0 < left <= _low_at(run)
    return col(size(_bar(left, w, 6, fg=WHITE if left > run // 4 else SLOW, of=run), pad=[0, 8, 0, 4]),
               txt(_('SOLD OUT THIS SEASON') if left <= 0 else _('ONLY %d LEFT THIS SEASON') % left if low else _('%d OF %d LEFT') % (left, run),
                   13, 'bold', MUTED if left <= 0 else SLOW if low else FG2, sp=60))


def _buy_btn(c, free, sz=15):
    pay = c.get('pay', c.get('price') or 0)
    if c.get('left', 0) <= 0:
        return box(txt(_('SOLD OUT'), sz, 'bold', MUTED, sp=80), ol=LINE2, p=[16, 7, 16, 7])
    if pay > free:
        return box(txt(_('%s SHORT') % eur(pay - free), sz, 'bold', MUTED, sp=60), ol=LINE2, p=[16, 7, 16, 7])
    return primary(tab_id(TAB, 'buy', c['car']), _('BUY  ·  %s') % eur(pay), sz=sz, p=[16, 7, 16, 7])


def _cmp_btn(c, cmp, sz=14):
    on = c['car'] in cmp
    return link(tab_id(TAB, 'cmp', c['car']), _('COMPARING') if on else _('+ COMPARE'), sz=sz, f='bold', fg=WHITE if on else FG2)


def _product(d, c, w, free, watched, cmp):
    """A car in the DEALER's grid: its picture (a click: its page), tier and class, its name, its price, how many are left,
    BUY and WATCH."""
    me = d.get('me') or {}
    fits = me.get('champ') in (c.get('champs') or [])
    hist = bool(c.get('offWeek'))                # (drawn for one of my off weeks: to borrow)
    colour = TIER_C.get(c.get('tier'), ACC)
    ph = w * 9 // 16 - 20
    face = stack(_car_pic(c['car'], w - 4, ph), dict(txt('%d' % c['rating'], 40, 'bold', WHITE, sh=True), al='r', va='t', pad=[0, 4, 16, 0]) if c.get('rating') else None,
                 dict(chip(_('YOUR CLASS'), fg=BG, bg=GOOD), al='l', va='b', pad=[12, 0, 0, 10]) if fits else None)
    pic = size(btn(tab_id(TAB, 'dcar', c['car']), c=size(face, w=w - 4, h=ph), bg='-', hov=LINE2, p=[2, 2, 2, 2], r=2), w=w, h=ph + 4)
    name, nsz = fit(c['name'].upper(), w - 40, 24)
    body = box(col(row(kicker((c.get('tier') or '') + '  ·  ' + (c.get('cls') or ''), fg=colour), sp(fill=1), kicker(c.get('make') or ''), va='c'),
                   link(tab_id(TAB, 'dcar', c['car']), name, sz=nsz, f='bold', fg=WHITE, hfg=ACC_TEXT, pad=[0, 4, 0, 4]),
                   _dl_price(c),
                   _stock(c, w - 36),
                   row(_buy_btn(c, free), sp(8), _watch(c['car'], c['car'] in watched), sp(fill=1), va='c', pad=[0, 12, 0, 0]),
                   row(quiet(tab_id(TAB, 'borrow', c['car']), _('BORROW  ·  %s') % eur(c.get('rent')), sz=14) if hist else
                       None if fits else kicker(_('for your collection')), sp(fill=1), _cmp_btn(c, cmp), va='c', pad=[0, 10, 0, 0])),
               bg=PANEL, ol=LINE2, p=[18, 12, 18, 16])
    return size(col(pic, body), w=w)


DL_KEYS = {'tier': lambda c: c.get('tier') or '', 'cls': lambda c: c.get('cls') or '', 'make': lambda c: c.get('make') or '',
           'price': lambda c: _price_key(c.get('pay', c.get('price') or 0))}


def _compare(d, cmp, w, free):
    """Up to three cars side by side: price, rating, class, tier, how many left."""
    cars = [c for k in cmp for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == k]
    if not cars:
        return None
    lw = 170
    cw = (w - 44 - lw) // CMP_MAX
    pays = [c.get('pay', c.get('price') or 0) for c in cars]
    best_pay, best_rating = min(pays), max(c.get('rating') or 0 for c in cars)

    def line(label, cells, i):
        return row(size(kicker(label), w=lw), *[size(x, w=cw) for x in cells], va='c', pad=[0, 0 if i == 0 else 10, 0, 0])
    heads = [col(size(btn(tab_id(TAB, 'dcar', c['car']), c=_car_pic(c['car'], min(cw - 24, 320), min(cw - 24, 320) * 9 // 16, brand=False), bg='-', hov=LINE2, p=[2, 2, 2, 2]), w=min(cw - 20, 324)),
                 txt(c['name'].upper(), 16, 'bold', WHITE, wrap=True, pad=[0, 6, 20, 0])) for c in cars]
    rows = [row(size(sp(), w=lw), *[size(x, w=cw) for x in heads], va='t', pad=[0, 0, 0, 12]),
            line(_('price'), [txt(eur(p), 20, 'bold', GOOD if p == best_pay and len(cars) > 1 else WHITE) for p in pays], 0),
            line(_('rating'), [txt('%d' % (c.get('rating') or 0), 20, 'bold', GOOD if c.get('rating') == best_rating and len(cars) > 1 else WHITE) for c in cars], 1),
            line(_('class'), [txt(c.get('cls') or '-', 17, 'bold', SOFT) for c in cars], 2),
            line(_('tier'), [txt(_tier_name(d, c.get('tier')), 15, 'bold', TIER_C.get(c.get('tier'), WHITE), sp=60) for c in cars], 3),
            line(_('make'), [txt(c.get('make') or '-', 17, 'bold', SOFT) for c in cars], 4),
            line(_('left'), [txt(_('%d OF %d') % (c.get('left', 0), c.get('run') or 0), 16, 'bold', SLOW if 0 < c.get('left', 0) <= _low_at(c.get('run')) else SOFT) for c in cars], 5),
            line('', [row(_buy_btn(c, free, 14), sp(8), link(tab_id(TAB, 'cmp', c['car']), _('REMOVE'), sz=14), va='c') for c in cars], 6)]
    return _panel(_head(_('compare'), row(txt(_('%d OF %d') % (len(cars), CMP_MAX), 14, 'bold', MUTED, sp=60), sp(16),
                                          link(tab_id(TAB, 'cmp', ''), _('CLEAR'), sz=14), va='c')), *rows, w=w, pad=[0, 0, 0, 14])


def dealer(ig, d, cr, m):
    """DEALER: its new cars (the batch on sale: in the off-season, the next season's), each model's numbered run and how many
    are left; every tier's (my championship's cars first, then the historic ones drawn for my off weeks, to buy or to borrow; the rest for
    a collection, bought but never raced: the user, 14 Dec 2026). Filters on the left, a sort bar, the cars as a grid; a car
    opens its own page; up to three compared side by side."""
    me = d.get('me') or {}
    dl = d.get('dealer') or {}
    new = dl.get('new') or []
    watched = cr.watching()
    free = me.get('spendable') or 0
    cmp = [k for k in m.get('cmp') or [] if any(c['car'] == k for c in new)]
    if m.get('dcar'):
        c = next((x for x in new if x['car'] == m['dcar']), None)
        if c:
            return car_page(ig, d, cr, m, c, watched, free, cmp)
        m['dcar'] = None
    df = m.setdefault('df', {})
    keys = dict(DL_KEYS, watched=lambda c: '1' if c['car'] in watched else '', fits=lambda c: '1' if me.get('champ') in (c.get('champs') or []) else '')
    shown, counts = _facets(new, keys, df)
    sort = m.get('ds') if m.get('ds') in dict(DL_SORTS) else 'mine'
    pay = lambda c: c.get('pay', c.get('price') or 0)     # noqa: E731
    order = {'mine': lambda c: (me.get('champ') not in (c.get('champs') or []), not c.get('offWeek'), c.get('price') or 0),
             'lo': pay, 'hi': lambda c: -pay(c), 'rating': lambda c: (-(c.get('rating') or 0), pay(c))}[sort]
    shown = sorted(shown, key=order)
    present = sorted({c.get('tier') for c in new if c.get('tier')}, key=lambda t: TIER_ORDER.index(t) if t in TIER_ORDER else 9)
    groups = [('watched', _('watching'), [('1', _('MODELS YOU WATCH'))]),
              ('fits', _('your championship'), [('1', _('RACES IN IT'))]),
              ('tier', _('tier'), [(t, _tier_name(d, t)) for t in present]),
              ('cls', _('class'), [(c, c.upper()) for c in sorted({c.get('cls') for c in new if c.get('cls')})]),
              ('make', _('make'), [(c, c.upper()) for c in sorted({c.get('make') for c in new if c.get('make')})]),
              ('price', _('price'), [(str(lo), _price_label(str(lo))) for lo, _hi in PRICES])]
    head = _panel(row(col(txt(_('NEW CARS'), 38, 'bold', WHITE),
                          txt((dl.get('batch') or '').upper(),
                              15, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0])),
                      sp(fill=1),
                      txt(_n(len(watched), _('%d CAR WATCHED'), _('%d CARS WATCHED')), 14, 'bold', WATCH_C, sp=60) if watched else None, sp(30),
                      _stat(_('FREE TO SPEND'), eur(free), WHITE, w=250), va='c'),
                  w=PAGE_W, pad=[0, 0, 0, 14])
    n = 3
    cw = (RES_W - (n - 1) * GAP) // n
    cards = [_product(d, c, cw, free, watched, cmp) for c in shown]
    grid = [row(*[size(x, pad=[0 if j == 0 else GAP, 0, 0, 0]) for j, x in enumerate(cards[i:i + n])], va='t', pad=[0, 0 if i == 0 else GAP, 0, 0])
            for i in range(0, len(cards), n)]
    results = [_sort_bar('ds', DL_SORTS, sort, _n(len(shown), _('%d car'), _('%d cars'))), _compare(d, cmp, RES_W, free)]
    results += grid or [_panel(empty(_('No cars match these filters.') if any(df.values()) else _('No new cars at the dealer now.')), w=RES_W)]
    return col(head, row(_filter_col('df', groups, df, counts), sp(GAP), size(col(*results), w=RES_W), va='t'))


def car_page(ig, d, cr, m, c, watched, free, cmp):
    """A car's own page at the DEALER: its big picture, what it is (class, tier, rating, make, the championships it races
    in, the off week it was drawn for, its price to borrow), the BUY box, WATCH, COMPARE, and the others of its class."""
    me = d.get('me') or {}
    fits = me.get('champ') in (c.get('champs') or [])
    hist = bool(c.get('offWeek'))                # (drawn for one of my off weeks: to borrow)
    colour = TIER_C.get(c.get('tier'), ACC)
    back = row(link(tab_id(TAB, 'dcar', ''), '‹  ' + _('DEALER')), pad=[0, 0, 0, 12])
    chips = row(chip((c.get('tier') or '').upper(), fg=BG, bg=colour), sp(8), chip(c.get('cls') or '', bg=PANEL2), sp(8),
                chip(_('YOUR CLASS'), fg=BG, bg=GOOD) if fits else chip(_('OFF WEEKS'), fg=BG, bg=GOOD) if hist else chip(_('FOR YOUR COLLECTION'), bg=PANEL2), va='c')
    top = _panel(row(_car_pic(c['car'], 640, 360), sp(26),
                     col(chips, txt(c['name'].upper(), 40, 'bold', WHITE, wrap=True, pad=[0, 12, 0, 2]),
                         kicker(c.get('make') or ''),
                         row(_stat(_('RATING'), '%d' % (c.get('rating') or 0), w=170), _stat(_('BUILT THIS SEASON'), '%d' % (c.get('run') or 0), w=260),
                             va='t', pad=[0, 18, 0, 0]), fill=1), va='t'), w=LEFT_W)
    champs = ', '.join(_champ(d, k).get('name') or k for k in c.get('champs') or [])
    specs = [_spec(_('class'), c.get('cls') or '-', i=0), _spec(_('tier'), _tier_name(d, c.get('tier')), colour), _spec(_('rating'), '%d' % (c.get('rating') or 0)),
             _spec(_('make'), c.get('make') or '-'),
             _spec(_('races in'), champs or _('No championship'), WHITE if champs else MUTED),
             _spec(_('your championship'), _('Yes: you can race it') if fits else _('No: for your collection'), GOOD if fits else MUTED)]
    ow = c.get('offWeek')
    if ow:
        specs.append(_spec(_('off weeks'), _('%s, from %s') % (ow.get('title') or '', _when(ow.get('opens'), '%d %b')), GOOD))
        specs.append(_spec(_('to borrow'), _('%s an event') % eur(c.get('rent'))))
    elif c.get('historic'):
        specs.append(_spec(_('off weeks'), _('Not picked for your off weeks now'), MUTED))
    about = _panel(_head(_('about this car')), *specs, w=LEFT_W, pad=[0, 14, 0, 0])
    new = (d.get('dealer') or {}).get('new') or []
    same = [x for x in new if x['car'] != c['car'] and x.get('cls') == c.get('cls')]
    label = _('others in this class')
    if not same:
        same, label = [x for x in new if x['car'] != c['car'] and x.get('tier') == c.get('tier')], _('others in this tier')
    tw = (LEFT_W - 44 - 3 * 14) // 4
    tiles = [size(btn(tab_id(TAB, 'dcar', x['car']), c=col(_car_pic(x['car'], tw - 4, (tw - 4) * 9 // 16, brand=False),
                                                           txt(x['name'].upper(), 15, 'bold', WHITE, wrap=True, pad=[8, 6, 8, 0]),
                                                           txt(eur(x.get('pay', x.get('price'))), 16, 'bold', SOFT, pad=[8, 2, 8, 8])),
                      bg=PANEL2, hov=LINE2, p=[2, 2, 2, 2], r=2, al='f'), w=tw, pad=[0 if i == 0 else 14, 0, 0, 0]) for i, x in enumerate(same[:4])]
    others = _panel(_head(label), row(*tiles, va='t'), w=LEFT_W, pad=[0, 14, 0, 0]) if tiles else None
    left, run = c.get('left', 0), c.get('run') or 0
    buy = _panel(kicker(_('price')), _dl_price(c, 48, 24),
                 _stock(c, RIGHT_W - 44),
                 txt(_('Yours would be number %d of %d (%s).') % (run - left + 1, run, c.get('batch') or '') if left > 0 and run else '', 14, 'semi', MUTED,
                     pad=[0, 6, 0, 0]),
                 row(_buy_btn(c, free, 17), sp(10), quiet(tab_id(TAB, 'borrow', c['car']), _('BORROW  ·  %s') % eur(c.get('rent')), sz=15) if hist else None,
                     va='c', pad=[0, 18, 0, 0]),
                 txt(_('You can\'t race it in your championship.'), 15, 'semi', SLOW, wrap=True, pad=[0, 10, 0, 0]) if not fits and not hist else None,
                 row(_watch(c['car'], c['car'] in watched, 15), sp(12), txt(_('We\'ll tell you about dealer stock and auctions of this '
                                                                              'model.'),
                                                                          13, 'medium', MUTED, wrap=True, fill=1), va='c', pad=[0, 16, 0, 0]),
                 row(_cmp_btn(c, cmp, 15), pad=[0, 12, 0, 0]),
                 txt(_('Free to spend: %s.') % eur(free), 15, 'semi', SOFT, pad=[0, 12, 0, 0]),
                 w=RIGHT_W, bg=PANEL2)
    return col(back, row(col(top, about, others), sp(GAP), col(buy), va='t'), sp(h=14), _compare(d, cmp, PAGE_W, free))


def packs(ig, d, cr, m):
    """PACKS (the DEALER's till 22 Dec 2026, a tab of its own now): ig_packs.store."""
    return ig_packs.store(d, m, _tier(d), _panel, _head, getattr(ig, 'moves', False))


# ---------------------------------------------------------------------- clicks
def bill(car):
    """'  ·  €450': what returning a borrowed car costs, on its button ('' for one without damage)."""
    q = car.get('repair') or {}
    pay = q.get('pay', q.get('total')) or 0
    return '  ·  %s' % eur(pay) if pay else ''


def bid_word(after, lot_id, amount):
    """What a bid of mine says once it is in (`after`: the career after it): it leads; or it leads under the seller's
    reserve, and the car isn't sold for that (a bidder who led to the end asked where the car was: Discord, 2 Jan 2027)."""
    lot = next((x for x in ((after or {}).get('auction') or {}).get('lots') or [] if x.get('id') == lot_id), None)
    if lot and lot.get('reserveMet') is False:
        return _('Done: you lead at %s, but the seller\'s reserve isn\'t met yet. The car isn\'t sold for less.') % eur(amount)
    return _('Done: you lead at %s.') % eur(amount)


def click(ig, action, arg):
    """CAREER's actions (ig_career.click sends them here). -> True when it was one of them."""
    cr = _cr(ig)
    if cr is None:
        return False
    m = ig.mem(TAB)
    d = cr.data or {}
    if action == 'buy':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('BUY'), [_('%s, new: %s.') % (car['name'], eur(car.get('pay', car['price']))),
                              _('Number %d (%s), %d built.') % (car.get('run', 0) - car.get('left', 0) + 1, car.get('batch') or '', car.get('run', 0))
                              if car.get('run') else '',
                              '' if (d.get('me') or {}).get('champ') in (car.get('champs') or []) else
                              _('You can\'t race it in your championship.')],
                   _('BUY'), lambda: cr.act('car/buy', {'car': arg}, _('Done: the %s is yours.') % car['name']))
    elif action == 'borrow':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            cr.act('car/borrow', {'car': arg}, _('Done: the %s is in your garage.') % car['name'])
    elif action == 'loan':
        cr.act('car/loan', {}, _('Done: the loan car is in your garage.'))
    elif action == 'sign':                       # (one of the season's three sponsor offers)
        o = next((x for x in (d.get('sponsor') or {}).get('offers') or [] if x.get('key') == arg), None)
        if o:
            pay = o.get('pay') or {}
            ig.ask(_('SIGN'), [_('%s, for the whole season?') % o['name'],
                               _('Your target now: P%d or better. You get %s for hitting it, %s for beating your rival and %s for every finish.') % (
                                   o.get('target') or 1, eur(pay.get('target')), eur(pay.get('rival')), eur(pay.get('finish')))],
                   _('SIGN'), lambda: cr.act('sign', {'key': arg}, _('Done: %s is your sponsor.') % o['name']))
    elif action == 'fix':                        # (one part: '<car id>:<part>')
        cid, _sep, part = str(arg or '').partition(':')
        c = cr.car(int(cid)) if cid.isdigit() else None
        line = next((x for x in ((c or {}).get('repair') or {}).get('lines') or [] if x['part'] == part), None)
        if line:
            cr.act('car/repair', {'id': c['id'], 'parts': [part]}, _('Done: %s repaired.') % part_name(part))
    elif action in ('bid', 'bidlo'):
        lot = next((x for x in (d.get('auction') or {}).get('lots') or [] if str(x['id']) == str(arg)), None)
        if lot:
            amount = max(lot.get('next') or 0, lot.get('lo') or 0) if action == 'bidlo' else lot.get('next')
            ig.ask(_('BID'), [_('%s for the %s (%s)?') % (eur(amount), lot['name'], _chassis(lot)),
                              _('Estimate %s to %s. Repairs: %s.') % (eur(lot.get('lo')), eur(lot.get('hi')), eur(lot.get('bill') or 0)),
                              _('Your money is locked until someone bids more.')],
                   _('BID'), lambda: cr.act('auction/bid', {'id': lot['id'], 'amount': amount}, lambda after: bid_word(after, lot['id'], amount)))
    elif action == 'withdraw':
        ig.ask(_('WITHDRAW'), [_('Take this car out of the auction?')], _('WITHDRAW'),
               lambda: cr.act('auction/withdraw', {'id': int(arg)}, _('Done: back in your garage.')), safe=True)
    elif action == 'list':
        c = cr.car(int(arg)) if str(arg or '').isdigit() else None
        if c:
            hours = int(m.get('lh', 48))
            res = m.get('lr', 'lo')
            est = c.get('estimate') or {}
            reserve = 0 if res == 'none' else est.get('hi') if res == 'hi' else est.get('lo')
            ig.ask(_('START AUCTION'), [_('%s, %d hours. Estimate %s to %s.') % (c['name'], hours, eur(est.get('lo')), eur(est.get('hi'))),
                                    _('Reserve: %s. The house keeps %d %%. You can\'t drive it while it\'s up for auction.') % (
                                        eur(reserve) if reserve else _('none'), round(((d.get('auction') or {}).get('rules') or {}).get('commission', 0.05) * 100))],
                   _('START AUCTION'), lambda: cr.act('auction/list', {'id': c['id'], 'hours': hours, 'reserve': reserve}, _('Done: the auction has started.'), lambda: m.update(auf='mine')),
                   safe=True)
    elif action in ('select', 'repair', 'sell', 'return', 'auctionit'):
        c = cr.car(int(arg)) if str(arg or '').isdigit() else None
        if not c:
            return True
        if action == 'select':
            cr.act('car/select', {'id': c['id']}, _('Done: you race the %s.') % c['name'])
        elif action == 'repair':
            cr.act('car/repair', {'id': c['id']}, _('Done: %s repaired.') % c['name'])
        elif action == 'sell':
            ig.ask(_('SELL NOW'), [_('Sell the %s to the auction house for %s?') % (c['name'], eur(c.get('house'))),
                                            _('Its auction estimate is %s to %s.') % (eur((c.get('estimate') or {}).get('lo')),
                                                                                           eur((c.get('estimate') or {}).get('hi')))],
                   _('SELL'), lambda: cr.act('car/sell', {'id': c['id']}, _('Done: sold.')), safe=True)
        elif action == 'return':
            cr.act('car/return', {'id': c['id']}, _('Done: returned.'))
        else:
            m['sub'], m['auf'], m['lcar'], m['lot'] = 'auctions', 'sell', c['id'], None
    elif action == 'mylots':
        m['sub'], m['auf'], m['lot'] = 'auctions', 'mine', None
    elif action == 'shop':                       # (the DEALER's counters of before: the tabs now)
        m['sub'] = 'packs' if arg == 'packs' else 'dealer'
    elif action == 'watch':                      # (a car model: its lots and the dealer's run; server careerwatch.js)
        on = arg not in cr.watching()
        w = d.get('watch') or {}
        name = _model(d, arg)
        if on and len(cr.watching()) >= (w.get('max') or 30):
            cr.msg, cr.ok = _('You can watch up to %d cars. Stop watching one first.') % (w.get('max') or 30), False
        elif arg:
            cr.act('watch', {'car': arg, 'on': on}, _('Watching the %s. We\'ll message you when something happens.') % name if on else
                   _('Done: you no longer watch the %s.') % name)
    elif action == 'lot':                        # (a lot's own page; '': back to the list)
        m['lot'] = int(arg) if str(arg).isdigit() else None
        if m['lot'] is not None:
            cr.lot_of(m['lot'])
    elif action == 'dcar':                       # (a car's own page at the DEALER; '': back to the grid)
        m['dcar'] = arg or None
    elif action == 'cmp':                        # (COMPARE: up to three cars; '': none)
        cmp = [k for k in m.get('cmp') or [] if k != arg]
        if arg and arg not in (m.get('cmp') or []):
            cmp = (cmp + [arg])[-CMP_MAX:]
        m['cmp'] = cmp if arg else []
    elif action in ('af', 'df'):                 # (a filter of the AUCTION HOUSE's / the DEALER's: on, off, all off)
        _set_filter(m, action, arg)
    elif action == 'aus':
        m['aus'] = arg if arg in dict(AU_SORTS) else 'end'
    elif action == 'ds':
        m['ds'] = arg if arg in dict(DL_SORTS) else 'mine'
    elif action == 'pack':                       # (a pack of the DEALER's: asked, paid, its cards face down on the table)
        p = next((x for x in (d.get('store') or {}).get('packs') or [] if x['key'] == arg), None)
        if p:
            def table():
                ig_packs.opened(ig, m, ((cr.data or {}).get('store') or {}).get('last'))
            ig.ask(_('OPEN A PACK'), [_('A %s pack for %s?') % (p['name'].lower(), eur(p['price']))],
                   _('OPEN IT'), lambda: cr.act('pack', {'pack': arg}, '', table))
    elif action in ('tear', 'turn', 'skipwalk', 'packsound', 'packdone'):
        ig_packs.click(ig, m, d.get('store') or {}, action, arg)
        cr.msg = ''
    elif action == 'gcar':
        m['gcar'] = arg
    elif action == 'stchamp':
        m['stchamp'], m['stgrp'], m['stpage'] = arg, None, 1
    elif action == 'stgrp':
        m['stgrp'], m['stpage'] = int(arg) if str(arg).isdigit() else None, 1
    elif action == 'stpage':
        m['stpage'] = int(arg) if str(arg).isdigit() else 1
    elif action == 'stwho':
        if arg == 'me':                          # (my championship and group, turned to the page I'm on)
            m['stchamp'], m['stgrp'], m['stwho'], m['stpage'] = None, None, 'all', 'me'
        else:
            m['stwho'], m['stpage'] = 'team' if arg == 'team' else 'all', 1
    elif action == 'cal':                        # (the calendar in Google, Outlook, Apple's or a file: the browser)
        url = (d.get('calendarLinks') or {}).get(arg)
        if url:
            import webbrowser
            webbrowser.open(url)
            cr.msg, cr.ok = _('Opened in your browser. Please confirm it there.'), True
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
            cr.act('press', {'id': pr['id'], 'answers': store}, _('Done: answers sent.'))
    elif action == 'auf':
        m['auf'], m['lot'] = arg if arg in AU_VIEWS + ('tier', 'drivers', 'house') else 'all', None
        _auf(m, (d.get('me') or {}))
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
                   empty(_('CAREER opens soon. LICENCES are open now.')))
    if not d.get('started'):
        # (signed out: no career of theirs to show, how it all works)
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]), _say(cr),
                   _panel(txt(_('Sign in with Steam in the app to see your career.'), 20, 'bold', WHITE), w=PAGE_W, pad=[0, 0, 0, 14]), about(ig, d))
    m = ig.mem(TAB)
    if sub == 'packs' and m.get('pack'):            # (a pack on the table: nothing but it)
        table = ig_packs.opening(d.get('store') or {}, m, (d.get('me') or {}).get('spendable') or 0, ig.app.s.get('packSound', True), getattr(ig, 'moves', False))
        if table:
            return table
    if sub == 'garage':
        inner = garage(ig, d, cr, m)
    elif sub == 'about':                         # (its own banner: no strip over it)
        return col(tabs(tab_id(TAB, 'sub'), _counted(d, subs), sub, pad=[0, 0, 0, 14]), _say(cr), about(ig, d))
    elif sub == 'preseason':
        inner = preseason(ig, d, cr)
    elif sub in ('event', 'calendar'):
        inner = (next_event if sub == 'event' else calendar)(ig, d, cr)
    else:
        inner = {'auctions': auctions, 'press': press, 'dealer': dealer, 'packs': packs}.get(sub, standings)(ig, d, cr, m)
    on = {'press': 'event', 'calendar': 'event'}.get(sub, sub)
    back = row(link(tab_id(TAB, 'sub', on), '‹  ' + dict(subs)[on]), pad=[0, 0, 0, 12]) if on != sub else None
    inner = col(back, inner) if back else inner
    return col(hero(ig, d, _counted(d, subs), on, 'cars' if sub == 'dealer' else sub), _say(cr), inner)
