"""WATCH's built-in commentary (commentator.py): what the car followed does -> events (Spotter), what is said and when
(Booth: one line at a time, the important first, a cut of chat, the analyst after the lead), lines picked among those
heard least lately, the recorded bank shipped as the recorder wrote it (the user, 30 Nov 2026: "in-game built-in
commentary ... just like in FIFA/ EA FC ... ONLY IN THE WATCH MODE")."""
import json
import os
import random
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import commentator as cm

# English as recorded on this PC (a pack since 1 Dec 2026, not in git: tools/commentary/recorded/en; absent: skipped)
EN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                  'tools', 'commentary', 'recorded', 'en')


def bank_of(events):
    b = cm.Bank('xx', folder=tempfile.mkdtemp())
    for e in events:
        voice = 'colour' if e.startswith(('colour_', 'pace_', 'intro_', 'surf_', 'wx_', 'tod_', 'car_')) else 'lead'
        b.by_event[e] = [{'id': '%s%d' % (e, i), 'e': e, 'v': voice, 't': '%s line %d' % (e, i), 'f': '%s%d.mp3' % (e, i),
                          'ms': 2000} for i in range(5)]
    b.voices = {'lead': {'label': 'COMMENTARY'}, 'colour': {'label': 'ANALYSIS'}}
    return b


def day(y, m, d):
    return time.localtime(time.mktime((y, m, d, 12, 0, 0, 0, 0, -1)))


PLAIN_DAY = day(2026, 11, 18)          # (a Wednesday in November: no season, no special day)

ALL = ['laugh_lead', 'laugh_colour'] + list(cm.PRIO) + [ev for v in cm.FOLLOW.values() for ev, _c in v] + \
    ['filler_drive', 'colour_chat', 'colour_studio', 'colour_intro', 'colour_good', 'colour_bad', 'colour_finish',
     'pace_p1', 'pace_podium', 'pace_top5', 'pace_top10', 'pace_back', 'loc_wales', 'loc_generic', 'surf_gravel',
     'wx_rain', 'tod_night', 'car_groupb', 'funny_drive', 'colour_funny', 'stage_hafren_n'] + \
    sorted(set(cm.ASK.values()))


class FakePlayer:
    def __init__(self):
        self.busy, self.played, self.stops = False, [], 0

    def play(self, path, volume):
        self.busy = True
        self.played.append(os.path.basename(path))

    def stop(self):
        self.busy = False
        self.stops += 1


def car(**k):
    s = {'id': 1, 'ids': [1], 'pre': False, 'standing': False, 'progress': 0.3, 'ms': 60000, 'gap': 1000,
         'length': 10000.0, 'fin_ms': None, 'times': [300000, 310000], 'kmh': 100.0, 'dash_real': True,
         'pose': (0.0, 0.0, 0.0, 0, 0, 0), 'vy': 0.0, 'splits': [], 'place_of': lambda g: 4}
    s.update(k)
    return s


class Events(unittest.TestCase):
    def test_splits(self):
        self.assertEqual([cm.split_event(g) for g in (-2500, -300, 400, 2000, 5000, 12000, 30000)],
                         ['split_fastest_big', 'split_fastest_small', 'split_close', 'split_down_small',
                          'split_down_med', 'split_down_big', 'split_down_huge'])

    def test_finishes(self):
        board = [300000, 301500, 305000, 306000, 307000, 308000, 309000, 309500, 309800, 309900, 320000, 330000,
                 340000, 350000, 360000, 370000, 380000, 390000, 400000, 410000]
        self.assertEqual(cm.finish_event(299000, []), 'finish_first')
        self.assertEqual(cm.finish_event(299000, board), 'finish_fastest')
        self.assertEqual(cm.finish_event(300800, board), 'finish_close')
        self.assertEqual(cm.finish_event(304000, board), 'finish_podium')
        self.assertEqual(cm.finish_event(309850, board), 'finish_top10')
        self.assertEqual(cm.finish_event(325000, board), 'finish_mid')
        self.assertEqual(cm.finish_event(500000, board), 'finish_slow')

    def test_the_stage_said(self):
        ev = cm.scene_events({'track': 'Wales Hafren', 'surface': 'Gravel', 'weatherLabel': 'Light rain',
                              'startSeconds': 22 * 3600, 'car': 'Lancia Delta S4'})
        self.assertEqual(ev, ['loc_wales', 'surf_gravel', 'wx_lightrain', 'tod_night', 'carx_LanciaDeltaS4', 'car_groupb'])
        self.assertEqual([cm.car_id(n) for n in ('Lancia Delta S4 Evo2 Italtecnica', 'LanciaDeltaS4Evo2GroupS',
                                                 'Lancia Delta S4', 'FIAT 131 Abarth', 'Škoda Fabia RS Rally2', 'Tractor')],
                         ['LanciaDeltaS4Evo2', 'LanciaDeltaS4Evo2', 'LanciaDeltaS4', 'Fiat131Abarth',
                          'SkodaFabiaRSRally2', None])
        ev = cm.scene_events({'stageId': 'MonteCarloS1BolleneCut3Reverse', 'weatherGame': 'WT_BLIZZARD',
                              'startSeconds': 16 * 3600})
        self.assertEqual(ev, ['loc_montecarlo', 'stage_turini', 'wx_blizzard', 'tod_afternoon'])
        self.assertEqual(cm.scene_events({'stageId': 'AcrXsThi05FullForward'})[:2], ['loc_thierache', 'stage_erables'])
        self.assertEqual(cm.scene_events({})[0], 'loc_generic')
        self.assertEqual(cm.car_event('Skoda Fabia RS Rally2'), 'car_rally2')
        self.assertEqual(cm.car_event('Mini Cooper S 1275', 'H3'), 'car_classic')


class Spotting(unittest.TestCase):
    def setUp(self):
        random.seed(1)
        self.s = cm.Spotter()

    def run_ticks(self, frames, t0=100.0, dt=0.1):
        out = []
        for i, f in enumerate(frames):
            out += self.s.look(f, t0 + i * dt)
        return out

    def test_away_from_the_line(self):
        out = self.run_ticks([car(pre=True, progress=0.0, ms=0)] * 3 + [car(progress=0.001, ms=100)])
        self.assertIn('launch', out)

    def test_a_stop_then_moving_again(self):
        frames = [car(ms=60000 + i * 100, pose=(10.0, 0, 5.0, 0, 0, 0), kmh=0.0) for i in range(40)]
        frames += [car(ms=64000 + i * 100, pose=(10.0 + i * 3, 0, 5.0, 0, 0, 0), kmh=40.0) for i in range(1, 5)]
        out = self.run_ticks(frames)
        self.assertEqual(out.count('stop'), 1)
        self.assertIn('moving_again', out)

    def test_no_stop_when_their_data_stalls(self):
        """Their samples late (the play clock held at the newest): standing on screen, not a stop."""
        frames = [car(ms=60000, pose=(10.0, 0, 5.0, 0, 0, 0), kmh=0.0) for _ in range(50)]
        self.assertNotIn('stop', self.run_ticks(frames))

    def test_put_back_on_the_road(self):
        frames = [car(ms=60000 + i * 100, pose=(i * 2.0, 0, 0, 0, 0, 0)) for i in range(5)]
        frames.append(car(ms=60500, pose=(60.0, 0, 30.0, 0, 0, 0)))
        self.assertIn('reset', self.run_ticks(frames))

    def test_a_hit(self):
        frames = [car(ms=60000 + i * 100, kmh=120.0, pose=(i * 3.3, 0, 0, 0, 0, 0)) for i in range(5)]
        frames.append(car(ms=60500, kmh=40.0, pose=(16.6, 0, 0, 0, 0, 0)))
        self.assertIn('impact', self.run_ticks(frames))

    def test_a_hit_not_from_a_guessed_speed(self):
        frames = [car(ms=60000 + i * 100, kmh=120.0, dash_real=False, pose=(i * 3.3, 0, 0, 0, 0, 0)) for i in range(5)]
        frames.append(car(ms=60500, kmh=40.0, dash_real=False, pose=(16.6, 0, 0, 0, 0, 0)))
        self.assertNotIn('impact', self.run_ticks(frames))

    def test_a_split_just_passed_and_not_one_missed(self):
        sp = [{'ms': None, 'gap': None}, {'ms': None, 'gap': None}, {'ms': None, 'gap': None}]
        first = [{'ms': 30000, 'gap': 200}, {'ms': None, 'gap': None}, {'ms': None, 'gap': None}]
        later = [{'ms': 30000, 'gap': 200}, {'ms': 61000, 'gap': -900}, {'ms': None, 'gap': None}]
        out = self.run_ticks([car(splits=first, ms=60000), car(splits=first, ms=61100), car(splits=later, ms=61200)])
        self.assertEqual([e for e in out if e.startswith('split_')], ['split_fastest_small'])  # (the first: already passed)
        self.assertTrue(sp)

    def test_the_finish_when_the_car_on_screen_gets_there(self):
        out = self.run_ticks([car(progress=0.97, ms=298000, fin_ms=299000), car(progress=0.99, ms=298900, fin_ms=299000)])
        self.assertFalse([e for e in out if e.startswith('finish_')])
        out = self.run_ticks([car(progress=1.0, ms=299000, fin_ms=299000)], t0=101.0)
        self.assertEqual(out, ['finish_fastest'])
        self.assertEqual(self.run_ticks([car(progress=1.0, ms=299000, fin_ms=299000)], t0=102.0), [])

    def test_a_big_moment(self):
        frames = [car(ms=60000 + i * 500, gap=1000 + (0 if i < 30 else 3500), pose=(i * 10.0, 0, 0, 0, 0, 0))
                  for i in range(34)]                    # (15 s of their pace first: what's lost is beyond it)
        self.assertIn('big_moment', self.run_ticks(frames, dt=0.5))

    def test_slow_all_the_way_is_not_a_big_moment(self):
        """A driver losing 0.35 s a second to #1, all the way (3.5 s every 10 s): no "Big moment!" every 15 s (the TV
        test, 1 Dec 2026); the same loss all at once, after that steady pace: one."""
        frames = [car(ms=60000 + i * 500, gap=1000 + i * 175, pose=(i * 10.0, 0, 0, 0, 0, 0)) for i in range(120)]
        self.assertNotIn('big_moment', self.run_ticks(frames, dt=0.5))
        self.s = cm.Spotter()
        jump = [car(ms=60000 + i * 500, gap=1000 + i * 175 + (0 if i < 50 else 3500), pose=(i * 10.0, 0, 0, 0, 0, 0))
                for i in range(56)]
        self.assertEqual(self.run_ticks(jump, dt=0.5).count('big_moment'), 1)

    def test_left_standing_mid_stage_is_the_end_of_the_run(self):
        """The relay keeps a car that stopped mid-stage there, standing: "that run's over", once (the TV test, 1 Dec
        2026: "No one on the stage" instead); not for a car standing at the finish."""
        frames = [car(progress=0.12 + i * 0.0001, ms=60000 + i * 100, pose=(i * 2.0, 0, 0, 0, 0, 0)) for i in range(5)]
        frames += [car(progress=0.1205, ms=60500, standing=True)] * 60
        self.assertEqual(self.run_ticks(frames, dt=0.5).count('retired'), 1)
        # (a pause or a spin: standing a moment, then on again: no "That's the end of their run", the 2 Dec watch)
        self.s = cm.Spotter()
        moment = [car(progress=0.12 + i * 0.0001, ms=60000 + i * 100, pose=(i * 2.0, 0, 0, 0, 0, 0)) for i in range(5)]
        moment += [car(progress=0.1205, ms=60500, standing=True)] * 20
        moment += [car(progress=0.1206 + i * 0.0001, ms=60600 + i * 100, pose=(i * 2.0, 0, 0, 0, 0, 0)) for i in range(5)]
        self.assertNotIn('retired', self.run_ticks(moment, dt=0.5))
        self.s = cm.Spotter()
        done = [car(progress=0.99, ms=298000, fin_ms=299000), car(progress=1.0, ms=299000, fin_ms=299000),
                car(progress=1.0, ms=299000, fin_ms=299000, standing=True)]
        self.assertNotIn('retired', self.run_ticks(done))

    def test_in_the_air(self):
        vys = [2.0, 2.0, 1.0, -1.0, -3.0, -4.5]
        frames = [car(ms=60000 + i * 100, vy=v, kmh=120.0, pose=(i * 3.3, 0, 0, 0, 0, 0)) for i, v in enumerate(vys)]
        random.seed(3)
        self.assertIn('jump', self.run_ticks(frames))

    def test_another_driver_or_one_gone(self):
        self.s.look(car(id=1, ids=[1, 2], progress=0.5), 100.0)
        self.assertEqual(self.s.look(car(id=2, ids=[1, 2], progress=0.4), 100.1), ['switch_car'])
        self.assertEqual(self.s.look(car(id=1, ids=[1, 2], progress=0.5), 100.2), ['switch_car'])
        self.assertEqual(self.s.look(car(id=3, ids=[3], progress=0.2), 100.3), ['retired'])


class SplitFollowUps(unittest.TestCase):
    def test_no_finish_line_after_a_split(self):
        """30 Nov 2026 live: "That split is miles off." then "They'll be happy with that, I reckon." (colour_finish)."""
        self.assertEqual(cm.split_follow('split_down_huge'), 'colour_bad')
        self.assertEqual(cm.split_follow('split_down_med'), 'colour_bad')
        self.assertEqual(cm.split_follow('split_fastest_big'), 'colour_good')
        self.assertEqual(cm.split_follow('split_close'), 'colour_good')
        self.assertIsNone(cm.split_follow('split_down_small'))
        for ev in ('split_fastest_big', 'split_fastest_small', 'split_close', 'split_down_small', 'split_down_med',
                   'split_down_big', 'split_down_huge'):
            self.assertNotEqual(cm.split_follow(ev), 'colour_finish')


