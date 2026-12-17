"""Signing in by email (emailsignin.py; server src/emaillogin.js): the address, the code, a new driver's name; the game's
PROFILE page while signed out and the launcher's sign-in screen."""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import api as api_mod, emailsignin, ig_profile
from acr_daily.ingamekit import check

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_qrsignin import Sync, app_stub  # noqa: E402

T = {'token': 'b' * 64, 'steamId': '1' + '0' * 16, 'name': 'Driver 00000', 'fresh': True}


def stub():
    a = app_stub()
    a.api.auth_methods.return_value = {'steam': True, 'email': True}
    a.api.email_start.return_value = {'ticket': 'x' * 64, 'expiresIn': 600}
    a.api.email_code.return_value = dict(T)
    a.api.signed_in.side_effect = lambda r: a.s.update(token=r['token'], steamId=r['steamId'], name=r['name'])
    a.api.set_name.return_value = {'name': 'Anna', 'custom': True}
    a.sign_in, a.refresh_driver, a.profile_msg = mock.Mock(), mock.Mock(), ''
    return a


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        for p in (mock.patch('acr_daily.settings.DIR', self.dir), mock.patch('acr_daily.settings.save'),
                  mock.patch('acr_daily.emailsignin.threading.Thread', Sync)):
            p.start()
            self.addCleanup(p.stop)


class InTheGame(Case):
    def setUp(self):
        super().setUp()
        self.a = stub()
        mem = {}
        self.ig = types.SimpleNamespace(app=self.a, mem=lambda t: mem.setdefault(t, {}), browser=mock.Mock())

    def page(self):
        n = ig_profile.page(self.ig)
        self.assertEqual(check(n), [])
        return json.dumps(n, ensure_ascii=False)

    def click(self, what):
        ig_profile.click(self.ig, what, None)

    def test_address_code_name(self):
        em = emailsignin.of(self.a)
        self.assertIn('profile.email', self.page())
        self.click('email')
        self.assertIn('SEND ME A CODE', self.page())
        ig_profile.text(self.ig, 'email', 'not an address')
        self.click('emailgo')
        self.a.api.email_start.assert_not_called()
        self.assertIn('Type your email address.', self.page())
        ig_profile.text(self.ig, 'email', ' ann@example.com ')
        self.click('emailgo')
        self.a.api.email_start.assert_called_once_with('ann@example.com')
        self.assertIn('ann@example.com', self.page())
        ig_profile.text(self.ig, 'ecode', '123')
        self.click('emailgo')
        self.a.api.email_code.assert_not_called()
        ig_profile.text(self.ig, 'ecode', '123 456')
        self.click('emailgo')
        self.a.api.email_code.assert_called_once_with('x' * 64, '123456')
        self.a._signed_in.assert_called_once_with('Driver 00000')
        self.assertEqual(em.state, 'name')
        self.assertIn('profile.ename', self.page())
        ig_profile.text(self.ig, 'ename', 'Anna')
        self.click('emailgo')
        self.a.api.set_name.assert_called_once_with('Anna')
        self.assertEqual((em.state, self.a.s['name']), ('off', 'Anna'))
        self.page()

    def test_a_wrong_code_stays_one_that_is_over_asks_for_a_new_one(self):
        em = emailsignin.of(self.a)
        em.open()
        em.send('ann@example.com')
        self.a.api.email_code.side_effect = api_mod.ApiError('that is not the code in the email', 400)
        em.enter('111111')
        self.assertEqual((em.state, em.busy), ('code', False))
        self.assertIn('that is not the code', self.page())
        self.a.api.email_code.side_effect = api_mod.ApiError('this code has expired', 410)
        em.enter('111111')
        self.assertEqual(em.state, 'address')
        self.assertIn('this code has expired', self.page())
        self.assertEqual(self.a.s['token'], '')

    def test_given_up_while_the_server_answers_signs_nobody_in(self):
        em = emailsignin.of(self.a)
        em.open()
        em.send('ann@example.com')

        def late(*_a):
            em.stop()
            return dict(T)
        self.a.api.email_code.side_effect = late
        em.enter('123456')
        self.a.api.signed_in.assert_not_called()
        self.assertEqual(em.state, 'off')

    def test_not_offered_where_no_emails_are_sent_nor_by_an_older_server(self):
        self.a.api.auth_methods.return_value = {'steam': True, 'email': False}
        self.assertNotIn('profile.email', self.page())
        self.click('steam')
        self.a.sign_in.assert_called_once_with()
        self.ig.browser.assert_called_once_with()
        b = stub()
        b.api.auth_methods.side_effect = api_mod.ApiError('not found', 404)
        self.assertFalse(emailsignin.of(b).available())


try:
    import tkinter as tk  # noqa: F401
    from acr_daily.app import App
    from test_app import tk_root
    from test_inbox import click, find, texts
except ImportError:
    App = None


@unittest.skipIf(App is None, 'no Tk')
class OnTheLaunchersScreen(Case):
    def test_address_then_code(self):
        root = tk_root()
        self.addCleanup(root.destroy)
        p = mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x))
        p.start()
        self.addCleanup(p.stop)
        s = stub()
        a = App.__new__(App)
        a.root, a.api, a.s, a.steam_b = root, s.api, {'token': '', 'steamId': '', 'name': ''}, mock.Mock()
        a._signed_in = mock.Mock()
        for name in ('_account_ui', 'quit'):
            setattr(a, name, mock.Mock())
        a._gate_check()
        self.assertIsNotNone(find(a._gate, 'SIGN IN WITH YOUR PHONE'))
        b = find(a._gate, 'SIGN IN BY EMAIL')
        self.assertTrue(b is not None and b.winfo_manager())
        click(b)
        self.assertFalse(b.winfo_manager(), 'the screen is about the email alone')
        a._gate_mail._entry.insert(0, 'ann@example.com')
        click(find(a._gate, 'SEND ME A CODE'))
        s.api.email_start.assert_called_once_with('ann@example.com')
        self.assertTrue(any('ann@example.com' in str(w) for w in texts(a._gate)))
        a._gate_mail._entry.insert(0, '123456')
        click(find(a._gate_mail, 'SIGN IN'))
        s.api.email_code.assert_called_once_with('x' * 64, '123456')
        a._signed_in.assert_called_once_with('Driver 00000')


if __name__ == '__main__':
    unittest.main()
