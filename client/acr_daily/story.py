"""DON'T STOP, the story mode: seven chapters, fourteen stages (the plot: docs/story-mode.md; its words: storyscript.py;
its pages in the game: ig_story.py; its people on the road: storyworld.py and the mod's story.lua).

How it goes: a list of steps (STEPS), a scene or a stage each. A scene plays on the STORY page (Scene). A stage is driven
in the game as a one-stage Rally Weekend, set up as a daily is (ingamedrive.py), with a judge of its own (Run): while it is
on, the app's drive_target is 'story', so neither the dailies, the time trials nor a league ever see its frames. Nothing of
it is sent anywhere: no board, no rating, no credits. After the finish (or the crash) the game goes back to its menu and
the STORY page to the next scene.

What happens on a stage is by where the car is (storyscript.on): words, sounds, figures, the lights, the co-driver gone
quiet. No scare touches the car. A few places ask nothing and mean something: a car standing still there for a moment has
stopped to help (Run._stops), and the story remembers.

Kept in %APPDATA%\\ACR Daily\\story.json.
"""
import json
import math
import os
import random
import time

from . import cinesets, settings, storybots, storyscript
from .judge import Judge
from .route import Route
from .storysound import DIR, Sound, length_s, voice_path

FILE = 'story.json'
ME = {'driver': 'Daniel Kerr', 'co': 'Gareth Pryce', 'nat': 'GBR'}
ME_93 = {'driver': 'Alastair Kerr', 'co': 'Ron Tully', 'nat': 'GBR'}
CARS = {'SkodaFabiaRSRally2': 'Skoda Fabia RS Rally2', 'SubaruImprezaS3': 'Subaru Impreza S3', 'Peugeot208Rally4': 'Peugeot 208 Rally4'}
WEATHER = {'WT_CLEAR': 'Clear', 'WT_LIGHT_CLOUDS': 'Light clouds', 'WT_HEAVY_CLOUDS': 'Clouds', 'WT_HEAVY_FOG': 'Fog',
           'WT_LIGHT_FOG': 'Light fog', 'WT_LIGHT_RAIN': 'Light rain', 'WT_HEAVY_RAIN': 'Rain', 'WT_STORM': 'Storm',
           'WT_LIGHT_SNOW': 'Light snow'}
RULES = {'penalty': 'light', 'respawn': True, 'damage': True, 'damageIntensity': 'light', 'wear': 'light', 'failures': 'off'}
# (no table after these: what comes next is not about the rally, and 1993 went as it went, however it is driven)
QUIET = ('c4s2', 'c6s1', 'c6s2', 'c7s1', 'c7s2')
HELPED = ('lasse', 'helen')        # who can be saved: the time stood there isn't held against the player
ASKED = ('lasse', 'signe', 'helen', 'you')     # who needed somebody to stop
STILL_KMH, STILL_S = 4.0, 1.5      # standing still this long: stopped
GO_KMH = 14.0                      # ...and off again
FOOT, FOOT_S, CRAWL_KMH = 0.10, 1.0, 25.0      # the last corner: the pedal pressed so far, so long after "Brake"; or as good as standing
SCARES, LEVELS = ('full', 'soft', 'off'), ('easy', 'normal', 'hard')
AFTER_S = 2.2                      # from the last word after the finish to the game's menu
LATE_S = 14.0                      # a line this late is not said any more
UNSEEN_S, UNSEEN_MOST_S = 2.0, 60.0      # a scene's time waits for its set: so long unless the mod is building it, then so long at most
SCENE_ON_STAGE = 0.86              # how dark it is while a scene plays over the stage
HOLD = {'phone': 5.0, 'paper': 11.0, 'data': 8.0, 'entry': 6.5, 'name': 3.4, 'count': 0.0}
SETTING = 'Setting the stage up in the game...'
STING = ('sting1', 'sting2', 'sting3', 'sting4', 'scream', 'scream93', 'knock1')

_routes = None


def routes():
    """{stage id: {track, menuName, lengthM, modelS, points}} (story/routes.json)."""
    global _routes
    if _routes is None:
        with open(os.path.join(DIR, 'routes.json'), encoding='utf-8') as f:
            _routes = json.load(f)
    return _routes


def when(expr, flags):
    """'a&!b' against the save's flags; nothing asked: yes."""
    if not expr:
        return True
    return all(bool(flags.get(x.strip().lstrip('!'))) != x.strip().startswith('!') for x in expr.split('&'))


def _steps():
    out = []
    for c in storyscript.CHAPTERS:
        out.append((c['id'] + ':open', 'scene', c['id'], None, 'open'))
        for s in c['stages']:
            if s.get('before'):
                out.append((s['id'] + ':before', 'scene', c['id'], s['id'], 'before'))
            out.append((s['id'] + ':stage', 'stage', c['id'], s['id'], None))
            if s.get('after'):
                out.append((s['id'] + ':after', 'scene', c['id'], s['id'], 'after'))
    out.append(('end', 'scene', storyscript.CHAPTERS[-1]['id'], None, 'end'))
    return out


