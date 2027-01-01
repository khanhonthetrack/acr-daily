"""MULTIPLAYER > CUSTOM in the game (ig_ranked.py draws the tab; the user, 4 Dec 2026: "In custom, its like a server
lobby. People can set up their own custom multistage events"): the events players made on the website (/custom/new:
stages, car, rules, the session's timing, a logo, public or private by code), to come and under way, a code box for a
private one, REGISTER (as the driver, or the co-driver of a crew event: "codriver custom events where people can sign
up in pairs"), the crews (ASK a driver / co-driver, ACCEPT / DECLINE, UNPAIR), and the results of the last week's.

A custom event's session is a ranked session of its own (server src/liverallies.js, series 'cu<id>'): its view, the
start list, the queues, DRIVE, the DNF watch and the report are RANKED's (ig_ranked.session / report). A crew's
co-driver is no entrant: CO-DRIVE watches the driver's car from the passenger seat with the stage's notes
(ig_watch.start_ranked crew=, customcrew.py)."""
import threading
import time
import webbrowser

from . import i18n, liverally
from .api import paced
from .i18n import _, n_
from .ingamekit import (BAD, BG, FG2, GOOD, LINE2, MUTED, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn, col, edit,
                        empty, kicker, link, primary, quiet, row, size, sp, tab_id, txt)

LIST_EVERY_S = 45                       # the list again, while the page is on screen
CREW_COLOUR = 'B794F6'


def _ig_ranked():
    from . import ig_ranked
    return ig_ranked


def _site(a):
    """The website's address: api.Api.site is a property (a str), not a method."""
    s = getattr(a.api, 'site', '')
    return s if isinstance(s, str) else ''


def _key_arg(key):
    return '%s|%d' % (key[0], int(key[1]))


def _key_of(arg):
    s, _sep, t = (arg or '').partition('|')
    try:
        return s, int(t)
    except ValueError:
        return None


def state(a):
    """The app's CUSTOM state: the list (GET /api/custom), events found by their code, the codes typed."""
    st = a.__dict__.get('cu_state')
    if st is None:
        st = a.cu_state = {'list': None, 'msg': '', 'at': -1e9, 'busy': False, 'found': {}, 'codes': {}}
    return st


def refresh(a, force=False):
    st = state(a)
    if st['busy'] or not getattr(a.api, 'configured', False) or (not force and time.monotonic() - st['at'] < paced(a, '/api/custom', LIST_EVERY_S)):
        return
    st['busy'], st['at'] = True, time.monotonic()

    def go():
        try:
            r, msg = a.api.custom_events(), ''
        except Exception as e:
            r, msg = None, str(e)

        def took():
            st['busy'] = False
            if r is not None:
                st['list'], st['msg'] = r, ''
            else:
                st['msg'] = msg
        a.root.after(0, took)
    threading.Thread(target=go, daemon=True, name='custom-list').start()


def every(a):
    """Every custom event known here: found by code first, then the list's to come (by their key, once each)."""
    st = state(a)
    out, seen = [], set()
    for e in list(st['found'].values()) + list((st['list'] or {}).get('upcoming') or []):
        if e and e.get('key') not in seen:
            seen.add(e.get('key'))
            out.append(e)
    return out


def event_of(a, series):
    st = state(a)
    for e in every(a) + list((st['list'] or {}).get('recent') or []):
        if e.get('key') == series:
            return e
    return None


def name_of(a, series):
    e = event_of(a, series)
    return (e or {}).get('name')


def mine_now(a):
    """The custom session I'm in (as driver or co-driver), still to come or under way: (series, starts) or None."""
    for e in every(a):
        if e.get('myRole') and e.get('phase') in ('signup', 'upcoming', 'running'):
            return e['key'], int(e['starts'])
    return None


def car_of(a, e):
    cars = e.get('cars') or []
    picked = (a.s.get('liveCars') or {}).get(e['key'])
    return picked if picked in cars else (cars[0] if cars else None)


