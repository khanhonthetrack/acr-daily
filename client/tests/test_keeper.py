"""Linux: the first ACR-Daily.exe waits for the app, its updates included (keeper.py)."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from acr_daily import keeper, updater


class Keeper(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.exe = os.path.join(self.d.name, 'ACR-Daily.exe')
        self.write('ACR-Daily.exe', 'old')
        env = {k: v for k, v in os.environ.items() if k != keeper.KEPT}
        for p in (mock.patch.object(sys, 'frozen', True, create=True), mock.patch.object(sys, 'executable', self.exe),
                  mock.patch.object(sys, 'argv', [self.exe]), mock.patch.object(keeper, 'wine', lambda: True),
                  mock.patch.dict(os.environ, env, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def write(self, name, text):
        p = os.path.join(self.d.name, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.d.name, name)) as f:
            return f.read()

    def test_only_the_first_app_on_linux(self):
        self.assertTrue(keeper.wanted())
        for flag in ('--with-game', '--updated', '--restarted', '--rebuild-lists'):
            with mock.patch.object(sys, 'argv', [self.exe, flag]):
                self.assertFalse(keeper.wanted(), flag)
        with mock.patch.dict(os.environ, {keeper.KEPT: '1'}):
            self.assertFalse(keeper.wanted())
        with mock.patch.object(keeper, 'wine', lambda: False):
            self.assertFalse(keeper.wanted())
        with mock.patch.object(sys, 'frozen', False):
            self.assertFalse(keeper.wanted())

    def test_waits_for_all_that_came_from_the_app(self):
        job, popen, slept = mock.Mock(others=mock.Mock(side_effect=[['app'], ['app', 'setup'], ['app'], []])), mock.Mock(), []
        self.assertTrue(keeper.run(job, popen, slept.append))
        self.assertEqual(popen.call_args[0][0], [self.exe])
        self.assertEqual(popen.call_args[1]['env'][keeper.KEPT], '1')
        self.assertEqual(len(slept), 3)
        popen.return_value.wait.assert_called_once()

    def test_only_acr_dailys_own_programs_are_waited_for(self):
        t = 'C:\\users\\steamuser\\Temp\\'
        for p in ('C:\\ACR Daily\\ACR-Daily.exe', t + 'ACR-Daily-Setup-update.exe', t + 'is-1.tmp\\ACR-Daily-Setup-update.tmp'):
            self.assertTrue(keeper.counts(p), p)
        for p in ('C:\\windows\\system32\\explorer.exe', 'C:\\ACR Daily\\Stage Manager.exe', '', None):
            self.assertFalse(keeper.counts(p), p)

    def test_no_keeper_then_it_is_the_app(self):
        self.assertFalse(keeper.run(mock.Mock(), mock.Mock(side_effect=OSError)))
        with mock.patch.object(keeper, 'Job', side_effect=OSError):
            self.assertFalse(keeper.run(popen=mock.Mock()))

    def test_the_old_exe_back_when_the_installer_ends_half_way(self):
        def update(*a, **k):
            keeper.make_way(self.exe)
            os.remove(self.exe)                                   # (the installer ended right there)
            return mock.Mock()
        self.assertTrue(keeper.run(mock.Mock(others=lambda: []), update))
        self.assertEqual(self.read('ACR-Daily.exe'), 'old')

    def test_two_updates_under_one_keeper(self):
        self.write('_internal.old/a.dll', 'older')
        self.write('ACR-Daily.exe.old', 'older')
        with mock.patch.dict(os.environ, {keeper.KEPT: '1'}), mock.patch.object(updater.subprocess, 'Popen') as popen:
            updater.run_setup('setup.exe')
        popen.assert_called_once()
        self.assertEqual(self.read('ACR-Daily.exe.old'), 'old')
        self.assertEqual(self.read('ACR-Daily.exe'), 'old')       # (one to start all the while)
        self.assertFalse(os.path.exists(os.path.join(self.d.name, '_internal.old')))
        self.write('ACR-Daily.exe', 'new')
        self.write('_internal/a.dll', 'new')
        self.write('ACR-Daily.exe.new', 'half')
        updater.cleanup_old()
        self.assertEqual(sorted(os.listdir(self.d.name)), ['ACR-Daily.exe', '_internal'])

    def test_two_updates_of_the_one_file_exe(self):
        self.write('ACR-Daily.exe.old', 'older')
        self.write('ACR-Daily.exe.new', 'new')
        with mock.patch.dict(os.environ, {keeper.KEPT: '1'}), mock.patch.object(updater.subprocess, 'Popen'), \
                mock.patch.object(updater, '_remove'):               # (Wine doesn't let it be deleted)
            updater.install_and_restart(self.exe + '.new')
        self.assertEqual((self.read('ACR-Daily.exe'), self.read('ACR-Daily.exe.old')), ('new', 'old'))

    def test_a_setup_that_cannot_start(self):
        with mock.patch.dict(os.environ, {keeper.KEPT: '1'}), \
                mock.patch.object(updater.subprocess, 'Popen', side_effect=OSError('no')):
            self.assertRaises(updater.UpdateError, updater.run_setup, 'setup.exe')
        self.assertEqual(self.read('ACR-Daily.exe'), 'old')

    def test_without_a_keeper_the_exe_stays(self):
        with mock.patch.object(updater.subprocess, 'Popen'):
            updater.run_setup('setup.exe')
        self.assertEqual(self.read('ACR-Daily.exe'), 'old')


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Real(unittest.TestCase):
    def test_a_real_job(self):
        code = ("import subprocess, sys; sys.path.insert(0, %r)\nfrom acr_daily import keeper\n"
                "keeper.counts = lambda p: (p or '').lower().endswith('python.exe')\nj = keeper.Job(); a = len(j.others())\n"
                "p = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE)\nb = len(j.others())\n"
                "p.communicate(b'x'); print(a, b > 0, len(j.others()))\n" % os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=40)
        self.assertEqual(r.stdout.split(), ['0', 'True', '0'], r.stderr)


if __name__ == '__main__':
    unittest.main()
