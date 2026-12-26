"""SAPPORO TEINE RALLY SCHOOL in ACR DAILY (school.py, ig_practice.py; the user, 17 Dec 2026): its install record read,
the other sets' stage lists set aside for its script and put back, its stage list given a name of its own, its script's
JSON lines, lessons read from the game's log, its relay rooms (free drive together, a lesson alone), PRACTICE's pages,
WATCH SCHOOL, the DOWNLOADS row and the relay's /who."""
import asyncio
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from types import SimpleNamespace as NS
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'live'))
from acr_daily import (downloads, eventroom, ig_home, ig_practice, ig_watch, ingameapp, ingamekit, livelink, school,  # noqa: E402
                       settings, stagelist, watch)
from test_livelink import frame, free_port, wait  # noqa: E402
import relay  # noqa: E402


def game_with(tmp, files=(), record=None, stock=('global', 'pakchunk0-Windows')):
    """A game folder: the stock containers (their sizes make the fingerprint), ~mods with `files`, the script's record."""
    paks = os.path.join(tmp, 'acr', 'Content', 'Paks')
    mods = os.path.join(paks, '~mods')
    os.makedirs(mods)
    for i, n in enumerate(stock):
        with open(os.path.join(paks, n + '.utoc'), 'wb') as f:
            f.write(b'x' * (10 + i))
    for n in files:
        with open(os.path.join(mods, n), 'wb') as f:
            f.write(b'mod')
    if record is not None:
        with open(os.path.join(mods, school.RECORD), 'w', encoding='utf-8') as f:
            json.dump(record, f)
    return tmp


def record_for(game, version=school.PACKAGE['version'], files=None, **o):
    files = files if files is not None else ['acr\\Content\\Paks\\~mods\\zz_acrxs_s_acrxsuzuschool_P.utoc']
    return dict({'version': version, 'game_fingerprint': school.fingerprint(game), 'registry': school.PLAIN,
                 'files': [{'path': p, 'sha256': 'x', 'size': 3} for p in files]}, **o)


class State(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_not_in_the_game(self):
        g = game_with(self.tmp)
        self.assertEqual(school.state(g), 'none')
        self.assertEqual(school.state(None), 'none')

    def test_ready_update_and_broken(self):
        g = game_with(self.tmp, files=['zz_acrxs_s_acrxsuzuschool_P.utoc'])
        rec = record_for(g)
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(rec, f)
        self.assertEqual(school.state(g), 'ready')
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(dict(rec, version='0.8.0'), f)
        self.assertEqual(school.state(g), 'update', 'an older school than the package the app has')
        with open(os.path.join(school._paks(g), 'global.utoc'), 'ab') as f:
            f.write(b'game update')
        self.assertEqual(school.state(g), 'broken', 'the game updated since: its fingerprint changed')

    def test_a_file_gone_is_broken_but_one_set_aside_is_not(self):
        g = game_with(self.tmp)
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(record_for(g), f)
        self.assertEqual(school.state(g), 'broken')
        open(os.path.join(school._mods(g), 'zz_acrxs_s_acrxsuzuschool_P.utoc' + school.ASIDE), 'wb').close()
        self.assertEqual(school.state(g), 'ready', '(an install cut short: put back as the app starts)')

    def test_its_track_as_the_telemetry_names_it(self):
        self.assertTrue(school.is_track('Hokkaido Japan Rally School (Free'))       # (cut at 32 letters)
        self.assertTrue(school.is_track('SAPPORO TEINE RALLY SCHOOL'))
        self.assertFalse(school.is_track('Wales Hafren South'))
        self.assertFalse(school.is_track(None))


class Aside(unittest.TestCase):
    """The script finds another set's table and merges it (correct only for that moment): every other set's index is
    out of its sight while it runs, London's whole (its name is the script's own), and all of it back after."""

    def test_set_aside_and_put_back(self):
        g = game_with(tempfile.mkdtemp(), files=[n + '.' + x for n in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P',
                                                                         stagelist.NAME) for x in school.EXTS])
        mods = school._mods(g)
        carriers = [(os.path.join(mods, 'zz_acrxs_registry_P'), ['DT_Levels']),
                    (os.path.join(mods, 'zz_acrxs_lousa_registry_P'), ['DT_Levels']),
                    (os.path.join(school._paks(g), 'pakchunk99-SandoRegistry_2_P'), ['DT_Levels'])]   # (Paks root: not seen)
        with mock.patch.object(stagelist, 'carriers', return_value=carriers):
            gone = school.set_aside(g)
        left = sorted(os.listdir(mods))
        self.assertNotIn('zz_acrxs_registry_P.pak', left, "London's whole: the script's own name")
        self.assertNotIn('zz_acrxs_registry_P.ucas', left)
        self.assertIn('zz_acrxs_lousa_registry_P.pak', left, 'the others: their index only')
        self.assertNotIn('zz_acrxs_lousa_registry_P.utoc', left)
        self.assertNotIn(stagelist.NAME + '.utoc', left, "ACR DAILY's one list too")
        self.assertEqual(len(gone), 5)
        self.assertEqual(school.put_back(g), 5)
        self.assertEqual(sorted(os.listdir(mods)), sorted(n + '.' + x for n in ('zz_acrxs_registry_P', 'zz_acrxs_lousa_registry_P',
                                                                                stagelist.NAME) for x in school.EXTS))

    def test_the_schools_own_list_from_its_last_install_is_left_to_its_script(self):
        g = game_with(tempfile.mkdtemp(), files=[school.PLAIN + '.' + x for x in school.EXTS])
        rec = record_for(g, files=['acr\\Content\\Paks\\~mods\\%s.%s' % (school.PLAIN, x) for x in school.EXTS])
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(rec, f)
        with mock.patch.object(stagelist, 'carriers', return_value=[(os.path.join(school._mods(g), school.PLAIN), ['DT_Levels'])]):
            self.assertEqual(school.set_aside(g), [])


