"""MULTIPLAYER in the game (ig_ranked.py's two tabs, the user, 4 Dec 2026): CUSTOM (ig_custom.py) lists the players' own
events, registers as the driver or a crew's co-driver (a private one with its code), pairs the crews, and puts a crew's
co-driver in their driver's car with the stage's notes (customcrew.py)."""
import types
import unittest
from unittest import mock

from acr_daily import customcrew, ig_custom, ig_ranked
from tests.test_ig_ranked import NOW, app, ids, ig_of, walk, words

STARTS = NOW + 2 * 3600000
SOLO = {'id': 4, 'key': 'cu4', 'name': 'Friday Night Gravel', 'owner': {'steamId': '9', 'name': 'Zed'}, 'starts': STARTS,
        'signupOpens': NOW - 3600000, 'phase': 'signup', 'rally': 'Greece', 'stages': 3, 'car': None, 'carClass': 'Rally2',
        'cars': ['Skoda Fabia RS Rally2', 'Citroen C3 Rally2'], 'crew': False, 'public': True, 'maxDrivers': 20,
        'signups': 5, 'myRole': None}
CREW = dict(SOLO, id=5, key='cu5', name='Crew Night', crew=True, public=False, signups=2)
KEY = ('cu5', STARTS)


def custom_app(found=(), data=None, me=None):
    a = app([], dict(data or {}), me)
    a.api = mock.Mock()
    a.api.site = 'https://acr.example'             # (a property of api.Api, as there: calling it failed in the game)
    a.api.configured = False                       # (no list fetched: the test gives it)
    a.root = types.SimpleNamespace(after=lambda _ms, fn, *x: fn(*x))
    a._lr_set_session = lambda key, r, msg: a.lr_data.__setitem__(key, r)
    st = ig_custom.state(a)
    st['list'] = {'upcoming': [SOLO, CREW], 'recent': []}
    for e in found:
        st['found'][e['key']] = e
    return a


def crew_view(role=None, paired=False, asked_me=(), phase='signup', **more):
    v = {'phase': phase, 'me': {'signedUp': role == 'driver'}, 'entrants': [], 'starts': STARTS, 'firstStart': STARTS,
         'crew': {'role': role, 'paired': paired, 'partner': {'steamId': '7', 'name': 'Dee'} if paired else None,
                  'askedMe': list(asked_me), 'drivers': [{'steamId': '7', 'name': 'Dee', 'asked': None}],
                  'codrivers': [{'steamId': '8', 'name': 'Cody', 'asked': None}], 'crews': [], 'signal': None}}
    v['crew'].update(more)
    return v


