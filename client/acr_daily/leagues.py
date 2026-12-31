"""League events in the app (server: src/leagues.js; website: /leagues).

An event is a Rally Weekend in the game: several stages over one or more days, service parks, the damage carried from
stage to stage. DRIVE sets the whole rally up in the game's save (rallyweekend.apply_event); the game keeps it between
stages and sessions (Rally Weekend > Resume). The app follows the driver through it: each stage is judged like a daily
(judge.py: on its stage and car, from the clock's start, a restart or leaving the stage = DNF), then sent with the game's
own result (stage time + the game's penalties) read from the save after the finish. The first start counts; retiring,
restarting, or a stage driven outside the event's rally (or without the app watching) ends the entry: DNF.

The game's own menus make Rally Weekends of at most 3 days (MaxCalendarDays; its presets' days are Friday to Sunday);
nobody has driven a 4th day in it. Stages are not limited: RALLY MONTECARLO 2026, 14 stages with a service park before
each, was finished by 9 drivers in one Rally Weekend (Nov 2026; the 2 who stopped at its SS10 met the game's freeze after
Sommet de Turini, not a limit). So only an event over LEG_DAYS days is driven in legs (legs()): whole days, at most
LEG_DAYS each, each its own Rally Weekend in the game opening with a service park. DRIVE / CONTINUE sets up the leg the
entry is on; the game ends a leg's rally after its last stage, and CONTINUE then sets up the next one. The game's
progress in a leg is the event's from that leg's first stage (rally_state).

The game keeps one Rally Weekend at a time, and since 2026-10-09 the dailies are one-stage Rally Weekends too: a league
rally in progress is set aside (park) while a daily is set up, and put back (unpark) when DRIVE is pressed on its event
again. The parked rally waits in %APPDATA%\\ACR Daily\\league-rallies. So does a Rally Weekend of the player's own
(park_own), until they put it back from the app (put_back).
"""
import json
import os
import re
import struct
import time

from . import rallyweekend, saveslot, settings
from .i18n import N_, _, said, said_n
from .names import norm

SPLITS = [0.25, 0.5, 0.75]
LEG_DAYS = 3      # a leg: the most days the game's own menus put in one Rally Weekend (any number of stages)
PARK_DIR = os.path.join(settings.DIR, 'league-rallies')
PENDING = os.path.join(settings.DIR, 'league-pending.json')


def splits_on(ev):
    """Whether an event shows live splits on its stages (its rules.splits: off unless its admins turned them on; the
    user, 28 Nov 2026, from a driver's "it feels like you're driving all alone" in multi-stage events)."""
    return bool(((ev or {}).get('rules') or {}).get('splits'))


def stage_field(rows, k):
    """An event's standings rows (GET /api/events/:id) -> the runs on stage k (0..) as standings.standing takes them:
    [{steamId, name, look, splits (the app's live splits on it), totalMs (the stage's, penalties in)}]. A stage
    retired, not driven or not known (hidden) left out."""
    out = []
    for r in rows or []:
        cells = r.get('stages') or []
        c = cells[k] if 0 <= k < len(cells) else None
        if isinstance(c, dict) and c.get('shakedown'):   # (counts for nobody: its time beside the total, 0)
            c = dict(c, totalMs=c.get('timeMs'))
        if not isinstance(c, dict) or c.get('retired') or c.get('totalMs') is None:
            continue
        out.append({'steamId': r.get('steamId'), 'name': r.get('name') or '?', 'look': r.get('look'),
                    'splits': c.get('liveSplits') or None, 'totalMs': c['totalMs']})
    return out


STAFF = ('owner', 'admin')


def champ_rows(lg, now_ms):
    """The championships for RALLIES' list, from the server's GET /api/leagues (src/leaguesapi.js): every one I'm not in,
    public (JOIN) or private (asked to join: server 0043), and the ones I run (the requests to answer). Each a copy with
    '_state': 'join', 'ask', 'asked' ('_asked': when), 'declined' ('_again': when I can ask again) or 'run' ('_requests':
    [{leagueId, steamId, name, message, at}], '_role'). The ones with requests waiting first, then ACR Daily's own, then
    the most drivers. A server before 0043 (no 'private', no roles): the public ones I'm not in, to JOIN, as before."""
    mine = {x.get('id'): x for x in lg.get('mine') or ()}
    applied = {a.get('id'): a for a in lg.get('applied') or ()}
    asks = lg.get('applications') or []
    out = []
    for x in list(lg.get('public') or ()) + list(lg.get('private') or ()):
        m = mine.get(x.get('id'))
        if m is not None:
            if m.get('role') in STAFF:
                out.append(dict(x, _state='run', _role=m['role'], _requests=[r for r in asks if r.get('leagueId') == x['id']]))
            continue
        a = applied.get(x.get('id')) or {}
        if x.get('public', True):
            state = 'join'
        elif a.get('status') == 'pending':
            state = 'asked'
        elif a.get('status') == 'declined' and (a.get('again') or 0) > now_ms:
            state = 'declined'
        else:
            state = 'ask'
        out.append(dict(x, _state=state, _asked=a.get('at'), _again=a.get('again')))
    out.sort(key=lambda x: (not x.get('_requests'), not x.get('official'), -(x.get('members') or 0)))
    return out


def my_champs(lg):
    """The championships I'm in, from the same answer: each a copy with '_state' 'member', or 'run' as champ_rows has it
    ('_role', '_requests'). The ones with a round open first, then the one whose next round opens first (issue #225)."""
    full = {x.get('id'): x for x in list(lg.get('public') or ()) + list(lg.get('private') or ())}
    asks = lg.get('applications') or []
    out = []
    for m in lg.get('mine') or ():
        x = dict(full.get(m.get('id')) or {}, **m)
        if m.get('role') in STAFF:
            x.update(_state='run', _role=m['role'], _requests=[r for r in asks if r.get('leagueId') == x.get('id')])
        else:
            x['_state'] = 'member'
        out.append(x)
    out.sort(key=lambda x: (not x.get('openEvents'), x.get('nextOpens') or float('inf'), (x.get('name') or '').lower()))
    return out


# How an event is split into legs. 'days' (from 0.1.7.1): LEG_DAYS whole days a leg, so one leg up to 3 days. 'old'
# (0.1.5.39 to 0.1.7): also at most OLD_LEG_STAGES stages a leg, taken then for a limit of the game's, which it isn't:
# event 71's 12 stages over 2 days were two "1 day, 6 stages" rallies in the game, numbered SS1-SS6 each, and drivers
# took its second day for its first (20 Nov 2026). A rally the game holds in the old split (set up by one of those apps)
# goes on in it to its end (find_leg, rally_state; setup_split between its legs); everything else is set up by days.
DAYS, OLD = 'days', 'old'
OLD_LEG_STAGES = 9


