"""How far a long set-up of the game is, in %, for the windows up while the game is closed for it (restartwin.py,
installprogress.py) and DOWNLOADS: remixed and licence stages put in, the one stage list of every set made (stagelist.py),
ACR Remixer's menu tables. The user, 24 Dec 2026: "it should show progress (in %) instead of just moving bar and time
elapsed. E.g. for community showcase I spent 10 minutes ... with no indication how long left".

A job is a list of steps, each as long as it took on this PC the last time (TOOK, before that a guess). A step that can say
how far it is does (at); one that can't (another program at work, the game starting) goes by the clock, slower and slower
towards its end: it never says done before it is. The whole never goes back.
"""
import json
import math
import os
import subprocess
import threading
import time

from . import settings

TOOK = 'setup-times.json'
# (seconds, before this PC's own are known)
GUESS = {'close': 15, 'setup': 8, 'start': 25, 'back': 45, 'install': 60, 'copy': 30, 'list': 90, 'tables': 40, 'cars': 40, 'calendars': 30, 'tool': 30,
         'gamesave': 3}                              # (the game's save written after a stage: app._save_steps)
_lock = threading.RLock()
_jobs = []                                           # the ones going on, the last started last
_took = None


def _times():
    global _took
    if _took is None:
        try:
            with open(os.path.join(settings.DIR, TOOK), encoding='utf-8') as f:
                got = json.load(f)
            _took = {k: float(v) for k, v in got.items() if k in GUESS and 0 < float(v) < 7200}
        except (OSError, ValueError, TypeError, AttributeError):
            _took = {}
    return _took


def usual(key):
    """How long a step takes on this PC (s): as the last time."""
    with _lock:
        return max(1.0, _times().get(key) or GUESS.get(key, 30))


def took(key, seconds):
    """A step done, and how long it took: the next one's guess."""
    if key not in GUESS or not 0.5 <= seconds < 7200:
        return
    with _lock:
        t = _times()
        t[key] = round(seconds, 1)
        path = os.path.join(settings.DIR, TOOK)
        try:
            with open(path + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(t, f)
            os.replace(path + '.tmp', path)
        except OSError:
            pass


def by_clock(seconds, of):
    """0..1 for a step that can't say how far it is, `seconds` into one that takes `of`: even up to 80%, then ever slower."""
    x = max(0.0, seconds) / max(1.0, of)
    # (it was at 99% by one and a half times as long as usual and stood there, for minutes on a slow PC, 30 Dec 2026)
    return x if x <= 0.8 else 1 - 0.2 * math.sqrt(0.8 / x)


def late(seconds, of):
    """`seconds` into a step that takes `of` as a rule: much longer than that, so it is said (the percent hardly moves)."""
    return seconds >= max(1.5 * of, of + 20)


def still(seconds):
    """The words for it: '3:20 on this step, still working'."""
    from .i18n import _
    return _('still working, %s on this step') % ('%d:%02d' % divmod(int(seconds), 60))


STILL_S = 45                                         # a bar that hasn't moved for this long says it is still working


class Stood:
    """How long each bar has stood where it is, for the ones another program moves (a stage being built says nothing for minutes, and
    the page looked stuck): `on(key, where)` -> the words to put after it, or ''."""

    def __init__(self, now=time.monotonic):
        self.now, self.at = now, {}

    def on(self, key, where):
        now = self.now()
        was = self.at.get(key)
        if was is None or was[0] != where:
            self.at[key] = was = (where, now)
        return still(now - was[1]) if now - was[1] >= STILL_S else ''

    def over(self, key):
        self.at.pop(key, None)


QUIET_S = 3600                                       # a program without a sign of life for this long has hung


class Quiet:
    """Whether a program has hung: no sign of life (`sign`, e.g. how long its log is, unchanged) for QUIET_S. Counted a second or two at a
    time: a PC that slept meanwhile isn't a program that hung."""

    def __init__(self, limit=None, now=time.monotonic):
        self.limit, self.now, self.last, self.sign, self.silent = limit or QUIET_S, now, now(), None, 0.0

    def hung(self, sign=None):
        now = self.now()
        passed, self.last = min(now - self.last, 2.0), now
        self.silent = self.silent + passed if sign == self.sign else 0.0
        self.sign = sign
        return self.silent > self.limit


def end(p):
    """A program stopped with the ones it started."""
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=0x08000000)
    if p.poll() is None:
        p.kill()


