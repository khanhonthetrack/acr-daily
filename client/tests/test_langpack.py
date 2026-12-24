"""Uzu Rally Lab's Japanese Language Pack (langpack.py; the user, 22 Dec 2026): put in, taken out, taken out by itself once
the game is updated, and its row in DOWNLOADS > COMMENTARY."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import carlist, community, downloads, i18n, langpack, modhealth, settings  # noqa: E402

BUILD = langpack.PACK['acrBuild']


def index(*ids):
    """A container's index holding these chunks."""
    head = bytearray(144)
    head[:16] = community.UTOC_MAGIC
    head[community.HEADER_SIZE_AT:community.HEADER_SIZE_AT + 4] = (144).to_bytes(4, 'little')
    head[community.ENTRIES_AT:community.ENTRIES_AT + 4] = len(ids).to_bytes(4, 'little')
    return bytes(head) + b''.join(bytes([i]) * 8 + b'\0\0\0\x01' for i in ids)


class Pack(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.game = os.path.join(t.name, 'steamapps', 'common', 'Assetto Corsa Rally')
        self.mods = community.mods_dir(self.game)
        os.makedirs(self.mods)
        self.build(BUILD)
        data = {f['path']: index(1, 2) if f['path'].endswith('.utoc') else f['path'].encode() for f in langpack.PACK['files']}
        self.zip = os.path.join(t.name, 'pack.zip')
        with zipfile.ZipFile(self.zip, 'w') as z:
            for p, b in data.items():
                z.writestr(p, b)
            z.writestr(langpack.LICENCE, 'OFL')
        with open(self.zip, 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        self.pack = dict(langpack.PACK, zipUrl=self.zip, zip={'size': os.path.getsize(self.zip), 'sha256': sha},
                         files=[{'path': p, 'size': len(b), 'sha256': hashlib.sha256(b).hexdigest()} for p, b in data.items()])
        self.paths = [langpack._at(self.game, p) for p in data]
        self.running = mock.patch.object(community, 'game_running', return_value=False).start()
        for p in (mock.patch.object(langpack, 'PACK', self.pack), mock.patch.object(settings, 'DIR', t.name),
                  mock.patch.object(community, 'cache_path', lambda m: os.path.join(t.name, 'cache', m['id'] + '.zip'))):
            p.start()
        self.addCleanup(mock.patch.stopall)
        self.dir = t.name

    def build(self, n):
        with open(os.path.join(os.path.dirname(os.path.dirname(self.game)), 'appmanifest_%d.acf' % community.STEAM_APP), 'w') as f:
            f.write('"buildid"\t\t"%s"' % n)

    def left(self):
        return [os.path.join(d, n) for d, _s, ns in os.walk(self.game) for n in ns]

    def test_in_and_out(self):
        self.assertEqual(langpack.state(self.game), 'none')
        langpack.install(self.game)
        self.assertTrue(all(os.path.isfile(p) for p in self.paths))
        self.assertEqual(langpack.state(self.game), 'ready')
        self.assertTrue(os.path.isfile(os.path.join(self.dir, 'japanese', langpack.LICENCE)), "the font's licence goes with it")
        self.assertFalse(os.path.exists(community.cache_path(self.pack)), 'its download not kept')
        self.assertEqual(modhealth.others(self.game), [], 'not a mod of the player\'s in MY MODS')
        os.remove(self.paths[-1])
        self.assertEqual(langpack.state(self.game), 'broken')
        self.assertTrue(langpack.uninstall(self.game))
        self.assertEqual(self.left(), [])

    def test_a_file_not_as_expected_changes_nothing(self):
        self.pack['files'][-1]['sha256'] = '0' * 64
        with self.assertRaises(langpack.PackError):
            langpack.install(self.game)
        self.assertEqual(self.left(), [])

    def test_the_game_open_or_of_another_build(self):
        self.running.return_value = True
        with self.assertRaises(langpack.PackError):
            langpack.install(self.game)
        self.running.return_value = False
        self.build('1')
        with self.assertRaises(langpack.PackError):
            langpack.install(self.game)
        self.assertEqual(self.left(), [])

    def test_another_mod_with_the_same_game_files(self):
        other = os.path.join(self.mods, 'Fonts_P.utoc')
        with open(other, 'wb') as f:
            f.write(index(2, 3))
        with self.assertRaisesRegex(langpack.PackError, 'Fonts_P'):
            langpack.install(self.game)
        self.assertEqual(self.left(), [other])
        with open(other, 'wb') as f:
            f.write(index(3, 4))
        langpack.install(self.game)

    def test_out_by_itself_after_a_game_update(self):
        langpack.install(self.game)
        self.assertFalse(langpack.guard(self.game))
        self.build('99')
        self.running.return_value = True
        self.assertFalse(langpack.guard(self.game), 'not under the running game')
        self.running.return_value = False
        self.assertTrue(langpack.guard(self.game))
        self.assertEqual(self.left(), [])

    def test_copied_in_by_hand(self):
        with zipfile.ZipFile(self.zip) as z:
            z.extractall(self.game, [f['path'] for f in self.pack['files']])
        self.assertEqual(langpack.state(self.game), 'ready')
        self.build('99')
        self.assertFalse(langpack.guard(self.game), "the player's own copy: theirs to take out")
        self.assertTrue(langpack.uninstall(self.game))
        self.assertEqual(self.left(), [])

    def older(self, by_app):
        """0.10.0 in the game: three files in ~mods and the voices beside the game's own banks."""
        bank = langpack._at(self.game, langpack.RETIRED[0])
        os.makedirs(os.path.dirname(bank))
        paths = list(langpack.BEFORE[0]) + [langpack.RETIRED[0]]
        for p in paths:
            with open(langpack._at(self.game, p), 'wb') as f:
                f.truncate(langpack.BEFORE[0].get(p, 9))
        own = os.path.join(os.path.dirname(bank), 'FMB_PacenotesEN.bank')
        with open(own, 'wb') as f:
            f.write(b"the game's")
        if by_app:
            with open(os.path.join(self.mods, langpack.RECORD), 'w') as f:
                json.dump({'version': '0.10.0', 'acrBuild': BUILD, 'files': paths, 'at': 1}, f)
        return bank, own

    def test_an_update_takes_the_old_voices_out(self):
        for by_app in (True, False):
            with self.subTest(by_app=by_app):
                bank, own = self.older(by_app)
                self.assertEqual(langpack.state(self.game), 'update')
                langpack.install(self.game)
                self.assertEqual(langpack.state(self.game), 'ready')
                self.assertFalse(os.path.exists(bank), 'nothing uses it any more')
                self.assertTrue(os.path.exists(own), "the game's own stay")
                self.assertTrue(langpack.uninstall(self.game))
                self.assertEqual(self.left(), [own])
                shutil.rmtree(os.path.dirname(bank))

    def test_an_old_one_taken_out_whole_without_the_update(self):
        for by_app in (True, False):
            with self.subTest(by_app=by_app):
                bank, own = self.older(by_app)
                self.assertTrue(langpack.uninstall(self.game))
                self.assertEqual(self.left(), [own])
                shutil.rmtree(os.path.dirname(bank))

    def test_tables_put_together_are_no_clash(self):
        names = next(iter({carlist._STRINGS_ID}))
        for p in self.pack['files']:
            if p['path'].endswith('.utoc'):
                b = index(1) + names
                b = b[:community.ENTRIES_AT] + (2).to_bytes(4, 'little') + b[community.ENTRIES_AT + 4:]
                with open(os.path.join(self.mods, langpack.STEM + '.utoc.part'), 'wb') as f:
                    f.write(b)
                with open(os.path.join(self.mods, 'Names_P.utoc'), 'wb') as f:
                    f.write(b.replace(b'\x01' * 8, b'\x07' * 8))
        self.assertIsNone(langpack.clash(self.game), "the names: carlist.py puts everyone's in one")
        self.build('1')
        self.assertEqual(langpack.clash(self.game), 'Names_P', 'not on a build it has no mappings for')

    def test_its_row(self):
        a = NS(_community_game=self.game, root=NS(after=lambda *x: None), s={})
        d = a.downloads = downloads.Downloads(a)
        key = ('lang', 'ja')
        self.assertEqual(d.status(key)['button'], i18n._('INSTALL'))
        d.press(key)
        for _i in range(200):
            if not langpack.of(a).busy:
                break
            time.sleep(0.02)
        d.step()
        st = d.status(key)
        self.assertEqual((st['state'], st['button'], st['remove'], d.now), ('ready', None, True, None))
        self.build('99')
        langpack.guard(self.game)
        langpack.of(a)._st = (None, -1e9)
        st = d.status(key)
        self.assertEqual((st['state'], st['button']), ('no', None), 'nothing to press until a newer pack is out')
        page = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        page.app, page.d, page.tab = a, d, 'comm'
        for lang, at in (('ja', 0), ('en', -1)):
            with mock.patch.object(i18n, 'lang', return_value=lang):
                self.assertEqual(page.keys()[0][at], key)
        d.queue.append(key)
        self.assertEqual((page._going('comm'), page._going('tracks')), (1, 0))


if __name__ == '__main__':
    unittest.main()
