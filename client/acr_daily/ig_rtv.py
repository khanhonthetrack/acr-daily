"""RANKED TV: a ranked session (or a special event's) watched on its own, as TV does the dailies (the user, 1 Dec 2026:
"when people click watch on ranked i want a full tv mode for ranked. So, autonomously switch between stages, entry list
discussion, and put more lines related to the ranked events ... When everything finishes (all players get a time or
dnf) conclude the event").

WATCH on a stage of a session under way (RANKED's WATCH LIVE) starts it: the session's stages from that one on, set up
as one rally (ig_watch.start_ranked), the director picking the driver and the cameras, the studio's pages between cars
(the entry list, the session's standings, the stage's times). Nobody driving on the watched stage for EMPTY_S, nobody due
on it soon, and someone on the NEXT stage: the game's own NEXT STAGE (drive.lua next_stage, as daily TV), never the main
menu. Someone on a stage further on, or back on an earlier one only: the game back to its menu and the rally set up
again from that stage. (The next stage in another country, or a rally of its own as the World Rally Series' SS6: through
the menu too, same_rally.) Every entrant with a time or out (or the session over): the event concluded (the booth's
conclusion, the final standings on the studio), TV stays on them. Leaving WATCH by hand ends it."""
import time

from . import liverally
from .i18n import _

EMPTY_S = 40.0              # nobody driving on the watched stage this long: another looked at
SOON_S = 90.0               # ...unless a driver's turn on it comes within this
NOTICE_S = 8.0              # NEXT STAGE · SS2 over the broadcast this long first
LEAVE_MAX_S = 90.0
DELAY_S = 8.0
POLL_S = 15.0               # the session asked again this often
REGULAR = ('classic', 'sixties', 'rally2', 'junior')   # the four ranked series; any other: a special event
DONE = ('finished', 'dnf', 'dsq', 'out', 'retired')


def state(a):
    return getattr(a, 'rtv', None) or {}


def on(a):
    return bool(state(a).get('on'))


def special(series):
    return str(series or '') not in REGULAR


def view(a, key):
    return (getattr(a, 'lr_data', None) or {}).get(key) or {}


def driving(v, no):
    """Who drives stage no (1..) of a session now: [queue line]."""
    qs = v.get('queues') or []
    return [x for x in (qs[no - 1] if 0 < no <= len(qs) else []) if x.get('state') == 'driving']


def due(v, no, now_ms):
    """Someone's turn on stage no within SOON_S (waiting, their turn soon)."""
    qs = v.get('queues') or []
    for x in (qs[no - 1] if 0 < no <= len(qs) else []):
        at = x.get('turnAt') or x.get('estAt')
        if x.get('state') in ('waiting', 'ready', 'next') and at and 0 <= at - now_ms <= SOON_S * 1000:
            return True
    return False


def _stages(v):
    return ((v or {}).get('event') or {}).get('stages') or []


def same_rally(v, a, b):
    """Are the session's stages a and b (1..) in one rally of the game's (its NEXT STAGE goes from one to the other)? One
    place a rally, and a stage with 'leg' starts its own (leagues.legs: a World Rally Series event goes from Wales to
    Greece before SS4, its SS6 is a rally of its own; the user, 16 Dec 2026: "for WRS, make sure the tv mode works
    similarly as for normal ranked events")."""
    from . import leagues
    st = _stages(v)
    a, b = min(a, b), max(a, b)
    if not (1 <= a and b <= len(st)):
        return False
    ev = {'stages': st}
    return all(leagues.location(ev, k) == leagues.location(ev, k - 1) and not st[k].get('leg') for k in range(a, b))


def stage_of(v, sid):
    """The stage (1..) a driver of the session is on now, by its queues, or None."""
    for k, q in enumerate((v or {}).get('queues') or []):
        if any(x.get('state') == 'driving' and str(x.get('steamId') or '') == str(sid) for x in q):
            return k + 1
    return None


def over(v):
    """The session over: its results out, its phase past running, or every entrant with a time or out. (An event a
    retired driver may come back in, the World Rally Series' SS6: when the server says so, it knows who may.)"""
    if not v:
        return False
    if v.get('resultsOut') or v.get('phase') in ('over', 'finished', 'closed', 'results'):
        return True
    if any(x.get('leg') for x in _stages(v) if isinstance(x, dict)):
        return False
    st = v.get('standings') or []
    n = len((v.get('event') or {}).get('stages') or []) or 1
    return bool(st) and all(s.get('status') in DONE or (s.get('done') or 0) >= n for s in st)


def leader(v):
    """The session's leader: their standings line (the most stages done, the least time), or None."""
    st = [s for s in v.get('standings') or () if (s.get('done') or 0) > 0 and s.get('status') not in ('dnf', 'dsq')]
    if not st:
        return None
    return sorted(st, key=lambda s: (-(s.get('done') or 0), s.get('totalMs') or 0))[0]


def start(ig, key, no):
    """RANKED TV on: session `key` from stage `no` (1..)."""
    a = ig.app
    from . import ig_tv
    ig_tv.stop(a)
    a.rtv = {'on': True, 'key': key, 'move': None, 'empty_at': None, 'over': False, 'said_over': False,
             'asked': time.monotonic()}
    _watch(ig, key, no)
    a.rtv.pop('setup', None)


