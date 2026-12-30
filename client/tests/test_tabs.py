"""The app's header (tabsui.py): HOME and its tiles (homeui.py), DAILIES, TIME TRIAL, COMPETITIONS (LEAGUES, 1V1 and CUPS,
its own tabs), each underlined in its colour when on screen, the icons, the inbox's letter (filled while something is
unread); the driver strip (rating, world rank, credits); the 1V1 tab's challenges (accept, decline, cancel) and the CUPS
tab's cups (join, leave). On a Tk window that is never shown."""
import os
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import api as api_mod, inboxui, liverally, tabsui  # noqa: E402
from acr_daily.api import ApiError  # noqa: E402
from acr_daily.app import App  # noqa: E402
from test_app import tk_root  # noqa: E402
from test_inbox import ANN, BOB, ME, NOW, SITE, click, find, texts  # noqa: E402

MC3 = [{'name': 'Turini Montée'}, {'name': 'Mézien - St. Geniez'}, {'name': 'Turini Descente'}]


def challenges():
    """/api/h2h: Ann challenges me (50 each), I challenged Bob (a friendly), I beat Ann before."""
    return {'incoming': [{'id': 4, 'status': 'sent', 'stake': 50, 'mine': 'opponent', 'name': 'Friday duel', 'rally': 'Monte Carlo',
                          'challenger': {'steamId': ANN, 'name': 'Ann'}, 'opponent': {'steamId': ME, 'name': 'Me'},
                          'stages': MC3, 'answerBy': NOW + 3600000 * 5}],
            'outgoing': [{'id': 5, 'status': 'sent', 'stake': 0, 'mine': 'challenger', 'name': 'Me vs Bob', 'rally': 'Wales',
                          'challenger': {'steamId': ME, 'name': 'Me'}, 'opponent': {'steamId': BOB, 'name': 'Bob'},
                          'stages': MC3[:1], 'answerBy': NOW + 3600000}],
            'active': [],
            'past': [{'id': 3, 'status': 'settled', 'stake': 20, 'name': 'Old duel', 'winner': ME, 'note': 'by 1.250 s',
                      'challenger': {'steamId': ME, 'name': 'Me'}, 'opponent': {'steamId': ANN, 'name': 'Ann'}, 'stages': MC3}],
            'credits': True, 'maxStake': 1000}


def the_cups():
    """/api/cups: the official one (not in it), the Autumn Cup (in it)."""
    return {'open': [{'id': 'ur2m8an4', 'name': 'Inaugural Cup (beta)', 'official': True, 'fee': 0, 'prize': 1000, 'size': 128,
                      'entrants': 5, 'starts': NOW + 13 * 86400000, 'status': 'open', 'rally': 'Monte Carlo'},
                     {'id': 'abcd1234', 'name': 'Autumn Cup', 'official': False, 'fee': 25, 'prize': 0, 'size': 8, 'entrants': 3,
                      'starts': NOW + 86400000, 'status': 'open', 'rally': 'Wales'}],
            'running': [], 'finished': [], 'mine': ['abcd1234'], 'credits': True}


class Words(unittest.TestCase):
    def test_the_rating(self):
        self.assertEqual(tabsui.rating_cells({'ratingOn': True, 'rating': {'rating': 1512, 'rank': 3, 'of': 40}}), ('1512', '#3 OF 40'))
        self.assertEqual(tabsui.rating_cells({'ratingOn': True, 'rating': None}), ('–', 'NOT RATED YET'))
        self.assertIsNone(tabsui.rating_cells({'ratingOn': False, 'rating': None}))     # (no rating on the server)
        self.assertIsNone(tabsui.rating_cells(None))

    def test_initials_until_the_picture_is_in(self):
        self.assertEqual(tabsui.initials('MaybeIWill'), 'MA')
        self.assertEqual(tabsui.initials('Kalle Rovanperä'), 'KR')
        self.assertEqual(tabsui.initials('  '), '?')

    def test_a_challenge_and_a_result(self):
        c = challenges()
        self.assertEqual(tabsui.challenge_text(c['incoming'][0], 'opponent'), 'Ann · Monte Carlo · 3 stages · 50 each')
        self.assertEqual(tabsui.challenge_text(c['outgoing'][0], 'challenger'), 'Bob · Wales · 1 stage · friendly')
        self.assertEqual(tabsui.result_text(c['past'][0], ME), 'WON vs Ann (by 1.250 s)')
        self.assertEqual(tabsui.result_text(dict(c['past'][0], winner=ANN, note=None), ME), 'LOST vs Ann')
        self.assertEqual(tabsui.result_text(dict(c['past'][0], winner=None, note='nobody finished'), ME),
                         'NO CONTEST vs Ann (nobody finished)')
        # the other driver's team tag first (server src/drivers.js withTeams)
        inc = c['incoming'][0]
        inc = dict(inc, challenger=dict(inc['challenger'], team={'tag': 'GFX', 'color': '#7BE07B'}))
        self.assertEqual(tabsui.challenge_text(inc, 'opponent'), '[GFX] Ann · Monte Carlo · 3 stages · 50 each')

    def test_the_requests(self):
        a = api_mod.Api({'token': 'x' * 64})
        with mock.patch.object(a, '_req', return_value={}) as req:
            a.h2h()
            self.assertEqual(req.call_args, mock.call('GET', '/api/h2h', auth=True))
            a.h2h_answer(4, 'accept')
            self.assertEqual(req.call_args, mock.call('POST', '/api/h2h/4/accept', {}, auth=True))
            a.cups()
            self.assertEqual(req.call_args, mock.call('GET', '/api/cups', auth=True))
            a.cup_entry('abcd1234', 'leave')
            self.assertEqual(req.call_args, mock.call('POST', '/api/cups/abcd1234/leave', {}, auth=True))
            a.driver(ME)
            self.assertEqual(req.call_args, mock.call('GET', '/api/drivers/' + ME, auth=True))
            a.h2h_rematch(3)
            self.assertEqual(req.call_args, mock.call('POST', '/api/h2h/3/rematch', {}, auth=True))
            a.h2h_rematch(3, stake=0)
            self.assertEqual(req.call_args, mock.call('POST', '/api/h2h/3/rematch', {'stake': 0}, auth=True))
            a.h2h_challenge(ANN, 50, {'rally': 'Wales'})
            self.assertEqual(req.call_args, mock.call('POST', '/api/h2h', {'opponent': ANN, 'stake': 50, 'event': {'rally': 'Wales'}}, auth=True))
            a.players('an n')
            self.assertEqual(req.call_args, mock.call('GET', '/api/players?q=an%20n'))
            a.catalog()
            self.assertEqual(req.call_args, mock.call('GET', '/api/catalog'))
        with self.assertRaises(ValueError):
            a.h2h_answer(4, 'delete')                         # (only what the server takes)
        with self.assertRaises(ValueError):
            a.cup_entry('abcd1234', 'cancel')