class JoinedMidStage(unittest.TestCase):
    """30 Nov 2026, live: "Stopped!" at every TV start and move. A car joined mid-stage is played the broadcast delay
    behind with nothing older: held on its first sample a few seconds while its clock runs, which read as a stop."""

    def drive(self, stop_after_s=None, seconds=14.0, held=True):
        from acr_daily import livelink
        d = livelink.LiveDriver(7, 'blackjack04', 'Alpine', 1)
        d.floor_ms = livelink.WATCH_DELAY_MS
        sp = cm.Spotter()
        t0, fed, said = 1000.0, 0, []
        for k in range(int(seconds * 10)):
            now = t0 + k * 0.1
            while fed <= k // 5:                     # (a batch of 5 samples every 0.5 s, as the relay sends them)
                base = 60000 + fed * 500
                pts = []
                for i in range(5):
                    ms = base + i * 100
                    run_s = (ms - 60000) / 1000.0
                    x = 1800.0 + 30.0 * (min(run_s, stop_after_s) if stop_after_s is not None else run_s)
                    pts.append([ms, x, 0.0, 0.0, 0, 0, 0])
                d.add(pts, t0 + fed * 0.5)
                fed += 1
            c, m = d.play_clock(now), d.motion(now)
            snap = {'id': 7, 'ids': [7], 'progress': 0.3, 'ms': c, 'length': 10000, 'pose': m[0] if m else None,
                    'kmh': None, 'dash_real': False, 'splits': [], 'times': [],
                    'held': cm._held_at_first(d, now) if held else False}
            said += [(round(k * 0.1, 1), e) for e in sp.look(snap, now)]
        return said

    def test_no_stop_called_while_held_on_the_first_sample(self):
        self.assertIn('stop', [e for _t, e in self.drive(held=False)], 'the bug, without the held flag')
        self.assertEqual([e for _t, e in self.drive() if e == 'stop'], [])

    def test_a_real_stop_after_joining_is_still_called(self):
        said = self.drive(stop_after_s=3.0)          # (drives 3 s from the first sample, then stands)
        self.assertIn('stop', [e for _t, e in said])
        self.assertGreater(min(t for t, e in said if e == 'stop'), 6.0, 'called once it stood, not at the join')


class Speaking(unittest.TestCase):
    def setUp(self):
        self.t = [1000.0]
        self.player = FakePlayer()
        self.hist = cm.History(os.path.join(tempfile.mkdtemp(), 'h.json'))
        self.b = cm.Booth(bank_of(ALL), self.player, self.hist, clock=lambda: self.t[0], rnd=random.Random(5))
        self.b.today = lambda: PLAIN_DAY
        self.b.reset(('daily', 1, 0))
        cm._welcomed_at = cm._tv_seen_at = -1e9

    def play_out(self):
        """The line on now heard to its end."""
        self.t[0] = self.b.now_line['until'] + 0.01
        self.player.busy = False

    def test_one_at_a_time_most_important_first(self):
        now = self.t[0]
        self.b.push('flat_out', now)
        self.b.push('stop', now)
        self.assertEqual(self.b.step(now, 80), 'stop')
        self.assertIsNone(self.b.step(now + 0.5, 80))          # (still talking)
        self.assertTrue(self.b.talking(now + 0.5))

    def test_no_big_save_after_the_car_stopped(self):
        now = self.t[0]
        self.b.push('big_moment', now)
        self.b.push('losing', now)
        self.b.push('stop', now)
        self.assertEqual(self.b.step(now, 80), 'stop')
        self.assertFalse([p for p in self.b.pending if p['event'] in ('big_moment', 'losing')])

    def test_an_important_moment_cuts_chat_short(self):
        now = self.t[0]
        self.b.push('colour_chat', now, prio=1)
        self.assertEqual(self.b.step(now, 80), 'colour_chat')
        self.b.push('reset', now + 0.5)
        self.assertEqual(self.b.step(now + 0.5, 80), 'reset')
        self.assertEqual(self.player.stops, 1)

    def test_but_not_another_important_one(self):
        now = self.t[0]
        self.b.push('split_close', now)
        self.b.step(now, 80)
        self.b.push('reset', now + 0.5)
        self.assertIsNone(self.b.step(now + 0.5, 80))

    def test_an_old_event_isnt_said(self):
        now = self.t[0]
        self.b.push('jump', now)
        self.assertIsNone(self.b.step(now + 10.0, 80))

    def test_the_analyst_after_the_lead(self):
        self.b.rnd = SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=random.uniform,
                                     shuffle=random.shuffle)
        now = self.t[0]
        self.b.push('finish_fastest', now)
        self.assertEqual(self.b.step(now, 80), 'finish_fastest')
        self.play_out()
        self.assertIsNone(self.b.step(self.t[0], 80))          # (a breath between them)
        self.t[0] += 0.4
        # (every draw 0: David asks her first, "Ava, your verdict?", then her word)
        self.assertEqual(self.b.step(self.t[0], 80), 'ask_finish')
        self.play_out()
        self.t[0] += 0.4
        self.assertEqual(self.b.step(self.t[0], 80), 'colour_fastest')
        self.assertEqual(self.b.caption(self.t[0])['label'], 'ANALYSIS')

    def test_two_at_once_one_clip_both_in_the_caption(self):
        # (the 2x recast, 2 Dec 2026: "both parties saying at the same time"; record.mix made the two lines one clip)
        now = self.t[0]
        line = {'id': 'mixtest', 'e': 'scene', 'v': 'lead', 'v2': 'colour', 't': 'Turbo!', 't2': 'Gravel!',
                'f': 'mix-a-b.mp3', 'ms': 1200, 'sc': 'x2_test', 'n': 0}
        self.b.push('scene', now, line=line)
        self.assertEqual(self.b.step(now, 80), 'scene')
        cap = self.b.caption(now)
        self.assertEqual(cap['text'], 'Turbo! / Gravel!')
        self.assertEqual(cap['label'], '%s & %s' % (self.b.bank.label('lead'), self.b.bank.label('colour')))
        self.assertEqual(cm._said(line), 'Turbo! Gravel!')

    def test_welcome_then_the_stage_then_quiet_chat(self):
        view = {'tv': False, 'ch': {'track': 'Wales', 'surface': 'Gravel'}, 'car': None, 'studio': None}
        said = []
        for _ in range(900):                                    # (90 s)
            self.b.look(view, self.t[0])
            e = self.b.step(self.t[0], 80)
            if e:
                said.append(e)
            self.t[0] += 0.1
            if self.b.now_line and self.t[0] > self.b.now_line['until']:
                self.player.busy = False
        self.assertIn(said[0], ('welcome', 'welcome_named'))
        self.assertIn('loc_wales', said)
        self.assertTrue({'waiting', 'colour_chat', 'ask_chat'} & set(said))
        # (welcomed once: the next WATCH soon after isn't)
        self.b.reset(('daily', 2, 1))
        self.b.look(view, self.t[0])
        self.assertFalse({'welcome', 'welcome_named'} & {p['event'] for p in self.b.pending})

    def test_a_big_deficit_that_is_still_podium_pace(self):
        """30 Nov 2026 live: "A long way back at the split. Just bring it home now." then "That would be a podium
        time." A big deficit to #1 that projects to the top five: where it puts them is said, not the gloomy line."""
        def split_said(gap, place):
            self.setUp()
            sp = self.b.spotter
            snap = car(splits=[{'ms': 59000, 'gap': None}], place_of=lambda g: place, ms=59500)
            self.b.look({'tv': True, 'ch': {}, 'car': snap, 'studio': None}, self.t[0])
            self.b.pending = []
            snap = car(splits=[{'ms': 59000, 'gap': gap}, {'ms': None}], place_of=lambda g: place, ms=60000)
            sp.cars[1]['splits'] = set()
            self.b.look({'tv': True, 'ch': {}, 'car': snap, 'studio': None}, self.t[0] + 0.1)
            return [p['event'] for p in self.b.pending]
        self.assertEqual(split_said(15000, 2), ['pace_podium'])
        self.assertIn('split_down_big', split_said(15000, 25))     # (slow, and far down the board: said as it is)
        self.assertIn('split_down_med', split_said(5000, 2))

    def test_a_car_s_stories_dont_come_round_again_soon(self):
        """30 Nov 2026 live: a daily's drivers all drive the S4; its few stories came round every 10-15 minutes. Now
        5 minutes apart at least, and none again within half an hour."""
        self.b.bank = bank_of(ALL + ['carx_LanciaDeltaS4'])
        view = {'tv': True, 'ch': {'track': 'Wales'}, 'car': car(car='Lancia Delta S4'), 'studio': None}
        said, wall0 = [], 1796050000.0
        import unittest.mock as mock
        for k in range(3600):                                   # (30 minutes, a look every 0.5 s)
            with mock.patch.object(cm.time, 'time', return_value=wall0 + k * 0.5):
                self.b.look(view, self.t[0])
                e = self.b.step(self.t[0], 80)
            if e == 'carx_LanciaDeltaS4':
                said.append((self.t[0], self.b.now_line['line']['id']))
            self.t[0] += 0.5
            if self.b.now_line and self.t[0] > self.b.now_line['until']:
                self.player.busy = False
        self.assertTrue(said, 'its stories are still told')
        self.assertTrue(all(b[0] - a[0] >= cm.CARX_GAP_S for a, b in zip(said, said[1:])), said)
        ids = [i for _t, i in said]
        self.assertEqual(len(ids), len(set(ids)), 'none of its lines twice in half an hour')

    def test_their_own_name(self):
        """A driver with recorded lines: their name in place of the generic line, their finish called first."""
        self.b.bank.names = {'765': {'name': 'Németh Roland', 'lines': {
            k: {'id': 'n' + k, 't': '%s Németh Roland' % k, 'f': 'names/765-%s.mp3' % k, 'ms': 1500}
            for k in ('join', 'start', 'go', 'finish')}}}
        self.b.rnd = SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=random.uniform,
                                     shuffle=random.shuffle)
        self.b.welcomed = True
        now = self.t[0]
        self.b.last_said['scream_good'] = now                  # (no scream before it this time: Screams)
        view = {'car': car(id=1, ids=[1], sid='765', name='Németh Roland', progress=1.0, ms=299000, fin_ms=299000)}
        self.b.spotter.look(car(id=1, ids=[1], progress=0.9, ms=280000), now - 1)
        self.b.look(view, now)
        self.assertEqual(self.b.step(now, 80), 'name_finish')
        self.assertEqual(self.b.caption(now)['text'], 'finish Németh Roland')
        self.play_out()
        self.t[0] += 0.4
        self.assertEqual(self.b.step(self.t[0], 80), 'finish_fastest')
        # (renamed since: the recorded name isn't said)
        self.assertIsNone(self.b.bank.name_line('765', 'Roland N', 'join'))
        self.assertIsNotNone(self.b.bank.name_line('765', 'németh roland', 'join'))

    def test_their_name_more_often(self):
        """The user, 1 Dec 2026: "I can't hear any driver names". A car picked up from nobody: joined by name; every
        change of car to one with a name: by name (never dropped); a quiet moment: their name now and then, not twice
        within NAME_GAP_S."""
        self.b.bank.names = {'765': {'name': 'Kalle', 'lines': {
            k: {'id': 'n' + k, 't': '%s Kalle' % k, 'f': 'names/765-%s.mp3' % k, 'ms': 1500}
            for k in ('join', 'start', 'go', 'finish')}}}
        self.b.welcomed = True
        now = self.t[0]
        kalle = car(id=1, ids=[1, 2], sid='765', name='Kalle')
        self.b.look({'car': kalle}, now)                       # (picked up: nobody followed before)
        self.assertIn('name_join', [p['event'] for p in self.b.pending])
        for k in range(20):                                     # (from another car to Kalle: always by name)
            self.setUp()
            self.b.bank.names = {'765': {'name': 'Kalle', 'lines': {
                'join': {'id': 'nj', 't': 'join Kalle', 'f': 'names/765-join.mp3', 'ms': 1500}}}}
            self.b.welcomed = True
            self.b.rnd = random.Random(k)
            self.b.look({'car': car(id=2, ids=[1, 2], sid='9', name='Other')}, now)
            self.b.pending = []
            self.b.look({'car': kalle}, now + 1)
            self.assertIn('name_join', [p['event'] for p in self.b.pending], k)
        # a quiet moment: by name (at most every NAME_GAP_S)
        self.b.pending, self.b.name_at = [], {}
        self.b.rnd = SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=lambda a, b: a,
                                     shuffle=random.shuffle)
        self.b.last_end, self.b.quiet_s = now - 100, 1.0
        self.b.last_said['clock_now'] = now                    # (not the time in the booth this time)
        self.b.look({'car': kalle}, now + 2)
        self.assertEqual([p['event'] for p in self.b.pending], ['name_join'])
        self.b.pending, self.b.last_end = [], now - 100
        self.b.look({'car': kalle}, now + 3)
        self.assertNotIn('name_join', [p['event'] for p in self.b.pending])

    def test_several_lines_of_a_kind_the_least_heard(self):
        """The S0 recast (the user, 1 Dec 2026: "4 its different variation"): a driver's kind is a list; the one heard
        least lately is said, in its own voice (Ava's 'cdrive')."""
        self.b.bank.names = {'765': {'name': 'Kalle', 'lines': {
            'join': [{'id': 'j%d' % i, 't': 'join %d Kalle' % i, 'f': 'names/j%d.mp3' % i, 'ms': 1500, 'v': 'lead'}
                     for i in range(4)],
            'cdrive': [{'id': 'c0', 't': 'Kalle is calm', 'f': 'names/c0.mp3', 'ms': 1500, 'v': 'colour'}]}}}
        self.b.bank.history = self.hist
        seen = set()
        for k in range(4):
            x = self.b.bank.name_line('765', 'Kalle', 'join', rnd=random.Random(k))
            self.hist.heard(x['id'], now=1000 + k)
            seen.add(x['id'])
        self.assertEqual(seen, {'j0', 'j1', 'j2', 'j3'})                # (each once before any again)
        self.assertEqual(self.b.bank.name_line('765', 'Kalle', 'cdrive')['v'], 'colour')
        self.assertIsNone(self.b.bank.name_line('765', 'Kalle', 'drive'))

    def test_their_name_while_they_drive(self):
        """The user, 1 Dec 2026: "I want commentators to refer to them once in a while (at least once while they are
        driving)": a followed car driving is named by NAME_DRIVE_FIRST_S, and again within NAME_DRIVE_EVERY_S."""
        self.b.bank.names = {'765': {'name': 'Kalle', 'lines': {
            'drive': [{'id': 'd%d' % i, 't': 'Kalle, pushing %d' % i, 'f': 'names/d%d.mp3' % i, 'ms': 1500,
                       'v': 'lead'} for i in range(4)]}}}
        self.b.welcomed = True
        kalle = car(id=1, ids=[1], sid='765', name='Kalle')
        named, t = [], self.t[0]
        while t < self.t[0] + 200:
            self.b.look({'car': kalle}, t)
            named += [t for p in self.b.pending if p['event'] == 'name_drive']
            self.b.pending = []
            t += 1.0
        self.assertTrue(named and named[0] - self.t[0] <= cm.NAME_DRIVE_FIRST_S[1] + 1, named)
        gaps = [b - a for a, b in zip(named, named[1:])]
        self.assertTrue(len(named) >= 2 and all(g >= cm.NAME_DRIVE_EVERY_S[0] - 1 for g in gaps), named)
        self.assertTrue(all(g <= cm.NAME_DRIVE_EVERY_S[1] + 13 for g in gaps), named)

    def test_the_gap_to_the_leader_in_a_quiet_moment(self):
        """ "Three tenths off the leader right now" (the user, 1 Dec 2026), the gap said with the car's own."""
        self.b.welcomed = True
        self.b.rnd = SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=lambda a, b: a,
                                     shuffle=random.shuffle)
        self.b.last_end, self.b.quiet_s = self.t[0] - 100, 1.0
        for ev in ('gap_leader', 'colour_gap_leader'):
            self.b.bank.by_event[ev] = [{'id': ev, 'e': ev, 'v': 'lead', 't': '{GAP} off the leader', 'f': 'g.mp3',
                                         'ms': 1500}]
        self.b.look({'car': car(sid='765', name='Kalle', gap=320)}, self.t[0])   # (picked up: "another car")
        self.b.pending, self.b.last_end = [], self.t[0] - 100
        self.b._drive_key, self.b._drive_next = '765', 1e12        # (not their name this time)
        self.b.look({'car': car(sid='765', name='Kalle', gap=320)}, self.t[0] + 1)
        self.assertEqual([(p['event'], p['vals']) for p in self.b.pending], [('colour_gap_leader', {'GAP': 320})])

    def test_quiet_moments_include_the_funny_ones(self):
        seen = set()
        for _ in range(400):
            seen.add(self.b.weighted(cm.QUIET_CAR))
        self.assertEqual(seen, {'filler_drive', 'colour_chat', 'funny_drive', 'colour_funny'})

    def test_lines_come_back_only_after_the_others(self):
        lines = [{'id': str(i)} for i in range(10)]
        h = cm.History(os.path.join(tempfile.mkdtemp(), 'h.json'))
        rnd = random.Random(2)
        heard = []
        for k in range(10):
            x = cm.pick(lines, h, rnd)
            h.heard(x['id'], now=k + 1)
            heard.append(x['id'])
        self.assertEqual(len(set(heard[:6])), 6)
        h.save(force=True)
        with open(h.path, encoding='utf-8') as f:
            self.assertEqual(len(json.load(f)), len(set(heard)))


