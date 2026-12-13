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


if __name__ == '__main__':
    unittest.main()
