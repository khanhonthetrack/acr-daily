"""DRIVE from a phone (phonelink.py): the link on 127.0.0.1 that the ACR Daily app for Android reaches through Tailscale.
Who may use it (the PC's own driver, by the server's word on the phone's sign-in), a DRIVE with the game running and
ready, with the game not running (started first, then the in-game DRIVE), the game not in its main menu yet (sent
again), a stake (asked in the game), a DRIVE that stops at a question, the steps told back, the PIN typed into
Sunshine, Tailscale's Serve set once, and the second copy Sunshine starts (--phone: no box over the stream)."""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ingamedrive, phonelink, saveslot  # noqa: E402

TOKEN = 'a' * 64
OTHER = 'b' * 64
ME = '76561190000000001'


class Root:
    """Tk's after(): 0 ms runs at once (the request's look at the app), later ones wait in `later` for the test."""
    def __init__(self):
        self.later = []

    def after(self, ms, fn, *a):
        if ms == 0:
            fn(*a)
        else:
            self.later.append((ms, fn, a))

    def run_later(self):
        jobs, self.later = self.later, []
        for _ms, fn, a in jobs:
            fn(*a)


class Label:
    def __init__(self):
        self.text = ''

    def cget(self, _k):
        return self.text

    def configure(self, text=''):
        self.text = text


class Ig:
    def __init__(self):
        self.cmd = {'n': 0}
        self.ask_open = False
        self.shown = False


class Judge:
    state = 'running'


class FakeApp:
    def __init__(self):
        self.s = {'token': 'c' * 64, 'steamId': ME, 'name': 'Driver'}
        self.root = Root()
        self.sub_l = Label()
        self.ingame_app = Ig()
        self.api = mock.Mock(base='https://server.test')
        ch = {'slot': 1, 'track': 'Greece Aghii Theodori Reverse', 'stageName': 'Aghii Theodori Reverse',
              'menuName': 'Aghii Theodori Reverse', 'rally': 'Greece', 'car': 'Fiat 131 Abarth',
              'weatherLabel': 'Light clouds', 'timeLabel': 'Afternoon (16:00)', 'mode': 'weekend'}
        self.dailies = {1: {'ch': ch, 'judge': None}, 2: {'ch': dict(ch, slot=2, wager={'stake': 100}), 'judge': None}}
        self.drives = []
        self.stake = None
        self.sends = True            # drive_click sends a DRIVE to the game (in-game DRIVE)

    def _tt_running(self):
        return False

    def _waiting_text(self):
        return None

    def _stake_offer(self, slot):
        return self.stake if slot == 2 else None

    def _driven(self, slot):
        return slot == 2

    def drive_click(self, slot, confirm=True, agreed=False):
        self.drives.append((slot, confirm))
        if self.sends:
            self.ingame_app.cmd = {'n': self.ingame_app.cmd['n'] + 1, 'do': 'drive'}


class Base(unittest.TestCase):
    def setUp(self):
        self.app = FakeApp()
        self.lk = phonelink.Link(self.app)
        phonelink._link = self.lk
        self.game = {'running': True, 'ready': True, 'why': None, 'launched': 0}
        g = self.game

        def launch(set_up=False):
            g['launched'] += 1
        for target, fn in ((saveslot, 'game_running'), (ingamedrive, 'ready'), (ingamedrive, 'not_ready_why'),
                           (saveslot, 'launch_game')):
            p = mock.patch.object(target, fn, {
                'game_running': lambda: g['running'],
                'ready': lambda app, allow_rally=False: g['running'] and g['ready'],
                'not_ready_why': lambda app: None if g['ready'] else (g['why'] or 'mod'),
                'launch_game': launch}[fn])
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        phonelink._link = None


