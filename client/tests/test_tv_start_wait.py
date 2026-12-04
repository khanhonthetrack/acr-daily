"""TV: every car standing at its start line -> the studio and the flyover until one moves (the TV watch of 3 Dec 2026:
one car at 0:00.0 on screen, cockpit camera, for minutes)."""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import watch


def car(i, run=-5, standing=True, pre=False):
    return NS(id=i, run=run, standing=standing, pre=pre, sid=str(i))


class StartWait(unittest.TestCase):
    def setUp(self):
        self.w = watch.Watch(mock.Mock())
        self.w.on, self.w.tv, self.w.target = True, True, 1

    def follow(self, ds, now, talking=False):
        with mock.patch.object(self.w, 'drivers', return_value=ds), \
                mock.patch('acr_daily.commentator.talking', return_value=talking), \
                mock.patch('acr_daily.watch.time.monotonic', return_value=now):
            return self.w.followed()

    def test_a_car_waiting_at_the_start_is_left_for_the_studio(self):
        ds = [car(1)]
        self.assertIs(self.follow(ds, 100.0), ds[0])                       # (just there: shown)
        self.assertIs(self.follow(ds, 100.0 + watch.PARKED_S - 1), ds[0])
        self.assertIsNone(self.follow(ds, 100.0 + watch.PARKED_S + 1))      # (still waiting: the studio)
        self.assertTrue(self.w.start_parked)
        go = [car(1, run=77, standing=False)]                               # (off it goes: the car at once)
        self.assertIs(self.follow(go, 200.0), go[0])
        self.assertFalse(self.w.start_parked)

    def test_not_mid_line(self):
        ds = [car(1)]
        self.follow(ds, 100.0)
        self.assertIs(self.follow(ds, 100.0 + watch.PARKED_S + 1, talking=True), ds[0])
        self.assertIsNone(self.follow(ds, 100.0 + watch.PARKED_S + 3))

    def test_a_car_driving_or_on_its_way_keeps_the_screen(self):
        ds = [car(1), car(2, run=40, standing=False)]                     # (another one driving)
        self.follow(ds, 100.0)
        self.assertIsNotNone(self.follow(ds, 100.0 + watch.PARKED_S + 5))
        ds = [car(1, pre=True)]                                            # (driving to the start)
        self.follow(ds, 300.0)
        self.assertIsNotNone(self.follow(ds, 300.0 + watch.PARKED_S + 5))

    def test_only_on_tv(self):
        self.w.tv = False
        ds = [car(1)]
        self.follow(ds, 100.0)
        self.assertIs(self.follow(ds, 100.0 + watch.PARKED_S + 5), ds[0])


class NextStage(unittest.TestCase):
    """TV's move by NEXT STAGE: the game between its stages is in its menus, not WATCH left (the user, 3 Dec 2026: after
    "moving to another daily" no more talking, no replay, no overlay: WATCH, and with it TV, had ended)."""

    def overlay(self, w, menus):
        from acr_daily import ingameapp
        me = NS(app=NS(watch=w, _on_stage=lambda: False), _in_menus=lambda: menus)
        ingameapp.InGameApp.watch_overlay(me)

    def test_the_menus_between_tvs_stages_keep_watch_on(self):
        w = watch.Watch(mock.Mock())
        w.start('daily', 2)
        w.tv = True
        w.next_stage()
        self.overlay(w, menus=False)                 # (still on the stage left)
        self.overlay(w, menus=True)                  # (the game between its stages)
        self.assertTrue(w.on)
        self.overlay(w, menus=False)                 # (the next stage)
        self.assertTrue(w.on_stage)

    def test_leaving_by_hand_still_ends_it(self):
        w = watch.Watch(NS(ghostcars=None))
        w.start('daily', 1)
        self.overlay(w, menus=False)
        self.overlay(w, menus=True)
        self.assertFalse(w.on)
        w.start('daily', 1)                          # (long after a move: as before)
        w.next_stage(now=0.0)
        self.overlay(w, menus=False)
        self.overlay(w, menus=True)
        self.assertFalse(w.on)


class CompareColours(unittest.TestCase):
    """TV's comparison: the faster car's name red over it, the other's blue (the user, 3 Dec 2026)."""

    def test_the_two_cars_red_and_blue(self):
        from acr_daily import ghostui, tvshow
        fast, slow = NS(id=tvshow.REPLAY2_ID), NS(id=9001)
        slow.pair = [fast]
        c = tvshow.Clip(slow, 'compare', 'Ott', 0.0, None, 0.6)
        me = NS(app=NS(watch=NS(replay=slow)))
        with mock.patch.object(tvshow.director, 'clip', c):
            got = ghostui.GhostOverlay._compare_colours(me)
        self.assertEqual(got, {'L%d' % tvshow.REPLAY2_ID: 'E30613', 'L9001': '0A84FF'})
        with mock.patch.object(tvshow.director, 'clip', tvshow.Clip(slow, 'crash', 'Ott', 0.0, None, 0.5)):
            self.assertEqual(ghostui.GhostOverlay._compare_colours(me), {})


class BackOnTheRoad(unittest.TestCase):
    """After a replay, "Back on the road!" only with a car on the stage (the TV watch of 3 Dec 2026: said going back
    to the studio)."""

    def test_only_with_a_car_to_go_back_to(self):
        from acr_daily import tvshow
        w = NS(drivers=lambda: [])
        self.assertFalse(tvshow._back_on_road(w, None))
        self.assertFalse(tvshow._back_on_road(w, 5))
        w = NS(drivers=lambda: [NS(fin_ms=None)])
        self.assertTrue(tvshow._back_on_road(w, 5))
        w = NS(drivers=lambda: [NS(fin_ms=1000)])          # (only a finished car standing there)
        self.assertFalse(tvshow._back_on_road(w, 5))


class ResumeVoice(unittest.TestCase):
    """Going back to a cut chat: "As I was saying" by someone who had said something in it (TV 3 Dec 2026)."""

    def test_who_says_as_i_was_saying(self):
        from acr_daily import commentator
        lines = [{'id': 'a', 'sc': 's', 'v': 'colour'}, {'id': 'b', 'sc': 's', 'v': 'reporter'},
                 {'id': 'c', 'sc': 's', 'v': 'colour'}, {'id': 'd', 'sc': 's', 'v': 'reporter'}]
        bank = NS(scenes={'s': {'lines': lines}})
        self.assertEqual(commentator._resume_voice(bank, lines[1:]), 'colour')     # (Jimmie hadn't spoken: Ava)
        self.assertEqual(commentator._resume_voice(bank, lines[3:]), 'reporter')   # (he had)
        self.assertEqual(commentator._resume_voice(bank, lines), 'colour')


class NoDriveLineAfterTheFinish(unittest.TestCase):
    def test_finished_car_not_cheered_on(self):
        from acr_daily import commentator
        b = NS(bank=object(), replay=False, _drive_key='x')
        car = {'sid': '7', 'name': 'zebra_hun', 'fin_ms': 184489, 'standing': False}
        self.assertFalse(commentator.Booth._name_drive(b, car, 100.0))
        self.assertIsNone(b._drive_key)


if __name__ == '__main__':
    unittest.main()
