"""STORY (story.py and beside it): the script's own rules (every scare in a safe place, every file there), and the whole
story played by a made-up game: every scene, all fourteen stages driven, both ends, stopping and not stopping."""
import json
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from types import SimpleNamespace as NS

from acr_daily import cinesets, ig_story, ingameapp, ingamekit, story, storybots, storyscript, storysound, storyworld
from acr_daily.route import Route
from acr_daily.telemetry import Frame

STAGES = [(c, s) for c in storyscript.CHAPTERS for s in c['stages']]


class Quiet:
    """The sound, only noted down."""

    def __init__(self):
        self.said = []
        self.held = None

    def __getattr__(self, name):
        def note(*a, **k):
            self.said.append((name,) + a)
        return note

    def hold(self, on):
        self.held = on

    def names(self, what):
        return [x[1] for x in self.said if x[0] == what]


class Ig:
    """What of the in-game app the story uses."""

    def __init__(self, app):
        self.app, self.shown, self.tab, self.dialog, self.ask_open = app, True, 'story', None, False
        self.cmd, self._mem = {'n': 0, 'do': None}, {}

    def mem(self, k):
        return self._mem.setdefault(k, {})

    def ask(self, title, lines, label, fn, **k):
        self.dialog = (title, lines, label, fn)

    def yes(self):
        fn, self.dialog = self.dialog[3], None
        fn()

    def cine_seen(self):
        return False

    def _in_menus(self):
        return not self.app.loaded

    def _on_a_stage(self):
        return self.app.loaded


class Game:
    """The app, its pages and the game, all made up; its clock goes only as the test says."""

    def __init__(self, scares='full', level='normal', seed=1):
        self.t = 1000.0
        self.loaded = False
        self.drive_target, self.s, self.driver = 'daily', {}, {'name': 'A Player'}
        self.drive_why = ''
        self.ig = self.ingame_app = Ig(self)
        self.dir = tempfile.mkdtemp()
        self.sound = Quiet()
        self.story = story.Story(self, path=os.path.join(self.dir, 'story.json'), clock=lambda: self.t, sound=self.sound,
                                 rnd=random.Random(seed))
        self.story.option('scares', scares)
        self.story.option('level', level)
        self.pages = set()

    def _on_stage(self):
        return self.loaded

    def look(self):
        """The page on screen, drawn: whole, whatever the story is at."""
        v = ig_story._view(self.ig)
        self.pages.add(v)
        bad = ingamekit.check(ig_story.page(self.ig))
        assert not bad, (v, self.story.data['at'], bad[:4])
        return v

    def click(self, action, arg=None):
        ig_story.click(self.ig, action, arg)

    # ---- the stage
    def drive(self, kmh=120.0, stop_at=None, stood=6.0, frames=None, until=None, hz=5, pedal=None):
        """The stage of the step driven from the line, at one speed, standing still at stop_at (m) for stood s (or till
        what is said there is over). pedal(m along): (km/h, brake), another way to drive it."""
        st = self.story
        _k, kind, _cid, sid, _w = st.step()
        assert kind == 'stage', st.data['at']
        st._under_way(sid)
        run, self.loaded, self.ig.shown = st.run, True, False
        ch, r = run.ch, run.route
        clock, s, v, held, foot = 0, 0.0, 0.0, 0.0, 0.0

        def frame(moved=True):
            x, z, _tx, _ty = storyworld._at(run, s)
            f = Frame(t=self.t, packet=0, clock_ms=clock, x=x, z=z, speed=v, car=ch['car'], track=ch['track'], gas=0.7, brake=foot)
            st.feed(f, self.t)
            st.tick(self.ig, self.t)
            if frames is not None:
                frames(self, run, s)
            self.t += 1.0 / hz
        for _ in range(3 * hz):
            frame()
        while s < r.length - 0.5 and not run.ended and st.run is run:
            v, foot = pedal(s) if pedal else (kmh, 0.0)
            if stop_at is not None and s >= stop_at and held < stood:
                v = 0.0
                held += 1.0 / hz
            clock += round(1000.0 / hz)
            s = min(r.length - 0.2, s + v / 3.6 / hz)
            frame()
            if until is not None and s >= until:
                return run
        v = 30.0
        end = 0
        while not run.ended and end < 90 * hz and st.run is run:      # (over the line: the clock stands, the car rolls on)
            end += 1
            s = min(r.length - 0.05, s) - (3.0 if end == 2 else 0.0)
            frame()
        return run

    def leave(self):
        """The game back in its menu."""
        self.loaded, self.ig.shown = False, True
        self.story.feed(None, self.t, True)
        for _ in range(5):
            self.t += 0.1
            self.story.tick(self.ig, self.t)

    def scene(self, how='watch', answer=0):
        """The scene on the page, to its end."""
        st, n = self.story, 0
        was = st.data['at']
        while st.scene is not None and st.data['at'] == was:
            n += 1
            assert n < 20000, was
            if n % 6 == 0:
                self.look()
            if st.scene.ask:
                self.look()
                st.scene.answer(st.scene.ask['options'][answer][0])
            elif how == 'skip':
                self.click('skip')
            elif how == 'next':
                self.click('next')
            self.t += 0.45
            st.tick(self.ig, self.t)

    def play(self, stops=(), how='skip', answer=0, kmh=120.0, to=None):
        """The story from where it is to its end (or to a step), stopping at the stages named."""
        st = self.story
        self.look()
        self.click('go')
        if not st.data['warned']:
            assert self.look() == 'warning'
            self.click('warned')
        for _ in range(200):
            if st.over() or st.data['at'] == to:
                return
            v = self.look()
            if v == 'scene':
                self.scene(how, answer)
            elif v == 'table':
                self.click('on')
            elif v == 'stage':
                sid = st.step()[3]
                stop = storyscript.stage(sid)[1].get('stop')
                self.drive(kmh, stop_at=stop['at'] - 6 if stop and sid in stops else None, stood=90.0 if sid != 'c7s2' else 4.0)
                self.leave()
                assert st.run is None, sid
            else:
                raise AssertionError((v, st.data['at']))
        raise AssertionError('never over: ' + st.data['at'])