class Harness(unittest.TestCase):
    """A bare App with its tabs, the driver strip and the views they switch; requests answered at once, what goes to
    the Tk thread done at once, every question answered yes."""

    def setUp(self):
        self.root = tk_root()
        self.addCleanup(self.root.destroy)
        sync = lambda target, daemon: mock.Mock(start=target)
        for p in (mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)),
                  mock.patch('acr_daily.tabsui.threading.Thread', side_effect=sync),
                  mock.patch('acr_daily.avatars._tk', {}),                        # (pictures of this window only)
                  mock.patch('acr_daily.inboxui.threading.Thread', side_effect=sync)):
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch('acr_daily.tabsui.messagebox.askyesno', return_value=True)
        self.ask = p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.tabsui.messagebox.showwarning')
        self.warn = p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.inboxui.webbrowser.open')
        self.web = p.start()
        self.addCleanup(p.stop)
        a = App.__new__(App)
        a.root, a.api, a.sub_l = self.root, mock.Mock(), mock.Mock()
        a.api.base, a.api.configured = SITE, True
        a.api.h2h.return_value = challenges()
        a.api.cups.return_value = the_cups()
        a.api.driver.return_value = {'name': 'MaybeIWill', 'team': {'id': 'team0001', 'tag': 'GFX', 'color': '#7BE07B'}, 'ratingOn': True,
                                     'rating': {'rating': 1512, 'rank': 3, 'of': 40, 'races': 9, 'peak': 1530}}
        a.s = {'token': 't' * 64, 'steamId': ME, 'name': 'Me'}
        a._league_init()
        a.refresh_leagues, a.refresh_league_board, a.refresh_credits = mock.Mock(), mock.Mock(), mock.Mock()
        a._show_board_title, a._fill_tree = mock.Mock(), mock.Mock()
        a._build_tabs(self.root)
        a._build_driver_strip(self.root)
        a._head_rule = tk.Frame(self.root)
        a._head_rule.pack(fill='x')
        a.daily_box, a.league_box, a.league_strip = tk.Frame(self.root), tk.Frame(self.root), tk.Frame(self.root)
        a.league_rows = tk.Frame(a.league_box)
        a.league_rows.pack(fill='x')
        a._build_browser(a.league_box)                       # (the RALLIES list and the CUPS one: browserui, cupbrowser)
        a._build_cup_browser(a.league_box)
        a.daily_box.pack(fill='x')
        a._view_end = tk.Frame(self.root)
        a._view_end.pack(fill='x')
        a._build_inbox_box()
        a.refresh_inbox = mock.Mock()
        self.a = a

    def underlined(self):
        """The tabs underlined (with their colours), the inbox's letter among them."""
        c = tabsui._c()
        out = {k: u.cget('bg') for k, (_l, u) in self.a._tab_parts.items() if u.cget('bg') != c.BG}
        if self.a.inbox_u.cget('bg') != c.BG:
            out['inbox'] = self.a.inbox_u.cget('bg')
        return out


