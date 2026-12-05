"""WATCH as a TV show (the user, 1 Dec 2026: "For all WATCH, during loading there should be no commentary yet (as it
stutters as game loads). There should always be like a short intro video of "ACR DAILY", turning into welcome,
introduction of commentators (you can put a brief strip at the bottom to say who commentators are (names), pictures of
them) - with brief music ... You can use parts of this music, e.g. when there is a break or analysis").

    loading   the stage up in the game but still loading (the game drawing in fits): a stand-by card over it, nothing
              said, no music
    opening   the titles: ACR DAILY coming in over the opening music (commentary/music/opening.mp3), the two
              commentators' pictures and names on them as they say hello; OPEN_S, ENTER skips them
    live      the coverage: music under the studio's pages only (a bed, quieter while they talk), none over a car

WATCH again soon after (TV's move to the other daily, a second WATCH): the stand-by card while it loads, then live: the
titles once in a while (AGAIN_S), not at every move.

The music: commentary/music/*.mp3 (SOURCE.txt: a Pixabay track, cut), played by Windows' MCI as the voices are, in a
thread of its own, its volume moved smoothly (fades, ducking under a voice). SETTINGS > Commentary > Music: off, none."""
import ctypes
import itertools
import math
import os
import queue
import random
import threading
import time

from .i18n import _

MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'commentary', 'music')
SETTLE_S = 3.0          # the game drawing smoothly this long, the stage up: loaded
FPS_MIN = 24.0          # (its frames a second, from the telemetry's packet id: stutters while it loads)
LOAD_MAX_S = 45.0       # never stuck on the stand-by card: on after this long whatever
OPEN_S = 5.0            # the titles (ENTER skips them), the two introduced on them: they cover the camera looking for a
#                         car (the user, 1 Dec 2026: "Make intro (which can be skipped) 5 seconds ... put introductions of
#                         commentators on the intro. Not on overlay")
AGAIN_S = 600.0         # the titles again only after this long
BED_VOL, BED_DUCK = 26, 11          # the studio's music: its volume, and under a voice (0..100)
OPEN_VOL, OPEN_DUCK = 70, 34        # the titles' music; under the hello


# ---------------------------------------------------------------------- the music
class Music:
    """One track at a time through MCI (an alias of its own, so it plays under the voices), its volume moved to a
    target smoothly; a bed starts again from the top when it ends (loop)."""

    STEP_S = 0.05

    def __init__(self):
        self.q = queue.Queue()
        self._thread = None
        self.track = None            # the track playing (its name), None: none
        self.n = 0

    def _mci(self, cmd, want=False):
        try:
            winmm = ctypes.windll.winmm
        except (AttributeError, OSError):
            return None
        buf = ctypes.create_unicode_buffer(128)
        if winmm.mciSendStringW(cmd, buf, 127, 0):
            return None
        return buf.value if want else ''

    def play(self, name, volume, loop=False, fade_s=0.3):
        if self.track == name:
            self.volume(volume, fade_s)
            return
        self.track = name
        self._start()
        self.q.put(('play', os.path.join(MUSIC_DIR, name + '.mp3'), volume, loop, fade_s))

    def volume(self, volume, fade_s=0.4):
        if self._thread is not None:
            self.q.put(('vol', volume, fade_s))

    def stop(self, fade_s=1.2):
        if self._thread is not None and self.track is not None:
            self.q.put(('stop', fade_s))
        self.track = None

    def _start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True, name='tvmusic')
            self._thread.start()

    def _loop(self):
        alias, vol, target, rate, loop, path, ending = None, 0.0, 0.0, 0.0, False, None, False
        while True:
            try:
                cmd = self.q.get(timeout=self.STEP_S)
            except queue.Empty:
                cmd = None
            if cmd is not None:
                if cmd[0] == 'play':
                    if alias:
                        self._mci('close %s' % alias)
                    self.n += 1
                    alias, path, loop, ending = 'acrmusic%d' % self.n, cmd[1], cmd[3], False
                    if self._mci('open "%s" type mpegvideo alias %s' % (path, alias)) is None:
                        alias = None
                        continue
                    vol, target = 0.0, float(cmd[2])
                    rate = target / max(0.05, cmd[4]) * self.STEP_S
                    self._mci('setaudio %s volume to 0' % alias)
                    self._mci('play %s' % alias)
                elif cmd[0] == 'vol':
                    target, ending = float(cmd[1]), False
                    rate = max(abs(target - vol), 1.0) / max(0.05, cmd[2]) * self.STEP_S
                elif cmd[0] == 'stop':
                    target, ending = 0.0, True
                    rate = max(vol, 1.0) / max(0.05, cmd[1]) * self.STEP_S
                continue
            if not alias:
                continue
            if vol != target:
                vol = min(target, vol + rate) if vol < target else max(target, vol - rate)
                self._mci('setaudio %s volume to %d' % (alias, int(vol * 10)))
            if ending and vol <= 0.0:
                self._mci('close %s' % alias)
                alias, ending = None, False
                continue
            mode = self._mci('status %s mode' % alias, want=True)
            if mode == 'stopped':
                if loop:
                    self._mci('seek %s to start' % alias)
                    self._mci('play %s' % alias)
                else:
                    self._mci('close %s' % alias)
                    alias = None


# ---------------------------------------------------------------------- the show
class Show:
    def __init__(self):
        self.music = Music()
        self.session = None
        self.last_open = -1e9           # (the titles last shown: not again within AGAIN_S)
        self.reset(None, 0.0)

    def reset(self, session, now):
        self.session = session
        self.phase = 'loading' if session is not None else None
        self.since = now                # (this phase since)
        self.stage_at = None            # the stage up since
        self.smooth_at = None           # the game drawing smoothly since
        self.frames = []                # (time, packet id) of the telemetry, the last 1.5 s
        self.bed = 0
        self.skipped = False            # (ENTER pressed during the titles)

    def fps(self, a, now):
        f = getattr(a, 'last_frame', None)
        p = getattr(f, 'packet', None)
        if p is None:
            self.frames = []
            return 0.0
        if not self.frames or self.frames[-1][1] != p:
            self.frames.append((now, p))
        while self.frames and now - self.frames[0][0] > 1.5:
            self.frames.pop(0)
        if len(self.frames) < 2:
            return 0.0
        dt = now - self.frames[0][0]
        return (self.frames[-1][1] - self.frames[0][1]) / dt if dt > 0.4 else 0.0

    def go(self, phase, now):
        self.phase, self.since = phase, now

    def tick(self, a, session, stage_up, booth, music_on, studio, now):
        """Every step while WATCH is on (commentator.tick): the phase moved on; the music. -> the phase."""
        if session != self.session:
            self.reset(session, now)
        if session is None:
            self.music.stop()
            return None
        if self.phase == 'loading':
            if not stage_up:
                self.stage_at = self.smooth_at = None
                return self.phase
            self.stage_at = self.stage_at or now
            smooth = self.fps(a, now) >= FPS_MIN
            self.smooth_at = (self.smooth_at or now) if smooth else None
            if (self.smooth_at is not None and now - self.smooth_at >= SETTLE_S) or now - self.stage_at >= LOAD_MAX_S:
                if now - self.last_open >= AGAIN_S:
                    self.last_open = now
                    self.go('opening', now)
                    if booth is not None:
                        booth.named = True      # (their names said in the hello: the titles show them)
                    if music_on:
                        self.music.play('opening', OPEN_VOL, fade_s=0.05)
                else:
                    self.go('live', now)
            return self.phase
        if self.phase == 'opening':
            if now - self.since >= OPEN_S or self.skipped:
                self.skipped = False
                self.go('live', now)
                self.music.volume(BED_VOL + 6, 1.5)
            elif booth is not None and booth.speaking(now):   # (their hello over the titles: the music under it)
                self.music.volume(OPEN_DUCK, 0.4)
            return self.phase
        # live: a bed under the studio's pages (no car on screen), quieter under a voice; none over a car
        if music_on and studio:
            talking = booth is not None and booth.speaking(now)
            if self.music.track not in ('bed', 'bed2', 'opening'):
                self.bed += 1
                self.music.play('bed' if self.bed % 2 else 'bed2', BED_DUCK if talking else BED_VOL, loop=True,
                                fade_s=2.5)
            elif self.music.track != 'opening':
                self.music.volume(BED_DUCK if talking else BED_VOL, 0.5)
        elif self.music.track is not None and (not music_on or self.music.track != 'opening' or
                                               now - self.since > 6.0):
            self.music.stop(2.0)
        return self.phase

    def quiet(self):
        """Nothing to be said yet (the stage loading)."""
        return self.phase == 'loading'

    def skip(self):
        """ENTER during the titles: on to the coverage (Watch.key)."""
        if self.phase == 'opening':
            self.skipped = True
            return True
        return False


show = Show()


# ---------------------------------------------------------------------- TV's replays
# (the user, 1 Dec 2026: "For TV mode only, learn to cut and play a REPLAY of a spectacular moment ... for example if
# someone crashed or did a perfect drift, or just got purple/best sector. There should be a replay overlay, like in TV.
# Similarly when it's quiet, they could play some ghosts replays as REPLAY and comment on them"): a clip of a run is a
# REPLAY of its own (replayplay.ReplayDriver: WATCH's only car meanwhile, slowed down), cut from the poses the relay sent
# of that driver (livelink.LiveDriver keeps them all), then straight back to the live stage.
#   event -> (from this long before it, to this long after, the speed), ms
CLIP_OF = {'impact': (5000, 1500, 0.5), 'stop': (5500, 800, 0.5), 'reset': (6500, 0, 0.5),
           'big_moment': (4500, 1500, 0.5), 'jump': (3000, 2200, 0.4), 'hairpin': (4000, 1500, 0.6),
           'split_fastest_big': (6000, 1200, 0.6), 'split_fastest_small': (5000, 1200, 0.6)}
CLIP_P = {'impact': 0.9, 'stop': 0.8, 'reset': 0.8, 'big_moment': 0.85, 'jump': 0.7, 'hairpin': 0.25,
          'split_fastest_big': 0.7, 'split_fastest_small': 0.45}
CLIP_KIND = {'impact': 'crash', 'stop': 'crash', 'reset': 'crash', 'big_moment': 'moment', 'hairpin': 'moment',
             'jump': 'jump', 'split_fastest_big': 'purple', 'split_fastest_small': 'purple'}
