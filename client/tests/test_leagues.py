"""League events in the app: what DRIVE does with the game's save (set up, resume, set aside, put back), results still
waiting to be sent, and the app following a driver through an event's stages (on made-up saves laid out as the
game's, test_rallyweekend.fake_save)."""
import contextlib
import json
import os
import struct
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import leagues, leagueui, rallyweekend as rw, saveslot, waiting  # noqa: E402
from acr_daily.app import App  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402
from test_rallyweekend import THREE_DAYS, entry, fake_save, run  # noqa: E402

CAR = {'name': 'Hyundai i20 N Rally2', 'id': 'HyundaiI20NRally2', 'cls': 'Rally2/R5', 'aliases': ['Hyundai i20 N Rally2']}
ROUTE = [[0.0, float(z)] for z in range(0, 2000, 20)]


def event(eid, stage_ids, entry=None, days=None):
    """An event as the server sends it (/api/me/events), on Wales stages."""
    days = days or [0] * len(stage_ids)
    stages = [{'no': k + 1, 'day': d + 1, 'service': k == 0 or d != days[k - 1], 'track': 'Wales %d' % k, 'stageId': sid,
               'name': 'Stage %d' % (k + 1), 'lengthM': 2000, 'weather': 'Clear', 'weatherLabel': 'Clear',
               'weatherGame': 'WT_CLEAR', 'time': '%02d:00' % (8 + k), 'startSeconds': (8 + k) * 3600}
              for k, (sid, d) in enumerate(zip(stage_ids, days))]
    return {'id': eid, 'name': 'Round %d' % eid, 'league': 'Test', 'rally': 'Wales', 'car': CAR['name'], 'carClass': None,
            'cars': [CAR], 'rules': {'damageIntensity': 'severe'}, 'stages': stages, 'days': days[-1] + 1,
            'status': 'open', 'opens': 0, 'closes': 9e12, 'entry': entry}


A_IDS = [s[1] for s in THREE_DAYS]
A_DAYS = [s[0] for s in THREE_DAYS]
B_IDS = ['WelesS4HafrenSouthFullReverse', 'WelesS3HafrenNorthFullForward']


def running(done):
    return {'status': 'running', 'done': done, 'totalMs': 1000 * done, 'car': CAR['name'], 'reason': ''}


_saved_at = [0]


@contextlib.contextmanager
def saving(path):
    """The game's save written, by its time some seconds ago and each one later than the last: two in one tick of the PC's clock were
    one to SaveWatch, and one a hair ahead of time.time()'s coarser clock was "just written" and not read. Half the runs of these
    tests failed for it (30 Dec 2026)."""
    with open(path, 'wb') as f:
        yield f
    _saved_at[0] = max(_saved_at[0] + 10 ** 7, time.time_ns() - 5 * 10 ** 9)
    os.utime(path, ns=(_saved_at[0], _saved_at[0]))


class TempDirs(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        for name, value in (('PARK_DIR', os.path.join(d, 'league-rallies')), ('PENDING', os.path.join(d, 'pending.json')),
                            ('CARS_DIR', os.path.join(d, 'league-cars'))):
            p = mock.patch.object(leagues, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch('acr_daily.settings.DIR', d)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.saveslot.SETTLE_S', 0)               # (the save written here is read at once)
        p.start()
        self.addCleanup(p.stop)


class Plan(TempDirs):
    def test_the_itinerary_as_the_game_takes_it(self):
        ev = event(1, A_IDS, days=A_DAYS)
        cal = leagues.calendar(ev)
        self.assertEqual([(c['day'], c['service']) for c in cal], [(0, True), (0, False), (0, False), (1, True), (1, False),
                                                                    (2, True)])
        self.assertEqual(rw.check_itinerary(cal), 'WalesWeekendLong')
        self.assertTrue(leagues.same_calendar(rw.read_weekend(fake_save(THREE_DAYS))['stages'], ev))
        self.assertFalse(leagues.same_calendar(rw.read_weekend(fake_save(THREE_DAYS))['stages'], event(2, B_IDS)))

    def test_not_started_sets_the_rally_up(self):
        ev = event(2, B_IDS)
        b = fake_save(THREE_DAYS)
        self.assertEqual(leagues.plan(ev, b), ('setup', None))
        new = leagues.apply_plan(ev, CAR, 'setup', None, b)
        w = rw.read_weekend(new)
        self.assertTrue(leagues.same_calendar(w['stages'], ev))
        self.assertEqual((w['intensity'], saveslot.read_setup(new)['car'][1]), (2, b'HyundaiI20NRally2'))
        # its rally begun in the game as set up, no stage driven yet: just start the game
        ev0 = dict(ev, rules={})                                       # (what fake_save() holds)
        as_set = [(s['day'] - 1, s['stageId'], s['startSeconds'], 'ServiceParkDefault' if s['service'] else 'NoZone')
                  for s in ev0['stages']]
        self.assertEqual(leagues.plan(ev0, fake_save(as_set, done=0)), ('resume', 0))
        # ...but with stages driven without the app (they can't count), or set up otherwise in the game's menus: thrown
        # away and set up again
        driven = fake_save([(0, s, 28800, 'ServiceParkDefault') for s in B_IDS], done=1)
        self.assertEqual(leagues.plan(ev, driven), ('reset', None))
        fresh = leagues.apply_plan(ev, CAR, 'reset', None, driven)
        self.assertIsNone(rw.progress(fresh))
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(fresh), ev), [])

    def test_a_driver_who_never_started_a_rally_weekend(self):
        ev = event(2, B_IDS)
        b = fake_save(THREE_DAYS, rally=False)          # only Single Rally Stages driven: no Rally Weekend settings yet
        self.assertEqual(leagues.plan(ev, b), ('setup', None))
        new = leagues.apply_plan(ev, CAR, 'setup', None, b)
        self.assertTrue(leagues.same_calendar(rw.read_weekend(new)['stages'], ev))
        self.assertEqual(saveslot.read_setup(new)['car'][1], CAR['id'].encode())

    def test_a_started_event_resumes_where_the_entry_is(self):
        ev = event(1, A_IDS, running(2), A_DAYS)
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS, done=2)), ('resume', 2))
        self.assertIsNone(leagues.apply_plan(ev, CAR, 'resume', 2, fake_save(THREE_DAYS, done=2)))
        with self.assertRaisesRegex(leagues.Gone, 'without ACR Daily'):
            leagues.plan(ev, fake_save(THREE_DAYS, done=3))
        # with the event's retirement rule, SS3 driven without the app counts as retired, and the entry goes on
        ruled = dict(ev, rules=dict(ev['rules'], retire=5))
        self.assertEqual(leagues.plan(ruled, fake_save(THREE_DAYS, done=3)), ('missed', 3))
        self.assertIsNone(leagues.apply_plan(ruled, CAR, 'missed', 3, fake_save(THREE_DAYS, done=3)))
        # the game took its rally back (quit away from a service park, a crash; 13 Nov 2026, event 8): resumed where
        # the game is, the counted stages driven again for nothing; dropped altogether: set up afresh (from 0.1.5)
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS, done=1)), ('resume', 1))
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS)), ('setup', None))

    def test_the_games_own_save_on_the_results_screen_puts_the_rally_back(self):
        # the mod's NEXT STAGE save on SS2's results screen (stopsave.lua, 29 Nov 2026), kept with SS2's car
        import base64
        ev = event(1, A_IDS, running(2), A_DAYS)
        done, value = rw.rally_entry(fake_save(THREE_DAYS, done=2))
        self.assertEqual(done, 2)
        self.assertIsNone(rw.rally_entry(fake_save(THREE_DAYS)))
        whole = {'v': 1, 'at': 1, 'car': {'CarDamage': {}}, 'game': {'done': 2, 'entry': base64.b64encode(value).decode()}}
        self.assertTrue(leagues.keep_car(1, 1, whole))
        # the game dropped its rally, or holds it with fewer stages done: put back where the entry is, car and all
        for b in (fake_save(THREE_DAYS), fake_save(THREE_DAYS, done=1)):
            self.assertEqual(leagues.plan(ev, b), ('restore', 2))
            out = leagues.apply_plan(ev, CAR, 'restore', 2, b)
            self.assertEqual(leagues.rally_state(out, ev)[0], 'this')
            self.assertEqual(leagues.rally_state(out, ev)[1]['done'], 2)
            self.assertEqual(rw.rally_entry(out), (2, value))
        self.assertEqual(leagues.rally_from(ev, 'restore', 2, 2), 2)
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS, done=2)), ('resume', 2))   # (the game has it: as is)
        # not on this PC (another PC, a reinstall): the server's copy, sent with SS2
        os.remove(leagues._car_path(1, 1))
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS)), ('setup', None))
        ev['entry']['carState'] = {'no': 1, 'z': leagues.pack_car(whole)}
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS)), ('restore', 2))
        # kept after another stage, or another event's: not used
        ev['entry']['carState'] = {'no': 1, 'z': leagues.pack_car(dict(whole, game=dict(whole['game'], done=1)))}
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS, done=1)), ('resume', 1))
        ev['entry']['carState'] = None
        other = event(1, B_IDS, running(1))
        _d, value_b = rw.rally_entry(fake_save([(0, s, 28800, 'ServiceParkDefault') for s in B_IDS], done=1))
        leagues.keep_car(1, 1, dict(whole, game={'done': 2, 'entry': base64.b64encode(value_b).decode()}))
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS)), ('setup', None))
        self.assertIsNotNone(other)

    def test_finished_or_out_of_it(self):
        for status in ('finished', 'dnf'):
            with self.assertRaises(saveslot.SaveError):
                leagues.plan(event(1, A_IDS, dict(running(6), status=status), A_DAYS), fake_save(THREE_DAYS))
        with self.assertRaisesRegex(saveslot.SaveError, 'disqualified you from this event: wrong car'):
            leagues.plan(event(1, A_IDS, dict(running(2), status='dsq', reason='wrong car'), A_DAYS), fake_save(THREE_DAYS, done=2))

    def test_another_rally_in_the_game(self):
        a = event(1, A_IDS, running(2), A_DAYS)
        b_ev = event(2, B_IDS)
        busy = fake_save(THREE_DAYS, done=2)
        # the rally of another started event: set aside, then this one set up
        self.assertEqual(leagues.plan(b_ev, busy, [a, b_ev]), ('park-other', a))
        parked = leagues.apply_plan(b_ev, CAR, 'park-other', a, busy)
        self.assertTrue(leagues.is_parked(1))
        self.assertEqual(leagues.plan(b_ev, parked, [a, b_ev]), ('setup', None))
        # a rally of the player's own (no event of theirs): set aside too, kept until they put it back
        self.assertEqual(leagues.plan(b_ev, busy, [b_ev]), ('park-own', {'location': 'Wales', 'stages': 6, 'done': 2}))
        own = leagues.apply_plan(b_ev, CAR, 'park-own', None, busy)
        self.assertEqual(leagues.plan(b_ev, own, [b_ev]), ('setup', None))
        self.assertEqual([(x['location'], x['stages'], x['done']) for x in leagues.own_parked()], [('Wales', 6, 2)])

    def test_the_players_own_rally_comes_back_as_it_was(self):
        a = event(1, A_IDS, running(1), A_DAYS)
        busy = fake_save(THREE_DAYS, done=2)                          # (no event of theirs: their own rally)
        daily = rw.apply_weekend(leagues.park_own(busy), 'AlsaceS4SaverneShort1Forward', 'Peugeot208Rally4', 57600,
                                 'WT_CLEAR')
        path = leagues.own_parked()[0]['path']
        back, moved = leagues.put_back(daily, path, [a])
        self.assertEqual((rw.progress(back)['done'], moved), (2, None))
        self.assertEqual(rw.read_weekend(back)['stages'], rw.read_weekend(busy)['stages'])   # its own calendar again
        leagues.forget_own(path)
        self.assertEqual(leagues.own_parked(), [])
        # put back over a league rally in progress: that one is set aside as its event's
        league = fake_save(THREE_DAYS, done=1)                        # event 1's rally, 1 stage done
        leagues.park_own(busy)
        back2, moved2 = leagues.put_back(league, leagues.own_parked()[0]['path'], [a])
        self.assertEqual((rw.progress(back2)['done'], moved2), (2, a))
        self.assertTrue(leagues.is_parked(1))

    def test_a_rally_set_aside_comes_back_as_it_was(self):
        a = event(1, A_IDS, running(2), A_DAYS)
        busy = fake_save(THREE_DAYS, done=2)
        daily = rw.apply_weekend(leagues.park(busy, 1), 'AlsaceS4SaverneShort1Forward', 'Peugeot208Rally4', 57600,
                                 'WT_CLEAR')
        self.assertEqual(leagues.plan(a, daily, [a]), ('unpark', None))
        back = leagues.apply_plan(a, CAR, 'unpark', None, daily)
        self.assertEqual(rw.progress(back)['done'], 2)
        self.assertEqual(leagues.plan(a, back, [a]), ('resume', 2))   # (an older copy set aside: the game's is newer)
        with self.assertRaisesRegex(leagues.Gone, 'set aside has 2'):
            leagues.apply_plan(event(1, A_IDS, running(1), A_DAYS), CAR, 'unpark', None, daily)

    def test_a_reinstated_entry_finds_its_rally_among_the_players_own(self):
        """Reported 2026-11-08 (a cup quarter-final): while the entry was a DNF, a daily set the event's rally (SS1 driven)
        aside as the player's own (owner_of only knows running entries). An admin reinstated the entry, and CONTINUE
        ended it again: "no longer in the game". Now CONTINUE finds it in PUT BACK's list and puts it back as the event's."""
        busy = fake_save(THREE_DAYS, done=1)                          # the event's rally, SS1 driven
        self.assertIsNone(leagues.owner_of(busy, [event(1, A_IDS, dict(running(1), status='dnf'), A_DAYS)]))
        daily = rw.apply_weekend(leagues.park_own(busy), 'AlsaceS4SaverneShort1Forward', 'Peugeot208Rally4', 57600,
                                 'WT_CLEAR')                          # (the daily set up in its place)
        leagues.park_own(fake_save([(0, s, 28800, 'ServiceParkDefault') for s in B_IDS], done=1))   # another of their own
        ev = event(1, A_IDS, running(1), A_DAYS)                      # reinstated: running, SS1 done
        self.assertEqual(leagues.plan(event(1, A_IDS, running(2), A_DAYS), daily, [ev]),
                         ('setup', None))                             # a copy at another stage is not taken
        action, path = leagues.plan(ev, daily, [ev])
        self.assertEqual(action, 'unpark-own')
        back = leagues.apply_plan(ev, CAR, action, path, daily)
        self.assertEqual(leagues.rally_state(back, ev)[0], 'this')
        self.assertEqual(rw.read_weekend(back)['stages'], rw.read_weekend(busy)['stages'])   # its own calendar again
        self.assertEqual(leagues.plan(ev, back, [ev]), ('resume', 1))
        with self.assertRaisesRegex(leagues.Gone, 'not where the entry is'):
            leagues.apply_plan(event(1, A_IDS, running(2), A_DAYS), CAR, 'unpark-own', path, daily)
        leagues.forget_own(path)
        self.assertEqual([(x['location'], x['done']) for x in leagues.own_parked()], [('Wales', 1)], 'the other one stays')

    def test_whose_rally_is_in_the_game(self):
        a, a2 = event(1, A_IDS, None, A_DAYS), event(3, A_IDS, running(1), A_DAYS)   # two events on the same stages
        self.assertIs(leagues.owner_of(fake_save(THREE_DAYS, done=1), [a, a2]), a2)    # the started one
        self.assertIs(leagues.owner_of(fake_save(THREE_DAYS, done=0), [a]), a)         # begun, nothing driven
        self.assertIsNone(leagues.owner_of(fake_save(THREE_DAYS, done=1), [a]))
        self.assertIsNone(leagues.owner_of(fake_save(THREE_DAYS), [a, a2]))           # no rally in progress


LONG_IDS = (A_IDS * 3)[:14]
LONG_DAYS = [0] * 2 + [1] * 2 + [2] * 3 + [3] * 7      # (4 days: SS1-SS7 in leg 1, day 4's SS8-SS14 in leg 2)


