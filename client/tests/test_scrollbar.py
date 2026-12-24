"""The bar beside a page that scrolls (tiles.ScrollArea): dragged, clicked, Page Up / Page Down (Woldy4 on Discord, 24 Dec
2026: DOWNLOADS wouldn't scroll, the mouse on the bar)."""
import tkinter as tk
import types
import unittest
from unittest import mock

from acr_daily import downloads
from acr_daily.tiles import ScrollArea


class Bar(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.addCleanup(self.root.destroy)
        self.root.geometry('400x300+0+0')

    def area(self, tall, parent=None):
        a = ScrollArea(parent or self.root, '#000000')
        a.outer.pack(fill='both', expand=True)
        tk.Frame(a.inner, height=tall, width=50).pack()
        self.root.update()
        return a

    def test_dragged_to_the_end_and_back(self):
        a = self.area(3000)
        top, bottom, h = a._handle()
        self.assertGreaterEqual(bottom - top, a.HANDLE_MIN)
        a.bar.event_generate('<Button-1>', x=6, y=int(top) + 5)
        a.bar.event_generate('<B1-Motion>', x=6, y=h)
        self.assertAlmostEqual(a.cv.yview()[1], 1.0, delta=0.01)
        a.bar.event_generate('<B1-Motion>', x=6, y=0)
        self.assertEqual(a.cv.yview()[0], 0.0)
        a.bar.event_generate('<ButtonRelease-1>', x=6, y=0)
        a.bar.event_generate('<B1-Motion>', x=6, y=h)
        self.assertEqual(a.cv.yview()[0], 0.0, 'let go')

    def test_a_click_under_the_handle_a_page_down_over_it_up(self):
        a = self.area(3000)
        a.bar.event_generate('<Button-1>', x=6, y=a._handle()[2] - 2)
        first = a.cv.yview()[0]
        self.assertTrue(0.05 < first < 0.2, first)
        a.bar.event_generate('<ButtonRelease-1>', x=6, y=0)
        a.bar.event_generate('<Button-1>', x=6, y=0)
        self.assertLess(a.cv.yview()[0], 0.01)           # (Tk's pages, in steps of 20 pixels)

    def test_the_handle_of_a_very_long_page_reaches_both_ends(self):
        a = self.area(20000)
        self.assertEqual(a._handle()[0], 0)
        a.cv.yview_moveto(1)
        top, bottom, h = a._handle()
        self.assertAlmostEqual(bottom, h, delta=0.5)
        self.assertAlmostEqual(bottom - top, a.HANDLE_MIN, delta=0.5)

    def test_page_down_goes_to_the_page_on_top(self):
        under = self.area(3000)
        over = tk.Frame(self.root)
        over.place(x=0, y=0, relwidth=1, relheight=1)
        top = self.area(2000, over)
        with mock.patch.object(self.root, 'winfo_pointerxy', return_value=(-5, -5)):
            self.assertIs(ScrollArea.in_front(self.root), top)
            over.destroy()
            self.root.update()
            self.assertIs(ScrollArea.in_front(self.root), under)


class Drives(unittest.TestCase):
    def test_one_drive_written_two_ways_is_listed_once(self):
        page = types.SimpleNamespace(app=types.SimpleNamespace(_community_game='c:\\steam\\ACR'))
        with mock.patch.object(downloads.dlfolder, 'root', return_value='C:\\Users\\Me\\ACR'), \
                mock.patch.object(downloads.os.path, 'abspath', lambda p: p), \
                mock.patch.object(downloads.os.path, 'splitdrive', lambda p: (p[:2], p[2:])), \
                mock.patch.object(downloads.shutil, 'disk_usage', return_value=mock.Mock(free=5 << 30)):
            words = downloads.DownloadsPage._free(page)
        self.assertEqual(words.count(' free on '), 1)
        self.assertIn('C:', words)


if __name__ == '__main__':
    unittest.main()
