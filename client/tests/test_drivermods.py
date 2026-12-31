"""The drivers' mods in the app (drivermods.py, 24 Dec 2026): one from the site's MODS page downloaded from its author's link,
only ever the approved file, put into the game and taken out; a set of its own whatever its files are called (stageswitch.learn),
its stages in the Rally Weekend (stagelist.is_open); one no longer on the site still has a way out."""
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_mods import Game, utoc, write  # noqa: E402
from test_stagelist import calendars, ref, row, table, track, types  # noqa: E402
import test_tcstage  # noqa: E402
from acr_daily import addmod, community as cm, drivermods as dm, modhealth as mh, stagelist as sl, stageswitch as sw, tcstage as ts  # noqa: E402

BUILD = '26756580'


def item(n, path, name='Hill Climb', kind='track', version='1.0', stages=(('HillClimbFull', 'Hill Climb'),), **zip_):
    """The catalogue's item of a driver's mod, as the server gives it (src/mods.js itemOf), its file at `path`."""
    i = 'mod-%d' % n
    return {'id': i, 'kind': kind, 'name': name, 'author': 'Ana', 'location': 'Peneda', 'surface': 'Gravel', 'group': i,
            'stages': [{'stageId': s, 'name': w} for s, w in stages] if kind == 'track' else [],
            'package': {'version': version, 'mod': True, 'files': [], 'zip': dict({
                'name': os.path.basename(path), 'size': os.path.getsize(path), 'sha256': cm._file_sha(path), 'page': 'https://overtake.gg/x'}, **zip_)},
            'mod': {'id': n, 'by': '1', 'sender': 'Ana', 'stars': 4.5, 'votes': 2, 'published': 1}}


class Mod(Game):
    def setUp(self):
        super().setUp()
        self.addCleanup(self.forget)

    def forget(self):
        """(stageswitch keeps the sets of the last game looked at)"""
        sw._mods.update(key=None, of={}, by={})
        for g in [g for g in sw.GROUPS if g.startswith(sw.MOD)]:
            del sw.GROUPS[g]

    def install(self, it, path):
        cm.install(self.game, cm.manifest(it), path)

    def mine(self):
        return sorted(n for n in os.listdir(self.mods) if not n.endswith('.json'))

    def status(self, it):
        return cm.status(it, cm.manifest(it), self.game, BUILD)