def as_saved(cal):
    """A calendar (leagues.calendar) as the game keeps it in the save (fake_save's stages)."""
    return [(c['day'], c['stage'], c['start'], 'ServiceParkDefault' if c['service'] else 'NoZone') for c in cal]


class Legs(TempDirs):
    """An event over the 3 days the game's own menus make: driven in legs of whole days, each its own Rally Weekend.
    Any number of stages in one (RALLY MONTECARLO 2026's 14 over 2 days were finished in one)."""

    def test_whole_days_3_at_most_each_any_number_of_stages(self):
        def legs(per_day):
            return leagues.legs(event(1, (A_IDS * 5)[:sum(per_day)], days=[d for d, n in enumerate(per_day) for _k in range(n)]))
        self.assertEqual(legs([7, 7]), [(0, 14)])                      # (RALLY MONTECARLO 2026: one Rally Weekend)
        self.assertEqual(legs([8, 8]), [(0, 16)])
        self.assertEqual(legs([5, 5, 5]), [(0, 15)])
        self.assertEqual(legs([3, 3, 3]), [(0, 9)])
        self.assertEqual(legs([2]), [(0, 2)])
        self.assertEqual(legs([4, 3, 2, 1]), [(0, 9), (9, 10)])        # (4 days: the 4th in a leg of its own)
        self.assertEqual(legs([1, 1, 1, 1]), [(0, 3), (3, 4)])
        self.assertEqual(legs([4, 4, 4, 4]), [(0, 12), (12, 16)])
        self.assertEqual(legs([1] * 7), [(0, 3), (3, 6), (6, 7)])       # (more days than the server allows: the same)
        # (a stage set up as a rally of its own, 'leg': the World Rally Series' SS6 on day 3, where a driver who retired comes back)
        wrs = event(1, (A_IDS * 2)[:6], days=[0, 0, 0, 1, 1, 2])
        wrs['stages'][5]['leg'] = True
        self.assertEqual(leagues.legs(wrs), [(0, 5), (5, 6)])
        self.assertEqual(leagues.leg_of(wrs, 5), 1)
        wrs['stages'][3].update(service=True, zone='short')
        wrs['stages'][5].update(service=True, zone='long')
        self.assertEqual([c.get('zone') for c in leagues.calendar(wrs, 0)], [None, None, None, 'short', None])
        self.assertEqual([(c['day'], c['service'], c.get('zone')) for c in leagues.calendar(wrs, 1)], [(0, True, 'long')])
        ev = event(1, LONG_IDS, days=LONG_DAYS)
        self.assertEqual([leagues.leg_of(ev, k) for k in (0, 6, 7, 13, 14)], [0, 0, 1, 1, 1])
        self.assertEqual([k for k in range(14) if leagues.leg_starts(ev, k)], [0, 7])
        one = event(1, LONG_IDS, days=[0] * 7 + [1] * 7)
        self.assertEqual(leagues.legs(one), [(0, 14)])
        self.assertEqual(rw.check_itinerary(leagues.calendar(one)), 'WalesWeekendMedium')

    def test_legs_alike_are_the_one_the_entry_is_on(self):
        # the same stage each day for 6 days: legs 1 and 2 are the same calendar in the save
        ev = event(1, [A_IDS[0]] * 6, days=list(range(6)), entry=running(4))
        ev['rules'] = {}
        self.assertEqual(leagues.legs(ev), [(0, 3), (3, 6)])
        saved = as_saved(leagues.calendar(ev, 1))
        stages = rw.read_weekend(fake_save(saved))['stages']
        self.assertTrue(leagues.same_calendar(stages, ev, 1))
        self.assertTrue(leagues.same_calendar(stages, ev, 0))
        state, p = leagues.rally_state(fake_save(saved, done=1), ev)
        self.assertEqual((state, p['leg'], p['done']), ('this', 1, 4))
        self.assertEqual(leagues.plan(ev, fake_save(saved, done=1)), ('resume', 4))
        ev['entry'] = running(1)                                       # (on leg 1: the same save is leg 1's)
        self.assertEqual(leagues.rally_state(fake_save(saved, done=1), ev)[1]['leg'], 0)

    def test_legs_alike_the_entry_past_them_is_the_last_one_driven(self):
        # (event 315, 5 Dec 2026: SS5's leg read as SS2's once the entry was on SS6's leg)
        ev = event(1, [A_IDS[0]] * 6 + [A_IDS[1]] * 3, days=list(range(9)), entry=running(6))
        ev['rules'] = {}
        self.assertEqual(leagues.legs(ev), [(0, 3), (3, 6), (6, 9)])
        stages = rw.read_weekend(fake_save(as_saved(leagues.calendar(ev, 1))))['stages']
        self.assertEqual(leagues.leg_in(stages, ev, prefer=2), 1)
        self.assertEqual(leagues.leg_in(stages, ev, prefer=0), 0)
        self.assertEqual(leagues.leg_in(stages, ev), 0)

    def test_a_rally_in_the_old_split_goes_on_in_it(self):
        """0.1.5.39 to 0.1.7 split a rally over 9 stages (event 71: 6 + 6 over 2 days) into "1 day" rallies in the
        game. One the game holds in that split is driven on in it to its end; anything new is set up whole."""
        ids, days = ['WelesS3Test%dFullForward' % k for k in range(12)], [0] * 6 + [1] * 6
        ev = event(71, ids, days=days)
        ev['rules'] = {}
        self.assertEqual((leagues.legs(ev), leagues.legs(ev, leagues.OLD)), ([(0, 12)], [(0, 6), (6, 12)]))
        old1, old2 = (as_saved(leagues.calendar(ev, i, leagues.OLD)) for i in (0, 1))
        # not started: set up whole (2 days, 12 stages), even over an old leg 1 left untouched in the game
        self.assertEqual(leagues.plan(ev, fake_save(THREE_DAYS)), ('setup', None))
        new = leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS))
        self.assertEqual(len(rw.read_weekend(new)['stages']), 12)
        self.assertEqual(rw.read_weekend(new)['preset'], 'WalesWeekendMedium')
        ev = event(71, ids, days=days)
        ev['rules'] = {}
        self.assertEqual(leagues.plan(ev, fake_save(old1, done=0)), ('reset', None))
        new = leagues.apply_plan(ev, CAR, 'reset', None, fake_save(old1, done=0))
        self.assertEqual(len(rw.read_weekend(new)['stages']), 12)
        # half-way through old leg 1: resumed in it, its last stage then ends the leg, CONTINUE sets old leg 2 up
        ev = event(71, ids, days=days, entry=running(3))
        ev['rules'] = {}
        state, p = leagues.rally_state(fake_save(old1, done=3), ev)
        self.assertEqual((state, p['done'], p['leg'], p['split']), ('this', 3, 0, leagues.OLD))
        self.assertEqual(leagues.plan(ev, fake_save(old1, done=3)), ('resume', 3))
        self.assertEqual([k for k in range(12) if leagues.leg_starts(ev, k)], [0, 6])
        ev = event(71, ids, days=days, entry=running(6))               # (a fresh copy from the server: no split kept)
        ev['rules'] = {}
        self.assertEqual(leagues.plan(ev, fake_save(old1)), ('setup', None))
        new = leagues.apply_plan(ev, CAR, 'setup', None, fake_save(old1))
        self.assertEqual([s['stage'] for s in rw.read_weekend(new)['stages']], ids[6:])
        # old leg 1 still in the game, its stages all counted: old leg 2 set up
        ev = event(71, ids, days=days, entry=running(6))
        ev['rules'] = {}
        self.assertEqual(leagues.plan(ev, fake_save(old1, done=5)), ('next-leg', 1))
        new = leagues.apply_plan(ev, CAR, 'next-leg', 1, fake_save(old1, done=5))
        self.assertEqual([s['stage'] for s in rw.read_weekend(new)['stages']], ids[6:])
        # in old leg 2 (TNG-Thonylol, 20 Nov): its progress is the event's, nothing changed, resumed
        ev = event(71, ids, days=days, entry=running(8))
        ev['rules'] = {}
        state, p = leagues.rally_state(fake_save(old2, done=2), ev)
        self.assertEqual((state, p['done'], p['leg'], p['legDone']), ('this', 8, 1, 2))
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(fake_save(old2, done=2)), ev), [])
        self.assertEqual(leagues.plan(ev, fake_save(old2, done=2)), ('resume', 8))
        self.assertTrue(leagues.same_calendar(rw.read_weekend(fake_save(old2))['stages'], ev, leagues.leg_of(ev, 6)))
        # a whole rally (a 0.1.5 driver, event 43's 7 + 7) the game dropped mid-way: set up whole again, as before
        whole = event(43, (A_IDS * 3)[:14], days=[0] * 7 + [1] * 7, entry=running(4))
        whole['rules'] = {}
        self.assertEqual(leagues.setup_split(whole, 4), leagues.DAYS)
        self.assertEqual(len(rw.read_weekend(leagues.apply_plan(whole, CAR, 'setup', None, fake_save(THREE_DAYS)))['stages']), 14)

    def test_each_leg_a_rally_weekend_of_its_own_from_a_service_park(self):
        ev = event(1, LONG_IDS, days=LONG_DAYS)
        ev['stages'][7]['service'] = False                             # (even without one there in the event)
        cal = leagues.calendar(ev, 1)
        self.assertEqual([(c['stage'], c['day']) for c in cal], [(x, 0) for x in LONG_IDS[7:]])
        self.assertTrue(cal[0]['service'])
        for leg in (0, 1):
            rw.check_itinerary(leagues.calendar(ev, leg))
            stages = rw.read_weekend(fake_save(as_saved(leagues.calendar(ev, leg))))['stages']
            self.assertEqual((leagues.leg_in(stages, ev), leagues.same_calendar(stages, ev, leg)), (leg, True))
            self.assertFalse(leagues.same_calendar(stages, ev, 1 - leg))
        self.assertEqual(leagues.calendar(event(2, B_IDS)), leagues.calendar(event(2, B_IDS), 0))   # (one leg: as before)

    def test_the_games_progress_in_a_leg_is_the_events(self):
        ev = event(1, LONG_IDS, days=LONG_DAYS)
        ev['rules'] = {}
        state, p = leagues.rally_state(fake_save(as_saved(leagues.calendar(ev, 1)), done=2), ev)
        self.assertEqual((state, p['done'], p['leg'], p['legDone']), ('this', 9, 1, 2))
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(fake_save(as_saved(leagues.calendar(ev, 1)), done=2)), ev), [])

    def test_continue_sets_the_next_leg_up(self):
        ev = event(1, LONG_IDS, days=LONG_DAYS, entry=running(7))
        ev['rules'] = {}
        # leg 1's last stage driven: the game ended its rally; CONTINUE sets leg 2 up
        b = fake_save(as_saved(leagues.calendar(ev, 0)))
        self.assertEqual(leagues.plan(ev, b), ('setup', None))
        new = leagues.apply_plan(ev, CAR, 'setup', None, b)
        self.assertEqual(leagues.leg_in(rw.read_weekend(new)['stages'], ev), 1)
        # leg 1's rally still in the game (its stages all counted): thrown away, leg 2 set up
        b = fake_save(as_saved(leagues.calendar(ev, 0)), done=6)
        self.assertEqual(leagues.plan(ev, b), ('next-leg', 1))
        new = leagues.apply_plan(ev, CAR, 'next-leg', 1, b)
        self.assertEqual((leagues.leg_in(rw.read_weekend(new)['stages'], ev), rw.progress(new)), (1, None))
        # in leg 2 now: resumed where the entry is; the game took it back a stage: driven again
        ev['entry'] = running(9)
        self.assertEqual(leagues.plan(ev, fake_save(as_saved(leagues.calendar(ev, 1)), done=2)), ('resume', 9))
        self.assertEqual(leagues.plan(ev, fake_save(as_saved(leagues.calendar(ev, 1)), done=1)), ('resume', 8))
        # not started: its first leg
        fresh = event(1, LONG_IDS, days=LONG_DAYS)
        new = leagues.apply_plan(fresh, CAR, 'setup', None, fake_save(THREE_DAYS))
        self.assertEqual(leagues.leg_in(rw.read_weekend(new)['stages'], fresh), 0)


class ChangedInGame(TempDirs):
    """The event's settings or calendar changed in the game's own menus before START RALLY (the game writes them into
    its save as the rally starts)."""

    def test_as_set_up_nothing_changed(self):
        ev = event(2, B_IDS)
        b = leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS))
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(b), ev), [])

    def test_a_setting_or_the_weather_changed(self):
        ev = event(2, B_IDS)
        b = bytearray(leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS)))
        w = rw.read_weekend(bytes(b))
        b[w['data'] + rw.DAMAGE] = 0                               # damage off in the game's Race Settings
        b[w['data'] + rw.PENALTY_AT] = 2                           # realistic penalties
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(bytes(b)), ev), ['damage', 'penalties'])
        ev2 = dict(ev, stages=[dict(s, weatherGame='WT_HEAVY_RAIN') if s['no'] == 2 else s for s in ev['stages']])
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(bytes(b)), ev2), ['damage', 'penalties', 'weather'])
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(fake_save(THREE_DAYS)), ev)[-1], 'stages')

    def test_the_turns_to_weather_left_random_without_dynamic_weather_is_no_change(self):
        # (report #679, 14 Dec 2026: after a daily's run the game's save held the stage's TargetPreset as 8 + bRandom,
        # bDynamicWeather off, its own weather as set: the run was set aside as "random weather". The mod's live check
        # saw it right: Preset.bRandom off, no dynamic weather)
        ev = event(2, B_IDS)
        b = bytearray(leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS)))
        name = rw.read_weekend(bytes(b))['stages'][0]['stage'].encode() + b'\x00'
        o = b.index(name) + len(name)                              # the stage's weather block (as set)
        b[o + rw.W_TARGET], b[o + rw.W_RANDOM[1]] = 8, 1
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(bytes(b)), ev), [])
        b[o + rw.W_RANDOM[0]] = 1                                  # its own weather drawn at random: changed
        self.assertEqual(leagues.changed_in_game(rw.read_weekend(bytes(b)), ev), ['random weather'])
        b[o + rw.W_RANDOM[0]], b[o + rw.W_DYNAMIC] = 0, 1          # dynamic weather the event hasn't: changed
        self.assertIn('random weather', leagues.changed_in_game(rw.read_weekend(bytes(b)), ev))

    def test_dynamic_weather_written_as_the_event_says_and_checked(self):
        # (a stage that turns to a storm: the game's switch, its target and the server's seed in the save, time at 1x)
        ev = event(2, B_IDS)
        ev['stages'] = [dict(s, turnsTo='Storm', turnsToGame='WT_STORM', weatherSeed=777) if s['no'] == 2 else s
                        for s in ev['stages']]
        b = bytearray(leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS)))
        w = rw.read_weekend(bytes(b))
        st = w['stages'][1]
        self.assertEqual((st['dynamic'], st['target'], st['seed'], st['accel'], st['drawn']),
                         (True, rw.WEATHERS.index('WT_STORM'), 777, 1, False))
        self.assertFalse(w['stages'][0]['dynamic'])
        self.assertEqual(leagues.changed_in_game(w, ev), [])
        plain = event(2, B_IDS)
        self.assertEqual(leagues.changed_in_game(w, plain), ['time speed', 'random weather'], 'not this event\'s')
        other = dict(ev, stages=[dict(s, weatherSeed=778) if s['no'] == 2 else s for s in ev['stages']])
        self.assertEqual(leagues.changed_in_game(w, other), ['random weather'], 'another seed: other weather')

    def test_the_road_at_the_start_written_as_the_event_says_and_checked(self):
        # (issue #135: SS1 soaked, SS2 under snow, the others as their weather has them)
        ev = event(2, B_IDS)
        roads = {1: {'id': 'Soaked', 'wet': 1, 'snow': 0}, 2: {'id': 'SomeSnow', 'wet': 0, 'snow': 0.5}}
        ev['stages'] = [dict(s, road=roads[s['no']]) if s['no'] in roads else s for s in ev['stages']]
        w = rw.read_weekend(leagues.apply_plan(ev, CAR, 'setup', None, fake_save(THREE_DAYS)))
        self.assertEqual([(s['wetness'], s['snow']) for s in w['stages'][:2]], [(1.0, 0.0), (0.0, 0.5)])
        self.assertEqual(leagues.changed_in_game(w, ev), [])
        self.assertEqual(leagues.changed_in_game(w, event(2, B_IDS)), ['track conditions'], "not this event's")
        dry = rw.read_weekend(leagues.apply_plan(event(2, B_IDS), CAR, 'setup', None, fake_save(THREE_DAYS)))
        self.assertEqual(leagues.changed_in_game(dry, ev), ['track conditions'], 'swept dry by hand')

    def test_hardcore_written_as_the_event_says_and_checked(self):
        """The game's Hardcore Mode (its byte 67): an event with it gets it and the levels the game locks; one without
        gets it off (a player's own Hardcore Mode doesn't carry in). Changed in the game: said, as any setting."""
        ev = event(2, B_IDS)
        hc = dict(ev, rules={'hardcore': True})
        b = leagues.apply_plan(hc, CAR, 'setup', None, fake_save(THREE_DAYS))
        w = rw.read_weekend(b)
        self.assertEqual((w['hardcore'], w['damage'], w['intensity'], w['wear'], w['failures'], w['penalty']),
                         (1, 1, 3, 3, 3, 2))
        self.assertEqual(leagues.changed_in_game(w, hc), [])
        self.assertEqual(leagues.changed_in_game(w, ev)[0:1], ['damage intensity'])
        self.assertIn('Hardcore Mode', leagues.changed_in_game(w, ev))
        plain = rw.read_weekend(leagues.apply_plan(ev, CAR, 'setup', None, b))
        self.assertEqual(plain['hardcore'], 0)

    def test_drive_on_a_rally_in_progress_puts_the_events_rules_back(self):
        """CONTINUE on a rally in progress (the game closed): whatever was changed in the game's menus since DRIVE, it
        goes on with the event's rules (the user, 25 Nov 2026: "DRIVE should never be a problem"); its calendar and
        progress as they were. Nothing to change: nothing written."""
        hc = dict(event(2, B_IDS), rules={'hardcore': True, 'assists': 'off'})
        b = fake_save(THREE_DAYS, done=1)
        w = rw.read_weekend(b)
        self.assertTrue(w['in_progress'])
        rules = set(leagues.RULE_NAMES.values())                   # (its calendar isn't the event's: the rules alone)
        self.assertNotEqual([x for x in leagues.changed_in_game(w, hc) if x in rules], [])
        fixed = leagues.rules_back(b, hc)
        back = rw.read_weekend(fixed)
        self.assertEqual([x for x in leagues.changed_in_game(back, hc) if x in rules], [])
        self.assertEqual((back['stages'], back['in_progress'], len(fixed)), (w['stages'], True, len(b)))
        self.assertEqual(rw.progress(fixed), rw.progress(b))
        self.assertIsNone(leagues.rules_back(fixed, hc))