def legs(ev, split=None):
    """The event's stages in the legs the game is given one at a time: [(first, end)] (stage indexes, end excluded), in
    order. split: DAYS or OLD (see above); by default the one the event is driven in here (ev['_split'], set from the
    game's save), else DAYS: whole days, LEG_DAYS to a leg, one leg for an event of up to LEG_DAYS days."""
    days = []                                      # [first, end] of each day
    for k, st in enumerate(ev['stages']):
        if k and ev['stages'][k - 1]['day'] == st['day']:
            days[-1][1] = k + 1
        else:
            days.append([k, k + 1])
    if (split or ev.get('_split') or DAYS) != OLD:
        out = []
        for a, b in [(days[i][0], days[min(i + LEG_DAYS, len(days)) - 1][1]) for i in range(0, len(days), LEG_DAYS)]:
            for k in range(a + 1, b):              # (a rally in several places: a Rally Weekend for each, in order)
                # (a stage set up as a rally of its own, 'leg': the World Rally Series' SS6, where a driver who retired
                # comes back with a repaired car, server src/wrs.js)
                if location(ev, k) != location(ev, k - 1) or ev['stages'][k].get('leg'):
                    out.append((a, k))
                    a = k
            out.append((a, b))
        return out
    out = []                                       # (the old split, as those apps made it)
    for a, b in days:
        for c in range(a, b, OLD_LEG_STAGES):      # (a day too long for one leg: in parts)
            d = min(b, c + OLD_LEG_STAGES)
            if out and c == a and d - out[-1][0] <= OLD_LEG_STAGES and out[-1][2] < LEG_DAYS:
                out[-1][1], out[-1][2] = d, out[-1][2] + 1
            else:
                out.append([c, d, 1])
    return [(a, b) for a, b, _n in out]


# ---- the shakedown (dg_uba1988 on Discord, 24 Dec 2026; server src/leagues.js shakedownOf): an event's first stage may be
# one (its 'shakedown'), driven before SS1 to try the car and set it up. A rally of its own in the game (SS1's 'leg' flag),
# its time counts for nobody, and retiring on it ends nothing: SS1 is set up next, from its service park with a fresh car.
def shakedown_of(ev):
    """1 when the event opens with a shakedown, else 0: how far its stage numbers are behind its stages' places."""
    st = (ev or {}).get('stages') or ()
    return 1 if st and isinstance(st[0], dict) and st[0].get('shakedown') else 0


def ss_no(ev, k):
    """Stage k (0..) of the event as its number: SS1 is 1 (the shakedown: 0, which named() then writes out)."""
    return k + 1 - shakedown_of(ev)


def ss_name(ev, k):
    """Stage k (0..) as drivers call it: 'SS1', or 'Shakedown'."""
    return 'SS%d' % ss_no(ev, k) if ss_no(ev, k) else _('Shakedown')


def named(text):
    """A line made with ss_no: its 'SS0' said as the shakedown it is."""
    return re.sub(r'\bSS0\b', lambda _m: _('Shakedown'), text)


def opens_rally(ev, k):
    """Nothing that counts was driven before stage k: SS1 (or the shakedown before it)."""
    return k <= shakedown_of(ev)


def can_skip(ev):
    """Whether SKIP SHAKEDOWN shows on an event: open, its shakedown not behind me yet (server leaguesapi.js 'skip'). Not in
    a live rally (its drivers go in turn), nor before the start where a team pays the entry (it does as the shakedown
    starts; it can be retired from then)."""
    e = (ev or {}).get('entry') or {}
    paid_by_team = isinstance(ev.get('budget'), dict) and ev['budget'].get('kind') != 'career' if ev else False
    return bool(ev and shakedown_of(ev) and ev.get('status') == 'open' and ev.get('kind') != 'live' and not ev.get('locked')
                and e.get('status') in (None, 'running') and (e.get('done') or 0) < shakedown_of(ev)
                and (e.get('status') or not paid_by_team))


def can_repeat(ev):
    """Whether SHAKEDOWN AGAIN shows on an event: its maker lets drivers repeat it (rules.shakedownAgain; server leaguesapi.js
    'again', issue #199), mine is behind me and SS1 not started yet (the server has the last word on that)."""
    e = (ev or {}).get('entry') or {}
    return bool(ev and shakedown_of(ev) and (ev.get('rules') or {}).get('shakedownAgain') and ev.get('status') == 'open'
                and ev.get('kind') != 'live' and e.get('status') == 'running' and e.get('done') == shakedown_of(ev))


def begun(ev):
    """The stage (0..) my entry started and never finished, when starting it again ends the rally (server leaguesapi.js 'again': each
    stage's first start counts; issue #202), else None. Not the shakedown (it may be started again), a cancelled stage or a live
    rally (its turns judge that)."""
    e = (ev or {}).get('entry') or {}
    k = e.get('onStage')
    if e.get('status') != 'running' or k is None or k != e.get('done') or k < shakedown_of(ev) or ev.get('kind') == 'live':
        return None
    return None if k >= len(ev['stages']) or ev['stages'][k].get('cancelled') else k


def legs_text(ev, ls):
    """The legs (legs()) by their stages: 'SS1-SS5, SS6'."""
    sd = shakedown_of(ev)
    return ', '.join(ss_name(ev, a) if b - a == 1 else 'SS%d-SS%d' % (a + 1 - sd, b - sd) for a, b in ls)


def location(ev, k):
    """Stage k's place: its location's Rally Weekend (rallyweekend.location_preset), or its own id when the app has
    none. An event may take its stages from several places (the user, 24 Nov 2026): the game holds one place a Rally
    Weekend (a stage from another one in a calendar crashed the game at the tyre allocation, 18 Nov 2026), so each run
    of stages in one place is a leg of its own (legs()), the car carried from one to the next (carried())."""
    st = ev['stages'][k]
    sid = st.get('stageId') or st.get('stage') or ''
    return rallyweekend.location_preset(sid) or sid


def carried(ev, k):
    """Stage k starts a leg on the same day as the stage before (a new place, legs()): the car goes on from that
    stage's finish line (put on at the start line or its Service Park: drive.lua, setup.damage), with no Service Park
    the event doesn't have (an extra one would let a driver repair what the others couldn't)."""
    if k and opens_rally(ev, k):                   # (SS1 after the shakedown: a fresh car, from a service park)
        return False
    return 0 < k < len(ev['stages']) and ev['stages'][k]['day'] == ev['stages'][k - 1]['day'] and \
        location(ev, k) != location(ev, k - 1)


REJOIN = 'back for SS'                             # (the server's reason on an entry back for its rejoin stage: liverallies.rejoin)


def car_goes_on(ev, k, entry=None):
    """Stage k starts a leg after the event's first, and the car there is the one that crossed the last finish line:
    carried() (a new place on the same day: on at the start line) and any later leg (a new place on a new day, a stage
    set up as a rally of its own: on at that leg's Service Park, where it can be repaired, drive.lua damage_where). The
    World Rally Series changes country at SS4's short service park and opens SS6 with a long one: the car came fresh to
    both, nothing to repair ("it just default full repairs between countries", issue #150, 18 Dec 2026). Not for a
    driver back for the rejoin stage after retiring (the server's rejoin: a repaired car, as the series' rules say)."""
    if not 0 < k < len(ev.get('stages') or []) or opens_rally(ev, k):   # (SS1 after the shakedown: a fresh car)
        return False
    if carried(ev, k):
        return True
    if not leg_starts(ev, k):
        return False
    e = (ev.get('entry') or {}) if entry is None else entry
    return not str(e.get('reason') or '').startswith(REJOIN)


def leg_of(ev, k, split=None):
    """The leg (an index of legs()) stage k is in; past the last stage, the last leg."""
    ls = legs(ev, split)
    return next((i for i, (a, b) in enumerate(ls) if a <= k < b), len(ls) - 1)


def entry_leg(ev, split=None):
    """The leg the driver's entry is on (the first for an entry not started)."""
    return leg_of(ev, (ev.get('entry') or {}).get('done', 0), split)


def leg_starts(ev, k):
    """Stage k is a leg's first (each one's: a Rally Weekend of its own, from its service park)."""
    return any(a == k for a, _b in legs(ev))


