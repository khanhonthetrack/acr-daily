"""The game's own replay watched during a run (issue #226): a pause, not a restart. With the clock and places as measured in the
game on 30 Dec 2026."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ingamehud as hud  # noqa: E402
from acr_daily.judge import Judge  # noqa: E402
from acr_daily.replayhold import GRACE_S, ReplayHold  # noqa: E402
from acr_daily.telemetry import Frame  # noqa: E402

CH = {'id': 't', 'track': 'Test Stage', 'car': 'Test Car', 'route': [[i * 5.0, 0.0] for i in range(401)], 'penaltyMs': 60000}


class Game:
    """The stage driven, paused, a replay watched: what the game's memory shows, 20 times a second, and the mod's word on a
    replay as late as it is (half a second)."""

    def __init__(self, alive=True):
        self.t, self.clock, self.x, self.pkt, self.alive = 0.0, 0, 0.0, 1, alive
        self.hold, self.judge, self.events, self.replay, self.seen = ReplayHold(), Judge(dict(CH)), [], [], None
        self.judge.now = lambda: self.t

    def show(self, clock, x, speed=0.0, gear=0, replay=False):
        self.replay.append((self.t, replay))
        late = [on for at, on in self.replay if at <= self.t - 0.5]
        f = Frame(self.t, self.pkt, int(clock), x, 0.0, speed, 'Test Car', 'Test Stage', gear=gear)
        self.seen = self.hold.feed(f, bool(late and late[-1]) and self.alive, self.alive, self.t)
        self.events += self.judge.feed(self.seen)
        self.t += .05
        self.pkt += 1

    def line(self, s=1.0):
        for _i in range(int(s * 20)):
            self.show(0, 0.0)

    def drive(self, s, kmh=100.0):
        for _i in range(int(s * 20)):
            self.clock += 50
            self.x += kmh / 3.6 * .05
            self.show(self.clock, self.x, kmh, 3)

    def pause(self, s=2.0):
        for _i in range(int(s * 20)):
            self.show(self.clock, self.x)

    def watch(self, s, to_the_end=False):
        """The replay from its beginning: the line, then the run once more."""
        for i in range(int(s * 20)):
            ms = max(0, i - 40) * 50
            self.show(ms, self.x * ms / self.clock, 50.0, 3, replay=True)
        if to_the_end:
            for _i in range(200):
                self.show(self.clock, self.x, replay=True)


class Replays(unittest.TestCase):
    def test_a_replay_is_a_pause(self):
        for to_the_end in (False, True):
            g = Game()
            g.line()
            g.drive(20)
            g.pause()
            g.watch(9, to_the_end)
            self.assertEqual((g.seen.clock_ms, g.seen.x), (g.clock, g.x), 'the run\'s last moment meanwhile')
            g.clock += 16                                        # (as the game has it: 9402 before, 9418 after)
            g.pause()
            g.drive(60)
            for _i in range(200):                                # (over the line, rolling out)
                g.x += 1.0
                g.show(g.clock, g.x, 40.0, 2)
            self.assertEqual(g.judge.state, 'finished', g.judge.result)
            self.assertEqual((g.judge.resets, 'dnf' in g.events), (0, False))
            self.assertAlmostEqual(g.judge.result['clockMs'], g.clock, delta=60)

    def test_two_in_a_row(self):
        g = Game()
        g.line()
        g.drive(10)
        for _i in range(2):
            g.pause()
            g.watch(5)
            g.pause()
        g.drive(5)
        self.assertEqual((g.judge.state, g.events), ('running', ['start']))

    def test_a_restart_ends_it_as_before(self):
        g = Game()
        g.line()
        g.drive(20)
        g.pause()
        g.line(GRACE_S + 0.5)
        self.assertEqual((g.events[-1], g.judge.result['reason']), ('dnf', 'restarted'))

    def test_a_restart_after_a_replay_ends_it(self):
        g = Game()
        g.line()
        g.drive(20)
        g.pause()
        g.watch(6)
        g.pause()
        g.line(GRACE_S + 1.0)
        self.assertIn('dnf', g.events)

    def test_no_mod_at_once_as_before(self):
        g = Game(alive=False)
        g.line()
        g.drive(20)
        g.show(0, 0.0)
        self.assertIn('dnf', g.events)

    def test_another_stage_or_the_menus_are_never_held(self):
        h = ReplayHold()
        f = Frame(0.0, 1, 5000, 10.0, 0.0, 50.0, 'C', 'One')
        h.feed(f, True, True, 0.0)
        other = Frame(1.0, 2, 0, 0.0, 0.0, 0.0, 'C', 'Two')
        self.assertIs(h.feed(other, True, True, 1.0), other)
        self.assertIsNone(h.feed(None, True, True, 2.0))


class Said(unittest.TestCase):
    def test_the_mods_word(self):
        with tempfile.TemporaryDirectory() as d:
            cam = os.path.join(d, hud.CAMERA_FILE)
            p = hud.ModPulse(cam)
            self.assertFalse(p.replay(now=0.0))
            for i, (line, want) in enumerate((('CAM 11 1 2 3 4 5 6 80 11 M weekend 11 R 1 11', True), ('CAM 12 1 2 3 4 5 6 80 12 M weekend 12', False),
                                              ('CAM 13 1 2 3 4 5 6 80 13 M weekend 13 R 1 13', True), ('CAM 14 1 2 3 4 5 6 80 14 M weekend 13', True))):
                p.close()
                with open(cam, 'w') as fh:
                    fh.write(line.ljust(259) + '\n')
                self.assertEqual(p.replay(now=1.0 + i), want, line)
            self.assertFalse(p.replay(now=99.0), 'the mod gone')
            p.close()


if __name__ == '__main__':
    unittest.main()
