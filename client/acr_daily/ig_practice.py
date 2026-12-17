"""PRACTICE in the game (the user, 17 Dec 2026: "For career tile just write coming soon. Create a new tile called
practice. Make 2 tiles. One is licences. One is the school."): two tiles, LICENCES (ig_career.py's licences page, as
before) and the SCHOOL, SAPPORO TEINE RALLY SCHOOL (uzu's, school.py): its own mode, not a stage of the dailies.

The SCHOOL page: what it is, whether it is in the game (school.state), how far its install is (the app's DOWNLOADS >
TRACKS does it: downloading only in the app, the user 16 Dec 2026), START (the school's own card on the game's PROFILE
page pressed by the mod: its entry picker, the car and the tyres, then the school), WATCH (the others driving freely
there, FREE CAM first: watch.py's kind 'school') and who is driving freely there now (the live relay)."""
from . import school as school_mod
from .i18n import _
from .ingamekit import (ACC, ACC_TEXT, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, SOFT, WHITE, bar, box, btn, chip, col, img,
                        kicker, link, picture, primary, row, size, sp, stack, tab_id, txt)

TAB = 'practice'
MENU_H = 520
HERO_H = 300
BLACK = '000000'
SIDE_W = 640                           # the SCHOOL page's right column: its state, START, WATCH, who is there


def _mem(ig):
    return ig.mem(TAB)


def _school(ig):
    try:
        return school_mod.of(ig.app)
    except Exception:
        return None


def opened(ig):
    lc = getattr(ig.app, 'licences', None)
    if lc is not None:
        try:
            lc.refresh(force=True)
        except Exception:
            pass
    sc = _school(ig)
    if sc is not None and _mem(ig).get('sub') == 'school':
        sc.refresh_who()


# ---------------------------------------------------------------------- the two tiles
def _face(photo, kick, title, lines, chip_words, chip_bg, w):
    pic = picture(photo, w, MENU_H)
    back = img(pic, w, MENU_H) if pic else size(box(None, bg=BLACK), w=w, h=MENU_H)
    words = col(row(chip(chip_words, fg=BG, bg=chip_bg), sp(fill=1)),
                sp(h=1, fill=1),
                txt(kick, 16, 'bold', ACC_TEXT, sp=240, sh=True),
                txt(title, 60, 'bold', WHITE, sh=True),
                *[txt(x, 18, 'semi', SOFT, wrap=True, sh=True, pad=[0, 4, 0, 0]) for x in lines if x],
                pad=[30, 24, 30, 26], al='f', va='f')
    return stack(back, words)


def menu(ig):
    w = int((PAGE_W - 24) / 2)
    lc = getattr(ig.app, 'licences', None)
    held = None
    try:
        held = lc.current() if lc is not None else None
    except Exception:
        held = None
    if held:
        state = _('YOUR LICENCE: %s') % str(held.get('name') or '').upper() + (' · ' + _('GOLD') if held.get('gold') else '')
    else:
        state = _('NO LICENCE YET: START WITH ROOKIE')
    lic = _face('career-licence', _('PRACTICE'), _('LICENCES'),
                [_('Five licences, Rookie to World: 75 short tests, one thing to learn each, a medal on every test of a '
                   'licence to earn it.'), state], _('OPEN · BETA'), WHITE, w)
    sc = _school(ig)
    st = sc.state() if sc is not None else 'none'
    school_state = {'ready': _('IN THE GAME: CLICK TO DRIVE'), 'update': _('UPDATE READY: CLICK TO DRIVE'), 'broken': _('INSTALL AGAIN')}.get(
        st, _('NOT INSTALLED'))
    # (COMING SOON unless this player has it: in the game, or its zip from the private link on this PC; the user, 17
    # Dec 2026: "just write COMING SOON. But if someone actually has the zip from google drive they can click it")
    open_ = soon_open(sc)
    if open_:
        sch = _face('school-uzu', _('PRACTICE'), _('SCHOOL'),
                    [_('SAPPORO TEINE RALLY SCHOOL by %s: lessons with cones and an instructor, and free driving with '
                       'everyone in it.') % school_mod.AUTHOR, school_state],
                    _('NEW') if st in ('ready', 'update') else school_state, WHITE if st == 'ready' else 'FFD60A', w)
    else:
        sch = _face('school-uzu', _('PRACTICE'), _('SCHOOL'), [_('Coming soon')], _('COMING SOON'), 'A1A1AA', w)
    # (the user, 17 Dec 2026: "why we need another page in acr daily to open the school instead of directly going
    # there": the tile starts the school when it can; WATCH and the boards are the small buttons under it)
    tiles = row(btn(tab_id(TAB, 'sub', 'licences'), c=lic, bg=BG, hov=ACC, p=[3, 3, 3, 3], fill=1),
                sp(24),
                btn(tab_id(TAB, 'go' if open_ else 'soon', 'school'), c=sch, bg=BG, hov=ACC, p=[3, 3, 3, 3], fill=1), va='t')
    if st not in ('ready', 'update'):
        return tiles
    small = dict(bg=BLACK, hov=ACC, fg=WHITE, hfg=WHITE, sz=16, f='bold', sp=60, p=[18, 7, 18, 7], ol=LINE2)
    under = row(sp(w + 30), btn(tab_id(TAB, 'tv'), _('WATCH  ›'), **small), sp(12),
                btn(tab_id(TAB, 'sub', 'school'), _('BOARDS AND INFO  ›'), **small), sp(fill=1), va='c', pad=[0, 12, 0, 0])
    return col(tiles, under)


