"""The SCHOOL in the game, SAPPORO TEINE RALLY SCHOOL (uzu's, school.py): its own mode, not a stage of the dailies. Its tab
opens its page at once (the user, 22 Dec 2026: "Practice tab should just switch to school and go to school page directly";
from 17 Dec it was PRACTICE, two tiles, LICENCES and the SCHOOL: LICENCES is CAREER's again, ig_career.py). The tab's key
is still 'practice'.

The SCHOOL page: what it is, whether it is in the game (school.state), how far its install is (the app's DOWNLOADS >
TRACKS does it: downloading only in the app, the user 16 Dec 2026), START (the school's own card on the game's PROFILE
page pressed by the mod: its entry picker, the car and the tyres, then the school), WATCH (the others driving freely
there, FREE CAM first: watch.py's kind 'school') and who is driving freely there now (the live relay)."""
import os

from . import school as school_mod
from .i18n import _, n_
from .ingamekit import (ACC, ACC_TEXT, BG, FG2, GOOD, LINE2, MUTED, PAGE_W, SOFT, WHITE, bar, box, btn, chip, col, img,
                        kicker, link, picture, primary, row, size, sp, stack, tab_id, tabs, txt)

TAB = 'practice'
MENU_H = 520
HERO_H = 240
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
    sc = _school(ig)
    if sc is not None:
        sc.refresh_who()


SIGN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'photos', 'school-sign.png')
ART_V = 1                              # (a new drawing: a new file, the game's cached texture not reused)


