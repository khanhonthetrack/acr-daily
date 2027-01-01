"""A replay played back in the game (replays.py has what a replay is). The game is taken to the replay's stage as WATCH
takes it (ig_watch.start: the in-game DRIVE, the player's car left at the start line), and the replay's car is a
WATCH driver of its own: a real car moved by the mod along the replay's poses, the TV director's cameras, its dash, its
engine heard (ghostui / main.lua, as a live driver). Nobody from the relay meanwhile: only the replay's car.

Its clock is the viewer's: PLAY / PAUSE, 0.5x to 8x (the mod told the speed: the "wrate" line), back / on 10 s, to the
start; the broadcast's time shows the replay's own clock and the gap to the day's #1 where known."""
import collections
import re
import time

from . import livelink, replays

RATES = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
ARM_S = 2.0                      # the viewer's car this long at the start line: the replay plays
REPLAY_ID = 9001                 # its car's id for the mod ('L9001')
JUMP_MS = 10000


class ReplayDriver(livelink.LiveDriver):
    """A replay as WATCH's driver: every pose there from the start, its clock the viewer's (rate, pause, seek)."""

    def __init__(self, doc):
        h = doc['head']
        super().__init__(REPLAY_ID, (h.get('driver') or {}).get('name') or 'Replay', h.get('car') or '', 1)
        rows = doc['rows']
        for r in rows:
            self.trace.s.append((r[0], r[1] / 100.0, r[2] / 100.0, r[3] / 100.0, r[4] / 10000.0, r[5] / 10000.0,
                                 r[6] / 10000.0))
            self.trace.ms.append(r[0])
        self.dash = collections.deque(((r[0], r[7] / 10.0, r[8], r[9], r[10] / 1000.0, r[11] / 1000.0, r[12] / 1000.0)
                                       for r in rows), maxlen=len(rows) + 1)
        # the car's drawn damage as it came (doc 'looks': [clock ms, look]): the mod puts it on the replay's car
        self.looks = sorted(([int(x[0]), str(x[1])] for x in (doc.get('looks') or [])
                             if isinstance(x, (list, tuple)) and len(x) == 2), key=lambda x: x[0])
        self.rpm_top = max([r[9] for r in rows] + [6000])
        self.doc = doc
        self.sid = (h.get('driver') or {}).get('steamId')
        self.first, self.last = rows[0][0], rows[-1][0]
        self.fin_ms = h.get('finMs')
        self.start_wall = time.monotonic()
        self.rate, self.paused = 1.0, True       # (paused at its start until the car is in view: start())
        self._at_ms, self._at_wall = float(self.first), time.monotonic()
        self.track = h.get('track') or ''
        # (the livery it was driven in, painted on as WATCH does a driver's: ghostui, liveries_ui.ready. An older replay has none)
        lv, lid = h.get('livery'), h.get('liveryId')
        self.livery = lv if isinstance(lv, str) and 0 < len(lv) <= 80 else None
        self.livery_id = lid if isinstance(lid, int) and not isinstance(lid, bool) else None
        self.waiting, self._there_at = True, None   # (until the viewer's car is at the stage's start line: arm())

    def arm(self, f, now=None):
        """Every frame while it is watched: the game on its stage, the viewer's car at the start line (the clock at 0)
        for ARM_S -> played from its start. (Started as the game set the stage up, it was half a minute in by the time
        the camera got there: the in-game test, 26 Nov 2026.)"""
        if not self.waiting:
            return
        now = time.monotonic() if now is None else now
        from .names import same_track
        there = (f is not None and getattr(f, 'track', None) and same_track(f.track, {'track': self.track})
                 and getattr(f, 'clock_ms', None) is not None and f.clock_ms >= 0)
        if not there:
            self._there_at = None
            return
        if self._there_at is None:
            self._there_at = now
        elif now - self._there_at >= ARM_S:
            self.waiting = False
            self.seek(self.first)
            self.play(True)

    # ---- the viewer's clock
    def clock(self, now=None):
        now = time.monotonic() if now is None else now
        if self.paused:
            return self._at_ms
        c = self._at_ms + (now - self._at_wall) * 1000.0 * self.rate
        if c >= self.last:                       # (its end: held there)
            self._at_ms, self._at_wall, self.paused = float(self.last), now, True
            return self._at_ms
        return c

    def _anchor(self, now=None):
        now = time.monotonic() if now is None else now
        self._at_ms, self._at_wall = self.clock(now), now

    def play(self, on=None):
        self._anchor()
        if self.paused and self._at_ms >= self.last:
            self._at_ms = float(self.first)
        self.paused = (not self.paused) if on is None else not on

    def speed(self, d):
        """d +1 / -1: the next speed up / down."""
        self._anchor()
        i = min(range(len(RATES)), key=lambda k: abs(RATES[k] - self.rate))
        self.rate = RATES[max(0, min(len(RATES) - 1, i + d))]

    def seek(self, ms):
        self._at_ms, self._at_wall = float(max(self.first, min(self.last, ms))), time.monotonic()

    def jump(self, d):
        self.seek(self.clock() + d * JUMP_MS)

    def look_now(self, now=None):
        """The car's damage as drawn at the replay's clock now: the last look at or before it ('' as new before the
        first), or None for a replay recorded without them (the mod then leaves the car as it is)."""
        if not self.looks:
            return None
        c = self.clock(now)
        out = ''
        for ms, look in self.looks:
            if ms > c:
                break
            out = look
        return out

    def rate_now(self):
        return 0.0 if self.paused else self.rate

    # ---- as a LiveDriver to WATCH and the ghost cars
    def play_clock(self, now):
        self.seen = now
        return self.clock(now)

    def clock_now(self, now):
        return self.clock(now)

    def motion(self, now):
        """(pose, its rate per second of the viewer's time): the replay's own rate times its speed, and none while it
        stands (paused, or held at its end: the finish line). Sent with the replay's own rate when it had stopped, the
        mod carried the car on past the line between two updates and back each time, a stutter at the finish (the user,
        26 Nov 2026: "when the car crosses the finish line, it should STOP")."""
        m = super().motion(now)
        if m is None:
            return None
        pose, rate = m
        k = self.rate_now()
        return pose, tuple(x * k for x in rate)

    def delay_ms(self):
        return 0