class Drives(Base):
    def test_ready_game_drives_at_once_without_the_restart_question(self):
        self.assertIsNone(self.lk.start_drive('daily', 1))
        self.assertEqual(self.app.drives, [(1, False)])
        self.assertEqual(self.lk.drive['state'], 'working')
        phonelink.note(self.app, 'ready', 'SS1 set up in the game.')
        self.assertEqual(self.lk.drive['state'], 'ready')
        self.assertFalse(phonelink.pending(self.app))

    def test_game_not_running_is_started_then_driven_once_its_mod_answers(self):
        self.game.update(running=False, ready=False)
        self.assertIsNone(self.lk.start_drive('daily', 1))
        self.assertEqual(self.game['launched'], 1)
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.assertEqual(self.app.drives, [])
        self.game['running'] = True                       # (up, the mod not answering yet: waits)
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [])
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.game['ready'] = True
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [(1, False)])
        self.assertEqual(self.lk.drive['state'], 'working')

    def test_not_in_the_main_menu_yet_is_sent_again(self):
        self.lk.start_drive('daily', 1)
        self.lk.started_game_at = __import__('time').time()
        self.assertTrue(phonelink.retry(self.app, "not in the game's main menu (title screen)"))
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.app.root.run_later()
        self.assertEqual(len(self.app.drives), 2)
        self.assertFalse(phonelink.retry(self.app, 'rally in progress'))

    def test_a_stake_is_asked_in_the_game(self):
        self.app.stake = ('stake', 100)
        asked = []
        with mock.patch('acr_daily.ig_daily.ask_drive', lambda ig, slot: asked.append(slot)):
            self.assertIsNone(self.lk.start_drive('daily', 2))
        self.assertEqual(asked, [2])
        self.assertTrue(self.app.ingame_app.ask_open)
        self.assertEqual(self.lk.drive['state'], 'asked')
        self.assertEqual(self.app.drives, [])

    def test_a_drive_that_stops_at_a_question_says_so(self):
        self.app.sends = False
        self.app.sub_l.text = 'Downloading the stage…'
        self.lk.start_drive('daily', 1)
        self.assertEqual(self.lk.drive['state'], 'asked')
        self.assertIn('Downloading the stage', self.lk.drive['words'])

    def test_reasons_not_to(self):
        self.app.dailies[1]['judge'] = Judge()
        self.assertTrue(self.lk.start_drive('daily', 1))
        self.app.dailies[1]['judge'] = None
        self.assertTrue(self.lk.start_drive('daily', 9))
        self.assertTrue(self.lk.start_drive('tt', 1))
        self.app.stake = ('no', 'Not enough credits.')
        self.assertEqual(self.lk.start_drive('daily', 2), 'Not enough credits.')
        self.app.s['token'] = ''
        self.assertTrue(self.lk.start_drive('daily', 1))
        self.assertEqual(self.app.drives, [])

    def test_the_same_drive_asked_again_is_not_done_twice(self):
        self.game.update(running=False, ready=False)
        self.lk.start_drive('daily', 1)
        self.lk.start_drive('daily', 1)
        self.assertEqual(self.game['launched'], 1)

    def test_notes_of_a_drive_from_the_pc_itself_are_not_the_phones(self):
        phonelink.note(self.app, 'ready', 'x')
        self.assertEqual(self.lk.drive['state'], 'idle')

    def test_snapshot(self):
        st = phonelink.snapshot(self.app)
        self.assertEqual([d['slot'] for d in st['dailies']], [1, 2])
        d1, d2 = st['dailies']
        self.assertEqual((d1['title'], d1['rally'], d1['car'], d1['canDrive'], d1['driven']),
                         ('SS1', 'Greece', 'Fiat 131 Abarth', True, False))
        self.assertEqual((d2['stake'], d2['driven']), (100, True))
        self.assertIn('Light clouds', d1['conditions'])
        self.assertEqual(st['game'], {'running': True, 'ready': True})
        self.assertEqual(st['steamId'], ME)


class Http(Base):
    def setUp(self):
        super().setUp()
        self.asked = []

        def whose(token):
            self.asked.append(token)
            return {TOKEN: ME, OTHER: '76561190000000099'}.get(token)
        self.lk._whose = whose
        with mock.patch.object(phonelink, 'PORT', 0), mock.patch.object(phonelink, 'ensure_serve', lambda: 'ok'):
            self.assertTrue(self.lk.start())
        self.addCleanup(self.lk.stop)
        self.base = 'http://127.0.0.1:%d' % self.lk.server.server_address[1]

    def call(self, path, body=None, token=TOKEN):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     method='POST' if body is not None else 'GET',
                                     headers=dict({'Content-Type': 'application/json'},
                                                  **({'Authorization': 'Bearer ' + token} if token else {})))
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_hello_needs_no_sign_in(self):
        self.assertEqual(self.call('/phone/v1/hello', token=None), (200, {'app': 'ACR Daily',
                                                                         'version': phonelink.__version__, 'link': 1}))

    def test_only_this_pcs_driver(self):
        self.assertEqual(self.call('/phone/v1/state', token=None)[0], 401)
        self.assertEqual(self.call('/phone/v1/state', token='c' * 64)[0], 401)     # (no one's)
        self.assertEqual(self.call('/phone/v1/state', token=OTHER)[0], 403)
        code, st = self.call('/phone/v1/state')
        self.assertEqual(code, 200)
        self.assertEqual(st['name'], 'Driver')
        self.call('/phone/v1/state')
        self.assertEqual(self.asked.count(TOKEN), 1)                                # (the server asked once)

    def test_drive_and_its_state(self):
        code, got = self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1})
        self.assertEqual((code, got['ok'], got['drive']['state'], got['drive']['slot']), (200, True, 'working', 1))
        self.assertEqual(self.app.drives, [(1, False)])
        self.app.dailies[1]['judge'] = Judge()
        code, got = self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1})
        self.assertEqual(code, 409)
        self.assertIn('Finish', got['error'])
        self.assertEqual(self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1}, token=OTHER)[0], 403)

    def test_the_pc_signed_out(self):
        self.app.s['token'] = ''
        self.assertEqual(self.call('/phone/v1/state')[0], 403)

    def test_unknown_paths(self):
        self.assertEqual(self.call('/phone/v1/nothing')[0], 404)
        self.assertEqual(self.call('/phone/v1/nothing', {})[0], 404)