class LiveChecks(unittest.TestCase):
    """What the game mod reads (ingamehud.SETTINGS / AIDS / DASH) against an event's rules: before the start (the run
    won't count) and during a stage (switching to what the event doesn't allow is a DNF: app._watch_run)."""
    DAILY = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0, 'tyres': 2}
    AIDS = {'gearbox': 0, 'abs': 1, 'tc': 1, 'handbrake': 0, 'clutch': 1}
    DASH = {'abs': 1, 'tc': 1, 'gearbox': 0, 'clutch': 1}

    def test_driving_aids_only_where_the_event_forbids_them(self):
        self.assertEqual(leagues.aids_broken(self.AIDS, self.DASH, None), [])                  # (each driver's choice)
        self.assertEqual(leagues.aids_broken(self.AIDS, self.DASH, {'assists': 'off'}), ['ABS', 'traction control'])
        off = dict(self.AIDS, abs=0, tc=0, handbrake=1)
        # no aids = ABS and TC only, the start assist the driver's in every event (the user, 4 Dec 2026)
        self.assertEqual(leagues.aids_broken(off, None, {'assists': 'off'}), [])
        self.assertEqual(leagues.aids_broken(dict(off, handbrake=0), dict(self.DASH, abs=0), {'assists': 'off'}),
                         ['traction control'])                                              # (switched on in the car)
        self.assertEqual(leagues.aids_broken(None, None, {'assists': 'off'}), [])           # (not told)
        # REMIX (startAssist): only ABS and TC off, the start assist the driver's (the user, 4 Dec 2026)
        remix = {'hardcore': True, 'assists': 'off', 'startAssist': True}
        self.assertEqual(leagues.aids_broken(off, None, remix), [])
        self.assertEqual(leagues.aids_broken(dict(off, abs=1), None, remix), ['ABS'])
        self.assertEqual(leagues.aids_broken(off, None, {'assists': 'any', 'startAssist': True}), [])

    def test_a_ranked_sessions_complete_start(self):
        """ACR Daily's own ranked sessions ask for the game's Complete start (rules start, server OWN_RULES; the user, 28 Dec
        2026: "full manual starts, no simplified"); no other event does."""
        ranked = {'start': 'complete'}
        quick = dict(self.AIDS, start=0)
        self.assertEqual(leagues.start_broken(quick, ranked), ['start sequence'])
        self.assertEqual(leagues.start_broken(dict(quick, start=1), ranked), [])
        self.assertEqual(leagues.start_broken(self.AIDS, ranked), [], 'an older mod does not say')
        self.assertEqual(leagues.start_broken(None, ranked), [])
        self.assertEqual(leagues.start_broken(quick, {'assists': 'off'}), [], 'the driver\'s choice elsewhere')
        self.assertEqual(leagues.live_check(self.DAILY, quick, self.DASH, ranked), [('start sequence', 'Quick', 'Complete')])
        self.assertIn(('start sequence', 'Complete'), leagues.conditions(ranked))
        self.assertNotIn('start sequence', [x[0] for x in leagues.conditions({'assists': 'off'})])
        self.assertEqual(leagues.once_started(dict(ranked, hardcore=True)), {'hardcore': True})
        self.assertIsNone(leagues.once_started(None))
        for rules, asked in ((None, None), ({}, None), ({'assists': 'any'}, None), ({'assists': 'off'}, {'abs': 0, 'tc': 0}),
                             (ranked, {'start': 1}), (dict(ranked, assists='off'), {'abs': 0, 'tc': 0, 'start': 1})):
            self.assertEqual(leagues.aids_asked(rules), asked, rules)

    def test_the_pre_start_check_says_now_and_must_be(self):
        """The pre-start check (app.check_rows): one row a setting or aid not as the event says, in the game's menu
        order, what the game runs and what it must be."""
        hc = {'hardcore': True, 'assists': 'off'}
        self.assertEqual(leagues.live_check(dict(self.DAILY, hardcore=1, intensity=3, wear=3, failures=3, penalty=2),
                                            None, None, hc), [])
        rows = leagues.live_check(self.DAILY, self.AIDS, self.DASH, hc)
        self.assertEqual(rows, [('Hardcore Mode', 'Off', 'On'), ('damage intensity', 'Light', 'Realistic'),
                                ('wear', 'Light', 'Realistic'), ('mechanical failures', 'Off', 'Realistic'),
                                ('penalties', 'Light', 'Realistic'), ('ABS', 'On', 'Off'),
                                ('traction control', 'On', 'Off')])
        self.assertEqual({r[0] for r in rows[:5]}, set(leagues.live_changed(self.DAILY, hc)))   # (what the judge says)

    def test_a_reading_no_rally_weekend_can_have_is_no_change(self):
        """Rally Madeira Legend SS7 (25 Nov 2026): after a restart of the stage the race read as all Off (damage, its
        levels, penalties): a DNF the stewards cancelled. The game's Rally Weekend has no penalties Off."""
        self.assertTrue(leagues.plausible(self.DAILY))
        self.assertFalse(leagues.plausible({'respawn': 1, 'damage': 0, 'intensity': 0, 'wear': 0, 'failures': 0,
                                            'penalty': 0, 'hardcore': 0, 'tyres': 0}))


class OfficialResult(unittest.TestCase):
    def test_a_later_stage_found_whatever_its_stamp(self):
        T = 1791482963.0
        ss1 = entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], T)
        before = leagues.known(fake_save(THREE_DAYS, results=[ss1]))
        # SS2 with the stamp of the rally's set-up (the same as SS1's), driven a day later
        ss2 = entry(B_IDS[1], [run('Hyundaii20NRally2', [61.5, 130.25], 0)], T)
        o = leagues.official(fake_save(THREE_DAYS, results=[ss1, ss2]), B_IDS[1], CAR['id'], before)
        self.assertEqual((o['time'], o['penalty'], o['total']), (130.25, 0, 130.25))
        self.assertIsNone(leagues.official(fake_save(THREE_DAYS, results=[ss1]), B_IDS[0], CAR['id'], before))
        self.assertIsNone(leagues.official(fake_save(THREE_DAYS, results=[ss1, ss2]), B_IDS[1], 'SkodaFabiaRSRally2', before))


class Pending(TempDirs):
    def test_waiting_results_count_already(self):
        evs = [event(1, B_IDS), event(2, B_IDS, running(0)), event(3, B_IDS, running(1))]
        leagues.save_pending([{'kind': 'start', 'eventId': 1, 'car': CAR['name']},
                              {'kind': 'stage', 'eventId': 1, 'no': 0, 'timeMs': 1000, 'penaltyMs': 500},
                              {'kind': 'begin', 'eventId': 2, 'no': 0},
                              {'kind': 'stage', 'eventId': 2, 'no': 0, 'timeMs': 1000, 'penaltyMs': 0},
                              {'kind': 'stage', 'eventId': 2, 'no': 1, 'timeMs': 2000, 'penaltyMs': 0},
                              {'kind': 'stage', 'eventId': 3, 'no': 0, 'timeMs': 1, 'penaltyMs': 0},   # had it already
                              {'kind': 'dnf', 'eventId': 3, 'no': 1, 'reason': 'restarted'}])
        leagues.with_pending(evs, leagues.pending())
        self.assertEqual([(e['entry']['status'], e['entry']['done'], e['entry']['totalMs']) for e in evs],
                         [('running', 1, 1500), ('finished', 2, 3000), ('dnf', 1, 1000)])
        self.assertEqual(evs[2]['entry']['reason'], 'restarted')


