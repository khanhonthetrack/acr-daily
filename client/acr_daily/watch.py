"""WATCH (0.2, the user, 21 Nov 2026: "a WATCH mode, where you can select people (ghosts) right now driving on stage ...
the broadcast of the current dailies: who's currently on stage, what's the best times now, how it compares").

WATCH on a daily or a time trial takes the game to its stage (its in-game DRIVE, as DRIVE does), and at the start line
the game's camera goes onto another driver's car: the live ghost cars (livelink.py: the relay's drivers on the stage,
the game mod moves a real car for each), one followed, the camera behind it (mod main.lua: its own camera, moved every
frame). Over the game, a broadcast (ig_watch.py): who is on the stage, how far, their time and the gap to today's #1 at
the same place on the road (the #1's run, the daily's ghost: judge.Ghost), the day's best times, the followed driver
big. The wheel's / pad's / keyboard's Left / Right: the driver before / after; Up / Down: the camera; Select / Enter:
the spectator menu (all said on the broadcast, small under the ACR DAILY mark: ig_watch.overlay). Your own car, the
one the game was set up with, is out of sight while another is followed (mod main.lua watch_tick).

Nothing counts while watching: a run started meanwhile is practice (app._daily_started, ttui). Leaving the stage (the
game's pause menu, MAIN MENU) ends it.
"""
import math
import time

from . import eventroom
from .i18n import _

# the cameras (mod main.lua): auto = the director cutting between them, as a rally's TV broadcast (the user, 21 Nov
# 2026: "As default, the camera should be like TV (sometimes TV sometimes cockpit etc.)")
CAMS = ('auto', 'tv', 'incar', 'seat', 'cockpit', 'onboard', 'bonnet', 'wheel', 'chase', 'far', 'heli', 'side',
        'free')
CAM_NAMES = {'auto': _('AUTO'), 'tv': _('TV'), 'incar': _('IN-CAR'), 'seat': _('PASSENGER SEAT'), 'cockpit': _('COCKPIT'), 'onboard': _('ONBOARD'), 'bonnet': _('BONNET'), 'wheel': _('WHEEL'),
             'chase': _('CHASE'), 'far': _('FAR'), 'heli': _('HELICOPTER'), 'side': _('SIDE'), 'high': _('HIGH'),
             'front': _('FRONT'), 'free': _('FREE CAM')}
# FREE CAM (mod freecam.lua; the user, 16 Dec 2026: "fly around like drone and watch people driving, seeing usernames"):
# flown with the mouse and W A S D, on nobody; F goes to it and back, LEFT / RIGHT fly over to the next driver. The
# driver nearest to it counts as the one followed (their engine, the commentators): this much nearer (m) to take over.
FREE_STICK_M = 30.0
GRAPHICS = ('full', 'clean', 'off')        # all of the broadcast / the driver bar and dash only / nothing
GRAPHICS_NAMES = {'full': _('FULL'), 'clean': _('CLEAN'), 'off': _('OFF')}
FALLBACK_S = 3.0                  # the followed driver gone from the relay this long: the next one
BOARD_ASK_S, BOARD_ASKS = 5.0, 8 # a finished car's run looked for on the board: this often, this many times
OFFICIAL_MATCH_MS = 1500         # a board run is the finish just seen when their stage clocks are this close
STANDING_NEXT_S = 12.0           # the followed car standing (its finish played back: 5 s late) this long: one driving
ROUTE_AHEAD_M, ROUTE_STEP_M = 520.0, 10.0  # the road ahead of the followed car the mod is told (its TV cameras)
AERIAL_STEP_M, AERIAL_MAX = 25.0, 600       # the whole road for the flyover while nobody is on the stage
GRACE_S = 15.0                    # a driver just heard: the website's list may not name them yet (in_event)
LIST_STALE_S = 60.0               # the website's live list older than this is not known (in_event: the relay's room alone)
AUTO_DRIVER_S = 40.0              # AUTO driver: another driver at most this often
PARKED_S = 20.0                   # TV: every car standing at its start this long -> the studio until one moves
NEXT_STAGE_S = 150.0              # TV's NEXT STAGE: the game in its menus this long after it is not WATCH left
# the spectator menu's lines (Up / Down between them, Left / Right change them, Select / Back close it)
MENU = ('driver', 'camera', 'auto_driver', 'graphics', 'splits', 'commentary')
# the commentators (commentator.py): voice and words, voice only, off (SETTINGS > Commentary keeps the same)
COMMENTARY = ('on', 'off')
REPLAY_MENU = ('play', 'speed', 'camera', 'graphics', 'splits')   # (a REPLAY watched: replayplay.py)


def before_start(d):
    """A relay driver not started yet: standing at the start line, or driving there from the Service Park (their app's
    standing run, its id below 0: livelink.LiveLink._stand / _pre_move). One standing after their finish keeps their run."""
    run = getattr(d, 'run', None)
    return bool(getattr(d, 'pre', False)) or (isinstance(run, int) and run < 0)


