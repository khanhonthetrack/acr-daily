"""ACR-Daily.exe --rebuild-lists (rebuild.py): what ACR Launcher runs before it starts the game: its exit codes, the open
app asked instead, where the program is."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import carlist, community, rebuild as rb, remix, saveslot, settings, single, stagelist  # noqa: E402

REFRESH = remix.refresh_tables


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = os.path.join(self.tmp, 'ACR')
        os.makedirs(os.path.join(self.game, 'acr', 'Content', 'Paks', '~mods'))
        self.on = {'game': False, 'wanted': True, 'supported': True, 'present': False, 'stale': False}
        self.built = []
        self.patch(settings, 'DIR', os.path.join(self.tmp, 'app'))
        self.patch(community, 'game_running', lambda: self.on['game'])
        self.patch(stagelist, 'supported', lambda _g: self.on['supported'])
        self.patch(stagelist, 'wanted', lambda _g, _f=None: self.on['wanted'])
        self.patch(stagelist, 'present', lambda _g: self.on['present'])
        self.patch(stagelist, 'stale', lambda _g: self.on['stale'])
        self.patch(stagelist, 'build', self.build)
        self.patch(stagelist, 'resign', lambda _g: self.built.append('resign'))
        self.patch(remix, 'refresh_tables', lambda _g, force=False: self.built.append('tables') or True)

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def build(self, _game, _tool=None, tell=None):
        self.built.append('list')
        self.on.update(present=self.on['wanted'], stale=False)


class Run(Base):
    def test_made_and_the_remixers_tables_after_it(self):
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertEqual(self.built, ['list', 'tables', 'resign'])
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertEqual(self.built, ['list', 'tables', 'resign'], 'right already: nothing made')

    def test_one_not_wanted_any_more_goes(self):
        self.on.update(present=True, stale=True, wanted=False)
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertFalse(self.on['present'])

    def test_couldnt_be_made(self):
        def no(*_a, **_k):
            raise stagelist.ListError('tools', "Sando's tools aren't on this PC")
        with mock.patch.object(stagelist, 'build', no):
            self.assertEqual(rb.run(self.game), rb.FAILED)
        with open(os.path.join(settings.DIR, 'logs', 'stagelist.log'), encoding='utf-8') as f:
            self.assertIn("Sando's tools", f.read())

    def test_a_build_of_the_game_it_cant_be_made_for(self):
        self.on['supported'] = False
        self.assertEqual(rb.run(self.game), rb.FAILED)
        self.assertEqual(self.built, [])

    def test_a_car_list_that_failed_is_said(self):
        with mock.patch.object(carlist, 'wanted', return_value=True), mock.patch.object(carlist, 'due', return_value=True), \
                mock.patch.object(carlist, 'build', side_effect=stagelist.ListError('build', 'x')):
            self.assertEqual(rb.run(self.game), rb.FAILED)
        self.assertIn('list', self.built, 'the stages all the same')

    def test_the_game_open_or_not_found(self):
        self.on['game'] = True
        self.assertEqual(rb.run(self.game), rb.GAME_OPEN)
        self.assertEqual(rb.run(None), rb.NO_GAME)
        self.assertEqual(self.built, [])


class Remixed(Base):
    """A remixed or licence stage switched off (or on again) in ACR Launcher: its files moved out of ~mods."""
    A, B = 'SG418302L6000HafrenSouth', 'SGN0A1B2C3DElatia'

    def setUp(self):
        super().setUp()
        self.on['wanted'] = False
        self.mods = os.path.join(self.game, 'acr', 'Content', 'Paks', '~mods')
        self.patch(remix, 'refresh_tables', REFRESH)
        self.patch(remix, 'tables_due', lambda _g: False)
        self.patch(remix, 'installer', lambda _c: ['remixer'])
        self.patch(remix, '_run_now', self.remixer)
        self.ran, self.leaves = 0, b''
        for n in (self.A, self.B):
            self.stage(n)
        self.remixer(None, ['tables'], None, 0, 0)
        self.ran = 0

    def stage(self, name):
        for x in ('pak', 'ucas', 'utoc', 'stagegen.json'):
            with open(os.path.join(self.mods, 'pakchunk99-%s_Stagegen_1_P.%s' % (name, x)), 'wb') as f:
                f.write(b'{}')

    def off(self, name):
        for x in ('pak', 'ucas', 'utoc'):                # (as ACR Launcher: the pak's files only)
            os.remove(os.path.join(self.mods, 'pakchunk99-%s_Stagegen_1_P.%s' % (name, x)))

    def remixer(self, _cmd, args, *_a):
        """ACR Remixer's `tables`: the stages there, or no tables at all."""
        self.assertEqual(args[0], 'tables')
        self.ran += 1
        names = [n for n in (self.A, self.B) if os.path.exists(os.path.join(self.mods, 'pakchunk99-%s_Stagegen_1_P.utoc' % n))]
        for x in ('utoc', 'ucas', 'pak'):
            p = os.path.join(self.mods, remix.REMIXER_TABLES + '.' + x)
            if os.path.exists(p):
                os.remove(p)
            if names:
                with open(p, 'wb') as f:
                    f.write(b'Wales' + b''.join(n.encode() + b'FullForwardSTAGEGEN_' + n.encode() for n in names) + self.leaves)

    def tables(self):
        try:
            with open(os.path.join(self.mods, remix.REMIXER_TABLES + '.ucas'), 'rb') as f:
                return f.read()
        except OSError:
            return None

    def test_one_switched_off_leaves_the_menu_and_comes_back(self):
        self.assertEqual((rb.run(self.game), self.ran), (rb.DONE, 0), 'as they were: nothing made')
        self.off(self.B)
        self.assertTrue(remix.tables_behind(self.game), 'the app sees it too')
        self.assertEqual((rb.run(self.game), self.ran), (rb.DONE, 1))
        self.assertNotIn(self.B.encode(), self.tables())
        self.assertIn(self.A.encode(), self.tables())
        self.stage(self.B)
        self.assertEqual((rb.run(self.game), self.ran), (rb.DONE, 2))
        self.assertIn(self.B.encode(), self.tables())

    def test_all_off_then_on(self):
        self.off(self.A)
        self.off(self.B)
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertIsNone(self.tables())
        self.stage(self.A)
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertIn(self.A.encode(), self.tables())

    def test_a_name_it_leaves_in_isnt_made_again_for_ever(self):
        self.leaves = b'SG1L5000Munster'
        self.off(self.B)
        self.assertEqual([rb.run(self.game), rb.run(self.game), self.ran], [rb.DONE, rb.DONE, 1])

    def test_one_that_couldnt_be_made_again_is_said(self):
        self.off(self.B)
        with mock.patch.object(remix, 'installer', side_effect=remix.RemixError('backend', 'no internet')):
            self.assertEqual(rb.run(self.game), rb.FAILED)
        self.assertEqual(rb.run(self.game), rb.DONE, 'tried again the next time')

    def test_a_stage_with_no_entry_of_its_own_is_none(self):
        os.remove(os.path.join(self.mods, 'pakchunk99-%s_Stagegen_1_P.stagegen.json' % self.B))
        self.remixer(None, ['tables'])
        with open(os.path.join(self.mods, remix.REMIXER_TABLES + '.ucas'), 'wb') as f:
            f.write(self.A.encode())
        self.assertFalse(remix.tables_wrong(self.game))