def calendar(ev, leg=0, split=None, start=None):
    """A leg of the event (server: /api/me/events) as the game's calendar takes it (rallyweekend.check_itinerary): its
    days from day 1, a service park before its first stage. start: from that stage of the leg on (a recovery after the
    game lost a finished stage: recover()), its service park as the event has it (none: the car's damage goes on at its
    start line, drive.lua; an extra service park would let the driver repair what they shouldn't). A superrally back in
    at `start` (the entry's superrally: server leagues.js superrallyAt) has a Service Park there, its own at the Power
    Stage where the event has none."""
    a, b = legs(ev, split)[leg]
    lead = a if not carried(ev, a) else -1         # (a new place on the same day: its service park as the event has it)
    rejoin = start if start is not None and (ev.get('entry') or {}).get('superrally') == start else -1
    if start is not None and a < start < b:
        a = start
    first = ev['stages'][a]['day']
    out = []
    for k, s in enumerate(ev['stages'][a:b], start=a):
        c = {'stage': s['stageId'], 'weather': s['weatherGame'], 'start': s['startSeconds'], 'day': s['day'] - first,
             'service': bool(s['service']) or k == lead or k == rejoin}
        if c['service'] and s.get('zone') in rallyweekend.ZONES:   # (the service park's kind: the game's Short / Long)
            c['zone'] = s['zone']
        # (dynamic weather: what it turns to and the server's seed, the same for every driver: ingamedrive.setup_of)
        if s.get('turnsToGame') in rallyweekend.WEATHERS and isinstance(s.get('weatherSeed'), int):
            c.update(turnsTo=s['turnsToGame'], seed=s['weatherSeed'], lengthM=s.get('lengthM') or 0)
        r = s.get('road')                          # (the road as it starts, set by the organizer: server conditions.js ROADS)
        if isinstance(r, dict):
            c['road'] = tuple(max(0.0, min(1.0, float(r.get(x) or 0))) for x in ('wet', 'snow'))
        out.append(c)
    return out


def starts_mid_day(ev, leg, start=None):
    """The calendar of this leg (from `start`) may open without a service park (rallyweekend.check_itinerary tail): a
    recovery's tail, or a new place on the same day (carried())."""
    a = legs(ev)[leg][0]
    return (start is not None and start > a) or carried(ev, a)


def leg_in(stages, ev, prefer=None, split=None):
    """The event's leg a calendar from the save (rallyweekend stages) is: the same stages, in order, on the same days.
    -> its index, or None. Legs alike (the same stages on the same days: an event driving one loop each leg) can't be
    told apart from the save: `prefer` (the leg the entry is on), if it is one of them, else the nearest before it (the
    leg just driven: its rally stays in the game until the next one is set up; event 315, 5 Dec 2026: SS5's one-stage leg
    read as SS2's, the same stage on the same day), else the first."""
    have = [(s['stage'].lower(), s['day']) for s in stages]
    alike = [i for i in range(len(legs(ev, split)))
             if have == [(str(c['stage']).lower(), c['day']) for c in calendar(ev, i, split)]]
    if prefer in alike:
        return prefer
    before = [i for i in alike if prefer is not None and i < prefer]
    return before[-1] if before else (alike[0] if alike else None)


def find_leg(stages, ev):
    """leg_in in either split, DAYS first: -> (split, leg), or None."""
    for split in (DAYS, OLD):
        i = leg_in(stages, ev, entry_leg(ev, split), split)
        if i is not None:
            return split, i
    return None


def find_tail(stages, ev):
    """A calendar from the save that is the end of one of the event's legs, from a later stage of it on (set up by
    recover() after the game lost a finished stage) -> (split, leg, its first stage), or None."""
    have = [(s['stage'].lower(), s['day']) for s in stages]

    def same_set_up(cal):
        # (its weather and start times too, where the save says them: a daily on the same stage is not a recovery)
        for s, c in zip(stages, cal):
            if 'weather' in s and c['weather'] in rallyweekend.WEATHERS and s['weather'] != rallyweekend.WEATHERS.index(c['weather']):
                return False
            if 'start' in s and abs(s['start'] - c['start']) > 60:
                return False
        return True
    for split in (DAYS, OLD):
        for i, (a, b) in enumerate(legs(ev, split)):
            for j in range(a + 1, b):
                if b - j != len(have):
                    continue
                cal = calendar(ev, i, split, start=j)
                if have == [(str(c['stage']).lower(), c['day']) for c in cal] and same_set_up(cal):
                    return split, i, j
    return None


def recover(ev, state, p):
    """After the game lost a stage the entry has counted (it crashed or hung past the finish line: the stage counted from
    its finish-line time, the rally in the game behind it or gone), the event goes on from the NEXT stage with the car as
    it finished that one (the app read its damage there and the server kept it: entry 'damage' {no, parts}), not from
    the stage again on a car as it was before (the user, 24 Nov 2026). Only within a leg (a leg starts with a fresh
    car anyway) and only when the damage at that finish is known; else None (the rally in the game goes on as before).
    state, p: rally_state(). -> {'start': stage index, 'leg', 'damage': {part: life points}} (the rally set up from that
    stage, its service park as the event has it; the damage put on at the Service Park or the start line: drive.lua)."""
    e = ev.get('entry') or {}
    done = e.get('done', 0)
    if e.get('status') != 'running' or not 0 < done < len(ev.get('stages') or []) or is_parked(ev['id']):
        return None
    if state == 'this':
        if p['done'] >= done:
            return None
    elif state != 'none':
        return None
    d = e.get('damage')
    if not isinstance(d, dict) or d.get('no') != done - 1 or not isinstance(d.get('parts'), dict):
        return None
    if state == 'none':
        ev['_split'] = setup_split(ev, done)
    if leg_starts(ev, done) and not car_goes_on(ev, done, e):
        return None
    out = {'start': done, 'leg': leg_of(ev, done), 'damage': dict(d['parts'])}
    whole = kept_car(ev['id'], done - 1, e)       # (the whole car at that line: this PC's, else the server's)
    if whole is not None:
        out['whole'] = whole
    return out


# The whole car at a stage's finish line (the game mod's ingame-finishcar.json: body, panels off, scratches and dirt,
# lights, wear, tyres, every part), kept on this PC with the event's stage. The server keeps only the parts' life
# points (entry 'damage'); when the game loses a stage after its finish (left from its results screen, a crash, a hang)
# or a leg goes on in a new place, the next stage's car gets this whole car (drive.lua load_whole), so going on from
# ACR DAILY looks as going on in the game does (the user, 26 Nov 2026). The newest few are kept.
CARS_DIR = os.path.join(settings.DIR, 'league-cars')
CARS_KEPT = 30


def _car_path(event_id, no):
    return os.path.join(CARS_DIR, 'event-%d-ss%d.json' % (int(event_id), int(no)))


def keep_car(event_id, no, whole):
    """The whole car at the finish line of the event's stage `no` (0-based) kept. -> True when written."""
    if not isinstance(whole, dict) or not isinstance(whole.get('car'), dict):
        return False
    try:
        os.makedirs(CARS_DIR, exist_ok=True)
        path = _car_path(event_id, no)
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(whole, f, separators=(',', ':'))
        os.replace(path + '.tmp', path)
        old = sorted((os.path.join(CARS_DIR, n) for n in os.listdir(CARS_DIR) if n.endswith('.json')),
                     key=os.path.getmtime, reverse=True)
        for p in old[CARS_KEPT:]:
            try:
                os.remove(p)
            except OSError:
                pass
        return True
    except (OSError, TypeError, ValueError):
        return False


