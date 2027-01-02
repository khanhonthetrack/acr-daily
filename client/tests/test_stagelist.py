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


def ref(tbl, rw, name='0'):
    return {'Name': name, 'Value': [{'Name': 'Table', 'Value': tbl}, {'Name': 'Row', 'Value': rw}]}


def track(name, loc, variant, kinds=('FreePractice',)):
    """A DT_Tracks row: its location, its stage, the race event types it is offered in (none: every one)."""
    return {'Name': name, 'Value': [ref('TracksLocations', loc, 'Location'),
                                    {'Name': 'Variants', 'Value': [ref('TracksVariants', variant)]},
                                    {'Name': 'RaceEventTypes', 'Value': [ref('RaceEventTypes', k, str(i)) for i, k in enumerate(kinds)]}]}


def types(r):
    return [e['Value'][1]['Value'] for e in next(p for p in r['Value'] if p['Name'] == 'RaceEventTypes')['Value']]


def calendars():
    """The game's DT_RallyWeekendCalendarPreset: Wales' three (what a new location's are copied from)."""
    def text(name, key):
        return {'Name': name, 'Flags': 0, 'HistoryType': 'StringTableEntry', 'TableId': '/Game/ST_Track.ST_Track', 'Value': key}
    rows = []
    for length, days in (('Short', 1), ('Medium', 2), ('Long', 3)):
        day = {'Name': '0', 'Value': [{'Name': 'Entries', 'Value': [
            {'Name': str(i), 'Value': [ref('PreRaceZoneConfigurations', 'ServiceParkDefault' if i == 0 else 'NoZone', 'PreRaceZone'),
                                       ref('TracksVariants', t, 'Track')]}
            for i, t in enumerate(('WelesS3HafrenNorthFullForward', 'WelesS4HafrenSouthFullForward'))]}]}
        rows.append({'Name': 'WalesWeekend' + length, 'Value': [
            text('Name', 'WEEKEND_WALES_%dDAY_NAME' % days), ref('TracksLocations', 'Wales', 'Location'),
            text('PresetDescription', 'WEEKEND_WALES_DESC'), {'Name': 'CalendarDays', 'Value': [copy.deepcopy(day) for _ in range(days)]}]})
    return table(rows, ['Wales', 'WalesWeekendShort', 'WalesWeekendMedium', 'WalesWeekendLong'])


class Without(unittest.TestCase):
    """ACR Launcher's list without a stage whose mod was taken out: that stage's rows alone go (issue #235)."""
    V, P, X = 'Database/Main/TrackSelection/DT_TracksVariants', sl.PLACES, 'Database/Main/TrackSelection/DT_TracksTextures'

    def make(self, *stages):
        """stages: (level, place). The game's own Wales, in both."""
        def tables(stages):
            def table(rows):
                return globals()['table'](rows, [])

            places = {}
            for lv, at in stages:
                places.setdefault(at, []).append(lv)
            cal = [{'Name': at + 'Weekend', 'Value': [ref('TracksLocations', at, 'Location'), {'Name': 'CalendarDays', 'Value': [
                {'Name': '0', 'Value': [{'Name': 'Entries', 'Value': [{'Name': str(i), 'Value': [ref('TracksVariants', lv + 'Fwd', 'Track')]}
                                                                    for i, lv in enumerate(lvs)]}]}]}]} for at, lvs in places.items()]
            tr = [dict(track(lv + 'Track', at, lv + 'Fwd')) for lv, at in stages]
            for r, (lv, _at) in zip(tr, stages):
                r['Value'].append(ref('Levels', lv, 'Asset'))
                r['Value'][1]['Value'].append(ref('TracksVariants', lv + 'Rev', '1'))
                r['Value'].append(ref('TracksTextures', lv + '_Map', 'Map'))
                r['Value'].append(ref('TracksTextures', 'Shared', 'TrackImage'))
            return {sl.LEVELS: table([{'Name': lv, 'Value': []} for lv, _at in stages]), sl.TRACKS: table(tr),
                    self.V: table([{'Name': lv + d, 'Value': [ref('Tracks', lv + 'Track', 'Track')]} for lv, _at in stages for d in ('Fwd', 'Rev')]),
                    self.P: table([{'Name': at, 'Value': [{'Name': 'Tracks', 'Value': [ref('Tracks', lv + 'Track', str(i)) for i, lv in enumerate(lvs)]},
                                                          ref('TracksVariants', lvs[0] + 'Fwd', 'DefaultVariant')]} for at, lvs in places.items()]),
                    self.X: table([{'Name': n, 'Value': []} for n in [lv + '_Map' for lv, _at in stages] + ['Shared']]), sl.CALENDARS: table(cal)}
        return tables(stages), tables([('Wales', 'Wales')])

    def names(self, t):
        return {k.rsplit('/DT_', 1)[-1]: [r['Name'] for r in sl._rows(a)] for k, a in t.items()}

    def test_only_what_is_the_gone_stages_own_goes(self):
        t, base = self.make(('Wales', 'Wales'), ('Fafe', 'Portugal'), ('Gone', 'Portugal'), ('Lost', 'Nowhere'), ('Tossa', 'Spain'))
        want, _b = self.make(('Wales', 'Wales'), ('Fafe', 'Portugal'), ('Tossa', 'Spain'))
        got, want = self.names(sl.without(t, base, {'Gone', 'Lost'})), self.names(want)
        self.assertNotIn('PortugalWeekend', got['RallyWeekendCalendarPreset'])
        for k in want:
            self.assertEqual([n for n in want[k] if n != 'PortugalWeekend'], got[k], k)     # (its calendar named the gone one: made anew)
        place = next(r for r in sl._rows(t[self.P]) if r['Name'] == 'Portugal')
        self.assertEqual([x['Name'] for x in place['Value'][0]['Value']], ['0'])

    def test_a_place_whose_first_stage_went_shows_one_it_has(self):
        t, base = self.make(('Gone', 'Portugal'), ('Fafe', 'Portugal'))
        sl.without(t, base, {'Gone'})
        self.assertEqual(sl._refs(sl._rows(t[self.P])[0]['Value'][1]), [('TracksVariants', 'FafeFwd')])

    def test_the_games_own_places_keep_their_stages(self):
        t, base = self.make(('Wales', 'Wales'), ('Gone', 'Wales'))
        sl.without(t, base, {'Gone'})
        place = sl._rows(t[self.P])[0]
        self.assertEqual((place['Name'], sl._refs(place['Value'][0])), ('Wales', [('Tracks', 'WalesTrack')]))

    def test_nothing_gone_nothing_changed(self):
        t, base = self.make(('Fafe', 'Portugal'))
        before = json.dumps(t)
        self.assertEqual(json.dumps(sl.without(t, base, set())), before)


