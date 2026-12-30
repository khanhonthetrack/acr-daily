"""A run while the game shows its own replay (issue #226). Pause, REPLAY, back, CONTINUE: the game's shared memory shows the replay's
car and clock meanwhile, 0 and the start line first, and the app took that for a restart: DNF. Measured in the game on 30 Dec
2026 (0.2.37, Alsace Obersteigen): at 9.418 and 14.602 s, each time the same clock, place, gear and speed after the replay as
before it, also run to its end. So nothing is won by one, and it is only a pause.

ReplayHold stands between the game and everything that reads it (app._read_game): while the mod says a replay is on (its R
group, hud.lua say_replay), the last moment of the run is given instead. A jump back the mod knows no replay of is a restart, as
before; the mod's word can come up to a second later, so it is waited for (GRACE_S)."""
import dataclasses
import math
import time

GRACE_S = 2.0            # the mod's word on a jump back is waited for this long (it looks 4 times a second, the app twice)
BACK_MS = 500            # (as judge.py: the clock this much lower is another run)
NEAR_M = 3.0             # back from the replay: the car where it was


class ReplayHold:
    def __init__(self):
        self.last = None                 # the run's last frame
        self.away = None                 # since when the game has shown something else
        self.said = -1e9                 # when the mod last said replay

    def feed(self, f, replay, alive, now=None):
        """The frame read -> the one to judge by. replay: the mod says one is on; alive: the mod is running in the game."""
        now = time.monotonic() if now is None else now
        last = self.last
        if f is None or not f.track or last is None or f.track != last.track or last.clock_ms <= 0:
            return self._pass(f)
        there = f.clock_ms >= last.clock_ms - BACK_MS
        if there and not (self.away is not None and math.dist((f.x, f.z), (last.x, last.z)) > NEAR_M):
            return self._pass(f)
        if self.away is None:
            self.away = now
        if replay:
            self.said = now
        if alive and now - max(self.away, self.said) <= GRACE_S:
            return dataclasses.replace(last, t=f.t, packet=f.packet, ppacket=f.ppacket)
        return self._pass(f)

    def _pass(self, f):
        self.last, self.away = f, None
        return f
