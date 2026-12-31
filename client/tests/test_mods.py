"""MY MODS (22 Dec 2026): how each mod in the game is (modhealth.py), a mod dropped or picked put in and taken out (addmod.py),
Explorer's drop (dropfiles.py), the problem report without who the player is (problemfile.py)."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import addmod, community as cm, modhealth as mh, modsui, problemfile, settings, stagelist as sl  # noqa: E402


def utoc(*ids):
    """A container's index holding these chunks (12 bytes each) and its own header's."""
    ids = [i.ljust(11, b'.') + b'\x01' for i in ids] + [b'head....' + b'\0\0\0' + b'\x06']
    head = cm.UTOC_MAGIC + b'\0' * 4 + (144).to_bytes(4, 'little') + len(ids).to_bytes(4, 'little')
    return head.ljust(144, b'\0') + b''.join(ids)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)
    return path


class Game(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = os.path.join(self.tmp, 'lib', 'steamapps', 'common', 'ACR')
        self.mods = cm.mods_dir(self.game)
        os.makedirs(self.mods)
        write(os.path.join(os.path.dirname(self.mods), 'pakchunk0-Windows.utoc'), utoc(b'game'))
        write(os.path.join(self.tmp, 'lib', 'steamapps', 'appmanifest_3917090.acf'), b'"buildid" "26756580"')
        self.running = False
        for p in (mock.patch.object(settings, 'DIR', os.path.join(self.tmp, 'app')),
                  mock.patch.object(cm, 'game_running', lambda: self.running)):
            p.start()
            self.addCleanup(p.stop)
        self.notes = {'left': {}, 'gaps': {}, 'converted': []}

    def mod(self, stem, ids=(b'a',), where=None, exts=('pak', 'ucas', 'utoc')):
        d = where or self.mods
        for x in exts:
            write(os.path.join(d, stem + '.' + x), utoc(*ids) if x == 'utoc' else b'data')

    def zip(self, name, *stems, folder='', extra=()):
        p = os.path.join(self.tmp, name)
        with zipfile.ZipFile(p, 'w') as z:
            for s in stems:
                for x in ('pak', 'ucas', 'utoc'):
                    z.writestr('%s%s.%s' % (folder, s, x), utoc(s.encode()[:8]) if x == 'utoc' else 'data')
            for n in extra:
                z.writestr(n, 'x')
        return p

    def names(self):
        return sorted(n for n in os.listdir(self.mods) if n != addmod.RECORD)


class Health(Game):
    def test_a_track_the_app_put_in(self):
        it, rec = {'group': 'balti'}, {'files': ['Fafe_P.ucas', 'Fafe_P.utoc'], 'acrBuild': '26756580'}
        self.mod('Fafe_P')

        def look(rec=rec, build='26756580', switch=None, **n):
            return mh.item(self.game, it, rec, build, switch, dict(self.notes, **n))
        self.assertEqual(look(), ('good', ''))
        self.assertEqual(look(build='27000000')[0], 'bad')
        self.assertEqual(look(rec=dict(rec, partial=True))[0], 'bad')
        self.assertEqual(look(gaps={'balti': ['RSFafeFade']})[0], 'warn')
        self.assertIn('RSFafeFade', look(gaps={'balti': ['RSFafeFade']})[1])
        self.assertEqual(look(converted=['balti'])[0], 'warn')
        write(os.path.join(self.mods, 'Fafe_P.ucas'), b'')
        self.assertIn('empty', look()[1])
        os.remove(os.path.join(self.mods, 'Fafe_P.ucas'))
        self.assertIn('gone', look()[1])
        for x in ('ucas', 'utoc'):
            write(os.path.join(self.mods, 'Fafe_P.%s.acrdaily-off' % x), b'x')
        self.assertEqual(look(switch={'balti': 'off'})[0], 'warn')

    def test_the_other_mods_only_the_ones_with_no_row_of_their_own(self):
        self.mod('Horn_P')
        self.mod('MyCar_P', where=os.path.dirname(self.mods))
        self.mod('Ours_P')
        cm._save_installed(self.game, {'x': {'files': ['Ours_P.pak', 'Ours_P.ucas', 'Ours_P.utoc']}})
        self.mod(sl.NAME)
        self.mod('pakchunk99-SGN0000BEEFMunster_Stagegen_9_P')
        self.mod('pakchunk99-Tables_Stagegen_9999_P')
        self.assertEqual([x['name'] for x in mh.others(self.game, self.notes)], ['Horn_P', 'MyCar_P'])
        self.assertEqual([x['name'] for x in mh.others(self.game, self.notes, [{'carFiles': ['MyCar_P.pak', 'MyCar_P.utoc']}])], ['Horn_P'])

    def test_what_is_wrong_with_one(self):
        self.mod('A_P', exts=('pak', 'utoc'))
        self.mod('B_P', ids=(b'same', b'b'))
        self.mod('C_P', ids=(b'same', b'c'))
        self.mod('D_P', ids=(b'd',))
        self.mod('E_P')
        write(os.path.join(self.mods, 'E_P.utoc'), b'not an index' * 20)
        self.mod('F_P', exts=('pak',))                       # (a plain .pak: fine as it is)
        got = {x['name']: (x['state'], x['why']) for x in mh.others(self.game, self.notes)}
        self.assertEqual({k: v[0] for k, v in got.items()},
                         {'A_P': 'bad', 'B_P': 'warn', 'C_P': 'warn', 'D_P': 'good', 'E_P': 'bad', 'F_P': 'good'})
        self.assertIn('.ucas', got['A_P'][1])
        self.assertIn('C_P', got['B_P'][1])
        # (two with a stage list each: put together, no clash)
        listed = sl._CHUNKS[sl.TRACKS]
        self.assertNotIn(b'\x06', listed[11:])
        for s in ('B_P', 'C_P'):
            write(os.path.join(self.mods, s + '.utoc'), utoc()[:144][:24] + (2).to_bytes(4, 'little') + utoc()[28:144] + listed + utoc()[-12:])
        got = {x['name']: x['state'] for x in mh.others(self.game, self.notes)}
        self.assertEqual((got['B_P'], got['C_P']), ('good', 'good'))


class Add(Game):
    def test_a_zip_in_and_out_only_its_mod_files(self):
        write(os.path.join(self.mods, 'Someone_P.pak'), b'theirs')
        z = self.zip('Loud Horn v2.zip', 'Horn_P', folder='Loud Horn/Copy this/', extra=('setup.exe', 'readme.txt'))
        ident = addmod.add(self.game, [z])
        self.assertEqual(ident, 'loud-horn-v2')
        self.assertEqual(self.names(), ['Horn_P.pak', 'Horn_P.ucas', 'Horn_P.utoc', 'Someone_P.pak'])
        r = next(x for x in mh.others(self.game, self.notes) if x['added'])
        self.assertEqual((r['name'], r['state']), ('Loud Horn v2', 'good'))
        addmod.add(self.game, [z])                           # (again: over itself)
        self.running = True
        with self.assertRaises(addmod.AddError):
            addmod.remove(self.game, ident)
        self.running = False
        addmod.remove(self.game, ident)
        self.assertEqual(self.names(), ['Someone_P.pak'])
        self.assertFalse(os.path.exists(os.path.join(self.mods, addmod.RECORD)))
        self.assertTrue(os.path.isfile(z), "the player's file stays")

    @unittest.skipUnless(os.name == 'nt', "Windows' tar")
    def test_a_7z_a_folder_and_loose_files(self):
        d = os.path.join(self.tmp, 'Wheel mod')
        self.mod('Wheel_P', where=os.path.join(d, 'in'))
        seven = os.path.join(self.tmp, 'Wheel.7z')
        subprocess.run([addmod.liveries.tar_exe(), '--format', '7zip', '-cf', seven, '-C', d, 'in'], check=True)
        addmod.remove(self.game, addmod.add(self.game, [seven]))
        addmod.remove(self.game, addmod.add(self.game, [d]))
        addmod.add(self.game, [os.path.join(d, 'in', 'Wheel_P.pak')])        # (one file: the two beside it come along)
        self.assertEqual(self.names(), ['Wheel_P.pak', 'Wheel_P.ucas', 'Wheel_P.utoc'])
        self.assertTrue(os.path.isfile(os.path.join(d, 'in', 'Wheel_P.pak')), 'copied')

    def test_what_is_refused_leaves_the_game_as_it_was(self):
        self.mod('Taken_P')
        before = self.names()
        two = self.zip('two.zip', 'V_P', folder='dry/')
        with zipfile.ZipFile(two, 'a') as z:
            z.writestr('wet/V_P.pak', 'other')
        half = os.path.join(self.tmp, 'half.zip')
        with zipfile.ZipFile(half, 'w') as z:
            z.writestr('Half_P.utoc', utoc(b'h'))
            z.writestr('Half_P.pak', 'x')
        for paths, words in (([self.zip('t.zip', 'Taken_P')], 'already'), ([two], 'more than one'), ([half], '.ucas'),
                             ([self.zip('g.zip', 'pakchunk0-Windows')], "game's own"), ([self.zip('l.zip', sl.NAME)], "game's own"),
                             ([self.zip('n.zip', extra=('a.txt',))], 'no .pak'), ([write(os.path.join(self.tmp, 'x.exe'), b'MZ')], 'not a supported mod'),
                             ([os.path.join(self.mods, 'Taken_P.pak')], 'already'), ([self.zip('up.zip', extra=('../../evil.pak',))], 'unpack')):
            with self.assertRaises(addmod.AddError) as e:
                addmod.add(self.game, paths)
            self.assertIn(words, str(e.exception))
        self.running = True
        with self.assertRaises(addmod.AddError) as e:
            addmod.add(self.game, [self.zip('ok.zip', 'Ok_P')])
        self.assertEqual(e.exception.kind, 'running')
        self.assertEqual(self.names(), before)
        self.assertFalse(os.path.exists(os.path.join(self.game, 'acr', 'Content', 'ACRDaily-adding')))

    def test_a_catalogue_tracks_own_zip_goes_in_as_that_track(self):
        z = self.zip('Fafe (1).zip', 'pakchunk98-RallyStagesList_9_P')
        with open(z, 'rb') as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        mans = {'balti-fafe': {'id': 'balti-fafe', 'version': '1', 'zip': {'size': os.path.getsize(z), 'sha256': sha, 'page': 'https://x'},
                               'files': [{'name': 'pakchunk98-RallyStagesListFafe_9_P.pak', 'from': 'Fafe/pakchunk98-RallyStagesList_9_P.pak'}]}}
        self.assertEqual(addmod.given([z], mans), ('balti-fafe', z))
        d = mock.Mock()
        d.name.return_value, d.status.return_value = 'Fafe', {'state': 'none'}
        a = NS(_community_man=mans, downloads=d, _community_game=self.game)
        with mock.patch.dict(cm.GIVEN, clear=True):
            m = modsui.Mods(a)
            m.add([z])
            d.press.assert_called_once_with(('item', 'balti-fafe'))
            self.assertEqual(cm.find_page_download(mans['balti-fafe'], places=[]), z, 'its install takes it from there')
            self.assertEqual(cm.download(mans['balti-fafe']), z)
        self.assertEqual(self.names(), [])
        # another version of it (or unpacked): sent to its row, never in beside it
        with self.assertRaises(addmod.AddError) as e:
            addmod.add(self.game, [self.zip('Fafe 2.zip', 'pakchunk98-RallyStagesList_9_P')], mans, {'balti-fafe': 'Fafe'})
        self.assertIn('Fafe', str(e.exception))
        two = {k: {'files': [{'name': 'a.pak', 'from': 'Shared_P.pak'}, {'name': 'b.pak', 'from': k + '_P.pak'}]} for k in ('fafe', 'ouninpohja')}
        self.assertEqual(addmod._another({'shared_p', 'ouninpohja_p'}, two, {}), 'ouninpohja', 'not the first that shares a name')


@unittest.skipUnless(os.name == 'nt', 'Windows')
class Dropped(unittest.TestCase):
    def test_explorers_drop_reaches_the_page(self):
        import ctypes
        import tkinter as tk
        from acr_daily.dropfiles import Drop, WM_DROPFILES
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        try:
            l = tk.Canvas(root)
            l.pack()
            self.assertIsNone(Drop(tk.Label(root)).hwnd, 'never a label: Tk stops the app')
            d = Drop(l)
            self.assertTrue(d.hwnd)
            k, u = ctypes.WinDLL('kernel32'), ctypes.WinDLL('user32')
            k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
            k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
            u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
            want = [r'C:\Users\x\Fafe é.zip', r'D:\b.7z']
            data = (20).to_bytes(4, 'little') + b'\0' * 12 + (1).to_bytes(4, 'little') + ('\0'.join(want) + '\0\0').encode('utf-16-le')
            h = k.GlobalAlloc(2, len(data))
            ctypes.memmove(k.GlobalLock(h), data, len(data))
            k.GlobalUnlock(h)
            u.PostMessageW(l.winfo_id(), WM_DROPFILES, h, None)
            until = time.time() + 3
            while not d.got and time.time() < until:
                root.update()
            self.assertEqual(d.take(), [want])
            self.assertEqual(d.take(), [])
            l.destroy()
            root.update()
            self.assertIsNone(d.hwnd)
        finally:
            root.destroy()


class Report(Game):
    def test_it_says_nothing_of_who_the_player_is(self):
        secret = {'token': 'tok-0123456789abcdef0123', 'steamId': '76561198000000001', 'name': 'Jane Racer', 'lang': 'de', 'adminKey': 'k3y-k3y'}
        settings.save(dict(settings.load(), **secret))
        write(os.path.join(settings.DIR, 'logs', 'stagelist.log'),
              (r'Jane Racer C:\Users\janed\AppData token=tok-0123456789abcdef0123 76561198000000001 76561198123456789 from 192.168.1.20 127.0.0.1 '
               'driver 32.0.15.6094 k3y-k3y').encode())
        self.mod('A_P', exts=('pak', 'utoc'))
        with mock.patch.object(problemfile.gamelog, 'session_log', return_value=None):
            p = problemfile.make(self.game)
        self.assertEqual(os.path.dirname(p), os.path.join(settings.DIR, 'reports'))
        with zipfile.ZipFile(p) as z:
            text = {n: z.read(n).decode() for n in z.namelist()}
        every = '\n'.join(text.values())
        for x in list(v for k, v in secret.items() if k != 'lang') + ['janed', '76561198123456789', '192.168.1.20']:
            self.assertNotIn(x, every)
        self.assertIn('32.0.15.6094', every)
        self.assertIn('127.0.0.1', every)
        self.assertIn('bad   A_P', text['report.txt'])
        self.assertIn('"lang": "de"', text['report.txt'])


if __name__ == '__main__':
    unittest.main()