class Tabs(unittest.TestCase):
    def test_codriver_tab_holds_casual(self):
        # (11 Dec 2026: CODRIVER's casual lobbies next to RANKED and CUSTOM)
        a = custom_app()
        a.casual = mock.Mock()
        ig = ig_of(a)
        self.assertIn('live.mode:codriver', ids(ig_ranked.page(ig)))
        with mock.patch('acr_daily.ig_casual.page', return_value={'t': 'txt', 's': 'CASUAL LOBBIES'}) as pg:
            ig_ranked.click(ig, 'mode', 'codriver')
            self.assertIn('CASUAL LOBBIES', words(ig_ranked.page(ig)))
            pg.assert_called()
        a.casual.refresh.assert_called_with(force=True)

    def test_multiplayer_with_ranked_and_custom(self):
        a = custom_app()
        ig = ig_of(a)
        tree = ig_ranked.page(ig)
        self.assertIn('MULTIPLAYER', words(tree))
        self.assertIn('live.mode:custom', ids(tree))
        ig_ranked.click(ig, 'mode', 'custom')
        tree = ig_ranked.page(ig)
        w = words(tree)
        self.assertIn('FRIDAY NIGHT GRAVEL', w)
        self.assertIn('CREW NIGHT', w)
        self.assertIn('https://acr.example/custom', w)                       # (api.Api.site: a property)
        self.assertIn('live.cu_reg:cu4|%d|driver' % STARTS, ids(tree))
        self.assertIn('live.cu_reg:cu5|%d|codriver' % STARTS, ids(tree))     # (a crew event: as the co-driver too)
        self.assertNotIn('live.cu_reg:cu4|%d|codriver' % STARTS, ids(tree))
        self.assertIn('live.cu_cars:cu4', ids(tree))                           # (a class: the car to pick)
        self.assertNotIn('live.page:series', ids(tree))                        # (RANKED's own tabs: on RANKED only)

    def test_several_countries_and_classes_on_the_card_and_each_class_its_results(self):
        from acr_daily import liverally
        e = dict(SOLO, carClass='H1', carClasses=['H1', 'Rally2/R5'], places=['Wales', 'Greece'])
        f = ig_custom._facts(e)
        self.assertIn('Wales', f)
        self.assertIn('Greece', f)
        self.assertIn('H1, Rally2/R5', f)
        v = {'event': {'stages': [{'no': 1}], 'carClasses': ['H1', 'Rally2/R5']},
             'standings': [{'rank': 1, 'clsRank': 1, 'cls': 'Rally2/R5', 'status': 'finished', 'totalMs': 60000, 'name': 'A'},
                           {'rank': 2, 'clsRank': 1, 'cls': 'H1', 'status': 'finished', 'totalMs': 70000, 'gapMs': 10000,
                            'name': 'B'}]}
        rows = liverally.results_rows(v)
        self.assertEqual([(x['cls'], x['clsPos'], x['clsGap']) for x in rows], [('Rally2/R5', '1', ''), ('H1', '1', '')])
        self.assertEqual(liverally.classes_of(v), ['H1', 'Rally2/R5'])
        self.assertEqual(liverally.classes_of({'event': {'carClasses': ['H1']}}), [])

    def test_a_server_without_custom_events_shows_none_not_an_error(self):
        a = custom_app()
        st = ig_custom.state(a)
        st['list'], st['msg'] = None, 'not found'
        ig = ig_of(a)
        ig_ranked.click(ig, 'mode', 'custom')
        w = words(ig_ranked.page(ig))
        self.assertIn('No custom events yet. You can create one on the website.', w)
        self.assertNotIn('not found', w)

    def test_register_sends_the_role_car_and_a_private_ones_code(self):
        a = custom_app()
        ig = ig_of(a)
        ig_custom.state(a)['codes']['cu5'] = 'ABCD12'
        a.api.live_custom.return_value = crew_view(role='codriver')
        with mock.patch.object(ig_custom.threading, 'Thread') as th:
            th.side_effect = lambda target, **k: types.SimpleNamespace(start=target)
            ig_ranked.click(ig, 'cu_reg', 'cu5|%d|codriver' % STARTS)
        a.api.live_custom.assert_called_once_with('cu5', STARTS, 'signup',
                                                  {'role': 'codriver', 'car': 'Skoda Fabia RS Rally2', 'code': 'ABCD12'})
        self.assertEqual(ig.mem('live')['cu'], KEY)                              # (its page open)


