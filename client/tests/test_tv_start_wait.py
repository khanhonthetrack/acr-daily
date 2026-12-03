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


if __name__ == '__main__':
    unittest.main()
