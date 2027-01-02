"""remix.py: a stage ACR Remixer made (a licence test's): its route in the game's coordinates, the
stages events had made taken off the PC, the stage's calendar, the judge's start line."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from acr_daily import rallyweekend, remix, settings  # noqa: E402
from acr_daily.judge import Judge  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402


class Base(unittest.TestCase):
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


class Remix(Base):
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

    def test_one_command_line_of_ones_own(self):
        os.environ['ACR_DAILY_REMIXER'] = 'python -m stagegen.cli'
        try:
            self.assertEqual(remix.backend('0.4.3'), ['python', '-m', 'stagegen.cli'])
        finally:
            del os.environ['ACR_DAILY_REMIXER']
        self.assertIsNone(remix.backend('0.4.3'), "never the remixer window's own copy: its version can't be told")

    def test_one_build_and_the_word_an_older_server_asks_for(self):
        """The licences' one, which puts them in too. acrd.11 is named, never fetched: a server from before 29 Dec 2026 shows
        three shared mods (JAnVi's, Touquet, Ouninpohja) only to an app that names it."""
        self.assertEqual(sorted(remix._BUILT_IN), [remix.INSTALLER])
        self.assertIn('0.4.5-acrd.11', remix.known().split(','))
        self.assertIn(remix.INSTALLER, remix.known().split(','))
        with self.assertRaises(remix.RemixError):
            remix.fetch('0.4.5-acrd.11')

    def test_a_stage_asked_for_as_acrd_19_is_made_with_acrd_21_and_one_already_made_is_kept(self):
        """acrd.19 stopped at a mod's stage list it couldn't read, for every stage of a licence ("only 60 of 70 rows found", 31 Dec 2026).
        The roads are the same: 75 stages already made with it, 90 GB, are not made again."""
        self.assertIn('0.4.5-acrd.19', remix.known().split(','), 'or the server shows this app no licence')
        exe = os.path.join(remix.work_dir(), 'bin', '0.4.5-acrd.21', 'stagegen-backend.exe')
        os.makedirs(os.path.dirname(exe), exist_ok=True)
        with open(exe, 'wb') as f:
            f.write(b'MZ')
        self.assertEqual(remix.fetch('0.4.5-acrd.19'), [exe])
        self.assertEqual(remix.fetch(remix.INSTALLER), [exe], 'one program, fetched once')
        d = os.path.join(remix.work_dir(), 'SGNR1HafrenSouth')
        os.makedirs(d)
        for n, x in (('layout.json', {}), ('offset.json', {'version': '0.4.5-acrd.19'})):
            with open(os.path.join(d, n), 'w', encoding='utf-8') as f:
                json.dump(x, f)
        self.assertEqual(remix.built('SGNR1HafrenSouth', '0.4.5-acrd.19'), d)


class Antivirus(Base):
    """An antivirus takes the builder away (Bitdefender, issue #231): said, with its place, not a general failure."""

    def test_gone_as_soon_as_it_is_there(self):
        data = b'MZ builder'
        v = {'url': 'https://x/y', 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        for gone in (False, True):
            real = os.replace

            def replace(a, b):
                real(a, b)
                if gone:
                    os.remove(b)
            with mock.patch.dict(remix.VERSIONS, {'9.9': v}), mock.patch.object(remix, 'backend', return_value=None), \
                    mock.patch('acr_daily.dlfolder.ready', return_value=None), mock.patch.object(remix, 'work_dir', return_value=self.tmp), \
                    mock.patch('urllib.request.urlopen', return_value=io.BytesIO(data)), mock.patch.object(remix.os, 'replace', replace):
                if not gone:
                    self.assertTrue(os.path.isfile(remix.fetch('9.9')[0]))
                    continue
                with self.assertRaises(remix.RemixError) as e:
                    remix.fetch('9.9')
            self.assertIn('antivirus', e.exception.detail)
            self.assertIn('stagegen-backend.exe', e.exception.detail)

    def test_access_denied_as_it_is_put_in_place(self):
        """0.3.2, 1 Jan 2027: "ACR Remixer couldn't be fetched: [WinError 5]". Held for a moment: tried again; for good: the antivirus named."""
        data = b'MZ builder'
        v = {'url': 'https://x/y', 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        real = os.replace
        for refused in (2, 99):
            n = []

            def replace(a, b):
                n.append(1)
                if len(n) <= refused:
                    raise PermissionError(13, 'Access is denied', a, 5)
                real(a, b)
            with mock.patch.dict(remix.VERSIONS, {'9.9': v}), mock.patch.object(remix, 'backend', return_value=None), \
                    mock.patch('acr_daily.dlfolder.ready', return_value=None), mock.patch.object(remix, 'work_dir', return_value=self.tmp), \
                    mock.patch('urllib.request.urlopen', return_value=io.BytesIO(data)), mock.patch.object(remix.os, 'replace', replace), \
                    mock.patch.object(remix.time, 'sleep'):
                if refused == 2:
                    self.assertTrue(os.path.isfile(remix.fetch('9.9')[0]))
                    continue
                with self.assertRaises(remix.RemixError) as e:
                    remix.fetch('9.9')
            self.assertIn('antivirus', e.exception.detail)
            self.assertNotIn('WinError', e.exception.detail)

    def program(self, *lines):
        """A builder that says these lines, then never ends."""
        p = os.path.join(self.tmp, 'hangs.py')
        with open(p, 'w') as f:
            f.write('import time\n' + ''.join('print(%r, flush=True)\n' % x for x in lines) + 'time.sleep(600)\n')
        return [sys.executable, p]

    def test_a_stage_that_is_written_is_not_waited_for(self):
        # (it stood at 99%, "finishing", up to 10 minutes for a check whose words only go into a log)
        lines = ['@progress 0.990 finishing', 'placed at offset (1.0, 2.0, 3.0) m; 5 packages', r'  wrote C:\x\a.utoc', r'  wrote C:\x\a.stagegen.json']
        with mock.patch.object(remix, 'CHECK_S', 1.0):
            t = time.monotonic()
            self.assertEqual(remix._run_now(self.program(*lines), [], None, 60, 0), lines[1:])
        self.assertLess(time.monotonic() - t, 20)

    def test_one_that_says_nothing_more_is_ended(self):
        # (its lines were read until it ended, so its time limit never came)
        t = time.monotonic()
        with self.assertRaises(remix.RemixError) as e:
            remix._run_now(self.program('reading'), [], None, 2, 0)
        self.assertIn('too long', e.exception.detail)
        self.assertLess(time.monotonic() - t, 20)

    def test_gone_or_barred_as_it_is_started(self):
        with self.assertRaises(remix.RemixError) as e:
            remix._run_now([os.path.join(self.tmp, 'stagegen-backend.exe')], ['build'], None, 9, 0)
        self.assertIn('antivirus', e.exception.detail)
        barred = OSError()
        barred.winerror = 225
        self.assertIn('antivirus', remix._taken(__file__, barred).detail)
        self.assertIsNone(remix._taken(__file__))


class EventsGone(Base):
    """The stages events had ACR Remixer make, taken off the PC (drop_events); the licences' stay."""

    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.tmp, 'game')
        os.makedirs(remix.mods(self.game))
        for p in (mock.patch('acr_daily.saveslot.game_running', return_value=False), mock.patch.object(remix, 'save_guard'),
                  mock.patch('acr_daily.saveslot.read_save', side_effect=OSError)):
            self.guard = p.start()
            self.addCleanup(p.stop)
        for n in ('SG418302L6000Elatia', 'SGN3FBC50FHafrenSouth'):
            self._build(n, [[0, 0, 0]] * 12, [0, 0, 0])
            for x in ('.utoc', '.ucas', '.pak', '.stagegen.json'):
                open(os.path.join(remix.mods(self.game), remix.container(n) + x), 'w').close()
            remix.mark_installed(n, when=1000.0)
        # (one made and never put in; a program only those used; somebody's own remixed stage, not the app's)
        self._build('SG7L4000Munster', [[0, 0, 0]] * 12, [0, 0, 0])
        for v in ('0.4.3', '0.4.5-acrd.17', '0.4.5-acrd.21'):
            os.makedirs(os.path.join(remix.work_dir(), 'bin', v))
        self.program = os.path.join(remix.work_dir(), 'bin', remix.INSTALLER, 'stagegen-backend.exe')
        open(self.program, 'w').close()
        open(os.path.join(remix.mods(self.game), remix.container('SG55L5000Elatia') + '.utoc'), 'w').close()

    def left(self):
        return sorted(os.listdir(remix.mods(self.game))), sorted(os.listdir(remix.work_dir())), sorted(
            os.listdir(os.path.join(remix.work_dir(), 'bin')))

    def test_off_the_pc_and_the_licences_stay(self):
        self.assertEqual(remix.drop_events(self.game), ['SG418302L6000Elatia'])
        mods, made, programs = self.left()
        self.assertEqual({x.split('_')[0] for x in mods}, {'pakchunk99-SGN3FBC50FHafrenSouth', 'pakchunk99-SG55L5000Elatia'})
        self.assertEqual([x for x in made if x.startswith('SG')], ['SGN3FBC50FHafrenSouth'])
        self.assertEqual(programs, ['0.4.5-acrd.21'])
        self.assertIsNone(remix.installed_at('SG418302L6000Elatia'))
        self.assertEqual(remix.installed_at('SGN3FBC50FHafrenSouth'), 1000.0)
        self.assertEqual(remix.drop_events(self.game), [], 'once')

    def test_in_the_game_until_its_menu_can_be_written_again(self):
        """Offline, without the program that writes the menu tables: a stage they name with its files gone crashes the game."""
        os.remove(self.program)
        self.assertEqual(remix.drop_events(self.game), [])
        self.assertTrue(remix.installed(self.game, 'SG418302L6000Elatia'))
        self.assertTrue(remix.built('SG418302L6000Elatia'))
        self.assertFalse(os.path.isdir(os.path.join(remix.work_dir(), 'SG7L4000Munster')), 'never in the game: gone')
        open(self.program, 'w').close()
        self.assertEqual(remix.drop_events(self.game), ['SG418302L6000Elatia'])

    def test_not_with_the_game_open_nor_in_a_rally_on_one(self):
        before = self.left()
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            self.assertEqual(remix.drop_events(self.game), [])
        self.assertEqual(remix.drop_events(None), [])
        w = {'in_progress': True, 'stages': [{'stage': 'SG418302L6000ElatiaFullForward'}]}
        with mock.patch('acr_daily.saveslot.read_save', return_value=b''), mock.patch.object(rallyweekend, 'read_weekend', return_value=w):
            self.assertEqual(remix.drop_events(self.game), [])
        self.assertEqual(self.left(), before)


class Installed(Base):
    def test_the_install_time_outlives_the_apps_settings(self):
        # (3 Dec 2026, Osiek: the app's copy of the settings, loaded as it starts and saved whole on any change, wrote
        # over the install time; DRIVE then closed the game for the stage on every press)
        app_s = settings.load()                          # the app's own copy, from before the install
        remix.mark_installed('SG418302L6000Elatia', when=1000.0)
        settings.save(app_s)                             # any setting changed in the app afterwards
        self.assertEqual(remix.installed_at('SG418302L6000Elatia'), 1000.0)
        import time
        remix.mark_installed('SG418302L6000Elatia', when=time.time() + 80000)    # (while the PC's clock was a day ahead)
        self.assertEqual(remix.installed_at('SG418302L6000Elatia'), 0.0, 'dated tomorrow: in the game before any now running')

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
    CH = {'id': 'event:12/0', 'track': 'Greece Elatia · seed 418302 · 6.7 km', 'car': 'Lancia Stratos HF',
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


if __name__ == '__main__':
    unittest.main()
