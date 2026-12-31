"""Main window details: stage names, cancelling a DRIVE restart, and runs from a too-old app."""
import os
import re
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import api as api_mod, app as app_mod, waiting  # noqa: E402
from acr_daily.api import ApiError  # noqa: E402
from acr_daily.app import App, stage_name  # noqa: E402

LONG = {'track': 'Monte Carlo Peïra Cava', 'stageName': 'Peïra Cava', 'menuName': 'Peïra Cava - La Bollène-Vésubie'}


def tk_root():
    import gc
    import tkinter as tk
    try:
        root = tk.Tk()
    except tk.TclError:
        raise unittest.SkipTest('no display')
    root.withdraw()
    destroy = root.destroy

    def destroy_and_collect():
        # the test's Tk objects (images, variables) freed now, on the main thread: freed later by the garbage collector
        # in another test's thread (test_livelink's relay), they abort Tcl ("async handler deleted by the wrong thread")
        destroy()
        gc.collect()
    root.destroy = destroy_and_collect
    return root


class TimerStandings(unittest.TestCase):
    """The standings under the timer (a daily's split, its finish) belong to that daily."""

    def setUp(self):
        p = mock.patch.object(App, 'board', new_callable=mock.PropertyMock, return_value={'entries': [
            {'steamId': 'ann', 'name': 'Ann', 'rank': 1, 'totalMs': 290000, 'status': 'finished', 'splits': None},
            {'steamId': 'me', 'name': 'Me', 'rank': 2, 'totalMs': 302000, 'status': 'finished', 'splits': None}]})
        p.start()
        self.addCleanup(p.stop)
        a = App.__new__(App)
        a.s, a.overlay = {'steamId': 'me'}, mock.Mock()
        a.active, a.drive_target, a.panel_until, a.panel_slot = 1, 'daily', 0, None
        a._standing('FINISH (official)', 302000, None, hold=None)
        self.assertEqual(a.overlay.show_standing.call_args.args[0], 'FINISH (official)')
        a.overlay.reset_mock()
        self.a = a

    def test_the_split_window_switched_off_keeps_the_finish(self):
        self.a._standing('SPLIT', 100000, 0, hold=5)                           # (on unless switched off)
        self.a.overlay.show_standing.assert_called_once()
        self.a.overlay.reset_mock()
        self.a.s['overlay'], self.a._overlay_buttons = {}, mock.Mock()
        with mock.patch('acr_daily.app.settings.save'):
            self.a.toggle_split_window()
        self.assertIs(self.a.s['overlay']['splitWindow'], False)
        self.a._standing('SPLIT', 100000, 0, hold=5)
        with mock.patch.object(App, 'tt', new_callable=mock.PropertyMock, return_value={}):
            self.a._tt_standing('x', 'SPLIT', 100000, 0, hold=5)
        self.a.overlay.show_standing.assert_not_called()
        self.a._standing('FINISH', 302000, None, hold=5)
        self.a.overlay.show_standing.assert_called_once()
        with mock.patch('acr_daily.app.settings.save'):
            self.a.toggle_split_window()
        self.assertTrue(self.a.split_window_on())

    def test_a_finish_stays_while_its_daily_is_the_one(self):
        self.a._drop_stale_standing()
        self.a.overlay.show_standing.assert_not_called()

    def test_gone_once_the_game_is_on_another_stage(self):
        """15 Nov 2026: daily 1's finish still under the timer with daily 2 loaded (before the app made it the one)."""
        self.a.dailies = {1: {'ch': {'track': 'Wales Sweet Lamb'}}, 2: {'ch': {'track': 'Greece Loutraki'}}}
        self.a._drop_stale_standing(mock.Mock(track='Wales Sweet Lamb'))       # (still on daily 1's stage: it stays)
        self.a.overlay.show_standing.assert_not_called()
        self.a._drop_stale_standing(mock.Mock(track=''))                       # (the menus, no stage: it stays)
        self.a.overlay.show_standing.assert_not_called()
        self.a._drop_stale_standing(mock.Mock(track='Greece Loutraki'))        # daily 2's stage loaded: gone
        self.a.overlay.show_standing.assert_called_once_with('', None)
        self.assertIsNone(self.a.panel_slot)

    def test_it_stays_on_its_stage_known_by_its_start_line(self):
        """A daily whose stage the judge took by its start line (the game's name for it not the route's) is still the
        stage of its standings: they went at the first split."""
        self.a.dailies = {1: {'ch': {'track': 'Wales Sweet Lamb'}, 'judge': mock.Mock(
            _track_alias='Wales Sweet Lamb II', state='finished', approaching=False)}}
        self.a._drop_stale_standing(mock.Mock(track='Wales Sweet Lamb II'))
        self.a.overlay.show_standing.assert_not_called()
        self.a._drop_stale_standing(mock.Mock(track='Greece Loutraki'))
        self.a.overlay.show_standing.assert_called_once_with('', None)

    def test_gone_once_its_car_is_on_a_start_line_again(self):
        """19 Nov 2026: a finish's standings stayed up on the next run's start line (READY, the last run's P7 / 7)."""
        j = mock.Mock(_track_alias=None, state='finished', approaching=False)
        self.a.dailies = {1: {'ch': {'track': 'Wales Sweet Lamb'}, 'judge': j}}
        self.a._drop_stale_standing(mock.Mock(track='Wales Sweet Lamb'))
        self.a.overlay.show_standing.assert_not_called()
        j.state = 'armed'
        self.a._drop_stale_standing(mock.Mock(track='Wales Sweet Lamb'))
        self.a.overlay.show_standing.assert_called_once_with('', None)

    def test_splits_say_how_far_into_the_stage(self):
        """"SPLIT 3 / 3" read like the finish with a quarter of the stage to go (19 Nov 2026)."""
        self.assertEqual([app_mod.split_title(f) for f in (0.25, 0.5, 0.75)], ['SPLIT · 25%', 'SPLIT · 50%', 'SPLIT · 75%'])
        self.assertEqual(app_mod.SPLIT_SHOW_S, 5)

    def test_a_finish_goes_after_10_s(self):
        """The user, 19 Nov 2026: the finish's standings too (provisional, then official), after 10 s."""
        self.assertEqual(app_mod.FINISH_SHOW_S, 10)
        with mock.patch.object(app_mod.time, 'monotonic', return_value=100.0):
            self.a._standing('FINISH (provisional)', 302000, None, hold=app_mod.FINISH_SHOW_S)
        self.assertEqual(self.a.panel_until, 110.0)

    def test_gone_once_a_league_event_or_a_match_is_followed(self):
        self.a.drive_target = 'league'                      # (a league event, a 1V1, a cup match: DRIVE / CONTINUE on it)
        self.a._drop_stale_standing()
        self.a.overlay.show_standing.assert_called_once_with('', None)
        self.assertIsNone(self.a.panel_slot)
        self.a._drop_stale_standing()                       # (once)
        self.a.overlay.show_standing.assert_called_once()

    def test_gone_once_the_other_daily_is_the_one(self):
        self.a.active = 2
        self.a._drop_stale_standing()
        self.a.overlay.show_standing.assert_called_once_with('', None)


class StageNames(unittest.TestCase):
    def test_menu_name_first_short_one_for_the_timer(self):
        self.assertEqual(stage_name(LONG), 'Peïra Cava - La Bollène-Vésubie')
        self.assertEqual(stage_name(LONG, short=True), 'Peïra Cava')

    def test_a_daily_bought_in_the_shop_names_its_driver(self):
        self.assertEqual(app_mod.set_by({'setBy': {'steamId': '1', 'name': 'Ann'}}), 'Set by Ann')
        self.assertEqual(app_mod.set_by({'track': 'x'}), '')
        self.assertEqual(app_mod.set_by(None), '')

    def test_older_servers_send_no_menu_name(self):
        ch = {'track': 'Alsace Forêt', 'stageName': 'Forêt'}
        self.assertEqual(stage_name(ch), 'Forêt')
        self.assertEqual(stage_name({'track': 'Alsace Forêt'}), 'Alsace Forêt')
        self.assertEqual(stage_name(None), '')

    def test_long_name_fits_its_card(self):
        from tkinter import font as tkfont
        from acr_daily import tiles
        root = tk_root()
        try:
            tile = tiles.Tile(root)

            def title(name):
                """The card drawn with that name: (its size, its width on the card, the room it has, its lines)."""
                tile.render({'lock': ('SS1', 'MONTE CARLO'), 'title': name}, width=400)
                item = next(i for i in tile.cv.find_all() if tile.cv.type(i) == 'text' and tile.cv.itemcget(i, 'text') == name)
                f = tkfont.Font(root=root, font=tile.cv.itemcget(item, 'font'))
                x0, y0, x1, y1 = tile.cv.bbox(item)
                return int(f.actual('size')), f.measure(name), int(float(tile.cv.itemcget(item, 'width'))), \
                    round((y1 - y0) / f.metrics('linespace'))
            with self.subTest('the longest menu name: one line'):
                # (in the app's condensed font, which ships with Windows: elsewhere Tk draws a wider one in its place)
                fam = app_mod.FONT_C.lower()
                if fam not in {x.lower() for x in tkfont.families(root)} and \
                        tkfont.Font(root=root, family=app_mod.FONT_C).actual('family').lower() != fam:
                    self.skipTest('no %s font' % app_mod.FONT_C)
                size, width, room, lines = title(stage_name(LONG).upper())
                self.assertLessEqual(width, room)
                self.assertEqual(lines, 1)
            self.assertEqual(title('OBERSTEIGEN')[0], 28)
            size, width, room, lines = title('VERY ' * 20)                 # longer than any: smallest size, wrapped
            self.assertEqual(size, 16)
            self.assertGreater(lines, 1)
        finally:
            root.destroy()


class WindowSize(unittest.TestCase):
    """The main window: 16:9 at first; as the user left it after that, but never the narrow window of the layout before
    (440 px wide), and always on the screen."""
    AREA = (0, 0, 1920, 1040)                      # a 1080p screen less the taskbar

    def test_first_start_16_9_in_the_middle(self):
        self.assertEqual(app_mod.window_size(None, (1280, 720), (1120, 640), self.AREA), (1280, 720, None, None))

    def test_the_narrow_window_from_before_is_not_kept(self):
        old = {'w': 440, 'h': 900, 'x': 1400, 'y': 20}         # (saved by an app before this layout)
        self.assertEqual(app_mod.window_size(old, (1280, 720), (1120, 640), self.AREA), (1280, 720, None, None))

    def test_as_the_user_left_it_and_on_the_screen(self):
        saved = {'w': 1500, 'h': 860, 'x': 600, 'y': 300, 'layout': app_mod.LAYOUT}
        self.assertEqual(app_mod.window_size(saved, (1280, 720), (1120, 640), self.AREA), (1500, 860, 420, 140))
        small = dict(saved, w=800, h=500, x=10, y=10)        # (never smaller than the least)
        self.assertEqual(app_mod.window_size(small, (1280, 720), (1120, 640), self.AREA)[:2], (1120, 640))
        big = dict(saved, w=3000, h=2000)                    # (a bigger screen than this one, unplugged)
        self.assertEqual(app_mod.window_size(big, (1280, 720), (1120, 640), self.AREA), (1920, 1000, 0, 0))


class FixedWindow(unittest.TestCase):
    """Settings › Window size (from 0.1.5.13): the window always this size, not resizable, so nothing on its pages moves
    or gets cut off; at the screen's scale, only the sizes that fit; Resizable as before."""
    ROOM = (1920, 1000)                            # a 1080p screen less the taskbar and the title bar

    def test_a_size_at_the_screens_scale(self):
        self.assertEqual(app_mod.fixed_size('1280x720', 1.0, self.ROOM), (1280, 720))
        self.assertEqual(app_mod.fixed_size('1280x720', 1.25, self.ROOM), (1600, 900))      # (125 %)
        self.assertEqual(app_mod.fixed_size('1600x900', 1.0, self.ROOM), (1600, 900))
        self.assertIsNone(app_mod.fixed_size('free', 1.0, self.ROOM))                        # resizable
        self.assertEqual(app_mod.fixed_size('nonsense', 1.0, self.ROOM), (1280, 720))       # (an unknown one: the first)

    def test_too_big_for_the_screen_the_biggest_that_fits(self):
        self.assertEqual(app_mod.fixed_size('1920x1080', 1.0, self.ROOM), (1600, 900))      # (1080 high: 1000 there)
        self.assertEqual(app_mod.fixed_size('1600x900', 1.25, self.ROOM), (1600, 900))      # (2000 wide: no)
        self.assertEqual(app_mod.fixed_size('1280x720', 1.5, self.ROOM), (1920, 1000))      # none fits: the room
        self.assertEqual(app_mod.sizes_that_fit(1.0, self.ROOM), ['1280x720', '1440x810', '1600x900'])
        self.assertEqual(app_mod.sizes_that_fit(1.25, self.ROOM), ['1280x720'])             # (1440 x 810: 1012 high)
        self.assertEqual(app_mod.sizes_that_fit(1.25, (2560, 1300)), ['1280x720', '1440x810', '1600x900'])   # (2400 x 1350: no)
        self.assertEqual(app_mod.sizes_that_fit(1.5, self.ROOM), ['1280x720'])             # (the first always offered)
        for _key, w, h in app_mod.WINDOW_SIZES:                     # (the wide ones: one layout; the tall ones narrow)
            self.assertEqual(app_mod.layout_for(w)[0], h > w)

    def test_vertical_sizes_for_a_screen_stood_on_its_end(self):
        tall = (1080, 1832)                                         # a 1080 x 1920 screen on its end, less taskbar + title
        self.assertEqual(app_mod.sizes_that_fit(1.0, tall), ['720x1280', '810x1440', '900x1600'])
        self.assertEqual(app_mod.sizes_that_fit(1.25, tall), ['720x1280', '810x1440'])   # (900 x 1600: 1125 wide)
        self.assertEqual(app_mod.sizes_that_fit(2.0, tall), ['720x1280'])                # (none: the first tall one)
        self.assertEqual(app_mod.fixed_size('900x1600', 1.0, tall), (900, 1600))
        self.assertEqual(app_mod.fixed_size('1920x1080', 1.0, tall), (900, 1600))        # (no wide one fits: tall)
        self.assertEqual(app_mod.fixed_size('1080x1920', 1.0, tall), (900, 1600))        # (the same way round first)
        self.assertEqual(app_mod.fixed_size('720x1280', 1.0, self.ROOM), (1600, 900))    # (on a wide screen: wide)
        self.assertEqual(app_mod.layout_for(720), (True, True))                          # (stacked: its cards one per row)

    def test_offered_if_any_screen_has_room_and_put_on_that_screen(self):
        wide, tall = (0, 0, 1920, 1040), (1920, -420, 3000, 1452)   # (left, top, right, bottom) less the taskbars
        rooms = [app_mod.room_of(wide), app_mod.room_of(tall)]
        self.assertEqual(rooms, [(1920, 1000), (1080, 1832)])
        self.assertEqual(app_mod.sizes_anywhere(1.0, rooms), ['1280x720', '1440x810', '1600x900', '720x1280', '810x1440',
                                                               '900x1600'])
        self.assertEqual(app_mod.area_for('900x1600', 1.0, wide, [wide, tall]), tall)    # (picked: to the tall screen)
        self.assertEqual(app_mod.area_for('1280x720', 1.0, wide, [wide, tall]), wide)    # (fits here: stays)
        self.assertEqual(app_mod.area_for('1280x720', 1.0, tall, [wide, tall]), wide)
        self.assertEqual(app_mod.area_for('nonsense', 1.0, tall, [wide, tall]), tall)
        self.assertEqual(app_mod.area_for('1080x1920', 1.0, wide, [wide, tall]), wide)   # (fits none: where it is)
        self.assertEqual(app_mod.sizes_anywhere(1.0, [(1920, 1000)]), ['1280x720', '1440x810', '1600x900'])

    def test_picked_in_settings_it_is_put_on_at_once(self):
        import tkinter as tk
        a = App.__new__(App)
        a.root = tk.Tk()
        a.root.withdraw()
        self.addCleanup(a.root.destroy)
        a.s = {}
        a._layout = mock.Mock()
        with mock.patch('acr_daily.app.settings.save'), \
                mock.patch('acr_daily.app.work_area', return_value=(0, 0, 1920, 1040)), \
                mock.patch('acr_daily.app.on_screen', return_value=True), \
                mock.patch.object(a.root, 'winfo_fpixels', return_value=96.0):
            a._place_window()                                     # (nothing picked yet: 1280 x 720, fixed)
            self.assertEqual(a.root.resizable(), (False, False))
            self.assertEqual(a.root.minsize(), (1280, 720))
            a.set_window_size('1600x900')
            self.assertEqual(a.s['windowSize'], '1600x900')
            self.assertEqual((a.root.minsize(), a.root.maxsize()), ((1600, 900), (1600, 900)))
            a.set_window_size('free')                             # Resizable: as before
            self.assertEqual(a.root.resizable(), (True, True))
            self.assertEqual(a.root.minsize(), (app_mod.MIN_W, app_mod.MIN_H))


