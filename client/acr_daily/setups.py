"""SETUPS (the user, 29 Nov 2026): car setups shared by the drivers, for a car and a stage (or any stage of a surface).

The game's setup is what the game mod reads off the car (drive.lua read_setup: the setup component's snapshot, as the
game carries it between a Rally Weekend's stages): {id, by: {<path>: <value>}}. Shared on the server (src/setups.js:
public ones listed, private ones by their code), and as a file to send to someone: .acrsetup, JSON

    {"format": "acrsetup", "v": 1, "code"?, "car": <game car id>, "track"?: <game stage id>, "surface"?,
     "title", "notes", "author"?, "setup": {"id"?, "by": {...}}}

ACR Launcher shares setups in files with the same ending and another format in them (`acr-launcher-setup`): read here too
(from_launcher), and written for it (for_launcher), since ours it doesn't know: it has the editor, this app has none.

A setup picked (USE) for a car (and a stage: else for any stage) is kept here, picks.json, and goes on the car when DRIVE
sets up a daily or an event in the running game (ingamedrive.setup_of: carSetup; drive.lua setup_preload)."""
import json
import os
import re
import time

from . import settings

DIR = os.path.join(settings.DIR, 'setups')            # files saved (SAVE FILE) and opened (the import folder)
PICKS = os.path.join(DIR, 'picks.json')
EXT = '.acrsetup'
ANY = '*'                                              # a pick for any stage
ID_RE = re.compile(r'^[A-Za-z0-9_]{2,80}$')
MAX_SETTINGS = 400


class SetupError(Exception):
    pass


def clean_setup(d):
    """The game's setup as read ({id?, by}) -> the same, cleaned, or None when it isn't one (server: cleanSetup)."""
    if not isinstance(d, dict) or not isinstance(d.get('by'), dict) or not d['by']:
        return None
    by = {}
    for k, v in d['by'].items():
        if not isinstance(k, str) or not k or len(k) > 160 or not isinstance(v, (str, int, float)) or isinstance(v, bool):
            return None
        by[k] = str(v)[:80]
        if len(by) > MAX_SETTINGS:
            return None
    out = {'by': by}
    if isinstance(d.get('id'), str) and 0 < len(d['id']) <= 80:
        out['id'] = d['id']
    return out


def from_launcher(doc):
    """What ACR Launcher's setup file says ({"Format": "acr-launcher-setup", "FormatVersion": 1, "Setup": {"Car", "Name", "Author", "Track",
    "Surfaces", "Values": [{"Key", "Value"}]}}), as a file of ours has it. The settings go by the game's own paths in both."""
    s = doc.get('Setup')
    v = doc.get('FormatVersion')                           # (a newer one that still says it the same way is read all the same)
    if not isinstance(v, int) or v < 1 or not isinstance(s, dict) or not isinstance(s.get('Values'), list) or \
            not all(isinstance(x, dict) and isinstance(x.get('Key'), str) and isinstance(x.get('Value'), str) for x in s['Values']):
        raise SetupError('a setup of a newer ACR Launcher')
    on = [x for x in s.get('Surfaces') or [] if x in ('Gravel', 'Tarmac', 'Snow')] if isinstance(s.get('Surfaces'), list) else []
    return {'format': 'acrsetup', 'car': s.get('Car'), 'track': s.get('Track'), 'surface': on[0] if len(on) == 1 else None,
            'title': s.get('Name'), 'author': s['Author'][:40] if isinstance(s.get('Author'), str) and s['Author'] else None,
            'setup': {'by': {v.get('Key'): v.get('Value') for v in s['Values'] if isinstance(v, dict)}}}


