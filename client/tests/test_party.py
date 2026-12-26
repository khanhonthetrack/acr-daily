"""PARTY (party.py, ig_party.py; server src/party.js): the host's side of a hotseat party: the turns of a party rally and each
driver's car, an official event driven from someone's seat and let go again, the pages."""
import json
import os
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import api as api_mod, app as app_mod, ig_party, party, settings, ttui, who
from acr_daily.ingamekit import check

try:
    from tests.test_copilot import app_stub
except ImportError:                          # (run by unittest discover -s tests)
    from test_copilot import app_stub

HOST, ANNA = '1', '76561190000000002'
CH = {'id': 'pt:7/2/21', 'kind': 'party', 'track': 'Wales A', 'car': 'Car', 'carId': 'CarId', 'stageId': 'WelesS1XForward', 'no': 2,
      'weatherGame': 'WT_CLEAR', 'startSeconds': 43200, 'weekend': {}, 'route': [[i * 10, 0] for i in range(200)], 'penaltyMs': 0,
      'mode': 'weekend', 'splits': [0.25, 0.5, 0.75], 'timing': {}}
SEATS = [{'seat': 20, 'name': 'Me', 'steamId': HOST}, {'seat': 21, 'name': 'Anna', 'steamId': ANNA}, {'seat': 22, 'name': 'Gran', 'steamId': None}]


def stages(service=False):
    return [{'no': 1, 'name': 'A', 'rally': 'Wales', 'lengthM': 8000, 'service': False}, {'no': 2, 'name': 'B', 'rally': 'Wales', 'lengthM': 9000, 'service': service}]


def rally(**kw):
    r = dict({'car': 'Car', 'damage': 'carry', 'repair': 3, 'no': 2, 'over': False, 'stages': stages(), 'queue': [SEATS[1], SEATS[0]],
              'times': [{'seat': 22, 'no': 2, 'status': 'finished', 'totalMs': 250000}],
              'standings': [dict(SEATS[0], place=1, totalMs=200000, gapMs=0, dnfs=0, stages=[{'no': 1, 'ms': 200000, 'dnf': False}]),
                            dict(SEATS[1], place=2, totalMs=270000, gapMs=70000, dnfs=1, stages=[{'no': 1, 'ms': 270000, 'dnf': True}])]}, **kw)
    return {'code': 'ABCD2345', 'state': 'open', 'max': 8, 'seats': SEATS, 'knocking': [], 'mode': 'rally', 'rally': r,
            'turn': dict(SEATS[1], no=2, skipped=False, ch=CH)}


def official(what='ss1', **anna):
    return {'code': 'ABCD2345', 'state': 'open', 'max': 8, 'seats': SEATS, 'knocking': [{'seat': 30, 'name': 'Jo'}], 'mode': 'official',
            'official': {'what': what, 'id': 'x', 'over': False, 'hidden': what == 'cp', 'seats': [
                dict(SEATS[0], ready=False, driven=False, status=None, totalMs=None), dict(SEATS[1], **dict(dict(ready=True, driven=False, status=None, totalMs=None), **anna)),
                dict(SEATS[2], guest=True)]}}


class StartCard(unittest.TestCase):
    def card(self, seat, loud=('THIS RUN COUNTS', ('Restart or quit is a DNF',), 'warn')):
        ov = mock.Mock()
        app_mod.App._render_saving(types.SimpleNamespace(_saved_at=None, _saving=lambda: None, _rules_alert=lambda: loud, overlay=ov,
                                                         api=types.SimpleNamespace(seat=seat)))
        return ov.set_alert.call_args[0]

    def test_whose_run_it_is(self):
        self.assertEqual(self.card({'name': 'Anna'}), ('ANNA · THIS RUN COUNTS', ('Restart or quit is a DNF',), 'warn'))
        self.assertEqual(self.card(None)[1], ('Restart or quit is a DNF',))
        self.assertEqual(self.card({'name': 'Anna'}, None), ('',))


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for p in (mock.patch.object(settings, 'DIR', self.dir),
                  mock.patch.object(party.threading, 'Thread', lambda target, daemon=None: types.SimpleNamespace(start=target))):
            p.start()
            self.addCleanup(p.stop)
        a = self.a = app_stub()
        a.api.base, a.api.seat = 'https://acrdaily.com', None
        a.dailies, a._tt_running, a.awaiting = {}, (lambda: False), []
        a.casual = types.SimpleNamespace(options={'cars': [{'id': 'CarId', 'name': 'Car', 'cls': 'Rally2'}, {'id': 'Other', 'name': 'Other', 'cls': 'Rally4'}]}, refresh=lambda force=False: None)
        a.party = self.p = party.Party(a)
        self.p._at = float('inf')                  # (no polling by itself)
        mem = {}
        self.ig = mock.Mock()
        self.ig.app, self.ig.mem = a, lambda t: mem.setdefault(t, {})

    def page(self):
        n = ig_party.page(self.ig)
        self.assertEqual(check(n), [])
        return json.dumps(n, ensure_ascii=False)


