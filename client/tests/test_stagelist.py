"""One stage list for every set of stages in the game (stagelist.py): which containers carry the game's stage tables
(their index, by package id), the order the game loads them in, the game's tables with every set's rows added (names
where a packed package keeps them), made with Sando's own tools (faked here), made again when a set changes, taken
out when it can't be or isn't needed."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import settings, stagelist as sl  # noqa: E402

TRACKS = 'Database/Main/TrackSelection/DT_Tracks'
LEVELS = 'Database/Main/Common/DT_Levels'


def table(rows, names, imports=None):
    return {'NameMap': list(names) + ['/Script/Engine'], 'NamesReferencedFromExportDataCount': len(names),
            'Imports': imports or [{'ObjectName': 'DataTable'}], 'Generations': [{'NameCount': len(names) + 1}],
            'Exports': [{'Table': {'Data': rows}}]}


def row(name, *values):
    return {'Name': name, 'Value': [{'Name': 'Location', 'Value': v} for v in values]}


def index(*tables):
    """A container's index (.utoc) holding these tables' data."""
    return b'header ' + b''.join(sl._CHUNKS[t] for t in tables) + b' tail'


class Ids(unittest.TestCase):
    def test_a_tables_package_id_is_the_games(self):
        # (as the game's own pakchunk1-Windows.utoc lists DT_Tracks: 59683ba08e4de735 0000 00 01)
        self.assertEqual(sl.package_id('/Game/Data/Database/Main/TrackSelection/DT_Tracks'), 0x35e74d8ea03b6859)
        self.assertEqual(sl._CHUNKS[TRACKS], bytes.fromhex('59683ba08e4de73500000001'))
        self.assertEqual(sl.package_id('/Game/Data/UI/Datatable/DT_LoadingScreen'), 0x6b2a005b35638a3b)

    def test_the_order_the_game_loads_them_in(self):
        self.assertEqual(sl.pak_order('pakchunk1-Windows'), 3)
        self.assertEqual(sl.pak_order('pakchunk99-WrcgStages_P'), 103)
        self.assertEqual(sl.pak_order('zz_acrxs_registry_P'), 103)
        self.assertEqual(sl.pak_order('pakchunk99-SandoRegistry_2_P'), 303)        # (Sando's list: above the plain ones)
        self.assertEqual(sl.pak_order(sl.NAME), 100003)                               # (ours: above the sets')
        # (Seby31's Créquy's list, 13 Dec 2026: below ours; ACR Remixer's _9999_P above it: remix.refresh_tables)
        self.assertLess(sl.pak_order('zzz_ACR_MapsTablesCrequy_100_P'), sl.pak_order(sl.NAME))
        self.assertLess(sl.pak_order(sl.NAME), sl.pak_order('pakchunk99-Tables_Stagegen_9999_P'))
        # (ACR Remixer's tables: _9_P, as ours was; tied, the game took its copy, without Lousã or Tossa: 4 Dec 2026)
        self.assertLess(sl.pak_order('pakchunk99-Tables_Stagegen_9_P'), sl.pak_order(sl.NAME))


class Merge(unittest.TestCase):
    def test_every_sets_rows_added_to_the_games(self):
        stock = table([row('Wales', 'W')], ['Wales', 'W'])
        london = table([row('Wales', 'W'), row('AcrXsLn02r0', 'London')], ['Wales', 'W', 'AcrXsLn02r0', 'London'])
        wrcg = table([row('Wales', 'W'), row('WrcgKeSS1', 'WrcgKenya')], ['Wales', 'WrcgKeSS1', 'W', 'WrcgKenya'])
        merged, brought, clash = sl.merge(stock, [('acrdaily', london), ('wrcg', wrcg)])
        self.assertEqual([r['Name'] for r in sl._rows(merged)], ['Wales', 'AcrXsLn02r0', 'WrcgKeSS1'])
        self.assertEqual(brought, {'acrdaily': ['AcrXsLn02r0'], 'wrcg': ['WrcgKeSS1']})
        self.assertEqual(clash, [])
        # (their names among the ones the data uses: a packed package keeps only those)
        n = merged['NamesReferencedFromExportDataCount']
        self.assertEqual(merged['NameMap'][n:], ['/Script/Engine'])
        self.assertTrue({'AcrXsLn02r0', 'London', 'WrcgKeSS1', 'WrcgKenya'} <= set(merged['NameMap'][:n]))
        self.assertEqual(merged['Generations'][0]['NameCount'], len(merged['NameMap']))

    def test_a_later_copy_wins_a_row_and_a_row_two_sets_differ_on_is_named(self):
        stock = table([row('Wales', 'W')], ['Wales', 'W'])
        pack = table([row('WrcgKeSS1', 'FreePractice')], ['WrcgKeSS1', 'FreePractice'])
        ours = table([row('WrcgKeSS1', 'FreePractice', 'Rally')], ['WrcgKeSS1', 'FreePractice', 'Rally'])
        merged, brought, clash = sl.merge(copy.deepcopy(stock), [('wrcg', pack), ('wrcg', ours)])
        self.assertEqual(sl._rows(merged)[1]['Value'][1]['Value'], 'Rally')     # (the calendars' copy, loaded later)
        self.assertEqual((brought, clash), ({'wrcg': ['WrcgKeSS1']}, []))        # (one set: no clash)
        other = table([row('WrcgKeSS1', 'Elsewhere')], ['WrcgKeSS1', 'Elsewhere'])
        _m, _b, clash = sl.merge(copy.deepcopy(stock), [('wrcg', pack), ('other:x', other)])
        self.assertEqual(clash, ['WrcgKeSS1'])

    def test_a_location_two_sets_bring_lists_the_stages_of_both(self):
        # (Neyte's Rallye du Touquet stages, 13 Dec 2026: each its own copy of Côte d'Opale naming only its stage)
        def loc(*tracks):
            ref = lambda t: {'Name': '0', 'Value': [{'Name': 'Table', 'Value': 'Tracks'}, {'Name': 'Row', 'Value': t}]}  # noqa: E731
            return {'Name': 'CoteOpale', 'Value': [{'Name': 'Tracks', 'Value': [ref(t) for t in tracks]},
                                                   {'Name': 'DefaultVariant', 'Value': tracks[0] + 'Nord'}]}
        names = ['DT_TracksLocations', 'CoteOpale', 'Tracks', 'Table', 'Row']
        stock = table([row('Wales', 'W')], names + ['Wales', 'W'])
        a = table([loc('FrencqWidehem')], names + ['FrencqWidehem', 'FrencqWidehemNord'])
        b = table([loc('CamiersLongvilliersV2')], names + ['CamiersLongvilliersV2', 'CamiersLongvilliersV2Nord'])
        c = table([loc('BernieullesRollez')], names + ['BernieullesRollez', 'BernieullesRollezNord'])
        merged, _b, _c = sl.merge(stock, [('neyte', a), ('neyte', b), ('neyte', c)])
        r = sl._rows(merged)[1]
        tracks = r['Value'][0]['Value']
        self.assertEqual([t['Value'][1]['Value'] for t in tracks], ['FrencqWidehem', 'CamiersLongvilliersV2', 'BernieullesRollez'])
        self.assertEqual([t['Name'] for t in tracks], ['0', '1', '2'])
        self.assertEqual(r['Value'][1]['Value'], 'BernieullesRollezNord')        # (the rest: the later copy's)
        # (one entry written twice, or with other bookkeeping by another copy: once; 13 Dec 2026 Wales listed 9 times)
        d = loc('FrencqWidehem', 'FrencqWidehem', 'BernieullesRollez')
        d['Value'][0]['Value'][1]['Value'][0]['ArrayIndex'] = 0
        m2, _b, _c = sl.merge(table([row('Wales', 'W')], names + ['Wales', 'W']), [('neyte', a), ('other:x', table([d], names + ['FrencqWidehem', 'BernieullesRollez']))])
        self.assertEqual([t['Value'][1]['Value'] for t in sl._rows(m2)[1]['Value'][0]['Value']], ['FrencqWidehem', 'BernieullesRollez'])
        # (another table: the later copy, as before)
        other = table([row('X', 'a')], ['DT_Tracks', 'X', 'a'])
        later = table([row('X', 'b')], ['DT_Tracks', 'X', 'b'])
        m, _b, _c = sl.merge(table([], ['DT_Tracks']), [('neyte', other), ('neyte', later)])
        self.assertEqual(sl._rows(m)[0]['Value'][0]['Value'], 'b')

    def test_a_set_made_on_another_build_brings_only_rows_the_game_hasnt(self):
        # (JAnVi Sim Tech's demo: every row of the game's tables as another build had them)
        stock = table([row('Wales', 'W')], ['Wales', 'W'])
        janvi = table([row('Wales', 'Old'), row('Fafe', 'JAnVi')], ['Wales', 'Old', 'Fafe', 'JAnVi'])
        merged, brought, _c = sl.merge(stock, [('janvi', janvi)])
        self.assertEqual([(r['Name'], r['Value'][0]['Value']) for r in sl._rows(merged)], [('Wales', 'W'), ('Fafe', 'JAnVi')])
        self.assertEqual(brought, {'janvi': ['Fafe']})

    def test_imports_matter_only_to_a_row_that_refers_to_one(self):
        stock = table([], [], imports=[{'ObjectName': 'ST_Track'}])
        unknown = [{'ObjectName': 'UnknownExport'}]           # (a copy read on its own: another package's import)
        texts = table([row('AcrXsPtWeekendShort', 'Portugal')], ['AcrXsPtWeekendShort', 'Portugal'], imports=unknown)
        sl.merge(copy.deepcopy(stock), [('lousa', texts)])
        bad = table([{'Name': 'X', 'Value': [{'$type': 'UAssetAPI.PropertyTypes.Objects.ObjectPropertyData, UAssetAPI',
                                              'Name': 'Icon', 'Value': -1}]}], ['X'], imports=unknown)
        with self.assertRaises(sl.ListError):
            sl.merge(copy.deepcopy(stock), [('lousa', bad)])


class Built(unittest.TestCase):
    """The game with London's, Lousã's, WRC Generations' (the pack and our calendars) and Sando's lists; the tools
    faked (retoc reads and packs, UaTool turns tables into JSON and back)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(settings, 'DIR', os.path.join(self.tmp, 'app'))
        p.start()
        self.addCleanup(p.stop)
        self.game = os.path.join(self.tmp, 'ACR')
        self.paks = os.path.join(self.game, 'acr', 'Content', 'Paks')
        self.mods = os.path.join(self.paks, '~mods')
        os.makedirs(self.mods)
        self.put(self.paks, 'global', b'global')
        self.put(self.paks, 'pakchunk0-Windows', b'no tables here')
        self.put(self.paks, 'pakchunk1-Windows', index(*sl.TABLES))
        self.sets = {'zz_acrxs_registry_P': (self.mods, [TRACKS, LEVELS], 'AcrXsLn02r0'),
                     'zz_acrxs_lousa_registry_P': (self.mods, [TRACKS], 'AcrXsPtLousa'),
                     'pakchunk99-WrcgStages_P': (self.mods, [TRACKS, LEVELS], 'WrcgKeSS1'),
                     'pakchunk99-SandoRegistry_2_P': (self.paks, [TRACKS, LEVELS], 'SandoChlBio')}
        for stem, (d, tables, _r) in self.sets.items():
            self.put(d, stem, index(*tables))
        self.put(self.mods, 'zz_acrxs_s_acrxsln02r0_P', b'a stage: DT_PacenoteAcrXsLn02r0')   # (no tables: not a list)
        self.tool = os.path.join(self.tmp, 'tool')
        for rel in ('bin/retoc/retoc.exe', 'bin/uatool/UaTool.exe', 'bin/acr_stage.usmap'):
            os.makedirs(os.path.dirname(os.path.join(self.tool, rel)), exist_ok=True)
            open(os.path.join(self.tool, rel), 'wb').close()
        self.work = os.path.join(self.tmp, 'drive', 'ACRDaily-build', 'stagelist')
        p = mock.patch.object(sl, 'work_dir', lambda g: self.work)
        p.start()
        self.addCleanup(p.stop)
        self.written, self.read = {}, []
        p = mock.patch('acr_daily.community.game_build', return_value='25170642')
        p.start()
        self.addCleanup(p.stop)

    @staticmethod
    def put(d, stem, utoc):
        with open(os.path.join(d, stem + '.utoc'), 'wb') as f:
            f.write(utoc)
        for x in ('ucas', 'pak'):
            with open(os.path.join(d, stem + '.' + x), 'wb') as f:
                f.write(stem.encode())

    def fake(self, args, what):
        if args[1] == 'to-legacy':
            src, out = args[-2], args[-1]
            stems = [n[:-len('.utoc')] for n in os.listdir(src) if n.endswith('.utoc') and not n.startswith('global')]
            assert all(not s.startswith(sl.NAME) for s in stems)                 # (never our own list as a set's)
            have = set()
            for s in stems:
                with open(os.path.join(src, s + '.utoc'), 'rb') as f:
                    data = f.read()
                have |= {t for t in sl.TABLES if sl._CHUNKS[t] in data}
            for t in have:
                if t.rsplit('/', 1)[-1] in args[args.index('--filter') + 1] or (
                        args[args.index('--filter') + 1] == 'Database/Main/' and t.startswith('Database/Main/')):
                    p = os.path.join(out, 'acr', 'Content', 'Data', *t.split('/')) + '.uasset'
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, 'w', encoding='utf-8') as f:
                        f.write(','.join(stems))
        elif args[1] == 'dumpjson':
            with open(args[2], encoding='utf-8') as f:
                stems = f.read().split(',')
            name = os.path.basename(args[2])[:-len('.uasset')]
            self.read.append((stems, name))
            rows = [row('Wales', 'W')]
            names = ['Wales', 'W']
            if stems != ['pakchunk1-Windows']:
                r = self.sets[stems[0]][2]
                if isinstance(r, list):                                         # (a copy's own rows, as they are)
                    rows = copy.deepcopy(r)
                    names = [x['Name'] for x in r]
                else:
                    rows.append(row(r, r + 'Location'))
                    names += [r, r + 'Location']
            with open(args[-1], 'w', encoding='utf-8') as f:
                json.dump(table(rows, names), f)
        elif args[1] == 'fromjson':
            with open(args[2], encoding='utf-8') as f:
                self.written[os.path.basename(args[-1])] = json.load(f)
            open(args[-1], 'wb').close()
        elif args[1] == 'to-zen':
            for x in sl.EXTS:
                with open(args[-1][:-len('utoc')] + x, 'wb') as f:
                    f.write(b'list ' + x.encode())

    def test_the_sets_lists_and_the_order_the_game_loads_them(self):
        found = sl.carriers(self.game)
        self.assertEqual([os.path.basename(s) for s, _t in found],
                         ['pakchunk99-WrcgStages_P', 'zz_acrxs_lousa_registry_P', 'zz_acrxs_registry_P',
                          'pakchunk99-SandoRegistry_2_P'])
        self.assertEqual(sl.sets(self.game, found), ['wrcg', 'lousa', 'acrdaily', 'sando'])
        self.assertTrue(sl.needed(self.game, found))

    def test_one_list_with_every_sets_rows_made_again_when_a_set_changes(self):
        self.assertEqual(sl.build(self.game, self.tool, run=self.fake),
                         {'wrcg': 2, 'lousa': 1, 'acrdaily': 2, 'sando': 2})
        self.assertTrue(all(os.path.isfile(os.path.join(self.mods, sl.NAME + '.' + x)) for x in sl.EXTS))
        tracks = self.written['DT_Tracks.uasset']
        # ACR Extra Stages' rows first (London, Lousã: after Stage Exporter's their Rally Weekends had no tyres and the
        # game crashed), then the others in the game's own order
        self.assertEqual([r['Name'] for r in sl._rows(tracks)],
                         ['Wales', 'AcrXsLn02r0', 'AcrXsPtLousa', 'WrcgKeSS1', 'SandoChlBio'])
        self.assertEqual(sorted(self.written), ['DT_Levels.uasset', 'DT_Tracks.uasset'])   # (only the tables sets carry)
        self.assertTrue(sl.present(self.game))
        self.assertFalse(sl.stale(self.game))
        self.assertFalse(os.path.exists(self.work))                                       # (its work folder: gone)
        self.assertNotIn(sl.NAME, [os.path.basename(s) for s, _t in sl.carriers(self.game)])
        with open(os.path.join(self.mods, 'zz_acrxs_lousa_registry_P.ucas'), 'ab') as f:
            f.write(b' built again')                                                     # (Lousã installed again)
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertFalse(sl.stale(self.game))

    def test_acr_remixers_tables_bring_only_its_own_rows(self):
        # (issue #104, 5-10 Dec 2026: Thiérache taken out, Tossa put in, and Thiérache still in the game's menu with none
        # of its stages, the game crashing on it. ACR Remixer's tables, written by a REMIX day's install from the list
        # that won then, kept Thiérache's rows, and our list took them as a set's)
        for stem in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P', 'pakchunk99-SandoRegistry_2_P'):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        self.sets['tossasantfeliudemo_P'] = (self.mods, [TRACKS, LEVELS], 'WrcgTossa')
        self.put(self.mods, 'tossasantfeliudemo_P', index(TRACKS, LEVELS))
        remixer = 'pakchunk99-Tables_Stagegen_9_P'
        self.sets[remixer] = (self.mods, [TRACKS, LEVELS], [
            row('Wales', 'W', 'SG418302L6000HafrenSouth'), row('AcrXsThi04', 'Thierache'),
            row('SG418302L6000HafrenSouth', 'Wales'), row('WrcgKeSS1', 'WrcgKenya')])
        self.put(self.mods, remixer, index(TRACKS, LEVELS))
        self.put(self.mods, 'pakchunk99-SG418302L6000HafrenSouth_Stagegen_9_P', b'a stage')   # (its stage: in the game)
        sl.build(self.game, self.tool, run=self.fake)
        tracks = [r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])]
        self.assertEqual(tracks, ['Wales', 'WrcgKeSS1', 'WrcgTossa', 'SG418302L6000HafrenSouth'])
        self.assertNotIn('AcrXsThi04', tracks)                  # (Thiérache's: not in the game, not in the list)
        wales = next(r for r in sl._rows(self.written['DT_Tracks.uasset']) if r['Name'] == 'Wales')
        self.assertIn('SG418302L6000HafrenSouth', json.dumps(wales))   # (the game's row it adds its stage to: kept)
        self.assertTrue(sl.REMIXER.match('pakchunk99-Tables_Stagegen_9999_P'))    # (its later name)
        self.assertFalse(sl.REMIXER.match('pakchunk99-SG418302L6000HafrenSouth_Stagegen_9_P'))

    def test_a_remixed_stage_not_whole_in_the_game_is_left_out(self):
        # (a driver, 11 Dec 2026: ACR Remixer building 15 stages at once, stopped and the game closed under it; then no
        # rally would start and switching stage crashed the game, until ~mods was emptied. Its tables named stages that
        # weren't there, or only some of their files)
        for stem in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P', 'pakchunk99-SandoRegistry_2_P',
                     'pakchunk99-WrcgStages_P'):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        remixer = 'pakchunk99-Tables_Stagegen_9_P'
        self.sets[remixer] = (self.mods, [TRACKS, LEVELS], [
            row('Wales', 'W', 'SG1L6000HafrenSouthFullForward', 'SG2L6000HafrenSouthFullForward'),
            row('SG1L6000HafrenSouth', 'Wales'), row('SG2L6000HafrenSouth', 'Wales'), row('SG3L6000Elatia', 'Greece')])
        self.put(self.mods, remixer, index(TRACKS, LEVELS))
        self.assertTrue(sl.needed(self.game))                   # (its tables alone: our list, with only what's there)
        self.put(self.mods, 'pakchunk99-SG3L6000Elatia_Stagegen_9_P', b'a stage')          # (whole)
        self.put(self.mods, 'pakchunk99-SG2L6000HafrenSouth_Stagegen_9_P', b'a stage')     # (its .ucas empty: cut off)
        open(os.path.join(self.mods, 'pakchunk99-SG2L6000HafrenSouth_Stagegen_9_P.ucas'), 'wb').close()
        self.assertEqual(sl.remixed_in_game(self.game), {'SG3L6000Elatia'})                # (SG1: no files at all)
        sl.build(self.game, self.tool, run=self.fake)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(sorted(rows), ['SG3L6000Elatia', 'Wales'])
        self.assertEqual(rows['Wales'], row('Wales', 'W'))             # (it named stages not there: the game's own row)
        self.assertFalse(sl.stale(self.game))
        with open(os.path.join(self.mods, 'pakchunk99-SG2L6000HafrenSouth_Stagegen_9_P.ucas'), 'wb') as f:
            f.write(b'built again')                                    # (made whole again: the list made again)
        self.assertTrue(sl.stale(self.game))

    def test_a_licence_stage_is_one_of_acr_remixers_own(self):
        # (11 Dec 2026: a licence test's stage, SGN<FNV-1a of its notes><stage>, went in and the game crashed loading
        # DT_TracksTextures: our list had left its rows out and kept the game's rows naming it)
        for stem in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P', 'pakchunk99-SandoRegistry_2_P',
                     'pakchunk99-WrcgStages_P'):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        remixer = 'pakchunk99-Tables_Stagegen_9_P'
        self.sets[remixer] = (self.mods, [TRACKS, LEVELS], [
            row('Wales', 'W', 'SGNEBCD1D14HafrenSouthFullForward', 'SGN0000BEEFHafrenSouthFullForward'),
            row('SGNEBCD1D14HafrenSouth', 'Wales'), row('SGN0000BEEFHafrenSouth', 'Wales')])
        self.put(self.mods, remixer, index(TRACKS, LEVELS))
        self.put(self.mods, 'pakchunk99-SGNEBCD1D14HafrenSouth_Stagegen_9_P', b'a stage')     # (in the game, whole)
        self.assertEqual(sl.remixed_stage('SGNEBCD1D14HafrenSouthFullForward'), 'SGNEBCD1D14HafrenSouth')
        self.assertEqual(sl.remixed_in_game(self.game), {'SGNEBCD1D14HafrenSouth'})
        sl.build(self.game, self.tool, run=self.fake)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(sorted(rows), ['SGNEBCD1D14HafrenSouth', 'Wales'], 'its rows kept; the one not in the game: out')
        self.assertEqual(rows['Wales'], row('Wales', 'W'), 'naming a stage not in the game: the game\'s own row')
        # with the other one in the game too: the remixer's Wales row, naming both
        self.put(self.mods, 'pakchunk99-SGN0000BEEFHafrenSouth_Stagegen_9_P', b'a stage')
        sl.build(self.game, self.tool, run=self.fake)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(sorted(rows), ['SGN0000BEEFHafrenSouth', 'SGNEBCD1D14HafrenSouth', 'Wales'])
        self.assertIn('SGN0000BEEFHafrenSouth', json.dumps(rows['Wales']))

    def test_one_under_the_old_name_is_made_again_under_the_new(self):
        old = sl.OLD_NAMES[0]
        self.put(self.mods, old, index(*sl.TABLES))                                       # (an older app's list)
        self.assertNotIn(old, [os.path.basename(s) for s, _t in sl.carriers(self.game)])  # (never read as a set's)
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(sorted(n for n in os.listdir(self.mods) if n.startswith('zz_acrdaily_stagelist')),
                         sorted(sl.NAME + '.' + x for x in sl.EXTS))
        self.assertFalse(sl.stale(self.game))

    def test_none_on_a_game_build_its_mappings_dont_read(self):
        sl.build(self.game, self.tool, run=self.fake)
        with mock.patch('acr_daily.community.game_build', return_value='25300000'):          # (the game updated)
            self.assertFalse(sl.needed(self.game))
            self.assertIsNone(sl.build(self.game, self.tool, run=self.fake))
        self.assertFalse(sl.present(self.game))

    def test_the_games_07_with_the_apps_own_mappings(self):
        """The game's 0.7 (build 26756580) changed the calendars' and the loading screens' tables: Sando's mappings read
        them as no table. Its own mappings are in the app (MAPPINGS\\26756580.usmap, dumped from the game by UE4SS):
        the list is made with them, and the old build still with Sando's."""
        self.assertTrue(os.path.isfile(os.path.join(sl.MAPPINGS, '26756580.usmap')))
        used = []
        with mock.patch('acr_daily.community.game_build', return_value='26756580'):
            self.assertTrue(sl.supported(self.game))
            self.assertEqual(sl.tools(self.tool, self.game)['usmap'], os.path.join(sl.MAPPINGS, '26756580.usmap'))
            sl.build(self.game, self.tool, run=lambda a, w: (used.append(a[3]) if a[1] in ('dumpjson', 'fromjson') else None,
                                                              self.fake(a, w)))
        self.assertTrue(used and all(u == os.path.join(sl.MAPPINGS, '26756580.usmap') for u in used))
        self.assertEqual(sl.tools(self.tool, self.game)['usmap'], os.path.join(self.tool, 'bin', 'acr_stage.usmap'))
        with mock.patch('acr_daily.community.game_build', return_value='26999999'):        # (a build with none: not made)
            self.assertFalse(sl.supported(self.game))
            self.assertIsNone(sl.mappings(self.game))

    def test_one_set_needs_none_and_ours_goes(self):
        sl.build(self.game, self.tool, run=self.fake)
        for stem in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P', 'pakchunk99-SandoRegistry_2_P'):
            d = self.sets[stem][0]
            for x in ('utoc', 'ucas', 'pak'):
                os.rename(os.path.join(d, stem + '.' + x), os.path.join(d, stem + '.' + x + '.acrdaily-off'))
        self.assertTrue(sl.stale(self.game))                                              # (parked: not in the game)
        self.assertFalse(sl.needed(self.game))
        self.assertIsNone(sl.build(self.game, self.tool, run=self.fake))
        self.assertFalse(sl.present(self.game))

    def test_one_that_cant_be_made_leaves_none_of_ours(self):
        sl.build(self.game, self.tool, run=self.fake)

        def broken(args, what):
            if args[1] == 'fromjson':
                raise sl.ListError('build', 'writing failed')
            self.fake(args, what)
        with self.assertRaises(sl.ListError):
            sl.build(self.game, self.tool, run=broken)
        self.assertFalse(sl.present(self.game))                       # (an old list would name stages not there)
        shutil.rmtree(os.path.join(self.tool, 'bin', 'uatool'))
        with mock.patch.object(settings, 'DIR', os.path.join(self.tmp, 'none')), self.assertRaises(sl.ListError) as e:
            sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(e.exception.kind, 'tools')

    def test_sandos_tools_from_his_stage_download_when_there_is_no_export_tool(self):
        self.assertIsNone(sl.tools(None))
        b = os.path.join(settings.DIR, 'community', 'sando-chile-biobio-0.4.2', 'files', 'bin')
        for rel in ('retoc/retoc.exe', 'uatool/UaTool.exe', 'acr_stage.usmap'):
            os.makedirs(os.path.dirname(os.path.join(b, rel)), exist_ok=True)
            open(os.path.join(b, rel), 'wb').close()
        self.assertEqual(sl.tools(None)['uatool'], os.path.join(b, 'uatool', 'UaTool.exe'))
        self.assertEqual(sl.tools(self.tool)['uatool'], os.path.join(self.tool, 'bin', 'uatool', 'UaTool.exe'))


if __name__ == '__main__':
    unittest.main()
