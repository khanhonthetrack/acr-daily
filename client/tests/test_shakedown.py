"""The shakedown (dg_uba1988 on Discord, 24 Dec 2026): an event's first stage may be one, driven before SS1 to try the car.
A rally of its own in the game, its time counts for nobody, and retiring on it takes the driver on to SS1, the first real
stage, with a fresh car."""
import os
import sys
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from acr_daily import gear, leagues, leagueui  # noqa: E402
from acr_daily.leagueui import LeaguesUI  # noqa: E402

STAGES = [('AlsaceS4SaverneShort1Reverse', 'Alsace La Mossig', 1, True, {'shakedown': True}),
          ('AlsaceS4SaverneShort1Forward', 'Alsace Obersteigen', 1, True, {'leg': True}),
          ('SwedenS1VargasenCut3Forward', 'Sweden Vargasen South', 2, True, {})]
CAR = {'id': 'car1', 'name': 'Skoda Fabia RS Rally2'}


def event(entry=None, rules=None):
    return {'id': 9, 'name': 'Tour', 'rally': 'Alsace', 'rules': rules or {}, 'entry': entry, 'closes': 10 ** 13, 'days': 2,
            'status': 'open',
            'stages': [dict({'stageId': s, 'track': t, 'name': t.split(' ', 1)[1], 'weatherGame': 'WT_CLEAR',
                             'startSeconds': 36000, 'day': d, 'service': sv, 'lengthM': 5000,
                             'route': [[0, 0], [2500, 0], [5000, 0]]}, **x) for s, t, d, sv, x in STAGES]}


def running(done, **x):
    return dict({'status': 'running', 'done': done, 'totalMs': 0, 'car': CAR['name'], 'reason': ''}, **x)


