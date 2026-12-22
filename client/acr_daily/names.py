"""Matching the car name the game reports with the daily's car (same rules as server/src/cars.js).

The game reports e.g. "Mini Cooper S 1275"; its internal id is "MiniCooperS1275". Names for cars nobody has
driven yet are best guesses, so the match is lenient: same model numbers and nearly the same letters
("Peugeot 306 Maxi" = "Peugeot 306 II Maxi"), but never a different model number ("124" is not "131")."""
import re
import unicodedata


def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).lower()
    return re.sub(r'[^a-z0-9]', '', s)


def _digits(s):
    return re.sub(r'[^0-9]', '', norm(s))


def _ratio(a, b):
    """2 * longest common subsequence / total length (like the server)."""
    if not a and not b:
        return 1.0
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0]
        for j, cb in enumerate(b):
            cur.append(prev[j] + 1 if ca == cb else max(prev[j + 1], cur[j]))
        prev = cur
    return 2.0 * prev[-1] / (len(a) + len(b))


def same_car(reported, challenge):
    """challenge: the daily ({'car', 'carId', 'carAliases'})."""
    r = norm(reported)
    if not r:
        return False
    names = [challenge.get('car'), challenge.get('carId')] + list(challenge.get('carAliases') or [])
    names = [n for n in names if n]
    if any(norm(n) == r for n in names):
        return True
    return any(_digits(n) == _digits(reported) and _ratio(norm(n), r) >= 0.85 for n in names)


TRACK_CHARS = 32   # the game's telemetry cuts the stage name off after 32 characters


def same_remix(reported, shown):
    """A stage ACR Remixer made, as the game's telemetry reports it: its location IN THE GAME'S LANGUAGE ('Galles',
    'Pays de Galles', 'Gales'...), then the remixer's menu name `shown` ('Hafren South · seed 56198 · 4.2 km'), cut at
    32 characters. Matched on the menu name, whatever the location says: with the location in English only, every
    remixed run of a game in Italian, French, Spanish... stayed practice and was never sent (a DNF "no result" 90
    minutes later: 26 of 72 drivers on 3 Dec 2026; Giulio's "Galles Hafren South · seed 56198")."""
    r, full = norm(reported), norm(shown)
    head = norm(str(shown or '').split('·')[0])
    if not r or not head:
        return False
    i = r.find(head)
    if i >= 0:
        tail = r[i:]
        if len(tail) <= len(head) and len(str(reported)) < TRACK_CHARS:
            return False                        # (the game's own 'Elatia', no seed: not a remixed one)
        return full.startswith(tail)
    # (a long location: the cut came inside the stage's own name, 'Pays de Galles Hafren Sou')
    if len(str(reported)) >= TRACK_CHARS:
        return any(len(head[:k]) >= 6 and r.endswith(head[:k]) for k in range(len(head) - 1, 5, -1))
    return False


def same_track(reported, challenge):
    """'Monte Carlo St. Geniez - Sistero' (cut off by the game) is 'Monte Carlo St. Geniez - Sisteron'."""
    r, t = norm(reported), norm(challenge.get('track'))
    if r == t:
        return True
    return len(str(reported or '')) >= TRACK_CHARS and len(r) >= 10 and t.startswith(r)