class Tabs(Harness):
    def test_each_tab_underlined_in_its_colour_and_its_view_on_screen(self):
        a = self.a
        self.assertEqual(self.underlined(), {'events': tabsui._c().WHITE})
        a.show_tab('h2h')                                    # COMPETITIONS, in the colour of the kind shown
        self.assertEqual((a.league_view, a.league_kind, self.underlined()), (True, 'h2h', {'comp': '#FF9F43'}))
        a.api.h2h.assert_called_once()                      # (its challenges)
        a.show_tab('cup')
        self.assertEqual((a.league_kind, self.underlined()), ('cup', {'comp': '#FFD60A'}))
        a.api.cups.assert_called_once()
        a.show_tab('league')
        self.assertEqual((a.league_kind, self.underlined()), ('league', {'comp': '#5BA8FF'}))
        a.toggle_inbox_view()                                # the letter: a tab too
        self.assertEqual(self.underlined(), {'inbox': inboxui.INBOX_COLOUR})
        a.show_tab('daily')
        self.assertEqual((a.league_view, a.inbox_view, self.underlined()), (False, False, {'events': tabsui._c().WHITE}))
        self.assertEqual(a.daily_box.winfo_manager(), 'pack')

    def test_the_letter_is_filled_while_something_is_unread(self):
        a = self.a
        body = lambda: a.inbox_b.itemcget(a.inbox_b.find_all()[0], 'fill')
        self.assertEqual((body(), a.inbox_n.winfo_manager()), (tabsui._c().BG, ''))
        a.inbox_unread = 3
        a._inbox_badge()
        self.assertEqual((body(), a.inbox_n.cget('text'), a.inbox_n.winfo_manager()), (inboxui.INBOX_COLOUR, '3', 'pack'))
        a.inbox_unread = 0
        a._inbox_badge()
        self.assertEqual((body(), a.inbox_n.winfo_manager()), (tabsui._c().BG, ''))


