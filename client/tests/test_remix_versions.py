"""A remixed stage is made again with another ACR Remixer version (remix.built / build / installed, 11 Dec 2026: ACR
DAILY's own build of the remixer makes another stage of the same name), and the backend of a bare download."""
import json
import os
import tempfile
import unittest
from unittest import mock

from acr_daily import remix, settings


class Own(unittest.TestCase):
    """The app's folder one of the test's own: the real one's remix\\state.json was written by these (29 Dec 2026)."""

    def setUp(self):
        self.p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        self.p.start()
        self.addCleanup(self.p.stop)


class Versions(Own):
    def made(self, name, version):
        d = os.path.join(remix.work_dir(), name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'layout.json'), 'w') as f:
            json.dump({'preview': [[i, 0] for i in range(20)], 'length_m': 1000}, f)
        with open(os.path.join(d, 'offset.json'), 'w') as f:
            json.dump({'offset': [0, 0, 0], **({'version': version} if version else {})}, f)
        return d

    def test_a_build_is_its_versions(self):
        self.made('SG1L5000Elatia', None)                    # (before the version was kept: some older one's)
        self.assertTrue(remix.built('SG1L5000Elatia'))
        self.assertIsNone(remix.built('SG1L5000Elatia', '0.4.5-acrd.1'))
        self.made('SG1L5000Elatia', '0.4.5-acrd.1')
        self.assertTrue(remix.built('SG1L5000Elatia', '0.4.5-acrd.1'))
        self.assertIsNone(remix.built('SG1L5000Elatia', '0.4.5-acrd.5'))

    def test_made_again_it_goes_into_the_game_again(self):
        game = tempfile.mkdtemp()
        os.makedirs(remix.mods(game))
        name = 'SG1L5000Elatia'
        open(os.path.join(remix.mods(game), remix.container(name) + '.utoc'), 'w').close()
        self.assertTrue(remix.installed(game, name))
        self.made(name, '0.4.5-acrd.5')

        def run(cmd, args, progress=None, **_k):
            out = args[args.index('--out') + 1]
            d = os.path.join(out, 'x')
            os.makedirs(d)
            open(os.path.join(d, remix.container(name) + '.utoc'), 'w').close()
            with open(os.path.join(d, 'layout.json'), 'w') as f:
                json.dump({'preview': [[i, 0] for i in range(20)]}, f)
            return ['placed at offset (1.0, 2.0, 3.0) m']
        with mock.patch.object(remix, '_run', side_effect=run) as r:
            remix.build({'name': name, 'level': 'GreeceS3Elatia', 'notes': '100 R1', 'version': '0.4.5-acrd.5'}, game, ['x'])
            r.assert_not_called()                             # (made already by that version)
            remix.build({'name': name, 'level': 'GreeceS3Elatia', 'notes': '100 R1', 'version': '0.4.5-acrd.1'}, game, ['x'])
            r.assert_called_once()
        self.assertTrue(remix.built(name, '0.4.5-acrd.1'))
        self.assertFalse(remix.installed(game, name), 'the game\'s copy is the older build')
        with mock.patch.object(remix, '_run', return_value=[]) as r, \
                mock.patch.object(remix, 'fetch', return_value=['acrd2']) as f, \
                mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch.object(remix, 'relist'), mock.patch.object(remix, 'save_guard'):
            remix.install(name, game, ['x'])
        self.assertTrue(remix.installed(game, name))
        # (put in by INSTALLER's remixer, whatever made it: an older one's merge broke the game's stage tables)
        f.assert_called_with(remix.INSTALLER)
        self.assertEqual(r.call_args.args[0], ['acrd2'])

    def test_put_in_by_the_installer_else_by_the_maker(self):
        game = tempfile.mkdtemp()
        os.makedirs(remix.mods(game))
        name = 'SG2L5000Elatia'
        self.made(name, '0.4.5-acrd.1')
        with mock.patch.object(remix, '_run', return_value=[]) as r, \
                mock.patch.object(remix, 'fetch', side_effect=remix.RemixError('backend', 'offline')), \
                mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch.object(remix, 'relist'), mock.patch.object(remix, 'save_guard'):
            remix.install(name, game, ['maker'])
            self.assertEqual(r.call_args.args[0], ['maker'], 'INSTALLER not to be had: the one that made it')
        self.assertIn(remix.INSTALLER, remix.VERSIONS)
        self.assertTrue(remix.VERSIONS[remix.INSTALLER].get('bare'))

    def test_a_bare_backend(self):
        import hashlib
        data = b'MZ' + b'\0' * 100
        remix.VERSIONS['9.9.9-t'] = {'url': 'https://example.invalid/x.exe', 'size': len(data),
                                     'sha256': hashlib.sha256(data).hexdigest(), 'bare': True}
        self.addCleanup(remix.VERSIONS.pop, '9.9.9-t')

        class R:
            def __init__(self):
                self.left = [data, b'']

            def read(self, n):
                return self.left.pop(0)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with mock.patch('urllib.request.urlopen', return_value=R()):
            cmd = remix.fetch('9.9.9-t')
        with open(cmd[0], 'rb') as f:
            self.assertEqual(f.read(), data)


