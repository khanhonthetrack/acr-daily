"""A licence's stages put into the game together (remix.install_all): each one's files, the licence before taken out, the
remixer's tables written once (the user, 15 Dec 2026: "ive been waiting for a whiile")."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import remix, saveslot, settings  # noqa: E402

EXTS = ('.utoc', '.ucas', '.pak', '.stagegen.json')


class InstallAll(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.game = os.path.join(t.name, 'game')
        os.makedirs(remix.mods(self.game))
        self.runs = []
        for p in (mock.patch.object(settings, 'DIR', os.path.join(t.name, 'app')), mock.patch.object(remix, 'save_guard'),
                  mock.patch.object(remix, 'installer', return_value=['inst']), mock.patch.object(remix, '_list_current', return_value=True),
                  mock.patch.object(saveslot, 'game_running', return_value=False),
                  mock.patch.object(remix, '_run', side_effect=lambda c, a, *x, **k: self.runs.append(a))):
            p.start()
            self.addCleanup(p.stop)

    def made(self, name, size=100):
        d = os.path.join(remix.work_dir(), name)
        os.makedirs(d, exist_ok=True)
        for f in [remix.container(name) + e for e in EXTS] + ['layout.json', 'offset.json']:
            with open(os.path.join(d, f), 'w') as fh:
                fh.write(name[-1] * size)

    def there(self):
        return sorted(os.listdir(remix.mods(self.game)))

    def test_a_licence_in_place_of_another(self):
        p = mock.patch.object(remix, 'LC_KEEP', 15)
        p.start()
        self.addCleanup(p.stop)
        old, new = ['SGNA%d' % i for i in range(15)], ['SGNB%d' % i for i in range(15)]
        for n in old + new + ['SG1L4000Elatia']:
            self.made(n)
        open(os.path.join(remix.mods(self.game), 'someone-elses.utoc'), 'w').close()
        remix.install_all(old + ['SG1L4000Elatia'], self.game, ['m'])
        self.runs.clear()
        said = []
        remix.install_all(new, self.game, ['m'], lambda *a: said.append(a))
        self.assertEqual([a[0] for a in self.runs], ['tables'], 'the tables once, not 30 times')
        self.assertIn('--force', self.runs[0])
        want = sorted([remix.container(n) + e for n in new + ['SG1L4000Elatia'] for e in EXTS + ('.layout.json',)] + ['someone-elses.utoc'])
        self.assertEqual(self.there(), want)
        self.assertEqual([said[0][:2], said[-1]], [(1, 15), (15, 15, 1.0)])
        st = remix._state()[1]
        self.assertEqual(sorted(st['installed']), sorted(new + ['SG1L4000Elatia']))
        self.assertTrue(all(remix.installed_at(n) for n in new))
        self.assertFalse(any(os.path.isdir(os.path.join(remix.work_dir(), n)) for n in old), 'their builds too')

    def test_the_ones_there_are_not_copied_again_unless_made_again(self):
        for n in ('SGNA1', 'SGNA2'):
            self.made(n)
        remix.install_all(['SGNA1'], self.game, ['m'])
        said = []
        remix.install_all(['SGNA1', 'SGNA2'], self.game, ['m'], lambda *a: said.append(a))
        self.assertEqual({a[1] for a in said}, {1})
        self.made('SGNA1', 50)                          # (made again by another version: remix.build's new folder)
        os.remove(os.path.join(remix.work_dir(), 'SGNA1', remix.IN_GAME))
        _s, st = remix._state()
        st['stale'] = ['SGNA1']
        remix._put(st)
        remix.install_all(['SGNA1', 'SGNA2'], self.game, ['m'])
        self.assertEqual(os.path.getsize(os.path.join(remix.mods(self.game), remix.container('SGNA1') + '.ucas')), 50)
        self.assertEqual(remix._state()[1]['stale'], [])

    def test_all_five_licences_kept_each_stage_once(self):
        """The user, 16 Dec 2026: "fix so that i can store all licence stages", "make sure that players dont get downloaded
        twice": the big files in the game alone, and nobody makes a stage again."""
        names = ['SGN%d%02d' % (lic, i) for lic in range(5) for i in range(15)]
        self.made('SG1L4000Elatia')
        remix.install_all(['SG1L4000Elatia'], self.game, ['m'])
        for lic in range(5):
            for n in names[lic * 15:lic * 15 + 15]:
                self.made(n)
            remix.install_all(names[lic * 15:lic * 15 + 15], self.game, ['m'])
        self.assertEqual(sum(f.endswith('.ucas') for f in self.there()), 76)
        for n in names:
            d = os.path.join(remix.work_dir(), n)
            self.assertEqual(sorted(os.listdir(d)), sorted([remix.IN_GAME, remix.container(n) + '.stagegen.json', 'layout.json', 'offset.json']))
            self.assertEqual(remix.built(n), d)
        self.assertTrue(os.path.isfile(os.path.join(remix.work_dir(), 'SG1L4000Elatia', remix.container('SG1L4000Elatia') + '.ucas')),
                        "an event's: as before")
        remix.install_all(names[:15], self.game, ['m'])                # (put in again: nothing to copy, no error)
        os.remove(os.path.join(remix.mods(self.game), remix.container(names[3]) + '.utoc'))
        self.assertIsNone(remix.built(names[3]), 'taken out of the game by hand: to be made again')
        self.assertIsNotNone(remix.built(names[4]))

    def test_take_out_a_licence(self):
        for n in ('SGNA1', 'SGNA2', 'SGNB1'):
            self.made(n)
        remix.install_all(['SGNA1', 'SGNA2', 'SGNB1'], self.game, ['m'])
        open(os.path.join(remix.mods(self.game), remix.REMIXER_TABLES + '.utoc'), 'w').close()
        self.runs.clear()
        with mock.patch.object(remix, 'relist') as relist:
            remix.take_out(['SGNA1', 'SGNA2'], self.game)
        self.assertEqual([f for f in self.there() if 'SGNA' in f], [])
        self.assertEqual(remix._state()[1]['installed'], ['SGNB1'])
        self.assertEqual([a[0] for a in self.runs], ['tables'])
        relist.assert_called_once()
        self.assertIsNone(remix.built('SGNA1'))

    def table(self, rows, name=None):
        """ACR Remixer's menu tables in the game, with these rows (their names plain in the .ucas)."""
        from acr_daily import stagelist
        open(os.path.join(remix.paks(self.game), 'pakchunk0-Windows.utoc'), 'wb').close()
        p = os.path.join(remix.mods(self.game), name or remix.REMIXER_TABLES)
        with open(p + '.utoc', 'wb') as f:
            f.write(b'h' + stagelist._CHUNKS[remix.TRACKS_TABLE])
        with open(p + '.ucas', 'wb') as f:
            f.write(b'\x00'.join(r.encode() for r in rows))

    def test_the_tables_failing_after_the_files_are_written_again(self):
        """Report #765: the game crashed setting up every Continental test. A licence's files copied in, the tables'
        writing failing after them: the stages count as installed and nothing wrote the tables again."""
        own, sid = 'WelesS4HafrenSouthFullForward', 'SGNC1HafrenSouthFullForward'
        self.made('SGNC1HafrenSouth')
        self.assertEqual(remix.table_without(self.game, sid), '', 'no table at all')
        self.table([own, 'SGNA1HafrenSouthFullForward'])
        with mock.patch.object(remix, '_run', side_effect=remix.RemixError('build', 'too long')), \
                self.assertRaises(remix.RemixError):
            remix.install_all(['SGNC1HafrenSouth'], self.game, ['m'])
        self.assertTrue(remix.installed(self.game, 'SGNC1HafrenSouth'), 'the trap: it counts as installed')
        self.assertEqual(remix.table_without(self.game, sid), remix.REMIXER_TABLES)
        self.assertIsNone(remix.table_without(self.game, 'sgna1HafrenSouthFullForward'), 'there, in any case')

        def tables(_cmd, args, *_a, **_k):
            self.runs.append(args)
            self.table([own, 'SGNA1HafrenSouthFullForward', sid])
        with mock.patch.object(remix, '_run', side_effect=tables):
            remix.tables_with(self.game, sid)
            remix.tables_with(self.game, sid)
        self.assertEqual([a[0] for a in self.runs], ['tables'], 'written once, then left alone')
        self.assertIn('--force', self.runs[0])

    def test_a_stage_still_without_its_row_is_an_error_not_a_crash(self):
        self.table(['WelesS4HafrenSouthFullForward'])
        with self.assertRaises(remix.RemixError):
            remix.tables_with(self.game, 'SGNC1HafrenSouthFullForward')
        with mock.patch.object(remix, '_run', side_effect=PermissionError('held')), self.assertRaises(remix.RemixError):
            remix.tables_with(self.game, 'SGNC1HafrenSouthFullForward')

    def test_the_list_that_hides_a_stage_is_named(self):
        """Report #806: "the stage isn't in the game's stage list", and nobody could tell whose list it was."""
        own, sid = 'WelesS4HafrenSouthFullForward', 'SGNC1HafrenSouthFullForward'

        def said():
            with mock.patch.object(remix, '_run'), self.assertRaises(remix.RemixError) as e:
                remix.tables_with(self.game, sid)
            return e.exception.detail
        self.assertIn('no list in the game', said())
        self.table([own])
        self.assertIn(remix.REMIXER_TABLES, said())
        self.assertNotIn('another mod', said())
        self.table([own, sid])
        self.table([own], 'pakchunk99-SomeStage_99999_P')       # (a mod's own copy of the table, above every list of ours)
        self.assertIn("another mod's stage list hides it (pakchunk99-SomeStage_99999_P)", said())

    def test_a_table_that_cannot_be_read_stops_nobody(self):
        self.table(['compressed: no names in it'])
        self.assertIsNone(remix.table_without(self.game, 'SGNC1HafrenSouthFullForward'))
        self.assertIsNone(remix.table_without(None, 'SGNC1HafrenSouthFullForward'))

    def test_room_for_them(self):
        free = mock.Mock(free=20 * 2 ** 30)
        with mock.patch('shutil.disk_usage', return_value=free):
            self.assertIsNone(remix.short_of_space(2, self.game))
            gb, drive = remix.short_of_space(15, self.game)
        self.assertGreater(gb, 20)
        self.assertTrue(drive)

    def test_one_download_builds_and_puts_in(self):
        # (the version the server's licences are made with, LC.build: acrd.19 since 16 Dec 2026, its own maker)
        self.assertEqual(remix.INSTALLER, '0.4.5-acrd.19')
        self.assertNotIn(remix.INSTALLER, remix.MADE_BY)
        os.makedirs(remix.work_dir(), exist_ok=True)
        open(os.path.join(remix.mods(self.game), remix.REMIXER_TABLES + '.utoc'), 'w').close()
        remix._put({'installed': [], 'at': {}, remix.TABLES_BY: '0.4.5-acrd.16', remix.TABLES_FROM: remix.FROM_LIST})
        self.assertFalse(remix.tables_due(self.game), "acrd.16's tables are acrd.19's")

    def test_a_full_drive_says_so_and_leaves_no_half_stage(self):
        for n in ('SGNA1', 'SGNA2'):
            self.made(n)
        real = open

        def full(p, mode='r', *a, **k):
            if 'SGNA2' in str(p) and str(p).endswith('.ucas') and 'w' in mode:
                raise OSError(28, 'No space left on device')
            return real(p, mode, *a, **k)
        with mock.patch('builtins.open', full), self.assertRaises(remix.RemixError) as e:
            remix.install_all(['SGNA1', 'SGNA2'], self.game, ['m'])
        self.assertIn('No space', e.exception.detail)
        self.assertFalse(remix.installed(self.game, 'SGNA2'))

    def test_not_with_the_game_running_nor_a_stage_not_made(self):
        with self.assertRaises(remix.RemixError):
            remix.install_all(['SGNX'], self.game, ['m'])
        self.made('SGNX')
        with mock.patch.object(saveslot, 'game_running', return_value=True), self.assertRaises(remix.RemixError):
            remix.install_all(['SGNX'], self.game, ['m'])
        self.assertEqual(self.there(), [])


if __name__ == '__main__':
    unittest.main()