def scene_of(sid, when, n=4):
    return {'id': sid, 'when': when, 'lines': [{'id': '%s%d' % (sid, k), 'e': 'scene', 'v': 'lead' if k % 2 == 0 else
                                                'colour', 't': '%s line %d' % (sid, k), 'f': '%s%d.mp3' % (sid, k),
                                                'ms': 2000, 'sc': sid, 'n': k, 'when': when} for k in range(n)]}


class Together(unittest.TestCase):
    """The two by name (the user, 30 Nov 2026: "They refer to each other. They talk to each other. They are not
    separate. They call each other by their name"), and their chats ("real life fun discussions ... pretty rare")."""

    def setUp(self):
        self.t = [1000.0]
        self.player = FakePlayer()
        self.bank = bank_of(ALL + ['cut_in', 'ask_chat', 'colour_ask', 'colour_fact'])
        self.b = cm.Booth(self.bank, self.player, None, clock=lambda: self.t[0], rnd=random.Random(5))
        self.b.today = lambda: PLAIN_DAY
        self.b.reset(('daily', 1, 0))
        cm._welcomed_at = cm._tv_seen_at = -1e9

    def zero(self):
        self.b.rnd = SimpleNamespace(random=lambda: 0.0, choice=lambda xs: xs[0], uniform=lambda a, b: a,
                                     shuffle=lambda xs: None)

    def run_out(self, view=None, seconds=30.0):
        said = []
        end = self.t[0] + seconds
        while self.t[0] < end:
            if view is not None:
                self.b.look(view, self.t[0])
            e = self.b.step(self.t[0], 80)
            if e:
                said.append((e, self.b.now_line['line']['t']))
            self.t[0] += 0.1
            if self.b.now_line and self.t[0] > self.b.now_line['until']:
                self.player.busy = False
        return said

    def test_named_welcome_then_her_hello(self):
        self.zero()
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        said = [e for e, _t in self.run_out(seconds=8)]
        self.assertEqual(said[:2], ['welcome_named', 'intro_reply'])

    def test_his_question_by_name_always_answered(self):
        self.bank.voices['colour'] = {'label': 'AVA'}
        self.bank.by_event['split_fastest_big'] = [{'id': 'q', 'e': 'split_fastest_big', 'v': 'lead',
                                                    't': 'Ava, are you seeing this split?', 'f': 'q.mp3', 'ms': 1500}]
        self.b.rnd = SimpleNamespace(random=lambda: 0.99, choice=lambda xs: xs[0], uniform=lambda a, b: a,
                                     shuffle=lambda xs: None)    # (no follow-up drawn: still answered)
        self.b.push('split_fastest_big', self.t[0])
        said = [e for e, _t in self.run_out(seconds=6)]
        self.assertEqual(said, ['split_fastest_big', 'colour_good'])

    def test_she_asks_him(self):
        self.b.push('colour_ask', self.t[0], prio=1)
        said = [e for e, _t in self.run_out(seconds=8)]
        self.assertEqual(said, ['colour_ask', 'lead_answer'])

    def test_a_chat_in_order_holding_the_cut(self):
        self.bank.scenes = {'coffee': scene_of('coffee', 'slow')}
        self.zero()
        self.b.welcomed, self.b.last_end = True, self.t[0] - 100.0
        view = {'ch': {}, 'car': car(gap=9000)}
        self.b.look(view, self.t[0])                     # (the car picked up: its driver joined first)
        self.b.pending = []
        self.b.look(view, self.t[0])
        self.assertTrue(self.b.chatting())
        said = self.run_out(seconds=14)
        self.assertEqual([t for e, t in said if e == 'scene'], ['coffee line %d' % k for k in range(4)])
        self.assertFalse(self.b.chatting())
        # (never two close together)
        self.b.last_end = self.t[0] - 100.0
        self.b.look(view, self.t[0])
        self.assertFalse(self.b.chatting())

    def test_a_chat_cut_short(self):
        self.bank.scenes = {'tea': scene_of('tea', 'any')}
        self.zero()
        self.b.welcomed, self.b.last_end = True, self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        self.assertEqual(self.b.step(self.t[0], 80), 'scene')
        self.assertTrue(self.b.talking(self.t[0] + 0.5))        # (WATCH's AUTO cut waits for the chat)
        self.t[0] += 0.5
        self.b.push('stop', self.t[0])                          # (something big: "Sorry Ava, hold that thought!")
        self.assertEqual(self.b.step(self.t[0], 80), 'cut_in')
        said = [e for e, _t in self.run_out(seconds=10)]
        self.assertEqual(said[0], 'stop')
        self.assertNotIn('scene', said)                         # (the rest of the chat: dropped)

    def test_a_split_ends_the_chat(self):
        self.bank.scenes = {'tea': scene_of('tea', 'any')}
        self.zero()
        self.b.welcomed, self.b.last_end = True, self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        self.assertEqual(self.b.step(self.t[0], 80), 'scene')
        self.b.push('split_down_med', self.t[0] + 0.5)          # (not cut short: said after the line, then no more chat)
        said = [e for e, _t in self.run_out(seconds=12)]
        self.assertEqual(said[0], 'split_down_med')
        self.assertNotIn('scene', said)

    def test_what_the_moment_is(self):
        ch = {'track': 'Sweden', 'weatherGame': 'WT_HEAVY_SNOW', 'startSeconds': 22 * 3600, 'car': 'Lancia Delta S4'}
        self.assertTrue({'any', 'studio', 'snow', 'night', 'sweden', 'groupb'} <= self.b.when({'ch': ch, 'car': None},
                                                                                             self.t[0]))
        w = self.b.when({'ch': {}, 'car': car(gap=6000)}, self.t[0])
        self.assertTrue({'car', 'slow'} <= w and 'fast' not in w and 'crash' not in w)
        self.assertIn('fast', self.b.when({'ch': {}, 'car': car(gap=-200)}, self.t[0]))
        self.b.spotter.fol_id = 1
        self.b.spotter.car(1)['told']['moving'] = self.t[0] - 20.0
        self.assertIn('crash', self.b.when({'ch': {}, 'car': car(gap=6000)}, self.t[0]))

    def test_the_bank_keeps_chats_apart(self):
        d = tempfile.mkdtemp()
        lines = [{'id': 'a', 'e': 'welcome', 'v': 'lead', 't': 'hi', 'f': 'a.mp3', 'ms': 900}] + \
            [dict(x) for x in reversed(scene_of('s', 'rain', 3)['lines'])]
        with open(os.path.join(d, 'bank.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': lines}, f)
        b = cm.Bank('xx', folder=d)
        self.assertEqual(list(b.by_event), ['welcome'])
        self.assertEqual([x['n'] for x in b.scenes['s']['lines']], [0, 1, 2])
        self.assertEqual(b.scenes['s']['when'], 'rain')