class VerticalScreen(unittest.TestCase):
    def test_a_tall_size_puts_the_window_on_the_screen_stood_on_its_end(self):
        import tkinter as tk
        a = App.__new__(App)
        a.root = tk.Tk()
        a.root.withdraw()
        self.addCleanup(a.root.destroy)
        a.s = {'windowSize': '900x1600', 'window': {'x': 100, 'y': 100, 'w': 1280, 'h': 720, 'layout': app_mod.LAYOUT}}
        a._layout = mock.Mock()
        wide, tall = (0, 0, 1920, 1040), (1920, -420, 3000, 1452)
        placed = []
        with mock.patch('acr_daily.app.work_area', return_value=wide), \
                mock.patch('acr_daily.app.work_areas', return_value=[wide, tall]), \
                mock.patch('acr_daily.app.on_screen', return_value=True), \
                mock.patch.object(a.root, 'geometry', side_effect=placed.append), \
                mock.patch.object(a.root, 'winfo_fpixels', return_value=96.0):
            a._place_window()
        w, h, x, y = map(int, re.match(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)', placed[-1]).groups())
        self.assertEqual((w, h), (900, 1600))
        self.assertTrue(1920 <= x and x + w <= 3000 and -420 <= y)                 # (on the tall screen, all of it)


class NarrowWindow(unittest.TestCase):
    """A window narrower than RaceRoom's 16:9 (a second screen stood on its end): under NARROW_W the header in two rows
    and the driver's panel across the top; under STACK_W the cards and the pages' columns one under the other."""

    def test_the_layout_for_a_width(self):
        self.assertEqual(app_mod.layout_for(1280), (False, False))
        self.assertEqual(app_mod.layout_for(1000), (True, False))
        self.assertEqual(app_mod.layout_for(700), (True, True))
        self.assertEqual(app_mod.layout_for(1400, k=1.25), (False, False))      # (1120 at 96 dpi)
        self.assertEqual(app_mod.layout_for(1080, k=1.25), (True, False))       # a 1080 px screen stood on its end
        self.assertEqual(app_mod.layout_for(1080, k=1.5), (True, True))

    def test_it_fits_a_screen_stood_on_its_end(self):
        for k in (1.0, 1.25, 1.5, 1.75):           # (a 1080p screen turned: 1080 px across; the window's frame ~16 px)
            self.assertLessEqual(round(app_mod.MIN_W * k) + 16, 1080)

    def test_cards_side_by_side_or_one_under_the_other(self):
        import tkinter as tk
        from acr_daily import tiles
        root = tk_root()
        try:
            frame = tk.Frame(root)
            row = tiles.TileRow(frame, 2)
            a, b = row.add(tiles.Tile(frame)), row.add(tiles.Tile(frame))
            where = lambda t: (int(t.frame.grid_info()['row']), int(t.frame.grid_info()['column']))  # noqa: E731
            a.render({'title': 'A', 'lines': [('a line', 'info')] * 6, 'button': False})
            b.render({'title': 'B', 'button': False})
            row.even()
            self.assertEqual((where(a), where(b)), ((0, 0), (0, 1)))
            self.assertEqual(b.min_h, a.natural_h)                              # (as tall as the card beside it)
            row.set_cols(1)
            row.even()
            self.assertEqual((where(a), where(b)), ((0, 0), (1, 0)))
            self.assertEqual(int(frame.grid_columnconfigure(1)['weight']), 0)  # (no empty column taking room)
            self.assertEqual(b.min_h, b.natural_h)                              # (one under the other: its own height)
            row.set_cols(2)
            self.assertEqual((where(a), where(b)), ((0, 0), (0, 1)))
        finally:
            root.destroy()


class UpdateFailed(unittest.TestCase):
    """The one-click update failing (a download cut off, a bad checksum): said in a popup, the bar back to UPDATE."""

    def test_said_in_a_popup(self):
        from acr_daily import updater
        self.failing(updater.UpdateError('the checksum does not match'))

    def test_any_other_error_too(self):
        """Report #835: anything but an UpdateError ended the thread, the window at "100 %" for good."""
        self.failing(OSError('gone'))

    def failing(self, error):
        later = []                                 # what the download's thread hands to the Tk thread
        a = App.__new__(App)
        a.root = mock.Mock()
        a.root.after.side_effect = lambda ms, fn: later.append(fn)
        a.update_info, a.update_busy, a._pending_update = {'version': '0.0.25', 'url': 'https://x/ACR-Daily.exe'}, '', None
        a._driving = lambda: False
        with mock.patch('acr_daily.updater.can_self_update', return_value=True), \
                mock.patch('acr_daily.updater.download', side_effect=error), \
                mock.patch('acr_daily.app.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)), \
                mock.patch('acr_daily.app.messagebox.showerror') as err:
            a.do_update()
            self.assertEqual(a.update_busy, '')
            for fn in later:                       # (on the Tk thread, after the thread's except block has ended)
                fn()
        err.assert_called_once_with('ACR Daily', 'Update failed: %s' % error)


class WhatsNew(unittest.TestCase):
    """Just updated: the bar says so and opens what's new in this version again (whatsnew.py's screen)."""

    def app(self):
        a = App.__new__(App)
        a.root, a.upd, a.state_l = mock.Mock(), mock.Mock(), mock.Mock()
        a.api = mock.Mock(site='https://acrdaily.com')
        a.update_info, a.update_busy, a._pending_update = None, '', None
        a._driving = lambda: False
        return a

    def test_the_bar_after_an_update_opens_whats_new(self):
        from acr_daily import __version__
        a = self.app()
        a.just_updated()
        text = a.upd.configure.call_args.kwargs['text']
        self.assertIn(__version__, text)
        self.assertIn("WHAT'S NEW", text)
        with mock.patch('acr_daily.whatsnew.reopen') as again, mock.patch('acr_daily.app.webbrowser.open') as op:
            a.do_update()
        again.assert_called_once_with(a)
        op.assert_not_called()

    def test_once_it_is_gone_a_click_opens_nothing(self):
        a = self.app()
        later = []
        a.root.after.side_effect = lambda ms, fn=None: later.append(fn) if fn else None
        a.just_updated()
        for fn in later:
            fn()
        with mock.patch('acr_daily.whatsnew.reopen') as again, mock.patch('acr_daily.app.webbrowser.open') as op:
            a.do_update()
        again.assert_not_called()
        op.assert_not_called()


class Offline(unittest.TestCase):
    """No connection: the daily cards say so in words, with RETRY, and the footer has no system error (the cards said
    LOADING... for ever, the only sign "[Errno 111] Connection refused" in small grey: a UI review, Nov 2026)."""

    def app(self):
        a = App.__new__(App)
        a.root, a.s, a.dailies, a.net_msg, a.active, a.recorder = mock.Mock(), {}, {}, '', None, None
        a._league_overlay_state = a._tt_overlay_state = lambda f: None
        a.root.after.return_value = 'job'
        a.cards = {s: {'tile': mock.Mock(), 'drive': mock.Mock(**{'cget.return_value': 'DRIVE  ›'})} for s in (1, 2)}
        a._daily_row = None
        return a

    def test_the_cards_say_why_and_offer_retry(self):
        a = self.app()
        with mock.patch('acr_daily.app.waiting.note') as note:
            a._challenges_failed(api_mod.ApiError('server not reachable ([Errno 111] Connection refused)', unreachable=True,
                                                  why='[Errno 111] Connection refused'))
        self.assertIn('Errno', note.call_args.args[0])                  # (in the app's notes, for a report)
        spec = a._card_spec(1)
        self.assertEqual(spec['title'], "CAN'T REACH ACR DAILY")
        self.assertNotIn('Errno', ' '.join(t for t, _k in spec['lines']))
        self.assertNotEqual(spec.get('button'), False)
        a.cards[1]['drive'].configure.assert_called_with(text='RETRY  ↻')
        a.root.after.assert_called_with(app_mod.RETRY_S * 1000, a._retry_auto)
        said = a._overlay_state(None)
        self.assertEqual(said[0], "Can't reach ACR Daily")
        self.assertNotIn('Errno', said[2][4])
        with mock.patch.object(App, 'refresh_challenge') as again:
            a.drive_click(1)                                              # (RETRY: the card's button)
        again.assert_called_once_with()

    def test_loading_until_it_fails(self):
        a = self.app()
        self.assertEqual(a._card_spec(1)['title'], 'LOADING…')
        self.assertIs(a._card_spec(1)['button'], False)


class NarrowTables(unittest.TestCase):
    """A list on a narrow window keeps its name and status: the least needed columns go first (they were cut off on
    the right, the status among them: a UI review, Nov 2026)."""

    def test_the_least_needed_columns_go_first(self):
        from acr_daily import browserui
        root = tk_root()
        try:
            t = browserui.table(root, root, browserui.COLS, browserui.DROP)
            k = root.winfo_fpixels('1i') / 96
            fit = browserui.fit_columns(t, browserui.COLS, browserui.DROP)
            t.winfo_width = lambda: round(1000 * k)
            fit()
            self.assertEqual(list(t.cget('displaycolumns')), [x[0] for x in browserui.COLS])
            t.winfo_width = lambda: round(420 * k)
            fit()
            shown = list(t.cget('displaycolumns'))
            self.assertIn('name', shown)
            self.assertIn('state', shown)
            self.assertNotIn('of', shown)
            self.assertLessEqual(len(shown), 3)
        finally:
            root.destroy()


class Keyboard(unittest.TestCase):
    """The buttons and links are labels: Tab reaches them, Enter or Space presses them (nothing could be done from the
    keyboard: a UI review, Nov 2026)."""

    def test_tab_then_enter_or_space(self):
        root = tk_root()
        try:
            a = App.__new__(App)
            hit = []
            first = a._btn(root, 'DRIVE', lambda: hit.append('drive'), primary=True)
            link = a._link(root, 'Timing sheet', lambda: hit.append('link'))
            first.pack()
            link.pack()
            root.deiconify()
            root.update()
            self.assertEqual(str(first.cget('takefocus')), '1')
            first.focus_force()
            root.update()
            self.assertEqual(first.cget('bg'), app_mod.ACC)          # (lit while it has the focus, as under the mouse)
            first.event_generate('<Return>')
            nxt = first.tk_focusNext()
            self.assertIs(nxt, link)
            link.focus_force()
            root.update()
            link.event_generate('<space>')
            self.assertEqual(hit, ['drive', 'link'])
            self.assertEqual(first.cget('bg'), app_mod.WHITE)        # (not lit once the focus has gone)
        finally:
            root.destroy()


class TimerLine(unittest.TestCase):
    """The line under the time on the timer window after a finish."""

    def app(self, practice):
        a = App.__new__(App)
        ch = {'slot': 2, 'track': 'Greece Loutraki - Aghii Theodori', 'car': 'Citroen Xsara WRC'}
        a.active, a.recorder, a.awaiting, a.s, a.net_msg = 2, None, [], {'token': 't', 'steamId': '7656'}, ''
        a.dailies = {2: {'ch': ch, 'practice': practice,      # (the active daily: its challenge, judge and board)
                         'judge': mock.Mock(state='finished', message='FINISHED', total_ms=384200, resets=0,
                                            result={'startedAt': 1.0}),
                         'board': {'entries': [{'steamId': '7656', 'rank': None, 'status': 'dnf'}]}}}
        a._league_overlay_state = a._tt_overlay_state = lambda f: None
        return a

    def test_a_practice_finish_says_so_instead_of_sending_for_ever(self):
        """13 Nov 2026 (report #9): a new driver's first SS2 run was a restart, their 6:24.2 practice; the timer said
        "Sending..." for good, as a practice run never gets a place on the board."""
        line = self.app(True)._overlay_state(None)[2][4]
        self.assertEqual(line, "Driven already · this run doesn't count")
        self.assertEqual(self.app(False)._overlay_state(None)[2][4], 'Sending...')   # (the first run: until its place)


    def test_the_first_run_says_loudly_that_it_counts(self):
        """A restart in a run's first minute was the most common DNF (Nov 2026): on the start line, and in the counted
        run's first 20 s, the timer says in orange that this run counts and a restart is a DNF (from 0.1.5)."""
        from acr_daily import app as appmod
        a = self.app(False)
        a._needs_stake = lambda slot: False
        a._driven = lambda slot: False
        a.dailies[2]['committed'] = {'date': None}          # (START OFFICIAL RALLY pressed: CommitToOfficialRally)
        j = a.dailies[2]['judge']
        j.state, j.paused, j.gap_ms, j.progress = 'armed', False, None, 0.0
        self.assertEqual(a._overlay_state(None)[2][4:], ('THIS RUN COUNTS · a restart is a DNF', appmod.SLOW))
        j.state, j.total_ms = 'running', 5000
        self.assertEqual(a._overlay_state(None)[2][4:], ('THIS RUN COUNTS · a restart is a DNF', appmod.SLOW))
        j.total_ms = 25000                                  # (then the usual line)
        self.assertEqual(a._overlay_state(None)[2][4], 'On stage · 0%')
        b = self.app(True)                                  # practice: nothing counts, nothing said
        b._needs_stake, b._driven = (lambda slot: False), (lambda slot: True)
        jb = b.dailies[2]['judge']
        jb.state, jb.paused, jb.gap_ms, jb.progress, jb.total_ms = 'running', False, None, 0.0, 5000
        self.assertEqual(b._overlay_state(None)[2][4], "Doesn't count · On stage · 0%")
        jb.state = 'armed'
        # (19 Nov 2026: "PRACTICE · your first run is your result" here was wrong, the user said: it says what it is)
        self.assertEqual(b._overlay_state(None)[2][4], "Driven already · this run doesn't count")

    def test_a_run_outside_the_rally_weekend_says_practice(self):
        from acr_daily import app as appmod
        a = self.app(False)
        a._needs_stake, a._driven = (lambda slot: False), (lambda slot: False)
        j = a.dailies[2]['judge']
        j.state, j.paused, j.gap_ms, j.progress, j.total_ms = 'running', False, None, 0.0, 5000
        a.dailies[2]['norally'] = True
        self.assertEqual(a._overlay_state(None)[2][4:], ("Doesn't count · DRIVE in ACR DAILY sets it up", appmod.MUTED))
        j.state, j.result = 'dnf', {'clockMs': 30000, 'resets': 0, 'reason': 'restarted'}
        self.assertEqual(a._overlay_state(None)[2][0], 'standby', 'no DNF for a practice run')
        a.dailies[2]['norally'] = False
        j.state, a.dailies[2]['rw_pre'] = 'armed', False      # on the start line, the save says: not the Rally Weekend
        with mock.patch.object(appmod, 'COMMIT_REQUIRED', True):          # (START OFFICIAL RALLY on: not pressed first)
            self.assertEqual(a._overlay_state(None)[2][4], appmod.UNCOMMITTED_LINE)
        self.assertEqual(a._overlay_state(None)[2][4], appmod.PRACTICE_LINE)    # (off: no press)
        a._committed = lambda slot: True
        self.assertEqual(a._overlay_state(None)[2][4], "Doesn't count · DRIVE in ACR DAILY sets it up")
        self.assertEqual(a._overlay_state(None)[2][0], 'ready_off')


class InRally(unittest.TestCase):
    """Only a run in the daily's Rally Weekend counts (from 0.1.5): told from the save as the stage clock starts."""

    def test_the_rally_started_on_the_dailys_stage_nothing_driven(self):
        from acr_daily.app import in_rally
        from test_rallyweekend import fake_save
        ch, cal = {'stageId': 'WelesS4HafrenSouthFullReverse'}, [(0, 'WelesS4HafrenSouthFullReverse', 43200, 'ServiceParkDefault')]
        self.assertIs(in_rally(ch, fake_save(cal, done=0)), True)                  # START RALLY pressed
        self.assertIs(in_rally(ch, fake_save(cal)), False)                         # set up by DRIVE, not started: Practice, say
        self.assertIs(in_rally(ch, fake_save(cal, done=1)), False)                 # driven already (the finish screen of it)
        self.assertIs(in_rally(ch, fake_save([(0, 'WelesS3HafrenNorthFullForward', 43200, 'ServiceParkDefault')], done=0)), False)
        self.assertIs(in_rally(ch, fake_save(cal, rally=False)), False)            # never a Rally Weekend on this PC
        self.assertIsNone(in_rally(ch, None))                                       # no save read: counts, as before
        self.assertIsNone(in_rally({}, fake_save(cal, done=0)))

class PracticeThenTheRally(unittest.TestCase):
    """A run outside the daily's Rally Weekend is practice: it is no start, so the real run after it still counts and
    the timer says so (it said "PRACTICE · your first run is your result": a driver who believed it could restart the
    run that counted, a DNF)."""

    def app(self):
        a = App.__new__(App)
        a.s, a.local_runs, a.awaiting = {'steamId': '7656'}, [], []
        a.dailies = {1: {'ch': {'id': '2026-11-15/1', 'mode': 'weekend', 'stageId': 'WelesS4HafrenSouthFullForward'},
                         'judge': mock.Mock(state='running'), 'board': {'entries': []}}}
        a._needs_stake = lambda slot: False
        a._game_save = lambda: b'save'
        a._game_results = lambda b: set()
        a._started_again = mock.Mock()
        return a

    def start(self, a, in_rally):
        # (the PRACTICE_CHECK machinery alone: START OFFICIAL RALLY not asked for, CommitToOfficialRally has that)
        with mock.patch('acr_daily.app.PRACTICE_CHECK', True), mock.patch('acr_daily.app.COMMIT_REQUIRED', False), \
                mock.patch('acr_daily.app.in_rally', return_value=in_rally), \
                mock.patch('acr_daily.app.steam_account', return_value='7656'), mock.patch('acr_daily.app.waiting.note'):
            a.dailies[1]['judge'].state = 'running'          # (the judge has just said 'start')
            a._daily_started(1, a.dailies[1])
        return a.dailies[1]

    def test_the_rally_after_a_practice_run_counts(self):
        a = self.app()
        d = self.start(a, False)                             # Practice, or Single Rally Stage
        self.assertTrue(d['norally'])
        d['judge'].state = 'finished'
        a.awaiting.append({'kind': 'daily', 'slot': 1, 'practice': True,      # (its result waited for, just in case)
                           'result': {'challengeId': '2026-11-15/1', 'startedAt': 1.0}})
        d = self.start(a, True)                              # then START RALLY: the run that counts
        self.assertFalse(d['norally'])
        self.assertFalse(d['practice'], 'the first run in the Rally Weekend is the one that counts')
        d['judge'].state = 'dnf'
        d = self.start(a, True)                              # a restart of it: that one is practice
        self.assertTrue(d['practice'])

    def test_with_the_check_off_every_run_counts_from_its_start(self):
        """PRACTICE_CHECK off (the default): the save at the start says "not in the Rally Weekend" for a real START RALLY
        run too (15 Nov 2026, report #175), so nothing is judged practice from it: the first start counts, as up to
        0.1.5, and the wager daily's run is live on the map (the server takes no run of it it didn't see start)."""
        from acr_daily import app as appmod
        self.assertFalse(appmod.PRACTICE_CHECK)
        a = self.app()
        d = a.dailies[1]
        d['committed'] = {'date': d['ch'].get('date')}      # (START OFFICIAL RALLY pressed)
        with mock.patch('acr_daily.app.in_rally', return_value=False), \
                mock.patch('acr_daily.app.steam_account', return_value='7656'), mock.patch('acr_daily.app.waiting.note') as note:
            a._daily_started(1, d)
        self.assertFalse(d['norally'])
        self.assertFalse(d['practice'])
        self.assertIn('not used', note.call_args_list[0].args[0])

    def test_a_daily_driven_in_its_rally_weekend_stays_driven(self):
        a = self.app()
        self.assertFalse(self.start(a, True)['practice'])
        self.assertTrue(self.start(a, False)['practice'])    # (a practice run after it: practice either way)
        self.assertTrue(self.start(a, None)['practice'])


class NoButtonToPress(unittest.TestCase):
    """From 0.1.5.48 (COMMIT_REQUIRED off): no START OFFICIAL RALLY. The first run counts from its start; the start line
    says once what makes it count: Rally Weekend only, and a restart or quitting is a DNF whatever the mode."""

    def test_off(self):
        self.assertFalse(app_mod.COMMIT_REQUIRED)
        self.assertTrue(app_mod.RULES_LOUD)                       # (the rules still said loudly)
        self.assertNotIn('START OFFICIAL RALLY', app_mod.RULES_BANNER + app_mod.RULES_BANNER_SUB)
        self.assertIn('Your first run counts', app_mod.intro_steps()[-1])
        self.assertFalse(any('START OFFICIAL RALLY' in s for s in app_mod.intro_steps()))

    def test_no_card_one_warning_on_the_start_line(self):
        a = CommitToOfficialRally.app(self)
        a.overlay, a.root, a.drive_target = None, mock.Mock(), 'daily'
        a._driven = lambda slot: False
        with mock.patch('acr_daily.app.nextcard.NextCard') as card:
            self.assertIsNone(a.commit_offer(1))
        card.assert_not_called()
        j = a.dailies[1]['judge']
        j.state = 'armed'
        self.assertEqual(a._rules_alert(), (app_mod.START_HEAD_WEEKEND, app_mod.START_WEEKEND, 'warn'))
        self.assertEqual(app_mod.START_HEAD_WEEKEND, 'THIS RUN COUNTS')
        self.assertEqual(app_mod.START_WEEKEND[-1], 'Restart or quit is a DNF')

    def test_a_run_counts_from_its_start(self):
        a = CommitToOfficialRally.app(self)
        d = CommitToOfficialRally.start(self, a)
        self.assertFalse(d['norally'])                            # (nothing to press: not practice)
        self.assertIsNone(d['practice_why'])

    def test_the_game_mod_tells_the_mode_another_mode_is_practice(self):
        """With the game mod running it says the mode (its race event, main.lua race_mode): a run in another mode is
        practice (ignored: no DNF for a restart); the Rally Weekend's counts; can't be told: it counts, as without."""
        for mode, practice in (('single', True), ('practice', True), ('timeattack', True), ('other', True),
                               ('weekend', False), (None, False)):
            a = CommitToOfficialRally.app(self)
            a._mod_pulse = mock.Mock()
            a._mod_pulse.mode.return_value = mode
            a._mod_pulse.settings.return_value = None             # (the race's settings not told: an older mod)
            d = CommitToOfficialRally.start(self, a)
            self.assertEqual((d['norally'], d['practice_why']), (practice, 'rally' if practice else None), mode)

    @mock.patch.object(app_mod, 'CONFIRM_S', 0)       # (as read for a while already: settings_judged)
    def test_settings_changed_in_the_game_said_on_the_start_line_and_not_counted(self):
        """The game mod reads the race's settings as the game runs them (main.lua read_settings): changed in the game's
        own menu before START RALLY (damage off for a daily with damage), the start line says so in red and that run
        doesn't count (no DNF, nothing sent); as the daily's: it counts. (19 Nov 2026: before, only the save after
        the stage told it.)"""
        daily = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0,
                 'tyres': 2}                                       # (the probed daily, as the app's RULES make it)
        for got, changed in ((daily, []), (dict(daily, damage=0), ['damage']),
                             (dict(daily, intensity=3, wear=3, failures=3), ['damage intensity', 'wear', 'mechanical failures']),
                             (dict(daily, respawn=2, penalty=2), ['manual respawn', 'penalties']),
                             (dict(daily, tyres=1), []),                    # (tyre damage: no daily's rule)
                             (dict(daily, hardcore=1), ['Hardcore Mode']),  # (off for a daily: the app writes it off)
                             (None, None)):                                 # (not told: an older mod)
            a = CommitToOfficialRally.app(self)
            a._mod_pulse = mock.Mock()
            a._mod_pulse.mode.return_value = 'weekend'
            a._mod_pulse.settings.return_value = got
            self.assertEqual(a.settings_changed(None), changed, got)
            d = CommitToOfficialRally.start(self, a)
            self.assertEqual((d['norally'], d['practice_why']), (bool(changed), 'settings' if changed else None), got)
        a = CommitToOfficialRally.app(self)                        # on the start line, before the run
        a.drive_target, a._driven = 'daily', (lambda slot: False)
        a.dailies[1]['judge'].state = 'armed'
        a.dailies[1]['rw_pre'], a.dailies[1]['changed_pre'] = True, ['damage', 'wear']
        head, points, kind, rows = a._rules_alert()
        self.assertEqual((head, kind), ("THIS RUN WON'T COUNT", 'stop'))
        self.assertEqual(rows, ())                                   # (no settings read here: the points say what)
        self.assertEqual(points, ('Changed in the game: damage, wear', app_mod.CHECK_FIX_SETTINGS))
        # the pre-start check: a row for each, what the game runs and what it must be, read as the game runs it now
        daily_ = dict(daily, damage=0, wear=3)
        a._mod_pulse = mock.Mock(settings=lambda: daily_, aids=lambda: None, dash=lambda: None)
        head, points, kind, rows = a._rules_alert()
        self.assertEqual(rows, (('damage', 'Off', 'On'), ('wear', 'Realistic', 'Light')))
        daily_.update(wear=1)                                       # (put right: its row goes)
        self.assertEqual(a._rules_alert()[3], (('damage', 'Off', 'On'),))
        a._league_overlay_state = a._tt_overlay_state = lambda f: None
        a.active, a.recorder, a.net_msg = 1, None, ''                 # (the timer's daily: SS1)
        a.dailies[1]['ch']['slot'] = 1
        a.dailies[1]['judge'].message = 'READY'
        with mock.patch.object(app_mod, 'COMMIT_REQUIRED', False):
            self.assertEqual(a._overlay_state(None)[2][0::4], ('ready_off', app_mod.SETTINGS_LINE))

    def test_aids_an_event_forbids_said_with_their_own_fix(self):
        """Driving aids on that the event forbids: the player's own settings (DRIVE can't set them): the note says to
        switch them off in the game; a setting changed too: both, and DRIVE again."""
        head, points, kind, rows = App.problems_alert(['ABS', 'traction control'])
        self.assertEqual((head, kind, rows), ("THIS RUN WON'T COUNT", 'stop', ()))
        self.assertEqual(points, ('Not allowed here: ABS, traction control',
                                  app_mod.CHECK_FIX_ABS_TC))
        # (the start assist named in the fix only when it is one of them)
        self.assertEqual(App.problems_alert(['starting handbrake assist'])[1][-1], app_mod.CHECK_FIX_AIDS)
        head, points, _k, _r = App.problems_alert(['damage', 'ABS'], dnf=True)
        self.assertEqual(head, 'THIS RUN WILL BE A DNF')
        self.assertEqual(len(points), 3)
        # with the pre-start check's rows: they say what, the points only how
        rows = (('damage', 'Off', 'On'), ('ABS', 'On', 'Off'))
        head, points, _k, got = App.problems_alert(['damage', 'ABS'], rows)
        self.assertEqual((got, points), (rows, (app_mod.CHECK_FIX_SETTINGS, app_mod.CHECK_FIX_ABS_TC)))
        self.assertEqual(App.problems_line(['ABS'])[0], "Doesn't count · driving aids not allowed")
        self.assertEqual(App.problems_line(['wear', 'ABS'])[0], app_mod.SETTINGS_LINE)
        self.assertIn('Driving Assists', App.problems_hint('SS2', ['ABS']))
        self.assertIn('DRIVE in ACR Daily', App.problems_hint('TT1', ['wear']))

    def test_during_the_stage_only_what_the_event_doesnt_allow_is_a_dnf(self):
        """Rule of thumb (19 Nov 2026): during a stage, switching to what the event doesn't allow is a DNF; a change it
        allows is fine ("If event allows assists and on the way I disallow assists, it's fine. That's common sense")."""
        from acr_daily.judge import Judge
        a = App.__new__(App)
        settings = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0,
                    'tyres': 2}
        aids, dash = {'gearbox': 0, 'abs': 0, 'tc': 0, 'handbrake': 0, 'clutch': 1}, {'abs': 0, 'tc': 0, 'gearbox': 0,
                                                                                         'clutch': 1}
        a._mod_pulse = mock.Mock(settings=lambda: settings, aids=lambda: aids, dash=lambda: dash)
        route = {'id': 'x', 'track': 'T', 'car': 'C', 'route': [[0, 0], [0, 100], [0, 200]]}
        with mock.patch('acr_daily.app.waiting.note'), mock.patch.object(app_mod, 'CONFIRM_S', 0):
            for rules, change, dnf in ((None, {'tc': 1}, False),               # aids left to each driver: TC on, fine
                                       ({'assists': 'off'}, {'abs': 0}, False),  # off, and switched off again: fine
                                       ({'assists': 'off'}, {'tc': 1}, True),    # TC on where the event forbids it
                                       (None, {'damage': 0}, True)):             # the daily's damage switched off
                j, holder = Judge(route, clock=lambda: 0.0), {}
                aids.update(abs=0, tc=0), dash.update(abs=0, tc=0), settings.update(damage=1)
                self.assertEqual(a._watch_run(holder, j, ['start'], rules), [])
                j.state = 'running'
                self.assertEqual(a._watch_run(holder, j, [], rules), [])           # (as the event allows)
                for k, v in change.items():
                    (settings if k == 'damage' else dash)[k] = v
                self.assertEqual(a._watch_run(holder, j, [], rules), ['dnf'] if dnf else [], (rules, change))
                self.assertEqual(j.state, 'dnf' if dnf else 'running')
        self.assertIn('damage changed during the stage: not as the event allows', j.result['reason'])
        self.assertEqual(a._watch_run(holder, j, [], None), [])                    # (once)

    def test_a_reading_of_a_moment_is_no_dnf(self):
        """Rally Madeira Legend SS7 (25 Nov 2026): a stage restarted, the race read as all Off, a DNF the stewards
        cancelled. A decision takes only what the game has said CONFIRM_S on end; a reading no Rally Weekend can have
        (penalties Off) is none at all."""
        a = App.__new__(App)
        settings = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0,
                    'tyres': 2}
        a._mod_pulse = mock.Mock(settings=lambda: settings, aids=lambda: None, dash=lambda: None)
        t = [100.0]
        with mock.patch.object(app_mod.time, 'monotonic', lambda: t[0]):
            self.assertEqual(a.settings_judged(None), [])
            settings.update(damage=0)
            self.assertEqual(a.settings_changed(None), ['damage'])            # (the start line's check: at once)
            self.assertEqual(a.settings_judged(None), [])                     # (a decision: not yet)
            t[0] += app_mod.CONFIRM_S
            self.assertEqual(a.settings_judged(None), ['damage'])
            settings.update(damage=1, wear=3)                                 # (another change: its own wait)
            self.assertEqual(a.settings_judged(None), [])
            settings.update(damage=0, intensity=0, wear=0, penalty=0)         # (as read after the restart)
            self.assertIsNone(a.settings_changed(None))
            t[0] += 10
            self.assertIsNone(a.settings_judged(None))
            self.assertEqual(a.check_rows(None), [])

    def test_what_the_mod_holds_of_the_drivers_aids(self):
        """An event without driving aids, a ranked session's Complete start (the user, 28 Dec 2026): the game mod holds the
        driver's own Driving Assists so (aids.lua). In the game's menus too only for a ranked session being driven (any start on
        its stages counts); the event last set up, for a game started with it in its save."""
        a = App.__new__(App)
        ranked = {'kind': 'live', 'rules': {'assists': 'any', 'start': 'complete'}}
        a.drive_target, a.league_run = 'league', {'ev': ranked}
        self.assertEqual((a.aids_followed(), a.aids_set_up()), ({'start': 1},) * 2)
        a.league_run = {'ev': dict(ranked, rules={'assists': 'off', 'start': 'complete'})}         # (the World Rally Series)
        self.assertEqual(a.aids_followed(), {'abs': 0, 'tc': 0, 'start': 1})
        a.league_run['over'] = True
        self.assertEqual((a.aids_followed(), a.aids_set_up()), (None, None))
        a.league_run = {'ev': {'rules': {'assists': 'off'}}}                                        # (any other event: by its DRIVE)
        self.assertEqual((a.aids_followed(), a.aids_set_up()), (None, {'abs': 0, 'tc': 0}))
        a.league_run = None
        self.assertEqual((a.aids_followed(), a.aids_set_up()), (None, None))
        a.drive_target, a.active, a.dailies = 'daily', 1, {1: {'ch': {'weekend': {'assists': 'off'}}}, 2: {'ch': None}}
        self.assertEqual((a.aids_followed(), a.aids_set_up()), (None, {'abs': 0, 'tc': 0}))
        a.active = 2
        self.assertIsNone(a.aids_set_up())
        a.drive_target, a.tt_active = 'tt', None                              # (no stage driven yet)
        self.assertIsNone(a.aids_set_up())

    def test_a_quick_start_in_a_ranked_session(self):
        """The game set to the Quick start where the Complete one is asked: wrong before the start, as changed settings are (the
        car is put on the stage with it, so only DRIVE or CONTINUE again helps); once the clock runs it is behind the run."""
        a = App.__new__(App)
        rules = {'assists': 'any', 'start': 'complete'}
        good = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0, 'tyres': 2}
        aids = {'gearbox': 0, 'abs': 1, 'tc': 1, 'handbrake': 1, 'clutch': 1, 'start': 0}
        pulse = mock.Mock(alive=lambda: True, settings=lambda: good, aids=lambda: aids, dash=lambda: None, camera=lambda: None)
        a._pulse = lambda: pulse
        self.assertEqual(a.settings_changed(rules), ['start sequence'])
        self.assertEqual(a.settings_changed({'assists': 'any'}), [])
        rows = a.check_rows(rules)
        self.assertEqual(len(rows), 1)
        head, points, _stop, shown = a.problems_alert(['start sequence'], rows, dnf=True)
        self.assertEqual((head, points, shown), (app_mod.CHECK_HEAD_DNF, (app_mod.CHECK_FIX_SETTINGS,), tuple(rows)))
        t = [100.0]
        j = mock.Mock(state='running')
        holder = {'watch': True}
        with mock.patch.object(app_mod.time, 'monotonic', side_effect=lambda: t[0]):
            for _i in range(3):
                t[0] += 10
                self.assertEqual(a._watch_rules(holder, j, [], rules), [])
        j.fail.assert_not_called()
        aids['start'] = 1
        self.assertEqual((a.settings_changed(rules), a.check_rows(rules)), ([], []))

    def test_the_pre_start_check_goes_into_the_game(self):
        """The note drawn by the game (ingamehud.note) carries the check's rows: what, now, must be."""
        from acr_daily import ingamehud
        ov = {'alert': {'head': 'THIS RUN WILL BE A DNF', 'head_fg': '#FFFFFF', 'bg': '#FF4655', 'fg': '#FFFFFF',
                        'dot_fg': '#FFFFFF', 'bar': None, 'lines': [app_mod.CHECK_FIX_SETTINGS],
                        'checks': [['damage intensity', 'Light', 'Realistic']], 'check_title': app_mod.CHECK_TITLE}}
        n = ingamehud.note(ov)
        self.assertEqual(n['check'], ['damage intensity\tLight\tRealistic'])
        self.assertEqual(n['check_title'], app_mod.CHECK_TITLE)
        self.assertNotIn('check', ingamehud.note(dict(ov, alert=dict(ov['alert'], checks=[]))))

    def test_a_league_stages_start_line_says_the_rules(self):
        """A league stage's start line: what's wrong in the game in red; else that a change during it is a DNF (not on
        a ranked session: its start board says its rules)."""
        a = App.__new__(App)
        j = mock.Mock(state='armed', approaching=False)
        a.league_run = {'ev': {'rules': {'assists': 'off'}}, 'judge': j}
        a.settings_changed = lambda rules: ['ABS']
        a.check_rows = lambda rules: [('ABS', 'On', 'Off')]
        self.assertEqual(a._league_rules_alert(), ("THIS RUN WON'T COUNT", (app_mod.CHECK_FIX_ABS_TC,), 'stop',
                                                   (('ABS', 'On', 'Off'),)))
        a.league_run.update(no=2)                                   # (a later stage of an entry: the entry would end)
        a.league_run['ev']['entry'] = {'status': 'running', 'done': 2}
        self.assertEqual(a._league_rules_alert()[0], 'THIS RUN WILL BE A DNF')
        a.league_run['ev'].pop('entry')
        a.settings_changed = lambda rules: []
        # (all as it must be: the conditions named, so the driver knows what a change would cost)
        # (only what can still change there: the game's pause menu offers driving assists, never its race settings)
        ok = ('Checked: ABS Off · traction control Off · starting handbrake assist, '
              'gearbox and clutch assist allowed')   # (each one checked named: the user, 2 Dec 2026)
        self.assertEqual(a._league_rules_alert(), (app_mod.STAGE_HEAD, (ok,) + app_mod.STAGE_RULES, 'warn'))
        a.league_run['ev']['rules'] = {'hardcore': True}
        self.assertEqual(a._league_rules_alert()[1][0], 'Checked: driving aids allowed')
        a.league_run['ev']['rules'] = {'damage': False, 'assists': 'off'}
        self.assertEqual(a._league_rules_alert()[1][0], ok)
        a.league_run['ev']['rules'] = {'assists': 'off', 'startAssist': True}    # (REMIX: only ABS and TC off)
        self.assertEqual(a._league_rules_alert()[1][0], 'Checked: ABS Off · traction control Off · '
                         'starting handbrake assist, gearbox and clutch assist allowed')
        a.league_run['ev']['rules'] = {'damageIntensity': 'nonsense'}     # (rules it can't read: the plain line)
        self.assertEqual(a._league_rules_alert()[1][0], app_mod.CHECK_OK)
        a.league_run['ev']['rules'] = {'assists': 'off'}
        a.settings_changed = lambda rules: None                     # (can't be told: no check said done)
        self.assertEqual(a._league_rules_alert(), (app_mod.STAGE_HEAD, app_mod.STAGE_RULES, 'warn'))
        self.assertEqual(app_mod.STAGE_RULES[0], "Switching on a driving aid that isn't allowed is a DNF")
        a.league_run['ev']['kind'] = 'live'
        self.assertIsNone(a._league_rules_alert())
        j.state = 'running'
        self.assertIsNone(a._league_rules_alert())
        a.drive_target = 'league'
        j.state = 'armed'
        a.league_run['ev'].pop('kind')
        self.assertEqual(a._rules_alert()[0], app_mod.STAGE_HEAD)

    def test_the_start_line_says_what_the_mode_is(self):
        a = CommitToOfficialRally.app(self)
        a.drive_target, a._driven = 'daily', (lambda slot: False)
        a.dailies[1]['judge'].state = 'armed'
        a.dailies[1]['rw_pre'] = True                             # (the game mod: its Rally Weekend)
        self.assertEqual(a._rules_alert(), (app_mod.START_HEAD_COMMITTED, app_mod.START_COMMITTED[1:], 'warn'))
        a.dailies[1]['rw_pre'] = False                            # (another mode: it won't count)
        self.assertEqual(a._rules_alert(), (app_mod.START_HEAD_NORALLY, app_mod.START_NORALLY, 'stop'))
        a.dailies[1]['rw_pre'] = None                             # (can't be told)
        self.assertEqual(a._rules_alert()[0], app_mod.START_HEAD_WEEKEND)

    def test_save_your_time_says_where(self):
        self.assertEqual(app_mod.OFFICIAL_ALERT, ("Go on from the game's results screen",
                                                  'Restarting or quitting on the results screen loses your time'))
        self.assertFalse(any(' there ' in s for s in app_mod.OFFICIAL_ALERT))