def from_file_data(doc):
    """A .acrsetup file's JSON -> {car, track, surface, title, notes, author, code, setup}. Raises SetupError."""
    if isinstance(doc, dict) and doc.get('Format') == 'acr-launcher-setup':
        doc = from_launcher(doc)
    if not isinstance(doc, dict) or doc.get('format') != 'acrsetup':
        raise SetupError('not an ACR DAILY setup file')
    car = doc.get('car')
    if not isinstance(car, str) or not ID_RE.match(car):
        raise SetupError('the file names no car')
    track = doc.get('track') if isinstance(doc.get('track'), str) and ID_RE.match(doc['track']) else None
    setup = clean_setup(doc.get('setup'))
    if not setup:
        raise SetupError('the file has no settings')
    title = str(doc.get('title') or '').strip()[:60] or car
    code = doc.get('code') if isinstance(doc.get('code'), str) and re.match(r'^[a-z0-9]{10}$', doc['code']) else None
    return {'car': car, 'track': track, 'surface': doc.get('surface') if doc.get('surface') in ('Gravel', 'Tarmac', 'Snow') else None,
            'title': title, 'notes': str(doc.get('notes') or '')[:600], 'author': doc.get('author'), 'code': code,
            'setup': setup}


def read_file(path):
    """A .acrsetup file -> from_file_data's dict. Raises SetupError."""
    try:
        with open(path, encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError, RecursionError) as e:
        raise SetupError('the file can\'t be read (%s)' % type(e).__name__) from None
    return from_file_data(doc)


def file_data(s):
    """A setup ({car, track, surface, title, notes, author, code, setup}) -> the .acrsetup file's JSON."""
    return {'format': 'acrsetup', 'v': 1, 'code': s.get('code'), 'car': s['car'], 'track': s.get('track'),
            'surface': s.get('surface'), 'title': s.get('title') or s['car'], 'notes': s.get('notes') or '',
            'author': s.get('author'), 'setup': clean_setup(s.get('setup') or s.get('data'))}


def for_launcher(s, now=None):
    """A setup -> what ACR Launcher's Import takes (its FormatVersion 1, as from_launcher reads it): there it goes into the game's own setups and can
    be edited. The time is the game's: 100 ns steps since the year 1."""
    setup = clean_setup(s.get('setup') or s.get('data'))
    if not setup:
        raise SetupError('not a setup')
    return {'Format': 'acr-launcher-setup', 'FormatVersion': 1, 'Setup': {
        'Car': s['car'], 'Name': s.get('title') or s['car'], 'Author': s.get('author') or '', 'Ticks': (int(time.time() if now is None else now) + 62135596800) * 10**7,
        'GameVersion': '', 'Track': s.get('track') or '', 'Surfaces': [s['surface']] if s.get('surface') else [], 'Weathers': [], 'Tags': [],
        'Values': [{'Key': k, 'Value': v} for k, v in setup['by'].items()]}}


def safe_name(title):
    return re.sub(r'\s+', '-', re.sub(r'[^A-Za-z0-9 _-]+', '', title or '').strip())[:40] or 'setup'


def write_file(s, folder=None, launcher=False):
    """The setup saved as a file in the folder (DIR) -> its path (an existing one of the same name: a number added). launcher: as ACR Launcher
    reads it, in a folder of its own, so MY FILES doesn't list it twice."""
    folder = folder or (os.path.join(DIR, 'ACR Launcher') if launcher else DIR)
    doc = for_launcher(s) if launcher else file_data(s)
    os.makedirs(folder, exist_ok=True)
    base = safe_name(s.get('title')) + ('-' + s['code'] if s.get('code') else '')
    path = os.path.join(folder, base + EXT)
    k = 2
    while os.path.exists(path):
        path = os.path.join(folder, '%s-%d%s' % (base, k, EXT))
        k += 1
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    os.replace(path + '.tmp', path)
    return path


def files(folder=None):
    """The setup files in the folder (DIR: sent by a friend, saved here), newest first -> [(path, setup dict)],
    unreadable ones left out."""
    folder = folder or DIR
    out = []
    try:
        names = [n for n in os.listdir(folder) if n.lower().endswith(EXT)]
    except OSError:
        return out
    def mtime(x):
        try:
            return -os.path.getmtime(os.path.join(folder, x))
        except OSError:
            return 0
    for n in sorted(names, key=mtime):
        try:
            out.append((os.path.join(folder, n), read_file(os.path.join(folder, n))))
        except Exception:                        # (anything in a file someone sent: left out)
            pass
    return out


# ---------------------------------------------------------------- picks: the setup DRIVE puts on a car