def school_art(w, h, sign_w=0.74, sign_top=0.16, dim=0.38, sign_x=None):
    """The SCHOOL's picture (the user, 18 Dec 2026: "Redesign the sign of the school tile ... Merge or use the new one
    how you see fit"): the school's photo (cones, its Peugeot), darkened, with the school's own sign (photos/school-sign
    .png: SAPPORO TEINE, RALLY SCHOOL, MT. TEINE) over its upper middle, a soft shadow under it. -> the PNG's path, made
    once; None without Pillow or the photo."""
    try:
        from PIL import Image, ImageFilter
    except ImportError:
        return None
    from . import settings
    out = os.path.join(settings.DIR, 'pics', 'school-art-v%d-%dx%d-%d-%d-%s.png' % (ART_V, w, h, round(sign_w * 100),
                                                                                   round(sign_top * 100), sign_x))
    if os.path.exists(out):
        return out
    base = picture('school-uzu', w, h)
    if not base or not os.path.isfile(SIGN):
        return None
    try:
        im = Image.open(base).convert('RGBA')
        im = Image.blend(im, Image.new('RGBA', im.size, (0, 0, 0, 255)), dim)
        sign = Image.open(SIGN).convert('RGBA')
        sw = round(w * sign_w)
        sign = sign.resize((sw, round(sign.height * sw / sign.width)), Image.LANCZOS)
        x, y = ((w - sign.width) // 2 if sign_x is None else int(sign_x)), round(h * sign_top)
        shadow = Image.new('RGBA', im.size, (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 170), (x + 6, y + 10, x + sign.width + 6, y + sign.height + 10), sign.split()[3])
        im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
        im.alpha_composite(sign, (x, y))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im.convert('RGB').save(out + '.tmp.png')
        os.replace(out + '.tmp.png', out)
        return out
    except OSError:
        return None


def soon_page():
    """The SCHOOL to a player without it: its sign on its photo, COMING SOON (the user, 17 Dec 2026: "just write COMING SOON.
    But if someone actually has the zip from google drive they can click it")."""
    art = school_art(PAGE_W, MENU_H, sign_w=0.42)
    back = img(art, PAGE_W, MENU_H) if art else size(box(None, bg=BLACK), w=PAGE_W, h=MENU_H)
    words = col(row(chip(_('COMING SOON'), fg=BG, bg='A1A1AA'), sp(fill=1)), sp(h=1, fill=1), pad=[30, 24, 30, 26], al='f', va='f')
    return size(stack(back, words), w=PAGE_W, h=MENU_H)


def soon_open(sc):
    """The SCHOOL for this player (school.School.unlocked), else COMING SOON."""
    try:
        return bool(sc is not None and sc.unlocked())
    except Exception:
        return False


# ---------------------------------------------------------------------- the SCHOOL
# (the user, 17 Dec 2026: "create a page for school, which allows to drive, watch, explains what it is, provides a small
# map, has you daily tasks to do (or done) and the daily stage to do ... SCHOOL DAILY ... It also explains the signs and
# what they do. If too much content, split it into tabs"): the hero, DRIVE / WATCH under it, then three tabs
SUBS = (('today', _('TODAY')), ('map', _('MAP AND SIGNS')), ('how', _('HOW IT WORKS')))
HALF_W = int((PAGE_W - 30) / 2)


def _hero(ig):
    """The school's sign on its photo, and whose it is, plainly (the user, 18 Dec 2026: "remember to write credits to
    Uzu Rally Lab")."""
    art = school_art(PAGE_W, HERO_H, sign_w=0.25, sign_top=0.08, dim=0.45, sign_x=34)
    back = img(art, PAGE_W, HERO_H) if art else size(box(None, bg=BLACK), w=PAGE_W, h=HERO_H)
    credit = col(txt(_('SCHOOL, STAGE AND LESSONS BY'), 14, 'bold', SOFT, sp=200, sh=True, al='r'),
                 txt(school_mod.AUTHOR, 40, 'bold', WHITE, sh=True, al='r'))
    words = col(row(sp(fill=1), credit, va='t'),       # (the top left is the sign's)
                sp(h=1, fill=1),
                txt(_('By %s · Hokkaido, Japan') % school_mod.AUTHOR,
                    18, 'semi', SOFT, sh=True),
                pad=[34, 22, 34, 20], al='f', va='f')
    return size(stack(back, words), w=PAGE_W, h=HERO_H)


def _actions(ig, sc):
    """Under the hero: DRIVE and WATCH (or how to get it in), who is driving freely now, the others' cars switch."""
    a = ig.app
    st = sc.state() if sc is not None else 'none'
    left = []
    if sc is not None and sc.busy:
        left += [kicker(_('Installing'), fg=GOOD), txt(sc.busy, 18, 'semi', WHITE, wrap=True, pad=[0, 4, 0, 8]),
                 bar(sc.frac or 0.0, 700, 10)]
    elif st in ('ready', 'update'):
        left.append(row(primary(tab_id(TAB, 'start'), _('DRIVE  ›')), sp(14),
                        btn(tab_id(TAB, 'tv'), _('WATCH  ›'), bg=BLACK, hov=ACC, fg=WHITE, hfg=WHITE, sz=20, f='bold',
                            sp=60, p=[28, 10, 28, 10], ol=LINE2), sp(22),
                        txt(_("Pick your car and start surface on the school's screen."), 16, 'medium',
                            FG2, wrap=True, fill=1, va='c'), va='c'))
        if st == 'update':
            left.append(row(txt(_('Update available.'), 16, 'semi', 'FFD60A'), sp(12),
                            link(tab_id(TAB, 'get'), _('UPDATE IN THE APP  ›')), va='c', pad=[0, 10, 0, 0]))
    else:
        why = {'broken': _('Reinstall needed: the game or the school changed.')}.get(st, _('Not installed.'))
        left += [row(txt(why, 18, 'semi', WHITE, va='c'), sp(18), primary(tab_id(TAB, 'get'), _('GET IT IN THE APP  ›')),
                     va='c'),
                 txt(_('Takes about two minutes with the game closed. Needs 6 GB free on the game drive.'),
                     15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0])]
    if sc is not None and sc.error and not sc.busy:
        left.append(txt(sc.error, 16, 'semi', 'FF6B6B', wrap=True, pad=[0, 10, 0, 0]))
    who = sc.who if sc is not None else None
    right = []
    if who is not None:                    # (how many, no names: the user, 18 Dec 2026)
        right.append(txt((n_('%d player driving now', '%d players driving now', len(who)) % len(who)) if who
                         else _('No drivers at the moment.'), 16, 'semi', WHITE if who else MUTED, wrap=True))
    on = school_mod.opts(a.s)['cars']
    right.append(row(txt(_("Show other drivers' cars"), 16, 'semi', SOFT, fill=1, va='c'),
                     btn(tab_id(TAB, 'cars'), _('ON') if on else _('OFF'), bg=WHITE if on else BLACK, hov=ACC,
                         fg=BG if on else MUTED, hfg=WHITE, sz=15, f='bold', sp=80, p=[14, 5, 14, 5],
                         ol=None if on else LINE2), va='c', pad=[0, 8 if who is not None else 0, 0, 0]))
    return box(row(col(*left, fill=1), sp(30), size(col(*right), w=520), va='c'), bg=BLACK, ol=LINE2, p=[22, 16, 22, 16])


