"""DRIVE from a phone: the ACR Daily app for Android (its own repo, acr-daily-android: Moonlight for Android with ACR
Daily's menus) asks this app, over the player's own Tailscale network, to get a daily's stage ready, while the phone
streams the PC (Sunshine on the PC, Moonlight on the phone). The user, 19 Dec 2026: "run all menus on the phone but
driving from pc remotely anywhere on earth".

    phone ──Tailscale──> tailscaled on this PC (tailscale serve --tcp 8834) ──> 127.0.0.1:8834, here

Only on 127.0.0.1: nothing from the LAN or the internet reaches it, and no firewall question is asked. Tailscale's
Serve passes the player's own tailnet to it (ensure_serve: `tailscale serve --bg --tcp 8834 tcp://127.0.0.1:8834`, kept
by Tailscale across restarts). Every request but /hello carries the phone's own ACR Daily sign-in (its Bearer token,
from Steam on the phone): the server says whose it is (/api/me), and only this PC's own driver is let in.

    GET  /phone/v1/hello    {app, version, link}                                   (no sign-in: is the app there?)
    GET  /phone/v1/state    {name, steamId, game {running, ready}, status, drive, dailies [...], pairing}
    POST /phone/v1/drive    {kind: 'daily', slot}  -> {ok, drive}   or 409 {error: words}
                            {kind: 'held'}         (the phone's stream is up: the DRIVE held for it goes on)
                            {kind: 'cancel'}       (the phone's DRIVE screen left before its stream: the held one dropped)
    POST /phone/v1/local    {slot}  X-ACR-Local: <key>  (this PC's second copy: Sunshine's "ACR Daily SS<slot>")
    POST /phone/v1/pair     {pin, name}            -> {ok}          (the PIN typed into Sunshine for the phone)
    GET  /phone/v1/page[?rev=]  the in-game pages' tab on now: {rev, tab, sub, tabs, page, dialog, drive, game, ...}
                            ({rev, same: true, drive} when it is the rev the phone has)
    POST /phone/v1/click    {id}                   -> the page       (a button on the phone's page: the game's click)
    POST /phone/v1/text     {id, words}            -> the page       (a box typed in)
    GET  /phone/v1/pic/<key>                        a picture of the pages (only the ones they showed)

THE PAGES (the user, 19 Dec 2026: "I want the app to do all the menu stuff and the only thing streaming is when
driving"): the phone draws ACR DAILY's in-game pages (ingameapp.py: RANKED, custom events, ONLINE RALLIES, SETTINGS... and
DOWNLOADS, ig_downloads.py) from the same tree the game mod draws, and its buttons are the same clicks: one InGameApp, so
the phone and the game show the same page. The app's questions while the phone works them are put on them (ig.phone_on).
A DRIVE pressed there is held (hold(): the in-game DRIVE, app.ingame_drive, or the game's start, saveslot.LAUNCH_GATE)
and the phone told (drive state 'stream'): it opens its stream first (the game on its screen), then says so ('held'),
and the DRIVE goes on.

DRIVE WITH THE STREAM (the user, 20 Dec 2026: "I want to drive SS1 daily. instead it opens a desktop with open acr
daily app that i need to click play. it should directly go to the stage ... DIRECTLY!"): the phone's daily DRIVE
streams Sunshine's "ACR Daily SS1" (or SS2) app, set up by streamsetup.py: this exe --phone --drive 1. Sunshine starts it
as the stream opens, on the phone's screen; that second copy hands the DRIVE to the one running (POST /phone/v1/local,
with the key only this PC's own copy can read: phonelink.key) or, when none runs, it is the app and drives once its
dailies are in (drive_later). So a DRIVE needs no answer from this link over Tailscale (seen 19 Dec 2026: the phone
found the PC on the home Wi-Fi and never reached it). While the game starts, the stream shows the stage over the
desktop (Cover), not ACR Daily's window.

A phone's DRIVE is the window's DRIVE (app.drive_click, no 'restart the game?' question: the phone asked), after
the game is started if it isn't running and its mod answers: then the in-game DRIVE takes it to the Service Park
(ingamedrive.py), no restart. What it does is told back as drive {state, words}: starting (the game starting), working
(set up being done), asked (a question in the game: the stake), ready (on the way to the Service Park), launched (the
old way: the game started on a set-up save), failed (words say why). The app's hooks (note, retry) say each step.

SETTINGS > PHONE (settings phoneLink): off until turned on. The Sunshine login for pairing (made by ACR Daily's SET UP:
streamsetup.py) is kept encrypted for this Windows user (DPAPI), never in plain text."""
import base64
import ctypes
import hashlib
import hmac
import http.server
import json
import os
import re
import secrets
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import USER_AGENT, __version__
from .i18n import _

PORT = 8834
TAILSCALE = os.path.join(os.environ.get('ProgramFiles') or r'C:\Program Files', 'Tailscale', 'tailscale.exe')
SUNSHINE = 'https://localhost:47990'
AUTH_OK_S = 600                  # a phone's sign-in checked with the server: trusted this long
AUTH_BAD_S = 30                  # ... a refused one: not asked again for this long
AUTH_PER_MIN = 20                # at most this many checks with the server a minute (nobody hammers it through here)
START_WAIT_S = 240               # the game started for a phone's DRIVE: this long for it and its mod to be ready
TICK_MS = 2000                   # while waiting for it: looked at this often
TK_WAIT_S = 6.0                  # a request's look at the app (on its own thread): at most this long
PENDING = ('starting', 'working', 'asked')
HOLD_ARM_S = 120                 # a click on the phone's pages: a DRIVE it leads to this long after is held for its stream
HOLD_S = 180                     # a DRIVE held: the phone's stream up within this long, else dropped
PHONE_ON_S = 90                  # the phone's pages looked at: the app's questions put on them this long after
PIC_KEEP = 4000                  # the pictures the pages showed, the phone may ask for (the last ones)
PIC_MAX = 8 << 20
BODY_MAX = 16384
CREATE_NO_WINDOW = 0x08000000
KEY_FILE = 'phonelink.key'       # (settings.DIR) the key of /phone/v1/local: this PC's own copies only
LOCAL_WAIT_S = 90                # a DRIVE that came with the stream, the app just started: this long for its dailies
COVER_MAX_S = 300                # the stage over the stream's desktop at most this long
COVER_GAME_S = 4                 # ... gone this long after the game is up (its own window then)
COVER_FAILED_S = 12              # ... a DRIVE that could not be done: why, this long

