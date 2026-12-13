"""Licence DRIVE with the game running and the test's stage in it: set up in the running game and on to its Service
Park, as a daily's (the user, 13 Dec 2026: "When clicking drive: it should automatically move to the stage, just like
dailies"); only when the mod can't, the way there in the game's menus."""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acr_daily import licences, remix, saveslot  # noqa: E402

CH = {'code': 'R1', 'objective': 'Brake before the corner.', 'menuName': 'Hafren South · from pacenotes',
      'car': 'Peugeot 208 Rally4', 'weatherLabel': 'Clear', 'timeLabel': 'Morning (08:00)', 'stageId': 'SGN1FullForward',
      'carId': 'Peugeot208Rally4', 'weatherGame': 'WT_CLEAR', 'startSeconds': 28800, 'route': [[0, 0], [100, 0]],
      'remix': {'name': 'SGN1HafrenSouth', 'version': '0.4.5-acrd.12'}}


class FakeApp:
    def __init__(self, moves):
        self.tt = {}
        self.s = {}
        self.moves = moves
        self.asked = []
        self.said = []
        self.sub_l = types.SimpleNamespace(configure=lambda **k: self.said.append(k.get('text')))
        self.root = types.SimpleNamespace(after=lambda ms, fn, *a: fn(*a))

    def _tt_drive_in_game(self, slot):
        self.asked.append(slot)
        return self.moves

    def _tt_start_damage(self, ch):
        pass


class InGameDrive(unittest.TestCase):
    def go(self, moves):
        app = FakeApp(moves)
        lc = licences.Licences(app)
        lc.ch, lc.test = dict(CH), 'rookie-01'
        with mock.patch.object(saveslot, 'game_started_at', lambda: 200.0), \
                mock.patch.object(remix, 'installed_at', lambda name: 100.0), \
                mock.patch.object(remix, 'installed', lambda game, name: True):
            lc._to_game('D:/game', ['remixer.exe'])
        return app, lc

    def test_the_running_game_is_set_up_and_sent_on(self):
        app, lc = self.go(True)
        self.assertEqual(app.asked, [licences.LC_SLOT])
        self.assertEqual(lc.phase, 'driving')
        self.assertNotIn('Single Rally Stage', lc.msg)            # (no way through the menus to tell)
        self.assertIn(licences.LC_SLOT, app.tt)

    def test_only_when_the_mod_cannot_the_way_there_is_said(self):
        app, lc = self.go(False)
        self.assertEqual(app.asked, [licences.LC_SLOT])
        self.assertIn('Single Rally Stage', lc.msg)
        self.assertIn(lc.msg, app.said)


if __name__ == '__main__':
    unittest.main()
