"""MULTIPLAYER > PARTY in the game (ingamekit.py says how a page is made): the host's side of a hotseat party (party.py).
Tiles with pictures, one question at a time (the user, 17 Dec 2026: "the menu looks confusing": the rally's settings and the
official events were on one page, as rows of small buttons).

    no party     what it is, NEW PARTY
    open         what to drive: PARTY RALLY, or an OFFICIAL MODE: DAILY SS1, DAILY SS2, the CODRIVER DAILY, TIME TRIAL 1 and 2, each
                 with its stage, its car and what it costs; beside it who is in (LET IN, a guest's name) and the QR to join
    PARTY RALLY  its settings: how many stages, the car, the damage
    a rally      whose turn, START, SKIP TURN; the standings
    an event     each driver's line: READY on their phone, START, their result"""
from . import ig_casual, i18n, photos
from .i18n import _, n_
from .ingamekit import (ACC, BAD, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SLOW, SOFT, WHITE, banner, box, btn, chip, col, edit, img,
                        kicker, line_row, link, picture, primary, quiet, row, size, sp, stack, stage_name, tab_id, txt)
from .judge import fmt_ms

TAB = 'party'
COLOUR = 'FF9F0A'
PEOPLE_W, GAP = 430, 14
W = PAGE_W - PEOPLE_W - 38       # the page's own column, beside who is in (and the scroll bar)
HERO_H = 240                     # the banner on top, the same on every page (the user, 17 Dec 2026)
STAGES = (3, 5, 8, 12)
DAMAGE = (('carry3', _('DAMAGE STAYS'), _('A service every 3 stages'), 'greece'), ('carry0', _('DAMAGE STAYS'), _('No service at all'), 'wales'),
          ('fresh', _('FRESH CAR'), _('A new one on every stage'), 'dailies'))
EVENTS = {'ss1': _('DAILY SS1'), 'ss2': _('DAILY SS2'), 'cp': _('CODRIVER DAILY'), 'tt1': _('TIME TRIAL 1'), 'tt2': _('TIME TRIAL 2')}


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
    mode = None if ig.mem(TAB).get('again') else d.get('mode')     # (DRIVE SOMETHING ELSE: the server keeps the old one until another is picked)
    left = (_rally(ig, p, d) if mode == 'rally' else _official(ig, p, d) if mode == 'official' else
            _settings(ig) if ig.mem(TAB).get('view') == 'rally' else _pick(ig))
    return col(note, row(size(left, w=W), sp(24), size(_people(ig, p, d), w=PEOPLE_W), al='f'))


# ---------------------------------------------------------------------- the pieces
def _over(pic, w, h, *words, veil=0.0):
    """A picture w x h with words on it, at its foot."""
    return size(stack(pic, size(box(None, bg='000000', a=veil), w=w, h=h) if veil else None, col(*words, pad=[24, 18, 24, 18], al='f', va='f')), w=w, h=h, clip=True)


def _tile(id_, w, h, pic, title, *lines, badge=None, sz=32, veil=0.0, **o):
    """A picture to press: its name and a line or two at its foot, what it costs in the corner; a red frame under the mouse."""
    face = _over(pic, w - 6, h - 6, row(sp(fill=1), chip(badge[0], bg=badge[1], fg=badge[2])) if badge else None, sp(h=1, fill=1),
                 txt(title, sz, 'bold', WHITE, sp=20, sh=True), *[txt(x, 17, 'semi', SOFT, sh=True, pad=[0, 2, 0, 0]) for x in lines if x], veil=veil)
    return btn(id_, c=face, bg=BG, hov=ACC, p=[3, 3, 3, 3], **o)


def _choice(action, arg, w, h, pic, title, sub, on):
    """One of a setting's choices, a picture with its words in the middle (the user, 17 Dec 2026: at the side "it looks sloppy"):
    in a white frame when it is the one, the others darker."""
    face = _over(pic, w - 6, h - 6, sp(h=1, fill=1), txt(title, 28, 'bold', WHITE, j=1, al='c', sh=True),
                 txt(sub, 17, 'semi', SOFT, j=1, al='c', sh=True, pad=[0, 2, 0, 0]), sp(h=1, fill=1), veil=0.35 if on else 0.6)
    return btn(tab_id(TAB, action, arg), c=face, bg=WHITE if on else BG, hov=WHITE if on else ACC, p=[3, 3, 3, 3])