def _load_picks(path=None):
    try:
        with open(path or PICKS, encoding='utf-8') as f:
            p = json.load(f)
        return p if isinstance(p, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_picks(p, path=None):
    path = path or PICKS
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(p, f, ensure_ascii=False)
    os.replace(path + '.tmp', path)


def pick(s, stage=None, path=None):
    """USE: the setup s ({car, title, code?, setup}) put on its car by DRIVE, on that stage (None: on any stage)."""
    setup = clean_setup(s.get('setup') or s.get('data'))
    if not setup or not ID_RE.match(str(s.get('car') or '')):
        raise SetupError('not a setup')
    p = _load_picks(path)
    p.setdefault(s['car'], {})[stage or ANY] = {'title': s.get('title') or s['car'], 'code': s.get('code'),
                                                 'setup': setup, 'at': int(time.time())}
    _save_picks(p, path)


def unpick(car, stage=None, path=None):
    """The car (on that stage, or any) back to its own setup at DRIVE."""
    p = _load_picks(path)
    if (p.get(car) or {}).pop(stage or ANY, None) is not None:
        if not p[car]:
            del p[car]
        _save_picks(p, path)


def picked(car, stage=None, path=None):
    """The setup picked for the car on that stage (its own pick first, else the any-stage one) -> {title, code, setup,
    stage (None: any)} or None."""
    by = _load_picks(path).get(car or '') or {}
    for k in ([stage] if stage else []) + [ANY]:
        x = by.get(k)
        if isinstance(x, dict) and clean_setup(x.get('setup')):
            return dict(x, stage=None if k == ANY else k)
    return None


def all_picks(path=None):
    """{car: {stage | '*': {title, code, setup, at}}}."""
    return _load_picks(path)


# ---------------------------------------------------------------- the setups of the last finishes
# The ACR DAILY pages are in the game's menus, where there is no car to read: SHARE MY SETUP offers the setup the car had
# at each of the last finish lines instead (the game mod keeps it there: drive.lua capture, ingame-finishcar.json's
# setup), each with the car and stage the app knew it for.
LAST = os.path.join(DIR, 'last.json')
LAST_KEPT = 20


_PENDING = []                    # [(car, stage, when, finish file)]: finishes whose setup wasn't on disk yet


def remember(car_id, stage_id, path=None, finish_file=None, when=None):
    """A stage finished just now (a daily's, a time trial's, an event's) with that car: its setup at the line kept,
    read from the game mod's file (not there yet: looked for again when the list is read, recent())."""
    from . import ingamedrive
    if not car_id or not ID_RE.match(str(car_id)):
        return
    when = when or time.time()
    whole = ingamedrive.read_finish_car(finish_file, now=when)
    setup = clean_setup((whole or {}).get('setup'))
    if setup is None:
        if not any(p[:2] == (car_id, stage_id) for p in _PENDING):
            _PENDING.append((car_id, stage_id, when, finish_file))
        return
    last = [x for x in _recent(path) if not (x['car'] == car_id and x.get('stage') == stage_id and x['setup'] == setup)]
    last.insert(0, {'car': car_id, 'stage': stage_id if stage_id and ID_RE.match(str(stage_id)) else None,
                    'at': int(time.time()), 'setup': setup})
    p = path or LAST
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(last[:LAST_KEPT], f)
    os.replace(p + '.tmp', p)


def recent(path=None):
    """The setups of the last finishes, newest first -> [{car, stage, at, setup}] (the ones waiting for the game mod's
    file looked for first)."""
    waiting = list(_PENDING)
    del _PENDING[:]
    for car, stage, when, ff in waiting:
        if time.time() - when < 600:
            remember(car, stage, path, ff, when)
    del _PENDING[:]                              # (still not there once more: given up)
    return _recent(path)


def _recent(path=None):
    try:
        with open(path or LAST, encoding='utf-8') as f:
            got = json.load(f)
    except (OSError, ValueError):
        return []
    return [x for x in got if isinstance(x, dict) and ID_RE.match(str(x.get('car') or '')) and clean_setup(x.get('setup'))] \
        if isinstance(got, list) else []

