"""Which files a run on a mod was driven with (modprint.py): the containers of that stage and car alone, their checksums as a zip's list
has them, read once; sent with an event's stages, the time trials and the runs of a mod's own sender."""
import json
import os
import sys
import unittest
import zlib
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_mods import Game, utoc, write  # noqa: E402
from acr_daily import app as app_mod, carlist, community as cm, leagues, modprint as mp, settings, stagelist as sl  # noqa: E402

STAGE = 'GminaFullForward'


class Mods(Game):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(mp, '_crcs', None), mock.patch.dict(mp._seen, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, stem, *ids, names=b'', data=b'data', folder=''):
        d = os.path.join(self.mods, folder)
        write(os.path.join(d, stem + '.utoc'), utoc(*ids) + names)
        write(os.path.join(d, stem + '.ucas'), data)
        write(os.path.join(d, stem + '.pak'), b'pak')

    def files(self, stem, folder=''):
        out = []
        for x in ('pak', 'ucas', 'utoc'):
            with open(os.path.join(self.mods, folder, stem + '.' + x), 'rb') as f:
                b = f.read()
            out.append(['%s.%s' % (stem, x), len(b), '%08x' % zlib.crc32(b)])
        return out


class Prints(Mods):
    def test_the_stage_and_the_car_and_nothing_else(self):
        self.put('Gmina_P', b'a', names=b'DT_PacenoteGminaForward\0', folder='Tracks/Gmina')       # (Forward: the game's list says FullForward)
        self.put('Focus_P', b'b', names=b'..BC_FordFocusWRC01.uasset')
        self.put('Other_P', b'c', names=b'DT_PacenoteOtherForward\0')
        got = mp.of(self.game, STAGE, 'FordFocusWRC01', 'pool-gmina', 'pool-focus')
        self.assertEqual(got, {'stage': {'files': self.files('Gmina_P', 'Tracks/Gmina'), 'item': 'pool-gmina'},
                               'car': {'files': self.files('Focus_P'), 'item': 'pool-focus'}})
        self.assertEqual(mp.of(self.game, 'WelesS3HafrenNorthFullForward', 'FiestaRally2'), {}, "the game's own")
        self.assertEqual(mp.of(self.game, None, 'FordFocusWRC01')['car']['files'], self.files('Focus_P'))

    def test_the_version_this_app_put_in(self):
        self.put('Gmina_P', b'a', names=b'DT_PacenoteGminaForward\0')
        cm._save_installed(self.game, {'mod-7': {'version': '2.0', 'files': ['Gmina_P.pak', 'Gmina_P.ucas', 'Gmina_P.utoc']}})
        self.assertEqual(mp.of(self.game, STAGE, None, 'mod-7')['stage']['version'], '2.0')
        # another file with that stage, put in by hand: not that version's, whatever the record says
        os.remove(os.path.join(self.mods, 'Gmina_P.utoc'))
        self.put('Gmina_old_P', b'a', names=b'DT_PacenoteGminaForward\0')
        self.assertNotIn('version', mp.of(self.game, STAGE, None, 'mod-7')['stage'])

    def test_one_made_on_this_pc(self):
        self.put('zz_acrxs_tc_Ab12_P', b'a', names=b'DT_PacenoteAcrXsAb12Forward\0')
        write(os.path.join(self.mods, 'ACRDaily-tcacr.json'), json.dumps({'AcrXsAb12': {
            'name': 'X', 'item': 'mod-9', 'version': '1.1', 'files': ['zz_acrxs_tc_Ab12_P.' + x for x in ('pak', 'ucas', 'utoc')]}}).encode())
        got = mp.of(self.game, 'AcrXsAb12FullForward', None, 'mod-9')['stage']
        self.assertEqual((got['made'], got['version']), (True, '1.1'))

    def test_one_its_authors_kit_made_here(self):
        self.put('Fafe_P', b'a', names=b'DT_PacenoteFafeForward\0')
        cm._save_installed(self.game, {'fafe': {'version': '1.2', 'files': ['Fafe_P.utoc'], 'built': True}})
        got = mp.of(self.game, 'FafeFullForward', None, 'fafe')['stage']
        self.assertEqual((got['made'], got['version']), (True, '1.2'))

    def test_another_mod_that_changes_the_same(self):
        tables = carlist._CARS_ID[:11]
        self.put('Focus_P', b'body', b'tyres', tables, names=b'..BC_FordFocusWRC01.uasset')
        self.put('zz_more_grip_P', b'tyres', b'x')
        self.put('Laguna_P', b'laguna', tables)                                        # (another car: the cars' tables are put together)
        self.assertEqual(mp.of(self.game, None, 'FordFocusWRC01', None, 'pool-focus')['over'], ['zz_more_grip_P'])
        # two maps with a stage list each: put together too, so neither changes the other
        a_list = sl._CHUNKS[sl.TABLES[0]][:11]
        self.put('MapA_P', b'a', a_list, names=b'DT_PacenoteGminaForward\0')
        self.put('MapB_P', b'b', a_list, names=b'DT_PacenoteOtherForward\0')
        self.assertNotIn('over', mp.of(self.game, STAGE, None, 'pool-gmina'))

    def test_the_lists_made_here_are_no_mod(self):
        for n in (sl.NAME, carlist.NAME, 'acrlaunchertables_P', 'zz_acrlauncher_pacenotes_P'):
            self.put(n, b'a', names=b'DT_PacenoteGminaForward\0')
        self.assertEqual(mp.of(self.game, STAGE, None, 'pool-gmina'), {})

    def test_read_once_until_the_file_changes(self):
        self.put('Gmina_P', b'a', names=b'DT_PacenoteGminaForward\0')
        self.assertIsNone(mp.now(self.game, STAGE), 'nothing is read for the window')
        got = mp.read(self.game, STAGE, None, 'pool-gmina')
        self.assertEqual(mp.now(self.game, STAGE), got)
        with mock.patch.object(mp.zlib, 'crc32', side_effect=AssertionError('read again')):
            mp._seen.clear()
            self.assertEqual(mp.read(self.game, STAGE, None, 'pool-gmina'), got, 'kept on the disk too')
            with mock.patch.object(mp, '_crcs', None):
                mp._seen.clear()
                self.assertEqual(mp.read(self.game, STAGE, None, 'pool-gmina'), got, 'and after a restart')
        p = os.path.join(self.mods, 'Gmina_P.ucas')
        with open(p, 'wb') as f:
            f.write(b'DATA')
        os.utime(p, ns=(1, 1))
        self.assertIsNone(mp.now(self.game, STAGE))
        new = mp.read(self.game, STAGE, None, 'pool-gmina')
        self.assertEqual([a != b for a, b in zip(new['stage']['files'], got['stage']['files'])], [False, True, False])
        os.remove(p)
        self.assertIsNone(mp.now(self.game, STAGE))

    def test_only_a_mods(self):
        with mock.patch.object(mp.threading, 'Thread') as t:
            mp.warm(self.game, [mp.job({'stageId': 'X'}, {'id': 'Y'})])
            t.assert_not_called()
        self.assertEqual(mp.job({'stageId': 'X', 'requires': 'mod-1'}, {'id': 'Y'}), ('X', None, 'mod-1', None))
        self.assertEqual(mp.job({'stageId': 'X'}, {'id': 'Y', 'requires': 'mod-2'}), (None, 'Y', None, 'mod-2'))
        self.assertEqual(mp.job(None, None), (None, None, None, None))


