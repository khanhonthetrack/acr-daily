"""Live ghost cars: your car's position sent to the live relay (live/) while your stage clock runs, and the
other drivers on the same stage received from it, to be drawn where they are right now.

A small WebSocket client of its own (standard library), on its own thread: it never holds up the overlay. Positions
go out 20 a second, sent 10 times a second; each driver's samples are kept for their whole run (a GhostTrace), so
"where they are now" and "when they were where you are" come from the same maths as the recorded ghosts.

Smooth, as online racing games draw the others: each driver is played back a little in the past (as far behind their
newest sample as their samples arrive late: then there is always a sample on each side), along a smooth curve through
their samples (no corners between them, no jumps in speed), on a clock that runs a few per cent fast or slow to keep
that distance rather than jumping. motion() gives the speed along the curve too: the ACR Daily mod in the game moves
the car on with it every frame, between the app's updates (ghostui.py).
"""
import base64
import bisect
import collections
import json
import math
import os
import queue
import random
import select
import socket
import ssl
import struct
import threading
import time
from urllib.parse import urlparse

from . import ghostcars as gc
from .i18n import _

SAMPLE_MS = 20           # one of your samples per 20 ms of stage clock (50 a second: 0.2, as smooth as the relay takes)
SEND_S = 0.1             # sent in batches this often
CREW_SEND_S = 0.05       # ... on a COPILOT crew's stage (its own room): sooner, the co-driver calls from it (20 a second:
#                          under the relay's 25)
DELAY_MS = 30            # (the gap to them: their clock this far in the past, clock_now)
AHEAD_MS = 250           # past their newest sample: carried on at their speed this long at most, then held
FIN_SLACK_MS = 400       # a dash's clock this far behind their samples': their stage clock has stopped (the finish)
STALE_S = 5.0            # nothing from a driver for this long: gone
STAND_KEEP_S = 15.0      # ... a car standing: its pose comes each STAND_S, a far one's only one in ten of them, 5 s apart
# the connection lost: made again after this long (x JITTER: 200 apps never come back in the same moment after the relay's
# own restart), the next time sooner only after one that held GOOD_S. The cars stay meanwhile (others()): cleared at once
# and asked for again after 2 s, every short loss blinked them all
RETRY_S = (0.5, 2, 5, 10, 30)
JITTER = (0.7, 1.3)
GOOD_S = 10.0
SIGNIN_S = 2.0           # not signed in, and the relay wants a ticket: looked again this often, the relay left alone
# their playback, behind their newest sample by how late it comes (all but the very latest of the last LATE_KEEP
# batches: one held up a second once does not keep them a second behind) + MARGIN_MS; further at once when they come
# later, closer only slowly (EASE_MS a second, within the WARP: no sudden catching up)
PLAY_MIN_MS, PLAY_MAX_MS, PLAY_FIRST_MS = 60, 1000, 300
WALL_WINDOW_S = 10.0     # their clock's 0 on this PC: the earliest over this long (LiveDriver.add)
MARGIN_MS = 50
LATE_KEEP = 40
EASE_MS = 50
WARP = 0.05              # the playback clock runs up to 5 % fast or slow to get there (never jumps)...
WARP_MS = 1000           # (...5 % for 50 ms off, less for less)
SNAP_MS = 1500           # ...unless further off than this (a new run, a long gap)
JUMP_MPS = 120.0         # faster than this between two samples: a reset onto the road (a jump, not a curve)
# WATCH: the drivers played back this far behind, at least (a broadcast's delay: always a sample on each side of what is
# drawn, however their data comes: the user, 22 Nov 2026 "to make the broadcast smooth")
WATCH_DELAY_MS = 5000    # (the user, 24 Nov 2026: "Put the buffer/delay to 5 seconds"; 1.5 s before)
COPILOT_DELAY_MS = 0     # COPILOT's co-driver: no broadcast delay (the calls must be on time), as late as the data is
DIRECT_KEEP_S = 2.0      # the crew's driver's samples coming straight: the relay's copy left aside this long after
DASH_KEEP = 200          # a driver's dash samples kept (one a batch: the last 20 s)
GUESS_MS = 300           # no dash from them: how they speed up, over this long
DASH_STALE_MS = 1500     # their last dash older than this (on their clock): no longer shown
GUESS_GEARS = (42.0, 68.0, 95.0, 122.0, 150.0, 999.0)   # (km/h at the top of each gear: a rally car's, roughly)
GUESS_HYST_KMH = 6.0     # a guessed gear changes only this far past its change point
# Before the start and after the finish (the user, 24 Nov 2026: "see the car ghosts ... all the time, not just in the
# stage"): a car standing on the stage is sent as a pose every STAND_S on a run id below 0 (the relay passes it on as
# it is); one moving on with the stage clock stopped (rolling past the finish line) goes on in its run, on a clock that
# keeps counting.
STAND_S = 0.5
PRE_MOVE_KMH = 2.0       # faster than this before the start: sent as a run is (LiveLink._pre_move), not a standing pose
STAND_MAX_S = 600        # standing this long after the clock stopped: no longer sent (gone for the others)
# Stopped after the finish, their run over: not shown to those driving any more (ten cars parked at the stop control, "next
# drivers cant even see where to park", the user, 25 Dec 2026): once the game's results screen is up, or stopped this long.
# Their app says so with a dash on the standing pose (none before: an older app and the relay take it as it is), and keeps
# sending the car itself for those who WATCH (TV shows the finish and waits for the official time) FIN_STAND_S.
PARK_S = 5.0
FIN_STAND_S = 90.0
FROZEN_S = 0.3           # the clock not moving on this long: stopped (a frame or two of the same clock: not)
ROLL_LOOK_S = 0.5        # moving or not: looked at this often...
ROLL_M = 0.5             # ...moved further than this since: moving


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


G_MAX = 50.0             # (a sample's g-forces: plain numbers within this, else none sent)
G_NEAR_MS = 150          # g_at: from a sample at most this far away (a little over two samples' gap)


def _acc_of(f):
    """A frame's g-forces as sent beside its sample ([left, up, forward] in g, telemetry.py), or None (not known)."""
    acc = getattr(f, 'acc', None)
    try:
        out = [round(float(v), 2) for v in acc]
    except (TypeError, ValueError):
        return None
    if len(out) != 3 or not all(math.isfinite(v) and abs(v) <= G_MAX for v in out):
        return None
    return out


def good_g(x):
    """One sample's g-forces as they come: [left, up, forward], plain numbers within G_MAX."""
    return (isinstance(x, (list, tuple)) and len(x) == 3 and
            all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) <= G_MAX
                for v in x))


