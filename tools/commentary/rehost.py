"""The English booth recast (the user, 1 Dec 2026: "Keep Davis and Ava. Let them be "David" and "Ava""): the lead is
David (en-US Davis HD), the analyst Ava (en-US Ava HD, American: years on the British rally beat, so tea and the odd
"biscuit" stay her habits, David teases her for them), the stage reporter Jimmie (en-US Jimmie HD). Applied once to
tools/commentary/en/*.txt; kept for the record of what changed.

    python tools/commentary/rehost.py [--dry-run]      prints every line changed
"""
import os
import re
import sys

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'en')
NAMES = [(r'\bDavis\b', 'David'), (r'\bSonia\b', 'Ava'), (r'\bDAVIS\b', 'DAVID'), (r'\bSONIA\b', 'AVA')]
# American spelling, every voice (all three are American now)
SPELL = [(r'\bkilometre', 'kilometer'), (r'\bKilometre', 'Kilometer'), (r'\bmetres\b', 'meters'),
         (r'\bmetre\b', 'meter'), (r'\btyres\b', 'tires'), (r'\btyre\b', 'tire'), (r'\bTyres\b', 'Tires'),
         (r'\bTyre\b', 'Tire'), (r'\bcolour\b', 'color'), (r'\bcolours\b', 'colors'), (r'\bfavourite', 'favorite'),
         (r'\bFavourite', 'Favorite'), (r'\brealis(e|ed|es|ing)\b', r'realiz\1'), (r'\bgrey\b', 'gray'),
         (r'\bkerbs?\b', lambda m: 'curbs' if m.group(0).endswith('s') else 'curb'), (r'\baluminium\b', 'aluminum'),
         (r'\bmaths\b', 'math'), (r'\bhonour', 'honor'), (r'\bbehaviour', 'behavior'), (r'\bflavour', 'flavor'),
         (r'\bneighbour', 'neighbor'), (r'\bprogramme\b', 'program'), (r'\borganis', 'organiz'),
         (r'\brecognis', 'recogniz'), (r'\bapologis', 'apologiz')]
# British words in American mouths (the analyst's lines, every chat line, the reporter's)
WORDS = [(r'\b([Ll])ovely to (be|see|have)\b', lambda m: ('g' if m.group(1) == 'l' else 'G') + 'reat to ' + m.group(2)),
         (r'\bcracker (of a )?joke', 'great joke'), (r'\bproperly(?=[.,!?])', 'right'),
         (r'\blovely and\b', 'nice and'), (r'\bLovely and\b', 'Nice and'), (r'\blovely\b', 'beautiful'),
         (r'\bLovely\b', 'Beautiful'), (r'\bbrilliant\b', 'fantastic'), (r'\bBrilliant\b', 'Fantastic'),
         (r'\bproperly\b', 'really'), (r'\bProperly\b', 'Really'), (r'\bproper\b', 'real'), (r'\bProper\b', 'Real'),
         (r'\btidy\b', 'clean'), (r'\bTidy\b', 'Clean'), (r'\bI reckon\b', 'I think'), (r'\bdo you reckon\b',
         'do you think'), (r'\breckon\b', 'figure'), (r'\bcheers\b', 'thanks'), (r'\bCheers\b', 'Thanks'),
         (r'\bholiday\b', 'vacation'), (r'\bthe loo\b', 'the restroom'), (r'\bwindscreen\b', 'windshield'),
         (r'\bcar park\b', 'parking lot'), (r'\btrainers\b', 'sneakers'), (r'\bOh my word\b', 'Oh my gosh'),
         (r'\bOH MY WORD\b', 'OH MY GOSH'), (r'\bCrikey\b', 'Wow'), (r'\bGET IN THERE\b', "LET'S GO"),
         (r'\bcracking\b', 'great'), (r'\bcracker\b', 'great one'), (r'\bmega\b', 'huge'), (r'\bcheeky\b', 'sneaky'),
         (r'\bbonnet\b', 'hood'), (r'\bmotorway\b', 'highway'), (r'\bmate\b', 'buddy'), (r'\bjumper\b', 'sweater')]
HEAD = re.compile(r'^##\s*\w+\s*\|\s*(\w+)')


def change(text, american):
    for a, b in NAMES + SPELL + (WORDS if american else []):
        text = re.sub(a, b, text)
    return text


def main():
    dry = '--dry-run' in sys.argv
    changed = 0
    for name in sorted(os.listdir(D)):
        if not name.endswith('.txt'):
            continue
        p = os.path.join(D, name)
        out, voice = [], None
        for line in open(p, encoding='utf-8').read().split('\n'):
            if line.startswith('##'):
                m = HEAD.match(line)
                voice = m.group(1) if m and not line.startswith('## scene') else 'scene'
                new = line
            elif line.startswith('#'):
                new = change(line, False)
            elif line.strip():
                new = change(line, voice in ('colour', 'reporter', 'scene'))
            else:
                new = line
            if new != line:
                changed += 1
                if dry:
                    print('%s: %s\n   -> %s' % (name, line, new))
            out.append(new)
        if not dry:
            with open(p, 'w', encoding='utf-8', newline='\n') as f:
                f.write('\n'.join(out))
    print('changed', changed)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
# (1 Dec 2026, later: centimetre/litre -> centimeter/liter fixed by hand in 13/20/21/23/24/28.)