# ---------------------------------------------------------------------- the page
def page(ig, m):
    a = ig.app
    refresh(a)
    st = state(a)
    now = a.lr_clock.now_ms()
    out = []
    if m.get('cu'):
        return detail(ig, m, m['cu'], now)
    site = _site(a)
    R = _ig_ranked()
    mine = a._lr_registered()
    mine = mine if mine and R.is_custom(mine[0]) else mine_now(a)
    v = a.lr_data.get(mine) if mine else None
    if mine and v and v.get('phase') in ('signup', 'running'):
        out.append(R.session(ig, mine, now))      # (my custom session first: as RANKED's YOUR SESSION)
        crew = v.get('crew') or {}
        if crew.get('role') == 'codriver' and crew.get('paired'):
            out.append(codrive_part(ig, mine, v, crew))
        out.append(row(sp(fill=1), link(tab_id(R.TAB, 'cu_open', _key_arg(mine)), _('DETAILS  ›')), pad=[0, 8, 0, 0]))
    out.append(row(txt(_('Player-created events with their own stages, cars and rules. Cars start one at a time, '
                         'as in RANKED. You can create public or private events on the website.'), 17, 'medium', FG2, wrap=True, fill=1, va='c'),
                   sp(20), primary(tab_id(_ig_ranked().TAB, 'cu_new'), _('CREATE ONE  ›'), va='c')))
    out.append(row(kicker(_('PRIVATE EVENT'), va='c', pad=[0, 0, 12, 0]),
                   size(box(edit(tab_id(_ig_ranked().TAB, 'cu_code'), m.get('cu_code') or '', _('CODE')), bg=PANEL2,
                            p=[12, 6, 12, 6], ol=LINE2), w=220, va='c'),
                   sp(10), quiet(tab_id(_ig_ranked().TAB, 'cu_find'), _('FIND'), va='c'),
                   txt(m.get('cu_msg') or '', 16, 'medium', BAD, va='c', pad=[14, 0, 0, 0]) if m.get('cu_msg') else None,
                   pad=[0, 12, 0, 0]))
    if site:
        out.append(txt(site.rstrip('/') + '/custom', 14, 'medium', MUTED, pad=[0, 6, 0, 0]))
    lst = st['list']
    if lst is None and 'not found' in (st['msg'] or '').lower():
        lst = {}                                  # (a server without custom events yet: none to show)
    if lst is None:
        out.append(empty(st['msg'] or _('Loading…'), pad=[0, 16, 0, 0]))
        return col(*out)
    evs = every(a)
    _ig_ranked_heading = _ig_ranked().heading
    out.append(_ig_ranked_heading(_('CUSTOM EVENTS'), n_('%d TO COME', '%d TO COME', len(evs)) % len(evs) if evs else None))
    if not evs:
        out.append(box(txt(_('No custom events yet. You can create one on the website.'), 18, 'medium', SOFT, wrap=True),
                       bg=PANEL, p=[22, 18, 22, 18]))
    for e in evs:
        out.append(card(ig, m, e, now))
    rec = lst.get('recent') or []
    if rec:
        out.append(_ig_ranked_heading(_('RESULTS'), _('LAST 7 DAYS')))
        for i, e in enumerate(rec):
            out.append(result_row(ig, e, i))
    out.append(sp(h=10))
    return col(*out)


def _chips(e):
    out = []
    if e.get('crew'):
        out.append(_ig_ranked().hairline_chip(_('CREWS'), CREW_COLOUR))
    if not e.get('public'):
        out.append(_ig_ranked().hairline_chip(_('PRIVATE'), SLOW))
    return [size(c, pad=[0 if k == 0 else 8, 0, 0, 0]) for k, c in enumerate(out)]


def _facts(e):
    n = int(e.get('stages') or 0)
    classes = e.get('carClasses') or []
    car = e.get('car') or (_('classes %s: each its own results') % ', '.join(classes) if len(classes) > 1 else
                           _('any %s car') % e['carClass'] if e.get('carClass') else '')
    where = i18n.data(' · '.join(e.get('places') or []) or (e.get('rally') or ''))     # (several countries: each)
    return '   ·   '.join(x for x in (where + ('  ·  ' + n_('%d stage', '%d stages', n) % n if n else ''), car) if x)


