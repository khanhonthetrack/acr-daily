"""COMMUNITY > ACR REMIXER in the game (ig_remixer.py) and REMIX's banner on the dailies (the user, 3 Dec 2026)."""
import os
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import ig_community, ig_remixer, ingamekit, settings

ROUTE = [[i * 10.0, (i % 7) * 4.0] for i in range(60)]
DATA = {'top': [{'stage': 'remix:WalesHafrenSouth:923070:3900', 'track': 'Wales Hafren South remix', 'rally': 'Wales',
                 'level': 'WalesHafrenSouth', 'seed': 923070, 'length': 3900, 'name': 'Hafren South', 'n': 4,
                 'avg': 8.2, 'route': ROUTE, 'drove': True, 'on': 'hc:2026-12-02'}],
        'fresh': [{'stage': 'remix:GreeceLoutraki:111111:5000', 'track': 'Greece Loutraki remix', 'rally': 'Greece',
                   'level': 'GreeceLoutraki', 'seed': 111111, 'length': 5000, 'name': 'Loutraki', 'drivers': 1,
                   'date': '2026-12-02', 'route': None, 'on': 'hc:2026-12-02', 'drove': True}],
        'games': [{'stage': 'SS1', 'track': 'Monte Carlo Turini', 'n': 2, 'avg': 7.5}], 'mine': {}}


class Ig:
    def __init__(self, token='t'):
        self.m = {}
        self.app = NS(s={'token': token}, api=NS(remixer=lambda: DATA, stage_vote=mock.Mock(return_value={'avg': 8.0, 'n': 5}),
                                                stage_rescore=mock.Mock(return_value={})),
                      open_page=mock.Mock(), root=NS(clipboard_clear=mock.Mock(), clipboard_append=mock.Mock()))

    def mem(self, k):
        return self.m.setdefault(k, {})


class Remixer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p = mock.patch.object(settings, 'DIR', self.tmp)
        self.p.start()
        self.addCleanup(self.p.stop)

    def page(self, ig, sub):
        m = ig.mem('remixer')
        m['data'], m['mine'], m['sub'], m['at'] = DATA, dict(DATA['mine']), sub, 1e18
        return ig_remixer.part(ig)

    def test_every_tab_draws(self):
        ig = Ig()
        for sub in ig_remixer.SUBS:
            self.assertEqual(ingamekit.check(self.page(ig, sub)), [], sub)
        m = ig.mem('remixer')
        m['data'] = None
        self.assertEqual(ingamekit.check(ig_remixer.part(ig)), [])          # (still loading)

    def test_a_map_from_the_route(self):
        p = ig_remixer.route_png(ROUTE, 300, 150)
        self.assertTrue(p and os.path.isfile(p))
        self.assertIsNone(ig_remixer.route_png(None, 300, 150))

    def test_drive_copy_and_score(self):
        ig = Ig()
        self.page(ig, 'top')
        st = DATA['top'][0]['stage']
        ig_remixer.click(ig, 'rmxdrive', st)
        ig.app.open_page.assert_called_once_with('/rallies/new?remix=WalesHafrenSouth:923070:3900')
        ig_remixer.click(ig, 'rmxcopy', st)
        ig.app.root.clipboard_append.assert_called_once_with('remix:WalesHafrenSouth:923070:3900')
        with mock.patch('threading.Thread') as th:
            ig_remixer.click(ig, 'rmxvote', '%s|9' % st)
            th.call_args.kwargs['target']()
        ig.app.api.stage_vote.assert_called_once_with('hc:2026-12-02', 9)     # (a REMIX day I drove: first score)
        self.assertEqual(ig.mem('remixer')['mine'][st], 9)
        with mock.patch('threading.Thread') as th:
            ig_remixer.click(ig, 'rmxvote', '%s|7' % st)
            th.call_args.kwargs['target']()
        ig.app.api.stage_rescore.assert_called_once_with(st, 7)              # (then changed)

    def test_a_tab_of_community(self):
        ig = NS(app=NS(), m={})
        ig.mem = lambda k: ig.m.setdefault(k, {})
        ig_community.click(ig, 'cat', 'remixer')
        self.assertTrue(ig.mem('community')['rmx_on'])
        ig_community.click(ig, 'cat', 'setups')
        self.assertFalse(ig.mem('community')['rmx_on'])


class RemixBanner(unittest.TestCase):
    def test_the_remix_photo_is_there(self):
        from acr_daily import photos
        self.assertTrue(photos.has('remix'))
        self.assertIsNotNone(photos._photo('remix'))


if __name__ == '__main__':
    unittest.main()
