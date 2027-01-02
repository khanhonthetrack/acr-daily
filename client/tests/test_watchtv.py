"""WATCH DAILY's own runs only, the pre-start drive not timed, TV moving between the dailies, the studio's analysis
(the user, 29 Nov 2026)."""
import os
import tempfile
import time
import unittest
from types import SimpleNamespace

from acr_daily import ig_tv, watchstudio
from acr_daily.route import Route
from acr_daily.watch import Watch, before_start


def drv(sid, run=5, standing=False, pre=False, born=None):
    return SimpleNamespace(sid=sid, name='N' + sid, car='', run=run, standing=standing, pre=pre,
                           born=time.monotonic() - 100 if born is None else born)


class EventFinish(unittest.TestCase):
    """An event's cars to their finish (the user, 2 Jan 2027: "i dont see cars crossing the finish line")."""

    def watch(self, live, session=None, lr=None):
        w = Watch(SimpleNamespace(lr_data=lr or {}))
        w.kind, w.slot, w.on = 'event', 5, True
        w.event = {'eventId': 1426, 'kind': 'live', 'live': live, 'live_at': time.monotonic(), 'board': None,
                   'session': session}
        return w

    def test_shown_to_the_line_and_past_it(self):
        a, w = drv('a'), self.watch([{'steamId': 'a', 'state': 'live'}])
        self.assertTrue(w.in_event(a))
        w.held()['live'] = []                        # (over the line: off the website's list, 5 s before it is on screen)
        self.assertTrue(w.in_event(a), 'the same run, to its finish')
        self.assertFalse(w.in_event(drv('a', run=9)), 'another run of theirs')
        w.slot = 6
        self.assertFalse(w.in_event(a), 'another stage watched')

    def test_on_to_the_next_stage_of_a_session(self):
        key = ('wrs', 1)
        on = lambda no: {key: {'queues': [[{'steamId': 'a', 'state': 'driving' if no == k else 'done'}] for k in range(1, 7)]}}
        a, w = drv('a'), self.watch([{'steamId': 'a', 'state': 'live'}], key, on(5))
        self.assertTrue(w.in_event(a))
        w.held()['live'], w.app.lr_data = [], on(6)
        self.assertTrue(w.in_event(a), 'their finish of SS5 still to be shown')
        self.assertFalse(w.in_event(drv('a', run=9)), 'driving SS6')

    def test_never_on_the_list(self):
        w = self.watch([{'steamId': 'b', 'state': 'live'}])
        self.assertFalse(w.in_event(drv('a')))

    def test_the_official_time_with_its_penalties(self):
        w = self.watch([])
        w.held()['board'] = {'entries': [{'steamId': 'a', 'totalMs': 305000}, {'steamId': 'b', 'totalMs': 300000}]}
        off, others = w.official(drv('a'), 295000)
        self.assertEqual((off['totalMs'], others), (305000, [300000]))
        self.assertIsNone(w.official(drv('a'), 320000)[0], 'faster than what was driven: not this run')
        self.assertIsNone(w.official(drv('c'), 295000)[0], 'not in yet')


class DailyOnly(unittest.TestCase):
    def watch(self, live, board):
        app = SimpleNamespace(dailies={1: {'live': live, 'live_at': time.monotonic(), 'board': {'entries': board}}})
        w = Watch(app)
        w.start('daily', 1)
        return w

    def test_on_the_live_list(self):
        w = self.watch([{'steamId': 'a', 'state': 'live'}], [])
        self.assertTrue(w.in_event(drv('a')))

    def test_timed_driving_again_is_practice(self):
        w = self.watch([], [{'steamId': 'a', 'totalMs': 100000}])
        self.assertFalse(w.in_event(drv('a')))
        self.assertFalse(w.in_event(drv('a', born=time.monotonic())), 'no grace for a driver with a time')
        self.assertFalse(w.in_event(drv('a', run=-3, standing=True)), 'standing at the start again')

    def test_not_timed_just_started_gets_grace(self):
        w = self.watch([], [])
        self.assertTrue(w.in_event(drv('b', born=time.monotonic())))
        self.assertFalse(w.in_event(drv('b')), 'never named by the list: not the daily\'s')
        self.assertTrue(w.in_event(drv('b', run=-3, standing=True)), 'waiting at the start, no time yet')

    def test_finish_shown_while_the_list_keeps_it(self):
        w = self.watch([{'steamId': 'a', 'state': 'finished'}], [{'steamId': 'a', 'totalMs': 1}])
        self.assertTrue(w.in_event(drv('a', standing=True)))

    def test_their_finish_is_shown_rolling_past_the_line(self):
        """30 Nov 2026 live: the list says finished (their app told it) while their car still rolls on, or hasn't even
        reached the line on screen (TV 5 s behind): it vanished and TV cut away from the finish. The same run stays;
        a new run of theirs (practice) doesn't."""
        a = drv('a')
        w = self.watch([{'steamId': 'a', 'state': 'live'}], [])
        self.assertTrue(w.in_event(a))
        w.held()['live'] = [{'steamId': 'a', 'state': 'finished'}]
        w.held()['board'] = {'entries': [{'steamId': 'a', 'totalMs': 400000}]}
        self.assertTrue(w.in_event(a), 'the same run, rolling past the line')
        self.assertFalse(w.in_event(drv('a', run=9)), 'another run of theirs: practice')

    def test_picked_driver_always_shown(self):
        app = SimpleNamespace(dailies={1: {'live': [], 'live_at': time.monotonic(),
                                           'board': {'entries': [{'steamId': 'a', 'totalMs': 1}]}}},
                              ghostcars=SimpleNamespace(live=SimpleNamespace(others=lambda: [drv('a'), drv('c')])))
        w = Watch(app)
        w.start('daily', 1, prefer='a')
        w.where = lambda d, now=None: None
        self.assertEqual([d.sid for d in w.drivers()], ['a'])


