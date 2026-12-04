"""COMMUNITY SERVERS (acrdaily.com/servers): the relay run with a SERVER CODE (live/relay.py), the server app around it
(live/acrserver.py) and the app's choice of server for an event (acr_daily/relays.py)."""
import base64
import hashlib
import hmac
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'live'))
from acr_daily import livelink, relays  # noqa: E402
import acrserver  # noqa: E402
import relay  # noqa: E402


def free_port():
    import socket
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait(cond, timeout=5.0):
    t = time.time()
    while time.time() - t < timeout:
        if cond():
            return True
        time.sleep(0.02)
    return False


KEY_HEX = '0102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f20'
KEY = bytes.fromhex(KEY_HEX)
CODE = '12.' + KEY_HEX


def ticket(sid, name, r=None, key=KEY):
    """As server/src/livetickets.js makes them for a community server: r is its id, signed with its key."""
    t = {'k': 'live', 's': sid, 'n': name, 'e': time.time() * 1000 + 3600e3}
    if r is not None:
        t['r'] = r
    payload = base64.urlsafe_b64encode(json.dumps(t).encode()).decode().rstrip('=')
    sig = base64.urlsafe_b64encode(hmac.new(key, payload.encode(), hashlib.sha256).digest()).decode().rstrip('=')
    return payload + '.' + sig


class Code(unittest.TestCase):
    def test_server_code(self):
        self.assertEqual(relay.parse_server_code('  ' + CODE + '\n'), (12, KEY))
        self.assertEqual(relay.parse_server_code('12.' + KEY_HEX.upper()), (12, KEY))
        for bad in ('', None, '12', KEY_HEX, '12.' + KEY_HEX[:-1], 'x.' + KEY_HEX, '12:' + KEY_HEX):
            with self.assertRaises(ValueError):
                relay.parse_server_code(bad)

    def test_heartbeat_signed_as_the_site_checks_it(self):
        # (server/src/relays.js heartbeatSig with the same key and values)
        self.assertEqual(relay.heartbeat_sig(KEY, 12, 1764849600000, 3, '1.1'),
                         '998d6a8e01669fc3aed8c25435d9e3eb471b598f446a933b4b91e6072438967f')


class Site(http.server.BaseHTTPRequestHandler):
    beats = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])).decode())
        Site.beats.append((self.path, body))
        ok = body.get('sig') == relay.heartbeat_sig(KEY, body['id'], body['ts'], body['drivers'], body['version'])
        self.send_response(200 if ok else 403)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{"ok":true}' if ok else b'{"error":"bad signature"}')

    def log_message(self, *a):
        pass


class ServerApp(unittest.TestCase):
    """The server app's relay: started with the code, heard by ACR Daily, only its own drivers let in, stopped."""

    @classmethod
    def setUpClass(cls):
        cls.site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=cls.site.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.site.shutdown()

    def test_runs_heard_only_its_own_tickets_stops(self):
        Site.beats.clear()
        port = free_port()
        r = acrserver.Runner(site='http://127.0.0.1:%d' % self.site.server_address[1])
        with self.assertRaises(ValueError):
            r.start('not a code', port)
        self.assertEqual(r.state, 'stopped')
        r.start(CODE, port)
        links = []
        try:
            self.assertTrue(wait(lambda: r.state == 'running' and r.snapshot() is not None, 10))
            self.assertTrue(wait(lambda: (r.snapshot() or {}).get('heartbeat', {}).get('ok') is True, 10))
            path, beat = Site.beats[0]
            self.assertEqual((path, beat['id'], beat['drivers'], beat['version']), ('/api/relays/heartbeat', 12, 0, relay.RELAY_VERSION))
            url = 'ws://127.0.0.1:%d/live' % port
            tk = lambda t: (lambda: {'ticket': t, 'name': 'x', 'expires': time.time() * 1000 + 3600e3})
            mine = livelink.LiveLink(url, 'Ana', ticket=tk(ticket('76561198000000001', 'Ana', r=12)))
            daily = livelink.LiveLink(url, 'Ben', ticket=tk(ticket('76561198000000002', 'Ben')))           # ACR Daily's
            other = livelink.LiveLink(url, 'Cy', ticket=tk(ticket('76561198000000003', 'Cy', r=13)))        # another server's
            links += [mine, daily, other]
            self.assertTrue(wait(lambda: mine.state == 'live', 10))
            time.sleep(1.0)
            self.assertNotEqual(daily.state, 'live')
            self.assertNotEqual(other.state, 'live')
            snap = r.snapshot()
            self.assertEqual([d['name'] for d in snap['drivers']], ['Ana'])
            self.assertEqual(snap['reached'], 1)
        finally:
            for x in links:
                x.close()
            r.stop()
        self.assertEqual(r.state, 'stopped')
        self.assertIsNone(r.snapshot())

    def test_a_port_in_use_is_said(self):
        import socket
        s = socket.socket()
        s.bind(('0.0.0.0', 0))
        s.listen(1)
        try:
            r = acrserver.Runner(site='http://127.0.0.1:%d' % self.site.server_address[1])
            r.start(CODE, s.getsockname()[1])
            self.assertTrue(wait(lambda: r.state == 'error', 10))
            self.assertIn('port', r.error)
        finally:
            s.close()

    def test_config_kept(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'sub', 'server.json')
            self.assertEqual(acrserver.load_config(p), {})
            acrserver.save_config({'code': CODE, 'port': 9000, 'autostart': True}, p)
            self.assertEqual(acrserver.load_config(p)['port'], 9000)
        self.assertEqual([acrserver.good_port(v) for v in ('8765', ' 1024 ', '80', '70000', 'x', '')], [8765, 1024, None, None, None, None])