def kept_car(event_id, no, entry=None):
    """keep_car's car for the event's stage `no`, or None. Not on this PC (another PC, a reinstall, the folder gone):
    the server's copy, sent with the stage (entry 'carState' {no, z}: pack_car's)."""
    try:
        with open(_car_path(event_id, no), encoding='utf-8') as f:
            whole = json.load(f)
        if isinstance(whole, dict) and isinstance(whole.get('car'), dict):
            return whole
    except (OSError, ValueError, TypeError):
        pass
    cs = (entry or {}).get('carState')
    if isinstance(cs, dict) and cs.get('no') == no:
        return unpack_car(cs.get('z'))
    return None


def _surface(ev, k):
    from .setupsui import surface_of                   # (late: the app's windows)
    st = (ev.get('stages') or [])[k]
    return surface_of(st.get('track')) or surface_of(st.get('stageId'))


def carried_car(ev, k, whole, car_id=None):
    """The car as it crossed the last finish line (kept_car), for stage k -> (the car, the setup to put on it or None).
    On another surface it comes without its setup: Sweden's ride height and springs went on to Alsace and Monte Carlo
    (Discord, 26 Dec 2026, the World Rally Series and a career rally). There: the setup picked for that very stage in
    SETUPS, else the one the driver last had on that surface in this event, else the game's own for the place. (A setup
    picked for any stage isn't taken: it may be the other surface's.) The same surface, or one not known: all of it."""
    if not isinstance(whole, dict) or not 0 < k < len(ev.get('stages') or []):
        return whole, None
    here, before = _surface(ev, k), _surface(ev, k - 1)
    if not here or not before or here == before:
        return whole, None
    from . import setups
    car = {x: v for x, v in whole.items() if x != 'setup'}
    try:
        got = setups.picked(str(car_id or ''), ev['stages'][k].get('stageId'))
    except Exception:
        got = None
    if got and got.get('stage'):
        return car, got['setup']
    for j in range(k - 2, shakedown_of(ev) - 1, -1):
        if _surface(ev, j) == here:
            own = setups.clean_setup((kept_car(ev['id'], j) or {}).get('setup'))
            if own:
                return car, own
    return car, None


CAR_STATE_MAX = 64000      # (the server's: src/leaguesapi.js carState)


def kept_game(ev, done):
    """The rally as the game saved it on the results screen of the event's stage `done` (the mod's NEXT STAGE save
    there, stopsave.lua; kept with that stage's car: leagueui._league_keep_game) -> its entry for
    rallyweekend.unpark(), or None."""
    import base64
    import binascii
    if done < 1:
        return None
    whole = kept_car(ev['id'], done - 1, ev.get('entry'))
    game = (whole or {}).get('game')
    if not isinstance(game, dict) or game.get('done') != done or not isinstance(game.get('entry'), str):
        return None
    try:
        return base64.b64decode(game['entry'], validate=True)
    except (binascii.Error, ValueError):
        return None


def restored(b, ev, done):
    """The save b with the event's rally put back as the game saved it after its stage `done` (kept_game), when that
    gives exactly the entry's place in the event -> the new save, or None."""
    value = kept_game(ev, done)
    if value is None:
        return None
    try:
        out = rallyweekend.unpark(b, value)
        state, p = rally_state(out, ev)
    except (saveslot.SaveError, struct.error, IndexError, ValueError):
        return None
    return out if state == 'this' and p['done'] == done else None


def pack_car(whole):
    """The whole car for the server: its JSON gzipped, base64 (~4 KB from ~12 KB). -> str, or None."""
    import base64
    import gzip
    try:
        return base64.b64encode(gzip.compress(json.dumps(whole, separators=(',', ':')).encode('utf-8'), 9)).decode('ascii')
    except (TypeError, ValueError):
        return None


def unpack_car(z):
    """pack_car's back -> the whole car, or None (not one)."""
    import base64
    import binascii
    import gzip
    try:
        whole = json.loads(gzip.decompress(base64.b64decode(z, validate=True)).decode('utf-8'))
    except (TypeError, ValueError, OSError, EOFError, binascii.Error):
        return None
    return whole if isinstance(whole, dict) and isinstance(whole.get('car'), dict) else None


def setup_split(ev, done):
    """The split an entry with `done` stages counted and no rally of the event in the game goes on in: OLD when `done`
    is where one of the old split's legs begins and not where one of DAYS' does (its last leg over, the next one to set
    up: as it was being driven), else DAYS."""
    if done and any(a == done for a, _b in legs(ev, OLD)) and not any(a == done for a, _b in legs(ev, DAYS)):
        return OLD
    return DAYS


def car_of(ev, name):
    """The event's car, or the car of its class the driver picked (by name or game id) -> its dict, or None."""
    for c in ev.get('cars') or []:
        if name and (name in (c['name'], c['id']) or norm(name) == norm(c['name'])):
            return c
    return None


def stage_ch(ev, k, car):
    """Stage k (0 = SS1) of an event as the judge takes a daily (judge.py, names.same_track / same_car)."""
    st = ev['stages'][k]
    ch = {'id': 'league:%d:%d' % (ev['id'], k), 'track': st['track'], 'menuName': st['name'], 'stageId': st['stageId'],
          'car': car['name'], 'carId': car['id'], 'carAliases': car.get('aliases') or [], 'route': st.get('route'),
          'penaltyMs': 0, 'splits': SPLITS, 'mode': 'weekend', 'eventId': ev['id'], 'stageNo': k,
          'weatherGame': st['weatherGame'], 'startSeconds': st['startSeconds'], 'weatherLabel': st.get('weatherLabel'),
          'timeLabel': st.get('time')}
    return ch


# (in English: what changed goes to the server with the DNF; the app shows them in its language: N_ marks them)
RULE_NAMES = {'respawn': N_('manual respawn'), 'damage': N_('damage'), 'intensity': N_('damage intensity'),
              'wear': N_('wear'), 'failures': N_('mechanical failures'), 'penalty': N_('penalties'),
              'hardcore': N_('Hardcore Mode'), 'tyres': N_('tyre damage')}
# the driving aids, as the game mod reads them (ingamehud.AIDS / DASH)
AID_NAMES = {'abs': N_('ABS'), 'tc': N_('traction control'), 'handbrake': N_('starting handbrake assist'),
             'gearbox': N_('gearbox'), 'clutch': N_('clutch')}
# what an event without driving aids forbids (rules assists 'off'): ABS and traction control only, in every event (the
# user, 4 Dec 2026: "NO ASSISTS = NO TC AND NO ABS ONLY. FOR THE WHOLE APP"); the starting handbrake assist, gearbox and
# clutch assist stay the driver's. (The server sends startAssist too, for apps up to 0.2.8 that still banned it.)
OFF_AIDS = ('abs', 'tc')
START_AID = 'handbrake'


START_NAME = N_('start sequence')      # (the game's Start Sequence Type: Quick puts the car on the start line, Complete has it driven there)


def aids_asked(rules):
    """What the event's rules ask of the driver's own Driving Assists -> {'abs': 0, 'tc': 0, 'start': 1}, those it asks, or
    None. The game mod holds them so from DRIVE until the game's main menu is back, then puts the driver's own back
    (aids.lua). start: 'complete' (a ranked session's, server/src/liverallies.js)."""
    out = {k: 0 for k in off_aids(rules)}
    if (rules or {}).get('start') == 'complete':
        out['start'] = 1
    return out or None