class Hidden(Base):
    """Issue #251 (and #197, #235): ACR Remixer's menu tables load over our list, and where its program couldn't write them again
    they hid every track put in since, which DOWNLOADS called installed. In the real game, 2 Jan 2027: Rally Poland had no row."""
    SET = 'acrxs_registry_P'

    def setUp(self):
        super().setUp()
        self.mods = os.path.join(self.game, 'acr', 'Content', 'Paks', '~mods')
        self.patch(remix, 'refresh_tables', REFRESH)
        self.patch(remix, 'tables_due', lambda _g: False)
        self.patch(stagelist, 'tools', lambda _t=None, _g=None: {'retoc': 'x'})
        self.patch(stagelist, 'present', lambda _g: os.path.isfile(os.path.join(self.mods, stagelist.NAME + '.utoc')))
        self.fails = False
        self.patch(saveslot, 'game_running', lambda: False)
        self.patch(remix, 'installer', lambda _c: None)     # (taken by an antivirus, or never downloaded)
        self.put(remix.REMIXER_TABLES, b'Wales LousaFullForward', 1000)
        self.put(stagelist.NAME, b'Wales LousaFullForward FafeFullForward', 2000)
        settings.save({stagelist.ROWS: ['FafeFullForward', 'LousaFullForward']})

    def put(self, name, data, at=None):
        for x in ('utoc', 'ucas', 'pak'):
            p = os.path.join(self.mods, name + '.' + x)
            with open(p, 'wb') as f:
                f.write(data)
            if at:
                os.utime(p, (at, at))

    def build(self, _game, _tool=None, tell=None):
        if self.fails:
            raise stagelist.ListError('build', 'no')
        self.built.append('list')
        self.put(stagelist.NAME, b'Wales LousaFullForward FafeFullForward')
        self.on.update(stale=False)

    def there(self, name):
        return os.path.isfile(os.path.join(self.mods, name + '.utoc'))

    def log(self):
        with open(os.path.join(settings.DIR, 'logs', 'stagelist.log'), encoding='utf-8') as f:
            return f.read()

    def test_tables_that_cant_be_made_again_go_under_our_list(self):
        self.assertEqual(remix.rows_hidden(self.game), ['FafeFullForward'])
        self.assertFalse(rb.right(self.game), 'a track hidden is not "done"')
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertEqual((self.there(remix.REMIXER_TABLES), self.there(remix.UNDER_TABLES)), (False, True))
        self.assertEqual(remix.rows_hidden(self.game), [])
        self.assertIn("couldn't be made again", self.log())
        self.assertIn('hid tracks', self.log())
        self.built.clear()
        self.assertEqual((rb.run(self.game), self.built), (rb.DONE, []), 'and it stays so')

    def test_written_again_and_still_without_a_track(self):
        """Its program skips a list it can't read and says nothing: newer than our list, and the track not in it."""
        self.patch(remix, 'installer', lambda _c: ['remixer'])
        self.patch(remix, '_run_now', lambda *_a: self.put(remix.REMIXER_TABLES, b'Wales LousaFullForward'))
        self.assertEqual(rb.run(self.game), rb.DONE)
        self.assertFalse(self.there(remix.REMIXER_TABLES))

    def test_as_they_were_when_our_list_cant_be_made(self):
        self.fails = True
        self.assertEqual(rb.run(self.game), rb.FAILED)
        self.assertEqual((self.there(remix.REMIXER_TABLES), self.there(remix.UNDER_TABLES)), (True, False), 'the licences stay in the game')

    def test_never_under_a_running_game(self):
        with mock.patch.object(saveslot, 'game_running', lambda: True):
            self.assertFalse(remix.tables_under(self.game))
        self.assertTrue(self.there(remix.REMIXER_TABLES))

    def test_a_list_put_in_with_an_old_date(self):
        """Unzipped or moved in, a file keeps its time: the remixer's own note says what it read."""
        self.put(remix.REMIXER_TABLES, b'Wales LousaFullForward FafeFullForward', 3000)
        found = [(os.path.join(self.mods, self.SET), [stagelist.TRACKS])]
        self.patch(stagelist, 'carriers', lambda _g: found)
        self.put(self.SET, b'x', 500)
        note = os.path.join(self.mods, remix.REMIXER_TABLES + '.sources.json')
        with open(note, 'w') as f:
            json.dump([['zz_acrdaily_stagelist_999_p.utoc', 1, 1]], f)
        self.assertTrue(remix.tables_behind(self.game))
        with open(note, 'w') as f:
            json.dump([[self.SET + '.utoc', 1, 1]], f)
        self.assertFalse(remix.tables_behind(self.game))
        found[0] = (found[0][0], ['UI/Datatable/DT_LoadingScreen'])       # (a table it doesn't write: not in its note)
        os.remove(note)
        self.assertFalse(remix.tables_behind(self.game))