# ---------------------------------------------------------------------- the script
class Script(unittest.TestCase):
    def beats(self):
        for c in storyscript.CHAPTERS:
            for k in ('open', 'end_stopped', 'end_past'):
                for b in c.get(k) or []:
                    yield c['id'] + ':' + k, b
            for s in c['stages']:
                for k in ('before', 'after', 'stopped'):
                    for b in s.get(k) or []:
                        yield s['id'] + ':' + k, b
                for b in (s.get('early') or {}).get('beats', ()):
                    yield s['id'] + ':early', b
                for e in s['events']:
                    for b in e['beats']:
                        yield '%s:%s' % (s['id'], e['at']), b

    def test_seven_chapters_fourteen_stages(self):
        self.assertEqual((len(storyscript.CHAPTERS), len(STAGES)), (7, 14))
        for c, s in STAGES:
            self.assertIn(s['stageId'], story.routes())
            self.assertIn(s['car'], story.CARS)
            self.assertIn(s['weather'], story.WEATHER)

    def test_every_picture_and_sound_is_there(self):
        missing = set()
        for _where, b in self.beats():
            if b['do'] == 'pic' and b['name'] != 'black' and not os.path.exists(os.path.join(ig_story.PICS, b['name'] + '.jpg')):
                missing.add('pic ' + b['name'])
            if b['do'] == 'music' and b['name'] not in ('none', '') and not storysound.sound_path(b['name']):
                missing.add('music ' + b['name'])
            if b['do'] == 'sfx' and not storysound.sound_path(b['name']):
                missing.add('sfx ' + b['name'])
            if b['do'] == 'card' and b['kind'] == 'paper' and not os.path.exists(os.path.join(ig_story.PICS, 'paper-%s.png' % b['name'])):
                missing.add('paper ' + b['name'])
        for c, s in STAGES:
            if s['music'] != 'none' and not storysound.sound_path(s['music']):
                missing.add('music ' + s['music'])
            for pic in {c['pic'], s.get('pic', c['pic'])}:
                if not os.path.exists(os.path.join(ig_story.PICS, pic + '.jpg')):
                    missing.add('pic ' + pic)
        self.assertEqual(sorted(missing), [])

    def test_every_speaker_is_somebody(self):
        for where, b in self.beats():
            if b['do'] == 'say':
                self.assertIn(b['who'], storyscript.CAST, where)
                self.assertTrue(b['text'].strip(), where)

    def test_no_line_is_too_long_to_read(self):
        for where, b in self.beats():
            if b['do'] == 'say':
                self.assertLessEqual(len(b['text']), 175, (where, b['text']))

    def test_events_are_on_their_road(self):
        for _c, s in STAGES:
            L = story.routes()[s['stageId']]['lengthM']
            for e in s['events']:
                for at in (e['at'], e['alt']):
                    if isinstance(at, (int, float)):
                        self.assertTrue(0 <= at < L - 20, (s['id'], at))

    def test_a_scare_can_come_at_a_second_place(self):
        for _c, s in STAGES:
            for e in s['events']:
                if e['scare'] and isinstance(e['at'], (int, float)):
                    self.assertIsNotNone(e['alt'], (s['id'], e['at']))

    def test_no_scare_just_before_a_slow_corner(self):
        """A figure, the lights out or a sting: never with a corner of under 45 m's radius in the next 90 m."""
        loud = set(story.STING)
        for _c, s in STAGES:
            r = Route(story.routes()[s['stageId']]['points'])
            run = NS(route=r)

            def tightest(a, b):
                worst = 1e9
                for m in range(int(a), int(min(b, r.length - 20)), 5):
                    (_x, _z, ax, ay), (_x2, _z2, bx, by) = storyworld._at(run, m), storyworld._at(run, m + 15)
                    turn = abs(math.atan2(ax * by - ay * bx, ax * bx + ay * by))
                    worst = min(worst, 15.0 / max(turn, 1e-3))
                return worst
            for e in s['events']:
                if not e['scare'] or not any(b['do'] in ('figure', 'dark') or (b['do'] == 'sfx' and b['name'] in loud) for b in e['beats']):
                    continue
                for at in (e['at'], e['alt']):
                    self.assertGreater(tightest(at - 25, at + 90), 45.0, '%s at %s' % (s['id'], at))

    def test_it_is_quiet_before_a_scare(self):
        """Nothing said in the four seconds before a figure, a sting or the lights (at 100 km/h): the silence is half of it."""
        for _c, s in STAGES:
            for place in ('at', 'alt'):
                ev = sorted((e[place] if e[place] is not None else e['at'], n) for n, e in enumerate(s['events'])
                            if isinstance(e['at'], (int, float)))
                for (a, i), (b, k) in zip(ev, ev[1:]):
                    e, nxt = s['events'][i], s['events'][k]
                    if not nxt['scare'] or not any(x['do'] in ('figure', 'dark') for x in nxt['beats']):
                        continue
                    said = sum(storyscript.seconds(x['text']) for x in e['beats'] if x['do'] == 'say')
                    if said:
                        self.assertGreater((b - a) / (100 / 3.6) - said, 2.0, (s['id'], place, a, b))

    def test_everything_said_on_a_stage_is_heard(self):
        """At the pace the field is set for, no line waits so long for the ones before it that it is left out (story.LATE_S), or comes
        far from its place on the road."""
        for _c, s in STAGES:
            r = story.routes()[s['stageId']]
            v = r['lengthM'] / (storybots.reference_ms(s['id'], r['modelS']) / 1000.0 * storybots.USUAL)
            for place in ('at', 'alt'):
                for flags in ({}, dict.fromkeys(story.ASKED, True)):
                    free = 0.0
                    for at, e in sorted(((e[place] if e[place] is not None else e['at'], e) for e in s['events']
                                         if isinstance(e['at'], (int, float)) and story.when(e['when'], flags)), key=lambda x: x[0]):
                        for b in e['beats']:
                            if b['do'] == 'wait':
                                free = max(free, at / v) + b['s']
                            elif b['do'] == 'say' and story.when(b.get('when'), flags):
                                free = max(free, at / v)
                                self.assertLess(free - at / v, 8.0, (s['id'], at, b['text']))
                                free += storyscript.seconds(b['text'])

    def test_the_cars_going_past_are_numbered_in_order(self):
        """Daniel is car 1 on the last night: number 2 goes past first (told once it is known where he is), the player's last."""
        nos = []
        for c in storyscript.CHAPTERS:
            for part in [c['open']] + [s.get(k) or [] for s in c['stages'] for k in ('before', 'after')] + [c.get('end_past') or []]:
                nos += [b['car'] for b in part if b['do'] == 'card' and b['kind'] == 'count']
        nos.remove(2)
        self.assertEqual(nos, sorted(set(nos)))
        self.assertEqual((nos[-1], 1 in nos), (storybots.LAST_CAR, False))

    def test_the_lines_to_record(self):
        lines = storyscript.lines()
        ids = [x['id'] for x in lines]
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:
            self.assertRegex(i, r'^[a-z0-9]+(-[a-z0-9]+)*$')
        self.assertFalse([x for x in lines if x['who'] in ('q', 'a')], 'the interview is typed, never heard')

    def test_no_dashes_nor_symbols_the_game_cannot_draw(self):
        ok = re.compile(r'^[\x20-\x7e\u00a0-\u017f\u2013\u2018\u2019\u201c\u201d]*$')
        for where, b in self.beats():
            for k in ('text', 'words', 'big', 'small'):
                if isinstance(b.get(k), str):
                    self.assertRegex(b[k], ok, where)