class Nav(Harness):
    """The header as RaceRoom's (tabsui.py): HOME and its tiles (homeui.py), COMPETITIONS and its own tabs, the icons."""

    def setUp(self):
        super().setUp()
        a = self.a
        a.dailies, a.active = {}, 1
        a._build_home_box()
        a._build_comp_tabs(a.league_box)
        a._side, a._main = tk.Frame(self.root), tk.Frame(self.root)    # (the driver's panel: put away on HOME)
        a._side.pack(side='left')
        a._main.pack(side='left')

    def test_home_puts_a_tile_for_each_part_in_the_views_place(self):
        a = self.a
        click(a._tab_parts['home'][0])
        self.assertTrue(a.home_view)
        self.assertEqual(self.underlined(), {'home': tabsui._c().WHITE})
        self.assertEqual(['pack' if w.winfo_manager() else '' for w in (a.home_box, a.daily_box, a._side)],
                         ['pack', '', ''])
        live = ['MULTIPLAYER'] if liverally.ON else []                   # (the in-game HOME's tiles: the user, 18 Dec 2026)
        self.assertEqual([t.spec['title'] for t in a._home_tiles.values()], ['EVENTS'] + live + ['CAREER', 'ONLINE RALLIES', 'WATCH',
                                                                                                 'SCHOOL'])
        self.assertEqual([t.spec['photo'] for t in a._home_tiles.values()], ['dailies'] + ['greece'] * len(live) + [
            'test-1', 'leagues', 'monte-carlo', 'practice-l'])   # (MULTIPLAYER: its rally's once known)
        a.league_kind = 'h2h'
        click(a._home_tiles['comp'].cv)                      # a tile: that part, the driver's panel back
        self.assertEqual((a.home_view, a.league_view, a.league_kind, self.underlined()), (False, True, 'h2h', {'comp': '#FF9F43'}))
        self.assertEqual(['pack' if w.winfo_manager() else '' for w in (a.home_box, a.league_box, a._side)],
                         ['', 'pack', 'pack'])
        a.nav('home')
        a.nav('comp')                                        # COMPETITIONS: the kind shown last
        self.assertEqual((a.home_view, a.league_kind), (False, 'h2h'))
        a.nav('home')
        click(a._home_tiles['events'].cv)
        self.assertEqual((a.home_view, a.league_view, self.underlined()), (False, False, {'events': tabsui._c().WHITE}))
        self.assertEqual(a.daily_box.winfo_manager(), 'pack')

    def test_as_the_in_game_menu(self):
        """The user, 18 Dec 2026: the window "as consistent to the ingame menu as possible": its tabs, no COMMUNITY;
        what only the game has opens there."""
        a = self.a
        live = ['MULTIPLAYER'] if liverally.ON else []
        self.assertEqual([t for _k, t in tabsui.NAV if t], ['EVENTS'] + live + ['CAREER', 'ONLINE RALLIES', 'SCHOOL', 'WATCH'])
        self.assertNotIn('community', dict(tabsui.NAV))
        opened = []
        fake = mock.Mock()
        fake.game_up.return_value = False
        fake.mem.side_effect = lambda k: opened.append(k) or {}
        a.ingame_app = fake
        a.nav('practice')
        self.assertEqual((a.ig_view, self.underlined()), ('practice', {'practice': tabsui.NAV_COLOUR['practice']}))
        self.assertIn('OPEN IN THE GAME', texts(a.ig_box))
        a._open_in_game('practice')
        self.assertIn('Start the game first', a._ig_said.cget('text'))
        fake.game_up.return_value = True
        a._open_in_game('practice')
        fake.click.assert_called_with('tab:practice')
        self.assertTrue(fake.ask_open)
        a.nav('career')                                      # (22 Dec 2026: "Add a career tab on top of the menu as well!")
        self.assertEqual((a.ig_view, self.underlined()), ('career', {'career': tabsui.NAV_COLOUR['career']}))
        a._open_in_game('career')
        fake.click.assert_called_with('tab:career')
        a.open_in_game('codriver')                           # (MULTIPLAYER's: its tab lit, its sub-tabs)
        self.assertEqual((a.ig_view, a._tab_on), ('codriver', 'live'))
        for w in ('RANKED', 'CUSTOM', 'CODRIVER', 'PARTY'):
            self.assertIn(w, texts(a.ig_box))
        a.nav('home')
        self.assertEqual((a.ig_view, a.ig_box), (None, None))

    def test_events_has_its_sub_tabs(self):
        a = self.a
        a._sub_row(a.daily_box, tabsui.EVENT_SUBS, a._events_sub)
        a.nav('events')
        (l_daily, _u), (l_tt, _u2) = (a._sub_rows[-1][1][k] for k in ('daily', 'tt'))
        self.assertEqual((l_daily.cget('fg'), l_tt.cget('fg')), (tabsui._c().WHITE, tabsui._c().FG2))

    def test_each_tile_says_what_is_on_now(self):
        a = self.a
        badge = lambda k: (a._home_spec(k).get('badge') or ('',))[0]   # noqa: E731
        self.assertEqual([badge(k) for k in ('daily', 'tt', 'league', 'h2h', 'cup')], ['', '', '', '', ''])
        a.dailies = {1: {'ch': {'endsAt': (NOW / 1000 + 2 * 3600 + 30) * 1000}}}
        a.h2h_data = challenges()
        a.cups_data = the_cups()
        a.league_events = [{'id': 1, 'kind': 'league', 'status': 'open'}, {'id': 2, 'kind': 'cup', 'status': 'open'}]
        with mock.patch('acr_daily.homeui.time.time', return_value=NOW / 1000):
            self.assertEqual(badge('daily'), 'CLOSES IN 2h 00m')
        self.assertEqual([badge(k) for k in ('league', 'h2h', 'cup')],
                         ['1 OPEN', '%d TO ANSWER' % len(challenges()['incoming']), 'YOUR MATCH'])

    def test_competitions_have_their_own_tabs(self):
        a = self.a
        c = tabsui._c()
        a.show_tab('cup')
        # as COMMUNITY's (communityui.py): the one shown white, underlined in its colour, the one COMPETITIONS is
        self.assertEqual({k: l.cget('fg') for k, (l, _u) in a._comp_parts.items()}, {'league': c.FG2, 'h2h': c.FG2, 'cup': c.WHITE})
        self.assertEqual({k: u.cget('bg') for k, (_l, u) in a._comp_parts.items()}, {'league': c.BG, 'h2h': c.BG, 'cup': '#FFD60A'})
        self.assertEqual(a._tab_parts['comp'][1].cget('bg'), '#FFD60A')
        click(a._comp_parts['league'][0])
        self.assertEqual((a.league_kind, a._comp_parts['league'][1].cget('bg')), ('league', '#5BA8FF'))
        click(a._comp_parts['h2h'][0])
        self.assertEqual((a._comp_parts['h2h'][1].cget('bg'), a._tab_parts['comp'][1].cget('bg')), ('#FF9F43', '#FF9F43'))

    def test_profile_is_their_acr_daily_picture_and_name(self):
        a = self.a
        canvas_texts = lambda cv: [cv.itemcget(i, 'text') for i in cv.find_all() if cv.type(i) == 'text']   # noqa: E731
        with mock.patch('acr_daily.tabsui.avatars.get', return_value=None):    # (still downloading)
            a._set_driver({'name': 'MaybeIWill', 'avatar': 'https://acrdaily.com/avatar/1?v=2', 'ratingOn': False,
                           'look': {'color': '#5BA8FF', 'frame': {'color': '#CD7F32', 'width': 3}}})
        self.assertEqual(a.prof_l.cget('text'), 'MaybeIWill')      # (their name, not PROFILE)
        self.assertEqual(a.driver_name.cget('fg'), '#5BA8FF')       # (in their colour from the shop)
        for cv in (a.prof_pic, a.driver_avatar):                    # downloading: a figure, never initials
            self.assertEqual(canvas_texts(cv), [])
        pic = tk.PhotoImage(master=self.root, width=8, height=8)
        with mock.patch('acr_daily.tabsui.avatars.get', return_value=pic) as get:
            a._render_avatar()                                      # (looked for again: here now)
        self.assertEqual(get.call_args_list[0].args[0], 'https://acrdaily.com/avatar/1?v=2')
        for cv in (a.prof_pic, a.driver_avatar):                    # the picture in both, the header's too
            self.assertIn(str(pic), [cv.itemcget(i, 'image') for i in cv.find_all() if cv.type(i) == 'image'])
        rings = [a.driver_avatar.itemcget(i, 'outline') for i in a.driver_avatar.find_all() if a.driver_avatar.type(i) == 'oval']
        self.assertIn('#CD7F32', rings)                             # (their frame)
        a.s['token'] = ''
        a._profile_badge()
        self.assertEqual(a.prof_l.cget('text'), 'SIGN IN')

    def test_the_icons_on_the_right(self):
        a = self.a
        a.quit, a.open_guide, a.open_discord = mock.Mock(), mock.Mock(), mock.Mock()
        # four: the inbox and the settings (their own), help and quit; the shop is PROFILE's, the language SETTINGS'
        self.assertEqual(sorted(a._icons), ['help', 'quit'])
        click(a._icons['quit'])
        a.quit.assert_called_once_with()
        with mock.patch.object(tk.Menu, 'tk_popup', autospec=True) as popup:     # help: a drop-down under it
            click(a._icons['help'])
        m = popup.call_args.args[0]
        self.assertEqual([m.entrycget(i, 'label') for i in range(m.index('end') + 1)], ['How to play', 'ACR Daily on Discord'])
        m.invoke(0)
        m.invoke(1)
        a.open_guide.assert_called_once_with()
        a.open_discord.assert_called_once_with()


