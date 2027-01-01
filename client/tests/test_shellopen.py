"""Something opened from a button's click never runs on the window's thread (shellopen.py; report #850: PLAY ended the app)."""
import os
import threading
import time
import unittest
import webbrowser
from unittest import mock

from acr_daily import shellopen


class OffTheWindow(unittest.TestCase):
    def test_on_a_thread_of_its_own_and_its_error_raised(self):
        seen = []
        f = shellopen.off_window(lambda *a: seen.append((a, threading.current_thread())))
        f('steam://rungameid/1', 'open')
        self.assertEqual(seen[0][0], ('steam://rungameid/1', 'open'))
        self.assertIsNot(seen[0][1], threading.main_thread())

        def no(*a):
            raise OSError('no handler')
        with self.assertRaises(OSError):
            shellopen.off_window(no)('x')

    def test_a_slow_one_never_holds_the_window(self):
        go = threading.Event()
        t = time.monotonic()
        shellopen.off_window(lambda *a: go.wait(5), wait_s=0.05)('x')
        self.assertLess(time.monotonic() - t, 2)
        go.set()

    def test_installed_once_links_too(self):
        real = mock.Mock(off_window=False)
        with mock.patch.object(os, 'startfile', real, create=True):
            shellopen.install()
            f = os.startfile
            self.assertIsNot(f, real)
            shellopen.install()
            self.assertIs(os.startfile, f)
            if hasattr(webbrowser, 'WindowsDefault'):
                webbrowser.WindowsDefault().open('https://acrdaily.com')
                real.assert_called_once()
        with mock.patch.object(shellopen, 'os', mock.Mock(spec=[])):
            shellopen.install()                                # (Linux: nothing there, nothing done)


if __name__ == '__main__':
    unittest.main()
