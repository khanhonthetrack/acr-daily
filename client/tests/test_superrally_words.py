"""SUPERRALLY's question says what a stage missed counts as: the minutes alone, or its slowest time and them, by the organizer's choice
(issue #233)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import i18n, leagueui  # noqa: E402


class Words(unittest.TestCase):
    def ask(self, **offer):
        a = leagueui.LeaguesUI.__new__(leagueui.LeaguesUI)
        ev = {'id': 7, 'name': 'Hill Night', 'stages': [{}, {}, {}], 'entry': {'superrallyOffer': dict({'at': 2, 'minutes': 5}, **offer)}}
        with mock.patch.object(leagueui.LeaguesUI, '_league_event', return_value=ev), \
                mock.patch.object(leagueui.messagebox, 'askyesno', return_value=False) as q:
            a.league_superrally(7)
        return q.call_args.args[1]

    def test_what_a_missed_stage_counts_as(self):
        self.assertIn('counts as 5 minutes', self.ask())
        self.assertIn('counts as its slowest time + 5 minutes', self.ask(slowest=True))
        for w in (self.ask(), self.ask(slowest=True)):
            self.assertIn("Hill Night at the Service Park before SS3", w)

    def test_in_every_language_with_the_same_figures(self):
        import json
        folder = os.path.join(os.path.dirname(i18n.__file__), 'locales')
        n = 0
        for f in os.listdir(folder):
            with open(os.path.join(folder, f), encoding='utf-8') as fh:
                d = json.load(fh)
            k = next(k for k in d if k.startswith('Superrally: rejoin %s at') and 'slowest' in k)
            self.assertTrue(d[k] % ('X', 3, 5) if '$' not in d[k] else '%3$d' in d[k], f)
            n += 1
        self.assertGreaterEqual(n, 9)


if __name__ == '__main__':
    unittest.main()