_link = None                     # the Link while serving


def on(s):
    """SETTINGS > PHONE: Drive from my phone."""
    return bool((s or {}).get('phoneLink'))


# ---------------------------------------------------------------------- the app's side (its Tk thread)
def new_drive():
    """started: when it was asked (the phone knows its own from an older one by it); via: 'phone' (its POST), 'app'
    (with the stream: Sunshine's "ACR Daily SS<slot>"), 'held' (pressed on the phone's pages)."""
    return {'id': 0, 'kind': '', 'slot': None, 'state': 'idle', 'words': '', 'at': 0, 'started': 0, 'via': ''}


def pending(app):
    """A phone's DRIVE on its way (the app's questions are asked in the game then, not in a window behind it)."""
    lk = _link
    return lk is not None and lk.app is app and lk.drive['state'] in PENDING


def note(app, state, words=''):
    """(the app's hooks) A step of the DRIVE in progress: told to the phone, if it is a phone's."""
    lk = _link
    if lk is None or lk.app is not app or lk.drive['state'] not in PENDING:
        return
    lk.set(state, words)


def retry(app, why):
    """(the app's in-game DRIVE failed with `why`) A phone's DRIVE right after the game started: the game not in its
    main menu yet (its intro, a title screen) is no failure, the DRIVE is sent again shortly. -> True when it will be."""
    lk = _link
    if lk is None or lk.app is not app or lk.drive['state'] not in PENDING:
        return False
    if not str(why or '').startswith("not in the game's main menu"):
        return False
    if time.time() - lk.started_game_at > START_WAIT_S:
        return False
    lk.set('starting', _('Waiting for the game\'s main menu…'))
    did = lk.drive['id']
    app.root.after(3000, lambda: lk.drive['id'] == did and lk.drive['state'] == 'starting' and lk.go(did))
    return True


def hold(app, fn, what='', kind='ingame'):
    """(app.ingame_drive, the game's start: saveslot.LAUNCH_GATE) A DRIVE pressed on the phone's pages, its stream not up
    yet: kept (fn() once it is: Link.release) and the phone told to open its stream. -> True when held."""
    lk = _link
    if lk is None or lk.app is not app or lk.streaming or time.monotonic() > lk.armed_until:
        return False
    lk.armed_until = 0.0                             # (one DRIVE a click)
    lk.held = {'fn': fn, 'kind': kind, 'what': str(what or ''), 'at': time.monotonic()}
    words = (_('Opening the stream to start the game…') if kind == 'launch' else
             (_('Opening the stream for %s…') % what) if what else _('Opening the stream…'))
    lk.drive = dict(new_drive(), id=lk.drive['id'] + 1, kind='held', state='stream', words=words, at=int(time.time()),
                    started=int(time.time()), via='held', what=str(what or ''))
    return True


def _gate(start):
    """saveslot.LAUNCH_GATE: the game started from the phone's pages waits for its stream (on its screen, then)."""
    lk = _link
    return lk is not None and hold(lk.app, start, '', 'launch')


def why_not(app, slot):
    """Why daily `slot` can't be driven from the phone now (words), or ''."""
    if not app.s.get('token'):
        return _('ACR Daily on the PC is signed out: sign in there first.')
    if slot not in getattr(app, 'dailies', {}):
        return _('There is no SS%d today.') % slot
    if getattr(app, '_restarting', False):
        return _('The game is restarting.')
    if getattr(app, '_drive_wait', None):
        return str(app._drive_wait)
    try:
        if any(x.get('judge') and x['judge'].state == 'running' for x in app.dailies.values()) or app._tt_running():
            return _('Finish or leave the stage you are on first.')
        if app._waiting_text():
            return _("Your last run is waiting for the game's official time.")
        offer = app._stake_offer(slot)
    except Exception:
        offer = None
    if offer and offer[0] == 'no':
        return str(offer[1])
    return ''


def snapshot(app):
    """What the phone shows (on the Tk thread)."""
    from . import ingamedrive, saveslot
    from .app import conditions, is_weekend, stage_name
    running = saveslot.game_running()
    try:
        ready = bool(running and ingamedrive.ready(app))
    except Exception:
        ready = False
    dailies = []
    for slot in sorted(getattr(app, 'dailies', {})):
        ch = app.dailies[slot].get('ch') or {}
        why = why_not(app, slot)
        try:
            driven = bool(app._driven(slot))
        except Exception:
            driven = False
        dailies.append({'slot': slot, 'title': 'SS%d' % slot, 'stage': stage_name(ch), 'rally': ch.get('rally') or '',
                        'car': ch.get('car') or '', 'conditions': conditions(ch), 'weekend': is_weekend(ch),
                        'driven': driven, 'stake': int((ch.get('wager') or {}).get('stake') or 0),
                        'canDrive': not why, 'why': why})
    try:
        status = str(app.sub_l.cget('text'))
    except Exception:
        status = ''
    lk = _link
    if lk is not None:
        lk.expire()
    return {'app': 'ACR Daily', 'version': __version__, 'name': app.s.get('name') or '', 'steamId': app.s.get('steamId') or '',
            'game': {'running': bool(running), 'ready': ready}, 'status': status,
            'drive': dict(lk.drive) if lk else new_drive(), 'dailies': dailies,
            'pairing': {'sunshine': bool(sunshine_login(app.s))}}