class Sent(Mods):
    """What goes with a time."""

    def setUp(self):
        super().setUp()
        a = self.a = app_mod.App.__new__(app_mod.App)
        a.s, a.api, a.root, a.sub_l, a._community_game = {'token': 't'}, mock.Mock(configured=True), mock.Mock(), mock.Mock(), self.game
        self.put('Gmina_P', b'a', names=b'DT_PacenoteGminaForward\0')
        self.stage, self.want = {'stageId': STAGE, 'requires': 'pool-gmina'}, {'files': self.files('Gmina_P'), 'item': 'pool-gmina'}
        p = mock.patch.object(mp.threading, 'Thread', lambda target, daemon: mock.Mock(start=target))
        p.start()
        self.addCleanup(p.stop)

    def test_read_at_drive_there_at_the_finish(self):
        a = self.a
        a.mod_files_read([self.stage, {'stageId': 'WelesS3HafrenNorthFullForward'}], {'id': 'FiestaRally2'})
        with mock.patch.object(mp, 'of', side_effect=AssertionError('read at the finish')):
            self.assertEqual(a.mod_files(self.stage, {'id': 'FiestaRally2'}), {'stage': self.want})
            self.assertIsNone(a.mod_files({'stageId': 'WelesS3HafrenNorthFullForward'}, {'id': 'FiestaRally2'}))

    def test_not_read_yet_is_read_for_the_next_time(self):
        self.assertIsNone(self.a.mod_files(self.stage))
        self.assertEqual(self.a.mod_files(self.stage), {'stage': self.want})

    def test_with_an_events_stage(self):
        sent = []
        self.a._league_send = sent.append
        with mock.patch.object(settings, 'append_result'):
            o = {'time': 100.0, 'penalty': 0, 'splits': []}
            self.a._league_send_stage(5, 0, {'modFiles': {'stage': self.want}}, o)
            self.a._league_send_stage(5, 1, {'modFiles': None}, o)
        self.assertEqual(sent[0]['modFiles'], {'stage': self.want})
        self.assertNotIn('modFiles', sent[1])

    def test_with_a_time_trials_run(self):
        a = self.a
        a._held_by = lambda _k: {1: {'ch': dict(self.stage, id='w/1', carId='FiestaRally2')}}
        a._live_penalty, a.awaiting, a._check_official = (lambda: None), [], None
        a.mod_files_read([self.stage])
        with mock.patch.object(app_mod.waiting, 'add'), mock.patch.object(app_mod.waiting, 'note'):
            a._await_official(1, {'startedAt': 1, 'clockMs': 5}, None, kind='tt')
        self.assertEqual(a.awaiting[0]['result']['modFiles'], {'stage': self.want})

    def test_with_its_senders_own_runs(self):
        a, it = self.a, {'id': 'mod-7', 'kind': 'track', 'name': 'Gmina', 'stages': [{'stageId': STAGE}],
                         'package': {'version': '1', 'zip': {'sha256': 'f' * 64}}, 'mod': {'id': 7, 'test': {'total': 1, 'done': 0, 'left': ['x']}}}
        cm._save_installed(self.game, {'mod-7': {'version': '1', 'sha256': 'f' * 64, 'files': ['Gmina_P.utoc']}})
        a.api.mod_run.return_value = {'added': True, 'total': 1, 'done': 1, 'left': [], 'ready': True}
        a._mod_say, a.refresh_community = mock.Mock(), mock.Mock()
        with mock.patch.object(app_mod, 'ui'):
            a._mod_run({'track': 'Gmina', 'car': 'Fiesta', 'clockMs': 1, 'points': []}, [it], STAGE, 'FiestaRally2')
        self.assertEqual(a.api.mod_run.call_args.args[1]['modFiles'], {'stage': dict(self.want, item='mod-7', version='1')})


if __name__ == '__main__':
    unittest.main()