if __name__ == '__main__':
    unittest.main()


class Relist(Own):
    """Our list made again only when it isn't the one for the game, and ACR Remixer's tables then made again from it
    (issue #140: written by its install from the list made before, they named stages taken out since, and the game
    crashed as it started)."""

    def go(self, need, have, stale, fail=False):
        from acr_daily import stagelist
        calls = []

        def build(game, tell=None):
            calls.append('build')
            if fail:
                raise stagelist.ListError('build', 'no')
        with mock.patch.object(stagelist, 'needed', return_value=need), \
                mock.patch.object(stagelist, 'present', return_value=have), \
                mock.patch.object(stagelist, 'stale', return_value=stale), \
                mock.patch.object(stagelist, 'build', build), \
                mock.patch.object(remix, 'refresh_tables', lambda game, force=False: calls.append('tables')):
            remix.relist('X:\\game')
        return calls

    def test_the_list_the_game_has_is_left_as_it_is(self):
        self.assertEqual(self.go(True, True, False), [])
        self.assertEqual(self.go(False, False, False), [])

    def test_made_again_then_the_remixers_tables(self):
        self.assertEqual(self.go(True, True, True), ['build', 'tables'])     # (made from other sets: a list of before)
        self.assertEqual(self.go(True, False, False), ['build', 'tables'])   # (needed, not there)
        self.assertEqual(self.go(False, True, False), ['build', 'tables'])   # (not needed: taken out)
        self.assertEqual(self.go(True, True, True, fail=True), ['build', 'tables'])   # (couldn't be made: out, so too)


