"""carlist.py: one car list for the community's cars, and X7R1's Puma in DOWNLOADS (two versions of one car)."""
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import carlist as cl  # noqa: E402
from acr_daily import community as cm  # noqa: E402
from acr_daily import modhealth  # noqa: E402
from acr_daily import settings  # noqa: E402
from acr_daily import stagelist as sl  # noqa: E402

IMPORTS = [{'ObjectName': 'FMODBankLookup'}]


def bank_list(banks):
    """The sound bank list as UaTool reads it: the outer table first, a table of one bank each, the package last."""
    ex = [{'ObjectName': 'DataTable', 'OuterIndex': len(banks) + 2, 'CreateBeforeSerializationDependencies': [], 'Table': {'Data': []}}]
    for i, (guid, path) in enumerate(banks):
        ex.append({'ObjectName': '../x/' + path, 'OuterIndex': 1, 'CreateBeforeCreateDependencies': [1],
                   'SerializationBeforeCreateDependencies': [-1, -3],
                   'Table': {'Data': [{'Name': '<NON-LOCALIZED>', 'Value': [{'Name': 'Path', 'Value': path}]}]}})
        ex[0]['Table']['Data'].append({'Name': guid, 'Value': [{'Name': 'Banks', 'Value': i + 2}]})
        ex[0]['CreateBeforeSerializationDependencies'].append(i + 2)
    ex.append({'ObjectName': 'FMBL_BankLookup', 'OuterIndex': 0})
    return {'NameMap': ['DataTable'] + [g for g, _p in banks], 'NamesReferencedFromExportDataCount': 1 + len(banks),
            'Imports': copy.deepcopy(IMPORTS), 'Exports': ex, 'DependsMap': [[] for _ in ex], 'Generations': [{'ExportCount': len(ex), 'NameCount': 9}]}


def paths(asset):
    return {k: v[0]['Value'][0]['Value'] for k, v in cl.bank_rows(asset).items()}


REF = 'UAssetAPI.PropertyTypes.Objects.ObjectPropertyData, UAssetAPI'


def liveries(*rows, unknown=0):
    """DT_Liveries as UaTool writes it: rows (name, the class of its stickers), each class an import in a package of its own."""
    names, imports, data = ['DT_Liveries'], [], []
    for _i in range(unknown):
        imports.append({'ObjectName': 'UnknownExport', 'ClassName': 'Object', 'OuterIndex': 0})
    for name, cls in rows:
        imports += [{'ObjectName': cls + '_C', 'ClassName': 'BlueprintGeneratedClass', 'OuterIndex': -len(imports) - 2},
                    {'ObjectName': '/Game/' + cls, 'ClassName': 'Package', 'OuterIndex': 0}]
        data.append({'Name': name, 'Value': [{'$type': REF, 'Name': 'StickersProjectorsClass', 'Value': -len(imports) + 1}]})
        names += [name, cls + '_C', '/Game/' + cls]
    return {'NameMap': names, 'NamesReferencedFromExportDataCount': len(names), 'Imports': imports,
            'Exports': [{'ObjectName': 'DT_Liveries', 'Table': {'Data': data}, 'CreateBeforeSerializationDependencies': [d['Value'][0]['Value'] for d in data]}]}


def classes(asset):
    """{row: (its class, the package it is in)}."""
    im, out = asset['Imports'], {}
    for r in sl._rows(asset):
        x = im[-r['Value'][0]['Value'] - 1]
        out[r['Name']] = (x['ObjectName'], im[-x['OuterIndex'] - 1]['ObjectName'])
    return out