def _hermite(p0, p1, m0, m1, h, u):
    """(value, rate) at u (0..1) along a curve from p0 to p1 over h ms, leaving at rate m0 and arriving at m1 (per ms)."""
    u2, u3 = u * u, u * u * u
    value = (2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * h * m0 + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * h * m1
    rate = ((6 * u2 - 6 * u) * p0 + (3 * u2 - 4 * u + 1) * h * m0 + (6 * u - 6 * u2) * p1 + (3 * u2 - 2 * u) * h * m1) / h
    return value, rate


def _jump(a, b):
    """A reset between samples a and b (moved faster than any car)?"""
    dt = (b[0] - a[0]) / 1000.0
    return dt > 0 and math.dist(a[1:4], b[1:4]) / dt > JUMP_MPS


def smooth_at(s, ms):
    """A run's samples s ([clockMs, x, y, z, heading, pitch, roll], the clock going up) at its clock ms, on a smooth
    curve through them: ((x, y, z, heading, pitch, roll), (the same per second)), or None. Held at the first sample
    before it; past the last one, carried on at its speed (the caller limits how far)."""
    n = len(s)
    if not n:
        return None
    if n == 1 or ms <= s[0][0]:
        return tuple(s[0][1:]), (0.0,) * 6
    i = _seg(s, ms)
    if i >= n - 1:                                     # past the last sample: on at its speed
        a, b = s[-2], s[-1]
        dt = float(b[0] - a[0]) or 1.0
        if _jump(a, b):
            return tuple(b[1:]), (0.0,) * 6
        rate = [(b[k] - a[k]) / dt if k != 4 else _wrap(b[k] - a[k]) / dt for k in range(1, 7)]
        t = ms - b[0]
        return tuple(b[k] + rate[k - 1] * t for k in range(1, 7)), tuple(r * 1000.0 for r in rate)
    a, b = s[i], s[i + 1]
    if _jump(a, b):                                    # (a reset: no curve through it)
        return tuple(b[1:]) if ms - a[0] >= (b[0] - a[0]) / 2.0 else tuple(a[1:]), (0.0,) * 6
    h = float(b[0] - a[0]) or 1.0
    u = (ms - a[0]) / h
    pose, rate = [], []
    for k in range(1, 7):
        p0 = a[k]
        p1 = p0 + _wrap(b[k] - p0) if k == 4 else b[k]
        v, r = _hermite(p0, p1, _slope(s, i, k), _slope(s, i + 1, k), h, u)
        pose.append(v)
        rate.append(r * 1000.0)
    return tuple(pose), tuple(rate)


WATCH_SIGMA_MS = 90.0    # WATCH: the poses eased over their samples this far either side (watch_pose)


def watch_pose(s, ms, sigma=WATCH_SIGMA_MS):
    """WATCH's pose of a run at its clock ms: a straight line fitted through its samples near ms (weighted by how near,
    a bell curve of sigma), read at ms -> (pose, rate per second) like smooth_at. The drivers' samples come from their
    game's frames, each a little early or late against the clock they carry: drawn through exactly, the car sped up
    and slowed down 5 % from one sample to the next (the user, 24 Nov 2026: "WATCH smooth and lag-free"). Played back
    5 s late (WATCH_DELAY_MS), the samples after ms are already here: the line goes through both sides. Never across a
    reset (a jump); with too few samples near: smooth_at."""
    n = len(s)
    if n < 4 or ms <= s[0][0] or ms >= s[-1][0]:
        return smooth_at(s, ms)
    i = _seg(s, ms)
    reach = 2.5 * sigma
    lo = i
    while lo > 0 and s[lo - 1][0] >= ms - reach and not _jump(s[lo - 1], s[lo]):
        lo -= 1
    hi = i + 1
    if _jump(s[i], s[hi]):
        return smooth_at(s, ms)
    while hi < n - 1 and s[hi + 1][0] <= ms + reach and not _jump(s[hi], s[hi + 1]):
        hi += 1
    if hi - lo < 3:
        return smooth_at(s, ms)
    ref = s[i]
    sw = swt = swtt = 0.0
    sv = [0.0] * 6
    svt = [0.0] * 6
    for j in range(lo, hi + 1):
        x = s[j]
        t = x[0] - ms
        w = math.exp(-0.5 * (t / sigma) ** 2)
        sw += w
        swt += w * t
        swtt += w * t * t
        for k in range(6):
            v = x[k + 1] if k != 3 else ref[4] + _wrap(x[4] - ref[4])
            sv[k] += w * v
            svt[k] += w * v * t
    det = sw * swtt - swt * swt
    if sw <= 0 or det <= 1e-9:
        return smooth_at(s, ms)
    pose, rate = [], []
    for k in range(6):
        b = (sw * svt[k] - swt * sv[k]) / det         # (per ms)
        a = (sv[k] - b * swt) / sw                    # (at ms: t = 0)
        pose.append(a)
        rate.append(b * 1000.0)
    pose[3] = _wrap(pose[3])
    return tuple(pose), tuple(rate)


def _seg(s, ms):
    """The index of the sample at or before ms (binary search)."""
    lo, hi = 0, len(s) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if s[mid][0] <= ms:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _slope(s, i, k):
    """How fast value k changes at sample i (per ms): from the samples either side (one side next to a reset or an
    end)."""
    lo, hi = max(0, i - 1), min(len(s) - 1, i + 1)
    if lo < i and _jump(s[lo], s[i]):
        lo = i
    if hi > i and _jump(s[i], s[hi]):
        hi = i
    dt = s[hi][0] - s[lo][0]
    if dt <= 0:
        return 0.0
    d = s[hi][k] - s[lo][k]
    return (_wrap(d) if k == 4 else d) / dt


class LiveDriver:
    def __init__(self, did, name, car, run):
        self.id, self.name, self.car, self.run = did, name, car, run
        self.root = None             # their car's root from its car point, as their app measured it
        self.trace = gc.GhostTrace({'samples': []})
        self.start_wall = None       # their stage clock's 0 on this PC's clock (the earliest seen: delays only add)
        self.seen = time.monotonic()
        self.born = self.seen        # when this run was first heard (WATCH gives the website's list a moment to name them)
        self._late = collections.deque(maxlen=LATE_KEEP)   # how late their newest sample was, as each batch came
        self.play_ms, self._play_at = None, None           # where their playback is on their clock, and when
        self.fin_ms = None           # their stage clock as it stopped at the finish (their samples' clock runs on after it)
        self.pre = False             # driving before the start: their samples on a clock of their own (time shown 0)

    def add(self, samples, now, g=None):
        """Their samples as they come; g: the g-forces at each (their app's from 1 Dec 2026, the 's' message's 'g':
        one per sample, in the same order), or None."""
        if self.trace.ms and self.start_wall is not None:
            # just before this batch, their newest sample was this much older than the best case (ms): playing back
            # at least this far behind it, there is always a sample after the one being drawn
            self._late.append((now - self.start_wall) * 1000.0 - self.trace.ms[-1])
        if not (isinstance(g, list) and len(g) == len(samples)):
            g = None
        for i, s in enumerate(samples):
            if self.trace.ms and s[0] <= self.trace.ms[-1]:
                continue
            self.trace.s.append(tuple(s))
            self.trace.ms.append(s[0])
            if g is not None and good_g(g[i]):
                gs = self.__dict__.setdefault('gs', ([], []))       # (their clocks, their g-forces)
                if not gs[0] or s[0] > gs[0][-1]:
                    gs[0].append(s[0])
                    gs[1].append(tuple(float(v) for v in g[i]))
        if self.trace.ms:
            # their clock's 0 here: the earliest of the last WALL_WINDOW_S's batches (a network hiccup only adds), not of
            # all time: a driver who paused mid-stage, or whose game clock runs slow, falls behind for good, and with
            # WATCH's 5 s delay once further back than that the car froze and leapt at every batch to the end of their
            # run ("lots of lagging and stuttering for some drivers", the user, 4 Dec 2026)
            w = now - self.trace.ms[-1] / 1000.0
            walls = self.__dict__.get('_walls')
            if walls is None:
                walls = self._walls = collections.deque()
            walls.append((now, w))
            while walls and now - walls[0][0] > WALL_WINDOW_S:
                walls.popleft()
            self.start_wall = min(x[1] for x in walls)
        self.seen = now

    standing = False                 # a car standing on the stage: before the start, or stopped after the finish
    over = False                     # their app says their run is over (its results screen up, or stopped after the finish)
    stood_at = None                  # standing since (this PC's clock)

    def parked(self, now):
        """Their run over and their car left standing: not shown to those driving (PARK_S). An app from before that says
        nothing: told by their clock, stopped while they rolled on (the finish; the game paused stops the car too)."""
        if not self.standing:
            return False
        return self.over or (self.fin_ms is not None and self.stood_at is not None and now - self.stood_at >= PARK_S)

    def _stands(self, now, over):
        if not self.standing:
            self.stood_at = now
        self.standing, self.over, self.seen = True, over, now

    def stand(self, samples, now):
        """A standing car's pose (one sample at clock 0, LiveLink._stand): kept as its only sample (moved there if it
        moved), never counted as lateness (its delay stays as it was)."""
        good = [s for s in samples if isinstance(s, (list, tuple)) and len(s) == 7]
        if good:
            p = tuple(good[-1])
            self.trace.s[:] = [p]
            self.trace.ms[:] = [p[0]]
            if self.start_wall is None:
                self.start_wall = now
        self.seen = now

    def add_dash(self, x):
        """Their dash as their app sent it ([clockMs, km/h, gear, rpm, throttle, brake, steering]; a relay or an app
        without it: none)."""
        if not (isinstance(x, list) and len(x) == 7 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in x)):
            return
        if self.trace.ms and x[0] > 0 and x[0] + FIN_SLACK_MS < self.trace.ms[-1]:
            # (its clock well behind their samples': the stage clock stopped, the samples' made up past the finish)
            self.fin_ms = x[0] if self.fin_ms is None else min(self.fin_ms, x[0])
            return
        dash = self.__dict__.setdefault('dash', collections.deque(maxlen=DASH_KEEP))
        if dash and x[0] <= dash[-1][0]:
            return
        dash.append(tuple(x))
        self.rpm_top = max(getattr(self, 'rpm_top', 0), x[3])

    def dash_at(self, now):
        """Their dash where they are played back now: {'kmh', 'gear', 'rpm', 'rpm_frac', 'gas', 'brake', 'steer'} (the
        speed eased between two of them), or None. No dash from them: the speed from how their car moves, the rest
        None."""
        c = self.play_clock(now)
        dash = getattr(self, 'dash', None)
        if c is not None and dash and c - dash[-1][0] <= DASH_STALE_MS:   # (stopped coming: worked out instead)
            i = len(dash) - 1
            while i > 0 and dash[i][0] > c:
                i -= 1
            a = dash[i]
            b = dash[i + 1] if i + 1 < len(dash) else a
            u = (c - a[0]) / float(b[0] - a[0]) if b[0] > a[0] and c > a[0] else 0.0
            kmh = a[1] + (b[1] - a[1]) * max(0.0, min(1.0, u))
            top = max(getattr(self, 'rpm_top', 0), 6000)
            return {'kmh': kmh, 'gear': int(a[2]), 'rpm': a[3], 'rpm_frac': max(0.0, min(1.0, a[3] / top)),
                    'gas': a[4], 'brake': a[5], 'steer': a[6]}
        m = self.motion(now)
        if m is None:
            return None
        # (an app that sends no dash, the released ones: worked out from how the car moves, the user 21 Nov 2026 "I
        # can't see the throttle, gear": speeding up = throttle, slowing hard = brake, the gear and revs from the speed
        # on a rally car's usual gearing; marked 'guess')
        kmh = math.sqrt(sum(v * v for v in m[1][:3])) * 3.6
        before = smooth_at(self.trace.s, c - GUESS_MS) if c is not None else None
        acc = 0.0
        if before is not None:
            kmh0 = math.sqrt(sum(v * v for v in before[1][:3])) * 3.6
            acc = (kmh - kmh0) / 3.6 / (GUESS_MS / 1000.0)            # m/s²
        gas = max(0.0, min(1.0, 0.35 + acc / 5.0)) if acc > -1.0 and kmh > 3 else 0.0
        brake = max(0.0, min(1.0, -acc / 10.0)) if acc < -2.0 else 0.0
        g = next((i for i, top in enumerate(GUESS_GEARS) if kmh < top), len(GUESS_GEARS) - 1)
        # (a gear kept until the speed is well past its change point: one flipping up and down at it set off the
        # engine's gear-change sound again and again, a stutter, 22 Nov 2026)
        was = getattr(self, '_guess_gear', None)
        if was is not None and g != was and abs(kmh - GUESS_GEARS[min(g, was)]) < GUESS_HYST_KMH:
            g = was
        self._guess_gear = g
        # (the throttle eased: from one batch's acceleration it jumped about)
        gas = getattr(self, '_guess_gas', gas) + (gas - getattr(self, '_guess_gas', gas)) * 0.25
        self._guess_gas = gas
        lo = GUESS_GEARS[g - 1] if g else 0.0
        frac = 0.45 + 0.5 * max(0.0, min(1.0, (kmh - lo) / max(1.0, GUESS_GEARS[g] - lo)))
        return {'kmh': kmh, 'gear': g + 2, 'rpm': None, 'rpm_frac': frac, 'gas': gas, 'brake': brake, 'steer': None,
                'guess': True}

    def clock_now(self, now):
        """Their stage clock now, as best known (never further than AHEAD_MS past their last sample): for the gap and
        their car's path (past the finish too: the time shown is shown_clock's)."""
        if self.start_wall is None or not self.trace.ms:
            return None
        return min((now - self.start_wall) * 1000.0 - DELAY_MS, self.trace.ms[-1] + AHEAD_MS)

    def shown_clock(self, ms):
        """A clock of theirs as shown (their time on screen): held at their finish once past it."""
        if ms is None:
            return None
        if self.pre:
            return 0
        return min(ms, self.fin_ms) if self.fin_ms is not None else ms

    def delay_ms(self):
        """How far behind their stage clock they are played back: as late as their samples have come lately (further
        at once, closer only EASE_MS a second: play_clock)."""
        d = getattr(self, '_delay', None)
        return PLAY_FIRST_MS if d is None else d

    def _want_delay(self):
        floor = getattr(self, 'floor_ms', 0)          # (WATCH: a broadcast's steady delay, WATCH_DELAY_MS)
        if not self._late:
            return max(floor, PLAY_FIRST_MS)
        late = sorted(self._late)
        worst = late[-2] if len(late) >= 10 else late[-1]     # (the very latest left out once there are enough)
        return max(floor, PLAY_MIN_MS, min(PLAY_MAX_MS, worst + MARGIN_MS))

    def play_clock(self, now):
        """Their stage clock as played back now: delay_ms() behind, the clock running up to WARP fast or slow to get
        there (no jumps, never backwards); at most AHEAD_MS past their newest sample."""
        if self.start_wall is None or not self.trace.ms:
            return None
        if self._play_at is not None and self.play_ms is not None and now < self._play_at:
            # (asked with a moment taken earlier than the last ask: answered from where it is, nothing moved. It set
            # the last ask back, so the next one counted that stretch twice: the clock crept ahead of their data and
            # snapped back 1.5 s every few seconds, the car leaping: oldtimer44 watched live, 22 Nov 2026)
            return min(self.play_ms, self.trace.ms[-1] + AHEAD_MS)
        want = self._want_delay()
        if getattr(self, 'floor_ms', 0) != getattr(self, '_floor_was', 0):   # (WATCH on / off: there at once, no slow warp)
            self._floor_was = getattr(self, 'floor_ms', 0)
            self.play_ms, self._delay = None, want
        dt = (now - self._play_at) * 1000.0 if self._play_at is not None and now > self._play_at else 0.0
        d = getattr(self, '_delay', None)
        self._delay = want if d is None or want > d else max(want, d - EASE_MS * dt / 1000.0)
        target = (now - self.start_wall) * 1000.0 - self._delay
        # (snapped to it only forwards: a target well behind, their clock's 0 moved later (add: a pause, a slow game
        # clock), is reached by playing a little slow from where the car is shown, never a leap back along the road)
        if self.play_ms is None or self._play_at is None or target - self.play_ms > SNAP_MS:
            self.play_ms = target
        elif dt > 0:
            err = target - (self.play_ms + dt)
            self.play_ms += dt * (1.0 + max(-WARP, min(WARP, err / WARP_MS)))
        # (never further than their data reaches: run on past it while they were paused, the clock was then seconds
        # ahead of where the car could be shown)
        self.play_ms = min(self.play_ms, self.trace.ms[-1] + AHEAD_MS)
        self._play_at = now
        return self.play_ms

    def motion(self, now):
        """(pose, its rate per second) where they are drawn now, or None: (x, y, z, heading, pitch, roll) and the same
        per second, on the smooth curve through their samples."""
        c = self.play_clock(now)
        if c is None:
            return None
        return smooth_at(self.trace.s, c)

    def g_at(self, ms):
        """Their g-forces at their clock ms ([left, up, forward] in g, telemetry.py), eased between the two samples
        either side; None when their app sends none, or none near (G_NEAR_MS)."""
        gs = getattr(self, 'gs', None)
        if not gs or not gs[0]:
            return None
        clocks, vals = gs
        n = len(clocks)                                  # (another thread may be adding to them: read as far as known)
        i = bisect.bisect_right(clocks, ms, 0, n) - 1
        if i < 0:
            return vals[0] if clocks[0] - ms <= G_NEAR_MS else None
        if i >= n - 1:
            return vals[n - 1] if ms - clocks[n - 1] <= G_NEAR_MS else None
        a, b = clocks[i], clocks[i + 1]
        if b - a > G_NEAR_MS * 2:
            return None                                  # (a gap in them: none rather than one made up)
        u = (ms - a) / float(b - a)
        return tuple(p + (q - p) * u for p, q in zip(vals[i], vals[i + 1]))

    def pose(self, now):
        """Where they are drawn now (x, y, z, heading, pitch, roll), or None."""
        m = self.motion(now)
        return m[0] if m else None

    def ahead_s(self, x, z, now):
        """How long ago they were where (x, z) is (on the road: + = they are ahead of you), or None."""
        c = self.clock_now(now)
        if c is None or len(self.trace.s) < 2:
            return None
        at = self.trace.passed(x, z)
        if at is None:
            return None
        p = self.trace.at(at)
        if math.hypot(p[0] - x, p[2] - z) > 25:          # they have not been here (yet)
            return None
        return (c - at) / 1000.0


