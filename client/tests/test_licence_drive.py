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

    def _tt_drive_in_game(self, slot, allow_rally=False):
        self.asked.append((slot, allow_rally) if allow_rally else slot)
        return self.moves

    def _tt_start_damage(self, ch):
        pass

    def _close_game_then(self, what, then):
        self.closed = what


class InGameDrive(unittest.TestCase):
    def go(self, moves, why=None, app=None, bad=None):
        from acr_daily import ingamedrive
        app = app or FakeApp(moves)
        lc = licences.Licences(app)
        lc.ch, lc.test = dict(CH), 'rookie-01'
        with mock.patch.object(saveslot, 'game_started_at', lambda: 200.0), \
                mock.patch.object(remix, 'installed_at', lambda name: 100.0), \
                mock.patch.object(remix, 'installed', lambda game, name: True), \
                mock.patch.object(remix, 'table_without', return_value=bad), \
                mock.patch.object(ingamedrive, 'not_ready_why', return_value=why), \
                mock.patch.object(ingamedrive, 'held_by_rally', return_value={'done': 3, 'stages': [1, 2, 3, 4, 5, 6]}):
            lc._to_game('D:/game', ['remixer.exe'])
        return app, lc

    def test_a_rally_in_progress_is_asked_about_then_gone_over(self):
        """#154 (erv_ox, 18 Dec 2026): DRIVE on a test went to the way there by hand, saying nothing: a Rally Weekend
        in progress in the save (a ranked session left half-driven) kept it from the running game."""
        asks = []
        app = FakeApp(True)
        app.ingame_app = types.SimpleNamespace(shown=True, ask=lambda *a, **k: asks.append(a), ask_open=False)
        app, lc = self.go(True, why='rally', app=app)
        self.assertEqual(app.asked, [], 'nothing done before the answer')
        self.assertIn('3 of 6 stages driven', asks[0][1][0])
        asks[0][3]()                                             # DRIVE ANYWAY
        self.assertEqual(app.asked, [(licences.LC_SLOT, True)])

    def test_a_package_changed_since_the_start_starts_the_game_again(self):
        with mock.patch.object(saveslot, 'game_running', return_value=True):
            app, lc = self.go(True, why='packages')
        self.assertEqual(app.asked, [], 'not set up in a game that has no rows for it')
        self.assertEqual(getattr(app, 'closed', None), licences.NAME, 'closed, then started again on the test')

    def test_a_stage_with_no_row_in_the_games_table_is_never_set_up_in_it(self):
        """#765 (24 Dec 2026): the game crashed on every Continental test, setting its rally up."""
        for bad in ('pakchunk99-Tables_Stagegen_9999_P', ''):
            with mock.patch.object(saveslot, 'game_running', return_value=True):
                app, lc = self.go(True, bad=bad)
            self.assertEqual(app.asked, [])
            self.assertEqual(getattr(app, 'closed', None), licences.NAME, 'closed: the tables written again, then the test')

    def test_a_stage_the_game_itself_has_no_row_for_gets_its_tables_written_again(self):
        """#765: the files said the row was there, the running game's own table not (drive.lua without_row)."""
        class Now:
            def __init__(self, target, daemon=None):
                self.start = target
        for why, runs, launched in (('no stage row SGNX', True, 1), ('no stage row SGNX', False, 0), ('busy', True, 1), (None, True, 1)):
            app = FakeApp(True)
            if why:
                app.drive_why = why
            lc = licences.Licences(app)
            lc.ch, lc.test = dict(CH), 'rookie-01'
            with mock.patch.object(lc, '_launch') as go, mock.patch.object(lc, '_failed') as failed, \
                    mock.patch.object(licences, '_game', return_value='D:/game'), \
                    mock.patch.object(licences.threading, 'Thread', Now), \
                    mock.patch.object(remix, 'refresh_tables', return_value=runs) as tables:
                lc.start_again()
            self.assertEqual(go.call_count, launched, why)
            self.assertEqual(failed.call_count, 1 - launched, why)
            self.assertEqual(tables.call_count, 1 if (why or '').startswith('no stage') else 0, why)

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
