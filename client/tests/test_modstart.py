"""The game mod not started with the game (modstart.py): UE4SS gave up as the game started (14 Dec 2026, the first start
after ~10 GB of new stages went in). A game the app started is started again once; any other is said."""
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

from acr_daily import modinstall, modstart, saveslot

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
            # ... with what the game had loaded, for diagnostics sent after it is closed
            self.watch.words, self.watch._looked = '', -1e9
            with mock.patch.object(modstart, 'loaded', lambda: ['loaded in it: C:\\Windows\\System32\\dwmapi.dll']), \
                    mock.patch.object(modstart, 'windows_rules', lambda: ['MitigationOptions = 0010']):
                self.tick(t, t + 118)
            self.assertEqual([c.args[0] for c in note.call_args_list[2:]],
                             ['loaded in it: C:\\Windows\\System32\\dwmapi.dll', "Windows' own rules for the game: MitigationOptions = 0010"])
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


class Diagnostics(unittest.TestCase):
    """What the diagnostics say of the game mod ("(none)" could mean four things: issue #237, reports #837 and #838)."""
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.game = d.name
        self.win64 = os.path.join(d.name, 'acr', 'Binaries', 'Win64')
        for n in modinstall.UE4SS_FILES.values():
            self.put(n, b'x')
        self.put('ue4ss/Mods/%s/Scripts/main.lua' % modinstall.MOD, b'lua')
        self.put('ue4ss/Mods/mods.txt', b'ACRDailyGhosts : 1\n')
        files = {n: modinstall._sha(b'x') for n in modinstall.UE4SS_FILES.values()}
        files['ue4ss/Mods/%s/Scripts/main.lua' % modinstall.MOD] = modinstall._sha(b'lua')
        self.put(modinstall.MANIFEST, json.dumps({'ue4ss': 'ours', 'files': files}).encode())

    def put(self, n, data):
        p = os.path.join(self.win64, n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)

    def said(self, running=None, pids=(), mods=None):
        with mock.patch.object(modinstall, '_running_game_dir', lambda: None), mock.patch.object(saveslot, 'game_started_at', lambda: None), \
                mock.patch.object(modinstall, 'loaded_modules', lambda pid: mods):
            return '\n'.join(modstart.describe(self.game, running, list(pids)))

    def test_in_place_and_never_started(self):
        t = self.said()
        self.assertIn('Game mod: ours', t)
        self.assertNotIn('MISSING', t)
        self.assertNotIn('CHANGED', t)
        self.assertIn('UE4SS.log: NOT THERE', t)
        self.assertIn('The game runs now: no', t)

    def test_started_and_given_up_are_told_apart(self):
        self.put('ue4ss/UE4SS.log', modstart.STARTED + b" 'ACRDailyGhosts'")
        self.assertIn('a mod was started; no fatal error', self.said())
        self.put('ue4ss/UE4SS.log', modstart.FATAL)
        self.assertIn('NO MOD WAS STARTED; UE4SS GAVE UP', self.said())

    def test_files_gone_changed_and_our_line_not_in_the_list(self):
        os.remove(os.path.join(self.win64, 'dwmapi.dll'))
        self.put('ue4ss/UE4SS.dll', b'another')
        self.put('ue4ss/Mods/mods.txt', b'Else : 1\n')
        t = self.said()
        self.assertIn('  dwmapi.dll: MISSING', t)
        self.assertIn('  ue4ss/UE4SS.dll: CHANGED', t)
        self.assertIn('OUR LINE IS NOT IN IT', t)

    def test_what_the_running_game_loaded(self):
        t = self.said(pids=[4], mods=['C:\\Windows\\System32\\dwmapi.dll', 'C:\\Windows\\System32\\user32.dll'])
        self.assertIn('loaded in it: C:\\Windows\\System32\\dwmapi.dll\n', t + '\n')
        self.assertIn('administrator', self.said(pids=[4], mods=None))
        with tempfile.TemporaryDirectory() as other:
            self.assertIn('THE RUNNING GAME IS IN ANOTHER FOLDER', self.said(running=other))

    def test_windows_own_rules_for_the_game(self):
        """Its exploit protection can have the game take Windows' dwmapi.dll instead of the loader beside it (issue #237)."""
        keys = {(1, modstart.IMAGE): [('MitigationOptions', bytes([0, 16]), 3)],
                (2, modstart.LAYERS): [('C:\\Steam\\acr.exe', '~ RUNASADMIN', 1), ('C:\\other.exe', '~ WIN7RTM', 1)]}

        class Key(list):
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                pass

        def opened(root, key):
            if (root, key) not in keys:
                raise FileNotFoundError(key)
            return Key(keys[(root, key)])
        reg = mock.Mock(HKEY_LOCAL_MACHINE=1, HKEY_CURRENT_USER=2, OpenKey=opened, QueryInfoKey=lambda k: (0, len(k), 0), EnumValue=lambda k, i: k[i])
        with mock.patch.dict(sys.modules, winreg=reg):
            self.assertEqual(modstart.windows_rules(), ['MitigationOptions = 0010', 'compatibility = ~ RUNASADMIN'])
            self.assertIn("Windows' own rules for the game: MitigationOptions = 0010; compatibility = ~ RUNASADMIN", self.said())
            keys.clear()
            self.assertEqual(modstart.windows_rules(), [])
            self.assertIn("Windows' own rules for the game: none", self.said())

    def test_a_failure_leaves_the_rest_of_the_diagnostics(self):
        with mock.patch.object(modinstall, 'state', side_effect=RuntimeError):
            self.assertIn('(stopped: RuntimeError)', self.said())


if __name__ == '__main__':
    unittest.main()
