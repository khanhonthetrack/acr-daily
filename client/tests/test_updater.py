"""The one-click update: download + checks + swap, against a local web server and a fake 'running exe'."""
import functools
import hashlib
import http.server
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from acr_daily import updater  # noqa: E402

NEW = b'MZ' + os.urandom(1_200_000)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class UpdaterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.web = tempfile.mkdtemp()
        with open(os.path.join(cls.web, 'ACR-Daily.exe'), 'wb') as f:
            f.write(NEW)
        with open(os.path.join(cls.web, 'ACR-Daily.exe.sha256'), 'w') as f:
            f.write(hashlib.sha256(NEW).hexdigest())
        with open(os.path.join(cls.web, 'bad.exe'), 'wb') as f:
            f.write(NEW)
        with open(os.path.join(cls.web, 'bad.exe.sha256'), 'w') as f:
            f.write('0' * 64)
        with open(os.path.join(cls.web, 'html.exe'), 'wb') as f:
            f.write(b'<html>' + b' ' * 1_200_000)
        with open(os.path.join(cls.web, 'html.exe.sha256'), 'w') as f:
            f.write(hashlib.sha256(b'<html>' + b' ' * 1_200_000).hexdigest())
        cls.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=cls.web))
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d/' % cls.httpd.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.exe = os.path.join(self.dir, 'ACR-Daily.exe')
        with open(self.exe, 'wb') as f:
            f.write(b'MZ old version')
        self.patches = [mock.patch.object(sys, 'frozen', True, create=True),
                        mock.patch.object(sys, 'executable', self.exe)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_download_checks_and_swaps(self):
        seen = []
        new = updater.download(self.base + 'ACR-Daily.exe', progress=seen.append)
        self.assertEqual(new, self.exe + '.new')
        self.assertTrue(seen and seen[-1] == 1.0)
        with mock.patch.object(updater.subprocess, 'Popen') as popen:
            updater.install_and_restart(new)
        with open(self.exe, 'rb') as f:
            self.assertEqual(f.read(), NEW)                      # new version in place
        with open(self.exe + '.old', 'rb') as f:
            self.assertEqual(f.read(), b'MZ old version')        # old one kept until the next start
        self.assertEqual(popen.call_args[0][0], [self.exe, '--updated'])   # and the new one started
        self.assertEqual(popen.call_args[1]['env']['PYINSTALLER_RESET_ENVIRONMENT'], '1')
        updater.cleanup_old()
        self.assertFalse(os.path.exists(self.exe + '.old'))

    def test_checksum_mismatch_is_refused(self):
        with self.assertRaisesRegex(updater.UpdateError, 'damaged'):
            updater.download(self.base + 'bad.exe')
        self.assertFalse(os.path.exists(self.exe + '.new'))

    def test_error_page_is_refused(self):
        with self.assertRaisesRegex(updater.UpdateError, 'not a Windows program'):
            updater.download(self.base + 'html.exe')

    def test_no_checksum_is_refused(self):
        with self.assertRaisesRegex(updater.UpdateError, 'checksum'):
            updater.download(self.base + 'missing.exe')

    def test_an_installer_still_open_doesnt_stop_the_next_update(self):
        # (issue #224: its message up, its own file in use: "no permission to write next to ACR-Daily.exe")
        for x in ('', '.sha256'):
            with open(os.path.join(self.web, 'ACR-Daily.exe' + x), 'rb') as f, open(os.path.join(self.web, 'ACR-Daily-Setup.exe' + x), 'wb') as g:
                g.write(f.read())
        temp = tempfile.mkdtemp()
        name = lambda n='': os.path.join(temp, 'ACR-Daily-Setup-update%s.exe' % n)      # noqa: E731
        with mock.patch.object(tempfile, 'gettempdir', return_value=temp):
            self.assertEqual(updater.download_setup(self.base + 'ACR-Daily.exe'), name())
            real = os.remove
            held = {name()}

            def remove(q):
                if q in held:
                    raise PermissionError(13, 'in use', q)
                real(q)
            with mock.patch.object(updater.os, 'remove', side_effect=remove):
                self.assertEqual(updater.download_setup(self.base + 'ACR-Daily.exe'), name('-2'))
                held |= {name('-2'), name('-3'), name('-4')}
                for n in ('-3', '-4'):
                    open(name(n), 'wb').close()
                with self.assertRaises(updater.UpdateError) as e:
                    updater.download_setup(self.base + 'ACR-Daily.exe')
                self.assertIn('still open', str(e.exception))
            self.assertEqual(updater.download_setup(self.base + 'ACR-Daily.exe'), name())
            self.assertEqual(os.listdir(temp), [os.path.basename(name())])               # (the others cleared away)

    def test_an_update_leaves_the_desktop_as_it_is(self):
        """The shortcut came back with every update, for everyone who had thrown it away (Discord, 31 Dec 2026)."""
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'installer.iss'), encoding='utf-8') as f:
            icons = [x for x in f.read().split('[Icons]')[1].split('[')[0].splitlines() if '{autodesktop}' in x]
        self.assertEqual(len(icons), 1)
        self.assertIn('Check: not IsUpdate', icons[0])

    def test_an_old_versions_folder_goes_once_nothing_has_it_open(self):
        d = os.path.dirname(updater.exe_path())
        for n in ('_internal.old', '_internal.old2', '_internal'):
            os.makedirs(os.path.join(d, n))
        with open(os.path.join(d, '_internal.old2', 'a.dll'), 'wb') as f:
            f.write(b'x')
        updater.cleanup_old()
        self.assertEqual([n for n in sorted(os.listdir(d)) if n.startswith('_internal')], ['_internal'])

    def test_failed_swap_puts_the_old_version_back(self):
        new = updater.download(self.base + 'ACR-Daily.exe')
        real = os.replace

        def fail_second(a, b):
            if a == new:
                raise PermissionError('locked')
            return real(a, b)
        with mock.patch.object(updater.os, 'replace', side_effect=fail_second), \
                mock.patch.object(updater.subprocess, 'Popen') as popen:
            with self.assertRaises(updater.UpdateError):
                updater.install_and_restart(new)
        with open(self.exe, 'rb') as f:
            self.assertEqual(f.read(), b'MZ old version')
        popen.assert_not_called()

    def test_the_new_version_taken_by_an_antivirus(self):
        """Report #835: the download stood at "100 %" for good, its thread ended by an error nobody expected."""
        real = open

        def taken(p, mode='r', *a, **k):
            if p == self.exe + '.new' and mode == 'rb':
                os.remove(p)
            return real(p, mode, *a, **k)
        with mock.patch.object(updater, 'open', taken, create=True):
            with self.assertRaisesRegex(updater.UpdateError, 'antivirus'):
                updater.download(self.base + 'ACR-Daily.exe')
            with self.assertRaises(updater.UpdateError) as e:       # (its checksum wrong: no word of a false alarm)
                updater.download(self.base + 'bad.exe')
        self.assertNotIn('antivirus', str(e.exception))

    def test_a_new_version_that_may_not_start_leaves_the_old_one(self):
        new = updater.download(self.base + 'ACR-Daily.exe')
        no = OSError(22, 'contains a virus', None, 225)
        with mock.patch.object(updater.subprocess, 'Popen', side_effect=no):
            with self.assertRaisesRegex(updater.UpdateError, 'antivirus'):
                updater.install_and_restart(new)
            with open(self.exe, 'rb') as f:
                self.assertEqual(f.read(), b'MZ old version')
            self.assertRaises(updater.UpdateError, updater.run_setup, 'setup.exe')


if __name__ == '__main__':
    unittest.main()
