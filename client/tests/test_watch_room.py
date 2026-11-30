"""WATCH / TV joins the stage's relay room without a start line (a spectator's car's first place was taken as the
stage's start: the drivers coming after were put in another room, TV showed nobody, 30 Nov 2026); a driver still says
theirs. And the WATCH log's line."""
import json
import os
import queue
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from acr_daily import livelink


def frame(x, z, clock=0, track='Sweden Vargasvagen West'):
    return SimpleNamespace(track=track, clock_ms=clock, x=x, z=z, car='', y=0.0, heading=0.0, pitch=0.0, roll=0.0,
                           speed=0.0)


class Room(unittest.TestCase):
    def link(self):
        ll = livelink.LiveLink('ws://127.0.0.1:9/', 'me')
        ll.on = False                            # (its thread gives up: nothing reaches a relay)
        ll.state = 'live'
        ll.room = 'daily:2026-11-30-1'
        ll._out = queue.Queue()
        return ll

    def sent(self, ll):
        out = []
        while not ll._out.empty():
            out.append(json.loads(ll._out.get_nowait()))
        return [m for m in out if m.get('t') == 'track']

    def test_a_spectator_says_no_start_line(self):
        ll = self.link()
        ll.spectating = True
        ll.feed(frame(-900000.0, 5.0))           # (the car's first place on a stage loaded straight: not the start)
        self.assertEqual(self.sent(ll), [{'t': 'track', 'track': 'Sweden Vargasvagen West', 'at': None,
                                          'room': 'daily:2026-11-30-1'}])
        ll.feed(frame(-253860.0, -305360.0))     # (put on the start line after: nothing new to tell)
        self.assertEqual(self.sent(ll), [])

    def test_a_driver_still_says_theirs(self):
        ll = self.link()
        ll.spectating = False
        ll.feed(frame(-253860.0, -305360.0))
        self.assertEqual(self.sent(ll)[0]['at'], [-253860, -305360])

    def test_watch_ending_on_the_stage_says_the_start_again(self):
        ll = self.link()
        ll.spectating = True
        ll.feed(frame(-253860.0, -305360.0))
        self.sent(ll)
        ll.spectating = False
        ll.feed(frame(-253860.0, -305360.0))
        self.assertEqual(self.sent(ll)[0]['at'], [-253860, -305360])


class Log(unittest.TestCase):
    def test_every_five_seconds_what_watch_saw(self):
        from acr_daily import ig_watch, settings
        d = tempfile.mkdtemp()
        a1 = SimpleNamespace(id=7, name='xxjeanxx', standing=False)
        a2 = SimpleNamespace(id=8, name='practice', standing=True)
        live = SimpleNamespace(state='live', room='daily:x', _joined=('t', None, 'daily:x'), drivers={7: a1, 8: a2})
        a = SimpleNamespace(ghostcars=SimpleNamespace(live=live))
        w = SimpleNamespace(kind='daily', slot=1, tv=True, drivers=lambda: [a1],
                            held=lambda: {'live': [{'name': 'xxjeanxx', 'state': 'live'}]},
                            why_waiting=lambda rows: 'Waiting for the next car…')
        with mock.patch.object(settings, 'DIR', d):
            line = ig_watch.log_line(a, w, None, 100.0, [])
            self.assertIn('daily1 tv=1 link=live room=daily:x', line)
            self.assertIn('relay=[7:xxjeanxx* 8:practice(st)]', line)
            self.assertIn('list=[xxjeanxx]', line)
            self.assertIn('fol=None why=Waiting for the next car', line)
            self.assertIsNone(ig_watch.log_line(a, w, None, 102.0, []))      # (not yet: every 5 s)
            ig_watch.log_line(a, w, a1, 106.0, [])
            with open(os.path.join(d, 'logs', 'watch.log'), encoding='utf-8') as f:
                self.assertEqual(len(f.read().splitlines()), 2)


if __name__ == '__main__':
    unittest.main()