class Rally(Case):
    def test_the_next_driver_s_stage_goes_to_the_game_under_their_name(self):
        self.p.party = rally()
        self.assertIn('ANNA', self.page())
        ig_party.click(self.ig, 'start', None)
        self.a._tt_drive_go.assert_called_once_with(party.PT_SLOT)
        t = self.a.tt[party.PT_SLOT]
        self.assertEqual((t['ch']['who'], t['ch']['id'], t['whole']), ('Anna', CH['id'], None))
        self.assertEqual([e['name'] for e in t['board']['entries']], ['Gran'], 'the stage\'s times so far, to stand against at the line')
        self.assertEqual((ttui.parse_id(CH['id']), ttui.label(party.PT_SLOT), ttui.listed(self.a.tt)), (party.PT_SLOT, 'PARTY', {}))
        self.assertIs(ttui.TimeTrialUI.crew_for(self.a, CH['id']), self.p)

    def test_the_time_goes_to_the_party_again_until_it_is_there(self):
        self.p.party = rally()
        self.a.api.party_act.side_effect = api_mod.ApiError('no connection', unreachable=True)
        done = {'challengeId': CH['id'], 'status': 'finished', 'totalMs': 245000, 'official': {'penaltyMs': 5000}}
        self.p.on_result(done)
        self.p.on_result(dict(done))                 # (the result told twice: once is enough)
        self.assertEqual(len(self.p.unsent), 1)
        ig_party.click(self.ig, 'start', None)
        self.a._tt_drive_go.assert_not_called()      # (not the same driver's turn again while their time is on its way)
        self.a.api.party_act.side_effect = None
        self.a.api.party_act.return_value = {'party': rally(no=2, queue=[SEATS[0]])}
        self.p._send()
        self.a.api.party_act.assert_called_with('ABCD2345', 'time', {'seat': 21, 'no': 2, 'status': 'finished', 'totalMs': 245000, 'penaltyMs': 5000})
        self.assertEqual((self.p.unsent, self.p.said), ([], 'Anna · 4:05.000'))
        self.p.on_result({'challengeId': CH['id'], 'status': 'dnf', 'totalMs': None, 'reason': 'restarted'})
        self.assertEqual(self.a.api.party_act.call_args[0][2]['status'], 'finished', 'their go is over: nothing more of it')
        self.p.on_result({'challengeId': 'pt:7/2/20', 'status': 'dnf', 'totalMs': None, 'reason': 'retired'})
        self.assertEqual(self.a.api.party_act.call_args[0][2], {'seat': 20, 'no': 2, 'status': 'dnf'})
        self.a.api.copilot_runs.assert_not_called()

    def test_each_driver_goes_on_with_their_own_car(self):
        whole = {'v': 1, 'at': 1, 'car': {'dents': 1}}
        with mock.patch('acr_daily.ingamedrive.read_finish_car', return_value=whole):
            self.p.watch_run({'ch': dict(CH, id='pt:7/1/21')}, None, ['finished'])
        again = party.Party(self.a)                  # (the app started again: nothing lost)
        r = rally()['rally']
        two, served = stages()[1], stages(True)[1]
        self.assertEqual(again.car_for(21, 'CarId', r, two), whole)
        self.assertIsNone(again.car_for(22, 'CarId', r, two), 'somebody else\'s is not mine')
        # on another surface: without the setup of the one before (Discord, 26 Dec 2026)
        again.cars['21']['whole'] = dict(whole, setup={'by': {'a': '1'}})
        on = lambda x, y: again.car_for(21, 'CarId', dict(r, stages=[{'no': 1, 'rally': x}, {'no': 2, 'rally': y}]), {'no': 2, 'rally': y})   # noqa: E731
        self.assertEqual(on('Sweden', 'Alsace'), whole)
        self.assertIn('setup', on('Alsace', 'Monte Carlo'))
        self.assertIn('setup', on('Sweden', 'Somewhere'), 'a place not known: as before')
        self.assertIsNone(again.car_for(21, 'CarId', r, served), 'a service: repaired')
        self.assertIsNone(again.car_for(21, 'Other', r, two), 'another car')
        self.assertIsNone(again.car_for(21, 'CarId', dict(r, damage='fresh'), two))
        self.assertIsNone(again.car_for(21, 'CarId', r, dict(two, no=3)), 'a DNF in between: a repaired car')
        again.rally({'random': 3})
        self.assertIsNone(again.car_for(21, 'CarId', r, two), 'a new rally')

    def test_a_car_of_one_s_own_and_a_skip(self):
        d = rally(car=None)
        d['turn'] = dict(SEATS[1], no=2, skipped=False, needsCar=True)
        self.p.party = d
        self.assertIn('party.turncar', self.page())
        ig_party.click(self.ig, 'turncar', None)
        self.assertIn('Other', self.page())
        self.a.api.party_act.return_value = {'party': d}
        ig_party.click(self.ig, 'pick', 'p1')
        self.a.api.party_act.assert_called_with('ABCD2345', 'car', {'seat': 21, 'car': 'Other'})
        ig_party.click(self.ig, 'skip', None)
        self.a.api.party_act.assert_called_with('ABCD2345', 'skip', {'seat': 21})
        d['turn']['skipped'] = True
        n = self.a.api.party_act.call_count
        ig_party.click(self.ig, 'skip', None)
        self.assertEqual(self.a.api.party_act.call_count, n, 'asked first: it is a DNF')
        self.ig.ask.assert_called_once()


