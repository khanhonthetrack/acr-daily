"""A stage of a rally sent at its finish line, then started again from its results screen before the next stage: the
entry ends (a restart that would leave the stage's damage behind, the user 24 Nov 2026)."""
import types
import unittest
from unittest import mock

from acr_daily.judge import Judge
from acr_daily.leagueui import LeaguesUI
from acr_daily.telemetry import Frame


START = (100.0, 50.0)                    # where the stage sent starts


def frame(track, clock, at=START):
    return types.SimpleNamespace(track=track, clock_ms=clock, x=at[0], z=at[1])


class Restart(unittest.TestCase):
    def setUp(self):
        self.ui = types.SimpleNamespace(_league_failed=mock.Mock(), _league_other_mode=lambda: None,
                                        _at_start_of=LeaguesUI._at_start_of)
        self.run = {'ev': {'name': 'Cup'}, 'no': 2,
                    'sent': {'k': 1, 'track': 'Monte Carlo Sommet de Turini', 'clock': 300000, 'start': START,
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
        self.run['sent']['legEnd'], self.ui.sub_l = True, mock.Mock()
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 300000)))
        self.assertIsNone(self.run.get('leg_again'))                               # (its results screen: nothing to say)
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 0)))      # (on its start line again: said, issue #101)
        self.ui.league_run = self.run
        self.run['judge'] = types.SimpleNamespace(state='idle')
        self.assertEqual([str(x) for x in (LeaguesUI._league_rules_alert(self.ui)[0], *LeaguesUI._league_rules_alert(self.ui)[1])],
                         ['SS2 IS DONE', "Its time is saved. This run doesn't count", 'Press CONTINUE in ACR DAILY for SS3'])
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))
        self.ui._league_failed.assert_not_called()
        self.assertIn('the game loaded it again', self.ui.sub_l.configure.call_args.kwargs['text'])
        self.assertEqual(self.run['no'], 2)                                        # (still on to the next leg)
        self.assertIsNone(self.run['sent'])

    def test_repeated_roads_a_stage_before_the_next_driven_again_still_a_dnf(self):
        # (A, B, service, A, B: event 596, 10 Dec 2026. SS2 driven again from its results screen leaves its damage
        # behind, SS3 being A: a DNF as ever; only the end of a leg or of the event leaves nothing behind)
        self.run.update(no=2, sent={'k': 1, 'track': 'Wales B', 'clock': 250000, 'start': START, 'next': 'Wales A', 'legEnd': False})
        self.assertFalse(self.look(frame('Wales B', 0)))
        self.assertTrue(self.look(frame('Wales B', 1500)))
        self.assertIn('SS2 restarted after its finish', self.ui._league_failed.call_args[0][1])

    def test_the_next_stage_under_the_same_name_is_no_restart(self):
        """The game calls Alsace's Forêt and Forêt de Munster both "Alsace Forêt" (event 1040, 25 Dec 2026: ten drivers
        out as they set off on SS3). SS3's own judge takes it from there."""
        foret = [[1622.89 + 10 * i, 451.74] for i in range(200)]
        munster = [[-4526.54 + 10 * i, 844.45] for i in range(200)]
        for named in ('Alsace Forêt', 'Alsace Forêt de Munster'):
            j = Judge({'id': 'x', 'track': 'Alsace Forêt de Munster', 'car': 'Skoda Fabia RS Rally2', 'route': munster})
            self.ui._league_failed.reset_mock()
            self.run.update(no=2, judge=j, sent={'k': 1, 'track': 'Alsace Forêt', 'clock': 294342, 'start': tuple(foret[0]),
                                                 'next': 'Alsace Forêt de Munster', 'legEnd': False})
            evs = []
            for clock in (0, 0, 40, 90):
                f = Frame(t=clock / 1000, packet=clock + 1, clock_ms=clock, x=munster[0][0], z=munster[0][1], speed=0.0,
                          car='Skoda Fabia RS Rally2', track=named)
                self.assertFalse(self.look(f))
                evs += j.feed(f, False)
            self.assertEqual((evs, j.state), (['start'], 'running'), named)
            self.assertIsNone(self.run['sent'])
            self.ui._league_failed.assert_not_called()
        # (Forêt itself driven again from its results screen: out, as ever)
        self.run.update(no=2, sent={'k': 1, 'track': 'Alsace Forêt', 'clock': 294342, 'start': tuple(foret[0]),
                                    'next': 'Alsace Forêt de Munster', 'legEnd': False})
        self.assertTrue(self.look(frame('Alsace Forêt', 1500, foret[2])))
        self.ui._league_failed.assert_called_once()

    def test_away_from_its_start_or_not_known_nobody_is_out(self):
        for start, at in ((START, (900.0, 50.0)), (None, START)):
            self.run.update(no=2, sent={'k': 1, 'track': 'Wales B', 'clock': 250000, 'start': start, 'next': 'Wales A'})
            self.assertFalse(self.look(frame('Wales B', 1500, at)))
            self.assertIsNone(self.run['sent'], 'settled as the clock starts: not looked at again down the road')
            self.assertFalse(self.look(frame('Wales B', 9000, START)))
        self.ui._league_failed.assert_not_called()

    def test_nothing_sent_nothing_judged(self):
        self.run['sent'] = None
        self.assertFalse(self.look(frame('Monte Carlo Sommet de Turini', 1500)))
        self.ui._league_failed.assert_not_called()


if __name__ == '__main__':
    unittest.main()