def connect(host, port, timeout):
    """A TCP connection, IPv4 addresses first (a .local name also gives IPv6 link-local ones that can hang)."""
    addrs = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addrs.sort(key=lambda a: a[0] != socket.AF_INET)
    err = None
    for family, kind, proto, _name, addr in addrs:
        s = socket.socket(family, kind, proto)
        s.settimeout(min(timeout, 3.0))
        try:
            s.connect(addr)
            s.settimeout(timeout)
            return s
        except OSError as e:
            err = e
            s.close()
    raise err or OSError('no address for ' + host)


class WebSocket:
    """Just enough of a WebSocket client: text messages, ping / pong, close."""

    def __init__(self, url, timeout=8.0):
        u = urlparse(url)
        port = u.port or (443 if u.scheme == 'wss' else 80)
        sock = connect(u.hostname, port, timeout)
        if u.scheme == 'wss':
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=u.hostname)
        key = base64.b64encode(os.urandom(16)).decode()
        path = (u.path or '/') + ('?' + u.query if u.query else '')
        sock.sendall(('GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                      'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\nUser-Agent: ACR-Daily\r\n\r\n'
                      % (path, u.hostname, key)).encode())
        head = b''
        while b'\r\n\r\n' not in head:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError('closed during the handshake')
            head += chunk
            if len(head) > 16384:
                raise ConnectionError('bad handshake')
        status, _, rest = head.partition(b'\r\n\r\n')
        if b' 101 ' not in status.split(b'\r\n')[0]:
            raise ConnectionError('refused: ' + status.split(b'\r\n')[0].decode('latin-1'))
        self.sock, self.buf = sock, rest
        # ONE lock for reading and sending: an SSL socket (wss://) read on one thread while another sends on it is
        # one OpenSSL connection used by two threads at once, which can corrupt the app's memory (the app vanished
        # with Windows' "heap corrupted", 0xc0000374, six times 24-30 Nov 2026, WATCH busy). The reader waits for
        # data outside it (ready()) and holds it only while a message is coming in. (R: a ping answered inside recv)
        self.lock = threading.RLock()
        self.closed = False

    def _send(self, op, data):
        n = len(data)
        head = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack('>H', n)
                                      if n < 65536 else bytes([0x80 | 127]) + struct.pack('>Q', n))
        mask = os.urandom(4)
        body = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        with self.lock:
            if self.closed:
                raise ConnectionError('closed')
            self.sock.sendall(head + mask + body)

    def ready(self, timeout):
        """True when a message has (begun to) come in: recv() then waits only for the rest of it."""
        if self.buf:
            return True
        with self.lock:
            if self.closed:
                raise ConnectionError('closed')
            pending = getattr(self.sock, 'pending', None)    # (bytes OpenSSL has already decrypted: select can't see)
            if pending is not None and pending() > 0:
                return True
        r, _w, _x = select.select([self.sock], [], [], timeout)
        return bool(r)

    def send(self, text):
        self._send(1, text.encode())

    def _read(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError('closed')
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self):
        """-> the next text message (str), or None after a control frame (a ping, answered). Raises ConnectionError when
        closed. The lock is let go after every frame: kept from one ping to the next until a text message came, the
        writer never got it while no text came (WATCH on a stage before its room was joined: the room's word, 'track',
        and the want, waited behind it for good; 30 Nov 2026, TV showed nobody: wbeat grew, no error)."""
        with self.lock:
            if self.closed:
                raise ConnectionError('closed')
            return self._recv()

    def _recv(self):
        parts = self.__dict__.setdefault('_parts', [])   # (a message in fragments: kept across calls)
        while True:
            b1, b2 = self._read(2)
            fin, op, n = b1 & 0x80, b1 & 0x0f, b2 & 0x7f
            if n == 126:
                n = struct.unpack('>H', self._read(2))[0]
            elif n == 127:
                n = struct.unpack('>Q', self._read(8))[0]
            if n > 1 << 20:
                raise ConnectionError('message too big')
            data = self._read(n)
            if op == 9:
                self._send(10, data)
                return None
            if op == 8:
                raise ConnectionError('closed by the relay')
            if op == 10:
                return None
            parts.append(data)
            if fin:
                out = b''.join(parts).decode('utf-8', 'replace')
                parts.clear()
                return out

    def close(self):
        # (only with the lock: never closed under a read still going on another thread. A read stuck mid-message
        # ends at the socket's timeout, and the reader closes it then)
        if not self.lock.acquire(timeout=3.0):
            return
        try:
            if self.closed:
                return
            try:
                self._send(8, b'')
            except Exception:
                pass
            self.closed = True
            try:
                self.sock.close()
            except Exception:
                pass
        finally:
            self.lock.release()


