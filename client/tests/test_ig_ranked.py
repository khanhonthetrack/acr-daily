"""RANKED in the game (ig_ranked.py): a special event's card (25 Nov 2026: the Skoda Saturday Challenge), and WATCH LIVE
(every session under way, a WATCH for each of its stages; a driver of the session only for the stages they drove, a
start on one of theirs before their run being a DNF), and the ranked stage's times as WATCH's board (ig_watch)."""
import time
import types
import unittest
from unittest import mock

from acr_daily import ig_ranked, ig_watch, liverally

NOW = 1795867200000 - 3 * 86400000          # (Wed 25 Nov 2026, 12:00 UTC: three days before the special)
SPECIAL = {'key': 'skoda', 'name': 'Skoda Saturday Challenge', 'special': True, 'starts': 1795867200000, 'stages': 4,
           'rally': 'Greece', 'prize': 50, 'phase': 'signup', 'signups': 7, 'signedUp': False,
           'cars': [{'name': 'Skoda Fabia RS Rally2', 'id': 'SkodaFabiaRSRally2'}]}
RUNNING = ('rally2', NOW - 20 * 60000)


def walk(n):
    if isinstance(n, dict):
        yield n
        for v in n.values():
            yield from walk(v)
    elif isinstance(n, list):
        for v in n:
            yield from walk(v)


def ids(tree):
    return [n['id'] for n in walk(tree) if n.get('t') == 'btn' and n.get('id')]


def words(tree):
    return ' '.join(str(n.get('s')) for n in walk(tree) if n.get('t') in ('txt', 'btn') and n.get('s'))


def view(done=0, signed=False, status='running'):
    stage = lambda no, name: {'no': no, 'name': name, 'track': 'Monte Carlo %s' % name, 'stageId': 'MC%d' % no,  # noqa: E731
                              'lengthM': 9000, 'weatherGame': 'WT_CLEAR', 'startSeconds': 36000}
    q = lambda *xs: [dict({'steamId': s, 'name': n, 'country': 'fi', 'car': 'Skoda Fabia RS Rally2'}, **o) for s, n, o in xs]  # noqa: E731
    return {'phase': 'running', 'rally': 'Monte Carlo', 'eventId': 77, 'entrants': 3,
            'me': {'signedUp': signed}, 'event': {'id': 77, 'stages': [stage(1, 'Sospel'), stage(2, 'Turini'), stage(3, 'Col')],
                                                   'cars': [{'name': 'Skoda Fabia RS Rally2', 'id': 'SkodaFabiaRSRally2'}],
                                                   'entry': {'status': status, 'done': done} if signed else None},
            'queues': [q(('1', 'Ann', {'state': 'done', 'timeMs': 401000}), ('2', 'Ben', {'state': 'done', 'timeMs': 399500,
                                                                                         'team': {'tag': 'BEN', 'color': '336699'}}),
                         ('3', 'Cat', {'state': 'driving'})),
                       q(('1', 'Ann', {'state': 'driving'}), ('2', 'Ben', {'state': 'waiting', 'estAt': NOW})), []]}


def app(sessions, data, me=None):
    a = types.SimpleNamespace()
    a.lr_info = {'on': True, 'series': [dict(SPECIAL, key='skoda'), {'key': 'rally2', 'name': 'Rally2', 'cars': []}],
                 'specials': [SPECIAL], 'sessions': sessions, 'recent': []}
    a.lr_data = data
    a.lr_clock = types.SimpleNamespace(now_ms=lambda: NOW)
    a.lr_msg = ''
    a.s = {'steamId': '1', 'token': 't'}
    a._lr_at = {}
    a.polled = []
    a._lr_ready = lambda: None
    a.refresh_live_rallies = lambda: None
    a._lr_registered = lambda: me
    a._lr_series_name = lambda k: {'skoda': 'Skoda Saturday Challenge', 'rally2': 'Rally2'}.get(k, k)
    a._lr_poll = lambda k: a.polled.append(k)
    a._lr_car = lambda k: None
    a._lr_bar_state = lambda: None
    return a


def ig_of(a):
    mem = {}
    return types.SimpleNamespace(app=a, shown=True, mem=lambda k: mem.setdefault(k, {}), said=[],
                                 say=lambda t, lines: None)


