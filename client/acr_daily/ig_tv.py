"""TV: WATCH the dailies on its own (the user, 29 Nov 2026: "a WATCH DAILIES or TV WATCH button, which basically sets
up and automatically picks a daily in which someone is driving. And if someone is not driving, then checks the other
daily to see if someone runs and gives a notice 'moving to daily X' and streaming there ... I want this watch fully
automated").

TV picks the daily with the most drivers on its stage now (the server's live lists: only runs that count, index.js
countingRun), WATCHes it with the director choosing the driver (watch.auto_driver) and the cameras (AUTO), and while
nobody drives there for EMPTY_S and someone does on the other daily: MOVING TO DAILY · SS2 over the broadcast for
NOTICE_S, then the game's own NEXT STAGE: TV's rally is the dailies' stages in turn (ig_watch.tv_setup), the mod ends
the stage and presses NEXT STAGE (cmd 'nextstage', drive.lua), never the main menu (the user, 1 Dec 2026). Its stages
used up (TV_STAGES), or one daily only: the game back to its main menu and that daily's stage set up as before.
Nobody on any daily: it stays, the studio's pages in turn (ig_watch._studio: the classification, the leaders' lines,
the stage). Leaving the stage by hand ends TV."""
import os
import time

from .i18n import _

EMPTY_S = 45.0              # nobody driving on the watched daily this long: the other daily looked at
NOTICE_S = 8.0              # MOVING TO DAILY · SS2 shown this long before the game leaves the stage
LEAVE_MAX_S = 90.0          # the game not back in its menu this long after 'menu': given up (TV stays on, where it is)
DELAY_S = 8.0               # back in the menu: this long before WATCH's set-up (the menu settled)
RETRY_S = 10.0              # a set-up the game refused ("not in its main menu": the menu not ready yet, seen in the game
SETUP_TRIES = 5             # 29 Nov 2026 3 s after it came back): asked again this often, this many times
WRONG_S = 15.0              # the game on another stage than the watched daily's this long: set up again from the menu
ASK_S = 120.0               # TV started, WATCH not on yet (its WATCH ANYWAY question open): TV waits this long


def state(a):
    return getattr(a, 'tv', None) or {}


def on(a):
    return bool(state(a).get('on'))


def driving(a, slot):
    """The drivers on daily `slot`'s stage now as the server lists them (their runs that count), not me: [line]."""
    d = (a.dailies or {}).get(slot) or {}
    return [x for x in d.get('live') or () if isinstance(x, dict) and x.get('state', 'live') == 'live']


def pick(a, but=None):
    """The daily to watch: the one with the most drivers on its stage now (`but`: not that one); with nobody anywhere,
    None when `but` is given, else daily 1 (or the first there is)."""
    slots = sorted((a.dailies or {}).keys())
    best = None
    for s in slots:
        if s == but:
            continue
        n = len(driving(a, s))
        if n and (best is None or n > best[0]):
            best = (n, s)
    if best:
        return best[1]
    if but is not None:
        return None
    return slots[0] if slots else None


def start(ig):
    """TV on: the daily with someone on it (else daily 1) watched, the director on."""
    a = ig.app
    from . import ig_daily
    ig_daily.refresh_live(ig, 'daily')
    slot = pick(a)
    if slot is None:
        ig.say(_('TV'), [_('No daily today to watch.')])
        return
    a.tv = {'on': True, 'slot': slot, 'empty_at': None, 'move': None, 'asked': time.monotonic()}
    _forget_replays()                        # (TV's replays: kept from now to TV off, whatever daily it moves to)
    _watch(ig, slot)
    a.tv.pop('setup', None)                  # (by hand: a refusal is said, not asked again)


def stop(a):
    t = state(a)
    was = bool(t and t.get('on'))
    if t:
        t['on'] = False
        t['move'] = None
    if was:
        _forget_replays()


def _forget_replays():
    try:
        from .tvshow import director
        director.forget()
    except Exception:
        pass


def _cid(a, slot):
    """Daily `slot`'s challenge id now ('2026-12-05/1'), or None."""
    d = (getattr(a, 'dailies', None) or {}).get(slot) or {}
    return (d.get('ch') or {}).get('id') if isinstance(d, dict) else None


def _watch(ig, slot, now=None):
    from . import ig_watch
    t = state(ig.app)
    if t:
        t['cid'] = _cid(ig.app, slot)        # (the day's stage set up: a new day's is set up again, tick)
    now = time.monotonic() if now is None else now
    s = t.get('setup')
    if t and (not s or s.get('slot') != slot):
        t['setup'] = {'slot': slot, 'at': now, 'tries': 0}
    if t:
        t['setup']['tries'] += 1
        t['setup']['last'] = now
    ig_watch.start(ig, 'daily', slot, tv=True)


