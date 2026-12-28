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

    def mod_files(self, _stage, _car=None):         # (communityui's: which version of a mod it was; none here)
        return None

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


def career_event(entry=None, **x):
    """A CAREER round: the shakedown first, the career car with a worn engine."""
    return dict(event(entry), career={'carId': 'car1', 'car': CAR['name'], 'condition': {'Engine': 60.0}},
                budget={'kind': 'career', 'canEnter': True, 'why': None, 'balance': 900, 'perMin': 25, 'paid': False}, **x)


class AnotherSurface(unittest.TestCase):
    """A leg on another surface: the car goes on with its damage, not with the setup of the surface before (Discord, 26 Dec
    2026: Sweden's ride height on in Alsace and Monte Carlo)."""
    SNOW, TAR, OWN = ({'id': i, 'by': {'Ride': v}} for i, v in (('snow', '20'), ('tar', '5'), ('own', '6')))

    def go(self, places, done, kept, picked=None):
        ev = event(running(done, damage={'no': done - 1, 'parts': {'Engine': 40.0}}))
        ev['stages'] = [dict(ev['stages'][0], shakedown=None, stageId=s, track=t, name=t, day=i + 1, service=True, leg=True)
                        for i, (s, t) in enumerate(places)]
        ui, sent = UI(ev, done), []
        ui.ingame_app = None
        ui.ingame_drive = lambda setup, *a, **k: sent.append(setup)
        cars = {k: {'v': 1, 'car': {'dents': k}, 'tyres': {'t': 1}, 'setup': s} for k, s in kept.items()}
        with mock.patch.object(leagueui.ingamedrive, 'ready', return_value=True), \
                mock.patch.object(leagues, 'plan', return_value=('next-leg', 1)), \
                mock.patch.object(leagues, 'kept_car', side_effect=lambda _id, no, entry=None: cars.get(no)), \
                mock.patch('acr_daily.setups.picked', return_value=picked):
            self.assertTrue(ui._league_drive_in_game(ev, CAR, b''))
        self.assertEqual(sent[0]['damage'], {'Engine': 40.0})
        self.assertEqual(sent[0]['whole']['car'], {'dents': done - 1}, 'the car itself goes on')
        self.assertEqual(sent[0]['whole']['tyres'], {'t': 1})
        return sent[0]['whole'].get('setup'), sent[0].get('carSetup')

    SWE, ALS, MON, GRE = (('SwedenS1VargasenCut3Forward', 'Sweden Vargasen South'), ('AlsaceS4SaverneShort1Forward', 'Alsace Obersteigen'),
                          ('MonteCarloS2SisteronFullForward', 'Monte Carlo Sisteron'), ('GreeceS3ElatiaFullForward', 'Greece Elatia'))

    def test_the_setup_stays_with_its_surface(self):
        self.assertEqual(self.go([self.SWE, self.ALS], 1, {0: self.SNOW}), (None, None), 'the game\'s own for the place')
        self.assertEqual(self.go([self.ALS, self.MON], 1, {0: self.TAR}), (self.TAR, None), 'tarmac both: it goes on, as before')
        self.assertEqual(self.go([('X1Y', 'Somewhere new'), self.ALS], 1, {0: self.SNOW}), (self.SNOW, None), 'not known: as before')

    def test_back_on_a_surface_its_last_setup_there(self):
        self.assertEqual(self.go([self.ALS, self.SWE, self.MON], 2, {0: self.TAR, 1: self.SNOW}), (None, self.TAR))
        self.assertEqual(self.go([self.GRE, self.SWE, self.MON], 2, {0: self.TAR, 1: self.SNOW}), (None, None))

    def test_the_one_picked_for_that_stage_first(self):
        self.assertEqual(self.go([self.ALS, self.SWE, self.MON], 2, {0: self.TAR, 1: self.SNOW}, {'stage': 'x', 'setup': self.OWN}),
                         (None, self.OWN))
        self.assertEqual(self.go([self.SWE, self.ALS], 1, {0: self.SNOW}, {'stage': None, 'setup': self.SNOW}), (None, None),
                         'one for any stage may be the snow\'s')