class Busy(unittest.TestCase):
    """REGISTER with the server busy: its button off while it runs, registered after all is no error, else one sentence."""
    def register(self, error, then):
        from acr_daily.api import ApiError
        a = custom_app(data={('cu4', STARTS): {'phase': 'signup', 'me': {'signedUp': False}, 'entrants': [], 'starts': STARTS}})
        seen = []
        ig = ig_of(a)
        ig.say = mock.Mock()
        m = ig.mem('live')
        ig_ranked._mem(ig)
        m['mode'] = 'custom'

        def custom(*_a):
            tree = ig_ranked.page(ig)
            seen.append(('PLEASE WAIT…' in words(tree), [x for x in ids(tree) if 'cu_reg:cu4' in x]))
            ig_ranked.click(ig, 'cu_reg', 'cu4|%d|driver' % STARTS)           # (pressed again: nothing)
            raise ApiError(*error)
        a.api.live_custom.side_effect = custom
        a.api.live_session.side_effect = [then]
        with mock.patch.object(ig_custom.threading, 'Thread') as th:
            th.side_effect = lambda target, **k: types.SimpleNamespace(start=target)
            ig_ranked.click(ig, 'cu_reg', 'cu4|%d|driver' % STARTS)
        self.assertEqual(seen, [(True, [])])
        self.assertEqual(a._lr_signing, set())
        a.api.live_session.assert_called_once_with('cu4', STARTS, again=True)
        return [c.args[1] for c in ig.say.call_args_list]

    def test_in_after_all_or_one_sentence(self):
        from acr_daily.api import ApiError
        view = lambda role: {'phase': 'signup', 'starts': STARTS, 'entrants': [], 'me': {'signedUp': role == 'driver'},   # noqa: E731
                             'crew': {'role': role}}
        self.assertEqual(self.register(('server error', 500), view('driver')), [])
        self.assertEqual(self.register(('server error', 500), view('codriver')), [])
        self.assertEqual(self.register(('server error', 500), view(None)),
                         [["You aren't registered yet: the server is busy. Try again in a moment."]])
        self.assertEqual(self.register(('server error', 500), ApiError('busy', 503)), [['The server is busy. Try again in a moment.']])
        self.assertEqual(self.register(('the event is full', 409), view(None)), [['the event is full']])


class Details(unittest.TestCase):
    def test_its_page_has_the_car_to_register_with_and_registers_with_the_one_picked(self):
        # (6 Dec 2026: a two-class event registered from its page went in the first car: its REGISTER had no CAR)
        key = ('cu4', STARTS)
        a = custom_app(data={key: {'phase': 'signup', 'me': {'signedUp': False}, 'entrants': [], 'starts': STARTS}})
        ig = ig_of(a)
        m = ig.mem('live')
        ig_ranked._mem(ig)
        m['mode'], m['cu'] = 'custom', key
        tree = ig_ranked.page(ig)
        self.assertIn('live.cu_cars:cu4', ids(tree))
        self.assertIn('live.cu_reg:cu4|%d|driver' % STARTS, ids(tree))
        ig_ranked.click(ig, 'cu_cars', 'cu4')
        self.assertIn('live.cu_car:cu4|1', ids(ig_ranked.page(ig)))
        ig_ranked.click(ig, 'cu_car', 'cu4|1')
        a.api.live_custom.return_value = {'phase': 'signup', 'me': {'signedUp': True}}
        with mock.patch.object(ig_custom.threading, 'Thread') as th:
            th.side_effect = lambda target, **k: types.SimpleNamespace(start=target)
            ig_ranked.click(ig, 'cu_reg', 'cu4|%d|driver' % STARTS)
        a.api.live_custom.assert_called_once_with('cu4', STARTS, 'signup', {'role': 'driver', 'car': 'Citroen C3 Rally2'})