class Main(Base):
    def test_the_marker_is_gone_after_and_an_error_is_a_code(self):
        seen = []
        with mock.patch.object(single, 'acquire', return_value=True), \
                mock.patch('acr_daily.modinstall.game_dir', return_value=self.game), \
                mock.patch.object(rb, 'run', side_effect=lambda _g: seen.append(rb.being_made()) or rb.DONE):
            self.assertEqual(rb.main(), rb.DONE)
        self.assertEqual((seen, rb.being_made()), ([True], False))
        with mock.patch.object(single, 'acquire', return_value=True), \
                mock.patch('acr_daily.modinstall.game_dir', side_effect=RuntimeError('x')):
            self.assertEqual(rb.main(), rb.FAILED)

    def test_where_the_program_is(self):
        rb.say_where()
        self.assertFalse(os.path.exists(os.path.join(settings.DIR, rb.APP)), 'from source: no program to start')
        with mock.patch.object(sys, 'frozen', True, create=True):
            rb.say_where()
        with open(os.path.join(settings.DIR, rb.APP), encoding='utf-8') as f:
            got = json.load(f)
        self.assertEqual((got['exe'], got['rebuildLists']), (sys.executable, '--rebuild-lists'))


class Open(Base):
    """The app open: asked, and it answers."""
    def app(self, update=None):
        a = mock.Mock(spec=['root', '_community_game', '_lists_busy', '_lists_tools_busy', '_export_ahead', '_all_queue', '_lists_update'])
        a._community_game, a._lists_busy, a._lists_tools_busy, a._all_queue = self.game, False, False, None
        a._export_ahead.return_value = None
        a._lists_update.side_effect = update or (lambda force=False: self.build(self.game))
        return a

    def ask(self, listener):
        now = [0.0]

        def sleep(s):
            now[0] += s
            if listener:
                listener.tick()
        with mock.patch.object(single, 'acquire', return_value=False):
            with mock.patch.object(rb, 'ask', lambda f=rb.ask: f(sleep, lambda: now[0])):
                return rb.main()

    def test_it_makes_them(self):
        a = self.app()
        self.assertEqual(self.ask(rb.Listener(a)), rb.DONE)
        a._lists_update.assert_called_once_with(force=True)
        self.assertEqual(self.ask(rb.Listener(a)), rb.DONE)
        self.assertEqual(self.built, ['list'], 'right already')
        self.assertEqual(sorted(os.listdir(settings.DIR)), [], 'nothing left behind')

    def test_waited_for_while_it_works(self):
        a = self.app()
        left = [5]

        def update(force=False):
            a._lists_busy = True
        a._lists_update.side_effect = update
        listener = rb.Listener(a)
        real = listener.look

        def look():
            if a._lists_busy:
                left[0] -= 1
                if not left[0]:
                    self.build(self.game)
                    a._lists_busy = False
            real()
        listener.look = look
        self.assertEqual(self.ask(listener), rb.DONE)

    def test_it_couldnt_or_is_busy_or_the_game_runs(self):
        self.assertEqual(self.ask(rb.Listener(self.app(lambda force=False: None))), rb.FAILED)
        a = self.app()
        a._export_ahead.return_value = {'id': 'x'}
        self.assertEqual(self.ask(rb.Listener(a)), rb.APP_BUSY)
        self.on['game'] = True
        self.assertEqual(self.ask(rb.Listener(self.app())), rb.GAME_OPEN)

    def test_an_older_app_open_doesnt_answer(self):
        self.assertEqual(self.ask(None), rb.APP_BUSY)
        self.assertEqual(os.listdir(settings.DIR), [])


if __name__ == '__main__':
    unittest.main()