def _setup_again(ig, t, now):
    """WATCH's set-up refused by the game (WATCH off again, still in the menu): asked again. -> True while it may be."""
    s = t.get('setup')
    if not s or now - s['at'] > RETRY_S * (SETUP_TRIES + 1) or s['tries'] >= SETUP_TRIES:
        return False
    if _in_menus(ig.app) and now - s.get('last', 0) >= RETRY_S:
        _watch(ig, s['slot'], now)
    return True


def notice(a):
    """The move under way, for the broadcast: {'to': slot, 'name': who drives there, 'left': seconds} or None."""
    mv = state(a).get('move') if on(a) else None
    if not mv:
        return None
    left = max(0.0, NOTICE_S - (time.monotonic() - mv['at'])) if mv.get('phase') == 'notice' else 0.0
    # (quiet: the same daily set up again, a new day's stage; no "Switching to the other daily", TV 5 Dec 2026)
    return {'to': mv['to'], 'name': mv.get('name') or '', 'left': left, 'quiet': bool(mv.get('newday'))}


def tick(ig, now=None):
    """Every step of the in-game pages (ingameapp.step): the watched daily empty -> the other; a move carried on."""
    a = ig.app
    t = state(a)
    _dev_log(a, t)
    if not t.get('on'):
        return
    now = time.monotonic() if now is None else now
    from . import ig_daily
    ig_daily.refresh_live(ig, 'daily')
    w = getattr(a, 'watch', None)
    mv = t.get('move')
    if mv:
        _move_on(ig, t, mv, now)
        return
    if w is None or not w.on:
        if t.get('asked') and now - t['asked'] < ASK_S:
            return                               # (WATCH ANYWAY? still asked: WATCH not on yet, 1 Dec 2026)
        if _setup_again(ig, t, now):
            return
        t['on'] = False                          # (WATCH left by hand: TV over)
        return
    t.pop('asked', None)
    if getattr(w, 'on_stage', False):
        t.pop('setup', None)                     # (on the stage: set up)
    if w.kind != 'daily' or w.slot != t['slot']:
        t['on'] = False                          # (something else watched now)
        return
    if _dev_move(t, now):
        return
    cid = _cid(a, t['slot'])
    wrong = _wrong_stage(a, w, t['slot'])
    t['wrong_at'] = (t.get('wrong_at') or now) if wrong else None
    if (t.get('cid') and cid and cid != t['cid']) or (wrong and now - t['wrong_at'] >= WRONG_S):
        # (midnight UTC: new dailies, the game still on yesterday's stage. Today's drivers were followed on it, their cars
        # in the void off its map: the TV watch of 5 Dec 2026. The new day's stage set up from the menu)
        t['move'] = {'to': pick(a) or t['slot'], 'at': now - NOTICE_S, 'phase': 'notice', 'name': '', 'dev': True,
                     'newday': True}
        t['cid'] = cid
        return
    if _someone_here(a, w, t['slot'], now):
        t['empty_at'] = None
        return
    t['empty_at'] = t.get('empty_at') or now
    if now - t['empty_at'] < EMPTY_S:
        return
    if _talking(now):
        return                                   # (the commentator mid-line on the studio's page: the move after it)
    other = pick(a, but=t['slot'])
    if other is None:
        return                                   # (nobody anywhere: the studio, here)
    who = driving(a, other)
    t['move'] = {'to': other, 'at': now, 'phase': 'notice', 'name': (who[0].get('name') or '') if who else ''}


def _wrong_stage(a, w, slot):
    """Is the game on another stage than daily `slot`'s (the telemetry's track)? TV started with the game left on a stage,
    yesterday's (the TV watch of 5 Dec 2026: today's drivers followed off its map, in the void)."""
    if not getattr(w, 'on_stage', False):
        return False
    ch = ((getattr(a, 'dailies', None) or {}).get(slot) or {}).get('ch') or {}
    try:
        f = a.shm.read() if getattr(a, 'shm', None) is not None else None
    except Exception:
        f = None
    if f is None or not getattr(f, 'track', None) or not ch.get('track'):
        return False
    from .names import same_track
    return not same_track(f.track, ch)


def _someone_here(a, w, slot, now):
    """Someone on the watched daily: driving it (the server's list, or a car of the relay's on the move), or waiting on
    its start line not timed yet, about to go (30 Nov 2026: two drivers on the start line counted as nobody, TV went to
    the other daily as they set off)."""
    if driving(a, slot):
        return True
    from .watch import before_start
    for r in w.rows(now):
        d = r.get('driver')
        if d is not None and (not getattr(d, 'standing', False) or before_start(d)):
            return True
    return False


