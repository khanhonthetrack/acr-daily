"""The list entry of a stage made with ACR Builder that came without one (stageentry.py)."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import community, drivermods, names, stagecalendars as sc, stageentry as se, stagelist as sl  # noqa: E402


def ref(name, t, r):
    return {'Name': name, 'Value': [{'Name': 'Table', 'Value': t}, {'Name': 'Row', 'Value': r}]}


def path(p):
    return {'Name': 'Value', 'Value': {'AssetPath': {'PackageName': p, 'AssetName': p.rsplit('/', 1)[-1]}}}


def text(name):
    return {'Name': name, 'TableId': 'ST_Track', 'HistoryType': 'StringTableEntry', 'Value': 'KEY'}


def stage(level, track, variant, place, surf, country):
    sectors = [{'Name': str(i), 'Value': [{'Name': 'Length', 'Value': 2.0}, ref('SurfaceType', 'SurfaceTypes', surf)]} for i in range(3)]
    return {
        se.LEVELS: {'Name': level, 'Value': [path('/Game/Levels/' + level)]},
        se.TRACKS: {'Name': track, 'Value': [text('Name'), ref('Map', 'TracksTextures', track + 'Track'), ref('Asset', 'Levels', level), ref('Location', 'TracksLocations', place),
                                             {'Name': 'Variants', 'Value': [ref('0', 'TracksVariants', variant.replace('Forward', 'Reverse')), ref('1', 'TracksVariants', variant)]},
                                             ref('WeatherTypesDistribution', 'WeatherTypesDistributions', place)]},
        se.VARIANTS: {'Name': variant, 'Value': [text('Name'), text('StageName'), ref('Track', 'Tracks', track), ref('TireCompounds', 'TireCompoundsSets', surf + 'Only'),
                                                 {'Name': 'Length', 'Value': 9.1}, ref('MapSmall', 'TracksTextures', 'm'), ref('ElevationMap', 'TracksTextures', 'e'),
                                                 {'Name': 'DataLayers', 'Value': [ref('0', 'DataLayers', track + 'Actors')]}, {'Name': 'Sectors', 'Value': sectors},
                                                 ref('CarsData', 'AITrackVariantsCarsData', variant), ref('WeatherConfig', 'WeatherTrackConfigs', place)]},
        se.PLACES: {'Name': place, 'Value': [text('Name'), text('HistoryAndTrivia'), ref('Logo', 'TracksLocationsLogos', place), ref('Country', 'Countries', country),
                                             {'Name': 'Tracks', 'Value': [ref('0', 'Tracks', track)]}, ref('DefaultVariant', 'TracksVariants', variant)]},
        se.TEXTURES: {'Name': track + 'Track', 'Value': [path('/Game/UI/T_' + track)]}}


GAME = [stage('AlsaceS4Saverne', 'Saverne', 'AlsaceS4SaverneFullForward', 'Alsace', 'Tarmac', 'France'),
        stage('WelesS4HafrenSouth', 'WalesS4HafrenSouth', 'WelesS4HafrenSouthFullForward', 'Wales', 'Gravel', 'Wales'),
        stage('GreeceS3Elatia', 'GreeceS3Elatia', 'GreeceS3ElatiaFullForward', 'Greece', 'Gravel', 'Greece')]
BASES = {t: [s[t] for s in GAME] for t in se.TABLES}


def refs(row):
    return {p['Name']: sc._ref(p)[1] for p in row['Value'] if isinstance(p.get('Value'), list) and {'Table', 'Row'} == {x.get('Name') for x in p['Value']}}


class Entry(unittest.TestCase):
    def test_tarmac_on_a_gravel_level(self):
        """Route de Saint Etienne: tarmac, built on Elatia in Greece. Its tyres are tarmac's, its data layers and weather Elatia's (another
        level's crashed the game)."""
        before = json.dumps(BASES)
        r = se.rows(BASES, 'AcrbRoute', 'GreeceS3Elatia', 16.7, 'Tarmac', 'A Place', 'A Name')
        self.assertEqual(json.dumps(BASES), before, "the game's own rows as they were")
        v, t, p, lv = (r[k][0] for k in (se.VARIANTS, se.TRACKS, se.PLACES, se.LEVELS))
        self.assertEqual([x['Name'] for x in (lv, t, v, p)], ['AcrbRoute', 'AcrbRoute', 'AcrbRouteFullForward', 'AcrbRoutePlace'])
        self.assertEqual(lv['Value'][0]['Value']['AssetPath'], {'PackageName': '/Game/ACRB/Stages/AcrbRoute/AcrbRoute', 'AssetName': 'AcrbRoute'})
        got = refs(v)
        self.assertEqual((got['Track'], got['TireCompounds'], got['CarsData'], got['WeatherConfig']), ('AcrbRoute', 'TarmacOnly', 'GreeceS3ElatiaFullForward', 'Greece'))
        self.assertEqual(sc._ref(sc._prop(v, 'DataLayers')['Value'][0])[1], 'GreeceS3ElatiaActors')
        self.assertEqual(sc._prop(v, 'Length')['Value'], 16.7)
        self.assertEqual([sc._prop(s, 'Length')['Value'] for s in sc._prop(v, 'Sectors')['Value']], [5.6] * 3)
        self.assertEqual([sc._prop(x, 'Name')['CultureInvariantString'] for x in (t, v, p)], ['A Name', 'A Name', 'A Place'])
        self.assertEqual([sc._ref(x)[1] for x in sc._prop(t, 'Variants')['Value']], ['AcrbRouteFullForward'], 'one way only')
        self.assertEqual((refs(t)['Location'], refs(t)['WeatherTypesDistribution']), ('AcrbRoutePlace', 'Greece'))
        self.assertEqual((refs(p)['Country'], refs(p)['Logo'], refs(p)['DefaultVariant']), ('Other', 'TEST_ACR', 'AcrbRouteFullForward'))
        # every row it names of its own is there
        have = {x['Name'] for k in se.TABLES for x in r[k]}
        self.assertLessEqual({x for k in se.TABLES for y in r[k] for x in refs(y).values() if x.startswith('Acrb')}, have)

    def test_as_one_more_sets_table(self):
        base = {'NameMap': ['DT_Tracks', 'Saverne'], 'NamesReferencedFromExportDataCount': 2, 'Imports': [], 'Exports': [{'Table': {'Data': copy.deepcopy(BASES[se.TRACKS])}}]}
        own = se.rows(BASES, 'AcrbRoute', 'GreeceS3Elatia', 1.0, 'Gravel', 'P', 'N')[se.TRACKS]
        a = se.table(base, own)
        self.assertEqual([r['Name'] for r in sl._rows(a)], ['AcrbRoute'])
        self.assertEqual(len(sl._rows(base)), 3)
        self.assertIn('AcrbRoutePlace', a['NameMap'])
        self.assertNotIn('AcrbRoutePlace', base['NameMap'])

    def test_its_length_from_its_pace_notes(self):
        def note(at, *words):
            return {'Name': 'R', 'Value': [{'Name': 'SplineDistanceM', 'Value': at}, {'Name': 'TokenList', 'Value': [{'Name': 'Tokens', 'Value': [{'Value': w} for w in words]}]}]}
        # (the Cévennes stages, by ACR Builder's own record: 12.679, 8.095 and 16.682 km)
        for at, km in ((12953, 12.7), (8340, 8.1), (16934, 16.7)):
            self.assertEqual(se.length([note(310, 'Right3'), note(at, 'Finish'), note(at + 300, 'SlowDown', 'StopAtMarshals')]), km)
        self.assertIsNone(se.length([note(310, 'Right3')]))

    def test_its_surface(self):
        self.assertEqual(se.surface(b'..MI_AcrbA_Goudron.uasset', 'AcrbA'), 'Tarmac')
        self.assertEqual(se.surface(b'..MI_AcrbATile0_AsphaltOuter.uasset', 'AcrbA'), 'Gravel')     # (Olympus has one such piece)

    def test_its_names_say_what_the_site_knows(self):
        self.assertEqual(se.names('AcrbStradaProvinciale72DelPassoDelle'), ('Strada Provinciale 72 Del Passo Delle',) * 2)
        for track, places in (('CRITERIUM DES CEVENNES 2026 SS1-', ['CRITERIUM DES CEVENNES 2026']), ('Durdos 556 Haj Durdos 556 Haj', []),
                              ('Spain San Miguel', [None, 'Spain']), ('ITALY SASSOROSSO UP', ['Italy'])):
            place, name = se.names('AcrbX', track, places)
            self.assertTrue(names.same_track((place + ' ' + name)[:32], {'track': track}), track)

    def test_what_the_site_learns_later(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(community.mods_dir(d))
        community._save_installed(d, {'mod-7': {'files': [], 'mod': True, 'about': {'name': 'X'}}, 'london': {'files': []}})
        m = {'mod-7': {'about': {'tracks': {'AcrbX': 'Spain X'}}}, 'london': {}}
        self.assertTrue(drivermods.renew(d, m))
        self.assertEqual(community.installed(d)['mod-7']['about'], {'name': 'X', 'tracks': {'AcrbX': 'Spain X'}})
        self.assertFalse(drivermods.renew(d, m), 'nothing new')
        self.assertFalse(drivermods.renew(None, m))
        item = {'id': 'mod-7', 'name': 'X', 'location': 'Spain', 'stages': [{'stageId': 'AcrbX', 'name': 'X', 'track': 'Spain X'}, {'stageId': 'AcrbY', 'name': 'Y'}]}
        self.assertEqual(drivermods.fill(item, {})['about']['tracks'], {'AcrbX': 'Spain X'})


class Host(unittest.TestCase):
    def test_the_level_whose_cells_it_has(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        a, b, c = 'A' * 25, 'B' * 25, 'C' * 25
        for n, data in (('pakchunk1-Windows', 'AlsaceS4Saverne.umap\0%s.umap\0%s.umap' % (a, b)), ('pakchunk2-Windows', 'GreeceS3Elatia.umap\0%s.umap' % c)):
            with open(os.path.join(d, n + '.utoc'), 'wb') as f:
                f.write(data.encode())
        with mock.patch.object(sl, '_paks', return_value=d):
            lv = ['AlsaceS4Saverne', 'GreeceS3Elatia']
            self.assertEqual(se.host('g', ('x/%s.umap y/%s.umap' % (a, b)).encode(), lv), 'AlsaceS4Saverne')
            self.assertEqual(se.host('g', ('%s.umap' % c).encode(), lv), 'GreeceS3Elatia')
            self.assertIsNone(se.host('g', b'nothing', lv))
            self.assertIsNone(se.host('g', ('%s.umap' % ('D' * 25)).encode(), lv))


if __name__ == '__main__':
    unittest.main()