# ---------------------------------------------------------------------- played

    def test_every_stage_is_one_the_game_has(self):
        """Chapter 1 named its two "BolleneShort2" and "...Short3": the game calls them Cut2 and Cut3, and crashed at DRIVE as it
        picked the tyres for a stage it had no row for (28 Dec 2026). The site's list has the game's ids, and each one's name."""
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(root, 'server', 'src', 'stages.js'), encoding='utf-8') as f:
            have = {k: v or w for k, v, w in re.findall(r"""^\s+(\w+): (?:'([^']+)'|"([^"]+)"),""", f.read(), re.M)}
        self.assertGreater(len(have), 40)
        for c in storyscript.CHAPTERS:
            for s in c['stages']:
                self.assertIn(s['stageId'], have, s['id'])
                self.assertEqual(story.routes()[s['stageId']]['menuName'], have[s['stageId']], s['id'])


class Played(unittest.TestCase):
    def test_driving_past_everybody(self):
        g = Game()
        g.play()
        st = g.story
        self.assertEqual(st.data['endings'], ['past'])
        self.assertEqual(st.stops(), (0, 4))
        self.assertEqual({k: st.flags.get(k) for k in story.ASKED}, {'lasse': False, 'signe': False, 'helen': False, 'you': False})
        self.assertEqual(g.look(), 'over')
        self.assertEqual(g.drive_target, 'daily', 'the dailies judged again')
        self.assertEqual({'front', 'warning', 'scene', 'stage', 'table', 'over'} - g.pages, set())
        self.assertEqual(sorted(st.data['results']), sorted(s['id'] for _c, s in STAGES))
        self.assertEqual(st.data['results']['c7s1']['how'], 'crash')
        self.assertIsNotNone(st.data['results']['c4s2']['board'], 'how the board was driven past is known')

    def test_stopping_for_everybody(self):
        g = Game()
        g.play(stops=('c2s1', 'c4s2', 'c5s2', 'c5s1', 'c7s2', 'c6s2', 'c3s2', 'c1s2'))
        st = g.story
        self.assertEqual(st.data['endings'], ['stopped'])
        self.assertEqual(st.stops(), (4, 4))
        for sid in ('c2s1',):
            r = st.data['results'][sid]
            self.assertTrue(r['helped'])
            self.assertGreater(r['stood'], 1.4)

    def test_the_time_stood_helping_is_given_back(self):
        a, b = Game(), Game()
        a.play(to='c2s1:after')
        b.play(stops=('c2s1',), to='c2s1:after')
        ta, tb = (g.story.data['results']['c2s1']['ms'] for g in (a, b))
        self.assertAlmostEqual(ta, tb, delta=2500)
        self.assertTrue(b.story.data['results']['c2s1']['helped'])

    def test_every_scene_watched(self):
        g = Game()
        t = g.t
        g.play(how='watch', answer=1)
        self.assertGreater(g.t - t, 60 * 50, 'an hour and more of it')
        self.assertTrue(g.story.flags.get('form_no'))

    def test_scares_off_and_soft(self):
        for scares in ('off', 'soft'):
            g = Game(scares=scares)
            seen, dark = [], []

            def look(g, run, s):
                w = storyworld.world(g.story)
                if w:
                    seen.extend(f['key'] for f in w['figs'])
                    if not run.held:
                        dark.append(w['dark'])
            st = g.story
            st.data['warned'] = True
            for c, s in STAGES:
                if s['id'] in ('c7s1', 'c7s2'):
                    continue
                st.go(s['id'] + ':stage')
                g.drive(frames=look)
                g.leave()
                st.scene = None
            stings = [x for x in g.sound.said if x[0] == 'sfx' and x[1] in story.STING and x[1] != 'knock1']
            if scares == 'off':
                self.assertEqual(stings, [])
                self.assertLess(max(dark), 0.6)
                self.assertTrue(seen, 'the ones the story needs are there')
            else:
                self.assertTrue(stings and all(x[2] < 0.5 for x in stings))
                self.assertLess(max(dark), 0.6)

    def test_words_on_the_start_line_go_on_over_the_start(self):
        g = Game()
        st = g.story
        st.go('c1s1:stage')
        said = []
        g.drive(frames=lambda g, run, s: said.append(run.now_line['text']) if run.now_line and said[-1:] != [run.now_line['text']] else None, until=400)
        first = [e for e in storyscript.stage('c1s1')[1]['events'] if e['at'] == 'line'][0]['beats']
        self.assertEqual(said[0], [b for b in first if b['do'] == 'say'][0]['text'])
        self.assertEqual(said.count(said[0]), 1)

    def test_a_restart_begins_again_with_the_other_place(self):
        g = Game()
        st = g.story
        st.go('c1s2:stage')
        run = g.drive(until=900)
        coin = run.coin
        f = Frame(t=g.t, packet=0, clock_ms=0, x=run.route.start[0], z=run.route.start[1], speed=0.0, car=run.ch['car'], track=run.ch['track'])
        st.feed(f, g.t)
        self.assertEqual((run.coin, run.s, run.queue), (not coin, 0.0, []))
        self.assertFalse(any(e['done'] for e in run.events))

    def test_leaving_a_stage_counts_for_nothing(self):
        g = Game()
        st = g.story
        st.go('c1s1:stage')
        g.drive(until=1500)
        g.leave()
        self.assertIsNone(st.run)
        self.assertEqual((st.data['at'], st.data['results']), ('c1s1:stage', {}))
        self.assertEqual(g.drive_target, 'daily')
        g.ig.mem('story')['in'] = st.data['warned'] = True
        self.assertEqual(g.look(), 'stage')

    def test_another_drive_takes_over(self):
        g = Game()
        g.story.go('c1s1:stage')
        g.drive(until=500)
        g.drive_target = 'league'
        g.story.feed(None, g.t)
        self.assertIsNone(g.story.run)
        self.assertEqual(g.drive_target, 'league')

    def corner(self, pedal=None, stop_at=None, stood=6.0):
        """Chapter 7's last corner. -> what is said from 6,200 m on [(m, who, words)], where the picture went, what was heard after it,
        the run."""
        g = Game()
        g.story.go('c7s1:stage')
        said, black = [], []

        def look(g, run, s):
            if run.now_line and s > 6200 and said[-1:] != [run.now_line]:
                said.append(run.now_line)
                said_at.append((round(run.s), run.now_line['who'], run.now_line['text']))
            if run.dark()[0] >= 1.0 and not black:
                black.append((run.s, len(g.sound.said)))
        said_at = []
        run = g.drive(100.0, frames=look, hz=20, pedal=pedal, stop_at=stop_at, stood=stood)
        return said_at, black[0][0], [x[1] for x in g.sound.said[black[0][1] - 4:] if x[0] == 'sfx'], run

    def test_the_brakes_that_are_not_there(self):
        """Whoever does as they are told, and brakes, finds out by it: the picture is gone before the car slows, the rest of it is in the
        dark. Nobody is left standing before the corner with nothing happening."""
        words = ['There she is. Brake, Dan.', "I am braking! There's nothing there!", 'Go left! Left!']
        for what, pedal, first, last in (
                ('at the word', lambda s: (100.0, 0.8 if s > 6880 else 0.0), 6880, 6890),
                ('on it already, coming in', lambda s: (60.0, 0.5 if s > 6700 else 0.0), 6845, 6850),
                ('off the gas, to a crawl', lambda s: (max(6.0, 100.0 - max(0.0, s - 6830) / 1.2), 0.0), 6915, 6930),
                ('late, between the two lines', lambda s: (100.0, 1.0 if s > 6990 else 0.0), 6990, 7000),
                ('never', lambda s: (100.0, 0.0), 7075, 7080)):
            said, black, heard, run = self.corner(pedal)
            self.assertEqual(run.ended, 'crash', what)
            self.assertTrue(first <= black <= last, (what, black))
            self.assertEqual([t for _m, _w, t in said][-3:], words, what)
            self.assertEqual([x for x in heard if x == 'crash'], ['crash'], what)
            if first < 6950:
                self.assertEqual(heard[-2:], ['pedal', 'crash'], what)
        self.assertGreater(len([1 for _m, w, _t in said if w == 'gareth']), 2)

    def test_stopped_before_the_corner(self):
        said, black, _heard, run = self.corner(stop_at=6500, stood=20.0)
        self.assertEqual([t for _m, _w, t in said].count("Not here, Dan. It's up there, over the crest."), 1)
        self.assertEqual((run.ended, black >= 7075), ('crash', True))
        self.assertNotIn("Not here, Dan. It's up there, over the crest.", [t for _m, _w, t in self.corner(lambda s: (100.0, 0.0))[0]])

    def test_the_pedal_means_nothing_anywhere_else(self):
        for sid in ('c4s2', 'c6s2'):
            g = Game()
            g.story.go(sid + ':stage')
            run = g.drive(100.0, pedal=lambda s: (60.0, 1.0) if 6800 < s < 7200 else (100.0, 0.0))
            self.assertEqual(run.ended, 'finished', sid)

    def test_who_has_the_scares_off_is_not_told_of_what_they_never_saw(self):
        for scares, seen in (('full', True), ('soft', True), ('off', False)):
            g = Game(scares=scares)
            g.story.go('c4s2:stage')
            said = []
            g.drive(frames=lambda g, run, s: said.append(run.now_line['text']) if run.now_line else None, until=7700)
            on_crest = {t for t in said if t.startswith('There was somebody on the crest')}
            self.assertEqual(len(on_crest), 1, scares)
            self.assertEqual('all year' in on_crest.pop(), seen, scares)

    def test_1993_went_as_it_went(self):
        """The words say eleven seconds behind, then won: no table says anything else, however slowly it is driven."""
        g = Game()
        st = g.story
        st.data['warned'] = g.ig.mem('story')['in'] = True
        st.go('c6s1:stage')
        g.drive(60.0)
        g.leave()
        self.assertIsNone(st.wants_table())
        st.scene = None
        st.go('c6s2:stage')
        self.assertNotIn('AFTER STAGE', json.dumps(ig_story.stage(g.ig)))
        g.drive(60.0)
        g.leave()
        self.assertEqual((st.wants_table(), st.data['at']), (None, 'c6s2:after'))
        st.go('c5s2:stage')                          # (anywhere else, the rally's table is there)
        st.data['results']['c5s1'] = {'how': 'finished', 'ms': 400000, 'level': 'normal', 'cal': 1.0}
        self.assertIn('AFTER STAGE 1', json.dumps(ig_story.stage(g.ig)))

    def test_carrying_on_without_driving(self):
        g = Game()
        st = g.story
        st.data['warned'] = True
        g.click('go')
        n = 0
        while not st.over():
            n += 1
            self.assertLess(n, 120)
            v = g.look()
            if v == 'scene':
                g.scene('skip')
            elif v == 'table':
                g.click('on')
            else:
                g.click('pass')
                g.ig.yes()
        self.assertEqual(st.data['endings'], ['past'])

    def test_a_chapter_again_as_it_was(self):
        g = Game()
        g.play(stops=('c2s1',))
        st = g.story
        self.assertTrue(st.flags['lasse'])
        st.replay('c2')
        self.assertNotIn('lasse', st.flags)
        self.assertEqual(st.data['at'], 'c2:open')
        self.assertEqual(sorted(st.data['results']), ['c1s1', 'c1s2'])
        self.assertTrue(st.reached('c7'), 'the later ones stay open')

    def test_the_last_road_again(self):
        g = Game()
        g.play()
        g.click('last')
        g.play(stops=('c7s2',))
        self.assertEqual(g.story.data['endings'], ['past', 'stopped'])
        self.assertIn('both ends', json.dumps(ig_story.page(g.ig)))

    def test_it_is_kept(self):
        g = Game()
        g.play(to='c3s1:stage')
        again = story.Story(g, path=g.story.path, sound=Quiet())
        self.assertEqual(again.data['at'], 'c3s1:stage')
        self.assertEqual(again.flags, g.story.flags)
        with open(g.story.path, 'w') as f:
            f.write('{broken')
        self.assertEqual(story.Story(g, path=g.story.path, sound=Quiet()).data['at'], story.STEPS[0][0])

    def test_chapters_settings_and_credits(self):
        g = Game()
        g.play(to='c3s1:stage')
        for v in ('chapters', 'settings', 'credits'):
            g.click('view', v)
            self.assertEqual(g.look(), v)
        g.click('set', 'scares=off')
        g.click('vol', 'music=40')
        self.assertEqual((g.story.opts['scares'], g.story.opts['music']), ('off', 40))
        g.click('set', 'scares=nonsense')
        self.assertEqual(g.story.opts['scares'], 'off')


