"""Where the downloads are kept (dlfolder.py; the user, 17 Dec 2026: "allow the user to pick where to choose downloads (not
just disk c)"): the folder picked, what is here already moved along, and nothing lost when it is stopped or fails."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import commentator, community, dlfolder, downloads, liveries, remix, saveslot, settings, stageexport  # noqa: E402

FILES = {'commentary/en/bank.json': b'{}', 'commentary/en/a/1.ogg': b'x' * 5000, 'community/london-1.zip': b'z' * 9000,
         'remix/SGN1/layout.json': b'{}', 'remix/bin/1/stagegen-backend.exe': b'MZ', 'tools/Sando/bin/retoc.exe': b'MZ'}
STAY = {'remix/state.json': b'{"installed": ["SGN1"]}', 'remix/versions.json': b'{}', 'community/registry-oxmod/a.pak': b'p',
        'settings.json': b'{}', 'gamemod/ue4ss.zip': b'u'}


class Base(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.top, True)
        self.home, self.other = os.path.join(self.top, 'home'), os.path.join(self.top, 'other')
        os.makedirs(self.other)
        p = mock.patch.object(settings, 'DIR', self.home)
        p.start()
        self.addCleanup(p.stop)
        self.put(self.home, dict(FILES, **STAY))
        self.new = os.path.join(self.other, 'ACR Daily')

    def put(self, base, files):
        for rel, data in files.items():
            p = os.path.join(base, *rel.split('/'))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'wb') as f:
                f.write(data)

    def here(self, base, files):
        return [rel for rel in files if os.path.isfile(os.path.join(base, *rel.split('/')))]

    def copied(self):
        """As on another drive: no links."""
        p = mock.patch.object(dlfolder.os, 'link', side_effect=OSError('another drive'))
        p.start()
        self.addCleanup(p.stop)


class Folder(Base):
    def test_the_apps_own_until_one_is_picked(self):
        self.assertEqual(dlfolder.root(), self.home)
        self.assertIsNone(dlfolder.ready())
        self.assertEqual(dlfolder.size(), sum(len(b) for b in FILES.values()))

    def moved_whole(self):
        far = []
        self.assertTrue(dlfolder.move(dlfolder.target(self.other), lambda a, b: far.append((a, b))))
        self.assertEqual(dlfolder.root(), self.new)
        self.assertEqual(self.here(self.new, FILES), list(FILES))
        self.assertEqual(self.here(self.home, FILES), [], 'the old ones gone')
        self.assertEqual(self.here(self.home, STAY), list(STAY), 'what the app must always know stays')
        self.assertEqual(far[-1][0], far[-1][1])
        with open(os.path.join(self.new, 'community', 'london-1.zip'), 'rb') as f:
            self.assertEqual(f.read(), FILES['community/london-1.zip'])
        dlfolder._known.clear()
        self.assertEqual(dlfolder.root(), self.new, 'known after a restart')

    def test_moved_on_the_same_drive(self):
        self.moved_whole()

    def test_moved_to_another_drive(self):
        self.copied()
        self.moved_whole()

    def test_every_kind_goes_there(self):
        dlfolder.move(self.new)
        man = {'id': 'a', 'version': '1'}
        for p in (commentator.pack_root(), community.cache_path(man), community.build_dir(), community.unpacked_dir(man),
                  liveries.cache_path({'id': 1}), remix.work_dir()):
            self.assertTrue(dlfolder._inside(p, self.new), p)
        for p in (remix.state_dir(), community.registry_dir({'group': 'g'})):
            self.assertTrue(dlfolder._inside(p, self.home), p)
        self.assertEqual(remix._state()[1]['installed'], ['SGN1'])

    def test_and_back_again(self):
        dlfolder.move(self.new)
        self.assertEqual(dlfolder.target(self.top), os.path.join(self.top, 'ACR Daily'))
        self.assertTrue(dlfolder.move(self.home))
        self.assertEqual(dlfolder.root(), self.home)
        self.assertEqual(self.here(self.home, dict(FILES, **STAY)), list(dict(FILES, **STAY)))
        self.assertFalse(os.path.exists(self.new), 'its empty folder gone too')

    def test_the_players_own_files_are_left_alone(self):
        dlfolder.move(self.new)
        self.put(self.new, {'mine.txt': b'!'})
        dlfolder.move(self.home)
        self.assertEqual(os.listdir(self.new), ['mine.txt'])

    def test_stopped_nothing_has_changed(self):
        self.copied()
        n = [0]

        def stop():
            n[0] += 1
            return n[0] > 5
        with self.assertRaises(dlfolder.FolderError) as e:
            dlfolder.move(self.new, stop=stop)
        self.assertTrue(e.exception.stopped)
        self.assertEqual((dlfolder.root(), self.here(self.home, FILES)), (self.home, list(FILES)))
        self.assertFalse(os.path.exists(self.new), 'nothing half there')

    def test_a_full_drive_is_said_first(self):
        with mock.patch.object(dlfolder, '_device', side_effect=[1, 2]), \
                mock.patch.object(dlfolder.shutil, 'disk_usage', return_value=NS(free=1000)):
            with self.assertRaisesRegex(dlfolder.FolderError, 'free space'):
                dlfolder.move(self.new)
        self.assertEqual((dlfolder.root(), self.here(self.home, FILES)), (self.home, list(FILES)))

    def test_a_write_that_fails(self):
        self.copied()
        with mock.patch.object(dlfolder.shutil, 'copystat', side_effect=[None, None, OSError(28, 'No space left')]):
            with self.assertRaisesRegex(dlfolder.FolderError, 'No space left'):
                dlfolder.move(self.new)
        self.assertEqual((dlfolder.root(), self.here(self.home, FILES)), (self.home, list(FILES)))
        self.assertFalse(os.path.exists(self.new))

    def test_a_file_in_use_goes_later(self):
        held, rm = os.path.join(self.home, 'commentary', 'en', 'a', '1.ogg'), os.remove
        with mock.patch.object(dlfolder.os, 'remove', side_effect=lambda p: (_ for _ in ()).throw(PermissionError()) if p == held else rm(p)):
            self.assertFalse(dlfolder.move(self.new))
        self.assertEqual(dlfolder.root(), self.new)
        self.assertTrue(os.path.isfile(held))
        dlfolder.tidy()
        self.assertFalse(os.path.exists(held))
        self.assertEqual(self.here(self.new, FILES), list(FILES))
        self.assertNotIn('left', dlfolder._read())

    def test_folders_that_cant_be(self):
        game = os.path.join(self.top, 'game')
        with self.assertRaises(dlfolder.FolderError):
            dlfolder.target(os.path.join(game, 'acr'), game)
        with self.assertRaises(dlfolder.FolderError):
            dlfolder.target(os.path.join(self.home, 'community'), None)
        with mock.patch.object(dlfolder.os, 'makedirs', side_effect=PermissionError(13, 'Permission denied')):
            with self.assertRaisesRegex(dlfolder.FolderError, 'Permission denied'):
                dlfolder.target(self.other)
        self.assertEqual(dlfolder.target(self.new), self.new, 'named so already: not one in another')
        self.assertFalse(os.path.exists(self.new), 'nothing made until they say yes')

    def test_its_drive_gone(self):
        dlfolder.move(self.new)
        shutil.rmtree(self.other)
        self.assertIn(self.new, dlfolder.ready())
        self.assertEqual(remix._state()[1]['installed'], ['SGN1'], 'what is in the game is still known')
        with self.assertRaises(remix.RemixError):
            remix.build({'name': 'X'}, 'game', [])
        third = os.path.join(self.top, 'third', 'ACR Daily')
        self.assertTrue(dlfolder.move(third), 'another one, from nothing')
        self.assertEqual((dlfolder.root(), dlfolder.ready()), (third, None))


class Where(Base):
    """#160: the line by CHANGE FOLDER says where the downloads are and where what's installed is (the game's folder),
    with what each holds."""

    def test_both_places_and_their_sizes(self):
        game = os.path.join(self.top, 'game')
        self.put(game, {'acr/Content/Paks/~mods/zz_london_P.pak': b'p' * 3000, 'acr/Content/Paks/~mods/zz_london_P.utoc': b'u'})
        page = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        page.app = NS(_community_game=game)
        self.assertIn(self.home, page.where_text())           # (not measured yet: the folders without sizes)
        page._measure()
        mods = os.path.join(game, 'acr', 'Content', 'Paks', '~mods')
        self.assertEqual(page._sizes, (dlfolder.size(), mods, 3001), 'the fast count = dlfolder.size')
        lines = page.where_text().split('\n')
        self.assertEqual(len(lines), 2)
        self.assertIn(self.home, lines[0])
        self.assertIn(mods, lines[1])
        self.assertIn("game's folder", lines[1])

    def test_no_game_found(self):
        page = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        page.app = NS(_community_game=None)
        page._measure()
        self.assertEqual(len(page.where_text().split('\n')), 1)


class Page(Base):
    """The download manager's side: not while something goes, the line waiting for it."""
    def setUp(self):
        super().setUp()
        from test_downloads import App, Packs
        for p in (mock.patch.object(commentator, 'packs', Packs()), mock.patch.object(commentator, 'lang_of_app', return_value='en'),
                  mock.patch.object(commentator, 'bank_folder', return_value='x'), mock.patch.object(liveries, 'installed', return_value={}),
                  mock.patch.object(saveslot, 'game_running', side_effect=lambda: self.running)):
            p.start()
            self.addCleanup(p.stop)
        self.running = False
        self.a = App()
        self.d = self.a.downloads

    def wait(self):
        end = time.monotonic() + 10
        while not self.d.moving['over'] and time.monotonic() < end:
            time.sleep(0.01)

    def test_only_when_nothing_goes(self):
        self.assertIsNone(self.d.cant_move())
        self.running = True
        self.assertIn('Close the game', self.d.cant_move())
        self.running = False
        self.d.press(('comm', 'de'))
        self.assertIn('Wait', self.d.cant_move())

    def test_the_line_waits_for_it(self):
        self.a.s[stageexport.SETTING] = os.path.join(self.home, 'tools', 'Sando')
        self.d.move_to(self.new)
        self.assertEqual(self.d.current()[0], 'Moving your downloads')
        self.d.press(('comm', 'de'))
        self.assertIsNone(self.d.now if not self.d.moving or not self.d.moving['over'] else None)
        self.wait()
        self.d.step()
        self.assertIsNone(self.d.moving)
        self.assertEqual(self.d.moved, ('Done: your downloads are in %s.' % self.new, True))
        self.assertEqual(self.d.now, ('comm', 'de'))
        self.assertEqual(self.a.s[stageexport.SETTING], os.path.join(self.new, 'tools', 'Sando'))

    def test_no_drive_said_on_the_row(self):
        dlfolder._write({'folder': os.path.join(self.top, 'gone', 'ACR Daily')})
        self.d.press(('comm', 'de'))
        self.assertIsNone(self.d.now)
        self.assertEqual(self.d.status(('comm', 'de'))['state'], 'failed')


if __name__ == '__main__':
    unittest.main()