class Ends(unittest.TestCase):
    """The header's top right (app.py _show_ends): when the dailies close, where the clock was."""

    def test_the_words_around_the_time_as_the_language_puts_them(self):
        from acr_daily.app import ends_words
        self.assertEqual(ends_words('STAGES CLOSE IN %s'), ('STAGES CLOSE IN', ''))
        self.assertEqual(ends_words('A SZAKASZOK %s MÚLVA ZÁRULNAK'), ('A SZAKASZOK', 'MÚLVA ZÁRULNAK'))

    def test_the_time_left_then_nothing(self):
        root = tk_root()
        self.addCleanup(root.destroy)
        a = App.__new__(App)
        a.ends_l, a._ends_words = [tk.Label(root) for _i in range(3)], ('A SZAKASZOK', 'MÚLVA ZÁRULNAK')
        shown = lambda: [l.cget('text') for l in a.ends_l]    # noqa: E731
        with mock.patch('acr_daily.app.time.time', return_value=1000.0):
            a._show_ends({'endsAt': (1000 + 2 * 3600 + 5 * 60 + 30) * 1000})
            self.assertEqual(shown(), ['A SZAKASZOK', '2h 05m', 'MÚLVA ZÁRULNAK'])   # (not 2:05: the user, 2 Dec 2026)
            for ch in ({'endsAt': 999000}, {}, None):            # closed, or not in yet
                a._show_ends(ch)
                self.assertEqual(shown(), ['', '', ''])


class FirstStart(Harness):
    """The first start's steps (app.py _show_intro) under HOME, where the app opens: back in their place as HOME
    goes (they took the timing sheet's place, so it is not there to put them before: the view was left empty)."""

    def test_the_steps_come_back_as_home_goes(self):
        a = self.a
        a._main = self.root                                  # (the view: the window itself here, no driver's panel)
        a.dailies, a.active = {}, 1
        a._build_home_box()
        a._show_intro()
        shown = lambda *ws: ['pack' if w.winfo_manager() else '' for w in ws]   # noqa: E731
        a.open_home()
        self.assertEqual(shown(a.home_box, a._intro_box, a.daily_box), ['pack', '', ''])
        click(a._home_tiles['events'].cv)
        self.assertEqual((a.home_view, shown(a.home_box, a._intro_box, a.daily_box)),
                         (False, ['', 'pack', 'pack']))
        order = self.root.pack_slaves()                      # under the cards, in the timing sheet's place
        self.assertEqual(order.index(a._intro_box), order.index(a._view_end) + 1)
        for go in (lambda: a.nav('home'), lambda: click(a._home_tiles['comp'].cv), lambda: a.nav('home'),
                   lambda: a.nav('comp'), lambda: a.toggle_inbox_view(True), lambda: a.show_tab('daily')):
            go()
        self.assertEqual(shown(a.home_box, a._intro_box, a.daily_box), ['', 'pack', 'pack'])
        a.nav('comp')                                        # the dailies' steps: not under COMPETITIONS' events
        self.assertEqual(shown(a._intro_box, a.league_box), ['', 'pack'])
        a.nav('events')
        self.assertEqual(shown(a._intro_box), ['pack'])
        self.assertEqual(self.root.pack_slaves().index(a._intro_box), self.root.pack_slaves().index(a._view_end) + 1)
        with mock.patch('acr_daily.app.settings.save'):
            click(find(a._intro_box, 'GOT IT'))              # dismissed: the timing sheet in their place
        self.assertEqual(shown(a.daily_box), ['pack'])
        a.nav('home')
        a.nav('events')
        self.assertEqual(shown(a.home_box, a.daily_box), ['', 'pack'])