class Following(TempDirs):
    """The app following a driver through an event (App.__new__: no window)."""

    def setUp(self):
        super().setUp()
        self.save = os.path.join(tempfile.mkdtemp(), 'PlayerDataSaveSlot.sav')
        p = mock.patch('acr_daily.saveslot.SAVE', self.save)
        p.start()
        self.addCleanup(p.stop)
        self.ev = event(2, B_IDS)
        self.ev['rules'] = {}                     # the default rules: what fake_save() holds
        self.cal = [(s['day'] - 1, s['stageId'], s['startSeconds'], 'ServiceParkDefault' if s['service'] else 'NoZone')
                    for s in self.ev['stages']]   # the event's calendar as the game keeps it
        a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't' * 64}, mock.Mock(), mock.Mock(), mock.Mock()
        a.dailies = {}
        a._league_init()
        a.league_events = [self.ev]
        a._render_leagues = a.refresh_league_board = a.refresh_leagues = a.toggle_league_view = mock.Mock()
        a._league_send = mock.Mock()
        self.a = a
        for s in self.ev['stages']:
            s['route'] = ROUTE
        a._follow(self.ev, CAR)

    def write(self, done=None, results=()):
        with saving(self.save) as f:
            f.write(fake_save(self.cal, done=done, results=list(results)))

    def sent(self):
        return [c.args[0] for c in self.a._league_send.call_args_list]

    def test_each_stage_sent_with_the_games_result_then_the_next_one(self):
        a, run_ = self.a, self.a.league_run
        self.assertEqual((a.drive_target, run_['no'], run_['judge'].ch['stageId']), ('league', 0, B_IDS[0]))
        self.write()
        run_['judge']._start_wall = 1791482963.0
        a._league_started(run_)                                       # SS1's clock started: the entry
        self.assertEqual(self.sent(), [{'kind': 'start', 'eventId': 2, 'car': CAR['name'], 'at': 1791482963000}])
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        self.assertTrue(run_['wait'])
        self.write(done=1, results=[entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)])
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            a._league_check_official()
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['timeMs'], st['penaltyMs']), ('stage', 0, 100200, 12000))
        self.assertEqual((run_['no'], run_['judge'].ch['stageId'], self.ev['entry']['done']), (1, B_IDS[1], 1))
        run_['judge']._start_wall = 1791483163.5
        a._league_started(run_)                                       # SS2: in the event's rally, 1 stage done
        self.assertEqual(self.sent()[-1], {'kind': 'begin', 'eventId': 2, 'no': 1, 'at': 1791483163500})
        self.assertIsNone(run_['ignore'])

    def test_the_next_stage_of_the_same_name_goes_on_and_a_restart_does_not(self):
        """Event 1040 (25 Dec 2026): Forêt sent, then Forêt de Munster, which the game calls "Alsace Forêt" too. The
        whole way: the first stage sent by the app itself, the next one's clock started."""
        from types import SimpleNamespace
        from acr_daily.leagueui import LeaguesUI
        roads = ([[1622.0 + 10 * i, 451.0] for i in range(200)], [[-4526.0 + 10 * i, 844.0] for i in range(200)])
        for at, out in ((roads[1][0], False), (roads[0][0], True)):
            a = self.a
            for s, track, road in zip(self.ev['stages'], ('Alsace Forêt', 'Alsace Forêt de Munster'), roads):
                s.update(track=track, route=road)
            self.ev['entry'] = running(0)
            a._follow(self.ev, CAR)
            run_ = a.league_run
            run_['wait'] = {'result': {'clockMs': 294342}}
            with mock.patch.object(a, '_league_send_stage', return_value=(294342, 0)):
                a._league_stage_done(run_, {'time': 294.342, 'penalty': 0.0})
            self.assertEqual(run_['no'], 1)
            self.assertEqual(run_['sent']['start'], tuple(roads[0][0]))
            with mock.patch.object(a, '_league_failed') as failed, mock.patch.object(a, '_league_other_mode', return_value=None):
                f = SimpleNamespace(track='Alsace Forêt', clock_ms=40, x=at[0], z=at[1])
                self.assertIs(LeaguesUI._league_restarted(a, run_, f), out)
                self.assertEqual(failed.called, out)

    def test_the_stage_sent_with_the_games_own_save_from_its_results_screen(self):
        # the mod saves the rally as NEXT STAGE does once the car has stopped (stopsave.lua): the stage waits for that
        # save a moment after the game's results save, and goes with the rally as the game saved it
        import base64
        from acr_daily import ingamedrive
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        whole = {'v': 1, 'at': 5, 'car': {'CarDamage': {}}, 'tyres': {}}
        with mock.patch('acr_daily.ingamedrive.read_finish_car', return_value=whole):
            a._league_finished(run_)
        result = [entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)]
        ready = {'v': 1, 'ready': True}
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'), \
                mock.patch('acr_daily.ingamedrive.read_stop_save', return_value=ready):
            with saving(self.save) as f:                          # the game's results save: no progress yet
                f.write(fake_save(self.cal, results=result))
            a._league_check_official()
            self.assertNotIn('stage', [x['kind'] for x in self.sent()])  # (waiting for the mod's save)
            self.write(done=1, results=result)                        # the mod's NEXT STAGE save on the results screen
            a._league_check_official()
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['timeMs']), ('stage', 0, 100200))
        sent_car = leagues.unpack_car(st['carState'])
        self.assertEqual(sent_car['game']['done'], 1)
        self.assertEqual(base64.b64decode(sent_car['game']['entry']), rw.rally_entry(fake_save(self.cal, done=1, results=result))[1])
        self.assertEqual(leagues.kept_car(2, 0)['game'], sent_car['game'])
        # (the mod's own file, as the app reads it)
        with open(os.path.join(tempfile.mkdtemp(), 'ingame-stopsave.json'), 'w') as f:
            f.write('{"v":1,"ready":true,"index":0,"done":1}')
        self.assertEqual(ingamedrive.read_stop_save(f.name)['done'], 1)

    def test_no_save_from_the_mod_the_stage_goes_after_a_moment(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        result = [entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)]
        with saving(self.save) as f:
            f.write(fake_save(self.cal, results=result))
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'), \
                mock.patch('acr_daily.ingamedrive.read_stop_save', return_value={'v': 1, 'ready': True}):
            a._league_check_official()
            self.assertNotIn('stage', [x['kind'] for x in self.sent()])
            run_['wait']['foundAt'] -= leagueui.STOP_WAIT_S + 1        # (the moment past)
            a._league_check_official()
        self.assertEqual(self.sent()[-1]['kind'], 'stage')
        # an older mod, or one a game update turned off: sent at once
        self.setUp()
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        with saving(self.save) as f:
            f.write(fake_save(self.cal, results=result))
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'), \
                mock.patch('acr_daily.ingamedrive.read_stop_save', return_value={'v': 1, 'ready': False, 'why': 'x'}):
            a._league_check_official()
        self.assertEqual(self.sent()[-1]['kind'], 'stage')

    def test_set_up_in_the_running_game_judged_on_the_stage_as_it_runs(self):
        # (0.2: DRIVE in the running game; the game's save still holds the rally before until SS1's results are left,
        # 20 Nov 2026: the stage as the game runs it decides, at the start and at the finish)
        from acr_daily import ingamedrive
        a, run_ = self.a, self.a.league_run
        setup = ingamedrive.setup_of(leagues.calendar(self.ev, 0), CAR['id'], self.ev.get('rules'))
        run_['ingame'] = {'setup': setup, 'first': 0}
        other = [(0, 'GreeceS3ElatiaCut2Forward', 57600.0, 'ServiceParkDefault')]   # (someone else's rally in the save)
        with saving(self.save) as f:
            f.write(fake_save(other))
        st = setup['stages'][0]
        live = {'track': st['track'], 'weather': st['weather'], 'start': int(st['start']), 'speed': 0, 'wet': st['wet'],
                'grip': 4, 'random': False, 'dynamic': False, 'index': 0}
        run_['judge']._start_wall = 1791482963.0
        with mock.patch('acr_daily.ingamedrive.live_setup', return_value=live):
            a._league_started(run_)
            self.assertIsNone(run_['ignore'])                             # SS1 counts
            self.assertEqual(self.sent()[-1]['kind'], 'start')
            run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
            a._league_finished(run_)
        self.assertEqual(run_['wait']['ingameChanged'], [])
        with saving(self.save) as f:                                  # (the first save after it: the result,
            f.write(fake_save(other, results=[entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)]))
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):        # the set-up before still in it)
            a._league_check_official()
        st_ = self.sent()[-1]
        self.assertEqual((st_['kind'], st_['no'], st_['timeMs']), ('stage', 0, 100200))

    def test_the_time_at_the_finish_line_sent_as_the_stage_is_left(self):
        """All modes (the user, 22 Nov 2026): a stage set up in the running game goes with its time at the finish line
        (clock + the game's penalties) as soon as the game leaves its results, no wait for the save."""
        import types
        from acr_daily import ingamedrive
        a, run_ = self.a, self.a.league_run
        setup = ingamedrive.setup_of(leagues.calendar(self.ev, 0), CAR['id'], self.ev.get('rules'))
        run_['ingame'] = {'setup': setup, 'first': 0}
        with saving(self.save) as f:                  # (someone else's rally in the save: judged on the game's own)
            f.write(fake_save([(0, 'GreeceS3ElatiaCut2Forward', 57600.0, 'ServiceParkDefault')]))
        st = setup['stages'][0]
        live = {'track': st['track'], 'weather': st['weather'], 'start': int(st['start']), 'speed': 0, 'wet': st['wet'],
                'grip': 4, 'random': False, 'dynamic': False, 'index': 0}
        run_['judge']._start_wall = 1791482963.0
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value, pulse.penalty.return_value = True, 'weekend', (2000, False)
        a.shm = mock.Mock()
        track = self.ev['stages'][0].get('track') or 'Stage one'
        self.ev['stages'][0]['track'] = track
        a.shm.read.return_value = types.SimpleNamespace(track=track, clock_ms=100000)
        with mock.patch('acr_daily.ingamedrive.live_setup', return_value=live):
            a._league_started(run_)
            a._pulse = lambda: pulse                                  # (the mod: its penalties read at the finish)
            run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
            a._league_finished(run_)
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            a._league_check_official()                                # (its results screen: waits)
            self.assertNotIn('stage', [x['kind'] for x in self.sent()])
            a.shm.read.return_value = types.SimpleNamespace(track='Another stage', clock_ms=0)   # (on to SS2)
            a._league_check_official()
            self.assertNotIn('stage', [x['kind'] for x in self.sent()])   # (a moment for the game's save, read first)
            run_['wait']['leftAt'] -= 3
            a._league_check_official()
        st_ = self.sent()[-1]
        self.assertEqual((st_['kind'], st_['no'], st_['timeMs'], st_['penaltyMs']), ('stage', 0, 100000, 2000))

    def test_set_up_in_the_running_game_another_stage_driven_doesnt_count(self):
        from acr_daily import ingamedrive
        a, run_ = self.a, self.a.league_run
        setup = ingamedrive.setup_of(leagues.calendar(self.ev, 0), CAR['id'], self.ev.get('rules'))
        run_['ingame'] = {'setup': setup, 'first': 0}
        self.write()
        live = {'track': 'GreeceS3ElatiaCut2Forward', 'weather': 0, 'start': 43200, 'speed': 0, 'wet': 0.0, 'grip': 4,
                'random': False, 'dynamic': False, 'index': 0}
        with mock.patch('acr_daily.ingamedrive.live_setup', return_value=live):
            a._league_started(run_)
        self.assertTrue(run_['ignore'])
        self.assertEqual(self.sent(), [])

    def test_a_stage_waiting_when_the_app_closes_is_sent_when_it_opens_again(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        self.assertEqual([(x['kind'], x['no']) for x in waiting.load()], [('league', 0)])
        # the app closes before the game saved the stage's time; it opens again (a new one: what waits on disk)
        b = App.__new__(App)
        b.s, b.api, b.root, b.sub_l, b.dailies = {'token': 't' * 64}, mock.Mock(), mock.Mock(), mock.Mock(), {}
        b._league_init()
        b.league_events = [self.ev]
        b._league_send = mock.Mock()
        self.assertEqual(len(b._league_restored), 1)
        self.assertTrue(b._waiting_text())                            # DRIVE / CONTINUE wait for it
        b._league_autofollow()                                        # not followed: SS1 isn't sent yet
        self.assertIsNone(b.league_run)
        self.write(done=1, results=[entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)])
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            b._league_check_restored()
        st = b._league_send.call_args.args[0]
        self.assertEqual((st['kind'], st['eventId'], st['no'], st['timeMs'], st['penaltyMs']), ('stage', 2, 0, 100200, 12000))
        self.assertEqual((b._league_restored, waiting.load(), b._waiting_text()), ([], [], None))
        self.assertEqual(b.quiz['on'], 'event:2/0')                  # (its comment asked, as if it had stayed open)

    def test_a_stage_the_game_never_saved_is_a_dnf_saying_why(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            a._league_check_official()                                # still on the game's results screen
        self.assertEqual(self.sent()[-1]['kind'], 'start')
        # the game stuck on its loading screen, closed from the Task Manager: its save never had the stage's result
        with mock.patch('acr_daily.saveslot.game_running', return_value=False):
            for _ in range(3):
                a._league_check_official()
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['reason']), ('dnf', 0, 'the game closed before saving its official result'))
        self.assertTrue(run_['over'])
        self.assertEqual(waiting.load(), [])

    def test_a_stage_the_game_never_saved_sends_the_games_log(self):
        a, run_ = self.a, self.a.league_run
        a.api.site = 'https://acrdaily.com'
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.gamelog.send') as send:
            for _ in range(3):
                a._league_check_official()
        _api, runs, area, url, _context = send.call_args.args
        self.assertEqual((area, url), ('league', 'https://acrdaily.com/e/2'))
        self.assertEqual((runs[0]['what'], runs[0]['stage'], runs[0]['car'], runs[0]['clockMs'], runs[0]['why']),
                         ('%s · SS1' % self.ev['name'], B_IDS[0], CAR['id'], 100000,
                          'the game closed before saving its official result'))

    def test_a_cup_stage_never_saved_found_after_a_restart_sends_its_log(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        b = App.__new__(App)                                          # the app opened again: what waits on disk
        b.s, b.api, b.root, b.sub_l, b.dailies = {}, mock.Mock(site='https://acrdaily.com'), mock.Mock(), mock.Mock(), {}
        b._league_init()
        b.league_events = [dict(self.ev, kind='cup')]
        b._league_send = mock.Mock()
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.gamelog.send') as send:
            for _ in range(3):
                b._league_check_restored()
        self.assertEqual(b._league_send.call_args.args[0]['kind'], 'dnf')
        _api, runs, area, url, _context = send.call_args.args
        self.assertEqual((area, url, runs[0]['stage'], runs[0]['what']),
                         ('cup', 'https://acrdaily.com/e/2', B_IDS[0], '%s · SS1' % self.ev['name']))

    def test_a_result_the_watch_missed_is_found_by_a_last_look_when_the_game_closes(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        run_['judge'].result = {'clockMs': 100200, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        self.write(done=1, results=[entry(B_IDS[0], [run(CAR['id'], [50.0, 100.2], 12)], 1791482963.0 + 5)])
        with mock.patch('acr_daily.saveslot.SaveWatch.look', return_value=None), \
                mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.settings.append_result'):
            for _ in range(3):
                a._league_check_official()
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['timeMs'], st['penaltyMs']), ('stage', 0, 100200, 12000))

    def test_a_stage_outside_the_events_rally_does_not_count(self):
        a, run_ = self.a, self.a.league_run
        with saving(self.save) as f:
            f.write(fake_save(THREE_DAYS))                            # another calendar in the game
        a._league_started(run_)
        self.assertIn('does not count', run_['ignore'])
        self.assertEqual(self.sent(), [])
        a._league_failed(run_, 'restarted')                           # nothing ends: the same stage again
        self.assertEqual((run_['no'], run_['ignore'], run_.get('over')), (0, None, None))

    def test_a_stage_not_started_from_acr_daily_does_not_count(self):
        """The event's own rally resumed (or set up) by hand in the game's menus: nothing sent, the same stage again,
        and its button says CONTINUE (21 Nov 2026)."""
        a, run_ = self.a, self.a.league_run
        with saving(self.save) as f:
            f.write(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        a.set_up_here = lambda: False
        a._league_started(run_)
        self.assertIn('not started from ACR DAILY', run_['ignore'])
        self.assertEqual(self.sent(), [])
        a._league_failed(run_, 'restarted')
        self.assertEqual((run_['no'], run_['ignore'], run_['missed_kind'], run_.get('over')), (0, None, 'here', None))
        a.set_up_here = lambda: True                                  # (CONTINUE in ACR DAILY: it counts)
        a._league_started(run_)
        self.assertIsNone(run_['ignore'])
        self.assertEqual(self.sent()[-1]['kind'], 'start')

    def test_the_events_stage_driven_in_another_mode_is_not_the_events_run(self):
        """(Report #744, and #714 and #745) The event followed, its rally in the save at SS2, and SS2 practised in the
        game's Free Practice, its settings all off: a DNF "the event's Hardcore Mode changed in the game". Not the event's
        run: it doesn't count, nothing is sent and nothing ends, not at its start, during it or as it is left."""
        a = self.a
        self.ev['entry'] = running(1)
        a._follow(self.ev, CAR)
        run_ = a.league_run
        self.assertEqual(run_['no'], 1)
        with saving(self.save) as f:                              # (the event's rally, SS1 done; its Damage off)
            b = bytearray(fake_save(self.cal, done=1))
            b[rw.read_weekend(bytes(b))['data'] + rw.DAMAGE] = 0
            f.write(bytes(b))
        a.settings_judged = lambda rules: ['Hardcore Mode']           # (what the race there runs with)
        a.set_up_here = lambda: None
        run_['judge']._start_wall = 1791482963.0
        for mode in ('practice', 'single', 'timeattack', 'championship'):
            a.game_mode = lambda m=mode: m
            run_['judge'].state = 'running'
            a._watch_run(run_, run_['judge'], ['start'], self.ev['rules'])
            self.assertEqual(self.reported(run_)[-1][1]['code'], 'here', mode)
            self.assertIn('not started from ACR DAILY', run_['ignore'])
            self.assertEqual(a._watch_run(run_, run_['judge'], [], self.ev['rules']), [])
            a._league_failed(run_, 'retired or left the stage')
            self.assertEqual((run_['no'], run_['ignore'], run_.get('over')), (1, None, None))
        self.assertEqual(self.sent(), [])
        self.assertEqual(self.ev['entry']['status'], 'running')
        # the event's own Rally Weekend with a setting changed: the DNF it always was
        a.game_mode = lambda: 'weekend'
        a._league_started(run_)
        self.assertEqual([x['kind'] for x in self.sent()], ['dnf'])

    def reported(self, run_):
        """_league_started with its report to the server caught -> [(event id, body)]."""
        with mock.patch('acr_daily.leagueui.threading.Thread') as th:
            th.side_effect = lambda target, args, daemon: mock.Mock(start=lambda: target(*args))
            self.a._league_started(run_)
        return [c.args for c in self.a.api.league_ignored.call_args_list]

    def test_a_run_that_does_not_count_tells_the_server_why(self):
        """(2 Dec 2026: a driver's runs never reached the server, and why was only on their screen) The reason's code,
        its words and what was read go to the server; nothing goes into the event's queue."""
        a, run_ = self.a, self.a.league_run
        with saving(self.save) as f:
            f.write(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        a.set_up_here = lambda: False
        got = self.reported(run_)
        self.assertEqual(len(got), 1)
        eid, body = got[0]
        self.assertEqual((eid, body['no'], body['code']), (2, 0, 'here'))
        self.assertIn('not started from ACR DAILY', body['reason'])
        self.assertEqual((body['detail']['setUpHere'], body['detail']['ok'], body['detail']['read']), (False, True, True))
        self.assertEqual(body['detail']['car'], CAR['name'])
        json.dumps(body)                                              # (all of it JSON)
        self.assertEqual(self.sent(), [])
        # another calendar in the game: 'rally'
        a._league_rearm(run_)
        a.set_up_here = lambda: True
        with saving(self.save) as f:
            f.write(fake_save(THREE_DAYS))
        self.assertEqual(self.reported(run_)[-1][1]['code'], 'rally')
        # a run that counts: no report
        a._league_rearm(run_)
        a.api.league_ignored.reset_mock()
        with saving(self.save) as f:
            f.write(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        self.assertEqual(self.reported(run_), [])
        self.assertEqual(self.sent()[-1]['kind'], 'start')

    def test_driving_aids_the_event_forbids_reported_with_what_the_mod_read(self):
        a, run_ = self.a, self.a.league_run
        self.ev['rules'] = dict(self.ev.get('rules') or {}, assists='off')
        with saving(self.save) as f:
            f.write(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        a.settings_judged = lambda rules: ['starting handbrake assist']
        a.game_settings = lambda: {'penalty': 2, 'hardcore': 1}
        pulse = mock.Mock()
        pulse.aids.return_value, pulse.dash.return_value = {'abs': 0, 'tc': 0, 'handbrake': 1}, {}
        a._pulse = lambda: pulse
        body = self.reported(run_)[-1][1]
        self.assertEqual(body['code'], 'aids')
        self.assertEqual(body['detail']['aids'], {'abs': 0, 'tc': 0, 'handbrake': 1})
        self.assertEqual(body['detail']['settings'], {'penalty': 2, 'hardcore': 1})
        self.assertEqual(body['detail']['rules']['assists'], 'off')

    def test_settings_changed_in_the_game(self):
        a, run_ = self.a, self.a.league_run
        b = bytearray(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        b[rw.read_weekend(bytes(b))['data'] + rw.DAMAGE] = 0
        with saving(self.save) as f:
            f.write(bytes(b))
        a._league_started(run_)                                       # SS1: it doesn't count, no entry
        self.assertIn('damage changed in the game', run_['ignore'])
        self.assertEqual(self.sent(), [])
        # a later stage of a started entry with other settings than the event's: the entry ends
        self.ev['entry'] = running(1)
        run_['no'], run_['ignore'] = 1, None
        b2 = bytearray(fake_save(self.cal, done=1))
        b2[rw.read_weekend(bytes(b2))['data'] + rw.DAMAGE] = 0
        with saving(self.save) as f:
            f.write(bytes(b2))
        a._league_started(run_)
        self.assertEqual(self.sent()[-1]['kind'], 'dnf')
        self.assertIn('damage', self.sent()[-1]['reason'])
        self.assertTrue(run_['over'])

    def test_the_weather_changed_before_ss1_says_so_after_the_finish_too(self):
        # (reported 2026-11-07: the game loaded another weather than the event's; the run didn't count, yet after the
        # finish the timer said only "STANDBY · Next: SS1" and the event's button "FOLLOWING")
        a, run_ = self.a, self.a.league_run
        b = bytearray(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        w = rw.read_weekend(bytes(b))
        o = saveslot._fstring_at(bytes(b), w['data'] + rw.HEADER)[1] + 4 + 4    # SS1's day, then its stage id
        o = saveslot._fstring_at(bytes(b), o)[1]
        b[o + rw.W_TYPE] = rw.WEATHERS.index('WT_STORM')                        # what the game wrote: a storm
        with saving(self.save) as f:
            f.write(bytes(b))
        a._league_started(run_)
        self.assertIn('weather changed in the game', run_['ignore'])
        self.assertIn('Click DRIVE AGAIN on the event', run_['ignore'])
        self.assertEqual(self.sent(), [], 'no start: the server never hears of a run that does not count')
        run_['judge'].result = {'clockMs': 139892, 'startedAt': 1791482963.0}
        a._league_finished(run_)                                      # at the finish: SS1 again
        self.assertEqual((run_['no'], run_['ignore'], run_['judge'].state), (0, None, 'waiting'))
        self.assertEqual(run_['missed_short'], 'weather changed in the game')
        from acr_daily.telemetry import Frame
        status, _sub, ov = a._league_overlay_state(Frame(0.0, 1, 0, 0.0, 0.0, 0.0, '', ''))   # (the game in its menus)
        self.assertEqual(ov[0], 'standby')
        self.assertEqual(ov[4], 'NOT COUNTED: weather changed in the game · DRIVE AGAIN on the event')
        self.assertIn('SS1 did not count', status)
        # the next start (set up again): the old reason goes
        with saving(self.save) as f:
            f.write(leagues.apply_plan(self.ev, CAR, 'setup', None, fake_save(self.cal)))
        a._league_started(run_)
        self.assertIsNone(run_['missed'])
        self.assertEqual(self.sent(), [{'kind': 'start', 'eventId': 2, 'car': CAR['name'], 'at': None}])

    def test_a_restart_on_a_stage_is_a_dnf(self):
        a, run_ = self.a, self.a.league_run
        self.write()
        a._league_started(run_)
        a._league_failed(run_, 'restarted')
        self.assertEqual(self.sent()[-1], {'kind': 'dnf', 'eventId': 2, 'no': 0, 'reason': 'restarted'})
        self.assertEqual((self.ev['entry']['status'], run_['over'], a.drive_target), ('dnf', True, 'daily'))

    def test_each_start_goes_with_when_it_was(self):
        # the same start sent again (a retry after the server had it) is told from a second start by its time
        a = self.a
        leagues.save_pending([{'kind': 'start', 'eventId': 2, 'car': CAR['name'], 'at': 1000},
                              {'kind': 'begin', 'eventId': 2, 'no': 1, 'at': 2000}, {'kind': 'begin', 'eventId': 2, 'no': 1}])
        a.api.league_start.return_value = {'started': True}
        a.api.league_begin.return_value = {'status': 'running'}
        with mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            a.flush_leagues()
        a.api.league_start.assert_called_once_with(2, CAR['name'], 1000)
        self.assertEqual([c.args for c in a.api.league_begin.call_args_list], [(2, 1, 2000), (2, 1, None)])   # (one queued by 0.0.27)

    def test_the_server_ends_an_entry_for_a_stage_started_again(self):
        a = self.a
        leagues.save_pending([{'kind': 'begin', 'eventId': 2, 'no': 1}])
        a.api.league_begin.return_value = {'status': 'dnf', 'reason': 'SS2 started again'}
        with mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            a.flush_leagues()
        self.assertEqual(leagues.pending(), [])
        self.assertEqual((a.league_run['over'], a.drive_target, self.ev['entry']['reason']), (True, 'daily', 'SS2 started again'))

    def test_a_daily_sets_the_league_rally_aside(self):
        """Said, not asked (issue #241): CONTINUE puts it back."""
        a = self.a
        self.ev['entry'] = running(1)
        self.write(done=1)
        with mock.patch('acr_daily.leagueui.messagebox.askyesno') as ask, \
                mock.patch('acr_daily.saveslot.backup_dir', return_value=tempfile.mkdtemp()):
            self.assertTrue(a._league_park_for_daily())
        ask.assert_not_called()
        with open(self.save, 'rb') as f:
            self.assertIsNone(rw.progress(f.read()))
        self.assertTrue(leagues.is_parked(2))
        self.assertIn('is set aside: CONTINUE on it puts it back', a.sub_l.configure.call_args.kwargs['text'])

    def test_drive_on_a_daily_never_during_a_league_stage(self):
        a = self.a
        self.ev['entry'] = running(1)
        self.write(done=1)
        a.league_run['judge'].state = 'running'                      # on a league stage: the daily waits
        with mock.patch('acr_daily.leagueui.messagebox.showinfo') as info:
            self.assertFalse(a._league_before_daily())
        self.assertIn('it will be a DNF', info.call_args.args[1])
        a.league_run['judge'].state = 'waiting'
        with mock.patch('acr_daily.leagueui.messagebox.askyesno') as ask:
            self.assertTrue(a._league_before_daily())
        ask.assert_not_called()

    def test_a_daily_sets_the_players_own_rally_aside_and_put_back_returns_it(self):
        a = self.a
        with saving(self.save) as f:
            f.write(fake_save(THREE_DAYS, done=2))                    # a rally of their own: 2 of its 6 stages done
        with mock.patch('acr_daily.leagueui.messagebox.askyesno') as ask, \
                mock.patch('acr_daily.saveslot.backup_dir', return_value=tempfile.mkdtemp()):
            self.assertTrue(a._league_park_for_daily())
        self.assertIn('PUT BACK returns it', a.sub_l.configure.call_args.kwargs['text'])
        ask.assert_not_called()
        with open(self.save, 'rb') as f:
            self.assertIsNone(rw.progress(f.read()))
        own = leagues.own_parked()
        self.assertEqual([(x['location'], x['done']) for x in own], [('Wales', 2)])
        # PUT BACK (the game closed): the rally in the game again, its copy set aside gone, the game started
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game') as launch, \
                mock.patch('acr_daily.saveslot.backup_dir', return_value=tempfile.mkdtemp()):
            a.put_back_own(own[0]['path'])
        with open(self.save, 'rb') as f:
            self.assertEqual(rw.progress(f.read())['done'], 2)
        self.assertEqual(leagues.own_parked(), [])
        launch.assert_called_once()

    def test_the_rally_in_progress_is_shown_first(self):
        a = self.a
        other = event(3, A_IDS, days=A_DAYS)
        a.league_events = [other, self.ev, event(4, B_IDS, entry={'status': 'finished', 'done': 2, 'totalMs': 1})]
        self.assertEqual(a._league_in_progress(), [])
        self.ev['entry'] = running(1)
        self.assertEqual([e['id'] for e in a._league_in_progress()], [2])
        self.assertIn('RESUME', a._held_hint(self.ev))
        leagues.park(fake_save(self.cal, done=1), 2)
        self.assertIn('CONTINUE puts it back', a._held_hint(self.ev))
        self.assertEqual(a._progress_text(self.ev, 0)[:24], 'SS2 of 2 next · 0:01.000')

    def test_continue_on_a_reinstated_entry_puts_its_rally_back_and_follows_ss2(self):
        """An entry an admin reinstated, its rally set aside as the player's own meanwhile: CONTINUE puts it back as the
        event's and follows the next stage, rather than ending the entry again."""
        a = self.a
        self.ev['entry'] = running(1)
        leagues.park_own(fake_save(self.cal, done=1))                 # set aside while the entry was a DNF
        with saving(self.save) as f:                              # a daily's Rally Weekend in its place
            f.write(rw.apply_weekend(fake_save(self.cal), 'AlsaceS4SaverneShort1Forward', 'Peugeot208Rally4', 57600, 'WT_CLEAR'))
        a.league_run = None
        a._render_strip = mock.Mock()
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game') as launch, \
                mock.patch('acr_daily.saveslot.backup_dir', return_value=tempfile.mkdtemp()), \
                mock.patch('acr_daily.leagueui.messagebox') as box:
            a._league_setup_and_launch(self.ev, CAR)
        box.showwarning.assert_not_called()
        self.assertNotIn('dnf', [x['kind'] for x in self.sent()])
        with open(self.save, 'rb') as f:
            self.assertEqual(leagues.rally_state(f.read(), self.ev)[0], 'this')
        self.assertEqual((leagues.own_parked(), a.league_run['no']), ([], 1))   # out of PUT BACK's list; SS2 next
        launch.assert_called_once()
        self.assertIn('RESUME', a.sub_l.configure.call_args.kwargs['text'])

    def test_the_game_took_its_rally_back_the_counted_stages_are_driven_again(self):
        """Gand92, 13 Nov 2026: SS2 counted, the game's rally back at 1 stage done (quit away from a service park, as
        ACRK's guide warns): the entry ended. Now the counted stages are driven again, for nothing, to get to SS3."""
        a = self.a
        self.ev = ev = event(1, A_IDS, running(2), A_DAYS)             # (six stages over three days)
        for s in ev['stages']:
            s['route'] = ROUTE
        a.league_events = [ev]
        with saving(self.save) as f:
            f.write(fake_save(THREE_DAYS, done=1))
        a.league_run = None
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game'), \
                mock.patch('acr_daily.leagueui.messagebox') as box:
            a._league_setup_and_launch(self.ev, CAR)
        self.assertEqual(self.sent(), [])
        box.showwarning.assert_not_called()
        self.assertIn('reset your rally to SS2. Drive it again to reach SS3', box.showinfo.call_args.args[1])
        self.assertIn('quit the game from a service park', box.showinfo.call_args.args[1])
        run_ = a.league_run
        self.assertEqual((run_['no'], run_['judge'].ch['stageId']), (2, A_IDS[2]))
        self.assertIn('RESUME, then Start Stage (SS2)', a.sub_l.configure.call_args.kwargs['text'])
        # on SS2 again: the timer says it counted already
        on_ss2 = Frame(1.0, 60, 0, 500.0, 500.0, 0.0, CAR['name'], 'Wales 1')
        line = a._league_overlay_state(on_ss2)
        self.assertEqual(line[2][4], 'SS2 counted already · on to SS3')
        # SS2 driven again (were it the same stage as SS3, the judge would start): nothing sent, nothing missed
        a._league_started(run_)
        self.assertTrue(run_['again'])
        self.assertIn('SS2 has already been counted', run_['ignore'])
        run_['judge'].result = {'clockMs': 100000, 'startedAt': 1791482963.0}
        a._league_finished(run_)
        self.assertEqual((self.sent(), run_.get('missed'), run_['ignore'], run_.get('over')), ([], None, None, None))
        self.assertEqual(run_['judge'].ch['stageId'], A_IDS[2])        # (SS3 next, as before)

    def test_a_stage_driven_without_the_app_counts_as_retired_under_the_retirement_rule(self):
        a = self.a
        self.ev = ev = event(1, A_IDS, running(2), A_DAYS)
        ev['rules']['retire'] = 5
        for s in ev['stages']:
            s['route'] = ROUTE
        a.league_events = [ev]
        with saving(self.save) as f:
            f.write(fake_save(THREE_DAYS, done=3))                    # SS3 driven while the app was closed
        a.league_run = None
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game'), \
                mock.patch('acr_daily.leagueui.messagebox') as box:
            a._league_setup_and_launch(ev, CAR)
        self.assertEqual(self.sent(), [{'kind': 'missed', 'eventId': 1, 'no': 2,
                                        'reason': 'SS3 was driven without ACR Daily running'}])
        box.showwarning.assert_not_called()
        self.assertIn('SS3 was driven without ACR Daily running and counts as retired: the slowest time on it + 5 min',
                      box.showinfo.call_args.args[1])
        self.assertEqual((ev['entry']['done'], a.league_run['no'], a.league_run['judge'].ch['stageId']), (3, 3, A_IDS[3]))
        self.assertIn('Start Stage (SS4)', a.sub_l.configure.call_args.kwargs['text'])

    def test_the_game_dropped_its_rally_it_is_set_up_again(self):
        """Geri, 14 Nov 2026, and rzalan, 9 Nov: the event's rally gone from the game. Set up again from SS1 (the
        counted stages driven again for nothing) instead of the entry ending."""
        a = self.a
        self.ev['entry'] = running(1)
        self.write()                                                  # no rally in progress
        a.league_run = None
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game'), \
                mock.patch('acr_daily.saveslot.backup_dir', return_value=tempfile.mkdtemp()), \
                mock.patch('acr_daily.leagueui.messagebox') as box:
            a._league_setup_and_launch(self.ev, CAR)
        self.assertEqual(self.sent(), [])
        self.assertIn('reset your rally to SS1', box.showinfo.call_args.args[1])
        with open(self.save, 'rb') as f:                              # the event's rally, ready for START RALLY
            self.assertTrue(leagues.same_calendar(rw.read_weekend(f.read())['stages'], self.ev))
        self.assertEqual(a.league_run['no'], 1)


def h2h(eid, entry=None):
    """A 1V1's match as the server sends it: an event of a league of its own, no season."""
    return dict(event(eid, B_IDS, entry), kind='h2h', name='Me vs Ann', league='1V1: Me vs Ann', leagueId='h2hA0001',
                seasonId=None)


def cup(eid, entry=None):
    return dict(event(eid, B_IDS, entry), kind='cup', name='Quarter-final: Bob vs Me', league='Autumn Cup', leagueId='abcd1234',
                seasonId=None)


class FollowingLegs(TempDirs):
    """A long event followed through the end of a leg and the start of the next."""

    def setUp(self):
        super().setUp()
        self.save = os.path.join(tempfile.mkdtemp(), 'PlayerDataSaveSlot.sav')
        p = mock.patch('acr_daily.saveslot.SAVE', self.save)
        p.start()
        self.addCleanup(p.stop)
        ev = self.ev = event(3, LONG_IDS, days=LONG_DAYS, entry=running(6))
        ev['rules'] = {}
        for st in ev['stages']:
            st['route'] = ROUTE
        a = self.a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't' * 64}, mock.Mock(), mock.Mock(), mock.Mock()
        a.dailies = {}
        a._league_init()
        a.league_events = [ev]
        a._render_leagues = a.refresh_league_board = a.refresh_leagues = a.toggle_league_view = mock.Mock()
        a._league_send = mock.Mock()
        a._notify, a.offer_comment = mock.Mock(), mock.Mock()
        a._follow(ev, CAR)

    def sent(self):
        return [c.args[0] for c in self.a._league_send.call_args_list]

    def test_the_server_says_it_is_over_only_cancelled_stages_left(self):
        """#126: the last stage cancelled by the stewards, the entry finished without it: no more followed."""
        a, run_ = self.a, self.a.league_run
        a.league_view, a._league_autofollow, a._render_strip = False, mock.Mock(), mock.Mock()
        done = event(3, LONG_IDS, days=LONG_DAYS, entry=dict(running(len(LONG_IDS)), status='finished', totalMs=600000))
        with mock.patch('acr_daily.leagues.pending', return_value=[]):
            run_['judge'].state = 'running'               # on the cancelled stage right now: left to end it
            a._set_league_events([done], '')
            self.assertFalse(run_.get('over'))
            run_['judge'].state = 'idle'
            a._set_league_events([done], '')
        self.assertTrue(run_['over'])
        self.assertEqual(a.drive_target, 'daily')
        self.assertIn('finished: 10:00', a.sub_l.configure.call_args.kwargs['text'])

    def test_the_end_of_a_leg_says_continue_and_its_next_stage_needs_the_next_leg(self):
        a, run_ = self.a, self.a.league_run
        self.assertEqual(run_['no'], 6)
        run_['wait'] = {'result': {}}
        with mock.patch.object(a, '_league_send_stage', return_value=(300000, 0)):
            a._league_stage_done(run_, {'time': 300.0, 'penalty': 0.0})
        self.assertEqual((run_['no'], run_['new_leg']), (7, 2))
        self.assertIn('Leg 1 of the rally is done', a.sub_l.configure.call_args.kwargs['text'])
        self.assertIn('click CONTINUE on the event', a.sub_l.configure.call_args.kwargs['text'])
        self.assertEqual(a._league_overlay_state(None)[2][4], 'Next: leg 2 · CONTINUE on the event')
        # ... as do the notification and the stage's card: the game is at its main menu, as if it were over (#125)
        self.assertIn('Next: leg 2 · CONTINUE on the event', a._notify.call_args.args[2])
        self.assertIn('Next: leg 2 · CONTINUE on the event', a.offer_comment.call_args.args[1])
        # SS8 started with leg 1's calendar still in the game: not counted, CONTINUE asked for
        with saving(self.save) as f:
            f.write(fake_save(as_saved(leagues.calendar(self.ev, 0))))
        a._league_started(run_)
        self.assertIn('starts leg 2', run_['ignore'])
        self.assertEqual(self.sent(), [])

    def test_a_legs_first_stage_counts_from_its_own_rally_weekend(self):
        a = self.a
        self.ev['entry'] = running(7)
        a._follow(self.ev, CAR)
        run_ = a.league_run
        with saving(self.save) as f:
            f.write(fake_save(as_saved(leagues.calendar(self.ev, 1))))   # (CONTINUE set leg 2 up)
        run_['judge']._start_wall = 1791482963.0
        a._league_started(run_)
        self.assertIsNone(run_['ignore'])
        self.assertEqual(self.sent()[-1], {'kind': 'begin', 'eventId': 3, 'no': 7, 'at': 1791482963000})
        run_['no'], run_['judge']._start_wall = 8, 1791483163.0          # SS9: leg 2, 1 stage done in it
        with saving(self.save) as f:
            f.write(fake_save(as_saved(leagues.calendar(self.ev, 1)), done=1))
        a._league_started(run_)
        self.assertEqual(self.sent()[-1]['no'], 8)


class LastStageReloaded(TempDirs):
    """The game loads a rally's last stage again by itself after its finish (issue #109; tomi.adam, event 596 "Peugeot
    Sprint 01", A, B, service, A, B, 10 Dec 2026: SS4's finish real, its result awaited, then a DNF "the event's stages
    changed in the game" read off the save the game had moved on to). Its result still goes; no DNF."""
    A, B = B_IDS
    T0 = 1791482963.0

    def setUp(self):
        super().setUp()
        self.save = os.path.join(tempfile.mkdtemp(), 'PlayerDataSaveSlot.sav')
        p = mock.patch('acr_daily.saveslot.SAVE', self.save)
        p.start()
        self.addCleanup(p.stop)
        ev = self.ev = event(596, [self.A, self.B, self.A, self.B], entry=running(3))
        ev['rules'] = {}
        for k, st in enumerate(ev['stages']):
            st['route'], st['track'] = ROUTE, 'Wales A' if k % 2 == 0 else 'Wales B'
            st['service'] = k in (0, 2)                                # (a service park before SS3)
        self.cal = as_saved(leagues.calendar(ev, 0))
        self.done = [entry(sid, [run(CAR['id'], [60.0 + k, 120.0 + k], 0)], self.T0 - 3000 + 600 * k)
                     for k, sid in enumerate(ev['stages'][x]['stageId'] for x in range(3))]
        a = self.a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't' * 64}, mock.Mock(), mock.Mock(), mock.Mock()
        a.dailies = {}
        a._league_init()
        a.league_events = [ev]
        a._render_leagues = a.refresh_league_board = a.refresh_leagues = a.toggle_league_view = mock.Mock()
        a._league_send = mock.Mock()
        a._follow(ev, CAR)

    def sent(self):
        return [c.args[0] for c in self.a._league_send.call_args_list]

    def write(self, cal, done, results):
        with saving(self.save) as f:
            f.write(fake_save(cal, done=done, results=list(results)))

    def drive_ss4(self):
        a, run_ = self.a, self.a.league_run
        self.assertEqual((run_['no'], run_['judge'].ch['stageId']), (3, self.B))
        self.write(self.cal, 3, self.done)
        run_['judge']._start_wall = self.T0
        a._league_started(run_)                                       # SS4 in the event's rally, 3 stages done
        self.assertIsNone(run_['ignore'])
        self.assertEqual(self.sent(), [{'kind': 'begin', 'eventId': 596, 'no': 3, 'at': int(self.T0 * 1000)}])
        run_['judge'].result = {'clockMs': 250705, 'startedAt': self.T0}
        a._league_finished(run_)
        self.assertTrue(run_['wait'])
        return a, run_

    def reload_frames(self):
        """SS4 on its start line again, then its clock going (the game's reload, driven a moment)."""
        return [Frame(100.0 + i * 0.05, 9000 + i, c, 0.0, 0.0, 0.0, CAR['name'], 'Wales B')
                for i, c in enumerate((0, 0, 50, 1500))]

    def assert_finished(self, run_, time_ms, pen_ms=0):
        kinds = [x['kind'] for x in self.sent()]
        self.assertNotIn('dnf', kinds, self.sent())
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['timeMs'], st['penaltyMs']), ('stage', 3, time_ms, pen_ms))
        self.assertEqual((self.ev['entry']['status'], self.ev['entry']['done'], run_.get('over')), ('finished', 4, True))

    def test_the_games_save_after_its_reload_holds_another_calendar_the_result_still_goes(self):
        a, run_ = self.drive_ss4()
        for f in self.reload_frames():                                # (the reload while its result is awaited)
            a._league_tick(f, False)
        self.assertEqual(len(self.sent()), 1)
        # the save the game wrote with SS4's result, moved on past the rally's end: a calendar not the event's (the mod's
        # save on the last stage, another calendar's, issue #109)
        moved = self.cal + [(0, self.A, 61200.0, 'NoZone')]
        self.write(moved, 4, self.done + [entry(self.B, [run(CAR['id'], [120.0, 250.705], 0)], self.T0 + 260)])
        self.assertIn('stages', leagues.changed_in_game(rw.read_weekend(open(self.save, 'rb').read()), self.ev))
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            a._league_check_official()
        self.assert_finished(run_, 250705)
        for f in self.reload_frames():                                # (and driven again after: nothing more)
            a._league_tick(f, False)
        self.assertEqual(len(self.sent()), 2)

    def test_its_settings_changed_in_the_save_with_the_events_calendar_still_a_dnf(self):
        # (the calendar the event's, a rule not: no reload, a real change; kept)
        a, run_ = self.drive_ss4()
        b = bytearray(fake_save(self.cal, done=4, results=self.done + [
            entry(self.B, [run(CAR['id'], [120.0, 250.705], 0)], self.T0 + 260)]))
        b[rw.read_weekend(bytes(b))['data'] + rw.DAMAGE] = 0
        with saving(self.save) as f:
            f.write(bytes(b))
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            a._league_check_official()
        st = self.sent()[-1]
        self.assertEqual((st['kind'], st['no'], st['reason']), ('dnf', 3, 'the event\'s damage changed in the game'))

    def test_no_result_in_the_save_the_time_at_the_finish_line_goes(self):
        # (set up in the running game: the game on SS4 again, its result never saved; the finish line's time after
        # FINISH_FALLBACK_S, as for a game frozen on its results)
        import types
        from acr_daily import ingamedrive
        a, run_ = self.a, self.a.league_run
        setup = ingamedrive.setup_of(leagues.calendar(self.ev, 0), CAR['id'], self.ev.get('rules'))
        run_['ingame'] = {'setup': setup, 'first': 0}
        st = setup['stages'][3]
        live = {'track': st['track'], 'weather': st['weather'], 'start': int(st['start']), 'speed': 0, 'wet': st['wet'],
                'grip': 4, 'random': False, 'dynamic': False, 'index': 3}
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value, pulse.penalty.return_value = True, 'weekend', (2000, False)
        pulse.in_menus.return_value = False
        a._pulse = lambda: pulse
        a.shm = mock.Mock()
        a.shm.read.return_value = types.SimpleNamespace(track='Wales B', clock_ms=250705)
        with mock.patch('acr_daily.ingamedrive.live_setup', return_value=live):
            a, run_ = self.drive_ss4()
        self.assertEqual(run_['wait']['ingameChanged'], [])
        a.shm.read.return_value = types.SimpleNamespace(track='Wales B', clock_ms=0)   # (the game's reload)
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            for f in self.reload_frames():
                a._league_tick(f, False)
            a._league_check_official()
            self.assertEqual([x['kind'] for x in self.sent()], ['begin'])   # (waits: the game may still save it)
            run_['wait']['live']['at'] -= 91
            a._league_check_official()
        self.assert_finished(run_, 250705, 2000)

    def frozen_ss4(self, **said):
        """SS4 of a rally DRIVE set up with the game closed (its save), finished; the game frozen on it, then closed, nothing saved.
        said: what the stage as the game ran it has otherwise than the event's."""
        import types
        from acr_daily import ingamedrive
        a = self.a
        st = ingamedrive.setup_of(leagues.calendar(self.ev, 0), CAR['id'], self.ev.get('rules'))['stages'][3]
        live = {'track': st['track'], 'weather': st['weather'], 'start': int(st['start']), 'speed': 0, 'wet': st['wet'],
                'grip': 4, 'random': False, 'dynamic': False, 'index': 3}
        live.update(said)
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value, pulse.penalty.return_value = True, 'weekend', (2000, False)
        pulse.in_menus.return_value = False
        a._pulse = lambda: pulse
        a.shm = mock.Mock()
        a.shm.read.return_value = types.SimpleNamespace(track='Wales B', clock_ms=250705)
        with mock.patch('acr_daily.ingamedrive.live_setup', return_value=live if live['track'] else None):
            a, run_ = self.drive_ss4()
        self.assertNotIn('ingameChanged', run_['wait'])
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), mock.patch('acr_daily.settings.append_result'):
            a._league_check_official()
            self.assertEqual([x['kind'] for x in self.sent()], ['begin'])        # (the game may still save it)
            pulse.alive.return_value = False                                      # (frozen: the mod silent)
            a._league_check_official()
            if run_.get('wait') and run_['wait'].get('leftAt'):
                run_['wait']['leftAt'] -= 30
                a._league_check_official()
        return a, run_

    def test_set_up_with_the_game_closed_then_frozen_at_the_finish(self):
        """Tried in the game 1 Jan 2027: the same freeze gave the time for a rally set up in the running game, a DNF for this one."""
        _a, run_ = self.frozen_ss4()
        self.assert_finished(run_, 250705, 2000)

    def test_set_up_with_the_game_closed_but_not_as_the_event_has_it_waits_for_the_save(self):
        for said in ({'weather': 6}, {'wet': 0.9}, {'index': 4}, {'track': ''}):       # ('': the mod says nothing of the stage)
            with self.subTest(said):
                self.setUp()
                _a, run_ = self.frozen_ss4(**said)
                self.assertNotIn('asSetUp', run_['wait'])
                self.assertEqual([x['kind'] for x in self.sent()], ['begin'])

    def test_the_stage_left_as_the_save_settles_waits_for_its_penalties(self):
        # (as a daily's: test_app.py test_left_before_the_save_is_read_waits_for_its_penalties)
        a, run_ = self.drive_ss4()
        w = run_['wait']
        w['live'], w['ingameChanged'] = {'penaltyMs': 2000, 'dq': False, 'at': time.time()}, []
        a._left_stage, a._still_there = (lambda *x: True), (lambda x: False)
        with mock.patch('acr_daily.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.settings.append_result'):
            w['leftAt'] = time.time() - 1
            a._league_check_official()                                  # (the save from before: read)
            with saving(self.save) as f:
                f.write(fake_save(self.cal, done=4, results=self.done + [
                    entry(self.B, [run(CAR['id'], [120.0, 250.705], 17)], self.T0 + 260)]))
            w['leftAt'] = time.time() - 3
            with mock.patch('acr_daily.saveslot.SETTLE_S', 10):
                a._league_check_official()
            self.assertEqual([x['kind'] for x in self.sent()], ['begin'])
            a._league_check_official()
        self.assert_finished(run_, 250705, 17000)


class Matches(TempDirs):
    """1V1s and cup matches in the LEAGUES view (on a Tk window that is never shown): tagged, the other driver
    named, listed before league events, driven as they are."""

    def setUp(self):
        super().setUp()
        from test_app import tk_root
        import tkinter as tk
        self.root = tk_root()
        self.addCleanup(self.root.destroy)
        a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't' * 64, 'name': 'Me'}, mock.Mock(), self.root, mock.Mock()
        a.dailies = {}
        a._league_init()
        a.league_box, a.league_strip, a.daily_box = tk.Frame(self.root), tk.Frame(self.root), tk.Frame(self.root)
        a.league_rows = tk.Frame(a.league_box)
        a.league_rows.pack(fill='x')
        a._build_browser(a.league_box)                        # (RALLIES: its list, browserui.py)
        a.daily_box.pack()
        a.refresh_league_board = mock.Mock()
        self.a = a

    def said(self, w):
        from test_inbox import texts
        return texts(w)

    def test_after_a_run_that_did_not_count_the_button_says_drive_again(self):
        a = self.a
        ev = event(7, B_IDS)
        a.league_events, a.league_sel, a.drive_target = [ev], 7, 'league'
        a.league_run = {'ev': ev, 'no': 0, 'car': CAR, 'judge': mock.Mock(), 'missed': None}
        a._render_leagues()
        self.assertIn('FOLLOWING', self.said(a.league_rows))
        a.league_run['missed'] = 'the event\'s weather changed in the game\'s menus'
        a._render_leagues()
        said = self.said(a.league_rows)
        self.assertIn('DRIVE AGAIN  ›', said)
        self.assertNotIn('FOLLOWING', said)

    def test_the_other_driver_from_the_names(self):
        self.assertEqual(leagueui.opponent(h2h(1), 'Me'), 'Ann')
        self.assertEqual(leagueui.opponent(cup(1), 'me'), 'Bob')
        self.assertEqual(leagueui.opponent(dict(h2h(1), name='Friday duel'), 'Me'), 'Ann')   # (its league names them)
        self.assertIsNone(leagueui.opponent(cup(1), 'Someone else'))                         # (renamed since)
        self.assertIsNone(leagueui.opponent(event(1, B_IDS), 'Me'))
        # the server names the other driver as they are now: that wins over the names in the match's title
        self.assertEqual(leagueui.opponent(dict(cup(1), opponent={'steamId': '1', 'name': 'Bobby'}), 'Someone else'), 'Bobby')
        # a team match (server src/teammatch.js): the other team, its tag in its name
        self.assertEqual(leagueui.opponent(dict(h2h(1), opponent={'steamId': None, 'name': '[BLU] Blue Rally'}), 'Me'), '[BLU] Blue Rally')

    def test_team_score(self):
        # a team match's teams on the timing sheet's title, best first; nothing for a match with its results hidden
        board = {'match': {'scoring': {'by': 'time'}, 'teams': [{'tag': 'RED', 'score': 1320000, 'rank': 2},
                                                               {'tag': 'BLU', 'score': 1255000, 'rank': 1}]}}
        self.assertEqual(leagueui.team_score(board), 'BLU 20:55.000 – RED 22:00.000')
        board = {'match': {'scoring': {'by': 'places'}, 'teams': [{'tag': 'RED', 'score': 5, 'rank': 1}, {'name': 'Blue', 'score': None}]}}
        self.assertEqual(leagueui.team_score(board), 'RED 5 places – Blue –')
        self.assertIsNone(leagueui.team_score({'match': {'scoring': {'by': 'time'}, 'teams': [{'tag': 'RED'}, {'tag': 'BLU'}]}}))
        self.assertIsNone(leagueui.team_score({}))

    def test_each_tab_shows_its_own_kind(self):
        a = self.a
        a.league_view = True
        a.league_events = [dict(event(1, B_IDS), kind='league'), h2h(2), cup(3), event(4, B_IDS)]   # (4: an older server's)
        a._show_board_title = a._fill_tree = mock.Mock()       # (the timing sheet: not on this window)
        a._render_leagues()                                   # RALLIES: the championships' rounds (and rallies) only
        said = self.said(a.league_rows)
        self.assertEqual(a.league_sel, 1)                    # the first listed: picked, in full
        self.assertEqual([x for x in said if x in ('Me vs Ann', 'Quarter-final: Bob vs Me', 'Round 1', 'Round 4')], ['Round 1'])
        self.assertTrue(any(x.startswith('TEST') for x in said))   # a league's event: its league
        self.assertEqual(a.browse_tree.get_children(), ('1', '4'))   # every one in the list under it
        for kind, sel, name, tag in (('h2h', 2, 'Me vs Ann', '1V1 · VS ANN'), ('cup', 3, 'Quarter-final: Bob vs Me', 'CUP · AUTUMN CUP · VS BOB')):
            a.toggle_league_view(True, kind)                  # 1V1, CUPS: their matches, tagged, the other driver named
            said = self.said(a.league_rows)
            self.assertEqual(a.league_sel, sel)
            self.assertIn(name, said)
            self.assertIn(tag, said)
            self.assertNotIn('Round 1', said)
        # a rally in progress first, whatever it is; then what can still be driven
        a.league_events = [dict(event(1, B_IDS), kind='league', entry=running(1)), h2h(2, {'status': 'finished', 'done': 2,
                                                                                         'totalMs': 1}), cup(3)]
        self.assertEqual([e['id'] for e in sorted(a.league_events, key=leagueui.listed_order)], [1, 3, 2])

    def test_rallies_in_a_list_that_scrolls(self):
        """RALLIES (from 0.1.6): the one picked in full and every one in a list under it, as a game's server browser:
        a championship's round and a rally (anyone's) each in its colour, ALL / CHAMPIONSHIPS / RALLIES, the headings
        sort, a click picks one, a double click drives it. Before, the window listed four events: the rest were only on
        the website, where nothing is driven (7 leagues, 9 events open, 2026-11-15)."""
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        rally = lambda i, who, n: dict(event(i, B_IDS), kind='event', name='Rally %d' % i, organizer=who, drivers=n, closes=9e12 + i)
        a.league_events = [dict(event(1, B_IDS), closes=9e12 + 1, drivers=3), rally(2, 'Ben', 2), dict(event(3, B_IDS), closes=9e12 + 3, drivers=9),
                           rally(4, 'Cat', 4), h2h(5)]
        a._render_leagues()
        t = a.browse_tree
        self.assertEqual(t.get_children(), ('1', '2', '3', '4'))                  # (the 1V1 on its own tab)
        self.assertEqual(list(t.item('2', 'values')[:2]), ['Rally 2', 'Rally by Ben'])
        self.assertEqual(list(t.item('1', 'values')[:2]), ['Round 1', 'Test'])
        self.assertTrue(str(t.item('1', 'values')[6]).startswith('Closes in '))
        self.assertEqual((str(t.item('1', 'image')[0]), str(t.item('2', 'image')[0])), (str(a._kind_img['league']), str(a._kind_img['event'])))
        self.assertEqual(t.selection(), ('1',))                                    # the one picked, shown in full over it
        self.assertEqual([a._browse_tabs[k].cget('text') for k in ('all', 'league', 'event')], ['ALL  4', 'CHAMPIONSHIPS  2', 'RALLIES  2'])
        a.browse_filter('event')
        self.assertEqual(t.get_children(), ('2', '4'))
        a.browse_filter('all')
        for order in (('2', '1', '4', '3'), ('3', '4', '1', '2'), ('1', '2', '3', '4')):   # DRIVERS: up, down, the app's order
            a.browse_sort('drivers')
            self.assertEqual(t.get_children(), order)
        t.selection_set('4')                                                       # a click: picked, in full over the list
        self.root.update()
        self.assertEqual(a.league_sel, 4)
        self.assertIn('RALLY BY CAT', self.said(a.league_rows))
        self.assertEqual(t.selection(), ('4',))
        a.league_drive = mock.Mock()
        a._browse_drive()                                                          # a double click (or Enter): DRIVE
        a.league_drive.assert_called_once_with(4)
        a.league_events[3]['entry'] = {'status': 'finished', 'done': 2, 'totalMs': 1000, 'car': CAR['name']}
        a._render_leagues()
        self.assertEqual(t.item('4', 'values')[6], 'Finished · 0:01.000')
        a._browse_drive()                                                          # (driven already: nothing)
        a.league_drive.assert_called_once_with(4)

    def test_public_championships_in_the_list_to_join(self):
        """RALLIES: the public championships I'm not in are rows too (GET /api/leagues): picked, JOIN over the list (a
        double click joins); joined, their rounds come into the list."""
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        champ = {'id': 'abcd2345', 'name': 'Winter Series', 'owner': 'Ann', 'members': 12, 'events': 5, 'openEvents': 2,
                 'about': 'Five rounds, one a week.'}
        a.champ_rows = [champ, {'id': 'zzzz9999', 'name': 'ACR Daily Cup', 'official': True, 'members': 40, 'events': 3}]
        a.league_events = [dict(event(1, B_IDS), closes=9e12 + 1, drivers=3)]
        a._render_leagues()
        t = a.browse_tree
        self.assertEqual(t.get_children(), ('1', 'L:abcd2345', 'L:zzzz9999'))     # after the events, one under another
        self.assertEqual([str(v) for v in t.item('L:abcd2345', 'values')], ['Winter Series', 'Championship by Ann', '', '',
                                                                            '5', '12', 'Join · 2 rounds open'])
        self.assertEqual(t.item('L:zzzz9999', 'values')[1], 'Official championship')
        self.assertEqual(a._browse_tabs['league'].cget('text'), 'CHAMPIONSHIPS  3')
        t.selection_set('L:abcd2345')                                              # picked: over the list, to JOIN
        self.root.update()
        self.assertEqual(a.champ_sel, 'abcd2345')
        said = self.said(a.league_rows)
        self.assertIn('Winter Series', said)
        self.assertIn('JOIN  ›', said)
        self.assertEqual(t.selection(), ('L:abcd2345',))
        a.refresh_leagues = mock.Mock()
        with mock.patch('acr_daily.leagueui.messagebox.askyesno') as asked, \
                mock.patch('acr_daily.leagueui.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)), \
                mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            a._browse_drive()                                                      # a double click (or Enter): JOIN
        asked.assert_not_called()
        a.api.league_join.assert_called_once_with('abcd2345')
        a.refresh_leagues.assert_called_once()
        self.assertEqual([x['id'] for x in a.champ_rows], ['zzzz9999'])
        self.assertIsNone(a.champ_sel)
        # no events at all: the championships to join, the first over the list
        a.league_events = []
        a._render_leagues()
        self.assertEqual(t.get_children(), ('L:zzzz9999',))
        self.assertIn('ACR Daily Cup', self.said(a.league_rows))

    def test_public_championships_come_with_the_events_without_mine(self):
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        a.api.my_events.return_value = {'events': []}
        a.api.leagues.return_value = {'public': [{'id': 'abcd2345', 'name': 'A'}, {'id': 'mine0001', 'name': 'B'}],
                                      'mine': [{'id': 'mine0001'}]}
        with mock.patch('acr_daily.leagueui.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)), \
                mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            a.refresh_leagues()
        self.assertEqual([x['id'] for x in a.champ_rows], ['abcd2345'])

    def bg_now(self):
        """The server's calls (leagueui._bg) and their answers on the spot."""
        return mock.patch('acr_daily.leagueui.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)), \
            mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x))

    def test_a_private_championship_asked_to_join(self):
        """A private championship (server 0043) is a row as any: ASK TO JOIN (a word to its admins, asked for), then
        'Asked to join' with TAKE IT BACK; declined, when the driver can ask again."""
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        a.league_events = []
        a.champ_rows = leagues.champ_rows({'private': [{'id': 'priv0001', 'name': 'Night Owls', 'public': False, 'owner': 'Olga',
                                                         'members': 4, 'events': 2}]}, 0)
        a._render_leagues()
        t = a.browse_tree
        self.assertEqual(t.item('L:priv0001', 'values')[6], 'Private · ask to join')
        said = self.said(a.league_rows)
        self.assertIn('ASK TO JOIN  ›', said)
        self.assertIn('Private: the admins accept drivers.', said)
        self.assertNotIn('JOIN  ›', said)
        a.refresh_leagues = mock.Mock()
        t1, t2 = self.bg_now()
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value='  Fast on gravel  ') as asked, t1, t2:
            a._browse_drive()                                                      # a double click: ASK TO JOIN
        self.assertIn('Request to join Night Owls.', asked.call_args.args[1])
        a.api.league_apply.assert_called_once_with('priv0001', 'Fast on gravel')
        self.assertIn('You requested to join Night Owls', a.sub_l.configure.call_args.kwargs['text'])
        a._render_leagues()
        self.assertEqual(t.item('L:priv0001', 'values')[6], 'Asked to join')
        self.assertIn('WITHDRAW THE REQUEST', self.said(a.league_rows))
        with mock.patch('acr_daily.leagueui.simpledialog.askstring') as asked2, t1, t2:
            a._browse_drive()                                                      # (asked already: nothing)
        asked2.assert_not_called()
        with mock.patch('acr_daily.leagueui.messagebox.askyesno', return_value=True), t1, t2:
            a.champ_withdraw('priv0001')
        a.api.league_withdraw.assert_called_once_with('priv0001')
        # cancelled: nothing sent; declined: until when
        a.api.league_apply.reset_mock()
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value=None), t1, t2:
            a.champ_ask('priv0001')
        a.api.league_apply.assert_not_called()
        rows = leagues.champ_rows({'private': [{'id': 'priv0001', 'name': 'Night Owls', 'public': False}],
                                   'applied': [{'id': 'priv0001', 'status': 'declined', 'at': 1, 'again': 4e12}]}, 1e12)
        self.assertEqual(rows[0]['_state'], 'declined')
        a.champ_rows = rows
        a._render_leagues()
        self.assertTrue(t.item('L:priv0001', 'values')[6].startswith('Declined · ask again '))
        self.assertTrue(any(x.startswith('Your request was declined. You can submit a new request from ') for x in self.said(a.league_rows)))

    def test_a_championship_i_run_its_requests_to_join_and_a_driver_added(self):
        """One I run (server 0043): a row with the requests waiting, a line over the list; picked: each driver asking,
        their word, ACCEPT / DECLINE; ADD A DRIVER finds one by name."""
        from test_inbox import click, find
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        lg = {'public': [{'id': 'open0001', 'name': 'Open Club', 'public': True, 'members': 9}],
              'private': [{'id': 'priv0001', 'name': 'Night Owls', 'public': False, 'members': 4},
                          {'id': 'priv0002', 'name': 'Old Club', 'public': False, 'members': 2}],
              'mine': [{'id': 'priv0001', 'role': 'owner'}, {'id': 'priv0002', 'role': 'member'}],
              'applications': [{'leagueId': 'priv0001', 'league': 'Night Owls', 'steamId': '76561198000000003', 'name': 'Ann',
                                'message': 'Fast on gravel', 'at': 0}]}
        a.champ_rows = leagues.champ_rows(lg, 0)
        self.assertEqual([(x['id'], x['_state']) for x in a.champ_rows], [('priv0001', 'run'), ('open0001', 'join')],
                         'the one with a request first; one I am only in: not a row')
        a.league_events = [dict(event(1, B_IDS), closes=9e12 + 1)]
        a._render_leagues()
        self.assertEqual(a.browse_tree.item('L:priv0001', 'values')[6], '1 request to join')
        click(find(a.league_rows, '1 request to join Night Owls  ›'))           # the line over the list: picks it
        self.assertEqual(a.champ_sel, 'priv0001')
        said = self.said(a.league_rows)
        for x in ('Ann', '“Fast on gravel”', 'ACCEPT', 'DECLINE', 'ADD A DRIVER  ›'):
            self.assertIn(x, said)
        a.refresh_leagues = mock.Mock()
        t1, t2 = self.bg_now()
        with t1, t2:
            click(find(a.league_rows, 'ACCEPT'))
        a.api.league_answer.assert_called_once_with('priv0001', '76561198000000003', True)
        self.assertEqual(a.sub_l.configure.call_args.kwargs['text'], 'Ann has been added to Night Owls and notified.')
        # ADD A DRIVER: by name; several: the whole name asked for; one: asked first, then added
        a.api.players.return_value = [{'steamId': '76561198000000004', 'name': 'Ben'}, {'steamId': '76561198000000005', 'name': 'Benny'}]
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value='ben'), \
                mock.patch('acr_daily.leagueui.messagebox.askyesno', return_value=True) as sure, t1, t2:
            a.champ_add('priv0001')
        self.assertEqual(sure.call_args.args[1], 'Add Ben to Night Owls?')
        a.api.league_add.assert_called_once_with('priv0001', '76561198000000004')
        a.api.players.return_value = [{'steamId': '1', 'name': 'Benjamin'}, {'steamId': '2', 'name': 'Benny'}]
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value='ben'), \
                mock.patch('acr_daily.leagueui.messagebox.showinfo') as info, t1, t2:
            a.champ_add('priv0001')
        self.assertIn('Several drivers found: Benjamin, Benny.', info.call_args.args[1])
        self.assertEqual(a.api.league_add.call_count, 1)

    def test_a_private_rally_asks_for_its_code(self):
        """A private rally without its code (server 0043, X-ACR-Locked): listed with a lock; DRIVE (and a double click)
        asks for its code; right, it is the driver's to DRIVE."""
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        locked = dict(event(4, B_IDS), kind='event', name='Night Sprint', organizer='Ben', public=False, locked=True, closes=9e12 + 4)
        a.league_events = [dict(event(1, B_IDS), closes=9e12 + 9), locked]
        a._render_leagues()
        t = a.browse_tree
        self.assertEqual(t.get_children(), ('1', '4'), 'what can be driven first')
        self.assertEqual(list(t.item('4', 'values')[1:2]) + [t.item('4', 'values')[6]], ['Rally by Ben', 'Private · enter its code'])
        a.select_league_event(4)
        said = self.said(a.league_rows)
        self.assertIn('ENTER CODE  ›', said)
        self.assertIn('RALLY BY BEN · PRIVATE', said)
        self.assertIn('Private: enter the code to take part. The organizer provides it.', said)
        a.refresh_leagues = mock.Mock()
        a._league_setup_and_launch = mock.Mock()
        t1, t2 = self.bg_now()
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value=' abcd-efgh ') as asked, t1, t2:
            a.league_drive(4)
        self.assertEqual(asked.call_args.args[1], 'The code of Night Sprint:')
        a.api.rally_code.assert_called_once_with(4, 'abcd-efgh')
        a._league_setup_and_launch.assert_not_called()
        self.assertNotIn('locked', locked)
        self.assertEqual(a.sub_l.configure.call_args.kwargs['text'], 'You have entered Night Sprint. Use DRIVE to start.')
        # a wrong code: said, still locked
        locked['locked'] = True
        a.api.rally_code.side_effect = leagueui.ApiError('wrong code')
        with mock.patch('acr_daily.leagueui.simpledialog.askstring', return_value='x'), \
                mock.patch('acr_daily.leagueui.messagebox.showwarning') as warn, t1, t2:
            a._browse_drive()
        self.assertEqual(warn.call_args.args[1], "Couldn't enter Night Sprint: wrong code")
        self.assertTrue(locked['locked'])

    def test_1v1_in_one_column(self):
        """Every tab in one column (from 0.1.6): the one picked in full, the others under it, never beside it."""
        a = self.a
        a.league_view = True
        a._show_board_title = a._fill_tree = mock.Mock()
        a.league_events = [h2h(2), h2h(6), h2h(7)]
        a.toggle_league_view(True, 'h2h')
        self.root.update()
        cols = {(w.grid_info().get('column'), w.grid_info().get('columnspan')) for w in a.league_rows.winfo_children()
                if w.winfo_manager() == 'grid'}
        self.assertEqual(cols, {(0, 2)})

    def test_more_matches_than_fit_as_cards(self):
        """1V1 and CUPS keep their cards: more matches than fit (SHOWN), the others slim, LISTED of them, the rest in a
        drop-down after them."""
        import tkinter as tk
        from test_inbox import click, find
        a = self.a
        a.league_view, a.league_kind = True, 'h2h'
        a._show_board_title = a._fill_tree = mock.Mock()
        rounds = lambda: [x for x in self.said(a.league_rows) if x.startswith('Round ')]
        evs = [dict(h2h(i), name='Round %d' % i, closes=9e12 + i) for i in range(1, 11)]
        a.league_events = evs[:4]                             # 4: the cards as ever
        a._render_leagues()
        self.assertEqual(rounds(), ['Round 1', 'Round 2', 'Round 3', 'Round 4'])
        a.league_events = evs[:8]                             # 8: every one of them, the others slim
        a._render_leagues()
        said = self.said(a.league_rows)
        self.assertEqual(rounds(), ['Round %d' % i for i in range(1, 9)])
        self.assertTrue(any(x.startswith('1V1 · VS ANN · Closes in ') for x in said))
        self.assertFalse([x for x in said if 'more event' in x])
        a.league_events = evs                                 # 10: LISTED beside it, the rest in a drop-down
        a._render_leagues()
        self.assertEqual(rounds(), ['Round %d' % i for i in range(1, 2 + leagueui.LISTED)])
        with mock.patch.object(tk.Menu, 'tk_popup', autospec=True) as popup:
            click(find(a.league_rows, '2 more events  ▾'))
        menu = popup.call_args.args[0]
        self.assertEqual([menu.entrycget(i, 'label').split('  ·  ')[0] for i in range(menu.index('end') + 1)], ['Round 9', 'Round 10'])
        menu.invoke(1)
        self.assertEqual(a.league_sel, 10)
        self.assertFalse(a.browse_box.winfo_manager())       # (no list on 1V1)

    def test_one_auto_switch_at_the_top_for_everything(self):
        import time
        import tkinter as tk
        from acr_daily import app as app_mod
        from test_inbox import click
        a = self.a
        a.league_view = True
        a.league_events = [dict(event(1, B_IDS), kind='league'), h2h(2), cup(3)]
        a._show_board_title = a._fill_tree = mock.Mock()
        a.s.update(autoDrive=False, overlay={})
        for kind in ('league', 'h2h', 'cup'):                 # no AUTO by any event's DRIVE
            a.league_kind, a.league_sel = kind, None
            a._render_leagues()
            self.assertNotIn('AUTO', self.said(a.league_rows), kind)
        head = tk.Frame(self.root)
        a._build_auto_switch(head)                            # the one switch (on the settings page: settingsui.py)
        self.assertEqual(self.said(head).count('AUTO'), 1)
        track = lambda: a.auto_sw.itemcget(a.auto_sw.find_all()[0], 'fill')

        def settled():                                        # (the knob's slide: Tk's timers, run)
            for _ in range(20):
                self.root.update()
                time.sleep(0.01)
        self.assertEqual((a.auto_lbl.cget('fg'), track()), (app_mod.FG2, app_mod.BG))           # off
        with mock.patch('acr_daily.autodrive.player_keys', return_value={}), \
                mock.patch('acr_daily.autodrive.describe_keys', return_value='Enter'), \
                mock.patch('acr_daily.app.messagebox.askyesno') as ask:
            click(a.auto_sw)
        ask.assert_not_called()
        self.assertIn('keys: Enter', a.sub_l.configure.call_args.kwargs['text'])
        settled()
        self.assertTrue(a.s['autoDrive'])
        self.assertEqual((a.auto_lbl.cget('fg'), track()), (app_mod.WHITE, app_mod.ACC))      # on: red
        click(a.auto_lbl)                                     # off again (no question asked)
        settled()
        self.assertFalse(a.s['autoDrive'])
        self.assertEqual(track(), app_mod.BG)

    def test_a_match_in_progress_over_the_dailies(self):
        a = self.a
        a.league_events = [h2h(2, running(1))]
        a._render_strip()
        self.assertTrue(any(x.startswith('MATCH IN PROGRESS · 1V1 · VS ANN') for x in self.said(a.league_strip)))

    def test_its_page_on_the_website(self):
        a = self.a
        a.league_view = True
        a.api.configured, a.api.base = True, 'https://acr-daily.acr-daily-server.workers.dev'
        a.league_events, a.league_kind = [cup(3)], 'cup'
        a._render_leagues()
        from test_inbox import click, find
        with mock.patch('acr_daily.inboxui.webbrowser.open') as web:
            click(find(a.league_rows, 'Cup ›'))
        web.assert_called_once_with('https://acrdaily.com/cup/abcd1234')

    def test_drive_sets_a_match_up_as_any_event(self):
        a = self.a
        ev = h2h(2)
        for s in ev['stages']:
            s['route'] = ROUTE
        a.league_events = [ev]
        a._league_setup_and_launch = mock.Mock()
        with mock.patch('acr_daily.saveslot.game_running', return_value=False):
            a.league_drive(2)
        a._league_setup_and_launch.assert_called_once_with(ev, CAR)

    def test_a_stage_begun_and_not_finished_asks_before_its_dnf(self):
        """(issue #202: a PC frozen on SS2, CONTINUE, and "DNF: SS2 started again" with no word before it)"""
        a, ev = self.a, h2h(2)
        for s in ev['stages']:
            s['route'] = ROUTE
        a.league_events, a._league_setup_and_launch = [ev], mock.Mock()
        for on, yes, asked, goes in ((1, False, 1, 0), (1, True, 1, 1), (None, True, 0, 1), (0, True, 0, 1)):
            ev['entry'] = dict({'status': 'running', 'done': 1, 'totalMs': 1, 'car': CAR['name'], 'reason': ''}, **({} if on is None else {'onStage': on}))
            a._league_setup_and_launch.reset_mock()
            with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                    mock.patch('acr_daily.leagueui.messagebox.askyesno', return_value=yes) as ask:
                a.league_drive(2)
            self.assertEqual((ask.call_count, a._league_setup_and_launch.call_count), (asked, goes), (on, yes))
            if asked:
                self.assertIn('SS2', ask.call_args.args[1])
        self.assertIsNone(leagues.begun(dict(ev, kind='live', entry={'status': 'running', 'done': 1, 'onStage': 1})))


