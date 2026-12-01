"""The stream's commentator told what TV shows (ig_watch.screen_car / screen_studio -> broadcastfeed -> the website's
commentary.js screenOf), and TV holding its cut while a line is said (broadcastfeed.talking): the director's next
driver, the studio's next page, the move to the other daily (the user, 30 Nov 2026: "can the haiku commentary react to
whats happening on the screen?")."""
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import broadcastfeed, ig_tv, ig_watch
from acr_daily.watch import Watch


def fake_w(**k):
    w = SimpleNamespace(slot=2, kind='daily', shot='heli', _tricky={},
                        ch=lambda: {'lengthM': 11200, 'stage': 'Ouninpohja', 'rally': 'Finland', 'car': 'Audi Quattro'},
                        where=lambda d, now=None: {'progress': 0.4, 'ms': 151200, 'gap': 2100, 'km': 4.48},
                        running_place=lambda g: 3)
    w.__dict__.update(k)
    return w


class Screen(unittest.TestCase):
    def test_a_car_followed(self):
        fol = SimpleNamespace(name='Mia', run=5, pre=False)
        s = ig_watch.screen_car(fake_w(), fol, 100.0, [{'name': 'osiek', 'totalMs': 520000}])
        self.assertEqual(s['kind'], 'car')
        self.assertEqual((s['slot'], s['driver'], s['shot']), (2, 'Mia', 'heli'))
        self.assertEqual(s['facts'], ['4.5 km in, of 11.2 km', 'stage clock 2:31.2', '2.100 s down on the leader\'s pace here',
                                      'on course for P3'])
        self.assertNotIn('tricky', s)

    def test_the_leader_and_their_tricky_stretch(self):
        fol = SimpleNamespace(name='osiek', run=5, pre=False)
        w = fake_w(where=lambda d, now=None: {'progress': 0.5, 'ms': 200000, 'gap': -800, 'km': 5.6})
        w._tricky = {('x', 5, 10): {'state': 'ready', 'name': 'osiek', 'at': 99.0, 'pic': None,
                                    'sec': {'km0': 3.2, 'km1': 3.9}, 'vs': {'gap': -400, 'times': [21000, 20600]}}}
        s = ig_watch.screen_car(w, fol, 100.0, [{'name': 'osiek', 'totalMs': 520000}])
        self.assertIn('0.800 s up on the leader\'s pace here', s['facts'])
        self.assertIn('already holds the fastest time today', s['facts'])
        self.assertEqual(s['tricky'], {'stretch': '3.2 to 3.9 km', 'vsLeader': '0.4 s faster'})

    def test_at_the_start_line(self):
        fol = SimpleNamespace(name='Mia', run=-3, pre=True)
        self.assertEqual(ig_watch.screen_car(fake_w(), fol, 1.0, [])['facts'], ['at the start line, about to go'])

    def test_studio_pages(self):
        entries = [{'name': 'osiek', 'totalMs': 520000}, {'name': 'Kalle', 'totalMs': 521500}]
        top = ig_watch.screen_studio(fake_w(), 'top', entries, None, None)
        self.assertEqual(top['facts'], ['P1 osiek 8:40.0', 'P2 Kalle 8:41.5 (+1.500 s)', '2 drivers on the board'])
        an = {'runs': [(entries[0], []), (entries[1], [])], 'best': [1, 0],
              'sectors': [{'entry': entries[0], 'sectors': [61000, 70000]}, {'entry': entries[1], 'sectors': [60500, 71000]}]}
        sec = {'km0': 1.0, 'km1': 1.6, 'spread': 2300, 'times': [30100, 32400]}
        lines = ig_watch.screen_studio(fake_w(), 'lines', entries, an, sec)
        self.assertEqual(lines['section'], '1.0-1.6 km')
        self.assertEqual(lines['facts'][1], 'quickest through it: osiek 30.1 s, Kalle 32.4 s')
        self.assertEqual(ig_watch.screen_studio(fake_w(), 'sectors', entries, an, None)['facts'],
                         ['sector 1 fastest: Kalle 1:00.5', 'sector 2 fastest: osiek 1:10.0'])
        stage = ig_watch.screen_studio(fake_w(), 'stage', [], None, None)
        self.assertIn('nobody has a time yet', stage['facts'])

    def test_told_only_for_a_daily_with_the_stream_overlay_on(self):
        a = SimpleNamespace(s={'streamOverlay': True})
        broadcastfeed.set_screen(None)
        ig_watch._tell_screen(a, fake_w(kind='tt'), {'kind': 'car'})
        self.assertIsNone(broadcastfeed.screen_now())
        ig_watch._tell_screen(SimpleNamespace(s={}), fake_w(), {'kind': 'car'})
        self.assertIsNone(broadcastfeed.screen_now())
        ig_watch._tell_screen(a, fake_w(), {'kind': 'car'})
        self.assertEqual(broadcastfeed.screen_now(), {'kind': 'car'})
        broadcastfeed.set_screen(None)