def soon_open(sc):
    """The SCHOOL for this player (school.School.unlocked), else COMING SOON."""
    try:
        return bool(sc is not None and sc.unlocked())
    except Exception:
        return False


# ---------------------------------------------------------------------- the SCHOOL
def _hero(ig):
    pic = picture('school-uzu', PAGE_W, HERO_H)
    back = img(pic, PAGE_W, HERO_H) if pic else size(box(None, bg=BLACK), w=PAGE_W, h=HERO_H)
    words = col(txt(_('PRACTICE') + '  ·  ' + _('SCHOOL'), 16, 'bold', ACC_TEXT, sp=240, sh=True),
                sp(h=1, fill=1),
                txt(school_mod.NAME, 62, 'bold', WHITE, sh=True),
                txt(_('By %s · Hokkaido, Japan · its own mode: nothing here counts for the dailies') % school_mod.AUTHOR,
                    18, 'semi', SOFT, sh=True, pad=[0, 4, 0, 0]),
                pad=[34, 24, 34, 22], al='f', va='f')
    return size(stack(back, words), w=PAGE_W, h=HERO_H, pad=[0, 0, 0, 18])


def _about():
    lines = [
        (_('LESSONS'), _("Short lessons on the school's own ground: cones, gates and an instructor's run to beat. Your "
                         "best runs and medals are kept by the school.")),
        (_('FREE DRIVE'), _('Drive anywhere in the school, with no clock. Everyone driving freely there sees each '
                            "other's cars live, as ghost cars: a hangout. In a lesson you are on your own.")),
        (_('WATCH'), _('Watch the others drive freely there, from their car or with FREE CAM: fly around with the '
                       'mouse and W A S D, names over every car.')),
        (_('HOW IT GETS IN'), _("The stage is put together on your PC from your own game files (about a minute), with "
                                "the school's own mod. Nothing of the game is downloaded.")),
    ]
    out = []
    for i, (head, words) in enumerate(lines):
        out.append(col(kicker(head, fg=ACC_TEXT), txt(words, 18, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]),
                       pad=[0, 0 if i == 0 else 18, 0, 0]))
    out.append(txt(_('Stage and school: %s. Built with the ACR Extra Stages kit (MIT / Apache-2.0) and retoc (MIT). '
                     'A fan-made mod: not made or endorsed by the game\'s makers.') % school_mod.AUTHOR,
                   14, 'medium', MUTED, wrap=True, pad=[0, 22, 0, 0]))
    return col(*out)


