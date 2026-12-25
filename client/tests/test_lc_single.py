"""Licence tests as a Single Rally Stage (the user, 11 Dec 2026: "when after finish, it would be nice to restart it"):
the save set up on the test and the game started on it; with the stage already in the running game, no restart: the
test held and the way there in the game's menu said; a finished run sent at once, no result of the game's waited for."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import licences, remix, saveslot

CH = {'test': 'rookie-02', 'id': 'lc:rookie-02', 'code': 'R2', 'objective': 'Hold the line.', 'menuName': 'R2 · Line',
      'car': 'Peugeot 208 Rally4', 'carId': 'Peugeot208Rally4', 'stageId': 'SGNXFullForward', 'weatherLabel': 'Cloudy',
      'timeLabel': 'Midday', 'weatherGame': 'WT_CLOUDY', 'startSeconds': 43200, 'mode': 'single',
      'route': [[i * 10.0, 0.0] for i in range(60)], 'track': 'Wales Hafren South · from pacenotes',
      'remix': {'name': 'SGNX', 'version': '0.4.5-acrd.1'}}


def app():
    said = []
    a = NS(s={}, root=NS(after=lambda ms, fn, *x: fn(*x)), sub_l=NS(configure=lambda **k: said.append(k.get('text'))),
           tt={}, drive_target=None, tt_active=None, _tt_start_damage=lambda ch: None,
           _close_game_then=lambda name, then: then())
    a.said = said
    return a


class SingleStage(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(remix, 'table_without', return_value=None)     # (its row in the game's stage table)
        p.start()
        self.addCleanup(p.stop)

    def lc(self, a):
        lc = licences.Licences(a)
        lc.ch, lc.test = dict(CH), CH['test']
        return lc

    def test_in_the_running_game_no_restart(self):
        a = app()
        lc = self.lc(a)
        with mock.patch.object(saveslot, 'game_started_at', return_value=200), \
                mock.patch.object(remix, 'installed_at', return_value=100), \
                mock.patch.object(remix, 'installed', return_value=True), \
                mock.patch.object(saveslot, 'write_daily') as wrote, \
                mock.patch.object(saveslot, 'launch_game') as launched:
            lc._to_game('G', ['rx'])
        wrote.assert_not_called()
        launched.assert_not_called()
        self.assertEqual((a.drive_target, a.tt_active), ('tt', licences.LC_SLOT))
        self.assertIn(licences.LC_SLOT, a.tt, 'the test held: its runs judged')
        self.assertIn('Single Rally Stage', lc.msg)
        self.assertIn('R2 · Line · Peugeot 208 Rally4 · Cloudy · Midday', lc.msg)
        self.assertIn('RESTART', lc.msg)

    def test_not_in_the_game_yet_save_set_up_as_a_single_stage(self):
        a = app()
        lc = self.lc(a)
        with mock.patch.object(saveslot, 'game_started_at', return_value=None), \
                mock.patch.object(remix, 'installed_at', return_value=None), \
                mock.patch.object(remix, 'installed', return_value=False), \
                mock.patch.object(remix, 'install') as put, \
                mock.patch.object(saveslot, 'game_running', return_value=False), \
                mock.patch.object(saveslot, 'write_daily') as wrote, \
                mock.patch.object(saveslot, 'launch_game') as launched, \
                mock.patch('threading.Thread', side_effect=lambda target, args=(), daemon=None: NS(start=lambda: target(*args))):
            lc._to_game('G', ['rx'])
        put.assert_called_once()
        wrote.assert_called_once_with(lc.ch)            # (saveslot.write_daily: the Single Rally Stage's selection)
        launched.assert_called_once_with(set_up=True)
        self.assertEqual(lc.phase, 'driving')
        self.assertTrue(any('Single Rally Stage' in (x or '') for x in a.said))

    def test_no_single_stage_settings_in_the_save_said(self):
        a = app()
        lc = self.lc(a)
        with mock.patch.object(saveslot, 'write_daily', side_effect=saveslot.SaveError(saveslot.NO_OPTIONS)), \
                mock.patch.object(saveslot, 'launch_game') as launched:
            lc._launch()
        launched.assert_not_called()
        self.assertEqual(lc.phase, 'failed')
        self.assertIn('Single Rally Stage', lc.msg)


if __name__ == '__main__':
    unittest.main()
