"""Signing in with a phone (qrsignin.py; server src/qrlogin.js): a code from the server, its QR, the phone's yes picked
up with the secret only this app knows, the account loaded as after Steam; a code that runs out, a server that can't
be reached. The pages: the game's PROFILE while signed out (ig_profile.py) and the launcher's sign-in screen
(signinui.py)."""
import hashlib
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import api as api_mod, ig_profile, qrcode_min, qrsignin
from acr_daily.ingamekit import check

URL = 'https://acrdaily.com/q/' + 'A' * 64


class Sync:
    """threading.Thread, run where it is started (the poll's sleeps patched away)."""

    def __init__(self, target, args=(), daemon=None):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


def app_stub():
    a = types.SimpleNamespace(root=None, s={'token': '', 'steamId': '', 'name': ''})
    a.api = mock.Mock(configured=True)
    a.api.qr_start.return_value = {'code': 'A' * 64, 'url': URL, 'check': '0427', 'expiresIn': 300, 'poll': 3}
    a._signed_in, a._profile_fetch = mock.Mock(), mock.Mock()
    a.profile_part, a.profile_data, a.shop_data = 'profile', None, None
    return a


class Flow(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (mock.patch('acr_daily.settings.DIR', self.dir), mock.patch('acr_daily.qrsignin.threading.Thread', Sync),
                  mock.patch('acr_daily.qrsignin.time.sleep')):
            p.start()
            self.addCleanup(p.stop)

    def test_the_phone_says_yes_the_app_is_signed_in(self):
        a = app_stub()
        seen = []
        a.api.qr_poll.side_effect = [{'waiting': True}, {'waiting': True},
                                     {'token': 'b' * 64, 'steamId': '76561198000000001', 'name': 'Ann'}]
        qs = qrsignin.of(a)
        self.assertIs(qrsignin.of(a), qs, 'one for the app: the launcher and the game show the same')
        qs.listeners.append(lambda: seen.append((qs.state, qs.png)))
        qs.start()
        h = a.api.qr_start.call_args[0][0]
        d = a.api.qr_poll.call_args[0][0]
        self.assertEqual(hashlib.sha256(d.encode()).hexdigest(), h, 'the server gets the hash, the poll the secret')
        self.assertRegex(d, r'^[0-9a-f]{64}$')
        self.assertEqual(a.api.qr_poll.call_count, 3)
        a.api.signed_in.assert_called_once_with({'token': 'b' * 64, 'steamId': '76561198000000001', 'name': 'Ann'})
        a._signed_in.assert_called_once_with('Ann')
        a._profile_fetch.assert_called_once_with()
        self.assertEqual(qs.state, 'off')
        shown = [png for state, png in seen if state == 'showing']
        self.assertTrue(shown and shown[0].endswith('.png'))
        self.assertFalse(os.path.exists(shown[0]), 'the QR picture goes once signed in')

    def test_a_code_runs_out_a_new_one_is_asked_for(self):
        a = app_stub()
        a.api.qr_start.return_value = dict(a.api.qr_start.return_value, expiresIn=0)
        qs = qrsignin.of(a)
        qs.start()
        self.assertEqual(qs.state, 'expired')
        a.api.qr_poll.assert_not_called()
        a._signed_in.assert_not_called()
        qs.start()
        self.assertEqual(a.api.qr_start.call_count, 2)

    def test_no_server_no_code_and_signed_in_already_nothing(self):
        a = app_stub()
        a.api.qr_start.side_effect = api_mod.ApiError('no connection to the server', unreachable=True)
        qs = qrsignin.of(a)
        qs.start()
        self.assertEqual((qs.state, qs.msg), ('failed', 'no connection to the server'))
        b = app_stub()
        b.s['token'] = 'x' * 64
        qrsignin.of(b).start()
        b.api.qr_start.assert_not_called()

    def test_signed_in_with_steam_meanwhile_the_qr_goes(self):
        a = app_stub()

        def poll(_d):
            a.s['token'] = 'c' * 64            # (Steam answered while the QR was up)
            return {'waiting': True}
        a.api.qr_poll.side_effect = poll
        a.api.qr_poll(None)                    # (the first look already sees the token)
        qs = qrsignin.of(a)
        qs.start()
        self.assertEqual(qs.state, 'off')
        a._signed_in.assert_not_called()

    def test_the_qr_fits_the_qr_maker(self):
        self.assertTrue(qrcode_min.matrix(URL))
        path = qrsignin.qr_png(URL)
        with open(path, 'rb') as f:
            self.assertEqual(f.read(8), b'\x89PNG\r\n\x1a\n')


class ApiCalls(unittest.TestCase):
    def test_the_requests_and_the_account_kept(self):
        a = api_mod.Api({'token': ''})
        with mock.patch.object(a, '_req', return_value={}) as req:
            a.qr_start('h' * 64)
            a.qr_poll('d' * 64)
        self.assertEqual(req.call_args_list[0][0][:3], ('POST', '/auth/qr/start', {'h': 'h' * 64}))
        self.assertEqual(req.call_args_list[1][0][:3], ('POST', '/auth/qr/poll', {'d': 'd' * 64}))
        for call in req.call_args_list:
            self.assertFalse(call[1].get('auth'), 'signed out: no token sent')
        with mock.patch('acr_daily.api.settings.save') as save:
            a.signed_in({'token': 'b' * 64, 'steamId': '7', 'name': 'Ann'})
        self.assertEqual((a.s['token'], a.s['steamId'], a.s['name']), ('b' * 64, '7', 'Ann'))
        save.assert_called_once_with(a.s)


class InTheGame(unittest.TestCase):
    """PROFILE signed out: SIGN IN WITH YOUR PHONE, the QR with its code and time, a new code once it ran out."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch('acr_daily.settings.DIR', self.dir)
        p.start()
        self.addCleanup(p.stop)
        self.a = app_stub()
        mem = {}
        self.ig = types.SimpleNamespace(app=self.a, mem=lambda t: mem.setdefault(t, {}))

    def words(self, n, out=None):
        out = [] if out is None else out
        if isinstance(n, dict):
            if n.get('s'):
                out.append(n['s'])
            for c in n.get('c') or []:
                self.words(c, out)
            if isinstance(n.get('c'), dict):
                self.words(n['c'], out)
        return out

    def test_every_state_draws(self):
        qs = qrsignin.of(self.a)
        for state in ('off', 'starting', 'expired', 'failed'):
            qs.state, qs.msg = state, 'no connection'
            n = ig_profile.page(self.ig)
            self.assertEqual(check(n), [], state)
        qs.state, qs.msg = 'off', ''
        self.assertIn('SIGN IN WITH YOUR PHONE', self.words(ig_profile.page(self.ig)))
        qs.state, qs.png, qs.check = 'showing', qrsignin.qr_png(URL), '0427'
        qs.until = qrsignin.time.monotonic() + 125
        n = ig_profile.page(self.ig)
        self.assertEqual(check(n), [])
        said = self.words(n)
        self.assertIn('0427', said)
        self.assertTrue(any(w.startswith('Expires in 2:0') for w in said), said)

    def test_the_buttons(self):
        qs = qrsignin.of(self.a)
        with mock.patch.object(qs, 'start') as start, mock.patch.object(qs, 'stop') as stop:
            ig_profile.click(self.ig, 'qr', None)
            ig_profile.click(self.ig, 'qrstop', None)
        start.assert_called_once_with()
        stop.assert_called_once_with()


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import tkinter as tk  # noqa: F401
    from acr_daily.app import App
    from test_app import tk_root
    from test_inbox import click, find, texts
except ImportError:                       # (no Tk here: the launcher's part is tried where there is)
    App = None


@unittest.skipIf(App is None, 'no Tk')
class OnTheLaunchersScreen(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.root = tk_root()
        self.addCleanup(self.root.destroy)
        for p in (mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)),
                  mock.patch('acr_daily.signinui.threading.Thread'), mock.patch('acr_daily.settings.DIR', self.dir)):
            p.start()
            self.addCleanup(p.stop)
        a = App.__new__(App)
        a.root, a.api, a.steam_b = self.root, mock.Mock(configured=True), mock.Mock()
        a.s = {'token': '', 'steamId': '', 'name': ''}
        for name in ('_account_ui', '_mark_tabs', 'open_home', 'flush_leagues', 'quit'):
            setattr(a, name, mock.Mock())
        self.a = a

    def test_the_box_fits_the_small_window(self):
        """Signed out with the launcher's window (520 wide): the box was cut at the right."""
        a = self.a
        a._gate_check()
        self.root.update_idletasks()
        box = self.root.nametowidget(a._gate_cv.itemcget(a._gate_box, 'window')).winfo_reqwidth()
        k = self.root.winfo_fpixels('1i') / 96
        self.assertIn('<Configure>', self.root.nametowidget(a._gate_cv.itemcget(a._gate_box, 'window')).bind())
        self.assertEqual(a._gate_x(box + 40), 20)
        self.assertEqual(a._gate_x(box - 40), 0)
        self.assertEqual(a._gate_x(box + 1000), round(80 * k))

    def test_the_qr_up_with_its_code_then_cancelled(self):
        a = self.a
        a._gate_check()
        qs = qrsignin.of(a)
        b = find(a._gate, 'SIGN IN WITH YOUR PHONE')
        self.assertIsNotNone(b)
        with mock.patch.object(qs, 'start') as start:
            click(b)
        start.assert_called_once_with()
        qs.state, qs.png, qs.check = 'showing', qrsignin.qr_png(URL), '0427'
        qs.until = qrsignin.time.monotonic() + 300
        qs._changed()
        said = texts(a._gate)
        self.assertIn('0427', said)
        self.assertIn("Scan it with your phone's camera", said)
        # (5:00 when it is drawn within one tick of Windows' clock, 16 ms)
        self.assertTrue(any(str(w).startswith(('Expires in 4:5', 'Expires in 5:00')) for w in said), said)
        click(find(a._gate, 'CANCEL'))
        self.assertEqual(qs.state, 'off')
        self.assertNotIn('0427', texts(a._gate))
        self.assertIsNotNone(find(a._gate, 'SIGN IN WITH YOUR PHONE'))


if __name__ == '__main__':
    unittest.main()
