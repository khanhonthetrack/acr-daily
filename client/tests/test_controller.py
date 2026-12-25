"""What a run is steered with (controller.py): the controller whose axis moves with the car's steering."""
import math
import unittest

from acr_daily import assists, controller

WHEEL, PAD, PAD_JOY, KEYS = ('wheel', 'j0', 0), ('gamepad', 'x0', 0), ('wheel', 'j1', 0), ('keyboard', 'keys', 0)


class Devs(object):
    def __init__(self):
        self.now = {}

    def read(self):
        return dict(self.now)


def drive(how, seconds=60, still=()):
    """A minute of bends: how(want, t) -> the controllers' axes for the steering wanted; the car's follows, smoothed."""
    d = Devs()
    s = controller.Steering(d)
    steer = 0.0
    for i in range(seconds * 20):
        t = i / 20.0
        want = 0.6 * math.sin(t * 0.9) * math.cos(t * 0.37) + 0.15 * math.sin(t * 3.1)
        d.now = {k: 0.0 for k in still}
        d.now.update(how(want, t))
        target = next((v for k, v in d.now.items() if k not in still and k[1] != 'pedals'), 0.0)
        steer += (target - steer) * 0.25                      # (the game a moment behind)
        s.note(steer, now=t)
    return s.result()


class Which(unittest.TestCase):
    def test_a_wheel_with_a_pad_plugged_in(self):
        self.assertEqual(drive(lambda w, t: {WHEEL: w}, still=(PAD, KEYS)), 'wheel')

    def test_a_wheel_the_other_way_round(self):
        d = Devs()
        s = controller.Steering(d)
        for i in range(600):
            d.now = {WHEEL: -math.sin(i / 9.0)}
            s.note(math.sin(i / 9.0), now=i / 10.0)
        self.assertEqual(s.result(), 'wheel')

    def test_a_pad_with_a_wheel_plugged_in(self):
        self.assertEqual(drive(lambda w, t: {PAD: w}, still=(WHEEL, KEYS)), 'gamepad')

    def test_a_pad_windows_shows_twice(self):
        self.assertEqual(drive(lambda w, t: {PAD_JOY: w, PAD: w}, still=(KEYS,)), 'gamepad')

    def test_keys(self):
        key = lambda w, t: {KEYS: 1.0 if w > 0.2 else -1.0 if w < -0.2 else 0.0,
                            ('wheel', 'pedals', 2): math.sin(t * 1.7)}
        self.assertEqual(drive(key, still=(WHEEL, PAD)), 'keyboard')

    def test_not_known(self):
        self.assertIsNone(drive(lambda w, t: {WHEEL: w}, seconds=4), 'too short')
        self.assertIsNone(drive(lambda w, t: {}, still=(WHEEL, PAD, KEYS)), 'nothing moved')
        self.assertIsNone(controller.Steering(Devs()).result())

    def test_into_the_result(self):
        n = assists.Noted()
        n.steering = controller.Steering(Devs())
        for i in range(300):
            n.steering.devices.now = {PAD: math.sin(i / 9.0)}
            n.steered(math.sin(i / 9.0), now=i / 10.0)
        self.assertEqual(n.result()['controller'], 'gamepad')


class Kinds(unittest.TestCase):
    def test_by_ids_and_name(self):
        for vid, pid, name, kind in ((0x046D, 0xC24F, 'Logitech G29 Driving Force Racing Wheel USB', 'wheel'),
                                     (0x0EB7, 0x0020, 'FANATEC Wheel', 'wheel'), (0x346E, 0x0004, 'MOZA R5 Base', 'wheel'),
                                     (0x16D0, 0x0D5A, 'Simucube 2 Pro', 'wheel'), (0x1234, 1, '', 'wheel'),
                                     (0x054C, 0x0CE6, 'Wireless Controller', 'gamepad'),
                                     (0x045E, 0x02FF, 'Controller (Xbox One For Windows)', 'gamepad'),
                                     (0x046D, 0xC218, 'Logitech RumblePad 2 USB', 'gamepad'),
                                     (0x0079, 0x0006, 'Generic USB Gamepad', 'gamepad')):
            self.assertEqual(controller.kind_of(vid, pid, name), kind, name)


if __name__ == '__main__':
    unittest.main()
