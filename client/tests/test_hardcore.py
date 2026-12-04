"""REMIX (hardcore.py, remix.py): the remixed stage's route in the game's coordinates, the remixer's program out
of its window, the stage's calendar, the judge's start line, and its one-go slot beside COPILOT's."""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from acr_daily import rallyweekend, remix, settings  # noqa: E402
from acr_daily.hardcore import HC_SLOT, is_hc  # noqa: E402
from acr_daily.judge import Judge  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402
from acr_daily import ttui  # noqa: E402


class Remix(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dir = settings.DIR
        settings.DIR = self.tmp

    def tearDown(self):
        settings.DIR = self._dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _build(self, name, preview, offset):
        d = os.path.join(self.tmp, 'remix', name)
        os.makedirs(d)
        with open(os.path.join(d, 'layout.json'), 'w') as f:
            json.dump({'preview': preview, 'length_m': 6684.0}, f)
        with open(os.path.join(d, 'offset.json'), 'w') as f:
            json.dump({'offset': offset}, f)
        with open(os.path.join(d, remix.container(name) + '.stagegen.json'), 'w', encoding='utf-8') as f:
            json.dump({'display': 'Elatia · seed 418302 · 6.7 km'}, f)

    def test_route_in_the_games_coordinates(self):
        # (checked in the game 2 Dec 2026: the car on the start line of SG418302L6000Elatia at x 4359.5, z -3081.2,
        # 2 m from its layout's 11th point moved by the build's offset (6074.1, -261.2, 0))
        prev = [[-1774.07 + i * 10, -2852.38, 216.0] for i in range(20)]
        self._build('SG418302L6000Elatia', prev, [6074.1, -261.2, 0.0])
        pts, length = remix.route('SG418302L6000Elatia')
        self.assertEqual(pts[0], [round(-1774.07 + 6074.1, 2), round(-2852.38 - 261.2, 2)])
        self.assertEqual(len(pts), 20)
        self.assertEqual(length, 6684.0)
        self.assertEqual(remix.display('SG418302L6000Elatia'), 'Elatia · seed 418302 · 6.7 km')
        self.assertIsNone(remix.built('SG1L1Elatia'))
        with self.assertRaises(remix.RemixError):
            remix.route('SG1L1Elatia')

    def test_the_offset_from_the_build_log(self):
        m = remix.OFFSET_RE.search('placed at offset (6074.1, -261.2, 0.0) m; 621 packages rewritten')
        self.assertEqual([float(m.group(i)) for i in (1, 2, 3)], [6074.1, -261.2, 0.0])
        self.assertEqual(remix.PROGRESS_RE.match('@progress 0.420 baking collision').groups(), ('0.420', 'baking collision'))

    def test_the_backend_out_of_the_window(self):
        # a small Windows program (one section) followed by a PyInstaller archive and its cookie, inside other bytes
        sec_raw, sec_size = 0x200, 0x100
        pe = bytearray(0x300)
        pe[0:2] = b'MZ'
        struct.pack_into('<I', pe, 0x3c, 0x80)
        pe[0x80:0x84] = b'PE\0\0'
        struct.pack_into('<H', pe, 0x80 + 6, 1)           # sections
        struct.pack_into('<H', pe, 0x80 + 20, 0xe0)       # optional header
        sec = 0x80 + 24 + 0xe0
        struct.pack_into('<II', pe, sec + 16, sec_size, sec_raw)
        archive = b'A' * 500
        cookie = struct.pack('!8sIIii64s', b'MEI\x0c\x0b\x0a\x0b\x0e', len(archive) + 88, 0, 0, 312, b'python313.dll')
        exe = bytes(pe) + archive + cookie
        window = b'MZ' + b'\x00' * 1000 + exe + b'rust window data after it' * 10
        self.assertEqual(remix.unpack_backend(window), exe)
        with self.assertRaises(remix.RemixError):
            remix.unpack_backend(b'no program here')

    def test_one_command_line_of_ones_own(self):
        os.environ['ACR_DAILY_REMIXER'] = 'python -m stagegen.cli'
        try:
            self.assertEqual(remix.backend('0.4.3'), ['python', '-m', 'stagegen.cli'])
        finally:
            del os.environ['ACR_DAILY_REMIXER']
        self.assertIsNone(remix.backend('0.4.3'), "never the remixer window's own copy: its version can't be told")
        self.assertIn('0.4.3', remix.VERSIONS)
        self.assertEqual(len(remix.VERSIONS['0.4.3']['sha256']), 64)


class AnyEvent(Remix):
    """An organizer's remixed stage (server src/remixstages.js), known by its stage id alone."""

    def test_the_recipe_from_the_stage_id(self):
        self.assertEqual(remix.spec_of('SG418302L6000ElatiaFullForward'),
                         {'level': 'GreeceS3Elatia', 'seed': 418302, 'length': 6000, 'name': 'SG418302L6000Elatia',
                          'version': remix.DEFAULT_VERSION})
        self.assertEqual(remix.spec_of('SG123456L4000HafrenSouthFullForward', {'version': '0.5.0'})['version'], '0.5.0')
        self.assertIsNone(remix.spec_of('WelesS4HafrenSouthFullForward'))
        self.assertIsNone(remix.spec_of('SGCab12HafrenSouthFullForward'), 'a share-code stage: not one an event names')
        self.assertIsNone(remix.spec_of(None))

    def test_the_judge_gets_the_route_start_and_the_games_name_once_made(self):
        self.assertEqual(remix.judge_extras('SG418302L6000ElatiaFullForward'), {}, 'not made yet: nothing')
        self._build('SG418302L6000Elatia', [[i * 10.0, 0.0, 0.0] for i in range(30)], [100.0, -50.0, 0.0])
        x = remix.judge_extras('SG418302L6000ElatiaFullForward', 'Greece')
        self.assertTrue(x['anchorStart'])
        self.assertEqual(x['route'][0], [100.0, -50.0])
        self.assertEqual(x['trackAlias'], 'Greece Elatia · seed 418302 · 6.')
        self.assertEqual(remix.game_name('SG418302L6000Elatia'), 'Greece Elatia · seed 418302 · 6.', 'its rally from its stage')
        # the judge knows it by that name, though the event's track is ACR DAILY's own
        ch = dict(x, id='league:1:0', track='Greece Elatia · remix 418302 · 6.0 km', car='Lancia Stratos HF', penaltyMs=0)
        j = Judge(ch, clock=lambda: 0.0)
        j.feed(_f(100.0, -48.0, 0, 0.0))
        self.assertEqual(j.state, 'armed', j.message)
        self.assertEqual(j.ch['track'], 'Greece Elatia · remix 418302 · 6.0 km', 'sent back as the server named it')

    def test_needed_until_made_and_in_the_game(self):
        game = os.path.join(self.tmp, 'game')
        os.makedirs(os.path.join(game, 'acr', 'Content', 'Paks', '~mods'))
        ids = ['SG418302L6000ElatiaFullForward', 'WelesS4HafrenSouthFullForward', 'SG418302L6000ElatiaFullForward']
        self.assertEqual([x['name'] for x in remix.needed(ids, game)], ['SG418302L6000Elatia'])
        self._build('SG418302L6000Elatia', [[0, 0, 0]] * 12, [0, 0, 0])
        open(os.path.join(game, 'acr', 'Content', 'Paks', '~mods', remix.container('SG418302L6000Elatia') + '.utoc'), 'w').close()
        from unittest import mock
        with mock.patch('acr_daily.saveslot.game_started_at', return_value=None):   # (not this PC's own game, if open)
            self.assertEqual(remix.needed(ids, game), [], 'made and in the game (no game running)')

    def test_the_install_time_outlives_the_apps_settings(self):
        # (3 Dec 2026, Osiek: the app's copy of the settings, loaded as it starts and saved whole on any change, wrote
        # over the install time; DRIVE then closed the game for the stage on every press)
        app_s = settings.load()                          # the app's own copy, from before the install
        remix.mark_installed('SG418302L6000Elatia', when=1000.0)
        settings.save(app_s)                             # any setting changed in the app afterwards
        self.assertEqual(remix.installed_at('SG418302L6000Elatia'), 1000.0)
        game = os.path.join(self.tmp, 'game')
        os.makedirs(os.path.join(game, 'acr', 'Content', 'Paks', '~mods'))
        self._build('SG418302L6000Elatia', [[0, 0, 0]] * 12, [0, 0, 0])
        open(os.path.join(game, 'acr', 'Content', 'Paks', '~mods', remix.container('SG418302L6000Elatia') + '.utoc'), 'w').close()
        from unittest import mock
        with mock.patch('acr_daily.saveslot.game_started_at', return_value=2000.0):
            self.assertEqual(remix.needed(['SG418302L6000ElatiaFullForward'], game), [], 'a game started after it has it')
        with mock.patch('acr_daily.saveslot.game_started_at', return_value=500.0):
            self.assertEqual(len(remix.needed(['SG418302L6000ElatiaFullForward'], game)), 1, 'one started before: not yet')

    def test_the_old_record_in_settings_is_read_once(self):
        s = settings.load()
        s[remix.SETTING] = {'installed': ['SG1L4000Elatia'], 'at': {'SG1L4000Elatia': 42.0}}
        settings.save(s)
        self.assertEqual(remix.installed_at('SG1L4000Elatia'), 42.0)
        remix.mark_installed('SG2L4000Elatia', when=43.0)
        self.assertEqual(remix.installed_at('SG1L4000Elatia'), 42.0, 'kept when the new file is first written')
        self.assertEqual(remix.installed_at('SG2L4000Elatia'), 43.0)


class Calendar(unittest.TestCase):
    def test_a_remixed_stage_in_its_rallys_calendar(self):
        self.assertEqual(rallyweekend.location_preset('SG418302L6000ElatiaFullForward'), 'GreeceWeekendShort')
        self.assertEqual(rallyweekend.location_preset('SG418302L4500HafrenSouthFullForward'), 'WalesWeekendShort')
        self.assertEqual(rallyweekend.location_preset('SGCab12HafrenSouthFullReverse'), 'WalesWeekendShort')
        self.assertEqual(rallyweekend.location_preset('WelesS4HafrenSouthFullForward'), 'WalesWeekendShort')
        self.assertIsNone(rallyweekend.location_preset('SG1L1NowhereFullForward'))


def _f(x, z, clock=0, t=0.0, track='Greece Elatia · seed 418302 · 6.', speed=0.0):
    return Frame(t, int(t * 100) + 1, clock, x, z, speed, 'Lancia Stratos HF', track)


class AnchoredStart(unittest.TestCase):
    CH = {'id': 'hc:2026-12-02', 'track': 'Greece Elatia · seed 418302 · 6.7 km', 'car': 'Lancia Stratos HF',
          'route': [[i * 10.0, 0.0] for i in range(300)], 'penaltyMs': 0, 'anchorStart': True}

    def test_the_route_starts_where_the_clock_does(self):
        j = Judge(dict(self.CH), clock=lambda: 0.0)
        j.feed(_f(99.0, 1.5, 0, 0.0))
        self.assertEqual(j.state, 'armed', j.message)          # (the name the game cut short: still the stage)
        evs = j.feed(_f(100.5, 1.5, 120, 0.2, speed=20))
        self.assertIn('start', evs, j.message)
        self.assertEqual(j.state, 'running')
        self.assertEqual(j.route.start, (100.0, 0.0))
        self.assertAlmostEqual(j.route.length, 2890.0)

    def test_the_location_in_the_games_language(self):
        """The game names the location in its own language: Giulio's Italian game said 'Galles Hafren South · seed
        56198' and his REMIX run stayed practice, never sent (3 Dec 2026). Known by the remixer's menu name."""
        ch = dict(self.CH, menuName='Elatia · seed 418302 · 6.7 km')
        for name in ('Grecia Elatia · seed 418302 · 6.', 'Grèce Elatia · seed 418302 · 6.7',
                     'Griechenland Elatia · seed 41830', 'ギリシャ Elatia · seed 418302 · 6.7 k'):
            j = Judge(dict(ch), clock=lambda: 0.0)
            j.feed(_f(99.0, 1.5, 0, 0.0, track=name))
            self.assertEqual(j.state, 'armed', (name, j.message))
            self.assertIn('start', j.feed(_f(100.5, 1.5, 120, 0.2, speed=20, track=name)), name)
        for name in ('Grecia Elatia · seed 999999 · 6.', 'Grecia Loutraki · seed 418302 · 6', 'Grecia Elatia'):
            j = Judge(dict(ch), clock=lambda: 0.0)
            j.feed(_f(99.0, 1.5, 0, 0.0, track=name))
            self.assertNotEqual(j.state, 'armed', name)       # (another seed, another stage: not this one)

    def test_same_remix_names(self):
        from acr_daily.names import same_remix
        shown = 'Hafren South · seed 56198 · 4.2 km'
        self.assertTrue(same_remix('Galles Hafren South · seed 56198', shown))
        self.assertTrue(same_remix('Wales Hafren South · seed 56198 ·', shown))
        self.assertTrue(same_remix('Pays de Galles Hafren South · se', shown))
        self.assertTrue(same_remix('Gran Bretaña y Gales Hafren Sout', shown))      # (cut in the stage's own name)
        self.assertFalse(same_remix('Galles Hafren South · seed 56199', shown))
        self.assertFalse(same_remix('Galles Hafren North · seed 56198', shown))
        self.assertFalse(same_remix('Galles Hafren South · seed 56198', None))
        self.assertFalse(same_remix('', shown))

    def test_without_it_the_far_start_is_invalid(self):
        ch = dict(self.CH)
        del ch['anchorStart']
        j = Judge(ch, clock=lambda: 0.0)
        j.feed(_f(99.0, 1.5, 0, 0.0))
        j.feed(_f(100.5, 1.5, 120, 0.2, speed=20))
        self.assertEqual(j.state, 'invalid')


class Slot(unittest.TestCase):
    def test_its_own_one_go_slot(self):
        self.assertTrue(is_hc('hc:2026-12-02'))
        self.assertFalse(is_hc('cp:2026-12-02/1'))
        self.assertEqual(ttui.parse_id('hc:2026-12-02'), HC_SLOT)
        self.assertEqual(ttui.label(HC_SLOT), 'REMIX')
        self.assertIn(HC_SLOT, ttui.ONE_GO)
        self.assertEqual(ttui.listed({1: {}, 2: {}, HC_SLOT: {}, ttui.CP_SLOT: {}}), {1: {}, 2: {}})

    def test_my_position_on_the_websites_remix_map(self):
        """The user, 2 Dec 2026: "ON the website i expect at least a map with live view": REMIX's go sends its position
        to /api/hardcore/live (not to a time trial's map)."""
        from unittest import mock
        from types import SimpleNamespace
        ui = SimpleNamespace(tt={HC_SLOT: {}}, s={'token': 't'}, api=mock.Mock(configured=True))
        j = mock.Mock(ch={'id': 'hc:2026-12-02'}, progress=0.25, total_ms=61000, resets=0)
        f = mock.Mock(x=101.04, z=-5.06)
        with mock.patch('acr_daily.ttui.threading.Thread') as th:
            th.side_effect = lambda target, daemon: mock.Mock(start=target)
            ttui.TimeTrialUI._tt_send_live(ui, HC_SLOT, j, f, 'live')
        ui.api.hardcore_live.assert_called_once_with({'challengeId': 'hc:2026-12-02', 'x': 101.0, 'z': -5.1,
                                                      'progress': 0.25, 'totalMs': 61000, 'resets': 0, 'state': 'live'})
        ui.api.tt_live.assert_not_called()

    def test_the_splits_stand_against_the_days_field(self):
        """The user, 4 Dec 2026: "I didnt see any splits correctly. It was just 'You'": my go's slot has the day's board
        (the others' splits, server hardcore.js), and a board fetched later replaces it."""
        from types import SimpleNamespace
        from acr_daily.hardcore import Hardcore
        from acr_daily.standings import standing
        app = SimpleNamespace(tt={})
        h = Hardcore(app)
        h.ch = {'id': 'hc:2026-12-04', 'date': '2026-12-04', 'splits': [0.25, 0.5, 0.75],
                'route': [[i * 10.0, 0.0] for i in range(101)], 'lengthM': 1000}
        h.board = {'date': '2026-12-04', 'entries': [
            {'steamId': 'a', 'name': 'Rob', 'status': 'finished', 'totalMs': 300000, 'splits': [70000, 150000, 225000]}]}
        h._hold()
        st = standing(app.tt[HC_SLOT]['board']['entries'], 'me', 72000, 0)
        self.assertEqual(st['of'], 2)
        newer = {'date': '2026-12-04', 'entries': h.board['entries'] + [
            {'steamId': 'b', 'name': 'Osiek', 'status': 'finished', 'totalMs': 310000, 'splits': [71000, None, None]}]}
        h._take({'on': True}, newer)
        self.assertIs(app.tt[HC_SLOT]['board'], newer)
        self.assertEqual(standing(app.tt[HC_SLOT]['board']['entries'], 'me', 72000, 0)['of'], 3)
        h._take({'on': True}, {'date': '2026-12-03', 'entries': []})     # (another day's: not mine)
        self.assertIs(app.tt[HC_SLOT]['board'], newer)


if __name__ == '__main__':
    unittest.main()