class Career(unittest.TestCase):
    """The user, 26 Dec 2026: "Put this in career as well ... The shakedown is free, single stage, you can skip or take part
    and retire. Its free, no damage carries"."""
    def test_the_career_car_is_ss1s_not_the_shakedowns(self):
        self.assertIsNone(leagueui.ss1_damage(career_event(), CAR))
        self.assertIsNone(leagueui.ss1_damage(career_event(running(0)), CAR))
        self.assertEqual(leagueui.ss1_damage(career_event(running(1)), CAR), {'Engine': 60.0})
        self.assertIsNone(leagueui.ss1_damage(career_event(running(2)), CAR))
        for done, state, want in ((0, ('none', None), None), (1, ('this', {'leg': 0, 'done': 1}), {'Engine': 60.0})):
            ev, sent = career_event(running(done)), []
            ui = UI(ev, done)
            ui.ingame_app = None
            ui.ingame_drive = lambda setup, *a, **k: sent.append(setup)
            with mock.patch.object(leagueui.ingamedrive, 'ready', return_value=True), \
                    mock.patch.object(leagues, 'rally_state', return_value=state), \
                    mock.patch.object(leagues, 'restored', return_value=None), \
                    mock.patch.object(leagues, 'own_of_event', return_value=None), \
                    mock.patch.object(leagues, 'is_parked', return_value=False):
                self.assertTrue(ui._league_drive_in_game(ev, CAR, b''))
            self.assertEqual(sent[0].get('damage'), want)

    def test_with_the_game_closed_ss1s_park_gets_the_damage(self):
        for action, done, want in (('setup', 0, 0), ('next-leg', 1, 1), ('setup', 1, 1), ('next-leg', 2, 0)):
            ev = career_event(running(done))
            ui, put = UI(ev, done), []
            ui._follow = ui._league_pending_tyres = lambda *a: None
            with mock.patch.object(leagueui, 'saveslot') as sv, mock.patch.object(leagues, 'plan', return_value=(action, 1)), \
                    mock.patch.object(leagues, 'apply_plan', return_value=b'new'), mock.patch.object(leagues, 'is_parked', return_value=False), \
                    mock.patch.object(leagues, 'forget_parked'), mock.patch.object(leagues, 'rally_from', return_value=done), \
                    mock.patch.object(leagueui.ingamedrive, 'pending_damage', side_effect=lambda *a, **k: put.append(a)):
                sv.SaveError = ValueError
                ui._league_setup_and_launch(ev, CAR)
            self.assertEqual(len(put), want, (action, done))
            if want:
                self.assertEqual(put[0], ('car1', STAGES[1][0], {'Engine': 60.0}))

    def test_the_parks_repairs(self):
        ev = career_event(running(0))
        ui = UI(ev, 0)
        ui.league_service('9:0 used 600 0 left')               # (the shakedown's: free)
        self.assertEqual((ui.sent, ui.league_run.get('repairs')), ([], None))
        ev['entry']['done'], ui.league_run['no'] = 1, 1
        ui.league_service('9:1 used 600 0 left')               # (SS1's: once SS1 has started, the career with it)
        self.assertEqual(ui.sent, [])
        self.assertEqual(ui.league_run['repairs']['no'], 1)
        ui.league_run['begun'] = 1
        ui.league_service('9:1 used 600 0 left')
        self.assertEqual([i['kind'] for i in ui.sent], ['repairs'])

    def test_refused_at_ss1_is_no_dnf(self):
        ev = career_event(running(2))
        ui = UI(ev, 2)
        ui._budget_refused(9, 'you have no car')
        self.assertEqual((ev['entry']['status'], ev['entry']['done']), ('running', 1))
        self.assertTrue(ui.league_run['over'])
        ev['budget'].update(canEnter=False, why='you have no car')
        self.assertIn('you have no car', leagueui.budget_refusal(ev))
        ev['entry']['done'] = 2
        self.assertIsNone(leagueui.budget_refusal(ev))

    def test_driven_again_where_its_maker_lets_us(self):
        # (issue #199: SHAKEDOWN AGAIN, once it is behind me and until SS1 starts)
        again = {'shakedownAgain': True}
        self.assertTrue(leagues.can_repeat(event(running(1), again)))
        for ev in (event(running(1)), event(running(0), again), event(running(2), again), event(None, again), None,
                   event(running(1, status='dnf'), again), dict(event(running(1), again), kind='live'),
                   dict(event(running(1), again), status='closed')):
            self.assertFalse(leagues.can_repeat(ev))
        ev = event(running(1), again)
        ui, asked, driven = UI(ev, 1), [], []
        ui.api = types.SimpleNamespace(shakedown_again=lambda eid: asked.append(eid) or {'status': 'running', 'done': 0})
        ui.root, ui.league_drive = None, lambda eid: driven.append((eid, ev['entry']['done'], ui.league_run))
        with mock.patch.object(leagueui.threading, 'Thread', lambda target, daemon=None: types.SimpleNamespace(start=target)), \
                mock.patch.object(leagueui, '_c', return_value=types.SimpleNamespace(ui=lambda root, fn, *a: fn(*a))):
            ui.league_repeat(9)
        self.assertEqual((asked, driven), ([9], [(9, 0, None)]))

    def test_again_with_its_last_run_still_in_the_game(self):
        # (set up afresh, never taken for one driven without the app)
        for rules, want in (({'shakedownAgain': True}, ('next-leg', 0)), ({}, ('missed', 1))):
            ev = event(running(0), rules)
            with mock.patch.object(leagues, 'rally_state', return_value=('this', {'leg': 0, 'done': 1})), \
                    mock.patch.object(leagues, 'is_parked', return_value=False):
                self.assertEqual(leagues.plan(ev, b''), want)
        sent, ui = [], UI(event(running(0), {'shakedownAgain': True}), 0)
        ui.ingame_app, ui.ingame_drive = None, lambda setup, *a, **k: sent.append(setup)
        with mock.patch.object(leagueui.ingamedrive, 'ready', return_value=True), \
                mock.patch.object(leagues, 'rally_state', return_value=('this', {'leg': 0, 'done': 1})), \
                mock.patch.object(leagues, 'is_parked', return_value=False):
            self.assertTrue(ui._league_drive_in_game(ui.league_events[0], CAR, b''))
        self.assertEqual([[s['track'] for s in x['stages']] for x in sent], [[STAGES[0][0]]])

    def test_when_it_can_be_skipped(self):
        self.assertTrue(leagues.can_skip(career_event()))
        self.assertTrue(leagues.can_skip(event(running(0))))
        for ev in (event(running(1)), dict(event(), status='upcoming'), dict(event(), kind='live'), dict(event(), locked=True),
                   event(running(0, status='dsq')), dict(event(), budget={'canEnter': True}), None,
                   dict(event(), stages=event()['stages'][1:])):
            self.assertFalse(leagues.can_skip(ev))
        self.assertTrue(leagues.can_skip(dict(event(running(0)), budget={'canEnter': True})))

    def skip(self, ev, yes=True, run=True):
        ui, asked = UI(ev, 0), []
        if not run:
            ui.league_run = None
        ui.api = types.SimpleNamespace(skip_shakedown=lambda eid, car: asked.append((eid, car)) or {'status': 'running', 'done': 1})
        ui.root = None
        ui.refresh_leagues = ui._career_after = lambda *a: None
        now = lambda target, daemon=None: types.SimpleNamespace(start=target)
        with mock.patch.object(leagueui.messagebox, 'askyesno', return_value=yes), mock.patch.object(leagueui.messagebox, 'showinfo') as said, \
                mock.patch.object(leagueui.threading, 'Thread', now), \
                mock.patch.object(leagueui, '_c', return_value=types.SimpleNamespace(ui=lambda root, fn, *a: fn(*a))):
            ui.league_skip(9)
        return ui, asked, said

    def test_skipped(self):
        ev = career_event()
        ev['cars'] = [CAR]
        ui, asked, _said = self.skip(ev, run=False)            # (never started)
        self.assertEqual(asked, [(9, CAR['name'])])
        self.assertEqual((ev['entry']['status'], ev['entry']['done'], ev['entry']['car']), ('running', 1, CAR['name']))
        self.assertIn('SS1', ui.sub_l.text)
        ev = dict(career_event(running(0)), cars=[CAR])
        ui, asked, _said = self.skip(ev)                       # (set up in the game, waiting at its start)
        self.assertEqual((ev['entry']['done'], ui.league_run['no'], ui.league_run['judge'].ch['stageId']), (1, 1, STAGES[1][0]))
        self.assertEqual(ui.sent, [])

    def test_not_skipped(self):
        ev = dict(career_event(running(0)), cars=[CAR])
        self.assertEqual(self.skip(ev, yes=False)[1], [])
        ui = UI(ev, 0)
        ui.league_run['judge'].state = 'running'
        with mock.patch.object(leagueui.messagebox, 'showinfo') as said:
            ui.league_skip(9)
        said.assert_called_once()
        self.assertEqual(ev['entry']['done'], 0)


if __name__ == '__main__':
    unittest.main()
