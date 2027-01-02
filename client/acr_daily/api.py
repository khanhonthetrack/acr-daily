"""Talks to the ACR Daily server."""
import hashlib
import html
import http.client
import http.server
import json
import os
import random
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

from . import USER_AGENT, __version__, opener, settings
from . import i18n, waiting, who
from .i18n import _


class ApiError(Exception):
    def __init__(self, msg, code=None, unreachable=False, why='', retry_after=None):
        super().__init__(msg)
        self.retry_after = retry_after   # the seconds it asked us to wait (Retry-After), or None
        self.code = code        # HTTP status, when the server answered
        self.unreachable = unreachable   # no answer at all (no connection, the server down): say so in words
        self.why = why          # ... and the system's own reason ([Errno 111] ...), for the app's notes only


# (remix imports only settings and the standard library: no loop)
from . import remix as _remix  # noqa: E402
_remix.load_learned()       # (the versions the server listed before: known from the first request on)
REMIXERS = _remix.known()   # (as the app started; each request sends remix.known() now: versions the server lists join)
TOO_OLD = 426   # the server takes runs only from recent versions of the app (MIN_APP_VERSION): update first
SIGNIN_WAIT_S = 300


def _signin_page(title, text):
    """What the browser shows once it is back at the app (dark, like the website's pages)."""
    return ('<!doctype html><meta charset="utf-8"><title>ACR Daily</title><body style="background:#0A0A0C;color:#FFFFFF;'
            'font:18px system-ui;display:grid;place-items:center;height:100vh;margin:0"><div style="text-align:center;'
            'padding:16px;border-top:4px solid #E30613"><h1 style="margin:16px 0 8px">%s</h1><p style="color:#D8D8DE">%s'
            '</p></div>' % (html.escape(title), html.escape(text))).encode('utf-8')


def steam_running():
    """The Steam client is running on this PC (False away from Windows)."""
    try:
        from .modinstall import _game_pids, _kernel32
        return bool(_game_pids(_kernel32(), 'steam.exe'))
    except Exception:
        return False


def open_signin(url):
    """Steam's sign-in page: in the Steam client's own browser when Steam is running (steam://openurl), where the
    player is signed in to Steam already: one click on Steam's own page, no password typed anywhere (a player, Nov
    2026: "wary about signing into steam through some unsigned .exe"); else in the PC's browser. Either way the page
    is Steam's (steamcommunity.com, OpenID), and ACR DAILY gets the Steam ID and name it gives, never a password.
    (settings signInBrowser: always the PC's browser.) -> 'steam' or 'browser'."""
    from . import proton                                     # (Linux: Proton's steam.exe isn't the Steam client)
    if os.name == 'nt' and not proton.is_wine() and steam_running() and not settings.load().get('signInBrowser'):
        try:
            opener.start('steam://openurl/' + url)          # noqa: S606  (Steam's own URL handler)
            return 'steam'
        except OSError:
            pass
    webbrowser.open(url)
    return 'browser'


def _signin_handler(api, state, verifier, got):
    """The request handler for the browser coming back after Steam: /signed-in?state&code -> the token (into got)."""

    class Back(http.server.BaseHTTPRequestHandler):
        timeout = 5                               # (a browser's spare connection never blocks the wait)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            if u.path != '/signed-in' or q.get('state', [''])[0] != state or 'done' in got:
                self.send_response(404)
                self.end_headers()
                return
            try:
                r = api._req('POST', '/auth/exchange', {'state': state, 'code': q.get('code', [''])[0], 'verifier': verifier})
                got.update(r=r)
                body = _signin_page(_('Signed in as %s') % r.get('name', ''), _('You can close this tab and go back to ACR Daily.'))
            except ApiError as e:
                got.update(error=_('Sign-in failed: %s') % e)
                body = _signin_page(_('Sign-in failed'), _('%s. Sign in again from ACR Daily.') % e)
            got['done'] = True
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_a):              # (nothing on a console the exe doesn't have)
            pass
    return Back


def run_path(body):
    """Where a run goes: a time trial stage's ('tt:<week>/<slot>', server src/timetrial.js) to /api/tt/runs, a COPILOT
    crew's ('cp:<date>/<lobby>', src/copilot.js) to /api/copilot/runs, a daily's to /api/runs."""
    cid = str((body or {}).get('challengeId') or '')
    return '/api/tt/runs' if cid.startswith('tt:') else '/api/copilot/runs' if cid.startswith('cp:') else '/api/runs'


def refused(e):
    """The server answered that it will never take this run ("invalid ...": not the daily's stage, the wager daily
    without a stake...): sending it again would change nothing."""
    return e.code is not None and e.code < 500 and 'invalid' in str(e).lower()


# A server busy for a moment (its database overloaded, 1 Jan 2027: a 500; since then a 503 with Retry-After) is asked again
# here, for what a driver waits for and what may be asked twice. The refusals come in bursts of under half a second: a try
# sooner than that mostly fails too.
AGAIN_S = (0.7, 1.6)           # the second and the third try, after this long (x AGAIN_JITTER: not every app at once)
AGAIN_JITTER = (0.7, 1.3)
AGAIN_MAX_S = 5.0              # a Retry-After longer than this isn't waited for here: the caller's own next try
# the POSTs the server does once however often they come (an event's begin, start, stage and dnf wait in a queue of their
# own: leagueui.flush_leagues; a run must not be here: /api/runs kept a second row, 134 times on 1 Jan 2027)
ONCE = re.compile(r'/api/liverallies/[^/]+/\d+/(?:signup|withdraw|queue)$')
# the GETs asked every few seconds: their next look is the second try, one more is only load on a busy server
POLLED = re.compile(r'/api/(?:(?:tt/|events/)?live|liverallies/.+|copilot/lobbies/.+|casual(?:/lobbies/.+)?|party/mine|'
                    r'replays/run/.+)$')


def is_busy(e):
    """An ApiError that says the server couldn't just now (5xx): the same may work in a moment."""
    return isinstance(getattr(e, 'code', None), int) and e.code >= 500


def _kind(path):
    """An address without its numbers and its question: '/api/events/12/live?x=1' -> '/api/events/#/live'."""
    return re.sub(r'/\d+(?=/|$)', '/#', path.split('?')[0])


def paced(app, path, every):
    """How long a poll of `path` waits: `every`, twice that while the server's last answer there was a 5xx (until
    0.3.2 the apps asked a server that refused them as often as ever)."""
    slow = getattr(getattr(app, 'api', None), '_busy', None)
    return every * 2 if isinstance(slow, set) and _kind(path) in slow else every


_asked = threading.local()     # .at: when this thread's last request went out (time.time())


def asked_at(t0):
    """When the request just answered went out: t0, or later when it was asked again (_req). For the server's clock
    (liverally.Clock): with the tries before and their waits taken for its round trip, it was 6 s off."""
    return max(t0, getattr(_asked, 'at', t0))


OFFICIAL_WORKER, WEBSITE = '://acr-daily.acr-daily-server.workers.dev', '://acrdaily.com'


def site_of(base):
    """The website's address for a server's: the official server's workers.dev name (the app's requests go there) is
    acrdaily.com to people, the same Worker; another server (your own: SETUP.md) as it is."""
    return (base or '').rstrip('/').replace(OFFICIAL_WORKER, WEBSITE)


