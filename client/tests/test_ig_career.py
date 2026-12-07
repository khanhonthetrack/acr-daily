"""CAREER > LICENCES in the game (ig_career.py, licences.py; server src/licences.js): the page draws (loading, a licence,
one coming soon), a test picked, DRIVE asked first; the remixer builds a road written as pace notes; the medal times."""
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import ig_career, ingamekit, licences, remix, settings


def test(n, medal=None):
    return {'id': 'lc:rookie-%02d' % n, 'test': 'rookie-%02d' % n, 'licence': 'rookie', 'no': n, 'code': 'R%d' % n,
            'kind': 'licence', 'title': 'Hairpins', 'focus': 'Turning a slow corner', 'objective': 'Three hairpins.',
            'learn': 'A hairpin is won on the way out.', 'notes': '100 R1 80 L1', 'track': 'Wales Hafren South · from paceno',
            'rally': 'Wales' if n == 1 else 'Greece', 'stageName': 'Hafren South', 'car': 'Mini Cooper S 1275', 'weather': 'Clear', 'time': 'midday',
            'weatherLabel': 'Clear', 'timeLabel': 'Midday (12:00)', 'remix': {'level': 'WalesS4HafrenSouth', 'notes': '100 R1 80 L1',
                                                                             'version': '0.4.5', 'name': 'SGN3FBC50FAHafrenSouth'},
            'lengthM': 1500 if n == 1 else None, 'sectionM': 380, 'section': [400, 780] if n == 1 else None,
            'medals': {'gold': 15100, 'silver': 16600, 'bronze': 18900},
            'me': {'bestMs': 80000, 'runs': 2, 'medal': medal} if medal else None, 'drivers': 3}


DATA = {'licences': [{'id': 'rookie', 'name': 'Rookie', 'about': 'Your first licence.', 'open': True, 'earned': False,
                      'passed': 1, 'golds': 0, 'total': 2, 'tests': [test(1, 'bronze'), test(2)]},
                     {'id': 'club', 'name': 'Club', 'about': 'Club rallies.', 'open': False, 'comingSoon': True, 'tests': []}],
        'remixer': '0.4.5'}


class Ig:
    def __init__(self):
        self.m = {}
        self.asked = None
        lc = licences.Licences(NS(api=NS(configured=False)))
        lc.data = DATA
        lc.boards['rookie-01'] = {'entries': [{'rank': 1, 'steamId': '1', 'name': 'Ann', 'totalMs': 80000, 'medal': 'bronze'}],
                                  '_at': 1e18}
        lc.boards['rookie-02'] = {'entries': [], '_at': 1e18}
        lc._at = 1e18
        self.app = NS(s={'steamId': '1'}, licences=lc)

    def mem(self, k):
        return self.m.setdefault(k, {})

    def ask(self, title, lines, go, fn, safe=False):
        self.asked = (title, lines, go, fn)


class Career(unittest.TestCase):
    def setUp(self):
        self.p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_the_page_draws(self):
        import os
        f = os.path.join(settings.DIR, 'wales-1194x220-f.png')
        open(f, 'wb').close()
        for pic in (None, f):                       # (no Pillow: no picture; with it, a file: 7 Dec 2026)
            with mock.patch.object(ig_career, 'picture', return_value=pic):
                self.draws()

    def draws(self):
        ig = Ig()
        node = ig_career.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertEqual(ig.mem('career')['test'], 'rookie-02', 'the first test without a medal picked')
        ig_career.click(ig, 'test', 'rookie-01')
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig_career.click(ig, 'lic', 'club')
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])
        ig.app.licences.data = None
        self.assertEqual(ingamekit.check(ig_career.page(ig)), [])

    def test_drive_is_asked_first(self):
        ig = Ig()
        with mock.patch('acr_daily.ingamedrive.ready', return_value=False):
            ig_career.click(ig, 'drive', 'rookie-01')
        self.assertEqual(ig.asked[0], 'R1')
        with mock.patch.object(ig.app.licences, 'drive') as d:
            ig.asked[3]()
        d.assert_called_once_with('rookie-01')

    def test_where_on_the_stage(self):
        ch = {'section': [400, 780], 'lengthM': 1500}
        self.assertEqual([licences.stretch(ch, p) for p in (0.1, 0.4, 0.9)], ['run-up', 'timed', 'run-out'])
        self.assertIsNone(licences.stretch({'lengthM': 1500}, 0.5))
        self.assertTrue(licences.is_lc('lc:rookie-01'))
        self.assertFalse(licences.is_lc('hc:2026-12-01'))

    def test_the_remixer_builds_a_road_from_notes(self):
        self.assertEqual(remix.build_args({'level': 'WalesS4HafrenSouth', 'notes': '100  R1 80 L1'}),
                         ['build', '--level', 'WalesS4HafrenSouth', '--pacenotes', '100 R1 80 L1'])
        self.assertEqual(remix.build_args({'level': 'GreeceS3Elatia', 'seed': 418302, 'length': 6000}),
                         ['build', '--level', 'GreeceS3Elatia', '--length', '6000', '--seed', '418302'])
        self.assertIn('0.4.5', remix.VERSIONS)

    def test_the_timer_knows_a_licence_stage(self):
        from acr_daily import ttui
        self.assertEqual(ttui.parse_id('lc:rookie-03'), licences.LC_SLOT)
        self.assertIn(licences.LC_SLOT, ttui.ONE_GO)
        self.assertEqual(ttui.listed({1: {}, licences.LC_SLOT: {}}), {1: {}})


if __name__ == '__main__':
    unittest.main()
