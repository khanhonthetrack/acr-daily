"""CAREER's own pages in the game (docs/career.md; server src/career.js): HQ (this week's round and DRIVE, where I
stand, the jobs, the news), CALENDAR (the season's 13 rounds, sanctioned events), STANDINGS (any of the ten
championships, the promotion and relegation places), GARAGE (my cars, each part's life, repairs, the crew, the
insurance, the dealer and the used lot), DEALS (sponsors and teams: contracts and offers), FINANCES (the money, the
season's in and out, the ledger). Before a career starts: the ladder, the money, and the two ways in (Modern, Historic).

The look is LICENCES' (ig_career.py): black and white, hard edges, big numbers, red for what matters. A banner across
the top: this week's rally's photo, the championship, the money, the reputation, the place. Money is euros, the
career's own (never ACR Daily's credits)."""
import time

from . import career as careerdata
from .career import condition_words, eur, part_name, worst
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, BAD, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn,
                        chip, col, empty, img, kicker, line_row, picture, primary, quiet, row, scroll, sheet, size, sp, stack,
                        tab_id, tabs, txt)

TAB = 'career'
BLACK = '000000'
HERO_H = 200
RALLY_PHOTO = {'Monte Carlo': 'monte-carlo', 'Greece': 'greece', 'Alsace': 'alsace', 'Wales': 'wales', 'Sweden': 'livigno'}
SOURCE = {'new': _('OWNED'), 'used': _('OWNED · USED'), 'rent': _('RENTED'), 'works': _('WORKS CAR')}
CREW_NAMES = {'privateer': _('PRIVATEER'), 'semipro': _('SEMI-PRO CREW'), 'works': _('WORKS CREW')}
CREW_WORDS = {'privateer': _('You and a friend with a toolbox. Full price at the Service Park and in the garage.'),
              'semipro': _('Mechanics who know the car: service time costs a quarter less, the garage 15 % less.'),
              'works': _('A full crew: service time at half price, the garage 30 % less.')}
OUTCOME = {'up': _('PROMOTED'), 'down': _('RELEGATED'), 'stay': _('STAYED'), 'waiting': _('PROMOTION WAITING')}
SIDE = {'modern': _('MODERN'), 'historic': _('HISTORIC')}


def _cr(ig):
    return getattr(ig.app, 'career', None)


def _hex(c, d=ACC):
    c = str(c or '').lstrip('#')
    return c if len(c) == 6 else d


def _when(ms, fmt='%a %d %b'):
    return time.strftime(fmt, time.localtime((ms or 0) / 1000)).upper()


def _panel(*c, w=None, p=None, bg=PANEL, **o):
    return size(box(col(*c), bg=bg, ol=LINE2, p=p or [22, 18, 22, 20]), w=w, **o)


def _stat(label, value, fg=WHITE, sub=None, w=None):
    return size(col(kicker(label), txt(value, 34, 'bold', fg, pad=[0, 2, 0, 0]),
                    txt(sub, 14, 'bold', MUTED, sp=60) if sub else None), w=w)


def _bar(v, w=180, h=8):
    v = max(0.0, min(100.0, float(v)))
    fg = GOOD if v >= 80 else SLOW if v >= 50 else BAD
    on = int(round(w * v / 100))
    return row(size(box(None, bg=fg), w=max(1, on), h=h), size(box(None, bg=LINE2), w=max(1, w - on), h=h))


def _parts(cond, w=220):
    """Each part's life as a bar (the parts not new; 'AS NEW' when none)."""
    rows = sorted((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95)
    if not rows:
        return txt(_('AS NEW'), 15, 'bold', GOOD, sp=80)
    return col(*[row(size(txt(part_name(k).upper(), 14, 'bold', FG2, sp=60), w=110), _bar(v, w),
                     txt(' %d %%' % round(v), 15, 'bold', WHITE), va='c', pad=[0, 0 if i == 0 else 6, 0, 0])
                 for i, (k, v) in enumerate(rows)])


def _say(cr):
    """The last action's word: red when the server said no."""
    if not cr.msg:
        return None
    return box(txt(cr.msg, 17, 'semi', WHITE, wrap=True), bg=ACC if cr.ok is False else PANEL2, p=[16, 8, 16, 8], pad=[0, 0, 0, 12])


# ---------------------------------------------------------------------- the banner
def hero(ig, d, subs, on):
    """This week's rally behind; CAREER · SEASON · WEEK, the championship, and the money, reputation and place."""
    me, s = d.get('me') or {}, d.get('season') or {}
    rd = d.get('round') or {}
    pic = picture(RALLY_PHOTO.get((rd.get('rally') or '').split(' · ')[0], 'remix'), PAGE_W, HERO_H, fade=False)
    back = img(pic, PAGE_W, HERO_H) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=HERO_H)
    veil = box(None, bg=BLACK, a=0.74)
    mine = next((r for r in d.get('standings') or [] if r.get('me')), None)
    place = ('P%d' % mine['pos']) if mine else '—'
    zone = (mine or {}).get('zone')
    money_fg = BAD if (me.get('money') or 0) < 0 else WHITE
    words = col(txt(_('CAREER  ·  %s  ·  WEEK %d OF %d') % ((s.get('name') or '').upper(), s.get('week') or 1, s.get('weeks') or 13),
                    15, 'bold', ACC_TEXT, sp=200),
                txt((me.get('champName') or '').upper(), 58, 'bold', WHITE, sh=True),
                txt('%s  ·  %s' % ((me.get('tierName') or '').upper(), SIDE.get(me.get('side'), '')), 18, 'bold', SOFT, sp=200, sh=True),
                pad=[34, 26, 0, 0])
    stats = row(_stat(_('MONEY'), eur(me.get('money')), money_fg, _('%s TO SPEND') % eur(me.get('spendable')), w=250),
                _stat(_('REPUTATION'), '%d' % (me.get('rep') or 0), WHITE, (me.get('repLevel') or '').upper(), w=200),
                _stat(_('CHAMPIONSHIP'), place, GOOD if zone == 'up' else BAD if zone == 'down' else WHITE,
                      _('PROMOTION PLACE') if zone == 'up' else _('RELEGATION PLACE') if zone == 'down' else
                      _('OF %d') % len(d.get('standings') or []), w=230),
                pad=[0, 34, 34, 0], va='t')
    top = size(stack(back, veil, row(words, sp(fill=1), stats, va='t')), w=PAGE_W, h=HERO_H)
    return col(top, tabs(tab_id(TAB, 'sub'), subs, on, pad=[0, 12, 0, 16]))