# ---------------------------------------------------------------------- the pages on the phone (the Tk thread)
PAGE_KEYS = ('t', 'c', 's', 'sz', 'f', 'fg', 'wrap', 'j', 'sp', 'sh', 'max', 'bg', 'a', 'r', 'ol', 'olw', 'p', 'al', 'va',
             'fill', 'pad', 'gap', 'w', 'h', 'minw', 'minh', 'maxw', 'id', 'hov', 'hfg', 'foc', 'cal', 'hint', 'multi',
             'src', 'fill_crop', 'stretch', 'clip', 'bar', 'sk')


def tabs_of():
    """The phone's header: the game's tabs (HOME is the phone's own TODAY), then DOWNLOADS (ig_downloads.py)."""
    from .ingameapp import TABS
    return [[k, label] for k, label in TABS if k != 'home'] + [['downloads', _('DOWNLOADS')]]


def page_of(app):
    """What the phone draws: the tab on now under its own header, the question over it, where a DRIVE is."""
    from . import ingamedrive, saveslot
    from .ingamekit import col, sp
    lk = _link
    ig = app.ingame_app
    ig.phone_until = time.monotonic() + PHONE_ON_S
    lk.streaming = False                             # (the phone looks at its pages: not at its stream)
    lk.expire()
    _m, body = ig.inner()
    node = col(ig.status(), ig.card_bar(), sp(h=12), body)
    d = ig.dialog
    dialog = None
    if d:
        dialog = {'title': str(d.get('title') or ''), 'lines': [str(x) for x in d.get('lines') or [] if x],
                  'go': str(d['go'][0]) if d.get('go') else None, 'cancel': str(d.get('cancel') or _('CANCEL')),
                  'field': str(d.get('field') or '') if 'field' in d else None, 'safe': bool(d.get('safe'))}
    running = saveslot.game_running()
    try:
        ready = bool(running and ingamedrive.ready(app))
    except Exception:
        ready = False
    drv = getattr(app, 'driver', None) or {}
    credits = (getattr(app, 'credits', None) or {}).get('balance')
    out = {'tab': ig.head_tab(), 'sub': ig.tab, 'prep': bool(ig.prep), 'tabs': tabs_of(), 'page': lk.tree(node),
           'dialog': dialog, 'game': {'running': bool(running), 'ready': ready},
           'name': drv.get('name') or app.s.get('name') or '', 'credits': credits}
    out['rev'] = hashlib.sha1(json.dumps(out, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
    out['drive'] = dict(lk.drive)
    return out


def click_of(app, id_):
    """A button pressed on the phone's page: the game's own click (ingameapp.click), the app's questions on the page."""
    lk = _link
    ig = app.ingame_app
    ig.phone_until = time.monotonic() + PHONE_ON_S
    lk.streaming = False
    lk.armed_until = time.monotonic() + HOLD_ARM_S   # (a DRIVE it leads to waits for the phone's stream: hold)
    if id_ and id_ != 'close':                       # (the game's ×: the game's menu back, nothing on the phone)
        ig.click(id_)
    return page_of(app)


def text_of(app, id_, words):
    lk = _link
    ig = app.ingame_app
    ig.phone_until = time.monotonic() + PHONE_ON_S
    lk.streaming = False
    lk.armed_until = time.monotonic() + HOLD_ARM_S
    ig.text(id_, words)
    return page_of(app)


# ---------------------------------------------------------------------- the link
class Link:
    def __init__(self, app):
        self.app = app
        self.drive = new_drive()
        self.started_game_at = 0.0
        self.server = None
        self.serve = ''              # what `tailscale serve` said ('' not tried, 'ok', or why not)
        self._auth = {}              # sha256(token) -> (steamId or None, until)
        self._asked = []             # when the server was last asked (AUTH_PER_MIN)
        self._lock = threading.Lock()
        self.streaming = False       # the phone's stream up (its DRIVE sent after it; its pages looked at: down)
        self.armed_until = 0.0       # a click on the phone's pages: a DRIVE until then is held (hold())
        self.held = None             # {fn, kind ('ingame' | 'launch'), what, at}: the DRIVE waiting for the stream
        self.pics = {}               # key -> a picture file the pages showed (only those are served)
        self._pics_lock = threading.Lock()
        self.local_key = secrets.token_hex(32)   # (/phone/v1/local: written to KEY_FILE for this PC's second copy)
        self.cover = None            # the stage shown over the stream's desktop while the game starts (Cover)

    def screen(self, value):
        """The phone's screen ('2340x1080', the long side first), as it says it: kept (settings phoneScreen) for the
        phone-sized screen the stream is on (streamsetup.py)."""
        m = re.fullmatch(r'\s*(\d{3,5})x(\d{3,5})\s*', value or '')
        if not m:
            return
        w, h = int(m.group(1)), int(m.group(2))
        size = '%dx%d' % (max(w, h), min(w, h))
        if self.app.s.get('phoneScreen') != size:
            def keep():
                self.app.s['phoneScreen'] = size
                self.app.save_settings()
            self.app.root.after(0, keep)

    # ---- the pages' tree for the phone (Tk thread)
    def tree(self, n):
        """A page's node as the phone gets it: its pictures as keys of this link's (pic), the game's own pictures
        ('ue:...') as their fallback file, or room."""
        if not isinstance(n, dict):
            return None
        out = {k: v for k, v in n.items() if k in PAGE_KEYS and k != 'c'}
        if n.get('t') == 'img':
            src = str(n.get('src') or '')
            if src.startswith('ue:'):
                src = str(n.get('alt') or '')
            key = self.pic_key(src) if src else None
            if key is None:
                out['t'] = 'sp'
                out.pop('src', None)
            else:
                out['src'] = key
        c = n.get('c')
        if isinstance(c, list):
            out['c'] = [x for x in (self.tree(x) for x in c) if x]
        elif isinstance(c, dict):
            out['c'] = self.tree(c)
        return out

    def pic_key(self, path):
        if not os.path.isfile(path):
            return None
        ext = os.path.splitext(path)[1].lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.webp', '.bmp'):
            return None
        key = hashlib.md5(os.path.abspath(path).encode('utf-8')).hexdigest()[:20] + ext
        with self._pics_lock:
            self.pics.pop(key, None)
            self.pics[key] = path
            while len(self.pics) > PIC_KEEP:
                self.pics.pop(next(iter(self.pics)))
        return key

    def pic(self, key):
        """-> (bytes, content type), or None: a picture the pages showed."""
        with self._pics_lock:
            path = self.pics.get(key)
        if not path:
            return None
        try:
            if os.path.getsize(path) > PIC_MAX:
                return None
            with open(path, 'rb') as f:
                data = f.read()
        except OSError:
            return None
        ext = os.path.splitext(path)[1].lower()
        return data, {'.png': 'image/png', '.webp': 'image/webp', '.bmp': 'image/bmp'}.get(ext, 'image/jpeg')

    # ---- a DRIVE (Tk thread)
    def set(self, state, words=''):
        self.drive = dict(self.drive, state=state, words=str(words or ''), at=int(time.time()))

    def expire(self):
        """A DRIVE held too long (the phone's stream never came): dropped."""
        h = self.held
        if h is not None and time.monotonic() - h['at'] > HOLD_S:
            self.held = None
            if self.drive['state'] == 'stream':
                self.set('failed', _('The stream did not start: nothing was driven. DRIVE again.'))

    def release(self):
        """(the phone: its stream is up) The DRIVE held for it goes on. -> None, or words (why not)."""
        self.streaming = True
        self.expire()
        h, self.held = self.held, None
        if h is None:
            return _('Nothing is waiting to be driven: press DRIVE again.')
        self.app.ingame_app.phone_until = 0.0        # (its questions now in the game, which the phone streams)
        self.set('working', _('Starting the game…') if h['kind'] == 'launch' else
                 (_('Setting up %s in the game…') % h['what']) if h['what'] else _('Setting up in the game…'))
        try:
            h['fn']()
        except OSError:
            self.set('failed', _('The game did not start. Start it from Steam, then DRIVE again.'))
            return None
        if h['kind'] == 'launch' and self.drive['state'] in PENDING:
            try:
                status = str(self.app.sub_l.cget('text'))
            except Exception:
                status = ''
            self.set('launched', status or _('The game is starting.'))
        return None

    def cancel(self):
        if self.held is not None:
            self.held = None
            self.set('failed', _('Not driven: the stream was left.'))

    def start_drive(self, kind, slot, via='phone'):
        """-> None (on its way) or words (why not)."""
        from . import ingamedrive, saveslot
        from .app import is_weekend
        a = self.app
        if kind == 'held':
            return self.release()
        if kind == 'cancel':
            self.cancel()
            return None
        if kind != 'daily':
            return _('Only the dailies can be driven from the phone for now.')
        self.streaming = True                        # (the phone sends its DRIVE once its stream is up)
        try:
            slot = int(slot)
        except (TypeError, ValueError):
            return _('There is no such daily.')
        why = why_not(a, slot)
        if why:
            return why
        d = self.drive
        if d['state'] in PENDING and d['slot'] == slot and time.time() - d['at'] < 60:
            return None                                  # (the same DRIVE asked again: the phone retries)
        now = int(time.time())
        self.drive = dict(new_drive(), id=d['id'] + 1, kind=kind, slot=slot, at=now, started=now, via=via)
        did = self.drive['id']
        ch = a.dailies[slot]['ch']
        if not saveslot.game_running():
            if not is_weekend(ch):                       # (no in-game DRIVE for it: set up in the save, game started)
                self.set('working', _('Setting up SS%d…') % slot)
                a.drive_click(slot, confirm=False)
                return None
            self.started_game_at = time.time()
            saveslot.launch_game()
            self.set('starting', _('Starting the game…'))
            a.root.after(TICK_MS, lambda: self._wait(did))
            return None
        if ingamedrive.ready(a) or ingamedrive.not_ready_why(a) != 'mod':
            self.go(did)                                 # (ready, or the old way: drive_click knows what to do)
            return None
        self.started_game_at = self.started_game_at or time.time()
        self.set('starting', _('Waiting for ACR DAILY in the game…'))
        a.root.after(TICK_MS, lambda: self._wait(did))
        return None

    def local_drive(self, slot, waited=0):
        """(Sunshine's "ACR Daily SS<slot>": the phone's DRIVE came with its stream, this PC's second copy said so, or
        this copy was started with it) The DRIVE, as the phone's POST would have made it; the app just started: once its
        dailies are in. Said to the phone through its state, and on the stream (Cover). -> None, or words (why not)."""
        from . import saveslot
        try:
            slot = int(slot)
        except (TypeError, ValueError):
            return _('There is no such daily.')
        a = self.app
        if slot not in (getattr(a, 'dailies', None) or {}) and waited < LOCAL_WAIT_S:
            a.root.after(1000, lambda: self.local_drive(slot, waited + 1))
            return None
        ig = getattr(a, 'ingame_app', None)
        if ig is not None:
            ig.phone_until = 0.0                         # (its questions in the game: on the stream, not on the pages)
        game_up = saveslot.game_running()
        why = self.start_drive('daily', slot, via='app')
        if why:
            now = int(time.time())
            self.drive = dict(new_drive(), id=self.drive['id'] + 1, kind='daily', slot=slot, state='failed', words=why,
                              at=now, started=now, via='app')
        if not game_up or why:
            self.show_cover(slot)
        return why or None

    def show_cover(self, slot):
        if self.cover is not None:
            self.cover.close()
        try:
            self.cover = Cover(self, slot)
        except Exception:                            # noqa: BLE001  (no screen to show it on: the DRIVE goes on)
            self.cover = None

    def _wait(self, did):
        """The game starting for DRIVE `did`: on once its mod answers (or given up)."""
        from . import ingamedrive, saveslot
        d = self.drive
        if d['id'] != did or d['state'] != 'starting':
            return
        waited = time.time() - (self.started_game_at or time.time())
        if waited > START_WAIT_S:
            self.set('failed', _('The game was not ready in time. Press DRIVE in the game.'))
            return
        if not saveslot.game_running() and waited > 90:
            self.set('failed', _('The game did not start. Start it from Steam, then DRIVE again.'))
            return
        if saveslot.game_running() and ingamedrive.ready(self.app):
            self.go(did)
            return
        self.app.root.after(TICK_MS, lambda: self._wait(did))

    def go(self, did):
        """The DRIVE itself, the game up: the window's DRIVE; a stake asked in the game first (the phone can't)."""
        a = self.app
        d = self.drive
        if d['id'] != did:
            return
        slot = d['slot']
        why = why_not(a, slot)
        if why:
            self.set('failed', why)
            return
        try:
            offer = a._stake_offer(slot)
        except Exception:
            offer = None
        ig = getattr(a, 'ingame_app', None)
        if offer and offer[0] == 'stake' and ig is not None:
            from . import ig_daily
            ig_daily.ask_drive(ig, slot)                 # (its DRIVE does drive_click with the stake agreed)
            ig.ask_open = True                           # (the pages over the game, the question on them)
            self.set('asked', _('Answer in the game: SS%d has a stake.') % slot)
            return
        self.set('working', _('Setting up SS%d in the game…') % slot)
        n0 = ig.cmd.get('n') if ig is not None else None
        a.drive_click(slot, confirm=False)
        sent = ig is not None and ig.cmd.get('n') != n0
        if self.drive['id'] == did and self.drive['state'] == 'working' and not sent and not getattr(a, '_restarting', False):
            # (nothing sent to the game, no restart: DRIVE stopped at a question of its own, a download first...)
            try:
                status = str(a.sub_l.cget('text'))
            except Exception:
                status = ''
            self.set('asked', (_('ACR Daily on the PC is asking something: answer it on the stream.') + ' ' + status).strip())

    # ---- who is asking (the server's thread)
    def allowed(self, header):
        """-> (status, words): 200 for this PC's own driver."""
        s = self.app.s
        m = re.match(r'^Bearer\s+([0-9a-f]{64})$', header or '')
        if not m:
            return 401, _('Sign in on the phone first.')
        mine = str(s.get('steamId') or '')
        if not s.get('token') or not mine:
            return 403, _('ACR Daily on the PC is signed out: sign in there first.')
        token = m.group(1)
        key = hashlib.sha256(token.encode()).hexdigest()
        now = time.monotonic()
        with self._lock:
            got = self._auth.get(key)
            if got is None or got[1] < now:
                self._asked = [t for t in self._asked if now - t < 60]
                if len(self._asked) >= AUTH_PER_MIN:
                    return 429, _('Too many tries: wait a minute.')
                self._asked.append(now)
                got = None
        if got is None:
            who = self._whose(token)
            if who is False:                             # (no answer from the server: not cached)
                return 503, _('The ACR Daily server did not answer: try again.')
            got = (who, now + (AUTH_OK_S if who else AUTH_BAD_S))
            with self._lock:
                self._auth[key] = got
        if not got[0]:
            return 401, _('Your sign-in on the phone has ended: sign in again.')
        if got[0] != mine:
            return 403, _('The PC is signed in as another driver.')
        return 200, ''

    def _whose(self, token):
        """The server's word on a token: its Steam id, None (no one's), or False (no answer)."""
        req = urllib.request.Request(self.app.api.base + '/api/me', headers={
            'User-Agent': USER_AGENT, 'Accept': 'application/json', 'Authorization': 'Bearer ' + token})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                me = json.loads(r.read().decode('utf-8') or 'null') or {}
        except urllib.error.HTTPError as e:
            return None if e.code in (401, 403) else False
        except (OSError, ValueError):
            return False
        return str(me.get('steamId') or '') or None if me.get('signedIn') else None

    # ---- serving
    def start(self):
        if self.server is not None:
            return True
        try:
            self.server = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), _handler(self))
        except OSError:
            self.server = None
            return False
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self._ensure_serve, args=(ensure_serve,), daemon=True).start()
        try:                                         # (this PC's second copy reads it: /phone/v1/local)
            p = _key_path()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + '.tmp', 'w', encoding='ascii') as f:
                f.write(self.local_key)
            os.replace(p + '.tmp', p)
        except OSError:
            pass
        return True

    def stop(self):
        s, self.server = self.server, None
        if s is not None:
            s.shutdown()
            s.server_close()
        if self.cover is not None:
            self.cover.close()

    def _ensure_serve(self, fn):
        self.serve = fn()