class RefreshTables(Own):
    """ACR Remixer's menu tables made again after the app changed another set (remix.refresh_tables, 13 Dec 2026: a
    community stage just put in wasn't in the game's menu until the next remixed stage went in)."""

    def test_only_when_its_tables_are_in_the_game(self):
        game = tempfile.mkdtemp()
        runs = []
        with mock.patch.object(remix, 'installer', lambda cmd: ['remixer.exe']), \
                mock.patch.object(remix, '_run', lambda cmd, args, progress=None, timeout=1800: runs.append((cmd, args))):
            self.assertFalse(remix.refresh_tables(game))
            self.assertFalse(remix.refresh_tables(None))
            os.makedirs(remix.mods(game))
            open(os.path.join(remix.mods(game), remix.REMIXER_TABLES + '.utoc'), 'wb').close()
            self.assertTrue(remix.refresh_tables(game))
        self.assertEqual(runs, [(['remixer.exe'], ['tables', '--paks', remix.paks(game)])])
        runs.clear()
        with mock.patch.object(remix, 'installer', lambda cmd: ['remixer.exe']), \
                mock.patch.object(remix, '_run', lambda cmd, args, progress=None, timeout=1800: runs.append((cmd, args))):
            self.assertTrue(remix.refresh_tables(game, force=True))
        self.assertEqual(runs, [(['remixer.exe'], ['tables', '--paks', remix.paks(game), '--force'])])

    def test_never_raises(self):
        game = tempfile.mkdtemp()
        os.makedirs(remix.mods(game))
        open(os.path.join(remix.mods(game), remix.REMIXER_TABLES + '.utoc'), 'wb').close()

        def fail(*a, **k):
            raise remix.RemixError('build', 'no')
        with mock.patch.object(remix, 'installer', lambda cmd: ['remixer.exe']), mock.patch.object(remix, '_run', fail):
            self.assertFalse(remix.refresh_tables(game))

    def test_tables_an_older_app_wrote_are_made_again_once(self):
        # (13 Dec 2026, Discord: the Rookie tests put in with 0.2.13, the game stuck on its loading screen; 0.2.14
        # writes them right but never wrote them again)
        game, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        with mock.patch.object(remix, 'work_dir', lambda: work), mock.patch.object(remix, 'state_dir', lambda: work), \
                mock.patch.object(remix, 'installer', lambda cmd: ['remixer.exe']), \
                mock.patch.object(remix, '_run', lambda *a, **k: []):
            self.assertFalse(remix.tables_due(game))                     # (no tables: nothing to do)
            os.makedirs(remix.mods(game))
            open(os.path.join(remix.mods(game), remix.REMIXER_TABLES + '.utoc'), 'wb').close()
            self.assertTrue(remix.tables_due(game))                      # (not known who wrote them)
            self.assertTrue(remix.refresh_tables(game))
            self.assertTrue(remix.tables_due(game), 'only when it ran ("up to date" writes nothing)')
            self.assertTrue(remix.refresh_tables(game, force=True))
            self.assertFalse(remix.tables_due(game))
            st = remix._state()[1]
            st[remix.TABLES_BY] = '0.4.5-acrd.5'                         # (0.2.13's)
            remix._put(st)
            self.assertTrue(remix.tables_due(game))
            st[remix.TABLES_BY] = remix.INSTALLER                        # (0.2.15's: written from a list with their
            del st[remix.TABLES_FROM]                                    # rows in it, issue #140)
            remix._put(st)
            self.assertTrue(remix.tables_due(game))

    def test_a_stage_put_in_with_the_installer_marks_the_tables(self):
        game, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.makedirs(os.path.join(work, 'SGNX1Elatia'))
        for f in ('layout.json', 'offset.json'):
            with open(os.path.join(work, 'SGNX1Elatia', f), 'w') as fh:
                fh.write('{}')
        os.makedirs(remix.mods(game))
        open(os.path.join(remix.mods(game), remix.REMIXER_TABLES + '.utoc'), 'wb').close()
        given = ['made-with.exe']
        with mock.patch.object(remix, 'work_dir', lambda: work), mock.patch.object(remix, 'state_dir', lambda: work), \
                mock.patch('acr_daily.saveslot.game_running', lambda: False), \
                mock.patch.object(remix, '_run', lambda *a, **k: []), mock.patch.object(remix, 'relist', lambda g: None):
            with mock.patch.object(remix, 'installer', lambda cmd: cmd):            # (INSTALLER not fetched)
                remix.install('SGNX1Elatia', game, given)
            self.assertTrue(remix.tables_due(game))
            with mock.patch.object(remix, 'installer', lambda cmd: ['installer.exe']):
                remix.install('SGNX1Elatia', game, given)
            self.assertFalse(remix.tables_due(game))
            # (written from a list of before, the remixer's rows in it, issue #140: made again from the new one)
            from acr_daily import stagelist
            with mock.patch.object(remix, 'installer', lambda cmd: ['installer.exe']), \
                    mock.patch.object(stagelist, 'present', return_value=True), \
                    mock.patch.object(stagelist, 'stale', return_value=True):
                remix.install('SGNX1Elatia', game, given)
            self.assertTrue(remix.tables_due(game))