class RallyChange(Case):
    """From one driver of a party rally to the next: at the Service Park (the user, 17 Dec 2026)."""

    WHOLE = {'v': 1, 'car': {'dents': 1}}

    def on_stage(self, **kw):
        ig = self.a.ingame_app = self.ig
        ig.shown, ig.tab, ig.dialog, ig.prep, ig._in_menus = True, 'live', None, None, lambda: True
        ig.mem('live')['mode'] = 'party'
        self.a._waiting_text, self.a._on_stage = (lambda: None), (lambda: False)
        self.a.drive_target, self.a.tt_active = 'tt', party.PT_SLOT
        self.d = rally(no=2, times=[], queue=[SEATS[1], SEATS[0], SEATS[2]], **kw)
        self.p.party = self.d
        self.a.api.party_act.return_value = {'party': self.d}     # (the server's word late: it still says Anna)
        self.p.start()
        return self.a.tt[party.PT_SLOT]

    def over(self, t, *evs):
        with mock.patch('acr_daily.ingamedrive.read_finish_car', return_value=self.WHOLE):
            self.p.watch_run(t, types.SimpleNamespace(state=evs[0]), list(evs))
        self.p.on_result({'challengeId': t['ch']['id'], 'status': 'finished' if evs[0] == 'finished' else 'dnf', 'totalMs': 250000})

    def test_the_next_driver_s_service_park_comes_by_itself(self):
        t = self.on_stage()
        self.assertEqual(self.p.rally_line(t), 'Stop, then MAIN MENU: Me takes over at the Service Park')
        self.over(t, 'finished')
        self.assertEqual(self.p.cars['21']['whole'], self.WHOLE)
        self.assertIsNone(ig_party.park(self.ig))
        self.p.tick(10)
        self.p.tick(30)
        self.assertEqual(self.a._tt_drive_go.call_count, 1, 'the server still says Anna, who has driven')
        self.d['turn'] = dict(SEATS[0], no=2, skipped=False, ch=dict(CH, id='pt:7/2/20'))
        self.assertIn('Me takes over', self.page())
        self.p.tick(31)
        self.p.tick(31 + party.HAND_S - 1)
        self.assertEqual(self.a._tt_drive_go.call_count, 1)
        self.p.tick(31 + party.HAND_S)
        self.assertEqual((self.a._tt_drive_go.call_count, self.a.tt[party.PT_SLOT]['ch']['who'], self.p.hand), (2, 'Me', None))
        self.ig._in_menus = lambda: False
        panel = json.dumps(ig_party.park(self.ig))
        for w in ('SS2', 'Me', 'Change seats now'):
            self.assertIn(w, panel)

    def test_a_dnf_hands_over_too_and_hold_keeps_it_here(self):
        t = self.on_stage()
        self.over(t, 'dnf')
        self.d['turn'] = dict(SEATS[0], no=2, skipped=False, ch=dict(CH, id='pt:7/2/20'))
        ig_party.click(self.ig, 'hold', None)
        self.p.tick(10)
        self.p.tick(30)
        self.assertEqual(self.a._tt_drive_go.call_count, 1)

    def test_over_or_a_car_to_pick_nobody_goes_by_itself(self):
        t = self.on_stage(car=None)
        self.over(t, 'finished')
        self.d['turn'] = dict(SEATS[0], no=2, skipped=False, needsCar=True)
        self.page()
        self.p.tick(10)
        self.p.tick(30)
        self.assertIsNotNone(self.p.hand, 'until it is picked')
        self.d['rally']['over'] = True
        self.p.tick(31)
        self.assertIsNone(self.p.hand)
        self.assertEqual(self.a._tt_drive_go.call_count, 1)

    def test_no_repairs_at_a_park_where_the_damage_stays(self):
        self.p.cars = {'21': {'no': 1, 'carId': 'CarId', 'whole': self.WHOLE}}
        t = self.on_stage()
        self.assertEqual((t['whole'], self.p.service()), (self.WHOLE, {'key': 'party:pt:7/2/21', 'min': 0}))
        self.ig._in_menus = lambda: False
        self.assertIn('no repairs here', json.dumps(ig_party.park(self.ig)))
        self.a.drive_target = 'daily'                  # (a daily set up since: its park is its own)
        self.assertIsNone(self.p.service())
        self.a.drive_target = 'tt'
        self.over(t, 'finished')
        self.assertIsNone(self.p.service())
        self.p.cars = {}
        self.p.did = set()
        self.p.start()
        self.assertIsNone(self.p.service(), 'a new car: nothing to repair')

    def test_restarted_before_the_game_saved_it_the_time_at_the_line_counts_once(self):
        """17 Dec 2026, in the game: 5:28.799 +36 went down as a DNF, the stage started again before its result was saved."""
        t = self.on_stage()
        a, cid = self.a, t['ch']['id']
        x = {'kind': 'tt', 'slot': party.PT_SLOT, 'id': 'w', 'ingameChanged': [], 'result': {'challengeId': cid, 'status': 'finished', 'clockMs': 328799},
             'live': {'penaltyMs': 36000, 'dq': False}}
        a.awaiting = [x]
        a._live_result = lambda i: app_mod.App._live_result(a, i)

        def official_in(i, o, why=''):
            a.awaiting.remove(i)
            self.p.on_result(dict(i['result'], totalMs=int(1000 * (o['time'] + o['penalty'])), official={'penaltyMs': int(1000 * o['penalty'])}))
        a._official_in = official_in
        with mock.patch('acr_daily.ingamedrive.read_finish_car', return_value=self.WHOLE):
            self.p.watch_run(t, types.SimpleNamespace(state='finished'), ['finished'])
        armed = types.SimpleNamespace(state='armed')
        self.p.watch_run(t, armed, [])
        self.p.watch_run(t, armed, [])
        self.assertEqual(a.api.party_act.call_args[0][2], {'seat': 21, 'no': 2, 'status': 'finished', 'totalMs': 364799, 'penaltyMs': 36000})
        self.assertIn('MAIN MENU', self.p.armed_line()[0])
        n = a.api.party_act.call_count
        self.p.watch_run(t, types.SimpleNamespace(state='finished'), ['finished'])
        self.p.on_result({'challengeId': cid, 'status': 'finished', 'totalMs': 200000})
        self.assertEqual(a.api.party_act.call_count, n, 'a second go is nobody\'s')