def start_broken(aids, rules):
    """The start the race is set to (aids: ingamehud.AIDS), where the event asks for the Complete one -> [what], [] when it is, or
    it can't be told."""
    asked = (aids_asked(rules) or {}).get('start')
    is_ = aids.get('start') if isinstance(aids, dict) else None
    return [START_NAME] if asked is not None and is_ is not None and is_ != asked else []


def once_started(rules):
    """The rules as a run under way is watched by: how it was to start is behind it (the start type may be changed in the pause
    menu then, for the driver's next stages elsewhere)."""
    return {k: v for k, v in rules.items() if k != 'start'} if rules and 'start' in rules else rules


def off_aids(rules):
    """The aids the rules forbid -> a tuple of OFF_AIDS keys, empty when each driver chooses."""
    r = dict(rallyweekend.RULES, **(rules or {}))
    if r.get('assists') != 'off':
        return ()
    return OFF_AIDS
_SAVE_AT = {rallyweekend.RESPAWN: 'respawn', rallyweekend.DAMAGE: 'damage', rallyweekend.INTENSITY: 'intensity',
            rallyweekend.WEAR: 'wear', rallyweekend.FAILURES: 'failures', rallyweekend.PENALTY_AT: 'penalty',
            rallyweekend.HARDCORE: 'hardcore'}


def changed_in_game(w, ev):
    """What of the event's set-up the game's save no longer holds: changed in the game's own menus before START RALLY
    (the game writes its save when a rally starts, and after each stage). w: rallyweekend.read_weekend(). -> [what],
    empty when nothing changed. Driving assists are the player's own and not part of an event."""
    at = _SAVE_AT
    out = [RULE_NAMES[at[o]] for o, v in rallyweekend._rules(ev.get('rules')).items() if w.get(at[o], v) != v]
    found = find_leg(w['stages'], ev)              # (a long event: the leg the save holds, in either split)
    tail = None if found else find_tail(w['stages'], ev)   # (or the end of one, from a recovery: recover())
    split, leg = found if found else tail[:2] if tail else (None, 0)
    cal, have = calendar(ev, leg, split, start=tail[2] if tail else None), w['stages']
    if len(have) != len(cal) or any(s['stage'].lower() != c['stage'].lower() or s['day'] != c['day'] for s, c in zip(have, cal)):
        out.append(N_('stages'))
    elif not w.get('old'):                         # (a set-up from before the game's update of 2026-10-06: no weather read)
        if any(s['weather'] != rallyweekend.WEATHERS.index(c['weather']) for s, c in zip(have, cal) if c['weather'] in rallyweekend.WEATHERS):
            out.append(N_('weather'))
        if any(abs(s['start'] - c['start']) > 60 for s, c in zip(have, cal)):
            out.append(N_('start times'))
        # (the kind the app wrote: Default, or the World Rally Series' Short / Long; none)
        if any(s['zone'] != rallyweekend.zone_of(c) for s, c in zip(have, cal)):
            out.append(N_('service parks'))
        # what the app writes for every stage besides (rallyweekend._put_block), as ACRK checks "track conditions": the
        # game leaves them as written through a run (a daily's save after its stage, report #175: all as written)
        # (the wetness the app writes for the weather, judged where the weather is the event's: a weather changed is
        # 'weather' already, whatever wetness came with it)
        def wet_changed(s, c):
            if c['weather'] not in rallyweekend.WEATHERS or s.get('weather') != rallyweekend.WEATHERS.index(c['weather']):
                return False
            return abs(s.get('wetness', 0) - rallyweekend.road_of(c)[0]) > 0.01

        def snow_changed(s, c):
            return abs(s.get('snow', 0) - (c['road'][1] if c.get('road') else 0.0)) > 0.001
        if any(s.get('grip', rallyweekend.GRIP) != rallyweekend.GRIP or snow_changed(s, c) or wet_changed(s, c)
               for s, c in zip(have, cal)):
            out.append(N_('track conditions'))
        # (a stage with dynamic weather runs its time at 1x, the game's switch on with the event's target and seed:
        # its weather moves only with the time of day, probed 29 Nov 2026)
        if any(s.get('accel', 0) != (1 if c.get('turnsTo') else 0) for s, c in zip(have, cal)):
            out.append(N_('time speed'))
        # (no dynamic weather: the stage's own weather drawn, or the dynamic switch on; the weather it would turn to is
        # not used then, and the game may leave its random switch on after a run, as the mod's live check sees: #679)
        if any((s.get('drawn') or not dynamic_ok(s, c)) if c.get('turnsTo') else (s.get('start_random') or s.get('dynamic'))
               for s, c in zip(have, cal)):
            out.append(N_('random weather'))
    return out


def dynamic_ok(s, c):
    """A stage's weather block in the save (rallyweekend) holds the event's dynamic weather (calendar's turnsTo, seed)."""
    return bool(s.get('dynamic')) and s.get('target') == rallyweekend.WEATHERS.index(c['turnsTo']) and s.get('seed') == c['seed']


def live_changed(s, rules):
    """changed_in_game for the race as the game runs it now, before the run (the game mod reads it: ingamehud.SETTINGS,
    app.game_settings), against the event's rules (rallyweekend.RULES with the event's over them). -> [what], empty when
    nothing changed. (The save says the same only once the stage is over.)"""
    return [RULE_NAMES[_SAVE_AT[o]] for o, v in rallyweekend._rules(rules).items() if s.get(_SAVE_AT[o], v) != v]


def aids_broken(aids, dash, rules):
    """The driving aids on that an event without them forbids (rules 'assists': 'off'): the player's, as the race
    applies them (aids: ingamehud.AIDS), or as the car has them now (dash: ABS / TC switched in the car) -> [what]
    (AID_NAMES), empty when none or the event leaves them to each driver."""
    off = off_aids(rules)
    if not off:
        return []
    aids, dash = (x if isinstance(x, dict) else {} for x in (aids, dash))
    on = {k for k in off if aids.get(k) or dash.get(k)}
    return [AID_NAMES[k] for k in off if k in on]


CAMERA_PROBLEM = N_('cockpit camera')
CAMERA_MOD_PROBLEM = N_('cockpit camera (mod required)')
CAMERA_PROBLEMS = (CAMERA_PROBLEM, CAMERA_MOD_PROBLEM)
CAMERA_NAMES = {0: N_('Bumper'), 1: N_('Bonnet'), 2: N_('Dashboard'), 3: N_('Cockpit'), 4: N_('Helmet'),
                5: N_('Chase near'), 6: N_('Chase far'), 7: N_('External'), 9: N_('External')}


def camera_broken(camera, rules, mod_alive=True):
    """Camera check for events with rules 'camera': 'cockpit'. Requires the UE4SS mod to be active and reporting an
    allowed interior cockpit view (camera['ok'] == 1). -> [what], [] when ok or not required."""
    if (rules or {}).get('camera') != 'cockpit':
        return []
    if not mod_alive or not isinstance(camera, dict):
        return [CAMERA_MOD_PROBLEM]
    return [] if camera.get('ok') == 1 else [CAMERA_PROBLEM]


# The pre-start check (app.check_rows): each setting not as the event says, what the game runs and what it must be, in
# the words of the game's own menus
_LEVEL_WORDS = {0: N_('Off'), 1: N_('Light'), 2: N_('Severe'), 3: N_('Realistic')}
_ON_OFF = {0: N_('Off'), 1: N_('On')}
VALUE_WORDS = {'respawn': {0: N_('Off'), 1: N_('On'), 2: N_('Realistic')}, 'damage': _ON_OFF, 'intensity': _LEVEL_WORDS,
               'wear': _LEVEL_WORDS, 'failures': _LEVEL_WORDS, 'penalty': {0: N_('Off'), 1: N_('Light'), 2: N_('Realistic')},
               'hardcore': _ON_OFF}