def card(ig, m, e, now):
    """A custom event's card: its name, maker, day and time (this PC's), country, stages and car, who registered, a
    countdown, and its buttons."""
    a = ig.app
    T = _ig_ranked().TAB
    key = (e['key'], int(e['starts']))
    phase = e.get('phase')
    role = e.get('myRole')
    when = i18n.strftime(_('%A %d %B · %H:%M'), time.localtime(e['starts'] / 1000))
    n, mx = int(e.get('signups') or 0), int(e.get('maxDrivers') or 0)
    who = (n_('%d crew of %d', '%d crews of %d', n) if e.get('crew') else n_('%d driver of %d', '%d drivers of %d', n)) % (n, mx)
    maker = (e.get('owner') or {}).get('name')
    body = col(row(txt(when, 17, 'semi', SOFT, va='c'), *_chips(e), pad=[0, 0, 0, 0]),
               txt((e.get('name') or '').upper(), 30, 'bold', WHITE, wrap=True, pad=[0, 6, 0, 0]),
               txt(_facts(e), 17, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
               txt('   ·   '.join(x for x in (who, _('by %s') % maker if maker else '') if x), 16, 'medium', FG2,
                   pad=[0, 4, 0, 0]),
               fill=1, va='c', pad=[22, 14, 22, 14])
    if phase in ('signup', 'upcoming'):
        clock = col(kicker(_('STARTS IN'), j=2), txt(liverally.left(e['starts'] - now), 30, 'bold', WHITE, j=2), va='c')
    elif phase == 'running':
        clock = col(kicker(_('STARTED'), j=2), txt(liverally.hm(e['starts']), 30, 'bold', WHITE, j=2), va='c')
    else:
        clock = None
    acts = []
    if role:
        acts.append(_ig_ranked().hairline_chip(_('CO-DRIVER') if role == 'codriver' else _('REGISTERED'), GOOD))
    elif e.get('cancelled'):
        acts.append(_ig_ranked().hairline_chip(_('CALLED OFF'), BAD))
    elif phase == 'signup' and _ig_ranked().signing(a, key):
        acts.append(_ig_ranked().hairline_chip(_('PLEASE WAIT…'), MUTED))
    elif phase == 'signup' and n < mx or (phase == 'signup' and e.get('crew')):
        if n < mx:
            acts.append(primary(tab_id(T, 'cu_reg', _key_arg(key) + '|driver'),
                                _('REGISTER AS DRIVER  ›') if e.get('crew') else _('REGISTER  ›')))
        if e.get('crew'):
            acts.append(size(quiet(tab_id(T, 'cu_reg', _key_arg(key) + '|codriver'), _('AS CO-DRIVER')), pad=[0, 8, 0, 0]))
    elif phase == 'signup':
        acts.append(_ig_ranked().hairline_chip(_('FULL'), MUTED))
    elif phase == 'upcoming':
        acts.append(_ig_ranked().hairline_chip(_('OPENS %s') % liverally.day_hm(e.get('signupOpens') or e['starts']), MUTED))
    elif phase == 'running':
        acts.append(_ig_ranked().hairline_chip(_('UNDER WAY'), LIVE()))
    if phase == 'running' and not e.get('cancelled'):
        acts.append(size(primary(tab_id(T, 'cu_tv', _key_arg(key)), _('WATCH TV  ›')), pad=[0, 10, 0, 0]))
    acts.append(size(link(tab_id(T, 'cu_open', _key_arg(key)), _('DETAILS  ›')), pad=[0, 10, 0, 0]))
    choice = car_choice(ig, m, e, phase, role)
    colour = CREW_COLOUR if e.get('crew') else LIVE()
    return box(col(size(box(None, bg=colour if role else LINE2), h=4),
                   row(body, size(clock, w=220, va='c') if clock else None,
                       size(col(*acts, al='r', va='c'), w=300, va='c', pad=[10, 0, 24, 0])),
                   choice),
               bg=PANEL, pad=[0, 10, 0, 0])


def car_choice(ig, m, e, phase, registered):
    """CAR: the car to register with, on an event of several (its classes' cars), and once opened the cars to pick
    from: on the event's card and on its DETAILS (whose REGISTER had none, so a driver was registered in the first car
    of the list: a two-class event, 6 Dec 2026). None: one car, registered already, or registration not open."""
    a = ig.app
    T = _ig_ranked().TAB
    cars = e.get('cars') or []
    if registered or phase != 'signup' or len(cars) < 2:
        return None
    line = row(kicker(_('CAR'), va='c', pad=[0, 0, 10, 0]),
               btn(tab_id(T, 'cu_cars', e['key']), (car_of(a, e) or '') + '   ›', bg=BG, hov=PANEL2, fg=WHITE,
                   hfg=WHITE, sz=16, f='semi', p=[12, 4, 12, 4], r=2, ol=LINE2), pad=[22, 0, 22, 12])
    picker = None
    if m.get('cu_cars') == e['key']:
        picked = car_of(a, e)
        lines = []
        for i in range(0, len(cars), 3):
            lines.append(row(*[size(btn(tab_id(T, 'cu_car', '%s|%d' % (e['key'], k)), name,
                                        bg=WHITE if name == picked else '-', hov=WHITE, fg=BG if name == picked else SOFT,
                                        hfg=BG, sz=16, f='semi', p=[14, 6, 14, 6], r=2, ol=None if name == picked else LINE2),
                                    w=360, pad=[0 if k == i else 8, 0, 0, 0])
                               for k, name in enumerate(cars[i:i + 3], start=i)], pad=[0, 0 if not lines else 8, 0, 0]))
        picker = col(*lines, pad=[22, 0, 22, 14])
    return col(line, picker)


def LIVE():
    return _ig_ranked().LIVE


def result_row(ig, e, i):
    T = _ig_ranked().TAB
    key = (e['key'], int(e['starts']))
    w = e.get('winner')
    win = row(_ig_ranked().driver(w, WHITE, sz=17), txt(liverally.fmt_time(w.get('totalMs')), 16, 'semi', FG2, va='c',
                                                         pad=[12, 0, 0, 0])) if w else txt(_('no finishers'), 16, 'medium', MUTED)
    me = e.get('me')
    if me and me.get('rank'):
        you, fg = _('P%d of %d') % (me['rank'], e.get('drivers') or 0), LIVE()
    elif me:
        you, fg = {'dnf': _('DNF'), 'dsq': _('DSQ')}.get(me.get('status'), '–'), BAD
    else:
        you, fg = '–', MUTED
    cell = _ig_ranked().cell
    # (each in its column: a long name or list of places ran over the next ones, #157)
    return box(row(cell(liverally.day_hm(e['starts']), 200, f='bold', fg=WHITE), cell(e.get('name') or '', 380, fg=WHITE),
                   sp(16), _ig_ranked().place_cell(e.get('rally') or '', 200), cell(str(e.get('drivers') or 0), 100, j=2),
                   sp(30), size(win, fill=1, clip=True),
                   cell(you, 180, f='bold', fg=fg),
                   size(row(sp(fill=1), quiet(tab_id(T, 'report', _key_arg(key)), _('RESULTS  ›'))), w=200), va='c'),
               bg=_ig_ranked().line_bg(i, bool(me)), p=[12, 6, 12, 6])


# ---------------------------------------------------------------------- one event: its session and its crews
def detail(ig, m, key, now):
    a = ig.app
    R = _ig_ranked()
    T = R.TAB
    e = event_of(a, key[0]) or {}
    v = a.lr_data.get(key) or {}
    back = link(tab_id(T, 'cu_back'), '‹  ' + _('CUSTOM'), pad=[0, 0, 0, 10])
    out = [back]
    cu = v.get('custom') or {}
    about = cu.get('about') or e.get('about')
    if about:
        out.append(txt(about, 17, 'medium', FG2, wrap=True, pad=[0, 0, 0, 6]))
    if v.get('locked'):                               # (a private event, its code not typed here)
        out.append(box(txt(_('A private event: type its code (CUSTOM, PRIVATE EVENT) to see it and watch it.'), 18,
                           'medium', SOFT, wrap=True), bg=PANEL, p=[22, 18, 22, 18]))
        out.append(sp(h=10))
        return col(*out)
    out.append(R.session(ig, key, now))
    tv = tv_part(ig, key, v)
    if tv is not None:
        out.append(tv)
    choice = car_choice(ig, m, e, v.get('phase'), e.get('myRole') or (v.get('me') or {}).get('signedUp')) if e else None
    if choice is not None:                       # (the car to register with, as on its card)
        out.append(box(choice, bg=PANEL, p=[0, 12, 0, 0]))
        out.append(sp(h=10))
    crew = v.get('crew')
    if crew is not None:
        out.append(crew_part(ig, key, v, crew))
    elif not (v.get('me') or {}).get('signedUp') and e and v.get('phase') == 'signup' and not e.get('myRole'):
        out.append(row(sp(fill=1), R.hairline_chip(_('PLEASE WAIT…'), MUTED) if R.signing(a, key) else
                       primary(tab_id(T, 'cu_reg', _key_arg(key) + '|driver'), _('REGISTER  ›')), pad=[0, 12, 0, 0]))
    out.append(sp(h=10))
    return col(*out)


# ---------------------------------------------------------------------- WATCH TV: RANKED TV on a custom event (the user,
# 6 Dec 2026: "build an option for a tv mode also for each custom event (but if is private then to watch they should
# need a password or sth), linked ranked tv"). A private one: its session is seen only with its code (the server's
# locked view), typed on CUSTOM's PRIVATE EVENT.
def tv_stage(v):
    """The stage (1..) TV starts on: the first with a car on it, else the first with a driver due, else SS1; None when
    the rally isn't out yet."""
    stages = (v.get('event') or {}).get('stages') or []
    if not stages:
        return None
    queues = v.get('queues') or []
    for want in (('driving',), ('turn', 'waiting')):
        for k, q in enumerate(queues[:len(stages)]):
            if any(x.get('state') in want for x in q or []):
                return k + 1
    return 1


def tv_part(ig, key, v):
    if v.get('phase') != 'running' or v.get('resultsOut') or tv_stage(v) is None:
        return None
    T = _ig_ranked().TAB
    return box(row(col(txt(_('WATCH TV'), 20, 'bold', WHITE),
                       txt(_('The whole event as TV: the director picks the cars and the cameras, the studio shows the '
                             'standings between them, stage after stage.'), 16, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
                       fill=1, va='c'),
                   sp(20), primary(tab_id(T, 'cu_tv', _key_arg(key)), _('WATCH TV  ›'), va='c'), va='c'),
               bg=PANEL2, p=[16, 12, 16, 12], pad=[0, 10, 0, 0])


def watch_tv(ig, m, key):
    """WATCH TV on a custom event under way: RANKED TV from its busiest stage (RANKED's WATCH: a stage of mine still to
    drive asked first). Its session not here yet: its page opened, the button there once it is."""
    a = ig.app
    v = a.lr_data.get(key) or {}
    no = tv_stage(v)
    if v.get('locked') or no is None:
        m['cu'] = key
        a._lr_poll(key)
        return
    _ig_ranked().start_watch(ig, key, no)


def _person_row(d, right, i, mine=False):
    R = _ig_ranked()
    return box(row(size(R.driver(d, WHITE if mine else SOFT, bold=mine), fill=1),
                   R.cell(str(d['rating']) if d.get('rating') is not None else '–', 120, fg=FG2, j=2), sp(20),
                   right, va='c'),
               bg=R.line_bg(i, mine), p=[12, 6, 12, 6])


def crew_part(ig, key, v, crew):
    """A crew event's crews: mine (or who asked me, or whom to ask), then every crew formed."""
    a = ig.app
    R = _ig_ranked()
    T = R.TAB
    sid = a.s.get('steamId')
    phase = v.get('phase')
    open_ = phase == 'signup'
    role = crew.get('role')
    out = [R.heading(_('CREWS'), n_('%d CREW', '%d CREWS', len(crew.get('crews') or [])) % len(crew.get('crews') or []))]
    if role is None:
        if open_:
            roles = (R.hairline_chip(_('PLEASE WAIT…'), MUTED),) if R.signing(a, key) else (
                primary(tab_id(T, 'cu_reg', _key_arg(key) + '|driver'), _('AS DRIVER  ›'), va='c'), sp(8),
                quiet(tab_id(T, 'cu_reg', _key_arg(key) + '|codriver'), _('AS CO-DRIVER'), va='c'))
            out.append(row(txt(_('A driver and a co-driver register as a crew. Register in one role, then invite '
                                 'the other driver.'), 17,
                               'medium', SOFT, wrap=True, fill=1, va='c'),
                           *roles, pad=[0, 0, 0, 10]))
    elif crew.get('paired'):
        p = crew.get('partner') or {}
        words = (_('You co-drive for %s.') if role == 'codriver' else _('%s reads your notes.')) % (p.get('name') or '?')
        acts = [quiet(tab_id(T, 'cu_unpair', _key_arg(key)), _('LEAVE THE CREW'), va='c')] if open_ else []
        if role == 'codriver' and open_:
            acts.append(size(quiet(tab_id(T, 'withdraw', _key_arg(key)), _('WITHDRAW'), va='c'), pad=[8, 0, 0, 0]))
        out.append(box(row(size(box(None, bg=CREW_COLOUR), w=5), txt(words, 22, 'bold', WHITE, va='c', fill=1, pad=[16, 0, 0, 0]),
                           *acts, va='c'), bg=PANEL2, p=[0, 12, 16, 12]))
        if role == 'codriver':
            out.append(codrive_part(ig, key, v, crew))
        else:
            out.append(txt(_('They read the notes from their phone: the game\'s own co-driver is kept off on this rally\'s stages.')
                           if p.get('phone') else
                           _('Your co-driver reads the notes: the game\'s own co-driver is kept off on this rally\'s stages. '
                             'You hear each other from 15 minutes before the start (CODRIVER settings: the microphone).'),
                           16, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]))
    else:
        other = 'codriver' if role == 'driver' else 'driver'
        mine_list = crew.get('drivers' if role == 'driver' else 'codrivers') or []
        asked = next((x.get('asked') for x in mine_list if x.get('steamId') == sid), None)
        out.append(row(txt(_('You are registered as a co-driver. Invite a driver or wait for an invitation.') if role == 'codriver'
                           else _('You are registered as a driver. Invite a co-driver or wait for an invitation. '
                                  "Without a co-driver you drive alone with the game's own co-driver off. A "
                                  'co-driver can also read the pace notes on a phone (QR code).'),
                           17, 'medium', SOFT, wrap=True, fill=1, va='c'),
                       quiet(tab_id(T, 'withdraw', _key_arg(key)), _('WITHDRAW'), va='c') if open_ and role == 'codriver' else None,
                       pad=[0, 0, 0, 10]))
        for i, d in enumerate(crew.get('askedMe') or []):
            acts = row(primary(tab_id(T, 'cu_yes', _key_arg(key) + '|' + d['steamId']), _('ACCEPT  ›'), va='c'), sp(8),
                       quiet(tab_id(T, 'cu_no', _key_arg(key) + '|' + d['steamId']), _('DECLINE'), va='c'), va='c') if open_ else None
            out.append(_person_row(d, row(txt(_('invites you'), 16, 'semi', CREW_COLOUR, va='c', pad=[0, 0, 14, 0]), acts, va='c'), i))
        look = crew.get('codrivers' if other == 'codriver' else 'drivers') or []
        out.append(kicker(_('CO-DRIVERS WITHOUT A DRIVER') if other == 'codriver' else _('DRIVERS WITHOUT A CO-DRIVER'),
                          pad=[0, 14, 0, 6]))
        if not look:
            out.append(txt(_('Nobody yet.'), 16, 'medium', MUTED))
        for i, d in enumerate(look):
            if asked == d.get('steamId'):
                right = R.hairline_chip(_('ASKED'), CREW_COLOUR)
            elif open_:
                right = quiet(tab_id(T, 'cu_ask', _key_arg(key) + '|' + d['steamId']), _('ASK'), va='c')
            else:
                right = None
            out.append(_person_row(d, right, i))
    qr = _notes_qr(a, crew) if role == 'driver' else None
    if qr is not None:
        out.append(qr)
    crews = crew.get('crews') or []
    if crews:
        out.append(kicker(_('CREWS'), pad=[0, 16, 0, 6]))
        for i, c in enumerate(crews):
            dr, co = c.get('driver') or {}, c.get('codriver') or {}
            mine = sid in (dr.get('steamId'), co.get('steamId'))
            out.append(box(row(size(R.driver(dr, WHITE if mine else SOFT, bold=mine), fill=1),
                               txt('/', 17, 'semi', MUTED, va='c', pad=[12, 0, 12, 0]),
                               size(R.driver(co, WHITE if mine else SOFT, bold=mine), fill=1),
                               R.cell(c.get('car') or '', 320, sz=16, fg=FG2), va='c'),
                           bg=R.line_bg(i, mine), p=[12, 6, 12, 6]))
    return col(*out)


def _notes_qr(a, crew):
    """A crew event's driver's private notes link as a QR code (4 Dec 2026): a co-driver on a phone, without the game,
    beside them or on a call; the page follows the driver's stage (its SS buttons for the others)."""
    from .copilot import notes_url_of
    from . import ig_casual
    url = notes_url_of(a, crew.get('notesUrl'))
    path = ig_casual.qr_file(url)
    if not path:
        return None
    from .ingamekit import img
    return box(row(img(path, 170, 170, va='c'), sp(20),
                   col(kicker(_('Co-driver on a phone'), fg=CREW_COLOUR),
                       txt(_('Your co-driver can scan this code to see the pace notes of each stage on a phone. '
                             'Signing in before the start lists them as your co-driver in the results. Do not '
                             'share the code publicly.'),
                           16, 'medium', SOFT, wrap=True, pad=[0, 6, 0, 6]),
                       txt(url.replace('https://', ''), 13, 'semi', MUTED, wrap=True), fill=1, va='c'), va='c'),
               bg=PANEL2, p=[14, 12, 16, 12], pad=[0, 12, 0, 0])


def codrive_stage(crew):
    """The stage (1..) my driver drives next or is on: their queue slot's, else the one after those done; None when
    they are through (or out)."""
    nxt = crew.get('driverNext') or None
    if nxt and nxt.get('no') is not None:
        return int(nxt['no']) + 1
    de = crew.get('driverEntry') or {}
    if de.get('status') in ('finished', 'dnf', 'dsq'):
        return None
    n = len(crew.get('stages') or [])
    k = int(de.get('done') or 0) + 1
    return k if 1 <= k <= n else None


def codrive_part(ig, key, v, crew):
    R = _ig_ranked()
    T = R.TAB
    if v.get('phase') != 'running' or not v.get('event'):
        return txt(_('From the start: CO-DRIVE puts you in your driver\'s car, beside them, with the stage\'s notes '
                     '(UP / DOWN: one note, LEFT / RIGHT: five).'), 16, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0])
    no = codrive_stage(crew)
    if no is None:
        de = crew.get('driverEntry') or {}
        return txt(_('Your driver is through: %s.') % {'finished': _('finished'), 'dnf': _('DNF'), 'dsq': _('DSQ')}.get(
            de.get('status'), _('over')), 17, 'semi', SOFT, pad=[0, 10, 0, 0])
    nxt = crew.get('driverNext') or {}
    st = nxt.get('state')
    words = {'turn': _('Your driver\'s turn on SS%d: get in now.'), 'waiting': _('Your driver waits for SS%d.'),
             'break': _('The break before SS%d.')}.get(st, _('SS%d next.')) % no
    return box(row(txt(words, 20, 'bold', CREW_COLOUR if st == 'turn' else WHITE, va='c', fill=1),
                   primary(tab_id(T, 'cu_codrive', _key_arg(key) + '|%d' % no), _('CO-DRIVE SS%d  ›') % no, va='c'), va='c'),
               bg=PANEL2, p=[16, 12, 16, 12], pad=[0, 10, 0, 0])