class Rows(unittest.TestCase):
    def test_each_cars_liveries_keep_the_class_of_its_own(self):
        """ACR Launcher's Audi beside X7R1's Puma: 'DT_Liveries refers to other packages', no list, and one car of the two (30 Dec 2026)."""
        stock = liveries(('Fiat', 'BC_Fiat'))
        audi, puma = liveries(('Fiat', 'BC_Old'), ('Audi', 'BC_Audi'), unknown=5), liveries(('Puma', 'BC_Puma'), ('Puma_2', 'BC_Puma'), unknown=2)
        m, brought = cl.merge_rows(stock, [('Audi_P', audi), ('Puma_P', puma)])
        self.assertEqual(brought, {'Audi_P': ['Audi'], 'Puma_P': ['Puma', 'Puma_2']})
        self.assertEqual(classes(m), {'Fiat': ('BC_Fiat_C', '/Game/BC_Fiat'), 'Audi': ('BC_Audi_C', '/Game/BC_Audi'),
                                      'Puma': ('BC_Puma_C', '/Game/BC_Puma'), 'Puma_2': ('BC_Puma_C', '/Game/BC_Puma')})
        self.assertEqual(len(m['Imports']), 6, 'each once')
        self.assertEqual(len(m['Exports'][0]['CreateBeforeSerializationDependencies']), 3, 'loaded before the table is')
        self.assertIn('/Game/BC_Puma', m['NameMap'])

    def test_a_reference_nobody_can_name_is_said_with_the_car(self):
        bad = liveries(('Bad', 'BC_Bad'))
        bad['Imports'][0]['ObjectName'] = 'UnknownExport'
        with self.assertRaises(cl.CarError) as e:
            cl.merge_rows(liveries(('Fiat', 'BC_Fiat')), [('Bad_P', bad)])
        self.assertEqual(e.exception.who, 'Bad_P')


class Banks(unittest.TestCase):
    STOCK = [('{A}', 'a.bank'), ('{B}', 'b.bank')]

    def test_both_cars_banks_go_in(self):
        evo = bank_list(self.STOCK + [('{E}', 'evo.bank')])
        puma = bank_list([('{P}', 'puma.bank'), ('{Q}', 'puma2.bank')] + self.STOCK)      # (another order: other numbers)
        m = cl.merge_banks(bank_list(self.STOCK), [puma, evo])
        self.assertEqual(paths(m), {'{A}': 'a.bank', '{B}': 'b.bank', '{E}': 'evo.bank', '{P}': 'puma.bank', '{Q}': 'puma2.bank'})
        self.assertEqual(len(m['Exports']), 7)
        self.assertEqual((len(m['DependsMap']), m['Generations'][0]['ExportCount']), (7, 7))
        self.assertTrue({'{E}', '{P}', '{Q}'} <= set(m['NameMap']))
        self.assertEqual(m['Exports'][0]['CreateBeforeSerializationDependencies'], [2, 3, 5, 6, 7])
        self.assertTrue(all(e['OuterIndex'] == 1 for e in m['Exports'][4:]))
        self.assertEqual(paths(evo)['{E}'], 'evo.bank', "the car's own copy isn't touched")

    def test_the_same_bank_twice_goes_in_once_and_a_changed_one_is_the_last_cars(self):
        one = bank_list(self.STOCK + [('{E}', 'evo.bank')])
        two = bank_list([('{A}', 'louder.bank'), ('{B}', 'b.bank'), ('{E}', 'evo.bank')])
        m = cl.merge_banks(bank_list(self.STOCK), [one, two])
        self.assertEqual(paths(m), {'{A}': 'louder.bank', '{B}': 'b.bank', '{E}': 'evo.bank'})

    def test_other_imports_are_refused(self):
        bad = bank_list(self.STOCK)
        bad['Imports'] = []
        with self.assertRaises(cl.ListError):
            cl.merge_banks(bank_list(self.STOCK), [bad])