class InAndOut(Mod):
    def test_in_a_new_version_and_out(self):
        one = self.zip('hill.zip', 'HillClimb_P', 'HillTables_P', folder='~mods/', extra=('readme.txt', 'setup.exe'))
        it = item(7, one)
        self.assertEqual(self.status(it), 'install')
        said = []
        cm.install(self.game, cm.manifest(it), one, progress=lambda s, f: said.append((s, f)))
        self.assertEqual(said[-1], ('install', 1.0))
        self.assertEqual(self.mine(), sorted('%s.%s' % (n, x) for n in ('HillClimb_P', 'HillTables_P') for x in addmod.EXTS))
        self.assertEqual(self.status(it), 'installed')
        rec = cm.installed(self.game)['mod-7']
        self.assertEqual((rec['version'], rec['mod'], rec['sha256'], rec['about']), ('1.0', True, cm._file_sha(one), {
            'name': 'Hill Climb', 'author': 'Ana', 'kind': 'track', 'stages': ['HillClimbFull'], 'location': 'Peneda'}))
        self.assertTrue(cm.requires_ok('mod-7', self.game, 'HillClimbFull', {}))
        self.assertEqual(mh.item(self.game, it, rec, BUILD, {}, self.notes), ('good', ''))
        # its next version, other files in it: UPDATE, and the old ones go
        two = self.zip('hill2.zip', 'HillClimb_P')
        new = item(7, two, version='1.1')
        self.assertEqual(self.status(new), 'update')
        self.install(new, two)
        self.assertEqual(self.mine(), ['HillClimb_P.pak', 'HillClimb_P.ucas', 'HillClimb_P.utoc'])
        self.assertEqual(self.status(new), 'installed')
        self.assertEqual(cm.remove(self.game, new), ['HillClimb_P.pak', 'HillClimb_P.ucas', 'HillClimb_P.utoc'])
        self.assertEqual(os.listdir(self.mods), [])
        self.assertFalse(os.path.exists(os.path.join(self.game, 'acr', 'Content', dm.WORK)))

    def test_sent_again_as_a_new_mod(self):
        """Issue #243: its maker took 0.1 off the site and sent 1.0 as a new one; the file has the same name."""
        one, two = self.zip('sasso.zip', 'Sasso_P'), self.zip('sasso10.zip', 'Sasso_P', 'SassoTables_P')
        old, new = item(7, one, version='0.1'), item(28, two)

        def put(ids):
            cm.install(self.game, cm.manifest(new), two, ids=ids)
        self.install(old, one)
        for ids in (None, {'mod-7', 'mod-28'}):              # (the site's list isn't here, or still has the old one: as before)
            with self.assertRaises(cm.CommunityError) as e:
                put(ids)
            self.assertIn('Sasso_P', e.exception.detail)
            self.assertEqual(list(cm.installed(self.game)), ['mod-7'])
        d = cm.installed(self.game)
        d['mod-7']['about']['stages'].append('Another')      # (it has a stage the new one hasn't: nobody loses it unasked)
        cm._save_installed(self.game, d)
        with self.assertRaises(cm.CommunityError):
            put({'mod-28'})
        d['mod-7']['about']['stages'].pop()
        cm._save_installed(self.game, d)
        put({'mod-28'})
        self.assertEqual(list(cm.installed(self.game)), ['mod-28'])
        self.assertEqual(self.mine(), sorted('%s.%s' % (n, x) for n in ('Sasso_P', 'SassoTables_P') for x in addmod.EXTS))
        # a file nobody here put in stays, and is said
        cm.remove(self.game, new)
        for x in addmod.EXTS:
            write(os.path.join(self.mods, 'Sasso_P.' + x), b'x')
        with self.assertRaises(cm.CommunityError):
            put({'mod-28'})

    def test_how_far_the_unpacking_is(self):
        """Its own percents, not 0 % until the end (28 Dec 2026: 3 GB, taken for stuck)."""
        with mock.patch.object(cm, 'CHUNK', 16):
            one, said = self.zip('hill.zip', 'HillClimb_P', 'HillTables_P'), []
            cm.install(self.game, cm.manifest(item(7, one)), one, progress=lambda s, f: said.append((s, round(f, 3))))
        self.assertEqual({s for s, _f in said}, {'install'})
        far = [f for _s, f in said]
        self.assertEqual((far, far[0], far[-2], far[-1]), (sorted(far), 0.0, dm.UNPACKED, 1.0))
        self.assertGreater(len(set(far)), 4)

    def test_a_zip_packed_the_windows_way(self):
        # (Windows' own packs more than 2 GB as Deflate64, which Python's doesn't read: Careggine, 30 Dec 2026)
        from acr_daily import addmod, liveries
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p, to, ran = os.path.join(d, 'big.zip'), os.path.join(d, 'to'), []
        os.makedirs(to)
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('a_P.pak', b'x')
        with mock.patch.object(zipfile.ZipFile, 'open', side_effect=NotImplementedError('That compression method is not supported')), \
                mock.patch.object(liveries, 'seven_zip', return_value='7z.exe'), mock.patch.object(liveries, 'tar_exe', return_value=None):
            with mock.patch.object(addmod, '_run', side_effect=lambda cmd, *_a: ran.append(cmd[0]) or (0, '')):
                addmod._unpack(p, to)
            self.assertEqual(ran, ['7z.exe'])
            with mock.patch.object(addmod, '_run', return_value=(2, 'x')), self.assertRaises(addmod.AddError) as e:
                addmod._unpack(p, to)
            self.assertIn('not supported', str(e.exception))

    def test_cancelled_while_it_is_unpacked(self):
        """CANCEL stops it, the version in the game stays; INSTALL pressed again waits for that one to stop, then goes in."""
        one = self.zip('hill.zip', 'HillClimb_P')
        self.install(item(7, one), one)
        two = self.zip('hill2.zip', 'HillClimb_P', 'HillTables_P')
        new, was = item(7, two, version='1.1'), self.mine()
        stop, at, go, out = threading.Event(), threading.Event(), threading.Event(), []

        def far(_s, f):
            if f and not at.is_set():
                at.set()
                go.wait(10)

        def first():
            try:
                cm.install(self.game, cm.manifest(new), two, progress=far, cancel=stop.is_set)
            except cm.CommunityError as e:
                out.append((e.kind, e.detail))
        a = threading.Thread(target=first)
        a.start()
        self.assertTrue(at.wait(10))
        stop.set()
        b = threading.Thread(target=lambda: (self.install(new, two), out.append('in')))
        b.start()
        time.sleep(0.2)
        self.assertEqual((out, self.mine(), self.status(new)), ([], was, 'update'))
        go.set()
        a.join(10)
        b.join(10)
        self.assertEqual(out, [('download', 'cancelled'), 'in'])
        self.assertEqual(self.status(new), 'installed')
        self.assertFalse(os.path.exists(os.path.join(self.game, 'acr', 'Content', dm.WORK)))

    def test_an_unpacker_run(self):
        """7-Zip's percents on their way, its words without them, and stopped."""
        far, py = [], sys.executable
        code, said = addmod._run([py, '-c', 'import sys,time\nsys.stdout.write("  0M Scan C:/x/   \\b\\b\\b")\nfor n in (3, 47, 98):\n sys.stdout.write("\\r%3d%% - a.ucas" % n); sys.stdout.flush(); time.sleep(0.7)\n'
                                  'print("\\nERROR: it broke"); sys.exit(2)'], far.append, lambda: False)
        self.assertEqual((code, said), (2, 'ERROR: it broke'))
        self.assertTrue(set(far) <= {0.03, 0.47, 0.98} and 0.47 in far, far)
        t = time.monotonic()
        with self.assertRaises(addmod.Stopped):
            addmod._run([py, '-c', 'import time; time.sleep(60)'], far.append, lambda: True)
        self.assertLess(time.monotonic() - t, 20)

    def test_what_is_refused_leaves_the_game_as_it_was(self):
        self.mod('Other_P')
        one = self.zip('hill.zip', 'HillClimb_P')
        self.install(item(7, one), one)
        before = self.mine()
        for name, stems, kw in (('a.zip', ('Other_P',), {}), ('b.zip', ('pakchunk0-Windows',), {}), ('c.zip', (), {'extra': ('run.exe',)}),
                                ('d.zip', (sw.LIST + 'x',), {}), ('e.zip', ('HillClimb_P',), {}), ('f.zip', ('Two_P',), {'extra': ('a/Two_P.pak',)})):
            p = self.zip(name, *stems, **kw)
            with self.assertRaises(cm.CommunityError, msg=name) as e:
                self.install(item(8, p), p)
            self.assertEqual(e.exception.kind, 'files')
            self.assertEqual(self.mine(), before)
        self.assertEqual(sorted(cm.installed(self.game)), ['mod-7'])
        # the game open: nothing; made for another build of the game: nothing
        self.running = True
        with self.assertRaises(cm.CommunityError) as e:
            self.install(item(7, one), one)
        self.assertEqual(e.exception.kind, 'running')
        self.running = False
        old = item(9, one)
        old['package']['acrBuild'] = '1'
        self.assertEqual(self.status(old), 'wait')
        with self.assertRaises(cm.CommunityError) as e:
            self.install(old, one)
        self.assertEqual(e.exception.kind, 'build')

    def test_a_package_of_the_catalogues_never_goes_over_one(self):
        """Two made with one kit share its names: the one the player has stays, and is named."""
        p = self.zip('kit.zip', 'zz_acrxs_registry_P')
        self.install(item(7, p), p)
        with self.assertRaises(cm.CommunityError) as e:
            cm.install(self.game, {'id': 'acrdaily-london', 'version': '1', 'files': [{'name': 'zz_acrxs_registry_P.pak', 'sha256': '0' * 64}]}, p)
        self.assertIn('Hill Climb', str(e.exception))
        self.assertEqual(len(self.mine()), 3)

    def test_one_taken_off_the_site_has_a_row_in_my_mods(self):
        p = self.zip('hill.zip', 'HillClimb_P')
        it = item(7, p)
        self.install(it, p)
        self.assertEqual(mh.others(self.game, self.notes, [it]), [])                    # (its row is TRACKS')
        rows = mh.others(self.game, self.notes, [])
        self.assertEqual([(x['name'], x['added'], x['state']) for x in rows], [('Hill Climb', 'mod-7', 'good')])
        addmod.remove(self.game, 'mod-7')
        self.assertEqual(os.listdir(self.mods), [])
        self.assertEqual(mh.others(self.game, self.notes, []), [])