# ---------------------------------------------------------------------- before a career
def start_page(ig, d, subs):
    rules = d.get('rules') or {}
    champs = {c['key']: c for c in rules.get('champs') or []}
    pic = picture('leagues', PAGE_W, 260, fade=False)
    back = img(pic, PAGE_W, 260) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=260)
    words = col(txt(_('CAREER'), 16, 'bold', ACC_TEXT, sp=240),
                txt(_('FROM ROOKIE TO WORLD'), 70, 'bold', WHITE, sh=True),
                txt(_('FOUR SEASONS A YEAR  ·  13 WEEKLY ROUNDS  ·  YOUR OWN MONEY'), 18, 'bold', SOFT, sp=200, sh=True),
                pad=[34, 40, 0, 0])
    top = size(stack(back, box(None, bg=BLACK, a=0.7), words), w=PAGE_W, h=260, pad=[0, 0, 0, 14])
    ladder = []
    for i, t in enumerate(rules.get('tiers') or []):
        m, h = champs.get('%s-m' % t['id'], {}), champs.get('%s-h' % t['id'], {})
        ladder.append(size(box(col(txt('%d' % (i + 1), 40, 'bold', ACC_TEXT), txt(t['name'].upper(), 22, 'bold', WHITE, sp=120),
                                   kicker(_('licence: %s') % (t['licence'] or _('none'))) if t.get('licence') else kicker(_('no licence needed')),
                                   sp(h=10), txt(m.get('name', ''), 16, 'bold', SOFT), txt(', '.join(m.get('classes') or []), 14, 'medium', MUTED),
                                   sp(h=6), txt(h.get('name', ''), 16, 'bold', SOFT), txt(', '.join(h.get('classes') or []), 14, 'medium', MUTED)),
                               bg=PANEL, ol=LINE2, p=[18, 14, 18, 16]), w=350, pad=[0 if i == 0 else 12, 0, 0, 0]))
    how = [_('Every week a round in your championship, open all week: the same stages for everyone in your tier, hidden '
             'until you DRIVE. Round 13 is the Season Finale: a stage more, double prize money.'),
           _('At the season\'s end the top 20 % go up a tier (with its licence: CAREER › LICENCES), the bottom 15 % down.'),
           _('You start with %s of savings. Buy or rent a car, pay the entry, the crew and the insurance; at the Service '
             'Park the game offers only the repairs your money buys. The car keeps its damage: mend it in the garage, or '
             'race it as it is.') % eur(rules.get('startMoney')),
           _('Prize money, sponsors, a team\'s budget, weekly jobs and your licences pay. Below zero is an overdraft, with '
             'interest.')]
    rm, rh = champs.get('rookie-m', {}), champs.get('rookie-h', {})

    def way(side, c, cars):
        return btn(tab_id(TAB, 'start', side), c=col(kicker(SIDE[side]), txt(c.get('name', '').upper(), 30, 'bold', WHITE),
                                                     txt(cars, 16, 'medium', FG2, pad=[0, 4, 0, 10]),
                                                     txt(_('START HERE  ›'), 18, 'bold', ACC_TEXT, sp=80)),
                   bg=PANEL, hov=PANEL2, p=[24, 18, 24, 18], ol=LINE2, r=2, pad=[0, 0, 16, 0])
    return col(top, row(*ladder), sp(h=18),
               row(size(col(*[txt(x, 18, 'medium', SOFT, wrap=True, pad=[0, 0, 0, 10]) for x in how]), w=900), sp(40),
                   col(kicker(_('your first championship')),
                       row(way('modern', rm, ', '.join(c['name'] for c in rm.get('cars') or [])),
                           way('historic', rh, ', '.join(c['name'] for c in rh.get('cars') or [])), pad=[0, 8, 0, 0])), va='t'))


