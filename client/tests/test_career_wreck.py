"""A CAREER car's last state on a stage (leagueui._league_track_wreck): each part's lowest life the app read on the stage,
sent with the live position and with a DNF (server careerhooks.js careerDnf). A restart puts the car back in the game:
the lower reading from before it stands."""
import unittest
from unittest import mock

from acr_daily import api, leagueui


class Fake:
    WRECK_LOOK_S = leagueui.LeaguesUI.WRECK_LOOK_S
    _league_track_wreck = leagueui.LeaguesUI._league_track_wreck


def run(career=True):
    return {'ev': {'id': 7, 'career': {'carId': 'Peugeot208Rally4'} if career else None}, 'ignore': None}


class Wreck(unittest.TestCase):
    def look(self, ui, r, reading):
        r['wreck_at'] = 0
        with mock.patch.object(leagueui.ingamedrive, 'read_damage', return_value=reading):
            ui._league_track_wreck(r)

    def test_the_lowest_of_each_part_stands(self):
        ui, r = Fake(), run()
        self.look(ui, r, {'Engine': 90.0})                       # (as the Service Park left it)
        self.look(ui, r, {'Engine': 70.0, 'Radiator': 60.0})     # a crash
        self.look(ui, r, {'Engine': 95.0})                       # a restart: the car put back in the game
        self.assertEqual(r['wreck'], {'Engine': 70.0, 'Radiator': 60.0})

    def test_an_intact_car_is_a_reading_none_is_not(self):
        ui, r = Fake(), run()
        self.look(ui, r, None)                                   # (no file yet, an older mod)
        self.assertNotIn('wreck', r)
        self.look(ui, r, {})
        self.assertEqual(r['wreck'], {})

    def test_only_a_career_event_and_a_run_that_counts(self):
        ui = Fake()
        r = run(career=False)
        self.look(ui, r, {'Engine': 50.0})
        self.assertNotIn('wreck', r)
        r = run()
        r['ignore'] = 'outside the rally'
        self.look(ui, r, {'Engine': 50.0})
        self.assertNotIn('wreck', r)

    def test_once_a_second_at_most(self):
        ui, r = Fake(), run()
        with mock.patch.object(leagueui.ingamedrive, 'read_damage', return_value={'Engine': 80.0}) as rd:
            ui._league_track_wreck(r)
            ui._league_track_wreck(r)
        self.assertEqual(rd.call_count, 1)

    def test_the_dnf_carries_it(self):
        a = api.Api.__new__(api.Api)
        with mock.patch.object(api.Api, '_req', return_value={'status': 'dnf'}) as req:
            a.league_dnf(7, 1, 'retired', wreck={'Engine': 62.0})
        self.assertEqual(req.call_args[0][2], {'no': 1, 'reason': 'retired', 'wreck': {'Engine': 62.0}})


if __name__ == '__main__':
    unittest.main()