class PreStart(unittest.TestCase):
    def test_before_start(self):
        self.assertTrue(before_start(drv('a', run=-7, standing=True)))
        self.assertTrue(before_start(drv('a', run=-7, pre=True)))
        self.assertFalse(before_start(drv('a', run=12, standing=True)), 'standing after the finish')

    def test_drive_out_of_the_park_not_timed(self):
        w = Watch(SimpleNamespace(dailies={}))
        d = drv('a', run=-7, pre=True)
        d.pose = lambda now: (0, 0, 0, 0, 0, 0)
        self.assertEqual(w.where(d)['gap'], None)
        self.assertEqual(w.where(d)['ms'], 0)


class Tv(unittest.TestCase):
    def app(self, live1, live2):
        a = SimpleNamespace(dailies={1: {'live': live1}, 2: {'live': live2}})
        a.watch = SimpleNamespace(on=True, kind='daily', slot=1, rows=lambda now: [])
        a._pulse = lambda: SimpleNamespace(in_menus=lambda: False)
        return a

    def test_pick_the_busy_daily(self):
        a = self.app([], [{'state': 'live'}])
        self.assertEqual(ig_tv.pick(a), 2)
        self.assertEqual(ig_tv.pick(self.app([], [])), 1)
        self.assertIsNone(ig_tv.pick(self.app([], []), but=1))

    def test_moves_after_empty(self):
        a = self.app([], [{'state': 'live', 'name': 'Ann'}])
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ig = SimpleNamespace(app=a, cmd={'n': 0, 'do': None}, mem=lambda k: {})
        ig_tv.ig_daily_refresh = None
        import acr_daily.ig_daily as igd
        old, igd.refresh_live = igd.refresh_live, lambda ig, kind: None
        started = []
        old_w, ig_tv._watch = ig_tv._watch, lambda ig, slot, now=None: started.append(slot)
        try:
            t0 = 1000.0
            ig_tv.tick(ig, t0)
            self.assertIsNone(a.tv['move'])
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 1)
            self.assertEqual(a.tv['move']['to'], 2)
            self.assertEqual(ig_tv.notice(a)['name'], 'Ann')
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 2)
            self.assertEqual(ig.cmd['do'], 'menu', 'the game back to its menu')
            a._pulse = lambda: SimpleNamespace(in_menus=lambda: True)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 5)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 5 + ig_tv.DELAY_S + 1)
            self.assertEqual(started, [2])
            self.assertEqual(a.tv['slot'], 2)
        finally:
            igd.refresh_live, ig_tv._watch = old, old_w

    def _ticking(self, a):
        import acr_daily.ig_daily as igd
        ig = SimpleNamespace(app=a, cmd={'n': 0, 'do': None}, mem=lambda k: {})
        started = []
        olds = igd.refresh_live, ig_tv._watch
        igd.refresh_live = lambda ig, kind: None
        ig_tv._watch = lambda ig, slot, now=None: started.append(slot)
        self.addCleanup(lambda: (setattr(igd, 'refresh_live', olds[0]), setattr(ig_tv, '_watch', olds[1])))
        return ig, started

    def test_drivers_on_the_start_line_keep_tv_here(self):
        """30 Nov 2026: two drivers waiting on daily 1's start line counted as nobody; TV left for daily 2 as they went."""
        a = self.app([], [{'state': 'live', 'name': 'Ann'}])
        a.watch.rows = lambda now: [{'driver': drv('x', run=-4, standing=True)}]
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ig, _started = self._ticking(a)
        ig_tv.tick(ig, 1000.0)
        ig_tv.tick(ig, 1000.0 + ig_tv.EMPTY_S + 1)
        self.assertIsNone(a.tv['move'])
        a.watch.rows = lambda now: [{'driver': drv('x', run=12, standing=True)}]   # (standing after their finish)
        ig_tv.tick(ig, 1100.0)
        ig_tv.tick(ig, 1100.0 + ig_tv.EMPTY_S + 1)
        self.assertEqual(a.tv['move']['to'], 2)

    def test_move_called_off_when_someone_starts_here(self):
        a = self.app([], [{'state': 'live', 'name': 'Ann'}])
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ig, _started = self._ticking(a)
        ig_tv.tick(ig, 1000.0)
        ig_tv.tick(ig, 1000.0 + ig_tv.EMPTY_S + 1)
        self.assertEqual(a.tv['move']['to'], 2)
        a.dailies[1]['live'] = [{'state': 'live', 'name': 'Bob'}]
        ig_tv.tick(ig, 1000.0 + ig_tv.EMPTY_S + 3)
        self.assertIsNone(a.tv['move'])
        self.assertEqual(ig.cmd['do'], None, 'the stage not left')

    def test_move_goes_where_they_drive_now(self):
        """Back in the menu, the move's daily empty meanwhile and drivers on the one left: back to that one."""
        a = self.app([], [{'state': 'live', 'name': 'Ann'}])
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': {'to': 2, 'at': 0.0, 'phase': 'menu'}}
        ig, started = self._ticking(a)
        a.dailies[2]['live'], a.dailies[1]['live'] = [], [{'state': 'live'}]
        ig_tv.tick(ig, 100.0)
        self.assertEqual(started, [1])
        self.assertEqual(a.tv['slot'], 1)

    def test_refused_setup_asked_again(self):
        """The game refuses a set-up made too soon after its menu came back: TV asks again, not off."""
        a = self.app([], [])
        a.watch.on = False
        a._pulse = lambda: SimpleNamespace(in_menus=lambda: True)
        a.tv = {'on': True, 'slot': 2, 'empty_at': None, 'move': None,
                'setup': {'slot': 2, 'at': 100.0, 'tries': 1, 'last': 100.0}}
        ig = SimpleNamespace(app=a)
        import acr_daily.ig_daily as igd
        import acr_daily.ig_watch as igw
        started = []
        old, igd.refresh_live = igd.refresh_live, lambda ig, kind: None
        old_s, igw.start = igw.start, lambda ig, kind, slot, tv=False: started.append(slot)
        try:
            ig_tv.tick(ig, 105.0)
            self.assertEqual(started, [], 'not before RETRY_S')
            self.assertTrue(a.tv['on'])
            ig_tv.tick(ig, 100.0 + ig_tv.RETRY_S + 1)
            self.assertEqual(started, [2])
            self.assertEqual(a.tv['setup']['tries'], 2)
            a.tv['setup']['tries'] = ig_tv.SETUP_TRIES
            ig_tv.tick(ig, 100.0 + 3 * ig_tv.RETRY_S)
            self.assertFalse(a.tv['on'], 'given up after SETUP_TRIES')
        finally:
            igd.refresh_live, igw.start = old, old_s

    def test_left_by_hand_ends_tv(self):
        a = self.app([], [])
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        a.watch.on = False
        import acr_daily.ig_daily as igd
        old, igd.refresh_live = igd.refresh_live, lambda ig, kind: None
        try:
            ig_tv.tick(SimpleNamespace(app=a), 5.0)
        finally:
            igd.refresh_live = old
        self.assertFalse(a.tv['on'])