def ensure_serve(run=subprocess.run, exe=TAILSCALE):
    """Tailscale passing the tailnet's port PORT to this app (127.0.0.1:PORT): set once if it isn't (Tailscale keeps it).
    -> 'ok', or why not ('no tailscale', its words)."""
    if not os.path.exists(exe):
        return 'no tailscale'
    kw = {'capture_output': True, 'text': True, 'timeout': 20, 'creationflags': CREATE_NO_WINDOW if os.name == 'nt' else 0}
    try:
        st = run([exe, 'serve', 'status'], **kw)
        if '127.0.0.1:%d' % PORT in (st.stdout or '') and ':%d' % PORT in (st.stdout or ''):
            return 'ok'
        r = run([exe, 'serve', '--bg', '--tcp', str(PORT), 'tcp://127.0.0.1:%d' % PORT], **kw)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    return 'ok' if r.returncode == 0 else (out.splitlines()[-1] if out else 'exit %d' % r.returncode)


def _on_tk(app, fn, wait=TK_WAIT_S):
    """fn() on the app's Tk thread, its answer back here (the server's thread); TimeoutError when the app is busy."""
    box, ev = {}, threading.Event()

    def run():
        try:
            box['r'] = fn()
        except Exception as e:                       # noqa: BLE001  (said to the phone, not lost)
            box['e'] = e
        ev.set()
    app.root.after(0, run)
    if not ev.wait(wait):
        raise TimeoutError('busy')
    if 'e' in box:
        raise box['e']
    return box.get('r')


