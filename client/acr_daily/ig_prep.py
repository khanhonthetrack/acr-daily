"""DRIVE's set-up screen in the game (0.2, the user, 21 Nov 2026: "if you press DRIVE, then there is a selection window
regarding CAR, TYRES, LIVERY and start, just to keep the main menu clean"). DRIVE on a daily, a time trial or an event
opens it over the pages; START does what DRIVE did before (its questions, the stake, the in-game set-up).

    ig.prep = {'kind': 'daily' | 'tt' | 'event', 'key': the slot or the event's id}
"""
from . import gear, i18n, leagues, photos, settings
from .i18n import _
from .ingamekit import (BG, FG2, FOCUS, LINE2, MUTED, PANEL, PANEL2, SOFT, WHITE, banner, box, btn, col, kicker,
                        primary, quiet, row, size, sp, stack, tab_id, txt, picture)

TAB = 'prep'
W = 1180                                 # the screen's width (the page's middle)
TILE_W, TILE_H = 260, 146                # a livery's / a car's tile
PER_ROW = 4
COUNT_W = 34
ROW_H = 40                               # a tyre tab's row (its buttons' height, a little over)
CELL_W = 230                             # a compound's cell: name, ‹ count › (AUTO + 4 of them + pads: 1130 of W)
CELL_WIDE = 290                          # ...3 or fewer to a line: room for a longer name (Monte Carlo's "Asphalt-Schnee")
TYRES_PER_LINE = 4                       # (AUTO + 4 cells fit the screen's width; more go on a second line)