def _status(ig, sc):
    """The right column: in the game or not, the install's progress, START / WATCH, who is driving freely now."""
    a = ig.app
    st = sc.state() if sc is not None else 'none'
    parts = []
    if sc is not None and sc.busy:
        parts += [kicker(_('Installing'), fg=GOOD), txt(sc.busy, 20, 'semi', WHITE, wrap=True, pad=[0, 6, 0, 10]),
                  bar(sc.frac or 0.0, SIDE_W - 48, 10)]
    elif st in ('ready', 'update'):
        parts += [kicker(_('In the game'), fg=GOOD),
                  txt(_("Start it here: the school's own screen asks for the car and the tyres, then you are there."),
                      17, 'medium', FG2, wrap=True, pad=[0, 6, 0, 14]),
                  row(primary(tab_id(TAB, 'start'), _('START  ›')), sp(14),
                      btn(tab_id(TAB, 'tv'), _('WATCH  ›'), bg=BLACK, hov=ACC, fg=WHITE, hfg=WHITE, sz=20, f='bold',
                          sp=60, p=[28, 10, 28, 10], ol=LINE2), va='c')]
        if st == 'update':
            parts.append(row(txt(_('A newer school is ready.'), 16, 'semi', 'FFD60A'), sp(12),
                             link(tab_id(TAB, 'get'), _('UPDATE IN THE APP  ›')), va='c', pad=[0, 14, 0, 0]))
    else:
        why = {'broken': _('The game was updated, or files of the school are gone: install it again.')}.get(
            st, _('Not in your game yet.'))
        have = school_mod.available()
        parts += [kicker(_('Not installed') if st == 'none' else _('Install again'), fg='FFD60A'),
                  txt(why, 18, 'semi', WHITE, wrap=True, pad=[0, 6, 0, 6]),
                  # (its package is shared by link only: the player downloads it into Downloads, the app finds it there)
                  txt(_('About two minutes, with the game closed. 6 GB free needed on the game\'s drive while it is made.')
                      if have else _('Its package is shared by link only: download %s from the link you were given into '
                                     'your Downloads folder, then GET IT IN THE APP.') % school_mod.PACKAGE['file'],
                      16, 'medium', MUTED, wrap=True, pad=[0, 0, 0, 14]),
                  primary(tab_id(TAB, 'get'), _('GET IT IN THE APP  ›'))]
    if sc is not None and sc.error and not sc.busy:
        parts.append(txt(sc.error, 16, 'semi', 'FF6B6B', wrap=True, pad=[0, 12, 0, 0]))
    # who is driving freely in the school now (the relay's /who; not known: an older relay)
    who = sc.who if sc is not None else None
    if who is not None:
        names = ', '.join(x['name'] for x in who[:8] if x.get('name')) + (' …' if len(who) > 8 else '')
        parts.append(col(kicker(_('Free drive now'), fg=ACC_TEXT),
                         txt((_('%d driving freely: %s') % (len(who), names)) if who else _('Nobody right now.'),
                             17, 'semi', WHITE if who else MUTED, wrap=True, pad=[0, 4, 0, 0]),
                         pad=[0, 22, 0, 0]))
    on = school_mod.opts(a.s)['cars']
    parts.append(row(txt(_("Others' cars in free drive"), 17, 'semi', SOFT, fill=1, va='c'),
                     btn(tab_id(TAB, 'cars'), _('ON') if on else _('OFF'), bg=WHITE if on else BLACK, hov=ACC,
                         fg=BG if on else MUTED, hfg=WHITE, sz=16, f='bold', sp=80, p=[16, 6, 16, 6], ol=None if on else LINE2),
                     va='c', pad=[0, 22, 0, 0]))
    return size(box(col(*[x for x in parts if x is not None]), bg=BLACK, ol=LINE2, p=[24, 20, 24, 22]), w=SIDE_W)


