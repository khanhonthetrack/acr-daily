"""MULTIPLAYER > PARTY in the game (ingamekit.py says how a page is made): the host's side of a hotseat party (party.py).

    no party     what it is, NEW PARTY
    open         who is in (LET IN, a guest's name), the QR to join, and what to drive: a PARTY RALLY (how many stages, the
                 car, the damage) or one of today's official events
    a rally      whose turn, START, SKIP TURN; the standings
    an event     each driver's line: READY on their phone, START, their result"""
from . import ig_casual, i18n
from .i18n import _, n_
from .ingamekit import (BAD, BG, FG2, GOOD, LINE2, MUTED, PANEL, PANEL2, SLOW, SOFT, WHITE, box, btn, chip, col, edit, img, kicker,
                        line_row, link, pick_list, primary, quiet, row, size, sp, tab_id, txt)
from .judge import fmt_ms

TAB = 'party'
COLOUR = 'FF9F0A'
STAGES = (3, 5, 8, 12)
DAMAGE = (('carry3', _('DAMAGE STAYS · SERVICE EVERY 3')), ('carry0', _('DAMAGE STAYS · NO SERVICE')), ('fresh', _('FRESH CAR EACH STAGE')))
EVENTS = (('ss1', 'SS1'), ('ss2', 'SS2'), ('cp', 'CODRIVER'), ('tt1', 'TT1'), ('tt2', 'TT2'))


def _p(ig):
    return getattr(ig.app, 'party', None)


def opened(ig):
    p = _p(ig)
    if p is not None:
        p.refresh(force=True)
    cs = getattr(ig.app, 'casual', None)               # (the cars to pick from: CASUAL's options)
    if cs is not None and cs.options is None:
        cs.refresh(force=True)


def page(ig):
    p = _p(ig)
    if p is None or not ig.app.s.get('token'):
        return box(txt(_('Sign in on PROFILE to host a party.'), 20, 'medium', SOFT), bg=PANEL, p=[24, 18, 24, 20])
    p.refresh()
    note = txt(p.msg, 18, 'semi', BAD, wrap=True, pad=[0, 0, 0, 12]) if p.msg else None
    d = p.party
    if not p.open():
        return col(note, _start(p))
    if ig.mem(TAB).get('car_for') is not None:
        return col(note, _cars(ig, p))
    left = _rally(ig, p, d) if d.get('mode') == 'rally' else _official(ig, p, d) if d.get('mode') == 'official' else _setup(ig)
    return col(note, row(col(left, fill=1), sp(24), size(_people(ig, p, d), w=430), al='f'))


def _start(p):
    return box(col(kicker(_('Party'), fg=COLOUR), txt(_('TAKE TURNS ON THIS PC'), 34, 'bold', WHITE, pad=[0, 6, 0, 0]),
                   size(txt(_('A party rally, stage by stage, for up to 8 people. Or today\'s dailies one after another, each on their own '
                              'account: it counts for all of you. The others join by scanning a QR code with their phone; a guest '
                              'needs only a name.'), 19, 'medium', SOFT, wrap=True, pad=[0, 8, 0, 18]), maxw=900),
                   primary(tab_id(TAB, 'new'), _('ONE MOMENT…') if p.busy else _('NEW PARTY  ›'), al='l')),
               bg=PANEL, p=[26, 22, 26, 26])


