"""The TIME TRIAL tab (ttui.py): its words, the requests, the entry asked for at DRIVE, which judges see the frames, the
tab switching, and a hotlap session: two runs of a stage judged, each sent with the game's official time to the time
trial's board, the second a new best. On a Tk window that is never shown."""
import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import api as api_mod, app as app_mod, inboxui, settings, ttui, waiting  # noqa: E402
from acr_daily.api import ApiError  # noqa: E402
from acr_daily.app import App  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402
from test_app import tk_root  # noqa: E402
from test_rallyweekend import fake_save  # noqa: E402

ME, ANN = '76561198000000001', '76561198000000002'
WEEK = '2026-11-09'
ROUTE = [[i * 5.0, 0.0] for i in range(401)]          # a straight 2 km road


def stage(slot=1, **kw):
    ch = {'id': 'tt:%s/%d' % (WEEK, slot), 'kind': 'tt', 'week': WEEK, 'slot': slot, 'track': 'Test Stage %d' % slot,
          'car': 'Test Car', 'stageId': 'TestS1Forward', 'carId': 'TestCar', 'route': ROUTE, 'penaltyMs': 0, 'mode': 'weekend',
          'rally': 'Wales', 'surface': 'Gravel', 'lengthM': 2000, 'menuName': 'Test Stage', 'stageName': 'Test',
          'weatherLabel': 'Clear', 'timeLabel': 'Midday (12:00)', 'weatherGame': 'WT_CLEAR', 'startSeconds': 43200,
          'fee': 20, 'entrants': 3, 'pot': 60, 'me': {'entered': False, 'bestMs': None, 'runs': 0}}
    ch.update(kw)
    return ch


def stage2(**kw):
    """TT2: another stage (its own road) and car."""
    return stage(2, car='Other Car', carId='OtherCar', route=[[x, 5000.0] for x, _ in ROUTE], **kw)


def week(**kw):
    w = {'on': True, 'week': WEEK, 'isoWeek': {'year': 2026, 'no': 46}, 'startsAt': 1794182400000,
         # (open whenever the tests run: a week over makes DRIVE say so in a real message box, which waits)
         'endsAt': max(1794182400000 + 7 * 86400000, int(time.time() * 1000) + 3 * 86400000), 'credits': True,
         'stages': [stage(1), stage2()]}
    w.update(kw)
    return w


def board(*entries):
    return {'week': WEEK, 'slot': 1, 'entries': [dict(e, rank=i + 1) for i, e in enumerate(entries)],
            'stats': {'drivers': len(entries)}, 'credits': True}


class Words(unittest.TestCase):
    def test_a_stage_id(self):
        self.assertEqual(ttui.parse_id('tt:2026-11-09/2'), 2)
        self.assertEqual(ttui.parse_id('tt:p-abcdefghij/3'), 3, 'a private time trial\'s: TT3 on')
        self.assertEqual(ttui.parse_id('tt:p-abcdefghij/12'), 12)
        self.assertIsNone(ttui.parse_id('2026-11-09/2'))
        for bad in ('tt:2026-11-09/0', 'tt:2026-11-09/x', 'tt:2026-11-09/', 'tt:2026-11-09/12345', 'tt:x/²'):
            self.assertIsNone(ttui.parse_id(bad), bad)
        self.assertIsNone(ttui.parse_id(None))

    def test_a_cards_line(self):
        self.assertEqual(ttui.stage_status(stage(), None, ME), ('ENTRY 20  ·  3 IN  ·  POT 60', True, 'acc'))
        self.assertEqual(ttui.stage_status(stage(me={'entered': True}), None, ME), ('ENTERED  ·  NO TIME YET  ·  POT 60', True, 'good'))
        self.assertEqual(ttui.stage_status(stage(fee=0), None, ME), ('FREE ENTRY  ·  NO TIME YET', False, 'soft'))
        b = board({'steamId': ANN, 'totalMs': 190000, 'runs': 1, 'prize': 34}, {'steamId': ME, 'totalMs': 196000, 'runs': 3, 'prize': 26})
        self.assertEqual(ttui.stage_status(stage(), b, ME), ('BEST 3:16.000  ·  P2 OF 2  ·  3 RUNS  ·  PRIZE 26', True, 'good'))
        self.assertEqual(ttui.stage_status(stage(me={'entered': True, 'bestMs': 201000, 'runs': 1}), None, ME),
                         ('BEST 3:21.000  ·  1 RUN', False, 'good'))     # (the board not in yet)

    def test_the_weeks_entry_line_from_each_stages_fee(self):
        self.assertEqual(ttui.entry_rule([stage(1, fee=0), stage2(fee=200)]),
                         ' TT1 is free. TT2: entry 200, the top half share the pot.')
        self.assertEqual(ttui.entry_rule([stage(1), stage2()]), ' Entry 20 a stage; the top half share the pot.')
        self.assertEqual(ttui.entry_rule([stage(1, fee=0), stage2(fee=0)]), '', 'all free (credits off): nothing to say')
        self.assertEqual(ttui.entry_rule(None), '')

    def test_the_week_and_what_the_server_said(self):
        w = week()
        self.assertEqual(ttui.week_text(w, w['endsAt'] - (3 * 86400000 + 4 * 3600000)), 'WEEK 46  ·  CLOSES IN 3 D 4 H')
        self.assertEqual(ttui.week_text(w, w['endsAt'] + 1), 'WEEK 46  ·  CLOSED')
        self.assertEqual(ttui.week_text({'on': False}, 0), '')
        self.assertEqual(ttui.result_text(1, {'best': True, 'improvedMs': 4000, 'totalMs': 196000, 'rank': 2, 'drivers': 5, 'prize': 33}),
                         'TT1: new best 3:16.000 (−4.000). P2 of 5. Prize now: 33 credits.')
        self.assertEqual(ttui.result_text(2, {'best': True, 'totalMs': 200000, 'rank': 1, 'drivers': 1}), 'TT2: 3:20.000, your first time. P1 of 1.')
        self.assertEqual(ttui.result_text(1, {'best': False, 'totalMs': 205000, 'bestMs': 196000, 'rank': 2, 'drivers': 5}),
                         'TT1: 3:25.000. Your best stays 3:16.000. P2 of 5.')

    def test_a_notice_of_results_links_to_its_week(self):
        self.assertEqual(inboxui.ref_page('tt:2026-11-09'), ('Time trial  ›', '/tt?week=2026-11-09'))
        self.assertEqual(inboxui.TAB_OF['tt'], ('tt', 'TIME TRIAL'))