class Download(Mod):
    """Only ever the approved file: what its link gives, or what the player's browser got from its page."""
    def man(self, it, url):
        m = cm.manifest(it)
        m['zipUrl'] = url                                # (a file here, in place of its address)
        m['zip']['url'] = 'https://acr-daily.example/api/mods/7/go?direct=1'
        return m

    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.tmp, 'Downloads')
        os.makedirs(self.dl)
        p = mock.patch.object(cm, 'download_places', lambda depth=2: [(self.dl, depth)])
        p.start()
        self.addCleanup(p.stop)

    def test_the_file_or_nothing(self):
        good = self.zip('hill.zip', 'HillClimb_P')
        it = item(7, good)
        self.assertTrue(cm.download(self.man(it, good)))
        os.remove(cm.cache_path(cm.manifest(it)))
        # its author put another file there: said so
        other = self.zip('hill-new.zip', 'HillClimb_P', extra=('more.txt',))
        with self.assertRaises(cm.CommunityError) as e:
            cm.download(self.man(it, other))
        self.assertEqual((e.exception.kind, e.exception.detail), ('changed', 'https://overtake.gg/x'))
        # its host shows a page first (Google Drive's "can't scan it for viruses"): the browser gets it
        html = write(os.path.join(self.tmp, 'warn.html'), b'<!DOCTYPE html><p>Download anyway</p>')
        with self.assertRaises(cm.CommunityError) as e:
            cm.download(self.man(it, html))
        self.assertEqual(e.exception.kind, 'page')
        self.assertEqual([n for n in os.listdir(os.path.dirname(cm.cache_path(cm.manifest(it)))) if n.startswith('mod-')], [])

    def test_kept_on_the_site(self):
        """Its author picked "Upload it here" (server src/modhost.js): no page, one address of ours that leads to the file; cut off, it goes on."""
        good = self.zip('hill.zip', 'HillClimb_P', extra=['pad%d.txt' % i for i in range(4000)])
        with open(good, 'rb') as f:
            data = f.read()
        asked, cut = [], [True]

        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append((self.path, self.headers.get('Range')))
                if self.path == '/api/mods/7/go?direct=1':
                    self.send_response(302)
                    self.send_header('Location', '/api/mods/file/abc/hill.zip')
                    self.end_headers()
                    return
                at = int((self.headers.get('Range') or 'bytes=0-')[6:-1])
                self.send_response(206 if at else 200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(len(data) - at))
                self.end_headers()
                self.wfile.write(data[at:at + 100_000] if cut else data[at:])
                if cut:
                    cut.clear()

            def log_message(self, *_a):
                pass
        srv = http.server.HTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        it = item(7, good, url='https://acrdaily.com/api/mods/7/go?direct=1')
        del it['package']['zip']['page']
        man = cm.manifest(it)
        self.assertEqual(man['zipUrl'], 'https://acrdaily.com/api/mods/7/go?direct=1')
        man['zipUrl'] = 'http://127.0.0.1:%d/api/mods/7/go?direct=1' % srv.server_port
        self.assertGreater(len(data), 200_000)
        try:
            path = cm.download(man)
        except cm.CommunityError as e:                       # (cut off: pressed again)
            self.assertEqual(e.kind, 'download')
            path = cm.download(man)
        self.assertEqual(cm._file_sha(path), it['package']['zip']['sha256'])
        self.assertEqual(asked[-1], ('/api/mods/file/abc/hill.zip', 'bytes=100000-'), 'only the rest of it')
        self.install(it, path)
        self.assertEqual(self.status(it), 'installed')

    def test_from_its_page(self):
        good = self.zip('Hill Climb.zip', 'HillClimb_P')
        it, since = item(7, good), time.time() - 5
        man = cm.manifest(it)
        with self.assertRaises(cm.CommunityError) as e:
            cm.download(man)
        self.assertEqual((e.exception.kind, e.exception.detail), ('page', 'https://overtake.gg/x'))
        self.assertIsNone(cm.find_changed(man, since))
        # another file of its name comes from the page: it was changed; not one from before, nor one still on its way
        write(os.path.join(self.dl, 'Hill Climb (1).zip'), b'')
        old = write(os.path.join(self.dl, 'hill climb.zip'), b'old')
        os.utime(old, (since - 100, since - 100))
        write(os.path.join(self.dl, 'Hill Climbing.zip'), b'something else')
        self.assertIsNone(cm.find_changed(man, since))
        changed = write(os.path.join(self.dl, 'Hill Climb (2).zip'), b'another')
        self.assertEqual(cm.find_changed(man, since), changed)
        # the file itself, whatever the browser named it
        os.remove(changed)
        os.replace(good, os.path.join(self.dl, 'Hill Climb (2).zip'))
        self.assertIsNone(cm.find_changed(man, since))
        self.assertEqual(cm.download(man), os.path.join(self.dl, 'Hill Climb (2).zip'))
        self.install(it, os.path.join(self.dl, 'Hill Climb (2).zip'))
        self.assertTrue(os.path.isfile(os.path.join(self.dl, 'Hill Climb (2).zip')), "the player's own download stays")

    def test_what_a_manifest_may_say(self):
        it = item(7, self.zip('hill.zip', 'HillClimb_P'))
        for bad in ({'version': '../1'}, {'version': ''}, {'zip': dict(it['package']['zip'], page='http://x')},
                    {'zip': dict(it['package']['zip'], sha256='')}):
            with self.assertRaises(cm.CommunityError, msg=bad):
                cm.manifest(dict(it, package=dict(it['package'], **bad)))