def _per_line(n):
    """Compounds on one line: all of them up to 4, else split evenly (6 -> 3 + 3)."""
    return n if n <= TYRES_PER_LINE else -(-n // 2)


def open_(ig, kind, key):
    ig.prep = {'kind': kind, 'key': key}
    ig.dialog = None


def _what(ig):
    """-> (title kicker, name, stage id for the banner, the car {id, name} or None, the event or None, its cars to pick)"""
    a, p = ig.app, ig.prep
    if p['kind'] == 'daily':
        ch = (a.dailies.get(p['key']) or {}).get('ch') or {}
        return (_('DAILY · SS%d') % p['key'], i18n.data(ch.get('menuName') or ch.get('track') or ''), ch.get('stageId'),
                {'id': ch.get('carId'), 'name': ch.get('car')} if ch.get('carId') else None, None, [])
    if p['kind'] == 'tt':
        ch = ((getattr(a, 'tt', None) or {}).get(p['key']) or {}).get('ch') or {}
        return (_('TIME TRIAL · TT%d') % p['key'], i18n.data(ch.get('menuName') or ch.get('track') or ''),
                ch.get('stageId'), {'id': ch.get('carId'), 'name': ch.get('car')} if ch.get('carId') else None, None, [])
    ev = a._league_event(p['key']) or {}
    entry = ev.get('entry') or {}
    car = (leagues.car_of(ev, entry.get('car')) if entry.get('car') else None) or a._league_car(ev)
    cars = [] if ev.get('car') or entry.get('status') else (ev.get('cars') or [])
    first = next((s.get('stageId') for s in ev.get('stages') or [] if s.get('stageId')), None)
    return (a._event_of(ev).upper(), ev.get('name') or '', first, car, ev, cars)


def tile(id_, pic, words, on, sub=None):
    """A picture tile with its words under it; the one picked outlined in white. id_ None: the same face, no button
    (the one car there is: nothing to press, 22 Nov 2026)."""
    face = stack(size(box(None, bg=PANEL2), w=TILE_W, h=TILE_H),
                 _pic(pic, TILE_W, TILE_H) if pic else txt(words, 18, 'bold', SOFT, al='c', va='c'))
    words_row = col(txt(words, 16, 'bold', WHITE if on else SOFT), txt(sub, 14, 'medium', MUTED) if sub else None,
                    pad=[2, 6, 2, 0])
    look = dict(bg='-', ol=WHITE if on else LINE2, olw=2 if on else 1, p=[6, 6, 6, 8], r=3)
    if id_ is None:
        return box(col(face, words_row), **look)
    return btn(id_, c=col(face, words_row), hov=PANEL2, foc=FOCUS, **look)


def _pic(src, w, h):
    # (a car's picture whole, as CHANGE CAR shows it; a livery's paint or a photo cut to fill the tile)
    return dict(t='img', src=src, w=w, h=h, fill_crop=not str(src).startswith('ue:car:'))


def _grid(tiles):
    rows = []
    for i in range(0, len(tiles), PER_ROW):
        rows.append(row(*[dict(t, pad=[0 if j == 0 else 12, 0, 0, 0]) for j, t in enumerate(tiles[i:i + PER_ROW])],
                        pad=[0, 0 if i == 0 else 12, 0, 0]))
    return col(*rows)


def surface_of(ig, kinds):
    """The surface whose tab is open: the one picked on this screen, else the first driven."""
    k = (ig.prep or {}).get('surface')
    return k if k in kinds else kinds[0]


def tyres(ig, ev):
    """TYRES: a tab for each surface the event is driven on, named with its stages (TARMAC · SS1, SS4), each its own
    set (gear.py; the user, 24 Nov 2026: "how many soft/wet for SS..., how many winter for SS..."). A surface with one
    compound (Sweden's snow) shows its tyres as they are, nothing to pick. -> [node]"""
    a = ig.app
    kinds = gear.surfaces(ev) if ev and ev.get('kind') != 'live' else []
    if not kinds:
        return [txt(_('The game picks them, the same for everyone.'), 17, 'medium', MUTED)]
    on = surface_of(ig, kinds)
    out = []
    if len(kinds) > 1:
        line = []
        for k in kinds:
            here = k == on
            mine = len(gear.compounds(ev, surface=k)) > 1 and gear.tyres_of(a.s, ev, surface=k)
            label = '%s · %s' % (i18n.data(gear.surface_name(k)).upper(),
                                 leagues.named(', '.join('SS%d' % n for n in gear.surface_stages(ev, k))))
            face = row(txt(label, 16, 'bold', WHITE if here else FG2, sp=60, va='c'),
                       # (the dot's room kept on every tab: a pick doesn't move the tabs after it)
                       size(box(None, bg=WHITE if mine else '-', r=1), w=6, h=6, va='c', pad=[8, 0, 0, 0]))
            line.append(btn(tab_id(TAB, 'tyretab', k), c=face, bg=PANEL2 if here else '-', hov=PANEL2, foc=FOCUS,
                            p=[14, 6, 14, 6], ol=LINE2 if here else None, pad=[0 if not line else 6, 0, 0, 0]))
        out.append(row(*line, pad=[0, 0, 0, 12]))
    rows_ = gear.compounds(ev, surface=on)
    # (each tab's content as tall as the others': switching tabs doesn't move the page, seen in the game 24 Nov 2026)
    if len(rows_) < 2:                         # (one compound, Sweden's snow: all of them, nothing to pick)
        out.append(size(row(txt(gear.NAMES.get(rows_[0], rows_[0]), 17, 'semi', SOFT, va='c'), sp(10),
                            size(txt('%d' % gear.tyres_total(ev, surface=on), 20, 'bold', WHITE, j=1, va='c'), w=COUNT_W, va='c')),
                        minh=ROW_H))
        out.append(txt(_('The only tyre here.'), 15, 'medium', MUTED, pad=[0, 6, 0, 0]))
        return out
    mine = gear.tyres_of(a.s, ev, surface=on)
    counts = mine or gear.start_counts(ev, on)
    auto = btn(tab_id(TAB, 'tyreauto', on), _('AUTO'), bg=WHITE if not mine else '-', hov=WHITE, foc=FOCUS,
               fg=BG if not mine else SOFT, hfg=BG, sz=16, f='bold', p=[16, 6, 16, 6], r=2,
               ol=None if not mine else LINE2, va='c')
    per = _per_line(len(rows_))
    cells = []
    for r in rows_:
        # (a cell as wide as the others: six compounds ran past the screen's edge, Snow cut off; the user, 26 Nov 2026)
        cells.append(size(row(txt(gear.NAMES.get(r, r), 17, 'semi', SOFT, va='c'), sp(fill=1),
                              quiet(tab_id(TAB, 'tyre', '%s:%s:-1' % (on, r)), '‹', p=[12, 4, 12, 4], va='c'),
                              size(txt('%d' % counts.get(r, 0), 20, 'bold', WHITE if mine else MUTED, j=1, va='c'),
                                   w=COUNT_W),
                              quiet(tab_id(TAB, 'tyre', '%s:%s:1' % (on, r)), '›', p=[12, 4, 12, 4], va='c'),
                              va='c'), w=CELL_W if per > 3 else CELL_WIDE, minh=ROW_H, pad=[26, 0, 0, 0]))
    lines = [row(*cells[i:i + per]) for i in range(0, len(cells), per)]
    tall = max(-(-len(gear.compounds(ev, surface=k)) // _per_line(len(gear.compounds(ev, surface=k))))
               for k in kinds)                  # (every tab as tall as the tallest: switching doesn't move the page)
    out.append(size(row(col(auto, va='t'), col(*lines)), minh=ROW_H * tall))
    out.append(txt(_('%d tyres in all') % gear.tyres_total(ev, surface=on), 15, 'medium', MUTED, pad=[0, 6, 0, 0]))
    tips = gear.loops(ev, on)                  # (a winter rally: the tyre for each loop, service park to service park)
    if tips:
        out.append(txt(_('For the weather: %s') % '  ·  '.join('%s %s' % (
            'SS%d' % x if x == y else 'SS%d-%d' % (x, y), gear.NAMES[r]) for x, y, r in tips), 15, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]))
    return out


SETUP_W = 362                            # a setup's button (three a line in the screen)
SETUPS_SHOWN = 5                         # the community's best for the car and stage, at most


def setup_options(ig, car, stage):
    """The setups DRIVE can put on the car (the user, 29 Nov 2026: "I didn't find where to load a setup, mine or
    public, to the car"): the car's own, the setup files saved here for that car (the player's own, a friend's), and
    the community's best for that car and stage (fetched once, in a thread) -> [{'key', 'title', 'sub'}]."""
    from . import setups
    from .liveries import stars_text
    from .setupsui import surface_of
    a, p = ig.app, ig.prep
    out = [{'key': 'own', 'title': _('YOUR OWN'), 'sub': _('the setup in your garage')}]
    try:
        files = [s for _path, s in setups.files() if s.get('car') == car['id'] and s.get('track') in (None, stage)]
    except Exception:
        files = []
    for i, s in enumerate(files[:3]):
        out.append({'key': 'file:%d' % i, 'title': s.get('title') or car['name'], 'sub': _('a file on this PC'),
                    'code': s.get('code'), 'setup': s})
    want = (car['id'], stage)
    if p.get('setups_for') != want and a.api.configured:
        p['setups_for'], p['setups'] = want, None
        import threading

        def go():
            try:
                got = a.api.setups(car=car['id'], track=stage, surface=surface_of(stage), sort='top') or []
            except Exception:
                got = []
            if p.get('setups_for') == want:
                p['setups'] = got
        threading.Thread(target=go, daemon=True).start()
    have = {o.get('code') for o in out if o.get('code')}
    for x in [x for x in p.get('setups') or () if x.get('code') not in have][:SETUPS_SHOWN]:
        who = (x.get('author') or {}).get('name') or '?'
        out.append({'key': 'pub:%s' % x['code'], 'title': x.get('title') or '?', 'code': x['code'],
                    'sub': '%s · %s' % (who, stars_text(x, glyphs=False))})
    return out


def setup_section(ig, car, stage):
    """SETUP: what DRIVE puts on the car, picked here -> [node]."""
    from . import setups
    picked = setups.picked(car['id'], stage)
    opts = setup_options(ig, car, stage)

    def on(o):
        if o['key'] == 'own':
            return picked is None
        return bool(picked) and ((o.get('code') and picked.get('code') == o['code']) or
                                 (not o.get('code') and picked.get('title') == o['title']))
    btns = [btn(tab_id(TAB, 'setup', o['key']), c=col(txt(o['title'], 17, 'bold', WHITE if on(o) else SOFT),
                                                      txt(o['sub'], 14, 'medium', MUTED, pad=[0, 2, 0, 0])),
                bg=PANEL2 if on(o) else '-', hov=PANEL2, foc=FOCUS, ol=WHITE if on(o) else LINE2, olw=2 if on(o) else 1,
                p=[14, 9, 14, 9], r=3, al='f') for o in opts]
    lines = [row(*[size(dict(b, pad=[0 if j == 0 else 12, 0, 0, 0]), w=SETUP_W) for j, b in enumerate(btns[i:i + 3])],
                 pad=[0, 0 if i == 0 else 10, 0, 0]) for i in range(0, len(btns), 3)]
    busy = ig.prep.get('setups') is None and ig.app.api.configured
    note = (_('Looking for the community\'s setups…') if busy else
            _('No shared setups for this car and stage yet. You can share yours under DOWNLOADS › SETUPS.') if len(opts) == 1
            else _('Put on the car by DRIVE. More, and sharing yours: DOWNLOADS › SETUPS.'))
    return [kicker(_('Setup'), pad=[0, 22, 0, 8]), col(*lines), txt(ig.prep.get('setup_msg') or note, 15, 'medium',
                                                                   MUTED, pad=[0, 8, 0, 0])]


def setup_click(ig, car, stage, key):
    """A setup picked on DRIVE's screen: setups.pick (DRIVE puts it on), or the car's own (unpick)."""
    from . import setups
    a, p = ig.app, ig.prep
    opts = {o['key']: o for o in setup_options(ig, car, stage)}
    o = opts.get(key)
    if o is None:
        return
    if key == 'own':
        setups.unpick(car['id'], stage)
        setups.unpick(car['id'], None)
        p['setup_msg'] = _('DRIVE keeps the setup in your garage.')
        return
    if o.get('setup'):                           # (a file here: its settings with it)
        setups.pick(o['setup'], stage)
        p['setup_msg'] = _('%s: DRIVE puts it on.') % o['title']
        return
    p['setup_msg'] = _('Getting %s…') % o['title']
    import threading

    def go():
        try:
            d = a.api.setup(o['code'])
            setups.pick({'car': car['id'], 'title': o['title'], 'code': o['code'], 'setup': d['data']}, stage)
            p['setup_msg'] = _('%s: DRIVE puts it on.') % o['title']
        except Exception as e:
            p['setup_msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


def page(ig):
    a = ig.app
    head, name, stage_id, car, ev, cars = _what(ig)
    out = [stack(banner(stage_id, W, 220, picture(photos.for_stage(stage_id), W, 220)), col(sp(h=1, fill=1), txt(head, 15, 'bold', WHITE, sp=120, sh=True),
                                                txt(name.upper(), 34, 'bold', WHITE, sh=True, wrap=True),
                                                pad=[26, 18, 26, 18], al='f', va='f'))]
    body = []
    # CAR
    body.append(kicker(_('Car'), pad=[0, 0, 0, 8]))
    if cars:
        cur = (car or {}).get('name')
        body.append(_grid([tile(tab_id(TAB, 'car', i), 'ue:car:%s' % c.get('id'),
                                c['name'], c['name'] == cur) for i, c in enumerate(cars)]))
    elif car:
        body.append(_grid([tile(None, 'ue:car:%s' % car['id'], car['name'], True)]))
    # TYRES
    body.append(kicker(_('Tyres'), pad=[0, 22, 0, 8]))
    body += tyres(ig, ev)
    # SETUP (before the liveries: under their long grid it went unseen, 29 Nov 2026)
    if car:
        body += setup_section(ig, car, stage_id)
    # LIVERY
    if car:
        picked = gear.livery_of(a.s, car['id'])
        opts = [('', _('GARAGE'))] + gear.choices(car['id'])           # (the garage's own livery)
        body.append(kicker(_('Livery'), pad=[0, 22, 0, 8]))
        body.append(_grid([tile(tab_id(TAB, 'livery', i), gear.preview(car['id'], n, TILE_W, TILE_H) if n else None,
                                words, (n or None) == picked)
                           for i, (n, words) in enumerate(opts)]))
    # START
    body.append(row(primary(tab_id(TAB, 'start'), _('START  ›'), p=[40, 12, 40, 12]), sp(14),
                    quiet(tab_id(TAB, 'back'), _('BACK'), va='c'), pad=[0, 28, 0, 0]))
    out.append(box(col(*body), bg=PANEL, p=[26, 22, 26, 26]))
    return row(sp(fill=1), size(col(*out), w=W), sp(fill=1))


def click(ig, action, arg):
    a, p = ig.app, ig.prep
    if not p:
        return
    _head, _name, _stage, car, ev, cars = _what(ig)
    if action == 'back':
        ig.prep = None
    elif action == 'car' and arg is not None and ev:
        try:
            a._pick_car(ev, cars[int(arg)]['name'])
        except (ValueError, IndexError, KeyError):
            pass
    elif action == 'tyre' and arg and ev:
        parts = arg.split(':')                   # ('<surface>:<row>:<±1>')
        k, r, d = parts if len(parts) == 3 else [''] + parts[-2:]
        gear.step_tyres(a.s, ev, r, 1 if d == '1' else -1, surface=k or None)
    elif action == 'tyretab' and arg:
        p['surface'] = arg
    elif action == 'tyreauto' and ev:
        gear.auto_tyres(a.s, ev, surface=arg or None)
    elif action == 'livery' and arg is not None and car:
        opts = [''] + [n for n, _w in gear.choices(car['id'])]
        try:
            name = opts[int(arg)]
        except (ValueError, IndexError):
            return
        if name:
            gear.pick_livery(a.s, car['id'], name)
        else:
            (a.s.get('carLivery') or {}).pop(car['id'], None)
            settings.save(a.s)
    elif action == 'setup' and arg and car:
        setup_click(ig, car, _stage, arg)
    elif action == 'start':
        if cars and not car:
            ig.say(_('Pick your car'), [_('Pick one of the cars first.')])
            return
        ig.prep = None
        kind, key = p['kind'], p['key']
        if kind == 'daily':
            from . import ig_daily
            ig_daily.ask_drive(ig, key)
        elif kind == 'tt':
            from . import ig_tt
            ig_tt.ask_drive(ig, key)
        else:
            from . import ig_comp
            ig_comp.drive(ig, key)