def _panel(c):
    """The SCHOOL page's tabs' panels: black, a thin line round them (the game's picture behind the page)."""
    return box(c, bg=BLACK, ol=LINE2, p=[22, 18, 22, 18])


def _daily_card(ig, roam):
    """SCHOOL DAILY: today's run and car, and the day's board (the server's); a leaderboard, nothing else (the user,
    18 Dec 2026: "The school daily should just be a leaderboard"; how it goes: HOW IT WORKS)."""
    from . import roamart
    ds = roam.daily()
    badge = roamart.path('daily')
    head = row(img(badge, 72, 72) if badge else None, sp(16),
               col(row(kicker(_('School daily'), fg=ACC_TEXT, va='c'), sp(fill=1),
                       txt(_('Updated at 00:00 UTC'), 13, 'semi', MUTED, va='c'), va='c'),
                   txt(ds['name'], 36, 'bold', WHITE),
                   txt(ds['car_name'] + '  ·  ' + (ds['when'] or _('Any weather and time of day')), 19, 'semi', SOFT),
                   fill=1),
               va='c', pad=[0, 0, 0, 14])
    rows = (roam.boards or {}).get(ds['board']) if roam.boards is not None else None
    # (from 19 Dec 2026 any weather and time count: each time's weather as an icon, its time of day beside it, the user
    # 18 Dec 2026 "in the leaderboard it should give this info ... you could use icons to show weather")
    any_wx = not ds['when']
    b = None if roam.boards is None else {'entries': [dict({'name': r.get('name') or '?', 'steamId': r.get('steamId'),
                                                            'totalMs': r.get('value')},
                                                           **({'icon': roamart.weather_path(r.get('weather')),
                                                               'note': r.get('tod') or ''} if any_wx else {}))
                                                      for r in rows or []]}
    me = str(ig.app.s.get('steamId') or '')
    from .ingamekit import board
    return box(col(head, board(b, me, rows=10, title=_('Leaderboard'), sid='school-daily')),
               bg=BLACK, ol=LINE2, p=[22, 18, 22, 18])


def _tasks_card(roam):
    """The day's three tasks: done or how far (no credits: for fun)."""
    from . import roamart
    tick = roamart.path('task')
    lines = [row(img(tick, 34, 34) if tick else None, sp(10), kicker(_("Today's tasks"), fg=ACC_TEXT, va='c'), sp(fill=1),
                 txt(_('%d / 3 DONE') % sum(1 for t in roam.tasks() if t['done']), 15, 'bold', WHITE, va='c'), va='c',
                 pad=[0, 0, 0, 6])]
    for t in roam.tasks():
        if t['done']:
            state = chip(_('DONE'), fg=BG, bg=GOOD)
        elif t['kind'] in ('distance', 'drift', 'air'):
            state = txt('%.1f / %d' % (min(float(t['have']), t['need']), t['need']), 16, 'bold', SOFT)
        elif t['kind'] == 'visit':
            state = txt('%d / %d' % (t['have'], t['need']), 16, 'bold', SOFT)
        elif t['kind'] in ('speed', 'trap', 'driftzone'):
            state = txt(_('best %d') % t['have'], 16, 'bold', SOFT) if t['have'] else None
        else:
            state = None
        lines.append(box(row(txt(t['words'], 18, 'semi', MUTED if t['done'] else WHITE, wrap=True, fill=1, va='c'), sp(12),
                             state, va='c'), bg='111114', p=[14, 10, 14, 10], pad=[0, 8, 0, 0]))
    lines.append(txt(_('Updated at 00:00 UTC'), 14, 'semi', MUTED, pad=[0, 12, 0, 0]))
    return box(col(*lines), bg=BLACK, ol=LINE2, p=[22, 18, 22, 18])


def _today(ig, roam):
    roam.refresh_boards(every=20.0)
    return row(size(_daily_card(ig, roam), w=HALF_W), sp(30), size(_tasks_card(roam), w=HALF_W), va='t')


SIGNS = (('daily', _('SCHOOL DAILY'), _("Start of today's timed run.")),
         ('trap', _('SPEED TRAP'), _('Your speed past the camera.')),
         ('drift', _('DRIFT ZONE'), _('Points for sliding between the blue poles.')),
         ('climb', _('HILL CLIMB'), _('To the snow plaza in two sections: TARMAC CLIMB (1.1 km), then GRAVEL '
                                      'CLIMB (2.8 km).')),
         ('lap', _('FLYING LAP'), _('One lap of a loop, arch to arch.')),
         ('air', _('AIRTIME'), _('All four wheels off the ground.')),
         ('catmouse', _('CAT AND MOUSE'), _('Park in the cone ring with friends to play.')))
