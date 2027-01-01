"""A league season's team budget in the app (server src/teambudget.js): DRIVE refused when the team can't pay the car's
entry, the minutes of repairs the game mod gets for the service park (drive.lua service_tick), and the repairs it reports
paid from the team's credits (after the entry's start when the park was SS1's)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import leagueui  # noqa: E402
from acr_daily.app import App  # noqa: E402
import tempfile  # noqa: E402
from test_leagues import B_IDS, CAR, ROUTE, TempDirs, event  # noqa: E402
from test_rallyweekend import fake_save  # noqa: E402


def budget(balance, fee=1000, per_min=100, paid=False, can=True, why=None, team='Red'):
    return {'seasonId': 1, 'teamId': 7, 'team': {'id': 7, 'name': team, 'tag': None} if team else None,
            'balance': balance, 'fee': fee, 'perMin': per_min, 'minutes': None if not per_min else max(0, balance // per_min),
            'paid': paid, 'canEnter': can, 'why': why}


class Helpers(unittest.TestCase):
    def test_refusal_only_before_the_entry(self):
        ev = event(2, B_IDS)
        self.assertIsNone(leagueui.budget_refusal(ev))                     # (no budget)
        ev['budget'] = budget(500, can=False, why="your team can't pay another car's entry")
        self.assertIn("can't pay", leagueui.budget_refusal(ev))
        ev['entry'] = {'status': 'running', 'done': 1}
        self.assertIsNone(leagueui.budget_refusal(ev))                     # (entered: goes on)

    def test_a_seasons_rating_limits(self):
        """Issue #137: the server sends them as a budget that can't enter (classlock.js barredBudget), so every app refuses DRIVE; no credits named."""
        why = 'this season is for drivers rated 1400 to 1600, and your rating is 1620'
        ev = event(2, B_IDS)
        ev['budget'] = {'kind': 'rating', 'team': None, 'balance': 0, 'fee': 0, 'perMin': 0, 'paid': False, 'canEnter': False, 'why': why}
        self.assertIn(why, leagueui.budget_refusal(ev))
        self.assertEqual(leagueui.budget_line(ev), why)

    def test_minutes_take_the_unpaid_fee_first(self):
        ev = event(2, B_IDS)
        self.assertIsNone(leagueui.service_minutes(ev))
        ev['budget'] = budget(3050)
        self.assertEqual(leagueui.service_minutes(ev), 20)                 # (3050 - 1000) // 100
        ev['budget'] = budget(3050, paid=True)
        self.assertEqual(leagueui.service_minutes(ev), 30)
        ev['budget'] = budget(-200, paid=True)
        self.assertEqual(leagueui.service_minutes(ev), 0)
        ev['budget'] = budget(3050, per_min=0)
        self.assertIsNone(leagueui.service_minutes(ev))                    # (free: the park's own time)

    def test_budget_line(self):
        ev = event(2, B_IDS)
        self.assertEqual(leagueui.budget_line(ev), '')
        ev['budget'] = budget(4200)
        line = leagueui.budget_line(ev)
        self.assertIn('Red', line)
        self.assertIn('4,200', line)
        self.assertIn('1,000', line)
        self.assertIn('100', line)
        ev['budget'] = budget(4200, per_min=0, paid=True, team=None)
        self.assertNotIn('1,000', leagueui.budget_line(ev))