class Official(Case):
    def anna(self):
        return self.p.party['official']['seats'][1]

    def test_a_daily_from_a_seat_and_let_go_once_it_is_over(self):
        self.p.party = official()
        page = self.page()
        self.assertIn('party.drive:21', page)
        self.assertIn('party.drive:20', page, 'the host\'s own needs no phone')
        self.assertNotIn('party.drive:22', page, 'a guest has no account')
        ig_party.click(self.ig, 'drive', '21')
        self.a.drive_click.assert_not_called()       # (asked first: are they at the wheel)
        self.ig.ask.call_args[0][3]()
        self.a.drive_click.assert_called_once_with(1, confirm=False)
        self.assertEqual((self.a.api.seat['id'], who.driver(self.a)), ('21', ANNA))
        j = types.SimpleNamespace(state='running')
        self.a.dailies = {1: {'judge': j}}
        self.p.tick(100)
        party.release(self.a)
        self.assertIsNotNone(self.a.api.seat, 'never during a run')
        j.state = 'finished'
        r = who.stamp(self.a, {'challengeId': 'x'})
        self.p.tick(101)
        self.p.tick(101 + party.RELEASE_S - 1)
        self.assertIsNotNone(self.a.api.seat)
        self.p.tick(101 + party.RELEASE_S)
        self.assertEqual((self.a.api.seat, self.p.turn), (None, None))
        self.assertEqual((r['driver'], r['seat'], r['host']), (ANNA, '21', HOST))
        self.assertEqual(who.driver(self.a), HOST, 'and what comes next is the host\'s own')

    def over(self, what='ss1', jo=True):
        """The host's SS1 just driven: Anna and Jo to come, the page up in the game's menus."""
        self.p.party = official(what, ready=False)
        seats = self.p.party['official']['seats']
        seats[0].update(driven=True, status='finished', totalMs=200000)
        seats.append({'seat': 23, 'name': 'Jo', 'steamId': '76561190000000003', 'ready': jo, 'driven': False, 'status': None, 'totalMs': None})
        ig = self.a.ingame_app = self.ig
        ig.shown, ig.tab, ig.dialog, ig.prep, ig._in_menus = True, 'live', None, None, lambda: True
        ig.mem('live')['mode'] = 'party'
        self.a._waiting_text = lambda: None
        self.a.api.party_mine.side_effect = lambda: {'party': self.p.party}
        self.p.turn = {'seat': 20, 'name': 'Me', 'what': what, 'ran': True, 'over_at': 0}
        self.p.tick(party.RELEASE_S)
        return ig

    def test_the_next_driver_takes_over_at_the_service_park(self):
        ig = self.over()
        self.assertEqual(self.p.after_line(), 'Stop, then MAIN MENU: Jo takes over at the Service Park')   # (READY before Anna, who is not)
        self.assertIn('Jo takes over', self.page())
        ig._in_menus = lambda: False                   # (still on the results screen)
        self.p.tick(50)
        self.p.tick(60)
        ig._in_menus = lambda: True
        self.a._waiting_text = lambda: 'the last time is still on its way'
        self.p.tick(61)
        self.p.tick(70)
        self.a.drive_click.assert_not_called()
        self.a._waiting_text = lambda: None
        self.p.tick(71)
        self.p.tick(71 + party.HAND_S - 1)
        self.a.drive_click.assert_not_called()
        self.p.tick(71 + party.HAND_S)
        self.a.drive_click.assert_called_once_with(1, confirm=False)
        self.assertEqual((self.a.api.seat['id'], self.p.turn['name'], self.p.hand), ('23', 'Jo', None))
        self.a._on_stage = lambda: False
        self.assertIsNone(ig_party.park(ig), 'not in the menus')
        ig._in_menus = lambda: False
        panel = json.dumps(ig_party.park(ig))
        for w in ('SS1', 'Jo', 'Change seats now', 'START STAGE'):
            self.assertIn(w, panel)
        self.a._on_stage = lambda: True
        self.assertIsNone(ig_party.park(ig), 'nor on the stage')

    def test_held_not_ready_or_another_page_nobody_is_sent_anywhere(self):
        ig = self.over()
        ig_party.click(ig, 'hold', None)
        self.p.tick(100)
        self.p.tick(200)
        ig = self.over(jo=False)                       # (nobody READY: the first who hasn't driven, named only)
        self.assertIn('Next: Anna', self.page())
        self.p.tick(300)
        self.p.tick(400)
        ig = self.over()
        ig.tab = 'daily'
        self.p.tick(500)
        self.p.tick(600)
        self.over('tt1')                               # (a time trial: as often as they like, nobody's turn is over)
        self.assertIsNone(self.p.hand)
        self.a.drive_click.assert_not_called()

    def test_the_last_driver_has_nobody_after_them(self):
        self.over()
        for s in self.p.party['official']['seats']:
            s['driven'] = True
        self.assertIsNone(self.p.after_line())
        self.p.tick(100)
        self.assertIsNone(self.p.hand)

    def test_the_host_s_own_go_is_nobody_s_seat(self):
        self.p.party = official('tt1')
        self.p.drive_official(self.p.party['official']['seats'][0])
        self.a.tt_drive.assert_called_once_with(1, confirm=False)
        self.assertIsNone(self.a.api.seat)

    def test_not_started_after_all(self):
        self.p.party = official()
        self.p.drive_official(self.anna())
        self.assertIn('party.cancel', self.page())
        ig_party.click(self.ig, 'cancel', None)
        self.assertEqual((self.a.api.seat, self.p.turn), (None, None))
        # a DRIVE of the host's own from DAILIES: not for Anna
        self.p.drive_official(self.anna())
        from acr_daily import ig_daily
        ig_daily.click(self.ig, 'drive', '1')
        self.assertIsNone(self.a.api.seat)

    def test_codriver_makes_the_driver_s_lobby(self):
        self.p.party = official('cp')
        self.a.copilot = mock.Mock()
        self.assertIn('secret', self.page())
        self.p.drive_official(self.anna())
        self.a.copilot.create.assert_called_once_with('driver', True)
        self.assertEqual(self.ig.tab if self.ig is self.a.ingame_app else self.a.ingame_app.tab, 'copilot')

    def test_a_stake_paid_on_the_phone_is_not_asked_for_here(self):
        x = types.SimpleNamespace(api=types.SimpleNamespace(seat=None, configured=True), s={'token': 't', 'steamId': HOST},
                                  credits={'enabled': True, 'signedIn': True, 'balance': 0}, dailies={2: {'ch': {'wager': {'stake': 100}, 'slot': 2}}})
        x._wager_entered = lambda ch: False
        self.assertTrue(app_mod.App._needs_stake(x, 2))
        self.assertEqual(app_mod.App._stake_offer(x, 2)[0], 'no', 'the host has no credits')
        x.api.seat = {'id': '21', 'steamId': ANNA}
        self.assertFalse(app_mod.App._needs_stake(x, 2))
        self.assertIsNone(app_mod.App._stake_offer(x, 2))