def _free_roam(ig):
    """FREE ROAM (roam.py): today's tasks, how to play together, and each activity's board (the server's top 3, my
    best)."""
    a = ig.app
    roam = getattr(a, 'roam', None)
    if roam is None:
        return None
    roam.refresh_boards(every=20.0)
    from .roam import BOARDS, fmt
    tasks = [kicker(_("Today's tasks"), fg=ACC_TEXT)]
    for t in roam.tasks():
        tasks.append(row(txt(_('DONE') if t['done'] else '', 14, 'bold', GOOD, va='c'), sp(8 if t['done'] else 0),
                         txt(t['words'], 17, 'semi', MUTED if t['done'] else WHITE, wrap=True, fill=1, va='c'),
                         pad=[0, 6, 0, 0], va='c'))
    tasks.append(txt(_('The same three for everyone, new each day. No credits: for fun.'), 14, 'medium', MUTED, wrap=True,
                     pad=[0, 10, 0, 0]))
    how = [kicker(_('Together'), fg=ACC_TEXT)]
    for head, words in ((_('CAT AND MOUSE'), _('Park in the circle on the TARMAC PLAZA with at least one friend. One is the '
                                              'mouse, the others hunt it for 3 minutes: get within 10 m to catch it.')),
                        (_('CHAT'), _('T to write: everyone driving freely in the school sees it.')),
                        (_('NEARBY VOICE'), _('Hold V to talk (as CODRIVER, SETTINGS): heard louder the nearer, up to '
                                              '120 m. Who is talking shows at the top left.'))):
        how.append(col(txt(head, 14, 'bold', WHITE, sp=80), txt(words, 15, 'medium', FG2, wrap=True), pad=[0, 8, 0, 0]))
    boards = roam.boards or {}
    cells = []
    for i, (bid, (kind, name)) in enumerate(BOARDS.items()):
        top = boards.get(bid) or []
        from . import roamart
        from .roam import icon, stars
        badge = roamart.path(icon(bid))
        n = stars(bid, roam.best(bid))
        star_row = row(*[img(roamart.path('star' if k < n else 'star_off'), 14, 14) for k in range(3)]) \
            if roamart.path('star') else None
        lines = [row(img(badge, 26, 26) if badge else None, sp(8), col(txt(name, 14, 'bold', WHITE, sp=60), star_row),
                     va='c', pad=[0, 0, 0, 4])]
        for r in top[:3]:
            lines.append(row(txt('%d  %s' % (r['rank'], r['name'][:14]), 14, 'semi', SOFT, fill=1),
                             txt(fmt(kind, r['value']), 14, 'bold', WHITE)))
        if not top:
            lines.append(txt(_('Nobody yet'), 14, 'medium', MUTED))
        mine = roam.best(bid)
        lines.append(txt(_('You: %s') % fmt(kind, mine) if mine is not None else _('You: not yet'), 13, 'semi', GOOD if mine else MUTED,
                         pad=[0, 2, 0, 0]))
        cells.append(size(box(col(*lines), bg=BLACK, ol=LINE2, p=[12, 8, 12, 8]), w=240, pad=[0 if i % 4 == 0 else 10, 10, 0, 0]))
    grid = col(*[row(*cells[k:k + 4], va='t') for k in range(0, len(cells), 4)])
    return col(kicker(_('Free roam'), fg=ACC_TEXT, pad=[0, 26, 0, 4]),
               txt(_('Drive freely in the school: speed traps, drift zones, the HILL CLIMB and flying laps, each with its '
                     'leaderboard. Their badges are on the minimap: drive through a start line to begin.'), 17, 'medium',
                   FG2, wrap=True),
               _map(roam),
               row(size(col(*tasks), w=380), sp(30), size(col(*how), w=380), sp(30), grid, va='t', pad=[0, 14, 0, 0]))


MAP_PPM = 0.72                         # (the school 2.5 km long with its edges: about the page's width)
LEGEND = (('trap', _('SPEED TRAP')), ('drift', _('DRIFT ZONE')), ('climb', _('HILL CLIMB')), ('lap', _('FLYING LAP')),
          ('catmouse', _('CAT AND MOUSE')))


def _map(roam):
    """The school's map (roammap.py, on its side), its badges explained, and my stars of all (the open-world games'
    completion: 3 for each activity)."""
    # (no map picture here: "The map in the menu is not needed", the user, 17 Dec 2026: the minimap on the stage is the
    # map; the badges explained and my stars stay)
    from . import roamart
    from .roam import BOARDS, stars
    have = sum(stars(b, roam.best(b)) for b in BOARDS)
    legend = []
    for kind, name in LEGEND:
        p = roamart.path(kind)
        legend.append(row(img(p, 28, 28) if p else None, sp(8), txt(name, 14, 'bold', SOFT, sp=80, va='c'), sp(26), va='c'))
    star = roamart.path('star')
    return col(sp(h=12),
               row(*legend, sp(fill=1), img(star, 26, 26) if star else None, sp(8),
                   txt(_('%d / %d STARS') % (have, 3 * len(BOARDS)), 16, 'bold', WHITE, va='c'), va='c'))