class Requests(unittest.TestCase):
    def test_the_requests(self):
        a = api_mod.Api({'token': 'x' * 64})
        with mock.patch.object(a, '_req', return_value={}) as req:
            a.time_trial()
            self.assertEqual(req.call_args, mock.call('GET', '/api/tt', auth=True))
            a.time_trial(lite=True)
            self.assertEqual(req.call_args, mock.call('GET', '/api/tt?lite=1', auth=True))
            a.tt_board(WEEK, 2)
            self.assertEqual(req.call_args, mock.call('GET', '/api/tt/board?week=2026-11-09&slot=2'))
            a.tt_trace(17)
            self.assertEqual(req.call_args, mock.call('GET', '/api/tt/runs/17/trace'))
            a.tt_enter(1, WEEK)
            self.assertEqual(req.call_args, mock.call('POST', '/api/tt/enter', {'slot': 1, 'week': WEEK}, auth=True))
            a.tt_live({'challengeId': 'tt:%s/1' % WEEK})
            self.assertEqual(req.call_args, mock.call('POST', '/api/tt/live', {'challengeId': 'tt:%s/1' % WEEK}, auth=True, timeout=5, seat=None))
            a.tt_live_now(WEEK, 2)
            self.assertEqual(req.call_args, mock.call('GET', '/api/tt/live?week=2026-11-09&slot=2', timeout=5))
        with mock.patch.object(a, '_req', side_effect=ApiError('server not reachable')):
            self.assertIsNone(a.tt_live({}))                     # (a position that didn't get there: the next one will)

    def test_a_time_trial_run_goes_to_its_own_board_queued_or_not(self):
        self.assertEqual(api_mod.run_path({'challengeId': 'tt:2026-11-09/1'}), '/api/tt/runs')
        self.assertEqual(api_mod.run_path({'challengeId': '2026-11-09/1'}), '/api/runs')
        home = tempfile.mkdtemp()
        with mock.patch.object(settings, 'DIR', home), mock.patch.object(settings, 'PENDING', os.path.join(home, 'p.json')):
            a = api_mod.Api({'token': 'x' * 64})
            with mock.patch.object(a, '_req', side_effect=ApiError('server not reachable')):
                with self.assertRaises(ApiError):
                    a.submit({'challengeId': 'tt:2026-11-09/1', 'status': 'finished'})
            self.assertEqual(len(a._pending()), 1)               # (queued: sent later)
            with mock.patch.object(a, '_req', return_value={'ok': True}) as req:
                self.assertEqual(a.flush(), 0)
            self.assertEqual(req.call_args.args[:2], ('POST', '/api/tt/runs'))

    def test_waiting_runs_of_the_time_trial_are_kept(self):
        self.assertIn('tt', waiting.KINDS)


