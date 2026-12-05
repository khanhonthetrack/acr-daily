"""The commentary in every WATCH mode (the user, 30 Nov 2026: "make sure it works in all watch modes"): the real Watch,
its drivers as the relay gives them (livelink.LiveDriver) or a replay's (replayplay.ReplayDriver), over a 6 km stage,
the shipped bank, a clock of the test's own. What is said is what a viewer hears: a welcome, the place, the driver,
the splits, the finish; quiet in COPILOT; a replay's commentary only while it plays at its own speed."""
import collections
import os
import random
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import commentator as cm
from acr_daily import ig_tv, livelink, replayplay, watch as watch_mod
from acr_daily.judge import Judge

STAGE_M, STEP_M, KMH = 6000.0, 20.0, 108.0
MS_PER_M = 3600.0 / KMH                                     # (33.3 ms a metre: 200 s for the stage)
FIN_MS = int(STAGE_M * MS_PER_M)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def stage_ch(kind_id='daily:2026-11-30-1'):
    route = [[x, 0.0] for x in range(0, int(STAGE_M) + 1, int(STEP_M))]
    return {'id': kind_id, 'track': 'Vargasvagen West', 'stageId': 'SwedenWeekendShort_VargasvagenWest',
            'car': 'Lancia Delta S4', 'carId': 'LanciaDeltaS4', 'carAliases': [], 'route': route, 'penaltyMs': 0,
            'weatherGame': 'WT_LIGHT_SNOW', 'startSeconds': 9 * 3600}


def held_of(ch):
    j = Judge(ch)
    j.set_ghost_splits([48000, 97000, 146000], 195000)     # (the day's #1: 3:15.0, a touch quicker than our car)
    board = {'entries': [{'name': 'Leader', 'steamId': '1', 'totalMs': 195000},
                         {'name': 'Second', 'steamId': '2', 'totalMs': 199000},
                         {'name': 'Third', 'steamId': '3', 'totalMs': 203000},
                         {'name': 'Fourth', 'steamId': '4', 'totalMs': 210000}]}
    return {'ch': ch, 'judge': j, 'live': None, 'board': board, 'cars': [{'id': 'LanciaDeltaS4', 'name': 'Lancia Delta S4'}]}


def rows():
    """A run's samples: (ms, x, y, z, heading, pitch, roll) and its dash (ms, kmh, gear, rpm, gas, brake, steer)."""
    s, d = [], []
    for k in range(0, FIN_MS + 1, 100):
        x = min(STAGE_M, k / MS_PER_M)
        s.append((k, x, 0.0, 0.0, 0.0, 0.0, 0.0))
        d.append((k, KMH, 4, 6500, 1.0, 0.0, 0.0))
    return s, d


def live_driver(clock, did=7, name='uzuramcrae', sid='76561198000000007'):
    d = livelink.LiveDriver(did, name, 'Lancia Delta S4', 1)
    s, dash = rows()
    d.add(s, clock())
    d.start_wall = clock()                                   # (their run began as WATCH came on)
    d.dash = collections.deque(dash, maxlen=len(dash) + 1)
    d.sid, d.standing = sid, False
    return d


def replay_driver(clock):
    s, dash = rows()
    doc = {'head': {'driver': {'name': 'uzuramcrae', 'steamId': '76561198000000007'}, 'car': 'Lancia Delta S4',
                    'finMs': FIN_MS, 'track': 'Vargasvagen West'},
           'rows': [[a[0], int(a[1] * 100), 0, 0, 0, 0, 0, int(b[1] * 10), b[2], b[3], 1000, 0, 0]
                    for a, b in zip(s, dash)]}
    r = replayplay.ReplayDriver(doc)
    r.waiting = False
    r.seek(r.first)
    r.play(True)
    return r


class Heard:
    """The booth's player: what would be heard, in order."""
    busy = True

    def __init__(self):
        self.said = []

    def play(self, path, volume):
        self.said.append(os.path.basename(path))

    def stop(self):
        pass


