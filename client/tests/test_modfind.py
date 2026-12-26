"""FIND MODS ON THIS PC (modfind.py): the mods for this game that aren't in it, and none of another game's."""
import os
import sys
import unittest
import zipfile
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_mods import Game, utoc, write  # noqa: E402
from acr_daily import acrlauncher, addmod, community as cm, dlfolder, modfind as mf, modsui  # noqa: E402

ACR = b'\x04\0\0\0acr\0'


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(loader.loadTestsFromTestCase(c) for c in (Find, Page))


class Look(Game):
    def setUp(self):
        super().setUp()
        self.dl = os.path.join(self.tmp, 'Downloads')
        os.makedirs(self.dl)
        for p in (mock.patch.object(cm, 'download_places', lambda: [(self.dl, 2)]), mock.patch.object(mf, '_drives', lambda: []),
                  mock.patch.object(mf, '_libraries', lambda: [os.path.join(self.tmp, 'lib')]),
                  mock.patch.object(dlfolder, 'root', lambda: os.path.join(self.dl, 'ACR Daily')),
                  mock.patch.dict(os.environ, APPDATA=os.path.join(self.tmp, 'roaming'))):
            p.start()
            self.addCleanup(p.stop)

    def one(self, stem, where, stage=None, car=None, mine=True, exts=('pak', 'ucas', 'utoc')):
        data = utoc(stem.encode()[:8]) + (ACR if mine else b'\x05\0\0\0Pal2\0')
        data += (b'DT_Pacenote' + stage.encode() + b'\0' if stage else b'') + (b'BC_' + car.encode() + b'.uasset' if car else b'')
        for x in exts:
            write(os.path.join(where, stem + '.' + x), data if x == 'utoc' else b'data')
        return data

    def pack(self, name, stem, where=None, **k):
        p = os.path.join(where or self.dl, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with zipfile.ZipFile(p, 'w') as z:
            data = self.one(stem, os.path.join(self.tmp, 'made'), **k)
            for x in ('pak', 'ucas', 'utoc'):
                z.writestr('in/%s.%s' % (stem, x), data if x == 'utoc' else 'data')
        return p

    def found(self, **k):
        return {x['name']: x for x in mf.find(self.game, **k)}


class Find(Look):
    def test_each_place_and_what_is_in_it(self):
        self.pack('My stage.zip', 'Stage_P', stage='RallyXForward')
        self.one('Car_P', os.path.join(self.dl, 'A car', 'copy this'), car='FordX')
        self.one('Lost_P', os.path.join(self.game, 'acr', 'Mods'))
        self.one('Root_P', self.dl)
        self.one('Root2_P', self.dl)
        self.one('Old_P', os.path.join(self.tmp, 'lib', 'steamapps', 'common', 'ACR old', 'acr', 'Content', 'Paks', '~mods'))
        self.one('Vor_P', os.path.join(self.tmp, 'roaming', 'Vortex', 'acr', 'mods', 'Vor'))
        got = self.found()
        self.assertEqual({k: x['kind'] for k, x in got.items()}, {'My stage': 'downloads', 'Car_P': 'downloads', 'Lost_P': 'game', 'Root_P': 'downloads',
                                                               'Root2_P': 'downloads', 'Old_P': 'copy', 'Vor_P': 'vortex'})
        self.assertEqual((got['My stage']['stages'], got['Car_P']['cars']), ({'RallyXForward'}, {'fordx'}))
        self.assertEqual([x['why'] for x in got.values()], [''] * 7)

    def test_another_games_mod_and_no_mod_at_all(self):
        self.pack('Pal.zip', 'Pal_P', mine=False)
        self.one('Pal2_P', os.path.join(self.dl, 'x'), mine=False)
        write(os.path.join(self.dl, 'broken.zip'), b'PK nothing')
        write(os.path.join(self.dl, 'photo.jpg'), b'x')
        self.assertEqual(self.found(), {})

    def test_what_is_in_the_game_already_is_left_out(self):
        self.pack('Same files.zip', 'Horn_P')
        self.one('Horn_P', os.path.join(self.mods, 'Sounds'))
        self.pack('Same stage.zip', 'Other_P', stage='RallyXFullForward')
        self.one('Named_P', self.mods, stage='RallyXForward')
        self.pack('Off.zip', 'Off_P')
        self.one('Off_P', os.path.join(self.game, acrlauncher.OFF_DIR))
        self.assertEqual(self.found(), {})
        self.assertEqual(mf.switched_off(self.game), ['off_p'])

    def test_a_broken_one_says_so_and_the_whole_one_wins(self):
        self.one('Half_P', os.path.join(self.dl, 'half'), exts=('pak', 'utoc'))
        self.assertIn('.ucas', self.found()['Half_P']['why'])
        z = self.pack('Whole.zip', 'Half_P')
        os.utime(z, (1, 1))
        self.assertEqual(list(self.found()), ['Whole'])

    def test_a_picked_folder_only(self):
        self.pack('Here.zip', 'Here_P')
        self.pack('There.zip', 'There_P', where=os.path.join(self.tmp, 'far', 'a', 'b', 'c', 'd', 'e'))
        self.assertEqual(list(self.found(extra=os.path.join(self.tmp, 'far'))), ['There'])

    def test_stopped_and_the_files_stay(self):
        z = self.pack('Here.zip', 'Here_P')
        self.assertEqual(mf.find(self.game, stop=lambda: True), [])
        self.found()
        self.assertTrue(os.path.isfile(z))

    def test_a_stage_to_build_told_by_what_it_is(self):
        p = os.path.join(self.dl, 'road.tcacr')
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('stage/stage.json', '{}')
        with zipfile.ZipFile(os.path.join(self.dl, 'wrapped.zip'), 'w') as z:
            z.write(p, 'road.tcacr')
        self.assertEqual(sorted(self.found()), ['road', 'wrapped'])
        with mock.patch.object(mf.tcstage, 'installed', return_value={'a': {'digest': mf._digest(p), 'files': ['x']}}):
            self.assertEqual(self.found(), {})

    def test_one_in_the_wrong_folder_of_the_game_goes_in(self):
        self.one('Lost_P', os.path.join(self.game, 'acr', 'Mods'))
        addmod.add(self.game, self.found()['Lost_P']['paths'])
        self.assertIn('Lost_P.utoc', self.names())
        self.assertTrue(os.path.isfile(os.path.join(self.game, 'acr', 'Mods', 'Lost_P.utoc')), 'copied: theirs stays')
        self.assertEqual(self.found(), {})
        with self.assertRaises(addmod.AddError):
            addmod.add(self.game, [os.path.join(self.mods, 'Lost_P.utoc')])


class Page(Look):
    def test_install_puts_it_in_and_takes_its_row_away(self):
        self.pack('A.zip', 'A_P')
        self.pack('B.zip', 'B_P')
        a = NS(_community_game=self.game, _community_man={}, _items=lambda c: [], _lists_update=mock.Mock(), root=None)
        m = modsui.Mods(a)
        m._ui = lambda fn, *x: fn(*x)
        m.look = mock.Mock()
        with mock.patch.object(mf.threading, 'Thread', side_effect=lambda target, **_k: NS(start=target)):
            self.assertTrue(m.finder.start())
            self.assertEqual([x['name'] for x in m.finder.rows], ['A', 'B'])
            m.put(m.finder.rows)
        self.assertEqual((m.finder.rows, m.msg[1], m._todo), ([], True, []))
        self.assertEqual({n for n in self.names() if n.endswith('.utoc')}, {'A_P.utoc', 'B_P.utoc'})

    def test_ones_error_stays_on_its_row(self):
        self.pack('A.zip', 'A_P')
        self.pack('B.zip', 'B_P')
        m = modsui.Mods(NS(_community_game=self.game, _community_man={}, _items=lambda c: [], _lists_update=mock.Mock(), root=None))
        m._ui, m.look = lambda fn, *x: fn(*x), mock.Mock()
        real = addmod.add

        def add(game, paths, *a, **k):
            if paths[0].endswith('A.zip'):
                raise addmod.AddError('no room')
            return real(game, paths, *a, **k)
        with mock.patch.object(mf.threading, 'Thread', side_effect=lambda target, **_k: NS(start=target)), mock.patch.object(addmod, 'add', add):
            m.finder.start()
            m.put(m.finder.rows)
        self.assertEqual([(x['name'], x['err']) for x in m.finder.rows], [('A', 'no room')])


if __name__ == '__main__':
    unittest.main()
