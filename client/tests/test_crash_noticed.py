"""The game gone while a DRIVE was being set up in it (issue #182), and the app gone by itself while the game ran on (#209)."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from acr_daily import app as app_mod, gamelog, ingamedrive as d, modhealth, modinstall, saveslot, settings  # noqa: E402


class GameGone(unittest.TestCase):
    def drives(self, running):
        got = []
        ds = d.Drives()
        ds.send(5, lambda: got.append('ok'), got.append, now=0)
        ds.answer('5 step rules', now=1)
        with mock.patch.object(saveslot, 'game_running', side_effect=running):
            for t in (2, 3.5, 4, 5, 6, 31.5):
                ds.check(now=t)
        return got

    def test_said_at_once_with_its_step(self):
        got = self.drives([False] * 9)
        self.assertEqual(got, ['game closed (rules)'])
        self.assertEqual(d.why_words(got[0]), d.WHY['game closed'])

    def test_a_game_only_slow_waits_as_before(self):
        self.assertEqual(self.drives([True] * 9), ['no answer'])

    def test_the_other_mods_are_named(self):
        with mock.patch.object(modinstall, 'game_dir', return_value='G'), mock.patch.object(app_mod.waiting, 'note'), \
                mock.patch.object(modhealth, 'containers', return_value={('G', n): {} for n in ('b_P', 'A_P', 'c', 'd', 'e', 'f', 'g')}):
            words = app_mod.App._other_mods_words(None)
            self.assertIn('A_P, b_P, c, d, e, f …', words)
        with mock.patch.object(modinstall, 'game_dir', return_value=None):
            self.assertEqual(app_mod.App._other_mods_words(None), '')


class AppGone(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(settings, 'DIR', self.dir.name)
        p.start()
        self.addCleanup(p.stop)
        os.makedirs(os.path.join(self.dir.name, 'logs'))
        self.now = time.time()

    def files(self, crash, alive=60):
        with open(os.path.join(self.dir.name, 'logs', 'crash.txt'), 'w', encoding='utf-8') as f:
            f.write(crash)
        p = os.path.join(self.dir.name, 'ingame-app.txt')
        open(p, 'w').close()
        os.utime(p, (self.now - alive, self.now - alive))

    def gone(self, up=9999, game=True, version='0.2.36'):
        return gamelog.vanished(self.now, up, game, version)

    START, CLOSED = '\n== 0.2.36 started 2026-12-29 10:05:37 (pid 1)\n', '== closed 2026-12-29 10:09:00 (pid 1)\n'

    def test_gone_by_itself(self):
        self.files(self.START + self.CLOSED + self.START)
        self.assertAlmostEqual(self.gone(), self.now - 60, delta=1)

    def test_with_a_crash_stack_after_the_start(self):
        self.files(self.START + 'Windows fatal exception: access violation\n  File "x.py", line 3 in y\n')
        self.assertTrue(self.gone())

    def test_nothing_to_ask(self):
        self.assertIsNone(self.gone())                       # (the first start ever: no files)
        self.files(self.START + self.CLOSED)
        self.assertIsNone(self.gone())                       # closed by the driver
        self.files(self.START)
        self.assertIsNone(self.gone(up=30))                  # Windows started since: the PC went down
        self.assertIsNone(self.gone(game=False))             # the game gone too
        self.files(self.START, alive=3 * 3600)
        self.assertIsNone(self.gone())                       # long ago

    def test_a_newer_version_put_in_is_no_crash(self):
        """Reports #834 (0.2.28 to 0.2.39) and #839 (0.2.38 to 0.2.40): the driver ran the new version's file, the old one ended."""
        self.files(self.START + self.CLOSED + self.START)
        self.assertIsNone(self.gone(version='0.2.39'))
        self.assertTrue(self.gone(version='0.2.36'))


class NoWindowYet(unittest.TestCase):
    def test_a_start_that_stands_still_leaves_its_stack(self):
        import faulthandler
        was = faulthandler.is_enabled()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(settings, 'DIR', d), \
                mock.patch.object(app_mod, '_crash_file', None), mock.patch.object(app_mod, 'START_HANG_S', 0.2):
            try:
                app_mod.record_crashes()
                time.sleep(0.6)
            finally:
                faulthandler.cancel_dump_traceback_later()
                faulthandler.disable()
                if was:
                    faulthandler.enable()
                app_mod._crash_file.close()
            with open(os.path.join(d, 'logs', 'crash.txt'), encoding='utf-8') as f:
                text = f.read()
        self.assertEqual(text.count('Timeout ('), 1, text)
        self.assertIn('test_a_start_that_stands_still_leaves_its_stack', text)


class WindowStoodStill(unittest.TestCase):
    """What the app was at when its window stood still (issue #209, report #832)."""

    def test_written_with_its_stack_and_how_long(self):
        import faulthandler
        now, later = [100.0], []
        root = mock.Mock()
        root.after = lambda _ms, f: later.append(f)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'crash.txt')
            with open(p, 'w', encoding='utf-8') as f, mock.patch.object(app_mod, '_crash_file', f), \
                    mock.patch.object(app_mod, 'HANG_S', 0.2):
                app_mod.watch_hang(root, lambda: now[0])
                time.sleep(0.6)                              # (the window doesn't tick)
                now[0] += 31
                later.pop()()
                faulthandler.cancel_dump_traceback_later()
                now[0] += 0.1
                later.pop()()                                # (in time: nothing more)
                app_mod.record_closed()
                time.sleep(0.4)
            with open(p, encoding='utf-8') as f:
                text = f.read()
        self.assertEqual(text.count('Timeout ('), 1, text)
        self.assertIn('test_written_with_its_stack_and_how_long', text)
        self.assertIn('== the window stood still for 31 s', text)
        self.assertLess(text.index('stood still'), text.index('== closed'))


if __name__ == '__main__':
    unittest.main()