# ---------------------------------------------------------------------- HQ
def hq(ig, d, cr):
    now = time.time() * 1000
    rd = d.get('round')
    me = d.get('me') or {}
    car = cr.active_car()
    left = []
    if rd:
        ev = cr.round_event()
        try:
            from . import ig_comp
            action = ig_comp.event_action(ig, ev, now) if ev else None
        except Exception:
            action = None
        b = (ev or {}).get('budget') or {}
        mine = rd.get('me') or {}
        state = (_('FINISHED · P%s') % mine['pos'] if mine.get('pos') else _('FINISHED')) if mine.get('status') == 'finished' else \
            _('RETIRED') if mine.get('status') == 'dnf' else _('IN PROGRESS · %d DONE') % mine.get('done', 0) if mine.get('status') == 'running' \
            else _('CLOSES %s') % _when(rd['closes'], '%a %d %b %H:%M')
        costs = []
        if b and not b.get('paid') and not mine:
            costs.append(_('the start costs %s') % eur(b.get('fee')))
        if b:
            costs.append(_('service %s a minute, an hour at most') % eur(b.get('perMin')))
        left.append(_panel(
            row(col(kicker(_('round %d of 13 · this week') % rd['week'] if not rd.get('finale') else _('the season finale')),
                    txt(rd['name'].upper(), 40, 'bold', WHITE), txt(_('%d stages · %d drivers so far') % (rd.get('stages') or 0, rd.get('drivers') or 0),
                                                                   17, 'semi', FG2),
                    txt(state, 17, 'bold', GOOD if mine.get('status') == 'running' else SOFT, sp=80, pad=[0, 6, 0, 0])),
                sp(fill=1), col(action, al='r') if action else txt(_('Open RALLIES to drive it'), 16, 'medium', MUTED), va='t'),
            sp(h=14),
            row(col(kicker(_('your car')), txt(car['name'] if car else _('NO CAR: GARAGE › DEALER'), 22, 'bold', WHITE if car else BAD),
                    _parts(car['condition'], 200) if car else None, w=560),
                col(kicker(_('the money')), txt(' · '.join(costs) or '—', 17, 'semi', SOFT, wrap=True),
                    txt(b.get('why') or '', 16, 'semi', BAD, wrap=True) if b.get('why') else None, w=480), va='t'),
            txt(_('The car carries its damage from the last rally: it is put on at SS1\'s Service Park, where the game offers '
                  'the repairs your money buys.'), 15, 'medium', MUTED, wrap=True, pad=[0, 12, 0, 0]),
            w=1100))
    else:
        left.append(_panel(kicker(_('this week')), txt(_('No round this week.'), 22, 'bold', WHITE), w=1100))
    left.append(sp(h=14))
    left.append(_panel(kicker(_('the season')), row(*[_cal_dot(c) for c in d.get('calendar') or []], pad=[0, 8, 0, 0]), w=1100))
    left.append(sp(h=14))
    news = d.get('news') or []
    left.append(_panel(kicker(_('news')), *[row(size(txt(_when(n['at'], '%d %b'), 15, 'bold', MUTED), w=90),
                                                txt(n['text'], 17, 'semi', SOFT, wrap=True, fill=1),
                                                txt(eur(n['amount'], True), 17, 'bold', GOOD if n['amount'] > 0 else BAD) if n.get('amount') else None,
                                                pad=[0, 6, 0, 0], va='t') for n in news[:7]] or [empty(_('Nothing yet.'))], w=1100))
    # the right: where I stand, the jobs, the deals, a promotion waiting
    right = []
    if me.get('promo'):
        pr = me['promo']
        right.append(_panel(kicker(_('promotion waiting'), fg=GOOD),
                            txt(_('Earn the %s licence to move up to the %s.') % (pr['licence'].capitalize(), pr['toName']), 18, 'semi',
                                WHITE, wrap=True),
                            txt(_('Earned in a season\'s first four weeks, you move up at once; later, at the season\'s end (%s at the latest).')
                                % pr['until'], 15, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]), w=680, bg=PANEL2))
        right.append(sp(h=14))
    right.append(_panel(row(kicker(_('the championship')), sp(fill=1), btn(tab_id(TAB, 'sub', 'standings'), _('ALL  ›'), bg='-',
                                                                             fg=FG2, hfg=WHITE, sz=14, f='bold')),
                        _standings_rows(d.get('standings') or [], 8, 'hqst'), w=680))
    right.append(sp(h=14))
    right.append(_panel(kicker(_('this week\'s jobs')), *_jobs(d.get('jobs') or []), w=680))
    right.append(sp(h=14))
    deals = (d.get('deals') or {}).get('contracts') or []
    offers = len((d.get('deals') or {}).get('sponsorOffers') or []) + len((d.get('deals') or {}).get('teamOffers') or [])
    right.append(_panel(row(kicker(_('your deals')), sp(fill=1), btn(tab_id(TAB, 'sub', 'deals'),
                                                                     (_('%d OFFERS  ›') % offers) if offers else _('DEALS  ›'),
                                                                     bg='-', fg=ACC_TEXT if offers else FG2, hfg=WHITE, sz=14, f='bold')),
                        *[row(size(box(None, bg=_hex(c.get('color'))), w=6, h=22), txt('  ' + (c.get('name') or ''), 17, 'bold', WHITE),
                              sp(fill=1), txt(_('TEAM') if c['kind'] == 'team' else _('SPONSOR'), 13, 'bold', MUTED, sp=80),
                              pad=[0, 6, 0, 0], va='c') for c in deals] or [txt(_('No sponsor yet.'), 17, 'medium', MUTED)], w=680))
    return row(col(*left), sp(20), col(*right), va='t')


