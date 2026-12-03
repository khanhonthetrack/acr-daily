"""The subtitles' translations (the user, 3 Dec 2026: commentary subtitles "for all 10 languages, English included"):
the commentary is English for now, so a subtitle in another language is the English line translated. Builds, from the
recorded English bank, one file per language:

    tools/commentary/recorded/en/subs/<lang>.json      {"lines": {line id: words in <lang>}}

which pack.py puts in the English pack and commentator.subs_table reads (a line with no entry shows its English words).

  - Every UNIQUE text is translated once (about 24k of the bank's 25k lines) and mapped back to each id that says it.
  - {TIME}, {GAP} and {CLOCK} are kept as they are (the app writes the numbers in: commentator.fill_slots).
  - A driver's own line (bank['names'][sid]['lines'][kind]) is translated as a template with {n} for the name, once for
    all drivers; the app puts the driver's name in ({n} <- the line's 'nm').
  - The second half of two lines said at once ('t2' in bank.json) is keyed '<id>#2' (or its own 'id2' where record.py
    wrote one).
  - The number clips (bank['nums']) and the nl_*/nc_* lines are never subtitled on their own: left out.
  - Resumable: every answer is saved at once in recorded/en/subs/_cache/<lang>.json; a text with a wrong answer (a slot or
    {n} lost, empty, absurdly long) is asked again and, if it keeps failing, left out (its English words show).

    python tools/commentary/subs.py --count                        what there is to translate (no key, no cost)
    python tools/commentary/subs.py fr de --backend claude         Claude API: ANTHROPIC_API_KEY (or --key-file)
    python tools/commentary/subs.py fr de --backend azure          Azure Translator: AZURE_TRANSLATOR_KEY, _REGION
    python tools/commentary/subs.py fr --export todo/              the texts as todo/fr.jsonl ({"k", "en"}) for anyone
                                                                   to translate; --import todo/fr.jsonl ({"k", "tr"})
Then: python tools/commentary/pack.py en   (a new pack version), packs.json, upload to the release (commentator.PACK_URL).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LANGS = {'fr': 'French', 'de': 'German', 'es': 'Spanish', 'it': 'Italian', 'pt': 'Portuguese (Brazil)', 'pl': 'Polish',
         'hu': 'Hungarian', 'ja': 'Japanese', 'zh': 'Simplified Chinese'}
AZURE_LANG = {'pt': 'pt', 'zh': 'zh-Hans'}                       # (the rest: the same code)
SLOTS = re.compile(r'\{(?:TIME|GAP|CLOCK|n)\}')
MODEL = 'claude-haiku-5-5'
CHUNK = 40                                                         # texts per request


def folder(lang='en'):
    return os.path.join(HERE, 'recorded', lang)


def collect(bank):
    """-> ({text: [keys]}, [(key, text)]): each unique text with every key (line id) that uses it. The keys are the
    line ids, '<id>#2' for the second half of two said at once, and for a driver's line the TEMPLATE (their name -> {n})."""
    uses = {}

    def add(key, text):
        if key and text and text.strip():
            uses.setdefault(text.strip(), []).append(key)
    for x in bank.get('lines') or ():
        if str(x.get('e') or '').startswith(('nl_', 'nc_')):
            continue
        add(x.get('id'), x.get('t'))
        if x.get('t2'):
            add(x.get('id2') or '%s#2' % x.get('id'), x['t2'])
    for d in (bank.get('names') or {}).values():
        name = d.get('name') or ''
        for xs in d.get('lines', {}).values():
            for x in (xs if isinstance(xs, list) else [xs]):
                t = x.get('t') or ''
                if name and name in t:
                    t = t.replace(name, '{n}')
                add(x.get('id'), t)
    return uses


def check(en, tr):
    """A translation that kept every slot and {n} the English has (and no others), not empty, not absurd."""
    if not isinstance(tr, str) or not tr.strip():
        return False
    if sorted(SLOTS.findall(en)) != sorted(SLOTS.findall(tr)):
        return False
    return len(tr) <= max(40, 4 * len(en))


# ---------------------------------------------------------------------------------------------- backends
def _post(url, headers, body, tries=5):
    data = json.dumps(body).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=dict(headers, **{'Content-Type': 'application/json'}))
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 529) or i == tries - 1:
                raise SystemExit('%s: HTTP %d %s' % (url.split('/')[2], e.code, e.read()[:300]))
        except OSError:
            if i == tries - 1:
                raise
        time.sleep(2 ** i * 2)


def claude(texts, lang, key):
    """texts -> translations (same order, None where the answer wasn't usable)."""
    prompt = ('You translate the spoken lines of a rally-racing TV commentary (two commentators, David and Ava, and a '
              'roadside reporter, Jimmie) from English into %s, for on-screen subtitles. Natural, lively spoken '
              'language, the same length and tone, rally terms as a fan of the sport in that language would say them. '
              'Keep placeholders exactly as they are: {TIME}, {GAP}, {CLOCK} and {n} (a driver\'s name). Keep '
              'driver names, team names and stage names untranslated. Reply with ONLY a JSON array of %d strings, the '
              'translations in the same order.\n\n%s' % (LANGS[lang], len(texts), json.dumps(texts, ensure_ascii=False)))
    r = _post('https://api.anthropic.com/v1/messages', {'x-api-key': key, 'anthropic-version': '2023-06-01'},
              {'model': MODEL, 'max_tokens': 8000, 'messages': [{'role': 'user', 'content': prompt}]})
    text = ''.join(b.get('text', '') for b in r.get('content', ()))
    m = re.search(r'\[.*\]', text, re.S)
    try:
        out = json.loads(m.group(0)) if m else []
    except ValueError:
        out = []
    return out if len(out) == len(texts) else [None] * len(texts)


