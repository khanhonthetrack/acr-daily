"""ONLINE RALLIES' sort and filters, and the ‹ name › pick lists of SETUPS and LIVERIES (the testers / the user,
29 Nov 2026)."""
import unittest

from acr_daily import ig_comp
from acr_daily.ingamekit import check, pick_list

EVS = [
    {'id': 1, 'kind': 'event', 'public': True, 'closes': 900, 'drivers': 3, 'stages': [{}] * 4, 'carClass': 'Rally2',
     'rally': 'Wales'},
    {'id': 2, 'kind': 'event', 'public': False, 'closes': 300, 'drivers': 9, 'stages': [{}] * 1, 'car': 'Lancia 037',
     'rally': 'Monte Carlo'},
    {'id': 3, 'kind': 'league', 'closes': 600, 'drivers': 1, 'stages': [{}] * 8, 'carClass': 'Rally2', 'rally': 'Wales'},
    {'id': 4, 'kind': 'event', 'public': True, 'status': 'upcoming', 'closes': 100, 'drivers': 0, 'stages': [{}] * 2,
     'carClass': 'Rally4', 'rally': 'Sweden'},
]


def ids(m):
    return [e['id'] for e in ig_comp.sift(EVS, m, 0)]


class Sift(unittest.TestCase):
    def test_sorts(self):
        self.assertEqual(ids({}), [1, 2, 3, 4], 'as listed')
        self.assertEqual(ids({'rsort': 'ends'}), [2, 3, 1, 4], 'least time left first, the ones still to open last')
        self.assertEqual(ids({'rsort': 'drivers'}), [2, 1, 3, 4])
        self.assertEqual(ids({'rsort': 'short'}), [2, 4, 1, 3])
        self.assertEqual(ids({'rsort': 'long'}), [3, 1, 4, 2])

    def test_filters(self):
        self.assertEqual(ids({'racc': 'private'}), [2])
        self.assertEqual(ids({'racc': 'public'}), [1, 3, 4], 'a championship round counts as public')
        self.assertEqual(ids({'rcar': 'Rally2'}), [1, 3])
        self.assertEqual(ids({'rplace': 'Wales', 'rsort': 'long'}), [3, 1])
        self.assertEqual(ids({'rcar': 'Rally2', 'racc': 'private'}), [])

    def test_an_event_in_several_places_under_each(self):
        evs = EVS + [{'id': 6, 'kind': 'event', 'public': True, 'carClass': 'Rally2', 'rally': 'Wales',
                      'stages': [{'rally': 'Wales'}, {'rally': 'Sweden'}]}]
        self.assertEqual([e['id'] for e in ig_comp.sift(evs, {'rplace': 'Sweden'}, 0)], [4, 6])
        self.assertEqual(ig_comp.places_of({'rally': 'Monte Carlo · Alsace'}), ['Monte Carlo', 'Alsace'])

    def test_a_multi_class_event_under_each_class(self):
        evs = EVS + [{'id': 5, 'kind': 'event', 'public': True, 'stages': [{}], 'carClass': 'H3 or Rally4', 'rally': 'Wales'}]
        self.assertEqual([e['id'] for e in ig_comp.sift(evs, {'rcar': 'Rally4'}, 0)], [4, 5])
        self.assertEqual(ig_comp.rally_tools({}, evs)[1], ['H3', 'Lancia 037', 'Rally2', 'Rally4'])

    def test_tools_draw(self):
        for m in ({}, {'ropen': 'rcar'}, {'ropen': 'rplace', 'rplace': 'Wales'}, {'ropen': 'rsort', 'rsort': 'ends'}, {'ropen': 'racc', 'racc': 'mine'}):
            node, cars, places = ig_comp.rally_tools(dict(m), EVS)
            self.assertEqual(check(node), [], m)
        self.assertEqual(cars, ['Lancia 037', 'Rally2', 'Rally4'])
        self.assertEqual(places, ['Monte Carlo', 'Sweden', 'Wales'])

    def test_mine_are_the_ones_i_am_in_and_not_done_with(self):
        evs = EVS + [{'id': 7, 'kind': 'event', 'entry': {'status': 'running'}}, {'id': 8, 'kind': 'event', 'entry': {'status': 'registered'}},
                     {'id': 9, 'kind': 'event', 'entry': {'status': 'finished'}}, {'id': 10, 'kind': 'event', 'entry': {'status': 'dnf'}},
                     {'id': 11, 'kind': 'event', 'entry': {'status': 'dnf', 'superrallyOffer': True}}]
        self.assertEqual([e['id'] for e in ig_comp.sift(evs, {'racc': 'mine'}, 0)], [7, 8, 11])
        evs += [{'id': 12, 'kind': 'league', 'leagueId': 'club1'}, {'id': 13, 'kind': 'league', 'leagueId': 'other'},
                {'id': 14, 'kind': 'league', 'leagueId': 'club1', 'entry': {'status': 'finished'}}]
        self.assertEqual([e['id'] for e in ig_comp.sift(evs, {'racc': 'mine', 'mychamps': ['club1']}, 0)], [7, 8, 11, 12])

    def test_kept_between_starts_and_what_is_left_out_is_said(self):
        from unittest import mock
        from acr_daily import settings
        kept = {}
        with mock.patch.object(settings, 'load', lambda: dict(kept)), mock.patch.object(settings, 'save', kept.update):
            ig_comp.keep_list({'rsort': 'ends', 'racc': 'mine', 'rcar': None, 'ropen': 'rsort'})
            self.assertEqual(kept, {'rallyList': {'rsort': 'ends', 'racc': 'mine'}})
            m = {}
            ig_comp.kept_list(m)
            self.assertEqual((m['rsort'], m['racc']), ('ends', 'mine'))
        self.assertIn('1 of 4 rallies', str(ig_comp.rally_tools({'rcar': 'Rally4'}, EVS)[0]))
        self.assertNotIn('of 4 rallies', str(ig_comp.rally_tools({'rsort': 'ends'}, EVS)[0]), 'sorted, none left out')

    def test_pick_from_the_list(self):
        app = type('A', (), {'league_events': EVS})()
        ig = type('IG', (), {'app': app, 'mem': lambda self, k, _m={}: _m})()
        m = ig_comp._mem(ig)
        ig_comp.click(ig, 'rcar', 'open')
        self.assertEqual(m['ropen'], 'rcar')
        old, ig_comp._events = ig_comp._events, lambda a, kind: EVS
        keep, ig_comp.keep_list = ig_comp.keep_list, lambda m: None
        try:
            ig_comp.click(ig, 'rcar', 'p2')          # (0: ANY, then the cars in order)
        finally:
            ig_comp._events, ig_comp.keep_list = old, keep
        self.assertEqual((m['rcar'], m['ropen']), ('Rally2', None))