class Harness(unittest.TestCase):
    """A bare App with its tabs and views (the dailies, the time trial, the leagues); requests answered at once, what goes
    to the Tk thread done at once."""

    def setUp(self):
        self.root = tk_root()
        self.addCleanup(self.root.destroy)
        sync = lambda target, daemon: mock.Mock(start=target)
        for p in (mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)),
                  mock.patch('acr_daily.ttui.threading.Thread', side_effect=sync),
                  mock.patch('acr_daily.tabsui.threading.Thread', side_effect=sync),
                  mock.patch('acr_daily.inboxui.threading.Thread', side_effect=sync)):
            p.start()
            self.addCleanup(p.stop)
        a = App.__new__(App)
        a.root, a.api, a.sub_l = self.root, mock.Mock(), mock.Mock()
        a.api.configured = True
        a.api.time_trial.return_value = week()
        a.api.tt_board.return_value = board({'steamId': ANN, 'name': 'Ann', 'runId': 5, 'totalMs': 190000, 'clockMs': 190000, 'runs': 2})
        a.api.tt_trace.return_value = {'trace': []}
        a.api.inbox.return_value = {'unread': 0, 'notices': [], 'threads': []}
        a.api.inbox_unread.return_value = 0
        a.s = {'token': 't' * 64, 'steamId': ME, 'name': 'Me'}
        a.credits = {'enabled': True, 'signedIn': True, 'balance': 100}
        a.dailies, a.awaiting, a.coin_img, a.recorder, a._league_restored = {}, [], None, None, []
        a._league_init()
        a._tt_init()
        a.refresh_leagues, a.refresh_league_board, a.refresh_credits, a.refresh_tab_extras = (mock.Mock() for _ in range(4))
        a._build_tabs(self.root)
        a.daily_box, a.league_box, a.league_strip = tk.Frame(self.root), tk.Frame(self.root), tk.Frame(self.root)
        a.league_rows = tk.Frame(a.league_box)
        a.league_rows.pack(fill='x')
        a.daily_box.pack(fill='x')
        a._build_tt_box()
        a._view_end = tk.Frame(self.root)
        a._view_end.pack(fill='x')
        a._build_inbox_box()
        a._fit_name = lambda label, text: label.configure(text=text)
        a.active = 1
        self.a = a


class Tab(Harness):
    def shown(self):
        return [n for n, w in (('daily', self.a.daily_box), ('tt', self.a.tt_box), ('league', self.a.league_box)) if w.winfo_manager()]

    def test_the_tab_in_the_place_of_the_dailies_and_back(self):
        a = self.a
        a.show_tab('tt')
        self.assertEqual(self.shown(), ['tt'])
        self.assertEqual(a._tab_parts['events'][1].cget('bg'), ttui.TT_COLOUR)
        self.assertEqual(sorted(a.tt), [1, 2])
        self.assertTrue(all(t['judge'] for t in a.tt.values()), 'each stage judged with its route')
        a.api.tt_board.assert_called()                           # (both boards: the cards say my place)
        self.assertFalse(hasattr(a, 'tree'))                     # (no timing sheet in the window from 0.1.6)
        a.show_tab('league')
        self.assertEqual(self.shown(), ['league'])
        self.assertFalse(a.tt_view)
        a.show_tab('tt')
        self.assertEqual(self.shown(), ['tt'])
        self.assertFalse(a.league_view)
        a.show_tab('daily')
        self.assertEqual(self.shown(), ['daily'])

    def test_the_inbox_over_the_tab_gives_it_back(self):
        a = self.a
        a.show_tab('tt')
        a.toggle_inbox_view(True)
        self.assertEqual(self.shown(), [])
        a.toggle_inbox_view(False)
        self.assertEqual(self.shown(), ['tt'])

    def test_a_new_week_brings_its_routes(self):
        a = self.a
        a.show_tab('tt')
        lite = week(week='2026-11-16', stages=[dict(stage(1, id='tt:2026-11-16/1'), route=None)])
        lite['stages'][0].pop('route')
        a.api.time_trial.reset_mock()
        a.api.time_trial.return_value = week()                   # (what the full request answers)
        a._set_tt(lite, '', True)
        a.api.time_trial.assert_called_once_with(lite=False)     # a new stage without its route: asked again in full

    def test_a_stage_with_no_route_at_all_is_not_asked_for_again_and_again(self):
        a = self.a
        bare = stage(1, id='tt:2026-11-16/1')
        bare.pop('route')
        a.api.time_trial.reset_mock()
        a._set_tt(week(week='2026-11-16', stages=[bare]), '', False)   # (the full answer: the server has no route for it)
        a.api.time_trial.assert_not_called()
        self.assertIsNone(a.tt[1]['judge'])                      # shown, not judged ("no route yet")


PRIV = 'p-abcdefghij'


def private(slot=3, **kw):
    """A private time trial's stage (the server's `private`): its own key and slot, dates, page; free."""
    ends = int(time.time() * 1000) + 5 * 86400000
    return stage(slot, **dict({'id': 'tt:%s/%d' % (PRIV, slot), 'week': PRIV, 'private': True, 'page': '/tt/p/abcdefghij',
                               'track': 'London Marylebone - Whitehall', 'rally': 'London', 'surface': 'Tarmac',
                               'stageId': 'AcrXsLn02r0FullForward', 'requires': 'acrdaily-london', 'fee': 0, 'entrants': 0,
                               'pot': 0, 'startsAt': ends - 7 * 86400000, 'endsAt': ends,
                               'route': [[x, 9000.0 + 100 * slot] for x, _ in ROUTE],
                               'me': {'entered': True, 'bestMs': None, 'runs': 0}}, **kw))