CLIP_WAIT_S = (2.5, 12.0)       # a moment's replay: this long after it at the soonest (its call said), at the latest
CLIP_GAP_S = 70.0               # not two replays closer than this (35 s: one a minute of a driver in trouble, the TV
CLIP_SAME_S = 150.0             # test of 1 Dec 2026), nor the same driver's twice within this
GHOST_GAP_S = 75.0              # a quiet stage: a run looked back at, at most this often
GHOST_SAME_S = 600.0            # ...the same run not again within this (360 s: one run 3 times in 13 min, 3 Dec)
GHOST_LEN_MS = 30000           # ...this much of it (around its moment if it had one, else from its start)
WIPE_S = 0.9                    # the wipe in or out: in, over the whole screen (the cut), out
CUT_S = WIPE_S / 2              # the cut to the clip and back: under the wipe, as it covers the middle of the screen
KEEP_RUNS = 10                  # runs kept a stage (TV on: every stage watched since, TV's move to the other daily
KEEP_STAGES = 4                 # and back included; the user, 3 Dec 2026), at most this many stages
RECALL_P = 0.7                  # a quiet stage: an earlier moment of this stage again (else a run looked back at)
COMPARE_P = 0.45                # ...or, two runs here through the same stretch side by side, their lines compared
COMPARE_GAP_S = 150.0           # (not more often than this)
COMPARE_LEAD_MS = 2500          # the two cars from this long before the stretch, to this long after it
COMPARE_TAIL_MS = 1500
REPLAY2_ID = 9002               # the second car of a comparison (the mod's 'L9002')
COMPARE_RATE = 0.6              # (slowed down: the lines can be seen, the booth has time on it)
COMPARE_MIN_MS = 250            # (two runs less apart than this through their stretch: nothing to show)
COMPARE_MAX_MS = 1200           # ...more than this: the faster one out of the picture before the end (one car seen)
COMPARE_SECTIONS = 12           # the stretches looked at for two runs that close
# the two cars of a comparison: the faster red, the other blue, alike on their names in the game, the lines, the tag (the
# user, 3 Dec 2026: "highlight the two cars (one on red and one blue)")
CMP_COLOURS = [(227, 6, 19), (10, 132, 255)]
CMP_W, CMP_H = 560, 330         # the comparison's picture (watchstudio.section_draw)


def compare_work(route, kept):
    """Two of a stage's kept runs compared (in a thread): the stretch where they differ most, the faster and the slower
    there, each one's clock as they enter it, their times through it, its picture -> {'state': 'ready', ...} or None."""
    from . import settings, watchstudio
    runs = [({'name': k.name, 'runId': 'tv-%s-%s-%d' % (k.name, k.id, len(k.trace.s))}, watchstudio.live_trace(k))
            for k in kept]
    # (two runs close there: both cars in the picture. The stretch furthest apart was a crash's, 18 s between them,
    # the faster one gone before the camera on the slower could show it: the TV watch of 3 Dec 2026)
    best = None
    for sec in watchstudio.key_sections(runs, route, n=COMPARE_SECTIONS):
        got = sorted((t, i) for i, t in enumerate(sec['times']) if t)
        for (ta, ia), (tb, ib) in itertools.combinations(got, 2):
            d = tb - ta
            if COMPARE_MIN_MS <= d <= COMPARE_MAX_MS and (best is None or d > best[0]):
                best = (d, sec, ta, ia, tb, ib)
    if best is None:
        return None
    _d, sec, ta, ia, tb, ib = best
    at0 = []
    for i in (ia, ib):
        at = watchstudio.times_at(runs[i][1], route)
        if not at or at[sec['i0']] is None:
            return None
        at0.append(at[sec['i0']])
    pic = None
    try:
        pic = watchstudio.section_draw(route, [runs[ia], runs[ib]], dict(sec, times=[ta, tb]), CMP_W, CMP_H,
                                       os.path.join(settings.DIR, 'hud', 'app', 'studio'), faded=True,
                                       colours=CMP_COLOURS)
    except Exception:
        pic = None
    return {'state': 'ready', 'runs': (kept[ia], kept[ib]), 'times': [ta, tb], 'at0': at0, 'sec': sec, 'pic': pic}


class Kept:
    """A copy of a driver's run so far: their poses and dash, name, car (as a LiveDriver has them), the stage it was on
    and its moments ((their clock ms, event): what the booth called, a replay's worth)."""

    class _Trace:
        def __init__(self, s):
            self.s = s
            self.ms = [x[0] for x in s]

    def __init__(self, d, stage=None, marks=()):
        self.id = d.id
        self.name, self.car, self.sid = getattr(d, 'name', ''), getattr(d, 'car', ''), getattr(d, 'sid', None)
        self.fin_ms, self.rpm_top = getattr(d, 'fin_ms', None), getattr(d, 'rpm_top', 6000)
        self.trace = Kept._Trace(list(d.trace.s))
        self.dash = list(getattr(d, 'dash', ()) or ())
        self.stage = stage
        ms = self.trace.ms
        self.marks = [m for m in marks if ms and ms[0] <= m[0] <= ms[-1]]
        self.shown = set()          # (marks already replayed when quiet: not the same one twice)
        self.ghost_at = -1e9        # (looked back at, when: GHOST_SAME_S)


class Clip:
    """A clip played as WATCH's REPLAY: {'driver', 'kind', 'name', 'started', 'back', 'rate'}."""

    def __init__(self, driver, kind, name, now, back, rate):
        self.driver, self.kind, self.name, self.started, self.back, self.rate = driver, kind, name, now, back, rate
        self.ending = None
        self.cut = False            # (on screen: from CUT_S into the wipe in to CUT_S into the wipe out)
        self.cut_back = False
        self.cam = 'chase'          # the mod's camera all through it, from outside the car (Director.start)
        self.cmp = None             # a comparison's: {'names', 'sids', 'times', 'sec', 'pic', 'at0'} (Director.compare)
        self.sid = getattr(driver, 'sid', None)


REPLAY_CAMS = (('chase', 0.35), ('side', 0.25), ('far', 0.25), ('heli', 0.15))   # (a crash: seen from outside the car)


def clip_driver(src, first, last, rate, rid=None):
    """A REPLAY's car playing `src`'s poses (a LiveDriver) from `first` to `last` (their clock, ms) at `rate`."""
    from . import ghostcars as gc, livelink, replayplay
    samples = [s for s in src.trace.s if first - 400 <= s[0] <= last + 400]
    if len(samples) < 4:
        return None
    d = replayplay.ReplayDriver.__new__(replayplay.ReplayDriver)
    livelink.LiveDriver.__init__(d, rid or replayplay.REPLAY_ID, getattr(src, 'name', '') or '',
                                 getattr(src, 'car', '') or '', 1)
    d.pair = []                     # (a comparison's second car: played beside it, Watch.drivers)
    d.trace = gc.GhostTrace({'samples': samples})
    import collections
    dash = [x for x in getattr(src, 'dash', ()) if first - 400 <= x[0] <= last + 400]
    if dash:
        d.dash = collections.deque(dash, maxlen=len(dash) + 1)
    d.looks, d.rpm_top, d.doc = [], getattr(src, 'rpm_top', 6000), None
    d.sid = getattr(src, 'sid', None)
    d.first, d.last = max(first, samples[0][0]), min(last, samples[-1][0])
    d.fin_ms = getattr(src, 'fin_ms', None)
    d.start_wall = time.monotonic()
    d.rate, d.paused = rate, False
    d._at_ms, d._at_wall = float(d.first), time.monotonic()
    d.track, d.waiting, d._there_at = '', False, None
    d.tv_clip = True
    return d


