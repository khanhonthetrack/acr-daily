"""A DRIVE the running game refused, pressed in the app's window (the pages not on screen): the old way is asked in the
window, but after the in-game tick that saw the refusal has run (14 Dec 2026: asked from inside it, the question sat
unseen behind the game and the app's link to the game froze until it was answered)."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import app as appmod


class DriveFail(unittest.TestCase):
    def test_the_old_way_is_asked_after_the_tick(self):
        later, fails = [], []
        ig = mock.Mock(shown=False)
        ig.drive.side_effect = lambda setup, ok, fail: fails.append(fail)
        fake = NS(ingame_app=ig, sub_l=mock.Mock(), root=NS(after=lambda ms, fn: later.append(fn)))
        old_way = mock.Mock()
        appmod.App.ingame_drive(fake, {'stages': []}, lambda: None, 'TT1', old_way)
        with mock.patch.object(appmod.messagebox, 'askyesno', return_value=True) as ask:
            fails[0]("not in the game's main menu")
            ask.assert_not_called()                      # (not from inside the tick)
            self.assertIn('main menu', fake.sub_l.configure.call_args.kwargs['text'])
            self.assertEqual(len(later), 1)
            later[0]()
            ask.assert_called_once()
        old_way.assert_called_once()


if __name__ == '__main__':
    unittest.main()
