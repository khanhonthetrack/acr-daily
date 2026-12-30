"""The game mod not started with the game (modstart.py): UE4SS gave up as the game started (14 Dec 2026, the first start
after ~10 GB of new stages went in). A game the app started is started again once; any other is said."""
import os
import tempfile
import time
import unittest
from unittest import mock

from acr_daily import modstart, saveslot

FATAL_LOG = (b"[..] Using engine version: 5.6\n[..] Fatal Error: Post-initialization: Was unable to find "
             b"'Engine.Default__GameModeBase' or 'Engine.Default__GameMode' to use to retrieve the address of InitGameState\n")
GOOD_LOG = b"[..] Using engine version: 5.6\n[..] Starting Lua mod 'ACRDailyGhosts'\n[..] [Lua] [ACRDailyGhosts] loaded\n"


class ModStart(unittest.TestCase):
    def setUp(self):
        self.game = tempfile.mkdtemp()
        os.makedirs(os.path.dirname(modstart.log_path(self.game)))
        self.watch = modstart.Watch(mock.Mock(), game_dir=self.game)
        self.watch.restart = mock.Mock()
        self.watch.say = mock.Mock()

    def log(self, data, at):
        p = modstart.log_path(self.game)
        with open(p, 'wb') as f:
            f.write(data)
        os.utime(p, (at, at))

    def tick(self, started, now, launched=None, set_up=None):
        with mock.patch.object(saveslot, 'game_started_at', return_value=started), \
                mock.patch.object(saveslot, 'LAUNCHED_AT', launched), mock.patch.object(saveslot, 'SET_UP_AT', set_up):
            return self.watch.tick(now)

    def test_a_game_the_app_started_is_started_again_once(self):
        t = time.time()
        self.log(FATAL_LOG, t + 8)
        self.assertIsNone(self.tick(t, t + 10, launched=t - 3), 'too early: UE4SS may still start the mods')
        self.assertEqual(self.tick(t, t + 30, launched=t - 3, set_up=t - 3), 'again')
        self.watch.restart.assert_called_once_with(set_up=True)
        self.assertIsNone(self.tick(t, t + 40, launched=t - 3), 'that start looked at once')
        # the game started again and UE4SS gave up again: said, not started a third time
        t2 = t + 60
        self.log(FATAL_LOG, t2 + 8)
        self.assertEqual(self.tick(t2, t2 + 30, launched=t2 - 3), 'said')
        self.assertEqual(self.watch.restart.call_count, 1)

    def test_a_game_the_player_started_is_said(self):
        t = time.time()
        self.log(FATAL_LOG, t + 8)
        self.assertEqual(self.tick(t, t + 30, launched=t - 3600), 'said')
        self.watch.say.assert_called_once()
        self.watch.restart.assert_not_called()

    def test_never_loaded_is_said_with_why(self):
        # (issue #237: no ACR DAILY tile on MULTIPLAYER, and no word of why)
        from acr_daily import modinstall, waiting
        t = time.time()
        self.watch.app._pulse.return_value.alive.return_value = False
        with mock.patch.object(waiting, 'note') as note:
            self.tick(t, t + 60)
            self.assertEqual(self.watch.words, '', 'too early')
            self.log(GOOD_LOG, t - 3600)                    # (the last game's)
            self.tick(t, t + 100)
            self.assertIn('antivirus', self.watch.words)
            self.tick(t, t + 115)
            note.assert_called_once()
            self.watch.app._pulse.return_value.alive.return_value = True
            self.tick(t, t + 130)
            self.assertEqual(self.watch.words, '', 'heard of after all')
            self.watch.app._pulse.return_value.alive.return_value = False
            self.log(GOOD_LOG, t + 8)
            self.tick(t, t + 145)
            self.assertEqual(self.watch.words, '', 'its log begun with this game: loaded')
        self.assertIn('twice', modstart.why_missing('C:\\a\\Game', 'D:\\b\\Game'))
        self.assertNotIn('twice', modstart.why_missing('C:\\a\\Game', 'c:\\A\\game\\'))
        with mock.patch.object(modinstall, 'state', return_value='clash'):
            self.assertIn('dwmapi.dll', modstart.why_missing(self.game, self.game))
        with mock.patch.object(modinstall, 'state', return_value='theirs'):
            self.assertIn('Send diagnostics', modstart.why_missing(self.game, self.game))

    def test_a_good_start_or_an_older_log_is_nothing(self):
        t = time.time()
        self.log(GOOD_LOG, t + 8)
        self.assertIsNone(self.tick(t, t + 30, launched=t - 3))
        self.log(FATAL_LOG, t - 3600)                   # (the last game's log: this one hasn't written yet)
        self.watch.seen = None
        self.assertIsNone(self.tick(t, t + 30, launched=t - 3))
        self.assertIsNone(self.tick(None, t + 30))
        self.watch.restart.assert_not_called()
        self.watch.say.assert_not_called()


if __name__ == '__main__':
    unittest.main()
