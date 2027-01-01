"""The game mod gone silent while the game runs (issue #253): said once, its log kept."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import modsilence  # noqa: E402


class Silence(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        ue = os.path.join(d.name, 'game', 'ue4ss')
        os.makedirs(ue)
        with open(os.path.join(ue, 'UE4SS.log'), 'w') as f:
            f.write('first\nthe last line\n')
        self.t, self.alive, self.running, self.started = 1000.0, True, True, time.time() - 3600
        self.notes = []
        for p in (mock.patch.object(modsilence.settings, 'DIR', d.name),
                  mock.patch.object(modsilence.saveslot, 'game_running', lambda: self.running),
                  mock.patch.object(modsilence.saveslot, 'game_started_at', lambda: self.started),
                  mock.patch.object(modsilence.gamelog, 'game_exe', lambda: os.path.join(d.name, 'game', 'acr.exe')),
                  mock.patch.object(modsilence.waiting, 'note', self.notes.append)):
            p.start()
            self.addCleanup(p.stop)
        self.app = mock.Mock()
        self.app.want_game_mod.return_value = True
        self.app._pulse.return_value.alive.side_effect = lambda: self.alive
        self.w = modsilence.Watch(self.app, clock=lambda: self.t)

    def after(self, s):
        self.t += s
        return self.w.look()

    def test_said_once_over_the_game_and_the_log_kept(self):
        self.assertIsNone(self.after(5))
        self.alive = False
        self.assertIsNone(self.after(5))
        self.assertIsNone(self.after(modsilence.SILENT_S - 5), 'a loading screen')
        self.assertEqual(self.after(10), 'silent')
        self.assertIsNone(self.after(60), 'once')
        self.app._notify.assert_called_once()
        self.assertEqual(self.app._notify.call_args[1], {'over_game': True})
        self.assertEqual(modsilence.kept_lines()[1:], ['first', 'the last line'])
        self.assertIn('its log kept', self.notes[0])
        self.alive = True
        self.assertEqual(self.after(5), 'back')
        self.alive = False
        self.after(5)
        self.assertEqual(self.after(modsilence.SILENT_S + 1), 'silent', 'another time: said again')

    def test_a_loading_screen_says_nothing(self):
        for _ in range(4):
            self.alive = False
            self.after(5)
            self.assertIsNone(self.after(30))
            self.alive = True
            self.assertIsNone(self.after(5))
        self.app._notify.assert_not_called()

    def test_not_while_the_game_starts_or_without_it(self):
        self.alive, self.started = False, time.time() - 20
        self.after(5)
        self.assertIsNone(self.after(100))
        self.started, self.running = time.time() - 3600, False
        self.assertIsNone(self.after(100))
        self.running = True
        self.assertIsNone(self.after(5), 'counted from now on')
        self.app._notify.assert_not_called()

    def test_only_the_newest_logs(self):
        for i in range(modsilence.KEPT + 3):
            modsilence.keep_log(modsilence.gamelog.game_exe(), now=1.8e9 + i * 60)
        self.assertEqual(len(os.listdir(os.path.join(self.dir, 'logs'))), modsilence.KEPT)
        self.assertIsNone(modsilence.keep_log(os.path.join(self.dir, 'nowhere', 'acr.exe')))


if __name__ == '__main__':
    unittest.main()