class Holds(unittest.TestCase):
    def tearDown(self):
        broadcastfeed.talk(0)

    def test_the_director_waits_for_the_line(self):
        ds = [SimpleNamespace(id=1, standing=False), SimpleNamespace(id=2, standing=False)]
        w = Watch(SimpleNamespace(dailies={}))
        w.start('daily', 1)
        w.drivers = lambda: ds
        w.where = lambda d, now=None: {'gap': 500 if d.id == 2 else 900}
        w.auto_driver, w.target, w._auto_at = True, 1, 0.0
        broadcastfeed.talk(10)
        self.assertEqual(w.followed().id, 1, 'held: still the car the line is about')
        broadcastfeed.talk(0)
        self.assertEqual(w.followed().id, 2, 'the line said: the director\'s pick')

    def test_the_studio_page_waits_for_the_line(self):
        w = SimpleNamespace(kind='daily', slot=1, ch=lambda: {}, judge=lambda: None, held=lambda: {})
        entries = [{'name': 'osiek', 'totalMs': 520000}]
        p = ig_watch.STUDIO_PAGE_S
        with mock.patch.object(ig_watch, '_stage_map', lambda w: None):
            ig_watch._studio(w, entries, 1000.0)
            first = w._studio_now[0]
            broadcastfeed.talk(20)
            for k in range(1, int(p * 1.5) + 1):                          # (a second at a time, as frames come)
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], first, 'held on its page while the line is said')
            broadcastfeed.talk(0)
            ig_watch._studio(w, entries, 1000.0 + p * 1.5 + 1)
            self.assertNotEqual(w._studio_now[0], first, 'then on to the next page')
            # (not shown for a minute: on from where it was, not jumped)
            was = w._studio_now[0]
            ig_watch._studio(w, entries, 1000.0 + p * 1.5 + 61)
            self.assertEqual(w._studio_now[0], was)

    def test_the_studio_page_waits_for_its_names_but_not_for_ever(self):
        w = SimpleNamespace(kind='daily', slot=1, ch=lambda: {}, judge=lambda: None, held=lambda: {})
        entries = [{'name': 'Ann', 'steamId': 1, 'totalMs': 520000}, {'name': 'Bob', 'steamId': 2, 'totalMs': 520400}]
        p = ig_watch.STUDIO_PAGE_S
        self.assertGreaterEqual(p, 20.0, 'slow enough to talk a page through')
        with mock.patch.object(ig_watch, '_stage_map', lambda w: None), \
                mock.patch.object(ig_watch, '_studio_talk', lambda: True):
            ig_watch._studio(w, entries, 1000.0)
            self.assertEqual(w._studio_now[0], 'top')
            self.assertEqual([(c['name'], c['role'], c['gap']) for c in w._studio_cast],
                             [('Ann', 'top', None), ('Bob', 'second', 400)])
            for k in range(1, int(p + ig_watch.STUDIO_HOLD_MAX_S) - 1):
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], 'top', 'held while its names are said')
            for k in range(int(p + ig_watch.STUDIO_HOLD_MAX_S), int(p + ig_watch.STUDIO_HOLD_MAX_S) + 3):
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], 'stage', 'never stuck on one page')

    def test_tv_moves_after_the_line(self):
        a = SimpleNamespace(dailies={1: {'live': []}, 2: {'live': [{'state': 'live', 'name': 'Ann'}]}})
        a.watch = SimpleNamespace(on=True, kind='daily', slot=1, rows=lambda now: [])
        a._pulse = lambda: SimpleNamespace(in_menus=lambda: False)
        a.tv = {'on': True, 'slot': 1, 'empty_at': None, 'move': None}
        ig = SimpleNamespace(app=a, cmd={'n': 0, 'do': None})
        import acr_daily.ig_daily as igd
        old, igd.refresh_live = igd.refresh_live, lambda ig, kind: None
        try:
            t0 = time.monotonic()
            ig_tv.tick(ig, t0)
            broadcastfeed.talk(20, t0 + ig_tv.EMPTY_S)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 1)
            self.assertIsNone(a.tv['move'], 'the line about the studio\'s page first')
            broadcastfeed.talk(0)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 2)
            self.assertEqual(a.tv['move']['to'], 2)
            broadcastfeed.talk(20, t0 + ig_tv.EMPTY_S + 2)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 3)
            self.assertEqual(ig.cmd['do'], None, 'the notice held while the line says where we go')
            broadcastfeed.talk(0)
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 4)
            self.assertEqual(ig.cmd['do'], 'menu')
        finally:
            igd.refresh_live = old


if __name__ == '__main__':
    unittest.main()