def _people(ig, p, d):
    """Who is in, who knocks, a guest's name, the QR."""
    rows = []
    for k in d.get('knocking') or []:
        rows.append(box(row(txt(k.get('name') or '?', 19, 'bold', WHITE, va='c', fill=1), primary(tab_id(TAB, 'ok', k['seat']), _('LET IN'), va='c'),
                            sp(8), quiet(tab_id(TAB, 'out', k['seat']), _('NO'), va='c'), va='c'), bg=PANEL2, ol=COLOUR, p=[14, 8, 10, 8],
                        pad=[0, 6, 0, 0]))
    me = str(ig.app.s.get('steamId') or '')
    for s in d.get('seats') or []:
        mine = str(s.get('steamId') or '') == me
        rows.append(box(row(txt(s.get('name') or '?', 19, 'bold', WHITE, va='c', fill=1),
                            chip(_('HOST'), bg=LINE2, fg=SOFT, va='c') if mine else chip(_('GUEST'), bg=LINE2, fg=MUTED, va='c') if not s.get('steamId') else None,
                            None if mine else sp(8), None if mine else link(tab_id(TAB, 'remove', s['seat']), _('REMOVE'), va='c'), va='c'),
                        bg=PANEL2, p=[14, 8, 12, 8], pad=[0, 6, 0, 0]))
    full = len(d.get('seats') or []) + len(d.get('knocking') or []) >= (d.get('max') or 8)
    guest = None if full else row(box(edit(tab_id(TAB, 'guest'), ig.mem(TAB).get('guest') or '', _('A guest\'s name')), bg=PANEL2, p=[12, 6, 12, 6],
                                      ol=LINE2, fill=1), sp(8), quiet(tab_id(TAB, 'add'), _('ADD'), va='c'), va='c', pad=[0, 12, 0, 0])
    path = ig_casual.qr_file(p.url())
    qr = row(img(path, 170, 170), sp(16), col(txt(_('Scan to join'), 20, 'bold', WHITE), txt(_('Sign in on the phone, and what you drive is yours.'), 15,
                                                                                            'medium', SOFT, wrap=True, pad=[0, 4, 0, 8]),
                                              txt(d.get('code') or '', 24, 'bold', WHITE, sp=160), fill=1), pad=[0, 16, 0, 0]) if path else None
    return box(col(row(kicker(n_('%d driver', '%d drivers', len(d.get('seats') or [])) % len(d.get('seats') or []), fg=COLOUR), sp(fill=1),
                       link(tab_id(TAB, 'end'), _('END THE PARTY')), va='c'), *rows, guest, qr), bg=PANEL, p=[20, 16, 20, 20])


def _choice(action, arg, label, on):
    return btn(tab_id(TAB, action, arg), label, bg=WHITE if on else '-', hov=WHITE if on else PANEL2, fg=BG if on else FG2,
               hfg=BG if on else WHITE, sz=17, f='bold', sp=60, p=[14, 7, 14, 7], r=2, ol=None if on else LINE2, pad=[0, 0, 8, 8])


def _car_name(ig, car):
    o = getattr(getattr(ig.app, 'casual', None), 'options', None) or {}
    return next((c['name'] for c in o.get('cars') or [] if c['id'] == car), None)


def _setup(ig):
    """What to drive: a party rally, or an official event."""
    m = ig.mem(TAB)
    n, dmg, car = m.get('n') or 5, m.get('damage') or 'carry3', m.get('car')
    rally = box(col(kicker(_('Party rally'), fg=COLOUR), txt(_('Everyone drives SS1, then everyone SS2. Whoever is last drives first.'), 18, 'medium', SOFT,
                                                           wrap=True, pad=[0, 6, 0, 14]),
                    row(txt(_('Stages'), 17, 'semi', FG2, va='c', pad=[0, 0, 0, 8]), sp(14), *[_choice('n', x, str(x), x == n) for x in STAGES], va='c'),
                    row(txt(_('Car'), 17, 'semi', FG2, va='c', pad=[0, 0, 0, 8]), sp(14), _choice('onecar', None, _car_name(ig, car) or _('ONE CAR FOR ALL'), bool(car)),
                        _choice('owncar', None, _('EACH THEIR OWN'), not car), va='c'),
                    row(*[_choice('damage', k, w, k == dmg) for k, w in DAMAGE]),
                    primary(tab_id(TAB, 'rally'), _('START THE RALLY  ›'), al='l', pad=[0, 10, 0, 0])), bg=PANEL, p=[24, 18, 24, 22])
    official = box(col(kicker(_('Counts for everyone'), fg=COLOUR),
                       txt(_('One after another, each on their own account: their go, their place on the board, their credits. Each presses READY on '
                             'their phone first.'), 18, 'medium', SOFT, wrap=True, pad=[0, 6, 0, 14]),
                       row(*[_choice('official', k, w, False) for k, w in EVENTS])), bg=PANEL, p=[24, 18, 24, 14], pad=[0, 18, 0, 0])
    return col(rally, official)