# ---------------------------------------------------------------------- the rivals
class Rivals(unittest.TestCase):
    def test_forty_three_at_the_start(self):
        self.assertEqual(len(storybots.CREWS) + 1, storybots.FIELD)
        self.assertEqual(len(storybots.CREWS_93), 41)          # (Owen and forty; Alastair the forty-second: 41 went past)
        names = [c[0] for c in storybots.CREWS + storybots.CREWS_93]
        self.assertEqual(len(names), len(set(names)))

    def test_who_signed_in_1993(self):
        """Forty-one crews went past Owen Pryce and forty-one signed, in the order they went past: who drove, and nobody else."""
        signed = storybots.SIGNED_93
        self.assertEqual((len(signed), len(set(signed)), signed[:2]), (41, 41, ('Alastair Kerr', 'Lasse Ek')))
        self.assertEqual(set(signed) - {'Alastair Kerr'}, {c[0] for c in storybots.CREWS_93} - {'Owen Pryce'})
        self.assertFalse(set(signed) & set(storybots.WITNESSED_93), 'Roland Brandt and the doctor drove nothing')
        self.assertEqual((signed.index('Wyn Probert') + 1, signed.index('Bob Marsh') + 1), (30, 40))        # (DI Vaughan's father, and Helen's)
        self.assertNotIn('Brandt', ' '.join(t for _d, _h, t in cinesets.STATEMENT))
        out = [x['driver'] for x in storybots.times('c6s2', 300, 'normal', 1.0) if x['ms'] is None]
        self.assertEqual(out, ['Owen Pryce'], 'they all finished it')

    def test_the_last_night_adds_up(self):
        """As many cars behind Daniel as went past Owen; the player's is the last of them, the forty-second on the road."""
        for sid in ('c4s2', 'c5s1', 'c5s2', 'c7s1'):
            out = {x['driver'] for x in storybots.times(sid, 300, 'normal', 1.0) if x['ms'] is None}
            self.assertEqual(out, {'Mikko Aaltola', storybots.STOPPED_FOR_SIGNE}, sid)
        self.assertFalse([x for x in storybots.times('c4s1', 300, 'normal', 1.0) if x['ms'] is None])
        still = len(storybots.CREWS) - 2
        self.assertEqual((1 + still + 1, storybots.LAST_CAR), (42, 42))               # (Daniel, the others, the player)
        self.assertEqual(storybots.LAST_CAR - 1, len(storybots.SIGNED_93))
        g = Game()
        self.assertIn('"41"', json.dumps(ig_story.data_card(g.story, 'end')))
        card = json.dumps(ig_story.card(g.ig, g.story, {'kind': 'entry'}))
        for t in ('"40"', '"41"', '"42"', 'Alun Prosser', 'Graham Tilley', 'A Player'):
            self.assertIn(t, card)

    def test_the_same_times_every_time(self):
        a = storybots.times('c1s1', 300, 'normal', 1.0)
        self.assertEqual(a, storybots.times('c1s1', 300, 'normal', 1.0))
        self.assertNotEqual(a, storybots.times('c1s2', 300, 'normal', 1.0))

    def test_the_field_comes_to_the_player(self):
        """A slow driver and a quick one, each consistent: both about tenth on normal after the first rally."""
        for k in (0.9, 1.0, 1.35):
            cal, model = 1.0, 300.0
            for n, sid in enumerate(('c1s1', 'c1s2', 'c2s1', 'c2s2', 'c3s1', 'c3s2')):
                ms = storybots.reference_ms(sid, model) * storybots.USUAL * k
                cal = storybots.calibrate(cal, sid, model, 'normal', ms, n == 0)
            others = [x['ms'] for x in storybots.times('c3s2', model, 'normal', cal) if x['ms']]
            pos = 1 + sum(1 for x in others if x < ms)
            self.assertTrue(4 <= pos <= 20, (k, cal, pos))

    def test_harder_is_quicker(self):
        t = [min(x['ms'] for x in storybots.times('c1s1', 300, lv, 1.0) if x['ms']) for lv in ('easy', 'normal', 'hard')]
        self.assertEqual(t, sorted(t, reverse=True))

    def test_what_the_story_says_happened(self):
        by = {x['driver']: x for x in storybots.times('c4s2', 300, 'normal', 1.0)}
        self.assertIsNone(by['Mikko Aaltola']['ms'])
        self.assertIsNone({x['driver']: x for x in storybots.times('c6s2', 300, 'normal', 1.0)}['Owen Pryce']['ms'])


