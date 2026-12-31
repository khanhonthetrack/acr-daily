"""Signing in, mixed into App (app.py) like the pages beside it: the app asks for the Steam account first. Until the
driver is signed in, a screen over the whole window (a photo, the logo, SIGN IN WITH STEAM) is all there is; once they
are, it goes and everything of their account is loaded (their card, credits, leagues, 1V1s, cups, the inbox, the time
trial). It comes back after Sign out, or when the server no longer knows the session (api.py drops the token).

Without a server set (a build from the source with none: SETUP.md) there is nothing to sign in to: no screen.
"""
import threading
import time
import tkinter as tk
from tkinter import messagebox

from . import __version__, emailsignin, photos, qrsignin
from .i18n import _


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


class SignInUI:
    # what an App has before anything sets its own (the tests build bare ones: App.__new__)
    _gate = None
    _signing_in = False

    def _needs_sign_in(self):
        return bool(self.api.configured and not self.s.get('token'))

    def _gate_check(self):
        """(from the tick, and as the account changes) The screen up while there is no account, gone once there is."""
        if self._needs_sign_in():
            if self._gate is None:
                self._show_gate()
        elif self._gate is not None:
            self._hide_gate()

    # -------------------------------------------------------------- the screen
    def _show_gate(self):
        c = _c()
        r = self.root
        k = r.winfo_fpixels('1i') / 96
        g = self._gate = tk.Frame(r, bg=c.BG)
        g.place(x=0, y=0, relwidth=1, relheight=1)
        g.lift()
        cv = self._gate_cv = tk.Canvas(g, bg=c.BG, highlightthickness=0, bd=0)
        cv.pack(fill='both', expand=True)
        box = tk.Frame(cv, bg=c.PANEL, highlightthickness=1, highlightbackground=c.LINE2)
        logo = getattr(self, '_logo_img', None)
        top = tk.Frame(box, bg=c.PANEL)
        top.pack(anchor='w', padx=28, pady=(26, 0))
        if logo:
            tk.Label(top, image=logo, bg=c.PANEL, bd=0).pack(side='left')
        tk.Label(top, text='ACR DAILY', bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 26)).pack(side='left', padx=(14, 0))
        tk.Label(box, text=_('SIGN IN TO START'), bg=c.PANEL, fg=c.ACC_TEXT, font=(c.FONT, 8, 'bold')).pack(anchor='w', padx=28, pady=(18, 4))
        # (where the sign-in happens, said plainly: Steam's own page, in the Steam app when it runs, never a password
        # here; a player, Nov 2026: "wary about signing into steam through some unsigned .exe")
        self._gate_desc = tk.Label(box, text=_('ACR Daily runs on your Steam account: your times on the boards, your profile, credits, '
                           'leagues, 1V1s and cups. Steam confirms it is you on its own page, in the Steam app (or your '
                           'browser): one click if you are signed in there. ACR Daily never sees your password.'),
                                   bg=c.PANEL, fg=c.SOFT, font=(c.FONT, 10), justify='left', anchor='w',
                                   wraplength=round(380 * k))
        self._gate_desc.pack(anchor='w', padx=28)
        self._gate_b = b = tk.Label(box, text=('  ' + _('SIGN IN WITH STEAM')), image=getattr(self, '_steam_img', None) or '',
                                    compound='left', bg=c.STEAM_BG, fg=c.WHITE, font=(c.FONT_C, 13), padx=16, pady=8,
                                    cursor='hand2')
        b.bind('<Button-1>', lambda _e: self.sign_in())
        b.bind('<Enter>', lambda _e: b.configure(bg=c.STEAM_HOVER))
        b.bind('<Leave>', lambda _e: b.configure(bg=c.STEAM_BG))
        b.pack(anchor='w', padx=28, pady=(20, 8))
        # ...or a phone: a QR the driver scans, the website signs this PC in (qrsignin.py; the user, 17 Dec 2026)
        self._gate_qr_b = q = tk.Label(box, text=_('SIGN IN WITH YOUR PHONE'), bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 12),
                                       padx=14, pady=6, cursor='hand2', highlightthickness=1, highlightbackground=c.LINE2)
        q.bind('<Button-1>', lambda _e: self._gate_qr_click())
        q.bind('<Enter>', lambda _e: q.configure(bg=c.PANEL2))
        q.bind('<Leave>', lambda _e: q.configure(bg=c.PANEL))
        q.pack(anchor='w', padx=28, pady=(0, 8))
        self._gate_qr = tk.Frame(box, bg=c.PANEL)
        self._gate_qr.pack(anchor='w', fill='x', padx=28)
        qs = qrsignin.of(self)
        if self._gate_qr_draw not in qs.listeners:
            qs.listeners.append(self._gate_qr_draw)
        # ...or an email with a code (emailsignin.py), where the server sends them
        self._gate_mail_b = e = tk.Label(box, text=_('SIGN IN BY EMAIL'), bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 12),
                                         padx=14, pady=6, cursor='hand2', highlightthickness=1, highlightbackground=c.LINE2)
        e.bind('<Button-1>', lambda _e: self._gate_mail_click())
        e.bind('<Enter>', lambda _e: e.configure(bg=c.PANEL2))
        e.bind('<Leave>', lambda _e: e.configure(bg=c.PANEL))
        self._gate_mail = tk.Frame(box, bg=c.PANEL)
        self._gate_mail.pack(anchor='w', fill='x', padx=28)
        em = emailsignin.of(self)
        if self._gate_qr_draw not in em.listeners:
            em.listeners.append(self._gate_qr_draw)
        self._gate_qr_draw()
        self._gate_msg = tk.Label(box, text='', bg=c.PANEL, fg=c.FG2, font=(c.FONT, 9), justify='left', anchor='w',
                                  wraplength=round(380 * k))
        self._gate_msg.pack(anchor='w', fill='x', padx=28)
        links = tk.Frame(box, bg=c.PANEL)
        links.pack(fill='x', padx=28, pady=(14, 22))
        for text, cmd in ((_('Website'), self.open_site), ('Discord', self.open_discord), (_('Quit'), lambda: self.quit(ask=False))):
            ln = self._link(links, text, cmd)
            ln.configure(bg=c.PANEL)
            ln.pack(side='left', padx=(0, 18))
        tk.Label(links, text='v%s' % __version__, bg=c.PANEL, fg=c.MUTED, font=(c.FONT, 8)).pack(side='right')
        if hasattr(self, '_lang_picker'):            # the language, before anything else (settingsui.py)
            self._lang_picker(links, c.PANEL).pack(side='right', padx=(0, 14))
        self._gate_box = cv.create_window(0, 0, window=box, anchor='w')
        cv.bind('<Configure>', lambda e: self._gate_later(e.width, e.height))
        # (its own size known only once it is laid out, and another with the QR code or another language: placed again)
        box.bind('<Configure>', lambda e: e.widget is box and cv.coords(self._gate_box, self._gate_x(cv.winfo_width()), cv.winfo_height() / 2))
        self._gate_drawn(max(r.winfo_width(), 2), max(r.winfo_height(), 2))

    # -------------------------------------------------------------- the phone's way (qrsignin.py)
    def _gate_qr_click(self):
        qs = qrsignin.of(self)
        if qs.state == 'showing':
            qs.stop()
        else:
            qs.start()

    def _gate_qr_draw(self):
        """(Tk thread) The QR part of the screen, as the QR sign-in stands: nothing, the code coming, the QR with the
        check code and the time left, or why not."""
        fr = getattr(self, '_gate_qr', None)
        if self._gate is None or fr is None or not fr.winfo_exists():
            return
        c = _c()
        k = self.root.winfo_fpixels('1i') / 96
        qs = qrsignin.of(self)
        for w in fr.winfo_children():
            w.destroy()
        fr._img = None
        label = {'showing': _('CANCEL'), 'expired': _('SHOW A NEW CODE'), 'failed': _('TRY AGAIN')}
        self._gate_qr_b.configure(text=label.get(qs.state, _('SIGN IN WITH YOUR PHONE')))
        # the QR up: the screen is about it alone (Steam's words and button away: it fits a small window), CANCEL under
        # it; otherwise as it was, Steam first
        parts = ((self._gate_desc, {}), (self._gate_b, {'pady': (20, 8)}), (self._gate_qr_b, {'pady': (0, 8)}))
        for w, _o in parts:
            w.pack_forget()
        em = emailsignin.of(self)
        mail_b = getattr(self, '_gate_mail_b', None)
        if mail_b is not None:
            mail_b.pack_forget()
        if qs.state == 'showing' and qs.png:
            self._gate_qr_b.pack(anchor='w', padx=28, pady=(0, 8), after=fr)
        elif em.state not in ('address', 'code'):
            for w, o in parts:
                w.pack(anchor='w', padx=28, before=fr, **o)
            if mail_b is not None and em.available():
                mail_b.pack(anchor='w', padx=28, pady=(0, 8), after=self._gate_qr_b)
        self._gate_mail_draw(em)
        if qs.state == 'starting':
            tk.Label(fr, text=_('Getting a code…'), bg=c.PANEL, fg=c.FG2, font=(c.FONT, 9)).pack(anchor='w', pady=(0, 8))
        elif qs.state in ('expired', 'failed'):
            why = _('The code has expired.') if qs.state == 'expired' else _('%s. Try again.') % str(qs.msg).rstrip('.')
            tk.Label(fr, text=why, bg=c.PANEL, fg=c.FG2 if qs.state == 'expired' else c.BAD, font=(c.FONT, 9),
                     justify='left', wraplength=round(380 * k)).pack(anchor='w', pady=(0, 8))
        elif qs.state == 'showing' and qs.png:
            try:
                fr._img = tk.PhotoImage(file=qs.png)
            except tk.TclError:
                fr._img = None
            row = tk.Frame(fr, bg=c.PANEL)
            row.pack(anchor='w', pady=(4, 8))
            if fr._img is not None:
                tk.Label(row, image=fr._img, bg=c.PANEL, bd=0).pack(side='left', anchor='n')
            words = tk.Frame(row, bg=c.PANEL)
            words.pack(side='left', anchor='n', padx=(16, 0))
            tk.Label(words, text=_('Scan it with your phone\'s camera'), bg=c.PANEL, fg=c.WHITE,
                     font=(c.FONT, 10, 'bold'), justify='left', anchor='w', wraplength=round(170 * k)).pack(anchor='w')
            tk.Label(words, text=_('The website opens. Sign in there with Steam, then tap SIGN IN MY PC.'), bg=c.PANEL,
                     fg=c.SOFT, font=(c.FONT, 9), justify='left', anchor='w', wraplength=round(170 * k)).pack(anchor='w', pady=(6, 0))
            tk.Label(words, text=_('The same code on your phone:'), bg=c.PANEL, fg=c.FG2, font=(c.FONT, 8)).pack(anchor='w', pady=(12, 0))
            tk.Label(words, text=qs.check or '', bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 24)).pack(anchor='w')
            fr._left = tk.Label(words, text='', bg=c.PANEL, fg=c.MUTED, font=(c.FONT, 8))
            fr._left.pack(anchor='w', pady=(6, 0))
            self._gate_qr_tick()

    def _gate_mail_click(self):
        qrsignin.of(self).stop()
        emailsignin.of(self).open()

    def _gate_mail_draw(self, em):
        """The email part of the screen: the address, then the code; alone on it, as the QR."""
        fr = getattr(self, '_gate_mail', None)
        if fr is None or not fr.winfo_exists():
            return
        typed = getattr(fr, '_entry', None)
        key = (em.state, em.busy, em.msg)
        if getattr(fr, '_key', None) == key:          # (nothing new: what is being typed stays)
            return
        was = typed.get() if typed is not None and typed.winfo_exists() and getattr(fr, '_key', (None,))[0] == em.state else ''
        for w in fr.winfo_children():
            w.destroy()
        fr._key, fr._entry = key, None
        if em.state not in ('address', 'code'):
            return
        c = _c()
        k = self.root.winfo_fpixels('1i') / 96
        address = em.state == 'address'
        say = _('Your email address. You get a code to type here.') if address else \
            _('We sent a code to %s. Delivery can take a minute. Please also check your spam folder.') % em.email
        tk.Label(fr, text=say, bg=c.PANEL, fg=c.SOFT, font=(c.FONT, 10), justify='left', anchor='w',
                 wraplength=round(380 * k)).pack(anchor='w', pady=(6, 8))
        e = fr._entry = tk.Entry(fr, bg=c.PANEL2, fg=c.WHITE, insertbackground=c.WHITE, relief='flat', width=30 if address else 10,
                                 font=(c.FONT, 12 if address else 18))
        e.insert(0, was or (em.email if address else ''))
        e.pack(anchor='w', ipady=6, ipadx=6)
        go = (lambda _e=None: em.send(e.get())) if address else (lambda _e=None: em.enter(e.get()))
        e.bind('<Return>', go)
        e.focus_set()
        if em.msg:
            tk.Label(fr, text=em.msg, bg=c.PANEL, fg=c.BAD, font=(c.FONT, 9), justify='left', anchor='w',
                     wraplength=round(380 * k)).pack(anchor='w', pady=(8, 0))
        bar = tk.Frame(fr, bg=c.PANEL)
        bar.pack(anchor='w', pady=(12, 8))
        words = _('PLEASE WAIT…') if em.busy else _('SEND ME A CODE') if address else _('SIGN IN')
        for text, bg, cmd in ((words, c.ACC, go), (_('CANCEL') if address else _('ANOTHER ADDRESS'), c.PANEL2,
                                                   lambda _e=None: em.stop() if address else em.open())):
            b = tk.Label(bar, text=text, bg=bg, fg=c.WHITE, font=(c.FONT_C, 12), padx=14, pady=6, cursor='hand2')
            b.bind('<Button-1>', cmd)
            b.pack(side='left', padx=(0, 10))

    def _gate_qr_tick(self):
        """The time the QR has left, each second while it is up."""
        fr = getattr(self, '_gate_qr', None)
        lab = getattr(fr, '_left', None) if fr is not None else None
        if self._gate is None or lab is None or not lab.winfo_exists():
            return
        qs = qrsignin.of(self)
        if qs.state != 'showing':
            return
        lab.configure(text=_('Expires in %s') % qs.left_text())
        if getattr(fr, '_job', None):
            fr.after_cancel(fr._job)
        fr._job = fr.after(1000, self._gate_qr_tick)

    def _gate_x(self, w):
        """The box's left side: 80 pixels in, less where it wouldn't fit (the launcher's small window)."""
        at = round(80 * self.root.winfo_fpixels('1i') / 96)
        box = self.root.nametowidget(self._gate_cv.itemcget(self._gate_box, 'window'))
        return max(0, min(at, (w - box.winfo_reqwidth()) // 2)) if w > 2 else at

    def _gate_later(self, w, h):
        """The window resized: the box moved now, the photo drawn again once it stops (a big photo takes a moment)."""
        cv = self._gate_cv
        cv.coords(self._gate_box, self._gate_x(w), h / 2)
        if getattr(self, '_gate_job', None):
            cv.after_cancel(self._gate_job)
        self._gate_job = cv.after(150, lambda: self._gate_drawn(w, h))

    def _gate_drawn(self, w, h):
        """The photo over the whole window (dark at the bottom, washed red from the left), the box on its left."""
        cv = getattr(self, '_gate_cv', None)
        if cv is None or not cv.winfo_exists():
            return
        k = self.root.winfo_fpixels('1i') / 96
        cv.delete('photo')
        img = photos.card(cv, 'dailies', w, h, True) if w > 2 and h > 2 else None
        if img is not None:
            cv._img = img
            cv.create_image(0, 0, image=img, anchor='nw', tags=('photo',))
            cv.tag_lower('photo')
        cv.coords(self._gate_box, self._gate_x(w), h / 2)

    def _hide_gate(self):
        g, self._gate = self._gate, None
        if getattr(self, '_gate_job', None) and g is not None and g.winfo_exists():
            g.after_cancel(self._gate_job)
        self._gate_job = None
        if g is not None and g.winfo_exists():
            g.destroy()
        self._gate_cv = None

    # -------------------------------------------------------------- signing in and out
    def sign_in(self):
        """Steam in the browser (api.login), once at a time; then everything of the account (_signed_in)."""
        if self._signing_in or self.s.get('token'):
            return
        if not self.api.configured:
            messagebox.showinfo('ACR Daily', _('No server is set yet. See SETUP.md.'))
            return
        self._signing_in = True
        self._gate_say(_('Waiting for Steam: confirm on its page (in the Steam app, or your browser)…'), busy=True)
        self.steam_b.configure(text=(' ' + _('WAITING FOR STEAM...')))
        ui = _c().ui
        self.api.login(lambda ok, info: ui(self.root, self._signed_in if ok else self._sign_in_failed, info))

    def _gate_say(self, text, busy=False, bad=False):
        c = _c()
        if self._gate is None:
            return
        self._gate_msg.configure(text=text, fg=c.BAD if bad else c.FG2)
        self._gate_b.configure(text=('  ' + _('WAITING FOR STEAM…')) if busy else ('  ' + _('SIGN IN WITH STEAM')), cursor='watch' if busy else 'hand2')

    def _sign_in_failed(self, why):
        self._signing_in = False
        self._account_ui()
        if self._gate is not None:
            self._gate_say(_('%s. Try again.') % str(why).rstrip('.'), bad=True)
        else:
            messagebox.showwarning('ACR Daily', why)

    def _signed_in(self, _name=None):
        """Signed in: the screen goes, HOME comes, and everything of the account is asked for."""
        self._signing_in = False
        self._hide_gate()
        self._account_ui()
        for fn in (self.refresh_board, self.refresh_leagues, self.refresh_credits, self.refresh_unread, self.refresh_driver,
                   self.refresh_home_extras):
            fn()
        self.refresh_tt(full=True)
        threading.Thread(target=self.api.flush, args=(self._runs_sent,), daemon=True).start()
        threading.Thread(target=self.flush_leagues, daemon=True).start()
        self._mark_tabs()
        if getattr(self, 'home_box', None) is not None:
            self.open_home()

    def sign_out(self):
        """Sign out (the driver's card, SETTINGS > Account): their things dropped, the sign-in screen back."""
        self.api.logout()
        self._set_credits(None)                   # (the account line, and no wager staked or offered any more)
        self._set_driver(None)                    # (no driver's card)
        self.h2h_data = self.cups_data = None
        self.refresh_leagues()
        self.refresh_unread()                     # (no count, no messages)
        self._account_ui()                        # (the sign-in screen: at the next tick, _gate_check)

    def refresh_home_extras(self):
        """(any thread) The challenges and the cups, for HOME's tiles (their badges), whichever tab is open."""
        if not self.api.configured or not self.s.get('token'):
            return
        ui = _c().ui
        from .api import ApiError

        def go():
            for kind, ask in (('h2h', self.api.h2h), ('cup', self.api.cups)):
                try:
                    ui(self.root, self._set_tab_extras, kind, ask(), '')
                except ApiError:
                    pass
                time.sleep(0.2)
        threading.Thread(target=go, daemon=True).start()