def start(ig, name):
    """REPLAY's WATCH: the replay `name` (a file in the store) on its stage in the game."""
    a = ig.app
    from .i18n import _
    p = replays.path_of(name)
    if not p:
        ig.say(_('REPLAY'), [_('That replay is no longer on this PC.')])
        return
    try:
        doc = replays.read(p)
    except (OSError, ValueError) as e:
        ig.say(_('REPLAY'), [str(e)])
        return
    h = doc['head']
    stage_id, car_id = h.get('stageId'), h.get('carId')
    if not stage_id or not car_id:
        stage_id, car_id = lookup_ids(a, h, stage_id, car_id)
    if not stage_id or not car_id:
        ig.say(_('REPLAY'), [_("This replay's stage or car isn't known to ACR DAILY: it can't be set up in the game."),
                             _('Its page on the website plays it on the map: SHARE, then OPEN.')])
        return
    from . import gear, ig_watch, ingamedrive, saveslot
    car_id = gear.game_car(car_id) or car_id         # (kept by its files' name until 0.3.2: LanciaDeltaS4Evo2GroupS)
    mod = is_mod(car_id)
    if mod and not has_car(a, car_id):
        ig.say(_('REPLAY'), [_("This replay needs %s, a mod that isn't in your game. Look for it in DOWNLOADS.") % (h.get('car') or car_id)])
        return
    ch = {'id': 'replay:%s' % name, 'track': h.get('track'), 'stageId': stage_id, 'car': h.get('car'), 'carId': car_id,
          'carAliases': [], 'route': None, 'penaltyMs': 0, 'mode': 'weekend', 'weatherGame': h.get('weather') or 'WT_CLEAR',
          'startSeconds': h.get('startSeconds') or 12 * 3600, 'weekend': None}
    route = route_of(a, h.get('track'), stage_id)
    judge = None
    if route:
        ch['route'] = route
        try:
            from .judge import Judge
            judge = Judge(ch)
        except Exception:
            judge = None
    held = {'ch': ch, 'judge': judge, 'live': [], 'board': None, 'name': h.get('title') or _('REPLAY'),
            'eventId': None, 'kind': 'replay', 'cars': [{'id': car_id, 'name': h.get('car')}]}
    try:
        setup = ig_watch.watch_setup(ch, car_id, None)
    except (saveslot.SaveError, KeyError, ValueError):
        ig.say(_('REPLAY'), [_("This replay's stage can't be set up in the game.")])
        return
    driver = ReplayDriver(doc)

    def begin():
        a.watch.start('event', 1, event=held)
        a.watch.replay = driver
        a.watch.target = driver.id               # (played once the viewer is at the start line: ReplayDriver.arm)
    from .names import same_car, same_track
    f = getattr(a, 'last_frame', None)
    # (a mod's car is drawn as the viewer's own, ghostcars.car_class: they have to sit in one)
    if f is not None and getattr(f, 'track', None) and same_track(f.track, {'track': h.get('track')}) and \
            (not mod or same_car(getattr(f, 'car', None), {'car': h.get('car')})):
        begin()                                  # (on its stage already, a run just driven: watched from here)
        a.watch.own_car = getattr(f, 'car', None)   # (the car sat in, not an earlier WATCH's: only its own model is painted)
        ig.note(_('Replay on: it plays from its start.'))
        return
    ig_watch._when_ready(ig, lambda: ig_watch._go(ig, setup, ch, begin))