class Private(Harness):
    """Private time trials (the server gives them to the newest apps): TT3, TT4... beside the week's two, each its own
    card (rows of two), free, closing on its own date, its best times on its own page."""

    def setUp(self):
        super().setUp()
        self.a.community_ready = lambda need, **_k: True
        self.a.api.time_trial.return_value = week(private=[private(3), private(4, track='[MOD] Germany Full', rally='Germany',
                                                                              stageId='WrcgDePanzerplatteFull',
                                                                              requires='wrcg-panzerplatte')])

    def test_beside_the_weeks_two(self):
        a = self.a
        a.show_tab('tt')
        self.assertEqual(sorted(a.tt), [1, 2, 3, 4])
        self.assertTrue(all(t['judge'] for t in a.tt.values()))
        self.assertEqual(a.tt[3]['ch']['week'], PRIV)
        self.assertTrue(a._tt_entered(3), 'free: nothing to enter')
        self.assertEqual((a._tt_row.n, a._tt_row.cols), (4, 2), 'four cards: two rows of two')
        card = a._tt_row.tiles[2]
        self.assertTrue(any(str(t).startswith('Private time trial · closes in ') for t, _k in card.spec['lines']))
        a.open_page = mock.Mock()
        card.spec['below'][0][0]._cmd()
        a.open_page.assert_called_once_with('/tt/p/abcdefghij')
        a.open_page.reset_mock()
        a._tt_row.tiles[0].spec['below'][0][0]._cmd()
        a.open_page.assert_called_once_with('/tt')
        a.api.tt_board.assert_any_call(PRIV, 3)                    # (its board: by its own key)

    def test_one_that_doesnt_read_as_its_slot_is_left_out(self):
        a = self.a
        a._set_tt(week(private=[private(3, id='tt:%s/9' % PRIV), private(4)]), '')
        self.assertEqual(sorted(a.tt), [1, 2, 4])

    def test_closed_drive_says_so(self):
        a = self.a
        a._set_tt(week(private=[private(3, endsAt=int(time.time() * 1000) - 1000)]), '')
        with mock.patch('acr_daily.ttui.messagebox.showinfo') as said, \
                mock.patch('acr_daily.ttui.saveslot.game_running', return_value=False):
            a._league_before_daily = mock.Mock(return_value=True)
            a._drive_wait, a._waiting_text, a.league_run = None, lambda: None, None
            a.community_missing = lambda ch, what: False
            a.tt_drive(3)
        self.assertEqual(said.call_args.args[1], 'TT3 is over.')

    def test_a_driver_s_car_not_in_the_game_yet_is_asked_for_before_drive(self):
        # (24 Dec 2026: community time trials in the drivers' cars; asked as a rally's car is, communityui.community_missing)
        a = self.a
        car = {'id': 'RallyGoat', 'name': 'Rally Goat', 'telemetry': 'Rally Goat', 'requires': 'mod-3'}
        a._set_tt(week(private=[private(3, modCar=car)]), '')
        a._tt_setup_and_launch, a._league_before_daily = mock.Mock(), mock.Mock(return_value=True)
        a._drive_wait, a._waiting_text, a.league_run = None, lambda: None, None
        asked = []
        a.community_missing = lambda ch, what: asked.append((ch.get('requires'), what)) or 'telemetry' in ch
        with mock.patch('acr_daily.ttui.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.ttui.messagebox.askyesno') as ask, mock.patch('acr_daily.ttui.messagebox.showinfo') as info:
            a.tt_drive(3)
        self.assertEqual(asked[-1], ('mod-3', 'TT3'))
        self.assertFalse(ask.called or info.called or a._tt_setup_and_launch.called)

    def test_its_run_sent_by_its_own_slot(self):
        self.assertEqual(ttui.parse_id(private(4)['id']), 4)


class Entry(Harness):
    def drive(self, answer=True):
        a = self.a
        a._set_tt(week(), '')
        a._tt_setup_and_launch = mock.Mock()
        a._league_before_daily = mock.Mock(return_value=True)
        with mock.patch('acr_daily.ttui.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.ttui.messagebox.askyesno', return_value=answer) as ask, \
                mock.patch('acr_daily.ttui.messagebox.showinfo') as info:
            a.tt_drive(1)
        return ask, info

    def test_drive_asks_for_the_entry_then_goes_on(self):
        a = self.a
        a.api.tt_enter.return_value = {'entered': True, 'balance': 80}
        ask, _ = self.drive()
        self.assertIn('Enter TT1 (Test Stage) for 20 credits? You have 100.', ask.call_args.args[1])
        a.api.tt_enter.assert_called_once_with(1, WEEK)
        a._tt_setup_and_launch.assert_called_once_with(1)
        self.assertTrue(a._tt_entered(1))
        self.assertIsNone(a._drive_wait)

    def test_declined_or_short_of_credits_nothing_is_taken(self):
        a = self.a
        self.drive(answer=False)
        a.api.tt_enter.assert_not_called()
        a._tt_setup_and_launch.assert_not_called()
        a.credits['balance'] = 10
        ask, info = self.drive()
        ask.assert_not_called()
        self.assertIn('entry fee for TT1 is 20 credits, and you have 10', info.call_args.args[1])
        a.api.tt_enter.assert_not_called()

    def test_entered_already_or_free_no_question(self):
        a = self.a
        a.api.time_trial.return_value = week(stages=[stage(1, me={'entered': True}), stage2(fee=0)])
        a._set_tt(a.api.time_trial.return_value, '')
        a._tt_setup_and_launch, a._league_before_daily = mock.Mock(), mock.Mock(return_value=True)
        with mock.patch('acr_daily.ttui.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.ttui.messagebox.askyesno') as ask:
            a.tt_drive(1)
            a.tt_drive(2)
        ask.assert_not_called()
        self.assertEqual(a._tt_setup_and_launch.call_args_list, [mock.call(1), mock.call(2)])

    def test_the_set_up_judges_the_frames_for_the_time_trial(self):
        a = self.a
        a._set_tt(week(), '')
        a._league_park_for_daily = mock.Mock(return_value=True)
        a.s['autoDrive'] = False
        with mock.patch('acr_daily.ttui.rallyweekend.write_daily') as write, mock.patch('acr_daily.ttui.saveslot.launch_game'):
            a._tt_setup_and_launch(2)
        self.assertEqual(write.call_args.args[0]['id'], 'tt:%s/2' % WEEK)
        self.assertEqual((a.drive_target, a.tt_active, a.tt_sel), ('tt', 2, 2))
        self.assertIn('START RALLY again for another go', a.sub_l.configure.call_args.kwargs['text'])