class Game(unittest.TestCase):
    def setUp(self):
        self.game = tempfile.mkdtemp()
        self.paks = os.path.join(self.game, 'acr', 'Content', 'Paks')
        os.makedirs(os.path.join(self.paks, '~mods'))
        self.addCleanup(shutil.rmtree, self.game, ignore_errors=True)
        self.kept = {}
        for t, name, fn in ((settings, 'load', lambda: dict(self.kept)), (settings, 'save', self.keep),
                            (sl, 'supported', lambda _g: True)):
            p = mock.patch.object(t, name, fn)
            p.start()
            self.addCleanup(p.stop)
        self.put('pakchunk1-Windows', cl._CARS_ID)

    def keep(self, s):
        self.kept = dict(s)

    def put(self, stem, ids=b'', mods=False):
        for x in cl.sl.EXTS:
            with open(os.path.join(self.paks, '~mods' if mods else '', stem + '.' + x), 'wb') as f:
                f.write(b'x' * 20 + (ids if x == 'utoc' else b''))

    def test_needed_with_two_cars_only_in_the_games_order(self):
        self.assertFalse(cl.needed(self.game))
        self.put('zz_JJSEvo8GroupN_3000_P', cl._CARS_ID)
        self.put('SomeStage_P', b'tracks', mods=True)
        self.assertFalse(cl.needed(self.game))
        self.assertFalse(cl.due(self.game))
        self.put('pakchunk99-X7R1PumaRally1_1_P', cl._CARS_ID, mods=True)
        self.assertEqual([os.path.basename(s) for s in cl.carriers(self.game)], ['pakchunk99-X7R1PumaRally1_1_P', 'zz_JJSEvo8GroupN_3000_P'])
        self.assertTrue(cl.needed(self.game) and cl.due(self.game))
        self.assertGreater(sl.pak_order(cl.NAME), sl.pak_order('zzzzzzzzzzzzzzz_JJSGroupNOnly_3201_P'), 'above every car')

    def test_a_shared_table_of_a_mod_that_is_no_car(self):
        # (Uzu Rally Lab, 24 Dec 2026: the Japanese pack and X7R1's Puma both brought the sound banks, the Puma's copy won)
        self.put('pakchunk99-X7R1PumaRally1_1_P', cl._CARS_ID + cl._BANKS_ID, mods=True)
        self.put('zz_Names_P', cl._STRINGS_ID, mods=True)
        self.assertFalse(cl.needed(self.game), 'nothing two of them have')
        self.assertEqual(len(cl.carriers(self.game)), 1)
        self.put('zz_URLJaLangPak_P', cl._BANKS_ID + cl._STRINGS_ID, mods=True)
        self.assertEqual({os.path.basename(s) for s in cl.carriers(self.game)}, {'pakchunk99-X7R1PumaRally1_1_P', 'zz_Names_P', 'zz_URLJaLangPak_P'})
        self.assertTrue(cl.needed(self.game) and cl.due(self.game))

    def test_the_list_made_with_one_car_and_a_sound_mod(self):
        """build() with stand-ins for retoc and UaTool: a table's JSON is its .uasset."""
        self.put('Puma_1_P', cl._CARS_ID + cl._BANKS_ID, mods=True)
        self.put('zz_Voices_P', cl._BANKS_ID, mods=True)
        def rows(*names):
            return {'NameMap': list(names), 'NamesReferencedFromExportDataCount': len(names), 'Imports': [],
                    'Exports': [{'ObjectName': 'T', 'Table': {'Data': [{'Name': n, 'Value': []} for n in names]}}]}
        other = 'Database/Main/CarSelection/DT_Classes'
        stock = [('{A}', 'a.bank')]
        held = {'pakchunk1-Windows': {cl.CARS: rows('Evo'), other: rows('R5'), cl.BANKS: bank_list(stock)},
                'Puma_1_P': {cl.CARS: rows('Evo', 'Puma'), other: rows('R5', 'Rally1'), cl.BANKS: bank_list(stock + [('{P}', 'puma.bank')])},
                # (no car, with an old copy of a car table: not taken from it)
                'zz_Voices_P': {other: rows('Old'), cl.BANKS: bank_list(stock + [('{J}', 'ja.bank')])}}
        made = {}

        def read(_t, _run, _game, stems, out, _filters):
            for s in stems:
                for table, asset in (made if os.path.basename(s) == cl.NAME else held[os.path.basename(s)]).items():
                    p = os.path.join(out, 'acr', 'Content', 'Data', *table.split('/')) + '.uasset'
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, 'w') as f:
                        json.dump(asset, f)

        def run(args, _what):
            if args[1] in ('dumpjson', 'fromjson'):
                shutil.copyfile(args[2], args[4])
                return
            for t, p in cl._tables(args[-2]).items():
                with open(p) as f:
                    made[t] = json.load(f)
            for x in sl.EXTS:
                with open(args[-1][:-len('utoc')] + x, 'wb') as f:
                    f.write(b'made')
        usmap = os.path.join(self.game, 'x.usmap')
        open(usmap, 'w').close()
        with mock.patch.object(sl, '_read', read), mock.patch.object(sl, 'work_dir', lambda g: os.path.join(g, 'work', 'list')), \
                mock.patch.object(sl, 'tools', lambda *_a: {'retoc': 'r', 'uatool': 'u', 'usmap': usmap}):
            self.assertIsNotNone(cl.build(self.game, run=run))
        self.assertEqual(set(made), {cl.BANKS}, 'only what two of them bring')
        self.assertEqual(paths(made[cl.BANKS]), {'{A}': 'a.bank', '{P}': 'puma.bank', '{J}': 'ja.bank'})
        self.assertTrue(cl.present(self.game) and not cl.due(self.game))

    def test_a_car_that_cant_be_read_is_left_out_alone(self):
        calls = []

        def once(_game, _tool, _run, out):
            calls.append(dict(out))
            if not out:
                raise cl.CarError('Bad_P', 'Bad_P: broken')
            return {'Puma_1_P': 3}
        with mock.patch.object(cl, '_build', once):
            self.assertEqual(cl.build(self.game), {'Puma_1_P': 3})
        self.assertEqual(calls, [{}, {'Bad_P': 'Bad_P: broken'}])

    def test_a_car_that_would_load_over_the_list_goes_under_it(self):
        self.put('Puma_1_P', cl._CARS_ID, mods=True)
        self.put('Evo_9999_P', cl._CARS_ID, mods=True)
        over = cl.over_ours(cl.carriers(self.game))
        self.assertEqual([os.path.basename(s) for s in over], ['Evo_9999_P'])
        sl.lower(self.game, [], over, cl.UNDER)
        self.assertEqual(sorted(os.path.basename(s) for s in cl.carriers(self.game)), ['Evo_8997_P', 'Puma_1_P'])
        self.assertEqual(cl.over_ours(cl.carriers(self.game)), [])

    def test_stale_when_a_car_changes_and_gone_when_one_is_left(self):
        self.put('zz_JJSEvo8GroupN_3000_P', cl._CARS_ID)
        self.put('pakchunk99-X7R1PumaRally1_1_P', cl._CARS_ID, mods=True)
        self.put(cl.NAME, cl._CARS_ID, mods=True)
        self.kept = {cl.SETTING: cl.signature(self.game)}
        self.assertFalse(cl.due(self.game), 'ours is no car of its own')
        with open(os.path.join(self.paks, 'zz_JJSEvo8GroupN_3000_P.ucas'), 'ab') as f:
            f.write(b'new version')
        self.assertTrue(cl.stale(self.game) and cl.due(self.game))
        for x in cl.sl.EXTS:
            os.remove(os.path.join(self.paks, 'zz_JJSEvo8GroupN_3000_P.' + x))
        self.assertTrue(cl.due(self.game))
        self.assertIsNone(cl.build(self.game, run=lambda *_a: self.fail('nothing to make')))
        self.assertFalse(cl.present(self.game) or cl.SETTING in self.kept)

    def test_no_tools_leaves_no_list_of_other_cars(self):
        self.put('One_1_P', cl._CARS_ID)
        self.put('Two_2_P', cl._CARS_ID)
        self.put(cl.NAME, cl._CARS_ID, mods=True)
        with mock.patch.object(sl, 'tools', lambda *_a: None), self.assertRaises(cl.ListError) as e:
            cl.build(self.game, run=lambda *_a: None)
        self.assertEqual((e.exception.kind, cl.present(self.game)), ('tools', False))

    def test_cars_in_folders_count_and_acr_launchers_merged_tables_dont(self):
        for d in ('Cars', 'AcrLauncher Merged Tables'):
            os.makedirs(os.path.join(self.paks, '~mods', d))
        self.put('One_1_P', cl._CARS_ID, mods=True)
        self.put(os.path.join('AcrLauncher Merged Tables', 'AcrLauncherTables_9_P'), cl._CARS_ID, mods=True)
        self.assertFalse(cl.needed(self.game), "a merged copy is no car")
        self.put(os.path.join('Cars', 'Two_2_P'), cl._CARS_ID, mods=True)
        self.assertEqual([os.path.basename(s) for s in cl.carriers(self.game)], ['One_1_P', 'Two_2_P'])
        self.assertTrue(cl.needed(self.game))
        for x in sl.EXTS:                                # (every car in its folders: ACR Launcher's to merge)
            shutil.move(os.path.join(self.paks, '~mods', 'One_1_P.' + x), os.path.join(self.paks, '~mods', 'Cars'))
        self.assertFalse(cl.needed(self.game))
        shutil.rmtree(os.path.join(self.paks, '~mods', 'AcrLauncher Merged Tables'))
        self.assertTrue(cl.needed(self.game))

    def test_the_list_is_ours_not_another_mod(self):
        self.assertTrue(modhealth._is_ours(cl.NAME, set()))