def _handler(lk):
    class H(http.server.BaseHTTPRequestHandler):
        timeout = 10
        protocol_version = 'HTTP/1.1'

        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            try:
                n = min(int(self.headers.get('Content-Length') or 0), BODY_MAX)
                return json.loads(self.rfile.read(n).decode('utf-8') or '{}') if n else {}
            except (ValueError, OSError):
                return None

        def _tk(self, fn):
            """fn() on the app's thread, its answer sent (busy: 503; failed: 500)."""
            try:
                return self._send(200, _on_tk(lk.app, fn))
            except TimeoutError:
                return self._send(503, {'error': _('ACR Daily on the PC is busy: try again.')})
            except Exception as e:                   # noqa: BLE001
                return self._send(500, {'error': str(e)})

        def _pic(self, key):
            got = lk.pic(key) if re.fullmatch(r'[0-9a-f]{20}\.[a-z]{3,4}', key or '') else None
            if got is None:
                return self._send(404, {'error': 'not found'})
            data, kind = got
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'private, max-age=3600')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _signed(self):
            code, words = lk.allowed(self.headers.get('Authorization'))
            if code != 200:
                self._send(code, {'error': words})
                return False
            lk.screen(self.headers.get('X-ACR-Screen'))
            return True

        def do_GET(self):
            path, _sep, query = self.path.partition('?')
            if path == '/phone/v1/hello':
                return self._send(200, {'app': 'ACR Daily', 'version': __version__, 'link': 1})
            if path not in ('/phone/v1/state', '/phone/v1/page') and not path.startswith('/phone/v1/pic/'):
                return self._send(404, {'error': 'not found'})
            if not self._signed():
                return
            if path.startswith('/phone/v1/pic/'):
                return self._pic(path[len('/phone/v1/pic/'):])
            if path == '/phone/v1/page':
                rev = (re.search(r'(?:^|&)rev=([0-9a-f]{1,32})', query) or [None, None])[1]

                def page():
                    p = page_of(lk.app)
                    return {'rev': p['rev'], 'same': True, 'drive': p['drive']} if rev and p['rev'] == rev else p
                return self._tk(page)
            return self._tk(lambda: snapshot(lk.app))

        def _local(self):
            """This PC's second copy (Sunshine's "ACR Daily SS<slot>"): the DRIVE that came with the stream."""
            if not hmac.compare_digest((self.headers.get('X-ACR-Local') or '').encode(), lk.local_key.encode()):
                return self._send(403, {'error': 'not this PC'})
            b = self._body()
            if not isinstance(b, dict):
                return self._send(400, {'error': 'bad request'})
            try:
                why = _on_tk(lk.app, lambda: lk.local_drive(b.get('slot')))
            except TimeoutError:
                return self._send(503, {'error': _('ACR Daily on the PC is busy: try again.')})
            except Exception as e:                   # noqa: BLE001
                return self._send(500, {'error': str(e)})
            if why:
                return self._send(409, {'error': why})
            return self._send(200, {'ok': True, 'drive': dict(lk.drive)})

        def do_POST(self):
            path = self.path.split('?')[0]
            if path == '/phone/v1/local':
                return self._local()
            if path not in ('/phone/v1/drive', '/phone/v1/pair', '/phone/v1/click', '/phone/v1/text'):
                return self._send(404, {'error': 'not found'})
            if not self._signed():
                return
            b = self._body()
            if not isinstance(b, dict):
                return self._send(400, {'error': 'bad request'})
            if path == '/phone/v1/pair':
                code, obj = pair(lk.app.s, b.get('pin'), b.get('name'))
                return self._send(code, obj)
            if path in ('/phone/v1/click', '/phone/v1/text'):
                id_ = b.get('id')
                if not isinstance(id_, str) or not id_ or len(id_) > 400:
                    return self._send(400, {'error': 'bad request'})
                if path == '/phone/v1/click':
                    return self._tk(lambda: click_of(lk.app, id_))
                words = b.get('words')
                return self._tk(lambda: text_of(lk.app, id_, words if isinstance(words, str) else ''))
            try:
                why = _on_tk(lk.app, lambda: lk.start_drive(str(b.get('kind') or 'daily'), b.get('slot')))
            except TimeoutError:
                return self._send(503, {'error': _('ACR Daily on the PC is busy: try again.')})
            except Exception as e:                   # noqa: BLE001
                return self._send(500, {'error': str(e)})
            if why:
                return self._send(409, {'error': why})
            return self._send(200, {'ok': True, 'drive': dict(lk.drive)})
    return H


