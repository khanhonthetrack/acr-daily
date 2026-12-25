"""What a run was driven with, for its result: ABS, traction control and the camera, as the game mod reads them while
the stage clock runs (ingamehud.ModPulse: aids, dash, camera). Sent with the run ('assists'); the website shows each
as an icon, lit when used, on a daily's and a time trial stage's results once they are over (the user, 20 Dec 2026,
as EA's F1 games show assists on their time trial boards).

    {'abs': True / False / None, 'tc': ..., 'cockpit': ..., 'controller': 'wheel' / 'gamepad' / 'keyboard' / None}

None: never read (no game mod running, an older one). ABS / TC: True once seen on at any moment, in the race's aids or
on the car's dash. cockpit: True when every camera read was a cockpit one (cockpit or dashboard, main.lua
COCKPIT.classify), False once another was on for OUTSIDE_S or longer (a blink as the camera cycles past one doesn't
count); the game's own film cameras (the countdown's fly-by: id 8) are neither. controller: what the car was steered
with (controller.py)."""
import time

from . import controller

AIDS = ('abs', 'tc')
CINE = 8                 # main.lua: AcrCineCameraComponent (menus, the countdown's fly-by)
OUTSIDE_S = 1.0          # another camera on this long: not driven in the cockpit


class Noted(object):
    def __init__(self):
        self.seen = {k: None for k in AIDS}
        self.cockpit = None
        self._out_since = None
        self.steering = None

    def steered(self, steer, now=None):
        """The car's steering now (telemetry.py, -1..1), as the clock runs."""
        if self.steering is None:
            self.steering = controller.Steering()
        self.steering.note(steer, now)

    def note(self, aids, dash, camera, now=None):
        """One read of the game mod's (ModPulse.aids(), .dash(), .camera(); None where it says nothing)."""
        for k in AIDS:
            vals = [x.get(k) for x in (aids, dash) if isinstance(x, dict) and x.get(k) is not None]
            if vals:
                self.seen[k] = bool(self.seen[k]) or any(bool(v) for v in vals)
        if not isinstance(camera, dict) or camera.get('ok') not in (0, 1) or camera.get('cam') == CINE:
            return
        now = time.monotonic() if now is None else now
        if camera['ok'] == 1:
            self._out_since = None
            if self.cockpit is None:
                self.cockpit = True
            return
        if self._out_since is None:
            self._out_since = now
        if now - self._out_since >= OUTSIDE_S:
            self.cockpit = False

    def result(self):
        """-> {'abs', 'tc', 'cockpit'}: True / False / None each, and 'controller'."""
        return dict(self.seen, cockpit=self.cockpit,
                    controller=self.steering.result() if self.steering is not None else None)