class Crews(unittest.TestCase):
    def page(self, v):
        a = custom_app(data={KEY: v})
        ig = ig_of(a)
        m = ig.mem('live')
        ig_ranked._mem(ig)
        m['mode'], m['cu'] = 'custom', KEY
        return ig_ranked.page(ig)

    def test_not_in_it_both_ways_to_register(self):
        tree = self.page(crew_view())
        self.assertIn('live.cu_reg:cu5|%d|driver' % STARTS, ids(tree))
        self.assertIn('live.cu_reg:cu5|%d|codriver' % STARTS, ids(tree))

    def test_a_driver_asks_a_codriver_and_answers_who_asked(self):
        tree = self.page(crew_view(role='driver', asked_me=[{'steamId': '8', 'name': 'Cody'}]))
        got = ids(tree)
        self.assertIn('live.cu_ask:cu5|%d|8' % STARTS, got)
        self.assertNotIn('live.cu_ask:cu5|%d|7' % STARTS, got)                 # (a driver asks co-drivers only)
        self.assertIn('live.cu_yes:cu5|%d|8' % STARTS, got)
        self.assertIn('live.cu_no:cu5|%d|8' % STARTS, got)

    def test_asked_already_says_so(self):
        v = crew_view(role='driver')
        v['crew']['drivers'] = [{'steamId': '1', 'name': 'Me', 'asked': '8'}]
        tree = self.page(v)
        self.assertNotIn('live.cu_ask:cu5|%d|8' % STARTS, ids(tree))
        self.assertIn('ASKED', words(tree))

    def test_a_driver_without_a_codriver_drives_alone_and_has_a_phone_qr(self):
        # (4 Dec 2026: drivers without a co-driver start, alone; a co-driver on a phone reads from their private link)
        v = crew_view(role='driver', notesUrl='/n/abcdefghijkl')
        tree = self.page(v)
        self.assertIn('you drive alone', words(tree))
        self.assertIn('CO-DRIVER ON A PHONE', words(tree))
        self.assertIn('acrdaily.com/n/abcdefghijkl', words(tree))
        self.assertTrue(any(n.get('t') == 'img' and 'qr2-' in str(n.get('src') or n.get('path') or n.get('s') or '')
                            for n in walk(tree)))
        self.assertNotIn('CO-DRIVER ON A PHONE', words(self.page(crew_view(role='codriver', notesUrl='/n/abcdefghijkl'))))

    def test_a_crew_can_leave_before_the_start(self):
        tree = self.page(crew_view(role='codriver', paired=True))
        self.assertIn('live.cu_unpair:cu5|%d' % STARTS, ids(tree))
        self.assertIn('You co-drive for Dee.', words(tree))

    def test_codrive_the_drivers_next_stage_with_its_notes(self):
        v = crew_view(role='codriver', paired=True, phase='running',
                      driverNext={'no': 1, 'state': 'turn'}, driverEntry={'status': 'running', 'done': 1},
                      stages=[{'no': 1, 'notes': [{'n': 1, 'at': 0, 'text': 'left 4'}]},
                              {'no': 2, 'notes': [{'n': 1, 'at': 0, 'text': 'right 6'}]}])
        v['event'] = {'id': 99, 'stages': [{'no': 1, 'name': 'A'}, {'no': 2, 'name': 'B'}]}
        v['queues'] = [[], []]
        tree = self.page(v)
        self.assertIn('live.cu_codrive:cu5|%d|2' % STARTS, ids(tree))
        a = custom_app(data={KEY: v})
        ig = ig_of(a)
        from acr_daily import ig_rtv, ig_tv, ig_watch
        with mock.patch.object(ig_watch, 'start_ranked') as go, mock.patch.object(ig_tv, 'stop'), \
                mock.patch.object(ig_rtv, 'stop'):
            ig_ranked._mem(ig)
            ig_ranked.click(ig, 'cu_codrive', 'cu5|%d|2' % STARTS)
        go.assert_called_once_with(ig, KEY, 2, crew={'driver': '7', 'notes': [{'n': 1, 'at': 0, 'text': 'right 6'}]})

    def test_the_stage_to_codrive(self):
        self.assertEqual(ig_custom.codrive_stage({'driverNext': {'no': 0}}), 1)
        self.assertEqual(ig_custom.codrive_stage({'driverEntry': {'done': 1}, 'stages': [1, 2, 3]}), 2)
        self.assertIsNone(ig_custom.codrive_stage({'driverEntry': {'status': 'finished', 'done': 3}, 'stages': [1, 2, 3]}))


class CoDriverNotes(unittest.TestCase):
    def test_the_crew_owns_the_notes_while_watching_its_driver(self):
        a = types.SimpleNamespace(s={}, watch=types.SimpleNamespace(on=True, event={'crew': {'driver': '7'}}))
        c = customcrew.begin(a, KEY, 2, {'driver': '7', 'notes': [{'n': 1, 'at': 0, 'text': 'a'}, {'n': 2, 'at': 50, 'text': 'b'}]})
        self.assertIs(customcrew.owner(a), c)
        self.assertEqual(c.role(), 'codriver')
        self.assertTrue(c.key('down'))
        self.assertEqual(c.cursor, 1)
        a.watch.on = False
        self.assertIsNone(customcrew.owner(a))
        a.custom_crew = mock.Mock()                    # (anything else: not a crew)
        a.watch.on = True
        self.assertIsNone(customcrew.owner(a))