def _cars(ig, p):
    """The car list: for everyone, or for one driver's turn."""
    o = getattr(getattr(ig.app, 'casual', None), 'options', None) or {}
    cars = o.get('cars') or []
    now = next((i for i, c in enumerate(cars) if c['id'] == ig.mem(TAB).get('car')), None)
    names = ['%s  ·  %s' % (c['name'], c['cls']) if c.get('cls') else c['name'] for c in cars]
    return box(col(row(kicker(_('Pick a car'), fg=COLOUR), sp(fill=1), quiet(tab_id(TAB, 'nocar'), _('CANCEL')), va='c', pad=[0, 0, 0, 12]),
                   pick_list(TAB, 'pick', names, now, w=700, h=640) if cars else txt(_('Loading…'), 18, 'medium', MUTED)),
               bg=PANEL, p=[24, 18, 24, 20])


def _rally(ig, p, d):
    r, t = d.get('rally') or {}, d.get('turn')
    stage = next((s for s in r.get('stages') or [] if s.get('no') == r.get('no')), {})
    if r.get('over'):
        w = (r.get('standings') or [{}])[0]
        top = box(col(kicker(_('Final standings'), fg=COLOUR), txt(_('%s WINS') % str(w.get('name') or '?').upper(), 46, 'bold', WHITE),
                      row(primary(tab_id(TAB, 'again'), _('SOMETHING ELSE  ›')), pad=[0, 14, 0, 0])), bg=PANEL, p=[26, 20, 26, 22])
    else:
        place = ' · '.join(x for x in ('SS%s / %d' % (r.get('no'), len(r.get('stages') or [])), i18n.data(stage.get('name') or ''),
                                       i18n.data(stage.get('rally') or ''), '%.1f km' % (stage['lengthM'] / 1000) if stage.get('lengthM') else None,
                                       stage.get('weatherLabel')) if x)
        then = [q.get('name') or '?' for q in (r.get('queue') or [])[1:]]
        wait = p.unsent or p.busy
        go = (primary(tab_id(TAB, 'turncar'), _('PICK A CAR  ›')) if (t or {}).get('needsCar') else
              primary(tab_id(TAB, 'start'), _('ONE MOMENT…') if wait else _('START  ›')))
        top = box(col(kicker(place, fg=COLOUR), txt(str((t or {}).get('name') or '?').upper(), 56, 'bold', WHITE),
                      txt(_('Service before this stage: a repaired car.'), 17, 'semi', GOOD) if stage.get('service') else None, _hand(p),
                      row(go, sp(12), quiet(tab_id(TAB, 'skip'), _('LAST CHANCE: SKIP = DNF') if (t or {}).get('skipped') else _('SKIP TURN')), sp(16),
                          txt(_('Then: %s') % ', '.join(then), 17, 'medium', MUTED, va='c', wrap=True, fill=1) if then else None, va='c',
                          pad=[0, 14, 0, 0]),
                      txt(_('Last: %s') % p.said, 17, 'semi', SOFT, pad=[0, 12, 0, 0]) if p.said else None), bg=PANEL, p=[26, 20, 26, 22])
    rows = [line_row(row(size(txt(str(x['place']), 19, 'bold', COLOUR if x['place'] == 1 else MUTED, j=2), w=36), sp(16),
                         txt(x.get('name') or '?', 19, 'bold', WHITE, fill=1), txt(n_('%d DNF', '%d DNFs', x['dnfs']) % x['dnfs'], 15, 'semi', SLOW) if x.get('dnfs') else None,
                         sp(18), txt(fmt_ms(x['totalMs']), 19, 'semi', SOFT, j=2), size(txt('+' + fmt_ms(x['gapMs']) if x.get('gapMs') else '', 17, 'medium', MUTED, j=2), w=130),
                         va='c'), str(x.get('steamId') or '') == str(ig.app.s.get('steamId') or '-'), fid='party:place:%d' % i)
            for i, x in enumerate(r.get('standings') or []) if x.get('stages')]
    table = box(col(kicker(_('After SS%d') % (len(r['standings'][0]['stages']))), *rows), bg=PANEL, p=[24, 16, 24, 18], pad=[0, 18, 0, 0]) if rows else None
    return col(top, table, None if r.get('over') else link(tab_id(TAB, 'again'), _('Stop this rally and pick something else'), pad=[0, 14, 0, 0]))