class DriverStrip(Harness):
    def tag_pieces(self):
        """The tag in the strip: (text, colour, 'bold' / 'italic' / '') of each piece."""
        out = []
        for l in self.a.driver_tag.winfo_children():
            f = l.cget('font')
            f = f.split() if isinstance(f, str) else list(f)
            out.append((l.cget('text'), l.cget('fg'), ' '.join(x for x in f[2:] if x in ('bold', 'italic'))))
        return out

    def test_name_team_rating_rank_and_credits(self):
        a = self.a
        a.credits = {'enabled': True, 'signedIn': True, 'balance': 150}
        a.refresh_driver()
        a.api.driver.assert_called_once_with(ME)
        self.assertEqual((a.driver_name.cget('text'), a.driver_rating.cget('text'), a.driver_rank.cget('text'),
                          a.driver_credits.cget('text')), ('MaybeIWill', '1512', '#3 OF 40', '150 '))
        # the team's tag in its colour, and a click away from the team's page
        self.assertEqual((self.tag_pieces(), a.driver_tag.winfo_manager()), ([('GFX', '#7BE07B', '')], 'pack'))
        self.assertEqual(a.driver_team.cget('text'), 'My team ›')
        click(a.driver_team)
        self.web.assert_called_with('https://acrdaily.com/t/team0001')
        click(a.driver_tag)
        self.web.assert_called_with('https://acrdaily.com/t/team0001')
        # styled like Trackmania: a colour per letter, bold, capitals; the team's colour where it sets none
        a._set_driver(dict(a.driver, team=dict(a.driver['team'], tag='GFx', tagFmt='$f00G$oF$g$tx')))
        self.assertEqual(self.tag_pieces(), [('G', '#FF1C1C', ''), ('F', '#FF1C1C', 'bold'), ('X', '#7BE07B', 'bold')])
        self.web.reset_mock()
        click(a.driver_tag.winfo_children()[1])
        self.web.assert_called_with('https://acrdaily.com/t/team0001')
        a._set_driver(dict(a.driver, rating=None, team=None))
        self.assertEqual((a.driver_name.cget('text'), a.driver_rating.cget('text'), a.driver_rank.cget('text')),
                         ('MaybeIWill', '–', 'NOT RATED YET'))
        self.assertEqual((a.driver_tag.winfo_manager(), a.driver_team.cget('text')), ('', 'Teams ›'))   # no team: every team
        click(a.driver_team)
        self.web.assert_called_with('https://acrdaily.com/teams')
        a._account_ui, a._wager_marks = mock.Mock(), mock.Mock()   # (the account line at the bottom, the dailies' cards)
        a._set_credits({'enabled': True, 'signedIn': True, 'balance': 0, 'earning': False})
        self.assertEqual(a.driver_credits.cget('text'), 'finish a run to earn credits')
        a.open_profile = mock.Mock()                         # their driver page and the shop: in the app (profileui.py)
        click(a.driver_page)
        click(a.driver_shop)
        click(a.driver_credits)
        self.assertEqual(a.open_profile.call_args_list, [mock.call(), mock.call('shop'), mock.call('shop')])
        # no rating on the server: its figures left out, the credits still there
        a._set_driver(dict(a.driver, ratingOn=False))
        cells = a._driver_cells
        self.assertEqual([k for k in ('rating', 'rank', 'credits') if cells[k][0].winfo_manager()], ['credits'])

    def test_gone_when_signed_out(self):
        a = self.a
        self.assertEqual(a.driver_box.winfo_manager(), 'pack')
        a.s.pop('token')
        a._set_driver(None)
        self.assertEqual((a.driver, a.driver_box.winfo_manager()), (None, ''))
        a.s['token'] = 't' * 64                              # signed in again: back, over the rule
        a._set_driver({'name': 'Me', 'ratingOn': True, 'rating': None})
        self.assertEqual(a.driver_box.winfo_manager(), 'pack')


