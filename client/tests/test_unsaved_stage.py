"""A finished league stage the game hasn't saved (issue #219), a tool the processor can't run (#218), a park left (#216)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from acr_daily import app as app_mod, cpu, ingameapp, leagueui, saveslot, school, settings, waiting  # noqa: E402
from test_mod_ghostload import LUA, SCRIPTS  # noqa: E402

EV = {'id': 7, 'name': 'Rally', 'stages': [{'stageId': 'A', 'track': 'Wales A'}, {'stageId': 'B', 'track': 'Wales B'}]}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(settings, 'DIR', d.name), mock.patch.object(waiting, 'note')):
            self.note = p.start()
            self.addCleanup(p.stop)
        self.a = a = app_mod.App.__new__(app_mod.App)
        a.ingame_app = mock.Mock()
        a._league_say, a._game_watch_on, a.back_in_menus = mock.Mock(), lambda: None, lambda w: False
        a._live_penalty, a._still_there, a._left_stage = lambda: None, lambda w: False, lambda *x: False

    def wait(self, ago, **more):
        r = {'startedAt': time.time() - 200 - ago, 'clockMs': 200000}
        return dict({'id': 'league:7:1:x', 'result': r, 'no': 1, 'until': time.time() + 9e9, 'closed': 0, 'other': None}, **more)

    def step(self, w, running=True, n=1):
        with mock.patch.object(saveslot, 'game_running', return_value=running), \
                mock.patch.object(saveslot, 'read_save_now', return_value=None), \
                mock.patch.object(leagueui.rallyweekend, 'describe', return_value=''):
            out = None
            for _i in range(n):
                out = self.a._league_wait_step(None, w, EV, 'B', 'Car', None)
        return out


class Said(Base):
    def test_a_minute_after_the_finish_and_not_all_the_time(self):
        w = self.wait(20)
        self.step(w, n=5)
        self.a.ingame_app.flash.assert_not_called()
        w['result']['startedAt'] -= 60
        self.step(w, n=50)
        self.a.ingame_app.flash.assert_called_once()
        self.assertIn('SS2', self.a.ingame_app.flash.call_args[0][0])
        self.assertTrue(self.a.ingame_app.flash.call_args[1]['low'])
        w['result']['startedAt'] -= 3600                            # (the app away for an hour: one word, not three)
        self.step(w, n=50)
        self.assertEqual(self.a.ingame_app.flash.call_count, 2)

    def test_not_when_the_finish_line_time_can_stand_in(self):
        self.step(self.wait(900, live={'penaltyMs': 0, 'dq': False, 'at': 1}, ingameChanged=[]), n=3)
        self.a.ingame_app.flash.assert_not_called()


class AfterARestart(Base):
    def test_the_time_at_the_line_is_kept_on_disk(self):
        """The app gone and back between the finish and the game closed: the finish-line time still counts."""
        w = self.wait(500, live={'penaltyMs': 5000, 'dq': False, 'at': 1}, ingameChanged=[], track='Wales B')
        waiting.add(dict({x: y for x, y in w.items() if x not in ('closed', 'other')}, kind='league', eventId=7))
        waiting.update(w['id'], live={'penaltyMs': 15000, 'dq': False, 'at': 1})
        waiting.update('another', live=None)
        back = dict(waiting.load('league')[0], closed=0, other=None)
        out = self.step(back, running=False, n=3)
        self.assertEqual((out[0], out[1]['time'], out[1]['penalty']), ('stage', 200.0, 15.0))

    def test_the_finish_writes_it_there(self):
        with open(os.path.join(HERE, '..', 'acr_daily', 'leagueui.py'), encoding='utf-8') as f:
            src = f.read()
        at = src.index("waiting.add({'id': w['id'], 'kind': 'league'")
        self.assertIn("('live', 'track', 'ingameChanged', 'asSetUp')", src[at:at + 900])
        self.assertLess(src.index("w['live'] = {'penaltyMs'"), at)

    def test_nothing_known_of_the_line_is_a_dnf_as_before(self):
        self.assertEqual(self.step(self.wait(500), running=False, n=3)[0], 'dnf')


class Processor(unittest.TestCase):
    def test_said_for_what_it_is(self):
        for words in ('acr-ref failed: exit 3221225501', 'exit code -1073741795', 'Unhandled exception 0xC000001D'):
            self.assertTrue(cpu.cant_run(words), words)
            self.assertEqual(school.why(school.SchoolError('build_stage', words + ' in OodleDotNet')), cpu.CANT_RUN)
        for words in ('exit 1', 'exit 3221225477', '', None, 'oodle: no connection', '132212255012'):
            self.assertFalse(cpu.cant_run(words), words)
        self.assertTrue(cpu.describe())


class Park(Base):
    def test_a_damaged_car_is_said_with_the_next_park(self):
        ev = {'id': 7, 'name': 'Rally', 'stages': [{'service': k in (0, 2)} for k in range(4)]}
        said = self.a.ingame_app.flash

        def at(first, **parts):
            said.reset_mock()
            self.a.league_run = {'ev': ev, 'ingame': {'first': first, 'setup': {'damage': parts}}}
            ig = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
            ig.app, ig.drives = self.a, mock.Mock()
            ig.event('drive', '1 damage 28 0 park 28 none')
            if said.called:
                self.assertTrue(said.call_args[1]['low'], "never over the park's menu, CAR SERVICE in it")
            return said.call_args[0][0] if said.called else None
        self.assertIn('SS3', at(0, Engine=35.0, Turbo=90.0))
        self.assertIn('last', at(2, Engine=35.0))
        self.assertIsNone(at(0, Engine=90.0))
        self.assertIsNone(at(0))

    def test_noted(self):
        self.a.league_service('park 45 0 0')
        self.assertIn('left after 45 s, repairs taken 0 s', self.note.call_args[0][0])

    @unittest.skipUnless(LUA, 'no Lua here')
    def test_told_by_the_mod(self):
        r = subprocess.run([LUA, os.path.join(HERE, 'test_mod_park.lua'), SCRIPTS], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip().split('\n')[-1]), (0, 'ok'), r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