class Columns(unittest.TestCase):
    """#157: a long event name or list of places stays in its column."""

    def test_cut_to_fit_with_an_ellipsis(self):
        self.assertEqual(ig_ranked.fit('Wales', 200), 'Wales')
        long = ig_ranked.fit('LockeFactory CUP R2 Practice Day 2 - Dec 16', 380)
        self.assertTrue(long.endswith('…'), long)
        self.assertLess(sum(ig_ranked._em(c) for c in long) * 17 * 1.25, 380)
        self.assertGreater(len(long), 30, 'most of it kept')
        self.assertTrue(ig_ranked.fit('#2 Monday Live Rally with Shotime Racing', 380).endswith('…'))
        self.assertLessEqual(len(ig_ranked.fit('日本語のとても長いイベントの名前です', 200)), 12)

    def test_places_first_and_how_many_more(self):
        self.assertEqual(ig_ranked.places('Wales · Greece', 200), 'Wales · Greece')
        self.assertEqual(ig_ranked.places('Alsace · Costa Brava · London · Rallye du Touquet · Portugal · Thiérache', 200),
                         'Alsace  +5')
        self.assertEqual(ig_ranked.places('JAnVi Stages · Costa Brava · London · Portugal · Rallye du Touquet', 200),
                         'JAnVi Stages  +4')

    def test_a_stage_note_shortened_to_fit(self):
        self.assertEqual(ig_ranked.stage_note('P10  +5 s jump', 400), 'P10  +5 s jump')
        self.assertEqual(ig_ranked.stage_note('P10  +5 s jump', 70), 'P10  +5')
        self.assertEqual(ig_ranked.stage_note('P10  +5 s jump', 35), 'P10')
        self.assertEqual(ig_ranked.stage_note('+5 s jump', 30), '+5')
        self.assertEqual(ig_ranked.stage_note('P10', 5), '')

    def test_six_stages_leave_the_driver_room(self):
        """19 Dec 2026: 6 stages at 230 each left DRIVER nothing; SS1 and the names drew over each other."""
        for k in (3, 6, 9):
            stages = [{'no': i + 1, 'name': 'SS', 'lengthM': 9000} for i in range(k)]
            leg = {'totalMs': 1805027, 'pos': 10, 'stewardMs': 5000}
            st = [{'rank': 1, 'status': 'finished', 'totalMs': 9e6, 'steamId': '9', 'name': 'Jimmy Kankkunen' * 3,
                   'country': 'es', 'team': {'tag': 'XXX'}, 'stages': [leg] * k}]
            v = {'event': {'id': 1, 'stages': stages}, 'standings': st, 'rally': 'Wales'}
            a = app([], {RUNNING: v})
            tree = ig_ranked.report(ig_of(a), RUNNING)
            head = next(n for n in walk(tree) if n.get('t') == 'row' and 'DRIVER' in words(n) and 'TOTAL' in words(n))
            widths = [c.get('w') for c in head['c'] if c.get('t') == 'size']
            self.assertTrue(all(widths), widths)               # (every column a width: none left to shrink to nothing)
            self.assertLessEqual(sum(widths) + 20 + 24 + 20, ig_ranked.PAGE_W, (k, widths))
            self.assertGreaterEqual(widths[1], 250, (k, widths))
            line = next(n for n in walk(tree) if n.get('t') == 'row' and '150:00.000' in words(n) and '30:05.027' in words(n))
            self.assertIn('…', words(line))                     # (the long name cut, not run into SS1)

    def test_cells_clip(self):
        c = ig_ranked.cell('x' * 80, 200)
        self.assertTrue(c['clip'])
        self.assertTrue(c['c']['s'].endswith('…'))


class SpecialCard(unittest.TestCase):
    def test_its_card_first_with_register_its_series_row_left_out(self):
        a = app([dict(SPECIAL, series='skoda')], {})
        tree = ig_ranked.page(ig_of(a))
        w = words(tree)
        self.assertIn('SKODA SATURDAY CHALLENGE', w)
        self.assertIn('50 credits for every driver who finishes', w)
        self.assertIn('4 stages of Greece, drawn at the start', w)
        self.assertIn('3d 0:00:00', w)                       # (three days to go: days in the countdown)
        self.assertIn('live.register:skoda|1795867200000', ids(tree))
        self.assertNotIn('live.cars:skoda', ids(tree))      # (one car: nothing to pick)

    def test_register_off_while_it_is_on_its_way(self):
        a = app([], {})
        key = (SPECIAL['key'], int(SPECIAL['starts']))
        self.assertIn('live.register:%s|%d' % key, ids(ig_ranked.page(ig_of(a))))
        a._lr_signing = {key}
        tree = ig_ranked.page(ig_of(a))
        self.assertNotIn('live.register:%s|%d' % key, ids(tree))
        self.assertIn('PLEASE WAIT…', words(tree))

    def test_registered_withdraw(self):
        a = app([dict(SPECIAL, series='skoda', signedUp=True)], {})
        a.lr_info['specials'] = [dict(SPECIAL, signedUp=True)]
        tree = ig_ranked.page(ig_of(a))
        self.assertIn('live.withdraw:skoda|1795867200000', ids(tree))
        self.assertNotIn('live.register:skoda|1795867200000', ids(tree))