class Moments(unittest.TestCase):
    """Screams and laughs (the user, 30 Nov 2026: "make sure commentators scream sometimes when something happens or
    laugh when it's funny"), the time of year, running jokes, the day's #1 by name, the goodbye, how often they chat."""
    setUp, zero, run_out = Together.setUp, Together.zero, Together.run_out

    def test_a_scream_then_the_call_straight_after(self):
        self.zero()
        self.b.welcomed = True
        self.b.spotter.look(car(progress=0.95, ms=290000), self.t[0] - 1)
        self.b.look({'ch': {}, 'car': car(progress=1.0, ms=299000, fin_ms=299000, times=[300000])}, self.t[0])
        said = self.run_out(seconds=3)
        self.assertEqual([e for e, _t in said][:2], ['scream_good', 'finish_fastest'])
        # (never two screams close together)
        self.b._scream('stop', self.t[0])
        self.assertFalse(any(p['event'].startswith('scream') for p in self.b.pending))

    def test_a_laugh_after_something_funny(self):
        self.zero()
        self.bank.by_event['funny_drive'][0]['fun'] = True
        self.bank.by_event['funny_drive'] = self.bank.by_event['funny_drive'][:1]
        self.b.push('funny_drive', self.t[0], prio=1)
        self.assertEqual([e for e, _t in self.run_out(seconds=6)], ['funny_drive', 'laugh_colour'])
        self.b.push('colour_chat', self.t[0], prio=1)            # (not a funny one: no laugh; her chat, his word back)
        self.assertNotIn('laugh_lead', [e for e, _t in self.run_out(seconds=6)])

    def test_a_laugh_at_a_chats_punchline(self):
        s = self.bank.scenes = {'tea': scene_of('tea', 'any', 3)}
        s['tea']['lines'][1]['t'] = 'Hahaha! Not the biscuits.'      # (a joke in it: someone laughs already)
        self.zero()
        self.b.welcomed, self.b.last_end = True, self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        said = [e for e, _t in self.run_out(seconds=10)]
        self.assertEqual(said, ['scene', 'scene', 'scene', 'laugh_colour'])   # (David said the last line: Ava laughs)

    def test_no_laugh_after_a_serious_chat(self):
        # (how sim racers train, then "Ha! That's terrible!": the TV watch of 3 Dec 2026)
        self.bank.scenes = {'tea': scene_of('tea', 'any', 3)}
        self.zero()
        self.b.welcomed, self.b.last_end = True, self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        said = [e for e, _t in self.run_out(seconds=10)]
        self.assertEqual(said, ['scene', 'scene', 'scene'])

    def test_the_time_of_year_and_the_day(self):
        self.assertEqual(cm.season_of(day(2026, 12, 1)), 'christmas')
        self.assertEqual(cm.season_of(day(2026, 12, 31)), 'newyear')
        self.assertEqual(cm.season_of(day(2027, 1, 3)), 'newyear')
        self.assertEqual(cm.season_of(day(2026, 10, 31)), 'halloween')
        self.assertIsNone(cm.season_of(day(2026, 11, 30)))
        self.assertEqual(cm.day_of(day(2026, 11, 30)), 'monday')
        self.assertEqual(cm.day_of(day(2026, 12, 4)), 'friday')
        self.assertEqual(cm.day_of(day(2026, 12, 5)), 'weekend')
        self.b.today = lambda: day(2026, 12, 4)
        self.assertTrue({'christmas', 'friday'} <= self.b.when({'ch': {}, 'car': None}, self.t[0]))
        # (the season's chats all December; "Merry Christmas" in the welcome only from the 18th: heard on 1 Dec)
        self.assertIsNone(cm.welcome_season(day(2026, 12, 4)))
        self.assertEqual(cm.welcome_season(day(2026, 12, 18)), 'christmas')
        self.assertEqual(cm.welcome_season(day(2026, 12, 31)), 'newyear')
        self.b.today = lambda: day(2026, 12, 18)
        self.zero()
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        said = [e for e, _t in self.run_out(seconds=8)]
        self.assertEqual(said[:2], ['welcome_christmas', 'intro_reply'])

    def test_a_running_joke_only_after_the_first(self):
        self.b.history = cm.History(os.path.join(tempfile.mkdtemp(), 'h.json'))
        self.bank.scenes = {'plant': scene_of('plant', 'any'), 'plant_back': dict(scene_of('plant_back', 'any'),
                                                                                 after='plant')}
        self.zero()
        view = {'ch': {}, 'car': None}
        self.b.welcomed = True
        firsts = []
        for _k in range(2):
            self.b.last_end, self.b.last_scene = self.t[0] - 100.0, -1e9
            self.b.look(view, self.t[0])
            firsts.append(self.b.pending[0]['line']['sc'])
            self.run_out(seconds=16)                             # (the chat, and the laugh after it)
        self.assertEqual(firsts, ['plant', 'plant_back'])      # (the callback: first once it can come)

    def test_the_days_leader_by_name(self):
        self.bank.names = {'765': {'name': 'Németh Roland', 'lines': {
            'top': {'id': 'nt', 't': 'Németh Roland is top of the board today.', 'f': 'names/765-top.mp3', 'ms': 1800}}}}
        self.zero()
        self.b.welcomed = True
        self.b.look({'ch': {}, 'car': None, 'studio': 'top', 'leader': {'sid': '765', 'name': 'Németh Roland'}},
                    self.t[0])
        self.assertEqual(self.run_out(seconds=3)[0], ('name_top', 'Németh Roland is top of the board today.'))

    def test_the_studio_page_talked_through_by_name(self):
        # (the user, 1 Dec 2026: "when there is noone, 'between cars' state - why dont commentators mention player
        # names at all? There is a leaderboard and stuff")
        def own(sid, n, kind, t):
            return {'id': '%s-%s' % (sid, kind), 't': t, 'f': 'names/%s-%s.mp3' % (sid, kind), 'ms': 1500}
        self.bank.names = {
            '1': {'name': 'Ann', 'lines': {'top': own(1, 'Ann', 'top', 'Ann is top of the board today.'),
                                           'sector': own(1, 'Ann', 'sector', 'Ann owns that sector.')}},
            '2': {'name': 'Bob', 'lines': {'second': own(2, 'Bob', 'second', 'Bob is second.')}},
            '3': {'name': 'Cy', 'lines': {'third': own(3, 'Cy', 'third', 'Cy is third.')}},
            '9': {'name': 'Dee', 'lines': {}}}                   # (no line of the kind: left out, nothing broken)
        self.zero()
        self.b.welcomed = True
        cast = [{'sid': '1', 'name': 'Ann', 'role': 'top', 'gap': None},
                {'sid': '2', 'name': 'Bob', 'role': 'second', 'gap': 400},
                {'sid': '3', 'name': 'Cy', 'role': 'third', 'gap': 1200},
                {'sid': '9', 'name': 'Dee', 'role': 'board', 'gap': None}]
        self.b.look({'ch': {}, 'car': None, 'studio': 'top', 'cast': cast}, self.t[0])
        self.assertTrue(self.b.studio_talk(self.t[0]), 'the page is held while its names wait')
        said = [t for e, t in self.run_out(seconds=15) if e.startswith('name_')]
        self.assertEqual(said, ['Ann is top of the board today.', 'Bob is second.', 'Cy is third.'])
        self.assertFalse(self.b.studio_talk(self.t[0]), 'all said: the page may go')
        # the sectors' page: each sector's quickest by name
        self.b.look({'ch': {}, 'car': None, 'studio': 'sectors',
                     'cast': [{'sid': '1', 'name': 'Ann', 'role': 'sector', 'gap': None}]}, self.t[0])
        self.assertIn('Ann owns that sector.', [t for _e, t in self.run_out(seconds=8)])

    def test_banter_off_and_often(self):
        self.bank.scenes = {'tea': scene_of('tea', 'any')}
        self.zero()
        self.b.welcomed = True
        self.b.banter = 'off'
        self.b.last_end = self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        self.assertFalse(self.b.chatting())
        self.b.banter, self.b.pending = 'often', []
        self.b.last_scene = self.t[0] - 100.0                  # (often: 90 s apart is enough)
        self.b.last_end = self.t[0] - 100.0
        self.b.look({'ch': {}, 'car': None}, self.t[0])
        self.assertTrue(self.b.chatting())


class ScenesWithAHole(unittest.TestCase):
    def test_a_chat_with_a_line_missing_is_not_played(self):
        # ("{GAP}." has no words of its own to record: the question asked, no answer, the Hungarian TV watch 5 Dec 2026)
        d = tempfile.mkdtemp()

        def ln(sc, n, t, **k):
            return dict({'id': '%s%d' % (sc, n), 'e': 'scene', 'v': 'lead', 't': t, 'f': '%s%d.mp3' % (sc, n),
                         'ms': 1000, 'sc': sc, 'n': n, 'when': 'car'}, **k)
        lines = [ln('gap', 0, 'What was the gap?'), ln('gap', 2, 'Can they turn it round?'),
                 ln('ok', 0, 'Hi.'), ln('ok', 1, 'Hello.'),
                 ln('x2', 0, 'Best view?'), ln('x2', 1, 'The sea!', t2='The hills!'), ln('x2', 3, 'Agreed.')]
        with open(os.path.join(d, 'bank.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': lines}, f)
        b = cm.Bank('xx', folder=d)
        self.assertEqual(sorted(b.scenes), ['ok', 'x2'])     # (two at once, one clip: its own numbers, kept)


class Languages(unittest.TestCase):
    """The commentary in the app's own language, when recorded (the user, 30 Nov 2026: "Do a few languages first")."""

    def test_the_apps_language_when_recorded_else_english(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, 'fr'))
        with open(os.path.join(d, 'fr', 'bank.json'), 'w', encoding='utf-8') as f:
            json.dump({'lines': []}, f)
        from acr_daily import i18n
        with mock.patch.object(cm, 'DIR', d):
            with mock.patch.object(i18n, 'lang', lambda: 'fr'):
                self.assertEqual(cm.lang_of_app(), 'fr')
            with mock.patch.object(i18n, 'lang', lambda: 'ko'):        # (not recorded, no pack: English)
                self.assertEqual(cm.lang_of_app(), 'en')

    def test_her_name_in_a_question_in_japanese(self):
        b = cm.Booth(bank_of(['split_fastest_big', 'colour_good']), FakePlayer(), None, clock=lambda: 0.0)
        b.bank.voices = {'lead': {'label': 'マサル'}, 'colour': {'label': 'ナナミ'}}
        self.assertTrue(b._asks_her({'v': 'lead', 't': 'ナナミさん、見ましたか？'}))
        self.assertFalse(b._asks_her({'v': 'lead', 't': 'ナナミさん、見てください！'}))
        b.bank.voices['colour'] = {'label': 'VIVIENNE'}
        self.assertTrue(b._asks_her({'v': 'lead', 't': 'Vivienne, tu as vu ça ?'}))
        b.bank.voices['colour'] = {'label': 'ZOFIA'}                # (Polish speaks to her as "Zosiu")
        self.assertTrue(b._asks_her({'v': 'lead', 't': 'Zosiu, widziałaś to?'}))
        self.assertFalse(b._asks_her({'v': 'lead', 't': 'Zosiu, patrz na ten skok!'}))
        b.bank.voices['colour'] = {'label': '晓辰'}
        self.assertTrue(b._asks_her({'v': 'lead', 't': '晓辰，你看到了吗？'}))

    def test_recorded_languages_have_every_event_english_has(self):
        en = cm.Bank('en', folder=EN)
        if not en:
            self.skipTest('English not recorded on this PC')
        recorded = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                'tools', 'commentary', 'recorded')
        for code in ('fr', 'it', 'ja', 'de', 'es', 'pt', 'zh', 'pl', 'hu'):
            b = cm.Bank(code, folder=os.path.join(recorded, code))
            if not b:
                continue                                            # (not recorded on this PC)
            with self.subTest(code):
                self.assertEqual(set(en.by_event) - set(b.by_event) - {e for e in en.by_event if e.startswith('carx_')}
                                 , set())
                self.assertGreater(len(b.scenes), 100)
                for s in b.scenes.values():                         # (a running joke's first chat is there too)
                    self.assertTrue(not s.get('after') or s['after'] in b.scenes, s['id'])


class LanguagePacks(unittest.TestCase):
    """Each language's pack downloaded, updated and uninstalled only by the player in SETTINGS (the user, 5 Dec 2026: "It
    cant just download on the spot. Maybe in settings a player can choose commentary and decide if they need to
    download or uninstall"): checked against packs.json, unpacked into the settings folder; English meanwhile."""

    def setUp(self):
        import hashlib
        import io
        import zipfile
        self.root = tempfile.mkdtemp()
        self.shipped = tempfile.mkdtemp()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('bank.json', json.dumps({'voices': {'lead': {'label': 'RÉMY'}}, 'lines': [
                {'id': 'a', 'e': 'welcome', 'v': 'lead', 't': 'Bonjour !', 'f': 'a.mp3', 'ms': 900}]}))
            z.writestr('a.mp3', b'ID3fake')
        self.zip = buf.getvalue()
        self.entry = {'version': 'v1', 'file': 'fr-v1.zip', 'size': len(self.zip),
                      'sha256': hashlib.sha256(self.zip).hexdigest()}
        for p in (mock.patch.object(cm, 'DIR', self.shipped), mock.patch.object(cm, 'pack_root', lambda: self.root),
                  mock.patch.object(cm, 'packs', cm.Packs()), mock.patch.object(cm, 'SWAP_WAIT_S', 0.0),
                  mock.patch.object(cm, '_booth', None)):
            p.start()
            self.addCleanup(p.stop)
        cm.packs._manifest = {'fr': self.entry, 'en': dict(self.entry, file='en-v1.zip')}

    def opener(self, data):
        import io
        return lambda url: io.BytesIO(data)

    def real_fetch(self):
        real = cm.fetch_pack
        return mock.patch.object(cm, 'fetch_pack', lambda code, entry, **k: real(
            code, entry, opener=self.opener(self.zip), **k))

    def wait(self, code, until):
        for _k in range(200):
            if cm.packs.state(code)['state'] == until:
                return
            time.sleep(0.02)
        self.fail('%s never %s: %s' % (code, until, cm.packs.state(code)))

    def test_fetched_checked_and_used(self):
        self.assertIsNone(cm.bank_folder('fr'))
        cm.fetch_pack('fr', self.entry, opener=self.opener(self.zip))
        self.assertEqual(cm.bank_folder('fr'), os.path.join(self.root, 'fr'))
        b = cm.Bank('fr')
        self.assertEqual(b.label('lead'), 'RÉMY')
        self.assertTrue(b.has('welcome'))
        self.assertEqual(cm.packs.state('fr')['state'], 'ready')
        cm.packs._manifest = {'fr': dict(self.entry, version='v2')}    # (a newer pack in a newer app: UPDATE offered,
        self.assertEqual(cm.bank_folder('fr'), os.path.join(self.root, 'fr'))   # the one here still used)
        self.assertEqual(cm.packs.state('fr')['state'], 'update')

    def test_nothing_downloaded_by_itself(self):
        from acr_daily import i18n
        self.assertFalse(hasattr(cm, 'prefetch'))                      # (not as the app starts, nor each minute)
        with mock.patch.object(i18n, 'lang', lambda: 'fr'), mock.patch.object(threading_mod(), 'Thread') as t:
            self.assertEqual(cm.lang_of_app({'commentary': {'lang': 'fr'}}), 'en')
            cm.booth()
            t.assert_not_called()                                      # (not on picking it, nor on TV)
        self.assertEqual(cm.packs.state('fr')['state'], 'missing')
        self.assertIn('download a language', cm.pack_note({'commentary': {'lang': 'fr'}}))

    def test_download_then_used(self):
        from acr_daily import i18n
        s = {'commentary': {'lang': 'fr'}}
        with mock.patch.object(i18n, 'lang', lambda: 'en'), self.real_fetch():
            self.assertTrue(cm.packs.download('fr'))
            self.wait('fr', 'ready')
            self.assertEqual(cm.lang_of_app(s), 'fr')
            self.assertIsNone(cm.pack_note(s))
            self.assertFalse(cm.packs.download('fr'))                   # (here: nothing to do)

    def test_english_meanwhile_when_its_here(self):
        cm.fetch_pack('en', cm.packs.manifest()['en'], opener=self.opener(self.zip))
        s = {'commentary': {'lang': 'fr'}}
        self.assertEqual(cm.lang_of_app(s), 'en')
        self.assertIn('meanwhile', cm.pack_note(s))

    def test_cancelled(self):
        import io

        class Slow(io.BytesIO):
            def read(self, n=-1):
                time.sleep(0.05)
                return super().read(16)
        real = cm.fetch_pack
        with mock.patch.object(cm, 'fetch_pack', lambda code, entry, **k: real(
                code, entry, opener=lambda url: Slow(self.zip), **k)):
            cm.packs.download('fr')
            self.assertEqual(cm.packs.state('fr')['state'], 'downloading')
            cm.packs.cancel('fr')
            self.wait('fr', 'missing')
        self.assertEqual(os.listdir(self.root), [])                    # (nothing left behind)

    def test_uninstalled_the_booth_lets_go(self):
        cm.fetch_pack('fr', self.entry, opener=self.opener(self.zip))
        b = cm.Booth(cm.Bank('fr'), FakePlayer(), None, clock=lambda: 0.0)
        with mock.patch.object(cm, '_booth', b):
            self.assertTrue(cm.packs.uninstall('fr'))
            self.wait('fr', 'missing')
            self.assertFalse(b.bank)                                    # (its lines dropped)
            self.assertFalse(os.path.exists(os.path.join(self.root, 'fr')))
            self.assertFalse(cm.packs.uninstall('fr'))                  # (gone: nothing to do)

    def test_update_replaces_it(self):
        cm.fetch_pack('fr', self.entry, opener=self.opener(self.zip))
        cm.packs._manifest = {'fr': dict(self.entry, version='v2')}
        with self.real_fetch():
            self.assertTrue(cm.packs.download('fr'))
            self.wait('fr', 'ready')
        self.assertEqual(cm.pack_version('fr'), 'v2')
        self.assertEqual(sorted(os.listdir(self.root)), ['fr'])

    def test_a_damaged_download_isnt_used(self):
        with self.assertRaises(ValueError):
            cm.fetch_pack('fr', self.entry, opener=self.opener(self.zip[:-5] + b'xxxxx'))
        self.assertIsNone(cm.bank_folder('fr'))
        self.assertEqual(os.listdir(self.root), [])                    # (nothing left behind)

    def test_a_failed_download_said_and_tried_again_on_the_button(self):
        with mock.patch.object(cm, 'fetch_pack', side_effect=OSError('no internet')):
            cm.packs.download('fr')
            self.wait('fr', 'failed')
        self.assertEqual(cm.packs.state('fr')['error'], 'no internet')
        with mock.patch.object(threading_mod(), 'Thread') as t:
            self.assertTrue(cm.packs.download('fr'))
            t.assert_called_once()

    def test_a_pack_with_unsafe_paths_is_refused(self):
        import hashlib
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('bank.json', '{}')
            z.writestr('../evil.txt', 'x')
        data = buf.getvalue()
        entry = dict(self.entry, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            cm.fetch_pack('fr', entry, opener=self.opener(data))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.root), 'evil.txt')))