class Sets(Mod):
    """A set of its own (stageswitch.py), whatever its containers' names."""
    def test_shown_and_hidden_apart_from_the_kits_other_stages(self):
        p = self.zip('kit.zip', 'zz_acrxs_s_acrxsqq01_P', 'zz_acrxs_registry_acrxsqq01_P')
        self.mod('zz_acrxs_s_acrxsln02r0_P')                                            # (London's)
        self.assertEqual(sw.state(self.game), {'acrdaily': 'on'})
        self.install(item(7, p, stages=(('AcrXsQq01FullForward', 'Quay'),)), p)
        self.assertEqual(sw.state(self.game), {'acrdaily': 'on', 'mod-7': 'on'})
        self.assertEqual(sl.group_of(os.path.join(self.mods, 'zz_acrxs_registry_acrxsqq01_P')), 'mod-7')
        self.assertEqual(dm.shown_stages(self.game), ['AcrXsQq01FullForward'])
        sw.show(self.game, 'acrdaily')
        self.assertEqual(sw.state(self.game), {'acrdaily': 'on', 'mod-7': 'off'})
        self.assertEqual(dm.shown_stages(self.game), [])
        sw.show(self.game, 'mod-7')
        self.assertEqual(sw.state(self.game), {'acrdaily': 'off', 'mod-7': 'on'})
        sw.show(self.game, 'acrdaily')
        cm.uninstall(self.game, 'mod-7')                                                # (out while hidden: all of it)
        self.assertEqual(self.mine(), ['zz_acrxs_s_acrxsln02r0_P.%s' % x for x in addmod.EXTS])
        self.assertEqual(sw.state(self.game), {'acrdaily': 'on'})
        self.assertNotIn('mod-7', sw.GROUPS)

    def test_a_car_is_no_set_of_stages(self):
        p = self.zip('car.zip', 'zz_acrxs_MyCar_P')
        self.install(item(8, p, name='My Car', kind='car'), p)
        self.assertEqual(sw.state(self.game), {})
        self.assertEqual(sw._group_of('zz_acrxs_MyCar_P.utoc'), 'mod-8')                 # (nor London's)
        self.assertTrue(cm.requires_ok('mod-8', self.game))