class Model(unittest.TestCase):
    def test_numbers_and_names(self):
        ev = event()
        self.assertEqual([leagues.ss_name(ev, k) for k in range(3)], ['Shakedown', 'SS1', 'SS2'])
        self.assertEqual(leagues.named('Tour: SS0 next, SS01, SS10'), 'Tour: Shakedown next, SS01, SS10')
        self.assertEqual(leagues.shakedown_of({'stages': ev['stages'][1:]}), 0)
        self.assertEqual(leagues.ss_name({'stages': ev['stages'][1:]}, 0), 'SS1')

    def test_a_rally_of_its_own_and_a_fresh_car_for_ss1(self):
        ev = event(running(1, damage={'no': 0, 'parts': {'Engine': 10.0}}))
        ls = leagues.legs(ev)
        self.assertEqual(ls, [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(leagues.legs_text(ev, ls[:2]), 'Shakedown, SS1')
        self.assertFalse(leagues.carried(ev, 1))
        self.assertFalse(leagues.car_goes_on(ev, 1))
        self.assertTrue(leagues.calendar(ev, 1)[0]['service'])
        self.assertIsNone(leagues.recover(ev, 'none', None))     # (nothing of the shakedown's car goes on)
        self.assertTrue(leagues.opens_rally(ev, 1))
        self.assertFalse(leagues.opens_rally(ev, 2))

    def test_a_wrecked_shakedown_car_never_reaches_ss1(self):
        # DRIVE in the running game, the entry holding the shakedown's damage (a server that kept it): none of it set up
        ev = event(running(1, damage={'no': 0, 'parts': {'Engine': 0.0}}, carState={'no': 0, 'z': 'x'}))
        ui = UI(ev, 1)
        sent = []
        ui.ingame_app = None
        ui.ingame_drive = lambda setup, *a, **k: sent.append(setup)
        with mock.patch.object(leagueui.ingamedrive, 'ready', return_value=True), \
                mock.patch.object(leagues, 'rally_state', return_value=('this', {'leg': 0, 'done': 1})), \
                mock.patch.object(leagues, 'is_parked', return_value=False):
            self.assertTrue(ui._league_drive_in_game(ev, CAR, b''))
        self.assertEqual(len(sent), 1)
        self.assertNotIn('damage', sent[0])
        self.assertNotIn('whole', sent[0])
        self.assertTrue(sent[0]['stages'])

    def test_what_waits_to_be_sent(self):
        ev = event(running(0))
        leagues.with_pending([ev], [{'kind': 'dnf', 'eventId': 9, 'no': 0, 'reason': 'retired'}])
        self.assertEqual((ev['entry']['status'], ev['entry']['done']), ('running', 1))
        ev = event(running(0))
        leagues.with_pending([ev], [{'kind': 'stage', 'eventId': 9, 'no': 0, 'timeMs': 200000, 'penaltyMs': 0},
                                    {'kind': 'stage', 'eventId': 9, 'no': 1, 'timeMs': 300000, 'penaltyMs': 5000}])
        self.assertEqual((ev['entry']['done'], ev['entry']['totalMs']), (2, 305000))
        leagues.with_pending([ev], [{'kind': 'dnf', 'eventId': 9, 'no': 2, 'reason': 'retired'}])
        self.assertEqual(ev['entry']['status'], 'dnf')           # (a stage of the rally: a DNF as ever)

    def test_what_drive_does_next(self):
        ev = event(running(1))
        with mock.patch.object(leagues, 'rally_state', return_value=('this', {'leg': 0, 'done': 0})), \
                mock.patch.object(leagues, 'is_parked', return_value=False):
            self.assertEqual(leagues.plan(ev, b''), ('next-leg', 1))       # (retired on it: SS1 set up)
        ev = event(running(0))
        with mock.patch.object(leagues, 'rally_state', return_value=('this', {'leg': 0, 'done': 1})), \
                mock.patch.object(leagues, 'is_parked', return_value=False):
            self.assertEqual(leagues.plan(ev, b''), ('missed', 1))         # (driven without the app: no DNF)

    def test_its_times_for_live_splits(self):
        rows = [{'steamId': 'a', 'stages': [{'shakedown': True, 'timeMs': 210000, 'totalMs': 0}]},
                {'steamId': 'b', 'stages': [{'shakedown': True, 'timeMs': None, 'totalMs': 0}]}]
        self.assertEqual([r['totalMs'] for r in leagues.stage_field(rows, 0)], [210000])

    def test_the_tyres_picker_says_which_stages(self):
        self.assertEqual(leagues.named(', '.join('SS%d' % n for n in gear.surface_stages(event(), 'tarmac'))), 'Shakedown, SS1')


class Label:
    text = ''

    def configure(self, text):
        self.text = text

    def cget(self, _k):
        return self.text


class UI(LeaguesUI):
    def __init__(self, ev, k):
        self.s, self.sent, self.notes, self.comments = {}, [], [], []
        self.sub_l = Label()
        self.drive_target = 'league'
        self.league_events = [ev]
        self.league_run = {'ev': ev, 'car': CAR, 'no': k, 'judge': types.SimpleNamespace(state='dnf', result={'clockMs': 90000}),
                           'known': None, 'ignore': None, 'wait': None}

    def _league_send(self, item):
        self.sent.append(item)

    def _notify(self, ok, title, text):
        self.notes.append((ok, title, text))

    def offer_comment(self, *a, **k):
        self.comments.append(a)

    def _render_leagues(self):
        pass

    def game_mode(self):
        return 'rallyweekend'


class Flow(unittest.TestCase):
    def test_retired_on_it_goes_on_to_ss1(self):
        ev = event(running(0))
        ui = UI(ev, 0)
        ui._league_failed(ui.league_run, 'retired')
        run = ui.league_run
        self.assertEqual([(i['kind'], i['no']) for i in ui.sent], [('dnf', 0)])
        self.assertEqual((ev['entry']['status'], ev['entry']['done']), ('running', 1))
        self.assertEqual((run['no'], run.get('over'), run['judge'].ch['stageId']), (1, None, STAGES[1][0]))
        self.assertEqual(ui.drive_target, 'league')
        self.assertIn('SS1', ui.sub_l.text)
        # the game's restart button on the shakedown's results screen: no DNF of the rally
        self.assertFalse(ui._league_restarted(run, types.SimpleNamespace(track='Alsace La Mossig', clock_ms=1500, x=0.0, z=0.0)))
        # the timer window: SS1 next, by CONTINUE
        out = ui._league_overlay_state(None) if hasattr(ui, '_lr_overlay') else None
        if out:
            self.assertIn('SS1', out[2][4])

    def test_finished_it_counts_for_nothing(self):
        ev = event(running(0))
        ui = UI(ev, 0)
        ui.league_run['wait'] = {'result': {'clockMs': 200000}}
        with mock.patch.object(leagueui.settings, 'append_result'):
            ui._league_stage_done(ui.league_run, {'time': 200.0, 'penalty': 10.0, 'splits': []})
        self.assertEqual((ui.sent[0]['kind'], ui.sent[0]['no'], ui.sent[0]['timeMs']), ('stage', 0, 200000))
        self.assertEqual((ev['entry']['done'], ev['entry']['totalMs'], ui.league_run['no']), (1, 0, 1))
        self.assertEqual(ui.comments, [])

    def test_ss1s_time_says_ss1(self):
        ev = event(running(1))
        ui = UI(ev, 1)
        ui.league_run['wait'] = {'result': {'clockMs': 200000}}
        ui.league_run['judge'].route = types.SimpleNamespace(points=[(0.0, 0.0)])
        with mock.patch.object(leagueui.settings, 'append_result'):
            ui._league_stage_done(ui.league_run, {'time': 200.0, 'penalty': 10.0, 'splits': []})
        self.assertIn('SS1', ui.notes[0][2])
        self.assertNotIn('SS2', ui.notes[0][2])
        self.assertEqual((ui.comments[0][0], ui.comments[0][3]), ('event:9/1', 'SS1'))   # (sent by its place, said by its number)
        self.assertEqual((ev['entry']['done'], ev['entry']['totalMs']), (2, 210000))

    def test_a_run_not_started_here_is_said_by_its_name(self):
        for k, name in enumerate(('Shakedown', 'SS1', 'SS2')):
            ui = UI(event(running(k)), k)
            ui._league_ignore_not_here(ui.league_run)
            self.assertTrue(ui.sub_l.text.startswith(name + ':'), ui.sub_l.text)

    def test_retired_on_ss1_is_a_dnf(self):
        ev = event(running(1))
        ui = UI(ev, 1)
        ui._league_failed(ui.league_run, 'retired')
        self.assertEqual(ev['entry']['status'], 'dnf')
        self.assertTrue(ui.league_run['over'])
        self.assertIn('SS1', ui.sub_l.text)

    def test_the_words_of_an_entry(self):
        ui = UI(event(running(0)), 0)
        now = int(time.time() * 1000)
        self.assertIn('Shakedown next', ui._progress_text(event(running(0)), now))
        self.assertIn('SS1 of 2 next', ui._progress_text(event(running(1)), now))
        self.assertEqual(ui._stages_done(event(running(2))), (1, 2))
        self.assertIn(('2', 'STAGES'), leagueui.event_figures(event(), now))


if __name__ == '__main__':
    unittest.main()