# ---------------------------------------------------------------------- the road
class World(unittest.TestCase):
    def run_of(self, sid):
        g = Game()
        g.story._under_way(sid)
        g.story.run.was_on = True
        return g, g.story.run

    def test_figures_are_near_the_road_and_face_the_right_way(self):
        for _c, s in STAGES:
            g, run = self.run_of(s['id'])
            for fig in run.figs:
                d = storyworld.figure(run, fig)
                x, y, tx, ty = storyworld._at(run, fig['s'])
                off = math.dist((d['x'] / 100, d['y'] / 100), (x, y))
                self.assertAlmostEqual(off, abs(fig['off']), delta=0.05)
                self.assertTrue(d['parts'], fig['kind'])
                self.assertLess(len(json.dumps(d)), 6000)
                if fig['kind'] == 'face':                    # (looking back down the road at the car)
                    a = math.radians(d['parts'][0]['yaw'] - storyworld.FACES)
                    self.assertLess(math.cos(a) * tx + math.sin(a) * ty, -0.99)

    def test_nothing_the_car_can_hit_is_said_to_be_solid(self):
        with open(os.path.join(os.path.dirname(story.__file__), '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'story.lua'), encoding='utf-8') as f:
            lua = f.read()
        self.assertIn('SetActorEnableCollision(false)', lua)
        for name in storyworld.WINTER + storyworld.AUTUMN + storyworld.SUMMER:
            self.assertRegex(lua, r'\b%s = person\(' % name)

    def test_who_holds_the_board_is_who_the_story_says(self):
        for sid, name in storyworld.PERSON.items():
            _g, run = self.run_of(sid)
            d = storyworld.figure(run, next(f for f in run.figs if f['kind'] == 'board' and f['keep']))
            self.assertEqual([p['sk'] for p in d['parts'] if p['m'] == 'sk'], list(cinesets.LOOKS[name]), sid)
            self.assertEqual(len({(p['x'], p['y'], p['yaw']) for p in d['parts'] if p['m'] == 'sk'}), 1)
            self.assertIn('SOS', [p.get('text') for p in d['parts']])

    @unittest.skipUnless(shutil.which('lua') or shutil.which('texlua'), 'no Lua here')
    def test_story_lua_with_a_made_up_game(self):
        here = os.path.dirname(os.path.abspath(__file__))
        mod = os.path.join(here, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'story.lua')
        r = subprocess.run([shutil.which('lua') or shutil.which('texlua'), os.path.join(here, 'test_mod_story.lua'), mod],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()[-2:]), (0, 'ok'), r.stdout + r.stderr)

    def test_the_car_left_in_the_snow_is_at_the_same_place_both_ways(self):
        places = []
        for sid, kind in (('c2s1', 'car'), ('c2s2', 'cardead')):
            _g, run = self.run_of(sid)
            fig = next(f for f in run.figs if f['kind'] == kind)
            d = storyworld.figure(run, fig)
            places.append((d['x'] / 100, d['y'] / 100))
        self.assertLess(math.dist(*places), 12.0)

    def test_no_word_to_the_mod_off_the_story(self):
        g = Game()
        self.assertIsNone(storyworld.world(g.story))


class Live(unittest.TestCase):
    """The scenes played in the game's own engine (cinesets.py, the mod's cine.lua)."""

    def beats(self):
        for c in storyscript.CHAPTERS:
            for part in [c['open'], c.get('end_stopped') or [], c.get('end_past') or []] + [s.get(k) or [] for s in c['stages'] for k in ('before', 'after')]:
                yield part

    def test_every_place_is_a_set_with_its_cues_and_shots(self):
        """Each place of the story is built in the engine; what the script asks of it is there; who speaks there is seen."""
        voices = {'danv', 'avatv', 'q', 'a', 'control'}
        ways = ({}, {'form_no': True}, dict.fromkeys(('lasse', 'signe', 'helen', 'you', 'form_yes', 'board_yes'), True))
        for part, flags in [(p, f) for p in self.beats() for f in ways]:
            here, cues = None, []
            for b in [b for b in part if story.when(b.get('when'), flags)]:
                if b['do'] == 'pic':
                    here, cues, name = cinesets.get(b['name']), [], b['name']
                    self.assertEqual(here is None, b['name'] == 'black', b['name'])
                elif b['do'] == 'title':
                    here = None
                elif b['do'] in ('cue', 'cut'):
                    self.assertIsNotNone(here, b)
                    self.assertIn(b['name'], here['moves' if b['do'] == 'cue' else 'named'])
                    cues += [b['name']] if b['do'] == 'cue' else []
                elif b['do'] == 'say' and here is not None and b['who'] not in voices and not b.get('radio') and name != 'w93_crest':     # (he tells it over that one)
                    self.assertTrue(b['who'] in here['by'] or b['who'] in cinesets.cued(here, cues)[2], (b['who'], b['text']))
        for c in storyscript.CHAPTERS:
            self.assertIsNotNone(cinesets.get(c['pic']), c['id'])

    def test_the_sets_are_whole(self):
        for name in cinesets.SETS:
            s = cinesets.get(name)
            json.dumps(s)                              # (it goes to the mod as it is)
            people, cars = {p['id']: p for p in s['people']}, {c['id'] for c in s['cars']}
            self.assertEqual(len(people), len(s['people']), name)
            for p in s['people']:
                self.assertTrue(p['wear'] and p['anim'], p['id'])
            for part in s['parts']:
                self.assertIn(part.get('with'), [None] + list(people), name)
            for steps in s['moves'].values():
                for step in steps:
                    if step.get('who'):
                        self.assertIn(step['who'], people, name)
                    if step.get('car'):
                        self.assertIn(step['car'], cars, name)
                    if step.get('shot'):
                        self.assertIn(step['shot'], s['named'], name)
            self.assertGreaterEqual(len(s['wides']), 2, name)
            close = [k for v in s['by'].values() for k in (v if isinstance(v, list) else [v])]
            self.assertTrue(set(s['by']) <= set(storyscript.CAST), name)
            for k in s['wides'] + close + list(s['named'].values()):
                self.assertGreater(math.dist(k['from'], k['look']), 0.5, name)
                for p in people.values():              # (the camera never in somebody's face)
                    if not p.get('gone') and not p.get('roll') and abs(p.get('z', 0.0) + 1.5 - k['from'][2]) < 0.5:
                        self.assertGreater(math.dist(k['from'][:2], (p['x'], p['y'])), 0.45, (name, p['id'], k['from']))

    def test_who_speaks_is_seen(self):
        f = cinesets.Film([dict(do='pic', name='black'), dict(do='pic', name='mc_service')])
        self.assertEqual((f.name, f.on), ('mc_service', False))       # (built behind what comes before it)
        s, first = cinesets.get('mc_service'), f.state()['cam']['n']
        f.says('gareth')                                              # (not on the page yet: no cut)
        self.assertEqual(f.state()['cam']['n'], first)
        f.to('mc_service')
        f.says('signe')
        self.assertIn(f.state()['cam']['from'], [k['from'] for k in s['by']['signe']])
        n, was = f.state()['cam']['n'], f.state()['cam']['from']
        f.says('signe')
        self.assertEqual(f.state()['cam']['n'], n)                    # (still her: no cut)
        f.says('danv')
        self.assertIn(f.state()['cam']['from'], [w['from'] for w in s['wides']])
        f.says('signe')
        self.assertNotEqual(f.state()['cam']['from'], was)            # (her other shot, this time)
        f.cue('signe goes')                                           # (she walks off, seen from behind him...)
        self.assertEqual(f.state()['cam']['from'], s['named']['go']['from'])
        self.assertTrue(next(p for p in f.state()['people'] if p['id'] == 'signe')['go'])
        f.says('danv')
        self.assertEqual(f.state()['cam']['from'], s['named']['go']['from'])      # (...for as long as is spoken over it)
        f.says('gareth')
        self.assertEqual(f.state()['cam']['from'], s['by']['gareth']['from'])
        f.to(None)
        self.assertFalse(f.on)

    def test_the_set_built_ahead_is_the_one_needed(self):
        g = Game()
        beats = next(s for _c, s in STAGES if s['id'] == 'c2s1')['after']
        for flag, name in ((True, 'se_saved'), (False, 'se_road')):
            g.story.flag('lasse', flag)
            self.assertEqual(story.Scene(g.story, beats, 'x').film.name, name)

    def test_people_come_and_go_by_the_script(self):
        s = cinesets.get('wa_service')
        self.assertTrue(next(p for p in s['people'] if p['id'] == 'signe')['gone'])
        people = {p['id']: p for p in cinesets.cued(s, ['signe comes'])[0]}
        self.assertFalse(people['signe']['gone'])
        self.assertTrue({p['id']: p for p in cinesets.cued(s, ['signe comes', 'signe is gone'])[0]}['signe']['gone'])
        self.assertTrue(next(p for p in s['people'] if p['id'] == 'signe')['gone'], 'the set itself is left as it was')

    def test_the_page_is_clear_only_once_the_set_stands(self):
        g = Game()
        st = g.story
        st.play()
        while not (st.scene.film.on and st.scene.line):
            st.scene.next()
        ig = g.ig
        for cine, live in (('', False), ('building', False), ('failed mc_service', False), ('on mc_service', True)):
            ig.cine_seen = lambda c=cine: ingameapp.InGameApp.cine_seen(type('I', (), {'cine': c, '_film': lambda s: st.scene.film})())
            self.assertEqual(ig.cine_seen(), live, cine)
            page = json.dumps(ig_story.scene(ig))
            self.assertEqual('story-mc_service' in page, not live, cine)

    def test_a_scene_waits_for_its_place_to_be_seen(self):
        """After the crash, and after the last stage, the scene begins while the game still loads its menu: its first words were
        said over the game's logo (28 Dec 2026)."""
        def lines(cine, seconds, seen=lambda n: False):
            g = Game()
            st, ig = g.story, g.ig
            st.go('c7s1:after')
            st.play()
            ig.cine, n, got = cine, 0, []
            ig.cine_seen = lambda: seen(n)
            while n < seconds * 10:
                n += 1
                g.t += 0.1
                st.tick(ig, g.t)
                if st.scene.line and st.scene.line not in got:
                    got.append(st.scene.line)
            return len(got)
        self.assertEqual(lines('building', 40), 1, 'its first words wait with it, on its photograph')
        self.assertGreater(lines('building', 40, lambda n: n > 80), 3, 'seen after 8 s: it goes on')
        self.assertGreater(lines('building', 90), 1, 'not for ever')
        self.assertGreater(lines('failed wreck', 12), 1, 'no set to come: played over its photographs')
        self.assertGreater(lines('off', 14), 1, 'nor where nothing is said of one')

    def test_the_times_before_a_stage_are_without_it(self):
        g = Game()
        g.play(to='c1s2:after')                      # (both of the chapter's stages driven)
        first, both = g.story.table('c1', 'c1s1'), g.story.table('c1')
        self.assertNotEqual(first[0]['ms'], both[0]['ms'])
        g.story.data['shown'] = 'c1s2'
        g.story.drive_again()
        page = json.dumps(ig_story.stage(g.ig))      # (DRIVE IT AGAIN: "after stage 1" had both in it)
        self.assertIn('AFTER STAGE 1', page)
        self.assertIn(ig_story.fmt_ms(first[0]['ms'], 1), page)
        self.assertNotIn(ig_story.fmt_ms(both[0]['ms'], 1), page)

    def test_words_over_the_picture_are_on_a_dark_strip(self):
        g = Game()
        st = g.story
        st.go('c5:open')
        st.play()
        st.scene.skip()                              # (to the question in it: white words, over a lit table and its papers)
        self.assertTrue(st.scene.ask)
        dark = '"bg": "000000", "a": 0.62'
        for live in (True, False):
            g.ig.cine_seen = lambda: live
            self.assertEqual(dark in json.dumps(ig_story.scene(g.ig)), live)
        st.scene.answer('yes')
        while not st.scene.line:
            st.scene.next()
        g.ig.cine_seen = lambda: True
        self.assertIn(dark, json.dumps(ig_story.scene(g.ig)))

    def test_the_last_stage_says_whose_place_it_is(self):
        g = Game()
        for at, words, pic in (('c7s1:stage', "You're the first car on the road", 'story-wreck'), ('c7s2:stage', "You're the last car on the road", 'story-road42')):
            g.story.go(at)
            page = json.dumps(ig_story.stage(g.ig))
            self.assertIn(words, page)
            self.assertIn(pic, page)

    def test_the_front_and_the_end_have_a_set_behind_them(self):
        g = Game()
        ig, st = g.ig, g.story
        look = type('I', (), {'cine': '', 'app': g, 'tab': 'story', 'shown': True, 'prep': None, 'mem': lambda s, k: ig.mem(k),
                              '_film': ingameapp.InGameApp._film, '_cine': ingameapp.InGameApp._cine, 'cine_seen': ingameapp.InGameApp.cine_seen})()
        g.story = st
        self.assertEqual(look._cine()['key'], 'cover')
        self.assertIn('story-cover', json.dumps(ig_story.page(look)))
        look.cine = 'on cover'                       # (it stands: its photograph gone from the page, the words shaded)
        page = json.dumps(ig_story.page(look))
        self.assertNotIn('story-cover', page)
        self.assertIn('story-shade', page)
        self.assertTrue(ig_story.no_bar(look))
        self.assertEqual(look._cine()['cam']['n'], look._cine()['cam']['n'])      # (one shot: no cuts while it is read)
        look.tab = 'home'
        self.assertIsNone(look._cine())
        look.tab = 'story'
        ig.mem('story')['view'] = 'settings'
        self.assertIsNone(look._cine())
        ig.mem('story')['view'] = None
        for you, name in ((True, 'dawn'), (False, 'road42')):
            st.data.update(at='end', far=len(story.STEPS), warned=True)
            st.scene, ig.mem('story')['in'] = None, True
            st.flag('you', you)
            self.assertEqual((ig_story._view(look), look._cine()['key']), ('over', name))

    def test_nobody_folds_their_arms_but_behind_the_board(self):
        """The game's folded arms don't fit the story's people: their hands stop short of them. Who holds the board needs them so, and
        their hands kept up (hands.lua); everybody else has something else to do with theirs."""
        folded = ('ArmCrossed', 'HandsPocket/01/Idle/AS_Idle_01')
        self.assertTrue(all(cinesets.ACT[k] == cinesets.ACT['hold'] for k, v in cinesets.ACT.items() if any(x in v for x in folded)))
        holders = set()
        for name in cinesets.SETS:
            s = cinesets.get(name)
            boards = {p.get('with') for p in s['parts']} - {None}
            for p in s['people']:
                self.assertEqual((p['anim'] == cinesets.ACT['hold'], bool(p.get('board'))), (p['id'] in boards,) * 2, (name, p['id']))
            for steps in s['moves'].values():
                self.assertFalse([x for x in steps if 'hold' in (x.get('act'), x.get('then'))], name)
            holders |= {(name, w) for w in boards}
            # (over the hands behind it, 1.09 to 1.36 m, and under the chin, 1.44: measured in the game's own pictures)
            for b in [p for p in s['parts'] if p.get('with') and p['m'] == 'block' and p['s'][1] > 0.6]:
                self.assertTrue(b['z'] - b['s'][2] / 2 < 1.09 and 1.36 < b['z'] + b['s'][2] / 2 < 1.44, (name, b['z']))
        self.assertEqual(holders, {('wa_crest', 'signe'), ('w93_crest', 'gareth93'), ('end_crest', 'gareth'), ('cover', 'gareth')})
        up = storyworld.BOARD_UP / 100.0
        self.assertTrue(up - 0.22 < 1.09 and 1.36 < up + 0.22 < 1.44, 'on the stages too')

    def test_two_of_them_at_the_same_are_not_together(self):
        for name in cinesets.SETS:
            seen = [(p['anim'], p['at']) for p in cinesets.get(name)['people']]
            self.assertEqual(len(seen), len(set(seen)), name)

    @unittest.skipUnless(shutil.which('lua') or shutil.which('lua5.4'), 'no Lua here')
    def test_hands_lua_with_made_up_people(self):
        here = os.path.dirname(os.path.abspath(__file__))
        r = subprocess.run([shutil.which('lua') or shutil.which('lua5.4'), os.path.join(here, 'test_mod_hands.lua'),
                            os.path.join(here, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'hands.lua')], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()[-2:]), (0, 'ok'), r.stdout + r.stderr)

    def test_cine_lua_with_a_made_up_game(self):
        lua = shutil.which('lua') or shutil.which('lua5.4')
        if not lua:
            self.skipTest('no Lua here')
        here = os.path.dirname(os.path.abspath(__file__))
        r = subprocess.run([lua, os.path.join(here, 'test_mod_cine.lua'), os.path.join(here, '..', '..', 'mod', 'ACRDailyGhosts', 'Scripts', 'cine.lua')],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()[-2:]), (0, 'ok'), r.stdout + r.stderr)