def _cal_dot(c):
    mine = c.get('me') or {}
    if mine.get('status') == 'finished':
        word, fg, bg = 'P%s' % (mine.get('pos') or '?'), BG, WHITE
    elif mine.get('status') == 'dnf':
        word, fg, bg = _('DNF'), WHITE, ACC
    elif c.get('status') == 'open':
        word, fg, bg = _('NOW'), WHITE, PANEL2
    else:
        word, fg, bg = '—', MUTED, '-'
    return size(box(col(txt('%d' % c['week'] if not c.get('finale') else _('F'), 13, 'bold', MUTED, j=1),
                        txt(word, 17, 'bold', fg, j=1)), bg=bg, ol=LINE2, p=[2, 6, 2, 6]), w=74, pad=[0, 0, 6, 0])


def _jobs(jobs):
    # (a tick as a square, filled when done: the game's font has no ✓ / ○, test_ingame_glyphs.py)
    return [row(size(box(None, bg=GOOD if j.get('done') else PANEL2, ol=GOOD if j.get('done') else LINE2), w=14, h=14), sp(12),
                txt(j['name'], 17, 'semi', SOFT if not j.get('done') else MUTED, fill=1), txt(eur(j['pay']), 17, 'bold', GOOD),
                pad=[0, 6, 0, 0], va='c') for j in jobs] or [empty(_('None this week.'))]


def _standings_rows(rows, n, sid, cells=False):
    lines, pinned = [], None
    for r in rows:
        zone = r.get('zone')
        fg = WHITE if r.get('me') else SOFT
        line = row(size(box(None, bg=GOOD if zone == 'up' else BAD if zone == 'down' else '-'), w=4, h=24), sp(8),
                   size(txt('%d' % r['pos'], 17, 'bold', ACC_TEXT if r['pos'] == 1 else MUTED, j=2), w=34), sp(12),
                   txt(r.get('name') or '', 17, 'bold' if r.get('me') else 'semi', fg, fill=1),
                   size(txt(_('%d rds') % r.get('rounds', 0), 15, 'semi', MUTED, j=2), w=70),
                   size(txt('%d' % r.get('points', 0), 18, 'bold', fg, j=2), w=60), va='c')
        lines.append(line_row(line, r.get('me'), fid='%s:%d' % (sid, r['pos'])))
        if r.get('me') and r['pos'] > n:
            pinned = line_row(line, True, fid='%s:me' % sid)
    if not lines:
        return empty(_('Nobody has driven a round yet.'))
    return sheet(lines, n, sid, pinned)


# ---------------------------------------------------------------------- CALENDAR
def calendar(ig, d, cr):
    rows = []
    for c in d.get('calendar') or []:
        mine = c.get('me') or {}
        pts = (mine.get('points') or {}).get('pts')
        res = ('P%s' % mine['pos']) if mine.get('pos') else _('DNF') if mine.get('status') == 'dnf' else \
            _('RUNNING') if mine.get('status') == 'running' else '—'
        st = {'open': _('OPEN NOW'), 'upcoming': _('OPENS %s') % _when(c['opens']), 'closed': _('CLOSED')}.get(c.get('status'), '')
        line = row(size(txt(_('F') if c.get('finale') else '%d' % c['week'], 22, 'bold', ACC_TEXT if c.get('finale') else MUTED), w=50),
                   size(col(txt(c['name'].upper(), 20, 'bold', WHITE if c.get('status') == 'open' else SOFT),
                            txt('%s – %s  ·  %s' % (_when(c['opens']), _when(c['closes']), _('%d stages') % (c.get('stages') or 0)), 14, 'semi', MUTED)), w=760),
                   size(txt(st, 15, 'bold', GOOD if c.get('status') == 'open' else MUTED, sp=60), w=220),
                   size(txt(res, 20, 'bold', WHITE), w=110),
                   size(txt(('%d pts' % pts) if pts is not None else '', 17, 'semi', SOFT), w=110),
                   size(txt(eur(mine['earned'], True) if mine.get('earned') else '', 17, 'bold', GOOD), w=140),
                   txt(_('won by %s') % c['winner'] if c.get('winner') else '', 15, 'medium', MUTED, fill=1), va='c')
        rows.append(line_row(line, c.get('status') == 'open', fid='cal:%d' % c['week'], h=58))
    sanc = d.get('sanctioned') or []
    srows = [row(size(chip(_('SANCTIONED'), bg=PANEL2), w=150), txt(s['name'], 18, 'bold', WHITE, fill=1),
                 txt(_('by %s') % s.get('organizer', ''), 15, 'medium', MUTED), sp(20),
                 txt(_('entry %s') % eur(s.get('fee')), 15, 'bold', SOFT), sp(20),
                 txt(_when(s['opens']) + ' – ' + _when(s['closes']), 15, 'semi', MUTED), pad=[0, 8, 0, 0], va='c') for s in sanc]
    return col(_panel(kicker(_('%s · the rounds') % (d.get('season') or {}).get('name', '')), sheet(rows, 13, 'cal'), w=PAGE_W),
               sp(h=14),
               row(_panel(kicker(_('sanctioned events')),
                          txt(_('Community events sanctioned for your tier: your career car, an entry fee, the Service Park by the '
                                'minute, its damage in and out, and prize money from the career drivers\' fees. In RALLIES.'),
                              15, 'medium', MUTED, wrap=True, pad=[0, 4, 0, 4]),
                          *(srows or [empty(_('None open or coming.'))]), w=1100),
                   sp(20), _panel(kicker(_('this week\'s jobs')), *_jobs(d.get('jobs') or []), w=720), va='t'))