ROADSIDE = ((_('START arch'), _('Your time starts here.')),
            (_('FINISH arch'), _('End of a climb. A sign warns you 100 m before.')),
            (_('Timing posts'), _('Where a speed trap measures you.')),
            (_('Blue poles'), _('They mark a drift zone.')),
            (_('Ring of cones'), _('Cat and mouse meeting point, 30 m wide.')))


def _map_signs(ig, roam):
    """A small map of the school with every activity's badge, and what each sign means."""
    from . import roamart, roammap
    from .roam import BOARDS, stars
    left = [kicker(_('The school'), fg=ACC_TEXT, pad=[0, 0, 0, 8])]
    m = None
    try:
        m = roammap.page_map(roam)
    except Exception:
        m = None
    if m:
        p, w, h = m
        k = min(1.0, (HALF_W - 44) / float(w), 560 / float(h))
        left.append(box(img(p, int(w * k), int(h * k)), bg='0C121E', ol=LINE2, p=[0, 0, 0, 0]))
    else:
        left.append(txt(_('The map appears once the school is installed.'), 16, 'medium', MUTED))
    have = sum(stars(b, roam.best(b)) for b in BOARDS)
    star = roamart.path('star')
    left.append(row(img(star, 24, 24) if star else None, sp(8),
                    txt(_('%d / %d STARS') % (have, 3 * len(BOARDS)), 16, 'semi', WHITE, va='c'), sp(fill=1),
                    txt(_('Press M in game for the full map'), 15, 'medium', MUTED, va='c'), va='c', pad=[0, 12, 0, 0]))
    right = [kicker(_('Over the road'), fg=ACC_TEXT, pad=[0, 0, 0, 4]),
             txt(_('Badges show over the road within 100 m, and on the minimap.'), 15,
                 'medium', MUTED, wrap=True, pad=[0, 0, 0, 6])]
    for kind, name, words in SIGNS:
        p = roamart.path(kind)
        right.append(row(img(p, 44, 44) if p else None, sp(12),
                         col(txt(name, 15, 'bold', WHITE, sp=80), txt(words, 15, 'medium', FG2, wrap=True), fill=1),
                         va='c', pad=[0, 8, 0, 0]))
    right.append(kicker(_('By the road'), fg=ACC_TEXT, pad=[0, 18, 0, 4]))
    for name, words in ROADSIDE:
        right.append(row(size(txt(name, 15, 'bold', WHITE), w=150), txt(words, 15, 'medium', FG2, wrap=True, fill=1),
                         va='t', pad=[0, 5, 0, 0]))
    return row(size(_panel(col(*left)), w=HALF_W), sp(30), size(_panel(col(*right)), w=HALF_W), va='t')


