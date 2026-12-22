"""The in-game menu's header (ingameapp.py): CAREER a tab of its own (the user, 22 Dec 2026: "Add a career tab on top of the
menu as well!"), and room for all of them in every language."""
import json
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from acr_daily import ingameapp, ingamekit

LOCALES = os.path.join(os.path.dirname(ingameapp.__file__), 'locales')


class Header(unittest.TestCase):
    def test_career_has_its_tab(self):
        self.assertIn('career', dict(ingameapp.TABS))
        ig = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
        ig.app, ig.dialog, ig.prep, ig.pages = NS(), None, None, {}
        mem = {}
        with mock.patch.object(ig, 'mem', lambda k: mem.setdefault(k, {}), create=True), mock.patch.object(ig, 'opened', lambda: None, create=True):
            ig.tab = 'home'
            mem['career'] = {'sub': 'garage'}
            ig.click('tab:career')
            self.assertEqual((ig.tab, ig.head_tab(), mem['career']['sub']), ('career', 'career', 'garage'), 'where it was left')
            ig.click('tab:career')
            self.assertEqual(mem['career']['sub'], 'menu', 'pressed again: its front, ROAD TO PRO and LICENCES')

    def test_the_tabs_fit_in_every_language(self):
        """The header's 1840 less the logo, the driver's name (a long one) and the X."""
        for name in [None] + sorted(os.listdir(LOCALES)):
            words = {}
            if name:
                with open(os.path.join(LOCALES, name), encoding='utf-8') as f:
                    words = json.load(f)
            labels = [words.get(label, label) for _k, label in ingameapp.TABS]
            size = ingameapp.head_size(labels)
            wide = sum(ingamekit.ems(x) * size + len(x) * size * 0.08 + 30 for x in labels)
            self.assertGreaterEqual(size, 15, name)
            self.assertLess(wide, 1840 - 170 - 22 - 170 - 45 - 32, name)