def stop(a):
    t = state(a)
    was = bool(t and t.get('on'))
    if t:
        t['on'] = False
        t['move'] = None
    if was:                                  # (RANKED TV's replays kept to its end, as TV's; a daily TV's move to the
        from . import ig_tv                  # other daily stops a RANKED TV long off: not those)
        ig_tv._forget_replays()


def _watch(ig, key, no, now=None):
    from . import ig_watch
    t = state(ig.app)
    now = time.monotonic() if now is None else now
    s = t.get('setup')
    if not s or s.get('no') != no:
        t['setup'] = {'no': no, 'at': now, 'tries': 0}
    t['setup']['tries'] += 1
    t['setup']['last'] = now
    ig_watch.start_ranked(ig, key, no)


def notice(a):
    """The move under way, for the broadcast: {'to': stage no, 'name', 'left'} or None."""
    mv = state(a).get('move') if on(a) else None
    if not mv:
        return None
    left = max(0.0, NOTICE_S - (time.monotonic() - mv['at'])) if mv.get('phase') == 'notice' else 0.0
    return {'to': mv['to'], 'name': mv.get('name') or '', 'left': left, 'ranked': True}


def tick(ig, now=None):
    a = ig.app
    t = state(a)
    if not t.get('on'):
        return
    now = time.monotonic() if now is None else now
    key = t['key']
    at = getattr(a, '_lr_at', {}) or {}
    if hasattr(a, '_lr_poll') and now - at.get(key, -1e9) >= liverally.session_every(a, key, POLL_S):
        a._lr_poll(key)
    v = view(a, key)
    w = getattr(a, 'watch', None)
    mv = t.get('move')
    if mv:
        _move_on(ig, t, mv, v, now)
        return
    if w is None or not w.on:
        from .ig_tv import ASK_S
        if t.get('asked') and now - t['asked'] < ASK_S:
            return                               # (WATCH ANYWAY? still asked: WATCH not on yet)
        s = t.get('setup')
        if s and now - s['at'] < 60.0 and s['tries'] < 5:
            from .ig_tv import _in_menus
            if _in_menus(a) and now - s.get('last', 0) >= 10.0:
                _watch(ig, key, s['no'], now)
            return
        t['on'] = False                          # (WATCH left by hand: RANKED TV over)
        return
    t.pop('asked', None)
    if getattr(w, 'on_stage', False):
        t.pop('setup', None)
    held = w.held() or {}
    if w.kind != 'event' or held.get('session') != key:
        t['on'] = False                          # (something else watched now)
        return
    if over(v):
        if not t['over']:
            t['over'] = True                     # (concluded: the booth says so, commentator.Booth.conclude)
        return
    cur = int(w.slot)
    now_ms = (v.get('now') or 0) + (time.monotonic() - at.get(key, now)) * 1000.0 if v.get('now') else time.time() * 1000
    if driving(v, cur) or due(v, cur, now_ms) or _someone_here(w, now):
        t['empty_at'] = None
        return
    t['empty_at'] = t.get('empty_at') or now
    if now - t['empty_at'] < EMPTY_S:
        return
    from .ig_tv import _talking
    if _talking(now):
        return
    n = len((v.get('event') or {}).get('stages') or [])
    busy = [no for no in range(1, n + 1) if no != cur and driving(v, no)]
    if not busy:
        return                                   # (nobody anywhere: the studio's pages here)
    later = [no for no in busy if no > cur]
    to = min(later) if later else max(busy)
    who = driving(v, to)
    t['move'] = {'to': to, 'at': now, 'phase': 'notice', 'name': (who[0].get('name') or '') if who else ''}


def _someone_here(w, now):
    from .watch import before_start
    for r in w.rows(now):
        d = r.get('driver')
        if d is not None and (not getattr(d, 'standing', False) or before_start(d)):
            return True
    return False


def _move_on(ig, t, mv, v, now):
    a = ig.app
    from .ig_tv import _in_menus, _talking
    w = getattr(a, 'watch', None)
    if mv['phase'] == 'notice':
        if w is not None and w.on and (driving(v, int(w.slot)) or _someone_here(w, now)):
            t['move'], t['empty_at'] = None, None   # (someone here after all: stay)
            return
        if now - mv['at'] < NOTICE_S or _talking(now):
            return
        if not driving(v, mv['to']):
            t['move'], t['empty_at'] = None, now
            return
        mv['phase'], mv['at'] = 'leaving', now
        cmd = getattr(ig, 'cmd', None)
        cur = int(w.slot) if w is not None and w.on else None
        if _in_menus(a):
            mv['phase'] = 'menu'
        elif cur is not None and mv['to'] == cur + 1 and isinstance(cmd, dict) and same_rally(v, cur, cur + 1):
            # (the next stage of the rally set up: the game's own NEXT STAGE, never the main menu)
            ig.cmd = {'n': cmd['n'] + 1, 'do': 'nextstage'}
            from . import ig_watch
            ig_watch.rewatch_ranked(a, t['key'], mv['to'])
            t['move'], t['empty_at'] = None, None
        elif isinstance(cmd, dict):
            ig.cmd = {'n': cmd['n'] + 1, 'do': 'menu'}
        return
    if mv['phase'] == 'leaving':
        if _in_menus(a):
            mv['phase'], mv['at'] = 'menu', now
        elif now - mv['at'] > LEAVE_MAX_S:
            t['move'] = None
        return
    if mv['phase'] == 'menu' and now - mv['at'] >= DELAY_S:
        t['move'], t['empty_at'] = None, None
        t.pop('setup', None)
        _watch(ig, t['key'], mv['to'], now)