# ---------------------------------------------------------------------- STANDINGS
def standings(ig, d, cr, m):
    rules = d.get('rules') or {}
    mine = (d.get('me') or {}).get('champ')
    pick = m.get('stchamp') or mine
    chips = []
    for c in rules.get('champs') or []:
        here = c['key'] == pick
        chips.append(btn(tab_id(TAB, 'stchamp', c['key']), c['name'].upper(), bg=WHITE if here else '-', hov=PANEL2,
                         fg=BG if here else FG2, hfg=WHITE, sz=14, f='bold', sp=60, p=[12, 5, 12, 5], ol=LINE2, r=2, pad=[0, 0, 6, 6]))
    top = col(row(*chips[:5]), row(*chips[5:]))
    if pick == mine:
        data, rows = d, d.get('standings') or []
    else:
        data = cr.standings_of(pick) or {}
        rows = [dict(r, me=r.get('steamId') == (d.get('me') or {}).get('steamId')) for r in data.get('standings') or []]
    z = d.get('zones') or {}
    legend = col(kicker(_('how it ends')),
                 txt(_('At the season\'s end, of the drivers who started %d rounds or more:') % rules.get('minRounds', 4), 16, 'semi',
                     SOFT, wrap=True, pad=[0, 6, 0, 6]),
                 row(size(box(None, bg=GOOD), w=4, h=20), txt(_('  the top 20 % go up a tier (with its licence)'), 16, 'semi', SOFT), va='c'),
                 row(size(box(None, bg=BAD), w=4, h=20), txt(_('  the bottom 15 % go down'), 16, 'semi', SOFT), va='c', pad=[0, 6, 0, 0]),
                 txt(_('Points: %s, then %d for every finisher; the Power Stage %s; the best %d rounds of 13 count.') % (
                     '-'.join(str(x) for x in (rules.get('points') or {}).get('table') or []), (rules.get('points') or {}).get('finisher', 1),
                     '-'.join(str(x) for x in rules.get('power') or []), rules.get('count', 9)), 15, 'medium', MUTED, wrap=True,
                     pad=[0, 12, 0, 0]),
                 txt(_('Now: %d up, %d down, of %d classified.') % (z.get('up', 0), z.get('down', 0), z.get('classified', 0)),
                     15, 'bold', FG2, pad=[0, 10, 0, 0]) if pick == mine else None)
    return col(top, sp(h=12), row(_panel(kicker(_('the standings')), _standings_rows(rows, 16, 'st:%s' % pick), w=1180),
                                  sp(20), _panel(legend, w=620), va='t'))