class Settings(Harness):
    """SETTINGS (settingsui.py): every setting on a page of its own, in the view's place while open."""

    def setUp(self):
        super().setUp()
        a = self.a
        a.s.update(overlay={'visible': True, 'onlyOnDaily': True, 'scale': 1.0}, autoDrive=False)
        a.steam_b, a.acct_l, a.overlay = mock.Mock(), mock.Mock(), mock.Mock()
        a._build_settings_box()

    def shown(self, *ws):
        return ['pack' if w.winfo_manager() else '' for w in ws]

    def test_the_tab_puts_every_setting_in_the_views_place(self):
        a = self.a
        click(a.settings_l)
        self.assertTrue(a.settings_view)
        self.assertEqual((a.settings_u.cget('bg'), self.underlined()), (tabsui._c().WHITE, {}))   # (no other tab)
        self.assertEqual(self.shown(a.daily_box, a.settings_box), ['', 'pack'])
        said = texts(a.settings_box)
        for x in ('AUTO', 'Auto-drive', 'Show the timer', 'Size', '100 %',
                  'Only on a stage', 'Me', 'SIGN OUT', 'Restore the save', 'RESTORE'):
            self.assertIn(x, said)
        # (0.1.6: no windows over the game; 0.2: no sound setting, the user 22 Nov 2026)
        for x in ('Move the overlays', 'UNLOCK TO MOVE', 'Hide while driving', 'Delta trend', 'Sound and notification'):
            self.assertNotIn(x, said)
        click(a.settings_l)                                  # closed: the view back as it was
        self.assertFalse(a.settings_view)
        self.assertEqual(self.shown(a.daily_box, a.settings_box), ['pack', ''])
        self.assertEqual(self.underlined(), {'events': tabsui._c().WHITE})

    def test_a_tab_or_the_inbox_closes_it(self):
        a = self.a
        a.toggle_settings_view(True)
        a.show_tab('cup')                                    # a tab: its view, the timing sheet back
        self.assertEqual((a.settings_view, a.league_view, self.underlined()), (False, True, {'comp': '#FFD60A'}))
        self.assertEqual(self.shown(a.league_box, a.settings_box), ['pack', ''])
        a.toggle_settings_view(True)
        self.assertEqual(self.shown(a.league_box), [''])
        a.toggle_inbox_view()                                # the inbox: in its place
        self.assertEqual((a.settings_view, a.inbox_view), (False, True))
        self.assertEqual(self.shown(a.inbox_box, a.settings_box), ['pack', ''])
        a.toggle_settings_view(True)                         # and the other way round
        self.assertEqual((a.settings_view, a.inbox_view), (True, False))
        self.assertEqual(self.shown(a.inbox_box, a.settings_box), ['', 'pack'])
        a.toggle_settings_view(False)                        # the view under it: CUPS
        self.assertEqual(self.shown(a.league_box, a.daily_box, a.settings_box), ['pack', '', ''])

    def test_the_window_size_picked_in_settings(self):
        """Settings › Window size: the sizes that fit this screen, then Resizable; one picked is put on at once."""
        from tkinter import ttk
        a = self.a
        a.set_window_size = mock.Mock()
        with mock.patch.object(a, 'window_room', return_value=(1.0, (1920, 1000))), \
                mock.patch('acr_daily.app.work_areas', return_value=[(0, 0, 1920, 1040)]):
            row = a._window_size_picker(a.root, '#000')
        box = next(w for w in row.winfo_children() if isinstance(w, ttk.Combobox))
        self.assertEqual(list(box.cget('values')), ['1280 × 720', '1440 × 810', '1600 × 900', 'Resizable'])
        self.assertEqual(box.get(), '1280 × 720')                     # (nothing picked yet: the first)
        box.set('1600 × 900')
        box.event_generate('<<ComboboxSelected>>')
        a.set_window_size.assert_called_once_with('1600x900')
        self.assertIn('Window size', texts(a.settings_box))
        # a second screen stood on its end: its tall sizes offered too (picked: the window goes there, app.area_for)
        with mock.patch.object(a, 'window_room', return_value=(1.0, (1920, 1000))), \
                mock.patch('acr_daily.app.work_areas', return_value=[(0, 0, 1920, 1040), (1920, -420, 3000, 1452)]):
            row = a._window_size_picker(a.root, '#000')
        box = next(w for w in row.winfo_children() if isinstance(w, ttk.Combobox))
        self.assertEqual(list(box.cget('values')), ['1280 × 720', '1440 × 810', '1600 × 900', '720 × 1280  ·  vertical',
                                                    '810 × 1440  ·  vertical', '900 × 1600  ·  vertical', 'Resizable'])

    def test_each_control_changes_its_setting(self):
        a = self.a
        a.toggle_widget, a.toggle_overlay = mock.Mock(), mock.Mock()
        # the timer, only on a stage, our clock in the game, the strip (0.1.6: no move / lock, no hide while driving, no
        # delta trend: they were for the windows over the game; 0.2: no sound setting)
        switches = {i: cv for i, (cv, _get) in enumerate(a._switches)}
        # (24 Nov 2026: no stage strip either: the game no longer draws it, its switch did nothing)
        self.assertNotIn('Stage strip', texts(a.settings_box))
        self.assertNotIn('Drawn by the game', texts(a.settings_box))
        with mock.patch('acr_daily.app.settings.save'):
            click(find(a.settings_box, 'TOP'))               # their place
        self.assertEqual(a.s['overlay']['inGamePlace'], 'top')
        self.assertFalse(a._switches[4][1]())                # our clock in the game: off until turned on
        with mock.patch('acr_daily.app.settings.save'):
            click(switches[4])
        self.assertTrue(a.s['overlay']['inGameClock'])
        self.assertTrue(a._switches[1][1]())                  # the split times: on until turned off
        with mock.patch('acr_daily.app.settings.save'):
            click(switches[1])
        self.assertEqual((a.s['overlay']['splitWindow'], a._switches[1][1]()), (False, False))
        self.assertTrue(a._switches[2][1]())                  # the gap to the leader: on until turned off (issue #167)
        with mock.patch('acr_daily.app.settings.save'):
            click(switches[2])
        self.assertEqual((a.s['overlay']['gapLine'], a.gap_on()), (False, False))
        click(switches[0])
        a.toggle_overlay.assert_called_once_with(False)
        self.assertTrue(a._switches[3][1]())                  # only on a stage: on until turned off
        with mock.patch('acr_daily.app.settings.save') as save:
            click(switches[3])
        self.assertEqual((a.s['overlay']['onlyOnDaily'], a._switches[3][1](), save.call_count), (False, False, 1))
        click(find(a.settings_box, '+'))                     # the displays' size in the game
        a.overlay.resize.assert_called_once_with(1.15)
        a.s['overlay'].update(scale=1.32)
        a._overlay_buttons()
        self.assertEqual(a.size_l.cget('text'), '132 %')
    def test_the_account(self):
        a = self.a
        a.login_click = mock.Mock()
        a._account_ui()
        self.assertEqual((a.set_acct_l.cget('text'), a.set_acct_b.cget('text')), ('Me', 'SIGN OUT'))
        a.s['token'] = ''
        a._account_ui()
        self.assertEqual((a.set_acct_l.cget('text'), a.set_acct_b.cget('text')), ('Not signed in', 'SIGN IN WITH STEAM'))
        click(a.set_acct_b)
        a.login_click.assert_called_once()


