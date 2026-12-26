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
        self.assertEqual(L.legacy.cget('text'), 'LEGACY MENU')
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

    def test_the_launcher_still_fits_its_window(self):
        """LEGACY MENU beside the steps, no line more: all of it still in 520 x 680, an update's button shown too (a line
        of its own made it 719 px), beside ACR LAUNCHER."""
        L = self.L
        L.show()
        L._offer('0.2.20')
        self.root.update_idletasks()
        k = self.root.winfo_fpixels('1i') / 96
        self.assertLessEqual(L.f.winfo_reqheight(), round(self.launcher.SIZE[1] * k))

    def test_beside_the_steps_in_every_language(self):
        """The longest step and LEGACY MENU side by side in the launcher's 520 px, in every language."""
        import json
        import tkinter.font as tkfont
        from acr_daily import app as app_mod
        loc = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'acr_daily', 'locales')
        k = self.root.winfo_fpixels('1i') / 96
        text = tkfont.Font(root=self.root, family=app_mod.FONT, size=10)
        cond = tkfont.Font(root=self.root, family=app_mod.FONT_C, size=10)
        room = (self.launcher.SIZE[0] - 56) * k
        steps = ('Press PLAY to start the game.', 'In its main menu, go to MULTIPLAYER.', 'Press the ACR DAILY tile.')
        for code in ['en'] + sorted(n[:-5] for n in os.listdir(loc) if n.endswith('.json')):
            d = {}
            if code != 'en':
                with open(os.path.join(loc, code + '.json'), encoding='utf-8') as f:
                    d = json.load(f)
            step = max(text.measure(d.get(x) or x) for x in steps) + cond.measure('00') + 8 * k + 8 * k
            button = cond.measure(d.get('LEGACY MENU') or 'LEGACY MENU') + 2 * (14 * k + 1) + 12 * k
            self.assertLessEqual(step + button, room, code)
            # ACR LAUNCHER with its words under them; beside an update, without
            name = tkfont.Font(root=self.root, family=app_mod.FONT_C, size=11).measure
            card = name('ACR LAUNCHER') + tkfont.Font(root=self.root, family=app_mod.FONT, size=11).measure('\u2197') + (10 + 18 + 7 + 10 + 14 + 2) * k
            self.assertLessEqual(card + 12 * k + text.measure(d.get('Its tracks and cars can be driven here') or 'Its tracks and cars can be driven here'), room, code)
            self.assertLessEqual(card + 8 * k + name((d.get('UPDATE TO %s') or 'UPDATE TO %s') % '0.2.34') + 28 * k, room, code)

    def test_acr_launchers_icon_once_it_is_on_the_pc(self):
        from PIL import Image
        from acr_daily import acrlauncher
        L = self.L
        with mock.patch.object(acrlauncher, 'icon', return_value=None) as icon:
            L.show()
            self.assertEqual((L.mods_logo.winfo_manager(), L.mods_logo.image), ('', None))
            icon.side_effect = lambda px: Image.new('RGBA', (px, px), 'red')
            L._show_mods_logo()
        self.assertEqual(L.mods_logo.winfo_manager(), 'pack')
        self.assertLess(L.mods.pack_slaves().index(L.mods_logo), L.mods.pack_slaves().index(L.mods_name))
        L._offer('0.2.34')                                          # (beside an update too, in the window's height)
        self.root.update_idletasks()
        self.assertLessEqual(L.f.winfo_reqheight(), round(self.launcher.SIZE[1] * self.root.winfo_fpixels('1i') / 96))

    def test_acr_launchers_setup_on_its_way(self):
        L = self.L
        L.show()
        L.mods_progress(0.4)
        self.assertEqual((L.mods_name.cget('text'), L.mods_bar.winfo_manager(), L.mods_bar.frac), ('ACR LAUNCHER  40 %', 'place', 0.4))
        L._offer('0.2.34')                                          # (beside an update: the figure alone)
        self.root.update_idletasks()
        self.assertLessEqual(L.f.winfo_reqheight(), round(self.launcher.SIZE[1] * self.root.winfo_fpixels('1i') / 96))
        L.mods_progress(None)
        self.assertEqual((L.mods_name.cget('text'), L.mods_bar.winfo_manager()), ('ACR LAUNCHER', ''))

    def test_acr_launcher_is_opened_from_its_card(self):
        L, seen = self.L, []
        self.a.launcher_open = lambda it=None: seen.append(it)
        L.show()
        self.assertIn('ACR LAUNCHER', texts(L.f))
        self.root.update_idletasks()
        for w in (L.mods, *L.mods.winfo_children()):                 # (its words are the button too)
            self.assertTrue(w.bind('<Button-1>'))
        L._offer('0.2.34')
        self.assertEqual((L.mods_said.winfo_manager(), L.upd.winfo_manager()), ('', 'pack'))
        L._offer(None)
        self.assertEqual((L.mods_said.winfo_manager(), L.upd.winfo_manager()), ('pack', ''))


if __name__ == '__main__':
    unittest.main()
