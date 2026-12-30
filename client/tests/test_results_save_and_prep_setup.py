"""The "saving your time" bar from the results screen, not the finish line; and SETUP on DRIVE's screen (the user,
29 Nov 2026)."""
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import ig_prep, ingamedrive, saveslot, setupprogress, setups
from acr_daily.app import App
from acr_daily.ingamekit import check


class ResultsScreen(unittest.TestCase):
    def app(self, stop, written=None, read=False):
        for x in (mock.patch.object(setupprogress, 'usual', return_value=3.0), mock.patch.object(setupprogress, 'took')):
            self.took = x.start()
            self.addCleanup(x.stop)
        a = App.__new__(App)
        a.league_run = None
        a.awaiting = [{'until': time.time() + 1000, 'live': {'at': time.time() - 20}, 'ingameChanged': []}]
        a._results_seen = None
        seen = None if written is None else (int(written * 1e9), 1000, 7)
        a._official_watch = SimpleNamespace(seen=seen, done=seen if read else None)
        p = mock.patch.object(ingamedrive, 'read_stop_save', return_value=stop)
        p.start()
        self.addCleanup(p.stop)
        return a

    def test_nothing_over_the_roll_out(self):
        a = self.app({'v': 2, 'ready': True})
        self.assertIsNone(a._saving(), 'the results screen not up yet: no bar')
        a = self.app({'v': 2, 'ready': True, 'results': time.time() - 600})
        self.assertIsNone(a._saving(), 'a results screen from before this finish: not this one')

    def test_shows_what_has_really_happened(self):
        """3 s for the game's save as a rule, 10 s it is left alone, 2 s to the next look: 15 s in all."""
        now = time.time()
        a = self.app({'v': 2, 'ready': True, 'results': now - 1.5})
        self.assertAlmostEqual(a._saving(), 1.5 / 15, delta=0.02)
        self.assertAlmostEqual(a._save_left, 13.5, delta=0.3)
        a = self.app({'v': 2, 'ready': True, 'results': now - 20}, now - 300)
        self.assertLess(a._saving(), 0.2, 'nothing written yet: it goes no further, however long')
        self.assertIsNone(a._save_left, 'and no seconds that stand still')
        top = a._saving()
        a._official_watch.seen = (int((time.time() - 1) * 1e9), 1000, 7)
        with mock.patch.object(setupprogress, 'usual', return_value=19.0):     # (learnt meanwhile: this wait keeps its own)
            self.assertAlmostEqual(a._saving(), 4 / 15, delta=0.02)
        self.assertGreater(a._saving(), top)
        self.took.assert_not_called()                                         # (19 s: the driver, not the game)
        a = self.app({'v': 2, 'ready': True, 'results': now - 6}, now - 5)
        self.assertAlmostEqual(a._saving(), 8 / 15, delta=0.02)
        self.assertAlmostEqual(self.took.call_args.args[1], 1.0, delta=0.1)
        a._official_watch.seen = (int(time.time() * 1e9), 1000, 7)
        self.assertAlmostEqual(a._saving(), 8 / 15, delta=0.02, msg='written again: the wait begins again, the bar never goes back')
        self.assertGreater(a._save_left, 11)
        a = self.app({'v': 2, 'ready': True, 'results': now - 19}, now - saveslot.SETTLE_S - 6)
        self.assertTrue(0.9 < a._saving() < 1, 'full only once it is in')

    def test_no_bar_when_nothing_is_coming(self):
        now = time.time()
        self.assertEqual(self.app({'v': 2, 'ready': True, 'results': now - 15}, now - 14, read=True)._saving(), 'wait')
        a = self.app({'v': 2, 'ready': True, 'results': now - 60})
        a.awaiting[0]['live']['at'] = now - 80
        self.assertEqual(a._saving(), 'wait')

    def test_an_older_mod_from_the_line(self):
        a = self.app({'v': 1, 'ready': True})
        self.assertLess(a._saving(), 0.2)


class PrepSetup(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        self.picks = os.path.join(d, 'picks.json')
        for name, val in (('PICKS', self.picks), ('DIR', os.path.join(d, 'files'))):
            p = mock.patch.object(setups, name, val)
            p.start()
            self.addCleanup(p.stop)
        api = SimpleNamespace(configured=True, setups=lambda **k: [
            {'code': 'abcd2345ef', 'title': 'Fast and loose', 'author': {'name': 'Ann'}, 'votes': 3}],
            setup=lambda code: {'data': {'by': {'x': 1}}})
        self.ig = SimpleNamespace(app=SimpleNamespace(api=api), prep={'kind': 'daily', 'key': 1})
        self.car = {'id': 'HyundaiI20NRally2', 'name': 'Hyundai i20 N Rally2'}

    def test_own_then_a_community_one_picked(self):
        stage = 'WalesS4HafrenSouthFullForward'
        ig_prep.setup_options(self.ig, self.car, stage)
        for _ in range(50):                       # (the community's list comes in a thread)
            if self.ig.prep.get('setups') is not None:
                break
            time.sleep(0.02)
        nodes = ig_prep.setup_section(self.ig, self.car, stage)
        self.assertEqual(check({'t': 'col', 'c': nodes}), [])
        self.assertIn("'prep.setup:pub:abcd2345ef'", str(nodes))
        ig_prep.setup_click(self.ig, self.car, stage, 'pub:abcd2345ef')
        for _ in range(50):
            if setups.picked(self.car['id'], stage, path=self.picks):
                break
            time.sleep(0.02)
        self.assertEqual(setups.picked(self.car['id'], stage, path=self.picks)['code'], 'abcd2345ef')
        ig_prep.setup_click(self.ig, self.car, stage, 'own')
        self.assertIsNone(setups.picked(self.car['id'], stage, path=self.picks))


if __name__ == '__main__':
    unittest.main()
