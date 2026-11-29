"""CODRIVER's overlay over the stage (ig_copilot._notes / _driver_line): the notes with only what matters around them (the
user, 29 Nov 2026: TALKING / HEARING over the notes was lame). Who talks: the speaker icons; over the notes only what is
wrong (NO MIC, the link still connecting); the keys and the rules until the driver's car is on its way."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ig_copilot  # noqa: E402


class Voice:
    talking, hearing, mic_ok = True, True, True

    def speaking(self):
        return {'me', 0}


class CP:
    app = type('A', (), {'watch': None})()
    cursor = 5
    final = None
    lobby = {'ch': {'id': '2026-11-29/1'}}
    partner_off = True
    SLOT = 1

    def __init__(self, link='DIRECT · 23 MS', mic=True, codriver_off=True):
        self.notes = [{'n': i + 1, 'text': 'Left %d' % (i % 6 + 1), 'at': i * 60} for i in range(15)]
        self.voice = Voice()
        self.voice.mic_ok = mic
        self._link, self._off = link, codriver_off
        self.driver_state = {'state': 'r', 'ms': 83456, 'gap': 1234, 'pct': 42, 'at': time.monotonic()}

    def role(self):
        return 'codriver'

    def partner(self):
        return {'name': 'Ann', 'role': 'driver'}

    def speakers(self):
        return [('Ann', 0, True), ('You', 'me', False)]

    def game_codriver_off(self):
        return self._off

    def link_text(self):
        return self._link


def words(n, out):
    if isinstance(n, dict):
        if n.get('t') in ('txt', 'chip') and n.get('s'):
            out.append(n['s'])
        for v in n.values():
            words(v, out)
    elif isinstance(n, list):
        for v in n:
            words(v, out)
    return out


class Overlay(unittest.TestCase):
    def test_no_talking_hearing_or_a_good_link_over_the_notes(self):
        out = words(ig_copilot._notes(CP()), [])
        for x in ('TALKING', 'HEARING', 'DIRECT · 23 MS', 'ACR DAILY'):
            self.assertNotIn(x, out)
        self.assertIn('PACENOTES', out)
        self.assertIn('6 / 15', out)
        self.assertEqual(sum(1 for x in out if x.startswith('LEFT')), ig_copilot.NOTES_SHOWN)

    def test_only_what_is_wrong(self):
        out = words(ig_copilot._notes(CP(link='CONNECTING…', mic=False)), [])
        self.assertIn('NO MIC', out)
        self.assertIn('CONNECTING…', out)

    def test_keys_and_rules_until_the_car_is_on_its_way(self):
        cp = CP()
        out = words(ig_copilot._notes(cp), [])
        self.assertIn(ig_copilot.RULES, out)
        with mock.patch.object(ig_copilot, '_broadcast', return_value=(None, None)), \
                mock.patch.object(ig_copilot, '_car_running', return_value='running'):
            out = words(ig_copilot._notes(cp), [])
            self.assertNotIn(ig_copilot.RULES, out)
            self.assertFalse(any('one note' in x for x in out))
            on = words(ig_copilot._notes(CP(codriver_off=False)), [])     # (the game's co-driver on: said always)
            self.assertTrue(any("CO-DRIVER IS ON" in x for x in on))


if __name__ == '__main__':
    unittest.main()