class Sounds(unittest.TestCase):
    def test_music_fades_over_and_effects_close(self):
        said, now = [], [0.0]

        def mci(cmd, want=False):
            said.append(cmd)
            return ('stopped' if 'mode' in cmd else '1000') if want else ''
        s = storysound.Sound(mci=mci, clock=lambda: now[0], threaded=False)
        a = next(n for n in ('cold', 'low') if storysound.sound_path(n)) if storysound.sound_path('cold') else None
        if a is None:
            self.skipTest('no sounds yet')
        for name in ('cold', 'low'):
            s.music(name)
            while not s.q.empty():
                s.step(s.q.get())
            for _ in range(60):
                now[0] += 0.05
                s.step()
        self.assertEqual(sum('repeat' in c for c in said), 2)
        self.assertTrue(any(c.startswith('close') for c in said), 'the first one closed once faded')
        s.sfx('phone')
        s.step(s.q.get())
        now[0] += 1.0
        s.step()
        self.assertEqual(s._sfx, {})

    def test_a_file_that_is_not_there_is_silence(self):
        s = storysound.Sound(mci=lambda c, want=False: None, threaded=False)
        s.sfx('nothing like it')
        s.step(s.q.get())
        s.music('nor this')
        s.step(s.q.get())
        self.assertIsNone(s._music)


if __name__ == '__main__':
    unittest.main()
