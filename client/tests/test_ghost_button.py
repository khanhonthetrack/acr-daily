"""The ghost cars hidden and shown while driving, with a key or a wheel's / pad's button the driver set (cardbuttons.py; Rob_russo
on Discord, 25 Dec 2026)."""
import json
import types
import unittest
from unittest import mock

from acr_daily import app as app_mod, cardbuttons, ghostui, ig_settings, ingameapp, nextcard
from acr_daily.ingamekit import check
from test_ig_settings import app, ig_for, page
from test_typing import APPUI


def driver(**cfg):
    a = app_mod.App.__new__(app_mod.App)
    a.s = {'overlay': {}, 'ghostCars': dict({'on': True, 'nowOn': True}, **cfg)}
    a.ghost_buttons, a.poke_game_mod, a.open_ghost_setup, a.ghost_setup = mock.Mock(), mock.Mock(), mock.Mock(), None
    a._overlay_buttons, a.ghostcars = lambda: None, None
    a.ingame_app = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
    a.ingame_app.app = a
    return a


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch('acr_daily.settings.save')
        self.save = p.start()
        self.addCleanup(p.stop)
        self.addCleanup(nextcard.set_keys, nextcard.DEFAULT_KEYS)     # (set_ingame_key: the whole app's, not this test's)


class Flip(Base):
    def test_a_press_hides_them_the_next_shows_them(self):
        a = driver()
        a.ingame_app.event('ghosts', '')                          # (the mod: its key pressed)
        self.assertFalse(a.ghost_cars_on())
        self.assertTrue(ghostui.config(a.s)['on'], 'only put away: the connection to the others stays')
        self.assertEqual(a.ingame_app._flash_now(), 'GHOST CARS OFF')
        a.flip_ghosts()
        self.assertTrue(a.ghost_cars_on())
        self.assertEqual(a.ingame_app._flash_now(), 'GHOST CARS ON')
        self.assertEqual(self.save.call_count, 2)
        with mock.patch.object(ingameapp.time, 'monotonic', return_value=ingameapp.time.monotonic() + ingameapp.FLASH_S):
            self.assertIsNone(a.ingame_app._flash_now())

    def test_the_names_alone(self):
        """Issue #221: the names over them hidden with a key or a button of their own, the cars stay."""
        a = driver()
        a.ingame_app.event('names', '')
        self.assertFalse(ghostui.config(a.s)['names'])
        self.assertTrue(a.ghost_cars_on())
        self.assertEqual(a.ingame_app._flash_now(), "DRIVERS' NAMES OFF")
        a.flip_names()
        self.assertTrue(ghostui.config(a.s)['names'])

    def test_each_has_a_key_of_its_own(self):
        a = driver()
        free = cardbuttons.ghost_keys(a)
        cardbuttons.set_ghost_key(a, free[0])
        self.assertNotIn(free[0], cardbuttons.ghost_keys(a, 'names'))
        cardbuttons.set_ghost_key(a, free[0], 'names')
        self.assertIsNone(cardbuttons.ghost_key(a, 'names'), 'taken')
        cardbuttons.set_ghost_key(a, free[1], 'names')
        self.assertEqual((a.ingame_app._ghost_key(), a.ingame_app._ghost_key('names')), (free[0], free[1]))

    def test_off_in_settings_a_press_puts_them_on(self):
        a = driver(on=False)
        a.flip_ghosts()
        self.assertTrue(a.ghost_cars_on())
        a.open_ghost_setup.assert_not_called()                    # (behind the game it would sit unseen)

    def test_the_switch_in_settings_shows_them_again(self):
        for turn_on in (lambda a: a.toggle_ghosts(), lambda a: ig_settings.set_ghosts(a, True)):
            a = driver(hidden=True)
            a.save_settings = mock.Mock()
            self.assertFalse(a.ghost_cars_on())
            turn_on(a)
            self.assertTrue(a.ghost_cars_on())
            a.open_ghost_setup.assert_not_called()
        a.toggle_ghosts()
        self.assertFalse(a.ghost_cars_on() or ghostui.config(a.s)['on'])

    def test_not_while_watching_nor_in_the_schools_free_drive(self):
        a = driver()
        for w, r in ((True, False), (False, True)):
            a.ghostcars = types.SimpleNamespace(_watching=lambda: w, _roaming=lambda: r)
            a.flip_ghosts()
            self.assertTrue(a.ghost_cars_on())