def route_of(a, track, stage_id=None):
    """The stage's road: by its name, else by the game's stage id (a replay's name is the game's, in the player's
    language: 'Grèce Elatia inversé' has no road of that name)."""
    from urllib.parse import quote
    try:
        q = '/api/route?track=' + quote(track or '') + ('&stageId=' + quote(stage_id) if stage_id else '')
        r = a.api._req('GET', q, timeout=8)
        return r.get('route') if isinstance(r, dict) else None
    except Exception:
        return None


def is_mod(car_id):
    from . import gear
    return gear.game_car(car_id) is None


def _game(a):
    from . import community
    return getattr(a, '_community_game', None) or community._game()


def has_car(a, car_id):
    """Whether a mod's car is in this PC's game (not known without the game's folder: yes)."""
    from . import community
    game = _game(a)
    return not game or community.pack_of(game, car_id=car_id) is not None


def mod_car(a, name):
    """A mod's car's id by its name in the telemetry: from the site (its pool's, the waiting ones too), else from the mods in
    this game, whose files say it ('Toyota GR Yaris Rally1 2026' is ToyotaGRYarisRally1). None: neither knows it."""
    from . import community
    from .names import same_car
    try:
        known = a.api._req('GET', '/api/mod-cars', timeout=8) or []
    except Exception:                                    # (no connection, or a server without it)
        known = []
    for c in known:
        if c.get('id') and same_car(name, {'car': c.get('telemetry'), 'carId': c['id'], 'carAliases': [c.get('name')]}):
            return c['id']
    ids = [i for i in community.mod_cars(_game(a)) if is_mod(i) and spelled(name, i)]
    return max(ids, key=len) if ids else None


def spelled(name, ident):
    """Whether a car's name in the telemetry has all the words of a mod's id, in their order: 'Ford Focus RS WRC 06' is
    FordFocusWRC06 (seen in the game, 31 Dec 2026). One word alone ('Wheel') says too little."""
    from .names import norm
    words, said, at = re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', str(ident)), norm(name), 0
    for w in words:
        i = said.find(norm(w), at)
        if i < 0 or not at and i:                        # (it starts with the maker)
            return False
        at = i + len(norm(w))
    return len(words) >= 2 and at >= 6


def lookup_ids(a, h, stage_id=None, car_id=None):
    """The ids a replay hasn't got (a practice run; one made before they were kept): from the server's stages and cars, a mod's car
    from mod_car."""
    try:
        from .names import same_car, same_track
        for r in (a.api._req('GET', '/api/routes', timeout=8) or []) if not stage_id else ():
            if isinstance(r, dict) and same_track(h.get('track') or '', {'track': r.get('track')}) and r.get('stageId'):
                stage_id = r['stageId']
                break
        for c in (a.api._req('GET', '/api/cars', timeout=8) or []) if not car_id else ():
            if isinstance(c, dict) and same_car(h.get('car') or '', {'car': c.get('name'), 'carId': c.get('id'),
                                                                     'carAliases': [c.get('telemetry')] + list(c.get('aliases') or [])}):
                car_id = c.get('id')
                break
    except Exception:
        pass
    if not car_id:
        try:
            car_id = mod_car(a, h.get('car') or '')
        except Exception:
            pass
    return stage_id, car_id
