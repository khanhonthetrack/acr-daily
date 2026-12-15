"""REMIX, the hardcore daily, ended on 15 Dec 2026 (remixed stages stay for events): no card, and
a REMIX run an older app left waiting is never taken for a time trial's."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ig_daily, settings, ttui, waiting  # noqa: E402


class Gone(unittest.TestCase):
    def test_a_remix_run_left_waiting_is_dropped(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(settings, 'DIR', d):
            with open(os.path.join(d, 'awaiting.json'), 'w', encoding='utf-8') as f:
                json.dump([{'id': 'hc:2026-12-15', 'kind': 'tt', 'slot': 91, 'result': {}},
                           {'id': 'tt:2026-12-14/2', 'kind': 'tt', 'slot': 2, 'result': {}}], f)
            self.assertEqual([x['id'] for x in waiting.load()], ['tt:2026-12-14/2'])

    def test_the_slots_left(self):
        self.assertEqual(ttui.ONE_GO, (ttui.CP_SLOT, ttui.LC_SLOT))
        self.assertIsNone(ttui.parse_id('hc:2026-12-15'))

    def test_dailies_has_the_dailies_and_codriver(self):
        a = mock.Mock()
        a.dailies, a.copilot.day = {1: {}, 2: {}}, {'on': True}
        with mock.patch.object(ig_daily, 'card', side_effect=lambda ig, s, w, **o: {'card': s, 'w': w}), \
                mock.patch.object(ig_daily, 'cp_card', side_effect=lambda ig, w, **o: {'card': 'cp', 'w': w}), \
                mock.patch.object(ig_daily, 'row', side_effect=lambda *x: list(x)), \
                mock.patch.object(ig_daily, 'refresh_live'):
            page = ig_daily.page(mock.Mock(app=a))
        self.assertEqual([x['card'] for x in page], [1, 2, 'cp'])
        self.assertGreater(page[0]['w'], 500, 'three cards, not four: wider')


if __name__ == '__main__':
    unittest.main()