class Watch:
    tv = False
    start_parked = False
    _parked_since = None
    _next_stage_at = -1e9

    def next_stage(self, now=None):
        """TV / RANKED TV going on to its rally's next stage by the game's NEXT STAGE (ig_tv, ig_rtv): the menus the
        game goes through meanwhile don't end WATCH (passing)."""
        self._next_stage_at = time.monotonic() if now is None else now

    def passing(self, now):
        """Between two stages of TV's rally (next_stage) for at most NEXT_STAGE_S."""
        return now - self._next_stage_at < NEXT_STAGE_S

    def __init__(self, app):
        self.app = app
        self.on = False
        self.kind, self.slot = None, None     # 'daily' / 'tt' / 'event', its slot (an event's: its stage number)
        self.event, self.prefer = None, None  # (an event's stage: start())
        self.target = None                    # the followed driver: the relay's id (int)
        self.cam = 0
        self.since = None
        self._lost_at = None
        self._standing_at = None              # (the followed car standing since: followed())
        self.on_stage = False                 # (been on the stage since WATCH began: back in the menus ends it)
        self.menu = None                      # the spectator menu: None (closed) or the line on (MENU's index)
        self.graphics = 'full'
        self.splits = True                    # the split times beside the driver bar
        self.auto_driver = False              # the director picks the driver too
        self._auto_at = 0.0
        self.shot = None                      # the camera on now, as the mod says (main.lua: tv, onboard...)
        self.shot_at = 0.0                    # (when it changed: its name shown a moment)
        self.replay = None                    # a REPLAY watched: its car the only one (replayplay.ReplayDriver)
        self.cam_at = None                    # where the game's camera is (x, y, z in m, as a driver's pose: ghostui)
        self.free_from = 0                    # (FREE CAM: the camera it was on before, F's way back)
        self.hops = 0                         # (FREE CAM: how many times over to another driver: the mod moves on a new one)
        self._hop_until = 0.0

    # ---- on / off
    def start(self, kind, slot, event=None, prefer=None):
        """kind 'daily' / 'tt' (slot: its slot), or 'event' (a championship's, a cup's, a 1V1's stage: slot its stage
        number, event its own dict, event_held()). prefer: the Steam id of the driver to follow first (WATCH's list)."""
        self.on, self.kind, self.slot = True, kind, slot
        self.own_car = None                   # (the car the game was set up with, ig_watch._go: livery_for)
        self.event = event if kind == 'event' else None
        self.prefer = prefer
        # (a driver picked on WATCH's list: shown driving whatever run it is; WATCH DAILY alone shows the daily's)
        self.pinned = str(prefer) if prefer else None
        self.target, self.cam, self.since, self._lost_at = None, 0, time.monotonic(), None
        self.on_stage = False
        self.menu, self.shot = None, None
        self.replay = None                    # (a TV replay left from the stage before: not on this one)
        self.tv = False                       # (TV's: ig_tv.py, set by ig_watch.start)
        self.start_parked = False             # (TV: every car waiting at its start: the studio meanwhile, followed())
        self._parked_since = None
        self.cam_at, self.free_from, self._hop_until = None, 0, 0.0
        if self.copilot():                    # (COPILOT's co-driver: in the car, beside the driver, as the real one)
            self.cam = CAMS.index('seat')     # (the passenger seat: next to the driver, not between the headrests)
            self.graphics = 'off'

    def stop(self):
        self.on = False
        self.target = None
        self.event = None
        self.replay = None
        self.sync_want()                             # (nobody asked for by id any more)
        self.drivers()                               # (their playback back to as soon as it can be: driving)

    def want_ids(self):
        """The Steam ids WATCH asks the relay for from any room (livelink.set_want): everyone on the watched event's
        live list as the server has it (driving, and just finished: standing a minute), and the driver picked."""
        r = getattr(self, 'replay', None)
        if not self.on or (r is not None and not getattr(r, 'tv_clip', False)):   # (TV's replay: the stage goes on)
            return set()
        out = {str(x['steamId']) for x in (self.held().get('live') or ())
               if isinstance(x, dict) and x.get('steamId')}
        if getattr(self, 'pinned', None):
            out.add(str(self.pinned))
        return out

    def sync_want(self):
        """Tells the relay link who WATCH wants (want_ids); called every tick while watching, and on stop."""
        live = getattr(getattr(self.app, 'ghostcars', None), 'live', None)
        fn = getattr(live, 'set_want', None)
        if fn is not None:
            try:
                fn(self.want_ids())
            except Exception:
                pass

    def ch(self):
        """The watched stage's challenge (a daily's / a time trial's / an event stage's), or None."""
        return self.held().get('ch')

    def judge(self):
        return self.held().get('judge')

    def room(self):
        """The relay's room for the watched stage: a ranked session's or a COPILOT crew's own, else the watched event's
        (eventroom.py: only those driving that daily / time trial / event), or None."""
        ev = getattr(self, 'event', None) if self.on else None
        if ev and ev.get('kind') == 'live' and ev.get('eventId'):
            return 'live:%d' % int(ev['eventId'])
        if ev and ev.get('kind') == 'copilot' and ev.get('eventId'):   # (a COPILOT crew's: its driver only, copilot.py)
            return 'cp:%d' % int(ev['eventId'])
        # (the event's own room, as its drivers are in: only those doing the daily / the time trial / the event, not
        # free practice on the same stage, the user, 26 Nov 2026: eventroom.py)
        if not self.on:
            return None
        if self.kind == 'school':                 # (WATCH SCHOOL: everyone driving freely there, school.py)
            from . import school
            return school.ROAM
        if self.kind in ('daily', 'tt'):
            return eventroom.for_challenge(self.kind, self.ch())
        return eventroom.for_event(ev) if ev else None

    def copilot(self):
        """Watching as a COPILOT crew's co-driver (copilot.py): the driver's car from inside, the notes over it."""
        ev = getattr(self, 'event', None) if self.on else None
        return bool(ev and (ev.get('kind') == 'copilot' or ev.get('crew')))   # (or a CUSTOM crew's: customcrew.py)

    # ---- the drivers on the stage
    def drivers(self):
        """The relay's drivers on the stage now (livelink.LiveDriver), the furthest on first. A REPLAY: its car only."""
        if self.on and getattr(self, 'replay', None) is not None:
            return [self.replay] + list(getattr(self.replay, 'pair', None) or ())   # (TV's comparison: two cars)
        g = getattr(self.app, 'ghostcars', None)
        live = getattr(g, 'live', None)
        if self.on:
            self.sync_want()                         # (the event's drivers from whatever relay room they are in)
        out = list(live.others()) if live is not None else []
        from .livelink import COPILOT_DELAY_MS, WATCH_DELAY_MS
        floor = (COPILOT_DELAY_MS if self.copilot() else WATCH_DELAY_MS) if self.on else 0
        for d in out:                                # (a broadcast's steady delay: livelink.WATCH_DELAY_MS)
            d.floor_ms = floor
        # only the cars of what is watched: the relay has everyone on the stage, so a driver practising it in another
        # car (a Skoda Fabia on a Delta S4 daily, 24 Nov 2026) was followed, timed against the day's board. (Not for a
        # CODRIVER crew: the co-driver follows their own driver, whatever the car.)
        if not self.copilot():
            now = time.monotonic()
            pin = getattr(self, 'pinned', None)
            out = [d for d in out if (pin and str(getattr(d, 'sid', '') or '') == pin) or
                   (self.fits(d.car) and self.in_event(d, now))]
        rows = [(self.where(d), d) for d in out]
        # (the cars driving first, furthest on first; then the ones standing: at the start, or after their finish)
        rows.sort(key=lambda x: (bool(getattr(x[1], 'standing', False)), -(x[0]['progress'] if x[0] else -1)))
        return [d for _w, d in rows]

    def event_ids(self, now=None):
        """Who is in the watched event, as the server has them: (Steam ids, lowercase names) of the drivers on its live
        list (the "WATCH · n LIVE" count's) and of those with a result on its board; None while that list is not known
        (not fetched yet, or older than LIST_STALE_S: the relay's room alone then)."""
        h = self.held()
        live = h.get('live')
        now = time.monotonic() if now is None else now
        if live is None or not h.get('live_at') or now - h['live_at'] > LIST_STALE_S:
            return None
        sids, names = set(), set()
        listed = [x for x in live if isinstance(x, dict) and x.get('state', 'live') == 'live']
        listed += [x for x in (h.get('board') or {}).get('entries') or () if isinstance(x, dict)]
        for x in listed:
            if x.get('steamId'):
                sids.add(str(x['steamId']))
            if x.get('name'):
                names.add(str(x['name']).strip().lower())
        return sids, names

    def in_event(self, d, now=None):
        """Is this relay driver one of the watched event's? The relay's room is the event's (eventroom.py), but an app
        from before it, or a run that doesn't count (no stake on the wager daily), shares it without being in the event:
        a car driving that the server's list does not name is not shown (the user, 26 Nov 2026: the WATCH number and the
        cars shown are the event's alone, "not anything else"). A car standing, at the start or after the finish, is
        the room's; a run just begun is given GRACE_S for the website's list to name it."""
        now = time.monotonic() if now is None else now
        if self.kind == 'school':                 # (the school's free drive: its room is everyone's, no list to ask)
            return True
        if self.kind == 'daily':
            return self._daily_ok(d, now)
        if getattr(d, 'event_run', None) == (self.held().get('eventId'), self.slot):
            # (this run was on the list: shown to its finish and its roll-out. The list leaves a driver out as they cross the
            # line, TV and WATCH playing 5 s behind: the car vanished about 100 m before it, the user, 2 Jan 2027, "i dont
            # see cars crossing the finish line"; the dailies had the same until 30 Nov 2026, _daily_ok. A new run of
            # theirs is another LiveDriver, without the mark)
            return True
        key = self.held().get('session')
        if key and getattr(d, 'sid', None):
            # (the same road twice in a session, the World Rally Series' SS1 and SS3: who is on the other one is not
            # this stage's, though they have a time on it)
            from . import ig_rtv
            no = ig_rtv.stage_of((getattr(self.app, 'lr_data', None) or {}).get(key), d.sid)
            if no is not None and no != self.slot:
                return False
        if getattr(d, 'standing', False):
            return True
        who = self.event_ids(now)
        if who is None:
            return True
        sid = str(getattr(d, 'sid', '') or '')
        name = (getattr(d, 'name', '') or '').strip().lower()
        if (sid and sid in who[0]) or (not sid and name in who[1]):
            if self.kind == 'event' and any(
                    isinstance(x, dict) and x.get('state', 'live') == 'live' and
                    (str(x.get('steamId') or '') == sid if sid else (x.get('name') or '').strip().lower() == name)
                    for x in self.held().get('live') or ()):
                try:
                    d.event_run = (self.held().get('eventId'), self.slot)
                except AttributeError:
                    pass
            return True
        return now - getattr(d, 'born', now) < GRACE_S

    def _daily_ok(self, d, now):
        """WATCH DAILY shows only the daily's own runs: a driver on its live list (the server lists only the run that
        counts: index.js countingRun), or one not timed yet who has just started (GRACE_S for the list to name them).
        One with a time on today's board (finished, or DNF) driving it again is practice: not shown (the user, 29 Nov
        2026: "ONLY a driver who is currently doing THE DAILY ... and who HAS NOT HAD time yet"). Standing at the start:
        shown while not timed yet; standing after the finish: while the live list keeps their finish (a minute)."""
        h = self.held()
        live = h.get('live')
        if live is None or not h.get('live_at') or now - h['live_at'] > LIST_STALE_S:
            return True                          # (the list not known: the relay's room alone, as before)
        sid = str(getattr(d, 'sid', '') or '')
        name = (getattr(d, 'name', '') or '').strip().lower()

        def has(rows):
            for x in rows:
                if not isinstance(x, dict):
                    continue
                if (sid and str(x.get('steamId') or '') == sid) or \
                        (not sid and name and (x.get('name') or '').strip().lower() == name):
                    return True
            return False
        on = has(x for x in live if isinstance(x, dict) and x.get('state', 'live') == 'live')
        done = has(x for x in live if isinstance(x, dict) and x.get('state') in ('finished', 'dnf'))
        timed = has((h.get('board') or {}).get('entries') or ())
        if on:
            try:
                d.daily_run = True               # (this run, the one on the list: its finish and roll-out stay shown)
            except AttributeError:
                pass
            return True
        if getattr(d, 'standing', False):
            return done if (timed or done) and not before_start(d) else not timed and not done
        if done and getattr(d, 'daily_run', False):
            # (the run the list named, now finished on the list: still rolling past the line, or not even there on
            # screen yet, TV playing 5 s behind. It vanished then, TV cut away from the finish: 30 Nov 2026 live,
            # Midget-G; a new run of theirs, practice, is another LiveDriver without the mark)
            return True
        if timed or done:
            return False
        return now - getattr(d, 'born', now) < GRACE_S

    def fits(self, car):
        """A car the watched stage is driven in: the daily's / time trial's own, one of an event's; a driver whose app
        names no car is kept (nothing to tell by)."""
        if not car:
            return True
        from .names import same_car
        h = self.held()
        cars = [{'car': c.get('name'), 'carId': c.get('id'), 'carAliases': c.get('aliases') or []}
                for c in h.get('cars') or () if isinstance(c, dict)]
        ch = h.get('ch') or {}
        if not cars and (ch.get('car') or ch.get('carId')):
            cars = [ch]
        return not cars or any(same_car(car, c) for c in cars)

    def held(self):
        """The watched daily's / time trial's own dict (its 'live' list: the website's, ig_daily.refresh_live)."""
        if self.kind == 'daily':
            return (self.app.dailies or {}).get(self.slot) or {}
        if self.kind == 'school':                 # (no challenge, board or car rule: any car, any road)
            return {}
        if self.kind == 'event':
            return getattr(self, 'event', None) or {}
        return (getattr(self.app, 'tt', None) or {}).get(self.slot) or {}

    def rows(self, now=None):
        """Everyone on the stage now, the furthest on first: [{'name', 'car', 'at': where(), 'driver': the relay's
        LiveDriver or None}]. The relay's drivers (a car to watch), and the website's live list for the rest (a
        driver whose app doesn't send their car to the relay, an older one: on the map, no car: 21 Nov 2026)."""
        now = time.monotonic() if now is None else now
        out, names = [], set()
        for d in self.drivers():
            out.append({'name': d.name, 'car': d.car, 'at': self.where(d, now), 'driver': d,
                        'country': self.country_of(d.name, getattr(d, 'sid', None))})
            names.add((d.name or '').strip().lower())
        h = self.held()
        age = now - h.get('live_at', now)
        for x in h.get('live') or ():
            name = x.get('name') or ''
            if x.get('state') != 'live' or name.strip().lower() in names:
                continue
            at = self.at_progress(x.get('progress'), (x.get('totalMs') or 0) + age * 1000.0)
            out.append({'name': name, 'car': x.get('car') or '', 'at': at, 'driver': None,
                        'country': x.get('country') or self.country_of(name, x.get('steamId'))})
        out.sort(key=lambda r: -((r['at'] or {}).get('progress') or -1))
        return out

    def country_of(self, name, sid=None):
        """A driver's country (two letters) for their flag: today's board, the website's live list, their driver page
        (fetched once); None when not known."""
        n = (name or '').strip().lower()
        h = self.held()
        for e in ((h.get('board') or {}).get('entries') or []) + list(h.get('live') or []):
            if (sid and e.get('steamId') == sid) or (n and (e.get('name') or '').strip().lower() == n):
                if e.get('country'):
                    return e['country']
        prof = self.profile(sid) if sid else None
        return (prof or {}).get('country') or None

    def at_progress(self, progress, ms):
        """where() from how far along (0..1) and the clock, as the website has them."""
        j = self.judge()
        if progress is None or j is None or not getattr(j, 'route', None) or not j.route.length:
            return None
        want = progress * j.route.length
        idx = next((i for i, c in enumerate(j.route.cum) if c >= want), len(j.route.cum) - 1)
        gap = None
        if j.ghost is not None and idx > 3:
            best = j.ghost.total_at(idx)
            if best is not None:
                gap = ms - best
        return {'progress': progress, 'ms': ms, 'gap': gap, 'km': want / 1000.0}

    def where(self, d, now=None):
        """A driver as the broadcast shows them: {'progress' 0..1, 'ms' their time, 'gap' to today's #1 at the same
        place (ms, + slower) or None, 'km'}, or None (not placed yet)."""
        now = time.monotonic() if now is None else now
        if before_start(d):
            # (not started: at the start line, or driving there from the Service Park on a clock of its own. Its clock
            # is not a stage time: timed against the #1 it put a gap and splits on the drive out of the Service Park, the
            # user, 29 Nov 2026: "the splits start counting when the car leaves the service park")
            return {'progress': 0.0, 'ms': 0, 'gap': None, 'km': 0.0} if d.pose(now) is not None else None
        pose = d.pose(now)
        # (their clock where they are drawn, not where they are now: the gap and the time match the car on screen)
        ms = d.play_clock(now) if hasattr(d, 'play_clock') else d.clock_now(now)
        j = self.judge()
        if pose is None or ms is None or j is None or not getattr(j, 'route', None) or not j.route.length:
            return None
        idx = self._route_idx(d, j.route, pose, ms)
        progress = j.route.cum[idx] / j.route.length
        # (their time held at the finish: past it their samples' clock runs on, the car rolling to a stop; the user,
        # 26 Nov 2026: "the times are still running even if the car already finished". Their app says where it
        # stopped (LiveDriver.fin_ms); an older app doesn't: held where they reach the end of the route)
        if getattr(d, 'fin_ms', None) is None and idx >= len(j.route.cum) - 1:
            d.fin_ms = ms
        paces = self.held().get('paces') if self.kind == 'event' else None
        if paces is not None and hasattr(d, '__dict__'):
            paces.see(d, idx, ms, d.fin_ms if hasattr(d, 'fin_ms') else None)  # (an event's stage: the leader's time between the splits, eventgap.py)
        if hasattr(d, 'shown_clock'):
            ms = d.shown_clock(ms)
        gap = None
        if j.ghost is not None:
            best = j.ghost.total_at(idx)
            if best is not None and idx > 3:
                gap = ms - best
            elif best is None and paces is not None:
                gap = self._gap_at_split(d, j, idx, paces.ends[1:])
        fin = getattr(d, 'fin_ms', None)
        if fin is not None and ms is not None and ms >= fin:
            # (at the finish: once the run is on the board, its official time, the game's penalties in it; their clock
            # alone said "+23.1 P9" for a 4:48.4 with 9 s of penalties, the user's TV, 2 Dec 2026)
            off, others = self.official(d, fin)
            if off is not None:
                ms = off['totalMs']
                gap = ms - min(others) if others else 0
            else:
                self._ask_board(d)
        return {'progress': progress, 'ms': ms, 'gap': gap, 'km': j.route.cum[idx] / 1000.0}

    @staticmethod
    def _route_idx(d, route, pose, ms):
        """Where on the route a car is drawn: searched around where it was last time (route.nearest's hint), the
        whole route only when that isn't near, or the car's clock went back or far ahead (a replay, a new run). Each
        car is placed many times a frame (followed, the rows, the director, the commentators): the whole route every
        time took a CPU core on a long stage with a few cars on it (TV stuttering, py-spy, 15 Dec 2026)."""
        last = d.__dict__.get('_route_at')
        hint = None
        if last is not None and last[0] is route and last[2] is not None and ms is not None \
                and -1000 <= ms - last[2] <= 10000:
            hint = last[1]
        idx, _dist = route.nearest(pose[0], pose[2], hint)
        d.__dict__['_route_at'] = (route, idx, ms)
        return idx

    def _ask_board(self, d, now=None):
        """A daily's car just finished and its run not on the board yet: the board asked again now and then (every
        BOARD_ASK_S, BOARD_ASKS times) instead of at the app's minute, so the official time comes while it is shown."""
        if self.kind != 'daily':
            return
        now = time.monotonic() if now is None else now
        asks = d.__dict__.setdefault('_board_asks', [])
        if len(asks) >= BOARD_ASKS or (asks and now - asks[-1] < BOARD_ASK_S):
            return
        asks.append(now)
        refresh = getattr(self.app, 'refresh_board', None)
        if callable(refresh):
            refresh()

    def official(self, d, fin_ms):
        """A finished run on today's board (its stage clock that of fin_ms, OFFICIAL_MATCH_MS either way) -> (its board
        entry or None, the board's other finished times)."""
        sid = str(getattr(d, 'sid', '') or '')
        entries = [e for e in (self.held().get('board') or {}).get('entries') or ()
                   if isinstance(e, dict) and e.get('totalMs') is not None and e.get('status', 'finished') == 'finished']
        off = None
        if sid:
            for e in entries:
                if str(e.get('steamId') or '') != sid:
                    continue
                # (an event's times come without their stage clock, and a stage of it is driven once: theirs is this run's, its
                # penalties in it, unless it is faster than what was just driven)
                if (abs(e['clockMs'] - fin_ms) <= OFFICIAL_MATCH_MS) if e.get('clockMs') is not None else \
                        (self.kind == 'event' and e['totalMs'] >= fin_ms - OFFICIAL_MATCH_MS):
                    off = e
                    break
        return off, [e['totalMs'] for e in entries if e is not off]

    def followed(self):
        """The followed driver (a LiveDriver), the target kept while it is there; another when it has gone. AUTO
        driver: now and then the one closest to the day's #1 (the fight worth watching), else the one furthest on."""
        ds = self.drivers()
        ids = [d.id for d in ds]
        now = time.monotonic()
        # (WATCH's commentators talking about the car on screen: the cut waits for the line's end; a car gone from
        # the stage is still left at once, below)
        from . import commentator
        hold = commentator.talking(now)
        if self.free():
            return self._nearest_to_cam(ds, now)
        if self._parked_at_start(ds, now, hold):
            return None                              # (TV: the studio and the flyover while they wait; start_parked)
        if self.auto_driver and ds and now - self._auto_at >= AUTO_DRIVER_S and not hold:
            self._auto_at = now
            best = None
            for d in ds:
                if getattr(d, 'standing', False):
                    continue                         # (standing at the start / after the finish: not a fight to watch)
                g = (self.where(d, now) or {}).get('gap')
                if g is not None and (best is None or g < best[0]):
                    best = (g, d.id)
            self.target = best[1] if best else ds[0].id
            self._lost_at = None
        if self.target is None and getattr(self, 'prefer', None):    # (the driver picked on WATCH's list)
            for d in ds:
                if str(getattr(d, 'sid', '') or '') == str(self.prefer):
                    self.target, self.prefer = d.id, None
                    break
            else:
                if now - (self.since or now) < 20.0:        # (not on the relay yet: a while for them to come)
                    return None
                self.prefer = None
        if self.target in ids:
            self._lost_at = None
            d = next(d for d in ds if d.id == self.target)
            # (a car standing: their finish shown, then on to one driving, if any: the cars stay on the stage now,
            # standing at the start and after the finish, 24 Nov 2026)
            if getattr(d, 'standing', False):
                if self._standing_at is None:
                    self._standing_at = now
                moving = [x for x in ds if not getattr(x, 'standing', False)]
                if moving and now - self._standing_at >= STANDING_NEXT_S and not hold:
                    self.target, self._standing_at = moving[0].id, None
                    return moving[0]
            else:
                self._standing_at = None
            return d
        if self.target is not None and self._lost_at is None:
            self._lost_at = now
        if ds and (self.target is None or now - (self._lost_at or now) >= FALLBACK_S):
            self.target, self._lost_at = ds[0].id, None
            return ds[0]
        return None

    def free(self):
        """FREE CAM on (not on a COPILOT co-driver's seat, nor during TV's own replay of a moment)."""
        return CAMS[self.cam] == 'free' and not self.copilot() and not getattr(getattr(self, 'replay', None), 'tv_clip', False)

    def _nearest_to_cam(self, ds, now):
        """FREE CAM's driver: the one nearest to the camera (the one it just flew over to, for a moment); None with
        nobody on the stage."""
        if not ds:
            return None
        cur = next((d for d in ds if d.id == self.target), None)
        if cur is not None and (now < self._hop_until or self.cam_at is None):
            return cur
        at = {}
        for d in ds:
            p = d.pose(now) if self.cam_at is not None else None
            if p is not None:
                at[d.id] = math.dist(self.cam_at, p[:3])
        if not at:
            self.target = (cur or ds[0]).id
            return cur or ds[0]
        best = min(at, key=at.get)
        if cur is None or cur.id not in at or at[best] < at[cur.id] - FREE_STICK_M:
            self.target, self._lost_at = best, None
        return next(d for d in ds if d.id == self.target)

    def _parked_at_start(self, ds, now, hold):
        """TV: every car on the stage standing still at its start line (not timed yet, not moving) for PARKED_S: not
        followed (the TV watch of 3 Dec 2026: one car at 0:00.0 on screen, cockpit camera, for minutes). The studio's
        pages and the flyover meanwhile (ig_watch, ghostui); back to the car once it moves. -> True while so."""
        if getattr(self, 'replay', None) is not None:
            return False                             # (a TV replay on: its cars; the wait kept as it was for after it)
        live = [d for d in ds if not getattr(d, 'tv_clip', False)]
        waiting = bool(live) and getattr(self, 'tv', False) and all(
            before_start(d) and getattr(d, 'standing', False) and not getattr(d, 'pre', False) for d in live)
        if not waiting:
            self._parked_since, self.start_parked = None, False
            return False
        if getattr(self, '_parked_since', None) is None:
            self._parked_since = now
        if not getattr(self, 'start_parked', False) and now - self._parked_since >= PARKED_S and not hold:
            self.start_parked = True                 # (not mid-line: the cut after it)
        return self.start_parked

    def why_waiting(self, rows):
        """The broadcast's line while no car is followed: why, as far as known (a friend, 24 Nov 2026: "it just stays
        stuck on WAITING FOR NEXT CAR... it won't let me switch to any other car")."""
        g = getattr(self.app, 'ghostcars', None)
        live = getattr(g, 'live', None)
        state = getattr(live, 'state', None)
        if not self.app.s.get('token'):
            return _('Sign in to ACR DAILY to watch the cars (the live server wants it).')
        if live is None or state == 'connecting':
            return _('Connecting to the live server…')
        if state == 'signin':
            return _('The live server refused the sign-in: sign in to ACR DAILY again.')
        if state == 'offline':
            return _("Can't reach the live server: trying again…")
        if rows and not any(r.get('driver') for r in rows):
            names = ', '.join(r['name'] for r in rows[:3] if r.get('name'))
            return _('%s on the stage: their ACR DAILY sends no car to watch (an older version, or the car not sent yet).') \
                % names if names else _('Waiting for the next car…')
        if rows:
            return _('Waiting for the next car…')
        return _('Waiting for a driver on the stage…')

    # ---- the controls
    def step(self, d):
        ds = self.drivers()
        if not ds:
            return
        ids = [x.id for x in ds]
        i = ids.index(self.target) if self.target in ids else 0
        self.target = ids[(i + d) % len(ids)]
        self._lost_at = None

    def camera(self, d):
        was = self.cam
        self.cam = (self.cam + d) % len(CAMS)
        if CAMS[self.cam] == 'free':
            self.free_from = was

    def toggle_free(self):
        """F: to the FREE CAM, and back to the camera before it."""
        if CAMS[self.cam] == 'free':
            self.cam = self.free_from if CAMS[self.free_from % len(CAMS)] != 'free' else 0
        else:
            self.free_from, self.cam = self.cam, CAMS.index('free')

    def cam_word(self):
        """The camera as the mod is told it ('free:<n>' moves it over to the driver named, when n is a new one)."""
        return 'free:%d' % self.hops if self.free() else self.cam_name()

    def cam_name(self):
        return CAMS[self.cam]

    def livery_for(self, fol, name, class_of):
        """The followed driver's livery `name` as the mod may paint it: the game paints only the car the player sits in
        (your own, which WATCH set up) and the mod copies that paint onto the car followed, mesh by mesh. That is right
        only when both are the same model; with another one (a 131 Abarth followed from a GTA's seat, a Discord report of
        26 Nov 2026) the doors of one and the bonnet of the other came out on the ghost. -> `name`, or None (the car
        followed in its own paint). class_of: ghostcars.car_class. A car's class not known on either side: as before."""
        if not name or fol is None:
            return None
        own = getattr(self, 'own_car', None)
        if not own:
            return name
        mine, theirs = class_of(own), class_of(getattr(fol, 'car', None))
        # A game livery's row names its model ("Hyundaii20NRally2"): one for another model than yours is never painted.
        # The game CRASHED applying a Rally2's livery to the 306 Maxi TV sat in (3 Dec 2026 11:26, and 30 Nov 17:20): the
        # driver followed was in the daily's room in another car, so their car, taken from the daily, matched yours.
        lv = class_of(name) if not name.startswith('usergen_') else None
        if lv is not None and mine is not None and lv != mine:
            return None
        if mine is None and theirs is None:
            return name
        return name if mine == theirs else None

    def ghost_id(self):
        """The followed driver's car as the mod knows it ('L<id>': ghostui), or None."""
        d = self.followed()
        return 'L%d' % d.id if d is not None else None

    def key(self, k):
        """The wheel's / pad's / keyboard's keys while watching: 'select' opens / closes the spectator menu; in it,
        up / down between its lines, left / right change the line, back closes it; outside it, left / right the
        driver before / after, up / down the camera. -> whether something changed. A COPILOT co-driver's keys move
        through the notes instead (copilot.py)."""
        if self.copilot():
            cp = self.app.crew_owner() if hasattr(self.app, 'crew_owner') else getattr(self.app, 'copilot', None)
            return bool(cp is not None and cp.key(k))
        if k == 'select':                            # (the titles on: ENTER skips them, the user, 1 Dec 2026)
            from .tvshow import show
            if show.skip():
                return True
        rp = getattr(self, 'replay', None)
        if rp is not None and self.menu is None and k in ('left', 'right'):
            rp.jump(-1 if k == 'left' else 1)        # (a REPLAY: 10 s back / on; its menu plays / pauses, its speed)
            return True
        if k == 'free':
            self.toggle_free()
            return True
        if k == 'select':
            self.menu = None if self.menu is not None else 0
            return True
        if self.menu is None:
            if k in ('left', 'right'):
                self.auto_driver = False             # (picked by hand: the director leaves the driver be)
                self.step(-1 if k == 'left' else 1)
                if self.free() and self.drivers():
                    self.hops += 1                   # (FREE CAM: over to them; theirs till the camera has got there)
                    self._hop_until = time.monotonic() + 2.0
            elif k in ('up', 'down'):
                self.camera(-1 if k == 'up' else 1)
            else:
                return False
            return True
        lines = self.menu_lines()
        if k == 'back':
            self.menu = None
        elif k in ('up', 'down'):
            self.menu = (self.menu + (-1 if k == 'up' else 1)) % len(lines)
        elif k in ('left', 'right'):
            d = -1 if k == 'left' else 1
            line = lines[self.menu % len(lines)]
            if line == 'play':
                rp.play()
            elif line == 'speed':
                rp.speed(d)
            elif line == 'driver':
                self.auto_driver = False
                self.step(d)
            elif line == 'camera':
                self.camera(d)
            elif line == 'auto_driver':
                self.auto_driver = not self.auto_driver
                self._auto_at = 0.0
            elif line == 'graphics':
                self.graphics = GRAPHICS[(GRAPHICS.index(self.graphics) + d) % len(GRAPHICS)]
            elif line == 'splits':
                self.splits = not self.splits
            elif line == 'commentary':
                now = COMMENTARY[(COMMENTARY.index(self.commentary_mode()) + d) % len(COMMENTARY)]
                s = getattr(self.app, 's', None)
                if isinstance(s, dict):
                    c = s.setdefault('commentary', {})
                    c['on'] = now != 'off'
                    if hasattr(self.app, 'save_settings'):
                        self.app.save_settings()
        else:
            return False
        return True

    def commentary_mode(self):
        """The commentators as the spectator menu says them: 'on' or 'off' (no words on screen any more: the user,
        1 Dec 2026)."""
        from .commentator import opts
        return 'on' if opts(getattr(self.app, 's', {}))['on'] else 'off'

    def menu_lines(self):
        """The spectator menu's lines: a REPLAY's (play / pause, its speed) or WATCH's."""
        return REPLAY_MENU if getattr(self, 'replay', None) is not None else MENU

    def profile(self, steam_id):
        """A driver's page as the server gives it ({name, country, look: {tag}...}), fetched once in a thread; None until
        it has come (or for a driver with no Steam id: an older app's)."""
        if not steam_id:
            return None
        got = self.__dict__.setdefault('_profiles', {})
        if steam_id in got:
            return got[steam_id]
        got[steam_id] = None
        import threading

        def go():
            try:
                r = self.app.api.driver(steam_id)
                got[steam_id] = r if isinstance(r, dict) else {}
            except Exception:
                got[steam_id] = {}
        threading.Thread(target=go, daemon=True).start()
        return None

    def seen_shot(self, shot):
        """The mod's camera on now (its camera line's W group), noted when it changes."""
        if shot != self.shot:
            self.shot, self.shot_at = shot, time.monotonic()

    # ---- the road
    def route_ahead(self, d, now=None):
        """The road ahead of driver d for the mod's TV cameras: [(X, Y)] in the game's units (cm), from a little
        behind them to ROUTE_AHEAD_M ahead, every ROUTE_STEP_M; [] when not known."""
        now = time.monotonic() if now is None else now
        j = self.judge()
        pose = d.pose(now) if d is not None else None
        if pose is None or j is None or not getattr(j, 'route', None) or not j.route.length:
            return []
        r = j.route
        idx, _dist = r.nearest(pose[0], pose[2])
        start = r.cum[idx] - 30.0
        out, want = [], start
        i = max(0, idx - 10)
        while i < len(r.points) and r.cum[i] <= start + ROUTE_AHEAD_M:
            if r.cum[i] >= want:
                x, z = r.points[i]
                out.append((round(x * 100.0), round(z * 100.0)))
                want = r.cum[i] + ROUTE_STEP_M
            i += 1
        return out

    def aerial_route(self):
        """The whole stage's road for the mod's flyover while nobody is on it (main.lua aerial_tick; the user, 30 Nov
        2026: an aerial view of the stage instead of your own car): [(X, Y)] in the game's units (cm), at most
        AERIAL_MAX points (every 25 m or more); [] when the route isn't known, or for a REPLAY / a crew's co-driver."""
        j = self.judge()
        if not self.on or getattr(self, 'replay', None) is not None or self.copilot() or j is None \
                or not getattr(j, 'route', None) or not j.route.length:
            return []
        r = j.route
        cached = getattr(self, '_aerial', None)
        if cached and cached[0] is r:
            return cached[1]
        step = max(AERIAL_STEP_M, r.length / AERIAL_MAX)
        out, want = [], 0.0
        for i, (x, z) in enumerate(r.points):
            if r.cum[i] >= want or i == len(r.points) - 1:
                out.append((round(x * 100.0), round(z * 100.0)))
                want = r.cum[i] + step
        self._aerial = (r, out)
        return out

    # ---- the splits
    def _passed(self, d, j, idx):
        """Driver d's clock as they passed route index idx (kept once found), or None."""
        got = d.__dict__.setdefault('_split_ms', {})
        ms = got.get(idx)
        if ms is None and len(d.trace.s) > 1:
            x, z = j.route.points[idx]
            passed = d.trace.passed(x, z)
            if passed is not None:
                p = d.trace.at(passed)
                if abs(p[0] - x) + abs(p[2] - z) < 80:
                    ms = got[idx] = passed           # (once found: kept, their trace not searched again)
        return ms

    def _gap_at_split(self, d, j, idx, marks):
        """An event's stage, the leader's time not known where d is: the gap they had at the last split, or None."""
        at = max((i for i in marks if j.route.cum[i] + 15 <= j.route.cum[idx]), default=None)
        if at is None:
            return None
        held = d.__dict__.setdefault('_split_held', {})
        if at not in held:                           # (looked for once: a split from before WATCH saw them never comes)
            held[at] = self._passed(d, j, at)
        best = j.ghost.total_at(at)
        return held[at] - best if held[at] is not None and best is not None else None

    def split_marks(self):
        """Where the stage's splits are: [(route index, km)], the last at the finish (3 to 7 of them, about every
        3 km); [] when the route isn't known."""
        j = self.judge()
        if j is None or not getattr(j, 'route', None) or not j.route.length:
            return []
        r = j.route
        paces = self.held().get('paces') if self.kind == 'event' else None
        if paces is not None:                        # (an event's: where its leader's times are known, eventgap.py)
            return [(i, r.cum[i] / 1000.0) for i in paces.ends[1:]]
        n = max(3, min(7, round(r.length / 3000.0)))
        out = []
        for k in range(1, n + 1):
            want = r.length * k / n
            idx = next((i for i, c in enumerate(r.cum) if c >= want - 1e-6), len(r.cum) - 1)
            out.append((idx, r.cum[idx] / 1000.0))
        return out

    def splits_of(self, d, now=None):
        """Driver d's times at the splits they have passed, against the day's #1 there: [{'km', 'ms', 'best',
        'gap'}] (ms None: not there yet)."""
        now = time.monotonic() if now is None else now
        j = self.judge()
        out = []
        at = self.where(d, now) if d is not None else None
        if d is not None and before_start(d):
            d = at = None                                # (not started: no split passed, the #1's times alone)
        for idx, km in self.split_marks():
            best = j.ghost.total_at(idx) if j is not None and j.ghost is not None else None
            ms = (d.__dict__.get('_split_ms') or {}).get(idx) if d is not None else None
            if ms is None and at and at['progress'] * j.route.length >= j.route.cum[idx] + 15:
                ms = self._passed(d, j, idx)
            out.append({'km': km, 'ms': ms, 'best': best,
                        'gap': ms - best if ms is not None and best is not None else None})
        return out

    def running_place(self, gap):
        """Where a gap to the day's #1 (ms) would put a driver on today's board now: 1, 2... (None: no gap)."""
        if gap is None:
            return None
        entries = [e for e in (self.held().get('board') or {}).get('entries', []) if e.get('totalMs') is not None]
        if not entries:
            return None
        projected = entries[0]['totalMs'] + gap
        return 1 + sum(1 for e in entries if e['totalMs'] < projected)