class Judges(Harness):
    def test_one_run_never_counts_for_a_daily_and_the_time_trial(self):
        a = self.a
        a._set_tt(week(), '')
        a.dailies = {1: {'ch': {'track': 'Some Daily', 'car': 'Test Car'}}}
        for target, both in (('daily', (True, True)), ('tt', (True, True)), ('league', (False, False))):
            a.drive_target = target
            self.assertEqual((a._dailies_judged(), a._tt_judged()), both, target)
        a.dailies = {1: {'ch': {'track': 'Test Stage 1', 'car': 'Test Car'}}}   # today's SS1 is TT1's stage and car
        self.assertTrue(a._tt_clash())
        a.drive_target = 'daily'
        self.assertEqual((a._dailies_judged(), a._tt_judged()), (True, False))
        a.drive_target = 'tt'
        self.assertEqual((a._dailies_judged(), a._tt_judged()), (False, True))


class Hotlap(Harness):
    """Two runs of TT1 in a row: each judged, waiting for the game's official time, then sent; the second a new best."""

    def setUp(self):
        super().setUp()
        home = tempfile.mkdtemp()
        save = os.path.join(home, 'save.sav')
        with open(save, 'wb') as f:                  # TT1's Rally Weekend, started (START RALLY): its runs count
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')], done=0))
        self.save = save
        for p in (mock.patch.object(settings, 'DIR', home), mock.patch.object(settings, 'RESULTS', os.path.join(home, 'r.jsonl')),
                  mock.patch.object(waiting, '_file', lambda: os.path.join(home, 'awaiting.json')),
                  mock.patch.object(app_mod.saveslot, 'SAVE', save),
                  mock.patch.object(app_mod.saveslot, 'SETTLE_S', 0),    # (the save written here is read at once)
                  mock.patch.object(app_mod.saveslot, 'game_running', return_value=True)):
            p.start()
            self.addCleanup(p.stop)
        a = self.a
        a.api.time_trial.return_value = week(stages=[stage(1, me={'entered': True}), stage2()])
        a._set_tt(a.api.time_trial.return_value, '')
        a.overlay, a.country, a.panel_until, a.panel_slot, a.drive_target = mock.Mock(), None, 0, None, 'tt'
        a.ingame_app, a._ov_allowed = mock.Mock(shown=True, tab='tt'), True   # (the in-game TIME TRIAL page shows the others)
        a.api.tt_live.return_value = {'ok': True, 'drivers': [
            {'steamId': ANN, 'name': 'Ann', 'progress': 0.4, 'state': 'live'}, {'steamId': ME, 'name': 'Me', 'progress': 0.5, 'state': 'live'}]}
        self.t = [0.0]
        a.tt[1]['judge'].now = lambda: self.t[0]

    def lap(self, t0, seconds):
        """Frames: on the start line, the clock running for `seconds` over 2 km, then stopped as the car rolls on."""
        frames, t, pkt = [], t0, int(t0 * 100)
        for _ in range(10):
            frames.append(Frame(t, pkt, 0, 0.0, 0.0, 0.0, 'Test Car', 'Test Stage 1')); t += .05; pkt += 1
        steps = int(seconds / .05)
        for k in range(1, steps + 1):
            frames.append(Frame(t, pkt, k * 50, 2000.0 * k / steps, 0.0, 2000 / seconds * 3.6, 'Test Car', 'Test Stage 1')); t += .05; pkt += 1
        for k in range(30):
            frames.append(Frame(t, pkt, steps * 50, 2000.0 + k * .25, 0.0, 18.0, 'Test Car', 'Test Stage 1')); t += .05; pkt += 1
        return frames, t

    def drive(self, t0, seconds, answer):
        a = self.a
        frames, t = self.lap(t0, seconds)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual(a.tt[1]['judge'].state, 'finished')
        self.assertEqual(len(a.awaiting), 1)
        self.assertEqual(a.awaiting[0]['kind'], 'tt')
        self.assertTrue(a._waiting_text(), 'DRIVE waits for the official time')
        self.assertEqual(a._tt_focus(frames[-1]), 1)
        a.api.submit.return_value = answer
        clock = a.tt[1]['judge'].result['clockMs']
        with mock.patch.object(app_mod.rallyweekend, 'official',
                               return_value={'time': clock / 1000, 'penalty': 1.0, 'splits': [10.0, 20.0, 30.0]}):
            a._check_official()
        self.assertEqual(a.awaiting, [])
        return clock, t

    def test_two_runs_each_sent_the_best_on_the_board(self):
        a = self.a
        clock1, t = self.drive(100.0, 80.0, {'ok': True, 'best': True, 'totalMs': 81000, 'rank': 2, 'drivers': 2})
        sent = a.api.submit.call_args.args[0]
        self.assertEqual(sent['challengeId'], 'tt:%s/1' % WEEK)
        self.assertEqual(sent['official'], {'timeMs': clock1, 'penaltyMs': 1000, 'splitsMs': [10000, 20000, 30000]})
        self.assertEqual(sent['totalMs'], clock1 + 1000)
        self.assertEqual(a.tt[1]['said'], 'NEW BEST · P2 OF 2')
        self.assertIn('your first time', a.sub_l.configure.call_args.kwargs['text'])
        a.overlay.show_standing.assert_called()                     # the finish against the time trial's board
        self.assertEqual(a.panel_slot, ('tt', 1))
        # START RALLY again: back on the line, another run
        clock2, _ = self.drive(t + 5, 78.0, {'ok': True, 'best': True, 'improvedMs': 2000, 'totalMs': 79000, 'rank': 1, 'drivers': 2})
        self.assertEqual(a.api.submit.call_count, 2)
        self.assertLess(clock2, clock1)
        self.assertIn('new best', a.sub_l.configure.call_args.kwargs['text'])

    def test_on_the_live_map_while_driving_with_the_others_on_the_strip(self):
        a = self.a
        with mock.patch.object(ttui.time, 'monotonic', side_effect=lambda: self.t[0]):   # (the frames' clock: 80 s of run)
            self.drive(100.0, 80.0, {'ok': True, 'best': True, 'totalMs': 81000, 'rank': 1, 'drivers': 1})
        sent = [c.args[0] for c in a.api.tt_live.call_args_list]
        self.assertEqual(sent[0]['state'], 'live')
        self.assertEqual(sent[0]['challengeId'], 'tt:%s/1' % WEEK)
        self.assertTrue(sent[0]['others'])
        self.assertEqual(sent[-1]['state'], 'finished')
        self.assertGreater(len(sent), 10, 'every few seconds of the 80 s run (liveSendS)')
        self.assertLess(len(sent), 30)
        self.assertEqual([x['name'] for x in a.tt[1]['live']], ['Ann'], 'the others: me left out')

    def test_who_else_is_on_the_stage_asked_for_while_not_driving(self):
        a = self.a
        a.api.tt_live_now.return_value = {'drivers': [{'steamId': ANN, 'name': 'Ann', 'progress': 0.7, 'state': 'live'}]}
        line = Frame(1.0, 1, 0, 0.0, 0.0, 0.0, 'Test Car', 'Test Stage 1')     # on TT1's start line
        self.t[0] = 1.0
        a._tt_tick(line, False)
        a.last_frame = line
        with mock.patch.object(a, 'timing', return_value=5):
            self.assertTrue(a._tt_poll_live())
            self.assertTrue(a._tt_poll_live())               # (again within livePollS: not asked again)
        a.api.tt_live_now.assert_called_once_with(WEEK, 1)
        self.assertEqual([x['name'] for x in a.tt[1]['live']], ['Ann'])
        a.drive_target, a.last_frame = 'daily', Frame(2.0, 2, 0, 0.0, 0.0, 0.0, 'Other', 'A Daily')
        a.tt[1]['judge'].state = 'waiting'
        self.assertFalse(a._tt_poll_live(), 'not on a time trial stage: the dailies\' turn')

    def test_with_the_check_off_a_run_counts_from_its_start(self):
        """app.PRACTICE_CHECK off (the game writes a one-stage Rally Weekend into its save only once it is finished,
        so the save can't tell START RALLY from Practice at the start): the run is on the live map and counts."""
        a = self.a
        with open(self.save, 'wb') as f:             # (what the save holds at the start of a real Rally Weekend run too)
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')]))
        frames, _t = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertFalse(a.tt[1]['norally'])
        a.api.tt_live.assert_called()
        self.assertEqual([x.get('practice') for x in a.awaiting], [False])

    @mock.patch.object(app_mod, 'CONFIRM_S', 0)       # (as read for a while already: app.settings_judged)
    def test_settings_changed_in_the_game_not_counted(self):
        """The game mod reads the race's settings (main.lua read_settings): damage switched off in the game's menu for
        a stage with damage: that run is not counted, nothing on the live map, nothing waited for, and it says why."""
        a = self.a
        with open(self.save, 'wb') as f:
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')]))
        a._mod_pulse = mock.Mock(mode=mock.Mock(return_value='weekend'), alive=mock.Mock(return_value=True),
                                 settings=mock.Mock(return_value={'respawn': 1, 'damage': 0, 'intensity': 1, 'wear': 1,
                                                                  'failures': 0, 'penalty': 1, 'hardcore': 0, 'tyres': 2}),
                                 aids=mock.Mock(return_value=None), dash=mock.Mock(return_value=None))
        frames, _t = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual((a.tt[1]['norally'], a.tt[1]['changed']), (True, ['damage']))
        a.api.tt_live.assert_not_called()
        self.assertEqual(a.awaiting, [])
        self.assertIn('its settings were changed in the game (damage)', a.sub_l.configure.call_args.kwargs['text'])
        self.assertEqual(a._tt_overlay_state(frames[-1])[2][4], app_mod.SETTINGS_LINE)

    @mock.patch.object(app_mod, 'PRACTICE_CHECK', True)
    def test_a_run_outside_the_rally_weekend_is_practice_nothing_sent(self):
        """(With app.PRACTICE_CHECK on.) Only a run in the stage's Rally Weekend counts: the lost results of 13-15 Nov
        2026 were nearly all runs in Practice or Single Rally Stage. Such a run is practice: nothing on the live map, and
        as the game saves no time for it, nothing sent, no app time and no report; DRIVE doesn't wait for it."""
        a = self.a
        with open(self.save, 'wb') as f:             # the Rally Weekend set up, not started: Practice mode, say
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')]))
        frames, _t = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertTrue(a.tt[1]['norally'])
        a.api.tt_live.assert_not_called()
        self.assertEqual([x.get('practice') for x in a.awaiting], [True])   # (its result looked for all the same)
        self.assertIsNone(a._waiting_text(), 'DRIVE does not wait for a practice run')
        self.assertIn('Not set up by ACR DAILY', a.sub_l.configure.call_args.kwargs['text'])
        self.assertEqual(a._tt_overlay_state(frames[-1])[2][4], "Doesn't count · DRIVE in ACR DAILY sets it up")
        with mock.patch.object(app_mod.saveslot, 'game_running', return_value=False), \
                mock.patch.object(app_mod.gamelog, 'send') as report:
            for _ in range(3):
                a._check_official()
        self.assertEqual(a.awaiting, [])
        a.api.submit.assert_not_called()
        report.assert_not_called()

    def test_a_finished_run_without_the_games_time_is_not_counted(self):
        """Only the game's official time counts (app.OFFICIAL_ONLY): a run outside the Rally Weekend (Practice, Single
        Rally Stage), for which the game saves no time, is not sent with the app's clock: not counted, saying why."""
        a = self.a
        a.api.site = 'https://acrdaily.com'
        with open(self.save, 'wb') as f:
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')]))
        frames, _t = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual(len(a.awaiting), 1)
        with mock.patch.object(app_mod.saveslot, 'game_running', return_value=False), \
                mock.patch.object(app_mod.gamelog, 'send'):
            for _ in range(3):
                a._check_official()
        self.assertEqual(a.awaiting, [])
        a.api.submit.assert_not_called()
        text = a.sub_l.configure.call_args.kwargs['text']
        self.assertIn("TT1 didn't count: the game closed before saving its official result. Only times the game saves "
                      'count', text)

    def test_a_practice_run_that_ends_early_says_practice_not_dnf(self):
        a = self.a
        a.tt[1]['norally'] = True
        a.tt[1]['judge'] = mock.Mock(state='dnf', result={'reason': 'restarted'}, feed=lambda f, u: ['dnf'])
        a._tt_tick(None, False)
        text = a.sub_l.configure.call_args.kwargs['text']
        self.assertIn('Not set up by ACR DAILY', text)
        self.assertNotIn('DNF', text)
        a.api.tt_live.assert_not_called()

    @mock.patch.object(app_mod, 'PRACTICE_CHECK', True)
    def test_a_run_judged_practice_still_counts_if_the_game_saved_its_time(self):
        """The safety net: the save misled the check at the start, yet the game saved the run's result (it was in the
        Rally Weekend after all): it counts."""
        a = self.a
        with open(self.save, 'wb') as f:
            f.write(fake_save([(0, 'TestS1Forward', 43200, 'ServiceParkDefault')]))
        a.api.submit.return_value = {'ok': True, 'best': True, 'totalMs': 81000, 'rank': 1, 'drivers': 1}
        frames, _t = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        clock = a.tt[1]['judge'].result['clockMs']
        with mock.patch.object(app_mod.rallyweekend, 'official', return_value={'time': clock / 1000, 'penalty': 0.0, 'splits': []}):
            a._check_official()
        self.assertEqual(a.awaiting, [])
        self.assertEqual(a.api.submit.call_args.args[0]['official']['timeMs'], clock)

    def test_a_restart_is_not_sent_and_the_next_run_counts(self):
        a = self.a
        frames, t = self.lap(100.0, 80.0)
        half = len(frames) // 2
        for f in frames[:half] + [Frame(frames[half].t, frames[half].packet, 0, 0.0, 0.0, 0.0, 'Test Car', 'Test Stage 1')]:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual(a.tt[1]['judge'].state, 'dnf')
        self.assertEqual(a.awaiting, [])
        a.api.submit.assert_not_called()
        self.assertIn('Not sent: only finished runs count', a.sub_l.configure.call_args.kwargs['text'])
        self.drive(t + 5, 80.0, {'ok': True, 'best': True, 'totalMs': 81000, 'rank': 1, 'drivers': 1})
        a.api.submit.assert_called_once()

    def test_a_run_without_the_entry_is_not_sent(self):
        a = self.a
        a.tt[1]['ch']['me'] = {'entered': False}
        frames, _ = self.lap(100.0, 80.0)
        for f in frames:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual(a.awaiting, [])
        self.assertIn('TT1: not counted', a.sub_l.configure.call_args.kwargs['text'])
        a.api.tt_live.assert_not_called()                     # (not on the map either)
        state = a._tt_overlay_state(frames[-1])
        self.assertIn('Not counted', state[2][4])

    def test_following_a_league_event_the_time_trial_sees_nothing(self):
        a = self.a
        a.drive_target = 'league'
        frames, _ = self.lap(100.0, 80.0)
        for f in frames[:40]:
            self.t[0] = f.t
            a._tt_tick(f, False)
        self.assertEqual(a.tt[1]['judge'].state, 'waiting')
        self.assertIsNone(a._tt_focus(frames[39]))