class Lists(Mod):
    """Its stages in the one stage list (stagelist.py)."""
    def test_its_rows_come_in_and_the_games_own_stay(self):
        stock = table([row('Wales', 'W')], ['Wales', 'W'])
        mod = table([row('Wales', 'Changed'), row('HillClimb', 'Peneda')], ['Wales', 'Changed', 'HillClimb', 'Peneda'])
        merged, brought, _c = sl.merge(stock, [('mod-7', mod)])
        self.assertEqual([(r['Name'], r['Value'][0]['Value']) for r in sl._rows(merged)], [('Wales', 'W'), ('HillClimb', 'Peneda')])
        self.assertEqual(brought, {'mod-7': ['HillClimb']})

    def test_opened_to_the_rally_weekend(self):
        p = self.zip('hill.zip', 'HillClimb_P')
        self.install(item(7, p), p)
        sw.learn(self.game)
        self.assertEqual((sl.is_open('mod-7'), sl.is_open('neyte'), sl.is_open('wrcg'), sl.is_open(None)), (True, True, False, False))
        tracks = table([track('HillClimb', 'Peneda', 'HillClimbFull'), track('WrcgFrSS1R', 'WrcgFrance', 'WrcgFrSS1RFull')],
                       ['Peneda', 'FreePractice', 'RaceEventTypes'])
        stages, owner = sl.open_sets(tracks, {'mod-7': ['HillClimb'], 'wrcg': ['WrcgFrSS1R']})
        self.assertEqual((stages, owner), ({'Peneda': ['HillClimbFull']}, {'Peneda': 'mod-7'}))
        self.assertEqual(types({r['Name']: r for r in sl._rows(tracks)}['HillClimb']), ['FreePractice', 'Rally'])
        cal = calendars()
        self.assertEqual(sl.open_calendars(cal, stages, owner), {'HillClimbFull': 'Peneda'})
        got = {r['Name']: r for r in sl._rows(cal)}
        desc = [p for p in got['PenedaWeekendShort']['Value'] if p['Name'] == 'PresetDescription'][0]
        self.assertEqual(desc['CultureInvariantString'], 'Stages by Ana.')