class Service(TempDirs):
    """The app following a budgeted event: the park's state for the mod, the repairs it reports."""

    def setUp(self):
        super().setUp()
        self.save = os.path.join(tempfile.mkdtemp(), 'PlayerDataSaveSlot.sav')
        p = mock.patch('acr_daily.saveslot.SAVE', self.save)
        p.start()
        self.addCleanup(p.stop)
        self.ev = event(2, B_IDS)
        self.ev['rules'] = {}
        self.ev['budget'] = budget(5000)
        a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't' * 64}, mock.Mock(), mock.Mock(), mock.Mock()
        a.dailies = {}
        a._league_init()
        a.league_events = [self.ev]
        a._render_leagues = a.refresh_league_board = a.refresh_leagues = a.toggle_league_view = mock.Mock()
        a._league_send = mock.Mock()
        a._replay_poll = mock.Mock()
        self.a = a
        for s in self.ev['stages']:
            s['route'] = ROUTE
        a._follow(self.ev, CAR)

    def sent(self):
        return [c.args[0] for c in self.a._league_send.call_args_list]

    def test_state_for_the_mod(self):
        run_ = self.a.league_run
        self.assertEqual(leagueui.service_state(run_, self.ev), {'key': '2:0', 'min': 40})
        run_['no'] = 1
        self.ev['entry'] = {'status': 'running', 'done': 1}
        self.ev['budget'] = budget(1234, paid=True)
        self.assertEqual(leagueui.service_state(run_, self.ev), {'key': '2:1', 'min': 12})
        run_['over'] = True
        self.assertIsNone(leagueui.service_state(run_, self.ev))

    def test_ingame_state_carries_it(self):
        from acr_daily.ingameapp import InGameApp
        ig = InGameApp.__new__(InGameApp)
        ig.app = self.a
        self.assertEqual(ig._service(), {'key': '2:0', 'min': 40})
        self.a.drive_target = 'daily'
        self.assertIsNone(ig._service())

    def test_ss1_park_repairs_sent_after_the_start(self):
        a, run_ = self.a, self.a.league_run
        a.league_service('2:0 set 2400 3600')                       # (the mod set the time: nothing to send)
        a.league_service('2:0 used 540 0 data')                     # SS1's park left: the entry isn't made yet
        self.assertEqual(self.sent(), [])
        cal = [(s['day'] - 1, s['stageId'], s['startSeconds'], 'ServiceParkDefault' if s['service'] else 'NoZone')
               for s in self.ev['stages']]
        with open(self.save, 'wb') as f:
            f.write(fake_save(cal))
        run_['judge']._start_wall = 1791482963.0
        a._league_started(run_)
        self.assertEqual([x['kind'] for x in self.sent()], ['start', 'repairs'])
        self.assertEqual(self.sent()[1], {'kind': 'repairs', 'eventId': 2, 'no': 0, 'seconds': 540})

    def test_later_park_repairs_sent_at_once_with_the_penalty_time(self):
        self.ev['entry'] = {'status': 'running', 'done': 1, 'totalMs': 1000, 'car': CAR['name'], 'reason': ''}
        self.a.league_service('2:1 used 600 30 plan')
        self.assertEqual(self.sent(), [{'kind': 'repairs', 'eventId': 2, 'no': 1, 'seconds': 630}])
        self.a.league_service('2:1 used 0 0 data')                  # (nothing repaired: nothing sent)
        self.a.league_service('9:1 used 60 0 data')                 # (not an event of mine)
        self.a.league_service('nonsense')
        self.assertEqual(len(self.sent()), 1)

    def test_no_budget_nothing_sent(self):
        self.ev.pop('budget')
        self.ev['entry'] = {'status': 'running', 'done': 1}
        self.a.league_service('2:1 used 600 0 data')
        self.assertEqual(self.sent(), [])

    def test_ingame_event_page_says_the_teams_credits(self):
        import json
        from acr_daily import ig_comp
        ig = mock.MagicMock()
        ig.app = self.a
        self.a._event_of = lambda ev: 'ProTeam'
        self.ev['budget'] = budget(500, can=False, why="your team can't pay another car's entry: 500 credits left")
        with mock.patch.object(ig_comp, 'event_action', return_value=None), \
                mock.patch.object(ig_comp, 'standings', return_value=None), \
                mock.patch.object(ig_comp, 'stage_list', return_value=None), \
                mock.patch.object(ig_comp, '_status', return_value=('Not started', '#fff')):
            page = json.dumps(ig_comp.event_detail(ig, self.ev, 1200, 0, photo=False), ensure_ascii=False, default=str)
        self.assertIn('Team Red: 500 credits', page)

    def test_refused_start_stops_following(self):
        self.ev['entry'] = {'status': 'running', 'done': 0, 'totalMs': 0}
        self.a._notify = mock.Mock()
        self.a._budget_refused(2, "your team can't pay another car's entry")
        self.assertTrue(self.a.league_run['over'])
        self.assertEqual(self.a.drive_target, 'daily')
        self.assertIsNone(self.ev['entry'])

    def test_drive_refused_before_anything(self):
        self.ev['budget'] = budget(500, can=False, why="your team can't pay another car's entry: 500 credits left")
        with mock.patch('acr_daily.leagueui.messagebox.showinfo') as info:
            self.a.league_drive(2)
        info.assert_called_once()
        self.assertIn('500 credits left', info.call_args.args[1])

    def test_flush_sends_repairs_and_takes_the_new_balance(self):
        a = self.a
        from acr_daily import leagues
        leagues.save_pending([{'kind': 'repairs', 'eventId': 2, 'no': 1, 'seconds': 540}])
        a.api.league_repairs.return_value = {'charged': 900, 'budget': budget(4100, paid=True)}
        with mock.patch('acr_daily.leagueui._c') as c:
            c.return_value.ui = lambda root, f, *args: f(*args)
            a.flush_leagues()
        a.api.league_repairs.assert_called_once_with(2, 1, 540)
        self.assertEqual(self.ev['budget']['balance'], 4100)
        self.assertEqual(leagues.pending(), [])

    def test_flush_start_refused_for_the_budget(self):
        a = self.a
        from acr_daily import leagues
        leagues.save_pending([{'kind': 'start', 'eventId': 2, 'car': CAR['name'], 'at': 1}])
        a.api.league_start.return_value = {'status': 'dnf', 'reason': "your team can't pay another car's entry", 'budget': True}
        a._budget_refused, a._league_server_dnf = mock.Mock(), mock.Mock()
        with mock.patch('acr_daily.leagueui._c') as c:
            c.return_value.ui = lambda root, f, *args: f(*args)
            a.flush_leagues()
        a._budget_refused.assert_called_once()
        a._league_server_dnf.assert_not_called()


if __name__ == '__main__':
    unittest.main()
