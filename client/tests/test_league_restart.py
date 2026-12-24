"""A stage of a rally sent at its finish line, then started again from its results screen before the next stage: the
entry ends (a restart that would leave the stage's damage behind, the user 24 Nov 2026)."""
import types
import unittest
from unittest import mock

from acr_daily.leagueui import LeaguesUI


def frame(track, clock):
    return types.SimpleNamespace(track=track, clock_ms=clock)


class Restart(unittest.TestCase):
    def setUp(self):
        self.ui = types.SimpleNamespace(_league_failed=mock.Mock(), _league_other_mode=lambda: None)
        self.run = {'ev': {'name': 'Cup'}, 'no': 2,
                    'sent': {'k': 1, 'track': 'Monte Carlo Sommet de Turini', 'clock': 300000,
                             'next': 'Monte Carlo La Bollène'}}

    def look(self, f):
        return LeaguesUI._league_restarted(self.ui, self.run, f)

    def test_results_screen_then_restart(self):
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 300000)))   # (its results screen)
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 0)))        # (on its start line again)
        self.assertTrue(self.look(frame('Monte Carlo Sommet de Turini', 1500)))      # (driven again)
        self.ui._league_failed.assert_called_once()
        self.assertEqual(self.run['no'], 1)
        self.assertIn('SS2 restarted after its finish', self.ui._league_failed.call_args[0][1])
        self.assertIsNone(self.run['sent'])

    def test_the_next_stage_is_no_restart(self):
        self.assertFalse(self.look(frame('Monte Carlo La Bollène', 1500)))
        self.ui._league_failed.assert_not_called()
        self.assertIsNone(self.run['sent'])                                        # (left behind for good)
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))

    def test_the_same_road_in_another_mode_of_the_game_is_no_restart(self):
        # (report #744: practised in Free Practice, the results screen left: nothing of the event is driven again)
        self.ui._league_other_mode = lambda: 'practice'
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))
        self.ui._league_failed.assert_not_called()
        self.assertEqual(self.run['no'], 2)

    def test_the_end_of_a_leg_driven_again_is_no_dnf(self):
        # (event 315, 5 Dec 2026: SS5 a leg of its own, the game's button on its results screen loaded it again)
        self.run['sent']['legEnd'] = True
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))
        self.ui._league_failed.assert_not_called()
        self.assertEqual(self.run['no'], 2)                                        # (still on to the next leg)
        self.assertIsNone(self.run['sent'])

    def test_repeated_roads_a_stage_before_the_next_driven_again_still_a_dnf(self):
        # (A, B, service, A, B: event 596, 10 Dec 2026. SS2 driven again from its results screen leaves its damage
        # behind, SS3 being A: a DNF as ever; only the end of a leg or of the event leaves nothing behind)
        self.run.update(no=2, sent={'k': 1, 'track': 'Wales B', 'clock': 250000, 'next': 'Wales A', 'legEnd': False})
        self.assertFalse(self.look(frame('Wales B', 0)))
        self.assertTrue(self.look(frame('Wales B', 1500)))
        self.assertIn('SS2 restarted after its finish', self.ui._league_failed.call_args[0][1])

    def test_nothing_sent_nothing_judged(self):
        self.run['sent'] = None
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))
        self.ui._league_failed.assert_not_called()


if __name__ == '__main__':
    unittest.main()