class OwnRegistry(unittest.TestCase):
    def test_made_again_under_its_own_name_and_the_record_told(self):
        g = game_with(tempfile.mkdtemp(), files=[school.PLAIN + '.' + x for x in school.EXTS] + ['zz_acrxs_s_acrxsuzuschool_P.utoc'])
        files = ['acr\\Content\\Paks\\~mods\\%s.%s' % (school.PLAIN, x) for x in school.EXTS] + \
                ['acr\\Content\\Paks\\~mods\\zz_acrxs_s_acrxsuzuschool_P.utoc']
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(record_for(g, files=files), f)
        seen = {}

        def repack(game, parts, old, new, tools=None, run=None):
            seen.update(old=old, new=new, tools=tools)
            for p in parts.values():
                with open(p, 'wb') as f:
                    f.write(b'renamed')
            return True
        from acr_daily import community
        with mock.patch.object(community, 'repack_container', side_effect=repack), \
                mock.patch.object(stagelist, 'tools', return_value={'retoc': 'mine\\retoc.exe', 'uatool': 'x'}):
            school.own_registry(g, 'retoc.exe')
        self.assertEqual(seen['tools']['retoc'], 'mine\\retoc.exe', "the app's own retoc first: its Oodle is there")
        for x in school.EXTS:                                # (again, with no tools of the app's: the package's)
            os.replace(os.path.join(school._mods(g), '%s.%s' % (school.REGISTRY, x)),
                       os.path.join(school._mods(g), '%s.%s' % (school.PLAIN, x)))
        with open(os.path.join(school._mods(g), school.RECORD), 'w') as f:
            json.dump(record_for(g, files=files), f)
        with mock.patch.object(community, 'repack_container', side_effect=repack), \
                mock.patch.object(stagelist, 'tools', return_value=None):
            school.own_registry(g, 'retoc.exe')
        self.assertEqual((seen['old'], seen['new'], seen['tools']), (school.PLAIN, school.REGISTRY, {'retoc': 'retoc.exe'}))
        names = os.listdir(school._mods(g))
        self.assertFalse(any(n.startswith(school.PLAIN + '.') for n in names), 'no zz_acrxs_registry_P left: London\'s name')
        self.assertTrue(all('%s.%s' % (school.REGISTRY, x) in names for x in school.EXTS))
        rec = school.record(g)
        self.assertEqual(rec['registry'], school.REGISTRY)
        paths = [f['path'] for f in rec['files']]
        self.assertIn('acr\\Content\\Paks\\~mods\\%s.utoc' % school.REGISTRY, paths, 'its uninstall / verify find them')
        mine = next(f for f in rec['files'] if f['path'].endswith(school.REGISTRY + '.pak'))
        self.assertEqual((mine['size'], len(mine['sha256'])), (7, 64))
        self.assertEqual(school.state(g), 'ready')


