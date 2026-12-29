"""Settings and local files, in %APPDATA%\\ACR Daily."""
import json
import os
import sys
import threading

# The server the app talks to: build.bat <url> writes it into _server.txt (bundled in the exe).
# A "server" entry in settings.json overrides it on one PC.
def _default_server():
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_server.txt'), encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


DEFAULT_SERVER = _default_server()

# For development: ACR_DAILY_HOME = another folder for the settings (sign-in, queue, backups), ACR_DAILY_SERVER =
# another server (e.g. a local `wrangler dev`), so a test never touches the real app's sign-in.
# The unit tests never use the real folder, however they are started: one that forgot to point DIR elsewhere wrote over a
# developer's own settings.json and its .bak, the sign-in with them (29 Dec 2026). (The app itself never loads unittest.)
TESTING = 'unittest' in sys.modules and not getattr(sys, 'frozen', False)


def _test_home():
    import atexit
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix='acr-daily-tests-')
    atexit.register(shutil.rmtree, d, True)
    return d


DIR = os.environ.get('ACR_DAILY_HOME') or os.path.join(
    _test_home() if TESTING else os.environ.get('APPDATA') or os.path.expanduser('~'), 'ACR Daily')
PENDING = os.path.join(DIR, 'pending.json')      # runs not sent yet (offline)
RESULTS = os.path.join(DIR, 'results.jsonl')     # every run, kept locally
ROUTES = os.path.join(DIR, 'routes')              # routes recorded in admin mode

DEFAULTS = {
    'server': '',
    'token': '',
    'steamId': '',
    'name': '',
    # onlyOnDaily: the displays (drawn by the game) show only while an event's stage + car are loaded
    # scale: their size in the game. (0.1.6 dropped the windows over the game, and with them x / y, locked and
    # hideOverGame: load() takes them out of an older settings.json.)
    'overlay': {'scale': 1.0, 'visible': True, 'onlyOnDaily': True},
    # autoDrive: after DRIVE, press the game's menu keys up to the Service Park (autodrive.py); off until turned on
    'autoDrive': False,
    # replays (replays.py): every run kept as one (on), the newest `keep`; a steward's request sent by itself or asked
    'replays': {'on': True, 'keep': 100, 'send': 'auto'},
    # the post-race interview after a run (questionnaire.py): asked, or never
    'interview': True,
    # ... and which of its three steps: 'question', 'voice', 'text' (None: all three)
    'interviewParts': None,
    'admin': False,
    'adminKey': '',
}


OLD_OVERLAY = ('hideDriving', 'hideOverGame', 'locked', 'x', 'y')


def _file():
    """settings.json, in DIR as it is now (a test that points DIR elsewhere never touches the real one)."""
    return os.path.join(DIR, 'settings.json')


def write_durable(path, data):
    """`data` (bytes) written as `path` so that a hard crash (the PC itself going down) leaves the old file or the new
    one, never an empty one: a temp file, flushed to the disk, then swapped in. Without the flush Windows keeps the new
    file's bytes in its cache for a while, and a PC that dies meanwhile can come back with the file there but empty or
    zeroed (#146: a crash that took the PC down signed the player out and put the app in Windows' language)."""
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _read(path):
    """-> the settings in `path` (a dict), else None: missing, unreadable, or not settings (an empty or zeroed file
    after a crash)."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


class Settings(dict):
    """The settings as load() read them, with what they held then (_base): save() writes only what was changed in this
    copy since, and keeps the rest as the file has it now. The app keeps one copy for its whole run (app.s) while other
    parts of it write their own keys straight to the file (the one stage list's record of the stages it put in the
    game, the calendars', the exporter's...): the app's next save of its old copy put those back as they were at its
    start, and a community stage in the game was "not in the game" after a time trial (#156, 18 Dec 2026)."""
    _base = None


def _copy(d):
    return json.loads(json.dumps(d))


def load():
    s = Settings(_load())
    s._base = _copy(s)
    return s


def _load():
    s = json.loads(json.dumps(DEFAULTS))
    data = _read(_file())
    if data is None and os.path.exists(_file()):     # (there but broken: the copy save() keeps, as it was last saved)
        data = _read(_file() + '.bak')
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(s.get(k), dict):
            s[k].update(v)
        else:
            s[k] = v
    if isinstance(s.get('overlay'), dict):
        for k in OLD_OVERLAY:                  # (the windows over the game's settings: gone in 0.1.6)
            s['overlay'].pop(k, None)
    s.pop('widgets', None)                     # (the display windows' own: the strip and the delta, gone 29 Nov 2026)
    return s


_LOCK = threading.Lock()


def save(s):
    """settings.json, then the same as settings.json.bak (load's when settings.json is broken): one after the other,
    each flushed to the disk, so whenever the PC goes down one of the two is whole. A copy from load() (Settings): only
    the keys it changed since are written over the file as it is now; it then holds the file's other keys too."""
    with _LOCK:
        os.makedirs(DIR, exist_ok=True)
        out = s
        base = getattr(s, '_base', None)
        if isinstance(base, dict):
            now = _load()
            out = dict(now)
            for k in set(s) | set(base):
                if k in s and (k not in base or s[k] != base[k]):
                    out[k] = s[k]                       # (changed here)
                elif k not in s and k in base:
                    out.pop(k, None)                    # (taken out here)
            for k in [k for k in s if k not in out]:
                del s[k]
            for k, v in out.items():                    # (this copy as the file is now: the others' keys in it too)
                if k not in s or s[k] != v:
                    s[k] = _copy(v)
            s._base = _copy(out)
        data = json.dumps(out, indent=2).encode('utf-8')
        write_durable(_file(), data)
        write_durable(_file() + '.bak', data)


def server_url(s):
    return (os.environ.get('ACR_DAILY_SERVER') or s.get('server') or DEFAULT_SERVER).rstrip('/')


def append_result(r):
    os.makedirs(DIR, exist_ok=True)
    with open(RESULTS, 'a', encoding='utf-8') as f:
        f.write(json.dumps({k: v for k, v in r.items() if k != 'trace'}) + '\n')