class Challenges(Harness):
    def setUp(self):
        super().setUp()
        self.a.show_tab('h2h')
        self.a._render_leagues()

    def test_listed_with_what_each_can_do(self):
        said = texts(self.a.league_rows)
        for x in ('No 1V1 matches open right now.', 'Ann · Monte Carlo · 3 stages · 50 each', 'ACCEPT', 'DECLINE',
                  'Bob · Wales · 1 stage · friendly', 'Waiting for their answer', 'CANCEL', 'WON vs Ann (by 1.250 s)', 'REMATCH'):
            self.assertIn(x, said)
        with mock.patch('acr_daily.challengeui.ChallengeDialog') as dlg:   # a new challenge: made here, not on the website
            click(find(self.a.league_rows, 'Challenge a driver  ›'))
        dlg.assert_called_once()
        self.web.assert_not_called()

    def test_rematch_asks_then_sends_the_same_again(self):
        a = self.a
        click(find(a.league_rows, 'REMATCH'))
        self.assertIn('Rematch Ann: the same stages, car and rules?', self.ask.call_args.args[1])
        self.assertIn('20 credits each', self.ask.call_args.args[1])
        a.api.h2h_rematch.assert_called_once_with(3)
        a.refresh_credits.assert_called()
        a.api.h2h_rematch.side_effect = ApiError('the stake is 20 credits: you have 5', 402)
        click(find(a.league_rows, 'REMATCH'))
        self.warn.assert_called_once_with('ACR Daily', 'Not sent: the stake is 20 credits: you have 5')

    def test_accept_takes_the_stake_after_asking(self):
        a = self.a
        a.credits = {'balance': 150}
        click(find(a.league_rows, 'ACCEPT'))
        self.assertIn('50 credits each (you have 150)', self.ask.call_args.args[1])
        a.api.h2h_answer.assert_called_once_with(4, 'accept')
        a.refresh_leagues.assert_called()                   # (the match: in 1V1 now)
        a.refresh_credits.assert_called()

    def test_refused_said_plainly(self):
        a = self.a
        a.api.h2h_answer.side_effect = ApiError('the stake is 50 credits: you have 10', 402)
        click(find(a.league_rows, 'ACCEPT'))
        self.warn.assert_called_once_with('ACR Daily', 'Not done: the stake is 50 credits: you have 10')

    def test_decline_and_cancel(self):
        a = self.a
        click(find(a.league_rows, 'DECLINE'))
        click(find(a.league_rows, 'CANCEL'))
        self.assertEqual(a.api.h2h_answer.call_args_list, [mock.call(4, 'decline'), mock.call(5, 'cancel')])

    def test_not_asked_yes_nothing_sent(self):
        self.ask.return_value = False
        click(find(self.a.league_rows, 'ACCEPT'))
        self.a.api.h2h_answer.assert_not_called()


class Cups(Harness):
    def setUp(self):
        super().setUp()
        self.a.show_tab('cup')
        self.a._render_leagues()

    def rows(self):
        t = self.a.cup_tree
        return {iid: t.item(iid, 'values') for iid in t.get_children()}

    def test_every_cup_in_a_list_that_scrolls(self):
        """A server browser (cupbrowser.py): every cup open or under way, mine marked; filters with their counts."""
        a = self.a
        self.assertEqual(a.cup_box.winfo_manager(), 'pack')
        rows = self.rows()
        self.assertEqual(rows['ur2m8an4'][:6], ('OFFICIAL · Inaugural Cup (beta)', 'Monte Carlo', '5 / 128', 'free', '1000',
                                                 rows['ur2m8an4'][5]))
        self.assertTrue(rows['ur2m8an4'][5].startswith('Starts '))
        self.assertEqual((rows['abcd1234'][0], rows['abcd1234'][3], rows['abcd1234'][6]), ('Autumn Cup', '25', 'Joined'))
        self.assertEqual({k: l.cget('text') for k, l in a._cup_tabs.items()},
                         {'all': 'ALL  2', 'open': 'OPEN  2', 'running': 'UNDER WAY  0', 'mine': 'MINE  1'})
        a.cup_filter('mine')
        self.assertEqual(list(self.rows()), ['abcd1234'])
        a.cup_filter('all')
        a.cup_sort('entry')                                  # a heading: sorted by it, then the other way
        self.assertEqual(list(self.rows()), ['ur2m8an4', 'abcd1234'])
        a.cup_sort('entry')
        self.assertEqual(list(self.rows()), ['abcd1234', 'ur2m8an4'])
        a.show_tab('league')                                 # (only on the CUPS tab)
        self.assertEqual(a.cup_box.winfo_manager(), '')

    def test_join_and_leave(self):
        a = self.a
        a.cup_tree.selection_set('ur2m8an4')                 # a click picks it: its buttons under the list
        a._cup_picked()
        click(find(a.cup_box, 'JOIN'))
        a.cup_tree.selection_set('abcd1234')
        a._cup_picked()
        click(find(a.cup_box, 'LEAVE'))
        self.assertEqual(a.api.cup_entry.call_args_list, [mock.call('ur2m8an4', 'join'), mock.call('abcd1234', 'leave')])
        self.assertIn('entry fee of 25 credits comes back', self.ask.call_args.args[1])
        click(find(a.cup_box, 'CUP ›'))
        self.web.assert_called_with('https://acrdaily.com/cup/abcd1234')
        a._cup_open()                                        # Enter on mine: its page (nothing to join)
        self.web.assert_called_with('https://acrdaily.com/cup/abcd1234')
        a.cup_tree.selection_set('ur2m8an4')
        a._cup_open()                                        # on an open one with room: JOIN (asked first)
        self.assertEqual(a.api.cup_entry.call_args_list[-1], mock.call('ur2m8an4', 'join'))

    def test_one_of_mine_with_a_match_picked_shows_that_match(self):
        """One list (from 0.1.6): a cup of mine with a match to drive, picked in the list, shows that match over it (its
        card, DRIVE); before, the matches were cards beside the one picked."""
        a = self.a
        a.league_events = [{'id': 31, 'kind': 'cup', 'leagueId': 'abcd1234', 'name': 'Quarter-final: Bob vs Me',
                            'status': 'open', 'opens': 0, 'closes': 9e12, 'stages': [], 'league': 'Autumn Cup'}]
        a.select_league_event = mock.Mock()
        a._render_cup_browser()
        self.assertEqual(self.rows()['abcd1234'][6], 'Match open')
        a.cup_tree.selection_set('abcd1234')
        a._cup_picked()
        a.select_league_event.assert_called_once_with(31)


if __name__ == '__main__':
    unittest.main()
