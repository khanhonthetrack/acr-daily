"""A car that brings a script and sounds of its own (community.py extras; JJ SimLab's Evo VIII 1.3.4, 2 Jan 2027): put in, brought up to date
over its old installer's, taken out again; nothing of the game's or of ours touched."""
import hashlib
import io
import os
import sys
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_community import Base  # noqa: E402
from acr_daily import community as cm  # noqa: E402

LUA, ON = 'ue4ss/Mods/JJSDriverInput/Scripts/main.lua', 'ue4ss/Mods/JJSDriverInput/enabled.txt'
BANK, MADE = 'FMod/Desktop/JJSEvo8/JJSEvo8_Afterfire.bank', 'FMod/Desktop/JJSEvo8/JJSEvo8_Exhaust.bank'


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Extras(Base):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(cm, 'game_running', return_value=False), mock.patch('acr_daily.modinstall.state', return_value='ours')):
            p.start()
            self.addCleanup(p.stop)
        self.stock = self.put(os.path.join('Content', 'FMod', 'Desktop', 'EngExh', 'polo.bank'), b'the game\'s')
        self.ours = self.put(os.path.join('Binaries', 'Win64', 'ue4ss', 'Mods', 'ACRDailyGhosts', 'Scripts', 'main.lua'), b'ours')

    def put(self, rel, data):
        p = os.path.join(self.game, 'acr', rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)
        return p

    def package(self, version='1.3.4', lua=b'print(1)', spoil=None, **more):
        car = {'zz_Evo_3100_P.%s' % x: (x + version).encode() * 9 for x in ('pak', 'ucas', 'utoc')}
        out = {LUA: lua, ON: b'', BANK: b'bank' + version.encode()}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for n, b in car.items():
                z.writestr('acr/Content/Paks/~mods/Cars/Evo/' + n, b)
            for to, b in out.items():
                z.writestr('x/' + to, b'other' if to == spoil else b)
        path = os.path.join(self.tmp, 'evo-%s.zip' % version)
        with open(path, 'wb') as f:
            f.write(buf.getvalue())
        item = {'id': 'evo', 'kind': 'car', 'carSets': [{'version': '3.1', 'files': ['zz_Evo_3100_P.ucas', 'zz_Evo_3100_P.utoc']}, {'version': '2.0', 'files': ['zz_Old_P.ucas']}],
                'package': dict({'version': version, 'zip': {'name': 'evo.zip', 'size': 1, 'sha256': '0' * 64, 'url': 'https://x/evo.zip'},
                                 'files': [{'name': n, 'from': 'acr/Content/Paks/~mods/Cars/Evo/' + n, 'size': len(b), 'sha256': sha(b)} for n, b in car.items()],
                                 'extras': [{'to': to, 'from': 'x/' + to, 'size': len(b), 'sha256': sha(b)} for to, b in out.items()],
                                 'makes': [MADE], 'off': ['EvoOldScript'], 'replaces': {'items': [], 'files': ['zz_Old_P.ucas']}}, **more)}
        return item, cm.manifest(item), path

    def there(self, to):
        return os.path.isfile(cm.extra_path(self.game, to))

    def test_in_and_out_again(self):
        item, man, path = self.package()
        self.assertEqual(cm.status(item, man, self.game), 'install')
        cm.install(self.game, man, path)
        self.assertEqual(cm.status(item, man, self.game), 'installed')
        self.assertTrue(all(self.there(x) for x in (LUA, ON, BANK)))
        self.put('Content/' + MADE, b'made by its script')
        os.remove(cm.extra_path(self.game, LUA))
        self.assertEqual(cm.status(item, man, self.game), 'update', 'an antivirus took the script: UPDATE puts it back')
        cm.install(self.game, man, path, force=True)
        self.assertEqual(cm.status(item, man, self.game), 'installed')
        self.put('Content/' + MADE, b'made by its script')
        cm.remove(self.game, item)
        self.assertEqual([x for x in (LUA, ON, BANK, MADE) if self.there(x)], [])
        self.assertFalse(os.path.isdir(os.path.dirname(cm.extra_path(self.game, BANK))))
        self.assertFalse(os.path.isdir(os.path.dirname(cm.extra_path(self.game, ON))))
        self.assertTrue(os.path.isfile(self.stock) and os.path.isfile(self.ours))
        self.assertEqual(cm.installed(self.game), {})

    def test_over_the_one_its_installer_put_in(self):
        for x in ('ucas', 'utoc', 'pak'):
            self.put(os.path.join('Content', 'Paks', 'zz_Evo_3100_P.' + x), b'old')
        old = self.put(os.path.join('Content', 'Paks', 'zz_Old_P.ucas'), b'older')
        self.put('Binaries/Win64/' + LUA, b'old script')
        self.put('Binaries/Win64/ue4ss/Mods/EvoOldScript/enabled.txt', b'')
        kept = self.put('Binaries/Win64/ue4ss/Mods/EvoOldScript/Scripts/main.lua', b'x')
        item, man, path = self.package()
        self.assertEqual(cm.status(item, man, self.game), 'update')
        with self.assertRaises(cm.CommunityError) as e:
            cm.install(self.game, man, path)
        self.assertEqual(e.exception.kind, 'clash', 'asked first')
        cm.install(self.game, man, path, force=True)
        self.assertFalse(os.path.exists(old) or os.path.exists(os.path.join(self.game, 'acr', 'Content', 'Paks', 'zz_Evo_3100_P.ucas')))
        with open(cm.extra_path(self.game, LUA), 'rb') as f:
            self.assertEqual(f.read(), b'print(1)')
        self.assertFalse(self.there('ue4ss/Mods/EvoOldScript/enabled.txt'))
        self.assertTrue(os.path.isfile(kept))
        new, man2, path2 = self.package('1.3.5', b'print(2)')
        self.assertEqual(cm.status(new, man2, self.game), 'update')
        cm.install(self.game, man2, path2)
        with open(cm.extra_path(self.game, LUA), 'rb') as f:
            self.assertEqual(f.read(), b'print(2)')
        self.assertEqual(cm.status(new, man2, self.game), 'installed')

    def test_a_damaged_one_leaves_the_game_as_it_was(self):
        item, man, path = self.package(spoil=BANK)
        with self.assertRaises(cm.CommunityError) as e:
            cm.install(self.game, man, path)
        self.assertEqual(e.exception.kind, 'files')
        self.assertEqual([x for d, _s, n in os.walk(self.game) for x in n if x.endswith('.part') or 'Evo' in x or 'JJS' in x], [])

    def test_places_a_package_may_not_name(self):
        good = {'from': 'x/a', 'size': 1, 'sha256': '0' * 64}
        for to in ('ue4ss/Mods/ACRDailyGhosts/Scripts/main.lua', 'ue4ss/Mods/shared/Scripts/x.lua', 'ue4ss/UE4SS.dll', 'ue4ss/Mods/mods.txt', 'dwmapi.dll',
                   'FMod/Desktop/EngExh/x.bank', 'FMod/Desktop/engexh/x.bank', 'FMod/Desktop/x.bank', 'ue4ss/Mods/../x/enabled.txt', 'ue4ss/Mods/A/Scripts/x.dll',
                   'ue4ss/Mods/AB/Scripts/../../shared/x.lua', 'C:/x.lua', '', None):
            with self.assertRaises(cm.CommunityError, msg=to):
                self.package(extras=[dict(good, to=to)])
        with self.assertRaises(cm.CommunityError):
            self.package(makes=['FMod/Desktop/Master/Master.bank'])
        with self.assertRaises(cm.CommunityError):
            self.package(off=['ACRDailyGhosts'])

    def test_it_needs_the_mod_loader(self):
        item, man, path = self.package()
        from acr_daily import modinstall
        with mock.patch('acr_daily.modinstall.state', return_value='none'), mock.patch('acr_daily.modinstall.install') as put:
            cm.install(self.game, man, path)
            put.assert_called_once_with(self.game)
            put.side_effect = modinstall.InstallError('clash')
            with self.assertRaises(cm.CommunityError):
                cm.install(self.game, man, path, force=True)


if __name__ == '__main__':
    import unittest
    unittest.main()
