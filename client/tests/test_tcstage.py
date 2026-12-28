"""A .tcacr stage built and put into the game (tcstage.py), with a stand-in for the builder's programs: what is read of the
file, the steps and their order, what goes into ~mods and out again, and MY MODS around it (addmod.py, modhealth.py)."""
import json
import os
import sys
import threading
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_mods import Game, utoc, write  # noqa: E402
from acr_daily import addmod, community as cm, modhealth as mh, stagelist as sl, stageswitch, tcstage as ts  # noqa: E402

STAGE = {'schema': 'acrxs/stage-ir', 'version': 2, 'name': 'Goworow', 'length_m': 1665.0,
         'timing': [{'type': 'start', 'distance': 100}, {'type': 'finish', 'distance': 1550}]}


class Tcacr(Game):
    def setUp(self):
        super().setUp()
        self.work, self.builder = os.path.join(self.tmp, 'work'), os.path.join(self.tmp, 'builder')
        for p in ts._tools(self.builder).values():
            write(p, b'x')
        self.ran, self.links, self.failing = [], [], None
        self.ground = (90, 90, 10)           # (triangles read back from the stage, kept, left out as too far away)
        p = mock.patch.object(ts.Build, 'run', self.fake_run())
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(ts, 'MIN_FREE', 1)
        p.start()
        self.addCleanup(p.stop)
        os.environ['ACR_DAILY_STAGE_BUILDER'] = self.builder
        self.addCleanup(os.environ.pop, 'ACR_DAILY_STAGE_BUILDER', None)
        p = mock.patch.object(sl, 'work_dir', lambda _g: os.path.join(self.tmp, 'lib', 'build', 'stagelist'))
        p.start()
        self.addCleanup(p.stop)

    def fake_run(self):
        me = self

        def run(b, *args):
            args = [str(a) for a in args]
            step = args[1]
            me.ran.append(step)
            paks = os.path.join(b.vanilla, 'acr', 'Content', 'Paks')
            me.links.append(sorted(os.listdir(paks)) if os.path.isdir(paks) else None)
            if step == me.failing:
                raise ts.StageError('no', 'step', step)
            opt = {args[i]: args[i + 1] for i in range(len(args) - 1) if args[i].startswith('--')}
            if step == 'to-legacy':
                for n in ('Levels/WalesS4HafrenSouth.umap', 'Levels/WalesS4HafrenSouth/_Generated_/%s.umap' % ts.KEEP_CELL,
                          'Levels/WalesS4HafrenSouth/_Generated_/OTHER.umap'):
                    write(os.path.join(args[-1], 'acr', 'Content', *n.split('/')), b'x')
            elif step == 'tc-import':
                write(os.path.join(opt['--out'], 'stage.json'), json.dumps(dict(STAGE, route_surface={'gravel': 90, 'tarmac': 5})).encode())
                write(os.path.join(opt['--out'], 'render', 'visual.glb'), b'big')
            elif step == 'stage-build':
                made = os.path.join(opt['--out'], 'acr', 'Content', *opt['--package-root'].split('/')[2:])
                for n in ('Tex/T_a.uasset', 'Mat/MI_a.uasset', 'Mesh/SM_a.uasset'):
                    write(os.path.join(made, *n.split('/')), b'x')
                back, kept, cut = me.ground
                write(opt['--report'], json.dumps({'baked': {'dr2_triangles': kept, 'dr2_cropped': cut}}).encode())
                with open(opt['--visuals'], encoding='utf-8') as f:
                    me.visuals = f.read()
                return ['PASS a', 'WARN DR2 triangles %d of %d in the IR (%.2f%%)' % (back, kept + cut, 100 * back / (kept + cut)), 'PASS b']
            elif step == 'relocate':
                i = next(a.split('=')[1] for a in args if a.startswith('WalesS4HafrenSouth='))
                me.whole = [os.path.relpath(os.path.join(d, n), opt['--legacy']) for d, _s, f in os.walk(opt['--legacy']) for n in f]
                for n in (ts.KEEP_CELL, 'OTHER'):
                    write(os.path.join(opt['--out'], 'acr', 'Content', 'AcrXs', 'Stages', i, i, '_Generated_', n + '.umap'), b'x')
            elif step == 'to-zen':
                me.packed = [os.path.basename(n) for _d, _s, f in os.walk(args[-2]) for n in f]
                stem = args[-1][:-5]
                for x in ts.EXTS:
                    write(stem + '.' + x, utoc(os.path.basename(stem).encode()[-11:]) if x == 'utoc' else b'data')
            elif step == 'registry':
                me.listed = []
                for a in args:
                    if a.endswith('spec.json'):
                        with open(a, encoding='utf-8') as f:
                            me.listed.append(json.load(f))
        return run

    def tcacr(self, fname='goworow.tcacr', **more):
        p = os.path.join(self.tmp, fname)
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('tcacr.json', '{}')
            z.writestr('stage/stage.json', json.dumps(dict(STAGE, **more)))
        return p

    def files(self):
        return sorted(n for n in os.listdir(self.mods) if n not in (ts.RECORD, addmod.RECORD))

    def test_what_the_file_says(self):
        a = ts.about(self.tcacr())
        self.assertEqual((a['name'], a['km']), ('Goworow', 1.45))
        self.assertRegex(a['id'], r'^AcrXs[A-Z][a-z]\d\dx[0-9a-f]{8}$')
        self.assertEqual(a['id'], ts.about(self.tcacr('again.tcacr'))['id'])          # (the same on every PC)
        self.assertNotEqual(a['id'], ts.about(self.tcacr('other.tcacr', name='Spalona'))['id'])
        self.assertNotEqual(ts.stage_id(a['digest'], {a['id'][5:7]})[5:7], a['id'][5:7])
        for bad in (write(os.path.join(self.tmp, 'x.tcacr'), b'nothing'), self.tcacr('v3.tcacr', version=3)):
            with self.assertRaises(ts.StageError) as e:
                ts.about(bad)
            self.assertEqual(e.exception.kind, 'file')

    def test_dropped_on_my_mods_in_and_out(self):
        i = addmod.add(self.game, [self.tcacr()])
        self.assertEqual(self.ran, ['to-legacy', 'export', 'tc-import', 'stage-build', 'relocate', 'own-level', 'menu-assets', 'to-zen',
                                    'registry', 'menu-locations', 'to-zen'])
        self.assertEqual(self.files(), sorted('%s.%s' % (n, x) for n in (ts.stem(i), ts.REGISTRY) for x in ts.EXTS))
        self.assertNotIn('OTHER.umap', self.packed)
        self.assertFalse([n for n in self.whole if 'Mesh' in n])                      # (its own packages aren't renamed again)
        self.assertEqual(self.listed[0]['Location']['Surface'], 'Gravel')
        self.assertEqual({stageswitch._group_of(n) for n in self.files()}, {'tcacr'})
        rows = mh.others(self.game, self.notes)
        self.assertEqual([(x['name'], x['state'], x['added']) for x in rows], [('Goworow', 'good', i)])
        # a second one: the game's files aren't read again, the list has both; the same one again is one stage
        j = addmod.add(self.game, [self.tcacr('s.tcacr', name='Spalona')])
        self.assertEqual(self.ran.count('to-legacy'), 1)
        self.assertEqual(sorted(s['Id'] for s in self.listed), sorted([i, j]))
        self.assertEqual(addmod.add(self.game, [self.tcacr()]), i)
        self.assertEqual(len(self.files()), 9)
        addmod.remove(self.game, i)
        self.assertEqual([s['Id'] for s in self.listed], [j])
        self.assertEqual(self.files(), sorted('%s.%s' % (n, x) for n in (ts.stem(j), ts.REGISTRY) for x in ts.EXTS))
        addmod.remove(self.game, j)
        self.assertEqual(os.listdir(self.mods), [])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'lib', 'build', 'tcacr')))   # (nothing left on the drive either)

    def test_no_second_copy_of_the_game_left(self):
        """The links to the game's files a build reads through (24 GB in Explorer: a player, 28 Dec 2026) are there while it runs,
        and gone after it, however it went; the packages read stay."""
        paks = sl._paks(self.game)
        for x in ts.EXTS:
            write(os.path.join(paks, 'pakchunk7-Windows.' + x), b'the game')
        work = os.path.join(self.tmp, 'lib', 'build', 'tcacr')
        game = sorted(os.listdir(paks))
        i = addmod.add(self.game, [self.tcacr()])
        self.assertEqual(sorted(os.listdir(work)), ['legacy', 'specs'])
        for step in ('tc-import', 'stage-build', 'registry'):
            self.failing = step
            with self.assertRaises(addmod.AddError):
                addmod.add(self.game, [self.tcacr('s.tcacr', name='Spalona')])
            self.assertEqual(sorted(os.listdir(work)), ['legacy', 'specs'], step)
        self.failing = None
        j = addmod.add(self.game, [self.tcacr('s.tcacr', name='Spalona')])
        addmod.remove(self.game, j)
        self.assertEqual(sorted(os.listdir(work)), ['legacy', 'specs'])
        self.assertEqual(self.ran.count('to-legacy'), 1)                              # (still read only once)
        self.assertTrue(all(n and 'pakchunk7-Windows.ucas' in n for n in self.links))  # (every step had them)
        # an earlier version's, and a build cut short: cleared at the app's start, nothing else and never the game's files
        for n in ('vanilla/acr/Content/Paks/pakchunk7-Windows.ucas', 'AcrXsVt11xc1ec94ad/ir/stage.json'):
            os.makedirs(os.path.dirname(os.path.join(work, *n.split('/'))))
            os.link(os.path.join(paks, 'pakchunk7-Windows.ucas'), os.path.join(work, *n.split('/')))
        write(os.path.join(work, 'build.log'), b'log')
        ts.clear(self.game)
        self.assertEqual(sorted(os.listdir(work)), ['build.log', 'legacy', 'specs'])
        self.assertEqual(sorted(n for n in os.listdir(paks) if n in game), game)
        with open(os.path.join(paks, 'pakchunk7-Windows.ucas'), 'rb') as f:
            self.assertEqual(f.read(), b'the game')
        self.assertEqual(list(ts.installed(self.game)), [i])
        ts.clear(None)
        ts.clear(self.game, os.path.join(self.tmp, 'nowhere'))

    def test_not_cleared_under_a_build(self):
        work = os.path.join(self.tmp, 'w')
        write(os.path.join(work, 'vanilla', 'x'), b'x')
        on, go = threading.Event(), threading.Event()

        def build():
            with ts._building:
                on.set()
                go.wait(10)
        t = threading.Thread(target=build)
        t.start()
        on.wait(10)
        ts.clear(self.game, work)
        self.assertTrue(os.path.isdir(os.path.join(work, 'vanilla')))
        with self.assertRaises(ts.StageError) as e:          # (REMOVE, on the window's thread: said, not waited for)
            ts.remove(self.game, 'AcrXsVt11xc1ec94ad')
        self.assertEqual((e.exception.kind, str(e.exception)), ('busy', 'Wait until the stages being made are done.'))
        go.set()
        t.join()
        ts.clear(self.game, work)
        self.assertEqual(os.listdir(work), [])

    def test_why_a_step_stopped(self):
        """The check that failed, not the last line: they are followed by the ones that passed (Czarna Góra, 28 Dec 2026)."""
        said = ['tc-import: 3 meshes', 'PASS pacenote table re-read: 90 rows', 'WARN visuals: 3 triangles',
                'FAIL ground raycast every <=1 m along the centreline: 17360 samples, 4 without ground', 'FAIL another',
                'PASS pacenote rows: all have tokens']
        self.assertEqual(ts.reason(said, 5), 'ground raycast every <=1 m along the centreline: 17360 samples, 4 without ground')
        self.assertEqual(ts.reason(['PASS a', 'Unhandled exception. System.IO.IOException: no', '   at X'], 1),
                         'Unhandled exception. System.IO.IOException: no')
        self.assertEqual(ts.reason(['reading', 'gone', 'PASS a'], 1), 'gone')
        self.assertEqual((ts.reason([], 3), ts.reason(['PASS a'], 5)), ('exit 3', 'exit 5'))

    def test_much_of_its_land_far_away(self):
        """A stage with less than 60 % of its ground near the road is one all the same, if the rest was left out for being far
        away (Czarna Góra: 3680173 of 7531370); one whose ground got lost on the way isn't."""
        write(ts._tools(self.builder)['visuals'], b'[checks]\n# advisory = none\nadvisory = ["^visuals: a", "^b"]\n')
        self.ground = (3680173, 3680173, 3851197)
        i = addmod.add(self.game, [self.tcacr()])
        self.assertIn(i, ts.installed(self.game))
        self.assertEqual(self.visuals, '[checks]\n# advisory = none\n'
                         'advisory = ["^DR2 triangles \\d+ of \\d+ in the IR", "^visuals: a", "^b"]\n')
        before = self.files()
        for lost in ((3680172, 3680173, 3851197), (0, 0, 10)):
            self.ground = lost
            with self.assertRaises(addmod.AddError) as e:
                addmod.add(self.game, [self.tcacr('s.tcacr', name='Spalona')])
            self.assertIn('ground', str(e.exception))
            self.assertEqual((self.files(), list(ts.installed(self.game))), (before, [i]))

    def test_the_ground_line(self):
        report = os.path.join(self.tmp, 'report.json')
        write(report, b'{"baked": {"dr2_triangles": 5, "dr2_cropped": 5}}')
        self.assertTrue(ts.ground_kept(['PASS a', 'WARN DR2 triangles 5 of 10 in the IR (50%)'], report))
        self.assertFalse(ts.ground_kept(['WARN DR2 triangles 5 of 11 in the IR (45%)'], report))
        write(report, b'{"baked": {"dr2_triangles": 700, "dr2_cropped": 295}}')
        self.assertTrue(ts.ground_kept(['PASS DR2 triangles 700 of 1000 in the IR (70%)'], report))    # (the file's own count, a bit off)
        self.assertFalse(ts.ground_kept(['PASS DR2 triangles 699 of 1000 in the IR (70%)'], report))
        write(report, b'{"baked": {"dr2_triangles": 5, "dr2_cropped": 5}}')
        self.assertFalse(ts.ground_kept(['PASS a'], report))                         # (never said)
        self.assertFalse(ts.ground_kept(['WARN DR2 triangles 5 of 10 in the IR'], report + 'x'))

    def test_in_an_archive(self):
        p = os.path.join(self.tmp, 'pack.zip')
        with zipfile.ZipFile(p, 'w') as z:
            z.write(self.tcacr(), 'a/goworow.tcacr')
            z.writestr('a/setup.exe', 'x')
        self.assertTrue(addmod.add(self.game, [p]).startswith('AcrXs'))
        with zipfile.ZipFile(p, 'a') as z:
            for x in ts.EXTS:
                z.writestr('Horn_P.' + x, utoc(b'h') if x == 'utoc' else 'x')
        with self.assertRaises(addmod.AddError):
            addmod.add(self.game, [p])

    def test_a_step_that_fails_leaves_the_game_as_it_was(self):
        i = addmod.add(self.game, [self.tcacr()])
        before = self.files()
        for step in ('tc-import', 'stage-build', 'registry'):
            self.failing = step
            with self.assertRaises(addmod.AddError):
                addmod.add(self.game, [self.tcacr('s.tcacr', name='Spalona')])
            self.assertEqual((self.files(), list(ts.installed(self.game))), (before, [i]))

    def test_never_with_the_game_open_or_on_another_build(self):
        p = self.tcacr()
        self.running = True
        with self.assertRaises(addmod.AddError) as e:
            addmod.add(self.game, [p])
        self.assertEqual((e.exception.kind, self.ran), ('running', []))
        self.running = False
        with mock.patch.object(cm, 'game_build', lambda _g: '99999999'), self.assertRaises(ts.StageError) as e:
            ts.install(self.game, p)
        self.assertEqual((e.exception.kind, self.ran), ('game', []))

    def test_without_the_builder(self):
        os.environ.pop('ACR_DAILY_STAGE_BUILDER')
        with mock.patch.object(ts, 'BUILDER', dict(ts.BUILDER, zipUrl='')), self.assertRaises(ts.StageError) as e:
            ts.install(self.game, self.tcacr())
        self.assertEqual(e.exception.kind, 'builder')

    def test_its_surface(self):
        for n, want in (({'tarmac': 5, 'grass': 1}, 'Tarmac'), ({'gravel': 5}, 'Gravel'), ({'tarmac_gravelhard': 9, 'tarmac': 1}, 'Gravel'),
                        ({'snow': 3, 'none': 9}, 'Snow'), ({}, 'Tarmac')):
            write(os.path.join(self.tmp, 'ir', 'stage.json'), json.dumps({'route_surface': n}).encode())
            self.assertEqual(ts.surface_of(os.path.join(self.tmp, 'ir')), want)

    def test_its_surface_by_the_games_own(self):
        ir = os.path.join(self.tmp, 'ir')
        write(os.path.join(ir, 'stage.json'), json.dumps({'route_surface': {'gravel_tarmacsmooth': 60, 'grass': 20}, 'surfaces': [
            {'code': 'gravel_tarmacsmooth', 'acr_physical_material': 'PM_SurfaceTarmacSmooth'}]}).encode())
        self.assertEqual(ts.surface_of(ir), 'Tarmac')


    def test_a_track_of_the_catalogue(self):
        """Its download (an archive with the .tcacr) made and put in as the item; its row is TRACKS', not MY MODS'."""
        def pack(fname, **more):
            p = os.path.join(self.tmp, fname + '.zip')
            with zipfile.ZipFile(p, 'w') as z:
                z.write(self.tcacr(fname + '.tcacr', **more), fname + '.tcacr')
            return p, ts.about(os.path.join(self.tmp, fname + '.tcacr'))['id']
        one, i = pack('one')
        it = {'id': 'spalona', 'package': {'version': '1', 'acrBuild': '26756580', 'tcacr': i,
                                           'zip': {'name': 'one.rar', 'size': os.path.getsize(one), 'sha256': cm._file_sha(one),
                                                   'page': 'https://mega.nz/file/x#y'}}}
        man = cm.manifest(it)
        self.assertEqual(man['files'], [])
        self.assertEqual(cm.status(it, man, self.game), 'install')
        self.assertEqual(cm.clashes(self.game, man), [])
        said = []
        cm.install(self.game, man, one, progress=lambda s, f: said.append((s, f)))
        self.assertEqual((said[0], said[-1]), (('build', 0.0), ('install', 1.0)))
        self.assertEqual(cm.status(it, man, self.game), 'installed')
        self.assertEqual(cm.status(it, man, self.game, build='1'), 'wait')            # (the game updated since)
        rows = mh.others(self.game, self.notes, [it])
        self.assertEqual([(x['item'], x['state']) for x in rows], [('spalona', 'good')])
        # (London and the others: never in each other's way)
        self.assertEqual(cm.clashes(self.game, {'files': [{'name': 'zz_acrxs_s_acrxsln02r0_P.pak'}]}), [])
        # a new version: UPDATE, and the old one goes
        two, j = pack('two', name='Spalona 2')
        new = dict(man, version='2', tcacr=j)
        self.assertEqual(cm.status(it, new, self.game), 'update')
        cm.install(self.game, new, two)
        self.assertEqual(sorted(ts.installed(self.game)), [j])
        # not the file it should be: nothing changes
        with self.assertRaises(cm.CommunityError):
            cm.install(self.game, new, one)
        self.assertEqual(sorted(ts.installed(self.game)), [j])
        self.assertTrue(cm.uninstall(self.game, 'spalona'))
        self.assertEqual(os.listdir(self.mods), [])
        # a download that is the .tcacr itself, kept under another name (Goworów Gravel, 22 Dec 2026)
        bare = os.path.join(self.tmp, 'kept.zip')
        os.replace(self.tcacr('three.tcacr', name='Bare'), bare)
        k = ts.about(bare)['id']
        cm.install(self.game, dict(man, tcacr=k), bare)
        self.assertEqual(sorted(ts.installed(self.game)), [k])
        self.assertTrue(cm.uninstall(self.game, 'spalona'))
        for bad in ('../x', 'AcrXsVp53x', ''):
            with self.assertRaises(cm.CommunityError):
                cm.manifest(dict(it, package=dict(it['package'], tcacr=bad)))

    def test_the_catalogues_names(self):
        for digest, (code, item, name, _c) in ts.CATALOGUE.items():
            self.assertNotIn(code, ts.TAKEN)
            self.assertEqual(ts.item_of({'digest': digest + 'ff'}), item)
            self.assertLessEqual(len(name), 32)
        self.assertIsNone(ts.item_of({'digest': 'ffff'}))


if __name__ == '__main__':
    unittest.main()
