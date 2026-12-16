"""A licence test timed start line to finish line (server timing 'stage', remixer acrd.13; 13 Dec 2026): the timer shows
the game's own clock all the way (no RUN-UP · NOT TIMED), the finish the run's clock with its medal; a test timed the
old way (its section only) as before."""
import types
import unittest

from acr_daily import licences as L

MEDALS = {'gold': 20000, 'silver': 22000, 'bronze': 26000}
WHOLE = {'test': 'rookie-01', 'timing': 'stage', 'timedM': 300, 'section': [200, 480], 'lengthM': 900, 'medals': MEDALS,
         'me': {}}
OLD = {k: v for k, v in WHOLE.items() if k != 'timing'}


class _C:
    GOOD, SOFT = 'good', 'soft'


class StageTimed(unittest.TestCase):
    def setUp(self):
        import acr_daily.ttui as ttui
        self._c = ttui._c
        ttui._c = lambda: _C
        self.lc = L.Licences.__new__(L.Licences)

    def tearDown(self):
        import acr_daily.ttui as ttui
        ttui._c = self._c

    def test_where(self):
        self.assertTrue(L.stage_timed(WHOLE))
        self.assertFalse(L.stage_timed(OLD))
        self.assertEqual(L.stretch(WHOLE, 0.05), 'stage', 'timed from the start: never a run-up')
        self.assertEqual(L.stretch(OLD, 0.05), 'run-up')

    def test_live_clock_is_the_games(self):
        j = types.SimpleNamespace(total_ms=12345, progress=0.5)
        ms, line, colour = self.lc.live_view({'ch': WHOLE, 'lc': {}}, j)
        self.assertEqual(ms, 12345)
        self.assertNotIn('NOT TIMED', line)
        self.assertEqual(colour, _C.GOOD, 'under the gold')
        j.total_ms = 25000
        self.assertEqual(self.lc.live_view({'ch': WHOLE, 'lc': {}}, j)[2], _C.SOFT)
        self.assertEqual(self.lc.live_view({'ch': OLD, 'lc': {}}, types.SimpleNamespace(total_ms=5000, progress=0.05))[0], 0,
                         'the old way: the run-up not timed')

    def test_watch_run_leaves_it_to_the_finish(self):
        t = {'ch': WHOLE}
        j = types.SimpleNamespace(state='running', progress=0.9, total_ms=30000, resets=0)
        self.assertEqual(self.lc.watch_run(t, j, {'start'}), [])
        self.assertIsNone(t['lc'].get('out'))

    def test_finish_shows_the_clock_and_medal(self):
        t = {'ch': WHOLE, 'lc': {}, 'judge': types.SimpleNamespace(result={'clockMs': 21000, 'resets': 0})}
        ms, line = self.lc.finished_view(t, None, True)
        self.assertEqual(ms, 21000)
        self.assertIn(L.medal_name('silver'), line)
        self.assertEqual(self.lc.finished_view(t, 'Rank 3', True), (21000, 'Rank 3'))
        self.assertIsNone(self.lc.finished_view({'ch': WHOLE, 'lc': {}, 'judge': types.SimpleNamespace(result=None)}, None, True))

    def test_start_alert_says_start_to_finish(self):
        self.lc.ch = WHOLE
        self.assertIn('start line to the finish line', self.lc.start_alert()[1][1])
        self.lc.ch = OLD
        self.assertIn('run-up', self.lc.start_alert()[1][1])


class FinishAfterARunUp(unittest.TestCase):
    """The run-up before the start line is cut off the route as the clock starts (judge._anchor): the section's end goes
    with it. Not moved, the finish line of a test with a long run-up and a long run-out was never "past the section's
    end": C1-C3 (Hafren North), C7-C9 (Saverne) ended as DNFs, "clock frozen away from the finish", their times never
    sent (16 Dec 2026, the user's three runs on C1: 24.553, 23.639 and 24.279 s)."""

    CAR = 'FIAT 131 Abarth'

    def drive(self, length, section, stop):
        """A clean run along a straight stage at 30 m/s: the start line 10 m before the section, the finish 10 m after
        it, the car stopped at `stop` m."""
        from acr_daily.judge import Judge
        now = [0.0]
        ch = {'id': 'lc:club-01', 'track': 'T', 'car': self.CAR, 'route': [[2.0 * i, 0.0] for i in range(length // 2 + 1)],
              'section': section, 'anchorStart': True, 'menuName': 'T'}
        j = Judge(ch, clock=lambda: now[0])
        x, clock, evs = section[0] - 100.0, 0, []
        line, finish = section[0] - 10.0, section[1] + 10.0
        while now[0] < 120 and j.state not in ('finished', 'dnf', 'invalid'):
            f = types.SimpleNamespace(track='T', car=self.CAR, clock_ms=clock, x=x, z=0.0, speed=108.0 if x < stop else 0.0,
                                      gear=4, airborne=False, t=now[0], ppacket=int(now[0] * 333), gas=1.0, brake=0.0,
                                      steer=0.0, rpm=6000, air_k=290.0)
            evs += j.feed(f)
            now[0] += 0.05
            x = min(x + 1.5, stop)
            if line <= x < finish:
                clock += 50
        return j, evs

    def test_c1_finishes(self):
        j, evs = self.drive(1143, [267.2, 751.2], 923)
        self.assertEqual(j.state, 'finished', j.message)
        self.assertEqual(j.result['clockMs'], j.result['trace'][-1][0])
        self.assertEqual(evs.count('start'), 1)

    def test_every_kind_of_licence_stage_finishes(self):
        # (length, section, stop control) of a test on each level, as built
        for name, a in {'Hafren South': (888, [318.6, 698.6], 840), 'Elatia': (562, [68.1, 420.1], 521),
                        'Munster': (1446, [421.2, 1183.2], 1400), 'Vargasen': (828, [61.3, 669.3], 785),
                        'Saverne': (1116, [283.6, 803.6], 956), 'Fredriksberg': (1766, [121.4, 583.4], 741),
                        'Bollene': (613, [56.6, 452.6], 573)}.items():
            with self.subTest(name):
                self.assertEqual(self.drive(*a)[0].state, 'finished')

    def test_stopping_before_the_finish_is_no_finish(self):
        from acr_daily.judge import Judge
        j = Judge({'id': 'x', 'track': 'T', 'car': self.CAR, 'route': [[2.0 * i, 0.0] for i in range(570)],
                   'section': [267.2, 751.2], 'anchorStart': True})
        j._anchor(types.SimpleNamespace(x=257.0, z=0.0))
        self.assertAlmostEqual(j.section_end, 751.2 - 256.0, delta=2.1)
        j._anchor(types.SimpleNamespace(x=257.0, z=0.0))      # (a restart: once only)
        self.assertAlmostEqual(j.section_end, 751.2 - 256.0, delta=2.1)

if __name__ == '__main__':
    unittest.main()