def azure(texts, lang, key, region):
    protected = [SLOTS.sub(lambda m: '<span class="notranslate">%s</span>' % m.group(0), t) for t in texts]
    r = _post('https://api.cognitive.microsofttranslator.com/translate?api-version=3.0&from=en&to=%s&textType=html'
              % AZURE_LANG.get(lang, lang),
              {'Ocp-Apim-Subscription-Key': key, 'Ocp-Apim-Subscription-Region': region},
              [{'Text': t} for t in protected])
    out = []
    for x in r:
        t = x['translations'][0]['text']
        out.append(re.sub(r'<[^>]+>', '', t).replace('&amp;', '&').replace('&#39;', "'").replace('&quot;', '"'))
    return out if len(out) == len(texts) else [None] * len(texts)


# ---------------------------------------------------------------------------------------------- the work
def cache_path(lang):
    return os.path.join(folder(), 'subs', '_cache', lang + '.json')


def load_cache(lang):
    try:
        with open(cache_path(lang), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_cache(lang, cache):
    os.makedirs(os.path.dirname(cache_path(lang)), exist_ok=True)
    with open(cache_path(lang), 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, separators=(',', ':'))


def write_table(lang, uses, cache):
    """subs/<lang>.json: {key: words} for every text translated (and checked)."""
    lines = {}
    for en, keys in uses.items():
        tr = cache.get(en)
        if tr:
            for k in keys:
                lines[k] = tr
    out = os.path.join(folder(), 'subs', lang + '.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'lang': lang, 'lines': lines}, f, ensure_ascii=False, separators=(',', ':'))
    return len(lines)


def translate(lang, uses, translator):
    cache = {en: tr for en, tr in load_cache(lang).items() if check(en, tr)}
    todo = [en for en in uses if en not in cache]
    print('%s: %d texts, %d to do' % (lang, len(uses), len(todo)), flush=True)
    failed = []
    for i in range(0, len(todo), CHUNK):
        chunk = todo[i:i + CHUNK]
        for attempt in range(3):
            got = translator(chunk)
            bad = [en for en, tr in zip(chunk, got) if not check(en, tr)]
            for en, tr in zip(chunk, got):
                if check(en, tr):
                    cache[en] = tr.strip()
            chunk = bad
            if not chunk:
                break
            if len(chunk) > 1 and attempt == 1:             # (a bad batch: one at a time)
                got = [translator([en])[0] for en in chunk]
                for en, tr in zip(chunk, got):
                    if check(en, tr):
                        cache[en] = tr.strip()
                chunk = [en for en in chunk if en not in cache]
                break
        failed += chunk
        save_cache(lang, cache)
        print('  %d/%d' % (min(i + CHUNK, len(todo)), len(todo)), flush=True)
    n = write_table(lang, uses, cache)
    print('%s: %d ids written, %d texts left in English: %s' % (lang, n, len(failed), failed[:3]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('langs', nargs='*')
    ap.add_argument('--count', action='store_true')
    ap.add_argument('--backend', choices=['claude', 'azure'])
    ap.add_argument('--key-file')
    ap.add_argument('--export')
    ap.add_argument('--import', dest='imp')
    a = ap.parse_args()
    with open(os.path.join(folder(), 'bank.json'), encoding='utf-8') as f:
        uses = collect(json.load(f))
    chars = sum(len(t) for t in uses)
    if a.count or not a.langs:
        print('%d unique texts, %d characters (x%d languages = %d)' % (len(uses), chars, len(LANGS), chars * len(LANGS)))
        return
    for lang in a.langs:
        if lang not in LANGS:
            raise SystemExit('%s: not one of %s' % (lang, ' '.join(LANGS)))
        if a.export:
            os.makedirs(a.export, exist_ok=True)
            cache = load_cache(lang)
            with open(os.path.join(a.export, lang + '.jsonl'), 'w', encoding='utf-8') as f:
                for en in uses:
                    if not check(en, cache.get(en)):
                        f.write(json.dumps({'k': en, 'en': en}, ensure_ascii=False) + '\n')
            continue
        if a.imp:
            cache = load_cache(lang)
            with open(a.imp, encoding='utf-8') as f:
                for ln in f:
                    d = json.loads(ln)
                    if d.get('k') in uses and check(d['k'], d.get('tr')):
                        cache[d['k']] = d['tr'].strip()
            save_cache(lang, cache)
            print('%s: %d ids written' % (lang, write_table(lang, uses, cache)))
            continue
        if a.backend == 'claude':
            key = open(a.key_file).read().strip() if a.key_file else os.environ.get('ANTHROPIC_API_KEY')
            if not key:
                raise SystemExit('ANTHROPIC_API_KEY (or --key-file) needed')
            translate(lang, uses, lambda texts: claude(texts, lang, key))
        elif a.backend == 'azure':
            key, region = os.environ.get('AZURE_TRANSLATOR_KEY'), os.environ.get('AZURE_TRANSLATOR_REGION', 'global')
            if not key:
                raise SystemExit('AZURE_TRANSLATOR_KEY needed')
            translate(lang, uses, lambda texts: azure(texts, lang, key, region))
        else:
            raise SystemExit('--backend claude|azure, --export or --import')


if __name__ == '__main__':
    main()
