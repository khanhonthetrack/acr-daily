"""Drivers' names for WATCH's commentary (the user, 30 Nov 2026: "one can record names for everyone currently in the
world ranking (some usernames can be of foreign language so maybe you can learn how to pronounce?)").

Each driver in the world ranking (the public API) gets a few lines of the lead's with their name in them (KINDS:
joining their run, at the start, away, coming to the finish), so the commentator says "Let's join Németh Roland" as
FIFA's do. How a name is said:
  - SAY in names_say.txt: a hand-written pronunciation (Steam id or name -> spoken), first;
  - else the rules: team prefixes and tags dropped ([GFnR], VBR_, TNG-), junk numbers dropped (Letar6000 -> Letar),
    camelCase and underscores split, a jumble of consonants spelled out (sbrdn -> S B R D N), a real two-word name
    from a country with its own language said in it (<lang>: hu-HU Németh Roland), the rest read as English.
A default name ("Driver 12345") or one that comes out empty gets no lines.

    python tools/commentary/names.py --list        every driver and how their name will be said (to check)
    python tools/commentary/names.py               -> tools/commentary/en/names.json (record.py records them)
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://acrdaily.com'
KINDS = {
    'join': ['Let\'s join {n} on the stage.', 'Here\'s {n}, out on the stage now.', 'Over to {n} now.',
             'Let\'s see how {n} is getting on.', 'And now, it\'s {n}.'],
    'start': ['{n} is on the start line.', 'And here\'s {n}, ready to go.', '{n} is lined up at the start.'],
    'go': ['And {n} is away!', '{n} is off and running!', 'There goes {n}!'],
    'finish': ['Here comes {n} to the finish!', 'And here\'s {n} at the finish!', '{n}, bringing it home!'],
    # (the day's #1 named on the studio's board: "the studio talking about the day's leader by name")
    'top': ['{n} is top of the board today.', 'The time to beat today belongs to {n}.', '{n} sets the pace today.',
            'Leading the way today, it\'s {n}.'],
}
LANGS = {'fr': 'fr-FR', 'be': 'fr-FR', 'it': 'it-IT', 'hu': 'hu-HU', 'pt': 'pt-PT', 'br': 'pt-BR', 'es': 'es-ES',
         'de': 'de-DE', 'at': 'de-DE', 'pl': 'pl-PL', 'cz': 'cs-CZ', 'ar': 'es-AR', 'cl': 'es-ES'}
PREFIX = re.compile(r'^(?:VBR|TNG|EXR|ZZT|BVR|MSC|GFnR|BP|LBR|3 TS|SRR|RFRO|NTF|CQS)(?:[ _.\-]+|(?=[A-Z]))', re.I)


def fetch():
    out, page = [], 1
    while True:
        req = urllib.request.Request('%s/api/v1/ranking?page=%d' % (SITE, page), headers={'User-Agent': 'acr-daily-commentary'})
        with urllib.request.urlopen(req, timeout=30) as r:
            rows = json.load(r).get('rows') or []
        out += rows
        if len(rows) < 100:
            return out
        page += 1


def load_say():
    say = {}
    p = os.path.join(HERE, 'names_say.txt')
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            line = line.rstrip('\n')
            if not line.strip() or line.startswith('#') or '\t' not in line:
                continue
            k, v = line.split('\t', 1)
            say[k.strip()] = v.strip()
    return say


def is_default(name):
    return bool(re.match(r'^Driver \d+$', name.strip()))


def leet(w):
    if re.search(r'[a-z]', w, re.I) and re.search(r'\d', w) and not re.search(r'\d{2,}', w):
        return w.translate(str.maketrans({'1': 'i', '0': 'o', '3': 'e', '4': 'a', '5': 's', '7': 't'}))
    return w


def rule_say(name, country):
    """-> (spoken text for record.py's {shown|spoken} or plain, or None for no lines)."""
    s = html.unescape(name)
    s = re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', s)                 # [GFnR], (FR)
    s = ''.join(ch for ch in s if unicodedata.category(ch)[0] in 'LNZ' or ch in " .-_'")
    s = s.strip()
    s = PREFIX.sub('', s).strip()
    if not s or re.search(r'[぀-ヿ一-鿿]', s):
        return None                                               # (Japanese script: names_say.txt only)
    words = []
    for w in re.split(r'[\s_.\-]+', s):
        if not w:
            continue
        w = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', w)                 # camelCase
        for part in w.split():
            part = re.sub(r'\d{2,}$', '', part)                    # Letar6000 -> Letar
            part = leet(part)
            part = re.sub(r'\d+$', '', part) if re.search(r'[a-z]', part, re.I) else part
            if not part:
                continue
            if not re.search(r'[aeiouyáéíóöőúüűàèìòùâêîôûãõäëïåæø]', part, re.I) and len(part) <= 6:
                part = ' '.join(part.upper())                     # sbrdn -> S B R D N
            elif part.isupper() and len(part) > 1:
                part = part.capitalize()
            words.append(part)
    if not words:
        return None
    spoken = ' '.join(words)
    real = len(words) >= 2 and all(re.match(r'^[A-ZÁÉÍÓÖŐÚÜŰÀÈÌÒÙÂÊÎÔÛÃÕÇ][\w\'.]*$', w, re.U) for w in words[:2])
    lang = LANGS.get((country or '').lower()[:2])
    if real and lang and not re.search(r'\d', spoken):
        return '%s:%s' % (lang, spoken)
    return spoken


def say_of(row, say):
    sid, name = str(row.get('steamId') or ''), row.get('name') or ''
    if is_default(name):
        return None
    v = say.get(sid) or say.get(name)
    if v is not None:
        return v or None                                          # (an empty override: no lines)
    return rule_say(name, row.get('country'))


def pick(sid, kind):
    opts = KINDS[kind]
    return opts[int(hashlib.sha1(('%s|%s' % (sid, kind)).encode()).hexdigest(), 16) % len(opts)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--from-file', help='the ranking as JSON (rows), not fetched')
    a = ap.parse_args()
    rows = json.load(open(a.from_file, encoding='utf-8-sig')) if a.from_file else fetch()
    say = load_say()
    out = []
    for r in rows:
        sp = say_of(r, say)
        name = html.unescape(r.get('name') or '').strip()
        if a.list:
            print('%s\t%s\t%s\t%s' % (r.get('steamId'), r.get('country') or '-', name, sp if sp else '(none)'))
        if not sp or not r.get('steamId'):
            continue
        token = '{%s|%s}' % (name.replace('{', '').replace('}', '').replace('|', '/'), sp)
        out.append({'sid': str(r['steamId']), 'name': name,
                    'lines': {k: pick(r['steamId'], k).replace('{n}', token) for k in KINDS}})
    if not a.list:
        p = os.path.join(HERE, 'en', 'names.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=0)
        print('%d drivers with lines -> %s' % (len(out), p))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