# ---------------------------------------------------------------------- start / stop (the app)
def start(app):
    """Serving for this app (once). -> True when it is (the port taken by another program: False)."""
    global _link
    if _link is not None:
        return True
    lk = Link(app)
    if not lk.start():
        return False
    _link = lk
    from . import saveslot
    saveslot.LAUNCH_GATE = _gate                     # (the game started from the phone's pages: after its stream is up)
    return True


def start_if_on(app):
    return start(app) if on(app.s) else False


def stop():
    global _link
    lk, _link = _link, None
    from . import saveslot
    if saveslot.LAUNCH_GATE is _gate:
        saveslot.LAUNCH_GATE = None
    if lk is not None:
        lk.stop()


def running():
    return _link is not None


def serve_ok():
    return _link is not None and _link.serve == 'ok'


def serve_words():
    """How the tailnet reaches it, for SETTINGS: '' (not known yet), or words."""
    lk = _link
    if lk is None:
        return ''
    if lk.serve == 'ok':
        return _('Reachable on your Tailscale network, port %d.') % PORT
    if lk.serve == 'no tailscale':
        return _('Tailscale is not installed on this PC: the phone reaches it only through Tailscale.')
    return (_('Tailscale did not pass the port on: %s') % lk.serve) if lk.serve else ''


