"""The app started while the stage lists are being made (startwait.py, issue #230): one copy waits and shows it, any other
brings its window up and quits; a start that didn't become the app writes nothing into crash.txt (#209)."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import app as app_mod, joys, rebuild, single, startwait  # noqa: E402


class FakeWindow:
    def __init__(self, closed_after=None):
        self.pauses, self.closed, self.closed_after = 0, 0, closed_after

    def pause(self, _s):
        self.pauses += 1
        if self.closed_after is not None and self.pauses > self.closed_after:
            raise startwait.Closed()

    def close(self):
        self.closed += 1


def acquire(free_after):
    """single.acquire for a copy that gets it once it has paused so often."""
    def go(wait_s=0.0, sleep=None):
        for _i in range(free_after):
            if not wait_s:
                return False
            sleep(0.25)
        return True
    return go


class Waits(unittest.TestCase):
    def setUp(self):
        for n, v in (('hold', mock.Mock(return_value=7)), ('let_go', mock.Mock())):
            p = mock.patch.object(single, n, v)
            p.start()
            self.addCleanup(p.stop)

    def test_nobody_there_no_window(self):
        w = FakeWindow()
        self.assertIs(startwait.wait(9, w, acquire(0)), True)
        self.assertEqual((w.pauses, single.hold.call_count), (0, 0))

    def test_waits_with_its_window_then_opens(self):
        w = FakeWindow()
        self.assertIs(startwait.wait(9, w, acquire(3)), True)
        self.assertEqual((w.pauses, w.closed), (3, 1))
        single.let_go.assert_called_once_with(7)

    def test_only_one_waits(self):
        single.hold.return_value = None
        w = FakeWindow()
        with mock.patch.object(startwait, 'show') as show:
            self.assertIsNone(startwait.wait(9, w, acquire(3)))
        show.assert_called_once_with()
        self.assertEqual(w.pauses, 0)

    def test_the_window_closed_calls_the_start_off(self):
        w = FakeWindow(closed_after=1)
        self.assertIsNone(startwait.wait(9, w, acquire(5)))
        single.let_go.assert_called_once_with(7)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows')
    def test_windows_own_names(self):
        mock.patch.stopall()
        a = single.hold(startwait.NAME + '.Test')
        self.assertTrue(a)
        self.assertIsNone(single.hold(startwait.NAME + '.Test'))
        single.let_go(a)
        b = single.hold(startwait.NAME + '.Test')
        self.assertTrue(b)
        single.let_go(b)


class SecondCopy(unittest.TestCase):
    def run_main(self, made, mine):
        with mock.patch.object(sys, 'argv', ['x']), mock.patch.object(rebuild, 'being_made', return_value=made), \
                mock.patch.object(startwait, 'wait', return_value=mine), mock.patch.object(single, 'acquire', return_value=mine), \
                mock.patch.object(single, 'tell_running') as tell, mock.patch.object(app_mod, 'record_crashes') as rec:
            app_mod.main()
        return tell.call_count, rec.call_count

    def test_writes_no_start_and_says_why(self):
        self.assertEqual(self.run_main(False, False), (1, 0))
        self.assertEqual(self.run_main(True, False), (1, 0))

    def test_another_one_waits_already_quits_without_a_word(self):
        self.assertEqual(self.run_main(True, None), (0, 0))


class Gone(unittest.TestCase):
    def test_how_the_app_ended_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'crash.txt')
            with open(p, 'w', encoding='utf-8') as f:
                f.write('\n== 0.2.37 started 2026-12-30 01:00:00 (pid 5)\n== closed 2026-12-30 01:10:00 (pid 5)\n'
                        '\n== 0.2.37 started 2026-12-30 02:00:00 (pid 6)\n')
            self.assertFalse(joys.note_end(5, 0, d), 'closed as usual')
            self.assertFalse(joys.note_end(77, 1, d), 'not one that wrote its start')
            self.assertTrue(joys.note_end(6, 0xC0000374 - 2 ** 32, d))
            with open(p, encoding='utf-8') as f:
                self.assertRegex(f.read(), r'== gone \S+ \S+ \(pid 6\): exit code 0xC0000374\n$')
            self.assertFalse(joys.note_end(6, 1, d + 'x'))


if __name__ == '__main__':
    unittest.main()