STEPS = _steps()
ORDER = {s[0]: i for i, s in enumerate(STEPS)}


# ---------------------------------------------------------------------- a scene
class Scene:
    """A cutscene playing: what is on the screen (pic, big, line, card, count, ask) and when the next thing comes. Its
    time goes only while tick() is told it is seen."""

    def __init__(self, story, beats, key):
        self.story, self.key = story, key
        self.beats = beats
        self.i, self.left = 0, 0.0
        self.pic, self.big, self.line, self.card, self.count, self.ask = 'black', None, None, None, None, None
        self.done = False
        # (what the game's own engine plays of it, where it can: cine.lua; its first set as the story has gone so far)
        self.film = cinesets.Film([b for b in beats if when(b.get('when'), story.flags)])
        self.n = 0                      # (each thing shown: the page knows a new one by it)

    def tick(self, dt):
        if self.done or self.ask:
            return
        self.left -= max(0.0, dt)
        while self.left <= 0 and not self.done and not self.ask:
            self._next()

    def next(self):
        """NEXT: what is on the screen has been read."""
        if self.ask or self.done:
            return
        self.story.sound.hush_voice()
        self.left = 0.0
        self.tick(0.0)

    def skip(self):
        """SKIP: to the scene's end, or to a question in it nobody has answered yet."""
        self.story.sound.hush_voice()
        while not self.done and not self.ask:
            b = self._take()
            if b is None:
                self.done = True
            elif b['do'] == 'flag':
                self.story.flag(b['name'], b['value'])
            elif b['do'] == 'ask':
                self._show(b)
            elif b['do'] == 'pic':
                self.pic = b['name']
                self.film.to(b['name'])
            elif b['do'] == 'cue':
                self.film.cue(b['name'])

    def answer(self, value):
        a = self.ask
        if not a or value not in [o[0] for o in a['options']]:
            return
        for v, _label in a['options']:
            self.story.flag('%s_%s' % (a['key'], v), v == value)
        self.ask, self.left = None, 0.0
        self.tick(0.0)

    def _take(self):
        while self.i < len(self.beats):
            b = self.beats[self.i]
            self.i += 1
            if when(b.get('when'), self.story.flags):
                return b
        return None

    def _next(self):
        b = self._take()
        if b is None:
            self.done = True
            return
        self._show(b)

    def _show(self, b):
        do, snd = b['do'], self.story.sound
        if do == 'music':
            snd.music(b['name'])
        elif do == 'sfx':
            snd.sfx(b['name'])
        elif do == 'flag':
            self.story.flag(b['name'], b['value'])
        elif do == 'pic':
            self.n += 1
            self.pic, self.big, self.card, self.line = b['name'], None, None, None
            self.film.to(b['name'])
            if b['name'] not in ('black', 'wreck'):
                self.count = None
        elif do == 'cue':
            self.film.cue(b['name'])
        elif do == 'cut':
            self.film.cut(b['name'])
        elif do == 'title':
            self.n += 1
            self.big, self.line, self.card, self.count = (b['big'], b['small']), None, None, None
            self.film.to(None)
            self.left = 4.6
        elif do == 'wait':
            self.line = None
            self.left = b['s']
        elif do == 'card':
            self.n += 1
            if b['kind'] == 'count':
                self.count = b['car']
            else:
                self.card, self.line = b, None
            self.left = HOLD[b['kind']]
        elif do == 'ask':
            self.n += 1
            self.ask, self.line = b, None
        elif do == 'say':
            self.n += 1
            if self.card and self.card['kind'] != 'entry':
                self.card = None
            self.big = None
            self.line = b
            self.film.says(b['who'])
            self.left = self.story.speak(b)