def _number(n, w, h, on):
    return size(btn(tab_id(TAB, 'n', n), str(n), bg=WHITE if on else PANEL2, hov=WHITE if on else LINE2, fg=BG if on else WHITE, hfg=BG if on else WHITE, sz=30,
                    f='bold', r=2, p=[0, 0, 0, 0], al='f', va='f'), w=w, h=h)


def _spread(nodes):
    out = []
    for n in nodes:
        out += ([sp(GAP)] if out else []) + [n]
    return row(*out)


def _across(n):
    return int((W - GAP * (n - 1)) / n)


def _stage_of(ig, what):
    """(the app's challenge of an official event, or None: not here yet, or a secret)."""
    a = ig.app
    held = (getattr(a, 'dailies', None) if what in ('ss1', 'ss2') else getattr(a, 'tt', None) if what in ('tt1', 'tt2') else None) or {}
    return (held.get(int(what[2])) or {}).get('ch') if what != 'cp' else None


def _picture(ig, what, w, h):
    ch = _stage_of(ig, what) or {}
    photo = picture(photos.for_stage(ch) or {'cp': 'codriver', 'ss1': 'dailies', 'ss2': 'dailies'}.get(what, 'tt'), w, h)
    return banner(ch.get('stageId'), w, h, photo)


def _facts(ig, what):
    """(line, line, (badge)) for an official event: where, in what, and what a go costs."""
    free = (_('FREE'), GOOD, BG)
    if what == 'cp':
        return _('One drives, one reads the notes'), _('The stage is a secret until driven'), free
    ch = _stage_of(ig, what) or {}
    c = getattr(ig.app, 'credits', None)
    on = isinstance(c, dict) and c.get('enabled')
    stake, fee = (ch.get('wager') or {}).get('stake'), ch.get('fee')
    cost = (_('STAKE %d') % stake, COLOUR, BG) if on and stake else (_('ENTRY %d') % fee, COLOUR, BG) if on and fee else free
    return stage_name(ch) if ch else '', ' · '.join(x for x in (i18n.data(ch.get('rally') or ''), ch.get('car')) if x), cost


# ---------------------------------------------------------------------- the pages
def _start(p):
    steps = ((_('NEW PARTY'), _('On this PC, for up to 8 players')), (_('EVERYONE JOINS'), _('Players scan the QR code with their phone, or you '
                                                                                            'enter their name')),
             (_('TAKE TURNS'), _("A custom rally or today's dailies")))
    w = int((PAGE_W - 2 * GAP) / 3)
    cards = [box(size(col(txt(str(i + 1), 34, 'bold', COLOUR, j=1, al='c'), txt(a, 22, 'bold', WHITE, j=1, al='c', pad=[0, 2, 0, 0]),
                          txt(b, 17, 'medium', SOFT, wrap=True, j=1, al='c', pad=[0, 4, 0, 0])),
                      w=w - 48, h=160), bg=PANEL, p=[24, 18, 24, 18]) for i, (a, b) in enumerate(steps)]
    return col(_over(img(picture('community', PAGE_W, HERO_H), PAGE_W, HERO_H), PAGE_W, HERO_H, sp(h=1, fill=1), kicker(_('Party'), fg=COLOUR),
                     txt(_('TAKE TURNS ON THIS PC'), 48, 'bold', WHITE, sh=True)),
               sp(h=GAP), _spread(cards), primary(tab_id(TAB, 'new'), _('PLEASE WAIT…') if p.busy else _('NEW PARTY  ›'), al='l', pad=[0, 24, 0, 0]))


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
    qr = row(img(path, 170, 170), sp(16), col(txt(_('Scan to join'), 20, 'bold', WHITE, wrap=True), txt(_('Sign in on the phone to save results to your '
                                                                                                          'account.'), 15,
                                                                                            'medium', SOFT, wrap=True, pad=[0, 4, 0, 8]),
                                              txt(d.get('code') or '', 24, 'bold', WHITE, sp=160), fill=1), pad=[0, 16, 0, 0]) if path else None
    return box(col(row(kicker(n_('%d driver', '%d drivers', len(d.get('seats') or [])) % len(d.get('seats') or []), fg=COLOUR), sp(fill=1),
                       link(tab_id(TAB, 'end'), _('END THE PARTY')), va='c'), *rows, guest, qr), bg=PANEL, p=[20, 16, 20, 20])