def _how(ig):
    from . import catmouse, roamtalk
    from .roam import DAILY_CREDITS, TASK_CREDITS, daily_stage, today
    set_conditions = bool(daily_stage(today())['when'])     # (the day's own weather and time: 18 Dec 2026 only)
    parts = (
        (_('LESSONS'), _("Short drills with cones and gates. Beat the instructor's time to earn medals. You drive alone.")),
        (_('FREE DRIVE'), _('No clock. Drive anywhere and see everyone else in free drive.')),
        (_('SCHOOL DAILY'), _('One run, one car, one weather and time of day each day (TODAY shows them). Pick that car '
                              'on the school\'s screen, set the weather and time in the school\'s WEATHER & TIME, then drive '
                              'through the run\'s START arch (the red stopwatch on the road and the map). On a loop the '
                              'clock stops when you pass the arch again; on the hill climb, at the FINISH arch. Your best '
                              'time of the day goes on the leaderboard.') if set_conditions else
                            _('One run and one car each day (TODAY shows them), in any weather and time of day. Pick that '
                              'car on the school\'s screen, then drive through the run\'s START arch (the red stopwatch on '
                              'the road and the map). On a loop the clock stops when you pass the arch again; on the hill '
                              'climb, at the FINISH arch. Your best time of the day goes on the leaderboard, with the '
                              'weather and time of day you drove it in.')),
        (_('CREDITS'), _('A time on the SCHOOL DAILY leaderboard: +%(daily)d credits. Each daily task: +%(task)d. Up to '
                         '+%(all)d a day.') % {'daily': DAILY_CREDITS, 'task': TASK_CREDITS,
                                                'all': DAILY_CREDITS + 3 * TASK_CREDITS}),
        (_('WATCH'), _('Watch free drive from any car, or fly around with FREE CAM (mouse and W A S D).')),
        (_('INSTALL'), _('The app builds the stage from your own game files in about two minutes. Nothing from the game is '
                         'downloaded.')),
    )
    together = (
        (_('CHAT'), _('Press T to write. Everyone in free drive sees it.')),
        (_('VOICE'), _('Hold V to talk (the key is in CODRIVER settings). Players within %d m hear you, louder when '
                       'closer. A mic shows next to whoever is talking.') % int(roamtalk.VOICE_FAR_M)),
        (_('CAT AND MOUSE'), _('Two or more players park in the cone ring on the TARMAC PLAZA for %(gather)d s to start. '
                               'One is the mouse and gets a %(head)d s head start; the others are cats. A cat within '
                               '%(catch)d m catches the mouse. The mouse wins if still free after %(round)d minutes. Cats '
                               'see a marker over the mouse within 100 m.')
         % {'gather': catmouse.GATHER_S, 'head': catmouse.HEAD_S, 'catch': catmouse.CATCH_M,
            'round': catmouse.ROUND_S // 60}),
    )

    def block(title, items):
        out = [kicker(title, fg=ACC_TEXT)]
        for head, words in items:
            out.append(col(txt(head, 15, 'bold', WHITE, sp=80), txt(words, 17, 'medium', FG2, wrap=True), pad=[0, 12, 0, 0]))
        return col(*out)
    credit = txt(_('Stage and school by %s. Built with the ACR Extra Stages kit (MIT / Apache-2.0) and retoc (MIT). '
                   'Fan-made: not made or endorsed by the game\'s developers.') % school_mod.AUTHOR,
                 14, 'medium', MUTED, wrap=True, pad=[0, 22, 0, 0])
    return row(size(_panel(col(block(_('The school'), parts), credit)), w=HALF_W), sp(30),
               size(_panel(block(_('Together'), together)), w=HALF_W), va='t')


def school_page(ig):
    sc = _school(ig)
    if sc is not None:
        sc.refresh_who()
    m = _mem(ig)
    on = m.get('stab') if m.get('stab') in dict(SUBS) else 'today'
    roam = getattr(ig.app, 'roam', None)
    body = None
    try:
        if on == 'how':
            body = _how(ig)
        elif roam is not None:
            body = _map_signs(ig, roam) if on == 'map' else _today(ig, roam)
    except Exception:
        body = None
    return col(_hero(ig), size(_actions(ig, sc), pad=[0, 14, 0, 0]),
               tabs(tab_id(TAB, 'stab'), SUBS, on, pad=[0, 22, 0, 16]), body)


def page(ig):
    return school_page(ig) if soon_open(_school(ig)) else col(kicker(_('SCHOOL')), sp(h=10), soon_page())


# ---------------------------------------------------------------------- the buttons
def _can_start(ig):
    """The game running with the mod, in its menus (the school's card is on its main menu): else said why not."""
    if not ig.game_up():
        ig.say(_('SCHOOL'), [_('Start the game first and wait for its main menu.')])
        return False
    if ig._on_a_stage():
        ig.say(_('SCHOOL'), [_("Go back to the game's main menu first: the school starts from there.")])
        return False
    # (its row not in the stage table the game loads: the game crashed on the way there, EXCEPTION_ACCESS_VIOLATION
    # reading 0x0, a player on 0.2.21, 18 Dec 2026. Said, and the lists made again once the game is closed)
    sc = _school(ig)
    game = sc.game() if sc is not None and hasattr(sc, 'game') else None
    bad = school_mod.table_without_row(game) if game else None
    if bad:
        from . import waiting
        waiting.note('school: its row is not in %s, the stage table the game loads: not started' % bad)
        ig.app._school_relist = True
        ig.say(_('SCHOOL'), [_("The school isn't in the game's list of stages yet: the game would crash on the way there."),
                             _('Close the game: ACR Daily adds it (a few minutes the first time). Then start the game again.')])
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
    if action in ('tv', 'start', 'get') and not soon_open(sc):
        ig.say(_('SCHOOL'), [_('Coming soon.')])
        return
    if action == 'stab':                               # (the SCHOOL page's tabs: TODAY, MAP AND SIGNS, HOW IT WORKS)
        m['stab'] = arg if arg in dict(SUBS) else 'today'
        return
    if action == 'get':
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