class CommitToOfficialRally(unittest.TestCase):
    """START OFFICIAL RALLY (COMMIT_REQUIRED, the 0.1.5.x test builds up to 0.1.5.47; off since, still in the code): a
    daily counts only from a run the driver commits to, pressed before its stage clock starts. Not pressed, or pressed
    once the clock runs: practice, ignored."""

    def setUp(self):
        p = mock.patch.object(app_mod, 'COMMIT_REQUIRED', True)
        p.start()
        self.addCleanup(p.stop)

    def app(self):
        a = App.__new__(App)
        a.s, a.local_runs, a.awaiting, a.sub_l = {'steamId': '7656'}, [], [], mock.Mock()
        a.dailies = {1: {'ch': {'id': '2026-11-15/1', 'date': '2026-11-15', 'mode': 'weekend', 'track': 'Alsace Obersteigen',
                                'car': 'Peugeot 208 Rally4', 'stageId': 'AlsaceS4SaverneShort1Forward'},
                         'judge': mock.Mock(state='waiting', approaching=False), 'board': {'entries': []}}}
        a._needs_stake = lambda slot: False
        a._game_save = lambda: b'save'
        a._game_results = lambda b: set()
        a._started_again = mock.Mock()
        return a

    def start(self, a):
        with mock.patch('acr_daily.app.steam_account', return_value='7656'), mock.patch('acr_daily.app.waiting.note'):
            a.dailies[1]['judge'].state = 'running'
            a._daily_started(1, a.dailies[1])
        return a.dailies[1]

    def test_not_pressed_practice_ignored(self):
        from acr_daily import app as appmod
        self.assertTrue(appmod.COMMIT_REQUIRED)
        a = self.app()
        d = self.start(a)
        self.assertTrue(d['norally'])
        self.assertEqual(d['practice_why'], 'uncommitted')
        self.assertFalse(d['practice'], 'an ignored run is no start: the official one is still to come')

    def test_pressed_the_next_run_counts_and_uses_it_up(self):
        a = self.app()
        with mock.patch('acr_daily.app.waiting.note'):
            self.assertTrue(a.commit(1))
        self.assertTrue(a._committed(1))
        d = self.start(a)
        self.assertFalse(d['norally'])
        self.assertIsNone(d['committed'])
        d['judge'].state = 'dnf'                               # a restart: the next one is practice (driven now)
        self.assertFalse(a.commit(1), 'driven: nothing to commit to')

    def test_too_late_once_the_clock_runs(self):
        a = self.app()
        a.dailies[1]['judge'].state = 'running'
        self.assertFalse(a.commit(1))
        self.assertFalse(a._committed(1))
        self.assertIn('Too late', a.sub_l.configure.call_args.kwargs['text'])

    def test_yesterdays_press_is_no_press_today(self):
        a = self.app()
        a.dailies[1]['committed'] = {'date': '2026-11-14'}
        self.assertFalse(a._committed(1))
        self.assertEqual(self.start(a)['practice_why'], 'uncommitted')

    def test_the_card_offered_until_pressed_or_driven(self):
        a = self.app()
        a.overlay, a.root = None, mock.Mock()
        with mock.patch('acr_daily.app.nextcard.NextCard') as card:
            card.return_value.alive = False
            self.assertIsNotNone(a.commit_offer(1))
            self.assertEqual(card.call_args.args[5], 'START OFFICIAL RALLY  ›')
            self.assertIsNone(card.call_args.kwargs['close_s'], 'up until a button is clicked')
            a.dailies[1]['committed'] = {'date': '2026-11-15'}
            card.reset_mock()
            self.assertIsNone(a.commit_offer(1))
            card.assert_not_called()

    def test_the_card_screams_the_two_rules(self):
        """(RULES_LOUD) The commit card: a red banner, the rules in white, the title in red."""
        a = self.app()
        a.overlay, a.root = None, mock.Mock()
        with mock.patch('acr_daily.app.nextcard.NextCard') as card:
            card.return_value.alive = False
            a.commit_offer(1)
        kw = card.call_args.kwargs
        self.assertEqual((kw['banner'], kw['note'], kw['loud']), (app_mod.COMMIT_BANNER, app_mod.COMMIT_RULES, True))
        self.assertIn('RALLY WEEKEND MODE', kw['banner'])
        self.assertIn("Single Rally Stage don't count", kw['note'])
        with mock.patch('acr_daily.app.waiting.note'):
            a.commit(1)
        self.assertIn('SS1 will count. Start it in Rally Weekend mode', a.sub_l.configure.call_args.kwargs['text'])

    def test_drive_says_the_rules_once_on_the_commit_card(self):
        """(RULES_LOUD) DRIVE on a Rally Weekend daily not committed or driven: no warning box before the game starts and
        no rules in the status line: the commit card says them, with its button (they were said six times on a first
        DRIVE: a UI review, Nov 2026). The status line says the way in the game."""
        a = self.app()
        a._driven, a._drive_wait, a._waiting_text = (lambda slot: False), None, (lambda: None)
        a.community_missing = lambda ch, label: False
        a._league_before_daily, a._driving = (lambda: True), (lambda: True)
        a._tt_running = lambda: False
        order = []
        with mock.patch('acr_daily.app.messagebox.showwarning', side_effect=lambda *x: order.append('rules')), \
                mock.patch('acr_daily.app.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.app.messagebox.askyesno', side_effect=lambda *x: order.append('ends') and False):
            a.drive_click(1)
        self.assertEqual(order, ['ends'])                       # (a practice stage is on: only that is asked)
        self.assertFalse(hasattr(app_mod, 'RULES_WARNING'))
        with mock.patch('acr_daily.app.rallyweekend.write_daily'), mock.patch('acr_daily.app.saveslot.launch_game'), \
                mock.patch.object(App, 'commit_offer') as offer, mock.patch.object(App, '_show_active'), \
                mock.patch.object(App, '_league_park_for_daily', return_value=True):   # (not the PC's real save: a rally
            a._setup_and_launch(1)                                                   # in progress there asked, and waited)
        said = a.sub_l.configure.call_args.kwargs['text']
        self.assertIn('Rally Weekend › START RALLY', said)
        self.assertNotIn(app_mod.COMMIT_NOTE, said)
        offer.assert_called_once_with(1)

    def test_the_first_steps_say_the_rule(self):
        """The first start's steps say START OFFICIAL RALLY, and never that the first run counts (with
        COMMIT_REQUIRED): they sat under the red banner saying otherwise."""
        steps = app_mod.intro_steps()
        self.assertTrue(any('START OFFICIAL RALLY' in s for s in steps))
        self.assertFalse(any('first run counts' in s for s in steps))
        with mock.patch.object(app_mod, 'COMMIT_REQUIRED', False):
            self.assertIn('Your first run counts', app_mod.intro_steps()[-1])

    def test_the_timer_window_screams_on_the_start_line(self):
        """(RULES_LOUD) On a Rally Weekend daily's start line, not driven yet: red until START OFFICIAL RALLY is pressed,
        then orange (Rally Weekend only); nothing once it is driven, nor while following a league event."""
        a = self.app()
        a.drive_target = 'daily'
        driven = []
        a._driven = lambda slot: bool(driven)
        j = a.dailies[1]['judge']
        self.assertIsNone(a._rules_alert())                       # (not on its start line)
        j.state = 'armed'
        self.assertEqual(a._rules_alert(), (app_mod.START_HEAD_UNCOMMITTED, app_mod.START_UNCOMMITTED, 'stop'))
        a.dailies[1]['committed'] = {'date': '2026-11-15'}
        self.assertEqual(a._rules_alert(), (app_mod.START_HEAD_COMMITTED, app_mod.START_COMMITTED, 'warn'))
        a.dailies[1]['rw_pre'] = False                            # (the save says: another mode)
        self.assertEqual(a._rules_alert()[::2], (app_mod.START_HEAD_NORALLY, 'stop'))
        a.dailies[1]['rw_pre'] = None
        a.drive_target = 'league'
        self.assertIsNone(a._rules_alert())
        a.drive_target = 'daily'
        driven.append(1)
        self.assertIsNone(a._rules_alert())
        a.overlay, a._saved_at, a._saving = mock.Mock(), None, lambda: None
        driven.clear()
        a._render_saving()
        self.assertEqual(a.overlay.set_alert.call_args.args[0], app_mod.START_HEAD_COMMITTED)

    def test_after_start_official_rally_a_restart_or_quitting_is_a_dnf(self):
        """Committed, a restart or quitting is a DNF whatever the mode; only a finish without the game's time is ignored
        (OfficialResult: sent as 'void')."""
        from acr_daily.i18n import said
        a = self.app()
        a.on_result, a._await_official = mock.Mock(), mock.Mock()
        for why in ('restarted', 'left the stage'):
            r = {'status': 'dnf', 'reason': said(why), 'clockMs': 50869, 'startedAt': 1000.0}
            a._daily_ended(1, a.dailies[1], 'dnf', r)
            self.assertEqual(a.on_result.call_args.args[0]['status'], 'dnf')
        a._await_official.assert_not_called()
        a._daily_ended(1, a.dailies[1], 'finished', {'status': 'finished', 'clockMs': 203284})
        a._await_official.assert_called_once()                 # (the game's time, or none: ignored)

    def test_the_timer_on_the_start_line(self):
        from acr_daily import app as appmod
        a = self.app()
        a.active, a.recorder, a.net_msg = 1, None, ''
        a._league_overlay_state = a._tt_overlay_state = lambda f: None
        a._driven = lambda slot: False
        j = a.dailies[1]['judge']
        j.state, j.message = 'armed', ''
        self.assertEqual(a._overlay_state(None)[2][4], appmod.UNCOMMITTED_LINE)
        self.assertEqual(a._overlay_state(None)[2][0], 'ready_off')       # (READY in grey: it won't count)
        a.dailies[1]['committed'] = {'date': '2026-11-15'}
        self.assertEqual(a._overlay_state(None)[2][4], appmod.COUNTS_LINE)
        self.assertEqual(a._overlay_state(None)[2][0], 'ready')           # (in green: this one counts)
        j.state, j.total_ms, j.resets, j.gap_ms, j.paused, j.progress = 'running', 4000, 0, None, False, 0.01
        self.assertEqual(a._overlay_state(None)[2][0], 'live')
        a.dailies[1].update(norally=True, practice_why='uncommitted')
        self.assertEqual(a._overlay_state(None)[2][0], 'live_off')        # (grey: practice)
        self.assertNotIn('LIVE', appmod.STATUS['live_off'][0])             # (and it says so: no ● LIVE on it)

    def test_the_timer_says_why_a_run_did_not_count(self):
        from acr_daily import app as appmod
        a = self.app()
        a.active, a.recorder, a.net_msg = 1, None, ''
        a._league_overlay_state = a._tt_overlay_state = lambda f: None
        j = a.dailies[1]['judge']
        j.state, j.message, j.result, j.total_ms, j.resets = 'finished', '', {'clockMs': 203284}, 203284, 0
        a.dailies[1].update(norally=True, practice_why='void', void_line="DIDN'T COUNT: the game closed")
        st = a._overlay_state(None)[2]
        self.assertEqual((st[0], st[4], st[5]), ('standby', "DIDN'T COUNT: the game closed", appmod.BAD))
        a.dailies[1]['practice_why'] = 'rally'
        self.assertEqual(a._overlay_state(None)[2][4], appmod.PRACTICE_LINE)