class Hidden(Base):
    def frame(self, roaming=False, **cfg):
        ov = ghostui.GhostOverlay.__new__(ghostui.GhostOverlay)
        f = types.SimpleNamespace(track='Fafe', clock_ms=5000, x=0, y=0, z=0)
        live = mock.Mock()
        live.others.return_value = [types.SimpleNamespace(parked=lambda _t: False)]
        ov.cfg, ov.src, ov.test, ov.game, ov.root, ov._phys = cfg, mock.Mock(read=lambda: f), True, 1, None, None
        ov.app = types.SimpleNamespace(watch=None)
        for n in ('_show', '_fine_timer', '_follow_camera', '_car_root', '_draw', '_write_ingame'):
            setattr(ov, n, mock.Mock())
        ov._locate, ov._results_at, ov._relay_due = lambda: True, lambda: None, lambda _f: True
        ov._live_link, ov._roaming, ov._app_hides = mock.Mock(return_value=live), lambda: roaming, lambda: True
        with mock.patch.object(ghostui.liveries_ui, 'mine', return_value=(None, None)):
            ov._frame()
        live.feed.assert_called_once_with(f)                      # (yours still goes to the others)
        return ov

    def test_the_mod_is_told_nobody(self):
        ov = self.frame(on=True, ingame=True, hidden=True)
        ov._write_ingame.assert_called_once_with([])
        ov._draw.assert_not_called()

    def test_shown_and_the_schools_free_drive_as_before(self):
        for kw in ({'hidden': False}, {'hidden': True, 'roaming': True}):
            ov = self.frame(on=True, ingame=True, **kw)
            ov._draw.assert_called_once()
            ov._write_ingame.assert_not_called()


class Key(Base):
    def test_none_until_picked_and_never_a_cards_key(self):
        a = driver()
        self.assertIsNone(cardbuttons.ghost_key(a))
        self.assertNotIn('F9', cardbuttons.ghost_keys(a))
        cardbuttons.set_ghost_key(a, 'F9')                        # (COMMENT's)
        self.assertIsNone(cardbuttons.ghost_key(a))
        cardbuttons.set_ghost_key(a, 'F7')
        self.assertEqual((cardbuttons.ghost_key(a), a.ingame_app._ghost_key()), ('F7', 'F7'))
        a.set_ingame_key('comment', 'F7')                         # (they swap)
        self.assertEqual((a.ingame_keys()['comment'], cardbuttons.ghost_key(a)), ('F7', 'F9'))
        cardbuttons.set_ghost_key(a, None)
        self.assertIsNone(cardbuttons.ghost_key(a))

    def test_the_mod_tells_it_back(self):
        with open(APPUI, encoding='utf-8') as f:
            s = f.read()
        self.assertIn('state.data.ghostKey', s)
        self.assertIn('tell(fkey == state.data.ghostKey and "ghosts" or "names")', s)
        self.assertIn('state.data.flash', s)

    def test_picked_in_settings(self):
        ig = ig_for(app())
        p = page(ig, 'displays')
        self.assertEqual(check(p), [])
        self.assertIn('settings.gkey:off', json.dumps(p))
        self.assertIn('settings.btn:set-ghosts', json.dumps(p))
        ig_settings.click(ig, 'gkey', 'F6')
        self.assertEqual(cardbuttons.ghost_key(ig.app), 'F6')
        ig_settings.click(ig, 'gkey', 'off')
        self.assertIsNone(cardbuttons.ghost_key(ig.app))


class Wheel(Base):
    def test_one_press_one_change(self):
        b = cardbuttons.GhostButton()
        b.buttons = mock.Mock()
        held = b.buttons.held
        s = {'overlay': {'inGameButtons': {'ghosts': 'j:046d:c24f:7'}}}
        held.return_value = {'j:046d:c24f:7'}
        self.assertFalse(b.tick(s, True), 'held as the stage starts')
        held.return_value = set()
        self.assertFalse(b.tick(s, True))
        held.return_value = {'j:046d:c24f:7'}
        self.assertEqual([b.tick(s, True) for _ in range(3)], [True, False, False])
        held.return_value = set()
        b.tick(s, True)
        held.reset_mock()
        self.assertFalse(b.tick(s, False) or b.tick(s, True, capturing=True) or b.tick({}, True))
        held.assert_not_called()                                  # (no controller looked at off the stage, or with none set)

    def test_only_its_own_device_is_looked_at(self):
        b = cardbuttons.Buttons.__new__(cardbuttons.Buttons)
        b._pad_next, b._was = {}, set()
        up = (0,) * 6
        b.joys = types.SimpleNamespace(states=mock.Mock(return_value={
            0: (0x046D, 0xC24F, up, 1 << 6, 0xFFFF), 1: (0x1234, 0x0001, up, 1 << 6, 0xFFFF)}))
        b.xinput = types.SimpleNamespace(XInputGetState=mock.Mock(return_value=1167))   # (no pad)
        self.assertEqual(b.held(only='j:046d:c24f:7'), {'j:046d:c24f:7'})
        b.xinput.XInputGetState.assert_not_called()
        b.held(only='x:4096')
        b.held(only='x:4096')
        self.assertEqual((b.joys.states.call_count, b.xinput.XInputGetState.call_count), (1, 4), 'empty slots not asked every time')
        self.assertEqual(len(b.held()), 2)


if __name__ == '__main__':
    unittest.main()