class Pages(Case):
    def test_the_banner_is_as_high_on_every_page(self):
        def banner(n):
            """The page's first picture: its height (a tile's with its frame)."""
            if isinstance(n, dict):
                if n.get('t') == 'img' and not str(n.get('src')).startswith('ue:car:'):
                    return n['h']
                n = n.get('c')
            for x in n if isinstance(n, list) else [n] if n else []:
                h = banner(x)
                if h:
                    return h + 6 if x.get('t') == 'btn' else h
        seen = {}

        def look(name, party_, **mem):
            self.ig.mem('party').clear()
            self.ig.mem('party').update(mem)
            self.p.party = party_
            seen[name] = banner(ig_party.page(self.ig))
        none = dict(official(), mode=None, official=None)
        look('start', None)
        look('pick', none)
        look('settings', none, view='rally')
        look('rally', rally())
        look('won', dict(rally(over=True, queue=[]), turn=None))
        for what in ig_party.EVENTS:
            look(what, official(what))
        self.assertEqual(set(seen.values()), {ig_party.HERO_H}, seen)

    def test_the_tiles_say_where_in_what_and_what_it_costs(self):
        ch = {'track': 'Wales Hafren South', 'stageName': 'Hafren South', 'rally': 'Wales', 'stageId': 'WelesS4HafrenSouthFullForward', 'car': 'Lancia Stratos HF'}
        self.a.dailies = {1: {'ch': ch}, 2: {'ch': dict(ch, car='Subaru Impreza S3', wager={'stake': 100})}}
        self.a.tt.update({1: {'ch': dict(ch, rally='Greece')}, 2: {'ch': dict(ch, fee=50)}})
        self.a.credits = {'enabled': True}
        self.p.party = dict(official(), mode=None, official=None)
        page = self.page()
        for w in ('Lancia Stratos HF', 'Subaru Impreza S3', 'STAKE 100', 'ENTRY 50', 'FREE', 'ue:stage:WelesS4HafrenSouthFullForward', 'TIME TRIAL 2', 'CODRIVER DAILY'):
            self.assertIn(w, page)
        self.p.party = official('ss2')
        page = self.page()
        for w in ('DAILY SS2', 'STAKE 100', 'Subaru Impreza S3'):
            self.assertIn(w, page)
        self.a.credits = {'enabled': False}
        self.assertNotIn('STAKE', self.page())

    def test_every_state_draws_and_its_buttons(self):
        self.assertIn('party.new', self.page())
        self.a.api.party_new.return_value = {'party': dict(official(), mode=None, official=None)}
        ig_party.click(self.ig, 'new', None)
        page = self.page()
        for w in ('party.setup', 'PARTY RALLY', 'OFFICIAL MODES', 'party.official:ss1', 'DAILY SS1', 'party.ok:30', 'qr2-', 'ABCD2345', 'GUEST', 'HOST'):
            self.assertIn(w, page)
        for w in ('party.rally', 'party.official:tt1'):      # (the rally's settings on their own page; no time trial here yet: no tile)
            self.assertNotIn(w, page)
        self.assertEqual(self.p.url(), 'https://acrdaily.com/p/ABCD2345')
        self.a.api.party_act.return_value = {'party': self.p.party}
        ig_party.text(self.ig, 'guest', ' Gran ')
        ig_party.click(self.ig, 'add', None)
        self.a.api.party_act.assert_called_with('ABCD2345', 'guest', {'name': 'Gran'})
        self.assertEqual(self.ig.mem('party')['guest'], '')
        ig_party.click(self.ig, 'setup', None)
        page = self.page()
        for w in ('party.rally', 'party.n:12', 'party.damage:fresh', 'party.owncar', 'party.back'):
            self.assertIn(w, page)
        self.assertNotIn('party.official:ss1', page)
        ig_party.click(self.ig, 'back', None)
        self.assertIn('party.official:ss1', self.page())
        ig_party.click(self.ig, 'setup', None)
        ig_party.click(self.ig, 'n', '8')
        ig_party.click(self.ig, 'onecar', None)
        ig_party.click(self.ig, 'pick', 'p0')
        ig_party.click(self.ig, 'damage', 'carry0')
        ig_party.click(self.ig, 'rally', None)
        self.a.api.party_act.assert_called_with('ABCD2345', 'rally', {'random': 8, 'car': 'CarId', 'damage': 'carry', 'repair': 0})
        self.a.api.party_act.side_effect = api_mod.ApiError('this party is full', 409)
        ig_party.click(self.ig, 'official', 'ss1')
        self.assertIn('this party is full', self.page())
        self.p.party = official('ss2')
        self.assertIn('DAILY SS2', self.page())
        ig_party.click(self.ig, 'again', None)
        self.p.party = official('ss2')                   # (the next answer of the server's: it still has the old one)
        self.assertIn('party.official:tt1' if 1 in self.a.tt else 'party.official:ss1', self.page())
        ig_party.click(self.ig, 'official', 'ss2')
        self.assertNotIn('party.official:ss1', self.page())
        self.p.party = rally(over=True, queue=[])
        self.p.party.pop('turn')
        self.assertIn('ME WINS', self.page())
        for kw in ({'driven': True, 'status': 'finished', 'totalMs': 200000}, {'driven': True, 'status': 'dnf'}, {'driven': True}, {'ready': False}):
            self.p.party = official(**kw)
            self.page()
        self.a.api.party_act.side_effect = None
        self.a.api.party_act.return_value = {'party': {'state': 'over'}}
        self.p.end()
        self.assertIn('party.new', self.page())


if __name__ == '__main__':
    unittest.main()