# ---------------------------------------------------------------------- the buttons (ig_ranked.click hands them over)
def _act(ig, key, action, body, done=None):
    a = ig.app
    if not a.s.get('token'):
        ig.say(_('MULTIPLAYER'), [_('Sign in with Steam first (SETTINGS).')])
        return
    from .liverallyui import signed_after_all, signup_words
    on_way = a.__dict__.setdefault('_lr_signing', set())
    if action == 'signup':                       # (on its way: its button is off, as RANKED's: liverallyui.lr_signup)
        if key in on_way:
            return
        on_way.add(key)

    def go():
        try:
            r, err = a.api.live_custom(key[0], key[1], action, body), None
        except Exception as e:
            r, err = signed_after_all(a.api, key, True, e, body.get('code')) if action == 'signup' else (None, e)

        def took():
            if action == 'signup':
                on_way.discard(key)
            if r is not None:
                a._lr_set_session(key, r, '')
            if err:
                ig.say(_('MULTIPLAYER'), [signup_words(err, r) if action == 'signup' else str(err)])
                return
            refresh(a, force=True)
            a.refresh_live_rallies()
            if done:
                done()
        a.root.after(0, took)
    threading.Thread(target=go, daemon=True, name='custom-' + action).start()


def find_code(ig, m):
    a = ig.app
    code = (m.get('cu_code') or '').strip()
    if not code:
        m['cu_msg'] = _('Please enter the event code.')
        return
    m['cu_msg'] = _('Looking…')

    def go():
        try:
            r = a.api.custom_by_code(code)
            e = a.api.custom_event(r['id'], r.get('code') or code)
            err = None
        except Exception as x:
            e, err, r = None, str(x), None

        def took():
            st = state(a)
            if err or not e:
                m['cu_msg'] = err or _('No event with that code.')
                return
            m['cu_msg'] = ''
            st['found'][e['key']] = e
            st['codes'][e['key']] = (r or {}).get('code') or code
            m['cu'] = (e['key'], int(e['starts']))
            a._lr_poll(m['cu'])
        a.root.after(0, took)
    threading.Thread(target=go, daemon=True, name='custom-code').start()