CHECK_ORDER = ('hardcore', 'damage', 'intensity', 'wear', 'failures', 'penalty', 'respawn')   # (the game's menu order)


def live_check(s, aids, dash, rules, camera=None, mod_alive=True):
    """live_changed + aids_broken + camera_broken, one row each: [(what, now, must be)], in English (N_: the app shows
    them in its language), in the game's menu order, the aids and camera last; empty when all is as the event says."""
    out = []
    if isinstance(s, dict):
        want = {_SAVE_AT[o]: v for o, v in rallyweekend._rules(rules).items()}
        for k in CHECK_ORDER:
            if k in want and s.get(k, want[k]) != want[k]:
                words = VALUE_WORDS[k]
                out.append((RULE_NAMES[k], words.get(s[k], str(s[k])), words.get(want[k], str(want[k]))))
    out.extend((name, N_('On'), N_('Off')) for name in aids_broken(aids, dash, rules))
    out.extend((name, N_('Quick'), N_('Complete')) for name in start_broken(aids, rules))
    cam_bad = camera_broken(camera, rules, mod_alive=mod_alive)
    if cam_bad:
        cur = CAMERA_NAMES.get((camera or {}).get('cam'), N_('External')) if (mod_alive and isinstance(camera, dict)) else N_('Mod off')
        out.append((N_('Camera'), cur, N_('Cockpit only')))
    return out


def conditions(rules):
    """The event's conditions in a few words, for the start line once its check has passed (app.check_ok_line): after a
    DRIVE or a CONTINUE (a crash, a recovery) the driver sees what the stage is run with (the user, 25 Nov 2026: "UI
    which warns them about the conditions and potential DNF") -> [(what, value)] in English (N_). Raises SaveError."""
    # only what the driver can still change on the start line: the game's pause menu there offers Driving Assists and
    # nothing of the race's settings (Hardcore Mode, damage, weather: locked since START RALLY; the user, 29 Nov 2026)
    rallyweekend.rule_values(rules)                # (rules it can't read: SaveError, as before)
    off = off_aids(rules)
    cam_part = [(N_('camera'), N_('Cockpit only'))] if (rules or {}).get('camera') == 'cockpit' else []
    if 'start' in (aids_asked(rules) or {}):
        cam_part.insert(0, (START_NAME, N_('Complete')))
    if not off:
        return [(N_('driving aids'), N_('allowed'))] + cam_part
    # (each one checked named, and what stays the driver's: "no aids" said nothing of which, the user, 2 Dec 2026)
    free = (N_('starting handbrake assist, gearbox and clutch assist') if START_AID not in off
            else N_('gearbox and clutch assist'))
    return [(AID_NAMES[k], N_('Off')) for k in off] + [(free, N_('allowed'))] + cam_part


def plausible(s):
    """Settings the mod read (ingamehud.SETTINGS) that a Rally Weekend can have: its menu has no penalties Off. A race
    read as all Off (damage, its levels, penalties: a stage restarted, 25 Nov 2026, Rally Madeira Legend SS7, a DNF the
    stewards cancelled) is not a reading to judge a run by."""
    return s.get('penalty') in (1, 2)


def daily_changed(w, item):
    """changed_in_game for a daily or a time trial stage: a one-stage Rally Weekend, as DRIVE wrote it (its stage,
    weather, start time and rules: the waiting run's item, app._await_official). -> [what], empty when nothing changed or
    the item doesn't say (one from before 0.1.5.6)."""
    if not item.get('stageId') or item.get('weather') is None or item.get('start') is None:
        return []
    ev = {'rules': item.get('rules'), 'stages': [{'stageId': item['stageId'], 'weatherGame': item['weather'],
                                                 'startSeconds': item['start'], 'day': 1, 'service': True}]}
    return changed_in_game(w, ev)


def same_calendar(stages, ev, leg=None):
    """A calendar from the save (rallyweekend stages) is this event's: one of its legs (leg: that one)."""
    i = leg_in(stages, ev, leg)
    if i is None and leg is None:                  # (the end of a leg, from a recovery: recover())
        return find_tail(stages, ev) is not None
    return i is not None and (leg is None or i == leg)


def rally_state(b, ev):
    """What the save holds for an event: ('none', None) no rally in progress; ('other', p) one that is not this
    event's; ('this', p) one of its legs, p['done'] of the event's stages finished (the leg's first stage on, as far as
    the game is in it), p['leg'] that leg. (rallyweekend.progress)"""
    p = rallyweekend.progress(b)
    if p is None:
        return 'none', None
    found = find_leg(p['stages'], ev)
    if found is None:
        tail = find_tail(p['stages'], ev)          # (the end of a leg, set up by a recovery: recover())
        if tail is None:
            return 'other', p
        split, leg, start = tail
        ev['_split'] = split
        return 'this', dict(p, done=start + p['done'], leg=leg, legDone=start - legs(ev)[leg][0] + p['done'], split=split,
                            tail=start)
    split, leg = found
    ev['_split'] = split                           # (the event goes on in the split its rally in the game is in)
    return 'this', dict(p, done=legs(ev)[leg][0] + p['done'], leg=leg, legDone=p['done'], split=split)


def owner_of(b, events):
    """The league event whose rally is in progress in the save: an entry of the driver's still running, else an event
    not started yet whose rally the game began with no stage driven. -> the event, or None."""
    p = rallyweekend.progress(b)
    if p is None:
        return None
    mine = [ev for ev in events if same_calendar(p['stages'], ev)]
    for ev in mine:
        if (ev.get('entry') or {}).get('status') == 'running':
            return ev
    for ev in mine:
        if not ev.get('entry') and p['done'] == 0 and same_calendar(p['stages'], ev, 0):
            return ev
    return None


def with_pending(events, items):
    """The events (server: /api/me/events) with the results still waiting to be sent (pending()) on top of their
    entries, so the app goes on from where the driver really is."""
    by_id = {ev['id']: ev for ev in events}
    for it in items:
        ev = by_id.get(it.get('eventId'))
        if not ev:
            continue
        e = ev.get('entry')
        if it['kind'] == 'start' and not e:
            ev['entry'] = {'status': 'running', 'done': 0, 'totalMs': 0, 'car': it.get('car'), 'reason': ''}
        elif e and e.get('status') == 'running' and it['kind'] == 'stage' and it.get('no') == e.get('done', 0):
            e['done'] = e.get('done', 0) + 1
            if it['no'] >= shakedown_of(ev):        # (the shakedown's time: in no total)
                e['totalMs'] = (e.get('totalMs') or 0) + it['timeMs'] + it['penaltyMs']
            if e['done'] >= len(ev['stages']):
                e['status'] = 'finished'
        elif e and it['kind'] in ('dnf', 'missed') and (it.get('no') or 0) < shakedown_of(ev):
            e['done'] = max(1, e.get('done', 0))   # (retired on the shakedown: on to SS1)
        elif e and e.get('status') == 'running' and it['kind'] == 'dnf':
            e['status'], e['reason'] = 'dnf', it.get('reason') or 'retired'
    return events


# ---- the game's own result of a stage (its time + its penalties)
def _key(e):
    return (e['started'], e['stage'].lower(),
            tuple((r['car'].lower(), round(r['time'], 3), round(r['penalty'], 3)) for r in e['runs']))