# ---------------------------------------------------------------------- Sunshine: the phone's PIN typed in for it
class _Blob(ctypes.Structure):
    _fields_ = [('cbData', ctypes.c_uint32), ('pbData', ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, protect):
    """Windows' DPAPI: data (bytes) encrypted for this Windows user, or decrypted. -> bytes, or None."""
    if os.name != 'nt':
        return None
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = (ctypes.c_void_p,)
    buf = ctypes.create_string_buffer(data, len(data))
    src = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    fn = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.argtypes = (ctypes.POINTER(_Blob), ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_uint32, ctypes.POINTER(_Blob))
    fn.restype = ctypes.c_int
    if not fn(ctypes.byref(src), 'ACR Daily' if protect else None, None, None, None, 0x1, ctypes.byref(out)):
        return None                                       # (0x1: CRYPTPROTECT_UI_FORBIDDEN)
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def set_sunshine_login(s, user, password):
    """Kept in the settings encrypted for this Windows user (no one else, no other PC can read it)."""
    if not user:
        s.pop('sunshineLogin', None)
        return True
    blob = _dpapi(json.dumps({'u': user, 'p': password or ''}).encode('utf-8'), True)
    if blob is None:
        return False
    s['sunshineLogin'] = base64.b64encode(blob).decode('ascii')
    return True


def sunshine_login(s):
    """-> (user, password), or None."""
    v = (s or {}).get('sunshineLogin')
    if not v:
        return None
    try:
        raw = _dpapi(base64.b64decode(v), False)
        d = json.loads(raw.decode('utf-8')) if raw else None
    except (ValueError, TypeError):
        return None
    return (d.get('u') or '', d.get('p') or '') if isinstance(d, dict) and d.get('u') else None


def _ssl_local():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False                       # (Sunshine's own certificate, on this PC only: localhost)
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def check_sunshine_login(user, password, opener=None):
    """Sunshine's answer to a login: 'ok', 'wrong' (it turned it down) or 'off' (Sunshine not running)."""
    auth = base64.b64encode(('%s:%s' % (user, password)).encode('utf-8')).decode('ascii')
    req = urllib.request.Request(SUNSHINE + '/api/apps', headers={'Authorization': 'Basic ' + auth})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=8, context=_ssl_local()) as r:
            r.read()
        return 'ok'
    except urllib.error.HTTPError as e:
        return 'wrong' if e.code in (401, 403) else 'off'
    except (OSError, ValueError):
        return 'off'


def pair(s, pin, name, opener=None):
    """The phone's Moonlight PIN typed into Sunshine on this PC (its local page's API, with the login ACR Daily made).
    -> (HTTP status, answer). 'retry': Sunshine had no pairing request open yet (the phone's own request on its way:
    the phone sends the PIN again a moment later)."""
    pin = str(pin or '').strip()
    if not re.fullmatch(r'\d{4,8}', pin):
        return 400, {'error': _('That PIN is not 4 digits.')}
    login = sunshine_login(s)
    if not login:
        return 409, {'error': _("ACR Daily hasn't set up Sunshine on the PC yet: SET UP in SETTINGS › PHONE there.")}
    name = re.sub(r'[^\w .\-()]', '', str(name or 'Phone'))[:40] or 'Phone'
    auth = base64.b64encode(('%s:%s' % login).encode('utf-8')).decode('ascii')
    req = urllib.request.Request(SUNSHINE + '/api/pin', data=json.dumps({'pin': pin, 'name': name}).encode('utf-8'),
                                 method='POST', headers={'Content-Type': 'application/json', 'Authorization': 'Basic ' + auth})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=10, context=_ssl_local()) as r:
            got = json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return 409, {'error': _("Sunshine no longer takes ACR Daily's login: SET UP again in SETTINGS › PHONE on the "
                                    "PC.")}
        return 502, {'error': _('Sunshine answered %d.') % e.code}
    except (OSError, ValueError):
        return 502, {'error': _('Sunshine is not running on the PC.')}
    ok = got.get('status') if isinstance(got, dict) else None
    if ok in (True, 'true', 1):
        return 200, {'ok': True}
    return 409, {'error': _('Sunshine did not take the PIN: pair again on the phone.'), 'retry': True}


