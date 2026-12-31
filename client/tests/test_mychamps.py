"""My championships over the in-game list (issue #225), and a licence test's DRIVE that asks only when the game must start
again (#228)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ig_comp, ingamedrive, leagues, licences, remix, saveslot  # noqa: E402
from acr_daily.ingamekit import check  # noqa: E402

LG = {'public': [{'id': 'aaaa', 'name': 'Alpha', 'members': 9, 'events': 4, 'openEvents': 0, 'nextOpens': 5000},
                 {'id': 'bbbb', 'name': 'Beta', 'openEvents': 1}, {'id': 'cccc', 'name': 'Not mine'}],
      'private': [{'id': 'dddd', 'name': 'Delta', 'public': False}],
      'mine': [{'id': 'aaaa', 'name': 'Alpha', 'role': 'member', 'openEvents': 0, 'nextOpens': 5000},
               {'id': 'dddd', 'name': 'Delta', 'role': 'owner'}, {'id': 'bbbb', 'name': 'Beta', 'role': 'member', 'openEvents': 1}],
      'applications': [{'leagueId': 'dddd', 'steamId': '1'}]}


class Mine(unittest.TestCase):
    def test_the_ones_im_in_open_rounds_first(self):
        got = leagues.my_champs(LG)
        self.assertEqual([(x['id'], x['_state']) for x in got], [('bbbb', 'member'), ('aaaa', 'member'), ('dddd', 'run')])
        self.assertEqual((got[1]['events'], len(got[2]['_requests'])), (4, 1))
        self.assertEqual(leagues.my_champs({}), [])

    def test_its_line(self):
        a = mock.Mock(league_events=[], my_champs=[], champ_rows=[])
        ev = {'id': 3, 'leagueId': 'bbbb', 'name': 'Round 2', 'status': 'open', 'closes': 3600000 * 5 + 1000}
        with mock.patch.object(ig_comp, '_events', return_value=[ev, dict(ev, id=4, leagueId='zzzz')]):
            self.assertEqual(ig_comp.open_round(a, {'id': 'bbbb'})['id'], 3)
            self.assertEqual(ig_comp.my_champ_state(a, {'id': 'bbbb', '_state': 'member'}, 1000), 'Round 2 · closes in 5 h 00 min')
            self.assertTrue(ig_comp.my_champ_state(a, {'id': 'aaaa', 'nextOpens': 86400000 * 9}, 1000).startswith('Next round '))
            self.assertEqual(ig_comp.my_champ_state(a, {'id': 'aaaa'}, 1000), 'No round open')


class Drawn(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        ev = {'id': 3, 'kind': 'league', 'leagueId': 'bbbb', 'league': 'Beta', 'name': 'Round 2', 'status': 'open', 'closes': 3600000 * 5 + 1000,
              'opens': 0, 'stages': [{'name': 'x'}], 'rally': 'Wales'}
        other = {'id': 'cccc', 'name': 'Not mine', '_state': 'join', 'members': 3}
        self.a = mock.Mock(my_champs=leagues.my_champs(LG), champ_rows=[other], league_msg='')
        self.a._champ_state.side_effect = lambda x: 'state of %s' % x['id']
        self.a._browse_state.return_value = 'open'
        self.a._event_of.return_value = 'Beta'
        self.a._league_event.return_value = None
        self.a.banner_key.return_value = None
        self.ig = mock.Mock(app=self.a)
        for n, v in (('_events', [ev]), ('_now', self.now), ('_photo', None), ('unhidden', ([ev], 0))):
            p = mock.patch.object(ig_comp, n, return_value=v)
            p.start()
            self.addCleanup(p.stop)

    def page(self, **m):
        m = dict({'filter': 'all', 'boards': {}}, **m)
        node = ig_comp.rally_part(self.ig, m)
        self.assertEqual(check(node), [])
        return str(node), m

    def test_mine_over_the_list(self):
        words, m = self.page()
        words = words[words.index('MY CHAMPIONSHIPS'):]      # (over it: the requests to answer)
        at = [words.index(x) for x in ('MY CHAMPIONSHIPS', "'Beta'", 'Alpha', 'Delta', 'Not mine')]
        self.assertEqual(at, sorted(at))
        self.assertEqual(m['pick_league'], ('e', 3), 'the first event is still the one shown')
        self.assertEqual(words.count('pick:c:dddd'), 1, 'the one I run: not once more in the list')
        self.assertNotIn('MY CHAMPIONSHIPS', self.page(filter='event')[0])
        self.assertNotIn('MY CHAMPIONSHIPS', self.page(rplace='Wales')[0])

    def test_picked_its_open_round_a_click_away(self):
        words, _m = self.page(pick_league=('c', 'bbbb'))
        self.assertIn('OPEN ROUND', words)
        self.assertIn('pick:e:3', words)
        self.assertNotIn('OPEN ROUND', self.page(pick_league=('c', 'aaaa'))[0])
        self.assertNotIn('JOIN  ›', self.page(pick_league=('c', 'aaaa'))[0])


if __name__ == '__main__':
    unittest.main()
