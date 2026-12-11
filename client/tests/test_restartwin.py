"""The window while the app closes the game to set something up and starts it again (restartwin.py; the user, 11 Dec
2026: "DONT LET USER BE CONFUSED AFTER THE GAME JUST CLOSES")."""
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import restartwin, saveslot


def display():
    try:
        r = tk.Tk()
        r.withdraw()
        return r
    except tk.TclError:
        return None


class Steps(unittest.TestCase):
    def test_the_step_under_way(self):
        self.assertEqual(restartwin.steps(False, False, False), 0)
        self.assertEqual(restartwin.steps(True, False, False), 1)
        self.assertEqual(restartwin.steps(True, True, False), 2)
        self.assertEqual(restartwin.steps(True, True, True), 3)


@unittest.skipIf(os.environ.get('DISPLAY') is None and os.name != 'nt', 'no display')
class Window(unittest.TestCase):
    def setUp(self):
        self.root = display()
        if self.root is None:
            self.skipTest('no display')
        self.addCleanup(self.root.destroy)
        self.said = tk.Label(self.root, text='Closing Assetto Corsa Rally... (3 s)')
        self.app = NS(root=self.root, sub_l=self.said, to_front=mock.Mock())
        self.t = [1000.0]

    def test_closing_setting_up_starting_then_gone(self):
        with mock.patch.object(saveslot, 'game_running', return_value=True), mock.patch.object(saveslot, 'LAUNCHED_AT', None):
            w = restartwin.RestartWindow(self.app, 'R4', now=lambda: self.t[0])
            self.assertTrue(w.win.winfo_exists())
            self.assertIn('R4', w.title_l.cget('text'))
            self.assertEqual(w.state(running=True, launched_at=0), 0, 'the game still up: closing it')
            self.assertEqual(w.state(running=False, launched_at=0), 1, 'closed: setting up')
            self.said.configure(text='Putting the new stage into the game...')
            with mock.patch.object(saveslot, 'game_running', return_value=False):
                w._tick()
            self.assertIn('Putting the new stage', w.detail.cget('text'))
            self.assertEqual(w.rows[0][0].cget('text'), '✓')
            self.t[0] += 60
            self.assertEqual(w.state(running=False, launched_at=self.t[0]), 2, 'the app started the game: starting')
            self.assertEqual(w.state(running=True, launched_at=self.t[0]), 3, 'it runs again: done')
        with mock.patch.object(saveslot, 'game_running', return_value=True), \
                mock.patch.object(saveslot, 'LAUNCHED_AT', self.t[0]):
            w._tick()
            self.assertIn('ready', w.detail.cget('text'))
            self.t[0] += restartwin.DONE_S + 1
            w._tick()
        self.assertFalse(w.alive, 'gone by itself once the game is back')
        self.assertIsNone(restartwin.RestartWindow.current)

    def test_one_window_and_it_stays_when_nothing_starts_the_game(self):
        with mock.patch.object(saveslot, 'game_running', return_value=False), mock.patch.object(saveslot, 'LAUNCHED_AT', None):
            a = restartwin.open_for(self.app, 'TT1')
            b = restartwin.open_for(self.app, 'REMIX')
            self.assertIs(a, b)
            self.assertIn('REMIX', a.title_l.cget('text'))
            self.said.configure(text="The stage couldn't be put into the game: no space")
            self.t[0] += 300
            a._tick()
            self.assertTrue(a.alive, 'a failure: the words stay up until closed')
            self.assertIn("couldn't", a.detail.cget('text'))
            a._show_app()
            self.app.to_front.assert_called_once()
            a.close()
        self.assertFalse(a.alive)


if __name__ == '__main__':
    unittest.main()