# ---------------------------------------------------------------------- GARAGE
def garage(ig, d, cr, m):
    me = d.get('me') or {}
    rules = d.get('rules') or {}
    tier = next((t for t in rules.get('tiers') or [] if t['id'] == me.get('tier')), {})
    cars = d.get('cars') or []
    cards = []
    for c in cars:
        acts = []
        if not c.get('active'):
            acts.append(quiet(tab_id(TAB, 'select', c['id']), _('RACE THIS CAR') if c.get('fits') else _('RACE IT (NOT IN YOUR CLASS)'),
                              pad=[0, 0, 8, 0]))
        q = c.get('repair') or {}
        if q.get('lines'):
            acts.append(quiet(tab_id(TAB, 'repair', c['id']), _('REPAIR ALL · %s') % eur(q.get('total')), pad=[0, 0, 8, 0]))
        if c.get('source') in ('new', 'used'):
            acts.append(quiet(tab_id(TAB, 'sell', c['id']), _('SELL · %s') % eur(c.get('value'))))
        elif c.get('source') == 'rent':
            acts.append(quiet(tab_id(TAB, 'return', c['id']), _('GIVE BACK')))
        cards.append(_panel(
            row(col(row(txt(c['name'].upper(), 26, 'bold', WHITE), sp(12), chip(_('RACING'), bg=ACC) if c.get('active') else None, va='c'),
                    txt('%s  ·  %s  ·  %s' % (c.get('cls') or '', SOURCE.get(c.get('source'), ''), _('%d km · %d rounds') % (c.get('km') or 0, c.get('rounds') or 0)),
                        15, 'bold', MUTED, sp=60)),
                sp(fill=1), col(kicker(_('worth')), txt(eur(c.get('value')) if c.get('source') in ('new', 'used') else '—', 22, 'bold', SOFT), al='r'),
                va='t'),
            sp(h=10), _parts(c.get('condition'), 260),
            txt(_('In the garage: %s (crew %s, insurance %s).') % (eur(q.get('total')), eur(-q.get('crew', 0)) if q.get('crew') else '—',
                                                                     eur(-q.get('insurer', 0)) if q.get('insurer') else '—'),
                15, 'medium', MUTED, pad=[0, 8, 0, 0]) if q.get('lines') else None,
            txt(_('%s each round started.') % eur(c.get('rent')), 15, 'medium', MUTED, pad=[0, 6, 0, 0]) if c.get('rent') else None,
            row(*acts, pad=[0, 12, 0, 0]) if acts else None, w=1000, pad=[0, 0, 0, 12]))
    if not cars:
        cards.append(_panel(txt(_('NO CAR YET'), 28, 'bold', WHITE), txt(_('Buy one at the dealer, a used one from the lot, or rent one '
                                                                          'by the round.'), 17, 'medium', FG2), w=1000, pad=[0, 0, 0, 12]))
    # the crew and the insurance
    crews = []
    for k in careerdata.CREWS:
        here = me.get('crew') == k
        fee = (tier.get('crew') or {}).get(k, 0)
        crews.append(btn(tab_id(TAB, 'crew', k), c=col(txt(CREW_NAMES[k], 16, 'bold', BG if here else WHITE, sp=80),
                                                       txt((_('%s a round') % eur(fee)) if fee else _('free'), 15, 'bold', BG if here else FG2),
                                                       txt(_('service %s/min') % eur((tier.get('service') or {}).get(k)), 14, 'semi', BG if here else MUTED)),
                         bg=WHITE if here else PANEL2, hov=PANEL2, p=[14, 10, 14, 10], r=2, pad=[0, 0, 8, 0]))
    ins = me.get('insured')
    setup = _panel(kicker(_('your crew')), row(*crews, pad=[0, 8, 0, 0]),
                   txt(CREW_WORDS.get(me.get('crew'), ''), 15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 12]),
                   kicker(_('insurance')),
                   row(btn(tab_id(TAB, 'insure', 'off' if ins else 'on'), _('INSURED · %s A ROUND') % eur(tier.get('insurance'))
                           if ins else _('NOT INSURED · INSURE FOR %s A ROUND') % eur(tier.get('insurance')),
                           bg=GOOD if ins else PANEL2, hov=PANEL2, fg=BG if ins else WHITE, hfg=WHITE, sz=15, f='bold', p=[14, 8, 14, 8], r=2),
                       pad=[0, 8, 0, 0]),
                   txt(_('The insurer pays 75 %% of a garage bill above %s.') % eur((rules.get('insurance') or {}).get('excess', 150) * (tier.get('m') or 1)),
                       15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]), w=780)
    # the dealer and the used lot
    shop = m.get('shop', 'new')
    dealer = (d.get('dealer') or {})
    lines = []
    if shop == 'new':
        for c in dealer.get('new') or []:
            fits = me.get('champ') in (c.get('champs') or [])
            lines.append(row(col(txt(c['name'], 18, 'bold', WHITE if fits else FG2),
                                 txt('%s  ·  %s' % (c.get('cls') or '', _('your class') if fits else _('another class')), 14, 'semi', GOOD if fits else MUTED),
                                 fill=1),
                             quiet(tab_id(TAB, 'rent', c['car']), _('RENT %s/RD') % eur(c.get('rent')), sz=14, pad=[0, 0, 8, 0]),
                             primary(tab_id(TAB, 'buy', c['car']), _('BUY %s') % eur(c.get('price')), sz=15, p=[14, 6, 14, 6]),
                             pad=[0, 8, 0, 0], va='c'))
    else:
        for u in dealer.get('used') or []:
            lines.append(row(col(txt(u['name'], 18, 'bold', WHITE), txt('%s  ·  %s  ·  %d km' % (u.get('cls') or '', condition_words(u.get('condition')),
                                                                                              u.get('km') or 0), 14, 'semi', MUTED), fill=1),
                             txt(_('SOLD'), 15, 'bold', MUTED) if u.get('sold') else
                             primary(tab_id(TAB, 'used', u['n']), _('BUY %s') % eur(u.get('price')), sz=15, p=[14, 6, 14, 6]),
                             pad=[0, 8, 0, 0], va='c'))
    store = _panel(row(kicker(_('the dealer')), sp(fill=1),
                       tabs(tab_id(TAB, 'shop'), (('new', _('NEW')), ('used', _('USED LOT'))), shop)),
                   size(scroll(col(*lines), id='dealer'), h=330) if len(lines) > 6 else col(*lines),
                   txt(_('A new car is yours to sell (up to 80 % of its price, less when worn or old). A used one is 60 % of the '
                         'price, its engine and gearbox worn. A rented car costs 6 % of its price each round started; given back, its '
                         'damage is paid.'), 14, 'medium', MUTED, wrap=True, pad=[0, 10, 0, 0]), w=780, pad=[0, 14, 0, 0])
    return row(col(kicker(_('your cars'), pad=[0, 0, 0, 8]), *cards), sp(20), col(setup, store), va='t')