def school_page(ig):
    sc = _school(ig)
    if sc is not None:
        sc.refresh_who()
    strip = row(link(tab_id(TAB, 'sub', 'menu'), '‹  ' + _('PRACTICE')), sp(fill=1), pad=[0, 0, 0, 12])
    try:
        roam = _free_roam(ig)
    except Exception:
        roam = None
    return col(strip, _hero(ig), row(size(_about(), fill=1), sp(30), _status(ig, sc), va='t'), roam)


def page(ig):
    sub = _mem(ig).get('sub', 'menu')
    if sub == 'school':
        return school_page(ig)
    return col(kicker(_('Practice')), sp(h=10), menu(ig))


# ---------------------------------------------------------------------- the buttons
def _can_start(ig):
    """The game running with the mod, in its menus (the school's card is on its main menu): else said why not."""
    if not ig.game_up():
        ig.say(_('SCHOOL'), [_('Start the game first and wait for its main menu.')])
        return False
    if ig._on_a_stage():
        ig.say(_('SCHOOL'), [_("Go back to the game's main menu first: the school starts from there.")])
        return False
    return True


def watch_school(ig):
    """WATCH SCHOOL (the user, 17 Dec 2026: "a tv mode where people could watch people in school free roam and also use
    the freecam"): WATCH in the school's free-drive room, FREE CAM first, the game taken there by the school's card."""
    a = ig.app
    w = getattr(a, 'watch', None)
    if w is None:
        return
    from . import ig_rtv, ig_tv
    ig_rtv.stop(a)
    ig_tv.stop(a)
    from .watch import CAMS
    w.start('school', None)
    w.cam = CAMS.index('free')
    w.graphics = 'clean'
    ig.school_start()
    ig.note(_("The school's screen is up: pick any car, START, then you watch."))


def click(ig, action, arg):
    m = _mem(ig)
    sc = _school(ig)
    to_school = action in ('go', 'tv', 'start', 'get') or (action == 'sub' and arg == 'school')
    if action == 'soon' or (to_school and not soon_open(sc)):
        ig.say(_('SCHOOL'), [_('Coming soon.')])
        return
    if action == 'go':
        # the SCHOOL tile: straight into the school when it can (in the game, the game in its menus); else its page,
        # which says what is missing (installing, the game not up)
        if sc is not None and sc.ready() and ig.game_up() and not ig._on_a_stage():
            ig.school_start()
            ig.note(_("The school's screen is up: pick the car and the tyres, then START."))
            return
        action, arg = 'sub', 'school'
    if action == 'sub':
        if arg == 'licences':
            ig.mem('career')['sub'] = 'licences'       # (ig_career.py's licences page, as from CAREER before)
            ig.click('tab:career')
            return
        m['sub'] = 'school' if arg == 'school' else 'menu'
        if m['sub'] == 'school' and sc is not None:
            sc.refresh_who()
        if getattr(ig, 'tab', TAB) != TAB:           # (LICENCES' "‹ PRACTICE": its page is CAREER's tab, in the game
            ig.click('tab:' + TAB)                   # 17 Dec 2026 the link did nothing)
    elif action == 'get':
        ig.downloads('tracks')                        # (the app's DOWNLOADS > TRACKS: the school's row, downloads.py)
    elif action == 'start' and sc is not None:
        if not sc.ready():
            ig.say(_('SCHOOL'), [_('The school is not in the game yet: GET IT IN THE APP.')])
        elif _can_start(ig):
            ig.school_start()
            ig.note(_("The school's screen is up: pick the car and the tyres, then START."))
    elif action == 'tv' and sc is not None:
        if not sc.ready():
            ig.say(_('SCHOOL'), [_('The school is not in the game yet: GET IT IN THE APP.')])
        elif _can_start(ig):
            watch_school(ig)
    elif action == 'cars':
        o = school_mod.opts(ig.app.s)
        o['cars'] = not o['cars']
        save = getattr(ig.app, 'save_settings', None)
        if save:
            save()
