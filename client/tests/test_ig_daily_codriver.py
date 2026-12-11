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