# ---------------------------------------------------------------------- DEALS
def deals(ig, d, cr):
    dl = d.get('deals') or {}
    cards = []
    for c in dl.get('contracts') or []:
        t = c.get('terms') or {}
        colour = _hex(c.get('color'))
        if c['kind'] == 'sponsor':
            p = c.get('progress') or {}
            body = col(txt(_('Each round: %s') % (c.get('objective') or ''), 17, 'semi', SOFT),
                       txt(_('%s a round started  ·  %s each time it is met  ·  %s for the season\'s goal: %s') % (
                           eur(t.get('retainer')), eur(t.get('bonus')), eur(t.get('goalBonus')), c.get('goalText') or ''), 15, 'medium', FG2, wrap=True),
                       txt(_('So far: met %d times in %d rounds') % (p.get('met', 0), p.get('rounds', 0)), 15, 'bold', GOOD, pad=[0, 6, 0, 0]))
        else:
            ch = c.get('challenge')
            body = col(txt(_('%s team  ·  budget left %s  ·  target: %s') % (c.get('make') or '', eur(c.get('budgetLeft')), c.get('targetText') or ''),
                           17, 'semi', SOFT, wrap=True),
                       txt(_('Salary %s a round finished.') % eur(t.get('salary')) if t.get('salary') else
                           _('%s for each podium.') % eur(t.get('podium')), 15, 'medium', FG2),
                       txt(_('This round\'s challenge: %s (%s)') % (ch['text'], eur(ch['pay'])), 15, 'bold', GOOD, pad=[0, 6, 0, 0]) if ch else None)
        cards.append(_panel(row(size(box(None, bg=colour), w=8, h=70), sp(16),
                                col(row(txt((c.get('name') or '').upper(), 24, 'bold', WHITE), sp(10),
                                        chip(_('TEAM · %s') % t.get('type', '').upper() if c['kind'] == 'team' else _('SPONSOR'), bg=PANEL2), va='c'),
                                    body, fill=1),
                                quiet(tab_id(TAB, 'release', c['id']), _('RELEASE'), sz=14), va='t'), w=1100, pad=[0, 0, 0, 12]))
    if not cards:
        cards.append(_panel(txt(_('No deals yet.'), 22, 'bold', WHITE), txt(_('Sponsors and teams look at your reputation and your '
                                                                              'results. Sign an offer to be paid each round.'),
                                                                            16, 'medium', FG2, wrap=True), w=1100))
    offers = []
    for o in dl.get('sponsorOffers') or []:
        offers.append(_offer('sponsor', o, o.get('color'), _('SPONSOR'), [
            _('Each round: %s') % o.get('objective', ''),
            _('%s a round · %s each time · %s for %s') % (eur(o.get('retainer')), eur(o.get('bonus')), eur(o.get('goalBonus')), o.get('goalText', ''))]))
    for o in dl.get('teamOffers') or []:
        car = ' · ' + _('its car lent: %s') % careerdata_car_name(d, o.get('car')) if o.get('car') else ''
        offers.append(_offer('team', o, o.get('color'), _('%s TEAM') % (o.get('type') or '').upper(), [
            _('%s · a budget of %s that pays your costs first%s') % (o.get('make', ''), eur(o.get('budget')), car),
            (_('salary %s a round finished, a quarter of the budget left as a bonus, %s a round\'s challenge') % (eur(o.get('salary')), eur(o.get('challenge')))
             if o.get('type') == 'works' else _('%s for each podium') % eur(o.get('podium'))),
            _('target: %s') % (_('the top %d %%') % round(o['target'] * 100) if o.get('target', 1) < 1 else _('the top %s') % o.get('target'))]))
    slots = _('%d OF %d SPONSOR SLOTS') % (dl.get('sponsors', 0), dl.get('slots', 1))
    return row(col(kicker(_('your contracts') + '  ·  ' + slots, pad=[0, 0, 0, 8]), *cards), sp(20),
               col(kicker(_('offers'), pad=[0, 0, 0, 8]), *(offers or [_panel(empty(_('No offers now. More come at week 7, with a better '
                                                                                         'reputation, and after a good season.')), w=700)])), va='t')


def careerdata_car_name(d, car):
    for c in (d.get('rules') or {}).get('champs') or []:
        for x in c.get('cars') or []:
            if x['id'] == car:
                return x['name']
    return car or ''


def _offer(kind, o, colour, label, lines):
    return _panel(row(size(box(None, bg=_hex(colour)), w=8, h=60), sp(14),
                      col(row(txt((o.get('name') or '').upper(), 22, 'bold', WHITE), sp(10), chip(label, bg=PANEL2), va='c'),
                          *[txt(x, 15, 'medium', FG2, wrap=True) for x in lines], fill=1), va='t'),
                  row(sp(fill=1), quiet(tab_id(TAB, 'decline', '%s:%s' % (kind, o['key'])), _('NO THANKS'), sz=14, pad=[0, 0, 8, 0]),
                      primary(tab_id(TAB, 'sign', '%s:%s' % (kind, o['key'])), _('SIGN'), sz=16, p=[20, 6, 20, 6]), pad=[0, 10, 0, 0]),
                  w=700, pad=[0, 0, 0, 12])