class ApiCalls(unittest.TestCase):
    """Asking to join, answering, adding a driver, a private rally's code (server 0043): what the app sends; and that it
    says it knows locks (X-ACR-Locked), so the server lists it the private rallies."""

    def test_the_calls(self):
        from acr_daily import api as api_mod
        a = api_mod.Api({'token': 'x' * 64, 'server': 'https://acrdaily.com'})
        with mock.patch.object(a, '_req', return_value={}) as req:
            a.league_apply('priv0001', 'Fast on gravel')
            self.assertEqual(req.call_args, mock.call('POST', '/api/leagues/priv0001/apply', {'message': 'Fast on gravel'}, auth=True))
            a.league_withdraw('priv0001')
            self.assertEqual(req.call_args, mock.call('POST', '/api/leagues/priv0001/withdraw', {}, auth=True))
            a.league_answer('priv0001', 76561198000000003, False)
            self.assertEqual(req.call_args, mock.call('POST', '/api/leagues/priv0001/decline', {'steamId': '76561198000000003'}, auth=True))
            a.league_add('priv0001', '76561198000000004')
            self.assertEqual(req.call_args, mock.call('POST', '/api/leagues/priv0001/add', {'steamId': '76561198000000004'}, auth=True))
            a.rally_code(7, 'ABCD-EFGH')
            self.assertEqual(req.call_args, mock.call('POST', '/api/events/7/join', {'code': 'ABCD-EFGH'}, auth=True))

    def test_it_says_it_knows_locks(self):
        from acr_daily import api as api_mod
        a = api_mod.Api({'token': 'x' * 64, 'server': 'https://acrdaily.com'})
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.read.return_value = b'{"events": []}'
        resp.headers = {}
        resp.status = 200
        with mock.patch('urllib.request.urlopen', return_value=resp) as op:
            try:
                a.my_events()
            except Exception:                                  # (only the request matters here)
                pass
        req = op.call_args.args[0]
        self.assertEqual((req.get_header('X-acr-locked'), req.get_header('X-acr-legs')), ('1', '1'))


