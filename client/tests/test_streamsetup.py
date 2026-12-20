"""Phone streaming set up on this PC (streamsetup.py): where each part stands (Tailscale, Sunshine's ACR Daily app, the
virtual screen's sizes), the makers' downloads found and checked (GitHub's SHA-256, a code signature), a driver zip
unpacked safely, the set-up's flow (the permission refused: nothing changed; nothing to install: no permission asked),
and the phone's screen size kept by the link. Nothing is downloaded, installed or run here."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import phonelink, streamsetup  # noqa: E402


class Answer(io.BytesIO):
    def __init__(self, data, url='', headers=None):
        super().__init__(data)
        self._url = url
        self.headers = headers or {}

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def ran(stdout):
    return lambda args, **kw: subprocess.CompletedProcess(args, 0, stdout=stdout, stderr='')


class Where(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_tailscale(self):
        exe = os.path.join(self.d, 'tailscale.exe')
        self.assertFalse(streamsetup.tailscale_state(exe)[0])          # (not installed)
        open(exe, 'w').close()
        up = json.dumps({'BackendState': 'Running', 'Self': {'DNSName': 'desktop-ki2msl3.tail326c47.ts.net.',
                                                             'TailscaleIPs': ['100.80.51.121', 'fd7a::1']}})
        ok, words, who = streamsetup.tailscale_state(exe, ran(up))
        self.assertTrue(ok)
        self.assertEqual(who, ('desktop-ki2msl3', '100.80.51.121'))
        self.assertIn('100.80.51.121', words)
        ok, words, _who = streamsetup.tailscale_state(exe, ran(json.dumps({'BackendState': 'NeedsLogin'})))
        self.assertFalse(ok)
        self.assertIn('not signed in', words)

    def test_sunshines_acr_daily_app(self):
        exe = r'C:\Users\x\AppData\Local\Programs\ACR Daily\ACR-Daily.exe'
        self.assertFalse(streamsetup.app_state(self.d, exe)[0])
        apps = {'apps': [{'name': 'Desktop'}, {'name': 'ACR Daily', 'cmd': '"%s" --phone' % exe}]}
        with open(os.path.join(self.d, 'apps.json'), 'w') as f:
            json.dump(apps, f)
        with open(os.path.join(self.d, 'sunshine.conf'), 'w') as f:
            f.write('gamepad = x360\noutput_name = {9acd}\ndd_configuration_option = ensure_only_display\n')
        ok, words = streamsetup.app_state(self.d, exe)
        self.assertFalse(ok)                                              # (no DRIVE with the stream: SS1, SS2)
        self.assertIn('straight to the stage', words)
        apps['apps'] += [{'name': 'ACR Daily SS%d' % n, 'cmd': '"%s" --phone --drive %d' % (exe, n)} for n in (1, 2)]
        with open(os.path.join(self.d, 'apps.json'), 'w') as f:
            json.dump(apps, f)
        self.assertTrue(streamsetup.app_state(self.d, exe)[0])
        self.assertFalse(streamsetup.app_state(self.d, r'D:\other\ACR-Daily.exe')[0])   # (another copy's)
        self.assertEqual(streamsetup.read_conf(os.path.join(self.d, 'sunshine.conf'))['output_name'], '{9acd}')
        ok, words = streamsetup.app_state(self.d, exe, '2340x1080')      # (the phone's size: whatever Moonlight asks)
        self.assertFalse(ok)
        self.assertIn('2340x1080', words)
        with open(os.path.join(self.d, 'sunshine.conf'), 'a') as f:
            f.write('dd_resolution_option = manual\ndd_manual_resolution = 2340x1080\n')
        self.assertTrue(streamsetup.app_state(self.d, exe, '2340x1080')[0])
        with open(os.path.join(self.d, 'sunshine.conf'), 'w') as f:
            f.write('output_name = {9acd}\n')
        self.assertFalse(streamsetup.app_state(self.d, exe)[0])          # (the stream not on the virtual screen yet)

    def test_the_virtual_screens_sizes(self):
        template = ("<vdd_settings>\n<monitors><count>1</count></monitors>\n<resolutions>\n<resolution><width>800</width>"
                    "<height>600</height></resolution>\n</resolutions>\n<colour/>\n</vdd_settings>")
        xml = streamsetup.vdd_xml(template, '1080x2340')
        self.assertNotIn('<width>800</width>', xml)
        self.assertIn('<colour/>', xml)                                   # (the driver's other settings kept)
        first = xml.index('<width>2340</width>')
        self.assertLess(first, xml.index('<width>1920</width>'))          # (the phone's own first)
        self.assertEqual(xml.count('<width>2340</width>\n            <height>1080</height>'), 1)   # (once: not twice)
        path = os.path.join(self.d, 'vdd.xml')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(xml)
        self.assertTrue(streamsetup.vdd_has('2340x1080', path))
        self.assertFalse(streamsetup.vdd_has('9999x1080', path))
        self.assertIn('<resolutions>', streamsetup.vdd_xml('<vdd_settings>\n</vdd_settings>'))


class Downloads(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_the_makers_latest_release(self):
        rel = {'tag_name': 'v2026.914', 'assets': [
            {'name': 'Sunshine-Windows-ARM64-installer.msi', 'browser_download_url': 'https://x/arm', 'size': 1},
            {'name': 'Sunshine-Windows-AMD64-installer.msi', 'browser_download_url': 'https://x/amd', 'size': 32,
             'digest': 'sha256:abc'}]}
        a = streamsetup.release_asset('sunshine', lambda req, timeout=None: Answer(json.dumps(rel).encode()))
        self.assertEqual((a['url'], a['sha256'], a['size']), ('https://x/amd', 'abc', 32))
        with self.assertRaises(streamsetup.SetupError):
            streamsetup.release_asset('gamepad', lambda req, timeout=None: Answer(json.dumps(rel).encode()))

    def test_tailscales_latest_link(self):
        a = streamsetup.tailscale_asset(lambda req, timeout=None: Answer(
            b'', 'https://pkgs.tailscale.com/stable/tailscale-setup-1.106.6-amd64.msi', {'Content-Length': '31000000'}))
        self.assertEqual((a['name'], a['size']), ('tailscale-setup-1.106.6-amd64.msi', 31000000))

    def test_a_download_is_the_file_its_maker_published(self):
        data = b'an installer'
        good = {'name': 'x.msi', 'url': 'https://x/x.msi', 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        seen = []
        path = streamsetup.download(good, self.d, lambda got, total: seen.append((got, total)),
                                    lambda req, timeout=None: Answer(data, headers={'Content-Length': str(len(data))}))
        with open(path, 'rb') as f:
            self.assertEqual(f.read(), data)
        self.assertEqual(seen[-1], (len(data), len(data)))
        bad = dict(good, name='y.msi', sha256='0' * 64)
        with self.assertRaises(streamsetup.SetupError):
            streamsetup.download(bad, self.d, None, lambda req, timeout=None: Answer(data))
        self.assertEqual(sorted(os.listdir(self.d)), ['x.msi'])            # (nothing of the bad one left)

    def test_signed_by_its_maker(self):
        ok = ran(json.dumps({'ok': True, 'who': 'CN="Nefarius Software Solutions e.U.", O=...'}))
        streamsetup.check_signed('gamepad', 'C:\\x.exe', ok)
        for who in (json.dumps({'ok': True, 'who': 'CN=Someone Else'}), json.dumps({'ok': False, 'who': 'CN=Nefarius'})):
            with self.assertRaises(streamsetup.SetupError):
                streamsetup.check_signed('gamepad', 'C:\\x.exe', ran(who))

    def test_a_signature_windows_could_not_check_is_said_so(self):
        """19 Dec 2026, the user's PC: Windows PowerShell loaded PowerShell 7's security module and failed; it was told
        as "not signed by its maker"."""
        failed = lambda args, **kw: subprocess.CompletedProcess(args, 0, stdout='{"who":"","ok":false}', stderr='')  # noqa: E731
        with self.assertRaises(streamsetup.SetupError):
            streamsetup.check_signed('gamepad', 'C:\\x.exe', failed)
        broken = lambda args, **kw: subprocess.CompletedProcess(args, 1, stdout='', stderr="Get-AuthenticodeSignature : could not be loaded")  # noqa: E731
        with self.assertRaises(streamsetup.SetupError) as e:
            streamsetup.check_signed('gamepad', 'C:\\x.exe', broken)
        self.assertIn('could not check', str(e.exception))
        with mock.patch.dict(os.environ, {'PSModulePath': r'C:\Program Files\PowerShell\7\Modules'}):
            env = streamsetup.ps_env()
        paths = [v for k, v in env.items() if k.upper() == 'PSMODULEPATH']
        self.assertEqual(len(paths), 1)
        self.assertNotIn('PowerShell\\7', paths[0])
        self.assertIn('WindowsPowerShell', paths[0])

    def test_the_driver_zip_unpacked_safely(self):
        z = os.path.join(self.d, 'vdd.zip')
        with zipfile.ZipFile(z, 'w') as f:
            f.writestr('VirtualDisplayDriver/MttVDD.inf', 'inf')
            f.writestr('VirtualDisplayDriver/vdd_settings.xml', '<vdd_settings/>')
            f.writestr('../evil.dll', 'no')
            f.writestr('VirtualDisplayDriver/sub/../../evil2.dll', 'no')
        out = streamsetup.unzip_driver(z, self.d)
        self.assertEqual(sorted(os.listdir(out)), ['MttVDD.inf', 'vdd_settings.xml'])
        self.assertFalse(os.path.exists(os.path.join(self.d, '..', 'evil.dll')))
        z2 = os.path.join(self.d, 'empty.zip')
        with zipfile.ZipFile(z2, 'w') as f:
            f.writestr('readme.txt', 'x')
        with self.assertRaises(streamsetup.SetupError):
            streamsetup.unzip_driver(z2, os.path.join(self.d, 'b'))


class Root:
    def after(self, ms, fn, *a):
        fn(*a)


class Flow(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.saved = []
        self.app = types.SimpleNamespace(s={'phoneScreen': '2340x1080'}, root=Root(),
                                         save_settings=lambda: self.saved.append(1))
        for target, name, value in ((streamsetup.settings, 'DIR', self.d), (streamsetup, 'tailscale_state',
                                                                              lambda *a, **k: (True, 'ok', None)),
                                    (phonelink, 'start', lambda app: self.started.append(app))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.started = []

    def st(self, **missing):
        return {k: {'ok': k not in missing, 'words': ''} for k in streamsetup.STEPS}

    def test_only_the_link_missing_no_permission_asked(self):
        with mock.patch.object(streamsetup, 'run_elevated', side_effect=AssertionError('asked')):
            s = streamsetup.Setup(self.app, self.st(link=1))
            s._go()
        self.assertEqual(s.error, '')
        self.assertTrue(self.app.s['phoneLink'])
        self.assertEqual(self.started, [self.app])

    def test_permission_refused_nothing_changed(self):
        gets = []
        with mock.patch.object(streamsetup, 'release_asset', lambda key: {'name': 'v.exe', 'url': 'u', 'size': 6000000,
                                                                          'sha256': ''}), \
                mock.patch.object(streamsetup, 'download', lambda asset, folder, prog: gets.append(asset) or
                                  os.path.join(folder, 'v.exe')), \
                mock.patch.object(streamsetup, 'check_signed', lambda key, path: None), \
                mock.patch.object(streamsetup, 'run_elevated', return_value=False) as run:
            s = streamsetup.Setup(self.app, self.st(gamepad=1))
            s._go()
        self.assertEqual(len(gets), 1)
        run.assert_called_once()
        with open(run.call_args[0][1], encoding='utf-8') as f:
            params = json.load(f)
        self.assertTrue(params['gamepad'].endswith('v.exe'))
        self.assertIn('refused', s.error)
        self.assertNotIn('phoneLink', self.app.s)

    def test_sunshine_login_made_by_acr_daily_kept_once_set(self):
        logins = []

        def elevated(script, pfile):
            with open(pfile, encoding='utf-8') as f:
                p = json.load(f)
            with open(p['creds'], encoding='utf-8') as f:
                logins.append(json.load(f))
            with open(p['result'], 'w', encoding='utf-8') as f:
                json.dump({'login': 'ok', 'done': 'ok'}, f)
            return True
        kept = []
        with mock.patch.object(streamsetup, 'run_elevated', elevated), \
                mock.patch.object(phonelink, 'set_sunshine_login', lambda s, u, p: kept.append((u, p)) or True):
            s = streamsetup.Setup(self.app, self.st(login=1))           # (no window, nothing asked: made here)
            s._go()
        self.assertEqual(s.error, '')
        import base64
        user, password = base64.b64decode(logins[0]['u']).decode(), base64.b64decode(logins[0]['p']).decode()
        self.assertEqual(user, 'acrdaily')
        self.assertGreaterEqual(len(password), 30)
        self.assertRegex(password, r'^[A-Za-z0-9_-]+$')                       # (safe in the script's quotes)
        self.assertEqual(kept, [(user, password)])
        self.assertFalse(os.path.exists(os.path.join(self.d, streamsetup.SETUP_DIR, 'creds.json')))   # (never left)

    def test_login_not_kept_when_its_step_failed(self):
        def elevated(script, pfile):
            with open(pfile, encoding='utf-8') as f:
                p = json.load(f)
            with open(p['result'], 'w', encoding='utf-8') as f:
                json.dump({'login': 'failed: sunshine --creds stopped (1)', 'done': 'ok'}, f)
            return True
        kept = []
        with mock.patch.object(streamsetup, 'run_elevated', elevated), \
                mock.patch.object(phonelink, 'set_sunshine_login', lambda s, u, p: kept.append((u, p)) or True):
            s = streamsetup.Setup(self.app, self.st(login=1), make_login=lambda: ('acrdaily', 'x' * 32))
            s._go()
        self.assertEqual(kept, [])
        self.assertIn(streamsetup.NAMES['login'], s.words)

    def test_each_login_new(self):
        a, b = streamsetup.new_login(), streamsetup.new_login()
        self.assertNotEqual(a[1], b[1])

    def test_login_state(self):
        self.assertFalse(streamsetup.login_state(None, True)['ok'])
        self.assertTrue(streamsetup.login_state(('acrdaily', 'p'), True, check=lambda u, p: 'ok')['ok'])
        self.assertFalse(streamsetup.login_state(('acrdaily', 'p'), True, check=lambda u, p: 'wrong')['ok'])
        self.assertTrue(streamsetup.login_state(('acrdaily', 'p'), True, check=lambda u, p: 'off')['ok'])
        asked = []
        self.assertTrue(streamsetup.login_state(('acrdaily', 'p'), False, check=lambda u, p: asked.append(1))['ok'])
        self.assertEqual(asked, [])                                            # (Sunshine not running: not asked)

    def test_plan_says_the_old_login_goes(self):
        with mock.patch.object(streamsetup.os.path, 'exists', lambda p: p == streamsetup.SUNSHINE):
            notes = streamsetup.plan_notes(self.st(login=1))
        self.assertEqual(len(notes), 1)
        self.assertIn('stops working', notes[0])
        self.assertEqual(streamsetup.plan_notes(self.st(gamepad=1)), [])

    def test_the_apps_step_gets_the_dailies_and_the_phones_size(self):
        def elevated(script, pfile):
            with open(pfile, encoding='utf-8') as f:
                self.params = json.load(f)
            return True
        conf = os.path.join(self.d, 'conf')
        os.makedirs(conf)
        with open(os.path.join(conf, 'sunshine.conf'), 'w') as f:
            f.write('output_name = {9acd}\n')
        with mock.patch.object(streamsetup, 'run_elevated', elevated), \
                mock.patch.object(streamsetup, 'exe_path', lambda: r'C:\X\ACR-Daily.exe'), \
                mock.patch.object(streamsetup, 'SUNSHINE_CONF', conf):
            streamsetup.Setup(self.app, self.st(app=1))._go()
        p = self.params
        self.assertEqual(p['exe'], r'C:\X\ACR-Daily.exe')
        self.assertEqual(p['drives'], [{'slot': 1, 'name': 'ACR Daily SS1'}, {'slot': 2, 'name': 'ACR Daily SS2'}])
        self.assertEqual((p['phone'], p['outputName']), ('2340x1080', '{9acd}'))   # (the same screen: not looked for)

    @unittest.skipUnless(os.name == 'nt', 'Windows PowerShell')
    def test_the_apps_step_writes_sunshines_apps_and_screen(self):
        """The elevated script's app step itself, on a copy of Sunshine's config here (no service restarted)."""
        conf = os.path.join(self.d, 'conf')
        os.makedirs(conf)
        with open(os.path.join(conf, 'apps.json'), 'w', encoding='utf-8') as f:
            json.dump({'env': {}, 'apps': [{'name': 'Desktop'}, {'name': 'ACR Daily', 'cmd': 'old'},
                                           {'name': 'ACR Daily SS1', 'cmd': 'old'}]}, f)
        with open(os.path.join(conf, 'sunshine.conf'), 'w', encoding='ascii') as f:
            f.write('gamepad = xone\noutput_name = {9acd}\ndd_resolution_option = auto\nencoder = nvenc\n')
        script = streamsetup.ELEVATED.replace("$conf = Join-Path $env:ProgramFiles 'Sunshine\\config'", "$conf = '%s'" % conf)
        self.assertNotEqual(script, streamsetup.ELEVATED)
        script = script.replace('param([string]$Params)', 'param([string]$Params)\nfunction Restart-Service { }', 1)
        path = os.path.join(self.d, 's.ps1')
        with open(path, 'w', encoding='utf-8-sig') as f:
            f.write(script)
        exe = r'C:\X\ACR Daily\ACR-Daily.exe'
        pfile = os.path.join(self.d, 'p.json')
        result = os.path.join(self.d, 'result.json')
        with open(pfile, 'w', encoding='utf-8') as f:
            json.dump({'result': result, 'exe': exe, 'icon': '', 'phone': '2340x1080', 'outputName': '{9acd}',
                       'drives': [{'slot': 1, 'name': 'ACR Daily SS1'}, {'slot': 2, 'name': 'ACR Daily SS2'}]}, f)
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path,
                            '-Params', pfile], capture_output=True, text=True, timeout=120)
        with open(result, encoding='utf-8-sig') as f:
            self.assertEqual(json.load(f).get('app'), 'ok', r.stdout + r.stderr)
        with open(os.path.join(conf, 'apps.json'), encoding='utf-8-sig') as f:
            apps = json.load(f)['apps']
        self.assertEqual([a['name'] for a in apps], ['ACR Daily', 'ACR Daily SS1', 'ACR Daily SS2', 'Desktop'])
        self.assertEqual(apps[1]['cmd'], '"%s" --phone --drive 1' % exe)
        self.assertEqual(apps[2]['working-dir'], r'C:\X\ACR Daily')
        c = streamsetup.read_conf(os.path.join(conf, 'sunshine.conf'))
        self.assertEqual((c['dd_resolution_option'], c['dd_manual_resolution'], c['output_name'], c['encoder']),
                         ('manual', '2340x1080', '{9acd}', 'nvenc'))
        self.assertTrue(streamsetup.app_state(conf, exe, '2340x1080')[0])

    @unittest.skipUnless(os.name == 'nt', "Windows PowerShell's parser")
    def test_the_elevated_script_parses(self):
        path = os.path.join(self.d, 's.ps1')
        with open(path, 'w', encoding='utf-8-sig') as f:
            f.write(streamsetup.ELEVATED)
        ps = ("$e = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$null, [ref]$e); "
              "$e.Count") % path
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.stdout.strip(), '0', r.stdout + r.stderr)


class PhoneScreen(unittest.TestCase):
    def test_the_phone_says_its_size(self):
        saved = []
        app = types.SimpleNamespace(s={}, root=Root(), save_settings=lambda: saved.append(1))
        lk = phonelink.Link(app)
        lk.screen('1080x2340')
        self.assertEqual(app.s['phoneScreen'], '2340x1080')
        lk.screen('2340x1080')
        lk.screen('nonsense')
        self.assertEqual(len(saved), 1)


if __name__ == '__main__':
    unittest.main()