def _car_name(ig, car):
    o = getattr(getattr(ig.app, 'casual', None), 'options', None) or {}
    return next((c['name'] for c in o.get('cars') or [] if c['id'] == car), None)


def _pick(ig):
    """What to drive: a tile each."""
    two, three = _across(2), _across(3)
    here = [w for w in EVENTS if w in ('ss1', 'ss2', 'cp') or _stage_of(ig, w)]    # (a time trial not on this week: no tile)

    def tile(what, w, h, sz):
        a, b, cost = _facts(ig, what)
        return _tile(tab_id(TAB, 'official', what), w, h, _picture(ig, what, w - 6, h - 6), EVENTS[what], a, b, badge=cost, sz=sz,
                     veil=0.3 if what == 'cp' else 0.0)
    return col(_tile(tab_id(TAB, 'setup'), W, HERO_H, img(picture('community', W - 6, HERO_H - 6), W - 6, HERO_H - 6), _('PARTY RALLY'),
                     _('A custom rally: players drive each stage in turn, starting with the last in the standings'), sz=40),
               row(kicker(_('Official modes'), fg=COLOUR, va='c'), sp(14), txt(_('Each on their own account: their place on the board, their credits'), 16, 'medium', FG2, va='c'),
                   va='c', pad=[0, 20, 0, 10]),
               _spread([tile(w, two, 250, 32) for w in here[:2]]), sp(h=GAP), _spread([tile(w, three, 210, 26) for w in here[2:]]))


def _settings(ig):
    """PARTY RALLY: its settings, START THE RALLY."""
    m = ig.mem(TAB)
    n, dmg, car = m.get('n') or 5, m.get('damage') or 'carry3', m.get('car')
    head = lambda s: kicker(s, fg=COLOUR, pad=[0, 18, 0, 8])      # noqa: E731
    cut = lambda key, w, h: img(picture(key, w - 6, h - 6), w - 6, h - 6)      # noqa: E731
    two, three, h = _across(2), _across(3), 126
    one = stack(size(box(None, bg=PANEL2), w=two - 6, h=h - 6), row(sp(w=two - 206), img('ue:car:%s' % car, 190, h - 6))) if car else cut('h2h', two, h)
    return col(_over(img(picture('community', W, HERO_H), W, HERO_H), W, HERO_H, sp(h=1, fill=1), txt(_('PARTY RALLY'), 40, 'bold', WHITE, sh=True)),
               head(_('How many stages')), _spread([_number(x, _across(len(STAGES)), 64, x == n) for x in STAGES]),
               head(_('The car')), _spread([_choice('onecar', None, two, h, one, _('ONE CAR FOR ALL'), _car_name(ig, car) or _('Pick it'), bool(car)),
                                            _choice('owncar', None, two, h, cut('community', two, h), _('EACH THEIR OWN'), _('Everyone picks before their first stage'), not car)]),
               head(_('The damage')), _spread([_choice('damage', k, three, h, cut(photo, three, h), a, b, k == dmg) for k, a, b, photo in DAMAGE]),
               row(primary(tab_id(TAB, 'rally'), _('START THE RALLY  ›')), sp(12), quiet(tab_id(TAB, 'back'), _('BACK'), va='c'), va='c', pad=[0, 24, 0, 0]))