class Hidden(unittest.TestCase):
    """A rally hidden from the list (issue #116): kept in the settings, never one I'm in, SHOW HIDDEN shows them."""

    def setUp(self):
        import os, shutil, tempfile
        from unittest import mock
        from acr_daily import settings
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        p = mock.patch.object(settings, 'DIR', tmp)
        p.start()
        self.addCleanup(p.stop)
        if hasattr(settings, 'PATH'):
            p = mock.patch.object(settings, 'PATH', os.path.join(tmp, 'settings.json'))
            p.start()
            self.addCleanup(p.stop)

    def test_hidden_rallies_left_out_never_one_im_in_nor_a_round(self):
        evs = EVS + [{'id': 7, 'kind': 'event', 'entry': {'status': 'running'}, 'stages': [{}]}]
        app = type('A', (), {'league_events': evs})()
        ig = type('IG', (), {'app': app, 'mem': lambda self, k, _m={}: _m})()
        for eid in (2, 3, 7):
            ig_comp.click(ig, 'rhide', str(eid))
        self.assertEqual(ig_comp.hidden_ids(), ['2', '3', '7'])
        shown, n = ig_comp.unhidden(evs)
        self.assertEqual(([e['id'] for e in shown], n), ([1, 3, 4, 7], 1), '3: a round; 7: one I am in')
        self.assertEqual(len(ig_comp.unhidden(evs, show=True)[0]), 5)
        self.assertEqual(ig_comp._hide_button(EVS[2]), [], 'a round: no HIDE')
        self.assertIn('rhide:2', str(ig_comp._hide_button(EVS[1])))
        ig_comp.click(ig, 'rhide', '2')                      # (shown in the list again)
        self.assertEqual(ig_comp.unhidden(evs)[1], 0)


class PickList(unittest.TestCase):
    def test_a_list_to_pick_from(self):
        node = pick_list('community', 'setcar', ['A', 'B', 'C'], 1, 300)
        self.assertEqual(check(node), [])
        flat = str(node)
        self.assertIn('community.setcar:p2', flat)
        self.assertEqual(node['h'], 12 + 46 * 3, 'short lists: no empty room')
        self.assertEqual(pick_list('t', 'a', ['x'] * 50, 0, 300)['h'], 340, 'long ones scroll')


if __name__ == '__main__':
    unittest.main()
