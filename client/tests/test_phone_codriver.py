"""A co-driver on a phone (docs/party-mode.md): sat in from the notes page the driver's QR opens. Named like any co-driver,
with no game there: no link, no microphone; one press starts the stage; the driver can send them away."""
import json
import tempfile
import types
import unittest
from unittest import mock

from acr_daily import copilot, customcrew, ig_casual, ig_copilot, settings
from acr_daily.ingamekit import check

try:
    from tests import test_casual as tc
    from tests.test_copilot import CH, app_stub, lobby
except ImportError:                          # (run by unittest discover -s tests)
    import test_casual as tc
    from test_copilot import CH, app_stub, lobby

ANN = {'steamId': '2', 'name': 'Ann', 'role': 'codriver', 'ready': True, 'phone': True}
now = lambda target, daemon: types.SimpleNamespace(start=target)


class Case(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(settings, 'DIR', tempfile.mkdtemp())
        p.start()
        self.addCleanup(p.stop)


class Daily(Case):
    def crew(self):
        a = app_stub()
        a.api.base = 'https://acrdaily.com'
        cp = copilot.Copilot(a)
        cp.refresh = lambda force=False: None
        cp.day = {'on': True, 'revealed': False, 'tries': {}, 'lobbies': []}
        cp.board = {'entries': []}
        ig = mock.Mock()
        ig.app.copilot, ig.app.s = cp, {'token': 't', 'steamId': '1'}
        mem = {}
        ig.mem = lambda tab: mem.setdefault(tab, {})
        return a, cp, ig

    def test_the_lobby_with_one_press_to_start_and_one_to_send_them_away(self):
        a, cp, ig = self.crew()
        cp._take_lobby(lobby(guest=ANN, notesUrl='/n/abcdefghijkl'))
        self.assertTrue(cp.on_phone())
        self.assertIsNone(cp.crew, 'no link, no microphone')
        page = ig_copilot.page(ig)
        self.assertEqual(check(page), [])
        words = json.dumps(page)
        for w in ('copilot.phonego', 'copilot.phoneout', 'DRIVE WITH ANN', 'ON A PHONE', 'qr2-'):
            self.assertIn(w, words)
        for w in ('copilot.alone', 'copilot.ready', 'copilot.unready'):
            self.assertNotIn(w, words)
        with mock.patch.object(copilot.threading, 'Thread', now):
            a.api.copilot_ready.return_value = {'lobby': lobby('started', guest=ANN, ch=CH)}
            ig_copilot.click(ig, 'phonego', None)             # (asked first: both use their one go)
            a.api.copilot_ready.assert_not_called()
            self.assertIn('Ann', ig.ask.call_args[0][1][0])
            ig.ask.call_args[0][3]()
            a.api.copilot_ready.assert_called_once_with(4, True)
        a._tt_drive_go.assert_called_once_with(copilot.CP_SLOT)
        self.assertIsNone(cp.crew)
        self.assertFalse(cp.alone())
        self.assertTrue(cp.mod_on(), 'the game\'s own co-driver off')
        page = ig_copilot.page(ig)
        self.assertEqual(check(page), [])
        self.assertIn('Ann reads the notes from their phone', json.dumps(page))

    def test_gone_while_asked_starts_nothing(self):
        a, cp, ig = self.crew()
        cp._take_lobby(lobby(guest=ANN))
        ig_copilot.click(ig, 'phonego', None)
        cp._take_lobby(lobby(guest=None))
        ig.ask.call_args[0][3]()
        a.api.copilot_ready.assert_not_called()

    def test_sent_away(self):
        a, cp, ig = self.crew()
        cp._take_lobby(lobby(guest=ANN))
        a.api.copilot_remove.return_value = {'lobby': lobby(guest=None, wants='codriver')}
        with mock.patch.object(copilot.threading, 'Thread', now):
            ig_copilot.click(ig, 'phoneout', None)
            ig_copilot.click(ig, 'phoneout', None)
        a.api.copilot_remove.assert_called_once_with(4)
        self.assertIn('copilot.alone', json.dumps(ig_copilot.page(ig)))


class CasualLobby(Case):
    def test_no_link_to_a_phone_one_to_the_game(self):
        a, cs = tc.made()
        l = tc.lobby('1', n=3)
        l['members'][1].update(phone=True, ready=True)
        cs.lobby = l
        self.assertEqual(cs.peers(), [('3', 2)])
        self.assertEqual([s[0] for s in cs.speakers()], ['Bob', 'You'])
        self.assertFalse(cs.solo())
        l['members'][2].update(phone=True)
        self.assertTrue(cs.solo())
        ig = tc.Fake(cs)
        page = ig_casual.page(ig)
        self.assertEqual(check(page), [])
        self.assertIn('casual.phoneout:2', json.dumps(page))
        cs.remove_phone = mock.Mock()
        ig_casual.click(ig, 'phoneout', '2')
        cs.remove_phone.assert_called_once_with('2')
        me = tc.lobby('2', n=3)
        me['members'][2].update(phone=True)
        cs.lobby = me
        self.assertNotIn('casual.phoneout', json.dumps(ig_casual.page(ig)), 'the host only')


class CrewEvent(Case):
    def test_the_game_s_co_driver_off_with_no_link(self):
        a = app_stub()
        a.custom_crew = None
        key = ('cu7', 123)
        view = {'phase': 'running', 'crew': {'role': 'driver', 'paired': True, 'partner': dict(ANN)}}
        with mock.patch.object(customcrew.CustomCrew, 'start_link') as link:
            customcrew.sync(a, key, view)
            link.assert_not_called()
            self.assertIsInstance(a.custom_crew, customcrew.CustomCrew)
            view['crew']['partner'].pop('phone')
            customcrew.sync(a, key, view)
            link.assert_called_once()


if __name__ == '__main__':
    unittest.main()