class Modes(unittest.TestCase):
    def setUp(self):
        # (other tests' tkinter variables left in reference cycles: collected here, on the main thread. Collected in a
        # booth / TV thread instead, Tcl aborts the whole run: "Tcl_AsyncDelete: async handler deleted by the wrong
        # thread", 3 Dec 2026)
        import gc
        gc.collect()
        self.clock = Clock()
        p = mock.patch('time.monotonic', self.clock)
        p.start()
        self.addCleanup(p.stop)
        self.bank = cm.Bank('en', folder=os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'commentary',
            'recorded', 'en'))                           # (English: a pack since 1 Dec 2026, recorded here, not in git)
        if not self.bank:
            self.skipTest('not recorded yet')
        self.player = Heard()
        self.booth = cm.Booth(self.bank, self.player, None, clock=self.clock, rnd=random.Random(5))
        self.booth.today = lambda: time.localtime(time.mktime((2026, 11, 18, 12, 0, 0, 0, 0, -1)))   # (no season)
        self.events, self.lines = [], []
        say = self.booth._say

        def said(item, now, volume):
            ok = say(item, now, volume)
            if ok:
                self.events.append(item['event'])
                self.lines.append((now, self.booth.now_line['line']))
            return ok
        self.booth._say = said
        cm._booth = self.booth
        cm._welcomed_at = cm._tv_seen_at = -1e9
        self.addCleanup(setattr, cm, '_booth', None)
        self.cars = []
        self.app = SimpleNamespace(
            s={'token': 'x'}, dailies={}, tt={}, tv={},
            ghostcars=SimpleNamespace(live=SimpleNamespace(others=lambda: list(self.cars), set_want=lambda ids: None,
                                                          state='live')),
            _on_stage=lambda: False,                         # (watching: your parked car's telemetry still)
            _pulse=lambda: SimpleNamespace(alive=lambda: True, _mode='weekend'))
        self.app.watch = watch_mod.Watch(self.app)
        self.ig = SimpleNamespace(app=self.app, _in_menus=lambda: False)

    def run_for(self, seconds, step=0.1):
        end = self.clock.t + seconds
        while self.clock.t < end:
            self.app.watch.followed()                        # (the broadcast's draw: ig_watch, every frame)
            cm.tick(self.ig, now=self.clock.t)
            self.clock.t += step

    def assert_a_stage_called(self):
        ev = self.events
        self.assertIn(ev[0], ('welcome', 'welcome_tv', 'welcome_named', 'welcome_tv_named', 'welcome_ranked',
                              'welcome_special'), ev[:5])
        if ev[0].endswith('_named'):                     # ("I'm David, and alongside me is Ava": her hello next)
            self.assertIn('intro_reply', ev[1:4])
        self.assertTrue(any(e.startswith(('loc_', 'stage_')) for e in ev), ev[:8])
        self.assertTrue(any(e.startswith('split_') for e in ev), ev)
        self.assertTrue(any(e.startswith('finish_') or e == 'name_finish' for e in ev), ev)
        self.assertGreater(len(ev), 12, ev)
        cap = cm.caption(self.app, self.clock.t) if self.booth.speaking(self.clock.t) else None
        if cap is not None:
            self.assertTrue(cap['text'])

    # ---- the modes
    def test_watch_a_daily(self):
        self.app.dailies[1] = held_of(stage_ch())
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True                         # (commentary on TV only: the user, 1 Dec 2026)
        self.run_for(230)
        self.assert_a_stage_called()

    def test_watch_a_time_trial(self):
        """Not TV: no commentary (the user, 1 Dec 2026: "commentary is only in tv mode for dailies and in ranked events")."""
        self.app.tt[2] = held_of(stage_ch('tt:55'))
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('tt', 2)
        self.run_for(230)
        self.assertEqual(self.events, [])

    def test_watch_an_event_stage(self):
        """A championship's or a cup's stage: no commentary; a ranked session on RANKED TV: its own welcome, the stage."""
        for kind in ('league', 'cup'):
            with self.subTest(kind):
                self.events.clear()
                cm._welcomed_at = cm._tv_seen_at = -1e9
                ev = dict(held_of(stage_ch('ev:%s' % kind)), kind=kind, eventId=31, name='ACR WEEKLY')
                self.cars[:] = [live_driver(self.clock)]
                self.app.watch.start('event', 1, event=ev)
                self.run_for(60)
                self.assertEqual(self.events, [])
                self.app.watch.stop()
                self.run_for(1)
        self.events.clear()
        cm._welcomed_at = cm._tv_seen_at = -1e9
        key = ('junior', 1)
        ev = dict(held_of(stage_ch('ev:live')), kind='live', eventId=31, name='Rally4 Junior Cup · Wales',
                  session=key, ranked={'series': 'junior', 'special': False, 'stages': 3})
        self.app.rtv = {'on': True, 'key': key, 'over': False}
        self.app.lr_data = {key: {'entrants': 4, 'standings': []}}
        self.cars[:] = [live_driver(self.clock)]
        self.app.watch.start('event', 1, event=ev)
        self.app.watch.tv = True
        self.run_for(230)
        self.assert_a_stage_called()
        self.assertEqual(self.events[0], 'welcome_ranked')

    def test_a_driver_picked_on_the_list(self):
        self.app.dailies[1] = held_of(stage_ch())
        self.cars[:] = [live_driver(self.clock, 5, 'someone', '5'), live_driver(self.clock, 7)]
        self.app.watch.start('daily', 1, prefer='76561198000000007')
        self.app.watch.tv = True
        self.run_for(230)
        self.assert_a_stage_called()
        self.assertEqual(self.app.watch.target, 7)

    def test_tv(self):
        self.app.dailies = {1: dict(held_of(stage_ch()), live=[]), 2: dict(held_of(stage_ch('daily:2')), live=[])}
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        self.app.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        with mock.patch.object(ig_tv, 'tick', lambda ig, now=None: None):
            self.run_for(230)
            self.assert_a_stage_called()
            self.assertIn(self.events[0], ('welcome_tv', 'welcome_tv_named'))
            # TV moving on to the other daily: said
            self.app.tv['move'] = {'to': 2, 'phase': 'notice', 'at': self.clock.t, 'name': 'Second'}
            n = len(self.events)
            self.run_for(60)
        self.assertIn('tv_move', self.events)
        # (then nothing more till the other stage: the user, 3 Dec 2026, "say "we're moving" and stay silent")
        self.assertEqual([e for e in self.events[n:] if e != 'tv_move'], [], self.events[n:])
        self.assertEqual(self.events[n:].count('tv_move'), 1)

    def test_no_goodbye_while_tv_moves(self):
        """WATCH off while TV sets the other daily's stage up: no "That's all from the booth for now" (the Hungarian TV
        watch of 5 Dec 2026)."""
        self.app.dailies = {1: dict(held_of(stage_ch()), live=[])}
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        self.app.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        with mock.patch.object(ig_tv, 'tick', lambda ig, now=None: None):
            self.run_for(200)
            self.app.watch.stop()
            n = len(self.events)
            self.run_for(60)
        self.assertNotIn('signoff', self.events[n:])

    def test_tv_new_day_set_up_quietly(self):
        """Midnight: the same daily's new stage set up from the menu (ig_tv 'newday'): no "Switching to the other
        daily" (the TV watch of 5 Dec 2026)."""
        self.app.dailies = {1: dict(held_of(stage_ch()), live=[])}
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        self.app.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        with mock.patch.object(ig_tv, 'tick', lambda ig, now=None: None):
            self.run_for(120)
            self.app.tv['move'] = {'to': 1, 'phase': 'notice', 'at': self.clock.t, 'name': '', 'newday': True}
            n = len(self.events)
            self.run_for(30)
        self.assertEqual(self.events[n:], [])

    def test_tv_replay_over_is_not_a_lost_car(self):
        """In game (1 Dec 2026) 'retired' ("We've lost that car") followed every TV replay: the replay's car gone, the live
        one seen again. Back from the clip, the booth sees the live car afresh."""
        from acr_daily import tvshow
        self.app.dailies = {1: dict(held_of(stage_ch()), live=[])}
        src = live_driver(self.clock)
        self.cars.append(src)
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        self.app.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ending = []
        real_tick = tvshow.director.tick

        def tick(w, b, now):                               # (the clip ends inside director.tick, after the view was taken)
            if ending:
                ending.clear()
                w.replay = None
            real_tick(w, b, now)
        with mock.patch.object(ig_tv, 'tick', lambda ig, now=None: None), \
                mock.patch.object(tvshow.director, 'tick', tick):
            self.run_for(60)
            for _k in range(3):
                clip = tvshow.clip_driver(src, 20000, 30000, 1.0)
                self.assertIsNotNone(clip)
                self.app.watch.replay = clip
                self.run_for(8)
                n = len(self.events)
                ending.append(1)
                self.run_for(12)
                bad = [e for e in self.events[n:] if e in ('retired', 'switch_car', 'stop', 'impact', 'reset')]
                self.assertEqual(bad, [], self.events[n:])

    def test_tv_replay_left_by_nobody_goes_back_live(self):
        """The Spanish TV watch, 5 Dec 2026: the commentary's language changed during a TV replay, the booth's session
        started again, the clip dropped and WATCH left on its car, paused at its end, for 20 minutes."""
        from acr_daily import tvshow
        self.app.dailies = {1: dict(held_of(stage_ch()), live=[])}
        src = live_driver(self.clock)
        self.cars.append(src)
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        self.app.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        with mock.patch.object(ig_tv, 'tick', lambda ig, now=None: None):
            self.run_for(60)
            clip = tvshow.clip_driver(src, 20000, 30000, 1.0)
            tvshow.director.clip = tvshow.Clip(clip, 'moment', 'x', self.clock.t, None, 1.0)
            tvshow.director.clip.cut = True
            self.app.watch.replay = clip
            self.run_for(2)
            cm._booth.reset(None)                          # (the booth swapped to another language's bank)
            self.run_for(5)
            self.assertIsNone(self.app.watch.replay)
            clip2 = tvshow.clip_driver(src, 20000, 30000, 1.0)
            tvshow.director.clip = None                    # (and a TV replay car nobody plays: let go)
            self.app.watch.replay = clip2
            self.run_for(2)
            self.assertIsNone(self.app.watch.replay)

    def test_the_studio_with_nobody_on_the_stage(self):
        self.app.dailies[1] = held_of(stage_ch())
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        pages = iter(['top', 'lines', 'sectors', 'stage'] * 10)
        for _k in range(8):
            self.app.watch._studio_now = (next(pages), self.clock.t)
            self.run_for(15)
        ev = self.events
        self.assertIn(ev[0], ('welcome', 'welcome_tv', 'welcome_tv_named', 'welcome_named'))
        self.assertTrue(any(e.startswith('studio_') for e in ev), ev)
        self.assertFalse(any(e.startswith(('split_', 'finish_', 'name_')) for e in ev), ev)

    def test_a_replay(self):
        ev = dict(held_of(stage_ch('replay:x')), kind='replay', eventId=None)
        r = replay_driver(self.clock)
        self.app.watch.start('event', 1, event=ev)
        self.app.watch.replay, self.app.watch.target = r, r.id
        self.run_for(230)
        self.assertEqual(self.events, [])                    # (not TV: no commentary, the user, 1 Dec 2026)

    def test_a_replay_paused_fast_or_moved_is_quiet(self):
        ev = dict(held_of(stage_ch('replay:x')), kind='replay', eventId=None)
        r = replay_driver(self.clock)
        self.app.watch.start('event', 1, event=ev)
        self.app.watch.replay, self.app.watch.target = r, r.id
        self.run_for(40)
        r.play(False)                                        # (paused: nothing said)
        n = len(self.events)
        self.run_for(30)
        self.assertEqual(len(self.events), n, self.events[n:])
        r.play(True)
        r.speed(+2)                                          # (4x: nothing said)
        self.run_for(10)
        self.assertEqual(len(self.events), n, self.events[n:])
        r.speed(-2)
        r.jump(+3)                                           # (on 30 s: no "a reset!", no "he's stopped")
        self.run_for(20)
        bad = [e for e in self.events[n:] if e.startswith(('reset', 'stop', 'impact', 'big_moment', 'moving_again'))]
        self.assertEqual(bad, [])

    def test_a_long_watch_the_two_chatting_now_and_then(self):
        """Twenty minutes of TV between cars: the two chat now and then (whole scenes, in order), never two chats
        close together; the welcome with their names or without."""
        if not self.bank.scenes:
            self.skipTest('no chats recorded yet')
        self.app.dailies[1] = held_of(stage_ch())
        self.app.watch.start('daily', 1)
        self.app.watch.tv = True
        pages = iter(['top', 'lines', 'sectors', 'stage'] * 100)
        for _k in range(80):
            self.app.watch._studio_now = (next(pages), self.clock.t)
            self.run_for(15)
        self.assertIn(self.events[0], ('welcome', 'welcome_named', 'welcome_tv', 'welcome_tv_named'))
        starts = [(t, x) for t, x in self.lines if x.get('sc') and x.get('n') == 0]
        self.assertGreaterEqual(len(starts), 2, self.events)
        for (t0, _a), (t1, _b) in zip(starts, starts[1:]):
            # (the gap is from when a chat is started; its first line may wait behind the line on, up to its 8 s
            # expiry: 60.7 s heard apart with the 2x bank's longer lines, 2 Dec 2026)
            self.assertGreaterEqual(t1 - t0, cm.BANTER[cm.DEFAULTS['banter']][1] * cm.STUDIO_CHAT_GAP_X - 8.0)
        for t0, x in starts:                             # (each chat said whole, in order, or cut by something else)
            sc = self.bank.scenes[x['sc']]
            self.assertIn(sc['when'], self.booth.when({'ch': stage_ch(), 'car': None}, t0))
            got = [y for _t, y in self.lines if _t >= t0 and y.get('sc') == x['sc']][:len(sc['lines'])]
            # (in order; two lines said at once are one clip of the pack, the second's number not there: 0..6, 8)
            want = [y['n'] for y in sorted(sc['lines'], key=lambda y: y['n'])][:len(got)]
            self.assertEqual([y['n'] for y in got], want)

    def test_copilot_is_quiet(self):
        ev = dict(held_of(stage_ch('cp:9')), kind='copilot', eventId=9)
        self.cars.append(live_driver(self.clock))
        self.app.watch.start('event', 1, event=ev)
        self.run_for(60)
        self.assertEqual(self.events, [])


if __name__ == '__main__':
    unittest.main()