class TwoVersions(unittest.TestCase):
    """The Puma's two downloads hold files of the same names: INSTALL on one changes to it, neither is an UPDATE."""
    def setUp(self):
        self.game = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.game, ignore_errors=True)
        os.makedirs(cm.mods_dir(self.game))
        self.items = {k: self.item(k, o) for k, o in (('puma', 'puma-nocam'), ('puma-nocam', 'puma'))}
        for fn in ('game_running', 'game_build'):
            p = mock.patch.object(cm, fn, lambda *_a: None)
            p.start()
            self.addCleanup(p.stop)

    def item(self, ident, other):
        z = os.path.join(self.game, ident + '.zip')
        data = {'Puma_1_P.' + x: ('%s %s' % (ident, x)).encode() for x in ('pak', 'ucas', 'utoc')}
        with zipfile.ZipFile(z, 'w') as f:
            for n, b in data.items():
                f.writestr(n, b)
        with open(z, 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        return {'id': ident, 'kind': 'car', 'zip': z, 'package': {
            'version': '1', 'zip': {'name': ident + '.zip', 'size': os.path.getsize(z), 'sha256': sha, 'url': 'https://example.com/' + ident},
            'files': [{'name': n, 'size': len(b), 'sha256': hashlib.sha256(b).hexdigest()} for n, b in data.items()],
            'replaces': {'items': [other], 'files': [], 'swap': True}}}

    def status(self, ident):
        it = self.items[ident]
        return cm.status(it, cm.manifest(it), self.game)

    def test_install_swap_remove(self):
        self.assertEqual((self.status('puma'), self.status('puma-nocam')), ('install', 'install'))
        for ident, other in (('puma', 'puma-nocam'), ('puma-nocam', 'puma'), ('puma', 'puma-nocam')):
            it = self.items[ident]
            man = cm.manifest(it)
            self.assertEqual(cm.clashes(self.game, man), [])
            cm.install(self.game, man, it['zip'])
            self.assertEqual((self.status(ident), self.status(other)), ('installed', 'install'))
            with open(os.path.join(cm.mods_dir(self.game), 'Puma_1_P.ucas'), 'rb') as f:
                self.assertEqual(f.read(), (ident + ' ucas').encode())
            self.assertEqual(list(cm.installed(self.game)), [ident])
        cm.remove(self.game, self.items['puma'])
        self.assertEqual([n for n in os.listdir(cm.mods_dir(self.game)) if n.startswith('Puma')], [])
        self.assertEqual((self.status('puma'), self.status('puma-nocam')), ('install', 'install'))

    def test_in_and_out_within_one_tick_of_the_clock(self):
        """The folder's time the same before and after (GitHub's build, 31 Dec 2026): its button read INSTALLED after REMOVE."""
        mods, puma = cm.mods_dir(self.game), self.items['puma']
        cm.install(self.game, cm.manifest(puma), puma['zip'])
        self.assertEqual((self.status('puma'), self.status('puma-nocam')), ('installed', 'install'))   # (the other one's looks at the files)
        t = os.stat(mods).st_mtime_ns
        cm.remove(self.game, puma)
        os.utime(mods, ns=(t, t))
        self.assertEqual(self.status('puma'), 'install')

    def test_install_all_takes_one_of_the_two(self):
        from types import SimpleNamespace as NS
        from acr_daily.downloads import Downloads
        items = list(self.items.values())
        app = NS(_items=lambda _t: items, _community_man={k: cm.manifest(i) for k, i in self.items.items()},
                 _community_status=lambda x: self.status(x['id']))
        line = NS(app=app, status=lambda _k: {'button': 'INSTALL'})
        self.assertEqual(Downloads.todo(line, 'cars'), [('item', 'puma')])
        cm.install(self.game, cm.manifest(self.items['puma-nocam']), self.items['puma-nocam']['zip'])
        self.assertEqual(Downloads.todo(line, 'cars'), [], "the player's choice stays")

    def test_without_swap_it_is_an_update(self):
        cm.install(self.game, cm.manifest(self.items['puma']), self.items['puma']['zip'])
        it = json.loads(json.dumps(self.items['puma-nocam']))
        del it['package']['replaces']['swap']
        self.assertEqual(cm.status(it, cm.manifest(it), self.game), 'update')


if __name__ == '__main__':
    unittest.main()
