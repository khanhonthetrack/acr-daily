"""DAILIES' CODRIVER card (ig_daily.py, the user 11 Dec 2026: "For events for daily just put the codriver daily (press
drive and it moves to the codriver daily page)")."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import ig_daily, ingamekit


class Ig:
    def __init__(self, cp):
        self.app = NS(s={'steamId': '1'}, copilot=cp)
        self.tab = 'daily'
        self.opened = mock.Mock()

    def mem(self, k):
        return {}


class CodriverCard(unittest.TestCase):
    def test_it_draws_and_drive_opens_its_page(self):
        board = {'entries': [{'rank': 1, 'totalMs': 81000, 'driver': {'steamId': '1', 'name': 'Ann'},
                              'codriver': {'steamId': '2', 'name': 'Bo'}}]}
        for day, b in (({'on': True, 'reward': 20}, None), ({'on': True, 'revealed': True, 'tries': {'driver': 1},
                                                             'stage': {'stageName': 'Elatia', 'car': 'Polo'}}, board)):
            ig = Ig(NS(day=day, board=b))
            with mock.patch.object(ig_daily, 'picture', return_value=None):
                node = ig_daily.cp_card(ig, 440)
            self.assertEqual(ingamekit.check(node), [])
            self.assertIn('daily.cpdrive', str(node))
        ig_daily.click(ig, 'cpdrive', '0')
        self.assertEqual(ig.tab, 'copilot')
        ig.opened.assert_called()


if __name__ == '__main__':
    unittest.main()


class ProfileCalendar(unittest.TestCase):
    """PROFILE › CALENDAR in the game (ig_profile.part_calendar): its links open the browser, an event its page."""

    def test_the_calendar_part(self):
        import os
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_profileui import calendar
        from acr_daily import ig_profile
        app = NS(calendar_data=calendar(), profile_msg='', shop_data=None, calendar_open=mock.Mock(return_value=True),
                 calendar_copy=mock.Mock(return_value='https://acrdaily.com/cal/x.ics'), calendar_new=mock.Mock(), open_page=mock.Mock())
        ig = NS(mem=lambda k: ig.m.setdefault(k, {}), m={}, app=app, browser=mock.Mock())
        node = ig_profile.part_calendar(ig, {})
        self.assertEqual(ingamekit.check(node), [])
        for x in ('profile.cal:google', 'profile.cal:outlook', 'profile.cal:office', 'profile.cal:webcal', 'profile.cal:download',
                  'profile.calcopy', 'profile.calnew', 'profile.calev:0', 'profile.calev:1', 'Rally Alsace · Club Championship',
                  'SUBSCRIBE IN', 'DOWNLOAD A COPY'):
            self.assertIn(x, str(node))
        ig_profile.click(ig, 'cal', 'google')
        app.calendar_open.assert_called_with('google')
        ig.browser.assert_called_once()
        ig_profile.click(ig, 'calcopy', None)
        self.assertIn('Link copied', ig.m['profile']['calmsg'])
        self.assertIn('Link copied', str(ig_profile.part_calendar(ig, {})))
        ig_profile.click(ig, 'calev', '1')
        app.open_page.assert_called_with('/ranked')
        ig_profile.click(ig, 'calev', '9')                     # (none such: nothing)
        self.assertEqual(app.open_page.call_count, 1)
        ig_profile.click(ig, 'calnew', None)
        app.calendar_new.assert_called_once()
        app.calendar_data = dict(calendar(), events=[])
        self.assertIn('Nothing coming yet', str(ig_profile.part_calendar(ig, {})))
        app.calendar_data = None
        self.assertIn('Loading your calendar', str(ig_profile.part_calendar(ig, {})))


class ProfileLicence(unittest.TestCase):
    def test_the_licence_panel(self):
        from acr_daily import ig_profile
        for lic in (None, {'id': None, 'next': {'name': 'Rookie', 'medalled': 3, 'total': 15}},
                    {'id': 'club', 'name': 'Club', 'gold': True, 'next': {'name': 'National', 'medalled': 0, 'total': 15}},
                    {'id': 'world', 'name': 'World', 'gold': False, 'next': None}):
            node = ig_profile.licence(None, {'licence': lic})
            self.assertEqual(ingamekit.check(node), [])
            self.assertIn('profile.licences', str(node))
        self.assertIn('CLUB', str(ig_profile.licence(None, {'licence': {'id': 'club', 'name': 'Club', 'gold': True}})))
        ig = NS(mem=lambda k: ig.m.setdefault(k, {}), m={}, click=mock.Mock(), app=NS(shop_data=None))
        ig_profile.click(ig, 'licences', None)
        ig.click.assert_called_with('tab:career')
        self.assertEqual(ig.m['career']['sub'], 'licences')