class SetUpChangedInTheGame(unittest.TestCase):
    """The game's result of a daily or a time trial stage counts only if the save still holds what DRIVE wrote
    (app._official_found, leagues.daily_changed): its weather, hour, track conditions, time speed and rules."""

    def app(self, changed):
        a = App.__new__(App)
        a.sub_l, a.awaiting = mock.Mock(), []
        a._official_in = mock.Mock()
        p = mock.patch('acr_daily.app.leagues.daily_changed', return_value=changed)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.app.rallyweekend.read_weekend', return_value={})
        p.start()
        self.addCleanup(p.stop)
        return a

    def test_as_set_up_it_counts(self):
        a = self.app([])
        item, o = {'id': 'daily:x', 'kind': 'daily', 'slot': 1}, {'time': 100.0}
        a._official_found(item, o, b'save')
        a._official_in.assert_called_once_with(item, o)

    def test_a_daily_changed_is_ignored_saying_what_not_a_dnf(self):
        a = self.app(['weather', 'track conditions'])
        a._void_daily = mock.Mock()
        item = {'id': 'daily:x', 'kind': 'daily', 'slot': 1}
        a.awaiting = [item]
        with mock.patch('acr_daily.app.waiting.note'), mock.patch('acr_daily.app.waiting.remove'), \
                mock.patch('acr_daily.app.settings.DIR', tempfile.mkdtemp()):
            a._official_found(item, {'time': 100.0}, b'save')  # (the first save: the next one decides)
            a._void_daily.assert_not_called()
            self.assertEqual(a.awaiting, [item])
            a._official_found(item, {'time': 100.0}, b'save')  # (the next one says it too)
        a._official_in.assert_not_called()                    # (no DNF)
        args, kw = a._void_daily.call_args
        self.assertIs(args[0], item)
        self.assertEqual(str(args[1]), "the daily's weather, track conditions changed in the game")
        self.assertTrue(kw['changed'])
        self.assertEqual(a.awaiting, [])

    def test_ignored_the_daily_stays_open_and_it_says_why(self):
        a = App.__new__(App)
        a.sub_l, a._notify = mock.Mock(), mock.Mock()
        a.api = mock.Mock(configured=False)
        r = {'challengeId': 'c1', 'startedAt': 5}
        a.dailies = {1: {'ch': {'id': 'c1'}, 'judge': None}}
        with mock.patch('acr_daily.app.waiting.note'), mock.patch('acr_daily.app.__version__', '0.2.34.1'):   # (a test build)
            a._void_daily({'id': 'daily:x', 'slot': 1, 'result': r}, "the daily's weather changed in the game", changed=True)
        self.assertEqual(a._notify.call_args.args[:2], (False, "Didn't count"))
        said = a.sub_l.configure.call_args.kwargs['text']
        self.assertIn("SS1 didn't count: the daily's weather changed in the game. DRIVE it again from ACR DAILY, without "
                      "changing it in the game's menu.", said)
        d = a.dailies[1]
        self.assertEqual((d['started_once'], d['voided'], d['practice_why']), (False, True, 'void'))   # (still open)
        self.assertEqual(d['void_line'], "DIDN'T COUNT: the daily's weather changed in the game")   # (on the timer)

    def test_a_time_trial_run_changed_is_not_counted(self):
        a = self.app(['start times'])
        item = {'id': 'tt:x', 'kind': 'tt', 'slot': 2}
        a.awaiting = [item]
        with mock.patch('acr_daily.app.waiting.note'), mock.patch('acr_daily.app.waiting.remove'), \
                mock.patch('acr_daily.app.settings.DIR', tempfile.mkdtemp()):
            a._official_found(item, {'time': 100.0}, b'save')
            a._official_found(item, {'time': 100.0}, b'save')
        a._official_in.assert_not_called()
        self.assertEqual(a.awaiting, [])
        self.assertIn('TT2: not counted', a.sub_l.configure.call_args.kwargs['text'])

    def test_the_first_save_changed_the_next_not_it_counts(self):
        # (the game's save as its results screen comes up said "stages" for a run set up in the running game, the one
        # as it is left held the set-up exactly: 20 Nov 2026, TT2)
        a = self.app(['stages'])
        item, o = {'id': 'tt:x', 'kind': 'tt', 'slot': 2}, {'time': 100.0}
        a.awaiting = [item]
        keep = tempfile.mkdtemp()
        with mock.patch('acr_daily.app.waiting.note'), mock.patch('acr_daily.app.waiting.remove'), \
                mock.patch('acr_daily.app.settings.DIR', keep):
            a._official_found(item, o, b'first save')
            self.assertEqual(a.awaiting, [item])
            self.assertLessEqual(item['until'], time.time() + 91)
            with mock.patch('acr_daily.app.leagues.daily_changed', return_value=[]):
                a._official_found(item, o, b'next save')
        a._official_in.assert_called_once_with(item, o)
        kept = os.listdir(os.path.join(keep, 'logs'))           # (the first save kept, to see why)
        self.assertEqual(len(kept), 1)
        with open(os.path.join(keep, 'logs', kept[0]), 'rb') as fh:
            self.assertEqual(fh.read(), b'first save')


