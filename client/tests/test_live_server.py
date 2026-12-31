"""Where the app looks for the live relay (ghost cars, WATCH): ours, moved to Cloudflare for 0.3.1 (issue #248)."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from acr_daily import ghostcars as gc, ghostui, livelink  # noqa: E402

OLD = 'wss://immich.tail0d617f.ts.net:10000/live'


class LiveServer(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(gc, '_told', None)
        p.start()
        self.addCleanup(p.stop)

    def test_the_old_address_kept_in_the_settings_becomes_the_new_one(self):
        """Every app before wrote the default into its driver's settings: a new default alone would reach nobody."""
        s = {'ghostCars': {'liveServer': OLD, 'nowOn': True, 'on': False}}
        self.assertEqual(ghostui.config(s)['liveServer'], gc.LIVE_SERVER)
        self.assertEqual(ghostui.config({})['liveServer'], gc.LIVE_SERVER)
        for own in ('wss://relay.example/live', ''):                                   # (a driver's own, or none: kept)
            self.assertEqual(ghostui.config({'ghostCars': {'liveServer': own}})['liveServer'], own)

    def test_ours_is_where_the_server_says_it_is(self):
        self.assertEqual(gc.live_server(OLD), gc.LIVE_SERVER)
        for bad in (None, '', 'http://x', 5, 'ws://plain/live'):
            gc.told_server(bad)
        self.assertEqual(gc.live_server(gc.LIVE_SERVER), gc.LIVE_SERVER)
        gc.told_server('wss://elsewhere.example/live')
        self.assertEqual(gc.live_server(gc.LIVE_SERVER), 'wss://elsewhere.example/live')
        self.assertEqual(gc.live_server(OLD), 'wss://elsewhere.example/live')
        self.assertEqual(gc.live_server('wss://relay.example/live'), 'wss://relay.example/live')

    def test_the_link_goes_there_from_its_first_ticket_and_keeps_why_it_failed(self):
        asked = []

        def no(url, *_a):
            asked.append(url)
            link.on = False
            raise ConnectionError('refused: 502')
        with mock.patch.object(livelink, 'WebSocket', no), mock.patch.object(livelink.threading, 'Thread'):
            link = livelink.LiveLink(gc.LIVE_SERVER, 'Ana', ticket=lambda: {'ticket': 't', 'name': 'Ana', 'expires': 0,
                                                                             'server': 'wss://moved.example/live'})
            link._run_loop()
        self.assertEqual(asked, ['wss://moved.example/live'])
        self.assertEqual((link.state, link.why), ('offline', 'ConnectionError: refused: 502'))


if __name__ == '__main__':
    unittest.main()
