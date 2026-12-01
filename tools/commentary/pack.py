"""The commentary as download-on-demand packs (the user, 30 Nov 2026: "Download on demand"; English too since 1 Dec
2026, ~700 MB on S0 with every player's name, too big to ship in the app): each
language's recorded folder (tools/commentary/recorded/<lang>/: bank.json, the MP3s, names/) zipped as
<lang>-<version>.zip, the version a hash of its bank.json; client/acr_daily/commentary/packs.json lists each pack's
version, size and SHA-256 and ships with the app (commentator.Packs reads it, downloads the pack for the app's language
from the GitHub release PACK_TAG, checks it, unpacks it into the settings folder).

    python tools/commentary/pack.py fr it ja        -> dist/commentary/<lang>-<version>.zip + packs.json updated
Then attach the zips to the release PACK_TAG (commentator.PACK_URL)."""
import hashlib
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, 'client', 'acr_daily', 'commentary')
OUT = os.path.join(ROOT, 'dist', 'commentary')
MANIFEST = os.path.join(SRC, 'packs.json')


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pack(lang):
    folder = os.path.join(HERE, 'recorded', lang)          # (record.out_folder)
    bank_path = os.path.join(folder, 'bank.json')
    with open(bank_path, 'rb') as f:
        bank_raw = f.read()
    bank = json.loads(bank_raw)
    version = hashlib.sha256(bank_raw).hexdigest()[:10]
    named = set()
    for d in (bank.get('names') or {}).values():
        for x in d['lines'].values():                  # (English: several of each kind, a list)
            for y in (x if isinstance(x, list) else [x]):
                named.add(y['f'])
    files = ['bank.json'] + sorted({x['f'] for x in bank['lines']} | named)
    missing = [f for f in files if not os.path.exists(os.path.join(folder, f))]
    if missing:
        raise SystemExit('%s: %d files of bank.json missing, e.g. %s' % (lang, len(missing), missing[:3]))
    os.makedirs(OUT, exist_ok=True)
    name = '%s-%s.zip' % (lang, version)
    path = os.path.join(OUT, name)
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as z:         # (MP3s don't compress)
        for f in files:
            z.write(os.path.join(folder, f), f)
    entry = {'version': version, 'file': name, 'size': os.path.getsize(path), 'sha256': sha256_of(path),
             'files': len(files), 'label': (bank.get('voices') or {}).get('lead', {}).get('label')}
    print('%s: %s, %d files, %.1f MB' % (lang, name, len(files), entry['size'] / 1e6))
    return entry


def main():
    langs = sys.argv[1:]
    if not langs:
        raise SystemExit(__doc__)
    try:
        with open(MANIFEST, encoding='utf-8') as f:
            man = json.load(f)
    except (OSError, ValueError):
        man = {}
    for lang in langs:
        man[lang] = pack(lang)
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=1, sort_keys=True)
    print('packs.json:', ', '.join(sorted(man)))


if __name__ == '__main__':
    main()