class CancelDrive(unittest.TestCase):
    """DRIVE with the game open waits for the game to close; the same button then reads CANCEL and goes back."""

    def app(self):
        a = App.__new__(App)
        a.root = mock.Mock()
        a.root.after.return_value = 'job-1'
        a.cards = {1: {'drive': mock.Mock()}, 2: {'drive': mock.Mock()}}
        a.sub_l = mock.Mock()
        a.dailies = {1: {'ch': {'track': 'Alsace Forêt', 'car': 'Hyundai i20 N Rally2'}},
                     2: {'ch': {'track': 'Wales Severn', 'car': 'VW Polo GTI R5'}}}
        return a

    def test_cancel_while_the_game_closes(self):
        a = self.app()
        with mock.patch('acr_daily.saveslot.ask_game_to_quit'):
            a._restart_into(1)
        a.cards[1]['drive'].configure.assert_called_with(text='CANCEL  ✕')
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            a.drive_click(2)                       # the other daily's button does nothing meanwhile
            self.assertEqual(a._restarting, 1)
            a.drive_click(1)                       # CANCEL
        self.assertFalse(a._restarting)
        a.root.after_cancel.assert_called_with('job-1')
        a.cards[1]['drive'].configure.assert_called_with(text='DRIVE  ›')
        self.assertIn('Cancelled', a.sub_l.configure.call_args.kwargs['text'])


