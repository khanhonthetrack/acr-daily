"""Tests for cockpit camera lock (Method A telemetry K tag + Method C enforcement & Casual UI)."""
import os
import tempfile
import time
import unittest
from unittest import mock

from acr_daily import app as app_mod
from acr_daily import ig_casual, ingamehud, leagues


class _FakePulse:
    def __init__(self, alive=True, settings=None, aids=None, dash=None, camera=None):
        self._alive = alive
        self._settings = settings
        self._aids = aids
        self._dash = dash
        self._camera = camera

    def alive(self, now=None):
        return self._alive

    def settings(self, now=None):
        return self._settings if self._alive else None

    def aids(self, now=None):
        return self._aids if self._alive else None

    def dash(self, now=None):
        return self._dash if self._alive else None

    def camera(self, now=None):
        return self._camera if self._alive else None


class _FakeJudge:
    def __init__(self, state='armed'):
        self.state = state
        self.approaching = False
        self.ch = {'id': 'event:1/0'}
        self.clock_ms = 0
        self.disqualified = None

    def disqualify(self, reason):
        self.state = 'dnf'
        self.disqualified = reason
        return ['dnf']


class CockpitCameraTests(unittest.TestCase):
    def test_modpulse_parses_camera_tag(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, 'ingame-camera.txt')
            line = ('CAM 7 1.00 2.00 3.00 0.0000 0.0000 0.0000 60.0000 7 '
                    'M weekend 7 S 11110102 7 A 00000 7 V 0000 7 K 13 7')
            with open(p, 'w', encoding='ascii') as fh:
                fh.write(line.ljust(239) + '\n')
            pulse = ingamehud.ModPulse(p)
            try:
                self.assertTrue(pulse.alive(now=100.0))
                self.assertEqual(pulse.camera(now=100.0), {'ok': 1, 'cam': 3})

                # Update to disallowed external camera (ThirdNear = 5, ok = 0)
                line2 = ('CAM 8 1.00 2.00 3.00 0.0000 0.0000 0.0000 60.0000 8 '
                         'M weekend 8 S 11110102 8 K 05 8')
                with open(p, 'w', encoding='ascii') as fh:
                    fh.write(line2.ljust(239) + '\n')
                self.assertTrue(pulse.alive(now=101.0))
                self.assertEqual(pulse.camera(now=101.0), {'ok': 0, 'cam': 5})
            finally:
                pulse.close()

    def test_leagues_camera_broken_and_live_check(self):
        rules_any = {'penalty': 'light', 'respawn': True, 'damage': True, 'damageIntensity': 'light',
                     'wear': 'light', 'failures': 'off', 'hardcore': False, 'assists': 'any'}
        rules_cockpit = dict(rules_any, camera='cockpit')
        s_ok = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0}

        # Unrestricted event: any camera or mod off is fine
        self.assertEqual(leagues.camera_broken({'ok': 0, 'cam': 5}, rules_any, mod_alive=True), [])
        self.assertEqual(leagues.camera_broken(None, rules_any, mod_alive=False), [])

        # Cockpit-only: interior view ok
        self.assertEqual(leagues.camera_broken({'ok': 1, 'cam': 2}, rules_cockpit, mod_alive=True), [])
        self.assertEqual(leagues.camera_broken({'ok': 1, 'cam': 3}, rules_cockpit, mod_alive=True), [])

        # Cockpit-only: external view fails
        self.assertEqual(leagues.camera_broken({'ok': 0, 'cam': 5}, rules_cockpit, mod_alive=True), [leagues.CAMERA_PROBLEM])
        rows = leagues.live_check(s_ok, None, None, rules_cockpit, camera={'ok': 0, 'cam': 5}, mod_alive=True)
        self.assertEqual(rows, [('Camera', 'Chase near', 'Cockpit only')])

        # Cockpit-only: mod off fails (Method C mandatory mod)
        self.assertEqual(leagues.camera_broken(None, rules_cockpit, mod_alive=False), [leagues.CAMERA_MOD_PROBLEM])
        rows_off = leagues.live_check(None, None, None, rules_cockpit, camera=None, mod_alive=False)
        self.assertEqual(rows_off, [('Camera', 'Mod off', 'Cockpit only')])

        # Conditions summary mentions cockpit only
        cond = leagues.conditions(rules_cockpit)
        self.assertIn(('camera', 'Cockpit only'), cond)

    def test_app_enforcement_and_watch_run_dnf(self):
        a = app_mod.App.__new__(app_mod.App)
        s_ok = {'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1, 'hardcore': 0}
        rules = {'penalty': 'light', 'respawn': True, 'damage': True, 'damageIntensity': 'light',
                 'wear': 'light', 'failures': 'off', 'hardcore': False, 'assists': 'any', 'camera': 'cockpit'}

        # 1) Mod off on cockpit-only event -> settings_changed flags mod required
        a._mod_pulse = _FakePulse(alive=False)
        a._pulse = lambda: a._mod_pulse
        a.game_settings = lambda: a._mod_pulse.settings()
        self.assertEqual(a.settings_changed(rules), [leagues.CAMERA_MOD_PROBLEM])
        self.assertEqual(a.check_rows(rules), [('Camera', 'Mod off', 'Cockpit only')])

        # 2) Mod alive + cockpit camera ok -> clean
        a._mod_pulse = _FakePulse(alive=True, settings=s_ok, camera={'ok': 1, 'cam': 3})
        self.assertEqual(a.settings_changed(rules), [])
        self.assertEqual(a.check_rows(rules), [])

        # 3) _watch_run tracks camera_checked and disqualifies if external camera persists >= CONFIRM_S
        holder = {}
        j = _FakeJudge(state='running')
        self.assertEqual(a._watch_run(holder, j, ['start'], rules), [])
        self.assertTrue(holder['camera_checked'])

        a._mod_pulse = _FakePulse(alive=True, settings=s_ok, camera={'ok': 0, 'cam': 1})
        self.assertEqual(a._watch_run(holder, j, [], rules), [])  # first detection: debounce CONFIRM_S
        # Backdate _judged timestamp past CONFIRM_S
        key = repr(rules)
        a._judged[key] = (a._judged[key][0], time.monotonic() - app_mod.CONFIRM_S - 0.5)
        evs = a._watch_run(holder, j, [], rules)
        self.assertEqual(evs, ['dnf'])
        self.assertFalse(holder['camera_checked'])
        self.assertIn('cockpit camera', j.disqualified)

    def silent(self):
        """A cockpit-only stage going, its camera seen fine, then the game mod silent -> (app, holder, judge, rules)."""
        a = app_mod.App.__new__(app_mod.App)
        rules = {'penalty': 'light', 'respawn': True, 'damage': True, 'damageIntensity': 'light', 'wear': 'light',
                 'failures': 'off', 'hardcore': False, 'assists': 'any', 'camera': 'cockpit'}
        self.good = _FakePulse(settings={'respawn': 1, 'damage': 1, 'intensity': 1, 'wear': 1, 'failures': 0, 'penalty': 1,
                                         'hardcore': 0}, camera={'ok': 1, 'cam': 3})
        a._mod_pulse, holder, j = self.good, {}, _FakeJudge(state='running')
        a._pulse = lambda: a._mod_pulse
        a.game_settings = lambda: a._mod_pulse.settings()
        a._watch_rules(holder, j, ['start'], rules)
        j.clock_ms = 100000
        self.assertEqual(a._watch_rules(holder, j, [], rules), [])
        a._mod_pulse = _FakePulse(alive=False)
        return a, holder, j, rules

    def test_the_game_hanging_or_crashing_is_no_camera_change(self):
        """(Report #734, GitHub #144: the mod silent for a few seconds as the game hung, "cockpit camera (mod required)
        changed during the stage", a DNF.) The stage clock stands still: nothing ends here, however long."""
        a, holder, j, rules = self.silent()
        with mock.patch.object(app_mod, 'CONFIRM_S', 0):
            for _ in range(200):
                self.assertEqual(a._watch_rules(holder, j, [], rules), [])
            j.clock_ms += 3000                                        # (it goes on, the mod a moment behind)
            self.assertEqual(a._watch_rules(holder, j, [], rules), [])
            a._mod_pulse = self.good
            j.clock_ms += 60000
            self.assertEqual(a._watch_rules(holder, j, [], rules), [])
        self.assertTrue(holder['watch'])
        self.assertIsNone(j.disqualified)

    def test_driven_on_without_the_mod_is_still_a_dnf(self):
        a, holder, j, rules = self.silent()
        with mock.patch.object(app_mod, 'CONFIRM_S', 0):
            j.clock_ms += app_mod.MOD_GONE_MS - 1000
            self.assertEqual(a._watch_rules(holder, j, [], rules), [])
            a._mod_pulse = self.good                                  # (back for a moment: its silences add up)
            self.assertEqual(a._watch_rules(holder, j, [], rules), [])
            a._mod_pulse = _FakePulse(alive=False)
            j.clock_ms += 1000
            self.assertEqual(a._watch_rules(holder, j, [], rules), ['dnf'])
        self.assertIn('mod required', j.disqualified)

    def test_cockpit_required_active_rules(self):
        a = app_mod.App.__new__(app_mod.App)
        a.drive_target = 'league'
        a.league_run = {'ev': {'rules': {'camera': 'cockpit'}}, 'judge': _FakeJudge(state='running')}
        self.assertTrue(a.cockpit_required())
        a.league_run['ev']['rules'] = {'camera': 'any'}
        self.assertFalse(a.cockpit_required())

    def test_ig_casual_camera_field(self):
        self.assertIn(('camera', 'Camera'), ig_casual.FIELDS)


if __name__ == '__main__':
    unittest.main()