# ---------------------------------------------------------------------- a stage being driven
class Run:
    """A story stage from DRIVE to the game's menu again: feed() every telemetry frame."""

    def __init__(self, story, chapter, stage):
        self.story, self.chapter, self.stage = story, chapter, stage
        self.sid = stage['id']
        r = routes()[stage['stageId']]
        self.ch = story.challenge(self.sid)
        self.judge = Judge(self.ch, clock=story.clock)
        self.route = Route(r['points'])
        self.coin = story.rnd.random() < 0.5       # which of a scare's two places; the other one the next time
        self.was_on = False                         # the stage seen loaded
        self.over = None                            # {'left': s, 'how'}: the end, on its way
        self.ended = None                           # how it ended, once the game is to go back to its menu
        self.fresh()

    def fresh(self):
        """A new attempt: everything from the start line."""
        self.idx, self.s, self.v = 0, 0.0, 0.0
        self.t = 0.0                                # this attempt's own time: stands still while the game is paused
        self.queue, self.now_line, self.line_left = [], None, 0.0
        self.darks, self.hush = [], False
        self.still, self.held, self.stood = 0.0, False, 0.0
        self.waits = False                          # (standing still there, whatever is said)
        self.stopped = False                        # stopped at this stage's place
        self.passed = False                         # ...or driven past it
        self.board = None                           # how it was driven past: {'kmh', 'gas'}
        self.lined = False                          # what is said on the start line, said
        self.told, self.waited = 0.0, False         # (the last corner: how long ago they were told to brake; stopped too early, and told so)
        self.events, self.figs = self._prepare()

    def _prepare(self):
        """This attempt's events in order, by the settings and the coin; and its figures."""
        scares = self.story.opts['scares']
        events, figs = [], []
        for n, e in enumerate(self.stage['events']):
            if e['scare'] and scares == 'off' or e['scares'] == ('on' if scares == 'off' else 'off'):
                continue
            at = e['at']
            if self.coin and e.get('alt') is not None:
                at = e['alt']
            e = dict(e, at=at, fire=at, done=False)
            for k, b in enumerate(e['beats']):
                if b['do'] != 'figure':
                    continue
                own = b.get('at') is not None
                fig = {'key': '%s-%d-%d' % (self.sid, n, k), 'kind': b['kind'], 's': float(b['at'] if own else at),
                       'off': b['off'], 'show': b['show'], 'gone': b['gone'], 'light': bool(b.get('light')),
                       'keep': bool(b.get('keep')), 'when': e['when']}
                if scares == 'soft' and not fig['keep'] and abs(fig['off']) < 3.0:   # (beside the road, not in it)
                    fig['off'] = 3.6 if fig['off'] >= 0 else -3.6
                figs.append(fig)
                if not own:                        # (what comes with it comes as the car is about to reach it)
                    e['gone'] = b['gone'] if b['gone'] is not None else 45.0
            events.append(e)
        events.sort(key=lambda e: e['at'] if isinstance(e['at'], (int, float)) else -1 if e['at'] == 'line' else 1e9)
        return events, figs

    # ---- every frame
    def feed(self, f, now, unloaded=False):
        j = self.judge
        evs = j.feed(f, unloaded)
        dt = 0.0 if getattr(self, '_now', None) is None else max(0.0, min(0.5, now - self._now))
        self._now = now
        if f is not None and f.track:
            self.was_on = True
        if self.ended:
            return
        if self.over:
            self.t += dt
            self._words(dt)
            self.over['left'] -= dt
            if self.over['left'] <= 0 and not self.queue and not self.now_line:
                self.ended = self.over['how']
            return
        if 'dnf' in evs:
            if self.stage.get('last') and self.passed:   # (the last stage, the board driven past: that was the answer)
                self._end('past', 0.0)
                return
            self.coin = not self.coin
            self.fresh()
            self.story.sound.music(None)
            return
        if 'start' in evs:                          # (what is being said on the line goes on)
            self.lined = True
            self.story.sound.music(self.stage.get('music'))
            self.story.sound.ready(self._sounds())
        if j.state in ('armed', 'waiting') and f is not None and f.track and f.clock_ms <= 0:
            self.t += dt
            if not self.lined and (j.state == 'armed' or j.approaching):
                self.lined = True
                self._fire([e for e in self.events if e['at'] == 'line'])
            self._words(dt)
            return
        if 'finished' in evs or 'invalid' in evs:
            self._finished(f)
            return
        if j.state == 'running' and f is not None and not j.paused:
            self._drive(f, dt)

    def _sounds(self):
        return sorted({b['name'] for e in self.events for b in e['beats'] if b['do'] == 'sfx'})

    def along(self, x, z):
        """How far along its route a place is, m (between the route's points, not only at them)."""
        self.idx, _d = self.route.nearest(x, z, self.idx)
        pts, cum = self.route.points, self.route.cum
        best, bd = cum[self.idx], None
        for i in (self.idx - 1, self.idx):
            if 0 <= i < len(pts) - 1:
                (ax, az), (bx, bz) = pts[i], pts[i + 1]
                L2 = (bx - ax) ** 2 + (bz - az) ** 2
                t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / L2))
                d = math.dist((x, z), (ax + (bx - ax) * t, az + (bz - az) * t))
                if bd is None or d < bd:
                    best, bd = cum[i] + (cum[i + 1] - cum[i]) * t, d
        return best

    def _drive(self, f, dt):
        self.t += dt
        was, self.s, self.v = self.s, self.along(f.x, f.z), f.speed
        if self.stage.get('crash') and self.s >= self.stage['crash']:
            self._crash()
            return
        if self._foot(f, dt):
            return
        self._stops(f, was, dt)
        if self.ended or self.over:
            return
        lead = 0.30 * self.v / 3.6
        due = []
        for e in self.events:
            if e['done'] or not isinstance(e['at'], (int, float)):
                continue
            at = e['at'] - (e['gone'] + max(8.0, min(26.0, lead))) if e.get('gone') is not None else e['at']
            if self.s >= at:
                e['done'] = True
                if self.s - at < 150 and when(e['when'], self.story.flags):    # (put back on the road further on: gone by)
                    due.append(e)
        self._fire(due)
        self.darks = [d for d in self.darks if (d['t'] is None or self.t < d['t']) and (d['s'] is None or self.s < d['s'])]
        self._words(dt)

    def _fire(self, events):
        for e in events:
            now = True
            for b in e['beats']:
                if not when(b.get('when'), self.story.flags) or b['do'] == 'figure':
                    continue
                if now and b['do'] in ('say', 'wait'):
                    now = False
                if now:
                    self._do(b)
                else:
                    self.queue.append((self.t, b))

    def _do(self, b):
        do = b['do']
        soft = self.story.opts['scares'] != 'full'
        if do == 'sfx':
            loud = b['name'] in STING
            if not (loud and self.story.opts['scares'] == 'off'):
                self.story.sound.sfx(b['name'], 0.35 if soft and loud else 1.0)
        elif do == 'music':
            self.story.sound.music(b['name'])
        elif do == 'hush':
            self.hush = bool(b['on'])
        elif do == 'flag':
            self.story.flag(b['name'], b['value'])
        elif do == 'crash':
            self._crash()
        elif do == 'dark':
            level = b['level'] * (0.55 if soft else 1.0)
            until = b.get('until')
            self.darks.append({'a': level, 't': None if until else self.t + b['s'], 's': until})

    def _words(self, dt):
        """What is being said, one line at a time; what comes between the lines, in its place."""
        if self.now_line is not None or self.line_left > 0:
            self.line_left -= dt
            if self.line_left > 0:
                return
            self.now_line, self.line_left = None, 0.0
        while self.queue:
            t, b = self.queue.pop(0)
            if b['do'] == 'say':
                if self.t - t > LATE_S and not self.held and not self.over:
                    continue
                self.now_line, self.line_left = b, self.story.speak(b)
                return
            if b['do'] == 'wait':
                self.line_left = b['s']
                return
            self._do(b)

    def _stops(self, f, was, dt):
        """Has the car stopped where somebody needs it to?"""
        stop = self.stage.get('stop')
        if not stop:
            return
        if self.waits:                              # (stood here till they drive off: none of it theirs to lose)
            self.stood += dt
            self.waits = f.speed <= GO_KMH
        if self.held:
            if f.speed > GO_KMH or (not self.queue and not self.now_line and self.line_left <= 0):
                self.held, self.queue, self.now_line, self.line_left = False, [], None, 0.0
                self.darks = [d for d in self.darks if not d.get('scene')]
            return
        if was < stop['at'] <= self.s and self.board is None:
            self.board = {'kmh': round(f.speed), 'gas': round(100 * max(0.0, min(1.0, f.gas)))}
        if self.stopped:
            return
        near = stop['at'] - stop['before'] <= self.s <= stop['at'] + stop['past']
        self.still = self.still + dt if near and f.speed < STILL_KMH else 0.0
        if self.still >= STILL_S:
            self.stopped = True
            self.stood = self.still
            self.story.flag(stop['flag'], True)
            if stop.get('ends'):
                self.darks.append({'a': 1.0, 't': None, 's': None, 'slow': True})
                self._end('stopped', 4.5)
                return
            self.held, self.waits, self.now_line, self.line_left = True, True, None, 0.0
            self.queue = [(self.t, b) for b in self.stage.get('stopped') or [] if b['do'] != 'pic' and when(b.get('when'), self.story.flags)]
            self.darks.append({'a': SCENE_ON_STAGE, 't': None, 's': None, 'scene': True, 'slow': True})
        elif self.s > stop['at'] + stop['past'] and not self.passed:
            self.passed = True
            self.story.flag(stop['flag'], False)

    def _foot(self, f, dt):
        """The last corner: they are told to brake, they do, and there is nothing there. The car's real brakes are never touched, so it
        has to be seen before it slows: at the first press of the pedal the picture goes, what was still to be said is said in the
        dark, and there is the crash. The same once the car as good as stands, however they did that: or doing as they were told
        would leave them waiting there. -> is it happening?"""
        at = self.stage.get('brakes')
        if at is None:
            return False
        if self.s < at:
            early = self.stage.get('early')
            self.still = self.still + dt if early and self.s >= early['at'] and f.speed < STILL_KMH else 0.0
            if early and self.still >= 2.0 and not self.waited:
                self.waited = True
                self.queue += [(self.t, b) for b in early['beats']]
            return False
        self.told += dt
        if self.told < FOOT_S or f.brake < FOOT and f.speed > CRAWL_KMH:
            return False
        left = [e for e in self.events if not e['done'] and isinstance(e['at'], (int, float)) and self.s < e['at'] < self.stage['crash']]
        for e in left:
            e['done'] = True
        self.darks = [{'a': 1.0, 't': None, 's': None}]
        self.queue = [(self.t, b) for e in left for b in e['beats'] if b['do'] != 'figure'] + [(self.t, {'do': 'crash'})]
        self.now_line, self.line_left = None, 0.0
        self.story.sound.music(None)
        self._end('crash', 60.0)                    # (as long as is still said: the crash itself sets it anew)
        return True

    def _crash(self):
        self.darks = [{'a': 1.0, 't': None, 's': None}]
        self.queue, self.now_line, self.line_left = [], None, 0.0
        self.story.sound.music(None)
        self.story.sound.sfx('crash')
        self._end('crash', 3.4)

    def _finished(self, f):
        if self.stage.get('last'):
            self._end('past', 1.5)
            return
        self.darks, self.hush = [], False
        self._fire([e for e in self.events if e['at'] == 'finish'])
        self._end('finished', AFTER_S)

    def _end(self, how, left):
        self.over = {'how': how, 'left': left}

    # ---- what the game is told
    def dark(self):
        """How dark it is to be now (0..1), and whether it gets so slowly."""
        if not self.darks:
            return 0.0, False
        d = max(self.darks, key=lambda x: x['a'])
        return round(d['a'], 3), bool(d.get('slow'))

    def near(self):
        """The figures to be there now: from a good way before they are seen to a little after they are behind."""
        if self.over and self.over['how'] == 'crash':
            return []
        return [g for g in self.figs if -120.0 < g['s'] - self.s < g['show'] + 160.0 and when(g['when'], self.story.flags)]