class LearnedVersions(unittest.TestCase):
    """ACR Remixer builds the server lists, fetched with no app update (remix.learn, server src/remixers.js; the user,
    13 Dec 2026: "This need to get updated automatically without the user worrying")."""

    def setUp(self):
        self.saved = (dict(remix.VERSIONS), remix.INSTALLER)
        self.work = tempfile.mkdtemp()
        self.p = mock.patch.multiple(remix, work_dir=lambda: self.work, state_dir=lambda: self.work)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        remix.VERSIONS.clear()
        remix.VERSIONS.update(self.saved[0])
        remix.INSTALLER = self.saved[1]

    @staticmethod
    def item(v, **kw):
        x = {'url': remix.LEARN_URL % v, 'size': 58250000, 'sha256': 'a' * 64, 'bare': True}
        x.update(kw)
        return x

    def test_a_new_build_is_learnt_kept_and_named_to_the_server(self):
        from acr_daily import api
        added = remix.learn({'installer': '0.4.5-acrd.99', 'versions': {'0.4.5-acrd.99': self.item('0.4.5-acrd.99')}})
        self.assertEqual(added, ['0.4.5-acrd.99'])
        self.assertEqual(remix.INSTALLER, '0.4.5-acrd.99')
        self.assertIn('0.4.5-acrd.99', remix.known().split(','))
        # (as the app starts again: known before the server answers)
        remix.VERSIONS.pop('0.4.5-acrd.99')
        remix.INSTALLER = self.saved[1]
        remix.load_learned()
        self.assertIn('0.4.5-acrd.99', remix.VERSIONS)
        self.assertEqual(remix.INSTALLER, '0.4.5-acrd.99')

    def test_only_ours_with_a_size_and_sha256(self):
        bad = {
            '0.4.5-acrd.90': self.item('0.4.5-acrd.90', url='https://example.com/remixer-v0.4.5-acrd.90/stagegen-backend.exe'),
            '0.4.5-acrd.91': self.item('0.4.5-acrd.91', url=remix.LEARN_URL % '0.4.5-acrd.92'),   # (another's file)
            '0.4.5-acrd.93': self.item('0.4.5-acrd.93', sha256='xyz'),
            '0.4.5-acrd.94': self.item('0.4.5-acrd.94', size=12),
            '0.4.5-acrd.95': self.item('0.4.5-acrd.95', bare=False),
            '9.9.9': self.item('9.9.9'),
            remix.INSTALLER: self.item(remix.INSTALLER, sha256='b' * 64),    # (built in: never replaced)
            '0.4.5-acrd.18': self.item('0.4.5-acrd.18'),                  # (an older one: a server from before lists them)
        }
        self.assertEqual(remix.learn({'installer': '0.4.5-acrd.90', 'versions': bad}), [])
        self.assertEqual(remix.VERSIONS, self.saved[0])
        self.assertEqual(remix.INSTALLER, self.saved[1])

    def test_an_older_installer_is_not_taken_and_nothing_raises(self):
        remix.learn({'installer': '0.4.5-acrd.1', 'versions': {}})
        self.assertEqual(remix.INSTALLER, self.saved[1])
        self.assertEqual(remix.learn(None), [])
        self.assertEqual(remix.learn({'versions': 'nonsense'}), [])
        self.assertEqual(remix.learn({'versions': {'0.4.5-acrd.97': 'nonsense'}}), [])

    def test_the_request_names_what_the_app_knows_now(self):
        from acr_daily import api
        seen = {}

        class R:
            status = 200

            def read(self):
                return b'{}'

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def urlopen(req, timeout=None):
            seen['h'] = req.get_header('X-acr-remixers')
            return R()
        remix.learn({'versions': {'0.4.5-acrd.98': self.item('0.4.5-acrd.98')}}, save=False)
        a = api.Api({})
        with mock.patch('urllib.request.urlopen', urlopen), mock.patch.object(api.settings, 'server_url', lambda s: 'https://example.invalid'):
            try:
                a.version()
            except Exception:
                pass
        self.assertIn('0.4.5-acrd.98', (seen.get('h') or '').split(','))
