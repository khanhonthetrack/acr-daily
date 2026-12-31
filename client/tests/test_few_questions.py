"""No "are you sure?" windows (the user, issue #241: they "feel like a machine wrote them"). The button is the answer: a question only
where something is lost that can't be got back (a stage that is on, credits, a rally's start), terms, or a big job on the PC."""
import glob
import os
import unittest

import acr_daily

# how many each module has left. One more: does it lose something that can't be got back? Else it just happens, with a line on the page.
LEFT = {
    'app.py': 8,
    'challengeui.py': 1,
    'communityui.py': 16,
    'downloads.py': 4,
    'leagueui.py': 6,
    'licences.py': 1,
    'modsui.py': 1,
    'profileui.py': 4,
    'setupsui.py': 1,
    'tabsui.py': 4,
    'ttui.py': 1,
}


class FewQuestions(unittest.TestCase):
    def test_no_new_one(self):
        now = {}
        for p in glob.glob(os.path.join(os.path.dirname(acr_daily.__file__), '*.py')):
            with open(p, encoding='utf-8') as f:
                n = f.read().count('messagebox.askyesno(')
            if n > LEFT.get(os.path.basename(p), 0):
                now[os.path.basename(p)] = n
        self.assertEqual(now, {})


if __name__ == '__main__':
    unittest.main()
