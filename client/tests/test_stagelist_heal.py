"""A set that needs the one stage list (stagelist.OPEN: Neyte's, Créquy, JAnVi's) installed while Sando's tools to make
the list never came (a player, 17 Dec 2026: Frencq - Widehem "Installed", not in the game, DRIVE "unexpected stage id"):
the tools fetched when they are missing, what keeps the list out said on the card and logged, DRIVE says so."""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import communityui, rallyweekend, settings, stagelist  # noqa: E402
from acr_daily.saveslot import SaveError  # noqa: E402

FRENCQ = {'id': 'neyte-frencq-widehem', 'kind': 'track', 'group': 'neyte', 'name': 'Frencq - Widehem',
          'stages': [{'stageId': 'FrencqWidehemNord', 'name': 'Frencq - Widehem'}]}
TOOLS_URL = 'https://archive.org/download/x/Stage-Exporter.zip'


class Now(object):
    """threading.Thread, run there and then."""

    def __init__(self, target=None, daemon=None):
        self.target = target

    def start(self):
        self.target()


class Heal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._dir = settings.DIR
        settings.DIR = self.tmp
        self.addCleanup(self._back)
        p = communityui.CommunityUI.__new__(communityui.CommunityUI)
        p.root = None
        p._community_game = '/games/ACR'
        p.community_data = {'tools': {'stage-exporter': {'base': {'download': TOOLS_URL}}}}
        p._community_man = {}
        p._lists_update = mock.Mock()
        self.p = p
        self.running = False
        for target, name, kw in (
                (communityui.community, 'game_running', {'side_effect': lambda: self.running}),
                (communityui.community, 'game_build', {'return_value': '26756580'}),
                (communityui.stagelist, 'open_present', {'return_value': True}),
                (communityui.stagelist, 'supported', {'return_value': True}),
                (communityui.threading, 'Thread', {'new': Now}),
                (communityui, '_c', {'return_value': mock.Mock(ui=lambda _root, fn: fn())})):
            patch = mock.patch.object(target, name, **kw)
            patch.start()
            self.addCleanup(patch.stop)

    def _back(self):
        settings.DIR = self._dir
        shutil.rmtree(self.tmp, ignore_errors=True)

    def log(self):
        try:
            with open(os.path.join(self.tmp, 'logs', 'stagelist.log'), encoding='utf-8') as f:
                return f.read()
        except OSError:
            return ''

    def test_the_tools_are_fetched_then_the_list_made(self):
        p = self.p
        with mock.patch.object(communityui.community, 'registry_tools') as got:
            self.assertTrue(p._lists_fetch_tools('/games/ACR'))
        got.assert_called_once_with('/games/ACR', {'tools': TOOLS_URL}, progress=mock.ANY)
        got.call_args.kwargs['progress'](21, 84)                       # (how far, for DOWNLOADS)
        self.assertEqual(p._lists_tools_frac, 0.25)
        p._lists_update.assert_called_once_with(force=True)            # (the list, now with the tools)
        self.assertFalse(p._lists_tools_busy)
        with mock.patch.object(communityui.community, 'registry_tools') as got:
            self.assertFalse(p._lists_fetch_tools('/games/ACR'))      # (once a run: the next look leaves it)
            got.assert_not_called()
            self.assertTrue(p._lists_fetch_tools('/games/ACR', force=True))   # (TRY AGAIN, DRIVE: again)
            got.assert_called_once()

    def test_a_failed_download_is_said_and_logged(self):
        p = self.p
        err = communityui.community.CommunityError('tools', 'HTTP Error 404: Not Found')
        with mock.patch.object(communityui.community, 'registry_tools', side_effect=err):
            self.assertTrue(p._lists_fetch_tools('/games/ACR'))
        self.assertIn('HTTP Error 404', p._lists_problem)
        self.assertIn('the tools for the stage list: HTTP Error 404', self.log())
        p._lists_update.assert_called_once_with()                       # (what is done without them, not forced)
        with mock.patch.object(communityui.rallyweekend, 'location_preset', return_value=None):
            self.assertIn('HTTP Error 404', p._list_missing(FRENCQ))     # (the card says it)

    def test_the_url_from_an_installed_set_when_the_catalogue_has_none(self):
        p = self.p
        p.community_data = None
        p._community_man = {'neyte-frencq-widehem': {'tools': 'https://x/tools.zip'}}
        with mock.patch.object(communityui.community, 'registry_tools') as got:
            self.assertTrue(p._lists_fetch_tools('/games/ACR'))
        self.assertEqual(got.call_args.args[1], {'tools': 'https://x/tools.zip'})
        p._lists_tools_tried, p._community_man = False, {}
        with mock.patch.object(communityui.community, 'registry_tools') as got:
            self.assertTrue(p._lists_fetch_tools('/games/ACR'))       # (none named anywhere: the app's own copy)
        self.assertEqual(got.call_args.args[1], {'tools': communityui.stageexport.BASE_DOWNLOAD})

    def test_nothing_when_not_needed_or_the_game_runs(self):
        p = self.p
        with mock.patch.object(communityui.community, 'registry_tools') as got:
            with mock.patch.object(communityui.stagelist, 'open_present', return_value=False):
                self.assertFalse(p._lists_fetch_tools('/games/ACR'))
            self.running = True
            self.assertFalse(p._lists_fetch_tools('/games/ACR'))
            got.assert_not_called()

    def test_two_sets_with_no_open_one_need_it_too(self):
        """London and SAPPORO TEINE RALLY SCHOOL alone (Uzu Rally Lab, 18 Dec 2026): no tools were fetched, no list was
        made, the two stage lists sat side by side and the school's rows were lost."""
        p = self.p
        with mock.patch.object(communityui.stagelist, 'open_present', return_value=False), \
                mock.patch.object(communityui.community, 'registry_tools') as got:
            with mock.patch.object(communityui.stageswitch, 'state', return_value={'acrdaily': 'on'}):
                self.assertFalse(p._lists_fetch_tools('/games/ACR'))
            got.assert_not_called()
            with mock.patch.object(communityui.stageswitch, 'state',
                                   return_value={'acrdaily': 'off', 'uzuschool': 'on'}):
                self.assertTrue(p._lists_fetch_tools('/games/ACR'))
            got.assert_called_once_with('/games/ACR', {'tools': TOOLS_URL}, progress=mock.ANY)

    def test_a_build_the_list_cant_be_made_for_is_said_once(self):
        p = self.p
        with mock.patch.object(communityui.stagelist, 'supported', return_value=False), \
                mock.patch.object(communityui.community, 'registry_tools') as got:
            self.assertFalse(p._lists_fetch_tools('/games/ACR'))
            self.assertFalse(p._lists_fetch_tools('/games/ACR'))
            got.assert_not_called()
        self.assertIn("can't add these stages", p._lists_problem)
        self.assertEqual(self.log().count('no stage list for it'), 1)

    def test_the_card_of_a_set_not_in_the_game(self):
        p = self.p
        self.assertEqual(p._list_missing(FRENCQ), '')                   # (no list made with it: not in the game)
        p._lists_tools_busy = True
        self.assertIn('Getting the tools', p._list_missing(FRENCQ))
        p._lists_tools_busy, p._lists_busy = False, True
        self.assertIn('Adding it to the game', p._list_missing(FRENCQ))
        p._lists_busy = False
        s = settings.load()
        s[stagelist.LOCATIONS] = {'FrencqWidehemNord': 'CoteOpale'}    # (the list made: in the game)
        settings.save(s)
        with mock.patch.object(communityui.stagelist, 'present', return_value=True):
            self.assertIsNone(p._list_missing(FRENCQ))
        self.assertIsNone(p._list_missing(dict(FRENCQ, group='sando')))  # (not a set of the list's)
        # a driver's mod whose card has another id than the game: the list was made with it, so nothing is left to do
        theirs = {'id': 'mod-6', 'kind': 'track', 'group': 'mod-6', 'mod': {'id': 6}, 'stages': [{'stageId': 'AcrbSumene'}]}
        self.assertEqual(p._list_missing(theirs), '')
        p._community_list = True
        self.assertIsNone(p._list_missing(theirs))
        p._community_list = False
        # the mods deleted by hand, our list with them: its places are in the settings still
        self.assertEqual(p._list_missing(FRENCQ), '')

    def test_tossa_is_not_in_the_game_without_the_list(self):
        """Its place is known by its stages' names alone: "Installed", and in no rally of the game (Discord, 27 Dec 2026)."""
        p = self.p
        tossa = {'id': 'palahi-tossa-full', 'group': 'albert', 'stages': [{'stageId': 'WrcgTossaFull'}, {'stageId': 'WrcgTossaNord'}]}
        self.assertEqual(p._list_missing(tossa), '')
        p._lists_problem = "Sando's tools aren't on this PC"
        self.assertEqual(p._list_missing(tossa), "Sando's tools aren't on this PC", 'why, on its card')
        with mock.patch.object(communityui.stagelist, 'present', return_value=True):
            self.assertIsNone(p._list_missing(tossa))