class WrsCard(unittest.TestCase):
    """World Rally Series '27 (the server's src/wrs.js): of a round's six sessions only the next one's card, the series'
    own look, both WRCs to pick from, the rest of the weekend in a line."""
    WRS = {'name': "World Rally Series '27 Preseason · Shakedown Wales", 'special': True, 'stages': 6, 'rally': 'Wales',
           'prize': 50, 'signups': 3, 'signedUp': False, 'logoKey': 'wrs',
           'cars': [{'name': 'Peugeot 206 WRC', 'id': 'Peugeot206'}, {'name': 'Citroen Xsara WRC', 'id': 'CitroenXsaraWRC'}],
           'wrs': {'season': 0, 'round': 1, 'id': 's0r01', 'name': 'Shakedown Wales', 'counts': False, 'page': '/wrs/s0r01'}}

    def test_one_card_a_round_its_next_session(self):
        a_t, b_t, c_t = NOW + 20 * 60000, NOW + 8 * 3600000, NOW + 24 * 3600000
        sp = [dict(self.WRS, key='wrs001a', starts=a_t, phase='signup', signupOpens=a_t - 1800000),
              dict(self.WRS, key='wrs001b', starts=b_t, phase='upcoming', signupOpens=b_t - 1800000),
              dict(self.WRS, key='wrs001c', starts=c_t, phase='upcoming', signupOpens=c_t - 1800000)]
        a = app([{'series': x['key'], 'starts': x['starts'], 'phase': x['phase']} for x in sp], {})
        a.lr_info['specials'] = sp
        a.lr_info['series'] = [dict(x) for x in sp]
        a._lr_car = lambda k: 'Citroen Xsara WRC'
        tree = ig_ranked.page(ig_of(a))
        w = words(tree)
        self.assertEqual(w.count('SHAKEDOWN WALES'), 1)
        self.assertIn('WORLD RALLY SERIES  ·  PRESEASON', w)
        self.assertIn('Hardcore · no ABS · no TC', w)
        self.assertIn('Later this weekend', w)
        self.assertIn('live.register:wrs001a|%d' % a_t, ids(tree))
        self.assertNotIn('live.register:wrs001b|%d' % b_t, ids(tree))
        self.assertIn('live.car:wrs001a|0', ids(tree))
        self.assertIn('live.car:wrs001a|1', ids(tree))

    def test_days_ahead_the_card_names_the_day_registration_opens(self):
        t = NOW + 3 * 86400000
        sp = [dict(self.WRS, key='wrs001a', starts=t, phase='upcoming', signupOpens=t - 1800000)]
        a = app([{'series': 'wrs001a', 'starts': t, 'phase': 'upcoming'}], {})
        a.lr_info['specials'], a.lr_info['series'] = sp, [dict(sp[0])]
        a._lr_car = lambda k: 'Citroen Xsara WRC'
        tree = ig_ranked.page(ig_of(a))
        day = ig_ranked.i18n.strftime('%a %H:%M', ig_ranked.time.localtime((t - 1800000) / 1000))
        self.assertIn('OPENS ' + day, words(tree))
        self.assertNotIn('live.register:wrs001a|%d' % t, ids(tree))

    def test_the_series_art_for_every_session(self):
        self.assertTrue(liverally.is_wrs('wrs112f') and not liverally.is_wrs('wrs1r01') and not liverally.is_wrs('rally2'))
        from acr_daily import photos
        self.assertEqual(photos.art_key('wrs101a'), 'wrs')
        self.assertEqual(photos.art_key('rally2'), 'rally2')
        self.assertTrue(photos.has('series:wrs101a'))

    def test_the_service_parks_under_the_itinerary(self):
        hourly = {'stages': [{'no': 1}, {'no': 2}, {'no': 3}]}
        self.assertEqual(liverally.service_note(hourly), 'service park before SS1 only: the damage carries')
        wrs = {'stages': [{'no': 1}, {'no': 2}, {'no': 3}, {'no': 4, 'zone': 'short'}, {'no': 5},
                          {'no': 6, 'zone': 'long', 'leg': True, 'power': True}]}
        note = liverally.service_note(wrs)
        self.assertIn('short service park before SS4', note)
        self.assertIn('long service park before SS6', note)
        self.assertIn('SS6 is the power stage', note)
        self.assertNotIn('damage carries', note)