if __name__ == '__main__':
    unittest.main()


class LicenceSingleStage(Hotlap):
    """A licence test, a Single Rally Stage (the user, 11 Dec 2026): its finish sent at once (no result of the game's to
    wait for), and RESTART in the game for another go, sent too; a run in another mode (Free Practice) is not."""

    def setUp(self):
        super().setUp()
        from acr_daily.licences import LC_SLOT
        a = self.a
        t = a.tt.pop(1)
        t['ch']['id'] = t['judge'].ch['id'] = 'lc:rookie-01'
        a.tt[LC_SLOT] = t
        a.tt[1] = {'ch': dict(t['ch'], id='tt:x/1'), 'judge': None}
        a.licences = mock.Mock()
        a.licences.watch_run.return_value = []
        a.licences.live_view.return_value = None
        a.licences.finished_view.return_value = None
        pulse = mock.Mock(alive=lambda *x: False, settings=lambda *x: None, camera=lambda *x: None, aids=lambda *x: None,
                          dash=lambda *x: None, mode=lambda *x: None, penalty=lambda *x: None)
        a._pulse = lambda: pulse
        self.slot = LC_SLOT

    def run_once(self, t0, seconds, mode='single'):
        a = self.a
        frames, t = self.lap(t0, seconds)
        with mock.patch.object(type(a), 'game_mode', return_value=mode):
            for f in frames:
                self.t[0] = f.t
                a._tt_tick(f, False)
        self.assertEqual(a.tt[self.slot]['judge'].state, 'finished')
        self.assertEqual(a.awaiting, [], 'nothing waits for the game\'s saved result')
        return t

    def test_each_finish_sent_at_once(self):
        a = self.a
        t = self.run_once(100.0, 30.0)
        self.assertEqual(a.licences.on_result.call_count, 1)
        sent = a.licences.on_result.call_args.args[0]
        self.assertEqual((sent['challengeId'], sent['status']), ('lc:rookie-01', 'finished'))
        self.assertTrue(sent['trace'])
        self.assertNotIn('official', sent)
        self.run_once(t + 5, 28.0)                        # (RESTART: back on the line, another go)
        self.assertEqual(a.licences.on_result.call_count, 2)

    def test_not_in_free_practice(self):
        a = self.a
        self.run_once(100.0, 30.0, mode='practice')
        a.licences.on_result.assert_not_called()
        self.assertIn('Single Rally Stage', a.sub_l.configure.call_args.kwargs['text'])

    test_two_runs_each_sent_the_best_on_the_board = None
    test_on_the_live_map_while_driving_with_the_others_on_the_strip = None
    test_who_else_is_on_the_stage_asked_for_while_not_driving = None
    test_with_the_check_off_a_run_counts_from_its_start = None
    test_settings_changed_in_the_game_not_counted = None
    test_a_run_outside_the_rally_weekend_is_practice_nothing_sent = None
    test_a_finished_run_without_the_games_time_is_not_counted = None
    test_a_practice_run_that_ends_early_says_practice_not_dnf = None
    test_a_run_judged_practice_still_counts_if_the_game_saved_its_time = None
    test_a_restart_is_not_sent_and_the_next_run_counts = None
    test_a_run_without_the_entry_is_not_sent = None
    test_following_a_league_event_the_time_trial_sees_nothing = None