class Job:
    """steps: their keys (GUESS), in order. Used as a context (`with setupprogress.job(...) as j`): over when it is left."""

    def __init__(self, steps, now=time.monotonic):
        self.keys, self.now = list(steps), now
        self.est = [usual(k) for k in self.keys]
        self.i, self.since, self.f, self.top = 0, now(), None, 0.0

    def step(self, i):
        """Step i under way (the ones before it done)."""
        with _lock:
            if not self.i < i < len(self.keys):
                return
            if i == self.i + 1:
                took(self.keys[self.i], self.now() - self.since)
            self.i, self.since, self.f = i, self.now(), None

    def tell(self, key, f=None):
        """The step `key` (this one, or the next of that name) is under way, f (0..1) of it done (None: by the clock)."""
        with _lock:
            i = next((n for n in range(self.i, len(self.keys)) if self.keys[n] == key), None)
            if i is None:
                return
            self.step(i)
            if f is not None:
                self.f = min(1.0, max(0.0, float(f)))

    def share(self, f, n):
        """The first n steps together f done (0..1): stages copied one after another."""
        with _lock:
            at = min(n, int(f * n + 1e-6))
            self.step(at)
            if at < n:
                self.f = f * n - at

    def fraction(self):
        with _lock:
            if not self.keys:
                return 0.0
            f = self.f if self.f is not None else by_clock(self.now() - self.since, self.est[self.i])
            self.top = max(self.top, (sum(self.est[:self.i]) + self.est[self.i] * f) / sum(self.est))
            return min(0.99, self.top)

    def left(self):
        """Seconds still to go, about."""
        with _lock:
            if not self.keys:
                return 0.0
            t, est = self.now() - self.since, self.est[self.i]
            if self.f is not None and self.f >= 0.1 and t > 3:      # (as fast as it goes now, not as the last time)
                here = t * (1 - self.f) / self.f
            else:
                here = est * (1 - (self.f if self.f is not None else by_clock(t, est)))
            return here + sum(self.est[self.i + 1:])

    def late(self):
        """Seconds this step has gone on for when it can't say how far it is and takes much longer than usual here, else None."""
        with _lock:
            if not self.keys or self not in _jobs or self.f is not None:
                return None
            t = self.now() - self.since
            return t if late(t, self.est[self.i]) else None

    def begin(self):
        """Going on from now (current())."""
        with _lock:
            if self not in _jobs:
                _jobs.append(self)
        return self

    __enter__ = begin

    def __exit__(self, kind, _e, _tb):
        with _lock:
            if self in _jobs:
                _jobs.remove(self)
            if kind is None and self.keys:
                took(self.keys[self.i], self.now() - self.since)


def job(steps, **k):
    return Job(steps, **k)


def current():
    """The job going on (the last one started), or None."""
    with _lock:
        return _jobs[-1] if _jobs else None


class Phases:
    """A job's own count of its work in phases, each a share of the whole: phase(upto, n) then done() n times. tell(0..1)."""

    def __init__(self, tell):
        self.tell, self.lo, self.hi, self.n, self.k, self.lock = tell, 0.0, 0.0, 1, 0, threading.Lock()

    def phase(self, upto, n):
        with self.lock:
            self.lo, self.hi, self.n, self.k = self.hi, upto, max(1, n), 0

    def done(self):
        with self.lock:
            self.k += 1
            f = self.lo + (self.hi - self.lo) * min(1.0, self.k / self.n)
        if self.tell:
            self.tell(f)