class WatchLive(unittest.TestCase):
    def sessions(self):
        return [{'series': 'rally2', 'starts': RUNNING[1], 'phase': 'running', 'eventId': 77}]

    def test_a_watch_for_each_stage_of_a_session_under_way_and_its_view_polled(self):
        a = app(self.sessions(), {RUNNING: view()})
        tree = ig_ranked.page(ig_of(a))
        got = [i for i in ids(tree) if i.startswith('live.watch:')]
        self.assertEqual(got, ['live.watch:rally2|%d|%d' % (RUNNING[1], n) for n in (1, 2, 3)])
        self.assertIn('WATCH  SS1  ·  1 on it', words(tree))
        self.assertEqual(a.polled, [RUNNING])

    def test_a_driver_of_it_only_the_stages_they_drove(self):
        v = view(done=1, signed=True)
        self.assertEqual([ig_ranked.watchable(v, n)[0] for n in (1, 2, 3)], [True, False, False])
        self.assertTrue(ig_ranked.watchable(view(done=1, signed=True, status='dnf'), 3)[0])     # (over: any)
        self.assertTrue(ig_ranked.watchable(view(), 3)[0])                                       # (not in it: any)
        a = app(self.sessions(), {RUNNING: v})
        ig = ig_of(a)
        asked = []
        ig.ask = lambda t, lines, label, fn, safe=False, **k: asked.append((lines, fn, safe))
        # (a stage still to drive: WATCH all the same once asked, the question on CANCEL first; 28 Nov 2026)
        self.assertIn('live.watch:rally2|%d|2' % RUNNING[1], ids(ig_ranked.page(ig)))
        from acr_daily import ig_rtv
        with mock.patch.object(ig_rtv, 'start') as go:     # (RANKED TV: the session from that stage on, 1 Dec 2026)
            ig_ranked.click(ig, 'watch', 'rally2|%d|2' % RUNNING[1])
            go.assert_not_called()
            self.assertEqual(len(asked), 1)
            self.assertTrue(asked[0][2])
            self.assertIn('DNF', ' '.join(asked[0][0]))
            asked[0][1]()                                  # (WATCH ANYWAY)
            self.assertEqual(go.call_args[0][1:], (RUNNING, 2))
            ig_ranked.click(ig, 'watch', 'rally2|%d|1' % RUNNING[1])
            self.assertEqual(go.call_args[0][1:], (RUNNING, 1))
        x = ig_watch._ranked_x(a, RUNNING, 1)
        self.assertEqual([x['eventId'], x['kind'], x['stageNo'], x['stage']['stageId'], x['steamId'], x['session']],
                         [77, 'live', 1, 'MC1', '3', RUNNING])       # (following the car on it: Cat)
        held = ig_watch.event_held(x)
        self.assertEqual([held['ch']['stageId'], held['ch']['carId'], held['session']], ['MC1', 'SkodaFabiaRSRally2', RUNNING])

    def test_the_stage_s_times_as_watch_s_board(self):
        a = app(self.sessions(), {RUNNING: view()})
        a._lr_at = {RUNNING: time.monotonic()}             # (asked just now: not again)
        held = {'session': RUNNING}
        ig_watch.ranked_board(a, held, 1)
        e = held['board']['entries']
        self.assertEqual([(x['name'], x['totalMs']) for x in e], [('Ben', 399500), ('Ann', 401000)])
        self.assertEqual(e[0]['look']['tag'], {'text': 'BEN', 'color': '336699'})
        self.assertEqual(a.polled, [])
        a._lr_at = {}
        ig_watch.ranked_board(a, held, 2)
        self.assertEqual(held['board']['entries'], [])
        self.assertEqual(a.polled, [RUNNING])


class Countdown(unittest.TestCase):
    def test_days(self):
        self.assertEqual(liverally.left(42000), '0:42')
        self.assertEqual(liverally.left(3 * 86400000 + 3723000), '3d 1:02:03')


if __name__ == '__main__':
    unittest.main()
