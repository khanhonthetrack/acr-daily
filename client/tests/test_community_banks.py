"""A car with sound banks of its own (ACR Launcher's Focus and Quattro): its containers go into ~mods, its banks beside the
game's, REMOVE takes out both, and a copy another tool put in is asked about first."""
import copy
import os
import zipfile

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_community import Base, cm, sha

FOLDER = 'FMod/Desktop/EngExh/General'
BANK = 'FMB_I4FordFocusWRC01EngExh01.bank'
STEM = 'FordFocusWRC01_P'
SUB = os.path.join('Cars', 'Ford Focus RS WRC 01')


class Banks(Base):
    def setUp(self):
        super().setUp()
        self.car = {STEM + '.pak': b'pak', STEM + '.ucas': b'ucas' * 99, STEM + '.utoc': b'utoc'}
        zpath = os.path.join(self.tmp, 'car.zip')
        with zipfile.ZipFile(zpath, 'w') as z:
            for n, b in self.car.items():
                z.writestr('acr/Content/Paks/~mods/Cars/Ford Focus RS WRC 01/' + n, b)
            z.writestr('acr/Content/%s/%s' % (FOLDER, BANK), b'sound')
        with open(zpath, 'rb') as f:
            zb = f.read()
        self.zpath = zpath
        self.item = {'id': 'acrlauncher-focus-wrc-2001', 'kind': 'car', 'package': {
            'version': '1.0', 'acrBuild': '25170642', 'zip': {'name': 'car.zip', 'size': len(zb), 'sha256': sha(zb), 'url': 'https://x.example/car.zip'},
            'files': [{'name': n, 'size': len(b), 'sha256': sha(b)} for n, b in self.car.items()]
            + [{'name': BANK, 'folder': FOLDER, 'size': 5, 'sha256': sha(b'sound')}]}}
        self.general = os.path.join(self.game, 'acr', 'Content', *FOLDER.split('/'))
        self.man = cm.manifest(self.item)

    def put(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)

    def test_in_and_out_and_the_games_own_banks_stay(self):
        self.put(os.path.join(self.general, 'FMB_Game.bank'), b'game')
        cm.install(self.game, self.man, self.zpath)
        self.assertEqual(self.mods(), sorted([*self.car, cm.INSTALLED]))
        self.assertEqual(sorted(os.listdir(self.general)), sorted([BANK, 'FMB_Game.bank']))
        self.assertEqual(cm.installed(self.game)[self.item['id']]['banks'], [FOLDER + '/' + BANK])
        self.assertEqual(cm.status(self.item, self.man, self.game), 'installed')
        cm.install(self.game, self.man, self.zpath)              # (REPAIR: its own bank isn't in the way)
        cm.uninstall(self.game, self.item['id'])
        self.assertEqual(self.mods(), [])
        self.assertEqual(os.listdir(self.general), ['FMB_Game.bank'])

    def test_a_missing_bank_shows(self):
        from acr_daily import modhealth
        cm.install(self.game, self.man, self.zpath)
        rec = cm.installed(self.game)[self.item['id']]
        self.assertEqual(modhealth.item(self.game, self.item, rec)[0], modhealth.GOOD)
        os.remove(os.path.join(self.general, BANK))
        self.assertEqual(modhealth.item(self.game, self.item, rec)[0], modhealth.BAD)

    def test_the_launchers_copy_is_asked_about_then_replaced(self):
        for n, b in self.car.items():
            self.put(os.path.join(cm.mods_dir(self.game), SUB, n), b)
        self.put(os.path.join(self.general, BANK), b'an older sound')
        with self.assertRaises(cm.CommunityError) as e:
            cm.install(self.game, self.man, self.zpath)
        self.assertEqual(e.exception.kind, 'clash')
        self.assertEqual(len(cm.clashes(self.game, self.man)), 4)
        cm.install(self.game, self.man, self.zpath, force=True)
        self.assertFalse(os.path.exists(os.path.join(cm.mods_dir(self.game), SUB)))
        with open(os.path.join(self.general, BANK), 'rb') as f:
            self.assertEqual(f.read(), b'sound')
        self.assertEqual(cm.clashes(self.game, self.man), [])

    def test_only_a_bank_and_only_in_the_banks_folder(self):
        for bad in ({'folder': '../..'}, {'folder': 'FMod/Desktop/..'}, {'folder': 'Paks'}, {'folder': None},
                    {'name': 'x.dll'}, {'name': 'Master.bank'}):
            item = copy.deepcopy(self.item)
            item['package']['files'][-1].update(bad)
            with self.assertRaises(cm.CommunityError, msg=bad):
                cm.manifest(item)

    def test_a_record_with_another_path_takes_nothing_out(self):
        cm.install(self.game, self.man, self.zpath)
        d = cm.installed(self.game)
        d[self.item['id']]['banks'] = ['../precious.txt']
        cm._save_installed(self.game, d)
        precious = os.path.join(self.game, 'acr', 'precious.txt')
        self.put(precious, b'x')
        cm.uninstall(self.game, self.item['id'])
        self.assertTrue(os.path.exists(precious))