def _official(ig, p, d):
    o = d.get('official') or {}
    name, turn = dict(EVENTS).get(o.get('what'), ''), p.turn
    me, rows = str(ig.app.s.get('steamId') or ''), []
    for s in o.get('seats') or []:
        host = str(s.get('steamId') or '') == me
        now = bool(turn and turn['seat'] == s['seat'])
        if now:
            right = row(chip(_('DRIVING'), bg=COLOUR, fg=BG, va='c'), None if turn['ran'] else sp(10),
                        None if turn['ran'] else quiet(tab_id(TAB, 'cancel'), _('CANCEL'), va='c'), va='c')
        elif s.get('guest'):
            right = txt(_('needs an account: scan the code'), 16, 'medium', MUTED, va='c')
        elif s.get('driven'):
            right = txt(fmt_ms(s['totalMs']) if s.get('totalMs') else _('DNF') if s.get('status') else _('DRIVEN'), 20, 'bold', GOOD if s.get('totalMs') else SLOW, va='c')
        elif host or s.get('ready'):
            best = txt(_('best %s') % fmt_ms(s['totalMs']), 16, 'semi', SOFT, va='c', pad=[0, 0, 14, 0]) if s.get('totalMs') else None
            right = row(best, None if turn else primary(tab_id(TAB, 'drive', s['seat']), _('START  ›'), va='c'), va='c')
        else:
            right = txt(_('READY on their phone first'), 16, 'medium', MUTED, va='c')
        rows.append(box(row(txt(s.get('name') or '?', 22, 'bold', WHITE, va='c', fill=1), right, va='c'), bg=PANEL2, p=[18, 10, 14, 10], pad=[0, 6, 0, 0]))
    return box(col(kicker(_('Counts for everyone'), fg=COLOUR), txt(name, 40, 'bold', WHITE),
                   txt(_('Its stage is a secret until driven: whoever watches now has seen it before their own go.'), 17, 'semi', SLOW, wrap=True,
                       pad=[0, 4, 0, 6]) if o.get('hidden') else None,
                   txt(_('Not on any more today.'), 18, 'medium', MUTED) if o.get('over') else None, _hand(p), *rows,
                   link(tab_id(TAB, 'again'), _('Pick something else'), pad=[0, 16, 0, 0])), bg=PANEL, p=[26, 20, 26, 22])


def _hand(p):
    """Between two drivers: who is next, and that the game goes on by itself (party._hand_tick)."""
    who, go = p._hand_next()
    name = (who or {}).get('name')
    if not name:
        return None
    if go is None:
        return txt(_('Next: %s') % name, 22, 'bold', COLOUR, pad=[0, 8, 0, 4])
    return row(txt(_('%s takes over: on to the Service Park…') % name, 22, 'bold', COLOUR, va='c', fill=1), quiet(tab_id(TAB, 'hold'), _('HOLD'), va='c'),
               va='c', pad=[0, 8, 0, 4])


def park(ig):
    """Over the game's Service Park (ingameapp.stage_overlay): whose turn it is, to change seats before START STAGE."""
    p = _p(ig)
    t = getattr(p, 'turn', None)
    if p is None or ig._in_menus() or ig.app._on_stage():
        return None
    if isinstance(t, dict) and not t['ran']:
        what, name = dict(EVENTS).get(t['what'], ''), t['name']
        more = _('Their one go today, on their account.') if t['what'] in ('ss1', 'ss2') else _('The time goes on their account.')
    elif p.rally_at():
        ch = p.rally_at()['ch']
        what, name, more = 'SS%s' % ch.get('no'), ch.get('who') or '?', _('The damage stays: no repairs here.') if p.service() else None
    else:
        return None
    # (at the right edge, narrow: beside the game's own screens there, its CAR SERVICE and repairs, on a wide screen)
    card = box(col(kicker(_('Party') + ' · ' + what, fg=COLOUR), txt(name, 36, 'bold', WHITE, wrap=True, pad=[0, 2, 0, 0]),
                   txt(_('Change seats now, then START STAGE.'), 19, 'semi', SOFT, wrap=True, pad=[0, 4, 0, 0]),
                   txt(more, 16, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]) if more else None), bg=BG, a=0.9, p=[22, 16, 22, 18])
    return col(sp(fill=1), row(sp(fill=1), size(card, w=330), sp(w=40)), sp(h=130), fill=1)


