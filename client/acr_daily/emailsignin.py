"""Signing in by email (server src/emaillogin.js; docs/party-mode.md): the driver types their address, gets an email with a
six-digit code and types it here. Nothing to open on this PC. For whoever has no Steam account at hand: they are on the
boards, but not rated and without stakes until they link Steam on the website.

One for the app, as the phone's QR (qrsignin.py): the launcher's sign-in screen (signinui.py) and the game's PROFILE page
(ig_profile.py) show the same. The server says whether it can send emails at all (available): if not, neither offers it."""
import threading
import time

from .i18n import _

ASK_S = 600.0              # whether the server sends emails: asked again after this long


def of(app):
    m = getattr(app, '_email_signin', None)
    if m is None:
        m = app._email_signin = EmailSignIn(app)
    return m


class EmailSignIn:
    """state: 'off' | 'address' (asking for it) | 'code' (sent: asking for the code) | 'name' (signed in, a new driver picks
    a name). busy: a request is under way; msg: what went wrong. Changed on the Tk thread; each change told to listeners."""

    def __init__(self, app):
        self.app = app
        self.state, self.busy, self.msg, self.email = 'off', False, '', ''
        self._ticket = ''
        self._can, self._asked = None, -1e9
        self._gen = 0
        self.listeners = []

    # ---- what the pages ask
    def available(self):
        """Does the server send sign-in emails? (None: not known yet, asked for now)"""
        if self.app.api.configured and time.monotonic() - self._asked > ASK_S:
            self._asked = time.monotonic()
            self._bg(lambda: self.app.api.auth_methods(), self._take_methods, lambda e: None, quiet=True)
        return bool(self._can)

    def _take_methods(self, r):
        can = bool((r or {}).get('email'))
        if can != self._can:
            self._can = can
            self._changed()

    # ---- what the driver does
    def open(self):
        self._to('address')

    def stop(self):
        """Not by email after all."""
        self._gen += 1
        self.busy, self._ticket = False, ''
        self._to('off')

    def send(self, email):
        """The address typed: an email with a code to it."""
        email = ''.join(str(email or '').split())
        if self.busy:
            return
        if '@' not in email:
            self._to(self.state, _('Type your email address.'))
            return
        self.email = email

        def sent(r):
            self._ticket = str(r.get('ticket') or '')
            self._to('code')
        self._ask(lambda: self.app.api.email_start(email), sent)

    def enter(self, code):
        """The code typed: signed in."""
        code = ''.join(ch for ch in str(code or '') if ch.isdigit())
        if self.busy or not self._ticket:
            return
        if len(code) != 6:
            self._to('code', _('The code has six digits.'))
            return

        def got(r):
            a = self.app
            self._ticket = ''
            a.api.signed_in(r)
            self._to('name' if r.get('fresh') else 'off')
            a._signed_in(r.get('name') or '')
            self._profile()
        self._ask(lambda: self.app.api.email_code(self._ticket, code), got)

    def name(self, name):
        """A new driver's name (or none: later, in CUSTOMIZE)."""
        name = str(name or '').strip()
        if self.busy:
            return
        if not name:
            self._to('off')
            return

        def named(r):
            from . import settings
            self.app.s['name'] = r.get('name') or name
            settings.save(self.app.s)
            self._to('off')
            refresh = getattr(self.app, 'refresh_driver', None)
            if refresh:
                refresh()
            self._profile()
        self._ask(lambda: self.app.api.set_name(name), named)

    # ---- helpers
    def _profile(self):
        fetch = getattr(self.app, '_profile_fetch', None)
        if fetch:
            fetch()

    def _to(self, state, msg=''):
        self.state, self.msg = state, msg
        self._changed()

    def _ask(self, fn, then):
        self.busy, self.msg = True, ''
        self._changed()

        def failed(e):
            self.busy = False
            self._to('address' if getattr(e, 'code', None) == 410 else self.state, str(e))     # (410: the code is over)

        def ok(r):
            self.busy = False
            then(r or {})
        self._bg(fn, ok, failed)

    def _bg(self, fn, then, failed, quiet=False):
        gen = self._gen

        def go():
            from .api import ApiError
            try:
                r = fn()
            except ApiError as e:
                self._ui(lambda e=e: failed(e) if quiet or gen == self._gen else None)
                return
            self._ui(lambda: then(r) if quiet or gen == self._gen else None)     # (given up meanwhile: nothing)
        threading.Thread(target=go, daemon=True).start()

    def _changed(self):
        for fn in list(self.listeners):
            self._ui(fn)

    def _ui(self, fn):
        root = getattr(self.app, 'root', None)
        if root is None:
            fn()
            return
        from .app import ui
        try:
            ui(root, fn)
        except RuntimeError:                       # (the window gone: the app is closing)
            pass
