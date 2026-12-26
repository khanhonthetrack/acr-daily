"""COMMUNITY is not in the game any more (the user, 17 Dec 2026: "in the outside app only"): no tab, no page; a track
DRIVE needs goes in through the app's DOWNLOADS."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import communityui, ingameapp


class NoCommunity(unittest.TestCase):
    def test_no_tab_and_no_page(self):
        self.assertNotIn('community', dict(ingameapp.TABS))
        self.assertNotIn('community', ingameapp.PAGES)

    def app(self, line=None):
        it = {'id': 'acrdaily-london', 'name': 'London'}
        ig = NS(shown=True, prep={'x': 1}, tab='daily', downloads=mock.Mock())
        a = NS(ingame_app=ig, community_item=lambda i: it, community_ready=lambda *x, **k: False, community_name=lambda i: 'London',
               _community_start=mock.Mock())
        a._community_offer = lambda *x: communityui.CommunityUI._community_offer(a, *x)
        if line is not None:
            a.downloads = line
        return a, ig, it

    def drive(self, a, yes=True):
        with mock.patch.object(communityui.messagebox, 'askyesno', return_value=yes):
            return communityui.CommunityUI.community_missing(a, {'requires': 'acrdaily-london'}, 'TT1')

    def test_a_track_drive_needs_is_put_in_by_the_app(self):
        a, ig, it = self.app()
        self.assertTrue(self.drive(a))
        ig.downloads.assert_called_once_with('tracks')
        self.assertEqual(ig.tab, 'daily', 'the player stays on his page')
        a._community_start.assert_called_once_with(it)

    def test_it_is_in_the_apps_line_too(self):
        line = mock.Mock()
        a, _ig, it = self.app(line)
        self.drive(a)
        self.assertEqual(line.beside.call_args.args[0], ('item', 'acrdaily-london'))
        line.beside.call_args.args[1]()
        a._community_start.assert_called_once_with(it)

    def test_no_is_no(self):
        a, ig, _it = self.app()
        self.assertTrue(self.drive(a, yes=False))
        ig.downloads.assert_not_called()
        a._community_start.assert_not_called()


class ListAfterTheGame(unittest.TestCase):
    def test_the_stage_list_is_looked_at_again_once_the_game_closes(self):
        a = NS(root=None, _lists_update=mock.Mock())
        with mock.patch.object(communityui, '_c', return_value=NS(ui=lambda _root, fn, *x: fn(*x))):
            for on in (False, True, True, False, False):
                with mock.patch.object(communityui.community, 'game_running', return_value=on):
                    communityui.CommunityUI._lists_after_game(a)
        a._lists_update.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