def _cars(ig, p):
    """The cars, with the game's pictures of them: for everyone, or for one driver's turn."""
    cs = getattr(ig.app, 'casual', None)
    if cs is not None and cs.options is None:
        cs.refresh()
    o = getattr(cs, 'options', None) or {}
    cars, now, per = o.get('cars') or [], ig.mem(TAB).get('car'), 6
    w = int((PAGE_W - 14 - GAP * (per - 1)) / per)

    def card(i, c):
        face = col(size(stack(size(box(None, bg=PANEL2), w=w - 6, h=150), img('ue:car:%s' % c['id'], w - 6, 150),
                              col(row(sp(fill=1), chip(c['cls'], bg=LINE2, fg=SOFT)), pad=[0, 8, 8, 0], al='f', va='f') if c.get('cls') else None), w=w - 6, h=150),
                   box(size(txt(c['name'], 16, 'bold', WHITE, wrap=True), w=w - 34, h=52, clip=True), bg=PANEL, p=[14, 6, 14, 4]))
        return btn(tab_id(TAB, 'pick', 'p%d' % i), c=face, bg=WHITE if c['id'] == now else BG, hov=ACC, p=[3, 3, 3, 3])
    rows = [_spread([card(i, c) for i, c in list(enumerate(cars))[k:k + per]]) for k in range(0, len(cars), per)]
    return col(row(txt(_('PICK A CAR'), 34, 'bold', WHITE, va='c'), sp(fill=1), quiet(tab_id(TAB, 'nocar'), _('CANCEL'), va='c'), va='c', pad=[0, 0, 0, 14]),
               *([x for r in rows for x in (r, sp(h=GAP))] or [txt(_('Loading…'), 18, 'medium', MUTED)]))


def _rally(ig, p, d):
    r, t = d.get('rally') or {}, d.get('turn')
    stage = next((s for s in r.get('stages') or [] if s.get('no') == r.get('no')), {})
    if r.get('over'):
        w = (r.get('standings') or [{}])[0]
        top = _over(img(picture('community', W, HERO_H), W, HERO_H), W, HERO_H, sp(h=1, fill=1), kicker(_('Final standings'), fg=COLOUR),
                    txt(_('%s WINS') % str(w.get('name') or '?').upper(), 50, 'bold', WHITE, sh=True),
                    row(primary(tab_id(TAB, 'again'), _('ANOTHER MODE  ›')), pad=[0, 12, 0, 0]))
    else:
        place = ' · '.join(x for x in ('SS%s / %d' % (r.get('no'), len(r.get('stages') or [])), i18n.data(stage.get('name') or ''),
                                       i18n.data(stage.get('rally') or ''), '%.1f km' % (stage['lengthM'] / 1000) if stage.get('lengthM') else None,
                                       i18n.data(stage.get('weatherLabel') or '')) if x)
        then = [q.get('name') or '?' for q in (r.get('queue') or [])[1:]]
        wait = p.unsent or p.busy
        go = (primary(tab_id(TAB, 'turncar'), _('PICK A CAR  ›')) if (t or {}).get('needsCar') else
              primary(tab_id(TAB, 'start'), _('PLEASE WAIT…') if wait else _('START  ›')))
        h = HERO_H
        pic = banner(stage.get('stageId'), W, h, picture(photos.for_stage(stage) or 'community', W, h))
        top = _over(pic, W, h, row(kicker(place, fg=COLOUR, va='c'), sp(fill=1), chip(_('SERVICE: A REPAIRED CAR'), bg=GOOD, fg=BG) if stage.get('service') else None, va='c'),
                    sp(h=1, fill=1), txt(_("%s'S TURN") % str((t or {}).get('name') or '?').upper(), 48, 'bold', WHITE, sh=True),
                    row(go, sp(12), quiet(tab_id(TAB, 'skip'), _('LAST CHANCE: SKIP = DNF') if (t or {}).get('skipped') else _('SKIP TURN'), bg=PANEL), sp(16),
                        txt(' · '.join(x for x in (_('Then: %s') % ', '.join(then) if then else '', _('Last: %s') % p.said if p.said else '') if x), 17, 'semi', SOFT,
                            va='c', wrap=True, sh=True, fill=1) if then or p.said else None, va='c', pad=[0, 12, 0, 0]), veil=0.35)
    rows = [line_row(row(size(txt(str(x['place']), 19, 'bold', COLOUR if x['place'] == 1 else MUTED, j=2), w=36), sp(16),
                         txt(x.get('name') or '?', 19, 'bold', WHITE, fill=1), txt(n_('%d DNF', '%d DNFs', x['dnfs']) % x['dnfs'], 15, 'semi', SLOW) if x.get('dnfs') else None,
                         sp(18), txt(fmt_ms(x['totalMs']), 19, 'semi', SOFT, j=2), size(txt('+' + fmt_ms(x['gapMs']) if x.get('gapMs') else '', 17, 'medium', MUTED, j=2), w=130),
                         va='c'), str(x.get('steamId') or '') == str(ig.app.s.get('steamId') or '-'), fid='party:place:%d' % i)
            for i, x in enumerate(r.get('standings') or []) if x.get('stages')]
    table = box(col(kicker(_('After SS%d') % (len(r['standings'][0]['stages']))), *rows), bg=PANEL, p=[24, 16, 24, 18], pad=[0, 18, 0, 0]) if rows else None
    return col(top, _hand(p), table, None if r.get('over') else quiet(tab_id(TAB, 'again'), _('CHOOSE ANOTHER MODE'), al='l', pad=[0, 18, 0, 0]))