class Pairing(unittest.TestCase):
    def test_pin_into_sunshine(self):
        s = {}
        self.assertEqual(phonelink.pair(s, '12a4', 'S22')[0], 400)
        self.assertEqual(phonelink.pair(s, '1234', 'S22')[0], 409)                  # (no login kept)
        sent = []

        class Answer(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=None, context=None):
            sent.append((req.full_url, json.loads(req.data), req.get_header('Authorization')))
            return Answer(b'{"status": true}')
        with mock.patch.object(phonelink, 'sunshine_login', lambda s: ('admin', 'pw')):
            self.assertEqual(phonelink.pair(s, '1234', 'Galaxy S22 <x>', opener=opener), (200, {'ok': True}))
            self.assertEqual(sent[0][0], 'https://localhost:47990/api/pin')
            self.assertEqual(sent[0][1], {'pin': '1234', 'name': 'Galaxy S22 x'})
            self.assertTrue(sent[0][2].startswith('Basic '))

            def refused(req, timeout=None, context=None):
                raise urllib.error.HTTPError(req.full_url, 401, 'no', {}, io.BytesIO(b''))
            self.assertEqual(phonelink.pair(s, '1234', 'S22', opener=refused)[0], 409)

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI')
    def test_login_kept_encrypted(self):
        s = {}
        self.assertTrue(phonelink.set_sunshine_login(s, 'admin', 'pässword'))
        self.assertNotIn('admin', s['sunshineLogin'])
        self.assertEqual(phonelink.sunshine_login(s), ('admin', 'pässword'))
        self.assertTrue(phonelink.set_sunshine_login(s, '', ''))
        self.assertIsNone(phonelink.sunshine_login(s))
        self.assertIsNone(phonelink.sunshine_login({'sunshineLogin': 'bm90IGEgYmxvYg=='}))


class Serve(unittest.TestCase):
    def test_set_once(self):
        calls = []

        def run(args, **kw):
            calls.append(args[1:])
            out = '|-- tcp://100.1.2.3:8834\n|--> tcp://127.0.0.1:8834\n' if args[1:] == ['serve', 'status'] and len(calls) > 2 else ''
            return mock.Mock(returncode=0, stdout=out, stderr='')
        with tempfile.NamedTemporaryFile(delete=False) as f:
            exe = f.name
        self.addCleanup(os.remove, exe)
        self.assertEqual(phonelink.ensure_serve(run, exe), 'ok')
        self.assertEqual(calls[1], ['serve', '--bg', '--tcp', '8834', 'tcp://127.0.0.1:8834'])
        self.assertEqual(phonelink.ensure_serve(run, exe), 'ok')
        self.assertEqual(len(calls), 3)                                             # (already there: asked only)
        self.assertEqual(phonelink.ensure_serve(run, exe + '.none'), 'no tailscale')


class SecondCopy(unittest.TestCase):
    def test_sunshines_second_start_shows_no_box(self):
        from acr_daily import app as app_mod
        told, shown = [], []
        with mock.patch.object(app_mod.single, 'acquire', lambda wait_s=0.0: False), \
                mock.patch.object(app_mod.single, 'tell_running', lambda: told.append(1)), \
                mock.patch.object(app_mod.phonelink, 'show_running', lambda: shown.append(1)), \
                mock.patch.object(app_mod, 'record_crashes', lambda: None), \
                mock.patch.object(sys, 'argv', ['ACR-Daily.exe', '--phone']):
            app_mod.main()
        self.assertEqual((told, shown), ([], [1]))
        with mock.patch.object(app_mod.single, 'acquire', lambda wait_s=0.0: False), \
                mock.patch.object(app_mod.single, 'tell_running', lambda: told.append(1)), \
                mock.patch.object(app_mod, 'record_crashes', lambda: None), \
                mock.patch.object(sys, 'argv', ['ACR-Daily.exe']):
            app_mod.main()
        self.assertEqual(told, [1])


if __name__ == '__main__':
    unittest.main()