class Api:
    _pending_n = None      # how many runs wait to be sent, as last read or written (pending_count)
    seat = None            # hotseat: this turn's driver, {'id', 'steamId', 'name'} (who.py); None: the one signed in
    # The official server's workers.dev name doesn't answer on some networks (an ISP or a firewall blocking
    # *.workers.dev: Discord "Can't connect Steam account", 23 Dec 2026: the browser reached acrdaily.com and Steam,
    # the app's /auth/exchange timed out). acrdaily.com is the same Worker: on no answer the app tries it, and keeps
    # it for the rest of the run once it answers (shared by every Api). _site_failed: when both last failed (no
    # second try for SITE_RETRY_S, so a server that is down doesn't double every wait).
    _use_site = False
    _site_failed = 0.0
    SITE_RETRY_S = 300

    def __init__(self, s):
        self.s = s
        self.lock = threading.Lock()               # pending.json: held only to read or write it (the window takes it too)
        self._flushing = threading.Lock()          # one flush at a time, through its requests
        self._sending = []     # the runs being sent right now, as pending.json holds them (submit)

    @property
    def base(self):
        b = settings.server_url(self.s)
        return site_of(b) if Api._use_site else b

    def _try_site(self):
        """No answer from the server: switch to acrdaily.com if that is worth a try (the official workers.dev name,
        not switched yet, not both down lately) -> True when switched (try the request again)."""
        if Api._use_site or OFFICIAL_WORKER not in settings.server_url(self.s):
            return False
        if time.time() - Api._site_failed < self.SITE_RETRY_S:
            return False
        Api._use_site = True
        return True

    def _site_down(self):
        """The retry on acrdaily.com got no answer either: back to the workers.dev name, no new try for a while."""
        Api._use_site = False
        Api._site_failed = time.time()

    def _open(self, req_for, timeout):
        """urlopen(req_for(base)) -> the response, trying acrdaily.com once when the workers.dev name doesn't answer
        (_try_site), also when another request switched while this one was waiting on the workers.dev name (the sign-in
        beside the start's other requests). HTTP errors are answers: never retried."""
        base, mine = self.base, False
        try:
            return urllib.request.urlopen(req_for(base), timeout=timeout)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, OSError):
            if self.base == base:                     # (else: switched meanwhile, by another request)
                mine = self._try_site()
                if self.base == base:
                    raise
        try:
            return urllib.request.urlopen(req_for(site_of(base)), timeout=timeout)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, OSError):
            if mine:                                  # (only the one that switched takes it back)
                self._site_down()
            raise

    @property
    def site(self):
        """Where the browser goes (the guide, the website's pages, Steam's sign-in): acrdaily.com (site_of)."""
        return site_of(self.base)

    @property
    def configured(self):
        return bool(self.base)

    def _seat_id(self):
        return str(self.seat['id']) if isinstance(self.seat, dict) and self.seat.get('id') else None

    _busy = None           # the kinds of address (_kind) whose last answer was a 5xx: their polls wait longer (paced)

    def _req(self, method, path, body=None, auth=False, admin=False, timeout=15, raw=None, seat=None, again=None):
        """One request (_ask), asked up to three times when the server is busy (5xx) and it may be: again None: by its
        address (a GET that isn't polled, a POST in ONCE), True / False: the caller knows. Never on the Tk thread (the
        window would stand still), nor while that address's last answer was a 5xx already, unless the caller said so."""
        kind = _kind(path)
        if self._busy is None:
            self._busy = set()
        if again is None:
            again = bool(ONCE.match(path.split('?')[0])) if method == 'POST' else \
                method == 'GET' and kind not in self._busy and not POLLED.match(path.split('?')[0])
        waits = AGAIN_S if again and threading.current_thread() is not threading.main_thread() else ()
        token = self.s.get('token')
        for n in range(len(waits) + 1):
            try:
                r = self._ask(method, path, body, auth=auth, admin=admin, timeout=timeout, raw=raw, seat=seat)
            except ApiError as e:
                if not is_busy(e):
                    if e.code is not None:
                        self._busy.discard(kind)
                    raise
                if n >= len(waits) or (e.retry_after or 0) > AGAIN_MAX_S:
                    self._busy.add(kind)
                    raise
                wait = waits[n] * random.uniform(*AGAIN_JITTER)
                if e.retry_after:                        # (asked to wait: at least that, and a little more, each its own)
                    wait = max(wait, e.retry_after + random.uniform(0, 0.5))
                self._nap(wait)
                if auth and self.s.get('token') != token:    # (another driver of this PC meanwhile: not in their name)
                    raise
            else:
                self._busy.discard(kind)
                return r

    _nap = staticmethod(time.sleep)

    def _ask(self, method, path, body=None, auth=False, admin=False, timeout=15, raw=None, seat=None):
        """raw: (bytes, content type) sent as they are instead of a JSON body (a picture). seat: a party seat's id: the
        server takes it as that driver's (the host's app drives for them: docs/party-mode.md)."""
        if not self.base:
            raise ApiError(_('no server set'))
        headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json', 'X-ACR-Legs': '1',   # (long rallies in legs: leagues.py)
                   'X-ACR-Locked': '1',   # (private rallies listed with a lock, their code asked for: leagueui.py)
                   'X-ACR-Remixers': _remix.known(),   # (the ACR Remixer versions this app can fetch: remix.VERSIONS)
                   'Accept-Language': i18n.accept_language()}   # (the server's messages in the app's language)
        data = None
        if raw is not None:
            data, headers['Content-Type'] = raw
        elif body is not None:
            data = json.dumps(body).encode()
            headers['Content-Type'] = 'application/json'
        if auth and self.s.get('token'):
            headers['Authorization'] = 'Bearer ' + self.s['token']
        if seat:
            headers['X-ACR-Seat'] = str(seat)
        if admin:
            headers['Authorization'] = 'Bearer ' + (self.s.get('adminKey') or '')
        _asked.at = time.time()
        try:
            with self._open(lambda b: urllib.request.Request(b + path, data=data, headers=headers, method=method),
                            timeout) as r:
                return json.loads(r.read().decode('utf-8') or 'null')
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode('utf-8')).get('error') or str(e)
            except Exception:
                msg = str(e)
            if e.code == 401 and auth:
                self.s['token'] = ''
                settings.save(self.s)
            wait = (e.headers.get('Retry-After') if e.headers else None) or ''
            raise ApiError(msg, e.code, retry_after=int(wait) if wait.strip().isdigit() else None) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            # (HTTPException: an answer cut off half way, IncompleteRead, is none of the others)
            why = str(getattr(e, 'reason', e))
            raise ApiError(_('server not reachable (%s)') % why, unreachable=True, why=why) from None

    # ---------------------------------------------------------------- public data

    def today(self):
        """Today's dailies: a list of challenges (slot 1 and 2)."""
        return self._req('GET', '/api/challenges/today')['challenges']

    def leaderboard(self, date=None, slot=1):
        return self._req('GET', '/api/leaderboard?slot=%d' % slot + ('&date=' + date if date else ''))

    def presence(self, app_id):
        """This app is open (its own random id): -> {'live': apps open now, 'every': call again in this many s}
        (server src/presence.js; the footer's LIVE NOW)."""
        return self._req('POST', '/api/presence', {'id': app_id}, timeout=8)

    def live_now(self, date, slot):
        """Who is on a daily's stage right now (the website's live map)."""
        return self._req('GET', '/api/live?date=%s&slot=%d' % (date, slot), timeout=5)

    def live(self, body):
        """Where we are on the stage (the website draws it on the map). -> the server's answer (with the other drivers
        on the stage when body['others']), or None when it didn't get there."""
        try:
            return self._req('POST', '/api/live', body, auth=True, timeout=5, seat=self._seat_id())
        except ApiError:
            return None

    def live_ticket(self):
        """A ticket for the live ghost car relay: our driver, signed by the server (src/livetickets.js).
        -> {ticket, steamId, name, expires}; ApiError when not signed in."""
        return self._req('POST', '/api/live/ticket', {}, auth=True, timeout=8)

    def event_live(self, event_id, body):
        """Where we are on a league event's stage (a cup match, a 1V1, a league event): the website follows it live.
        body: {no, x, z, progress, totalMs, state}. -> the server's answer, or None when it didn't get there."""
        try:
            return self._req('POST', '/api/events/%d/live' % int(event_id), body, auth=True, timeout=5)
        except ApiError:
            return None

    def run_trace(self, run_id):
        return self._req('GET', '/api/runs/%s/trace' % run_id)

    # ---------------------------------------------------------------- replays (server src/replays.js, replays.py)

    def replay_begin(self, body):
        """A counted run's start: {kind, ref, track, car, clockMs, key} -> {rid, nonce}."""
        return self._req('POST', '/api/replays/begin', body, auth=True, timeout=8)

    def replay_commit(self, body):
        """The replay's rows so far, hashed: {rid, n, count, hash, clockMs, fin}."""
        return self._req('POST', '/api/replays/commit', body, auth=True, timeout=8)

    def replay_upload(self, data, public=False):
        """A replay file's bytes -> {code, verdict, report, action, why, public, stamp, url}; a refused one: ApiError
        (code 422, its notes in the message)."""
        return self._req('POST', '/api/replays/upload' + ('?public=1' if public else ''), auth=True, timeout=40,
                         raw=(data, 'application/octet-stream'))

    def replay_run(self, rid):
        """Where the server is with a followed run: {have (commits), fin, uploaded, open}."""
        return self._req('GET', '/api/replays/run/%s' % rid, auth=True, timeout=10)

    def replays_wanted(self, days=None):
        """What the server wants back; days: further back than its own 3 (CHECK MY DNFs: up to 30)."""
        q = '?days=%d' % int(days) if days else ''
        return self._req('GET', '/api/replays/wanted' + q, auth=True, timeout=10).get('wanted') or []

    def replay_none(self, request_id):
        """A steward's request answered: no replay of that stage on this PC."""
        return self._req('POST', '/api/replays/requests/%d/none' % int(request_id), {}, auth=True, timeout=10)

    # ---------------------------------------------------------------- SETUPS (server src/setups.js, setups.py)

    def setups(self, car=None, track=None, surface=None, q=None, sort='top', mine=False):
        """The public setups for a car (and a stage: its own and the any-stage ones of its surface); mine: my own."""
        import urllib.parse
        p = {k: v for k, v in (('car', car), ('track', track), ('surface', surface), ('q', q), ('sort', sort)) if v}
        if mine:
            p['mine'] = '1'
        return self._req('GET', '/api/setups?' + urllib.parse.urlencode(p), auth=True, timeout=10).get('setups') or []

    def setup(self, code):
        """One setup, its settings too (a private one by its code)."""
        return self._req('GET', '/api/setups/%s' % code, auth=True, timeout=10)['setup']

    def setup_share(self, body):
        """{car, track?, surface?, title, notes?, data, public} -> {code}."""
        return self._req('POST', '/api/setups', body, auth=True, timeout=15)

    def setup_vote(self, code, stars):
        """My stars (1 to 5) for a setup -> {votes, stars, rated}."""
        return self._req('POST', '/api/setups/%s/vote' % code, {'stars': int(stars)}, auth=True, timeout=10)

    def setup_delete(self, code):
        return self._req('POST', '/api/setups/%s/delete' % code, {}, auth=True, timeout=10)

    def replay_meta(self, code):
        return self._req('GET', '/api/replays/%s' % code, auth=True, timeout=10)

    def replay_share(self, code, public):
        return self._req('POST', '/api/replays/%s/share' % code, {'public': bool(public)}, auth=True, timeout=10)

    def replay_file(self, code):
        """A replay's file from the server (its code) -> bytes; ApiError when not there or not ours to see."""
        if not self.base:
            raise ApiError(_('no server set'))
        headers = {'User-Agent': USER_AGENT}
        if self.s.get('token'):
            headers['Authorization'] = 'Bearer ' + self.s['token']
        try:
            with self._open(lambda b: urllib.request.Request(b + '/api/replays/%s/file' % code, headers=headers), 30) as r:
                return r.read(8 * 1024 * 1024)
        except urllib.error.HTTPError as e:
            raise ApiError(_('no such replay (private, or no longer kept)') if e.code == 404 else str(e), e.code) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ApiError(_('server not reachable (%s)') % getattr(e, 'reason', e), unreachable=True) from None

    def version(self):
        return self._req('GET', '/api/version')

    def remixers(self):
        """The ACR Remixer builds the app may fetch without an update (server src/remixers.js): {installer, versions}."""
        return self._req('GET', '/api/remixers', timeout=10)

    def supporters(self):
        """The current supporters on Buy Me a Coffee (server/src/supporters.js): {url, supporters: [{name, kind,
        coffees?, level?}]}, for the launcher's thank-you bar (supporters.py)."""
        return self._req('GET', '/api/supporters', timeout=8)

    def changelog(self, version, since=None):
        """What's new in a version (server/src/changelog.js): {version, date, title, photo, changes, kinds}; 404 for
        none. since: the version whose what's new was seen last ('0': any), for earlier: the versions out since then,
        newest first, each as the version's (a server before 0.1.6's gives none)."""
        q = '?since=%s' % urllib.parse.quote(str(since)) if since else ''
        return self._req('GET', '/api/changelog/%s%s' % (version, q), timeout=8)

    # ---------------------------------------------------------------- Steam login

    def login(self, on_done):
        """Steam sign-in in the browser, back to this app on this PC (RFC 8252 loopback): the app listens on 127.0.0.1
        (a free port), the server sends the browser there after Steam with a one-time code, and the app swaps it for its
        token with a secret only it knows (the verifier). Whoever has the sign-in link gets nothing. on_done(ok, name or
        why not), from a thread."""
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(32)
        got = {}
        try:
            srv = http.server.HTTPServer(('127.0.0.1', 0), _signin_handler(self, state, verifier, got))
        except OSError as e:
            on_done(False, _('Sign-in could not start (%s)') % e)
            return
        srv.timeout = 1                           # (handle_request returns each second: the wait can end)
        open_signin('%s/auth/steam/start?%s' % (self.site, urllib.parse.urlencode({
            'state': state, 'port': srv.server_address[1], 'challenge': hashlib.sha256(verifier.encode()).hexdigest()})))

        def wait():
            end = time.time() + SIGNIN_WAIT_S
            try:
                while time.time() < end and 'done' not in got:
                    srv.handle_request()
            finally:
                srv.server_close()
            r = got.get('r')
            if r and r.get('token'):
                self.s.update(token=r['token'], steamId=r['steamId'], name=r['name'])
                settings.save(self.s)
                on_done(True, r['name'])
            else:
                on_done(False, got.get('error') or _('Steam sign-in timed out'))
        threading.Thread(target=wait, daemon=True).start()

    # ---------------------------------------------------------------- signing in with a phone (qrsignin.py)

    def qr_start(self, h):
        """A code for the QR (server src/qrlogin.js): h is the sha256 of the secret only this app knows ->
        {code, url, check, expiresIn, poll}."""
        return self._req('POST', '/auth/qr/start', {'h': h}, timeout=10)

    def qr_poll(self, d):
        """Has the phone said yes? d: the secret -> {token, steamId, name} (once), or {waiting: true}."""
        return self._req('POST', '/auth/qr/poll', {'d': d}, timeout=10)

    # ---------------------------------------------------------------- signing in by email (emailsignin.py)

    def auth_methods(self):
        """{steam: True, email}: does the server send sign-in emails?"""
        return self._req('GET', '/auth/methods', timeout=8)

    def email_start(self, email):
        """An email with a six-digit code to this address -> {ticket, expiresIn}."""
        return self._req('POST', '/auth/email/start', {'email': email}, timeout=15)

    def email_code(self, ticket, code):
        """The code typed -> {token, steamId, name, fresh: a new account, no name picked yet}."""
        return self._req('POST', '/auth/email/code', {'ticket': ticket, 'code': code, 'app': True}, timeout=15)

    def signed_in(self, r):
        """A sign-in's answer {token, steamId, name} kept (Steam's, or a phone's)."""
        self.s.update(token=r['token'], steamId=r.get('steamId') or '', name=r.get('name') or '')
        settings.save(self.s)

    def logout(self):
        try:
            self._req('POST', '/auth/logout', {}, auth=True)
        except ApiError:
            pass
        self.s.update(token='', steamId='', name='')
        settings.save(self.s)

    # ---------------------------------------------------------------- runs

    def submit(self, result):
        """Send a run; if that fails it stays queued and is sent later by flush(). Runs reach the server in the order they
        were driven (it counts each daily's first run to arrive): older ones still queued go first, and while they can't,
        this one waits behind them. It is on disk before it is sent and comes off once the server has answered: the app
        closed (or crashed) meanwhile lost it for good (what most likely became of the runs of reports #712 and #738)."""
        body = dict(who.stamp(self, dict(result)), appVersion=__version__)
        if not who.sendable(body, self.s):         # (another driver signed in meanwhile: it waits for its own)
            self._queue(body)
            raise ApiError(_('it waits until its driver signs in here again'))
        what = self._what(body)
        try:
            self._queue(body, sending=True)
        except OSError as e:                       # (a full disk: sent all the same)
            waiting.note('%s: could not be kept until it is sent: %s' % (what, e))
        keep = True
        try:
            if self.flush():
                raise ApiError(_('older runs are still waiting to be sent'))
            r = self._req('POST', run_path(body), body, auth=True, seat=body.get('seat'))
            keep = False
            waiting.note('%s: sent' % what)
            return r
        except ApiError as e:
            keep = e.code != TOO_OLD and not refused(e)   # a run the server won't take now never will be
            waiting.note('%s: %s (%s): %s' % (what, 'not sent yet' if keep else 'not taken by the server', e.code, e.why or e))
            raise
        finally:
            self._sent(body, keep)

    @staticmethod
    def _what(body):
        """A run in the app's notes: its challenge and its result."""
        return 'run %s (%s, %s)' % (body.get('challengeId'), body.get('status'), body.get('totalMs'))

    def report(self, fields):
        """A bug report (server/src/reports.js), as the website's /report files one: {title, body, area, appVersion,
        eventUrl, happened, system} -> its id. (gamelog.py: a run the game didn't save, with the game's log.)"""
        return int(self._req('POST', '/api/reports', fields, auth=True)['id'])

    def report_file(self, report_id, data, name, kind='log', size=None):
        """A file of that report, within an hour of it: gzipped bytes, as the website packs a log (size: before)."""
        q = urllib.parse.urlencode({'kind': kind, 'name': name, 'size': size or len(data)})
        return self._req('POST', '/api/reports/%d/files?%s' % (int(report_id), q), raw=(data, 'application/gzip'),
                         auth=True, timeout=60)

    def _queue(self, body, sending=False):
        """A run kept in pending.json; sending: submit is sending it now (flush leaves it alone, and it isn't counted as
        waiting) until _sent says how that went."""
        with self.lock:
            if sending:
                self._sending.append(json.dumps(body))
            q = self._pending()
            q.append(body)
            self._save_pending(q[-50:])

    def _sent(self, body, keep):
        """submit is done with this run: off the queue, or (keep) waiting there like any other."""
        key = json.dumps(body)
        with self.lock:
            self._sending.remove(key)
            q = self._pending()
            at = next((i for i, b in enumerate(q) if json.dumps(b) == key), None)
            if keep == (at is not None):
                self._pending_n = self._mine(q)
                return
            if keep:                               # (it couldn't be written before: once more)
                q.append(body)
            else:
                del q[at]
            try:
                self._save_pending(q[-50:])
            except OSError as e:
                waiting.note('%s: the runs waiting to be sent could not be written: %s' % (self._what(body), e))

    def _save_pending(self, q):
        os.makedirs(settings.DIR, exist_ok=True)
        with open(settings.PENDING, 'w', encoding='utf-8') as f:
            json.dump(q, f)
        self._pending_n = self._mine(q)

    def _mine(self, q):
        """How many of the runs waiting this sign-in can send (another driver's wait for theirs: who.py), the ones being
        sent right now left out."""
        return sum(1 for b in q if isinstance(b, dict) and who.sendable(b, self.s) and not self._in_flight(b))

    def _in_flight(self, body):
        return bool(self._sending) and json.dumps(body) in self._sending

    def _pending(self):
        try:
            with open(settings.PENDING, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def pending_ids(self):
        """The challenge ids of this driver's runs waiting to be sent (app.py _driven), read again only when the file or
        the driver changes."""
        me = who.driver(self)
        try:
            stamp = (os.stat(settings.PENDING).st_mtime_ns, me)
        except OSError:
            return frozenset()
        if getattr(self, '_ids_at', None) != stamp:
            with self.lock:
                self._ids = frozenset(b.get('challengeId') for b in self._pending() if isinstance(b, dict)
                                      and (not me or str(b.get('driver') or '') in ('', me)))
            self._ids_at = stamp
        return self._ids

    def pending_count(self):
        """How many runs wait to be sent (the main window's footer, on every tick): the file is read once, then the count
        is kept as _queue and flush change it (it was opened and read 20 times a second)."""
        n = self._pending_n
        if n is None:
            n = self._pending_n = self._mine(self._pending())
        return n

    def flush(self, on_sent=None):
        """Retry queued runs; on_sent() once some got there. Returns how many are still waiting (this sign-in's: another
        driver's stay in the file until they sign in here again, and hold nobody up)."""
        if not self.s.get('token'):
            self._pending_n = n = self._mine(self._pending())
            return n
        sent = 0
        with self._flushing:                      # (not self.lock: the window waited for it as long as the server took, #246)
            with self.lock:
                q = self._pending()
                if not q:                         # nothing waiting: nothing to send, no file to write
                    self._pending_n = 0
                    return 0
            for body in q:
                if not who.sendable(body, self.s) or self._in_flight(body):
                    continue
                try:
                    self._req('POST', run_path(body), body, auth=True, seat=body.get('seat'))
                    sent += 1
                    waiting.note('%s: sent (it was waiting)' % self._what(body))
                except ApiError as e:
                    if not ('too late' in str(e) or 'invalid' in str(e).lower() or e.code == TOO_OLD):
                        continue
                    # the server will never take it, drop it
                    waiting.note('%s: not taken by the server, dropped (%s): %s' % (self._what(body), e.code, e))
                with self.lock:                   # (read again: a run may have ended meanwhile)
                    now = self._pending()
                    if body in now:
                        now.remove(body)
                        self._save_pending(now)
            with self.lock:
                self._pending_n = left = self._mine(self._pending())
        if sent and on_sent:
            on_sent()
        return left

    # ---------------------------------------------------------------- the time trial (server src/timetrial.js)

    def time_trial(self, week=None, lite=False):
        """This week's time trial (or `week`'s, its Monday): {on, week, isoWeek, startsAt, endsAt, credits,
        stages: [a challenge as a daily's, with id 'tt:<week>/<slot>', fee (0: free), entrants, pot, me: {entered,
        bestMs, runs}]}; lite: without the routes. {on: False} when there is none."""
        q = '&'.join(x for x in ('week=' + week if week else '', 'lite=1' if lite else '') if x)
        return self._req('GET', '/api/tt' + ('?' + q if q else ''), auth=True)

    def tt_board(self, week, slot):
        """A time trial stage's board: {entries: [{rank, runId, steamId, name, totalMs, clockMs, gapMs, runs, prize,
        splits}], stats: {drivers, runs, entrants, pot, paidPlaces}, credits, settled}."""
        return self._req('GET', '/api/tt/board?week=%s&slot=%d' % (urllib.parse.quote(str(week)), int(slot)))

    def tt_trace(self, run_id):
        """A driver's best run on a time trial stage: its trace (the ghost of the leader)."""
        return self._req('GET', '/api/tt/runs/%s/trace' % int(run_id))

    def tt_live(self, body):
        """Where we are on a time trial stage (the /tt page's live map): body {challengeId, x, z, progress, totalMs,
        state, others}. -> the server's answer (with the other drivers on the stage when body['others']), or None."""
        try:
            return self._req('POST', '/api/tt/live', body, auth=True, timeout=5, seat=self._seat_id())
        except ApiError:
            return None

    def tt_live_now(self, week, slot):
        """Who is on a time trial stage right now: {drivers: [{steamId, name, progress, state, ...}]}."""
        return self._req('GET', '/api/tt/live?week=%s&slot=%d' % (urllib.parse.quote(str(week)), int(slot)), timeout=5)

    def tt_enter(self, slot, week=None):
        """Enter this week's TT<slot>: {entered, fee, balance, entrants, pot}; a 402 without the credits, a 409 if
        the week has turned since it was shown."""
        return self._req('POST', '/api/tt/enter', dict({'slot': int(slot)}, **({'week': week} if week else {})), auth=True)

    # ---------------------------------------------------------------- COPILOT (server src/copilot.js)

    def copilot(self):
        """Today's COPILOT: {on, date, ready, revealed, stage (once revealed), tries: {driver, codriver}, lobby (mine),
        lobbies (the open public ones)}."""
        return self._req('GET', '/api/copilot', auth=True, timeout=8)

    def copilot_board(self, date=None):
        """A day's crews: {entries: [{rank, status, totalMs, gapMs, driver: {name...}, codriver: {...}}], stage?}."""
        return self._req('GET', '/api/copilot/board' + ('?date=' + date if date else ''), auth=True, timeout=8)

    def copilot_create(self, role, private=False, langs=None):
        """A new lobby: role 'driver' / 'codriver' -> {lobby}."""
        body = {'role': role, 'private': bool(private)}
        if langs:
            body['langs'] = list(langs)
        return self._req('POST', '/api/copilot/lobbies', body, auth=True, seat=self._seat_id())

    def copilot_join(self, lobby_id=None, code=None):
        """Join a lobby: from the list (lobby_id; a private one with its code too), or by its code alone."""
        body = {}
        if lobby_id:
            body['id'] = int(lobby_id)
        if code:
            body['code'] = code
        return self._req('POST', '/api/copilot/join', body, auth=True)

    def copilot_ranking(self, month=None):
        """A month's ranking (this one's by default): {month, drivers: [{rank, name, points, days, wins, best}],
        codrivers: [...]}."""
        return self._req('GET', '/api/copilot/ranking' + ('?month=' + month if month else ''), timeout=8)

    def copilot_lobby(self, lobby_id):
        """My lobby: its state, the other's link details; once started its stage (ch) and, for the co-driver, notes."""
        return self._req('GET', '/api/copilot/lobbies/%d' % int(lobby_id), auth=True, timeout=6, seat=self._seat_id())

    def copilot_ready(self, lobby_id, ready=True):
        return self._req('POST', '/api/copilot/lobbies/%d/ready' % int(lobby_id), {'ready': bool(ready)}, auth=True, seat=self._seat_id())

    def copilot_leave(self, lobby_id):
        return self._req('POST', '/api/copilot/lobbies/%d/leave' % int(lobby_id), {}, auth=True, seat=self._seat_id())

    def copilot_alone(self, lobby_id):
        """DRIVE ALONE: my lobby's stage started with nobody joined (the notes from a phone: the lobby's QR, or none)."""
        return self._req('POST', '/api/copilot/lobbies/%d/alone' % int(lobby_id), {}, auth=True, seat=self._seat_id())

    def copilot_remove(self, lobby_id):
        """My co-driver on a phone (sat in from the QR's page) out of the seat again -> {lobby}."""
        return self._req('POST', '/api/copilot/lobbies/%d/remove' % int(lobby_id), {}, auth=True, seat=self._seat_id())

    # ---------------------------------------------------------------- PARTY, hotseat (server src/party.js, party.py)
    def party_new(self):
        """A new party of mine (an earlier one ends) -> {party}."""
        return self._req('POST', '/api/party', {}, auth=True)

    def party_mine(self):
        """{party: mine, with the turn to drive (its stage, its route), or None}."""
        return self._req('GET', '/api/party/mine', auth=True, timeout=8)

    def party_act(self, code, action, body):
        """One of the host's steps (guest, ok, remove, car, rally, official, time, skip, end) -> {party}."""
        return self._req('POST', '/api/party/%s/%s' % (code, action), body, auth=True, timeout=10)

    def copilot_live(self, body):
        """The crew driver's position on the stage, for the website's CODRIVER DAILY map (src/copilot.js postLive)."""
        return self._req('POST', '/api/copilot/live', body, auth=True, timeout=6, seat=self._seat_id())

    def copilot_signal(self, lobby_id, data):
        """My side's details for the direct link between the two apps (copilotlink.py)."""
        return self._req('POST', '/api/copilot/lobbies/%d/signal' % int(lobby_id), {'data': data}, auth=True, timeout=6)
    # ---------------------------------------------------------------- CAREER > LICENCES (server src/licences.js)
    def licences(self):
        """{licences: [{id, name, about, open, earned, passed, golds, total, tests: [the test's stage (ch) with its
        title, focus, objective, learn, medals, me]}], remixer}."""
        return self._req('GET', '/api/licences', auth=True, timeout=8)

    def licences_board(self, test):
        """{test, medals, entries: [{rank, steamId, name, totalMs, gapMs, medal, runs...}], drivers}."""
        return self._req('GET', '/api/licences/board?test=' + str(test), auth=True, timeout=8)

    def licences_route(self, test, route, length_m, section=None):
        """The test's stage as made here: its centre line, length and timed section [from, to] (m along it; the first
        app's stays). -> {lengthM, section}."""
        return self._req('POST', '/api/licences/route', {'test': test, 'route': route, 'lengthM': length_m, 'section': section},
                         auth=True, timeout=15)

    def licences_run(self, result):
        return self._req('POST', '/api/licences/runs', dict(result, appVersion=__version__), auth=True, timeout=15)

    # ---- the school's FREE ROAM boards (roam.py; server src/roam.js)
    def roam_boards(self):
        """{'boards': {board id: [{'rank', 'steamId', 'name', 'value', 'car', 'at'}]}, 'mine': {board id: value}}."""
        return self._req('GET', '/api/roam', auth=True, timeout=8)

    def roam_task(self, day, task):
        """A daily task of the school's free drive done: its credits (+20, once: server src/roam.js)."""
        return self._req('POST', '/api/roam/task', {'day': day, 'task': task, 'appVersion': __version__}, auth=True,
                         timeout=10)

    def roam_score(self, board, value, car='', weather=None, tod=None):
        """A time on a school board; weather ('rain'...) and tod (its time of day, minutes from midnight): SCHOOL
        DAILY's conditions, shown beside it (server src/roam.js, 0095)."""
        body = {'board': board, 'value': int(value), 'car': car or '', 'appVersion': __version__}
        if weather:
            body['weather'] = weather
        if tod is not None:
            body['tod'] = int(tod)
        return self._req('POST', '/api/roam/score', body, auth=True, timeout=10)

    # ---------------------------------------------------------------- CAREER (server src/career.js)
    def career(self):
        """A driver's career: {season, rules, started, me, round, calendar, standings, cars, dealer, deals, jobs, money,
        news, history, legends} (server career.js careerOverview)."""
        return self._req('GET', '/api/career', auth=True, timeout=10)

    def career_standings(self, champ, grp=1, page=1, who='all'):
        """A page of 30 of a championship group's standings: {champ, name, season, group, grp, groups, rounds, standings, page, pages, per,
        found, total, me: {pos, page}}. page: a number or 'me' (the one I'm on); who: 'all' or 'team' (my team's drivers)."""
        return self._req('GET', '/api/career/standings?champ=%s&group=%d&page=%s&who=%s' % (champ, int(grp or 1), page, who), auth=True, timeout=10)

    def career_lot(self, lot_id):
        """A lot's own page: {id, car, bids: [{amount, at, me, who}] (newest first; others' names masked), sold: [{price,
        at, km}] (its model's last sales)} (server careerwatch.js lotDetail)."""
        return self._req('GET', '/api/career/lot?id=%d' % int(lot_id), auth=True, timeout=10)

    def career_post(self, what, body=None):
        """POST /api/career/<what> (start, champ, settings, car/buy|used|rent|sell|return|select|repair, sign, decline,
        release, retire, pitch (the sponsor market), press (an interview's answers), watch ({car, on}: a car model
        watched)): the career as it is after it."""
        return self._req('POST', '/api/career/' + what, body or {}, auth=True, timeout=15)

    # ---------------------------------------------------------------- CASUAL (server src/casual.js)
    def casual(self):
        """Open lobbies and mine: {'on', 'lobbies', 'lobby'}."""
        return self._req('GET', '/api/casual', auth=True, timeout=8)

    def casual_options(self):
        """What a lobby's host may pick: {'stages', 'cars', 'weather', 'times'}."""
        return self._req('GET', '/api/casual/options', timeout=8)

    def casual_create(self, body):
        return self._req('POST', '/api/casual/lobbies', body, auth=True)

    def casual_join(self, lobby_id=None, code=None):
        body = {}
        if lobby_id:
            body['id'] = int(lobby_id)
        if code:
            body['code'] = str(code)
        return self._req('POST', '/api/casual/join', body, auth=True)

    def casual_lobby(self, lobby_id):
        return self._req('GET', '/api/casual/lobbies/%d' % int(lobby_id), auth=True, timeout=6)

    def casual_ready(self, lobby_id, ready=True):
        return self._req('POST', '/api/casual/lobbies/%d/ready' % int(lobby_id), {'ready': bool(ready)}, auth=True)

    def casual_start(self, lobby_id):
        return self._req('POST', '/api/casual/lobbies/%d/start' % int(lobby_id), {}, auth=True)

    def casual_leave(self, lobby_id):
        return self._req('POST', '/api/casual/lobbies/%d/leave' % int(lobby_id), {}, auth=True)

    def casual_remove(self, lobby_id, sid):
        """A co-driver on a phone out of my lobby -> {lobby}."""
        return self._req('POST', '/api/casual/lobbies/%d/remove' % int(lobby_id), {'steamId': str(sid)}, auth=True)

    def casual_signal(self, lobby_id, to, data):
        """My side's link details for one member (copilotlink.py)."""
        return self._req('POST', '/api/casual/lobbies/%d/signal' % int(lobby_id), {'to': to, 'data': data}, auth=True, timeout=6)

    # ---------------------------------------------------------------- leagues (server src/leagues.js)

    def my_events(self):
        """The events of my leagues, open or coming soon, with my entry: {'now', 'events': [...]}."""
        return self._req('GET', '/api/me/events', auth=True)

    def leagues(self):
        """Every championship and rally, and mine (server src/leaguesapi.js GET /api/leagues): {public: [{id, name, about,
        official, owner, banner, members, events, openEvents, nextOpens}], private: [...] (asked to join), mine: [... with
        role, and the requests waiting in the ones I run], applied: [{id, status, at, again}] (my requests),
        applications: [{leagueId, league, steamId, name, message, at}] (the requests I answer), rallies, ...}."""
        return self._req('GET', '/api/leagues', auth=True)

    def league_join(self, league_id):
        """Join a public championship (POST /api/leagues/<id>/join). -> {id, joined}; ApiError when it refuses (full, banned
        from it, a private one: asked to join instead)."""
        return self._req('POST', '/api/leagues/%s/join' % league_id, {}, auth=True)

    def league_apply(self, league_id, message=''):
        """Ask to join a private championship, with a word to its admins (they answer in the inbox). -> {applied}."""
        return self._req('POST', '/api/leagues/%s/apply' % league_id, {'message': message or ''}, auth=True)

    def league_withdraw(self, league_id):
        """Take my request to join back. -> {withdrawn}."""
        return self._req('POST', '/api/leagues/%s/withdraw' % league_id, {}, auth=True)

    def league_answer(self, league_id, steam_id, accept):
        """A championship I run: a driver's request to join accepted or declined (they are told). -> {accepted} / {declined}."""
        return self._req('POST', '/api/leagues/%s/%s' % (league_id, 'accept' if accept else 'decline'),
                         {'steamId': str(steam_id)}, auth=True)

    def league_add(self, league_id, steam_id):
        """A championship I run: a driver put in straight away (they are told). -> {added}."""
        return self._req('POST', '/api/leagues/%s/add' % league_id, {'steamId': str(steam_id)}, auth=True)

    def rally_code(self, event_id, code):
        """A private rally's code: I'm in it (then it is mine to DRIVE). -> {joined, eventId}; a 403 for a wrong code."""
        return self._req('POST', '/api/events/%d/join' % int(event_id), {'code': code}, auth=True)

    def join_code(self, code):
        """A rally's or a hidden championship's code (server 0057): I'm in it. -> {id, joined, kind, eventId (a
        rally's)}; a 404 for a code that is no one's, a 410 for an open championship's (joined from its page)."""
        return self._req('POST', '/api/leagues/join', {'code': code}, auth=True)

    def events_live(self):
        """Everyone on an event's stage now that we may see (WATCH's list): {now, drivers: [{kind, eventId, event,
        league, stageNo, stage, car, cars, rules, rally, steamId, name, country, look, progress, totalMs}]}."""
        return self._req('GET', '/api/events/live', auth=True, timeout=6)

    def event(self, event_id):
        """One event with its standings."""
        return self._req('GET', '/api/events/%d' % int(event_id), auth=True)

    def reveal(self, event_id):
        """A hidden event's set-up (its stages, weather and start times: server src/hidden.js), asked for on DRIVE:
        the event as /api/me/events lists it, in full. The server keeps that it was asked."""
        return self._req('POST', '/api/events/%d/reveal' % int(event_id), {}, auth=True)

    def superrally(self, event_id):
        """A retirement back in the rally at the next Service Park, once (the event's rules.superrally: CAREER's; server
        leaguesapi.js 'superrally'): -> {status 'running', done (the park's stage), superrally, damage {no, parts}}."""
        return self._req('POST', '/api/events/%d/superrally' % int(event_id), {}, auth=True)

    def skip_shakedown(self, event_id, car):
        """An event's shakedown skipped, started or not (server leaguesapi.js 'skip'; the entry is made in `car`): ->
        {status 'running', done 1}, SS1 next."""
        return self._req('POST', '/api/events/%d/skip' % int(event_id), {'car': car}, auth=True)

    def shakedown_again(self, event_id):
        """An event's shakedown to drive once more, before SS1 (server leaguesapi.js 'again'): -> {status 'running', done 0}."""
        return self._req('POST', '/api/events/%d/again' % int(event_id), {}, auth=True)

    def route(self, track):
        """A stage's route (to judge a league stage like a daily): [[x, z]...]."""
        return self._req('GET', '/api/route?track=' + urllib.parse.quote(track))['route']

    def league_start(self, event_id, car, at=None, server_at=None):
        """SS1 of an event started (the entry): {'started', 'car'}, or {'status': 'dnf', 'reason'} if it was before.
        at: when it started (ms): the same start sent again is no second start. server_at: the same on the server's
        clock (a ranked rally's session: its turn judges it, then {'slot': {startedAt}})."""
        body = dict({'car': car, 'at': at}, **({'serverAt': server_at} if server_at is not None else {}))
        return self._req('POST', '/api/events/%d/start' % int(event_id), body, auth=True)

    def league_begin(self, event_id, no, at=None, server_at=None, car=None):
        """Stage `no` (0 = SS1) of an event started: {'status': 'running'}, or 'dnf' if it had been started before
        (not this same start, `at`, sent again). server_at: as league_start's. car: SS1's after a career rally's shakedown
        (its career starts there: {'status': 'dnf', 'budget': True} when it can't, the entry still before SS1)."""
        body = dict({'no': no, 'at': at}, **({'serverAt': server_at} if server_at is not None else {}))
        if car:
            body['car'] = car
        return self._req('POST', '/api/events/%d/begin' % int(event_id), body, auth=True)

    def league_stage(self, event_id, body):
        return self._req('POST', '/api/events/%d/stage' % int(event_id), body, auth=True)

    def league_repairs(self, event_id, no, seconds):
        """The repairs at the service park before stage `no` (0 = SS1), `seconds` of the game's repair time, paid from the
        team's credits (a season with a team budget: server src/teambudget.js): {charged, budget}."""
        return self._req('POST', '/api/events/%d/repairs' % int(event_id), {'no': int(no), 'seconds': int(seconds)},
                         auth=True)

    # ---------------------------------------------------------------- live rallies (server src/liverallies.js)

    def live_rallies(self):
        """The series and their sessions: {now, on, series: [{key, name, carClass, cars, rally, nextRally}], sessions:
        [{series, starts, signupOpens, firstStart, closes, phase, rally, signups, signedUp, car, eventId, entry}],
        live (the rules), pollS}."""
        return self._req('GET', '/api/liverallies', auth=True, timeout=10)

    def live_session(self, series, starts, code=None, again=None):
        """One session: its sign-ups, then its rally (event: as /api/me/events gives one), queues (one a stage, SS1's the
        start list), standings, me ({signedUp, car, next: my next slot}), pollS. code: a private CUSTOM event's (without
        it, and not in it: {locked: true}, nothing of it). again: a driver waits for it (_req)."""
        q = '?code=%s' % urllib.parse.quote(code) if code else ''
        return self._req('GET', '/api/liverallies/%s/%d%s' % (series, int(starts), q), auth=True, timeout=10, again=again)

    def live_signup(self, series, starts, car):
        return self._req('POST', '/api/liverallies/%s/%d/signup' % (series, int(starts)), {'car': car}, auth=True, timeout=10)

    def live_chat(self, series, starts, after=0):
        """A session's chat (its drivers only): {messages: [{id, steamId, name, body, at}], pollS}; after: the newest id
        already had (0: the latest lines)."""
        return self._req('GET', '/api/liverallies/%s/%d/chat?after=%d' % (series, int(starts), int(after or 0)),
                         auth=True, timeout=8)

    def live_chat_send(self, series, starts, body):
        """A line in a session's chat -> {message}; ApiError with the server's words (too long, too fast...)."""
        return self._req('POST', '/api/liverallies/%s/%d/chat' % (series, int(starts)), {'body': body}, auth=True,
                         timeout=8)

    def live_custom(self, series, starts, action, body):
        """A CUSTOM event's session (series 'cu<id>'): 'signup' {car, role: driver / codriver, code: a private one's},
        'ask' / 'answer' {steamId, accept} (a crew: a driver and a co-driver), 'unpair' -> the session as live_session."""
        return self._req('POST', '/api/liverallies/%s/%d/%s' % (series, int(starts), action), body or {}, auth=True,
                         timeout=10)

    def custom_events(self):
        """MULTIPLAYER > CUSTOM: {now, upcoming: [{id, key, name, owner, starts, phase, rally, stages, car, carClass, cars,
        crew, public, maxDrivers, signups, myRole, ...}], recent: [... winner, me]} (server src/customevents.js)."""
        return self._req('GET', '/api/custom', auth=True, timeout=10)

    def custom_event(self, event_id, code=None):
        """One custom event (a private one: with its code): as custom_events' rows, its stages once shown."""
        q = '?code=%s' % urllib.parse.quote(code) if code else ''
        return self._req('GET', '/api/custom/%d%s' % (int(event_id), q), auth=True, timeout=10)

    def custom_by_code(self, code):
        """A private custom event's {id, starts, code} from its code (ApiError 404: none)."""
        return self._req('GET', '/api/custom/code?code=%s' % urllib.parse.quote(code or ''), auth=True, timeout=10)

    def live_rejoin(self, series, starts):
        """Back for the event's rejoin stage after retiring (the World Rally Series' SS6, the power stage): the session's view."""
        return self._req('POST', '/api/liverallies/%s/%d/rejoin' % (series, int(starts)), {}, auth=True, timeout=10)

    def live_withdraw(self, series, starts):
        return self._req('POST', '/api/liverallies/%s/%d/withdraw' % (series, int(starts)), {}, auth=True, timeout=10)

    def live_queue(self, series, starts, no, finished_at=None):
        """Stage `no` - 1 finished: my slot on stage `no` ({now, slot: {no, at, moved, ...}})."""
        body = dict({'no': int(no)}, **({'finishedAt': finished_at} if finished_at is not None else {}))
        return self._req('POST', '/api/liverallies/%s/%d/queue' % (series, int(starts)), body, auth=True, timeout=10)

    def live_out(self, series, starts, no, reason):
        """A stage of my session driven outside it (before my start, in another mode, settings changed): my entry a
        DNF ({status, reason})."""
        return self._req('POST', '/api/liverallies/%s/%d/dnf' % (series, int(starts)), {'no': int(no), 'reason': reason},
                         auth=True, timeout=10)

    # ---------------------------------------------------------------- credits (a prototype: server src/credits.js)

    def credits(self):
        """{enabled, signedIn, balance, streak, claimable, nextBonus, wager: {slot, stake, entrants, pot, entered}}."""
        return self._req('GET', '/api/credits', auth=True)

    def claim_credits(self):
        """Today's bonus: {claimed, amount, balance, streak}."""
        return self._req('POST', '/api/credits/claim', {}, auth=True)

    def wager(self, slot, date=None):
        """Stake on today's wager daily, before the first run on it: {entered, balance, entrants, pot}. With the
        daily's date: a 409 if it is not today's any more (the day turned while DRIVE was clicked)."""
        return self._req('POST', '/api/credits/wager', {'slot': slot, 'date': date} if date else {'slot': slot}, auth=True)

    def league_missed(self, event_id, no, reason):
        """Stage `no` was driven without the app watching: retired under the event's retirement rule ({'done',
        'status', 'retired'}), or {'status': 'dnf', 'reason'} without it (server leaguesapi.js missed)."""
        return self._req('POST', '/api/events/%d/missed' % int(event_id), {'no': no, 'reason': reason}, auth=True)

    def league_ignored(self, event_id, body):
        """A stage judged "doesn't count" here (leagueui._league_report_ignored): {no, code, reason, detail} -> the
        server's answer, or None when it didn't get there (a server from before 0061 says 404: nothing lost)."""
        try:
            return self._req('POST', '/api/events/%d/ignored' % int(event_id), body, auth=True, timeout=10)
        except ApiError:
            return None

    def league_dnf(self, event_id, no, reason, damage=None, car_state=None, wreck=None, started_at=None):
        body = {'no': no, 'reason': reason}
        if isinstance(started_at, (int, float)):     # (how long ago the run started, by this PC's clock alone: a run from before
            body['ago'] = max(0, round(time.time() - started_at))    # the stewards took its DNF back ends nothing, #229)
        if isinstance(wreck, dict):                  # (a CAREER car's worst on the stage: server careerhooks.js careerDnf)
            body['wreck'] = wreck
        if isinstance(damage, dict):                 # (the car where it ended: kept for a DNF the stewards take back)
            body['damage'] = damage
        if isinstance(car_state, str):               # (all of it: leagues.pack_car)
            body['carState'] = car_state
        return self._req('POST', '/api/events/%d/dnf' % int(event_id), body, auth=True)

    # ---------------------------------------------------------------- comments on runs (server src/comments.js)

    def comment(self, on, text, q=None, a=None, open_=None):
        """My comment on a daily ('2026-11-15/1'), a time trial stage ('tt:2026-11-09/2') or a league event's stage
        ('event:12/0', 0 = SS1): {comment: {on, text, updated} | None}. '' takes it back. 409: not a run of mine, or
        too late. q, a: the questionnaire's question (questions.json's id) and the answer picked (its index); text None
        with them: the answer alone (a line written on that run before stays as it was). open_: a league stage's line
        shown to everyone too once the event has closed (True / False; None: as it was); with text None and no q, a:
        that alone."""
        body = {'on': on} if text is None else {'on': on, 'text': text}
        if q is not None and a is not None:
            body.update(q=q, a=int(a))
        if open_ is not None and on.startswith('event:'):
            body['open'] = bool(open_)
        return self._req('POST', '/api/comments', body, auth=True)

    def comment_voice(self, on, wav_bytes):
        """The post-race interview's voice message on a run (a mono 16-bit WAV, 20 s at most: radio.py records it):
        {voice: {on, ms}}. Sent again: the new one in its place."""
        import base64
        return self._req('POST', '/api/comments/voice', {'on': on, 'wav': base64.b64encode(wav_bytes).decode('ascii')},
                         auth=True, timeout=30)

    def voice_file(self, vid):
        """A driver's voice message (TV's team radio) -> the WAV's bytes; ApiError when gone or hidden."""
        if not self.base:
            raise ApiError(_('no server set'))
        headers = {'User-Agent': USER_AGENT}
        if self.s.get('token'):
            headers['Authorization'] = 'Bearer ' + self.s['token']
        try:
            with self._open(lambda b: urllib.request.Request(b + '/api/comments/voice/%d' % int(vid), headers=headers),
                            20) as r:
                return r.read(2 * 1024 * 1024)
        except urllib.error.HTTPError as e:
            raise ApiError(str(e), e.code) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ApiError(_('server not reachable (%s)') % getattr(e, 'reason', e), unreachable=True) from None

    def comments_live(self, on):
        """The latest answers to the questionnaire on a daily (TV's reporter and its poll): {answers: [{id, name,
        steamId, ms, status, q, a, updated}], poll: {q, counts, n} | None}."""
        q = urllib.parse.urlencode({'on': on})
        return self._req('GET', '/api/comments/live?' + q, auth=True) or {}

    def my_comments(self, ons):
        """What I wrote on these: {on: text}."""
        q = urllib.parse.urlencode({'on': ','.join(ons)})
        return (self._req('GET', '/api/comments/mine?' + q, auth=True) or {}).get('comments') or {}

    # ---------------------------------------------------------------- the inbox (server src/social.js)

    def inbox(self):
        """{unread, notices: [{id, kind, body, ref, created, read}], threads: [{with: {steamId, name, avatar, country},
        last: {body, created, mine}, unread, blocked}]}, the newest first."""
        return self._req('GET', '/api/inbox', auth=True)

    def inbox_unread(self):
        """How many notices and messages are unread (the INBOX button's count)."""
        return int((self._req('GET', '/api/inbox/unread', auth=True) or {}).get('unread') or 0)

    def inbox_with(self, steam_id):
        """The conversation with a driver, oldest first: {with, blocked, messages: [{id, mine, body, created}]}. Their
        messages to me are read from then on."""
        return self._req('GET', '/api/inbox/with/%s' % urllib.parse.quote(str(steam_id)), auth=True)

    def inbox_send(self, to, body):
        """A message to a driver (500 characters at most): {id}. A 429 past 30 an hour, a 403 if they block me."""
        return self._req('POST', '/api/inbox/send', {'to': str(to), 'body': body}, auth=True)

    def inbox_read(self, ids=None):
        """Notices read: these, or all of them."""
        return self._req('POST', '/api/inbox/read', {'ids': list(ids)} if ids else {}, auth=True)

    # ---------------------------------------------------------------- 1V1s, cups, a driver (server src/h2h.js, cups.js, drivers.js)

    def h2h(self):
        """My 1V1s: {incoming, outgoing, active, past: [{id, status, stake, mine, challenger, opponent, name, rally, car,
        carClass, opens, closes, stages, answerBy, eventId, winner, note}], credits, maxStake}."""
        return self._req('GET', '/api/h2h', auth=True)

    def h2h_answer(self, h2h_id, action):
        """A 1V1 challenge accepted or declined (the challenged driver), or cancelled (the challenger): {status,
        eventId?}. Accepting takes the stake: a 402 without the credits."""
        if action not in ('accept', 'decline', 'cancel'):
            raise ValueError(action)
        return self._req('POST', '/api/h2h/%d/%s' % (int(h2h_id), action), {}, auth=True)

    def h2h_rematch(self, h2h_id, stake=None):
        """A 1V1 that is over sent again to the other driver (the same stages, car, rules; its stake unless `stake`), open
        as long as it was, from now: {id, status}. A 402 without the credits for the stake."""
        return self._req('POST', '/api/h2h/%d/rematch' % int(h2h_id), {} if stake is None else {'stake': int(stake)}, auth=True)

    def h2h_challenge(self, opponent, stake, event):
        """A new 1V1: opponent (steam id), stake (0: a friendly), event {name?, rally, car | carClass, rules, stages:
        [{track, day, weather, time}], opens, closes (ms)}. -> {id, status}."""
        return self._req('POST', '/api/h2h', {'opponent': str(opponent), 'stake': int(stake), 'event': event}, auth=True)

    def players(self, q):
        """Drivers whose name has q (2 characters at least): [{steamId, name, avatar, country}]."""
        return (self._req('GET', '/api/players?q=%s' % urllib.parse.quote(q)) or {}).get('players') or []

    def catalog(self):
        """What an event can race: {rallies: [{name, surface, stages: [{track, stageId, name, lengthM}]}], cars: [{name,
        id, cls, group}], classes: [{cls, group}], weathers: [{id, label, game}], rules: {defaults, ...}, limits}."""
        return self._req('GET', '/api/catalog')

    def cups(self):
        """{open, running, finished: [cup], mine: [ids of the cups I'm in], credits}: a cup {id, name, official, owner,
        size, fee, prize, pot, starts, roundHours, status, round, entrants, rally, car, carClass, stages, draw}."""
        return self._req('GET', '/api/cups', auth=True)

    def cup_entry(self, cup_id, action):
        """Join or leave a cup before its start: {entered}. Joining takes the entry fee: a 402 without the credits."""
        if action not in ('join', 'leave'):
            raise ValueError(action)
        return self._req('POST', '/api/cups/%s/%s' % (urllib.parse.quote(str(cup_id)), action), {}, auth=True)

    def driver(self, steam_id):
        """A driver's page: {name, team, look, rating: {rating, rank, of, races, peak} or None (not rated yet),
        ratingOn, stats, ...}."""
        return self._req('GET', '/api/drivers/%s' % urllib.parse.quote(str(steam_id)), auth=True)

    # ---------------------------------------------------------------- my driver page, the shop (profileui.py)

    def driver_page(self, steam_id):
        """A driver's whole page, as the website's (the app's own driver page): the profile, the rating's history, the
        career numbers, the recent results, the achievements (each with what it is), and mine: what I can change."""
        return self._req('GET', '/api/drivers/%s?full=1' % urllib.parse.quote(str(steam_id)), auth=True)

    def countries(self):
        """The flags a driver can pick: [[code, name], ...]."""
        return self._req('GET', '/api/countries')

    def my_calendar(self):
        """My calendar (server src/calendar.js): every event I'm in, the next ones first, and the links that put it in a
        calendar app: {now, feed: {ics, webcal, download, google, outlook, office}, events: [{uid, kind, title, start, end
        (ms), url (a path on the website), where, car, mine, about}]}."""
        return self._req('GET', '/api/me/calendar', auth=True)

    def calendar_reset(self):
        """A new address for my calendar (the old one stops working): {ok, feed}."""
        return self._req('POST', '/api/me/calendar/reset', {}, auth=True)

    def set_name(self, name):
        """A name of my own (None / '': my Steam name again); one change a week."""
        return self._req('POST', '/api/me/name', {'name': name or None}, auth=True)

    def set_country(self, code):
        """My flag (a code of /api/countries; None: none)."""
        return self._req('POST', '/api/me/country', {'country': code or None}, auth=True)

    def set_avatar(self, data, content_type):
        """A picture of my own: a square PNG, JPEG or WebP, 64 to 512 px, 60 KB at most."""
        return self._req('POST', '/api/me/avatar', auth=True, raw=(data, content_type))

    def remove_avatar(self):
        """My Steam picture again."""
        return self._req('POST', '/api/me/avatar', {'remove': True}, auth=True)

    def shop(self):
        """The shop: {enabled, balance, worn: {color, badge, frame}, items: [{id, kind, name, price, owned, color / badge
        / ring...}], daily: {price, from, to, tracks, cars, weathers, times, mine}}."""
        return self._req('GET', '/api/shop', auth=True)

    def shop_buy(self, item):
        """Buy a look (once; worn at once)."""
        return self._req('POST', '/api/shop/buy', {'item': item}, auth=True)

    def shop_wear(self, kind, item):
        """Wear a look bought (item None: none of that kind)."""
        return self._req('POST', '/api/shop/wear', {'kind': kind, 'item': item}, auth=True)

    def shop_daily(self, body):
        """A daily of my own: {date, track, car, weather, time}."""
        return self._req('POST', '/api/shop/daily', body, auth=True)

    def community(self):
        """The COMMUNITY page's list (community.py): {categories: [{id, name, items: [...]}],
        ratings: {item id: {votes, stars, mine}}}. Signed in: with the mods I sent
        in that aren't up yet, for me to drive (drivermods.tests)."""
        return self._req('GET', '/api/community', auth=True)

    def liveries(self):
        """COMMUNITY > LIVERIES (liveries.py, server src/liveries.js): the published liveries, my stars when signed in:
        {liveries: [{id, car, carName, title, author, shot, go, direct, stars, votes, mine, clicks, ...}], cars, limits}."""
        return self._req('GET', '/api/liveries', auth=True)

    def livery_vote(self, livery_id, stars):
        """My stars (1 to 5) for a livery -> {votes, stars, mine}."""
        return self._req('POST', '/api/liveries/%d/vote' % int(livery_id), {'stars': int(stars)}, auth=True)

    def rate(self, item, stars):
        """My stars (1 to 5) for a stage or car that isn't a driver's own mod (server src/ratings.js) -> {votes, stars, mine}."""
        return self._req('POST', '/api/rate', {'item': item, 'stars': int(stars)}, auth=True)

    def mod_vote(self, mod_id, stars):
        """My stars (1 to 5) for a driver's mod (server src/mods.js) -> {votes, stars, mine}."""
        return self._req('POST', '/api/mods/%d/vote' % int(mod_id), {'stars': int(stars)}, auth=True)

    def mod_flag(self, mod_id, reason):
        """What is wrong with a driver's mod, for the admin: 'link', 'changed', 'broken' or 'stolen'."""
        return self._req('POST', '/api/mods/%d/flag' % int(mod_id), {'reason': reason}, auth=True)

    def mod_run(self, mod_id, run):
        """My clean run on a mod I sent in (server src/mods.js modRun): {sha256, stageId, carId, track, car, clockMs, points} ->
        {added, stage, again, total, done, left: [names], ready}."""
        return self._req('POST', '/api/mods/%d/run' % int(mod_id), run, auth=True, timeout=30)

    def pool_run(self, run):
        """My clean run on a stage or in a car the site doesn't know all of, a mod someone installed (server src/poolmods.js poolRun):
        {track, car, clockMs, points, stageId, pak, ids, carId, carPak, carMod} -> {added, stage: {name, listed, drivers, of}, car: {name, listed}}."""
        return self._req('POST', '/api/pool/run', run, auth=True, timeout=30)

    def routes(self):
        """Stages that already have a route: [{track, stageId, length}]."""
        return self._req('GET', '/api/routes')

    def contribute_route(self, rec, stage_id=None):
        """Send a clean run's route for a stage without one. -> {added, ...}"""
        body = {'track': rec['track'], 'car': rec['car'], 'clockMs': rec['clockMs'], 'points': rec['points']}
        if stage_id:
            body['stageId'] = stage_id
        return self._req('POST', '/api/routes/contribute', body, auth=True, timeout=30)

    # ---------------------------------------------------------------- admin

    def upload_route(self, track, points):
        return self._req('POST', '/api/admin/route', {'track': track, 'points': points}, admin=True)