class Studio(unittest.TestCase):
    def setUp(self):
        self.route = Route([[x * 10.0, 0.0] for x in range(201)])       # 2 km straight

    def run_(self, rid, total, slow_at=None):
        """A run along the road at 20 m/s, 3 s lost between 1000 m and 1200 m when slow_at."""
        tr, t = [], 0
        for m in range(0, 2001, 5):
            tr.append([t, float(m), 0.5, 72.0, 0])
            t += 250 if not (slow_at and 1000 <= m < 1200) else 325
        return ({'runId': rid, 'name': 'D%d' % rid, 'totalMs': t}, tr)

    def test_key_section_is_where_time_is_lost(self):
        runs = [self.run_(1, 0), self.run_(2, 0, slow_at=True)]
        secs = watchstudio.key_sections(runs, self.route, n=1)
        self.assertEqual(len(secs), 1)
        self.assertTrue(900 <= secs[0]['km0'] * 1000 <= 1200, secs[0])
        self.assertGreater(secs[0]['spread'], 1500)

    def test_tracks_played_back(self):
        runs = [self.run_(1, 0), self.run_(2, 0, slow_at=True)]
        sec = watchstudio.key_sections(runs, self.route, n=1)[0]
        with tempfile.TemporaryDirectory() as d:
            got = watchstudio.section_draw(self.route, runs, sec, 500, 220, d, faded=True)
        if got is None:
            self.skipTest('no PIL')
        self.assertEqual(got['dur'], max(sec['times']))
        a, b = (watchstudio.track_at(t, 4000) for t in got['tracks'])
        self.assertGreater(a[2], b[2] + 10, 'the slow one behind at the same clock')
        self.assertEqual(watchstudio.track_at(got['tracks'][0], 1e9), tuple(got['tracks'][0][-1][1:]), 'held at its end')

    def test_live_driver_against_the_leader(self):
        leader = self.run_(1, 0)
        slow = self.run_(2, 0, slow_at=True)[1]
        d = SimpleNamespace(trace=SimpleNamespace(s=[(s[0], s[1], 0.0, s[2]) for s in slow]))
        live = watchstudio.live_trace(d)
        self.assertAlmostEqual(live[100][3], 72.0, delta=3, msg='the speed from the samples')
        sec = watchstudio.key_sections([leader, (leader[0], slow)], self.route, n=1)[0]
        vs = watchstudio.section_vs_leader(self.route, leader[1], live, sec)
        self.assertGreater(vs['gap'], 1500)
        self.assertLess(vs['vmin'][1], vs['vmin'][0] + 1)
        self.assertIsNone(watchstudio.section_vs_leader(self.route, leader[1], live[:50], sec), 'not through it yet')

    def test_tricky_window_animates_in_place(self):
        """The tricky stretch's window: the same tree at every moment but for what the mod sets in place (spacers'
        sizes, panels' alpha, words), so its opening and its slow motion never make the page again."""
        import json
        from acr_daily import ig_watch
        runs = [self.run_(1, 0), self.run_(2, 0, slow_at=True)]
        sec = watchstudio.key_sections(runs, self.route, n=1)[0]
        vs = {'times': list(sec['times']), 'gap': sec['times'][1] - sec['times'][0], 'vmin': [72.0, 60.0]}
        with tempfile.TemporaryDirectory() as d:
            pic = watchstudio.section_draw(self.route, runs, dict(sec, times=vs['times']), ig_watch.POP_W - 24,
                                           ig_watch.POP_H, d, faded=True)
        if pic is None:
            self.skipTest('no PIL')
        v = {'vs': vs, 'sec': sec, 'pic': pic, 'name': 'D2'}
        an = {'runs': runs}
        fol = SimpleNamespace(name='D2')
        LIVE = {'sp': ('w', 'h'), 'size': ('w', 'h'), 'box': ('a', 'bg'), 'txt': ('s', 'fg'), 'img': ('src',)}

        def shape(n):
            if isinstance(n, dict):
                skip = LIVE.get(n.get('t'), ())
                return {k: shape(x) for k, x in n.items() if k not in skip}
            if isinstance(n, list):
                return [shape(x) for x in n]
            return n
        trees = [ig_watch._tricky_window(v, an, age, fol, {}) for age in (0.0, 0.2, 0.5, 3.0, 30.0)]
        shapes = {json.dumps(shape(t), sort_keys=True) for t in trees}
        self.assertEqual(len(shapes), 1, 'only set-in-place values change')
        self.assertGreater(trees[0]['c'][1]['w'], 0, 'slid in from the side')
        self.assertEqual(trees[-1]['c'][1]['w'], 0)
        self.assertLess(ig_watch._pop_len(v), ig_watch.POP_MAX_S + 0.01)

    def test_sectors_and_picture(self):
        runs = [self.run_(1, 0), self.run_(2, 0, slow_at=True)]
        marks = [(100, 1.0), (200, 2.0)]
        rows, best = watchstudio.sectors(runs, self.route, marks)
        self.assertEqual(best, [0, 0])
        self.assertAlmostEqual(rows[1]['sectors'][1] - rows[0]['sectors'][1], 3000, delta=200)
        sec = watchstudio.key_sections(runs, self.route, n=1)[0]
        with tempfile.TemporaryDirectory() as d:
            p = watchstudio.section_png(self.route, runs, sec, 500, 220, d)
            if p is not None:
                self.assertTrue(os.path.exists(p))


if __name__ == '__main__':
    unittest.main()