class Director:
    """TV's replays: the moments the booth calls (their car, their clock), the runs seen (kept to look back at when it is
    quiet), the clip on now."""

    def __init__(self):
        self.moments = []           # [{'ev', 'did', 'clock', 'at'}]
        # (stage id, name, run id) -> Kept: its poses kept after it has gone, from TV on to TV off, whatever stage TV
        # moved to and back (the user, 3 Dec 2026: "if i see some nice scene replay in Daily 1, then automove to Daily
        # 2, then automove to Daily 1, i still should be able to see replays from old Daily 1")
        self.runs = {}
        self.marks = {}             # a driver's id -> [(their clock, event)]: the moments called (Kept.marks)
        self.clip = None
        self.last_clip = -1e9
        self.last_ghost = -1e9
        self.last_compare = -1e9
        self.by_driver = {}         # driver's name -> their last moment's replay (CLIP_SAME_S)
        self.prep = None            # a comparison worked out in a thread: {'key', 'state', ...} (compare_prep)

    def forget(self):
        """TV on afresh or off: no runs kept, nothing on."""
        self.runs.clear()
        self.marks.clear()
        self.moments = []
        self.prep = None
        self.by_driver.clear()

    def note(self, ev, did, clock, now):
        if ev in CLIP_OF and clock is not None:
            self.moments.append({'ev': ev, 'did': did, 'clock': clock, 'at': now})
            self.moments = self.moments[-12:]
            m = self.marks.setdefault(did, [])
            if not any(abs(c - clock) < 8000 for c, _e in m):       # (one incident's notes: its first)
                m.append((clock, ev))
                del m[:-12]

    def keep(self, drivers, stage=None):
        """A copy of each driving car's poses, renewed as they grow (a car standing after its finish keeps one pose
        only: livelink.LiveDriver.stand), with the stage it is on and its moments."""
        for d in drivers:
            tr = getattr(d, 'trace', None)
            if getattr(d, 'tv_clip', False) or tr is None or len(tr.s) < 50 or getattr(d, 'standing', False):
                continue
            key = (stage, getattr(d, 'name', ''), getattr(d, 'run', None))
            k = self.runs.get(key)
            marks = self.marks.get(d.id, ())
            if k is not None and len(tr.s) - len(k.trace.s) < 150 and getattr(d, 'fin_ms', None) == k.fin_ms and \
                    len([m for m in marks if m not in k.marks]) == 0:
                continue
            nk = Kept(d, stage, marks)
            if k is not None:
                nk.shown, nk.ghost_at = k.shown, k.ghost_at
            self.runs.pop(key, None)
            self.runs[key] = nk                     # (last renewed last: the oldest go first)
        stages = []
        for key in self.runs:
            if key[0] not in stages:
                stages.append(key[0])
        for s in stages[:-KEEP_STAGES] if len(stages) > KEEP_STAGES else ():
            for key in [k for k in self.runs if k[0] == s]:
                del self.runs[key]
        for s in stages:
            mine = [k for k in self.runs if k[0] == s]
            for key in mine[:max(0, len(mine) - KEEP_RUNS)]:
                del self.runs[key]

    def here(self, stage):
        return [k for key, k in self.runs.items() if key[0] == stage]

    def tick(self, w, booth, now):
        """Every step of TV's WATCH (live): a clip started, played, ended."""
        if self.clip is not None:
            # (the user, 1 Dec 2026: "The TV replay scene change is a bit lagging": the cut came at the start of the wipe
            # in and after the wipe out had gone; now each is under the wipe, as it covers the middle of the screen)
            c = self.clip
            d = c.driver
            if not c.cut:
                if w.replay is not None and w.replay is not d:   # (a REPLAY of the viewer's own opened meanwhile)
                    self.clip = None
                    return
                if now - c.started < CUT_S:
                    return
                c.cut = True
                from .commentator import debug_log
                debug_log('  >> TV replay in: %s %s, %d ms at %.1fx' % (c.kind, c.name, d.last - d.first, c.rate))
                d._at_ms, d._at_wall = float(d.first), now      # (played from its start as it comes on screen)
                for p in getattr(d, 'pair', ()):                # (a comparison's other car: from the same moment)
                    p._at_ms, p._at_wall = float(p.first), now
                w.replay = d
                w.target = d.id
                return
            done = d.clock(now) >= d.last - 1 or w.replay is not d
            if done and c.ending is None:
                c.ending = now
            if c.ending is not None and not c.cut_back and now - c.ending >= CUT_S:
                c.cut_back = True
                from .commentator import debug_log
                debug_log('  << TV replay out, back to %s' % c.back)
                if w.replay is d:
                    w.replay = None
                    w.target = c.back
                # ("Back on the road!" only with a car to go back to: none, it's the studio - the TV watch of 3 Dec 2026)
                if booth is not None and c.kind != 'ghost' and _back_on_road(w, c.back) and booth.rnd.random() < 0.35:
                    booth.push('replay_out', now, prio=5)
            if c.ending is not None and now - c.ending >= WIPE_S:
                self.clip = None
                self.last_clip = now
            return
        if not getattr(w, 'tv', False) or w.replay is not None:
            return
        drivers = w.drivers()
        ch = getattr(w, 'ch', None)
        stage = ((ch() if callable(ch) else None) or {}).get('id')
        self.keep(drivers, stage)
        fol = w.followed()
        self.compare_prep(w, stage, now)
        if now - self.last_clip < CLIP_GAP_S:
            return
        # (a big call being said, or still to come: the scream said, its call next; the replay's start cut it, so a crash
        # was only "OH! OH! OH!" then the replay, the TV test of 1 Dec 2026)
        talking = booth is not None and (
            (booth.speaking(now) and (booth.now_line or {}).get('prio', 0) >= 8) or
            any(p.get('prio', 0) >= 7 and not p.get('chain') for p in booth.pending) or reporting(booth, now))
        for m in list(self.moments):
            if now - m['at'] > CLIP_WAIT_S[1]:
                self.moments.remove(m)
                continue
            if now - m['at'] < CLIP_WAIT_S[0] or talking:
                continue
            src = next((d for d in drivers if d.id == m['did']), None)
            before, after, rate = CLIP_OF[m['ev']]
            if src is None or not src.trace.ms or src.trace.ms[-1] < m['clock'] + after:
                continue                      # (its poses after the moment not here yet)
            self.moments.remove(m)
            name = getattr(src, 'name', '') or ''
            if now - self.by_driver.get(name, -1e9) < CLIP_SAME_S:
                continue
            if booth is not None and booth.rnd.random() >= CLIP_P[m['ev']]:
                continue
            self.by_driver[name] = now
            # (the same incident noted twice, a time lost then the car stopped: a crash's replay, not "Not a centimetre
            # wasted" over a car in a snow bank, the TV test of 1 Dec 2026; and not replayed again for its other note)
            kind = CLIP_KIND[m['ev']]
            near = [o for o in self.moments if o['did'] == m['did'] and abs(o['clock'] - m['clock']) < 8000]
            if any(CLIP_KIND[o['ev']] == 'crash' for o in near):
                kind = 'crash'
            for o in near:
                self.moments.remove(o)
            self.start(w, booth, src, m['clock'] - before, m['clock'] + after, rate, kind, now,
                       fol.id if fol is not None else None)
            return
        # quiet: nobody driving on the stage (the studio's pages): this stage's runs seen earlier (TV on since, whatever
        # stage it moved to between: forget), one of their moments again, two of them compared, or a run looked back at
        here = self.here(stage)
        if fol is None and not any(not getattr(d, 'standing', False) for d in drivers) and \
                now - self.last_ghost >= GHOST_GAP_S and now - show.since > 20.0 and here and \
                not (booth is not None and (booth.speaking(now) or booth.pending)):
            rnd = booth.rnd if booth is not None else random
            self.last_ghost = now
            p = self.prep
            if p and p.get('state') == 'ready' and p.get('stage') == stage and \
                    now - self.last_compare >= COMPARE_GAP_S and rnd.random() < COMPARE_P and \
                    self.compare(w, booth, p, now):
                return
            marks = [(k, m) for k in here for m in k.marks if m not in k.shown]
            if marks and rnd.random() < RECALL_P:
                # (the crash, the jump, the purple sector of earlier, again: "replays of previous drivers ... when it's
                # silent", the user, 3 Dec 2026; worth seeing, not any stretch of a run)
                order = {'crash': 0, 'moment': 1, 'jump': 2, 'purple': 3}
                marks.sort(key=lambda km: (order.get(CLIP_KIND[km[1][1]], 9), rnd.random()))
                src, (clock, ev) = marks[0] if rnd.random() < 0.7 else rnd.choice(marks)
                src.shown.add((clock, ev))
                before, after, rate = CLIP_OF[ev]
                self.start(w, booth, src, clock - before, clock + after, rate, CLIP_KIND[ev], now, None, recall=True)
                return
            # (not the same run again soon: the stage's one run was looked back at every 100 s, the TV watch of 3 Dec)
            runs = sorted([k for k in here if now - k.ghost_at >= GHOST_SAME_S],
                          key=lambda d: (d.fin_ms is None, d.fin_ms or 0))
            if not runs:
                return
            src = runs[0] if rnd.random() < 0.6 else rnd.choice(runs)
            src.ghost_at = now
            ms = src.trace.ms
            start = ms[0] + rnd.uniform(0, max(0, (ms[-1] - ms[0]) - GHOST_LEN_MS))
            self.start(w, booth, src, start, start + GHOST_LEN_MS, 1.0, 'ghost', now, None)

    def start(self, w, booth, src, first, last, rate, kind, now, back, recall=False):
        d = clip_driver(src, first, last, rate)
        if d is None:
            return False
        self.clip = Clip(d, kind, getattr(src, 'name', '') or '', now, back, rate)   # (on screen at CUT_S: tick)
        rnd = booth.rnd if booth is not None else random
        x = rnd.random() * sum(p for _c, p in REPLAY_CAMS)
        for cam, p in REPLAY_CAMS:
            x -= p
            if x <= 0:
                self.clip.cam = cam
                break
        if booth is not None:                 # ("Let's have another look at that!", then the analyst on it)
            booth.stop()
            if kind == 'ghost':
                booth.push('ghost_intro', now, prio=9, exp=6.0)
                booth.push('ghost_talk', now + 0.001, prio=8, chain=True, exp=20.0)
            else:
                # (one from earlier on this stage: "Earlier on this stage...", where the booth has it)
                intro = 'recall_intro' if recall and booth.bank is not None and booth.bank.has('recall_intro') \
                    else 'replay_intro'
                booth.push(intro, now, prio=9, exp=5.0)
                booth.push('replay_' + kind, now + 0.001, prio=8, chain=True, exp=10.0)
        return True

    # ---- two runs side by side (the user, 3 Dec 2026: "be able to sometimes compare the lines cars run ... two replays
    # next to each other and analysis on their line (either drawn ... or written)"): two kept runs of the stage through
    # the stretch where they differ most (watchstudio.key_sections), both cars played from the same moment before it,
    # the faster one's and the other's lines drawn with the cars on them (ig_watch._compare_window), the booth on it
    def compare_prep(self, w, stage, now):
        """Worked out in a thread, again as the stage's runs change (at most each 30 s): self.prep."""
        here = [k for k in self.here(stage) if len(k.trace.s) > 500]
        best = {}                                   # (one run a driver: their fastest, else their longest)
        for k in here:
            o = best.get(k.name)
            if o is None or (k.fin_ms or 1e12, -len(k.trace.s)) < (o.fin_ms or 1e12, -len(o.trace.s)):
                best[k.name] = k
        here = list(best.values())
        if len(here) < 2:
            return
        key = (stage, tuple(sorted((k.name, k.id, len(k.trace.s) // 1500) for k in here)))
        p = self.prep
        if p is not None and (p.get('key') == key or p.get('state') == 'busy' or now - p.get('at', -1e9) < 30.0):
            return
        j = w.judge() if callable(getattr(w, 'judge', None)) else None
        route = getattr(j, 'route', None) if j is not None else None
        if route is None or not getattr(route, 'length', 0):
            return
        self.prep = p = {'key': key, 'state': 'busy', 'at': now, 'stage': stage}

        def go():
            try:
                p.update(compare_work(route, here) or {'state': 'none'})
            except Exception:
                p['state'] = 'none'
        import threading
        threading.Thread(target=go, daemon=True).start()

    def compare(self, w, booth, p, now):
        a, b = p['runs']                            # (a: the faster through the stretch, b: the other)
        t0a, t0b = p['at0']
        da = clip_driver(a, t0a - COMPARE_LEAD_MS, t0a + p['times'][0] + COMPARE_TAIL_MS, COMPARE_RATE,
                         rid=REPLAY2_ID)
        db = clip_driver(b, t0b - COMPARE_LEAD_MS, t0b + p['times'][1] + COMPARE_TAIL_MS, COMPARE_RATE)
        if da is None or db is None:
            self.prep = dict(p, state='none')
            return False
        db.pair = [da]                              # (the camera on the slower one: the faster pulls away from it)
        self.clip = c = Clip(db, 'compare', b.name, now, None, COMPARE_RATE)
        c.cmp = {'names': [a.name, b.name], 'sids': [a.sid, b.sid], 'times': p['times'], 'sec': p['sec'],
                 'pic': p.get('pic'), 'at0': t0b}
        rnd = booth.rnd if booth is not None else random
        c.cam = 'heli' if rnd.random() < 0.5 else 'far'    # (from outside, high: both cars in the picture)
        self.last_compare = now
        self.prep = dict(p, state='used')
        if booth is not None:
            booth.stop()
            booth.push('compare_intro' if booth.bank is not None and booth.bank.has('compare_intro') else 'ghost_intro',
                       now, prio=9, exp=6.0)
            booth.push('compare_talk' if booth.bank is not None and booth.bank.has('compare_talk') else 'ghost_talk',
                       now + 0.001, prio=8, chain=True, exp=20.0)
            if booth.bank is not None and booth.bank.has('compare_verdict'):
                booth.push('compare_verdict', now + 0.002, prio=7, chain=True, exp=40.0)
        return True

    def stop(self, w):
        if self.clip is not None and w is not None and w.replay is self.clip.driver:
            w.replay = None
            w.target = self.clip.back
        self.clip = None
        self.moments = []


director = Director()


def reporting(booth, now):
    """Jimmie's segment on (his call, a driver's answer, their team radio, still said or still to come): no replay cuts
    in (its start stops the booth, and the rest of the segment with it: "Jimmie is with some driver xxx but then nothing
    happens. I cant hear any voice message", the user, 2 Dec 2026)."""
    if booth is None:
        return False
    n = booth.now_line or {}
    if n.get('event', '').startswith('reporter') and booth.speaking(now):
        return True
    return any(p.get('event', '').startswith('reporter') for p in booth.pending)


# ---------------------------------------------------------------------- TV's reporter and the drivers' poll
# (the user, 1 Dec 2026: "the commentators can call the correspondent who is currently on the stage ... where that person
# says they just interviewed XXXX, who just did a time XX:XX:XX ... and they said .... <the answer from questionare> and
# elaborates ... The live results of the questionare should also be one of the windows sometimes"): the drivers' answers
# after their runs (questionnaire.py) told by the reporter on the stage, all recorded (the user, 1 Dec 2026: "i thought
# about MCQ as you can just put predefined commentary without api"): the booth hands over with the driver's name (their
# own recorded line, names.py 'interview') and time (number clips), she answers with her line for that very answer
# (rep_<question>_<answer>, recorded with the stage's sound on: tools/commentary/stagemic.py), the booth thanks her;
# and the poll of the question most answered today.
POLL_EVERY_S = 60.0             # the daily's answers asked again this often
ARRIVE_QUIET_S = 40.0           # after TV moved to the other daily: no report this long (the place and the stage first:
                                # "Over to Jimmie" came 11 s after arriving, before "We're in Greece", TV 3 Dec 2026)
REPORT_GAP_S = (150.0, 260.0)   # the reporter: at most this often (drawn between), not in the first minute
POLL_SHOW_GAP_S = 240.0         # the poll's window: at most this often...
POLL_SHOW_S = 15.0              # ...shown this long
MINE_WITHIN_S = 600.0           # a driver's own voice message played back on TV if they come within this of sending it
MINE_AFTER_S = 20.0             # ...this long into the coverage (after the welcome)
RECALL_OLD_S = 1200.0          # a team radio sent longer ago than this is recalled ("for those just joining us"), not news
SAME_DRIVER_S = 600.0          # a driver the reporter told about: others first this long
RADIO_AGAIN_S = 900.0         # a driver's team radio played again (no new answer to tell) at most this often
# (French recast as English's three, 2 Dec 2026; the others their own reporter: record.REPORTER)
REPORTER_NAMES = {'en': 'Jimmie', 'fr': 'Jimmie', 'it': 'Elsa', 'ja': '葵', 'de': 'Katja', 'es': 'Elvira',
                  'pt': 'Francisca', 'zh': '晓晓', 'pl': 'Agnieszka', 'hu': 'Emma'}


class Reporter:
    def __init__(self):
        self.on = None             # the daily's challenge id answered for ('2026-12-01/1')
        self.live = {}             # comments_live's answer
        self.asked_at = -1e9
        self.next_report = None
        self.told = set()          # answers told already: (id, updated)
        self.heard = {}            # a driver's name (lower case) -> when the reporter last told about them
        self.busy = False
        self.now = None            # the report on screen: the answer told ({name, ms, q, a, ...}), with 'until'
        self.poll_at = -1e9        # the poll's window last shown
        self.poll_until = -1e9
        self.radio = {}            # a voice message's id -> (its team radio WAV, ms), None while made, False: failed
        self.radio_at = {}         # a voice message's id -> when it was last put on (played again: RADIO_AGAIN_S)
        self.ranked = False        # (RANKED TV: a ranked stage's answers, no line about "the daily")
        self.here = None           # (the daily on screen; an answer on the other one: radio_other_*, reporter_other)

    def other(self, x):
        """That answer is about the other daily, not the one on screen (daily TV hears both)."""
        return bool(self.here and x.get('on') and x.get('on') != self.here)

    def _other_or(self, bank, booth, ev, fallback):
        """The other daily's own line for ev ("I talked to a driver from the other daily!"), else fallback."""
        from .commentator import pick as pick_line
        return pick_line(self._lines(bank, ev), booth.history, booth.rnd) or fallback

    def _lines(self, bank, ev):
        """An event's recorded lines; on RANKED TV, not those about the dailies (commentator.DAILY_WORD)."""
        xs = list(bank.by_event.get(ev) or ())
        if self.ranked:
            from .commentator import DAILY_WORD
            xs = [x for x in xs if not DAILY_WORD.search(x.get('t') or '')]
        return xs

    def reset(self, on, now):
        if on != self.on:
            self.on, self.live, self.now = on, {}, None
            self.asked_at, self.next_report = -1e9, now + 60.0

    def tick(self, a, w, booth, now):
        """Every step of TV's WATCH (live, a daily; RANKED TV, a ranked stage): the answers asked now and then, one told
        when the moment allows."""
        ons = answers_ons(a, w)
        if not ons or not a.s.get('token'):
            return
        self.ranked = w.kind == 'event'
        # (daily TV: both dailies' answers, one list whichever daily is on screen, so moving between them keeps it)
        self.reset(ons[0] if len(ons) == 1 else tuple(sorted(ons)), now)
        if ons[0] != self.here:                         # (TV moved to the other daily: the booth says where first)
            self.arrived = now
        self.here = ons[0]                              # (the daily on screen: an answer on the other is said so)
        on = ons
        if self._mine(a, booth, now):                   # (their own message, heard back: before anyone's)
            return
        if now - self.asked_at >= POLL_EVERY_S and not self.busy:
            self.asked_at = now
            self._bg(self._ask_live, a, on)
        if self.now is not None and now > self.now['until']:
            self.now = None
        if self.next_report is not None and now >= self.next_report and booth is not None and \
                director.clip is None and not booth.speaking(now) and not booth.pending and \
                now - getattr(self, 'arrived', -1e9) >= ARRIVE_QUIET_S:
            self.driving = on_road(w)
            told = self.tell(booth, now)
            self.next_report = now + (booth.rnd.uniform(*REPORT_GAP_S) if told else 30.0)
        # the poll: now and then, with enough answers, while nothing big is said
        p = self.live.get('poll') or {}
        if p.get('n', 0) >= 2 and now - self.poll_at >= POLL_SHOW_GAP_S and now - show.since > 45.0 and \
                director.clip is None and self.now is None and booth is not None and not booth.speaking(now) and \
                not any(p.get('chain') for p in booth.pending) and \
                not booth.studio_talk(now) and \
                not _menus(a):                 # (the game's own menus: nothing drawn, the poll said with no poll)
            self.poll_at, self.poll_until = now, now + POLL_SHOW_S
            booth.push('poll_intro', now, prio=6, exp=5.0)
            booth.push('poll_talk', now + 0.001, prio=5, chain=True, exp=14.0)

    def _mine(self, a, booth, now):
        """A voice message this driver sent (the post-race interview) less than MINE_WITHIN_S ago, and they watch TV:
        theirs played as team radio, once, Jimmie telling them so (the user, 1 Dec 2026: "if a driver submits a voice
        message, then if they join tv mode somewhat soon (say within 10 minutes) then this is played (so basically a
        chance for them to hear themselves)"). -> told now."""
        mine = getattr(a, '_my_voice', None)
        if not mine or mine.get('played') or booth is None or not booth.bank:
            return False
        if time.monotonic() - mine['at'] > MINE_WITHIN_S:
            return False
        if show.phase in ('loading', 'opening') or now - show.since < MINE_AFTER_S or director.clip is not None or \
                booth.speaking(now) or booth.pending:
            return False
        made = mine.get('radio')
        if made is None:                                # (made team radio first: a second or so, in a thread)
            mine['radio'] = False

            def go():
                try:
                    from . import radio
                    dst = mine['path'][:-4] + '-radio-tv.wav'
                    mine['radio'] = (dst, radio.team_radio(mine['path'], dst))
                except Exception:
                    mine['played'] = True
            import threading
            threading.Thread(target=go, daemon=True, name='myradio').start()
            return False
        if not made:
            return False
        from .commentator import pick as pick_line
        intro = pick_line(self._lines(booth.bank, 'radio_self') or self._lines(booth.bank, 'radio_intro'),
                          booth.history, booth.rnd)
        react = pick_line(self._lines(booth.bank, 'radio_react'), booth.history, booth.rnd)
        clip = {'id': 'radio-mine', 'e': 'radio', 'v': 'radio', 't': '', 'path': made[0], 'ms': made[1],
                'who': (a.s.get('name') or a.s.get('steamName') or '').strip(), 'sid': str(a.s.get('steamId') or ''),
                'on': mine.get('on')}
        lines = [y for y in (clip, react) if y is not None]
        if intro is not None:
            booth.push('reporter_call', now, prio=7, exp=8.0, line=intro, rest=lines, rest_event='reporter')
        else:
            booth.push('reporter_call', now, prio=7, exp=8.0, line=clip, rest=lines[1:], rest_event='reporter')
        mine['played'] = True
        self.mine_sid = str(a.s.get('steamId') or '')   # (not again when the server's list brings it: tell)
        self.next_report = max(self.next_report or 0.0, now + REPORT_GAP_S[0])
        return True

    def _bg(self, fn, *args):
        import threading
        self.busy = True

        def go():
            try:
                fn(*args)
            except Exception:
                pass
            finally:
                self.busy = False
        threading.Thread(target=go, daemon=True, name='tvreporter').start()

    def _ask_live(self, a, on):
        # the answers on each daily asked (on: one, or a list: the daily on screen first), each marked with the daily
        # it's about (its card says "DAILY 2"), all of them newest first; the poll the one of the daily on screen (the
        # user, 2 Dec 2026: "i want to hear both dailies, there is description already")
        ons = [on] if isinstance(on, str) else list(on)
        answers, poll, got = [], None, False
        for i, o in enumerate(ons):
            try:
                live = a.api.comments_live(o) or {}
            except Exception:
                continue
            got = True
            answers += [dict(x, on=x.get('on') or o) for x in live.get('answers') or ()]
            if i == 0:
                poll = live.get('poll')
        if not got:
            return
        if len(ons) > 1:
            answers.sort(key=lambda x: -(x.get('updated') if isinstance(x.get('updated'), (int, float)) else 0))
        self.live = {'answers': answers, 'poll': poll}
        # the drivers' voice messages (the post-race interview: questionnaire.py) fetched and made team radio ahead of
        # being played (radio.team_radio), one at a time, the newest first; not with SETTINGS' team radio off
        from .commentator import opts
        if not opts(getattr(a, 's', {})).get('radio', True):
            return
        for x in self.live.get('answers') or ():
            vid = x.get('voice')
            if vid and vid not in self.radio:
                self.radio[vid] = None
                try:
                    from . import radio, settings
                    folder = os.path.join(settings.DIR, 'commentary-radio')
                    os.makedirs(folder, exist_ok=True)
                    src = os.path.join(folder, 'v%d.wav' % int(vid))
                    with open(src, 'wb') as f:
                        f.write(a.api.voice_file(vid))
                    dst = os.path.join(folder, 'r%d.wav' % int(vid))
                    self.radio[vid] = (dst, radio.team_radio(src, dst, seed=int(vid)))
                except Exception:
                    self.radio[vid] = False
                break

    def pick(self, bank, now=None):
        """The answer to tell next: the newest not told yet that her recorded lines cover (a finish first); none left,
        a team radio played over RADIO_AGAIN_S ago, again (the user, 2 Dec 2026: "For other recordings of today, you
        can sometimes replay the voice messages from time to time"); or None."""
        mine = getattr(self, 'mine_sid', None)

        def ready(x):                     # (someone else's team radio, made: the viewer's own was heard on arrival)
            return bool(self.radio.get(x.get('voice'))) and str(x.get('steamId') or '') != mine
        # (not a driver on the stage right now: an answer from their earlier run, told while they drive again on screen,
        # had Jimmie "fresh out of the car" with them at 84 % of the stage: the TV watch of 3 Dec 2026)
        sids, names = getattr(self, 'driving', None) or (set(), set())
        answers = [x for x in self.live.get('answers') or ()
                   if str(x.get('steamId') or '') not in sids and (x.get('name') or '').strip().lower() not in names]
        fresh = [x for x in answers if (x.get('id'), x.get('updated')) not in self.told and
                 ((x.get('q') is not None and x.get('a') is not None and bank.has(rep_event(x['q'], x['a']))) or
                  ready(x))]
        # (not the same driver again soon, their answer on the other daily: "joi" at 01:29 then 01:36, the Spanish TV
        # watch of 5 Dec 2026; those heard from lately last)
        heard = getattr(self, 'heard', {})
        fresh.sort(key=lambda x: now is not None and
                   now - heard.get((x.get('name') or '').strip().lower(), -1e9) < SAME_DRIVER_S)
        radio = [x for x in fresh if ready(x)]              # (a team radio ready: those first)
        done = [x for x in fresh if x.get('ms')]
        x = (radio or done or fresh or [None])[0]
        if x is None and now is not None:
            played = self.radio_at
            again = [y for y in answers if ready(y) and now - played.get(y.get('voice'), -1e9) >= RADIO_AGAIN_S]
            if again:
                x = min(again, key=lambda y: played.get(y.get('voice'), -1e9))   # (the one heard longest ago)
        return x

    def recall(self, x, now, wall_ms=None):
        """A driver's team radio heard again: played before on this TV, or sent over RECALL_OLD_S ago (a viewer just
        tuned in hears it as a look back, not as news)."""
        if x.get('voice') in self.radio_at:
            return True
        wall_ms = time.time() * 1000.0 if wall_ms is None else wall_ms
        up = x.get('updated')
        return isinstance(up, (int, float)) and wall_ms - up > RECALL_OLD_S * 1000.0

    def tell(self, booth, now):
        """An answer told: the booth's handover (the driver's name and time when it can say them), her line for that
        answer, then a word back from the booth (commentator: 'reporter' -> reporter_thanks). -> told."""
        from .commentator import pick as pick_line
        bank = booth.bank
        x = self.pick(bank, now) if bank is not None else None
        if x is None:
            return False
        self.heard[(x.get('name') or '').strip().lower()] = now
        hers = pick_line(self._lines(bank, rep_event(x['q'], x['a'])), booth.history, booth.rnd) \
            if x.get('q') is not None and x.get('a') is not None else None
        # their voice message as team radio (the user, 1 Dec 2026: "the recording can be played (and introduced by
        # Jimmie) with a radio sound just like in F1"): Jimmie's intro, the radio, the booth's word on it
        got = self.radio.get(x.get('voice'))
        if got and str(x.get('steamId') or '') == getattr(self, 'mine_sid', None):
            got = None                    # (theirs, heard already when they came to TV: _mine)
        other = self.other(x)
        if got:
            intro = pick_line(self._lines(bank, 'radio_intro'), booth.history, booth.rnd)
            if other:                     # ("I talked to a driver from the other daily, here's what they said!")
                intro = self._other_or(bank, booth, 'radio_other_intro', intro)
            react = pick_line(self._lines(bank, 'radio_react'), booth.history, booth.rnd)
            clip = {'id': 'radio-%s' % x.get('voice'), 'e': 'radio', 'v': 'radio', 't': '', 'path': got[0],
                    'ms': got[1], 'who': x.get('name') or '', 'sid': str(x.get('steamId') or ''),
                    'on': x.get('on') or self.on}
            if self.recall(x, now):
                # played before, or sent a while ago: the booth recalls it for those just tuned in ("For those just
                # joining us, here's a message one of the drivers left Jimmie earlier!"), the radio with its card, a
                # word back; not "Jimmie's just spoken to..." (the user, 2 Dec 2026: "let commentators recall or replay
                # the answer for those tuning in")
                back = pick_line(self._lines(bank, 'radio_recall'), booth.history, booth.rnd) or intro
                if other:
                    back = self._other_or(bank, booth, 'radio_other_recall', back)
                self.radio_at[x.get('voice')] = now
                self.told.add((x.get('id'), x.get('updated')))
                rest = [y for y in (clip, react) if y is not None]
                if back is None:
                    back, rest = clip, rest[1:]
                booth.push('reporter_call', now, prio=7, exp=8.0, line=back, rest=rest, rest_event='reporter')
                self.now = dict(x, until=now + 4.0 + sum((y.get('ms') or 2500) for y in [back] + rest) / 1000.0 + 3.0)
                return True
            hers = [y for y in ((hers if booth.rnd.random() < 0.5 else None), intro, clip, react) if y is not None]
            self.radio_at[x.get('voice')] = now
        elif hers is not None:
            hers = [hers]
        if not hers:
            return False
        self.told.add((x.get('id'), x.get('updated')))
        name = bank.name_line(x.get('steamId'), x.get('name'), 'interview')
        ms = x.get('ms')

        def one(ev):
            ok = [y for y in self._lines(bank, ev) if not y.get('parts') or ms]
            return pick_line(ok, booth.history, booth.rnd)
        then = one('reporter_time') if ms else one('reporter_dnf')
        # Jimmie's own line with the driver's name ("Thanks, David! I'm here with Kalle!", names.py 'rep': the user,
        # 1 Dec 2026, "Jimmie should also record the world ranking")
        jim = bank.name_line(x.get('steamId'), x.get('name'), 'rep')
        if jim is not None and name is not None and booth.rnd.random() >= 0.7:
            jim = None                    # (the booth named them already: his own only now and then)
        if name is not None:              # ("Jimmie's just spoken to Kalle!", "They did 4:12.3!", his)
            first, rest = name, [y for y in (then, jim) if y is not None] + hers
        else:                             # ("...a driver who did 4:12.3!" or "Over to the stage!", his)
            first = one('reporter_anon_time') if ms else None
            first = first or one('reporter_call')
            rest = [y for y in (jim,) if y is not None] + hers
        if first is None:
            return False
        if other:                         # ("Jimmie's been over at the other daily!" before the rest)
            ahead = self._other_or(bank, booth, 'reporter_other', None)
            if ahead is not None:
                first, rest = ahead, [first] + rest
        booth.push('reporter_call', now, prio=7, exp=8.0, line=first, rest=rest, rest_event='reporter',
                   vals={'TIME': ms} if ms else None)
        self.now = dict(x, until=now + 4.0 + sum((y.get('ms') or 2500) for y in [first] + rest) / 1000.0 + 3.0)
        return True


def _back_on_road(w, back):
    """After a replay: a live car to go back to (the one left, or any still on the stage)."""
    if back is None:
        return False
    try:
        return any(getattr(d, 'fin_ms', None) is None for d in w.drivers() or ())
    except Exception:
        return False


def on_road(w):
    """The drivers on the stage now, not finished: ({steam ids}, {names lowercased}) - the reporter holds their answers
    back meanwhile. A REPLAY's cars aren't (theirs is an old run)."""
    sids, names = set(), set()
    if getattr(w, 'replay', None) is not None:
        return sids, names
    try:
        ds = w.drivers()
    except Exception:
        return sids, names
    for d in ds or ():
        if getattr(d, 'fin_ms', None) is not None:
            continue
        if getattr(d, 'sid', None):
            sids.add(str(d.sid))
        if (getattr(d, 'name', None) or '').strip():
            names.add(d.name.strip().lower())
    return sids, names


def answers_on(w):
    """What TV's reporter takes the drivers' answers on: a daily ('2026-12-02/1', its challenge id) or, on RANKED TV, the
    ranked stage watched ('event:<id>/<0 = SS1>': the user, 2 Dec 2026, "Players should be able to record and upload
    message for each (daily or ranked) event. And everyone else should be able to hear it"), or None."""
    ch = w.ch() or {}
    if w.kind == 'daily':
        return ch.get('id') or None
    held = w.held() if hasattr(w, 'held') else {}
    if w.kind == 'event' and (held.get('kind') == 'live' or held.get('ranked')) and ch.get('eventId') is not None \
            and ch.get('stageNo') is not None:
        return 'event:%d/%d' % (int(ch['eventId']), int(ch['stageNo']))
    return None


def _menus(a):
    """The game in its own menus (a results screen, NEXT STAGE's): nothing of TV's is drawn there."""
    ig = getattr(a, 'ingame_app', None)
    f = getattr(ig, '_in_menus', None)
    try:
        return callable(f) and f() is True
    except Exception:
        return False


def answers_ons(a, w):
    """What TV's reporter takes answers on: answers_on(w), and on a daily's TV the other daily too (its challenge id from
    the app's dailies), the one on screen first. -> [] when none."""
    on = answers_on(w)
    if not on:
        return []
    out = [on]
    if w.kind == 'daily':
        for _slot, d in sorted((getattr(a, 'dailies', None) or {}).items(), key=lambda kv: str(kv[0])):
            i = ((d or {}).get('ch') or {}).get('id') if isinstance(d, dict) else None
            if i and i not in out and not str(i).startswith('event:'):
                out.append(i)
    return out


def rep_event(q, a):
    """Her lines for this answer (tools/commentary/<lang>/33_reporter_answers.txt)."""
    return 'rep_%s_%d' % (q, int(a))


reporter = Reporter()


def middle(a, w, now, kit):
    """TV's windows in the middle right: the reporter on the stage while she talks, the drivers' poll -> node or None."""
    if not getattr(w, 'tv', False):
        return None
    box, col, row, sp, size, txt, img = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['txt'], \
        kit['img']
    NAVY, RED, WHITE, SOFT = kit['NAVY'], kit['RED'], kit['WHITE'], kit['SOFT']
    from . import i18n, questionnaire
    from .judge import fmt_ms
    # (no window for the commentators nor Jimmie, no extra cards: the user, 1 Dec 2026, "Dont show a window with
    # commentary or jamie ... Not more card overlays": the driver's facts are in their bar, ig_watch._driver_bar)
    right = _middle_right(a, w, now, kit)
    if right is None:
        return None
    return row(sp(fill=1), right, sp(w=30), va='b')


def _middle_right(a, w, now, kit):
    box, col, row, sp, size, txt, img = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['txt'], \
        kit['img']
    NAVY, RED, WHITE, SOFT = kit['NAVY'], kit['RED'], kit['WHITE'], kit['SOFT']
    from . import i18n, questionnaire
    from .judge import fmt_ms
    r = None                      # (the reporter's window: not shown any more, the user, 1 Dec 2026; his voice is enough)
    if r is not None:
        pic = portrait('reporter', 88)
        lang = i18n.lang()
        q = questionnaire.by_id(r.get('q')) if r.get('q') else None
        ans = questionnaire.words(q['a'][r['a']]) if q and r.get('a') is not None and 0 <= r['a'] < len(q['a']) else ''
        time_s = fmt_ms(r['ms']) if r.get('ms') else _('DNF')
        head = row(size(box(None, bg='FFB020'), w=5, h=88), sp(12), img(pic, 88, 88) if pic else None, sp(14),
                   col(txt(_('ON THE STAGE'), 13, 'bold', SOFT, sp=220),
                       txt(REPORTER_NAMES.get(lang, 'Aria').upper(), 30, 'bold', WHITE, sp=40), va='c'), va='c')
        who = row(txt((r.get('name') or '').upper(), 22, 'bold', WHITE), sp(fill=1), txt(time_s, 22, 'bold', 'FFB020'),
                  va='c')
        said = col(txt(questionnaire.words(q['q']) if q else '', 15, 'semi', SOFT, wrap=True),
                   txt(ans, 20, 'bold', WHITE, wrap=True, pad=[0, 2, 0, 0]) if ans else None)
        return size(box(col(head, sp(h=12), who, sp(h=6), said), bg=NAVY, a=0.9, p=[0, 10, 18, 14], r=4), w=520)
    if now < reporter.poll_until:
        p = reporter.live.get('poll') or {}
        q = questionnaire.by_id(p.get('q'))
        if not q or not p.get('n'):
            return None
        bars = []
        for i, a_ in enumerate(q['a']):
            n = p['counts'][i] if i < len(p['counts']) else 0
            pct = int(round(100.0 * n / p['n']))
            bars.append(col(row(txt(questionnaire.words(a_), 17, 'semi', WHITE), sp(fill=1),
                                txt('%d%%' % pct, 17, 'bold', WHITE), va='c'),
                            row(size(box(None, bg=RED if n == max(p['counts']) else '5C6A84'), w=max(4, 4 * pct), h=8),
                                sp(fill=1)), pad=[0, 8, 0, 0]))
        return size(box(col(txt(_('THE DRIVERS SAY'), 13, 'bold', SOFT, sp=220),
                            txt(questionnaire.words(q['q']), 22, 'bold', WHITE, wrap=True, pad=[0, 4, 0, 6]),
                            *bars,
                            txt(_('%d answers today') % p['n'], 13, 'semi', SOFT, pad=[0, 10, 0, 0])),
                        bg=NAVY, a=0.9, p=[18, 14, 18, 14], r=4), w=470)
    return None


# ---------------------------------------------------------------------- who is talking, who is driving
# (the user, 1 Dec 2026, with a picture of F1's radio cards: "Apply suggestions 1 to 9. For suggestion 7, can you sometimes
# put an animation of a crowd person and let them be Jimmie? With a microphone?")
VOICE_COLOUR = {'lead': 'E30613', 'colour': '3AA0FF', 'reporter': 'FFB020'}
WAVE_BARS = 9                     # bars each side of the picture
WAVE_H = 76                       # the bars' band: the card's middle, the same height whatever the bars do (<= 50 + room)


def _voice_now(booth, now):
    """(voice, line) of what is being said now, or (None, None)."""
    if booth is None or not booth.speaking(now):
        return None, None
    n = booth.now_line or {}
    return (n.get('voice') or (n.get('line') or {}).get('v') or 'lead'), n.get('line') or {}


def _wave(now, colour, kit, n=WAVE_BARS, seed=0, quiet=False):
    """A voice's bars, moving while it talks (the user's picture: F1's radio card)."""
    box, row, sp, size = kit['box'], kit['row'], kit['sp'], kit['size']
    out = []
    for i in range(n):
        if quiet:
            h = 3
        else:
            k = math.sin(now * (7.1 + 1.7 * ((i * 5 + seed) % 7)) + i * 1.3 + seed) * 0.5 + 0.5
            env = 0.35 + 0.65 * (math.sin(now * 2.3 + seed) * 0.5 + 0.5)
            h = max(3, int(4 + 46 * k * env * (1.0 - abs(i - n / 2.0) / (n * 0.9))))
        out.append(size(box(None, bg=colour), w=6, h=h, va='c'))
        out.append(sp(5))
    return row(*out, va='c')


def speaker_card(a, w, booth, now, kit):
    """Who is talking, in the top right on TV: their role, their picture between their voice's bars, their name (F1's
    radio card). None while nobody talks, or while Jimmie talks in the crowd (jimmie_panel)."""
    if not getattr(w, 'tv', False):
        return None
    v, line = _voice_now(booth, now)
    if v != 'radio':              # (the drivers' own voices only: not the commentators', the user, 1 Dec 2026)
        return None
    box, col, row, sp, size, txt, img = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['txt'], \
        kit['img']
    NAVY, WHITE, SOFT = kit['NAVY'], kit['WHITE'], kit['SOFT']
    from . import i18n
    lead, colour = names(booth)
    if v == 'radio':                                  # (a driver's voice message, played as team radio)
        name, role, c, pic = line.get('who') or '', _('TEAM RADIO'), 'FFFFFF', None
    else:
        name = {'lead': lead, 'colour': colour}.get(v) or reporter_name(booth)
        role = {'lead': _('COMMENTARY'), 'colour': _('ANALYSIS')}.get(v, _('AT THE STAGE'))
        c = VOICE_COLOUR.get(v, 'E30613')
        pic = portrait(v, 76)
    seed = {'lead': 1, 'colour': 3, 'reporter': 5}.get(v, 0)
    head = box(row(txt(role, 13, 'bold', WHITE, sp=180), sp(fill=1),
                   size(box(None, bg=c, r=5), w=10, h=10, va='c'), va='c'), bg='0B1222', p=[14, 6, 12, 6])
    # (one size all the time: the bars move inside a band of their own; the user, 3 Dec 2026: "The team radio thing
    # should be of constant size ... It looked lame", the card grew and shrank with its tallest bar)
    mid = size(row(sp(fill=1), size(_wave(now, c, kit, seed=seed), h=WAVE_H, va='c'), sp(6),
                   img(pic, 76, 76) if pic else sp(76, WAVE_H), sp(6),
                   size(_wave(now + 0.37, c, kit, seed=seed + 2), h=WAVE_H, va='c'), sp(fill=1), va='c'), h=WAVE_H)
    # the driver: their flag and team by the name, and the daily the message is about under it (the user, 1 Dec 2026:
    # "it should state: nickname, country, team, and most importantly WHAT DAILY you did")
    f = radio_facts(a, w, line) if v == 'radio' else {}
    team = f.get('team')
    tb = None
    if team and team.get('text'):
        from .ig_watch import tag_colours, team_text
        tbg, tfg = tag_colours(team)
        tb = box(txt(team_text(team), 15, 'bold', tfg, sp=40), bg=tbg, p=[8, 2, 8, 2], va='c', pad=[0, 0, 10, 0])
    flag = _flag_img(f.get('country'), img)
    foot = row(size(box(None, bg=c), w=6, h=26, va='c'), sp(10), tb,
               txt(name.upper(), 26 if len(name) <= 14 else 20, 'bold', WHITE, sp=60, va='c'), sp(10), flag, va='c')
    daily = box(txt(f['daily'], 15, 'bold', SOFT, sp=60, wrap=True), bg='05080F', a=0.92, p=[28, 0, 12, 8]) \
        if f.get('daily') else None
    return size(col(size(box(None, bg='E30613'), h=4), head, box(mid, bg=NAVY, a=0.88, p=[6, 8, 6, 8]),
                    box(foot, bg='05080F', a=0.92, p=[12, 7, 12, 7]), daily), w=380)


def _flag_img(code, img):
    if not code:
        return None
    try:
        from .ig_ranked import flag_png
        p = flag_png(code)
    except Exception:
        p = None
    return img(p, 33, 22, va='c') if p else None


def radio_facts(a, w, line):
    """A team radio's driver as its card shows them: {'country', 'team' (their tag), 'daily' ('DAILY 2 · YXTJÄRNSHÖJDEN
    WEST')}. From the board of the daily the message is about (its 'on', '2026-12-01/2'), else their driver page."""
    sid, on = str(line.get('sid') or ''), str(line.get('on') or '')
    out = {}
    slot = None
    try:
        slot = int(on.rsplit('/', 1)[1]) if '/' in on else None
    except ValueError:
        pass
    if on.startswith('event:') and slot is not None:   # (a ranked stage's: 'event:41/2' is its SS3, not DAILY 2)
        out['daily'] = '%s · SS%d' % (_('RANKED'), slot + 1)
        slot = None
    d = (getattr(a, 'dailies', None) or {}).get(slot) or {}
    ch = d.get('ch') or {}
    if slot is not None:                            # (the daily alone, no stage name: the user, 1 Dec 2026)
        out['daily'] = _('DAILY %d') % slot
    entries = list(((d.get('board') or {}).get('entries') or [])) if ch.get('id') == on else []
    held = w.held() if hasattr(w, 'held') else {}
    if (w.ch() or {}).get('id') == on:
        entries += list(((held or {}).get('board') or {}).get('entries') or [])
    e = next((x for x in entries if sid and str(x.get('steamId') or '') == sid), None) or {}
    out['country'] = e.get('country')
    out['team'] = (e.get('look') or {}).get('tag') or None
    if sid and (not out['country'] or not out['team']) and hasattr(w, 'profile'):
        prof = w.profile(sid) or {}                 # (their driver page, fetched once)
        out['country'] = out['country'] or prof.get('country')
        out['team'] = out['team'] or ((prof.get('look') or {}).get('tag')) or None
    if sid and sid == str(getattr(a, 's', {}).get('steamId') or '') and not out['country']:
        out['country'] = a.s.get('country')
    return out


TAG_H = 50                       # the REPLAY bug's height: the word's box and the driver's, the same
TAG_SK = -12                     # (both slanted alike: two parallelograms side by side, a gap between them)


def _name_tag(name, facts, kit, chip=None):
    """A driver's part of the REPLAY bug: [their colour,] their flag, the name (Twitch's purple for a subscriber), their
    team's tag; as wide as all that (the user, 3 Dec 2026: "make sure it is adjustable to the name/nation/team")."""
    box, row, sp, size, txt = kit['box'], kit['row'], kit['sp'], kit['size'], kit['txt']
    WHITE, SOFT = kit['WHITE'], kit['SOFT']
    facts = facts or {}
    flag = kit['flag'](facts.get('country'), 33, 22) if kit.get('flag') else None
    n = (name or '').upper()
    n = n if len(n) <= 24 else n[:23].rstrip() + '…'
    team = facts.get('team')
    tag = None
    if isinstance(team, dict) and team.get('text'):  # (their tag {'text', 'color'}, in its colours as on the radio card;
        from .ig_watch import tag_colours, team_text  # printed whole as "{'text': 'LTD', ...}", 3 Dec 2026)
        tbg, tfg = tag_colours(team)
        tag = box(txt(team_text(team), 18, 'bold', tfg, sp=40), bg=tbg, p=[8, 2, 8, 2], va='c')
    elif isinstance(team, str) and team.strip():
        tag = txt(team.strip(), 20, 'bold', SOFT, sp=40, va='c')
    parts = [size(box(None, bg=chip), w=14, h=14, va='c') if chip else None, sp(10) if chip else None,
             flag, sp(10) if flag is not None else None,
             txt(n, 26, 'bold', kit.get('TWITCH', 'BF94FF') if facts.get('sub') else WHITE, sp=60, va='c'),
             sp(12) if tag is not None else None, tag]
    return size(box(row(*parts, va='c'), bg=kit['NAVY'], p=[22, 0, 24, 0], sk=TAG_SK), h=TAG_H, va='c')


def replay_tag(c, kit):
    """The REPLAY bug: the red REPLAY, then whose run it is; a comparison: both, each in its line's colour. Each part its
    own box of the same height and slant, apart (the user, 3 Dec 2026: last time "the "replay" was in a red
    parallelogram, while name was in a rectangle ... and there was overlap in graphics")."""
    box, row, sp, size, txt = kit['box'], kit['row'], kit['sp'], kit['size'], kit['txt']
    who = kit.get('who') or (lambda name, sid: {})
    word = size(box(txt(_('REPLAY'), 28, 'bold', kit['WHITE'], sp=200, va='c'), bg=kit['RED'], p=[22, 0, 22, 0],
                    sk=TAG_SK), h=TAG_H, va='c')
    if c.cmp:
        from . import watchstudio
        cols = [watchstudio.hexc(x) for x in CMP_COLOURS]
        vs = txt(_('VS'), 24, 'bold', kit['WHITE'], sp=100, va='c')     # ("..... vs ....": the user, 3 Dec 2026)
        return row(word, sp(14), _name_tag(c.cmp['names'][0], who(c.cmp['names'][0], c.cmp['sids'][0]), kit, chip=cols[0]),
                   sp(14), vs, sp(14),
                   _name_tag(c.cmp['names'][1], who(c.cmp['names'][1], c.cmp['sids'][1]), kit, chip=cols[1]), va='c')
    if not c.name:
        return word
    return row(word, sp(14), _name_tag(c.name, who(c.name, c.sid), kit), va='c')


def replay_bug(w, now, kit):
    """A TV replay on: the REPLAY bug at the top (its speed, whose run), and the wipe in and out -> (bug, wipe) nodes."""
    c = director.clip
    if c is None:
        return None, None
    box, col, row, sp, size, stack, txt = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['stack'], \
        kit['txt']
    NAVY, RED, WHITE, SOFT = kit['NAVY'], kit['RED'], kit['WHITE'], kit['SOFT']
    bug = None
    if getattr(w, 'replay', None) is c.driver:      # (REPLAY, and whose: the user, 3 Dec 2026)
        bug = replay_tag(c, kit)
    k = wipe_at(c, now)
    wipe = None
    if k is not None:
        sw = screen_w(w)
        x = wipe_x(k, sw)
        parts, left = [sp(w=max(0, x))], x
        for band, bw in wipe_bands(sw):
            a, b = max(left, 0), min(left + bw, sw + 120)   # (a band off the screen's left edge: what is on it)
            left += bw
            if b - a < 2:
                continue
            if band == 'logo':                               # (the middle one: ACR DAILY on navy, as the cut is made)
                inner = row(sp(fill=1), col(sp(fill=1), row(size(box(None, bg=RED), w=12, h=78, sk=-18, va='c'), sp(18),
                                                            txt('ACR DAILY', 72, 'bold', WHITE, sp=60), va='c'),
                                            sp(fill=1)), sp(fill=1)) if b - a > 900 else None
                parts.append(size(box(inner, bg=NAVY, sk=-20), w=b - a, va='f'))
            else:
                parts.append(size(box(None, bg=RED, sk=-20), w=b - a, va='f'))
        wipe = row(*parts, va='f')
        if WIPE_HOLD[0] <= k <= WIPE_HOLD[1]:
            # (held over the cut: a plain navy under the slanted bands, whose corners the slant leaves open at the
            # screen's edges: the tower showed through at the top left, the user's 3440 x 1440 screen, 1 Dec 2026)
            wipe = stack(_fill(box(None, bg=NAVY)), _fill(wipe), al='f', va='f')
        wipe = dict(wipe, pad=BLEED)                # (past the broadcast's margin: the screen's very edges)
    return bug, wipe


# The wipe (the user, 1 Dec 2026: "the transition effect doesnt cover the whole screen!"): red, navy with ACR DAILY, red,
# wider than the screen together, so that it covers all of it a moment either side of the cut (WIPE_HOLD of the wipe).
# The screen's width in the pages' units (1080 high): 1920 at 16:9, 2580 on a 3440 x 1440 one (the user's: 1920 left
# its right eighth uncovered, 1 Dec 2026).
SCREEN_W = 1920
WIPE_RED, WIPE_RED2, WIPE_OVER = 520, 260, 600     # the two red bands; the whole this much wider than the screen
WIPE_HOLD = (0.38, 0.62)


def screen_w(w):
    """The wipe's width to cover, in the broadcast's units: the game's screen (from its window, ghostui's) as the mod
    lays the broadcast out (appui.lua ov_scale: 1080 high, inside a 36-unit margin each side, drawn smaller by k under
    21:9), plus the bleed past that margin. 16:9 or no window known: 1920 wide."""
    r = getattr(getattr(getattr(w, 'app', None), 'ghostcars', None), 'rect', None)
    try:
        aspect = float(r[2]) / float(r[3])
    except (TypeError, IndexError, ValueError, ZeroDivisionError):
        aspect = 16.0 / 9.0
    k = max(0.8, min(1.0, aspect / (21.0 / 9.0)))
    return int(round((1080.0 * aspect - 72.0) / k)) - BLEED[0] - BLEED[2]


def wipe_bands(sw=SCREEN_W):
    return (('red', WIPE_RED), ('logo', sw + WIPE_OVER - WIPE_RED - WIPE_RED2), ('red', WIPE_RED2))


def wipe_total(sw=SCREEN_W):
    return sw + WIPE_OVER


def wipe_at(c, now):
    """How far the wipe in or out of clip c has gone (0..1), or None (no wipe now)."""
    if now - c.started < WIPE_S:
        return (now - c.started) / WIPE_S
    if c.ending is not None and now - c.ending < WIPE_S:
        return (now - c.ending) / WIPE_S
    return None


def wipe_x(k, sw=SCREEN_W):
    """The wipe's left edge at k (0..1) on a screen sw wide: in from the left, then over the whole screen through
    WIPE_HOLD (the cut at 0.5, CUT_S, hidden), then out to the right."""
    total = wipe_total(sw)
    cover = (sw - total) // 2                 # (centred: wider than the screen on both sides)
    h0, h1 = WIPE_HOLD
    if k < h0:
        return int(-total + (cover + total) * _ease(k / h0))
    if k <= h1:
        return cover
    f = (k - h1) / (1.0 - h1)
    return int(cover + (sw - cover) * f * f * f)


# ---------------------------------------------------------------------- the pictures of the two
HOSTS = {   # voice -> (the circle's colour, the jacket's, the hair's, long hair)
    'lead': ((227, 6, 19), (24, 34, 58), (52, 36, 28), False),
    'colour': ((40, 110, 220), (30, 30, 36), (96, 58, 32), True),
    'reporter': ((255, 176, 32), (60, 64, 70), (30, 24, 20), False),
}


def backdrop(w=1920, h=1080):
    """The stand-by card's and the titles' picture behind them: ACR DAILY's red on black (red slashes as the logo's, a
    faint stripe, a dark fade; no words) -> its PNG's path, made once in the settings folder; None without Pillow. (The user, 1 Dec
    2026: "there could be some background image (even just red/black ACRDaily) instead of transparent".)"""
    try:
        from PIL import Image, ImageDraw, ImageFilter
        from . import settings
    except ImportError:
        return None
    folder = os.path.join(settings.DIR, 'hud', 'app')
    out = os.path.join(folder, 'tv-backdrop-v2-%dx%d.png' % (w, h))
    if os.path.exists(out):
        return out
    im = Image.new('RGB', (w, h), (8, 9, 12))
    d = ImageDraw.Draw(im)
    for y in range(h):                       # (black at the top to a dark navy at the bottom)
        f = y / h
        d.line([(0, y), (w, y)], fill=(int(8 + 10 * f), int(9 + 12 * f), int(12 + 22 * f)))
    stripes = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for x in range(-h, w, 26):               # (a fine diagonal stripe, hardly there)
        sd.line([(x, h), (x + h * 0.36, 0)], fill=(255, 255, 255, 7), width=2)
    im.paste(stripes, (0, 0), stripes)
    red = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(red)
    skew = h * 0.36                          # (the logo's slant)
    for x0, bw, a in ((-120, 300, 235), (250, 46, 200), (340, 18, 150), (w - 380, 22, 90), (w - 330, 120, 60)):
        rd.polygon([(x0 + skew, 0), (x0 + skew + bw, 0), (x0 + bw, h), (x0, h)], fill=(225, 6, 0, a))
    im.paste(red, (0, 0), red)                # (no words on it: the user, 1 Dec 2026, "why is there some ACR DAILY")
    shade = Image.new('L', (w, h), 0)        # (darker at the edges)
    ImageDraw.Draw(shade).ellipse([-w * 0.25, -h * 0.35, w * 1.25, h * 1.35], fill=255)
    shade = shade.filter(ImageFilter.GaussianBlur(h // 6))
    im = Image.composite(im, Image.new('RGB', (w, h), (0, 0, 0)), shade)
    try:
        os.makedirs(folder, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
    except OSError:
        return None
    return out


HOSTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'commentary', 'hosts')


def portrait(voice, size_px=160):
    """A commentator's picture, round, in a ring of their colour: their photo (commentary/hosts/<voice>.jpg, CC0 stock
    photos: SOURCE.txt; the user, 1 Dec 2026: "I want real CC photos"), else a drawn head and shoulders with a headset
    -> its PNG's path, made once in the settings folder; None without Pillow."""
    try:
        from PIL import Image, ImageDraw
        from . import settings
    except ImportError:
        return None
    folder = os.path.join(settings.DIR, 'hud', 'app')
    photo = os.path.join(HOSTS_DIR, voice + '.jpg')
    out = os.path.join(folder, 'host-%s-%s-%d.png' % (voice, 'photo1' if os.path.exists(photo) else 'v2', size_px))
    if os.path.exists(out):
        return out
    ring, jacket, hair, long_hair = HOSTS.get(voice, HOSTS['lead'])
    if os.path.exists(photo):
        try:
            k = 2
            s = size_px * k
            pic = Image.open(photo).convert('RGB').resize((s, s), Image.LANCZOS).convert('RGBA')
            im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.ellipse([0, 0, s - 1, s - 1], fill=tuple(ring) + (255,))            # (the ring, their colour)
            edge = int(s * 0.045)
            mask = Image.new('L', (s, s), 0)
            ImageDraw.Draw(mask).ellipse([edge, edge, s - 1 - edge, s - 1 - edge], fill=255)
            im.paste(pic, (0, 0), mask)
            im = im.resize((size_px, size_px), Image.LANCZOS)
            os.makedirs(folder, exist_ok=True)
            im.save(out + '.tmp', 'PNG')
            os.replace(out + '.tmp', out)
            return out
        except (OSError, ValueError):
            pass                                  # (the drawn one, then)
    k = 4                                   # (drawn big, then made small: smooth edges)
    s = size_px * k
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(s // 2, 0, -2):          # (the circle: its colour fading to dark navy outwards)
        f = i / (s / 2)
        c = tuple(int(ring[j] * (1 - f) * 0.85 + (10, 20, 40)[j] * f) for j in range(3))
        d.ellipse([s / 2 - i, s / 2 - i, s / 2 + i, s / 2 + i], fill=c + (255,))
    mask = Image.new('L', (s, s), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, s - 1, s - 1], fill=255)
    fig = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    g = ImageDraw.Draw(fig)
    skin = (232, 190, 160)
    cx = s / 2
    if long_hair:                           # (behind the head, down to the shoulders)
        g.rounded_rectangle([cx - s * 0.21, s * 0.2, cx + s * 0.21, s * 0.66], radius=s * 0.12, fill=hair)
    g.ellipse([cx - s * 0.38, s * 0.68, cx + s * 0.38, s * 1.2], fill=jacket)               # shoulders
    g.polygon([(cx - s * 0.07, s * 0.7), (cx + s * 0.07, s * 0.7), (cx, s * 0.84)], fill=(235, 235, 240))   # collar
    g.rectangle([cx - s * 0.06, s * 0.55, cx + s * 0.06, s * 0.71], fill=skin)              # neck
    g.ellipse([cx - s * 0.155, s * 0.25, cx + s * 0.155, s * 0.63], fill=skin)             # head
    if long_hair:
        g.chord([cx - s * 0.17, s * 0.21, cx + s * 0.17, s * 0.47], 180, 360, fill=hair)
    else:
        g.chord([cx - s * 0.165, s * 0.22, cx + s * 0.165, s * 0.46], 180, 360, fill=hair)
    for ex in (cx - s * 0.06, cx + s * 0.06):   # (a face: eyes, a smile)
        g.ellipse([ex - s * 0.016, s * 0.41, ex + s * 0.016, s * 0.445], fill=(40, 32, 30))
    g.arc([cx - s * 0.06, s * 0.45, cx + s * 0.06, s * 0.54], 20, 160, fill=(150, 70, 60), width=int(s * 0.012))
    w = int(s * 0.022)                      # the headset: the band, the cups, the mic
    g.arc([cx - s * 0.19, s * 0.2, cx + s * 0.19, s * 0.6], 195, 345, fill=(20, 20, 24), width=w)
    for x in (cx - s * 0.2, cx + s * 0.155):
        g.rounded_rectangle([x, s * 0.38, x + s * 0.045, s * 0.5], radius=s * 0.015, fill=(20, 20, 24))
    g.line([(cx + s * 0.17, s * 0.48), (cx + s * 0.06, s * 0.56)], fill=(20, 20, 24), width=w)
    g.ellipse([cx + s * 0.035, s * 0.54, cx + s * 0.075, s * 0.58], fill=(40, 40, 46))
    im.alpha_composite(fig)
    im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', (s, s), 0), mask))
    im = im.resize((size_px, size_px), Image.LANCZOS)
    try:
        os.makedirs(folder, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
    except OSError:
        return None
    return out


# ---------------------------------------------------------------------- what it looks like
def names(booth):
    """(lead's name, analyst's name): as they say them ('David', 'Ava'; in another language its own pair, the bank's
    labels: the user, 4 Dec 2026, "change the overlay according to the language")."""
    b = getattr(booth, 'bank', None)
    lead = b.label('lead') if b is not None else 'DAVID'
    colour = b.label('colour') if b is not None else 'AVA'
    fix = lambda n: n if not n.isascii() else n.title()
    return fix(lead), fix(colour)


def reporter_name(booth):
    """The stage reporter's name in the booth's language (the bank's own label, else REPORTER_NAMES by its language)."""
    b = getattr(booth, 'bank', None)
    got = ((getattr(b, 'voices', None) or {}).get('reporter') or {}).get('label') if b is not None else None
    if got:
        return got if not got.isascii() else got.title()
    return REPORTER_NAMES.get(getattr(b, 'lang', None) or 'en', 'Jimmie')


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def screen(w, ch, booth, now, kit):
    """The whole screen while the stage loads (the stand-by card) and during the titles -> node or None (the coverage
    as usual). kit: ig_watch's (its colours and nodes)."""
    ph = show.phase
    if ph not in ('loading', 'opening'):
        return None
    box, col, row, sp, size, stack, txt = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['stack'], \
        kit['txt']
    NAVY, RED, WHITE, SOFT = kit['NAVY'], kit['RED'], kit['WHITE'], kit['SOFT']
    t = now - show.since
    tv = bool(getattr(w, 'tv', False))
    what = _('TV · LIVE COVERAGE') if tv else _('LIVE COVERAGE')
    if ph == 'loading':
        dots = '.' * (1 + int(t * 2) % 3)
        mark = row(size(box(None, bg=RED), w=10, h=70, sk=-18, va='c'), sp(18),
                   col(txt('ACR DAILY', 64, 'bold', WHITE, sp=60), txt(_('STAND BY') + dots, 18, 'bold', SOFT, sp=220)),
                   va='c')
        # (each layer stretched over the screen: a stack's children keep their own size else, and the card sat small in
        # the top-left corner over the game's logo, no navy behind it: the TV test, 1 Dec 2026)
        return stack(_fill(box(None, bg=NAVY), bleed=True), _back(kit),
                     _fill(col(sp(fill=1), row(sp(fill=1), mark, sp(fill=1)), sp(fill=1))), al='f', va='f')
    # the titles (OPEN_S, 5 s): the red slash sweeps in, ACR DAILY, what this is and where, then the two who'll talk
    # (their pictures, names, roles) as they say hello; then it all fades to the stage
    sweep = _ease(t / 0.7)
    word = _ease((t - 0.3) / 0.6)
    sub = _ease((t - 0.9) / 0.5)
    where = _ease((t - 1.3) / 0.5)
    hosts = _ease((t - 1.8) / 0.6)
    fade = 1.0 - _ease((t - (OPEN_S - 0.8)) / 0.8)
    bar = size(box(None, bg=RED, a=fade), w=max(1, int(1400 * sweep)), h=8, va='c')
    title = txt('ACR DAILY', int(60 + 40 * word), 'bold', WHITE, sp=int(260 - 200 * word)) if word > 0 else sp(h=100)
    lines = [txt(what, 24, 'bold', SOFT, sp=300) if sub > 0.05 else sp(h=30)]
    stage = kit['stage_name'](ch) if ch else ''
    if stage and where > 0.05:
        lines.append(txt(stage.upper(), 30, 'semi', WHITE, sp=120, pad=[0, 10, 0, 0]))
    middle = col(row(sp(fill=1), size(box(None, bg=RED, a=fade), w=14, h=int(30 + 80 * word), sk=-18, va='c'), sp(22),
                     title, sp(fill=1), va='c'),
                 sp(h=16), row(sp(fill=1), bar, sp(fill=1)), sp(h=18),
                 *[row(sp(fill=1), x, sp(fill=1)) for x in lines])
    two = hosts_cards(booth, kit, hosts) if hosts > 0.02 else sp(h=HOST_PIC + 70)
    skip = txt(_('ENTER: skip'), 14, 'semi', SOFT, sp=120)
    page = col(sp(fill=1), middle, sp(h=56), row(sp(fill=1), two, sp(fill=1)), sp(fill=1),
               row(sp(fill=1), skip, pad=[0, 0, 24, 18]))
    return stack(_fill(box(None, bg=NAVY, a=max(0.0, fade)), bleed=True), _back(kit) if fade > 0.5 else None,
                 _fill(page) if fade > 0.25 else None, al='f', va='f')


HOST_PIC = 150


def hosts_cards(booth, kit, k=1.0):
    """The two commentators on the titles: their pictures, names, roles (k: how far in, 0..1) -> node."""
    box, col, row, sp, size, txt, img = kit['box'], kit['col'], kit['row'], kit['sp'], kit['size'], kit['txt'], \
        kit['img']
    NAVY, RED, WHITE, SOFT = kit['NAVY'], kit['RED'], kit['WHITE'], kit['SOFT']
    lead, colour = names(booth)

    def card(voice, name, role, colour_bar):
        pic = portrait(voice, HOST_PIC)
        return box(row(size(box(None, bg=colour_bar), w=6, h=HOST_PIC), sp(16),
                       img(pic, HOST_PIC, HOST_PIC) if pic else None, sp(20) if pic else None,
                       col(txt(role, 15, 'bold', SOFT, sp=220), txt(name.upper(), 46, 'bold', WHITE, sp=40), va='c'),
                       sp(30), va='c'),
                   bg=NAVY, a=0.92 * k, p=[0, 10, 10, 10], r=4)
    return col(row(sp(fill=1), txt(_('YOUR COMMENTATORS'), 15, 'bold', SOFT, sp=260), sp(fill=1), pad=[0, 0, 0, 10]),
               row(card('lead', lead, _('COMMENTARY'), RED), sp(24), card('colour', colour, _('ANALYSIS'), WHITE)),
               pad=[0, int(30 * (1 - k)), 0, 0])


BLEED = [-64, -54, -64, -54]    # (past the mod's margin round the broadcast, 36 x 30 units: to the screen's very edges)


def _fill(node, bleed=False):
    """A layer of a stack stretched over all of it (as ig_watch's wipe is); bleed: past the broadcast's margin, over
    the whole screen (the user, 1 Dec 2026: "it doesnt cover the whole screen! I can see some borders still")."""
    if not isinstance(node, dict):
        return node
    return dict(node, al='f', va='f', pad=BLEED) if bleed else dict(node, al='f', va='f')


def _back(kit):
    """The backdrop picture over the whole screen (scaled to fill it), or None (no Pillow, no 'img' in the kit)."""
    pic = backdrop() if kit.get('img') else None
    return _fill(kit['img'](pic, 1920, 1080, stretch=5), bleed=True) if pic else None
