"""The "sending your time" bar from the results screen, not the finish line; and SETUP on DRIVE's screen (the user,
29 Nov 2026)."""
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import ig_prep, ingamedrive, setups
from acr_daily.app import App, RESULTS_SAVE_S
from acr_daily.ingamekit import check


class ResultsScreen(unittest.TestCase):
    def app(self, stop):
        a = App.__new__(App)
        a.league_run = None
        a.awaiting = [{'until': time.time() + 1000, 'live': {'at': time.time() - 20}, 'ingameChanged': []}]
        a._results_seen = None
        p = mock.patch.object(ingamedrive, 'read_stop_save', return_value=stop)
        p.start()
        self.addCleanup(p.stop)
        return a

    def test_nothing_over_the_roll_out(self):
        a = self.app({'v': 2, 'ready': True})
        self.assertIsNone(a._saving(), 'the results screen not up yet: no bar')
        a = self.app({'v': 2, 'ready': True, 'results': time.time() - 600})
        self.assertIsNone(a._saving(), 'a results screen from before this finish: not this one')

    def test_fills_from_the_results_screen(self):
        a = self.app({'v': 2, 'ready': True, 'results': time.time() - RESULTS_SAVE_S / 2})
        s = a._saving()
        self.assertTrue(0.3 < s < 0.7, s)
        self.assertTrue(a._sending_now)

    def test_an_older_mod_from_the_line(self):
        a = self.app({'v': 1, 'ready': True})
        self.assertEqual(a._saving(), 1.0, 'from the line, as before (20 s ago: full)')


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