class Script(unittest.TestCase):
    def run_lines(self, lines, code=0):
        out = '\n'.join(json.dumps(x) if isinstance(x, dict) else x for x in lines).encode() + b'\n'
        p = NS(stdout=io.BytesIO(out), wait=lambda: code)
        seen = []
        popen = mock.Mock(return_value=p)
        return school.run_script('C:\\pkg', 'install', 'D:\\Game', 'D:\\work', seen.append, popen), seen, popen

    def test_steps_and_its_result(self):
        got, seen, popen = self.run_lines([{'event': 'step', 'id': 'check'}, 'a line that is not JSON',
                                           {'event': 'step', 'id': 'stage'}, {'event': 'result', 'ok': True, 'files': 9}])
        self.assertEqual(got['files'], 9)
        self.assertEqual([x['id'] for x in seen], ['check', 'stage'])
        cmd = popen.call_args[0][0]
        self.assertEqual(cmd[cmd.index('-File') + 1], os.path.join('C:\\pkg', 'school-install.ps1'))
        self.assertEqual((cmd[cmd.index('-Action') + 1], cmd[cmd.index('-Game') + 1]), ('install', 'D:\\Game'))
        self.assertIn('-Json', cmd)
        self.assertIn('-NonInteractive', cmd)
        self.assertEqual(cmd[cmd.index('-Work') + 1], 'D:\\work')

    def test_its_failure_code(self):
        with self.assertRaises(school.SchoolError) as e:
            self.run_lines([{'event': 'result', 'ok': False, 'code': 'game_build', 'text': 'another build'}], 1)
        self.assertEqual(e.exception.kind, 'game_build')
        self.assertIn('another version', school.why(e.exception))

    def test_no_result_at_all(self):
        with self.assertRaises(school.SchoolError) as e:
            self.run_lines(['Exception: something broke'], 1)
        self.assertIn('something broke', str(e.exception))

    def test_a_build_that_failed_blames_the_internet_only_when_it_was_that(self):
        """#bug-reports, 25 Dec 2026: every failed step said "It needs the internet once, for its tools"."""
        said = lambda kind, t: school.why(school.SchoolError(kind, "the step 'host' failed. Log: D:\\x\\build.log\n" + t))   # noqa: E731
        self.assertIn('internet', said('build_host', 'Error: failed to load oo2core_9_win64.dll: error sending request for url'))
        for kind in ('build_host', 'build_stage'):
            got = said(kind, 'throw: no ACR Paks at D:\\Game')
            self.assertNotIn('internet', got)
            self.assertIn('Send diagnostics', got)

    def text(self, p):
        with open(p, encoding='utf-8') as f:
            return f.read()

    def test_why_it_failed_is_kept(self):
        d, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        p = os.path.join(d, 'logs', 'school-install.log')
        with mock.patch.object(school.settings, 'DIR', d):
            school._keep_log(work, school.SchoolError('stopped'))
            self.assertFalse(os.path.exists(p), 'the player stopped it: nothing went wrong')
            school._keep_log(work, school.SchoolError('build_stage', 'the build did not make x.pak'))
            self.assertIn('build_stage: the build did not make x.pak', self.text(p))
            os.makedirs(os.path.join(work, 'package', 'S'))
            with open(os.path.join(work, 'package', 'S', 'school-install.failed.log'), 'w') as f:
                f.write("the script's own log")
            school._keep_log(work, school.SchoolError('build_host', 'x'))
            self.assertEqual(self.text(p), "the script's own log")

    def test_install_keeps_the_reason_and_still_raises(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(school.settings, 'DIR', d), mock.patch.object(school, '_running', return_value=False), \
                mock.patch.object(school, '_build', return_value=os.path.join(d, 'b', 'school')), \
                mock.patch.object(school, 'put_back'), mock.patch.object(school, 'FREE_GB', 0), \
                mock.patch.object(school, 'found', return_value='z.zip'), \
                mock.patch.object(school, '_sha', return_value=school.PACKAGE['sha256']):
            with self.assertRaises(school.SchoolError):           # (no such zip)
                school.install('G')
            self.assertIn('z.zip', self.text(os.path.join(d, 'logs', 'school-install.log')))


class Versions(unittest.TestCase):
    def test_a_newer_school_is_up_to_date(self):
        """uzu, 18 Dec 2026: 0.2.19.14 offered an update over his 0.9.3 (it knew 0.9.1) and then looked for 0.9.1's zip."""
        self.assertGreater(school.version_key('0.9.10'), school.version_key('0.9.3'))
        self.assertEqual(school.version_key('x'), ())
        for v, want in (('0.9.1', 'update'), (school.PACKAGE['version'], 'ready'), ('0.9.9', 'ready')):
            with mock.patch.object(school, 'record', return_value={'version': v, 'files': [], 'game_fingerprint': 'f'}), \
                    mock.patch.object(school, 'fingerprint', return_value='f'):
                self.assertEqual(school.state('G'), want, v)

    def test_an_update_without_its_zip_says_which(self):
        sc = NS(busy=None, frac=None, error=None, state=lambda: 'update', can_stop=lambda: False)
        d = downloads.Downloads(NS(school=sc, root=NS(after=lambda *x: None)))
        with mock.patch.object(school, 'available', return_value=False):
            st = d.status(('school', 'uzu'))
        self.assertFalse(st.get('button'), 'nothing to press yet')
        self.assertIn(school.PACKAGE['file'], st['words'])
        with mock.patch.object(school, 'available', return_value=True):
            self.assertEqual(d.status(('school', 'uzu'))['button'], 'UPDATE')

    def test_the_menu_closed_line(self):
        ls = school.Lessons()
        ls.feed('[UZUQS] MENU open (from driving)\n[UZUQS] MENU closed\n')
        self.assertFalse(ls.menu)


class FindTheZip(unittest.TestCase):
    """A tester's friend, 17 Dec 2026: the zip in Downloads, the school not shown: a browser renames it ("... (1).zip"),
    Windows can have Downloads elsewhere, a download can stop short."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        for p in (mock.patch.object(school, 'downloads_dirs', return_value=[self.d]),
                  mock.patch.object(school, '_cache', return_value=os.path.join(self.d, 'no', 'cache.zip')),
                  mock.patch.dict(school.PACKAGE, size=100, url=None)):     # (as before it had a link)
            p.start()
            self.addCleanup(p.stop)

    def put(self, name, n):
        with open(os.path.join(self.d, name), 'wb') as f:
            f.write(b'x' * n)
        return os.path.join(self.d, name)

    def test_renamed_by_the_browser(self):
        self.assertIsNone(school.found())
        p = self.put('SapporoTeineRallySchool-0.9.1-acrdaily (1).zip', 100)
        self.assertEqual(school.found(), p)
        self.assertIsNone(school.near_miss())

    def test_an_older_versions_zip(self):
        """0.9.1's zip still in Downloads, 0.9.3 wanted: another version, not a download cut short (18 Dec 2026)."""
        with mock.patch.dict(school.PACKAGE, version='0.9.3', file='SapporoTeineRallySchool-0.9.3-acrdaily.zip'):
            self.put('SapporoTeineRallySchool-0.9.1-acrdaily.zip', 99)
            sc = school.School(NS(s={}))
            sc.state = lambda now=None: 'none'
            d = downloads.Downloads(NS(school=sc, root=NS(after=lambda *x: None)))
            words = d.status(('school', 'uzu'))['words']
        self.assertIn('not the school version 0.9.3', words)
        self.assertNotIn('did not finish', words)

    def test_cut_short_or_still_coming(self):
        p = self.put('SapporoTeineRallySchool-%s-acrdaily.zip.crdownload' % school.PACKAGE['version'], 40)
        self.assertIsNone(school.found())
        self.assertEqual(school.near_miss(), (p, 40))
        sc = school.School(NS(s={}))
        sc.state = lambda now=None: 'none'
        self.assertTrue(sc.unlocked(), 'its row shows, to say why')
        d = downloads.Downloads(NS(school=sc, root=NS(after=lambda *x: None)))
        self.assertIn('did not finish', d.status(('school', 'uzu'))['words'])



class Lessons(unittest.TestCase):
    def test_in_a_lesson_and_out(self):
        ls = school.Lessons()
        ls.feed('[UZUQS] SCHOOL T1 slalom (12 cones laid)\n')
        self.assertEqual(ls.lesson, 'T1')
        ls.feed('[UZUQS] SCHOOL T1 ended (finished)\n')
        self.assertIsNone(ls.lesson)
        ls.feed('[UZUQS] SCHOOL T3 running\n[UZUQS] LEAVING the stage\n')
        self.assertIsNone(ls.lesson)

    def test_read_on_from_the_log(self):
        path = os.path.join(tempfile.mkdtemp(), 'UE4SS.log')
        with open(path, 'w') as f:
            f.write('old line\n')
        ls = school.Lessons(path)
        self.assertIsNone(ls.look(now=10))
        with open(path, 'a') as f:
            f.write('[UZUQS] SCHOOL T2 figure8 (8 cones laid)\n[UZUQS] SCHOOL T2 half')
        self.assertIsNone(ls.look(now=10.1), 'looked at every LOOK_S at most')
        self.assertEqual(ls.look(now=12), 'T2')
        self.assertEqual(ls.at, os.path.getsize(path) - len('[UZUQS] SCHOOL T2 half'), 'a half line waits')


    def test_its_weather_and_time(self):
        """SCHOOL DAILY counts in the day's weather and time only: the school's log says what was set."""
        ls = school.Lessons()
        self.assertEqual((ls.weather, ls.clock), (None, None))
        ls.feed('[2026-12-18 10:00:00.1] [Lua] [UZUQS] MENU time 10:00\n[2026-12-18 10:00:00.2] [Lua] [UZUQS] TIME 10:00\n'
                '[2026-12-18 10:00:01.0] [Lua] [UZUQS] WEATHER fog\n[x] [Lua] [UZUQS] WEATHER rain ERR no actor\n')
        self.assertEqual((ls.weather, ls.clock), ('fog', 600))
        ls.feed('[UZUQS] LEAVING the stage (exit)\n')
        self.assertEqual((ls.weather, ls.clock), (None, None))

    def test_conditions_with_nothing_picked(self):
        """The user, 20 Dec 2026: "the current daily entries dont show conditions (only -), any reasons? Bug?": the
        school logs WEATHER / TIME only for a pick on its WEATHER & TIME page. Its own start weather is its config's
        (weather=0: clear), the time of day ACR Daily's mod logs on its level (DAYTIME, as the clock's minute changes)."""
        d = tempfile.mkdtemp()
        cfg = os.path.join(d, 'Mods', 'SapporoTeineRallySchool')
        os.makedirs(cfg)
        with open(os.path.join(cfg, 'config.txt'), 'w') as f:
            f.write('track=AcrXsUzuSchoolFullForward\nfree_drive=1\nweather=0\nwet=0.15\n')
        log = os.path.join(d, 'UE4SS.log')
        with open(log, 'w') as f:
            f.write('[2026-12-20 10:00:00.1] [Lua] [ACRDailyGhosts] DAYTIME 12:00\n'
                    '[2026-12-20 10:01:00.1] [Lua] [ACRDailyGhosts] DAYTIME 12:01\n')
        a = NS(last_frame=NS(track='Hokkaido Japan Rally School'), s={})
        a._school_lessons = school.Lessons(log)
        self.assertEqual(school.conditions(a), ('clear', 721), 'its start weather, the clock now')
        with open(log, 'a') as f:
            f.write('[x] [Lua] [UZUQS] WEATHER rain\n[x] [Lua] [UZUQS] TIME 17:30\n')
        a._school_lessons._looked = -1e9
        self.assertEqual(school.conditions(a), ('rain', 1050), 'a pick wins')
        self.assertIsNone(school.start_weather(os.path.join(d, 'nothing.txt')))
        with open(os.path.join(cfg, 'config.txt'), 'w') as f:
            f.write('weather=4\n')
        self.assertIsNone(school.start_weather(os.path.join(cfg, 'config.txt')), 'one of the game\'s not known: none')

    def test_the_schools_menu_up_and_down(self):
        """Its menu over the stage (the user, 17 Dec 2026: "When in the menu of the school, hide all our menus"): its
        log's MENU lines, and back to driving."""
        ls = school.Lessons()
        self.assertFalse(ls.menu)
        ls.feed('[UZUQS] MENU open (from driving)\n')
        self.assertTrue(ls.menu)
        ls.feed('[UZUQS] MENU trees far off: 12 restored\n')
        self.assertFalse(ls.menu)
        for out in ('[UZUQS] MENU RESUME DRIVE\n', '[UZUQS] MENU DRIVE FROM HERE\n', '[UZUQS] LEAVING the stage\n'):
            ls.feed('[UZUQS] MENU open (from driving)\n' + out)
            self.assertFalse(ls.menu, out)

    def test_backed_up_and_counted_again(self):
        """0.9.6 (uzu, 24 Dec 2026): behind the start before crossing it, the count again, no "ended" between."""
        ls = school.Lessons()
        ls.feed('[UZUQS] SCHOOL T1 count (20 cones laid)\n[UZUQS] SCHOOL T1 released, the count runs; the clock waits for the start line\n'
                '[UZUQS] SCHOOL T1 backed 0.62 m behind the start: the count again\n')
        self.assertEqual(ls.lesson, 'T1', 'still in it')
        ls.feed('[UZUQS] SCHOOL T1 count (20 cones laid)\n')
        self.assertEqual(ls.lesson, 'T1')
        ls.feed('[UZUQS] SCHOOL T1 ended (left)\n')
        self.assertIsNone(ls.lesson)

    def test_its_briefing_replay(self):
        """uzu, 19 Dec 2026: picking a lesson plays a replay before its count; our props go for it too."""
        ls = school.Lessons()
        self.assertFalse(ls.replay)
        ls.feed('[UZUQS] REPLAY plays T1: 10.0 s, 2 cameras (laid along the line)\n')
        self.assertTrue(ls.replay)
        ls.feed('[UZUQS] REPLAY over: the grass of 44 components back to its distance\n'
                '[UZUQS] SCHOOL T1 count (20 cones laid)\n')
        self.assertFalse(ls.replay)
        self.assertEqual(ls.lesson, 'T1')
        ls.feed('[UZUQS] REPLAY plays T2: 8.0 s\n[UZUQS] LEAVING the stage\n')
        self.assertFalse(ls.replay, 'the stage left mid-replay')


def app_on(track, steam='76561198000000001', lesson=None):
    a = NS(last_frame=NS(track=track), s={'steamId': steam, 'school': {}})
    a._school_lessons = NS(look=lambda: lesson)
    return a


class Rooms(unittest.TestCase):
    def test_free_drive_together_a_lesson_alone(self):
        self.assertEqual(school.room(app_on('Hokkaido Japan Rally School')), school.ROAM)
        self.assertEqual(school.room(app_on('Hokkaido Japan Rally School', lesson='T1')), 'school:76561198000000001')
        self.assertTrue(school.roaming(app_on('Hokkaido Japan Rally School')))
        a = app_on('Hokkaido Japan Rally School')
        a.s['school']['cars'] = False
        self.assertFalse(school.roaming(a), "the others' cars switched off")
        self.assertFalse(school.roaming(app_on('Wales Hafren South')))

    def test_eventroom_says_the_schools(self):
        a = app_on('Hokkaido Japan Rally School')
        a.set_up_here = lambda: False                 # (the school's mod set it up, not ACR DAILY: 'free' before)
        self.assertEqual(eventroom.of(a), school.ROAM)
        self.assertEqual(eventroom.tag('school', 'roam'), school.ROAM, 'a tag the relay keeps as it is')

    def test_no_start_line_said_in_a_school_room(self):
        link = livelink.LiveLink.__new__(livelink.LiveLink)
        sent = []
        link.__dict__.update(_at_track=None, _at=None, _track=None, _run=None, _last_clock=0, _joined=None, state='live',
                             room=school.ROAM, spectating=False, car='Peugeot 208 Rally4', _wait_id=None, _pre=None,
                             _was_on_stage=False, _batch=[], root=None, _stand_sent=0.0)
        link._put = sent.append
        link._tee = lambda m: None
        link.feed(frame(0, -480.0, 12.0, track='Hokkaido Japan Rally School', car='Peugeot 208 Rally4'))
        joined = next(m for m in sent if m.get('t') == 'track')
        self.assertIsNone(joined['at'])
        self.assertEqual(joined['room'], school.ROAM)

    def test_who_url(self):
        self.assertEqual(school.who_url('wss://relay.example:10000/live'), 'https://relay.example:10000/who?room=school:roam')
        self.assertEqual(school.who_url('ws://127.0.0.1:8765/live'), 'http://127.0.0.1:8765/who?room=school:roam')


class Ig:
    def __init__(self, state='none', busy=None, up=True, on_stage=False, zip_here=False):
        self.m, self.said, self.notes, self.clicked, self.dl, self.started = {}, None, [], [], [], 0
        self.sc = NS(state=lambda: state, busy=busy, frac=0.4, error=None, who=[{'name': 'Ann', 'car': 'Polo'}],
                     ready=lambda: state in ('ready', 'update'), refresh_who=lambda: None,
                     unlocked=lambda: bool(busy or state != 'none' or zip_here))
        self.app = NS(s={'school': {}}, licences=None, school=self.sc, watch=watch.Watch(NS(s={})), save_settings=lambda: None)
        self._up, self._stage = up, on_stage

    def mem(self, k):
        return self.m.setdefault(k, {})

    def say(self, title, lines):
        self.said = (title, lines)

    def ask(self, *a, **k):
        self.said = a

    def note(self, w):
        self.notes.append(w)

    def click(self, id_):
        self.clicked.append(id_)

    def downloads(self, tab):
        self.dl.append(tab)

    def game_up(self):
        return self._up

    def _on_a_stage(self):
        return self._stage

    def school_start(self):
        self.started += 1


class BackToItsPage(unittest.TestCase):
    def test_leaving_the_school_opens_its_page(self):
        """The user, 17 Dec 2026: "When leaving the school after coming from acr daily, it should go back to the school
        page in acr daily"; not when it was started some other way."""
        from acr_daily import ingameapp
        where = {'stage': True, 'menus': False}
        m = {}
        clicked = []
        ig = NS(_school_from_app=True, _was_in_school=False, ask_open=False, app=NS(last_frame=NS(track='Hokkaido Japan Rally School')),
                _on_a_stage=lambda: where['stage'], _in_menus=lambda: where['menus'], click=clicked.append,
                mem=lambda k: m.setdefault(k, {}))
        back = ingameapp.InGameApp._school_back
        back(ig)
        self.assertFalse(ig.ask_open, 'in the school: nothing yet')
        where.update(stage=False, menus=True)
        back(ig)
        self.assertEqual((clicked, ig.ask_open), (['tab:practice'], True))
        ig.ask_open, clicked[:] = False, []
        where.update(stage=True, menus=False)
        back(ig)
        where.update(stage=False, menus=True)
        back(ig)
        self.assertEqual((clicked, ig.ask_open), ([], False), 'once: the next time the school is started from here')


class Practice(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(ig_practice, 'picture', return_value=None)
        p2.start()
        self.addCleanup(p2.stop)

    def test_the_tab_opens_the_schools_page(self):
        """The user, 22 Dec 2026: "Practice tab should just switch to school and go to school page directly" (17 Dec: "create
        a page for school, which allows to drive, watch"): no tiles before it; DRIVE and WATCH on it; its tabs."""
        self.assertEqual(dict(ingameapp.TABS)['practice'], 'SCHOOL')
        ig = Ig('ready')
        ig_practice.opened(ig)
        words = str(ig_practice.page(ig))
        for must in ('practice.start', 'practice.tv', 'practice.stab:today', 'practice.stab:map', 'practice.stab:how'):
            self.assertIn(must, words)
        ig_practice.click(ig, 'stab', 'how')
        self.assertEqual(ig.mem('practice')['stab'], 'how')
        ig_practice.click(ig, 'start', None)
        self.assertEqual(ig.started, 1, 'DRIVE')
        self.assertNotIn('practice.tv', str(ig_practice.page(Ig('none', zip_here=True))), 'not in the game: how to get it')

    def test_coming_soon_without_its_zip(self):
        """The user, 17 Dec 2026: "just write COMING SOON. But if someone actually has the zip from google drive they
        can click it"."""
        ig = Ig('none')
        node = ig_practice.page(ig)
        self.assertEqual(ingamekit.check(node), [])
        words = str(node)
        self.assertIn('COMING SOON', words)
        for no in ('Uzu Rally Lab', 'practice.start', 'practice.get'):
            self.assertNotIn(no, words)
        for action in ('start', 'tv', 'get'):
            ig.said = None
            ig_practice.click(ig, action, None)
            self.assertEqual((ig.started, ig.dl, ig.said[1]), (0, [], ['Coming soon.']))
        self.assertIn('practice.get', str(ig_practice.page(Ig('none', zip_here=True))), 'the zip on this PC: GET IT IN THE APP')

    def test_the_school_page_in_each_state(self):
        for state, busy, button in (('none', None, 'practice.get'), ('broken', None, 'practice.get'),
                                    ('ready', None, 'practice.start'), ('update', None, 'practice.tv'),
                                    ('none', 'Making the stage on your PC…', None)):
            ig = Ig(state, busy, zip_here=True)
            with mock.patch.object(school, 'available', return_value=True):
                node = ig_practice.page(ig)
            self.assertEqual(ingamekit.check(node), [], state)
            if button:
                self.assertIn(button, str(node), state)
            else:
                self.assertIn('Making the stage', str(node))
            self.assertIn('1 player driving now', str(node), 'how many drive freely there now')
            self.assertNotIn('Ann', str(node), 'a number, no names (the user, 18 Dec 2026)')
            self.assertIn('By Uzu Rally Lab', str(node), 'its maker, as they are to be named')

    def test_start_and_watch(self):
        ig = Ig('ready')
        ig_practice.click(ig, 'start', None)
        self.assertEqual(ig.started, 1)
        ig_practice.click(ig, 'tv', None)
        self.assertEqual(ig.started, 2)
        w = ig.app.watch
        self.assertTrue(w.on)
        self.assertEqual((w.kind, watch.CAMS[w.cam], w.room()), ('school', 'free', school.ROAM))
        ig = Ig('ready', on_stage=True)
        ig_practice.click(ig, 'start', None)
        self.assertEqual(ig.started, 0, 'on a stage: back to the main menu first')
        ig = Ig('none', zip_here=True)
        ig_practice.click(ig, 'start', None)
        self.assertEqual(ig.started, 0)
        ig_practice.click(ig, 'get', None)
        self.assertEqual(ig.dl, ['tracks'], "the app's DOWNLOADS: downloading only in the app")

    def test_others_cars_switch(self):
        ig = Ig('ready')
        ig_practice.click(ig, 'cars', None)
        self.assertFalse(ig.app.s['school']['cars'])

    def test_home_its_bottom_row(self):
        """The user, 22 Dec 2026: CAREER's tile on the bottom row, always; the SCHOOL's (a learner car's L plates)."""
        self.assertEqual(ig_home.SMALL, ('career', 'comp', 'watch', 'practice'))
        ig = Ig()
        ig.app._home_spec = lambda k: {}
        s = ig_home.spec(ig, 'practice')
        self.assertEqual((s['title'], s['photo']), ('SCHOOL', 'practice-l'))
        ig.mem('career')['sub'] = 'garage'
        ig_home.click(ig, 'go', 'career')
        self.assertEqual((ig.clicked, ig.mem('career')['sub']), (['tab:career'], 'menu'), 'its two tiles')
        ig.clicked = []
        from acr_daily import photos
        self.assertTrue(photos.has('practice-l'), 'its photo and its licence in photos.json')
        ig_home.click(ig, 'go', 'practice')
        self.assertEqual(ig.clicked, ['tab:practice'])


class WatchSchool(unittest.TestCase):
    def test_everyone_there_any_car(self):
        d = NS(id=7, name='Ann', car='VW Polo', sid='1', standing=False, pre=False, run=5,
               pose=lambda now: (0.0, 0.0, 0.0, 0.0, 0.0, 0.0), clock_now=lambda now: 1000, born=0.0)
        live = NS(others=lambda: [d], set_want=lambda s: None)
        w = watch.Watch(NS(s={}, ghostcars=NS(live=live)))
        w.start('school', None)
        w.cam = watch.CAMS.index('free')
        self.assertEqual([x.name for x in w.drivers()], ['Ann'])
        self.assertEqual(w.held(), {})
        ig = NS(app=NS(watch=w, s={}))
        node = ig_watch.overlay(ig)
        self.assertEqual(ingamekit.check(node), [])
        self.assertIn('SCHOOL', str(node))


class DownloadsRow(unittest.TestCase):
    def test_its_row(self):
        sc = NS(busy=None, frac=None, error=None, state=lambda: 'none', can_stop=lambda: False,
                install=mock.Mock(), uninstall=mock.Mock(), stop=mock.Mock())
        a = NS(school=sc, root=NS(after=lambda *x: None))
        d = downloads.Downloads(a)
        key = ('school', 'uzu')
        with mock.patch.object(school, 'available', return_value=True):
            self.assertEqual(d.status(key)['button'], 'INSTALL')
            d.press(key)
        sc.install.assert_called_once()
        sc.busy, sc.frac = 'Making the stage on your PC…', 0.35
        self.assertEqual((d.status(key)['state'], d.status(key)['frac']), ('busy', 0.35))
        sc.busy, sc.state = None, (lambda: 'ready')
        self.assertEqual((d.status(key)['state'], d.status(key)['remove']), ('ready', True))
        self.assertEqual(d.name(key), school.NAME)
        with mock.patch.object(school, 'available', return_value=False), \
                mock.patch.object(school, 'downloads_dirs', return_value=[]):     # (not this PC's own Downloads)
            sc.state = lambda: 'none'
            st = d.status(key)
            self.assertEqual(st['state'], 'no', 'its zip not here: nothing to press')
            self.assertIn('Downloads folder', st['words'], 'where to put it (its link is private, 17 Dec 2026)')
            self.assertIn(school.PACKAGE['file'], st['words'])


class Who(unittest.TestCase):
    """The relay's GET /who?room=school:roam: the names and cars of those driving freely in the school (and only that
    room: a crew's or an event's are the relay's own)."""

    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.loop = asyncio.new_event_loop()
        started = threading.Event()

        def run():
            asyncio.set_event_loop(cls.loop)

            async def go():
                cls.server = await asyncio.start_server(relay.Relay(None).handle, '127.0.0.1', cls.port)
                started.set()
            cls.loop.run_until_complete(go())
            cls.loop.run_forever()
        threading.Thread(target=run, daemon=True).start()
        started.wait(5)
        cls.url = 'ws://127.0.0.1:%d/live' % cls.port

    @classmethod
    def tearDownClass(cls):
        async def stop():
            cls.server.close()
            await cls.server.wait_closed()
            for t in [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]:
                t.cancel()
        asyncio.run_coroutine_threadsafe(stop(), cls.loop).result(5)
        cls.loop.call_soon_threadsafe(cls.loop.stop)

    def get(self, room):
        try:
            r = urllib.request.urlopen('http://127.0.0.1:%d/who?room=%s' % (self.port, room), timeout=5)
            return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_who_is_in_the_school(self):
        a = livelink.LiveLink(self.url, 'Alice')
        b = livelink.LiveLink(self.url, 'Bob')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            a.room, b.room = school.ROAM, 'free'
            for _ in range(5):
                a.feed(frame(0, -480.0, 0.0, track='Hokkaido Japan Rally School', car='Peugeot 208 Rally4'))
                b.feed(frame(0, 0.0, 0.0, track='Hokkaido Japan Rally School'))
                time.sleep(0.05)
            self.assertTrue(wait(lambda: [x['name'] for x in self.get(school.ROAM)[1]['drivers']] == ['Alice']))
            self.assertEqual(self.get(school.ROAM)[1]['drivers'][0]['car'], 'Peugeot 208 Rally4')
            self.assertEqual(self.get('free')[0], 404, 'only the rooms anyone may ask about')
            self.assertEqual(self.get('cp:12')[0], 404)
        finally:
            a.close()
            b.close()

    def test_messages_go_between_the_drivers_in_the_school(self):
        """The school's room passes its drivers' 'x' messages on (relay X_ROOMS: CAT AND MOUSE, the chat, the voice)."""
        a = livelink.LiveLink(self.url, 'Ann')
        b = livelink.LiveLink(self.url, 'Ben')
        heard = []
        b.on_crew = lambda sid, body: heard.append(body)
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            a.room = b.room = school.ROAM

            def sent():
                a.feed(frame(0, 0.0, 0.0, track='Hokkaido Japan Rally School'))
                b.feed(frame(0, 50.0, 0.0, track='Hokkaido Japan Rally School'))
                a.send_crew('Sj{"k":"chat","b":"hello"}')
                return heard
            self.assertTrue(wait(sent, timeout=10.0))
            self.assertIn('Sj{"k":"chat","b":"hello"}', heard)
        finally:
            a.close()
            b.close()

    def test_the_school_drivers_meet_wherever_they_came_in(self):
        a = livelink.LiveLink(self.url, 'Ann')
        b = livelink.LiveLink(self.url, 'Ben')
        try:
            self.assertTrue(wait(lambda: a.state == b.state == 'live'))
            a.room = b.room = school.ROAM
            def met():                                  # (the entrance and the snow plaza: 2.2 km apart)
                a.feed(frame(0, 0.0, 0.0, track='Hokkaido Japan Rally School'))
                b.feed(frame(0, 2200.0, 0.0, track='Hokkaido Japan Rally School'))
                return [x.name for x in a.others()] == ['Ben'] and [x.name for x in b.others()] == ['Ann']
            self.assertTrue(wait(met, timeout=10.0))
        finally:
            a.close()
            b.close()


class BesideTheOthers(unittest.TestCase):
    """The school beside ACR DAILY London, whose files start alike (zz_acrxs_), and a watcher never a driver there."""

    def test_london_leaves_the_school_alone(self):
        from acr_daily import community, stageswitch
        g = tempfile.mkdtemp()
        mods = os.path.join(g, 'acr', 'Content', 'Paks', '~mods')
        os.makedirs(mods)
        ours = ['%s.%s' % (n, x) for n in ('zz_acrxs_s_acrxsuzuschool_P', school.REGISTRY, 'pakchunk77-UZU_P') for x in school.EXTS]
        london = ['%s.%s' % (n, x) for n in ('zz_acrxs_registry_P', 'zz_acrxs_s_acrxslondon_P') for x in school.EXTS]
        for n in ours + london:
            open(os.path.join(mods, n), 'wb').close()
        with open(os.path.join(mods, school.RECORD), 'w', encoding='utf-8') as f:
            json.dump({'files': [{'path': 'acr\\Content\\Paks\\~mods\\' + n} for n in ours]}, f)
        clash = community.clashes(g, {'id': 'london', 'files': [{'name': n} for n in london]})
        self.assertEqual(sorted(clash), sorted(london), 'only its own older files are in its way')
        stageswitch.park(g, 'acrdaily')
        self.assertTrue(set(ours) <= set(os.listdir(mods)), 'London hidden, the school stays')
        self.assertEqual({stageswitch._group_of(n) for n in ours}, {'uzuschool'})

    def _beside_london(self):
        g = tempfile.mkdtemp()
        mods = os.path.join(g, 'acr', 'Content', 'Paks', '~mods')
        os.makedirs(mods)
        for n in ('zz_acrxs_registry_P', 'zz_acrxs_s_acrxslondon_P'):
            for x in school.EXTS:
                open(os.path.join(mods, '%s.%s' % (n, x)), 'wb').close()
        return g

    def test_the_tools_for_one_list_are_fetched_before_it_goes_in_beside_london(self):
        """Uzu Rally Lab, 18 Dec 2026: a clean game with London, no Sando's tools on the PC: no list for both, the two
        stage lists side by side, the school's rows lost, the game crashed on its way to the school."""
        from acr_daily import community
        g = self._beside_london()
        self.assertEqual(school.others_on(g), ['acrdaily'])
        with mock.patch.object(stagelist, 'tools', return_value=None), \
                mock.patch.object(stagelist, 'supported', return_value=True), \
                mock.patch.object(community, 'registry_tools') as got:
            self.assertTrue(school.list_tools(g, 'https://x/tools.zip'))
            got.assert_called_once()
            self.assertEqual(got.call_args.args[1], {'tools': 'https://x/tools.zip'})
            got.side_effect = community.CommunityError('tools', '404')
            self.assertFalse(school.list_tools(g, 'https://x/tools.zip'), 'not got: the app shows the school alone')
            self.assertFalse(school.list_tools(g, None))
        with mock.patch.object(stagelist, 'tools', return_value={'retoc': 'r'}), \
                mock.patch.object(community, 'registry_tools') as got:
            self.assertTrue(school.list_tools(g, 'https://x/tools.zip'))
            got.assert_not_called()

    def test_its_row_in_the_stage_table_the_game_loads(self):
        """A player on 0.2.21 (18 Dec 2026): PRACTICE > SCHOOL, DRIVE, START, and the game crashed on its way there
        (EXCEPTION_ACCESS_VIOLATION reading 0x0): the school's row was not in the stage table the game loads."""
        g = tempfile.mkdtemp()
        paks = os.path.join(g, 'acr', 'Content', 'Paks')
        mods = os.path.join(paks, '~mods')
        os.makedirs(mods)
        open(os.path.join(paks, 'pakchunk0-Windows.utoc'), 'wb').close()
        chunk = stagelist._CHUNKS[school.VARIANTS]

        def put(name, rows):
            with open(os.path.join(mods, name + '.utoc'), 'wb') as f:
                f.write(b'head' + chunk + b'tail')
            with open(os.path.join(mods, name + '.ucas'), 'wb') as f:
                f.write(b'\x00'.join(r.encode() for r in rows))
        put('zz_acrxs_registry_P', ['AcrXsLn02r0FullForward'])
        put(school.REGISTRY, [school.TRACK])
        self.assertIn(school.table_without_row(g), ('zz_acrxs_registry_P',), 'two lists side by side: London\'s may win')
        put(stagelist.NAME, ['AcrXsLn02r0FullForward', school.TRACK])
        self.assertIsNone(school.table_without_row(g), 'our one list for both, above them')
        put('pakchunk99-Tables_Stagegen_9999_P', ['AcrXsLn02r0FullForward'])
        self.assertEqual(school.table_without_row(g), 'pakchunk99-Tables_Stagegen_9999_P',
                         "ACR Remixer's tables, above every list, made before the school")
        self.assertIsNone(school.table_without_row(None))

    def test_remixer_tables_older_than_the_school_are_made_again(self):
        """The player's ~mods (18 Dec 2026, 0.2.21): remixed stages, ACR Remixer's menu tables, the school; no London,
        no list of ours. The Remixer's tables, written before the school, won: no row, and the game crashed."""
        from acr_daily import remix
        g = tempfile.mkdtemp()
        paks = os.path.join(g, 'acr', 'Content', 'Paks')
        mods = os.path.join(paks, '~mods')
        os.makedirs(mods)
        open(os.path.join(paks, 'pakchunk0-Windows.utoc'), 'wb').close()
        chunk = stagelist._CHUNKS[school.VARIANTS]
        for name, rows, at in ((remix.REMIXER_TABLES, ['SGN010D7419BolleneFullForward'], 1000), (school.REGISTRY, [school.TRACK], 5000)):
            for x, data in (('utoc', b'h' + chunk), ('ucas', b'\x00'.join(r.encode() for r in rows))):
                p = os.path.join(mods, '%s.%s' % (name, x))
                with open(p, 'wb') as f:
                    f.write(data)
                os.utime(p, (at, at))
        for x in ('utoc', 'stagegen.json'):              # (the licence stage they name: there)
            open(os.path.join(mods, 'pakchunk99-SGN010D7419Bollene_Stagegen_1_P.' + x), 'wb').close()
        self.assertEqual(school.table_without_row(g), remix.REMIXER_TABLES)
        self.assertTrue(remix.tables_behind(g), 'made again at the next look, the game closed')
        os.utime(os.path.join(mods, remix.REMIXER_TABLES + '.utoc'), (9000, 9000))
        self.assertFalse(remix.tables_behind(g))

    def test_practice_refuses_to_start_it_without_its_row(self):
        said = []
        app = NS(s={}, root=None)
        ig = NS(app=app, game_up=lambda: True, _on_a_stage=lambda: False, say=lambda t, lines: said.append(lines))
        sc = NS(game=lambda: 'D:\\Game')
        with mock.patch.object(ig_practice, '_school', return_value=sc), \
                mock.patch.object(school, 'table_without_row', return_value='zz_acrxs_registry_P'):
            self.assertFalse(ig_practice._can_start(ig))
        self.assertIn('crash', said[0][0])
        self.assertTrue(app._school_relist, 'the lists made again once the game is closed')
        with mock.patch.object(ig_practice, '_school', return_value=sc), \
                mock.patch.object(school, 'table_without_row', return_value=None):
            self.assertTrue(ig_practice._can_start(ig))

    def test_a_missing_row_is_found_again_after_a_restart(self):
        """Christian Grave, 19 Dec 2026: "I've ... restarted my PC several times, but every time I select Drive" the
        school said its row was missing. The refusal's flag lived only in memory: the next start found nothing to do."""
        from acr_daily import communityui, remix
        p = communityui.CommunityUI.__new__(communityui.CommunityUI)
        p.root, p._community_game = None, 'D:\\Game'
        p._tool_dir = lambda: None
        p._export_ahead = lambda: None
        p._lists_fetch_tools = lambda game, force=False: False
        made = []
        with mock.patch.object(communityui.community, 'game_running', return_value=False), \
                mock.patch.object(communityui.community, 'drop_orphan_registries'), \
                mock.patch.object(remix, 'tables_due', return_value=False), \
                mock.patch.object(remix, 'tables_behind', return_value=False), \
                mock.patch.object(remix, 'refresh_tables', side_effect=lambda g, force=False: made.append(force)), \
                mock.patch.object(communityui.stagelist, 'supported', return_value=True), \
                mock.patch.object(communityui.stagelist, 'tools', return_value=None), \
                mock.patch.object(communityui.stagelist, 'present', return_value=False), \
                mock.patch.object(communityui.threading, 'Thread', side_effect=lambda target, **k: NS(start=target)), \
                mock.patch.object(school, 'state', return_value='ready'):
            with mock.patch.object(school, 'table_without_row', return_value=remix.REMIXER_TABLES):
                p._lists_update()
                self.assertEqual(made, [True], "ACR Remixer's tables made again, forced, at the app's start")
                p._lists_update()
                self.assertEqual(made, [True], 'looked at once a run')
            p._school_row_looked = False
            with mock.patch.object(school, 'table_without_row', return_value=None):
                p._lists_update()
            self.assertEqual(made, [True], 'the row there: nothing to do')

    def test_installed_it_is_shown_with_the_others_or_alone(self):
        shown, lists = mock.Mock(), mock.Mock()
        app = NS(s={}, root=None, _show_installed=shown, _lists_update=lists, _tools_url=lambda: 'https://x/t.zip')
        sc = school.School(app)
        seen = {}

        def fake(game, tell, stop, tools_url=None):
            seen['url'] = tools_url
        with mock.patch.object(school, 'install', side_effect=fake), \
                mock.patch.object(school, 'state', return_value='ready'), \
                mock.patch.object(school.threading, 'Thread', side_effect=lambda target, **k: NS(start=target)), \
                mock.patch('acr_daily.app.ui', side_effect=lambda _root, fn: fn()):
            sc.install()
            self.assertEqual(seen['url'], 'https://x/t.zip')
            shown.assert_called_once_with('uzuschool')
            lists.assert_not_called()
            with mock.patch.object(school, 'uninstall'):
                sc.uninstall()
            lists.assert_called_once_with(force=True)

    def test_a_watcher_sends_no_car(self):
        import queue
        from types import SimpleNamespace as NS
        from acr_daily import livelink

        def sent(spectating):
            ln = livelink.LiveLink.__new__(livelink.LiveLink)
            ln.__dict__.update(name='W', car='X', watch=True, state='live', drivers={}, _ticket=None, _out=queue.Queue(), _batch=[],
                               _last_sample=-1, _last_send=0.0, _track=None, _run=None, _was_on_stage=False, _last_clock=-1,
                               _clock_wall=0.0, _roll=None, _wait_id=None, spectating=spectating, _joined=None, room=school.ROAM,
                               _at=None, _at_track=None, root=None)
            at = [1000.0]
            with mock.patch.object(livelink, 'time', NS(monotonic=lambda: at[0], time=lambda: 1.0)):
                for i in range(100):
                    at[0] += 0.02
                    ln.feed(NS(track='Hokkaido Japan Rally School (Fre', clock_ms=1000 + i * 20, x=0.0, y=0.0, z=0.0, heading=0.0,
                               pitch=0.0, roll=0.0, car='X', speed=0))
            return [m['t'] for m in map(json.loads, list(ln._out.queue))]
        self.assertEqual(sent(True), ['track'], 'in the room, no car')
        self.assertIn('s', sent(False), 'a driver: their car as ever')


if __name__ == '__main__':
    unittest.main()