class OfficialResult(unittest.TestCase):
    """A Rally Weekend daily: a finished run is sent with the game's own result from its save, or as a DNF."""

    def setUp(self):
        import tempfile
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import test_rallyweekend as t
        self.t = t
        self.T0 = t.T0
        self.save = os.path.join(tempfile.mkdtemp(), 'PlayerDataSaveSlot.sav')
        self.old = t.entry('WelesS4HafrenSouthFullForward', [t.run('HyundaiI20NRally2', [80.0, 156.1, 213.597], 29)],
                           self.T0 - 1428)
        self.write([self.old])
        a = App.__new__(App)
        a.root, a.sub_l, a.awaiting, a.active = mock.Mock(), mock.Mock(), [], 1
        a.dailies = {1: {'ch': {'mode': 'weekend', 'stageId': 'WelesS4HafrenSouthFullForward', 'carId': 'HyundaiI20NRally2'},
                         'judge': None}}
        a.on_result = mock.Mock()
        a._standing = mock.Mock()
        self.a = a
        p = mock.patch('acr_daily.saveslot.SAVE', self.save)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.saveslot.SETTLE_S', 0)               # (the save written here is read at once)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch('acr_daily.settings.DIR', tempfile.mkdtemp())     # (awaiting.json: waiting.py)
        p.start()
        self.addCleanup(p.stop)

    def write(self, entries):
        with open(self.save, 'wb') as f:
            f.write(b'junk' + self.t.results_list('DefaultRally', entries))
        # (its time a little ago, and later than the last one's: test_leagues.saving)
        self.saved_at = max(getattr(self, 'saved_at', 0) + 10 ** 7, time.time_ns() - 5 * 10 ** 9)
        os.utime(self.save, ns=(self.saved_at, self.saved_at))

    def finish(self, clock_ms=203284):
        known = self.a._game_results()
        r = {'status': 'finished', 'reason': '', 'clockMs': clock_ms, 'resets': 1, 'totalMs': clock_ms,
             'startedAt': self.T0 + 40}
        self.a._await_official(1, r, known)
        return r

    def check(self, running=True):
        with mock.patch('acr_daily.saveslot.game_running', return_value=running):
            self.a._check_official()

    def test_no_interview_at_the_finish_line(self):
        """The user, 2 Dec 2026: a window after the finish line distracts drivers who can still get a penalty: the
        post-race interview comes only once the run is on the server (on_result -> _offer_daily_comment)."""
        self.a.offer_comment = mock.Mock()
        self.a._offer_daily_comment = mock.Mock()
        self.finish()
        self.a.offer_comment.assert_not_called()
        self.a._offer_daily_comment.assert_not_called()
        self.assertIsNone(getattr(self.a, 'quiz', None))

    def test_sent_with_the_games_time_and_penalty(self):
        self.finish()
        self.check()
        self.a.on_result.assert_not_called()                     # not saved by the game yet
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs'], r['official']['timeMs'], r['official']['penaltyMs']),
                         ('finished', 293284, 203284, 90000))
        self.assertEqual(r['official']['splitsMs'], [87618, 160034, 203284])
        self.assertEqual(self.a.awaiting, [])

    def restart(self):
        """The app closed and opened again: a new one, with what waits on disk (today's dailies not loaded yet)."""
        b = App.__new__(App)
        b.root, b.sub_l, b.active, b.dailies = mock.Mock(), mock.Mock(), 1, {}
        b.awaiting = app_mod.daily_waits()
        b.on_result, b._standing = mock.Mock(), mock.Mock()
        return b

    def test_a_run_waiting_when_the_app_closes_is_sent_when_it_opens_again(self):
        self.finish()
        self.assertEqual([x['kind'] for x in waiting.load()], ['daily'])         # on disk at once
        self.assertIn('results screen', self.a._waiting_text())                  # DRIVE waits for it too
        b = self.restart()                       # closed before the game saved the time, which it did after
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        b._resume_waiting()
        self.assertIn('still waiting', b.sub_l.configure.call_args.kwargs['text'])
        with mock.patch('acr_daily.saveslot.game_running', return_value=True):
            b._check_official()
        r = b.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs'], r['official']['timeMs']), ('finished', 293284, 203284))
        self.assertEqual((b.awaiting, waiting.load()), ([], []))

    @mock.patch('acr_daily.app.__version__', '0.2.34.1')          # (a test build: a release's is a DNF)
    def test_a_run_the_game_never_saved_does_not_count_after_a_restart(self):
        self.finish()
        b = self.restart()
        for _ in range(3):
            with mock.patch('acr_daily.saveslot.game_running', return_value=False):
                b._check_official()
        b.on_result.assert_not_called()                          # (no app's time, no DNF: OFFICIAL_ONLY)
        self.assertEqual((b.awaiting, waiting.load()), ([], []))
        self.assertIn("SS1 didn't count: the game closed before saving", b.sub_l.configure.call_args.kwargs['text'])

    def lost_with_finish_line(self, live, changed=()):
        """A run set up in the running game, the game's penalties read at its finish line (live), the game closed
        without saving it (a hang on the loading after the results: the user, 22 Nov 2026)."""
        with mock.patch.object(App, '_live_penalty', return_value=live):
            self.finish()
        self.a.awaiting[0]['ingameChanged'] = list(changed)
        for _ in range(3):
            self.check(running=False)

    def test_a_lost_save_counts_the_time_at_the_finish_line(self):
        self.lost_with_finish_line((10000, False))
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs'], r['official']['timeMs'], r['official']['penaltyMs'],
                          r['officialSource']), ('finished', 213284, 203284, 10000, 'finish'))
        self.assertEqual(self.a.awaiting, [])

    def test_disqualified_at_the_finish_line_is_a_dnf(self):
        self.lost_with_finish_line((0, True))
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs']), ('dnf', None))
        self.assertIn('disqualified', r['reason'])

    def test_no_finish_line_time_for_a_changed_set_up_or_without_the_mod(self):
        self.lost_with_finish_line((10000, False), changed=['weather'])
        self.a.on_result.assert_not_called()                     # (a changed set-up: not counted, as before)
        self.a.awaiting = []
        self.lost_with_finish_line(None)                         # (no mod: no reading: not counted, as before)
        self.a.on_result.assert_not_called()

    def test_sent_as_soon_as_the_stage_is_left_not_after_a_restart(self):
        """The time at the finish line goes as soon as the game leaves the stage's results (the user, 22 Nov 2026: the
        uploading at once, not waiting for the save); a restart of the same stage is no leaving."""
        import types
        with mock.patch.object(App, '_live_penalty', return_value=(5000, False)):
            self.finish()
        self.a.awaiting[0]['ingameChanged'] = []
        self.a.dailies[1]['ch']['track'] = 'Wales Hafren South'
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value, pulse.penalty.return_value = True, 'weekend', (5000, False)
        self.a._pulse = lambda: pulse
        self.a.shm = mock.Mock()
        self.a.shm.read.return_value = types.SimpleNamespace(track='Wales Hafren South', clock_ms=203284)
        self.check()
        self.a.on_result.assert_not_called()                     # (its results screen: still there)
        self.a.shm.read.return_value = types.SimpleNamespace(track='Wales Hafren South', clock_ms=0)
        self.check()
        self.a.on_result.assert_not_called()                     # (the same stage again: a restart, not gone on)
        pulse.mode.return_value = 'none'                         # (the game's menus, or a loading screen)
        self.check()
        self.a.on_result.assert_not_called()                     # (a moment for the game's save, read first)
        self.a.awaiting[0]['leftAt'] -= 3
        self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['totalMs'], r['official']['penaltyMs'], r['officialSource']), (208284, 5000, 'finish'))
        self.assertEqual(self.a.awaiting, [])

    def test_sent_with_the_games_save_not_at_the_line_frozen_after_90_s(self):
        """Sent with the game's save (its penalties after the line in it: the user, 29 Nov 2026), not seconds after
        the line; a game still on the stage FINISH_FALLBACK_S after the line, nothing saved (frozen on the loading,
        issue #101): the time at the finish line then, with the penalties given after the line."""
        import types
        from acr_daily import app as app_mod
        with mock.patch.object(App, '_live_penalty', return_value=(0, False)):
            self.finish()
        self.a.awaiting[0]['ingameChanged'] = []
        self.a.dailies[1]['ch']['track'] = 'Wales Hafren South'
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value = True, 'weekend'
        self.a._pulse = lambda: pulse
        self.a.shm = mock.Mock()
        self.a.shm.read.return_value = types.SimpleNamespace(track='Wales Hafren South', clock_ms=203284)
        self.a.awaiting[0]['live']['at'] -= 60
        with mock.patch.object(App, '_live_penalty', return_value=(5000, False)):   # (5 s given after the line)
            self.check()
        self.a.on_result.assert_not_called()                     # (a minute on: still waiting for the game's save)
        self.a.awaiting[0]['live']['at'] -= app_mod.FINISH_FALLBACK_S
        with mock.patch.object(App, '_live_penalty', return_value=(5000, False)):
            self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['totalMs'], r['official']['penaltyMs'], r['officialSource']), (208284, 5000, 'finish'))

    def left_as_the_save_settles(self):
        """The stage left (the menus) with 31 s read at the line, the game's save with 48 s written a moment ago."""
        with mock.patch.object(App, '_live_penalty', return_value=(31000, False)):
            self.finish()
        self.a.awaiting[0]['ingameChanged'] = []
        pulse = mock.Mock()
        pulse.alive.return_value, pulse.mode.return_value, pulse.in_menus.return_value = True, 'none', False
        self.a._pulse = lambda: pulse
        self.check()                                             # (the save from before the stage: read)
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 48)], self.T0)])
        self.a.awaiting[0]['leftAt'] = time.time() - 3           # (over FINISH_LEFT_S)
        with mock.patch('acr_daily.saveslot.SETTLE_S', 10):
            self.check()

    def test_left_before_the_save_is_read_waits_for_its_penalties(self):
        """17 Dec 2026, in the game: the results screen left 12 s after it came up; sent with the 31 s of the finish line
        while the save, with the game's 48 s, was still settling."""
        self.left_as_the_save_settles()
        self.a.on_result.assert_not_called()
        self.check()                                             # (settled: read)
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['totalMs'], r['official']['penaltyMs'], r.get('officialSource')), (251284, 48000, None))
        self.assertEqual(self.a.awaiting, [])

    def test_a_save_that_never_settles_is_not_waited_for_longer(self):
        from acr_daily import app as app_mod
        self.assertLess(app_mod.FINISH_SETTLE_S, app_mod.BACK_IN_MENUS_S)
        self.left_as_the_save_settles()
        self.a.on_result.assert_not_called()
        self.a.awaiting[0]['leftAt'] = time.time() - app_mod.FINISH_SETTLE_S - 1
        with mock.patch('acr_daily.saveslot.SETTLE_S', 60):
            self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['totalMs'], r['official']['penaltyMs'], r['officialSource']), (234284, 31000, 'finish'))

    def test_the_games_save_still_wins(self):
        with mock.patch.object(App, '_live_penalty', return_value=(10000, False)):
            self.finish()
        self.a.awaiting[0]['ingameChanged'] = []
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['totalMs'], r.get('officialSource')), (293284, None))

    def test_closing_the_app_while_a_run_waits_asks_first(self):
        self.finish()
        self.a._save_window, self.a.shm = mock.Mock(), mock.Mock()
        with mock.patch('acr_daily.app.messagebox.askyesno', return_value=False) as ask:
            self.a.quit()
        self.assertIn('picked up next time', ask.call_args.args[1])
        self.a.root.destroy.assert_not_called()
        with mock.patch('acr_daily.app.messagebox.askyesno', return_value=True):
            self.a.quit()
        self.a.root.destroy.assert_called_once()

    def test_the_timer_window_says_what_saves_the_time_while_it_waits(self):
        self.a.league_run = None
        self.assertFalse(self.a._official_pending())
        self.finish()
        self.assertTrue(self.a._official_pending())
        self.assertIn('results screen', ' '.join(app_mod.OFFICIAL_ALERT))

    def test_started_again_after_the_game_saved_the_time_sends_it_at_once(self):
        self.finish()
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        self.a._started_again('daily', 1, self.a._game_save())   # (the watch hadn't read it yet)
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs']), ('finished', 293284))
        self.assertEqual((self.a.awaiting, waiting.load()), ([], []))

    @mock.patch('acr_daily.app.__version__', '0.2.34')            # (a release: the tests run in the test builds too)
    def test_started_again_from_the_results_screen_does_not_count_saying_so(self):
        """12 Nov 2026: a finished first run waited 10 minutes while its driver started the stage again and again, and
        went as "the game closed before saving its official result" when the game was closed. Only the game's official
        time counts (OFFICIAL_ONLY): the game saved none, so the run doesn't count (no DNF), saying why, at once."""
        self.finish()
        self.a.api, self.a.s = mock.Mock(site='https://acrdaily.com'), {}
        with mock.patch('acr_daily.gamelog.send') as send:
            self.a._started_again('daily', 1, self.a._game_save())   # the save has no result of it
        send.assert_not_called()                                 # (the reason is known: no report to the admin)
        self.a.on_result.assert_not_called()
        # a release: its start stays the one that counts (the server refuses its 'void'), so it's a DNF, not offered again
        d = self.a.dailies[1]
        self.assertEqual((d['voided'], d['started_once'], d['practice_why']), (False, True, 'void'))
        self.assertTrue(self.a._driven(1))
        self.assertIn('DNF: ', d['void_line'])
        self.assertEqual((self.a.awaiting, waiting.load()), ([], []))
        self.assertIn('You restarted before the game had saved your time, so this daily is a DNF',
                      self.a.sub_l.configure.call_args.kwargs['text'])

    def test_started_again_in_a_test_build_or_after_a_result_on_the_board_is_no_dnf(self):
        for version, board in (('0.2.34.1', None), ('0.2.34', {'entries': [{'steamId': '7656'}]})):
            self.finish()
            self.a.s = {'token': 't', 'steamId': '7656'}
            self.a.api = mock.Mock(site='https://acrdaily.com', configured=False)
            self.a.dailies[1]['board'] = board
            with mock.patch.object(app_mod, '__version__', version):
                self.a._started_again('daily', 1, self.a._game_save())
            self.assertTrue(self.a.dailies[1]['voided'])
            self.assertIn("so that run doesn't count", self.a.sub_l.configure.call_args.kwargs['text'])

    def test_without_official_only_the_apps_time_goes_in(self):
        """Up to 0.1.5 (OFFICIAL_ONLY off): a run whose time the game lost went with the app's clock, the server
        deciding (server/src/apptime.js)."""
        self.finish()
        with mock.patch.object(app_mod, 'OFFICIAL_ONLY', False):
            self.a._started_again('daily', 1, self.a._game_save())
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs'], r['appTime']), ('finished', 203284, True))
        self.assertIn('results screen', r['lost'])
        self.assertIn("The app's time goes in instead", self.a.sub_l.configure.call_args.kwargs['text'])

    def test_started_again_without_reading_the_save_or_on_another_stage_waits_on(self):
        self.finish()
        self.a._started_again('daily', 1, None)                  # the save could not be read
        self.a._started_again('daily', 2, self.a._game_save())   # the other daily
        self.a._started_again('tt', 1, self.a._game_save())      # a time trial stage
        self.a.on_result.assert_not_called()
        self.assertEqual(len(self.a.awaiting), 1)

    @mock.patch('acr_daily.app.__version__', '0.2.34.1')          # (a test build: a release's is a DNF)
    def test_no_result_from_the_game_does_not_count(self):
        self.finish()
        for _ in range(3):
            self.check(running=False)                            # the game closed and saved nothing new
        self.a.on_result.assert_not_called()                     # (no app's time, and no DNF)
        self.assertEqual(self.a.awaiting, [])
        self.assertIn("SS1 didn't count: the game closed before saving its official result. DRIVE it again from ACR DAILY",
                      self.a.sub_l.configure.call_args.kwargs['text'])

    @mock.patch('acr_daily.app.__version__', '0.2.34.1')          # (a test build: a release's is a DNF)
    def test_a_run_that_does_not_count_is_sent_as_void_and_the_daily_is_open_again(self):
        """No DNF for a committed run without the game's time: the server is told it doesn't count (status 'void': it
        forgets that start, server/src/voids.js), and here the daily isn't driven, so START OFFICIAL RALLY works again
        and the next run counts."""
        a = self.a
        a.api, a.s, a.local_runs = mock.Mock(configured=True), {'token': 't', 'steamId': '7656'}, []
        a.api.submit.return_value = {'ok': True, 'status': 'void', 'counted': False}
        self.finish()
        with mock.patch('acr_daily.app.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)):
            for _ in range(3):
                self.check(running=False)
        body = a.api.submit.call_args.args[0]
        self.assertEqual((body['status'], body['totalMs'], body['clockMs']), ('void', None, 203284))
        self.assertIn('closed', body['reason'])
        a.on_result.assert_not_called()
        d = a.dailies[1]
        self.assertEqual((d['voided'], d['norally'], d['started_once']), (True, True, False))
        self.assertFalse(a._driven(1))
        with mock.patch('acr_daily.app.waiting.note'):
            self.assertTrue(a.commit(1), 'START OFFICIAL RALLY again')

    def new(self):
        t = self.t
        return t.entry('WelesS4HafrenSouthFullForward', [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)],
                       self.T0)

    def test_a_result_already_in_the_save_at_the_start_counts_when_its_time_is_the_runs(self):
        # 11 Nov 2026: two dailies the game had saved went as DNFs; their results matched the app's clock to the ms
        self.write([self.old, self.new()])
        self.finish()                                            # (the save at the start: the result in it already)
        self.check()
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs']), ('finished', 293284))

    @mock.patch('acr_daily.app.__version__', '0.2.34.1')          # (a test build: a release's is a DNF)
    def test_a_result_there_at_the_start_with_another_time_is_not_this_run(self):
        self.write([self.old, self.new()])
        self.finish(clock_ms=203284 + 2000)                      # within 5 s, but it was there before the run
        for _ in range(3):
            self.check(running=False)
        self.a.on_result.assert_not_called()                     # (nothing new saved: it doesn't count)
        self.assertTrue(self.a.dailies[1]['voided'])

    def test_a_result_the_watch_missed_is_found_by_a_last_look(self):
        self.finish()
        self.write([self.old, self.new()])
        with mock.patch('acr_daily.saveslot.SaveWatch.look', return_value=None):
            for _ in range(3):
                self.check(running=False)
        r = self.a.on_result.call_args.args[0]
        self.assertEqual((r['status'], r['totalMs']), ('finished', 293284))

    def test_the_wait_is_logged(self):
        self.finish()
        for _ in range(3):
            self.check(running=False)
        with open(os.path.join(app_mod.settings.DIR, 'official.log'), encoding='utf-8') as f:
            log = f.read()
        self.assertIn('finished (WelesS4HafrenSouthFullForward, HyundaiI20NRally2), clock 203284 ms', log)
        self.assertIn('last look (game closed)', log)
        self.assertIn('no official time: the game closed before saving its official result', log)
        self.assertIn('not counted (no official time): the game closed before saving its official result', log)

    def test_a_run_the_game_lost_sends_the_games_log(self):
        """13 Nov 2026: stuck on the loading screen after SS1, the game closed 12 minutes later, its save untouched from
        3 s after the finish: what the game's own log says goes to the admin with the run (gamelog.py)."""
        self.a.api, self.a.s = mock.Mock(site='https://acrdaily.com'), {'ghostCars': {'on': True}}
        self.a.dailies[1]['ch']['id'] = '2026-11-13/1'
        r = self.finish()
        with mock.patch('acr_daily.gamelog.send') as send:
            for _ in range(3):
                self.check(running=False)
        self.assertEqual(self.a.api._queue.call_args.args[0]['status'], 'void')   # (signed out: it waits to be sent)
        api, runs, area, url, context = send.call_args.args
        self.assertEqual((api, area, url), (self.a.api, 'daily', None))
        self.assertEqual(runs, [{'id': 'daily:2026-11-13/1:%s' % r['startedAt'], 'what': 'SS1 2026-11-13',
                                 'stage': 'WelesS4HafrenSouthFullForward', 'car': 'HyundaiI20NRally2',
                                 'why': 'the game closed before saving its official result',
                                 'startedAt': r['startedAt'], 'clockMs': 203284, 'resets': 1, 'noRallyWeekend': False}])
        self.assertIn('ghost cars on, in the game', context)
        send.call_args.kwargs['on_sent'](41)                     # (its thread: the driver is told on the Tk one)
        self.a.root.after.call_args.args[1]()
        self.assertIn('#41', self.a.sub_l.configure.call_args.args[0]['text'])

    def test_the_report_gets_what_the_game_did_while_the_run_waited(self):
        """13 Nov 2026: no game log on players' PCs. While a run waits, the app keeps what the game does (gamewatch.py:
        the stage left or not, "Not Responding", how its process ended) and the report carries it."""
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from test_gamewatch import FakeWin
        win = FakeWin()
        self.a.api, self.a.s, self.a.league_run = mock.Mock(site='https://acrdaily.com'), {}, None
        self.a.dailies[1]['ch']['id'] = '2026-11-13/1'
        with mock.patch('acr_daily.gamewatch._win', return_value=win), \
                mock.patch('acr_daily.saveslot.game_pids', return_value=[4242]):
            self.finish()
            self.a._game_watch_on().telemetry('stage')           # (each tick: the results screen)
            win.hung_now = True
            self.check()
            self.a._game_watch_on().telemetry('none')
            win.code = 1                                         # ended from the Task Manager
            with mock.patch('acr_daily.gamelog.send') as send:
                for _ in range(3):
                    self.check(running=False)
        seen = [x for _t, x in send.call_args.kwargs['watch']['events']]
        self.assertIn('Windows: the game is "Not Responding"', seen)
        self.assertIn('the game ended: ' + app_mod.gamewatch.exit_words(1), seen)
        self.check(running=False)                                # (nothing waits now: the watch let go)
        self.assertIsNone(self.a._game_watch_on())

    def test_a_lost_result_whose_save_holds_no_rally_weekend_result_says_single_rally_stage(self):
        """14 Nov 2026 (reports #17, #21): the game wrote its save after the finish, yet it held no Rally Weekend result
        at all: a Single Rally Stage, which keeps no time. The driver is told; the save goes with the report."""
        self.a.api, self.a.s, self.a.league_run = mock.Mock(site='https://acrdaily.com'), {}, None
        self.a.dailies[1]['ch']['id'] = '2026-11-14/1'
        self.write([])                                           # (the save as a Single Rally Stage leaves it)
        self.finish()
        os.utime(self.save, (self.T0 + 600, self.T0 + 600))      # written after the finish
        with mock.patch('acr_daily.gamelog.send') as send:
            for _ in range(3):
                self.check(running=False)
        r = self.a.api._queue.call_args.args[0]                  # (sent as a run that doesn't count)
        self.assertTrue(r['noRallyWeekend'])
        self.assertEqual((r['status'], r['reason']), ('void', app_mod.NO_RALLY_WEEKEND))   # (the reason: no Rally Weekend)
        self.assertTrue(send.call_args.args[1][0]['noRallyWeekend'])
        self.assertIsNotNone(send.call_args.kwargs['save'])
        # a restart from the results screen is the reason itself: no hint
        self.write([])
        self.finish()
        self.a._started_again('daily', 1, self.a._game_save())
        self.assertNotIn('noRallyWeekend', self.a.api._queue.call_args.args[0])

    def test_the_driver_hears_and_sees_how_the_wait_ended(self):
        """ACRK's way (14 Nov 2026): a sound and a notification once the game's time is in, or lost, so the driver knows
        when it is safe to go on (notify.py)."""
        self.a.s, self.a.league_run = {}, None
        self.finish()
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        self.check()
        self.assertEqual(self.a.notifier.sent[-1], (True, 'Official time saved', 'SS1: 4:53.284 (3:23.284 + 90 s penalty)'))
        self.write([self.old])
        self.finish()
        for _ in range(3):
            self.check(running=False)
        self.assertEqual(self.a.notifier.sent[-1][:2], (False, 'No official time'))

    def test_another_runs_time_or_a_failing_report_changes_nothing(self):
        self.a.api = mock.Mock(site='https://acrdaily.com')
        self.finish(clock_ms=150000)
        self.write([self.old, self.new()])                       # the game saved another run's time: no log
        with mock.patch('acr_daily.gamelog.send') as send:
            for _ in range(3):
                self.check(running=False)
        send.assert_not_called()
        r = self.a.on_result.call_args.args[0]                   # (a time the game saved, not this run's: a DNF)
        self.assertEqual((r['status'], 'appTime' in r), ('dnf', False))
        self.write([self.old])                                   # another run, which the game never saved
        self.finish()
        with mock.patch('acr_daily.gamelog.send', side_effect=RuntimeError('boom')):
            for _ in range(3):
                self.check(running=False)                        # (the report failing never stops the wait)
        self.assertEqual((self.a.api._queue.call_args.args[0]['status'], self.a.awaiting), ('void', []))

    def test_a_result_with_another_time_is_not_this_run(self):
        self.finish(clock_ms=150000)
        t = self.t
        self.write([self.old, t.entry('WelesS4HafrenSouthFullForward',
                                      [t.run('HyundaiI20NRally2', [87.618, 160.034, 203.284], 90)], self.T0)])
        self.check()
        self.a.on_result.assert_not_called()
        for _ in range(3):
            self.check(running=False)
        r = self.a.on_result.call_args.args[0]
        self.assertEqual(r['status'], 'dnf')
        self.assertIn('3:23.284', r['reason'])


DAY = '2026-10-09'


def credits(entered=False, enabled=True, date=DAY, **kw):
    return dict({'enabled': enabled, 'signedIn': True, 'earning': True, 'balance': 150, 'claimable': False,
                 'wager': {'date': date, 'slot': 2, 'stake': 100, 'entered': entered}}, **kw)