# ---------------------------------------------------------------------- clicks
def click(ig, action, arg):
    p, m = _p(ig), ig.mem(TAB)
    if p is None:
        return
    d = p.party or {}
    seat = int(arg) if str(arg or '').isdigit() else None
    if action == 'new':
        m.clear()
        p.new()
    elif action == 'end':
        ig.ask(_('END THE PARTY'), [_('Nobody can drive here for the others any more. The results stay on the party\'s page.')], _('END THE PARTY'), p.end, safe=True)
    elif action == 'ok' and seat:
        p.act('ok', {'seat': seat})
    elif action == 'out' and seat:
        p.act('remove', {'seat': seat})
    elif action == 'remove' and seat:
        who = next((s.get('name') for s in d.get('seats') or [] if s['seat'] == seat), '?')
        ig.ask(_('REMOVE'), [_('%s leaves the party.') % who], _('REMOVE'), lambda: p.act('remove', {'seat': seat}), safe=True)
    elif action == 'add':
        name = (m.get('guest') or '').strip()
        if name:
            p.act('guest', {'name': name}, then=lambda: m.update(guest=''))
    elif action == 'n' and seat:
        m['n'] = seat
    elif action == 'damage':
        m['damage'] = arg
    elif action == 'owncar':
        m['car'] = None
    elif action == 'onecar':
        m['car_for'] = 'all'
    elif action == 'turncar':
        m['car_for'] = (d.get('turn') or {}).get('seat')
    elif action == 'nocar':
        m['car_for'] = None
    elif action == 'pick' and str(arg or '')[1:].isdigit():
        for_, m['car_for'] = m.get('car_for'), None
        cars = (getattr(getattr(ig.app, 'casual', None), 'options', None) or {}).get('cars') or []
        if int(arg[1:]) >= len(cars):
            return
        arg = cars[int(arg[1:])]['id']
        if for_ == 'all':
            m['car'] = arg
        elif for_:
            p.act('car', {'seat': for_, 'car': arg})
    elif action == 'rally':
        dmg = m.get('damage') or 'carry3'
        p.rally({'random': m.get('n') or 5, 'car': m.get('car'), 'damage': 'fresh' if dmg == 'fresh' else 'carry', 'repair': 3 if dmg == 'carry3' else 0})
    elif action == 'official':
        p.act('official', {'what': arg})
    elif action == 'again':
        stop = lambda: (p.let_go(), setattr(p, 'party', dict(p.party or {}, mode=None)))   # (picked anew: the server keeps the old one until then)
        r = d.get('rally') or {}
        if d.get('mode') == 'rally' and not r.get('over') and r.get('times'):
            ig.ask(_('Stop this rally?'), [_('Its times are gone once another one starts.')], _('STOP'), stop, safe=True)
        else:
            stop()
    elif action == 'start':
        p.start()
    elif action == 'skip':
        t = d.get('turn') or {}
        if t.get('skipped') or len((d.get('rally') or {}).get('queue') or []) < 2:
            ig.ask(_('SKIP TURN'), [_('%s misses this stage: a DNF.') % (t.get('name') or '?')], _('SKIP TURN'), lambda: p.act('skip', {'seat': t.get('seat')}), safe=True)
        else:
            p.act('skip', {'seat': t.get('seat')})
    elif action == 'drive' and seat:
        s = next((x for x in (d.get('official') or {}).get('seats') or [] if x['seat'] == seat), None)
        if s:
            once = not str((d.get('official') or {}).get('what') or '').startswith('tt')
            ig.ask(s.get('name') or '?', [_('Is %s at the wheel? This is their one go today, on their account.') % (s.get('name') or '?') if once else
                                          _('Is %s at the wheel? The time goes on their account.') % (s.get('name') or '?')], _('START'), lambda: p.drive_official(s))
    elif action == 'cancel':
        p.let_go()
    elif action == 'hold':
        p.hand = None


def text(ig, field, words):
    if field == 'guest':
        ig.mem(TAB)['guest'] = words
