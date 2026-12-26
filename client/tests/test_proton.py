"""Linux: the app in the game's Proton prefix (proton.py, report #748)."""
import os
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import modinstall, proton, restartwin, saveslot, settings, setupprogress

PFX = '/home/me/Games/steamapps/compatdata/3917090/pfx'


class Paths(unittest.TestCase):
    def test_the_library_the_prefix_is_in_first(self):
        d = proton.steam_dirs(PFX, {})
        self.assertEqual(d[0], 'Z:\\home\\me\\Games')
        self.assertIn('Z:\\home\\me\\.local\\share\\Steam', d)
        self.assertIn('Z:\\home\\me\\.var\\app\\com.valvesoftware.Steam\\.local\\share\\Steam', d)

    def test_what_proton_says(self):
        d = proton.steam_dirs('/elsewhere/pfx', {'STEAM_COMPAT_LIBRARY_PATHS': '/a/steamapps:/mnt/b/steamapps',
                                                 'STEAM_COMPAT_CLIENT_INSTALL_PATH': '/s'})
        self.assertEqual(d[:3], ['Z:\\a', 'Z:\\mnt\\b', 'Z:\\s'])
        for env in ({'WINE_HOST_HOME': '/home/x'}, {'WINEHOMEDIR': '\\??\\unix\\home\\x'}, {'WINEHOMEDIR': '\\??\\Z:\\home\\x'}):
            self.assertIn('Z:\\home\\x\\.steam\\steam', proton.steam_dirs('', env), env)

    def test_paths(self):
        self.assertEqual(proton.dos_path('/mnt/my games'), 'Z:\\mnt\\my games')
        self.assertEqual(proton.dos_path('D:\\Steam'), 'D:\\Steam')
        self.assertEqual(proton.dos_path(None), '')

    def test_the_game_looked_for_there(self):
        with mock.patch.object(proton, 'is_wine', lambda: True), mock.patch.object(proton, 'steam_dirs', lambda: ['Z:\\g']), \
                mock.patch.dict('sys.modules', winreg=mock.MagicMock(OpenKey=mock.Mock(side_effect=OSError))):
            self.assertEqual(modinstall._steam_dirs(), ['Z:\\g'])

    def test_nothing_on_windows(self):
        with mock.patch.object(proton, '_wine', ''):
            self.assertFalse(proton.is_wine())
            self.assertEqual(proton.system(), '')
            self.assertFalse(proton.let_mod_load())
            self.assertFalse(proton.write_start('x.exe'))
            self.assertIsNone(proton.start(None))