class Drive(unittest.TestCase):
    """DRIVE on a track installed but not in the game: said, the tools and list started, DRIVE stops there."""

    def setUp(self):
        p = communityui.CommunityUI.__new__(communityui.CommunityUI)
        p.community_ready = mock.Mock(return_value=True)
        p._items = mock.Mock(return_value=[FRENCQ])
        p._list_missing = mock.Mock(return_value='')
        p.lists_retry = mock.Mock()
        self.p = p

    def test_game_closed_the_list_starts(self):
        p = self.p
        with mock.patch.object(communityui.community, 'game_running', return_value=False), \
                mock.patch.object(communityui.messagebox, 'showinfo') as said:
            self.assertTrue(p.community_missing({'requires': FRENCQ['id'], 'stageId': 'FrencqWidehemNord'}, 'TT3'))
        p.lists_retry.assert_called_once_with()
        self.assertIn('TT3 is on Frencq - Widehem: it is installed, but not in the game yet', said.call_args.args[1])
        self.assertIn('adding it now', said.call_args.args[1])

    def test_game_open_it_is_asked_closed(self):
        p = self.p
        with mock.patch.object(communityui.community, 'game_running', return_value=True), \
                mock.patch.object(communityui.messagebox, 'showinfo') as said:
            self.assertTrue(p.community_missing({'requires': FRENCQ['id']}, 'TT3'))
        p.lists_retry.assert_not_called()
        self.assertIn('Close Assetto Corsa Rally', said.call_args.args[1])

    def test_a_problem_is_said(self):
        p = self.p
        p._list_missing.return_value = "Couldn't get the tools that add it to the game: 404"
        with mock.patch.object(communityui.community, 'game_running', return_value=False), \
                mock.patch.object(communityui.messagebox, 'showwarning') as said:
            self.assertTrue(p.community_missing({'requires': FRENCQ['id']}, 'TT3'))
        self.assertIn("Couldn't get the tools", said.call_args.args[1])

    def test_in_the_game_drive_goes_on(self):
        p = self.p
        p._list_missing.return_value = None
        self.assertFalse(p.community_missing({'requires': FRENCQ['id']}, 'TT3'))
        self.assertFalse(p.community_missing({'stageId': 'WelesS4HafrenSouthFullForward'}, 'TT1'))