def to_drive(it, total=2, left=('Hill Climb',)):
    """Mine, not up yet: what the server says is left of it to drive (src/mods.js testItems)."""
    it['mod']['test'] = {'total': total, 'done': total - len(left), 'left': list(left), 'ready': not left}
    return it


class ToDrive(Mod):
    """One I sent in: every stage of it driven by me before it goes up."""

    def test_which_run_was_on_it(self):
        one = self.zip('hill.zip', 'HillClimb_P')
        with open(os.path.join(self.mods, 'x'), 'w'):
            pass
        os.remove(os.path.join(self.mods, 'x'))
        it = to_drive(item(7, one, stages=(('HillClimbForward', 'Hill Climb'), ('HillClimbReverse', 'Hill Climb Reverse'))))
        up = item(8, one, name='Up')
        data = {'categories': [{'id': 'tracks', 'items': [up, it]}]}
        self.assertEqual(dm.tests(data), [it])
        self.assertEqual((dm.tests({'categories': [{'items': [to_drive(item(9, one), 1, ())]}]}), dm.tests(None)), ([], []))
        self.assertEqual((dm.marked(self.game), dm.here(self.game, it)), (False, False))
        # not the file I sent in the game: it says so
        (got, why), = dm.driven(self.game, [it], 'HillClimbFullForward', 'MiniCooperS1275')
        self.assertIn('Install it from DOWNLOADS', why)
        self.install(it, one)
        self.assertEqual((dm.marked(self.game), dm.here(self.game, it)), (True, True))
        for sid, on in (('HillClimbFullForward', True), ('HillClimbReverse', True), ('hillclimbforward', True), ('WelesS4HafrenSouthFullForward', False), (None, False)):
            self.assertEqual(dm.driven(self.game, [it], sid, 'MiniCooperS1275'), [(it, None)] if on else [], sid)
        # another file sent in under the same number: UPDATE, and until then no run counts
        two = self.zip('hill2.zip', 'HillClimb_P', extra=('more.txt',))
        new = to_drive(item(7, two))
        self.assertEqual(self.status(new), 'update')
        self.assertNotEqual(cm.cache_path(cm.manifest(it)), cm.cache_path(cm.manifest(new)))
        self.assertIsNotNone(dm.driven(self.game, [new], 'HillClimbFull', None)[0][1])
        # up at last: put in as everyone has it, nothing of mine left to look for
        self.install(item(7, two), two)
        self.assertFalse(dm.marked(self.game))

    def test_the_id_its_files_have_and_its_card_doesnt(self):
        one = self.zip('hill.zip', 'HillClimb_P')
        it = to_drive(item(7, one, stages=(('Hillclimb1', 'Hill Climb'),)))
        self.install(it, one)
        with mock.patch.object(cm, 'stage_packs', return_value={'~mods/HillClimb_P.utoc': ['HillClimbForward'], '~mods/Other_P.utoc': ['OtherForward']}):
            self.assertEqual(dm.driven(self.game, [it], 'HillClimbFullForward', None), [(it, None)], 'the site says which id it is')
            self.assertEqual(dm.driven(self.game, [it], 'OtherFullForward', None), [])
        with mock.patch.object(cm, 'stage_packs', return_value={'~mods/HillClimb_P.utoc': ['HillClimb']}):      # (its notes named without the direction)
            self.assertEqual(dm.driven(self.game, [it], 'HillClimbFullForward', None), [(it, None)])
            self.assertEqual(dm.driven(self.game, [it], 'HillClimbCut1Forward', None), [])

    def test_a_car(self):
        one = self.zip('goat.zip', 'Goat_P')
        it = to_drive(item(8, one, name='Rally Goat', kind='car'), 1, ('Rally Goat',))
        self.assertEqual(dm.driven(self.game, [it], 'HillClimbFull', 'RallyGoat'), [], 'not in the game')
        self.install(it, one)
        self.assertEqual(dm.driven(self.game, [it], 'HillClimbFull', 'MiniCooperS1275'), [], "a car of the game's own")
        self.assertEqual(dm.driven(self.game, [it], 'HillClimbFull', None), [])
        with mock.patch.object(dm.carlist, 'carriers', return_value=[os.path.join(self.mods, 'Goat_P')]):
            self.assertEqual(dm.driven(self.game, [it], None, 'RallyGoat'), [(it, None)])
        with mock.patch.object(dm.carlist, 'carriers', return_value=[os.path.join(self.mods, 'Goat_P'), os.path.join(self.mods, 'Puma_P')]):
            self.assertIn('(Puma_P)', dm.driven(self.game, [it], None, 'RallyGoat')[0][1])

    def test_how_far_it_is_in_words(self):
        self.assertEqual(dm.progress({'total': 24, 'done': 3, 'left': ['S%d' % n for n in range(4, 25)]}),
                         '3 of 24 stages driven. Still to drive: S4, S5, S6 +18.')
        self.assertEqual(dm.progress({'total': 1, 'done': 0, 'left': ['Hill']}), '0 of 1 stage driven. Still to drive: Hill.')
        self.assertEqual(dm.progress({'total': 2, 'done': 2, 'left': []}), '2 of 2 stages driven.')