def _move_on(ig, t, mv, now):
    a = ig.app
    if mv['phase'] == 'notice':
        w = getattr(a, 'watch', None)
        forced = mv.get('dev')
        if not forced and w is not None and w.on and _someone_here(a, w, t['slot'], now):
            t['move'], t['empty_at'] = None, None   # (drivers here after all, a start meanwhile: stay)
            return
        if now - mv['at'] < NOTICE_S or _talking(now):
            return                               # (the notice held while the commentator says where we go)
        if not forced and not driving(a, mv['to']):  # (gone meanwhile: stay)
            t['move'], t['empty_at'] = None, now
            return
        mv['phase'], mv['at'] = 'leaving', now
        cmd = getattr(ig, 'cmd', None)
        if _in_menus(a):
            mv['phase'] = 'menu'
        elif _next_is(t, mv['to']) and not mv.get('newday') and isinstance(cmd, dict):
            # (TV's rally has that daily next: the game's own NEXT STAGE, never the main menu: the user, 1 Dec 2026,
            # "learn how to switch dailies without going back to the menu"; drive.lua next_stage)
            ig.cmd = {'n': cmd['n'] + 1, 'do': 'nextstage'}
            t['stage'] += 1
            t['slot'], t['move'], t['empty_at'] = mv['to'], None, None
            _rewatch(a, mv['to'])
        elif isinstance(cmd, dict):
            ig.cmd = {'n': cmd['n'] + 1, 'do': 'menu'}
        return
    if mv['phase'] == 'leaving':
        if _in_menus(a):
            mv['phase'], mv['at'] = 'menu', now
        elif now - mv['at'] > LEAVE_MAX_S:
            t['move'] = None                     # (the game didn't leave: TV stays where it is)
        return
    if mv['phase'] == 'menu' and now - mv['at'] >= DELAY_S:
        # (the stage left: where they drive NOW, the move's daily if still, else the busiest, the one left included)
        to = mv['to'] if driving(a, mv['to']) else (pick(a) or mv['to'])
        t['slot'], t['move'], t['empty_at'] = to, None, None
        t.pop('setup', None)
        _watch(ig, to, now)


_dev_at = [0.0]


def _dev_log(a, t):
    """Testing: TV's state in the commentary log (ACR_DAILY_COMMENTARY_LOG) every 10 s."""
    from . import commentator
    if not commentator.DEBUG_LOG or time.monotonic() - _dev_at[0] < 10:
        return
    _dev_at[0] = time.monotonic()
    w = getattr(a, 'watch', None)
    commentator.debug_log('  ~ tv on=%s slot=%s plan=%s stage=%s move=%s empty_at=%s | watch on=%s kind=%s slot=%s' % (
        t.get('on'), t.get('slot'), t.get('plan'), t.get('stage'), t.get('move'), t.get('empty_at'),
        getattr(w, 'on', None), getattr(w, 'kind', None), getattr(w, 'slot', None)))


def _dev_move(t, now):
    """Testing only: %APPDATA%\\ACR Daily\\tv-next.on (next to app-dev.on) moves TV to its rally's next daily now,
    drivers or not, then is deleted (the move by NEXT STAGE tried without waiting for someone on the other daily)."""
    from . import settings
    f = os.path.join(settings.DIR, 'tv-next.on')
    if not (os.path.exists(f) and os.path.exists(os.path.join(settings.DIR, 'app-dev.on'))):
        return False
    try:
        os.remove(f)
    except OSError:
        return False
    plan, k = t.get('plan') or [], t.get('stage') or 0
    if k + 1 >= len(plan):
        return False
    t['move'] = {'to': plan[k + 1], 'at': now, 'phase': 'notice', 'name': '', 'dev': True}
    return True


def _next_is(t, slot):
    """TV's rally (ig_watch.tv_setup: the dailies' stages in turn) has daily `slot` as its next stage."""
    plan, k = t.get('plan'), t.get('stage')
    return bool(plan) and k is not None and k + 1 < len(plan) and plan[k + 1] == slot


def _rewatch(a, slot):
    """WATCH on daily `slot` now, the game going to its stage by NEXT STAGE (no set-up: TV's rally has it), TV's way."""
    w = a.watch
    if state(a):
        state(a)['cid'] = _cid(a, slot)
    w.start('daily', slot)
    if callable(getattr(w, 'next_stage', None)):
        w.next_stage()                       # (the menus between the stages: not WATCH left)
    w.tv = True
    w.auto_driver, w._auto_at = True, 0.0
    w.graphics, w.cam = 'full', 0


def _talking(now):
    """A commentator mid-line (commentator.py)."""
    from . import commentator
    return commentator.talking(now)


def _in_menus(a):
    try:
        return bool(a._pulse().in_menus())
    except Exception:
        return False
