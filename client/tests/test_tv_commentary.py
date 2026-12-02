"""TV holding its cut while WATCH's commentators say a line (commentator.talking): the director's next driver, the
studio's next page, the move to the other daily. (The stream overlay's own AI voice is gone: the user, 2 Dec 2026,
"remove the AI commentary from the stream overlay, i will only use the one in game".)"""
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import commentator, ig_tv, ig_watch
from acr_daily.watch import Watch


class Holds(unittest.TestCase):
    def setUp(self):
        self.on = False
        p = mock.patch.object(commentator, 'talking', lambda now=None: self.on)
        p.start()
        self.addCleanup(p.stop)

    def test_the_director_waits_for_the_line(self):
        ds = [SimpleNamespace(id=1, standing=False), SimpleNamespace(id=2, standing=False)]
        w = Watch(SimpleNamespace(dailies={}))
        w.start('daily', 1)
        w.drivers = lambda: ds
        w.where = lambda d, now=None: {'gap': 500 if d.id == 2 else 900}
        w.auto_driver, w.target, w._auto_at = True, 1, 0.0
        self.on = True
        self.assertEqual(w.followed().id, 1, 'held: still the car the line is about')
        self.on = False
        self.assertEqual(w.followed().id, 2, 'the line said: the director\'s pick')

    def test_the_studio_page_waits_for_the_line(self):
        w = SimpleNamespace(kind='daily', slot=1, ch=lambda: {}, judge=lambda: None, held=lambda: {})
        entries = [{'name': 'osiek', 'totalMs': 520000}]
        p = ig_watch.STUDIO_PAGE_S
        with mock.patch.object(ig_watch, '_stage_map', lambda w: None):
            ig_watch._studio(w, entries, 1000.0)
            first = w._studio_now[0]
            self.on = True
            for k in range(1, int(p * 1.5) + 1):                          # (a second at a time, as frames come)
                ig_watch._studio(w, entries, 1000.0 + k)
            self.assertEqual(w._studio_now[0], first, 'held on its page while the line is said')
            self.on = False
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
            self.on = True
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 1)
            self.assertIsNone(a.tv['move'], 'the line about the studio\'s page first')
            self.on = False
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + 2)
            self.assertEqual(a.tv['move']['to'], 2)
            self.on = True
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 3)
            self.assertEqual(ig.cmd['do'], None, 'the notice held while the line says where we go')
            self.on = False
            ig_tv.tick(ig, t0 + ig_tv.EMPTY_S + ig_tv.NOTICE_S + 4)
            self.assertEqual(ig.cmd['do'], 'menu')
        finally:
            igd.refresh_live = old


if __name__ == '__main__':
    unittest.main()