if __name__ == '__main__':
    unittest.main()


class DailyAsSetUp(unittest.TestCase):
    """A daily or a time trial stage: the save with its result checked against the one-stage Rally Weekend DRIVE wrote
    (leagues.daily_changed), as ACRK's challenges check weather, hour, track conditions and rules."""
    STAGE, CAR_ID = 'WelesS4HafrenSouthFullForward', 'HyundaiI20NRally2'

    def item(self, **k):
        return dict({'stageId': self.STAGE, 'weather': 'WT_LIGHT_RAIN', 'start': 43200, 'rules': None}, **k)

    def save(self, weather='WT_LIGHT_RAIN', start=43200, rules=None):
        return rw.apply_weekend(fake_save([(0, self.STAGE, 43200, 'ServiceParkDefault')]), self.STAGE, self.CAR_ID,
                                start, weather, rules)

    def block(self, b):
        """The offset of the stage's weather block in save b."""
        w = rw.read_weekend(b)
        o = saveslot._fstring_at(b, w['data'] + rw.HEADER)[1] + 4 + 4
        return saveslot._fstring_at(b, o)[1]

    def test_as_drive_wrote_it(self):
        self.assertEqual(leagues.daily_changed(rw.read_weekend(self.save()), self.item()), [])

    def test_each_thing_the_menu_can_change(self):
        self.assertEqual(leagues.daily_changed(rw.read_weekend(self.save(weather='WT_STORM')), self.item()), ['weather'])
        self.assertEqual(leagues.daily_changed(rw.read_weekend(self.save(start=64800)), self.item()), ['start times'])
        self.assertEqual(leagues.daily_changed(rw.read_weekend(self.save(rules={'damage': False})), self.item()), ['damage'])
        for at, value, what in ((rw.W_GRIP, 2, 'track conditions'), (rw.W_ACCEL, 3, 'time speed')):
            b = bytearray(self.save())
            b[self.block(bytes(b)) + at] = value
            self.assertEqual(leagues.daily_changed(rw.read_weekend(bytes(b)), self.item()), [what])
        b = bytearray(self.save())
        struct.pack_into('<f', b, self.block(bytes(b)) + rw.W_WET, 0.9)            # the track soaked by hand
        self.assertEqual(leagues.daily_changed(rw.read_weekend(bytes(b)), self.item()), ['track conditions'])

    def test_a_run_from_before_says_nothing(self):
        self.assertEqual(leagues.daily_changed(rw.read_weekend(self.save(weather='WT_STORM')), {'stageId': self.STAGE}), [])