# ---------------------------------------------------------------------- the stream's screen while the game starts
class Cover:
    """The stage over the stream's desktop while the DRIVE that came with it starts the game (the user, 20 Dec 2026: "it
    opens a desktop with open acr daily app ... DIRECTLY!"): a plain full-screen window on the screen Sunshine streams
    (the phone-sized one, the only screen during the stream), not on top of everything: the game's own window comes
    over it, and it goes a moment after the game is up, when the DRIVE is done, or with why it could not be."""

    def __init__(self, lk, slot):
        import tkinter as tk
        from .app import stage_name
        try:
            from .app import FONT, FONT_C
        except ImportError:
            FONT = FONT_C = 'Segoe UI'
        a = lk.app
        self.lk, self.did = lk, lk.drive['id']
        self.t0 = time.monotonic()
        self.game_at = None
        self.failed_at = None
        ch = ((getattr(a, 'dailies', None) or {}).get(slot) or {}).get('ch') or {}
        bg = '#0A0A0C'
        self.top = t = tk.Toplevel(a.root)
        t.overrideredirect(True)
        t.configure(bg=bg)
        t.geometry('%dx%d+0+0' % (t.winfo_screenwidth(), t.winfo_screenheight()))
        box = tk.Frame(t, bg=bg)
        box.place(relx=0.5, rely=0.5, anchor='center')
        tk.Label(box, text='ACR DAILY', bg=bg, fg='#E30613', font=(FONT_C, 16)).pack()
        stage = stage_name(ch) if ch else ''
        tk.Label(box, text=('SS%d · %s' % (slot, stage)) if stage else 'SS%d' % slot, bg=bg, fg='#FFFFFF',
                 font=(FONT_C, 40)).pack(pady=(10, 6))
        bits = [x for x in (ch.get('rally'), ch.get('car')) if x]
        if bits:
            tk.Label(box, text=' · '.join(bits), bg=bg, fg='#B8B8C0', font=(FONT, 15)).pack()
        self.words = tk.Label(box, text='', bg=bg, fg='#FFFFFF', font=(FONT, 18), wraplength=900, justify='center')
        self.words.pack(pady=(26, 0))
        t.lift()
        self.tick()

    def tick(self):
        from . import saveslot
        if self.top is None:
            return
        lk, d = self.lk, self.lk.drive
        now = time.monotonic()
        try:
            self.words.configure(text=d.get('words') or _('Starting the game…'))
        except Exception:                            # noqa: BLE001  (gone with the app)
            self.top = None
            return
        if saveslot.game_running():
            self.game_at = self.game_at or now
        if d['state'] == 'failed':
            self.failed_at = self.failed_at or now
        if (d['id'] != self.did or now - self.t0 > COVER_MAX_S
                or (self.game_at and now - self.game_at > COVER_GAME_S)
                or (self.failed_at and now - self.failed_at > COVER_FAILED_S)
                or d['state'] in ('ready', 'launched', 'idle')):
            self.close()
            return
        lk.app.root.after(1000, self.tick)

    def close(self):
        t, self.top = self.top, None
        if self.lk.cover is self:
            self.lk.cover = None
        if t is not None:
            try:
                t.destroy()
            except Exception:                        # noqa: BLE001
                pass


# ---------------------------------------------------------------------- the second copy started by Sunshine
def _key_path():
    from . import settings
    return os.path.join(settings.DIR, KEY_FILE)


def drive_arg(argv):
    """`--drive N` (Sunshine's "ACR Daily SS<N>": the phone's DRIVE with its stream) -> N, or None."""
    for i, x in enumerate(argv or []):
        if x == '--drive' and i + 1 < len(argv):
            v = argv[i + 1]
        elif str(x).startswith('--drive='):
            v = x.split('=', 1)[1]
        else:
            continue
        return int(v) if re.fullmatch(r'\s*[1-9]\s*', str(v)) else None
    return None


def tell_drive(slot, opener=None, path=None):
    """(the second copy, started by Sunshine's "ACR Daily SS<slot>") The DRIVE handed to the copy that runs, on this PC
    (with the key that copy wrote: only this Windows user can read it). -> True when it took it, or said why not (on
    the stream: Cover); False when nothing answered (no copy with its link on)."""
    try:
        with open(path or _key_path(), encoding='ascii') as f:
            key = f.read().strip()
    except OSError:
        return False
    if not key:
        return False
    req = urllib.request.Request('http://127.0.0.1:%d/phone/v1/local' % PORT,
                                 data=json.dumps({'slot': int(slot)}).encode('utf-8'), method='POST',
                                 headers={'Content-Type': 'application/json', 'X-ACR-Local': key})
    op = opener or urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    try:
        with op(req, timeout=10) as r:
            r.read()
        return True
    except urllib.error.HTTPError as e:
        return e.code not in (403, 404)
    except (OSError, ValueError):
        return False


def drive_later(app, slot):
    """(this copy started by Sunshine's "ACR Daily SS<slot>": none ran before) The DRIVE, once its dailies are in."""
    lk = _link
    if lk is None or lk.app is not app:
        return False
    app.root.after(1500, lambda: lk.local_drive(slot))
    return True


def show_running():
    """(a second copy, started with --phone: Sunshine's app opens the app it streams) The copy that runs, to the
    front, and no question on the screen (a stream would show it): the second copy then quits quietly."""
    if os.name != 'nt':
        return False
    try:
        user32 = ctypes.WinDLL('user32', use_last_error=True)
        found = []
        proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def each(h, _l):
            n = user32.GetWindowTextLengthW(ctypes.c_void_p(h))
            if n > 0:
                b = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(ctypes.c_void_p(h), b, n + 1)
                if b.value.startswith('ACR Daily') and user32.IsWindowVisible(ctypes.c_void_p(h)):
                    found.append(h)
            return True
        user32.EnumWindows(proto(each), None)
        for h in found[:1]:
            user32.ShowWindow(ctypes.c_void_p(h), 9)          # SW_RESTORE
            user32.SetForegroundWindow(ctypes.c_void_p(h))
        return bool(found)
    except (AttributeError, OSError):
        return False
