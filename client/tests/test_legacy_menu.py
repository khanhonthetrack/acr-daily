"""LEGACY MENU (launcher.py): the app's whole window as before 0.2.19, where the dailies, the time trial and the
community events are browsed and DRIVE started without the game (a player, 18 Dec 2026); its header's LAUNCHER goes
back."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_communityui import Community  # noqa: E402
from test_inbox import texts  # noqa: E402


def load_tests(loader, tests, pattern):
    """Only this file's own tests (Community's are test_communityui's)."""
    return unittest.TestSuite(LegacyMenu(n) for n in loader.getTestCaseNames(LegacyMenu) if n in LegacyMenu.__dict__)


class LegacyMenu(Community):
    def setUp(self):
        super().setUp()
        from acr_daily import app as app_mod, launcher
        from acr_daily.app import App
        a = self.a
        a.s = {}
        a._save_window = App._save_window.__get__(a, App)
        lc = a.licences = mock.Mock(data={'licences': []}, batch=None, phase='idle')
        lc.batching.return_value = lc.busy.return_value = False
        a.downloads = None
        a.open_home = mock.Mock()
        a.to_front = mock.Mock()
        self.launcher = launcher
        self.L = a.launcher = launcher.Launcher(a)
        self.root.geometry('1200x800+10+20')
        for p in (mock.patch.object(launcher.saveslot, 'game_running', return_value=False),
                  mock.patch.object(app_mod.settings, 'save'), mock.patch.object(self.root, 'after')):
            p.start()
            self.addCleanup(p.stop)

    def test_the_whole_window_and_back(self):
        a, L = self.a, self.L
        L.show()
        self.assertIn('LEGACY MENU', texts(L.f))
        self.assertEqual(L.legacy.name.cget('text'), 'LEGACY MENU')
        L.open_legacy()                                             # (its click: the window is never mapped here)
        self.assertFalse(L.on)                                      # (the launcher put away)
        self.assertEqual(L.f.winfo_manager(), '')
        a.open_home.assert_called_once_with()                       # (HOME: the dailies, the time trial...)
        a.to_front.assert_called_once_with()
        k = self.root.winfo_fpixels('1i') / 96
        self.root.update_idletasks()
        self.assertGreaterEqual(int(self.root.geometry().split('x')[0]), round(960 * k))
        a.back_to_launcher()                                        # (its header's LAUNCHER)
        self.assertTrue(L.on)
        self.assertEqual(L.f.winfo_manager(), 'place')

    def test_the_header_has_launcher(self):
        self.assertIn('‹  LAUNCHER', texts(self.root))
        self.a.launcher = None                                      # (no launcher: nothing happens)
        self.a.back_to_launcher()

    def fits(self):
        self.root.update_idletasks()
        self.assertLessEqual(self.L.f.winfo_reqheight(), round(self.launcher.SIZE[1] * self.root.winfo_fpixels('1i') / 96))

    def test_four_tiles_like_a_phone_s(self):
        """The user, 26 Dec 2026: "make it all icons with buttons to click, like on a smart phone"."""
        L, a, opened = self.L, self.a, []
        a.launcher_open = lambda it=None: opened.append(it)
        L.show()
        tiles = (L.dl_button, L.mods, L.legacy, L.news)
        self.assertEqual([t.name.cget('text') for t in tiles], ['DOWNLOADS', 'ACR LAUNCHER', 'LEGACY MENU', "WHAT'S NEW"])
        for t in tiles:
            self.assertTrue(t.pic.cget('image'), t.name.cget('text'))
            for w in (t.f, t.pic, t.name, t.bar):                    # (its picture and its name are the button too)
                self.assertTrue(w.bind('<Button-1>'))
            at = t.pic.winfo_reqwidth()
            t.look(True)
            self.assertEqual(t.pic.winfo_reqwidth(), at, 'bigger in the room it has: nothing moves')
            t.look(False)
        self.fits()
        self.root.update_idletasks()
        tall, one = L.f.winfo_reqheight(), L.play.winfo_reqheight()
        L._offer('0.2.34')                                          # (an update's button too)
        self.assertEqual(L.upd.winfo_manager(), 'pack')
        self.fits()
        self.assertLessEqual(L.f.winfo_reqheight(), tall + L.upd.winfo_reqheight() + 8 - 32)      # (Windows' letters are taller: tight there)
        L._offer(None)
        self.root.update_idletasks()
        self.assertEqual((L.f.winfo_reqheight(), L.play.winfo_reqheight()), (tall, one))
        self.assertEqual(L.upd.winfo_manager(), '')

    def test_what_waits_in_downloads_is_counted_on_its_tile(self):
        L = self.L
        L.show()
        none = L.dl_button.pic.cget('image')
        with mock.patch.object(self.a.downloads, 'updates', return_value=3):
            L._refresh()
        self.assertEqual(L.dl_button.badge, 3)
        self.assertNotEqual(L.dl_button.pic.cget('image'), none)
        for n in (0, 12):
            L.dl_button.count(n)
            self.assertTrue(L.dl_button.pic.cget('image'))

    def test_the_names_under_the_tiles_in_every_language(self):
        import json
        import tkinter.font as tkfont
        from acr_daily import app as app_mod
        loc = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'acr_daily', 'locales')
        name = tkfont.Font(root=self.root, family=app_mod.FONT_C, size=11)
        room = self.launcher.DOOR_W * self.root.winfo_fpixels('1i') / 96
        self.assertLessEqual(4 * self.launcher.DOOR_W, self.launcher.SIZE[0] - 56)
        for code in sorted(n for n in os.listdir(loc) if n.endswith('.json')):
            with open(os.path.join(loc, code), encoding='utf-8') as f:
                d = json.load(f)
            for x in ('DOWNLOADS', 'LEGACY MENU', "WHAT'S NEW"):     # (two lines at most, no word cut)
                for word in (d.get(x) or x).split():
                    self.assertLessEqual(name.measure(word), room, (code, word))

    def test_a_tile_without_its_picture(self):
        """ACR Launcher's logo can't be read: a drawing of ours; no picture at all: the names alone."""
        from acr_daily import acrlauncher
        with mock.patch.object(acrlauncher, 'icon', return_value=None):
            self.L.show()
        self.assertTrue(self.L.mods.pic.cget('image'))
        with mock.patch.object(self.launcher, 'tile_picture', side_effect=OSError):
            self.L.news.count(1)
        self.assertEqual((self.L.news.pic.cget('image'), self.L.news.name.cget('text')), ('', "WHAT'S NEW"))

    def test_acr_launchers_setup_on_its_way(self):
        L = self.L
        L.show()
        L.mods_progress(0.4)
        self.assertEqual((L.mods.name.cget('text'), L.mods.bar.winfo_manager(), L.mods.bar.frac), ('40 %', 'place', 0.4))
        self.fits()
        L.mods_progress(None)
        self.assertEqual((L.mods.name.cget('text'), L.mods.bar.winfo_manager()), ('ACR LAUNCHER', ''))


if __name__ == '__main__':
    unittest.main()