class CrewVoiceAndCodriverOff(unittest.TestCase):
    """The gaps of 4 Dec 2026: the crew's voice, the game's own co-driver kept off, the co-driver told of the turn."""

    def app(self, sid='7', following=None):
        a = types.SimpleNamespace(s={'steamId': sid}, api=mock.Mock(), watch=types.SimpleNamespace(on=False, event=None),
                                  sub_l=mock.Mock(), _notify=mock.Mock(), ghostcars=None)
        a._lr_following = lambda: following
        return a

    def view(self, role, phase='running', **crew):
        v = crew_view(role=role, paired=True, phase=phase, **crew)
        v['crew']['partner'] = {'steamId': '8' if role == 'driver' else '7', 'name': 'Cody' if role == 'driver' else 'Dee'}
        v['now'] = STARTS + 60000 if phase == 'running' else STARTS - 3600000
        v['event'] = {'name': 'Crew Night'}
        return v

    def test_both_apps_share_one_crew_room_and_the_link_starts_while_it_runs(self):
        made = []
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: made.append(c)):
            d, c = self.app('7'), self.app('8')
            customcrew.sync(d, KEY, self.view('driver'))
            customcrew.sync(c, KEY, self.view('codriver'))
        self.assertEqual(len(made), 2)
        self.assertEqual(d.custom_crew.crew_room(), c.custom_crew.crew_room())
        self.assertRegex(d.custom_crew.crew_room(), r'^cp:[0-9]{1,12}$')         # (relay.py CREW_ROOM)
        self.assertIsNone(d.custom_crew.room())                                   # (the ghost cars stay in the session's)
        self.assertEqual(customcrew.key_of(c), KEY)

    def test_not_an_hour_before_nor_after_the_results(self):
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: None):
            a = self.app('7')
            customcrew.sync(a, KEY, self.view('driver', phase='signup'))
            self.assertIsNone(getattr(a, 'custom_crew', None))
            customcrew.sync(a, KEY, self.view('driver'))
            self.assertIsNotNone(a.custom_crew)
            over = self.view('driver')
            over['resultsOut'] = True
            customcrew.sync(a, KEY, over)
            self.assertIsNone(a.custom_crew)

    def test_the_games_codriver_kept_off_on_the_crews_stages_only(self):
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: None):
            a = self.app('7')
            customcrew.sync(a, KEY, self.view('driver'))
            self.assertFalse(a.custom_crew.mod_on())
            a._lr_following = lambda: KEY
            self.assertTrue(a.custom_crew.mod_on())
            c = self.app('8')
            customcrew.sync(c, KEY, self.view('codriver'))
            self.assertFalse(c.custom_crew.mod_on())
            c.watch = types.SimpleNamespace(on=True, event={'crew': {'driver': '7'}})
            self.assertTrue(c.custom_crew.mod_on())                               # (co-driving: their game's off too)

    def test_the_partners_link_details_go_to_the_link_and_mine_to_the_server(self):
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: None):
            a = self.app('8')
            customcrew.sync(a, KEY, self.view('codriver'))
            cr = a.custom_crew
            cr.crew = mock.Mock()
            customcrew.sync(a, KEY, self.view('codriver', signal='{"x":1}'))
            cr.crew.signals.assert_called_once_with({'7': '{"x":1}'})
            cr._publish(None, '7', '{"ip":"1.2.3.4"}')
            a.api.live_custom.assert_called_once_with('cu5', STARTS, 'signal', {'signal': {'ip': '1.2.3.4'}})

    def test_the_codriver_told_once_of_the_drivers_turn(self):
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: None):
            a = self.app('8')
            v = self.view('codriver', driverNext={'no': 1, 'state': 'turn'})
            customcrew.sync(a, KEY, v)
            customcrew.sync(a, KEY, v)
        self.assertEqual(a._notify.call_count, 1)
        self.assertIn('SS2', a._notify.call_args[0][2])


