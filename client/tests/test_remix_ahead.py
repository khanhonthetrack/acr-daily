"""A CUSTOM event's REMIX stages made when its driver registers, not at DRIVE (issue #118): asked once a session, only
for a registered driver, only stages not ready; the game closed for them started again."""
import unittest
from unittest import mock

from acr_daily import remix, remixui

SID = 'SG777777L4300HafrenSouthFullForward'


class Fake(remixui.RemixUI):
    def __init__(self):
        self.calls = []

    def remix_missing(self, stage_ids, what, then, remixes=None, ahead=False):
        self.calls.append((stage_ids, what, ahead, remixes))
        self.then = then
        return True


def view(signed=True, rx=True):
    return {'custom': {'name': 'Friday Remix'},
            'me': {'signedUp': signed, **({'remix': [{'stageId': SID, 'remix': {'version': '0.4.3'}}]} if rx else {})}}


class Ahead(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch('acr_daily.modinstall.game_dir', return_value='C:/ACR'),
                  mock.patch.object(remix, 'needed', side_effect=lambda ids, g, rx=None: [remix.spec_of(i) for i in ids])):
            p.start()
            self.addCleanup(p.stop)

    def test_made_once_on_registration_with_the_game_started_again(self):
        a = Fake()
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            a.remix_ahead(('cu5', 1), view())
            a.remix_ahead(('cu5', 1), view())                    # (polled again: asked once)
        self.assertEqual(len(a.calls), 1)
        self.assertEqual(a.calls[0][:3], ([SID], 'Friday Remix', True))
        with mock.patch('acr_daily.saveslot.game_running', return_value=False), \
                mock.patch('acr_daily.saveslot.launch_game') as launch:
            a.then()                                              # (made and put in: the game it closed, started again)
        launch.assert_called_once()

    def test_in_the_game_asked_there_by_a_click_of_its_own(self):
        a = Fake()
        ran = []
        a.ingame_app = type('IG', (), {'shown': True, 'run': lambda self, fn: (ran.append(fn), fn())})()
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            a.remix_ahead(('cu8', 1), view())
        self.assertEqual((len(ran), len(a.calls)), (1, 1))
        ran[0]()                                                  # (YES in the game: done again, not refused as asked)
        self.assertEqual(len(a.calls), 2)

    def test_nothing_unregistered_without_remix_or_ready(self):
        a = Fake()
        a.remix_ahead(('cu5', 1), view(signed=False))
        a.remix_ahead(('cu6', 1), view(rx=False))
        with mock.patch.object(remix, 'needed', return_value=[]):
            a.remix_ahead(('cu7', 1), view())
        self.assertEqual(a.calls, [])


if __name__ == '__main__':
    unittest.main()
