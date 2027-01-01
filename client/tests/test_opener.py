"""Things opened by Windows never on the window's own thread (report #850, issue #254), and a stray exit that doesn't end the app."""
import io
import os
import re
import sys
import threading
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))

from acr_daily import opener  # noqa: E402


class Opener(unittest.TestCase):
    def test_never_on_the_windows_thread(self):
        seen = []
        with mock.patch('acr_daily.opener.os.startfile', create=True, side_effect=lambda p: seen.append((p, threading.current_thread()))):
            opener.start('steam://rungameid/1')
            t = threading.Thread(target=opener.start, args=('folder',), name='asker')
            t.start()
            t.join()
        self.assertEqual([p for p, _t in seen], ['steam://rungameid/1', 'folder'])
        self.assertIsNot(seen[0][1], threading.main_thread())
        self.assertEqual(seen[1][1].name, 'asker', 'from another thread: there')

    def test_what_goes_wrong_is_told_to_the_caller(self):
        with mock.patch('acr_daily.opener.os.startfile', create=True, side_effect=FileNotFoundError('no')):
            self.assertRaises(OSError, opener.start, 'nowhere')

    def test_a_slow_one_does_not_hold_the_window(self):
        gate = threading.Event()
        with mock.patch.object(opener, 'ERROR_S', 0.05), \
                mock.patch('acr_daily.opener.os.startfile', create=True, side_effect=lambda p: gate.wait(5)):
            opener.start('slow')                                   # (comes back while Windows is still at it)
            gate.set()

    def test_web_pages_go_the_same_way(self):
        with mock.patch.object(opener, 'start') as start:
            self.assertTrue(opener._Pages('x').open('https://acrdaily.com'))
            start.assert_called_once_with('https://acrdaily.com')
        with mock.patch.object(opener, 'start', side_effect=OSError):
            self.assertFalse(opener._Pages('x').open('https://acrdaily.com'), 'the next browser is tried')

    def test_nothing_else_calls_it_by_itself(self):
        d = os.path.join(HERE, '..', 'acr_daily')
        for n in sorted(os.listdir(d)):
            if n.endswith('.py') and n != 'opener.py':
                with open(os.path.join(d, n), encoding='utf-8') as f:
                    self.assertIsNone(re.search(r'os\.startfile\(', f.read()), n)


class StrayExit(unittest.TestCase):
    class Root:
        def __init__(self, exits):
            self.exits, self.runs = exits, 0

        def protocol(self, name, fn):
            self.asked = fn

        def mainloop(self):
            self.runs += 1
            if self.runs <= self.exits:
                raise SystemExit(0)

    def run_it(self, exits):
        from acr_daily import app
        out, r = io.StringIO(), self.Root(exits)
        with mock.patch.object(app, '_crash_file', out, create=True):
            try:
                app.run_window(r)
                ended = False
            except SystemExit:
                ended = True
            r.asked()
        return r.runs, ended, out.getvalue()

    def test_the_window_goes_on_and_says_where_it_came_from(self):
        runs, ended, text = self.run_it(1)
        self.assertEqual((runs, ended), (2, False))
        self.assertIn('an exit asked for inside the window, the app goes on', text)
        self.assertIn('raise SystemExit(0)', text)
        self.assertIn('== Windows asked the app to end ', text)

    def test_closed_as_usual_says_nothing(self):
        runs, ended, text = self.run_it(0)
        self.assertEqual((runs, ended, text.count('exit asked for')), (1, False, 0))

    def test_not_for_ever(self):
        from acr_daily import app
        runs, ended, _text = self.run_it(99)
        self.assertEqual((runs, ended), (app.EXITS_MAX + 1, True))


if __name__ == '__main__':
    unittest.main()
