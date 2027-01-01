"""A question asked on START of DRIVE's set-up screen (a time trial's entry: report #849): YES does START again, the screen still there for it."""
import tkinter.messagebox as tk_messagebox
import unittest
from unittest import mock

from acr_daily import ig_prep, ig_tt, ingameapp


class QuestionsOnStart(unittest.TestCase):
    def setUp(self):
        ig = self.ig = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
        ig.app, ig.shown, ig.dialog, ig._stage_n = mock.Mock(), True, None, 0
        ig._running, ig._agreed, ig._patched = None, {}, False
        for n in ('showinfo', 'showwarning', 'showerror', 'askyesno', 'askokcancel', 'askyesnocancel', 'askretrycancel', 'askquestion'):
            p = mock.patch.object(tk_messagebox, n, getattr(tk_messagebox, n))
            p.start()
            self.addCleanup(p.stop)
        from tkinter import simpledialog
        p = mock.patch.object(simpledialog, 'askstring', simpledialog.askstring)
        p.start()
        self.addCleanup(p.stop)
        ig.questions()
        self.driven, self.answers = [], []
        ig.app.tt = {2: {'ch': {}}}

        def drive(slot):
            yes = tk_messagebox.askyesno('ACR Daily', 'Enter TT2 for 200 credits?')
            self.answers.append(yes)
            if yes:
                self.driven.append(slot)
        ig.app.tt_drive = drive
        p = mock.patch.object(ig_prep, '_what', return_value=('TT2', 'x', 'y', None, None, None))
        p.start()
        self.addCleanup(p.stop)
        ig.prep = {'kind': 'tt', 'key': 2}

    def start(self):
        self.ig.run(lambda: ig_prep.click(self.ig, 'start', None))

    def test_yes_enters_and_drives(self):
        self.start()
        self.assertEqual(self.driven, [])
        self.assertIsNotNone(self.ig.dialog, 'asked in the game')
        fn = self.ig.dialog['go'][1]
        self.ig.dialog = None
        self.ig.run(fn)
        self.assertEqual(self.driven, [2], 'YES: entered, and on to the stage')
        self.assertIsNone(self.ig.prep, 'the set-up screen is closed')

    def test_two_questions_one_after_the_other(self):
        ask = tk_messagebox.askyesno

        def drive(slot):
            if ask('ACR Daily', 'one?') and ask('ACR Daily', 'two?'):
                self.driven.append(slot)
        self.ig.app.tt_drive = drive
        self.start()
        for _ in range(2):
            fn, self.ig.dialog = self.ig.dialog['go'][1], None
            self.ig.run(fn)
        self.assertEqual((self.driven, self.ig.prep), ([2], None))

    def test_no_does_nothing_and_a_page_without_the_screen_as_before(self):
        self.start()
        self.ig.dialog = None                                 # (NO)
        self.assertEqual((self.driven, self.ig.prep), ([], None))
        self.ig.run(lambda: self.ig.app.tt_drive(2))          # (a button of a page's own, no set-up screen)
        fn, self.ig.dialog = self.ig.dialog['go'][1], None
        self.ig.run(fn)
        self.assertEqual((self.driven, self.ig.prep), ([2], None))


if __name__ == '__main__':
    unittest.main()