class BuiltHere(test_tcstage.Tcacr):
    """A driver's .tcacr: made into a stage on the PC, with the id the site gave it from the same file."""
    forget, install, mine, status = Mod.forget, Mod.install, Mod.mine, Mod.status

    def setUp(self):
        super().setUp()
        self.addCleanup(self.forget)

    def test_in_a_new_version_and_out(self):
        p = self.tcacr()
        sid = ts.about(p)['id']
        it = item(7, p, stages=((sid + 'FullForward', 'Goworow'),))
        self.assertEqual(self.status(it), 'install')
        self.install(it, p)
        self.assertEqual(list(ts.installed(self.game)), [sid])
        self.assertEqual((self.status(it), dm.group(self.game, it)), ('installed', 'tcacr'))
        self.assertEqual(cm.status(it, cm.manifest(it), self.game, '999'), 'update')     # (the game updated: made again)
        self.assertEqual([x['item'] for x in mh.others(self.game, self.notes, [it])], ['mod-7'])
        self.assertFalse(dm.marked(self.game))
        self.install(to_drive(it), p)
        self.assertEqual((dm.marked(self.game), dm.driven(self.game, [it], sid + 'FullForward', None)), (True, [(it, None)]))
        two = self.tcacr('two.tcacr', name='Goworow 2')
        new = item(7, two, version='2')
        self.assertEqual(self.status(new), 'update')
        self.install(new, two)
        self.assertEqual((list(ts.installed(self.game)), self.status(new)), ([ts.about(two)['id']], 'installed'))
        cm.remove(self.game, new)
        self.assertEqual(os.listdir(self.mods), [])

    def test_two_stages_with_the_same_letters_cant_be_in_together(self):
        """(tcstage would give the second one other letters: no rally on it would find it)"""
        p = self.tcacr()
        a = ts.about(p)
        ts._save(self.game, {'AcrXs%s99x00000000' % a['id'][5:7]: {'name': 'Quarry', 'files': ['zz_acrxs_tc_x.pak'], 'build': BUILD}})
        with self.assertRaises(cm.CommunityError) as e:
            self.install(item(7, p), p)
        self.assertIn('Quarry', str(e.exception))
        self.assertEqual(self.ran, [])

    # (the parent's own tests: run in their own file)
    for _n in [n for n in dir(test_tcstage.Tcacr) if n.startswith('test_')]:
        locals()[_n] = None
    del _n


del test_tcstage.Tcacr                                  # (nor a second time from this module)
if __name__ == '__main__':
    unittest.main()