# ---------------------------------------------------------------------- the story
class Story:
    def __init__(self, app, path=None, clock=time.monotonic, sound=None, rnd=random):
        self.app, self.clock, self.rnd = app, clock, rnd
        self.path = path or os.path.join(settings.DIR, FILE)
        self.sound = sound or Sound()
        self.run = None                 # the stage being driven (Run)
        self.scene = None               # the scene on the STORY page
        self.msg = ''                   # what the stage's page says (a drive that didn't work, a stage left)
        self._was_target = 'daily'
        self._sent_back = None
        self._asked = False             # (a DRIVE sent to the game, not answered yet)
        self._used = False              # (a sound asked for: stopped once nothing of the story is on)
        self._waited = [None, 0.0]      # (the scene's place, and how long it has been waited for: _unseen)
        self.data = self._load()
        self.sound.set_volumes(self.opts['music'], self.opts['sfx'], self.opts['voice'])

    # ---- the save
    def _blank(self):
        return {'v': 1, 'warned': False, 'at': STEPS[0][0], 'far': 0, 'flags': {}, 'results': {}, 'cal': 1.0, 'snap': {},
                'endings': [], 'opts': {'scares': 'full', 'level': 'normal', 'music': 70, 'sfx': 85, 'voice': 100, 'size': 'm'}}

    def _load(self):
        d = self._blank()
        try:
            with open(self.path, encoding='utf-8') as f:
                got = json.load(f)
        except (OSError, ValueError):
            return d
        if not isinstance(got, dict) or got.get('v') != 1:
            return d
        for k, v in d.items():
            if isinstance(got.get(k), type(v)):
                d[k] = dict(v, **got[k]) if k == 'opts' else got[k]
        if d['at'] not in ORDER:
            d['at'] = STEPS[max(0, min(len(STEPS) - 1, int(d['far'])))][0]
        return d

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(self.path + '.tmp', self.path)
        except OSError:
            pass

    @property
    def opts(self):
        return self.data['opts']

    @property
    def flags(self):
        return self.data['flags']

    def flag(self, name, value=True):
        if self.data['flags'].get(name) != value:
            self.data['flags'][name] = value
            self.save()

    def option(self, name, value):
        ok = {'scares': SCARES, 'level': LEVELS, 'size': ('s', 'm', 'l')}.get(name)
        if ok and value not in ok:
            return
        if name in ('music', 'sfx', 'voice'):
            value = max(0, min(100, int(value)))
        self.opts[name] = value
        self.sound.set_volumes(self.opts['music'], self.opts['sfx'], self.opts['voice'])
        self.save()

    # ---- where it is
    def step(self):
        return STEPS[ORDER[self.data['at']]]

    def started(self):
        return self.data['far'] > 0 or self.data['at'] != STEPS[0][0]

    def beats(self, step=None):
        _key, _kind, cid, sid, what = step or self.step()
        c = storyscript.chapter(cid)
        if what == 'open':
            return c['open']
        if what == 'end':
            return c['end_stopped'] if self.flags.get('you') else c['end_past']
        return storyscript.stage(sid)[1][what]

    def go(self, key):
        """On to a step; a chapter's first one keeps what was so then (for playing it again)."""
        self.data['at'] = key
        i = ORDER[key]
        self.data['far'] = max(self.data['far'], i)
        _k, _kind, cid, _sid, what = STEPS[i]
        if what == 'open':
            self.data['snap'][cid] = json.loads(json.dumps({k: self.data[k] for k in ('flags', 'results', 'cal')}))
        self.scene, self.msg = None, ''
        self.save()

    def forward(self):
        i = ORDER[self.data['at']]
        if self.data['at'] == 'end':
            how = 'stopped' if self.flags.get('you') else 'past'
            if how not in self.data['endings']:
                self.data['endings'].append(how)
            self.data['far'] = len(STEPS)              # (all of it seen)
            self.scene = None
            self.save()
            return
        self.go(STEPS[i + 1][0])

    def over(self):
        """The story played to one of its ends?"""
        return self.data['at'] == 'end' and self.data['far'] >= len(STEPS) and self.scene is None

    def begin(self):
        """NEW STORY: from the first scene; the settings, the warning read and the endings seen are kept."""
        old = self.data
        self.data = dict(self._blank(), warned=old['warned'], opts=old['opts'], endings=old['endings'])
        self.go(STEPS[0][0])

    def reached(self, cid):
        return self.data['far'] >= ORDER[cid + ':open']

    def replay(self, cid):
        """A chapter reached before, from its start, everything as it was then."""
        if not self.reached(cid):
            return
        snap = self.data['snap'].get(cid)
        if snap:
            self.data.update(json.loads(json.dumps(snap)))
        self.go(cid + ':open')

    def last_road(self):
        """The last stage once more (the end's DRIVE IT AGAIN)."""
        self.flag('you', False)
        self.go('c7s2:before')

    # ---- a line said
    def speak(self, b):
        """Its recording played, if there is one. -> how long it stays up, s."""
        if storyscript.spoken(b):
            i = storyscript.line_id(b['who'], b['text'])
            p = voice_path(i)
            if p:
                s = length_s(p)
                self.sound.voice(i)
                if s:
                    return s + 0.35
        return storyscript.seconds(b['text'])

    # ---- the rally
    def challenge(self, sid):
        c, s = storyscript.stage(sid)
        r = routes()[s['stageId']]
        h = int(s['start'])
        return {'id': 'story-' + sid, 'track': r['track'], 'menuName': r['menuName'], 'stageId': s['stageId'], 'car': CARS[s['car']],
                'carId': s['car'], 'route': r['points'], 'lengthM': r['lengthM'], 'penaltyMs': 0, 'weatherGame': s['weather'],
                'weatherLabel': WEATHER[s['weather']], 'startSeconds': h, 'timeLabel': '%02d:%02d' % (h // 3600, h % 3600 // 60),
                'weekend': dict(RULES), 'gameMode': 'rally_weekend'}

    def me(self, sid):
        return ME_93 if sid.startswith('c6') else ME

    def parts(self, cid, upto=None):
        """The rally's stages with a result: what storybots.standings adds up."""
        out = []
        for s in storyscript.chapter(cid)['stages']:
            r = self.data['results'].get(s['id'])
            if r and r.get('ms') and s['id'] not in ('c7s1', 'c7s2'):
                out.append((storybots.times(s['id'], routes()[s['stageId']]['modelS'], r['level'], r['cal']), r['ms']))
            if s['id'] == upto:
                break
        return out

    def table(self, cid, upto=None):
        parts = self.parts(cid, upto)
        return storybots.standings(parts, self.me(cid)) if parts else []

    def place(self, cid, upto=None):
        return next((r['pos'] for r in self.table(cid, upto) if r['me']), None)

    def goal_met(self, cid):
        """The chapter's goal: True / False once its stages are driven, None before or with none."""
        c = storyscript.chapter(cid)
        if not c['goal'] or len(self.parts(cid)) < len(c['stages']):
            return None
        if any(self.data['results'].get(s['id'], {}).get('helped') for s in c['stages']):
            return True                             # (stopping for somebody never costs it)
        p = self.place(cid)
        return bool(p and p <= c['goal'])

    def who(self):
        """The player's own name: the last car on the road is theirs."""
        a = self.app
        drv = getattr(a, 'driver', None) or {}
        s = getattr(a, 's', None) or {}
        return str(drv.get('name') or s.get('name') or 'YOU').strip()[:28] or 'YOU'

    def stops(self):
        """(how many times the player stopped for somebody, how many needed it) of what has been driven."""
        asked = [x for x in ASKED if x in self.flags]
        return sum(1 for x in asked if self.flags[x]), len(asked)

    # ---- DRIVE
    def drive(self, ig, over_rally=False):
        """The step's stage set up in the running game; if it can't be, the game closed, set up and started again (asked)."""
        from . import ingamedrive, saveslot
        key, kind, _cid, sid, _what = self.step()
        if kind != 'stage' or self.run is not None:
            return
        a, ch = self.app, self.challenge(sid)
        why = ingamedrive.not_ready_why(a)
        if why == 'rally' and not over_rally:
            ig.ask(storyscript.TITLE, ['Your rally in progress in the game will be closed: the story sets up its own stage. '
                                       'The stages you drove stay counted.'], 'DRIVE ANYWAY', lambda: self.drive(ig, True))
            return
        try:
            setup = ingamedrive.setup_of(ingamedrive.daily_stages(ch), ch['carId'], ch['weekend'], own_setup=True)
            from . import gear
            setup.update(gear.for_daily(a.s, ch['carId']))
        except saveslot.SaveError as e:
            self.msg = 'The stage could not be set up: %s' % e
            return

        def old():
            if saveslot.game_running():
                a._close_game_then(storyscript.TITLE, lambda: self._launch(sid))
            else:
                self._launch(sid)
        if why not in (None, 'rally'):
            old()
            return
        self.msg, self._asked, a.drive_why = SETTING, True, ''
        a.ingame_drive(setup, lambda: self._under_way(sid), 'STORY', old)

    def _launch(self, sid):
        """The game closed: the stage in its save, the game started on it."""
        from . import rallyweekend, saveslot
        try:
            rallyweekend.write_daily(self.challenge(sid))
        except saveslot.SaveError as e:
            self.msg = 'The stage could not be set up: %s' % e
            return
        self._under_way(sid)
        try:
            saveslot.launch_game(set_up=True)
        except OSError:
            self.msg = 'Set up. Start the game from Steam.'

    def _under_way(self, sid):
        c, s = storyscript.stage(sid)
        self.run, self._asked = Run(self, c, s), False
        self.msg = 'At the Service Park: START STAGE.'
        self.scene = None
        self.sound.music(None)
        self._was_target = getattr(self.app, 'drive_target', 'daily')
        if self._was_target == 'story':
            self._was_target = 'daily'
        self.app.drive_target = 'story'
        ig = getattr(self.app, 'ingame_app', None)
        if ig is not None:                          # (back in the menus: this page, whichever was open before)
            ig.tab = 'story'

    # ---- the loops
    def on(self):
        """Is a story stage the one being driven?"""
        return self.run is not None and getattr(self.app, 'drive_target', None) == 'story'

    def feed(self, f, now, unloaded=False):
        """(App._tick) every telemetry frame."""
        if self.run is None:
            return
        if getattr(self.app, 'drive_target', None) != 'story':     # (another DRIVE pressed: the story's stage is off)
            self._off()
            return
        self._used = True
        self.run.feed(f, now, unloaded)

    def tick(self, ig, now=None):
        """(InGameApp.step) the scene on the page, the way back from a stage, the sound."""
        now = self.clock() if now is None else now
        dt = 0.0 if getattr(self, '_tick_at', None) is None else max(0.0, min(0.5, now - self._tick_at))
        self._tick_at = now
        if self._asked and getattr(self.app, 'drive_why', ''):       # (it couldn't be: why is asked over the page)
            self.msg, self._asked = 'Not set up in the game. DRIVE tries again.', False
        if self.run is not None:
            self._stage_tick(ig, now)
        seen = bool(self.run is None and ig.shown and ig.tab == 'story' and self.scene is not None and
                    not ig.dialog and not ig.mem('story').get('view'))
        if seen:
            self._used = True
            self.scene.tick(0.0 if self._unseen(ig, dt) else dt)
            if self.scene is not None and self.scene.done:
                self.forward()
                if self.step()[1] == 'scene' and not self.over():     # (two in a row: straight on)
                    self.play()
        playing = seen or (self.run is not None and self.run.was_on and not self.run.judge.paused)
        if self._used:
            self.sound.hold(not playing)
            if playing:
                self._idle = now
            elif now - getattr(self, '_idle', now) > 4.0 and self.run is None and self.scene is None:
                self.sound.stop()
                self._used = False

    def _unseen(self, ig, dt):
        """Is the place the scene is at still to come up (the game's loading picture over it, its set being built)? Its
        photograph is on the page till then, and the scene's time waits: else the first words of it are gone by the time
        there is anything to see. Never for long where the mod says nothing of building it."""
        film, cine = self.scene.film, str(getattr(ig, 'cine', ''))
        if not film.on or cine.startswith('failed') or ig.cine_seen():
            return False
        if self._waited[0] != film.name:
            self._waited = [film.name, 0.0]
        self._waited[1] += dt
        return self._waited[1] < (UNSEEN_MOST_S if cine.startswith('building') else UNSEEN_S)

    def play(self):
        """The step's scene, from its start."""
        if self.step()[1] == 'scene':
            self.scene = Scene(self, self.beats(), self.data['at'])
            self._waited = [None, 0.0]

    def _stage_tick(self, ig, now):
        run = self.run
        if run.ended and self._sent_back is None:
            self._result(run)
            self._sent_back = now
            ig.tab = 'story'
            ig.mem('story').pop('view', None)
            if ig._on_a_stage():
                ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'menu'}
        elif run.ended and ig._on_a_stage() and now - self._sent_back > 12.0:      # (still there: asked once more)
            self._sent_back = now
            ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'menu'}
        if run.was_on and ig._in_menus() and not self.app._on_stage():
            if not run.ended:
                self.msg = 'You left the stage. Nothing of it counted.'
                if run.stage.get('last') and run.passed:     # (driven past, then the game left: an answer as well)
                    run.ended = 'past'
                    self._result(run)
            self._off()
            ig.tab = 'story'
            ig.ask_open = True
            if self.step()[1] == 'scene' and not self.wants_table():
                self.play()

    def _off(self):
        self.run, self._sent_back = None, None
        if getattr(self.app, 'drive_target', None) == 'story':
            self.app.drive_target = self._was_target if self._was_target in ('daily', 'tt') else 'daily'
        self.sound.stop()

    # ---- a stage's result
    def _result(self, run):
        """The stage over: what is kept of it, and the story one step on."""
        sid, how = run.sid, run.ended
        r = {'how': how, 'level': self.opts['level'], 'stood': round(run.stood, 1), 'board': run.board}
        stop = run.stage.get('stop') or {}
        if how == 'finished':
            ms = run.judge.result.get('totalMs') or run.judge.result.get('clockMs') or 0
            helped = run.stopped and stop.get('flag') in HELPED
            if helped:                              # (a notional time: as if nobody had stood there)
                ms = max(1, int(ms - run.stood * 1000))
            first = not any(x.get('ms') and x.get('how') == 'finished' for k, x in self.data['results'].items() if k != sid)
            before = self.data['results'].get(sid, {}).get('cal0', self.data['cal'])   # (driven again: from the same field)
            cal = storybots.calibrate(before, sid, routes()[run.stage['stageId']]['modelS'], r['level'], ms, first)
            r.update(ms=ms, helped=helped, cal=cal, cal0=before)
            self.data['cal'] = cal
        elif how in ('stopped', 'past'):
            self.data['flags']['you'] = how == 'stopped'
        if stop.get('flag') and stop['flag'] not in self.data['flags']:
            self.data['flags'][stop['flag']] = False
        self.data['results'][sid] = r
        self.after_stage(sid)

    def after_stage(self, sid):
        self.data['shown'] = sid if sid not in QUIET else None      # (its table first: wants_table)
        self.forward()

    def wants_table(self):
        """The stage whose table is to be seen before the story goes on, or None."""
        return self.data.get('shown')

    def table_seen(self):
        self.data['shown'] = None
        self.save()
        if self.step()[1] == 'scene':
            self.play()

    def drive_again(self):
        """The stage whose table is up, once more."""
        sid = self.data.get('shown')
        if sid:
            self.data['shown'] = None
            self.go(sid + ':stage')

    def pass_stage(self):
        """CARRY ON WITHOUT DRIVING IT: the last of the field's time; nobody was stopped for."""
        key, kind, _cid, sid, _what = self.step()
        if kind != 'stage':
            return
        _c, s = storyscript.stage(sid)
        r = {'how': 'passed', 'level': self.opts['level'], 'stood': 0.0, 'board': None}
        if s.get('last'):
            self.data['flags']['you'] = False
        elif not s.get('crash'):
            others = storybots.times(sid, routes()[s['stageId']]['modelS'], r['level'], self.data['cal'])
            r.update(ms=max(x['ms'] or 0 for x in others) + 30000, helped=False, cal=self.data['cal'], cal0=self.data['cal'])
        if s.get('stop') and s['stop']['flag'] != 'you':
            self.data['flags'][s['stop']['flag']] = False
        self.data['results'][sid] = r
        self.after_stage(sid)
        if self.step()[1] == 'scene' and not self.wants_table():
            self.play()


def of(app):
    """The app's story (made once)."""
    st = getattr(app, 'story', None)
    if st is None:
        st = app.story = Story(app)
    return st