def threading_mod():
    import threading
    return threading


class Goodbye(unittest.TestCase):
    def setUp(self):
        self.player = FakePlayer()
        self.b = cm.Booth(bank_of(ALL), self.player, None, clock=lambda: 0.0, rnd=random.Random(5))
        self.b.today = lambda: PLAIN_DAY
        self.b.bank.lang = 'en'                         # (the app's language: these lines kept, not a real bank's)
        self.addCleanup(setattr, cm, '_booth', None)
        cm._booth = self.b
        self.w = SimpleNamespace(on=True, kind='daily', slot=1, since=1.0, tv=True, copilot=lambda: False,
                                 replay=None, drivers=lambda: [], rows=lambda now: [], held=lambda: {},
                                 ch=lambda: {}, followed=lambda: None, where=lambda d, now=None: {},
                                 target=None)                     # (TV: the only WATCH with commentary)
        self.app = SimpleNamespace(s={}, watch=self.w, _on_stage=lambda: True,
                                   _pulse=lambda: SimpleNamespace(alive=lambda: True, _mode='weekend'))
        self.menus = False
        self.ig = SimpleNamespace(app=self.app, _in_menus=lambda: self.menus)

    def watch_for(self, seconds, t0=1000.0):
        with mock.patch.object(cm, 'view_of', lambda w, now: {'ch': {}, 'car': None}):
            t = t0
            while t < t0 + seconds:
                cm.tick(self.ig, now=t)
                t += 0.5
                self.player.busy = False
        return t

    def test_leaving_watch_after_a_while(self):
        t = self.watch_for(130)
        self.w.on = False
        cm.tick(self.ig, now=t)
        self.assertEqual(self.b.now_line['event'], 'signoff')
        self.assertEqual(self.b.session, 'signoff')
        for k in range(40):                                     # (hers, maybe, then done)
            cm.tick(self.ig, now=t + 0.5 + k * 0.5)
            self.player.busy = False
        self.assertIsNone(self.b.session)

    def test_no_goodbye_after_a_glance_or_in_the_menus(self):
        t = self.watch_for(30)
        self.w.on = False
        cm.tick(self.ig, now=t)
        self.assertNotEqual((self.b.now_line or {}).get('event'), 'signoff')
        self.w.on = True
        t = self.watch_for(130, t)
        self.menus = True                                       # (the game's menus over WATCH: quiet, no goodbye)
        cm.tick(self.ig, now=t)
        self.assertNotEqual((self.b.now_line or {}).get('event'), 'signoff')


class TvPlus(unittest.TestCase):
    """The TV test's suggestions (the user, 1 Dec 2026: "Apply suggestions 1 to 9"): quiet before a split and the finish,
    back to a chat cut short, who the drivers are, battles on the clock, numbers up to 9999."""

    def booth(self, events=()):
        b = cm.Booth(bank_of(ALL + list(events)), FakePlayer(), None, clock=lambda: 0.0, rnd=random.Random(3))
        b.today = lambda: PLAIN_DAY
        b.welcomed = True
        return b

    def test_numbers_and_countries(self):
        self.assertEqual(cm.number_keys('en', 34), ['n34'])
        self.assertEqual(cm.number_keys('en', 312), ['hn3', 'n12'])
        self.assertEqual(cm.number_keys('en', 300), ['hn3'])
        self.assertEqual(cm.number_keys('en', 3465), ['th3', 'hn4', 'n65'])
        self.assertEqual(cm.number_keys('en', 2005), ['th2', 'n5'])
        self.assertEqual(cm.slot_keys('en', 'COUNTRY', 'gb-sct'), ['co_gb_sct'])

    def test_numbers_in_every_language(self):
        """(2 Dec 2026: ranks, ratings, races in the 9 other languages, each its own way: tools/commentary/numbers.py)"""
        import importlib.util
        spec = importlib.util.spec_from_file_location('commentary_numbers', os.path.join(
            os.path.dirname(__file__), '..', '..', 'tools', 'commentary', 'numbers.py'))
        nm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nm)

        def said(lang, n):
            clips = dict(nm.clips(lang))
            return ' '.join(clips[k] for k in cm.number_keys(lang, n))
        self.assertEqual(said('fr', 71), 'soixante et onze')
        self.assertEqual(said('fr', 200), 'deux cents')
        self.assertEqual(said('fr', 245), 'deux cent quarante-cinq')
        self.assertEqual(said('fr', 2300), 'deux mille trois cents')
        self.assertEqual(said('es', 100), 'cien')
        self.assertEqual(said('es', 115), 'ciento quince')
        self.assertEqual(said('pt', 1005), 'mil e cinco')
        self.assertEqual(said('pt', 1245), 'mil duzentos e quarenta e cinco')
        self.assertEqual(said('pl', 5000), 'pięć tysięcy')
        self.assertEqual(said('de', 1234), 'eintausend zweihundert vierunddreißig')
        self.assertEqual(said('hu', 2345), 'kétezer háromszáz negyvenöt')
        self.assertEqual(said('zh', 2015), '两千 零 一十五')
        self.assertEqual(said('ja', 1234), '千 二百 三十四')
        for lang in ('fr', 'de', 'it', 'es', 'pt', 'pl', 'hu', 'ja', 'zh'):
            clips = dict(nm.clips(lang))
            for n in list(range(0, 100)) + [100, 101, 110, 199, 200, 999, 1000, 1001, 1010, 1100, 1999, 2000, 9999]:
                for k in cm.number_keys(lang, n):
                    self.assertIn(k, clips, '%s %d: no clip %s' % (lang, n, k))
            self.assertIn('co_gb_sct', clips)

    def test_the_language_picked_in_settings(self):
        self.assertEqual(cm.opts({'commentary': {'lang': 'fr'}})['lang'], 'fr')
        self.assertEqual(cm.opts({'commentary': {'lang': 'xx'}})['lang'], 'auto')
        self.assertEqual(cm.opts({})['lang'], 'auto')
        self.assertEqual(cm.wanted_lang({'commentary': {'lang': 'ja'}}), 'ja')
        self.assertEqual(cm.wanted_lang({'commentary': {'lang': 'auto'}}), cm.app_lang())
        self.assertEqual(len(cm.LANG_NAMES), 10)

    def test_quiet_before_a_split_and_the_finish(self):
        b = self.booth()
        c = car(progress=0.5, length=10000.0, splits=[{'km': 5.2, 'ms': None}])
        self.assertTrue(b._tense(c))                                  # (200 m before a split)
        self.assertFalse(b._tense(dict(c, splits=[{'km': 5.2, 'ms': 123}])))   # (passed already)
        self.assertTrue(b._tense(car(progress=0.97, length=10000.0)))   # (the last 300 m)
        self.assertFalse(b._tense(car(progress=0.4, length=10000.0, splits=[{'km': 6.0, 'ms': None}])))

    def test_back_to_a_chat_cut_short(self):
        b = self.booth(['resume_colour'])
        lines = [{'id': 's%d' % i, 'e': 'scene', 'v': 'colour' if i % 2 else 'lead', 't': 'x', 'f': 's.mp3', 'ms': 1000,
                  'sc': 'z', 'n': i} for i in range(5)]
        b.push('scene', 0.0, line=lines[1], rest=lines[2:])          # (a chat, its next lines waiting)
        b.push('stop', 0.0)
        self.assertEqual(b.step(0.0, 80), 'stop')                    # (something happened: said, the chat put aside)
        self.assertEqual([x['id'] for x in b._cut['lines']], ['s1', 's2', 's3', 's4'])
        b.now_line['until'] = 1.0
        b.step(1.0, 80)
        b.pending = []
        self.assertTrue(b._resume(5.0))
        self.assertEqual(b.pending[0]['event'], 'resume_colour')       # ("As I was saying, David", then the rest)
        self.assertEqual([x['id'] for x in b.pending[0]['rest']], ['s1', 's2', 's3', 's4'])
        self.assertFalse(b._resume(6.0))

    def test_a_battle_on_the_clock(self):
        b = self.booth(['battle_ahead', 'battle_behind', 'colour_battle'])
        c = car(id=1, name='Kalle', gap=1200, rivals=[{'id': 2, 'name': 'Ott', 'gap': 900, 'progress': 0.4}])
        self.assertTrue(b._battle(c, 100.0))
        self.assertEqual((b.pending[0]['event'], b.pending[0]['vals']), ('battle_behind', {'GAP': 300}))
        b.pending = []
        self.assertFalse(b._battle(c, 110.0))                          # (not again so soon)
        self.assertFalse(self.booth()._battle(dict(c, rivals=[dict(c['rivals'][0], gap=-4000)]), 100.0))   # (far)

    def test_who_they_are_after_their_name(self):
        b = self.booth(['fact_rank', 'colour_fact_rank', 'fact_top'])
        with mock.patch.object(cm.facts, 'of', return_value={'rank': 34, 'rating': 2400, 'races': 1, 'country': ''}):
            c = car(sid='765', name='Kalle')
            self.assertFalse(b._fact(c, 100.0))                         # (their name not said yet)
            b.name_at = {'765': 95.0}
            b.rnd = SimpleNamespace(random=lambda: 0.0, choice=random.choice, uniform=random.uniform)
            self.assertTrue(b._fact(c, 100.0))
            self.assertIn(b.pending[0]['event'], ('fact_rank', 'colour_fact_rank'))
            self.assertEqual(b.pending[0]['vals']['RANK'], 34)


