"""WIDOWMAKER (hardcore.py, remix.py): the remixed stage's route in the game's coordinates, the remixer's program out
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
        self.assertEqual(ttui.label(HC_SLOT), 'WIDOWMAKER')
        self.assertIn(HC_SLOT, ttui.ONE_GO)
        self.assertEqual(ttui.listed({1: {}, 2: {}, HC_SLOT: {}, ttui.CP_SLOT: {}}), {1: {}, 2: {}})


if __name__ == '__main__':
    unittest.main()
