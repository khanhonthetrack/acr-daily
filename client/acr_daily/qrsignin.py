"""Signing in with a phone (server src/qrlogin.js): a QR code the driver scans with their phone's camera. The website
opens on the phone, they sign in there with Steam (once: the phone remembers it), tap SIGN IN MY PC, and this app is
signed in. No browser on this PC, no leaving a fullscreen game. The user, 17 Dec 2026: "build the QR sign-in through the
browser".

The launcher's sign-in screen (signinui.py) and the game's PROFILE page while signed out (ig_profile.py) show the same
one: of(app) is the app's. start() asks the server for a code (it writes nothing), shows the QR, and asks every few
seconds (the server says how often) whether the phone has said yes, until the code runs out (5 minutes); then the
driver asks for a new one. The secret that picks the session up (d) never leaves this PC: the QR carries only its hash,
so a QR seen by others (a stream) signs nobody in here but whoever approves it, and never takes anyone's account.
"""
import hashlib
import os
import secrets
import threading
import time

from . import settings
from .i18n import _

QR_DIR = os.path.join('hud', 'app')       # (with the game's pictures: ingamekit.img reads PNGs from there)
RETRY_S = 5                               # a poll that failed (no connection): asked again after this long


def of(app):
    """The app's QR sign-in (made the first time it is asked for)."""
    q = getattr(app, '_qr_signin', None)
    if q is None:
        q = app._qr_signin = QrSignIn(app)
    return q


def qr_png(url):
    """The QR of an address as a PNG (black on white, the quiet zone round it) -> its path, or None."""
    from . import qrcode_min
    path = os.path.join(settings.DIR, QR_DIR, 'signin-%s.png' % hashlib.sha1(url.encode()).hexdigest()[:12])
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        qrcode_min.write_png(path + '.tmp', url, 5, 3)   # (235 px: beside the launcher's words)
        os.replace(path + '.tmp', path)
    except (OSError, ValueError):
        return None
    return path


class QrSignIn:
    """state: 'off' (nothing shown) | 'starting' (asking for a code) | 'showing' (the QR up, waiting for the phone) |
    'expired' (its time ran out) | 'failed' (msg says why). Read by the pages; changed from its own thread, each change
    told to the Tk thread (on_change)."""

    def __init__(self, app):
        self.app = app
        self.state, self.msg = 'off', ''
        self.url = self.check = self.png = None
        self.until = 0.0
        self.listeners = []           # fn() on the Tk thread after each change (the launcher's screen redraws)
        self._gen = 0                 # each start / stop a new one: an older thread sees it and stops

    # ---- what the pages ask
    def left(self):
        """Seconds the code shown has left."""
        return max(0, int(self.until - time.monotonic())) if self.state == 'showing' else 0

    def left_text(self):
        s = self.left()
        return '%d:%02d' % (s // 60, s % 60)

    def start(self):
        """A new code (one at a time: one shown with a while left stays)."""
        a = self.app
        if a.s.get('token') or not a.api.configured:
            return
        if self.state == 'starting' or (self.state == 'showing' and self.left() > 30):
            return
        self._gen += 1
        self._set(self._gen, state='starting', msg='')
        threading.Thread(target=self._run, args=(self._gen,), daemon=True).start()

    def stop(self):
        """Nothing shown any more (cancelled, or signed in another way)."""
        self._gen += 1
        self._drop_png()
        self.state, self.msg, self.url, self.check, self.until = 'off', '', None, None, 0.0
        self._changed()

    # ---- the work, on its own thread
    def _run(self, gen):
        from .api import ApiError
        a = self.app
        d = secrets.token_hex(32)
        try:
            r = a.api.qr_start(hashlib.sha256(d.encode()).hexdigest())
        except ApiError as e:
            self._set(gen, state='failed', msg=str(e))
            return
        png = qr_png(str(r.get('url') or ''))
        if not png or not r.get('url'):
            self._set(gen, state='failed', msg=_('The QR code could not be made.'))
            return
        self._drop_png()
        self._set(gen, state='showing', url=r['url'], check=str(r.get('check') or ''), png=png,
                  until=time.monotonic() + float(r.get('expiresIn', 300) or 0))
        every = max(1.0, float(r.get('poll') or 3))
        while gen == self._gen and time.monotonic() < self.until:
            time.sleep(every)
            if gen != self._gen:
                return
            if a.s.get('token'):                   # (signed in with Steam meanwhile)
                self.stop()
                return
            try:
                got = a.api.qr_poll(d)
            except ApiError:
                time.sleep(RETRY_S)               # (a blip: the code still holds; asked again)
                continue
            if got.get('token') and gen == self._gen:
                a.api.signed_in(got)
                self.stop()
                self._ui(self._done, got.get('name') or '')
                return
        if gen == self._gen:
            self._set(gen, state='expired', msg='')

    def _done(self, name):
        """(Tk thread) Signed in: as after Steam (signinui.py _signed_in), and the PROFILE page in the game loads."""
        a = self.app
        a._signed_in(name)
        fetch = getattr(a, '_profile_fetch', None)
        if fetch:
            fetch()

    # ---- helpers
    def _set(self, gen, **kw):
        if gen != self._gen:
            return
        for k, v in kw.items():
            setattr(self, k, v)
        self._changed()

    def _changed(self):
        for fn in list(self.listeners):
            self._ui(fn)

    def _ui(self, fn, *args):
        root = getattr(self.app, 'root', None)
        if root is None:
            fn(*args)
            return
        from .app import ui
        try:
            ui(root, fn, *args)
        except RuntimeError:                       # (the window gone: the app is closing)
            pass

    def _drop_png(self):
        if self.png:
            try:
                os.remove(self.png)
            except OSError:
                pass
            self.png = None
