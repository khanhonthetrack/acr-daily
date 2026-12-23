"""A community car (community.py, kind 'car'): JJ SimLab's Evo VIII comes from its maker's own GitHub release, checked,
unpacked with its installer in a folder of the download, and is found in the game by its packages in Paks."""
import hashlib
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import community as cm, modhealth, settings  # noqa: E402

EXE = 'JJSimLab Evo8 Installer 2.0/JJSimLab_Evo8_Installer_2.0.exe'
EVO = {'id': 'jjsimlab-evo8', 'kind': 'car', 'install': 'manager', 'name': 'Mitsubishi Lancer Evolution VIII',
       'managerName': "JJ SimLab's Evo 8 installer",
       'carFiles': ['zz_JJSEvo8Standalone2_P.pak', 'zz_JJSEvo8Standalone2_P.ucas', 'zz_JJSEvo8Standalone2_P.utoc'],
       'download': {'version': '2.0', 'acrBuild': '26756580', 'name': 'JJSimLab_Mitsubishi_Evo_VIII_ACR_v2.0.zip',
                    'url': 'https://github.com/JJSimLab/Mitsubishi-Evo-VIII-ACR/releases/download/v2.0/'
                           'JJSimLab_Mitsubishi_Evo_VIII_ACR_v2.0.zip',
                    'size': 136090382, 'sha256': '0' * 64, 'manager': EXE, 'gameSize': 745000000}}


def _put(path, data):
    with open(path, 'wb') as f:
        f.write(data)


class CarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(settings, 'DIR', os.path.join(self.tmp, 'appdata'))
        p.start()
        self.addCleanup(p.stop)
        self.game = os.path.join(self.tmp, 'lib', 'steamapps', 'common', 'Assetto Corsa Rally')
        os.makedirs(cm.mods_dir(self.game))

    def test_its_download_reads_with_the_installer_in_a_folder_and_nothing_climbs_out(self):
        man = cm.manifest(EVO)
        self.assertEqual(man['manager'], EXE)
        self.assertEqual(man['gameSize'], 745000000)
        self.assertEqual(man['acrBuild'], '26756580')
        for bad in ('../JJSimLab_Evo8_Installer_2.0.exe', 'a/b/c.exe', '/abs.exe', 'x/../y.exe', 'JJ/run.bat'):
            item = dict(EVO, download=dict(EVO['download'], manager=bad))
            with self.assertRaises(cm.CommunityError, msg=bad):
                cm.manifest(item)

    def test_status_install_then_ready_then_installed_by_its_files_in_paks(self):
        man = cm.manifest(EVO)
        self.assertEqual(cm.status(EVO, man, self.game, '26756580', {}), 'install')
        exe = os.path.join(cm.unpacked_dir(man), *EXE.split('/'))
        os.makedirs(os.path.dirname(exe))
        _put(exe, b'MZ')
        self.assertEqual(cm.manager_exe(man), exe)
        self.assertEqual(cm.status(EVO, man, self.game, '26756580', {}), 'ready')
        paks = os.path.dirname(cm.mods_dir(self.game))
        for f in EVO['carFiles'][:2]:
            _put(os.path.join(paks, f), b'x')
        self.assertFalse(cm.car_in_game(EVO, self.game))          # (all three, or it isn't in)
        _put(os.path.join(cm.mods_dir(self.game), EVO['carFiles'][2].upper()), b'x')
        self.assertTrue(cm.car_in_game(EVO, self.game))           # (Paks or ~mods, any case)
        self.assertEqual(cm.status(EVO, man, self.game, '26756580', {}), 'installed')
        self.assertEqual(cm.status(EVO, None, self.game, None, None), 'installed')
        self.assertFalse(cm.car_in_game(dict(EVO, carFiles=[]), self.game))
        self.assertFalse(cm.car_in_game(EVO, None))

    def test_version_3_known_by_each_package_name_and_2_0_is_an_update(self):
        def files(stem):
            return ['%s.%s' % (stem, x) for x in ('pak', 'ucas', 'utoc')]
        exe = 'JJ SimLab - Evo VIII Group N 3.1.0.4/JJSimLab_Evo8_GroupN_3.1.exe'
        item = dict(EVO, carFiles=files('zz_New_3100_P') + files('zz_Register_P'),
                    carSets=[{'version': '3.1.0.4', 'files': files('zz_New_3100_P')},
                             {'version': '3.1.0.4', 'files': files('zz_New_3000_P')},
                             {'version': '2.0', 'files': EVO['carFiles']}],
                    download=dict(EVO['download'], version='3.1.0.4', manager=exe))
        man = cm.manifest(item)                                   # (its installer's folder, with spaces, reads)
        self.assertEqual(man['manager'], exe)
        paks = os.path.dirname(cm.mods_dir(self.game))

        def status():
            return cm.status(item, man, self.game, '26756580', {})
        self.assertEqual((status(), cm.car_version(item, self.game)), ('install', None))
        for f in EVO['carFiles']:
            _put(os.path.join(paks, f), b'x')
        self.assertEqual((status(), cm.car_version(item, self.game)), ('update', '2.0'))
        self.assertTrue(cm.car_in_game(item, self.game))
        self.assertEqual(cm.status(item, None, self.game, None, None), 'installed')   # (no download known: no update)
        for f in files('zz_New_3000_P'):                          # (over 2.0: another name than in a clean game)
            _put(os.path.join(paks, f), b'x')
        self.assertEqual((status(), cm.car_version(item, self.game)), ('installed', '3.1.0.4'))
        for f in EVO['carFiles'] + files('zz_New_3000_P'):
            os.remove(os.path.join(paks, f))
        for f in files('zz_New_3100_P'):
            _put(os.path.join(paks, f), b'x')
        self.assertEqual(status(), 'installed')
        self.assertEqual(modhealth.containers(self.game, [item]), {})       # (never one of MY MODS)
        self.assertEqual(len(modhealth.containers(self.game)), 1)

    def test_the_official_zip_unpacked_with_its_installer_in_its_folder(self):
        src = os.path.join(self.tmp, 'evo.zip')
        with zipfile.ZipFile(src, 'w') as z:
            z.writestr('JJSimLab Evo8 Installer 2.0/JJSimLab_Evo8_Installer_2.0.exe', b'MZ installer')
            z.writestr('JJSimLab Evo8 Installer 2.0/JJSimLab_Evo8_2.0.payload.zip', b'payload')
            z.writestr('JJSimLab Evo8 Installer 2.0/READ ME.txt', b'read me')
        with open(src, 'rb') as f:
            data = f.read()
        item = dict(EVO, download=dict(EVO['download'], size=len(data), sha256=hashlib.sha256(data).hexdigest()))
        man = cm.manifest(item)
        man['zipUrl'] = src                                       # (a file here, not the web)
        exe = cm.unpack(man, cm.download(man))
        self.assertEqual(exe, os.path.join(cm.unpacked_dir(man), 'JJSimLab Evo8 Installer 2.0',
                                           'JJSimLab_Evo8_Installer_2.0.exe'))
        self.assertEqual(cm.manager_exe(man), exe)
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(exe), 'JJSimLab_Evo8_2.0.payload.zip')))

    def test_space_asked_for_in_the_game_is_what_it_puts_there(self):
        man = cm.manifest(EVO)
        free = mock.Mock(free=500 << 20)
        with mock.patch.object(cm.shutil, 'disk_usage', return_value=free):
            short = dict(cm.space_needed(man, self.game))
        self.assertGreater(short[self.game], 745000000 - (500 << 20))


if __name__ == '__main__':
    unittest.main()