class Ids(unittest.TestCase):
    def test_a_tables_package_id_is_the_games(self):
        # (as the game's own pakchunk1-Windows.utoc lists DT_Tracks: 59683ba08e4de735 0000 00 01)
        self.assertEqual(sl.package_id('/Game/Data/Database/Main/TrackSelection/DT_Tracks'), 0x35e74d8ea03b6859)
        self.assertEqual(sl._CHUNKS[TRACKS], bytes.fromhex('59683ba08e4de73500000001'))
        self.assertEqual(sl.package_id('/Game/Data/UI/Datatable/DT_LoadingScreen'), 0x6b2a005b35638a3b)

    def test_a_short_names_id_too(self):
        # (against CityHash64's other implementation here, ACR Remixer's, for every length it takes another road at)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                        'remixer', 'stagegen', 'build'))
        self.addCleanup(sys.path.pop, 0)
        import cityhash
        text = '/Game/Levels/AcrXsLn02r0/Some_Long_Folder/L_AcrXsLn02r0_Main/and/more'
        for n in range(4, len(text)):
            s = text[:n].lower().encode('utf-16-le')
            self.assertEqual(sl.cityhash64(s), cityhash.cityhash64(s), n)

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

    def test_sknn_szuter_opened_to_the_rally_weekend(self):
        # (24 Dec 2026: SKNN's RP24 Szuter, ACR Extra Stages' kit, Free Practice only in its own list: in events from 0.2.29)
        self.assertIn('sknn', sl.OPEN)
        tracks = table([track('AcrXsLB00', 'AcrXsRP24SzuterSample', 'AcrXsLB00FullForward', ('FreePractice',))],
                       ['AcrXsRP24SzuterSample', 'FreePractice', 'RaceEventTypes'])
        stages, owner = sl.open_sets(tracks, {'sknn': ['AcrXsLB00']})
        self.assertEqual(stages, {'AcrXsRP24SzuterSample': ['AcrXsLB00FullForward']})
        self.assertEqual(owner, {'AcrXsRP24SzuterSample': 'sknn'})
        self.assertEqual(types({r['Name']: r for r in sl._rows(tracks)}['AcrXsLB00']), ['FreePractice', 'Rally'])

    def test_the_open_sets_tracks_opened_to_the_rally_weekend_with_calendars_of_their_own(self):
        # (14 Dec 2026: the overtake.gg stages, Free Practice only in their own tables, in events and time trials)
        tracks = table([track('Wales', 'Wales', 'WelesS4HafrenSouthFullForward', ()),
                        track('FrencqWidehem', 'CoteOpale', 'FrencqWidehemNord'),
                        track('Crequy', 'RallyeDuTouquet', 'CrequyFullForward', ('FreePractice', 'Online')),
                        track('Fafe', 'JAnVi_Stages', 'FafeFull', ()),
                        track('WrcgFrSS1R', 'WrcgFrance', 'WrcgFrSS1RFull')],
                       ['Wales', 'CoteOpale', 'FreePractice', 'RaceEventTypes'])
        stages, owner = sl.open_sets(tracks, {'neyte': ['FrencqWidehem'], 'crequy': ['Crequy'], 'janvi': ['Fafe'],
                                              'wrcg': ['WrcgFrSS1R']})
        self.assertEqual(stages, {'CoteOpale': ['FrencqWidehemNord'], 'RallyeDuTouquet': ['CrequyFullForward'],
                                  'JAnVi_Stages': ['FafeFull']})
        self.assertEqual(owner, {'CoteOpale': 'neyte', 'RallyeDuTouquet': 'crequy', 'JAnVi_Stages': 'janvi'})
        rows = {r['Name']: r for r in sl._rows(tracks)}
        self.assertEqual(types(rows['FrencqWidehem']), ['FreePractice', 'Rally'])
        self.assertEqual(types(rows['Crequy']), ['FreePractice', 'Online', 'Rally'])   # (its own kept, Rally added)
        self.assertEqual(types(rows['Fafe']), [])                                      # (none: every mode already)
        self.assertEqual(types(rows['WrcgFrSS1R']), ['FreePractice'])                  # (not an OPEN set's: as it is)
        self.assertEqual(types(rows['Wales']), [])
        self.assertLess(tracks['NameMap'].index('Rally'), tracks['NamesReferencedFromExportDataCount'])
        # three calendars a location, keyed by its row's letters, named and described; one with its own keeps them
        cal = calendars()
        sl._rows(cal).append(dict(copy.deepcopy(sl._rows(cal)[0]), Name='TouquetWeekendShort'))
        sl._rows(cal)[-1]['Value'][1] = ref('TracksLocations', 'RallyeDuTouquet', 'Location')
        places = table([{'Name': 'CoteOpale', 'Value': [{'Name': 'Name', 'CultureInvariantString': "Côte d'Opale"}]}], ['CoteOpale'])
        keys = sl.open_calendars(cal, stages, owner, places)
        self.assertEqual(keys, {'FrencqWidehemNord': 'CoteOpale', 'CrequyFullForward': 'Touquet', 'FafeFull': 'JAnViStages'})
        got = {r['Name']: r for r in sl._rows(cal)}
        self.assertTrue({'CoteOpaleWeekendShort', 'CoteOpaleWeekendMedium', 'CoteOpaleWeekendLong', 'JAnViStagesWeekendLong'} <= set(got))
        self.assertNotIn('RallyeDuTouquetWeekendShort', got)
        name = [p for p in got['CoteOpaleWeekendMedium']['Value'] if p['Name'] == 'Name'][0]
        self.assertEqual(name['CultureInvariantString'], "Rally Côte d'Opale - 2 days")
        desc = [p for p in got['JAnViStagesWeekendShort']['Value'] if p['Name'] == 'PresetDescription'][0]
        self.assertEqual(desc['CultureInvariantString'], 'Stages by JAnVi Sim Tech (overtake.gg).')
        self.assertEqual(sl.open_calendars(calendars(), {}, {}), {})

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

    def test_the_diagnostics_name_the_tables_and_who_wins(self):
        """Issue #251: tracks installed and not in the game; the diagnostics named no file of ~mods."""
        self.put(self.mods, sl.NAME, index(*sl.LISTING))
        sub = os.path.join(self.mods, 'Tracks')
        os.makedirs(sub)
        self.put(sub, 'zz_acrb_registry_9999_P', index(TRACKS))
        os.remove(os.path.join(self.mods, 'zz_acrxs_lousa_registry_P.ucas'))
        rec = {'fafe': {'files': ['Fafe_P.pak', 'zz_acrxs_registry_P.utoc']}, 'london': {'files': ['zz_acrxs_registry_P.utoc']}}
        with mock.patch('acr_daily.community.installed', return_value=rec):
            lines = sl.describe(self.game)
        text = '\n'.join(lines)
        self.assertLess(text.index('pakchunk99-SandoRegistry_2_P'), text.index(sl.NAME))
        self.assertLess(text.index(sl.NAME), text.index('~mods/Tracks/zz_acrb_registry_9999_P'))
        self.assertIn('the game takes from zz_acrb_registry_9999_P: DT_Tracks', lines)
        won = next(x for x in lines if x.startswith('the game takes from %s: ' % sl.NAME))
        self.assertIn('DT_Levels', won)
        self.assertNotIn('DT_Tracks,', won)
        self.assertEqual([x for x in lines if 'NO .ucas' in x], [x for x in lines if 'zz_acrxs_lousa_registry_P (' in x])
        self.assertIn('installed by DOWNLOADS, but not there: fafe: Fafe_P.pak', lines)
        self.assertNotIn('london', text)
        self.assertNotIn(self.tmp, text)                                       # (no path of the player's)
        with mock.patch.object(sl, '_carrying', side_effect=OSError):
            self.assertEqual(sl.describe(self.game), ['not read: OSError'])

    def ours(self):
        out = {}
        for x in sl.EXTS:
            with open(os.path.join(self.mods, sl.NAME + '.' + x), 'rb') as f:
                out[x] = f.read()
        return out

    def fake(self, args, what):
        if args[1] == 'to-legacy':
            src, out = args[-2], args[-1]
            stems = [n[:-len('.utoc')] for n in os.listdir(src) if n.endswith('.utoc') and not n.startswith('global')]
            if stems == [sl.NAME] and 'check' in src:                            # (the list just packed, read back)
                for t, rows in self.packed.items():
                    if args[args.index('--filter') + 1].strip('/.') in t:
                        p = os.path.join(out, 'acr', 'Content', 'Data', *t.split('/')) + '.uasset'
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        with open(p, 'w', encoding='utf-8') as f:
                            f.write('packed')
                return
            assert all(not s.startswith(sl.NAME) for s in stems)                 # (never our own list as a set's)
            have = set()
            for s in stems:
                with open(os.path.join(src, s + '.utoc'), 'rb') as f:
                    data = f.read()
                have |= {t for t in (*sl.TABLES, sl.OWN_TRACKS) if sl._CHUNKS[t] in data}
            for t in have:
                f = args[args.index('--filter') + 1]
                if t.rsplit('/', 1)[-1] in f or (f in ('Database/Main/', 'Database/Rsg/') and t.startswith(f)):
                    p = os.path.join(out, 'acr', 'Content', 'Data', *t.split('/')) + '.uasset'
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, 'w', encoding='utf-8') as f:
                        f.write(','.join(stems))
        elif args[1] == 'dumpjson':
            with open(args[2], encoding='utf-8') as f:
                stems = f.read().split(',')
            name = os.path.basename(args[2])[:-len('.uasset')]
            if stems == ['packed']:
                with open(args[-1], 'w', encoding='utf-8') as f:
                    json.dump(next(j for t, j in self.packed.items() if t.endswith('/' + name)), f)
                return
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
            self.packed = {t: copy.deepcopy(self.written[t.rsplit('/', 1)[-1] + '.uasset']) for t in sl.TABLES
                           if os.path.isfile(os.path.join(args[-2], 'acr', 'Content', 'Data', *t.split('/')) + '.uasset')}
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

    def test_it_says_how_far_it_is(self):
        said = []
        sl.build(self.game, self.tool, run=self.fake, tell=said.append)
        self.assertEqual(said, sorted(said))
        self.assertGreater(len(set(said)), 15)
        self.assertLess(said[0], 0.05)
        self.assertAlmostEqual(said[-1], 1.0)
        self.assertLess(max(b - a for a, b in zip(said, said[1:])), 0.2, 'no long stand-still, no big jump')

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
        # its tables made again right after the list (remix.refresh_tables), from the same sets: the list noted as
        # theirs still (resign), not made again at every start of the app (14 Dec 2026)
        self.assertFalse(sl.stale(self.game))
        with open(os.path.join(self.mods, remixer + '.ucas'), 'ab') as f:
            f.write(b' made again')
        self.assertTrue(sl.stale(self.game))
        sl.resign(self.game)
        self.assertFalse(sl.stale(self.game))

    def test_acr_remixers_tables_above_ours_are_left_out_of_it(self):
        # (issue #140, 14 Dec 2026: a whole licence put in at once, then the game crashed as it started, on 0.2.15 and
        # on this PC. ACR Remixer's _9999_P loads over our list and its install writes its tables from ours: with its
        # rows in ours, every remixed stage was in the game's tables twice, and the last licence's stages, taken out as
        # the new ones went in, came back from the list made before)
        for stem in ('zz_acrxs_lousa_registry_P', 'pakchunk99-SandoRegistry_2_P', 'pakchunk99-WrcgStages_P'):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        remixer = 'pakchunk99-Tables_Stagegen_9999_P'
        self.sets[remixer] = (self.mods, [TRACKS, LEVELS], [
            row('Wales', 'W', 'SGNEBCD1D14HafrenSouth'), row('SGNEBCD1D14HafrenSouth', 'Wales'),
            row('AcrXsLn02r0', 'London')])
        self.put(self.mods, remixer, index(TRACKS, LEVELS))
        self.put(self.mods, 'pakchunk99-SGNEBCD1D14HafrenSouth_Stagegen_9_P', b'a stage')
        found = sl.carriers(self.game)
        self.assertTrue(sl.remixer_above(found))
        self.assertFalse(sl.remixer_above([(os.path.join(self.mods, 'pakchunk99-Tables_Stagegen_9_P'), [TRACKS])]))
        self.assertFalse(sl.needed(self.game), 'its tables and one set: the game takes its copy, no list needed')
        self.sets['tossasantfeliudemo_P'] = (self.mods, [TRACKS, LEVELS], 'WrcgTossa')
        self.put(self.mods, 'tossasantfeliudemo_P', index(TRACKS, LEVELS))
        self.assertTrue(sl.needed(self.game), 'two sets: our list (the copy its tables are written from)')
        sl.build(self.game, self.tool, run=self.fake)
        self.assertNotIn([remixer], [stems for stems, _n in self.read], 'its tables never read into our list')
        tracks = [r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])]
        self.assertEqual(tracks, ['Wales', 'AcrXsLn02r0', 'WrcgTossa'], 'no row of its own in our list')
        self.assertEqual(sl._rows(self.written['DT_Tracks.uasset'])[0], row('Wales', 'W'))
        self.assertFalse(sl.stale(self.game))
        # its tables written again (a stage put in or taken out: its install) don't make our list stale
        with open(os.path.join(self.mods, remixer + '.ucas'), 'ab') as f:
            f.write(b' made again')
        self.put(self.mods, 'pakchunk99-SGN0000BEEFHafrenSouth_Stagegen_9_P', b'another stage')
        self.assertFalse(sl.stale(self.game))
        # a list made before (its rows in it, its signature without 'remixer:above'): made again once
        s = settings.load()
        s[sl.SETTING] = s[sl.SETTING].replace(';remixer:above', ';remixed:SGNEBCD1D14HafrenSouth')
        settings.save(s)
        self.assertTrue(sl.stale(self.game))

    def test_an_old_copy_of_a_location_brings_only_the_licence_stages(self):
        """Issue #251: the remixer's tables put under our list may be weeks old. Their row of Wales names a track taken out since."""
        def loc(*tracks):
            return {'Name': 'Wales', 'Value': [{'Name': 'Tracks', 'Value': [{'Name': str(i), 'Value': t} for i, t in enumerate(tracks)]}]}

        def table(r):
            return {'Exports': [{'ObjectName': 'DT_TracksLocations', 'Table': {'Data': [r]}}]}
        lic = 'SGNEBCD1D14HafrenSouth'
        stock, old = table(loc('Hafren')), table(loc('Hafren', 'GoneTrack', lic, 'SGN0000BEEFHafrenSouth'))
        with mock.patch.object(sl, '_rows', lambda a: a['Exports'][0]['Table']['Data']), \
                mock.patch.object(sl, '_table_name', lambda a: 'DT_TracksLocations'):
            got = sl.remixer_rows(old, stock, {lic})
        self.assertEqual([e['Value'] for e in got['Exports'][0]['Table']['Data'][0]['Value'][0]['Value']], ['Hafren', lic])

    def test_tables_above_again_are_not_signed_for_a_list_with_their_rows(self):
        """Issue #140: a licence stage in the game's tables twice."""
        with mock.patch.object(sl, 'present', lambda _g: True), mock.patch.object(sl, 'signature', lambda _g: 'a;remixer:above;rows:1'):
            settings.save({sl.SETTING: 'a;remixed:SGNEBCD1D14HafrenSouth'})
            sl.resign(self.game)
            self.assertTrue(sl.stale(self.game))
            settings.save({sl.SETTING: 'b;remixer:above;rows:1'})
            sl.resign(self.game)
            self.assertFalse(sl.stale(self.game))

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

    def test_the_overtake_sets_get_a_rally_weekend_in_our_list_even_alone(self):
        # (14 Dec 2026, not checked in the game yet: Neyte's three stages and Seby31's Créquy, Free Practice only in their
        # own tables, opened to the Rally Weekend with calendars of their locations, which the app's DRIVE then uses)
        from acr_daily import rallyweekend as rw
        for stem in list(self.sets):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        self.sets['zzz_ACR_MapsTablesCrequy_100_P'] = (self.mods, [TRACKS], [track('Crequy', 'RallyeDuTouquet', 'CrequyFullForward')])
        self.put(self.mods, 'zzz_ACR_MapsTablesCrequy_100_P', index(TRACKS))
        self.assertTrue(sl.needed(self.game), 'one OPEN set alone: only our list gives it a Rally Weekend')

        def run(args, what):
            if args[1] == 'dumpjson' and os.path.basename(args[2]) == 'DT_RallyWeekendCalendarPreset.uasset':
                with open(args[2], encoding='utf-8') as f:
                    stock = f.read().split(',') == ['pakchunk1-Windows']
                if stock:
                    with open(args[-1], 'w', encoding='utf-8') as f:
                        json.dump(calendars(), f)             # (the game's calendars: Wales' copied)
                    return
            self.fake(args, what)
        self.assertEqual(sl.build(self.game, self.tool, run=run), {'crequy': 1})
        cal = {r['Name'] for r in sl._rows(self.written['DT_RallyWeekendCalendarPreset.uasset'])}
        self.assertEqual(cal - {'WalesWeekendShort', 'WalesWeekendMedium', 'WalesWeekendLong'},
                         {'RallyeDuTouquetWeekendShort', 'RallyeDuTouquetWeekendMedium', 'RallyeDuTouquetWeekendLong'})
        self.assertEqual(settings.load()[sl.LOCATIONS], {'CrequyFullForward': 'RallyeDuTouquet'})
        # Neyte's three too (each its own stage list naming its own stage): one location, three stages
        for n, (st, v) in enumerate((('FrencqWidehem', 'FrencqWidehemNord'), ('CamiersLongvilliersV2', 'CamiersLongvilliersV2Nord'),
                                     ('BernieullesRollez', 'BernieullesRollezNord'))):
            stem = '%sTables_%d_P' % (st, 13 + n)
            self.sets[stem] = (self.mods, [TRACKS], [track(st, 'CoteOpale', v)])
            self.put(self.mods, stem, index(TRACKS))
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=run)
        tracks = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual([types(tracks[n]) for n in ('Crequy', 'FrencqWidehem', 'BernieullesRollez')], [['FreePractice', 'Rally']] * 3)
        self.assertEqual(settings.load()[sl.LOCATIONS], {'CrequyFullForward': 'RallyeDuTouquet', 'FrencqWidehemNord': 'CoteOpale',
                                                         'CamiersLongvilliersV2Nord': 'CoteOpale', 'BernieullesRollezNord': 'CoteOpale'})
        # DRIVE on them: their location's calendars, a day each
        self.assertEqual(rw.location_preset('FrencqWidehemNord'), 'CoteOpaleWeekendShort')
        self.assertEqual(rw.location_preset('crequyfullforward'), 'RallyeDuTouquetWeekendShort')     # (the save's case varies)
        self.assertEqual(rw.check_itinerary([
            {'stage': 'FrencqWidehemNord', 'weather': 'WT_CLEAR', 'start': 36000, 'day': 0, 'service': True},
            {'stage': 'BernieullesRollezNord', 'weather': 'WT_CLEAR', 'start': 36000, 'day': 1, 'service': True}]), 'CoteOpaleWeekendMedium')
        with self.assertRaises(rw.SaveError):                  # (two locations: two Rally Weekends, as for the game's own)
            rw.check_itinerary([{'stage': 'FrencqWidehemNord', 'weather': 'WT_CLEAR', 'start': 36000, 'day': 0, 'service': True},
                                {'stage': 'CrequyFullForward', 'weather': 'WT_CLEAR', 'start': 40000, 'day': 0}])
        # a list made before (an older app's): made again; ours out: no Rally Weekend for them any more
        s = settings.load()
        s[sl.SETTING] = s[sl.SETTING].replace(';open:1', '')
        settings.save(s)
        self.assertTrue(sl.stale(self.game))
        sl.remove(self.game)
        self.assertNotIn(sl.LOCATIONS, settings.load())
        self.assertIsNone(rw.location_preset('FrencqWidehemNord'))

    def _only(self, sets):
        """The game with these sets alone, and retoc / UaTool faked with the game's calendars too."""
        for stem in list(self.sets):
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]
        for stem, tables, rows in sets:
            self.sets[stem] = (self.mods, tables, rows)
            self.put(self.mods, stem, index(*tables))

        def run(args, what):
            if args[1] == 'dumpjson' and os.path.basename(args[2]) == 'DT_RallyWeekendCalendarPreset.uasset':
                with open(args[2], encoding='utf-8') as f:
                    stock = f.read().split(',') == ['pakchunk1-Windows']
                if stock:
                    with open(args[-1], 'w', encoding='utf-8') as f:
                        json.dump(calendars(), f)
                    return
            self.fake(args, what)
        return run

    def test_a_stage_with_a_database_of_its_own_gets_a_rally_weekend_and_its_tables_stay_its_own(self):
        # (22 Dec 2026, Lari Hoppula's Laukaa: none of the game's tables, its own beside them)
        from acr_daily import rallyweekend as rw
        run = self._only([('zzz_rsg_laukaa01_P', [sl.OWN_TRACKS], [track('RsgLaukaa01', 'Finland', 'RsgLaukaa01R2Forward', ())])])
        self.assertEqual(sl.carriers(self.game), [])
        self.assertTrue(sl.needed(self.game))
        self.assertTrue(sl.open_present(self.game))
        self.assertEqual(sl.build(self.game, self.tool, run=run), {})
        self.assertEqual(sorted(self.written), ['DT_RallyWeekendCalendarPreset.uasset'])        # (only the calendars)
        cal = {r['Name']: r for r in sl._rows(self.written['DT_RallyWeekendCalendarPreset.uasset'])}
        self.assertTrue({'FinlandWeekendShort', 'FinlandWeekendMedium', 'FinlandWeekendLong'} <= set(cal))
        self.assertEqual(rw.location_preset('RsgLaukaa01R2Forward'), 'FinlandWeekendShort')
        self.assertFalse(sl.stale(self.game))
        with open(os.path.join(self.mods, 'zzz_rsg_laukaa01_P.ucas'), 'ab') as f:
            f.write(b' a new version')
        self.assertTrue(sl.stale(self.game))
        # ... beside another set: both in the list's calendars, its tracks in none of the list's tables
        self.sets['pakchunk98-RallyStagesListFafe_9_P'] = (self.mods, [TRACKS], [row('Wales', 'W'),
                                                                              track('RSFafeFade', 'BaltiRacingPortugal', 'RSFafeFadeFullForward')])
        self.put(self.mods, 'pakchunk98-RallyStagesListFafe_9_P', index(TRACKS))
        sl.build(self.game, self.tool, run=run)
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])], ['Wales', 'RSFafeFade'])
        self.assertEqual(settings.load()[sl.LOCATIONS], {'RsgLaukaa01R2Forward': 'Finland', 'RSFafeFadeFullForward': 'BaltiRacingPortugal'})
        self.assertEqual(rw.location_preset('RSFafeFadeFullForward'), 'BaltiRacingPortugalWeekendShort')

    def test_albert_palahis_tossa_and_semetin_in_one_list_without_his_installers_menu(self):
        # (24 Dec 2026: each stage's container has a stage list of its own, one hiding the other's; his installer's menu may
        # still name a stage taken out here)
        from acr_daily import rallyweekend as rw
        run = self._only([('tossasantfeliu_P', [TRACKS], [track('WrcgTossa', 'WrcgCostaBravaRally', 'WrcgTossaFull', ('FreePractice',))]),
                          ('semetin_30_P', [TRACKS], [track('Semetin', 'SemetinRally', 'SemetinFull', ('FreePractice', 'Rally'))]),
                          ('tramosmenu_41_P', [TRACKS], [track('Biskupice', 'SemetinRally', 'BiskupiceFull', ('FreePractice',))])])
        self.assertEqual([os.path.basename(c[0]) for c in sl.carriers(self.game)], ['tossasantfeliu_P', 'semetin_30_P'])
        self.assertTrue(sl.needed(self.game))
        sl.build(self.game, self.tool, run=run)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertTrue({'WrcgTossa', 'Semetin'} <= set(rows))
        self.assertNotIn('Biskupice', rows)
        self.assertEqual(types(rows['WrcgTossa']), ['FreePractice', 'Rally'])
        self.assertEqual(rw.location_preset('WrcgTossaFull'), 'WrcgCostaBravaRallyWeekendShort')
        self.assertEqual(rw.location_preset('SemetinFull'), 'SemetinRallyWeekendShort')
        cal = {r['Name'] for r in sl._rows(self.written['DT_RallyWeekendCalendarPreset.uasset'])}
        self.assertTrue({'WrcgCostaBravaRallyWeekendShort', 'SemetinRallyWeekendShort'} <= cal)

    def test_giraglia_gets_calendars_of_its_place(self):
        # (25 Dec 2026: vbrdjgreg's, made with ACR Map Generator: Free Practice only in its own list)
        from acr_daily import rallyweekend as rw
        run = self._only([('zz_acrmg_registry_2_P', [TRACKS],
                           [track('AcrMgGiragliaSS1', 'AcrMgGiraglia', 'AcrMgGiragliaSS1FullForward', ('FreePractice',))])])
        self.assertEqual(list(sl.sets(self.game)), ['acrmg'])
        self.assertTrue(sl.needed(self.game))
        sl.build(self.game, self.tool, run=run)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(types(rows['AcrMgGiragliaSS1']), ['FreePractice', 'Rally'])
        self.assertEqual(rw.location_preset('AcrMgGiragliaSS1FullForward'), 'AcrMgGiragliaWeekendShort')
        self.assertIn('AcrMgGiragliaWeekendLong', {r['Name'] for r in sl._rows(self.written['DT_RallyWeekendCalendarPreset.uasset'])})

    def test_the_contour_stages_and_fafe_in_one_list_with_calendars_of_their_places(self):
        # (25 Dec 2026: generaljudas' stages, each with a stage list of its own, all in one place; PF track creator's Fafe,
        # whose id has Lousã's code and whose place is its own)
        from acr_daily import rallyweekend as rw
        a, b = 'ContourLidar83d59aac2cc7', 'ContourLidar50fc9107d53d'
        run = self._only([('pakchunk99-ContourMenuLidar%s_1_P' % i[12:], [TRACKS],
                           [track(i, 'ContourCommunityStages', i + 'FullForward', ('FreePractice',))]) for i in (a, b)] + [
                          ('zz_acrxs_fafe_registry_P', [TRACKS],
                           [track('AcrXsPtFafe', 'PortugalFafe', 'AcrXsPtFafeFullForward', ('FreePractice',))])])
        self.assertIsNone(rw.location_preset('AcrXsPtFafeFullForward'))         # (never Lousã's calendar)
        self.assertEqual(sorted(sl.sets(self.game)), ['contour', 'pftrack'])
        self.assertTrue(sl.needed(self.game))
        sl.build(self.game, self.tool, run=run)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual([types(rows[n]) for n in (a, b, 'AcrXsPtFafe')], [['FreePractice', 'Rally']] * 3)
        for i in (a, b):
            self.assertEqual(rw.location_preset(i + 'FullForward'), 'ContourCommunityStagesWeekendShort')
        self.assertEqual(rw.location_preset('AcrXsPtFafeFullForward'), 'PortugalFafeWeekendShort')
        self.assertEqual(rw.location_preset('AcrXsPtLousaFullForward'), 'AcrXsPtWeekendShort')
        cal = {r['Name'] for r in sl._rows(self.written['DT_RallyWeekendCalendarPreset.uasset'])}
        self.assertTrue({'ContourCommunityStagesWeekendLong', 'PortugalFafeWeekendShort'} <= cal)

    def test_dobka_gets_calendars_of_its_place(self):
        # (29 Dec 2026: Krzysztof Dej's, its place called Polska; its id's code, Pl, is no place)
        from acr_daily import rallyweekend as rw
        run = self._only([('zz_acrxs_dobka_registry_P', [TRACKS],
                           [track('AcrXsPlDobkaTest', 'Polska', 'AcrXsPlDobkaTestFullForward', ('FreePractice',))])])
        self.assertIsNone(rw.location_preset('AcrXsPlDobkaTestFullForward'))
        self.assertEqual(list(sl.sets(self.game)), ['dobka'])
        sl.build(self.game, self.tool, run=run)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(types(rows['AcrXsPlDobkaTest']), ['FreePractice', 'Rally'])
        self.assertEqual(rw.location_preset('AcrXsPlDobkaTestFullForward'), 'PolskaWeekendShort')

    def test_two_stages_of_one_maker_bring_their_data_layers_both(self):
        # (22 Dec 2026, Balti Racing's Fafe and Ouninpohja: a stage's start, finish and marshals are in the data layers its
        # variants name; the game loads one copy of the table)
        layers = 'Database/Main/Common/DT_DataLayers'
        self._only([('pakchunk98-RallyStagesListFafe_9_P', [TRACKS, layers], 'RSFafeFade'),
                    ('pakchunk98-RallyStagesListOuninpohja_9_P', [TRACKS, layers], 'RSOuninpohjaFade')])
        self.assertEqual(sl.sets(self.game), ['balti'])
        self.assertTrue(sl.needed(self.game))
        with mock.patch.object(sl, 'open_sets', return_value=({}, {})):
            sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_DataLayers.uasset'])], ['Wales', 'RSFafeFade', 'RSOuninpohjaFade'])

    def test_a_mod_with_only_rally_plates_is_no_set_of_stages(self):
        plates = 'Database/Main/Customization/DT_StickersTrackLogos'
        self._only([('zz_plates_P', [plates], 'MyPlate'), ('zz_acrxs_registry_P', [TRACKS], 'AcrXsLn02r0')])
        self.assertEqual(sl.sets(self.game), ['acrdaily'])
        self.assertFalse(sl.needed(self.game))

    def test_one_under_the_old_name_is_made_again_under_the_new(self):
        old = sl.OLD_NAMES[0]
        self.put(self.mods, old, index(*sl.TABLES))                                       # (an older app's list)
        self.assertNotIn(old, [os.path.basename(s) for s, _t in sl.carriers(self.game)])  # (never read as a set's)
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(sorted(n for n in os.listdir(self.mods) if n.startswith('zz_acrdaily_stagelist')),
                         sorted(sl.NAME + '.' + x for x in sl.EXTS))
        self.assertFalse(sl.stale(self.game))

    def only(self, *stems):
        """These sets alone in the game."""
        for stem in [s for s in self.sets if s not in stems]:
            for x in sl.EXTS:
                os.remove(os.path.join(self.sets[stem][0], stem + '.' + x))
            del self.sets[stem]

    def launcher(self, *tables, n=998, stage='GoneStage'):
        """ACR Launcher's merged tables: the game's rows and a stage's, whose level is /Game/Levels/<stage>."""
        stem = 'AcrLauncherTables_%d_P' % n
        self.put(self.mods, stem, index(*tables))
        self.sets[stem] = (self.mods, list(tables), [row('Wales', 'W'), {'Name': stage, 'Value': [
            {'Name': 'Level', 'Value': {'AssetPath': {'PackageName': '/Game/Levels/' + stage, 'AssetName': stage}}}]}])
        return os.path.join(self.mods, stem)

    def level(self, stage, folder='Stages'):
        """A stage's own container (no tables), in a folder of ~mods."""
        d = os.path.join(self.mods, folder)
        os.makedirs(d, exist_ok=True)
        self.put(d, stage + '_P', b'x' + sl.package_id('/Game/Levels/' + stage).to_bytes(8, 'little') + b'\x00\x00\x00\x01')

    def rows(self, table):
        return [r['Name'] for r in sl._rows(self.written[table + '.uasset'])]

    def test_a_set_in_a_folder_of_mods_is_in_the_list(self):
        # (ACR Launcher sorts the mods into folders in ~mods, which the game loads too: its developer, 25 Dec 2026)
        self.only('zz_acrxs_registry_P')
        self.assertFalse(sl.needed(self.game))
        d = os.path.join(self.mods, 'Stages', 'Some Track')
        os.makedirs(d)
        self.put(d, 'SomeTrack_P', index(TRACKS, LEVELS))
        self.sets['SomeTrack_P'] = (d, [TRACKS, LEVELS], 'SomeTrack')
        self.assertTrue(sl.needed(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])], ['Wales', 'AcrXsLn02r0', 'SomeTrack'])
        self.assertFalse(sl.stale(self.game))
        shutil.rmtree(d)                                                         # (switched off in ACR Launcher)
        self.assertTrue(sl.stale(self.game))

    def test_a_stage_mod_nobody_here_knows_gets_a_rally_weekend(self):
        # (26 Dec 2026: ACR Launcher's stages in the pool like the others; most stage mods are Free Practice only)
        from acr_daily import rallyweekend as rw
        run = self._only([('SomeTrack_P', [TRACKS], [track('SomeTrack', 'Poland', 'SomeTrackFullForward')])])
        self.assertFalse(sl.needed(self.game))                                   # (a stage list alone, no stage of its own)
        self.put(self.mods, 'SomeTrackLevel_P', b'its notes: DT_PacenoteSomeTrack\x00')
        self.assertTrue(sl.needed(self.game))
        self.assertTrue(sl.open_present(self.game))
        self.assertEqual(sl.build(self.game, self.tool, run=run), {'other:sometrack_p': 1})
        self.assertEqual(types(next(r for r in sl._rows(self.written['DT_Tracks.uasset']) if r['Name'] == 'SomeTrack')), ['FreePractice', 'Rally'])
        self.assertEqual(rw.location_preset('SomeTrackFullForward'), 'PolandWeekendShort')
        self.assertFalse(sl.stale(self.game))
        self.assertTrue(sl.is_open(sl.LAUNCHER_SET))
        self.assertFalse(sl.is_open('other:pakchunk99-tables_stagegen_9999_p'))  # (ACR Remixer's: the game's own stages)

    def test_a_mod_of_the_games_own_stages_keeps_its_own_list(self):
        self._only([('NightWales_P', [TRACKS], [track('Wales', 'Wales', 'WelesS4HafrenSouthFullForward')])])
        self.put(self.mods, 'NightWalesNotes_P', b'DT_PacenoteWelesS4HafrenSouthFullForward\x00')
        self.assertFalse(sl.needed(self.game))

    def test_an_unknown_mod_written_another_way_does_not_stop_the_others(self):
        from acr_daily import rallyweekend as rw
        odd = {'Name': 'OddTrack', 'Value': [{'Name': 'Location', 'Value': 'a word'}, {'Name': 'RaceEventTypes', 'Value': 7}]}
        run = self._only([('pakchunk98-RallyStagesListFafe_9_P', [TRACKS], [track('RSFafeFade', 'BaltiRacingPortugal', 'RSFafeFadeFullForward')]),
                          ('OddTrack_P', [TRACKS], [odd])])
        self.put(self.mods, 'OddTrackLevel_P', b'DT_PacenoteOddTrack\x00')
        sl.build(self.game, self.tool, run=run)
        self.assertEqual(self.rows('DT_Tracks'), ['Wales', 'OddTrack', 'RSFafeFade'])
        self.assertEqual(rw.location_preset('RSFafeFadeFullForward'), 'BaltiRacingPortugalWeekendShort')
        self.assertIsNone(rw.location_preset('OddTrackFullForward'))

    def test_a_set_in_a_folder_alone_under_acr_remixers_tables_needs_the_list(self):
        self.only('zz_acrxs_registry_P')
        self.put(self.mods, 'pakchunk99-Tables_Stagegen_9999_P', index(TRACKS))
        self.assertFalse(sl.needed(self.game))
        d = os.path.join(self.mods, 'Stages')
        os.makedirs(d)
        for x in sl.EXTS:
            shutil.move(os.path.join(self.mods, 'zz_acrxs_registry_P.' + x), d)
        self.assertTrue(sl.needed(self.game))

    def test_acr_launchers_merged_tables_are_no_set_and_ours_covers_them(self):
        self.only('zz_acrxs_registry_P')
        plates = 'Database/Main/Customization/DT_StickersTrackLogos'
        stem = self.launcher(TRACKS, LEVELS, plates)
        self.assertNotIn(stem, [s for s, _t in sl.carriers(self.game)])
        self.assertEqual([s for s, _t in sl.launcher_paks(self.game)], [stem])
        self.assertLess(sl.pak_order(stem), sl.pak_order(sl.NAME))
        # one set is enough: theirs loads over its list, with the rows of a stage gone since
        self.assertTrue(sl.needed(self.game))
        self.assertEqual(sl.build(self.game, self.tool, run=self.fake), {'acrdaily': 2})
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])], ['Wales', 'AcrXsLn02r0'])
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_StickersTrackLogos.uasset'])], ['Wales'])
        self.assertEqual((sl.notes()['left'], sl.notes()['gone']), ({}, {'launcher': ['GoneStage']}))
        self.assertFalse(sl.stale(self.game))
        # theirs made again: ours too; theirs gone: one set shows its own
        with open(stem + '.ucas', 'ab') as f:
            f.write(b'made again')
        self.assertTrue(sl.stale(self.game))
        for x in sl.EXTS:
            os.remove(stem + '.' + x)
        self.assertFalse(sl.needed(self.game))

    def test_acr_launchers_stages_are_read_as_one_more_set(self):
        # (agreed with its developer, 25 Dec 2026: any AcrLauncherTables_*_P a stage set as the others)
        self.only('zz_acrxs_registry_P')
        self.launcher(TRACKS, LEVELS, stage='SomeTrack')
        self.level('SomeTrack')
        self.assertEqual(sl.build(self.game, self.tool, run=self.fake), {'acrdaily': 2, 'launcher': 2})
        self.assertEqual(self.rows('DT_Tracks'), ['Wales', 'AcrXsLn02r0', 'SomeTrack'])
        self.assertEqual(self.rows('DT_Levels'), ['Wales', 'AcrXsLn02r0', 'SomeTrack'])
        self.assertEqual(sl.notes()['left'], {})
        # its mod switched off there, its tables not made again yet: the stage isn't listed
        shutil.rmtree(os.path.join(self.mods, 'Stages'))
        self.assertEqual(sl.build(self.game, self.tool, run=self.fake), {'acrdaily': 2})
        self.assertEqual(self.rows('DT_Tracks'), ['Wales', 'AcrXsLn02r0'])

    def other_tool(self, *stages, n=9999):
        """Another program's list of every mod it knew, loading over ours: the game's rows and these stages'."""
        stem = 'zz_acrb_registry_%d_P' % n
        self.put(self.mods, stem, index(TRACKS, LEVELS))
        self.sets['zz_acrb_registry_997_P'] = self.sets[stem] = (self.mods, [TRACKS, LEVELS], [row('Wales', 'W')] + [{'Name': s, 'Value': [
            {'Name': 'Level', 'Value': {'AssetPath': {'PackageName': '/Game/Levels/' + s, 'AssetName': s}}}]} for s in stages])
        return stem

    def lists(self):
        return sorted(n[:-len('.utoc')] for n in os.listdir(self.mods) if n.endswith('.utoc') and ('acrb_' in n or 'stagelist' in n))

    def test_another_programs_list_goes_under_ours(self):
        # (issue #235: a zz_acrb_registry_9999_P loaded over our _999_P, and the tracks only ours has weren't in the game. Ours keeps the
        # name ACR Launcher knows: the user, 30 Dec 2026)
        from acr_daily import remix
        self.only('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P')
        sl.build(self.game, self.tool, run=self.fake)
        self.assertFalse(sl.stale(self.game))
        self.assertEqual(sl.lowered(), {})
        self.other_tool('TheirStage', 'GoneStage')
        self.level('TheirStage')
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(self.lists(), ['zz_acrb_registry_997_P', sl.NAME])
        self.assertTrue(all(os.path.isfile(os.path.join(self.mods, 'zz_acrb_registry_997_P.' + x)) for x in sl.EXTS))
        self.assertEqual(max(sl.carriers(self.game) + [(sl.NAME, [])], key=lambda c: sl.pak_order(c[0]))[0], sl.NAME)
        self.assertLess(sl.pak_order('zz_acrb_registry_997_P'), sl.pak_order('AcrLauncherTables_998_P'))
        self.assertEqual(self.rows('DT_Tracks'), ['Wales', 'AcrXsLn02r0', 'AcrXsPtLousa', 'TheirStage'], 'its stage too, not the one gone')
        self.assertEqual(sl.lowered(), {'zz_acrb_registry_997_p': 'zz_acrb_registry_9999_P'})
        self.assertFalse(sl.stale(self.game))
        with open(os.path.join(self.mods, sl.NAME + '.ucas'), 'wb') as f:
            f.write(b'WelesS4HafrenSouthFullForward AcrXsLn02r0')
        self.assertIsNone(remix.table_without(self.game, 'AcrXsLn02r0'))
        # its program makes it anew: that one takes the place of the one before
        self.other_tool('TheirStage', 'NewStage')
        self.level('NewStage')
        self.assertTrue(sl.stale(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(self.lists(), ['zz_acrb_registry_997_P', sl.NAME])
        self.assertIn('NewStage', self.rows('DT_Tracks'))
        # left behind alone (its program doesn't know it any more): ours stays over it, without the stages gone
        self.sets.pop('zz_acrb_registry_9999_P')
        self.only('zz_acrb_registry_997_P')
        shutil.rmtree(os.path.join(self.mods, 'Stages'))
        self.assertTrue(sl.needed(self.game))
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(self.rows('DT_Tracks'), ['Wales'])

    def test_one_that_cant_be_moved_stays_and_ours_isnt_made_for_ever(self):
        self.only('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P')
        stem = self.other_tool('TheirStage')
        self.level('TheirStage')
        real = os.replace

        def held(a, b):
            if a.endswith(stem + '.ucas'):
                raise PermissionError('held')
            return real(a, b)
        with mock.patch.object(sl.os, 'replace', held):
            sl.build(self.game, self.tool, run=self.fake)
            self.assertEqual(self.lists(), [stem, sl.NAME], 'whole, under its own name')
            self.assertFalse(sl.stale(self.game))
        self.assertEqual(sl.lowered(), {})

    def test_whose_lists_are_put_under_ours(self):
        self.only('zz_acrxs_registry_P')
        self.put(self.mods, 'pakchunk99-Tables_Stagegen_9999_P', index(TRACKS))
        self.launcher(TRACKS, n=1000)
        self.assertEqual(sl.over_ours(self.game, sl.carriers(self.game)), [], "not ACR Remixer's, nor ACR Launcher's")
        self.put(self.mods, 'zz_acrb_registry_997_P', index(TRACKS))              # (a file of that name there already, not one of these)
        stem = self.other_tool()
        found = sl.carriers(self.game)
        self.assertEqual([os.path.basename(s) for s in sl.over_ours(self.game, found)], [stem])
        self.assertEqual(sl.lower(self.game, found), {'zz_acrb_registry_996_P': stem})

    def test_the_lists_the_drivers_mods_bring(self):
        # (30 Dec 2026, in the game: 4 Puertas' worldlaps_menu_999_P, level with ours, won, and Rally Poland was gone. The Cévennes stages
        # on /mods bring ACR Builder's zz_acrb_registry_9999_P)
        from acr_daily import addmod, community
        self.only('zz_acrxs_registry_P')

        def mod(ident, stem, stage):
            self.put(self.mods, stem, index(TRACKS, LEVELS))
            self.level(stage)
            self.rows_of[ident] = [row('Wales', 'W'), {'Name': stage, 'Value': [{'Name': 'Level', 'Value': {'AssetPath': {
                'PackageName': '/Game/Levels/' + stage, 'AssetName': stage}}}]}]
            return {'files': [stem + '.' + x for x in ('pak', 'ucas', 'utoc')], 'version': '1', 'mod': True, 'about': {}}
        self.rows_of = {}
        one = {'mod-6': mod('mod-6', 'zz_acrb_registry_9999_P', 'CevennesA')}
        community._save_installed(self.game, one)
        self.assertTrue(sl.stale(self.game) or sl.needed(self.game))
        self.assertEqual(sl.lower(self.game, sl.carriers(self.game)), {'zz_acrb_registry_997_P': 'zz_acrb_registry_9999_P'})
        self.assertEqual(sorted(community.installed(self.game)['mod-6']['files']), ['zz_acrb_registry_997_P.' + x for x in ('pak', 'ucas', 'utoc')])
        # another mod with a list of the same name: both stay, each its own mod's
        two = dict(community.installed(self.game), **{'mod-7': mod('mod-7', 'zz_acrb_registry_9999_P', 'CevennesB'),
                                                      'mod-8': mod('mod-8', 'worldlaps_menu_999_P', 'Puertas')})
        community._save_installed(self.game, two)
        sl.lower(self.game, sl.carriers(self.game))
        got = {k: {n.rsplit('.', 1)[0] for n in r['files']} for k, r in community.installed(self.game).items()}
        self.assertEqual(got, {'mod-6': {'zz_acrb_registry_997_P'}, 'mod-7': {'zz_acrb_registry_996_P'}, 'mod-8': {'worldlaps_menu_997_P'}})
        self.assertEqual(sl.over_ours(self.game, sl.carriers(self.game)), [])
        for k, r in community.installed(self.game).items():
            self.assertTrue(all(os.path.isfile(os.path.join(self.mods, n)) for n in r['files']), k)
        # REMOVE takes out its own, and one put in from MY MODS is known by its new name too
        community.uninstall(self.game, 'mod-7')
        self.assertFalse(os.path.exists(os.path.join(self.mods, 'zz_acrb_registry_996_P.utoc')))
        self.assertTrue(os.path.exists(os.path.join(self.mods, 'zz_acrb_registry_997_P.utoc')))
        self.put(self.mods, 'zz_acrb_registry_9999_P', index(TRACKS, LEVELS))
        addmod._save(self.game, {'mine': {'name': 'Mine', 'files': ['zz_acrb_registry_9999_P.utoc']}})
        sl.lower(self.game, sl.carriers(self.game))
        self.assertEqual(addmod.added(self.game)['mine']['files'], ['zz_acrb_registry_996_P.utoc'])

    def acr_builder(self, ident='AcrbHillRoad'):
        """A stage of ACR Builder's in ~mods, with no list of its own."""
        from acr_daily import stageentry
        stem = 'acrb_s_%s_P' % ident.lower()
        self.put(self.mods, stem, b'DT_Pacenote' + ident.encode() + b'.uasset\x00MI_' + ident.encode() + b'_Goudron.uasset\x00'
                 b'ABCDEFGHIJ0123456789KLMNO.umap\x00' + sl.package_id(stageentry.package(ident)).to_bytes(8, 'little') + b'\x00\x00\x00\x01')
        return stem

    def test_a_stage_of_acr_builders_without_an_entry_gets_one(self):
        # (30 Dec 2026: five of the nine stages waiting on /mods were in ~mods and nowhere in the game)
        from acr_daily import community, stageentry
        self.only()
        self.assertFalse(sl.needed(self.game))
        stem = self.acr_builder()
        self.assertEqual([(os.path.basename(s), i) for s, i in stageentry.stages(self.game)], [(stem, 'AcrbHillRoad')])
        self.assertTrue(sl.needed(self.game), 'alone too: only our list has it')
        asked = []

        def rows(bases, ident, lv, km, surf, place, name):
            asked.append((ident, lv, km, surf, place, name))
            return {t: [row(ident + ('FullForward' if t == stageentry.VARIANTS else ''), 'x')] for t in stageentry.TABLES}
        with mock.patch.object(stageentry, 'rows', rows), mock.patch.object(stageentry, 'host', return_value='W'), \
                mock.patch.object(sl, '_levels_of', return_value={'/Game/Levels/W'}), mock.patch.object(sl, 'open_sets', return_value=({}, {})):
            self.assertEqual(sl.build(self.game, self.tool, run=self.fake), {'other:' + stem.lower(): 5})
            self.assertEqual(asked, [('AcrbHillRoad', 'Wales', 5.0, 'Tarmac', 'Hill Road', 'Hill Road')])
            self.assertEqual(self.rows('DT_TracksVariants'), ['Wales', 'AcrbHillRoadFullForward'])
            self.assertFalse(sl.stale(self.game))
            # put in from DOWNLOADS, and the site knows by now what the game calls it: the list made again under that name
            community._save_installed(self.game, {'mod-7': {'files': [stem + '.' + x for x in sl.EXTS], 'version': '1', 'mod': True, 'about': {
                'name': 'Hill Road', 'location': 'Slovakia', 'tracks': {'AcrbHillRoad': 'Slovakia Hill Road'}}}})
            self.assertTrue(sl.stale(self.game))
            sl.build(self.game, self.tool, run=self.fake)
            self.assertEqual(asked[-1][-2:], ('Slovakia', 'Hill Road'))
            # one a list in the game has already (ACR Builder's own) is left to that list
            has = 'zz_acrb_registry_5_P'
            self.sets[has] = (self.mods, [stageentry.VARIANTS, LEVELS], [row('Wales', 'W'), row('AcrbHillRoadFullForward', 'its own')])
            self.put(self.mods, has, index(stageentry.VARIANTS, LEVELS))
            n = len(asked)
            sl.build(self.game, self.tool, run=self.fake)
            self.assertEqual(len(asked), n)
        for x in sl.EXTS:
            os.remove(os.path.join(self.mods, has + '.' + x))
        # and one that can't be made is said (alone there is nothing to pack: its reason, not "packing failed"), the others go on
        with mock.patch.object(stageentry, 'host', return_value=None), mock.patch.object(sl, '_levels_of', return_value={'/Game/Levels/W'}):
            with self.assertRaises(sl.ListError) as e:
                sl.build(self.game, self.tool, run=self.fake)
            self.assertIn("AcrbHillRoad: the game's level it was built on isn't known", str(e.exception))
            self.sets[has] = (self.mods, [stageentry.VARIANTS, LEVELS], [row('Wales', 'W'), row('OtherFullForward', 'its own')])
            self.put(self.mods, has, index(stageentry.VARIANTS, LEVELS))
            sl.build(self.game, self.tool, run=self.fake)
        self.assertIn('AcrbHillRoad', sl.notes()['left']['mod-7'])

    def test_what_a_tool_says_is_wrong_not_where(self):
        # (issue #243: a player's card said only "at Program.<<Main>$>g__Run|0_0(...) / at Program.<Main>$(String[] args)")
        out = (b"Unhandled exception. System.FormatException: The name 'X' isn't in the name map\r\n"
               b"   at UAssetAPI.AssetBinaryWriter.Write(FName name)\r\n   at Program.<<Main>$>g__Run|0_0(String cmd)\r\n"
               b"   at Program.<Main>$(String[] args)\r\n")
        self.assertEqual(sl.why(out), "Unhandled exception. System.FormatException: The name 'X' isn't in the name map / "
                                      'at UAssetAPI.AssetBinaryWriter.Write(FName name)')
        self.assertEqual(sl.why(b'one\ntwo\nthree\n'), 'two / three')
        self.assertEqual(sl.why(b''), '')

    def test_which_ai_cars_drive_a_stage_is_merged_too(self):
        """Rally de Côja (31 Dec 2026) crashed the game as it loaded: it brings its row, ACR Launcher's tables have the table without it and
        win. In the launcher's second container it is the only table: nothing to complain of."""
        self.only('zz_acrxs_registry_P')
        self.sets['zz_acrmg_menu_coja_P'] = (self.mods, [LEVELS, sl.AI_CARS], 'AcrMgCoja')
        self.put(self.mods, 'zz_acrmg_menu_coja_P', index(LEVELS, sl.AI_CARS))
        self.launcher(sl.AI_CARS, n=9, stage='Mikolajki')
        self.launcher(LEVELS)
        self.level('GoneStage')
        with mock.patch.object(sl, 'open_sets', return_value=({}, {})):
            sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(self.rows('DT_AITrackVariantsCarsData'), ['Wales', 'AcrMgCoja', 'Mikolajki'])
        self.assertEqual(sl.notes()['left'], {})

    def test_one_that_cant_be_written_is_left_out_and_the_others_stay(self):
        """Issue #243: one bad stage took every other out of the game."""
        def bad(*together):
            def run(args, what):
                if args[1] == 'fromjson' and args[-1].endswith('DT_Tracks.uasset'):
                    with open(args[2], encoding='utf-8') as f:
                        have = {r['Name'] for r in sl._rows(json.load(f))}
                    if set(together) <= have:
                        raise sl.ListError('build', 'writing DT_Tracks failed: why')
                self.fake(args, what)
            return run
        self.assertEqual(sl.build(self.game, self.tool, run=bad('AcrXsPtLousa')), {'wrcg': 2, 'acrdaily': 2, 'sando': 2})
        self.assertEqual(sl.notes()['left'], {'lousa': 'writing DT_Tracks failed: why'})
        self.assertEqual(self.rows('DT_Tracks'), ['Wales', 'AcrXsLn02r0', 'WrcgKeSS1', 'SandoChlBio'])
        self.assertTrue(sl.present(self.game) and not sl.stale(self.game), 'not made again each time the app starts')
        # two that are fine alone, not together: the later one is out
        self.assertEqual(sl.build(self.game, self.tool, run=bad('WrcgKeSS1', 'SandoChlBio')), {'wrcg': 2, 'lousa': 1, 'acrdaily': 2})
        self.assertEqual(list(sl.notes()['left']), ['sando'])
        # and nothing can be written: said as before
        with self.assertRaises(sl.ListError) as e:
            sl.build(self.game, self.tool, run=bad('Wales'))
        self.assertIn('why', str(e.exception))
        self.assertFalse(os.path.exists(self.work))

    def test_a_sets_own_row_stays_over_acr_launchers_copy(self):
        names = ['DT_TracksLocations', 'Coast']

        def loc(track, more):
            return {'Name': 'Coast', 'Value': [{'Name': 'Tracks', 'Value': [ref('Tracks', track)]}, {'Name': 'Logo', 'Value': more}]}
        merged, _b, clash = sl.merge(table([], names), [('neyte', table([loc('A', 'own')], names)),
                                                        (sl.LAUNCHER_SET, table([loc('B', 'copy')], names))])
        r = sl._rows(merged)
        self.assertEqual((len(r), r[0]['Value'][1]['Value'], clash), (1, 'own', []))
        self.assertEqual([t['Value'][1]['Value'] for t in r[0]['Value'][0]['Value']], ['A', 'B'])

    def test_acr_launchers_merged_tables_aside_while_another_tool_works(self):
        from acr_daily import remix, school
        stem = self.launcher(TRACKS)
        with self.assertRaises(ZeroDivisionError), sl.launcher_aside(self.game):
            self.assertEqual(sl.launcher_paks(self.game), [])
            1 / 0
        self.assertEqual([s for s, _t in sl.launcher_paks(self.game)], [stem])
        school.set_aside(self.game)
        self.assertFalse(os.path.exists(stem + '.utoc'))
        school.put_back(self.game)
        self.assertTrue(os.path.exists(stem + '.utoc'))
        # ACR Remixer writes its menu tables from our list, not from theirs beside it; with none of ours, from theirs
        seen = []
        with mock.patch.object(remix, '_run_now', lambda *_a: seen.append(len(sl.launcher_paks(self.game)))):
            remix._run(['x'], ['tables', '--paks', self.paks])
            self.put(self.mods, sl.NAME, index(TRACKS))
            remix._run(['x'], ['tables', '--paks', self.paks])
            remix._run(['x'], ['build', '--paks', self.paks])
        self.assertEqual(seen, [1, 0, 1])

    def test_the_last_set_out_leaves_the_games_own_rows_over_acr_launchers(self):
        self.only()
        self.launcher(TRACKS)
        self.assertTrue(sl.needed(self.game))
        self.assertEqual(sl.build(self.game, self.tool, run=self.fake), {})
        self.assertEqual([r['Name'] for r in sl._rows(self.written['DT_Tracks.uasset'])], ['Wales'])
        self.assertTrue(sl.present(self.game) and not sl.stale(self.game))

    def test_acr_launchers_merged_tables_with_no_stages_change_nothing(self):
        self.only('zz_acrxs_registry_P')
        before = sl.signature(self.game)
        self.launcher('Database/Main/Common/DT_DataLayers')
        self.assertFalse(sl.needed(self.game))
        self.assertEqual(sl.signature(self.game), before)

    def test_acr_launchers_merged_tables_are_not_sando_rallys(self):
        from acr_daily import modhealth, stageswitch
        self.only('zz_acrxs_registry_P')
        self.put(self.mods, 'AcrLauncherTables_998_P', index(TRACKS) + b'DT_TracksVariants')
        self.assertEqual(stageswitch.state(self.game), {'acrdaily': 'on'})
        self.assertTrue(modhealth._is_ours('AcrLauncherTables_998_P', set()))

    def test_a_stage_missing_from_acr_launchers_tables_over_ours_is_seen(self):
        from acr_daily import remix
        self.only('zz_acrxs_registry_P')
        stem = self.launcher(remix.TRACKS_TABLE, n=1000)                         # (over any list: the game loads its copy)
        with open(stem + '.ucas', 'wb') as f:
            f.write(b'WelesS4HafrenSouthFullForward')
        self.assertEqual(remix.table_without(self.game, 'AcrXsLn02r0'), 'AcrLauncherTables_1000_P')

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
        self.assertTrue(used and all(os.path.basename(u) == '26756580.usmap' for u in used))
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

    def test_the_list_made_is_read_back_and_a_wrong_one_never_goes_in(self):
        def cut(args, what):                             # (packed with a row missing)
            self.fake(args, what)
            if args[1] == 'to-zen':
                sl._rows(self.packed[TRACKS]).pop()
        with self.assertRaises(sl.ListError) as e:
            sl.build(self.game, self.tool, run=cut)
        self.assertIn('4 of the 5 rows of DT_Tracks', str(e.exception))
        self.assertFalse(sl.present(self.game))
        # one made from these very sets before stays, whole, when making it again goes wrong
        sl.build(self.game, self.tool, run=self.fake)
        before = self.ours()
        with self.assertRaises(sl.ListError):
            sl.build(self.game, self.tool, run=cut)
        self.assertTrue(sl.present(self.game))
        self.assertFalse(sl.stale(self.game))
        real = shutil.move

        def full(a, b):                                  # (the disk full on the second file)
            if os.path.basename(os.path.dirname(a)) == 'out' and b.endswith('.ucas'):
                raise OSError('no space')
            return real(a, b)
        with mock.patch.object(sl.shutil, 'move', full), self.assertRaises(sl.ListError):
            sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(self.ours(), before)
        self.assertFalse(os.path.exists(self.work))

    def test_a_set_that_cant_be_read_is_left_out_and_the_others_go_in(self):
        def bad(args, what):
            if args[1] == 'dumpjson':
                with open(args[2], encoding='utf-8') as f:
                    if 'zz_acrxs_lousa_registry_P' in f.read():
                        raise sl.ListError('build', 'reading DT_Tracks failed')
            self.fake(args, what)
        got = sl.build(self.game, self.tool, run=bad)
        self.assertEqual(sorted(got), ['acrdaily', 'sando', 'wrcg'])
        self.assertEqual(sl.notes()['left'], {'lousa': 'reading DT_Tracks failed'})
        self.assertFalse(sl.stale(self.game), 'not made again at every start')
        sl.build(self.game, self.tool, run=self.fake)
        self.assertEqual(sl.notes(), {'left': {}, 'gaps': {}, 'converted': [], 'gone': {}})

    def test_a_set_of_an_older_build_is_read_with_its_mappings_and_written_as_the_game_has_them(self):
        old = self.sets['zz_acrxs_lousa_registry_P'][2]

        def run(args, what):
            if args[1] == 'dumpjson':
                with open(args[2], encoding='utf-8') as f:
                    lousa = 'zz_acrxs_lousa_registry_P' in f.read()
                if lousa:
                    j = table([row('Wales', 'as it was'), {'Name': old, 'Value': [
                        {'Name': 'Location', 'Value': 'Lousa'}, {'Name': 'GoneIn07', 'Value': 1}]}], ['Wales', old, 'Lousa'])
                    if not args[3].endswith('acr_stage.usmap'):     # (the game's own mappings: no table)
                        j['Exports'] = [{'Data': 'raw'}]
                    with open(args[-1], 'w', encoding='utf-8') as f:
                        json.dump(j, f)
                    return
            self.fake(args, what)
        with mock.patch('acr_daily.community.game_build', return_value='26756580'):
            sl.build(self.game, self.tool, run=run)
        rows = {r['Name']: r for r in sl._rows(self.written['DT_Tracks.uasset'])}
        self.assertEqual(rows[old], row(old, 'Lousa'), "what the game's rows don't have any more is gone")
        self.assertEqual(rows['Wales'], row('Wales', 'W'), "the game's own row, not the old build's")
        self.assertEqual(sl.notes()['converted'], ['lousa'])
        with open(os.path.join(self.mods, 'zz_acrxs_lousa_registry_P.ucas'), 'rb') as f:
            self.assertEqual(f.read(), b'zz_acrxs_lousa_registry_P', "its author's files: never changed")

    def test_a_track_that_names_a_stage_not_there_is_said(self):
        t = {'rows': [track('Fafe', 'Portugal', 'FafeFull'), track('Lost', 'Portugal', 'Nowhere')],
             'variants': {'FafeFull'}, 'places': {'Portugal'}}
        self.assertEqual(sl.gaps(t, {'balti': ['Fafe'], 'x': ['Lost']}), {'x': ['Lost']})

    def test_one_that_cant_be_made_leaves_none_of_ours(self):
        sl.build(self.game, self.tool, run=self.fake)
        with open(os.path.join(self.mods, 'zz_acrxs_lousa_registry_P.ucas'), 'ab') as f:
            f.write(b' built again')                                  # (made from other sets now)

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