class Card(unittest.TestCase):
    """DOWNLOADS: the card of a set installed but not in the game says so, and TRY AGAIN fetches the tools again."""

    def setUp(self):
        from acr_daily import downloads
        a = mock.Mock(_community_busy={}, _community_cancel={}, _community_pending={}, _community_man={},
                      _lists_busy=False, _lists_tools_busy=False, _lists_tools_frac=None, _community_game=None)
        a._items.side_effect = lambda cat: [FRENCQ] if cat == 'tracks' else []
        a._community_status.return_value = 'installed'
        self.a, self.d = a, downloads.Downloads(a)
        self.key = ('item', FRENCQ['id'])
        p = mock.patch('acr_daily.communityui.action', return_value=None)     # (the installed card's button: REMOVE)
        p.start()
        self.addCleanup(p.stop)

    def test_not_in_the_game(self):
        a, d = self.a, self.d
        a._list_missing.return_value = ''
        st = d.status(self.key)
        self.assertEqual((st['state'], st['button'], st['remove']), ('failed', 'TRY AGAIN', True))
        self.assertIn('Installed, but not in the game yet.', st['words'])
        self.assertIn('Close Assetto Corsa Rally', st['words'])
        a._list_missing.return_value = "Couldn't get the tools that add it to the game: 404"
        self.assertIn('404', d.status(self.key)['words'])
        with mock.patch('acr_daily.community.game_running', return_value=False):
            d.press(self.key)
        a.lists_retry.assert_called_once_with()
        self.assertEqual(d.queue, [])                                   # (not a new install)
        with mock.patch('acr_daily.community.game_running', return_value=True), \
                mock.patch('tkinter.messagebox.showinfo') as said:
            d.press(self.key)
        self.assertIn('Close Assetto Corsa Rally', said.call_args.args[1])
        self.assertEqual(a.lists_retry.call_count, 1)

    def test_being_added_and_in_the_game(self):
        a, d = self.a, self.d
        a._lists_tools_busy = True
        a._list_missing.return_value = 'Getting the tools that add it to the game…'
        st = d.status(self.key)
        self.assertEqual(st['state'], 'busy')
        self.assertIn('Getting the tools', st['words'])
        a._lists_tools_frac = 0.374                                     # (84 MB: how far it is)
        st = d.status(self.key)
        self.assertTrue(st['words'].endswith('game… 37%'), st['words'])
        self.assertEqual(st['frac'], 0.374)
        a._lists_tools_busy = False
        a._list_missing.return_value = None
        with mock.patch('acr_daily.communityui.action', return_value=None):
            st = d.status(self.key)
        self.assertEqual((st['state'], st['remove']), ('ready', True))