# ---------------------------------------------------------------------- FINANCES
def finances(ig, d, cr):
    me = d.get('me') or {}
    money = d.get('money') or {}
    names = careerdata.LEDGER_NAMES
    ins, outs = [], []
    for r in sorted(money.get('season') or [], key=lambda r: -abs((r.get('own') or 0) + (r.get('team') or 0))):
        total = (r.get('own') or 0) + (r.get('team') or 0)
        line = row(txt(names.get(r['kind'], r['kind']), 17, 'semi', SOFT, fill=1),
                   txt(_('team %s') % eur(r['team']) if r.get('team') else '', 14, 'semi', MUTED), sp(10),
                   txt(eur(total, True), 17, 'bold', GOOD if total > 0 else BAD), pad=[0, 5, 0, 0])
        (ins if total > 0 else outs).append(line)
    led = []
    for r in money.get('ledger') or []:
        line = row(size(txt(_when(r['at'], '%d %b %H:%M'), 15, 'semi', MUTED), w=150),
                   size(txt(names.get(r['kind'], r['kind']), 16, 'bold', SOFT), w=220),
                   txt((r.get('note') or '') + ('  · ' + _('the team paid') if r.get('team') else ''), 15, 'medium', FG2, fill=1),
                   txt(eur(r['amount'], True), 17, 'bold', GOOD if r['amount'] > 0 else BAD), va='c')
        led.append(line_row(line, False, fid='led:%d' % r['id']))
    over = (me.get('money') or 0) < 0
    top = _panel(row(_stat(_('YOUR MONEY'), eur(me.get('money')), BAD if over else WHITE, w=320),
                     _stat(_('TO SPEND'), eur(me.get('spendable')), WHITE, _('WITH THE OVERDRAFT AND A TEAM\'S BUDGET'), w=420),
                     _stat(_('OVERDRAFT'), eur(me.get('overdraft')), SOFT, _('4 % A WEEK ON WHAT IS USED'), w=360), va='t'),
                 txt(_('You are in overdraft: interest is charged every Monday. No car is bought on it; the jobs, the licences and a '
                       'car sold bring money back.'), 16, 'semi', BAD, wrap=True, pad=[0, 10, 0, 0]) if over else None, w=PAGE_W)
    return col(top, sp(h=14),
               row(_panel(kicker(_('this season: in')), *(ins or [empty(_('Nothing yet.'))]), w=440), sp(14),
                   _panel(kicker(_('this season: out')), *(outs or [empty(_('Nothing yet.'))]), w=440), sp(14),
                   _panel(kicker(_('every euro')), sheet(led, 14, 'ledger') if led else empty(_('Nothing yet.')), w=932), va='t'))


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
        c = next((x for x in (d.get('rules') or {}).get('champs') or [] if x['key'] == ('rookie-h' if side == 'historic' else 'rookie-m')), {})
        ig.ask(_('START YOUR CAREER'), [_('Your career starts in the %s, with %s of savings.') % (c.get('name', ''), eur((d.get('rules') or {}).get('startMoney'))),
                                       _('Then buy or rent a car in the GARAGE, and drive this week\'s round.')],
               _('START'), lambda: cr.act('start', {'side': side}, _('Done: welcome to the %s.') % c.get('name', '')))
    elif action == 'buy':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('BUY'), [_('%s, new: %s.') % (car['name'], eur(car['price']))], _('BUY'),
                   lambda: cr.act('car/buy', {'car': arg}, _('Done: the %s is yours.') % car['name']))
    elif action == 'rent':
        car = next((c for c in (d.get('dealer') or {}).get('new') or [] if c['car'] == arg), None)
        if car:
            ig.ask(_('RENT'), [_('%s: %s each round you start in it. Given back, its damage is paid.') % (car['name'], eur(car['rent']))],
                   _('RENT'), lambda: cr.act('car/rent', {'car': arg}, _('Done: the %s is in your garage.') % car['name']))
    elif action == 'used':
        u = next((x for x in (d.get('dealer') or {}).get('used') or [] if str(x['n']) == str(arg)), None)
        if u:
            ig.ask(_('BUY USED'), [_('%s, used (%s, %d km): %s.') % (u['name'], condition_words(u.get('condition')), u.get('km') or 0, eur(u['price']))],
                   _('BUY'), lambda: cr.act('car/used', {'n': u['n']}, _('Done: the %s is yours.') % u['name']))
    elif action in ('select', 'repair', 'sell', 'return'):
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
            ig.ask(_('SELL'), [_('Sell the %s for %s?') % (c['name'], eur(c.get('value')))], _('SELL'),
                   lambda: cr.act('car/sell', {'id': c['id']}, _('Done: sold.')), safe=True)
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
    elif action == 'champ':
        cr.act('champ', {'champ': arg}, _('Done.'))
    elif action == 'stchamp':
        m['stchamp'] = arg
    elif action == 'shop':
        m['shop'] = arg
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
                   empty(_('CAREER opens soon. Meanwhile, the LICENCES are open: earn them now, for the tiers above Rookie.')))
    if not d.get('started'):
        return col(tabs(tab_id(TAB, 'sub'), subs, sub, pad=[0, 0, 0, 14]), _say(cr), start_page(ig, d, subs))
    m = ig.mem(TAB)
    body = {'hq': hq, 'calendar': calendar, 'deals': deals, 'money': finances}.get(sub)
    if body is not None:
        inner = body(ig, d, cr)
    elif sub == 'standings':
        inner = standings(ig, d, cr, m)
    else:
        inner = garage(ig, d, cr, m)
    return col(hero(ig, d, subs, sub), _say(cr), inner)