class Crew:
    def __init__(self, key_):
        self.key_ = key_


class App:
    def __init__(self, room=None, crew=None):
        self.room_now = lambda: room
        self.crew_owner = lambda: crew


class Choice(unittest.TestCase):
    def test_which_room_asks(self):
        self.assertEqual(relays.key_of(App('ev:41')), 'ev:41')
        self.assertEqual(relays.key_of(App('live:7')), 'live:7')
        self.assertEqual(relays.key_of(App('ev:41', Crew(('cu9', 123)))), 'cu:9')     # a custom crew: its event's
        for room in ('daily:2026-12-04', 'tt:3', 'free', 'cp:5', None, 'ev:x'):
            self.assertIsNone(relays.key_of(App(room)), room)
        self.assertIsNone(relays.key_of(object()))

    def test_never_waits_keeps_its_answer_asks_again(self):
        now = [0.0]
        jobs, asked = [], []
        answers = {'ev:1': {'id': 4, 'name': 'Nordic', 'url': 'ws://203.0.113.7:8765/live'}, 'ev:2': None}

        def ask(key):
            asked.append(key)
            if key == 'ev:3':
                raise OSError('offline')
            return answers[key]
        p = relays.Picker(ask, clock=lambda: now[0], spawn=jobs.append)
        self.assertIsNone(p.relay_for(None))
        self.assertIsNone(p.relay_for('ev:1'))            # not known yet: ACR Daily's, and asked on a thread
        self.assertIsNone(p.relay_for('ev:1'))            # (asked once)
        self.assertEqual(len(jobs), 1)
        jobs.pop()()
        self.assertEqual(p.relay_for('ev:1')['id'], 4)
        now[0] = relays.KEEP_S - 1
        p.relay_for('ev:1')
        self.assertEqual(jobs, [])                        # kept
        now[0] = relays.KEEP_S + 1
        self.assertEqual(p.relay_for('ev:1')['id'], 4)    # asked again, the old answer meanwhile
        answers['ev:1'] = None                            # the event went back to ACR Daily's
        jobs.pop()()
        self.assertIsNone(p.relay_for('ev:1'))
        p.relay_for('ev:3')
        jobs.pop()()                                      # failed: nothing, asked again after RETRY_S
        now[0] += relays.RETRY_S - 1
        p.relay_for('ev:3')
        self.assertEqual(jobs, [])
        now[0] += 2
        p.relay_for('ev:3')
        self.assertEqual(len(jobs), 1)
        answers['ev:5'] = {'id': 5, 'url': 'http://not-a-relay'}
        p.relay_for('ev:5')
        jobs.pop()()
        jobs.pop()()
        self.assertIsNone(p.relay_for('ev:5'))            # (only a ws:// or wss:// address)


if __name__ == '__main__':
    unittest.main()