class Itinerary(unittest.TestCase):
    def test_a_stage_the_app_cant_place_is_not_in_the_game(self):
        with mock.patch.object(rallyweekend, 'location_preset', return_value=None):
            with self.assertRaises(rallyweekend.NotInGame) as cm:
                rallyweekend.check_itinerary([{'stage': 'FrencqWidehemNord', 'weather': 'WT_CLEAR', 'start': 43200,
                                               'day': 0, 'service': True}])
        self.assertIsInstance(cm.exception, SaveError)                 # (every DRIVE's SaveError handling still takes it)
        self.assertEqual(cm.exception.stage, 'FrencqWidehemNord')
        self.assertIn("isn't in the game on this PC yet (FrencqWidehemNord)", str(cm.exception))


class OpenPresent(unittest.TestCase):
    def test_an_open_set_in_the_game(self):
        groups = {'/p/CoteOpaleMenu_20_P': 'neyte', '/p/SandoRegistry_2_P': 'sando'}
        with mock.patch.object(stagelist, 'group_of', side_effect=lambda s: groups[s]):
            self.assertTrue(stagelist.open_present('/g', [('/p/SandoRegistry_2_P', []), ('/p/CoteOpaleMenu_20_P', [])]))
            self.assertFalse(stagelist.open_present('/g', [('/p/SandoRegistry_2_P', [])]))


if __name__ == '__main__':
    unittest.main()