class LiveLink:
    """The connection to the relay, kept up on its own thread while `on`. feed(frame) from the overlay's loop.
    ticket: a function -> the server's ticket for the relay ({ticket, name, ...}, api.live_ticket()), or None when not
    signed in; called on this thread before each connection (the relay checks names with it).
    watch: False for a driver with ghost cars off: their car is still sent (everyone with ghost cars on sees every
    driver on the stage), but the relay sends them nobody else's (hello's 'watch'), and others() stays empty."""

    def __init__(self, url, name, car='', ticket=None, watch=True):
        self.url, self.name, self.car = url, name or _('Driver'), car
        self.watch = bool(watch)
        self.ticket_fn = ticket
        self._ticket = None
        self.on = True
        self.state = 'connecting'     # connecting | live | offline | signin
        self.drivers = {}             # id -> LiveDriver (kept through a lost connection, until STALE_S / STAND_KEEP_S)
        self.my_id = None
        self._out = queue.Queue(maxsize=200)
        self._batch, self._last_sample, self._last_send = [], -1, 0.0
        self._track, self._run, self._was_on_stage = None, None, False
        self._last_clock, self._clock_wall, self._roll, self._wait_id = -1, 0.0, None, None   # (feed: the clock
        # last seen moving and when; the car moving on with the clock stopped; the standing run at the start line)
        self.spectating = False       # WATCH: your car only waits at the start, never shown standing there
        self._joined = None           # the stage the relay was told you are on (name, where it starts, room)
        self.room = None              # a room of its own on the stage (a live rally's session, liveui.py): only its drivers
        self._at, self._at_track = None, None
        self.root = None              # your car's root from its car point (the overlay sets it, from the tyres)
        self._lock = threading.Lock()
        self._ws = None
        threading.Thread(target=self._run_loop, daemon=True).start()

    # ---- your car
    def set_livery(self, name, livery_id=None):
        """Your car's livery as the game has it on (the mod's ingame-livery.txt), told to the relay when it changes."""
        if (name, livery_id) == (getattr(self, 'livery', None), getattr(self, 'livery_id', None)):
            return
        self.livery, self.livery_id = name, livery_id
        self._put(self._hello())

    def set_follow(self, did):
        """WATCH: the driver followed (their relay id, or None): the relay sends all of theirs, however far they are
        from your own car at the start line (else one message in ten: a car that stuttered, a gauge moving once a
        second, 22 Nov 2026)."""
        did = int(did) if did else None
        if did == getattr(self, 'follow', None):
            return
        self.follow = did
        self._put({'t': 'follow', 'id': did or 0})

    want = frozenset()                # WATCH: the Steam ids asked for from any room (set_want)

    def set_want(self, sids):
        """WATCH: the event's drivers (Steam ids, its live list as the server has it): the relay sends every message of
        theirs WHATEVER room they are in (a relay from 30 Nov 2026; an older one ignores it). A driver's app can be in
        another room than the watcher's: its room tag 'free' or none (eventroom.of can't tell it is the daily), or its
        start line further than the relay's ANCHOR_M: TV showed nobody all morning while 3 drove the daily, the probe
        found them in 'free' and in the untagged room (the user, 30 Nov 2026: "see everyone doing the events,
        regardless where they are on the track or where i am")."""
        self.want = frozenset(str(s) for s in (sids or ()) if s)
        self._sync_want()

    _want_sent = None                 # the want this connection has told the relay (None: nothing yet on it)

    def _sync_want(self):
        """The want told the relay once per connection and change, whenever the link is live: asked while it was still
        connecting (a new link: TV's move to the other daily makes one) the word was dropped and never said again, as
        it was the same since (30 Nov 2026: the relay had nobody watching by id while TV waited for 2 drivers 5 min)."""
        if self.state != 'live' or self.want == self._want_sent:
            return
        if self.want or self._want_sent:
            self._put({'t': 'want', 'sids': sorted(self.want)[:128]})
        self._want_sent = self.want

    def feed(self, f):
        """Every frame the overlay reads. Samples while your stage clock runs; batches out every SEND_S. A new run
        (its own id) when the clock starts again or the stage changes."""
        now = time.monotonic()
        track = f.track if f is not None and f.track else None
        if (track, self.room) != self._here:             # (others(): the last stage's cars are not kept)
            self._here, self._here_at = (track, self.room), now
        # where your stage starts, as far as known (the relay tells two stages of the same name apart by it): your
        # car waiting to start (the clock at 0), then where the clock started; unknown when joined mid-run
        if track != self._at_track:
            self._at_track, self._at = track, None
        if track and f.clock_ms == 0 and self._at is None:
            self._at = [round(f.x), round(f.z)]
        new_run = track and f.clock_ms > 0 and (f.track != self._track or self._run is None or
                                                 f.clock_ms < self._last_clock - 500)
        if new_run and f.clock_ms < 2000:                # (seen from its start: that is the start line)
            start = [round(f.x), round(f.z)]
            if self._at is None or math.dist(start, self._at) > 50:
                self._at = start
        room = self.room
        if str(room or '').startswith('school:'):
            # (SAPPORO TEINE RALLY SCHOOL: no start line in its free drive, drivers come in at its entrance or its snow
            # plaza, 2.2 km apart, and drive anywhere: none said, so the relay keeps everyone of its room together,
            # school.py)
            self._at = None
        # WATCH (a spectator, never driving): no start line said. The relay keeps a room per stage name AND start line
        # (two drivers whose starts are 1.5 km apart are on two stages): a watcher first on an empty stage, its car's
        # first place on the stage loaded straight (no Service Park, 29 Nov 2026) taken as the start, put the drivers
        # coming after in another room: TV showed nobody while they drove (the user, 30 Nov 2026: "people are literally
        # on stage and tv mode isnt showing anyone"). Without one the relay puts it in the room of that name there is,
        # and the drivers coming in its (the room's tag, the daily's, already tells the stage apart).
        at = None if self.spectating else self._at
        joined = (track, tuple(at) if at else None, room)
        if joined != self._joined and self.state == 'live':
            self._put(dict({'t': 'track', 'track': track, 'at': at}, **({'room': room} if room else {}))
                      if track else {'t': 'leave'})
            self._joined = joined
        if f is not None and f.car and f.car != self.car:
            self.car = f.car
            self._put(self._hello())
        if not track:
            self._was_on_stage, self._batch, self._wait_id = False, [], None
            return
        if self.spectating and str(room or '').startswith('school:'):
            # (WATCH SCHOOL: the stage clock runs in its free drive, so the watcher's own parked car went out as a
            # driver's, seen by everyone there; and the relay, told where it stood, sent the watcher one message in ten
            # of every car further than 600 m from it: FREE CAM saw them jump)
            self._was_on_stage, self._batch = False, []
            return
        if f.clock_ms <= 0:
            # at the start line, the clock not running yet: your car shown standing there (STAND_S), never while you
            # only WATCH (your car then waits at the start for good)
            self._was_on_stage, self._batch = False, []
            if not getattr(self, 'spectating', False):
                if self._wait_id is None:
                    self._wait_id = int(time.time() * 1000)
                    self._pre = None
                if (getattr(f, 'speed', 0) or 0) >= PRE_MOVE_KMH:
                    self._pre_move(f, now, -self._wait_id)
                else:
                    self._stand(f, now, -self._wait_id)
            return
        self._wait_id = None
        self._was_on_stage = True
        if new_run:
            self._coasted, self._still_at = False, None
            self._track, self._run, self._last_sample, self._batch = f.track, int(time.time() * 1000), -1, []
            self._last_clock, self._clock_wall, self._roll = -1, now, None
        run_id = self._run
        if f.clock_ms > self._last_clock:                # the stage clock running
            self._last_clock, self._clock_wall, self._roll = f.clock_ms, now, None
            self._coasted, self._still_at = False, None
            if f.clock_ms >= self._last_sample + SAMPLE_MS:
                self._last_sample, self._sample_wall = f.clock_ms, now
                self._batch.append([f.clock_ms, round(f.x, 2), round(f.y, 2), round(f.z, 2), round(f.heading, 4),
                                    round(f.pitch, 4), round(f.roll, 4), _acc_of(f)])
        elif now - self._clock_wall >= FROZEN_S:
            # The clock stopped (the finish, or the game paused). Still moving: the run goes on, on a clock that keeps
            # counting from the last sample (the car rolling on past the finish line, seen by the others; the user,
            # 24 Nov 2026: "see the car ghosts even before they start and after the finish"). Stopped: standing.
            if self._roll is None or now - self._roll[1] >= ROLL_LOOK_S:
                moved = self._roll is not None and math.dist(self._roll[0], (f.x, f.y, f.z)) > ROLL_M
                self._roll = ((f.x, f.y, f.z), now, moved)
            if self._roll[2]:
                self._coasted, self._still_at = True, None   # (moving with the clock stopped: past the finish line)
                virt = self._last_sample + (now - getattr(self, '_sample_wall', now)) * 1000.0
                if virt >= self._last_sample + SAMPLE_MS and virt < 3 * 3600 * 1000:
                    self._last_sample, self._sample_wall = int(virt), now
                    self._batch.append([self._last_sample, round(f.x, 2), round(f.y, 2), round(f.z, 2),
                                        round(f.heading, 4), round(f.pitch, 4), round(f.roll, 4), _acc_of(f)])
            else:
                if self._still_at is None:
                    self._still_at = now
                over = self._run_over(now)
                if now - self._clock_wall >= STAND_MAX_S or \
                        (over and now - self._still_at >= FIN_STAND_S and not str(room or '').startswith('cp:')):
                    self._batch = []                 # (a COPILOT crew's: its co-driver sits in this car)
                    return
                self._batch = []
                self._stand(f, now, -int(run_id or 1), over)
                return
        every = CREW_SEND_S if str(room or '').startswith('cp:') else SEND_S   # (a COPILOT crew's: sooner)
        if self._batch and now - self._last_send >= every:
            self._last_send = now
            m = {'t': 's', 'track': f.track, 'at': self._at, 'run': int(run_id or 0), 's': [x[:7] for x in self._batch]}
            # (the g-forces at each sample, beside them: a motion rig's seat moves with the car watched, motion.py.
            # Their own list, not in the samples: an app or relay from before takes samples of 7 numbers only)
            gs = [x[7] for x in self._batch]
            if all(gs):
                m['g'] = gs
            if room:
                m['room'] = room
            if self.root:
                m['root'] = [round(self.root[0], 3), round(self.root[1], 3)]   # (where your car's model sits)
            # your dash now (WATCH's broadcast shows the followed car's: speed, gear, revs, pedals): [clockMs, km/h,
            # gear (0 R, 1 N, 2 first...), rpm, throttle, brake, steering]
            g = lambda k: getattr(f, k, 0) or 0
            # (past the finish the samples' clock is made up, the car rolling on: the dash then carries the stage
            # clock as it stopped, so those watching hold the time there: LiveDriver.add_dash, 26 Nov 2026)
            dclock = self._last_clock if self._roll is not None and self._last_clock > 0 else self._batch[-1][0]
            m['d'] = [dclock, round(float(g('speed')), 1), int(g('gear')), int(g('rpm')),
                      round(float(g('gas')), 2), round(float(g('brake')), 2), round(float(g('steer')), 2)]
            self._put(m)
            self._tee(m)
            self._batch = []

    results_at = None                 # when the game's results screen last came up (unix s: ghostui, from the mod), or None
    _coasted, _still_at = False, None  # the car moved with the stage clock stopped (the finish), and stopped since when

    def _run_over(self, now):
        """Your car standing with the clock stopped: is the run over (not the game paused, or a car stopped on the
        stage)? The results screen has come up since the clock stopped, or it rolled past the finish and has stopped
        PARK_S."""
        r = self.results_at
        if isinstance(r, (int, float)) and not isinstance(r, bool) and r >= time.time() - (now - self._clock_wall) - 1.0:
            return True
        return self._coasted and self._still_at is not None and now - self._still_at >= PARK_S

    def _pre_move(self, f, now, run_id):
        """Your car driving before the start (from the Service Park to the start line; the user, 26 Nov 2026: "between
        the service park and start very very laggy"): its samples as on a run (every SAMPLE_MS, in batches every
        SEND_S), on a clock of its own counting from when it first moved, still on the standing run (run_id below 0:
        not started). An older app takes each batch's last pose as a standing car's (10 a second, not 2); a newer one
        plays them back as a run (LiveDriver: pre). The dash carries the same clock (no finish to see in it)."""
        pre = getattr(self, '_pre', None)
        if pre is None:
            pre = self._pre = {'t0': now, 'last': -SAMPLE_MS, 'batch': [], 'sent': 0.0}
        clock = int((now - pre['t0']) * 1000) + 1
        if clock >= pre['last'] + SAMPLE_MS:
            pre['last'] = clock
            pre['batch'].append([clock, round(f.x, 2), round(f.y, 2), round(f.z, 2), round(f.heading, 4),
                                 round(f.pitch, 4), round(f.roll, 4)])
        every = CREW_SEND_S if str(self.room or '').startswith('cp:') else SEND_S
        if pre['batch'] and now - pre['sent'] >= every:
            pre['sent'] = self._stand_sent = now
            m = {'t': 's', 'track': f.track, 'at': self._at, 'run': int(run_id), 's': pre['batch']}
            if self.room:
                m['room'] = self.room
            if self.root:
                m['root'] = [round(self.root[0], 3), round(self.root[1], 3)]
            g = lambda k: getattr(f, k, 0) or 0
            m['d'] = [pre['batch'][-1][0], round(float(g('speed')), 1), int(g('gear')), int(g('rpm')),
                      round(float(g('gas')), 2), round(float(g('brake')), 2), round(float(g('steer')), 2)]
            self._put(m)
            self._tee(m)
            pre['batch'] = []

    def _stand(self, f, now, run_id, over=False):
        """Your car standing on the stage (at the start line before the clock runs, stopped after the finish or while
        the game is paused): its pose every STAND_S, on a run of its own whose id is below 0 (the relay passes any
        run id on as it is; the others' apps tell a standing car by it: LiveDriver.standing). over: the run is over
        (PARK_S), said with a dash of its stopped clock."""
        if now - getattr(self, '_stand_sent', 0.0) < STAND_S:
            return
        self._stand_sent = now
        m = {'t': 's', 'track': f.track, 'at': self._at, 'run': int(run_id),
             's': [[0, round(f.x, 2), round(f.y, 2), round(f.z, 2), round(f.heading, 4), round(f.pitch, 4),
                    round(f.roll, 4)]]}
        if over:
            m['d'] = [int(self._last_clock), 0.0, 1, 0, 0.0, 0.0, 0.0]
        if self.room:
            m['room'] = self.room
        if self.root:
            m['root'] = [round(self.root[0], 3), round(self.root[1], 3)]
        self._put(m)
        self._tee(m)

    # ---- COPILOT (copilot.py, copilotlink.py): your samples to your crew's co-driver straight, and the crew's voice
    tee = None                        # a function taking each sample message you send (the direct link), or None
    on_crew = None                    # a function (Steam id, payload) for a crew message the relay passes on ('x')
    direct_sid, direct_seen = None, -1e9   # the driver whose samples come straight (the direct link) and when last

    def _tee(self, m):
        fn = self.tee
        if fn is not None:
            try:
                fn(m)
            except Exception:
                pass

    crew_room = None                  # your crew's room on the relay (copilot.py), joined whatever stage you are on, or None

    def set_crew(self, room):
        """Your crew's room ('cp:<n>', or None: out of it): the relay passes the crew's messages to the others in it,
        in the game's menus too (a relay from 26 Nov 2026; an older one only on the same stage, by the stage's room)."""
        if room == self.crew_room:
            return
        self.crew_room = room
        self._put({'t': 'crew', 'room': room or ''})

    def send_crew(self, b):
        """A crew message through the relay to the others in your COPILOT room (its voice when the apps can't reach
        each other directly): False when the relay isn't there."""
        if self.state != 'live' or not (self.room or self.crew_room):
            return False
        self._put({'t': 'x', 'b': b})
        return True

    def take_direct(self, m, now=None):
        """A sample message that came straight from your crew's driver (copilotlink.py): as the relay's, under the
        relay's id for them when known (one car, not two), and the relay's copy of them left aside meanwhile."""
        now = time.monotonic() if now is None else now
        sid = str(m.get('sid') or '')
        if not sid:
            return
        with self._lock:
            known = next((k for k, d in self.drivers.items() if str(getattr(d, 'sid', '') or '') == sid and k != -1), None)
        self.direct_sid, self.direct_seen = sid, now
        self._got(dict(m, t='s', id=known if known is not None else -1), direct=True)

    def _put(self, m):
        if self.state != 'live':
            return
        try:
            self._out.put_nowait(json.dumps(m, separators=(',', ':')))
        except queue.Full:
            pass

    # ---- the others
    _here, _here_at = None, -1e9      # where you are (the stage, its room) and since when

    def _keep_s(self, d):
        """How long a driver is kept with nothing heard: a car standing where you are STAND_KEEP_S (those past the 12
        nearest dropped out of the list and came back every 5 s, in a ranked rally of 58), else STALE_S. (Not the crew's
        driver heard straight, -1: the direct link lost, they go on under the relay's id, and their co-driver with them.)"""
        stands = getattr(d, 'standing', False) and not getattr(d, 'pre', False) and d.seen >= self._here_at and d.id != -1
        return STAND_KEEP_S if stands else STALE_S

    def others(self, now=None):
        """The drivers heard from lately (on your stage: the relay only sends those)."""
        if not self.watch:
            return []
        now = time.monotonic() if now is None else now
        with self._lock:
            # (WATCH plays them back WATCH_DELAY_MS late: kept that much longer after their last word, or the end of
            # their run, the finish, was never shown: gone from the relay as they crossed the line)
            gone = [k for k, d in self.drivers.items()
                    if now - max(d.seen, getattr(d, 'bye_at', 0.0) or 0.0) > self._keep_s(d) + getattr(d, 'floor_ms', 0) / 1000.0
                    or (getattr(d, 'bye_at', None) and now - d.bye_at > getattr(d, 'floor_ms', 0) / 1000.0 + 0.5)]
            for k in gone:
                del self.drivers[k]
            return list(self.drivers.values())

    def _hello(self):
        m = {'t': 'hello', 'v': 1, 'name': self.name, 'car': self.car}
        if getattr(self, 'livery', None):           # (your car's livery, its catalogue id if from there: watchers see it)
            m['livery'] = self.livery
            if getattr(self, 'livery_id', None):
                m['liveryId'] = int(self.livery_id)
        if not self.watch:
            m['watch'] = False                       # (sending only: the relay sends us nobody's samples)
        if self._ticket:
            m['ticket'] = self._ticket['ticket']
        return m

    _needs_ticket = False             # the relay refused us without one (a driver's own relay may take anyone)

    def _get_ticket(self):
        """The server's ticket, kept until half an hour before it runs out, and while the server gives no new one (its
        database overloaded) for as long as it holds. -> False when we are not signed in; raises when the server could
        not be asked and the relay wants one."""
        if self.ticket_fn is None:
            return True
        left = self._ticket.get('expires', 0) / 1000.0 - time.time() if self._ticket else 0
        if left > 1800:
            return True
        try:
            self._ticket = self.ticket_fn()
        except Exception as e:
            if left > 60:
                return True
            self._ticket = None
            if self._needs_ticket and getattr(e, 'code', None) != 401:
                raise
        if self._ticket:
            self.name = self._ticket.get('name') or self.name
            gc.told_server(self._ticket.get('server'))
        return bool(self._ticket)

    def _got(self, m, direct=False):
        now = time.monotonic()
        t = m.get('t')
        if t == 'x':                                 # (a COPILOT crew's message: copilotlink.py)
            fn = self.on_crew
            if fn is not None and isinstance(m.get('b'), str):
                try:
                    fn(str(m.get('sid') or ''), m['b'])
                except Exception:
                    pass
            return
        if t == 's' and not direct and self.direct_sid and str(m.get('sid') or '') == self.direct_sid \
                and now - self.direct_seen < DIRECT_KEEP_S:
            return                                   # (the crew's driver: their samples come straight, not twice)
        with self._lock:
            if t == 'error':
                self._ticket = None                  # (refused: a fresh ticket next time)
                self._refused = self._needs_ticket = True
            elif t == 'welcome':
                self.my_id = m.get('id')
            elif t == 's' and self.watch:            # (sending only: an older relay sends them anyway, dropped)
                did = m.get('id')
                d = self.drivers.get(did) or self._same_driver(did, m.get('sid'))
                run = m.get('run')
                # (their real name: 'name' is in plain letters from a relay of 2 Jan 2027, for the apps up to 0.3.2)
                name = m.get('fullName') if isinstance(m.get('fullName'), str) and m['fullName'].strip() else \
                    m.get('name') or _('Driver')
                if isinstance(run, int) and run < 0:
                    # standing (at the start line, or stopped after the finish / paused): a driver moving on their run
                    # keeps it (played to its end, then held there); one not driving yet gets a car standing there
                    good = [x for x in (m.get('s') or []) if isinstance(x, (list, tuple)) and len(x) == 7]
                    moving = bool(good and good[-1][0] > 0)
                    over = bool(good) and not moving and isinstance(m.get('d'), list)      # (_stand: over)
                    if d is not None and isinstance(d.run, int) and d.run > 0 and not (d.over and run != -d.run):
                        d._stands(now, over)         # (over, then standing on another run: at a start line again)
                        return
                    if d is None or d.run != run:
                        d = self.drivers[did] = LiveDriver(did, name, m.get('car') or '', run)
                        d.sid = m.get('sid') or ''
                    d._stands(now, over)
                    if moving:
                        # (moving before the start, on a clock of its own: played back as a run, its time shown 0)
                        if not d.pre:
                            d.trace = gc.GhostTrace({'samples': []})
                            d.start_wall, d.play_ms, d._play_at = None, None, None
                            d._late.clear()
                            d.pre = True
                        d.add(good, now)
                        d.add_dash(m.get('d'))
                    else:
                        d.pre = False
                        d.stand(m.get('s') or [], now)
                    r = m.get('root')
                    if isinstance(r, list) and len(r) == 2 and all(isinstance(v, (int, float)) for v in r):
                        d.root = (float(r[0]), float(r[1]))
                    lv = m.get('livery')
                    d.livery = lv if isinstance(lv, str) and 0 < len(lv) <= 80 else None
                    d.livery_id = m.get('liveryId') if isinstance(m.get('liveryId'), int) else None
                    return
                if d is not None and d.run == run:
                    d.standing = d.over = False      # (moving on in the same run: paused, then driving again)
                if d is None or d.run != m.get('run'):
                    d = self.drivers[did] = LiveDriver(did, name, m.get('car') or '', m.get('run'))
                    d.sid = m.get('sid') or ''
                lv = m.get('livery')
                d.livery = lv if isinstance(lv, str) and 0 < len(lv) <= 80 else None
                d.livery_id = m.get('liveryId') if isinstance(m.get('liveryId'), int) else None
                r = m.get('root')
                if isinstance(r, list) and len(r) == 2 and all(isinstance(v, (int, float)) for v in r):
                    d.root = (float(r[0]), float(r[1]))
                d.add(m.get('s') or [], now, m.get('g'))
                d.add_dash(m.get('d'))
            elif t == 'bye':
                d = self.drivers.get(m.get('id'))
                if d is not None and getattr(d, 'floor_ms', 0):
                    d.bye_at = now                   # (WATCH: kept until their playback has reached their last word)
                else:
                    self.drivers.pop(m.get('id'), None)

    def _same_driver(self, did, sid):
        """(under the lock) A driver known under another id: the relay was started again and counts anew, or they were
        disconnected and are back. Theirs is the same car, never a second one beside it."""
        if did == -1 or not sid:                     # (-1: the crew's driver, straight: take_direct)
            return None
        k = next((k for k, d in self.drivers.items() if k != -1 and getattr(d, 'sid', '') == sid), None)
        if k is None:
            return None
        d = self.drivers[did] = self.drivers.pop(k)
        d.id, d.bye_at = did, None
        return d

    # ---- the connection
    def _run_loop(self):
        tries = 0
        while self.on:
            up, signed_out = None, False
            try:
                self.state = 'connecting'
                self._refused = False
                signed_out = not self._get_ticket() and self._needs_ticket   # (not refused yet: it says if it wants one)
                if signed_out:
                    self._refused = True
                    raise ConnectionError('not signed in')
                ws = self._ws = WebSocket(gc.live_server(self.url))
                ws.sock.settimeout(30.0)             # (only a message's rest is waited for: ready() waits for data)
                self._joined = None                  # (told again on this connection)
                ws.send(json.dumps(self._hello()))
                if getattr(self, 'follow', None):        # (WATCH's driver, told again on a new connection)
                    ws.send(json.dumps({'t': 'follow', 'id': int(self.follow)}))
                if self.crew_room:                       # (the crew's room, joined again on a new connection)
                    ws.send(json.dumps({'t': 'crew', 'room': self.crew_room}))
                self._want_sent = None                   # (WATCH's drivers by Steam id: asked again on this one)
                # (its own queue: the last connection's writer may still wait on the old one, and took a word from it)
                out = self._out = queue.Queue(maxsize=200)
                self.state, up = 'live', time.monotonic()
                self._sync_want()
                threading.Thread(target=self._writer, args=(ws, out), daemon=True).start()
                while self.on:
                    if not ws.ready(0.25):
                        continue
                    raw = ws.recv()
                    if raw is None:                  # (a ping, answered: the lock free for the writer meanwhile)
                        continue
                    try:
                        m = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        self._got(m)
            except Exception as e:
                self.why = '%s: %s' % (type(e).__name__, str(e)[:120])      # (the diagnostics: why there is no live server)
            finally:
                self.state = 'signin' if getattr(self, '_refused', False) else 'offline'
                if self._ws is not None:
                    self._ws.close()
                    self._ws = None
            if not self.on:
                break
            if signed_out:
                time.sleep(SIGNIN_S)
                continue
            if up is not None and not self._refused and time.monotonic() - up >= GOOD_S:
                tries = 0
            time.sleep(RETRY_S[min(tries, len(RETRY_S) - 1)] * random.uniform(*JITTER))
            tries += 1

    why = None                            # why the connection last ended or was not made
    writer_beat, writer_err = 0.0, None   # (watch.log: the writer's last turn, and why it last stopped)

    def _writer(self, ws, out):
        while self.on and self._ws is ws:
            self.writer_beat = time.monotonic()
            try:
                text = out.get(timeout=1.0)
            except queue.Empty:
                continue
            try:
                ws.send(text)
            except Exception as e:
                self.writer_err = '%s: %s' % (type(e).__name__, str(e)[:80])
                ws.close()
                return
        if self.on:
            self.writer_err = 'not this connection any more'

    def close(self):
        self.on = False
        if self._ws is not None:
            self._ws.close()