def _official(ig, p, d):
    o = d.get('official') or {}
    what, turn = o.get('what'), p.turn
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
    a, b, cost = _facts(ig, what)
    h = HERO_H
    top = _over(_picture(ig, what, W, h), W, h, row(sp(fill=1), chip(cost[0], bg=cost[1], fg=cost[2])), sp(h=1, fill=1),
                txt(EVENTS.get(what, ''), 44, 'bold', WHITE, sh=True), txt(' · '.join(x for x in (a, b) if x), 18, 'semi', SOFT, sh=True))
    return col(top, txt(_('Anyone watching will see the stage before their own attempt.'), 17, 'semi', SLOW, wrap=True, pad=[0, 12, 0, 0]) if o.get('hidden') else None,
               txt(_('No longer available today.'), 18, 'medium', MUTED, pad=[0, 12, 0, 0]) if o.get('over') else None, _hand(p), sp(h=8), *rows,
               quiet(tab_id(TAB, 'again'), _('CHOOSE ANOTHER MODE'), al='l', pad=[0, 18, 0, 0]))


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
        what, name = EVENTS.get(t['what'], ''), t['name']
        more = _('Counts as their one attempt today, on their account.') if t['what'] in ('ss1', 'ss2') else _('The time goes on their account.')
    elif p.rally_at():
        ch = p.rally_at()['ch']
        what, name, more = _('RALLY SS%s') % ch.get('no'), ch.get('who') or '?', _('The damage stays: no repairs here.') if p.service() else None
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
        ig.ask(_('END THE PARTY'), [_('The other players can no longer drive on this PC. The results remain on '
                                      "the party's page.")], _('END THE PARTY'), p.end, safe=True)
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
    elif action == 'setup':
        m['view'] = 'rally'
    elif action == 'back':
        m['view'] = None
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
        dmg, m['view'], m['again'] = m.get('damage') or 'carry3', None, None
        p.rally({'random': m.get('n') or 5, 'car': m.get('car'), 'damage': 'fresh' if dmg == 'fresh' else 'carry', 'repair': 3 if dmg == 'carry3' else 0})
    elif action == 'official':
        m['again'] = None
        p.act('official', {'what': arg})
    elif action == 'again':
        stop = lambda: (p.let_go(), m.update(again=True, view=None))
        r = d.get('rally') or {}
        if d.get('mode') == 'rally' and not r.get('over') and r.get('times'):
            ig.ask(_('Stop this rally?'), [_('Its times are deleted when another rally starts.')], _('STOP'), stop, safe=True)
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
            ig.ask(s.get('name') or '?', [_('Is %s ready to drive? This counts as their one attempt today, on '
                                            'their account.') % (s.get('name') or '?') if once else
                                          _('Is %s ready to drive? The time is saved to their account.') % (s.get('name') or '?')], _('START'), lambda: p.drive_official(s))
    elif action == 'cancel':
        p.let_go()
    elif action == 'hold':
        p.hand = None


def text(ig, field, words):
    if field == 'guest':
        ig.mem(TAB)['guest'] = words
