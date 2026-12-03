"""Commentary subtitles: the English commentary's words in the app's other languages (docs/commentary-subtitles.md).

The subtitle shown while WATCHing is the line being said, in the app's language. The commentary is recorded in English
only (for now), so each other language gets a translation of every English line: tools/commentary/subs/<lang>.json,
keyed by the English words as the bank shows them (record.shown), so a translation needs no recorded bank and a mixed
line's second half (bank 't2') is found the same way:

    {"version": 1, "lang": "de",
     "lines":     {English words: words},                 every line of en/*.txt but the number clips (nl_*, nc_*)
     "names":     {English template with {n}: words},     names.py's KINDS (a driver's own lines; {n} their name)
     "countries": {code: name}}                           numbers.py's COUNTRIES (the {COUNTRY} slot)

{TIME} {GAP} {CLOCK} {RANK} {RATING} {RACES} {COUNT} {STAGE} {COUNTRY} stay in the words: the app writes them in
(commentator.fill_slots). build writes them here and, gzipped, into the app (client/acr_daily/commentary/subs/,
commentator.subs_table): a translation reaches players with a release of the app, not in the (700 MB) English pack.
en.json.gz: only the countries' English names.

    python tools/commentary/subs.py split DIR [--size 100000]   the lines to translate, as DIR/src/<chunk>.tsv
    python tools/commentary/subs.py check DIR                    which DIR/out/<lang>/<chunk>.tsv are missing or bad
    python tools/commentary/subs.py build DIR                    DIR/out -> tools/commentary/subs/<lang>.json

A chunk is "<n>\\t<who>\\t<group>\\t<English>" a line (who: L David, the lead / C Ava, the analyst / J Jimmie, the
reporter; group: the event, or the chat's scene id); its translation "<n>\\t<words>" a line, the same n.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import record      # noqa: E402
import names as names_mod      # noqa: E402
import importlib.util      # noqa: E402

_spec = importlib.util.spec_from_file_location('commentary_numbers', os.path.join(HERE, 'numbers.py'))
numbers_mod = importlib.util.module_from_spec(_spec)      # (tools/commentary/numbers.py, not the stdlib's numbers)
_spec.loader.exec_module(numbers_mod)

LANGS = ('fr', 'de', 'es', 'it', 'pt', 'pl', 'hu', 'ja', 'zh')
OUT = os.path.join(HERE, 'subs')                  # (to read and review: plain JSON)
APP = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'client', 'acr_daily', 'commentary', 'subs')   # (shipped)
WHO = {'lead': 'L', 'colour': 'C', 'reporter': 'J'}
SLOT = re.compile(r'\{[A-Za-z]+\}')


def items():
    """[(key, who, group, English)] in script order, each English once: ('l', ...) a line, ('n', ...) a name template,
    ('c', ...) a country."""
    out, seen = [], set()
    for x in record.parse('en'):
        if x['e'].startswith(('nl_', 'nc_')):
            continue
        t = record.shown(x['t']).strip()
        if not t or ('l', t) in seen:
            continue
        seen.add(('l', t))
        out.append(('l', WHO.get(x['v'], 'L'), x.get('sc') or x['e'], t))
    for kind, ts in names_mod.KINDS.items():
        for t in ts:
            if ('n', t) not in seen:
                seen.add(('n', t))
                out.append(('n', WHO.get(names_mod.KIND_VOICE.get(kind, 'lead'), 'L'), 'name_' + kind, t))
    for code, name in sorted(numbers_mod.COUNTRIES.items()):
        out.append(('c', '-', 'country_' + code, name))
    return out


def split(d, size):
    src = os.path.join(d, 'src')
    os.makedirs(src, exist_ok=True)
    chunks, cur, n = [], [], 0
    for i, (k, who, group, t) in enumerate(items(), 1):
        cur.append('%05d\t%s\t%s\t%s' % (i, who, group, t))
        n += len(t)
        if n >= size and k == 'l':
            chunks.append(cur)
            cur, n = [], 0
    if cur:
        chunks.append(cur)
    for c, lines in enumerate(chunks, 1):
        with open(os.path.join(src, 'c%02d.tsv' % c), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
    print('%d chunks -> %s' % (len(chunks), src))


def read_src(d):
    out = {}
    src = os.path.join(d, 'src')
    for name in sorted(os.listdir(src)):
        with open(os.path.join(src, name), encoding='utf-8') as f:
            out[name] = [ln.rstrip('\n').split('\t', 3) for ln in f if ln.strip()]
    return out


def read_out(p):
    got = {}
    with open(p, encoding='utf-8-sig') as f:
        for ln in f:
            ln = ln.rstrip('\r\n')
            m = re.match(r'^\s*(\d{5})\t(.*)$', ln)
            if m and m.group(2).strip():
                got[m.group(1)] = m.group(2).strip()
    return got


def problems(row, tr):
    """What's wrong with a translation of a src row ([] fine)."""
    n, who, group, en = row
    bad = []
    if sorted(SLOT.findall(en)) != sorted(SLOT.findall(tr)):
        bad.append('slots %s != %s' % (SLOT.findall(en), SLOT.findall(tr)))
    if group.startswith('name_') and tr.count('{n}') != 1:
        bad.append('no {n}')
    if '\t' in tr:
        bad.append('tab')
    return bad