class Play(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        for p in (mock.patch.object(settings, 'DIR', self.d.name), mock.patch.object(proton, 'is_wine', lambda: True),
                  mock.patch.object(proton, 'SESSION', None), mock.patch.object(saveslot, 'SET_UP_AT', None),
                  mock.patch.object(saveslot, 'LAUNCHED_AT', None)):
            p.start()
            self.addCleanup(p.stop)
        self.later = []
        self.app = mock.MagicMock(gamemod=types.SimpleNamespace(status='ready'), s={'token': 't'}, update_busy='',
                                  _community_busy={}, _restarting=False)
        self.app.downloads.current.return_value = None
        self.app.licences.batching.return_value = False
        self.app.root.after = lambda ms, fn: self.later.append((ms, fn))

    def run_one(self):
        self.later.pop(0)[1]()

    def test_play_asks_steam_then_the_app_closes(self):
        proton.SESSION = proton.Session(self.app)
        with mock.patch.object(proton, 'open_url') as url:
            saveslot.launch_game(set_up=True)
        url.assert_called_once_with('steam://rungameid/3917090')
        self.run_one()
        self.app.quit.assert_not_called()
        self.run_one()
        self.app.quit.assert_called_once_with(ask=False)
        # ... and the app the game opens knows of the set-up, once
        at, set_up = proton.last_launch()
        self.assertTrue(set_up)
        self.assertIsNone(proton.last_launch())

    def test_closing_the_game_to_set_a_stage_up_is_not_the_player_leaving(self):
        """Report #782: the set-up took longer than GAME_GONE_S, and the app closed before it asked Steam for the game."""
        s = proton.Session(self.app)
        window = types.SimpleNamespace(alive=True)
        with mock.patch.object(s, 'gone', return_value=True), mock.patch.object(saveslot, 'game_running', return_value=False):
            self.app._restarting = 'league'                           # (the game closing)
            s.tick()
            self.assertFalse(s.leaving)
            self.app._restarting = False
            with setupprogress.job(['list']):                         # (its files going in)
                s.tick()
                self.assertFalse(s.leaving)
            with mock.patch.object(restartwin.RestartWindow, 'current', window):
                s.tick()                                              # (between the steps, or it failed: its words still up)
                self.assertFalse(s.leaving)
            s.tick()
            self.assertTrue(s.leaving)

    def test_started_again_from_an_app_the_game_opened_says_to_press_play_in_steam(self):
        proton.SESSION = proton.Session(self.app)
        window = types.SimpleNamespace(alive=True)
        with mock.patch.object(proton, 'open_url'), mock.patch.object(proton, 'with_game', return_value=True), \
                mock.patch.object(restartwin.RestartWindow, 'current', window):
            saveslot.launch_game(set_up=True)
            self.run_one()
        self.assertIn('Steam', self.app.sub_l.configure.call_args[1]['text'])
        self.assertEqual(self.later[0][0], proton.AGAIN_MS)
        self.app.quit.assert_not_called()
        self.run_one()
        self.app.quit.assert_called_once_with(ask=False)

    def test_the_first_play_waits_for_the_mod(self):
        s = proton.Session(self.app)
        self.app.gamemod.status = 'downloading'
        s.leave()
        self.run_one()
        self.run_one()
        self.app.quit.assert_not_called()
        self.app.gamemod.status = 'ready'
        self.run_one()
        self.app.quit.assert_called_once()

    def test_acr_launcher_open_is_to_be_closed_first(self):
        """Proton starts the game once nothing is left in its prefix: this app stays, and says so once, until it is closed."""
        s = proton.Session(self.app)
        with mock.patch.object(proton.acrlauncher, 'running', return_value=True) as open_, mock.patch('tkinter.messagebox.showinfo') as say:
            s.leave()
            for _n in range(3):
                self.run_one()
            say.assert_called_once()
            self.assertIn('ACR Launcher', say.call_args.args[1])
            self.app.quit.assert_not_called()
            open_.return_value = False
            self.run_one()
            self.app.quit.assert_called_once_with(ask=False)

    def test_after_the_game_acr_launcher_is_left_alone(self):
        s = proton.Session(self.app)
        with mock.patch.object(proton.acrlauncher, 'running', return_value=True), mock.patch('tkinter.messagebox.showinfo') as say:
            s.leave(0)
            self.run_one()
        say.assert_not_called()
        self.app.quit.assert_called_once()

    def test_an_old_launch_is_not_this_one(self):
        proton.said_launch(True, now=1000)
        self.assertIsNone(proton.last_launch(now=1000 + proton.LAUNCH_KEEP_S + 1))

    def test_opened_by_the_game_it_closes_with_it(self):
        s = proton.Session(self.app)
        s.since = 0
        self.assertFalse(s.gone(False, 10))                       # (the game still coming up)
        self.assertFalse(s.gone(True, 20))
        self.assertFalse(s.gone(False, 20 + proton.GAME_GONE_S))
        self.assertTrue(s.gone(False, 21 + proton.GAME_GONE_S))
        with mock.patch.object(s, 'gone', return_value=True), mock.patch.object(saveslot, 'game_running', return_value=False):
            self.app.downloads.current.return_value = ('x', '', 0.5, 0)
            s.tick()
            self.app.quit.assert_not_called()                     # (a download under way: first that)
            self.app.downloads.current.return_value = None
            self.run_one()
            self.run_one()
        self.app.quit.assert_called_once()

    def test_the_exe_for_the_mod(self):
        self.assertTrue(proton.write_start(os.path.join(self.d.name, 'ACR-Daily.exe')))
        with open(os.path.join(self.d.name, proton.START_FILE)) as f:
            self.assertTrue(f.read().endswith('ACR-Daily.exe\n'))


if __name__ == '__main__':
    unittest.main()