class LiveSplits(unittest.TestCase):
    """An event's live splits (rules.splits, off unless its admins turn them on; 28 Nov 2026): where I stand on the stage
    at each split and at the finish, among the others' runs on it, as a daily's."""
    ROWS = [{'steamId': 'a', 'name': 'Ann', 'stages': [{'totalMs': 100000, 'liveSplits': [24000, 50000, 76000]}, None]},
            {'steamId': 'b', 'name': 'Ben', 'stages': [{'totalMs': 104000, 'liveSplits': [26000, 52000, 77000]}]},
            {'steamId': 'c', 'name': 'Cat', 'stages': [{'retired': True, 'totalMs': 160000}]},
            {'steamId': 'd', 'name': 'Dan', 'stages': [{'totalMs': None}]},
            {'steamId': 'me', 'name': 'Me', 'stages': [None]}]

    def test_off_unless_turned_on(self):
        self.assertFalse(leagues.splits_on({'rules': {}}))
        self.assertFalse(leagues.splits_on({}))
        self.assertTrue(leagues.splits_on({'rules': {'splits': True}}))

    def test_the_stage_s_runs(self):
        f = leagues.stage_field(self.ROWS, 0)
        self.assertEqual([(x['name'], x['totalMs'], x['splits']) for x in f],
                         [('Ann', 100000, [24000, 50000, 76000]), ('Ben', 104000, [26000, 52000, 77000])])
        self.assertEqual(leagues.stage_field(self.ROWS, 1), [])
        self.assertEqual(leagues.stage_field(self.ROWS, 5), [])

    def ui(self, splits=True):
        ui = leagueui.LeaguesUI.__new__(leagueui.LeaguesUI)
        ui.s = {'steamId': 'me'}
        ui.overlay = mock.Mock()
        ev = {'id': 7, 'rules': {'splits': True} if splits else {}}
        return ui, {'ev': ev, 'no': 0, 'field': (0, leagues.stage_field(self.ROWS, 0))}

    def test_where_I_stand_at_a_split_and_at_the_finish(self):
        ui, run = self.ui()
        ui._league_standing(run, 'SPLIT 2', 51000, 1, 'split')
        title, st = ui.overlay.show_standing.call_args[0]
        self.assertEqual((title, st['pos'], st['of'], st['gapLeader'], st['pbGap']), ('SPLIT 2', 2, 3, 1000, None))
        self.assertEqual(ui.panel_slot, ('league', 7))
        ui._league_standing(run, 'FINISH', 99000, None, 'finish')
        self.assertEqual(ui.overlay.show_standing.call_args[0][1]['pos'], 1)

    def test_the_split_window_switched_off_keeps_the_finish(self):
        ui, run = self.ui()
        ui.s['overlay'] = {'splitWindow': False}
        ui._league_standing(run, 'SPLIT 2', 51000, 1, 'split')
        ui.overlay.show_standing.assert_not_called()
        ui._league_standing(run, 'FINISH', 99000, None, 'finish')
        ui.overlay.show_standing.assert_called_once()

    def test_nothing_with_splits_off_or_without_the_others_times(self):
        ui, run = self.ui(splits=False)
        ui._league_standing(run, 'SPLIT 1', 25000, 0, 'split')
        ui.overlay.show_standing.assert_not_called()
        ui, run = self.ui()
        run['field'] = (1, run['field'][1])                       # (another stage's)
        ui._league_standing(run, 'SPLIT 1', 25000, 0, 'split')
        run['field'] = (0, [])                                    # (nobody else on it yet)
        ui._league_standing(run, 'SPLIT 1', 25000, 0, 'split')
        ui.overlay.show_standing.assert_not_called()

    def test_the_others_runs_asked_at_the_start_only_with_splits_on(self):
        ui, run = self.ui(splits=False)
        ui.api = mock.Mock(configured=True)
        ui._league_field_fetch(run)
        ui.api.event.assert_not_called()
        self.assertIsNone(run['field'])
        ui, run = self.ui()
        ui.api = mock.Mock(configured=True)
        ui.api.event.return_value = {'standings': self.ROWS}
        with mock.patch('acr_daily.leagueui.threading.Thread') as th:
            th.side_effect = lambda target, daemon: mock.Mock(start=target)
            ui._league_field_fetch(run)
        ui.api.event.assert_called_once_with(7)
        self.assertEqual([x['name'] for x in run['field'][1]], ['Ann', 'Ben'])


class ClassLine(unittest.TestCase):
    """A multi-class event's stage: my place in my class on it and after it (#119 class standings)."""

    def test_said_from_the_standings(self):
        from acr_daily.leagueui import class_line
        ev = {'standings': [{'steamId': 'a', 'cls': 'Rally2/R5', 'stages': [{'clsPos': 1, 'clsCumPos': 1}]},
                            {'steamId': 'b', 'cls': 'Rally4', 'stages': [{'pos': 3, 'clsPos': 2, 'clsCumPos': 1}, None]}]}
        self.assertEqual(class_line(ev, 'b', 0), 'Rally4: P2 on SS1 · P1 in the class after it')
        self.assertIsNone(class_line(ev, 'b', 1), 'not there yet')
        self.assertIsNone(class_line(ev, 'c', 0))
        self.assertIsNone(class_line({'standings': [{'steamId': 'b', 'stages': [{'pos': 1}]}]}, 'b', 0), 'one class')