class Alone(unittest.TestCase):
    """4 Dec 2026: a crew event's driver without a co-driver drives alone (the game's own co-driver kept off, no link);
    the lists and results write each crew as 'Driver / Co-driver' (the user: "this is a team competition")."""

    def test_a_driver_alone_keeps_the_games_codriver_off_with_no_link(self):
        made = []
        with mock.patch.object(customcrew.CustomCrew, 'start_link', lambda c: made.append(c)):
            a = CrewVoiceAndCodriverOff.app(None, '7', following=KEY)
            v = crew_view(role='driver', phase='running')
            v['now'] = STARTS + 60000
            customcrew.sync(a, KEY, v)
            self.assertEqual(made, [])
            self.assertTrue(a.custom_crew.mod_on())
            self.assertEqual(a.custom_crew.mate.get('steamId'), None)
            # paired later: the crew made again, with its link
            customcrew.sync(a, KEY, CrewVoiceAndCodriverOff.view(None, 'driver'))
            self.assertEqual(len(made), 1)
            self.assertEqual(a.custom_crew.mate.get('steamId'), '8')
        # a co-driver alone (never paired) has nothing on
        b = CrewVoiceAndCodriverOff.app(None, '9')
        customcrew.sync(b, KEY, dict(crew_view(role='codriver', phase='running'), now=STARTS + 60000))
        self.assertIsNone(getattr(b, 'custom_crew', None))

    def test_the_lists_and_results_name_the_crew(self):
        from acr_daily import liverally
        v = {'custom': {'crew': True}, 'eventId': 3, 'event': {'stages': [{'no': 1}]},
             'queues': [[{'name': 'Ben', 'codriver': {'name': 'Dan'}, 'state': 'turn'}, {'name': 'Cat', 'state': 'waiting'}]],
             'standings': [{'name': 'Ben', 'codriver': {'name': 'Dan'}, 'status': 'finished', 'totalMs': 61000, 'rank': 1},
                           {'name': 'Cat', 'codriver': None, 'status': 'dnf'}]}
        self.assertEqual([r[1] for r in liverally.queue_rows(v, 0)], ['Ben / Dan', 'Cat · alone'])
        self.assertEqual([r[1] for r in liverally.standings_rows(v)], ['Ben / Dan', 'Cat · alone'])
        self.assertEqual([r['name'] for r in liverally.results_rows(v)], ['Ben / Dan', 'Cat · alone'])
        self.assertEqual(customcrew.crew_name({'name': 'Cat'}, {'custom': {'crew': True}}), 'Cat · no co-driver yet')
        self.assertEqual(customcrew.crew_name({'name': 'Cat', 'codriver': {'name': 'X'}}, {'custom': {'crew': False}}), 'Cat')


class Code(unittest.TestCase):
    def test_a_private_event_found_by_its_code_opens(self):
        a = custom_app()
        a.api.custom_by_code.return_value = {'id': 6, 'starts': STARTS, 'code': 'XY12ZZ'}
        a.api.custom_event.return_value = dict(SOLO, id=6, key='cu6', name='Secret', public=False)
        ig = ig_of(a)
        m = ig_ranked._mem(ig)
        ig_ranked.text(ig, 'cu_code', 'xy12zz')
        with mock.patch.object(ig_custom.threading, 'Thread') as th:
            th.side_effect = lambda target, **k: types.SimpleNamespace(start=target)
            ig_ranked.click(ig, 'cu_find', None)
        a.api.custom_event.assert_called_once_with(6, 'XY12ZZ')
        self.assertEqual(m['cu'], ('cu6', STARTS))
        self.assertEqual(ig_custom.state(a)['codes']['cu6'], 'XY12ZZ')
        self.assertIn(('cu6', STARTS), a.polled)