def check(d, quiet=False):
    src = read_src(d)
    todo = {}
    for lang in LANGS:
        for name, rows in src.items():
            p = os.path.join(d, 'out', lang, name)
            got = read_out(p) if os.path.exists(p) else {}
            missing = [r[0] for r in rows if r[0] not in got]
            bad = {r[0]: problems(r, got[r[0]]) for r in rows if r[0] in got and problems(r, got[r[0]])}
            if missing or bad:
                todo[(lang, name)] = (missing, bad)
                if not quiet:
                    print('%s/%s: %d missing, %d bad%s' % (lang, name, len(missing), len(bad),
                                                           (' e.g. %s' % next(iter(bad.items())),) [0] if bad else ''))
    if not quiet:
        print('%d of %d chunks need work' % (len(todo), len(LANGS) * len(src)))
    return todo


def write(lang, doc):
    import gzip
    raw = (json.dumps(doc, ensure_ascii=False, indent=0, sort_keys=True) + '\n').encode('utf-8')
    with open(os.path.join(OUT, lang + '.json'), 'wb') as f:
        f.write(raw)
    with open(os.path.join(APP, lang + '.json.gz'), 'wb') as f:
        with gzip.GzipFile(filename='', mode='wb', fileobj=f, compresslevel=9, mtime=0) as z:   # (the same bytes each build)
            z.write(raw)


def build(d):
    src = read_src(d)
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(APP, exist_ok=True)
    write('en', {'version': 1, 'lang': 'en', 'lines': {}, 'names': {}, 'countries': dict(numbers_mod.COUNTRIES)})
    for lang in LANGS:
        doc = {'version': 1, 'lang': lang, 'lines': {}, 'names': {}, 'countries': {}}
        short = 0
        for name, rows in src.items():
            p = os.path.join(d, 'out', lang, name)
            got = read_out(p) if os.path.exists(p) else {}
            for row in rows:
                tr = got.get(row[0])
                if not tr or problems(row, tr):
                    short += 1
                    continue
                if row[2].startswith('country_'):
                    doc['countries'][row[2][len('country_'):]] = tr
                elif row[2].startswith('name_'):
                    doc['names'][row[3]] = tr
                else:
                    doc['lines'][row[3]] = tr
        write(lang, doc)
        print('%s: %d lines, %d names, %d countries%s' % (lang, len(doc['lines']), len(doc['names']),
                                                       len(doc['countries']), ', %d missing' % short if short else ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('split', 'check', 'build'))
    ap.add_argument('dir')
    ap.add_argument('--size', type=int, default=100000, help='English characters a chunk (split)')
    a = ap.parse_args()
    {'split': lambda: split(a.dir, a.size), 'check': lambda: check(a.dir), 'build': lambda: build(a.dir)}[a.cmd]()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