def known(b):
    """The game's results in the save now: official() then finds only a new one. Told apart by their stamp, stage and
    times, not their stamp alone as a daily's (rallyweekend.known): a rally's later stages may carry the stamp of its
    set-up, and a stage may be driven days after it."""
    return {_key(e) for e in rallyweekend.results(b)}


def known_to_json(known):
    """known() as JSON can keep it (waiting.py) -> list."""
    return [[k[0], k[1], [list(r) for r in k[2]]] for k in sorted(known or (), key=repr)]


def known_from_json(items):
    return {(k[0], k[1], tuple(tuple(r) for r in k[2])) for k in items or ()}


def official(b, stage_id, car_id, before):
    """The game's result of the stage just driven: a new one (not in `before` = known() at its start) on stage_id with
    car_id -> {'time', 'penalty', 'total', 'splits', 'started'}, or None. The latest one if there are several."""
    for e in reversed(rallyweekend.results(b)):
        if _key(e) not in before and e['stage'].lower() == stage_id.lower() and len(e['runs']) == 1 and \
                e['runs'][0]['car'].lower() == car_id.lower():
            r = e['runs'][0]
            return {'time': r['time'], 'penalty': r['penalty'], 'total': round(r['time'] + r['penalty'], 3),
                    'splits': r['splits'], 'started': e['started']}
    return None


# ---- a league rally set aside while a daily is driven
def park_path(event_id):
    return os.path.join(PARK_DIR, 'event-%d.bin' % int(event_id))


def is_parked(event_id):
    return os.path.exists(park_path(event_id))


def park(b, event_id):
    """Set the event's rally aside: -> the save without it (to write); the rally waits in a file for unpark()."""
    out, value = rallyweekend.park(b)
    os.makedirs(PARK_DIR, exist_ok=True)
    tmp = park_path(event_id) + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(value)
    os.replace(tmp, park_path(event_id))
    return out


def unpark(b, event_id):
    """-> the save with the event's parked rally back in it (forget_parked() once that is written)."""
    with open(park_path(event_id), 'rb') as f:
        return rallyweekend.unpark(b, f.read())


def forget_parked(event_id):
    try:
        os.remove(park_path(event_id))
    except OSError:
        pass


# ---- the player's own Rally Weekend in progress (one no league event of theirs holds): set aside the same way for a
# daily or an event, kept until the player puts it back from the app (PUT BACK over the dailies), newest first
LOCATIONS = {'Montecarlo': 'Monte Carlo'}


def describe(p, preset):
    """rallyweekend.progress() of a rally and its calendar preset -> {'location', 'stages', 'done'}."""
    loc = re.match(r'^([A-Za-z]+?)Weekend', preset or '')
    loc = loc.group(1) if loc else 'Rally Weekend'
    return {'location': LOCATIONS.get(loc, loc), 'stages': len(p['stages']), 'done': p['done']}