class TvWatchFixes4Dec(unittest.TestCase):
    """The 2 Dec TV list, fixed 4 Dec 2026: the split's word fits its gap, a chat never names another day."""

    def test_split_word_fits_the_gap(self):
        small, mild, grave = "That's {GAP}. A small mistake, maybe.", '{GAP} down. Still plenty of stage.', \
            '{GAP}. A lot to claw back.'
        self.assertTrue(cm.split_tone_ok(small, 1500))
        self.assertFalse(cm.split_tone_ok(small, 12400))
        self.assertTrue(cm.split_tone_ok(mild, 5000))
        self.assertFalse(cm.split_tone_ok(mild, 9000))
        self.assertFalse(cm.split_tone_ok(grave, 1000))
        self.assertTrue(cm.split_tone_ok(grave, 9000))
        self.assertTrue(cm.split_tone_ok('anything else', 9000))
        self.assertTrue(cm.split_tone_ok(small, None))

    def test_one_move_said_once_whatever_its_phase(self):
        a = {'to': 1, 'at': 10.0, 'phase': 'notice', 'name': 'fiston38'}
        b = dict(a, at=18.0, phase='leaving')
        self.assertEqual(cm.move_key(a), cm.move_key(b))
        self.assertNotEqual(cm.move_key(a), cm.move_key(dict(a, to=2)))
        self.assertIsNone(cm.move_key(None))

    def test_a_chat_never_says_another_day(self):
        bo = cm.Booth.__new__(cm.Booth)
        wed_evening = time.struct_time((2026, 12, 2, 19, 30, 0, 2, 336, 0))
        bo.today = lambda: wed_evening
        sc = lambda *t: {'lines': [{'t': x} for x in t]}
        self.assertTrue(bo._wrong_day(sc("It's only Tuesday.", 'Indeed.')))
        self.assertFalse(bo._wrong_day(sc('Wednesday already, Jimmie.')))
        self.assertTrue(bo._wrong_day(sc('Nice Halloween costume, David.')))
        self.assertTrue(bo._wrong_day(sc('Good morning, Jimmie!')))
        self.assertFalse(bo._wrong_day(sc('A quick stage, this.')))
        bo.today = lambda: time.struct_time((2026, 12, 1, 8, 30, 0, 1, 335, 0))
        self.assertFalse(bo._wrong_day(sc('Good morning, Jimmie!', "It's only Tuesday.")))