def click(ig, m, action, arg):
    """-> True when the action was CUSTOM's."""
    a = ig.app
    if action == 'cu_new':
        site = _site(a)
        if site:
            webbrowser.open(site.rstrip('/') + '/custom/new')
            if hasattr(ig, 'browser'):
                ig.browser()
    elif action == 'cu_find':
        find_code(ig, m)
    elif action == 'cu_open':
        key = _key_of(arg)
        if key:
            m['cu'] = key
            a._lr_poll(key)
    elif action == 'cu_back':
        m['cu'] = None
    elif action == 'cu_cars':
        m['cu_cars'] = None if m.get('cu_cars') == arg else arg
    elif action == 'cu_car':
        series, _sep, k = (arg or '').partition('|')
        e = event_of(a, series) or {}
        cars = e.get('cars') or []
        if k.isdigit() and int(k) < len(cars):
            a.s.setdefault('liveCars', {})[series] = cars[int(k)]
            from . import settings
            settings.save(a.s)
        m['cu_cars'] = None
    elif action == 'cu_reg':
        base, _sep, role = (arg or '').rpartition('|')
        key = _key_of(base)
        if not key:
            return True
        e = event_of(a, key[0]) or {}
        body = {'role': 'codriver' if role == 'codriver' else 'driver', 'car': car_of(a, e) or e.get('car') or ''}
        code = state(a)['codes'].get(key[0])
        if code:
            body['code'] = code
        m['cu'] = key
        _act(ig, key, 'signup', body)
    elif action in ('cu_ask', 'cu_yes', 'cu_no'):
        base, _sep, sid = (arg or '').rpartition('|')
        key = _key_of(base)
        if key and sid:
            if action == 'cu_ask':
                _act(ig, key, 'ask', {'steamId': sid})
            else:
                _act(ig, key, 'answer', {'steamId': sid, 'accept': action == 'cu_yes'})
    elif action == 'cu_unpair':
        key = _key_of(arg)
        if key:
            _act(ig, key, 'unpair', {})
    elif action == 'cu_tv':
        key = _key_of(arg)
        if key:
            watch_tv(ig, m, key)
    elif action == 'cu_codrive':
        base, _sep, no = (arg or '').rpartition('|')
        key = _key_of(base)
        if key and no.isdigit():
            codrive(ig, key, int(no))
    else:
        return False
    return True


def codrive(ig, key, no):
    """CO-DRIVE: the driver's car on stage no, from the passenger seat, the stage's notes over it."""
    a = ig.app
    v = a.lr_data.get(key) or {}
    crew = v.get('crew') or {}
    p = crew.get('partner') or {}
    if crew.get('role') != 'codriver' or not crew.get('paired') or not p.get('steamId'):
        return
    notes = next((s.get('notes') for s in crew.get('stages') or [] if s.get('no') == no), None) or []
    from . import ig_rtv, ig_tv, ig_watch
    ig_tv.stop(a)
    ig_rtv.stop(a)
    ig_watch.start_ranked(ig, key, no, crew={'driver': p['steamId'], 'notes': notes})