def own_parked():
    """The player's own rallies set aside, newest first: [{'path', 'location', 'stages', 'done', 'at'}]."""
    try:
        names = sorted((n for n in os.listdir(PARK_DIR) if n.startswith('own-') and n.endswith('.bin')), reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        path = os.path.join(PARK_DIR, n)
        try:
            with open(path[:-4] + '.json', encoding='utf-8') as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = {'location': 'Rally Weekend', 'stages': 0, 'done': 0, 'at': os.path.getmtime(path)}
        out.append(dict(info, path=path))
    return out


def park_own(b):
    """Set the player's own rally in progress aside: -> the save without it (to write); the rally waits in a file
    (own_parked) for unpark_own()."""
    p = rallyweekend.progress(b)
    if p is None:
        raise saveslot.SaveError('no rally in progress to set aside')
    info = dict(describe(p, rallyweekend.read_weekend(b)['preset']), at=time.time())
    out, value = rallyweekend.park(b)
    os.makedirs(PARK_DIR, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    path = os.path.join(PARK_DIR, 'own-%s.bin' % stamp)
    k = 1
    while os.path.exists(path):
        k += 1
        path = os.path.join(PARK_DIR, 'own-%s-%d.bin' % (stamp, k))
    with open(path[:-4] + '.json', 'w', encoding='utf-8') as f:
        json.dump(info, f)
    with open(path + '.tmp', 'wb') as f:
        f.write(value)
    os.replace(path + '.tmp', path)
    return out


def unpark_own(b, path):
    """-> the save with the player's own rally from `path` back in it (forget_own() once that is written)."""
    with open(path, 'rb') as f:
        return rallyweekend.unpark(b, f.read())


def forget_own(path):
    for p in (path, path[:-4] + '.json'):
        try:
            os.remove(p)
        except OSError:
            pass


def own_of_event(b, ev, done):
    """Among the player's own rallies set aside (own_parked), newest first: one that is this event's rally with `done`
    stages driven. The app sets an event's rally aside as the player's own when the entry is a DNF (owner_of only
    knows running entries); if an admin reinstates the entry, that is where its rally is. Each is tried on b in memory.
    -> its path, or None."""
    for x in own_parked():
        try:
            with open(x['path'], 'rb') as f:
                state, p = rally_state(rallyweekend.unpark(b, f.read()), ev)
        except (OSError, saveslot.SaveError, struct.error, IndexError):
            continue
        if state == 'this' and p['done'] == done:
            return x['path']
    return None


def put_back(b, path, events=()):
    """The player's own rally from `path` back in the save b. The rally in progress there now, if any, is set aside
    first: a league event's as that event's, any other as the player's own. -> (the save, what was set aside: the
    event, 'own' or None)."""
    moved = None
    if rallyweekend.progress(b) is not None:
        ev = owner_of(b, events)
        b, moved = (park(b, ev['id']), ev) if ev else (park_own(b), 'own')
    return unpark_own(b, path), moved


# ---- DRIVE on an event: what to do with the game's save
class Gone(Exception):
    """The event's rally is no longer in the game (retired, finished elsewhere, replaced): the entry is a DNF."""


def plan(ev, b, events=()):
    """What DRIVE on an event does with the save b (the game closed). -> (action, details):
      ('setup', None)            not started: the event's rally set up from the start (a long event: its first leg;
                                 started: the leg the entry is on)
      ('next-leg', leg)          a long event's earlier leg in the game, its stages all counted: the next leg set up
      ('reset', None)            not started, but its rally in the game was driven or changed without ACR Daily: thrown
                                 away and set up from the start
      ('resume', done)           this event's rally is in the game, `done` stages driven: just start the game. Fewer
                                 than the entry has (the game took its rally back): those are driven again, for nothing
      ('setup', None)            also for a started entry whose rally the game dropped: driven again from SS1
      ('missed', done)           more stages done in the game (`done`) than the entry has, in an event with the
                                 retirement rule: those count as retired (sent as missed), then resume
      ('unpark', None)           this event's rally was set aside for a daily: put it back
      ('unpark-own', path)       this event's rally was set aside as the player's own (while the entry was a DNF, since
                                 reinstated): put it back as the event's
      ('park-other', ev2)        first set aside the rally of another started event (ev2), then go on
      ('park-own', info)         first set aside the player's own rally in progress (describe()), then go on
      ('restore', done)          a started entry whose rally the game dropped (or has fewer stages of), kept as the game
                                 saved it on the last stage's results screen (kept_game): put back, car and all
    Raises Gone when the game's rally has more of this event's stages done than the entry (driven without the app),
    in an event without the retirement rule."""
    entry = ev.get('entry') or {}
    status, done = entry.get('status'), entry.get('done', 0)
    if status == 'dsq':
        raise saveslot.SaveError(_('The stewards disqualified you from this event: %s') % (entry.get('reason') or _('no reason given')))
    if status in ('finished', 'dnf'):
        raise saveslot.SaveError(_('You have finished this event.') if status == 'finished' else
                                 _('You have retired from this event.'))
    state, p = rally_state(b, ev)
    if state == 'other':
        other = owner_of(b, [e for e in events if e['id'] != ev['id']])
        if other:
            return 'park-other', other
        return 'park-own', describe(p, rallyweekend.read_weekend(b)['preset'])
    if status == 'running':
        need = leg_of(ev, done)
        if state == 'this' and p['leg'] < need:
            # the game holds a leg before the entry's (its stages all counted: a long event's rally, legs()): the leg
            # the entry is on set up instead
            return 'next-leg', need
        if is_parked(ev['id']):
            if state == 'this':                 # (both: the one in the game is the newer one)
                return 'resume', p['done']
            return 'unpark', None
        if state == 'this' and p['done'] == done:
            return 'resume', done
        if state == 'this' and p['done'] < done:
            # the game took its rally back (quit away from a service park, a crash...): put back as the game saved it
            # on the last stage's results screen when this PC or the server has that (the mod's save there), else the
            # stages counted stand, and driven again they count for nothing; the next one counts as usual (from 0.1.5,
            # as ACRK's Real Rally)
            if restored(b, ev, done) is not None:
                return 'restore', done
            return 'resume', p['done']
        if state == 'this' and done < shakedown_of(ev) and (ev.get('rules') or {}).get('shakedownAgain'):
            return 'next-leg', 0                    # (the shakedown to drive again, its last run still in the game: set up afresh)
        if state == 'this' and (done < shakedown_of(ev) or (ev.get('rules') or {}).get('retire')):
            # (the shakedown too, whatever the rules say: it counts for nothing)
            # stages driven without the app watching: with the event's retirement rule they count as retired (the
            # slowest time + its minutes) and the entry goes on (from 0.1.5; leagueui sends them as missed)
            return 'missed', p['done']
        if state == 'this':
            raise Gone(said_n('the rally in the game has %d completed stage, not %d: a stage was driven without '
                              'ACR Daily running',
                              'the rally in the game has %d completed stages, not %d: a stage was driven without '
                              'ACR Daily running', p['done'], p['done'], done))
        own = own_of_event(b, ev, done)          # set aside as the player's own while the entry was a DNF (reinstated)
        if own:
            return 'unpark-own', own
        if state == 'none' and restored(b, ev, done) is not None:
            # no rally of it in the game (another PC, the save lost): the game's own save of the last stage's results
            # screen (the mod's, kept with that stage's car here or on the server) puts it back where the entry is
            return 'restore', done
        # no rally of it in the game: the next leg of the old split after one of its legs (setup_split), or the game
        # dropped its rally: set up afresh, the stages counted are driven again (and count for nothing)
        ev['_split'] = setup_split(ev, done)
        return 'setup', None
    # not started yet: its rally in the game is used as it is only if nothing was driven and nothing changed in the
    # game's menus (and it is not in the old split: set up by days instead); otherwise it is thrown away and set up again
    # (nothing of it counted)
    if state == 'this':
        if p['leg'] == 0 and p['done'] == 0 and p['split'] == DAYS and \
                not changed_in_game(rallyweekend.read_weekend(b), ev):
            return 'resume', 0
        ev['_split'] = DAYS
        return 'reset', None
    ev['_split'] = DAYS
    return 'setup', None


def rules_back(b, ev):
    """The save b with the event's rules put back on the rally in it (rallyweekend.put_rules: what DRIVE wrote, before
    anything was changed in the game's menus) -> the new save, or None when it holds them already. Raises SaveError."""
    out = rallyweekend.put_rules(b, ev.get('rules'))
    return out if out != b else None


def rally_from(ev, action, details, done):
    """The stage (index) the rally in the game starts from once plan()'s action is done, for the entry that has `done`
    stages counted: 'resume' goes on where the game is (`details`), a set-up starts the leg the entry is on, at that
    leg's first stage (not SS1: an event across places or days is several rallies in the game, each from its own first
    stage; a driver told "drive SS1 to SS5 again" for a rally that begins at SS6 asked 26 Nov 2026), anything else is
    where the entry is. Fewer than `done`: those stages are driven again, for nothing."""
    if action == 'resume':
        return details
    if action in ('setup', 'reset', 'next-leg'):
        leg = details if action == 'next-leg' else leg_of(ev, done)
        return min(done, legs(ev)[leg][0])
    return done


def apply_plan(ev, car, action, details, b):
    """-> the new save for plan()'s action (not written), or None when there is nothing to write ('resume').
    'park-other' and 'park-own' only park; call plan() again after them. Raises Gone when the rally put back is not
    where the entry is (stages driven without the app)."""
    entry = ev.get('entry') or {}
    done = entry.get('done', 0)
    if action == 'setup':                     # (the leg the entry is on: the first one for an entry not started)
        ev['_split'] = setup_split(ev, done) if entry.get('status') == 'running' else DAYS
        leg = leg_of(ev, done)
        return rallyweekend.apply_event(b, calendar(ev, leg), car['id'], ev.get('rules'), tail=starts_mid_day(ev, leg))
    if action == 'reset':                     # the event's rally in the game, unusable: thrown away, set up again
        ev['_split'] = DAYS
        return rallyweekend.apply_event(rallyweekend.park(b)[0], calendar(ev), car['id'], ev.get('rules'))
    if action == 'next-leg':                  # the leg before, done with: thrown away, the next one set up
        return rallyweekend.apply_event(rallyweekend.park(b)[0], calendar(ev, details), car['id'], ev.get('rules'),
                                        tail=starts_mid_day(ev, details))
    if action == 'unpark':
        out = unpark(b, ev['id'])
        state, p = rally_state(out, ev)
        if state == 'this' and p['leg'] < leg_of(ev, done):            # (an earlier leg, done with: the next one)
            leg = leg_of(ev, done)
            return rallyweekend.apply_event(rallyweekend.park(out)[0], calendar(ev, leg), car['id'],
                                            ev.get('rules'), tail=starts_mid_day(ev, leg))
        if state != 'this' or p['done'] > done:     # (fewer: driven again, as plan()'s 'resume')
            n = p['done'] if p else 0
            raise Gone(said_n('the rally set aside has %d stage done, not %d', 'the rally set aside has %d stages done, not %d',
                              n, n, done))
        return out
    if action == 'unpark-own':                # the event's rally, set aside as the player's own: back as the event's
        out = unpark_own(b, details)
        state, p = rally_state(out, ev)
        if state != 'this' or p['done'] != done:
            raise Gone(said('the rally set aside is not where the entry is'))
        return out
    if action == 'restore':                   # the rally as the game saved it on the last stage's results screen
        out = restored(b, ev, done)
        if out is None:
            raise saveslot.SaveError(_('The rally kept for this event could not be put back in the game.'))
        return out
    if action == 'park-other':
        return park(b, details['id'])
    if action == 'park-own':
        return park_own(b)
    return None


# ---- stage results waiting to be sent (offline, or the server busy): sent in order, oldest first
def pending():
    try:
        with open(PENDING, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def save_pending(items):
    os.makedirs(settings.DIR, exist_ok=True)
    tmp = PENDING + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(items[-50:], f)
    os.replace(tmp, PENDING)