class WagerDaily(unittest.TestCase):
    """Credits (a prototype): the wager daily is driven with a stake. DRIVE asks for it last, before the first run, and
    goes on once it is in without asking its questions again; without one DRIVE stops, and a run started anyway (from
    the game's menu) is not counted."""

    def setUp(self):
        self.later = []                            # what ui() hands to the Tk thread (run_ui runs it)
        self.threads = []                          # threads started (run_threads runs them)

    def app(self, entered=False, enabled=True, date=DAY):
        a = App.__new__(App)
        a.root, a.api, a.sub_l = mock.Mock(), mock.Mock(), mock.Mock()
        a.root.after.side_effect = lambda ms, fn: self.later.append(fn)
        a.acct_l, a.acct_b, a.steam_b = mock.Mock(), mock.Mock(), mock.Mock()
        a.s = {'steamId': '7', 'token': 't' * 64, 'name': 'me'}
        a.recorder, a.cards = None, {}
        a.credits = credits(entered, enabled, date)
        a.dailies = {2: {'ch': {'id': DAY + '/2', 'date': DAY, 'slot': 2, 'wager': {'stake': 100}, 'car': 'C'},
                         'board': {'entries': []}}}
        return a

    def run_ui(self):
        while self.later:
            self.later.pop(0)()

    def run_threads(self):
        while self.threads:
            self.threads.pop(0)()

    def patches(self, answer=True, sync=True):
        """The stake question answered `answer`; threads run at once (sync) or when run_threads() says."""
        start = (lambda target, daemon: mock.Mock(start=target)) if sync else \
            (lambda target, daemon: mock.Mock(start=lambda: self.threads.append(target)))
        return mock.patch('acr_daily.app.messagebox.askyesno', return_value=answer), \
            mock.patch('acr_daily.app.threading.Thread', side_effect=start)

    def ask(self, a, answer, then=None):
        """_wager_first answered `answer` -> (go on now?, stake questions asked); self.question: its text,
        self.info: the notes shown instead."""
        q, t = self.patches(answer)
        with q as q, t, mock.patch('acr_daily.app.messagebox.showwarning'), \
                mock.patch('acr_daily.app.messagebox.showinfo') as self.info:
            go = a._wager_first(2, then or mock.Mock())
        self.question = q.call_args.args[1] if q.called else ''
        return go, q.call_count

    def test_staked_then_drives(self):
        a = self.app()
        then = mock.Mock()
        self.assertEqual(self.ask(a, True, then), (False, 1))    # DRIVE goes on once the stake is in
        self.assertIn('Stake 100 credits on SS2? You have 150', self.question)
        a.api.wager.assert_called_once_with(2, DAY)              # (with the daily's date: today's only)
        a.refresh_credits = mock.Mock()
        self.run_ui()
        then.assert_called_once()
        a.refresh_credits.assert_called_once()
        self.assertIsNone(a._drive_wait)
        self.assertEqual(self.ask(a, True), (True, 0))           # staked: not asked again

    def test_the_next_dailys_card_says_the_stake_and_its_drive_is_the_yes(self):
        """19 Nov 2026: F8 on the next daily's card in the game did nothing: the stake's question window sat behind the
        game. The card's DRIVE names the stake; pressing it stakes without asking."""
        a = self.app()
        a.ingame_drawn = lambda: True
        words, go = a._card_drive(2)
        self.assertEqual(words, 'DRIVE SS2 ›  stake 100 credits, restarts the game')
        with mock.patch.object(a, 'drive_click') as drive:
            go()
        drive.assert_called_once_with(2, confirm=False, agreed=True)
        then = mock.Mock()
        q, t = self.patches(False)                               # (a question would say no: none is asked)
        with q as q, t:
            self.assertFalse(a._wager_first(2, then, agreed=True))
        q.assert_not_called()
        a.api.wager.assert_called_once_with(2, DAY)
        a.refresh_credits = mock.Mock()
        self.run_ui()
        then.assert_called_once()
        a.credits['balance'] = 40                                # (can't stake: nothing offered while the game draws)
        a.dailies[2].pop('staked')
        self.assertIsNone(a._card_drive(2))
        a.ingame_drawn = lambda: False                           # (its window: DRIVE says why)
        self.assertEqual(a._card_drive(2)[0], 'DRIVE SS2 ›  restarts the game')
        a.dailies[2]['ch'].pop('wager')                          # the free daily: as before
        self.assertEqual(a._card_drive(2)[0], 'DRIVE SS2 ›  restarts the game')

    def test_no_stake_no_drive(self):
        a = self.app()
        self.assertEqual(self.ask(a, False), (False, 1))         # no: DRIVE stops, nothing staked
        self.assertEqual(self.ask(a, False), (False, 1))         # asked again at the next DRIVE
        a.api.wager.assert_not_called()

    def test_not_asked(self):
        for a in (self.app(entered=True), self.app(enabled=False)):
            self.assertEqual(self.ask(a, True), (True, 0))
        a = self.app()
        a.dailies[2]['ch'].pop('wager')                         # the free daily
        self.assertEqual(self.ask(a, True), (True, 0))

    def test_drive_stops_and_says_why_when_there_is_no_stake_to_give(self):
        a = self.app()
        a.credits['balance'] = 40
        self.assertEqual(self.ask(a, True), (False, 0))
        self.assertIn('you have 40', self.info.call_args.args[1])
        a.credits['earning'] = False                            # no finished run yet: no credits at all
        self.assertEqual(self.ask(a, True), (False, 0))
        self.assertIn('Finish SS1 first', self.info.call_args.args[1])
        a = self.app()
        a.credits['signedIn'] = False                           # (the sign-in ran out)
        self.assertEqual(self.ask(a, True), (False, 0))
        self.assertIn('Sign in with Steam', self.info.call_args.args[1])
        a.s['token'] = ''
        self.assertEqual(self.ask(a, True), (False, 0))
        a.api.wager.assert_not_called()

    def drive(self, a, answers=(True,)):
        """DRIVE on SS2 with the game running: the stake (its request left on its way), and before it whether a stage that is on
        may end. -> (stake questions, those of a stage that ends)"""
        _, t = self.patches(True, sync=False)
        with t, mock.patch('acr_daily.app.saveslot.game_running', return_value=True), \
                mock.patch('acr_daily.app.messagebox.askyesno', side_effect=answers) as q:
            a.drive_click(2)
        texts = [c.args[1] for c in q.call_args_list]
        return sum('Stake' in x for x in texts), sum('ends your current stage' in x for x in texts)

    def bare_drive(self, a):
        a._league_before_daily, a._driving = mock.Mock(return_value=True), mock.Mock(return_value=False)
        a._restart_into, a._setup_and_launch = mock.Mock(), mock.Mock()

    def test_drive_clicks_while_the_stake_is_on_its_way_wait_and_nothing_is_asked_twice(self):
        a = self.app()
        self.bare_drive(a)
        self.assertEqual(self.drive(a), (1, 0))                  # the stake alone: nothing about the restart (issue #241)
        self.assertEqual(self.drive(a), (0, 0))                  # clicked again meanwhile: nothing asked, nothing done
        self.assertIn('Staking on SS2', a.sub_l.configure.call_args.kwargs['text'])
        a._league_before_daily.assert_called_once()              # ("set your rally aside?" said once)
        a._restart_into.assert_not_called()
        a.refresh_credits = mock.Mock()
        with mock.patch('acr_daily.app.saveslot.game_running', return_value=True):
            self.run_threads()
            self.run_ui()
        a.api.wager.assert_called_once_with(2, DAY)
        a._restart_into.assert_called_once_with(2)               # DRIVE goes on, without its questions again
        a._league_before_daily.assert_called_once()

    def test_a_stage_that_is_on_never_ends_unasked_and_no_takes_no_stake(self):
        a = self.app()
        self.bare_drive(a)
        a._driving.return_value = True
        self.assertEqual(self.drive(a, (False,)), (0, 1))
        a.api.wager.assert_not_called()

    def test_a_practice_stage_is_noticed(self):
        """Seen in the game, 31 Dec 2026: nothing judged a practice stage, so DRIVE went on as if there was none."""
        a = self.app()
        menus = mock.Mock(return_value=False)
        a._pulse = lambda: mock.Mock(in_menus=menus)
        a.replays, a._clean_run = mock.Mock(run={'head': {}}), None
        a.last_frame = mock.Mock(track='Wales Banc Gwyn', clock_ms=31278)
        self.assertTrue(a._clock_on())
        a.last_frame.clock_ms = 0                                # (at the start line, or watching from it)
        self.assertFalse(a._clock_on())
        a.last_frame.clock_ms = 180500
        a._clean_run = ('Wales Banc Gwyn', 180400)               # (over the finish, its results on screen)
        self.assertFalse(a._clock_on())
        a._clean_run = None
        a.replays.run['ended'] = 5.0                             # (a judged run that is over)
        self.assertFalse(a._clock_on())
        a.replays.run = None
        menus.return_value = True
        self.assertFalse(a._clock_on())
        # agreed that it ends: the game restarts into the daily, with no second question from the running game
        self.bare_drive(a)
        menus.return_value, a._drive_in_game = False, mock.Mock()
        with mock.patch('acr_daily.app.saveslot.game_running', return_value=True):
            a._drive_go(2)
        a._drive_in_game.assert_not_called()
        a._restart_into.assert_called_once_with(2)

    def test_a_drive_stopped_after_the_stake_says_it_stands(self):
        a = self.app()
        self.bare_drive(a)
        self.drive(a)
        a.dailies[2]['judge'] = mock.Mock(state='running')       # a run started in the game meanwhile
        a._driving.return_value = True
        a.refresh_credits = mock.Mock()
        self.run_threads()
        self.run_ui()
        a._restart_into.assert_not_called()                      # never closed under a run
        self.assertIn('stake for SS2 has been placed', a.sub_l.configure.call_args.kwargs['text'])

    def test_yesterdays_stake_is_not_todays(self):
        a = self.app(entered=True, date='2026-10-08')            # after midnight UTC, the credits not fetched again yet
        self.assertEqual(self.ask(a, False), (False, 1))         # today's stake is asked for
        a.coin_img = 'coin'
        wager = mock.Mock()
        wager.cget.return_value = 'WAGER DAILY  ·  STAKED: 100'
        wager.winfo_manager.return_value = ''                     # (not shown yet: it gets its line)
        a.cards = {2: {'wager': wager}}
        a._wager_marks()
        wager.configure.assert_called_with(text='WAGER DAILY  ·  STAKE TO DRIVE: 100', fg=app_mod.ACC_TEXT, image='coin')
        wager.pack.assert_called_once()
        a.credits['wager']['date'] = DAY
        wager.cget.return_value = 'WAGER DAILY  ·  STAKE TO DRIVE: 100'
        a._wager_marks()
        wager.configure.assert_called_with(text='WAGER DAILY  ·  STAKED: 100', fg=app_mod.GOOD, image='coin')

    def test_new_dailies_of_a_new_day_fetch_the_credits_again(self):
        a = self.app()
        a.dailies[2]['ch'].update(id='2026-10-08/2', date='2026-10-08')      # yesterday's, still on screen
        a._show_active, a.refresh_board, a.refresh_credits = mock.Mock(), mock.Mock(), mock.Mock()
        chs = [{'id': DAY + '/2', 'date': DAY, 'slot': 2, 'car': 'C'}]
        a._set_challenges(chs)
        a.refresh_credits.assert_called_once()
        a._set_challenges(chs)                                    # the same day again: not again
        a.refresh_credits.assert_called_once()

    def test_drive_before_the_credits_came_in_gets_them_first(self):
        a = self.app()
        a.credits = None
        a.api.credits.return_value = credits()
        then = mock.Mock()
        self.assertEqual(self.ask(a, False, then), (False, 0))   # (the credits asked for first)
        self.assertIn('Loading your credits', a.sub_l.configure.call_args.kwargs['text'])
        q, t = self.patches(True)
        with q as q, t:
            self.run_ui()                                        # the credits in: the stake asked for, and taken
            self.run_ui()                                        # the stake in: DRIVE goes on
        self.assertEqual(q.call_count, 1)
        a.api.wager.assert_called_once_with(2, DAY)
        then.assert_called_once()
        self.assertEqual(a.credits['balance'], 150)

    def test_credits_not_reachable_at_drive_stop_it(self):
        a = self.app()
        a.credits = None
        a.api.credits.side_effect = api_mod.ApiError('server not reachable')
        then = mock.Mock()
        self.ask(a, True, then)
        with mock.patch('acr_daily.app.messagebox.showwarning') as warn:
            self.run_ui()
        self.assertIn('Couldn\'t load your credits', warn.call_args.args[1])
        then.assert_not_called()                                 # (SS2 is driven with a stake: none without them)
        self.assertIsNone(a._drive_wait)
        a.api.wager.assert_not_called()

    def test_a_failed_claim_keeps_the_balance(self):
        a = self.app()
        a.api.credits.return_value = credits(claimable=True)
        a.api.claim_credits.side_effect = api_mod.ApiError('server not reachable')
        self.assertEqual(a._fetch_credits(), (credits(claimable=True), ''))
        a.api.claim_credits.side_effect = None
        a.api.claim_credits.return_value = {'claimed': True, 'amount': 50, 'balance': 200, 'streak': 2}
        c, msg = a._fetch_credits()
        self.assertEqual((c['balance'], c['claimable']), (200, False))
        self.assertEqual(msg, 'Daily bonus: +50 credits. You have 200.')
        a.api.claim_credits.return_value = {'claimed': True, 'amount': 100, 'welcome': 50, 'balance': 100, 'streak': 1}
        self.assertEqual(a._fetch_credits()[1], 'Welcome and daily bonus: +100 credits. You have 100.')

    def stake_fails(self, a, err):
        a.api.wager.side_effect = err
        a.refresh_credits = mock.Mock()
        with mock.patch('acr_daily.app.messagebox.showwarning') as warn:
            self.ask(a, True)
            self.run_ui()
        a.refresh_credits.assert_called_once()
        self.assertIsNone(a._drive_wait)
        return warn.call_args.args[1]

    def test_no_answer_to_the_stake_may_have_taken_it_and_asks_again(self):
        a = self.app()
        self.assertIn('may have gone through', self.stake_fails(a, api_mod.ApiError('server not reachable (timed out)')))
        self.assertEqual(self.ask(a, False), (False, 1))         # asked again
        a.credits['wager']['entered'] = True                     # ...unless the credits show it went in
        self.assertEqual(self.ask(a, True), (True, 0))

    def test_a_stake_refused_says_why_and_drive_stops(self):
        a = self.app()
        text = self.stake_fails(a, api_mod.ApiError('the stake is 100 credits: you have 40', 402))
        self.assertIn('Not staked: the stake is 100 credits', text)
        self.assertIn('Not staked', text)

    def test_a_run_on_this_pc_not_sent_yet_counts_as_started(self):
        import tempfile
        a = self.app()
        self.assertFalse(a._driven(2))
        a.dailies[2].pop('started_once', None)
        f = os.path.join(tempfile.mkdtemp(), 'results.jsonl')
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write('{"challengeId": "%s/2", "gameSteamIds": ["7"]}\nnot json\n{"challengeId": "league:3:0"}\n' % DAY)
        with mock.patch('acr_daily.settings.RESULTS', f):
            a.local_runs = app_mod.local_runs()
        self.assertEqual(a.local_runs, ((DAY + '/2', ('7',)),))
        a.api.pending_ids.return_value = frozenset({DAY + '/2'})   # (not sent yet: waiting in the queue)
        self.assertTrue(a._driven(2))
        b = self.app()
        b.local_runs = ((DAY + '/2', ('8',)),)                    # another Steam account's run on this PC
        self.assertFalse(b._driven(2))
        b.dailies[2].pop('started_once', None)
        b.awaiting = [{'slot': 2, 'result': {'challengeId': DAY + '/2'}}]   # waiting for the game's official time
        self.assertTrue(b._driven(2))

    def test_a_run_the_server_refused_is_not_a_start(self):
        """An app too old for the day drove it, then was updated (SteamboatJoe, 28 Nov 2026): its run is on this PC but
        the server never took it (426), so the board hasn't it and the next run is the first."""
        a = self.app()
        a.local_runs = ((DAY + '/2', ('7',)),)
        a.dailies[2]['board'] = None
        self.assertTrue(a._driven(2))                            # the board not in yet: the PC's record, for now
        self.assertFalse(a.dailies[2].get('started_once'))       # (not kept)
        a.dailies[2]['board'] = {'entries': [{'steamId': 'other', 'totalMs': 1}]}
        self.assertFalse(a._driven(2))                           # not on the board: it never counted
        a.api.pending_ids.return_value = frozenset({DAY + '/2'})
        self.assertTrue(a._driven(2))                            # waiting to be sent: a start
        a.api.pending_ids.return_value = frozenset()
        a.dailies[2].pop('started_once', None)
        a.dailies[2]['board'] = {'entries': [{'steamId': '7', 'totalMs': None, 'status': 'dnf'}]}
        self.assertTrue(a._driven(2))                            # on the board, a DNF too

    def test_pending_ids_read_again_when_the_file_changes(self):
        import json
        import threading
        p = os.path.join(tempfile.mkdtemp(), 'pending.json')
        api = api_mod.Api.__new__(api_mod.Api)
        api.lock = threading.Lock()
        with mock.patch('acr_daily.settings.PENDING', p):
            self.assertEqual(api.pending_ids(), frozenset())
            with open(p, 'w', encoding='utf-8') as f:
                json.dump([{'challengeId': 'a/1'}, 'junk'], f)
            self.assertEqual(api.pending_ids(), frozenset({'a/1'}))

    def test_sign_out_forgets_the_credits(self):
        a = self.app(entered=True)
        a.api.logout.side_effect = lambda: a.s.update(token='', steamId='', name='')
        a.refresh_leagues = mock.Mock()
        wager = mock.Mock()
        wager.cget.return_value = 'WAGER DAILY  ·  STAKED: 100'
        wager.winfo_manager.return_value = 'pack'
        a.cards = {2: {'wager': wager}}
        a.login_click()
        self.assertIsNone(a.credits)
        wager.configure.assert_called_with(text='', fg=app_mod.ACC_TEXT, image='')
        wager.pack_forget.assert_called_once()                    # (its line goes)
        self.assertIn('Not signed in', a.acct_l.configure.call_args.kwargs['text'])
        self.assertEqual(self.ask(a, True), (False, 0))           # no stake asked for: sign in first
        self.assertIn('Sign in with Steam', self.info.call_args.args[1])
        a._set_credits(credits())                                 # an answer asked for before the sign-out
        self.assertIsNone(a.credits)

    def test_signed_in_the_account_row_gives_way_to_the_driver_card(self):
        a = self.app()                                            # (the name, the balance, Sign out: on the card, tabsui.py)
        a._acct_row, a._head_rule = mock.Mock(), mock.Mock()
        a._account_ui()
        a._acct_row.pack_forget.assert_called_once()
        a.acct_l.configure.assert_not_called()
        a.s['token'] = ''                                         # signed out: in the card's place, with the Steam button
        a._acct_row.winfo_manager.return_value = ''
        a._account_ui()
        self.assertEqual(a._acct_row.pack.call_args.kwargs['after'], a._head_rule)
        self.assertIn('Not signed in', a.acct_l.configure.call_args.kwargs['text'])
        a.steam_b.pack.assert_called_once()

    def test_a_run_without_a_stake_is_not_counted(self):
        a = self.app()
        self.assertTrue(a._needs_stake(2))
        for b in (self.app(entered=True), self.app(enabled=False)):
            self.assertFalse(b._needs_stake(2))
        b = self.app()
        b.credits = None                                         # not known: it may count (the server decides)
        self.assertFalse(b._needs_stake(2))
        d = a.dailies[2]
        d['unstaked'], d['judge'] = True, mock.Mock(state='finished')
        self.assertFalse(a._driven(2))                           # it never counted: not a first start
        self.assertFalse(d.get('started_once'))
        with mock.patch('acr_daily.app.threading.Thread') as t:
            a._send_live(2, d['judge'], mock.Mock(), 'live')      # (no live position: the server takes it only staked)
        t.assert_not_called()
        d['staked'] = True                                       # staked since: the next run is the first
        self.assertFalse(a._needs_stake(2))
        d['unstaked'], d['judge'] = False, mock.Mock(state='running')
        self.assertFalse(a._driven(2))
        self.assertTrue(d['started_once'])

    def test_the_free_dailys_bonus_is_said_when_the_run_is_in(self):
        a = self.app()
        a.refresh_board, a.refresh_credits = mock.Mock(), mock.Mock()
        a.api.submit.return_value = {'ok': True, 'counted': True, 'rank': 3, 'credits': 50}
        with mock.patch('acr_daily.app.settings.append_result'), \
                mock.patch('acr_daily.app.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)):
            a.on_result({'challengeId': DAY + '/1'})
            self.run_ui()
        self.assertIn('Rank 3 today. +50 credits for finishing it.', a.sub_l.configure.call_args.args[0]['text'])
        a.api.submit.side_effect = api_mod.ApiError('invalid run: SS2 is the wager daily, driven with a stake', 402)
        with mock.patch('acr_daily.app.settings.append_result'), \
                mock.patch('acr_daily.app.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)):
            a.on_result({'challengeId': DAY + '/2'})
            self.run_ui()
        self.assertIn('Not counted: invalid run: SS2', a.sub_l.configure.call_args.args[0]['text'])

    def test_a_dnf_from_the_server_is_said_as_one(self):
        """14 Nov 2026: the game lost two first runs with respawns; the server makes them DNFs (server/src/apptime.js),
        and the driver is told so, not "Submitted.\""""
        a = self.app()
        a.refresh_board, a.refresh_credits = mock.Mock(), mock.Mock()
        a.api.submit.return_value = {'ok': True, 'status': 'dnf', 'counted': True, 'reason': "the game closed before "
                                     "saving its official result, and the app's time only counts without respawns (1 seen)"}
        with mock.patch('acr_daily.app.settings.append_result'), \
                mock.patch('acr_daily.app.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target)):
            a.on_result({'challengeId': DAY + '/1', 'appTime': True, 'resets': 1})
            self.run_ui()
        said = a.sub_l.configure.call_args.args[0]['text']
        self.assertTrue(said.startswith('DNF: the game closed before saving'), said)
        self.assertNotIn('Submitted', said)


class CreditsApi(unittest.TestCase):
    def test_a_run_the_server_refused_is_not_queued(self):
        import tempfile
        a = api_mod.Api({'token': 'x' * 64})
        pending = os.path.join(tempfile.mkdtemp(), 'pending.json')
        with mock.patch('acr_daily.settings.PENDING', pending), mock.patch('acr_daily.settings.DIR', os.path.dirname(pending)):
            for err, queued in ((api_mod.ApiError('invalid run: SS2 is the wager daily', 402), 0),
                                (api_mod.ApiError('invalid run: it started before your stake', 409), 0),
                                (api_mod.ApiError('server not reachable'), 1), (api_mod.ApiError('error 503', 503), 2)):
                with mock.patch.object(a, '_req', side_effect=err), self.assertRaises(api_mod.ApiError):
                    a.submit({'challengeId': DAY + '/2'})
                self.assertEqual(len(a._pending()), queued)

    def test_runs_reach_the_server_in_the_order_driven(self):
        """The server counts each daily's first run to arrive: a new run never overtakes one still queued."""
        import tempfile
        a = api_mod.Api({'token': 'x' * 64})
        pending = os.path.join(tempfile.mkdtemp(), 'pending.json')
        sent = []
        with mock.patch('acr_daily.settings.PENDING', pending), mock.patch('acr_daily.settings.DIR', os.path.dirname(pending)):
            with mock.patch.object(a, '_req', side_effect=api_mod.ApiError('server not reachable')), self.assertRaises(api_mod.ApiError):
                a.submit({'challengeId': DAY + '/1', 'n': 1})                 # offline: queued
            with mock.patch.object(a, '_req', side_effect=api_mod.ApiError('server not reachable')), \
                    self.assertRaisesRegex(api_mod.ApiError, 'older runs'):
                a.submit({'challengeId': DAY + '/1', 'n': 2})                 # still offline: behind it, not sent
            self.assertEqual([b['n'] for b in a._pending()], [1, 2])
            with mock.patch.object(a, '_req', side_effect=lambda m, p, body, **k: sent.append(body['n']) or {'counted': False}):
                a.submit({'challengeId': DAY + '/1', 'n': 3})                 # back online: 1, 2, then 3
        self.assertEqual(sent, [1, 2, 3])
        self.assertEqual(a._pending() if os.path.exists(pending) else [], [])

    def test_the_stake_names_its_daily_and_runs_sent_later_bring_the_credits(self):
        import json
        import tempfile
        a = api_mod.Api({'token': 'x' * 64})
        with mock.patch.object(a, '_req') as req:
            a.wager(2, DAY)
        self.assertEqual(req.call_args.args[2], {'slot': 2, 'date': DAY})
        pending = os.path.join(tempfile.mkdtemp(), 'pending.json')
        with open(pending, 'w', encoding='utf-8') as f:
            json.dump([{'challengeId': DAY + '/1'}], f)
        sent = mock.Mock()
        with mock.patch('acr_daily.settings.PENDING', pending), mock.patch.object(a, '_req'):
            self.assertEqual(a.flush(sent), 0)
            sent.assert_called_once()
            a.flush(sent)                                       # nothing left to send: not again
        sent.assert_called_once()


class TooOldForTheServer(unittest.TestCase):
    def test_refused_run_is_not_queued_and_queued_ones_are_dropped(self):
        import tempfile
        a = api_mod.Api({'token': 'x' * 64})
        refuse = api_mod.ApiError('invalid: ACR Daily 0.14.1 is too old', api_mod.TOO_OLD)
        offline = api_mod.ApiError('server not reachable')
        home = tempfile.mkdtemp()
        with mock.patch('acr_daily.settings.PENDING', os.path.join(home, 'pending.json')), mock.patch('acr_daily.settings.DIR', home):
            for n, (err, queued) in enumerate(((refuse, 0), (offline, 1), (refuse, 0))):   # (then the queued one too)
                with mock.patch.object(a, '_req', side_effect=err), self.assertRaises(api_mod.ApiError):
                    a.submit({'challengeId': '2026-10-06/1', 'startedAt': n})
                self.assertEqual(len(a._pending()), queued)


class ModRuns(unittest.TestCase):
    """A clean run on a mod I sent in goes to that mod (App._contribute): the stage and the car as the game's save has them."""
    REC = {'track': 'GB Hill Climb', 'car': 'Lancia 037', 'clockMs': 200000, 'length': 5000, 'points': [[0, 0], [5, 0]]}

    def setUp(self):
        a = self.a = App.__new__(App)
        a.s, a.api, a.root, a.sub_l = {'token': 't'}, mock.Mock(configured=True), mock.Mock(), mock.Mock()
        a.known_routes, a.dailies, a._community_game = set(), {}, '/games/ACR'
        self.it = {'id': 'mod-7', 'kind': 'track', 'name': 'Hill Climb', 'stages': [{'stageId': 'HillClimbFull', 'name': 'Hill Climb'}],
                   'package': {'version': '1', 'zip': {'sha256': 'ab' * 32}}, 'mod': {'id': 7, 'test': {'total': 2, 'done': 0, 'left': ['Hill Climb', 'Hill 2']}}}
        a.community_data = {'categories': [{'id': 'tracks', 'items': [self.it]}]}
        a._notify, a.look_mods, a._league_overlay_state = mock.Mock(), mock.Mock(), None
        self.save = ('HillClimbFull', 'LanciaRally037Evo2')

        def setup(_b):
            if self.save is None:
                raise app_mod.saveslot.SaveError('?')
            return {'stage': (0, self.save[0].encode(), 9), 'car': (0, self.save[1].encode(), 9)}
        self.on = lambda game, items, stage, car: [(i, None) for i in items if stage == 'HillClimbFull']
        for p in (mock.patch.object(app_mod.saveslot, 'read_save_idle'), mock.patch.object(app_mod.saveslot, 'read_setup', setup),
                  mock.patch.object(app_mod, 'ui', lambda _r, fn, *x: fn(*x) if not (x and isinstance(x[0], dict)) else fn(**x[0])),
                  mock.patch.object(app_mod.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)),
                  mock.patch.object(app_mod.drivermods, 'driven', lambda *x: self.on(*x)),
                  mock.patch.object(app_mod.drivermods, 'here', return_value=True), mock.patch.object(app_mod.drivermods, 'marked', return_value=False),
                  mock.patch.object(app_mod, 'MOD_SAVE_S', 0), mock.patch.object(app_mod.time, 'sleep')):
            p.start()
            self.addCleanup(p.stop)

    def test_sent_to_it_and_how_many_are_left_said(self):
        a = self.a
        a.api.mod_run.return_value = {'added': True, 'stage': 'Hill Climb', 'again': None, 'total': 2, 'done': 1, 'left': ['Hill 2'], 'ready': False}
        a._contribute(self.REC)
        a.api.mod_run.assert_called_once_with(7, {'sha256': 'ab' * 32, 'stageId': 'HillClimbFull', 'carId': 'LanciaRally037Evo2', 'track': 'GB Hill Climb',
                                                  'car': 'Lancia 037', 'clockMs': 200000, 'points': [[0, 0], [5, 0]]})
        a.api.contribute_route.assert_not_called()
        a.sub_l.configure.assert_called_once_with(text='Hill Climb: 1 of 2 stages driven. Still to drive: Hill 2.')
        a._notify.assert_called_once_with(True, 'Hill Climb', '1 of 2 stages driven. Still to drive: Hill 2.')
        self.assertEqual(self.it['mod']['test']['left'], ['Hill 2'])
        # on the timer in the game for a while, until the next stage is there
        a.recorder, a._league_overlay_state = None, lambda _f: ('league', '', ())
        for name in ('challenge', 'judge'):
            p = mock.patch.object(App, name, new_callable=mock.PropertyMock, return_value=None, create=True)
            p.start()
            self.addCleanup(p.stop)
        f = mock.Mock(clock_ms=200000)
        self.assertEqual(a._overlay_state(f)[2][:4], ('finished', 'HILL CLIMB', 200000, 0))
        self.assertEqual(a._overlay_state(mock.Mock(clock_ms=0))[0], 'league')
        self.assertEqual(a._overlay_state(f)[0], 'league', 'and not again')
        # the last one; a stage driven for the second time today, its route known: it is still that mod's
        a.api.mod_run.return_value = {'added': True, 'stage': 'Hill 2', 'again': None, 'total': 2, 'done': 2, 'left': [], 'ready': True}
        a._contribute(self.REC)
        self.assertIn('all required runs are completed', a.sub_l.configure.call_args.kwargs['text'])
        a._contribute(self.REC)
        self.assertEqual(a.api.mod_run.call_count, 2, 'nothing left: nothing sent')

    def test_what_the_site_or_the_save_says_against_it(self):
        a = self.a
        a.api.mod_run.side_effect = ApiError('the game calls that stage HillX', 422)
        a._contribute(self.REC)
        a._notify.assert_called_once_with(False, 'Hill Climb', 'the game calls that stage HillX')
        # no connection: tried again until there is one
        a.api.mod_run.side_effect = [ApiError('server not reachable', unreachable=True)] * 2 + [
            {'added': True, 'stage': 'Hill Climb', 'again': 'Hill 2', 'total': 2, 'done': 1, 'left': ['Hill 2'], 'ready': False}]
        a._notify.reset_mock()
        a._contribute(self.REC)
        self.assertEqual([c.args[0] for c in a._notify.call_args_list], [False, True])
        self.assertIn('Hill 2 is to be driven once more', a._notify.call_args.args[2])
        # not the file I sent in the game
        self.on = lambda *x: [(self.it, 'not that file')]
        a._contribute(self.REC)
        a._notify.assert_called_with(False, 'Hill Climb', 'not that file')
        # the save can't be read, or is of another car: which stage it was isn't known
        a.api.mod_run.reset_mock()
        for self.save in (None, ('HillClimbFull', 'MiniCooperS1275')):
            a.known_routes = set()
            a.api.contribute_route.side_effect = ApiError('not a stage of the game', 422)
            a._contribute(self.REC)
            self.assertIn("hasn't said which stage or car that was", a._notify.call_args.args[2])
        a.api.mod_run.assert_not_called()

    def test_any_other_run_is_as_before(self):
        a = self.a
        self.save = ('WelesS4HafrenSouthFullForward', 'LanciaRally037Evo2')
        a.api.contribute_route.return_value = {'added': True, 'checked': False, 'length': 5000}
        a._contribute(self.REC)
        a.api.contribute_route.assert_called_once_with(self.REC, 'WelesS4HafrenSouthFullForward')
        self.assertIn('It joins the dailies once it is checked', a.sub_l.configure.call_args.args[0]['text'] if a.sub_l.configure.call_args.args
                      else a.sub_l.configure.call_args.kwargs['text'])
        a._contribute(self.REC)
        self.assertEqual(a.api.contribute_route.call_count, 1, 'once a stage a session')
        a.api.mod_run.assert_not_called()

    def test_the_app_just_started(self):
        """The list isn't here yet, but one of mine is in the game: looked up."""
        a, data = self.a, self.a.community_data
        a.community_data, a.api.community.return_value = None, data
        a.api.contribute_route.return_value = {}
        a._contribute(self.REC)
        a.api.mod_run.assert_not_called()
        app_mod.drivermods.marked.return_value = True
        a.api.mod_run.return_value = {'added': False, 'total': 2, 'done': 2, 'left': [], 'ready': True}
        a._contribute(self.REC)
        a.api.mod_run.assert_called_once()
        a._notify.assert_not_called()


if __name__ == '__main__':
    unittest.main()


class OnScreen(unittest.TestCase):
    """The in-game displays and the timer land on a screen, whatever its size (defaults set on a 3440 x 1440 one)."""

    def test_a_position_off_the_screen_comes_into_view(self):
        from acr_daily import widgets
        hd = (0, 0, 1920, 1032)                                        # 1920 x 1080 without the taskbar
        self.assertEqual(widgets.clamp(24, 1080, 260, 190, hd), (24, 842))   # the map's old default
        self.assertEqual(widgets.clamp(4000, -20, 300, 120, hd), (1620, 0))  # left on a screen unplugged since
        self.assertEqual(widgets.clamp(60, 60, 300, 120, hd), (60, 60))      # on screen: left alone