class WatchTv(unittest.TestCase):
    """WATCH TV on a custom event under way (the user, 6 Dec 2026): RANKED TV on it; a private one by its code."""
    def running(self, **more):
        v = {'phase': 'running', 'me': {'signedUp': False}, 'entrants': [], 'starts': STARTS, 'firstStart': STARTS,
             'event': {'id': 99, 'stages': [{'no': 1, 'name': 'A'}, {'no': 2, 'name': 'B'}, {'no': 3, 'name': 'C'}]},
             'queues': [[{'steamId': '7', 'state': 'done'}], [{'steamId': '8', 'state': 'driving'}], []]}
        v.update(more)
        return v

    def page(self, v, key=('cu4', STARTS), e=None):
        a = custom_app(data={key: v})
        if e is not None:
            ig_custom.state(a)['list'] = {'upcoming': [e], 'recent': []}
        ig = ig_of(a)
        m = ig_ranked._mem(ig)
        m['mode'] = 'custom'
        return a, ig, m

    def test_the_card_and_its_page_have_watch_tv_and_it_starts_ranked_tv_on_the_busiest_stage(self):
        key = ('cu4', STARTS)
        a, ig, m = self.page(self.running(), e=dict(SOLO, phase='running'))
        self.assertIn('live.cu_tv:cu4|%d' % STARTS, ids(ig_ranked.page(ig)))          # (the card)
        m['cu'] = key
        tree = ig_ranked.page(ig)
        self.assertIn('live.cu_tv:cu4|%d' % STARTS, ids(tree))                        # (its page)
        self.assertIn('WATCH TV', words(tree))
        from acr_daily import ig_rtv
        with mock.patch.object(ig_rtv, 'start') as go:
            ig_ranked.click(ig, 'cu_tv', 'cu4|%d' % STARTS)
        go.assert_called_once_with(ig, key, 2)

    def test_not_before_the_start_nor_once_the_results_are_out(self):
        a, ig, m = self.page({'phase': 'signup', 'me': {}, 'entrants': [], 'starts': STARTS}, e=SOLO)
        self.assertNotIn('live.cu_tv:cu4|%d' % STARTS, ids(ig_ranked.page(ig)))
        a, ig, m = self.page(self.running(resultsOut=True))
        m['cu'] = ('cu4', STARTS)
        self.assertNotIn('live.cu_tv:cu4|%d' % STARTS, ids(ig_ranked.page(ig)))

    def test_a_private_one_without_its_code_is_locked(self):
        a, ig, m = self.page({'phase': 'running', 'locked': True, 'entrants': [], 'queues': [], 'standings': [], 'me': {}},
                             key=KEY)
        m['cu'] = KEY
        tree = ig_ranked.page(ig)
        self.assertIn('A private event: type its code', words(tree))
        self.assertNotIn('live.cu_tv:cu5|%d' % STARTS, ids(tree))
        from acr_daily import ig_rtv
        m['cu'] = None
        with mock.patch.object(ig_rtv, 'start') as go:
            ig_ranked.click(ig, 'cu_tv', 'cu5|%d' % STARTS)
        go.assert_not_called()
        self.assertEqual(m['cu'], KEY)                       # (its page, to type the code)
        self.assertIn(KEY, a.polled)

    def test_the_stage_tv_starts_on(self):
        stages = {'stages': [1, 2, 3]}
        self.assertIsNone(ig_custom.tv_stage({}))
        self.assertEqual(ig_custom.tv_stage({'event': stages, 'queues': [[], [{'state': 'waiting'}], [{'state': 'driving'}]]}), 3)
        self.assertEqual(ig_custom.tv_stage({'event': stages, 'queues': [[{'state': 'done'}], [{'state': 'turn'}], []]}), 2)
        self.assertEqual(ig_custom.tv_stage({'event': stages, 'queues': []}), 1)


if __name__ == '__main__':
    unittest.main()