class InterviewAndRadio(unittest.TestCase):
    """The post-race interview (the user, 1 Dec 2026): three tabs, a voice message, played on TV as team radio."""

    def test_team_radio_effect(self):
        import array
        import wave
        from acr_daily import radio
        d = tempfile.mkdtemp()
        src, dst = os.path.join(d, 'in.wav'), os.path.join(d, 'out.wav')
        with wave.open(src, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(array.array('h', (int(9000 * ((i // 20) % 2 * 2 - 1)) for i in range(16000))).tobytes())
        ms = radio.team_radio(src, dst)
        self.assertGreater(ms, 2000)                                    # (the beeps and static either end)
        self.assertEqual(radio.wav_ms(dst), ms)

    def test_tabs_and_sending_what_was_done(self):
        from acr_daily import questionnaire
        sent = []
        app = SimpleNamespace(s={}, api=SimpleNamespace(comment=lambda *a: sent.append(('comment',) + a),
                                                        comment_voice=lambda on, b: sent.append(('voice', on, len(b)))),
                              sub_l=SimpleNamespace(configure=lambda **k: None))
        questionnaire.offer(app, {'on': '2026-12-01/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        z = app.quiz
        self.assertEqual(z['tab'], 'question')
        questionnaire.tab(app, 'voice')
        self.assertEqual(z['tab'], 'voice')
        questionnaire.send(app, lambda fn, *x: fn(*x))
        self.assertIn('Please answer', z['err'])                                # (nothing done yet)
        path = os.path.join(tempfile.mkdtemp(), 'v.wav')
        with open(path, 'wb') as f:
            f.write(b'RIFF' + b'\0' * 100)
        z['voice'] = {'path': path, 'ms': 4000}
        questionnaire.pick(app, 1)
        import threading
        done = threading.Event()
        questionnaire.send(app, lambda fn, *x: (fn(*x), done.set()))
        done.wait(5)
        self.assertEqual([s[0] for s in sent], ['comment', 'voice'])
        self.assertIsNone(app.quiz)


class HearYourself(unittest.TestCase):
    def test_your_own_message_played_when_you_come_to_tv_soon(self):
        """The user, 1 Dec 2026: "if a driver submits a voice message, then if they join tv mode somewhat soon (say within
        10 minutes) then this is played (so basically a chance for them to hear themselves)"."""
        import array
        import math
        import wave
        from acr_daily import tvshow
        d = tempfile.mkdtemp()
        path = os.path.join(d, 'mine.wav')
        with wave.open(path, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            # (a voice: a tone; silence is no message any more, radio.Silent)
            w.writeframes(array.array('h', (int(8000 * math.sin(i / 3.0)) for i in range(16000))).tobytes())
        bank = bank_of(['radio_self', 'radio_react', 'reporter_thanks'])
        for x in bank.by_event['radio_self']:
            x['v'] = 'reporter'
        b = cm.Booth(bank, FakePlayer(), None, clock=lambda: 0.0, rnd=random.Random(1))
        app = SimpleNamespace(s={'name': 'Kalle', 'steamId': '765'},
                              _my_voice={'on': '2026-12-01/1', 'path': path, 'at': time.monotonic(), 'played': False})
        r = tvshow.Reporter()
        with mock.patch.object(tvshow.show, 'phase', 'on'), mock.patch.object(tvshow.show, 'since', -100.0):
            self.assertFalse(r._mine(app, b, 50.0))                 # (made team radio first, in a thread)
            for _k in range(100):
                if app._my_voice.get('radio'):
                    break
                time.sleep(0.05)
            self.assertTrue(r._mine(app, b, 51.0))
        p = b.pending[0]
        self.assertEqual(p['line']['e'], 'radio_self')                # (Jimmie: "Here's the message you just sent us!")
        self.assertEqual(p['rest'][0]['v'], 'radio')                  # (then theirs, as team radio)
        self.assertEqual(p['rest'][0]['who'], 'Kalle')
        self.assertTrue(app._my_voice['played'])
        b.pending = []
        with mock.patch.object(tvshow.show, 'phase', 'on'), mock.patch.object(tvshow.show, 'since', -100.0):
            self.assertFalse(r._mine(app, b, 60.0))                 # (once)
            app._my_voice = dict(app._my_voice, played=False, at=time.monotonic() - 700)
            self.assertFalse(r._mine(app, b, 61.0))                 # (more than ten minutes later: not)


class JimmieWeather(unittest.TestCase):
    """Jimmie's chats from the roadside fit the day (the user, 1 Dec 2026: "it's hot here, it's cold here")."""

    def test_hot_and_cold(self):
        b = cm.Booth(bank_of(ALL), FakePlayer(), None, clock=lambda: 0.0, rnd=random.Random(1))
        b.today = lambda: PLAIN_DAY
        snow = {'track': 'Sweden Vargasen', 'surface': 'Snow', 'weatherLabel': 'Light snow', 'startSeconds': 12 * 3600}
        greece = {'track': 'Greece Loutraki', 'surface': 'Gravel', 'weatherLabel': 'Clear', 'startSeconds': 13 * 3600}
        wet = dict(greece, weatherLabel='Heavy rain')
        self.assertIn('cold', b.when({'ch': snow, 'car': None}, 0.0))
        self.assertIn('hot', b.when({'ch': greece, 'car': None}, 0.0))
        self.assertFalse({'hot', 'cold'} & b.when({'ch': wet, 'car': None}, 0.0))


class Settings(unittest.TestCase):
    def test_defaults_and_the_menu(self):
        self.assertEqual(cm.opts({}), {'on': True, 'text': False, 'music': True, 'volume': 80, 'banter': 'often',
                                       'radio': True, 'lang': 'auto'})
        self.assertEqual(cm.opts({'commentary': {'banter': 'lots'}})['banter'], 'often')
        from acr_daily import ig_settings                       # (SETTINGS > Commentary > Chat between them)
        a = SimpleNamespace(s={}, save_settings=lambda: None)
        ig_settings.click(SimpleNamespace(app=a), 'comm_banter', 'often')
        self.assertEqual(cm.opts(a.s)['banter'], 'often')
        self.assertIsNotNone(ig_settings.commentary_panel(a))
        from acr_daily.watch import Watch
        app = SimpleNamespace(s={}, save_settings=lambda: None)
        w = Watch(app)
        w.start('daily', 1)
        w.menu = list(w.menu_lines()).index('commentary')
        self.assertEqual(w.commentary_mode(), 'on')
        w.key('right')
        self.assertEqual((w.commentary_mode(), app.s['commentary']), ('off', {'on': False}))
        w.key('right')
        self.assertEqual(w.commentary_mode(), 'on')
        self.assertIsNone(cm.caption(app))

    def test_a_stage_while_your_car_stands_parked(self):
        # watching, the game's telemetry goes still (no stage read); the mod still says the Rally Weekend's stage
        def app(on_stage, alive, mode):
            p = SimpleNamespace(alive=lambda: alive, _mode=mode)
            return SimpleNamespace(_on_stage=lambda: on_stage, _pulse=lambda: p)
        self.assertTrue(cm._stage_up(app(True, False, None)))
        self.assertTrue(cm._stage_up(app(False, True, 'weekend')))
        self.assertFalse(cm._stage_up(app(False, True, 'none')))     # (the menus)
        self.assertFalse(cm._stage_up(app(False, False, 'weekend')))  # (the mod gone: the game closed)
        self.assertFalse(cm._stage_up(app(False, True, None)))       # (an older mod: can't be told)


class ReplayEnd(unittest.TestCase):
    def test_held_at_its_finish_line(self):
        """A replay played to its end holds there, paused, on the finish line: the finish still called, a while."""
        def booth_and(c, paused):
            b = cm.Booth(bank_of(ALL), FakePlayer(), None, clock=lambda: 0.0)
            b.welcomed = True
            r = SimpleNamespace(paused=paused, rate=1.0, waiting=False, last=200000, c=c)
            r.clock = lambda now: r.c
            return b, r
        b, r = booth_and(190000, False)
        self.assertTrue(cm._replay_plays(b, r, 10.0))
        r.c, r.paused = 200000, True
        self.assertTrue(cm._replay_plays(b, r, 20.0))
        self.assertTrue(cm._replay_plays(b, r, 30.0))
        self.assertFalse(cm._replay_plays(b, r, 40.0))          # (then quiet)
        b, r = booth_and(200000, True)                          # (opened at its end: nothing to call)
        self.assertFalse(cm._replay_plays(b, r, 10.0))


class TheBank(unittest.TestCase):
    def test_recorded_bank_matches_its_files(self):
        b = cm.Bank('en', folder=EN)
        if not b:
            self.skipTest('not recorded yet')
        for lines in b.by_event.values():
            for x in lines:
                self.assertTrue(os.path.exists(b.path(x)), x['f'])
                self.assertGreater(x['ms'], 300, x['f'])
        for ev in ('welcome', 'stop', 'finish_fastest', 'split_close', 'filler_drive', 'colour_chat'):
            self.assertTrue(b.has(ev), ev)


if __name__ == '__main__':
    unittest.main()


class Times(unittest.TestCase):
    """Times said aloud (the user, 1 Dec 2026: "discuss times, by mentioning times (minutes, seconds, miliseconds, what
    time it is etc.)"): numbers.py's clips put together in the line's own voice."""

    def test_the_clips_of_a_time_a_gap_the_clock(self):
        self.assertEqual(cm.time_keys('en', 201456), ['m3', 'n21', 'pt', 'n4', 'n5', 'n6'])
        self.assertEqual(cm.time_keys('zh', 201456), ['m3', 's21', 'n4', 'n5', 'n6'])
        self.assertEqual(cm.time_keys('en', 58012), ['n58', 'pt', 'n0', 'n1', 'n2'])
        self.assertIsNone(cm.time_keys('en', 31 * 60000))
        # (English, 1 Dec 2026: "7:16:8 but also 3 tenths of the leader")
        self.assertEqual(cm.time_keys('en', 436816, 'tenths'), ['m7', 'n16', 'pt', 'n8'])
        self.assertEqual(cm.time_keys('en', 436816, 'bare'), ['n7', 'c16', 'pt', 'n8'])
        self.assertEqual(cm.time_keys('en', 58012, 'bare'), ['n58', 'pt', 'n0'])      # (no minutes: as tenths)
        self.assertEqual(cm.gap_keys('en', 2345), ['n2', 'pt', 'n3', 'sw'])
        self.assertEqual(cm.gap_keys('en', -320), ['tn3'])
        self.assertEqual(cm.gap_keys('en', 40), ['hd4'])
        self.assertEqual(cm.gap_keys('en', 1000), ['n1', 'sw1'])
        self.assertEqual(cm.gap_keys('en', 24800), ['n24', 'sw'])
        self.assertEqual(cm.gap_keys('de', -420), ['n0', 'pt', 'n4', 'n2', 'sw'])
        self.assertEqual(cm.gap_keys('en', 75300), ['m1', 'n15', 'sw'])
        self.assertEqual(cm.clock_keys('en', 21, 5), ['h21', 'c5'])

    def test_a_line_with_a_time_put_together(self):
        d = tempfile.mkdtemp()
        b = cm.Bank('en', folder=d)
        for name in ('a.mp3', 'm3.mp3', 'n21.mp3', 'pt.mp3', 'n4.mp3', 'n5.mp3', 'n6.mp3'):
            with open(os.path.join(d, name), 'wb') as f:
                f.write(name.encode())
        for k in ('m3', 'n21', 'pt', 'n4', 'n5', 'n6'):
            b.nums['lead'][k] = {'f': k + '.mp3', 'ms': 300}
        line = {'id': 'x', 'e': 'finish_time', 'v': 'lead', 't': 'The clock stops at {TIME}.',
                'parts': [{'f': 'a.mp3', 'ms': 1000}, {'slot': 'TIME'}]}
        with mock.patch('acr_daily.settings.DIR', d):
            path, ms = cm.compose(b, line, {'TIME': 201456})
            self.assertEqual(ms, 1000 + 6 * 300)
            with open(path, 'rb') as f:
                self.assertEqual(f.read(), b'a.mp3m3.mp3n21.mp3pt.mp3n4.mp3n5.mp3n6.mp3')
            self.assertIsNone(cm.compose(b, line, {'TIME': None}))          # (not known: not this line)
        self.assertEqual(cm.slots_of(line), {'TIME'})

    def test_a_line_with_a_number_only_when_it_is_known(self):
        b = bank_of(['finish_time'])
        b.by_event['finish_time'][0]['parts'] = [{'f': 'x.mp3'}, {'slot': 'GAP'}]
        bo = cm.Booth(b, None, None, clock=lambda: 0.0, rnd=random.Random(1))
        for _k in range(20):
            bo.now_line = None
            self.assertTrue(bo._say({'event': 'finish_time', 'prio': 5}, 0.0, 80))
            self.assertNotIn('parts', bo.now_line['line'])              # (no gap known: the others)


class Reporter(unittest.TestCase):
    """TV's reporter, all recorded (the user, 1 Dec 2026: "you can just put predefined commentary without api"): the
    booth's handover with the driver's own name line and their time, then her line for that very answer."""

    def bank(self):
        b = bank_of(['reporter_call', 'reporter_time', 'reporter_dnf', 'reporter_anon_time', 'reporter_thanks',
                     'rep_feel_0', 'rep_feel_3'])
        for x in b.by_event['rep_feel_0'] + b.by_event['rep_feel_3']:
            x['v'] = 'reporter'
        b.names = {'76561198000000001': {'name': 'Kalle', 'lines': {'interview': {
            'id': 'iv1', 't': 'Our reporter has just spoken to Kalle!', 'f': 'names/iv1.mp3', 'ms': 1800}}}}
        return b

    def test_named_with_their_time_then_her_line_for_that_answer(self):
        from acr_daily import tvshow
        r = tvshow.Reporter()
        b = cm.Booth(self.bank(), None, None, clock=lambda: 0.0, rnd=random.Random(3))
        r.live = {'answers': [
            {'id': 1, 'updated': 5, 'steamId': '76561198000000002', 'name': 'Nobody', 'q': 'nope', 'a': 0, 'ms': 1},
            {'id': 2, 'updated': 6, 'steamId': '76561198000000001', 'name': 'Kalle', 'q': 'feel', 'a': 0,
             'ms': 251300}]}
        self.assertTrue(r.tell(b, 10.0))                 # (the first: no recorded lines for that question)
        p = b.pending[-1]
        self.assertEqual(p['line']['id'], 'iv1')
        self.assertEqual([x['e'] for x in p['rest']], ['reporter_time', 'rep_feel_0'])
        self.assertEqual(p['rest'][1]['v'], 'reporter')
        self.assertEqual((p['vals'], p['rest_event']), ({'TIME': 251300}, 'reporter'))
        self.assertEqual(r.now['name'], 'Kalle')
        self.assertFalse(r.tell(b, 20.0))                # (told: not again)

    def test_unknown_name_or_no_finish(self):
        from acr_daily import tvshow
        r = tvshow.Reporter()
        b = cm.Booth(self.bank(), None, None, clock=lambda: 0.0, rnd=random.Random(3))
        r.live = {'answers': [{'id': 3, 'updated': 1, 'steamId': '76561198000000009', 'name': 'Renamed', 'q': 'feel',
                               'a': 3, 'ms': 300000}]}
        r.tell(b, 1.0)
        p = b.pending[-1]
        self.assertEqual((p['line']['e'], [x['e'] for x in p['rest']]), ('reporter_anon_time', ['rep_feel_3']))
        r.live = {'answers': [{'id': 4, 'updated': 1, 'steamId': '76561198000000001', 'name': 'Kalle', 'q': 'feel',
                               'a': 3, 'ms': None, 'status': 'dnf'}]}
        r.tell(b, 2.0)
        p = b.pending[-1]
        self.assertEqual((p['line']['id'], [x['e'] for x in p['rest']], p['vals']),
                         ('iv1', ['reporter_dnf', 'rep_feel_3'], None))


class Show(unittest.TestCase):
    """WATCH as a TV show (tvshow.py): silence while the stage loads, the titles, the welcome with their names."""

    def test_loading_then_the_titles_then_the_welcome(self):
        from acr_daily import tvshow
        s = tvshow.Show()
        s.music = mock.Mock(track=None)
        frame = SimpleNamespace(packet=0)
        a = SimpleNamespace(last_frame=frame)
        b = cm.Booth(bank_of(['welcome_named', 'intro_reply']), None, None, clock=lambda: 0.0, rnd=random.Random(1))
        t = 100.0
        self.assertEqual(s.tick(a, ('daily', 1, 1), True, b, True, True, t), 'loading')
        for _k in range(20):                     # (stuttering: a few frames a second)
            t += 0.5
            frame.packet += 3
            s.tick(a, ('daily', 1, 1), True, b, True, True, t)
        self.assertTrue(s.quiet())
        for _k in range(100):                    # (smooth: 60 frames a second)
            t += 0.05
            frame.packet += 3
            if s.tick(a, ('daily', 1, 1), True, b, True, True, t) != 'loading':
                break
        self.assertEqual(s.phase, 'opening')
        s.music.play.assert_called_with('opening', tvshow.OPEN_VOL, fade_s=0.05)
        self.assertTrue(b.named)                 # (the two introduced on the titles: their hello said over them)
        self.assertFalse(s.quiet())
        self.assertEqual(tvshow.OPEN_S, 5.0)     # (the user, 1 Dec 2026: "Make intro ... 5 seconds")
        self.assertEqual(s.tick(a, ('daily', 1, 1), True, b, True, True, t + tvshow.OPEN_S), 'live')
        # ENTER during the titles: skipped (only then)
        s2 = tvshow.Show()
        s2.music = mock.Mock(track=None)
        self.assertFalse(s2.skip())
        s2.reset(('daily', 3, 3), t)
        s2.go('opening', t)
        self.assertTrue(s2.skip())
        self.assertEqual(s2.tick(a, ('daily', 3, 3), True, b, True, True, t + 1.0), 'live')
        # watched again soon after: no titles
        self.assertEqual(s.tick(a, ('daily', 2, 2), True, b, True, True, t + 30), 'loading')
        for _k in range(100):
            t += 0.05
            frame.packet += 3
            s.tick(a, ('daily', 2, 2), True, b, True, True, t + 30)
        self.assertEqual(s.phase, 'live')


class TvReplayCut(unittest.TestCase):
    """TV's replay cut under its wipe (the user, 1 Dec 2026: "The TV replay scene change is a bit lagging"): the car
    switched as the wipe covers the middle of the screen, in and out, not before it nor after it has gone."""

    def test_the_cut_in_and_out_under_the_wipe(self):
        from acr_daily import tvshow
        src = SimpleNamespace(id=7, name='Kalle', car='Lancia Delta S4', sid='1', fin_ms=None, rpm_top=7000, dash=[],
                              trace=SimpleNamespace(s=[(ms, ms / 30.0, 0.0, 0.0, 0.0, 0.0, 0.0)
                                                       for ms in range(0, 20001, 100)]))
        d = tvshow.Director()
        p = mock.patch.object(tvshow, 'director', d)        # (replay_bug draws the module's own)
        p.start()
        self.addCleanup(p.stop)
        w = SimpleNamespace(tv=True, replay=None, target=7)
        t = 100.0
        d.start(w, None, src, 5000, 7000, 1.0, 'moment', t, 7)
        self.assertIsNone(w.replay)                       # (the wipe comes in first)
        _bug, wipe = tvshow.replay_bug(w, t + 0.1, KIT)
        self.assertIsNotNone(wipe)
        d.tick(w, None, t + tvshow.CUT_S - 0.01)
        self.assertIsNone(w.replay)
        d.tick(w, None, t + tvshow.CUT_S + 0.001)
        clip = d.clip.driver
        self.assertIs(w.replay, clip)                     # (the cut: the wipe over the middle of the screen)
        self.assertEqual(w.target, clip.id)
        for sw in (1920, 2580, 3840):                    # (16:9, the user's 3440 x 1440, 32:9)
            for k in (tvshow.WIPE_HOLD[0], tvshow.CUT_S / tvshow.WIPE_S, tvshow.WIPE_HOLD[1]):   # (all of it covered)
                x = tvshow.wipe_x(k, sw)
                self.assertLessEqual(x, 0)
                self.assertGreaterEqual(x + tvshow.wipe_total(sw), sw)
            self.assertLessEqual(tvshow.wipe_x(0.0, sw) + tvshow.wipe_total(sw), 0)   # (off the screen before, after)
            self.assertGreaterEqual(tvshow.wipe_x(1.0, sw), sw)
        w.app = SimpleNamespace(ghostcars=SimpleNamespace(rect=(0, 0, 3440, 1440)))
        # (the broadcast's units on 3440 x 1440: 2580 less the mod's 36-unit margins, plus the bleed past them; at
        # 16:9 the mod draws it at 80 %, so more units across)
        self.assertEqual(tvshow.screen_w(w), 2580 - 72 + 128)
        self.assertEqual(tvshow.screen_w(SimpleNamespace()), round((1920 - 72) / 0.8) + 128)
        self.assertLess(clip.clock(t + tvshow.CUT_S + 0.01), 5100)   # (played from its start as it comes on)
        end = t + tvshow.CUT_S + 2.5                      # (2 s of clip at 1x: its end)
        d.tick(w, None, end)
        self.assertIs(w.replay, clip)                     # (the wipe out first...)
        d.tick(w, None, end + tvshow.CUT_S + 0.001)
        self.assertIsNone(w.replay)                       # (...the cut back under it)
        self.assertEqual(w.target, 7)
        self.assertIsNotNone(d.clip)                      # (its wipe still going out)
        _bug, wipe = tvshow.replay_bug(w, end + tvshow.CUT_S + 0.1, KIT)
        self.assertIsNotNone(wipe)
        d.tick(w, None, end + tvshow.WIPE_S + 0.001)
        self.assertIsNone(d.clip)
        self.assertEqual(tvshow.replay_bug(w, end + tvshow.WIPE_S + 0.001, KIT), (None, None))


class TvReplayChoice(unittest.TestCase):
    """Which moment TV replays, and when (the TV test, 1 Dec 2026): not over the call still to come after a scream, not
    the same driver's again within CLIP_SAME_S, a stop in it makes it a crash's replay."""

    def setUp(self):
        from acr_daily import tvshow
        self.tv = tvshow
        self.src = SimpleNamespace(id=7, name='Kalle', car='Lancia Delta S4', sid='1', fin_ms=None, rpm_top=7000, dash=[],
                                   standing=False,
                                   trace=SimpleNamespace(s=[(ms, ms / 30.0, 0.0, 0.0, 0.0, 0.0, 0.0)
                                                            for ms in range(0, 120001, 100)],
                                                         ms=list(range(0, 120001, 100))))
        self.w = SimpleNamespace(tv=True, replay=None, target=7, drivers=lambda: [self.src], followed=lambda: self.src)
        self.booth = SimpleNamespace(rnd=SimpleNamespace(random=lambda: 0.0, uniform=lambda a, b: a, choice=lambda x: x[0]),
                                     pending=[], now_line=None, speaking=lambda now: False,
                                     stop=lambda: None, push=lambda *a, **k: None)
        self.d = tvshow.Director()
        self.d.keep = lambda *a: None

    def test_waits_for_the_call(self):
        self.d.note('big_moment', 7, 30000, 100.0)
        self.booth.pending = [{'event': 'big_moment', 'prio': 7, 'chain': False}]   # (the scream said, its call next)
        self.d.tick(self.w, self.booth, 103.0)
        self.assertIsNone(self.d.clip)
        self.booth.pending = []
        self.d.tick(self.w, self.booth, 104.0)
        self.assertIsNotNone(self.d.clip)

    def test_a_stop_in_it_is_a_crash_and_one_replay_of_it(self):
        self.d.note('big_moment', 7, 30000, 100.0)
        self.d.note('stop', 7, 33000, 101.0)
        self.d.tick(self.w, self.booth, 104.0)
        self.assertEqual(self.d.clip.kind, 'crash')
        self.assertEqual(self.d.moments, [])

    def test_not_the_same_driver_again_soon(self):
        self.d.note('big_moment', 7, 30000, 100.0)
        self.d.tick(self.w, self.booth, 104.0)
        self.d.clip = None
        self.d.last_clip = -1e9                          # (the gap between any two replays: not what's tested)
        self.d.note('big_moment', 7, 90000, 160.0)
        self.d.tick(self.w, self.booth, 164.0)
        self.assertIsNone(self.d.clip)
        self.d.note('big_moment', 7, 100000, 100.0 + self.tv.CLIP_SAME_S + 5)
        self.d.tick(self.w, self.booth, 100.0 + self.tv.CLIP_SAME_S + 9)
        self.assertIsNotNone(self.d.clip)


def _run(did, name, kmh_at, length=1000.0, dt=20):
    """A kept-like run along a straight road on x (its speed, km/h, a function of the metres): poses every dt ms."""
    s, x, t = [], 0.0, 0
    while x < length:
        s.append((t, x, 0.0, 0.0, 0.0, 0.0, 0.0))
        x += kmh_at(x) / 3.6 * dt / 1000.0
        t += dt
    return SimpleNamespace(id=did, name=name, car='Lancia Delta S4', sid=str(did), fin_ms=t, rpm_top=7000, dash=[],
                           standing=False, run=1, trace=SimpleNamespace(s=s, ms=[p[0] for p in s]))


class _Road:
    """A straight 1000 m road on x, a point every 5 m (as judge.Route: points, cum, length, nearest)."""

    def __init__(self):
        self.points = [(i * 5.0, 0.0) for i in range(201)]
        self.cum = [i * 5.0 for i in range(201)]
        self.length = 1000.0

    def nearest(self, x, z, idx=None):
        return max(0, min(200, int(round(x / 5.0)))), abs(z)


class TvReplaysKept(unittest.TestCase):
    """TV's replays kept from TV on to TV off, by stage (the user, 3 Dec 2026: "if i see some nice scene replay in Daily
    1, then automove to Daily 2, then automove to Daily 1, i still should be able to see replays from old Daily 1"),
    two of them compared side by side, and the REPLAY bug saying whose run it is."""

    def setUp(self):
        from acr_daily import tvshow
        self.tv = tvshow
        self.d = tvshow.Director()

    def test_runs_kept_by_stage_and_their_moments(self):
        a = _run(7, 'Kalle', lambda x: 90.0)
        self.d.note('impact', 7, 20000, 10.0)
        self.d.keep([a], 'daily:1')
        b = _run(8, 'Ott', lambda x: 90.0)
        self.d.keep([b], 'daily:2')
        self.assertEqual([k.name for k in self.d.here('daily:1')], ['Kalle'])
        self.assertEqual(self.d.here('daily:1')[0].marks, [(20000, 'impact')])
        self.assertEqual([k.name for k in self.d.here('daily:2')], ['Ott'])
        self.d.forget()
        self.assertEqual(self.d.here('daily:1'), [])

    def test_a_quiet_stage_shows_its_own_earlier_moment(self):
        a = _run(7, 'Kalle', lambda x: 90.0)
        self.d.note('impact', 7, 20000, 10.0)
        self.d.keep([a], 'daily:1')
        self.d.moments = []
        self.d.keep([_run(8, 'Ott', lambda x: 90.0)], 'daily:2')
        ch = {'id': 'daily:1'}
        w = SimpleNamespace(tv=True, replay=None, target=None, drivers=lambda: [], followed=lambda: None,
                            ch=lambda: ch, judge=lambda: None)
        pushed = []
        booth = SimpleNamespace(rnd=random.Random(1), pending=[], now_line=None, speaking=lambda now: False,
                                stop=lambda: None, push=lambda ev, *a, **k: pushed.append(ev), bank=None)
        self.tv.show.since = -1e9
        self.tv.RECALL_P, keep = 1.0, self.tv.RECALL_P
        try:
            self.d.tick(w, booth, 1000.0)
        finally:
            self.tv.RECALL_P = keep
        self.assertIsNotNone(self.d.clip)
        self.assertEqual((self.d.clip.name, self.d.clip.kind), ('Kalle', 'crash'))
        self.assertEqual(pushed[:2], ['replay_intro', 'replay_crash'])

    def test_two_runs_compared_where_they_differ(self):
        fast = _run(7, 'Kalle', lambda x: 100.0)
        # (a crash at 200-300 m, seconds lost: not that stretch, the faster one gone from the picture; the close one)
        slow = _run(8, 'Ott', lambda x: 15.0 if 200 <= x <= 300 else 92.0 if 500 <= x <= 700 else 100.0)
        got = self.tv.compare_work(_Road(), [slow, fast])
        self.assertEqual(got['state'], 'ready')
        self.assertEqual([k.name for k in got['runs']], ['Kalle', 'Ott'])
        self.assertGreater(got['times'][1] - got['times'][0], self.tv.COMPARE_MIN_MS)
        self.assertLessEqual(got['times'][1] - got['times'][0], self.tv.COMPARE_MAX_MS)
        sec = got['sec']
        self.assertTrue(450 <= sec['km0'] * 1000 <= 700, sec)
        w = SimpleNamespace(replay=None, target=None)
        self.assertTrue(self.d.compare(w, None, got, 50.0))
        c = self.d.clip
        self.assertEqual(c.kind, 'compare')
        self.assertEqual([p.id for p in c.driver.pair], [self.tv.REPLAY2_ID])
        self.assertEqual(c.cmp['names'], ['Kalle', 'Ott'])

    def test_the_replay_bug_says_whose_run(self):
        from acr_daily import ingamekit as k
        kit = {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'stack': k.stack, 'txt': k.txt,
               'NAVY': '0A1428', 'RED': 'E30613', 'WHITE': 'FFFFFF', 'SOFT': 'AAAAAA', 'TWITCH': 'BF94FF',
               'who': lambda name, sid: {'country': None, 'team': 'ACR', 'sub': True}}
        c = self.tv.Clip(SimpleNamespace(sid='5'), 'crash', 'Kalle Rovanperä', 0.0, None, 0.5)
        tag = self.tv.replay_tag(c, kit)
        words = json.dumps(tag, ensure_ascii=False)
        for w in ('REPLAY', 'KALLE ROVANPERÄ', 'ACR', 'BF94FF'):
            self.assertIn(w, words)
        heights = [x['h'] for x in tag['c'] if x.get('t') == 'size']
        self.assertEqual(heights, [self.tv.TAG_H, self.tv.TAG_H])      # (the word's box and the name's: one height)
        # (a comparison: "NAME VS NAME", red the faster, blue the other)
        cc = self.tv.Clip(SimpleNamespace(sid='5'), 'compare', 'Ott', 0.0, None, 0.6)
        cc.cmp = {'names': ['Kalle', 'Ott'], 'sids': ['5', '6']}
        words = json.dumps(self.tv.replay_tag(cc, kit), ensure_ascii=False)
        self.assertLess(words.index('KALLE'), words.index('"VS"'))
        self.assertLess(words.index('"VS"'), words.index('OTT'))
        self.assertIn('E30613', words)
        self.assertIn('0A84FF', words)
        # (a team's tag as the server sends it: its text, not the dict printed whole, 3 Dec 2026)
        kit['who'] = lambda name, sid: {'country': None, 'team': {'text': 'LTD', 'color': '#7BE07B'}, 'sub': False}
        words = json.dumps(self.tv.replay_tag(c, kit), ensure_ascii=False)
        self.assertIn('"LTD"', words)
        self.assertNotIn("'text'", words)
        self.assertTrue(all(x['c'].get('sk') == self.tv.TAG_SK for x in tag['c'] if x.get('t') == 'size'))


def _node(*a, **k):
    return {'a': a, 'k': k}


KIT = {'box': _node, 'col': _node, 'row': _node, 'sp': _node, 'size': _node, 'stack': _node, 'txt': _node,
       'NAVY': 1, 'RED': 2, 'WHITE': 3, 'SOFT': 4}


class LinesThatFit(unittest.TestCase):
    """A line said only where it fits (the TV test, 1 Dec 2026): David's answer to what Ava asked, an open question
    before an answer not written for one, no "that car" over the studio, no dust on snow."""

    def booth(self, lines):
        b = cm.Bank('xx', folder=tempfile.mkdtemp())
        for ev, texts in lines.items():
            b.by_event[ev] = [{'id': '%s%d' % (ev, i), 'e': ev, 'v': 'lead', 't': t, 'f': '%s%d.mp3' % (ev, i),
                               'ms': 2000} for i, t in enumerate(texts)]
        b.voices = {'lead': {'label': 'COMMENTARY'}, 'colour': {'label': 'ANALYSIS'}}
        return cm.Booth(b, FakePlayer(), None, clock=lambda: 0.0, rnd=random.Random(2))

    def said(self, booth, ev, n=30, **item):
        out = set()
        for k in range(n):
            booth.history = None
            booth.now_line = None
            self.assertTrue(booth._say(dict({'event': ev, 'prio': 3}, **item), float(k), 1.0))
            out.add(booth.now_line['line']['t'])
        return out

    def test_his_answer_to_her_question(self):
        own_q = "David, are you as nervous as I am?"
        b = self.booth({'colour_ask': [own_q, "David, would you be this quick?", "David, any predictions?"],
                        'lead_answer': ["More nervous, Ava! Much more!", "Too early to tell!", "I'd love to say yes!",
                                        "The bravest one, Ava!"]})
        self.assertNotIn("David, would you be this quick?", self.said(b, 'colour_ask'))
        b.asked = own_q
        self.assertEqual(self.said(b, 'lead_answer'), {"More nervous, Ava! Much more!"})
        b.asked = "David, any predictions?"                  # (not a yes-or-no question: no "I'd love to say yes!")
        self.assertEqual(self.said(b, 'lead_answer'), {"Too early to tell!"})
        b.asked = "David, top five or not?"
        self.assertEqual(self.said(b, 'lead_answer'), {"Too early to tell!", "I'd love to say yes!"})

    def test_an_open_question_before_a_fact(self):
        b = self.booth({'ask_chat': ["Ava, is this a stage for the brave or for the clever?", "What's your take, Ava?"]})
        self.assertEqual(self.said(b, 'ask_chat', then='colour_fact'), {"What's your take, Ava?"})

    def test_his_answer_in_another_language(self):
        asks = ['a%d' % i for i in range(24)]
        answers = ['n%d' % i for i in range(22)] + ['bravest', 'watch', 'jump', 'nervous']
        b = self.booth({'colour_ask': asks, 'lead_answer': answers})
        got = self.said(b, 'colour_ask', n=120)
        self.assertNotIn('a14', got)                     # ("would you be this quick?": none of his answers fits)
        self.assertTrue(got <= {'a%d' % i for i in cm.ASK_PREDICT_IDX} | {'a20', 'a21', 'a22', 'a23'})
        b.asked = 'a0'                                   # ("can they keep this pace?": no "That big jump!")
        self.assertEqual(self.said(b, 'lead_answer', n=80) & {'bravest', 'watch', 'jump', 'nervous'}, set())
        b.asked = 'a22'                                  # ("your favourite moment so far?")
        self.assertEqual(self.said(b, 'lead_answer'), {'jump'})

    def test_her_answer_before_a_studio_page(self):
        b = self.booth({'ask_chat': ["What's your take, Ava?"], 'colour_chat': ["Smooth is fast."],
                        'studio_sectors': ["The sectors!"]})
        self.assertTrue(b._say({'event': 'ask_chat', 'prio': 1, 'then': 'colour_chat'}, 0.0, 1.0))
        b.push('studio_sectors', 0.5, prio=cm.PRIO['studio_sectors'], chain=True, exp=30.0, studio=True)
        self.assertEqual(b._next(1.0)['event'], 'colour_chat')

    def test_an_open_question_in_another_language(self):
        # (the English lines translated in order: the open ones at English's places. The French TV watch, 5 Dec 2026)
        asks = ['q%d' % i for i in range(30)]
        b = self.booth({'ask_chat': asks})
        self.assertTrue(self.said(b, 'ask_chat', n=80, then='colour_chat') <= {'q%d' % i for i in cm.OPEN_ASK_IDX})
        self.assertGreater(len(self.said(b, 'ask_chat', n=80)), len(cm.OPEN_ASK_IDX))

    def test_not_the_words_just_said(self):
        b = self.booth({'colour_bad': ["Heute nicht ganz da, oder?", "Die Straße hat zurückgebissen."]})
        out = set()
        for k in range(20):
            b.history = None
            b.now_line = {'line': {'t': 'Heute nicht ganz da.'}, 'until': -1.0}
            self.assertTrue(b._say({'event': 'colour_bad', 'prio': 3}, float(k), 1.0))
            out.add(b.now_line['line']['t'])
        self.assertEqual(out, {"Die Straße hat zurückgebissen."})

    def test_no_car_on_screen_no_that_car(self):
        b = self.booth({'colour_funny': ["The co-driver's notes probably just say \"help\" at this point.",
                                         "My mother still thinks rallying is a kind of protest march."]})
        b.car_on = False
        self.assertEqual(self.said(b, 'colour_funny'), {"My mother still thinks rallying is a kind of protest march."})
        b.car_on = True
        self.assertEqual(len(self.said(b, 'colour_funny')), 2)

    def test_no_dust_on_snow(self):
        b = self.booth({'filler_drive': ["Look at the dust hanging in the air behind them!", "Sideways and flat out!"]})
        b.surface = 'snow'
        self.assertEqual(self.said(b, 'filler_drive'), {"Sideways and flat out!"})
        b.surface = 'gravel'
        self.assertEqual(len(self.said(b, 'filler_drive')), 2)


class SpokenPhrases(unittest.TestCase):
    """Other languages say a time as one phrase: "pięć dwadzieścia i trzysta dwadzieścia dwie tysięczne"."""

    def test_time(self):
        self.assertEqual(cm.time_phrase_keys('pl', 320322), ['ts5_20', 'tq322'])
        self.assertEqual(cm.time_phrase_keys('pl', 320322, 'tenths'), ['ts5_20', 'tt3'])
        self.assertEqual(cm.time_phrase_keys('de', 300000), ['ts5_0'])
        self.assertEqual(cm.time_phrase_keys('pl', 320050, 'tenths'), ['ts5_20'])
        self.assertIsNone(cm.time_phrase_keys('en', 320322))
        self.assertIsNone(cm.time_phrase_keys('pl', 59000))
        self.assertIsNone(cm.time_phrase_keys('pl', 16 * 60000))

    def test_gap(self):
        self.assertEqual(cm.gap_phrase_keys('fr', 40), ['gh4'])
        self.assertEqual(cm.gap_phrase_keys('fr', -300), ['gt3'])
        self.assertEqual(cm.gap_phrase_keys('fr', 2345), ['gs2_3'])
        self.assertEqual(cm.gap_phrase_keys('fr', 2050), ['gs2'])
        self.assertEqual(cm.gap_phrase_keys('fr', 24000), ['gs24'])
        self.assertIsNone(cm.gap_phrase_keys('fr', 61000))

    def test_ways_fall_back(self):
        ways = cm.slot_ways('pl', 'TIME', 320322)
        self.assertEqual(ways[:2], [['ts5_20', 'tq322'], ['ts5_20', 'tt3']])
        self.assertTrue(len(ways) == 3)   # the old word-by-word way last, for a pack without the phrases
        self.assertEqual(cm.slot_ways('en', 'TIME', 320322), [cm.slot_keys('en', 'TIME', 320322)])
