"""The app's SETTINGS tab, mixed into App (app.py) like the views it sits beside (inboxui.py, leagueui.py, ttui.py): every
setting in one place, in panels as RaceRoom's options, in the view's place (its cards and the timing sheet) while open.

    LANGUAGE           the app's words in another language (i18n.py): the app starts again in it
    DRIVE              AUTO: through the game's menus after every DRIVE (autodrive.py)
    TIMER              shown or not, its size, only on a stage, its place in the game, our clock, the cards' keys
    IN-GAME DISPLAYS   the stage strip (widgets.py); ghost cars (ghostui.py, modinstall.py)
    ACCOUNT            the Steam account the runs go under: sign in / out
    GAME SAVE          put back the save from before the last set-up (saveslot.py)
    ABOUT              the version, the guide, the website, Discord, the photos' credits
    ADMIN              (admins only) record a route, upload it

The tab is a block at the right of the header (RaceRoom's options are there too), solid white while open. The controls
are built once; the settings they show are read again whenever one changes (_overlay_buttons, _widget_buttons,
_account_ui in app.py).
"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from . import __version__, i18n, tiles, whatsnew, widgets
from .i18n import _

TEXT_W = 300       # a setting's words, wrapped (at 96 dpi) until its row knows its width


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


class SettingsUI:
    # what an App has before anything sets its own (the tests build bare ones: App.__new__)
    settings_view = False
    settings_box = None
    _settings_hid = ()
    _switches = ()                 # (canvas, setting's getter) of each switch on the page

    # -------------------------------------------------------------- the tab
    def _build_settings_button(self, parent):
        """The settings: a gear among the header's icons (RaceRoom's OPTIONS), white on white while open."""
        c = _c()
        f = tk.Frame(parent, bg=c.BG)
        f.pack(side='right', padx=(2, 0))
        top = self._settings_top = tk.Frame(f, bg=c.BG, cursor='hand2')
        top.pack(fill='both', expand=True)
        self.settings_l = tk.Label(top, text='', bg=c.BG, fg=c.SOFT, font=(c.FONT_C, 10), padx=8, pady=7, cursor='hand2')
        self.settings_l.pack()
        self.settings_u = tk.Frame(f, bg=c.BG, height=2)     # the underline while open
        self.settings_u.pack(fill='x')
        for w in (f, top, self.settings_l):
            w.bind('<Button-1>', lambda _e: self.toggle_settings_view())
            w.bind('<Enter>', lambda _e: self._settings_badge(hover=True), add='+')
            w.bind('<Leave>', lambda _e: self._settings_badge(), add='+')
        if hasattr(self, '_tip'):
            self._tip(self.settings_l, _('Settings'))
        self._settings_badge()

    def _settings_badge(self, hover=False):
        """The gear: on a white square while open, grey otherwise (white on a lighter square under the mouse)."""
        top = getattr(self, '_settings_top', None)
        if top is None:
            return
        from . import icons
        c = _c()
        on = self.settings_view
        bg = c.WHITE if on else c.PANEL2 if hover else c.BG
        fg = c.BG if on else c.WHITE if hover else c.SOFT
        for w in (top, self.settings_l):
            w.configure(bg=bg)
        img = icons.get(self.settings_l, 'settings', 18, fg)
        self.settings_l.configure(image=img or '', text='' if img else _('SETTINGS'), fg=fg)
        self.settings_u.configure(bg=c.WHITE if on else c.BG)

    # -------------------------------------------------------------- opening and closing it
    def _view_box(self):
        """The cards of the view under the page: the events (LEAGUES, 1V1, CUPS), the time trial, or the dailies."""
        return self.league_box if self.league_view else self.tt_box if self.tt_view else self.daily_box

    def toggle_settings_view(self, on=None):
        """The page on (in the place of the view's cards and the timing sheet, or of the inbox) or off (the view back)."""
        on = (not self.settings_view) if on is None else on
        if on == self.settings_view:
            return
        if not on:
            self._settings_leave()
            self._pack_view(self._view_box())
            self._render_strip()
            return
        self._pages_leave()                          # (HOME, the inbox or the driver page give way: app.py)
        self.settings_view = True
        self._settings_hid = self._page_show(self.settings_box)
        self._mark_tabs()                            # (SETTINGS solid white, no other tab: tabsui.py)
        self._overlay_buttons()
        self._account_ui()

    def _settings_leave(self):
        """The page closes: the timing sheet comes back (the cards are the caller's: the view clicked)."""
        if not self.settings_view:
            return
        self.settings_view = False
        self._page_hide(self.settings_box, self._settings_hid)
        self._settings_hid = ()
        self._mark_tabs()

    # -------------------------------------------------------------- the page
    def _settings_layout(self):
        """(app.py _layout, and as the page is built) Its two columns side by side, or one under the other (a narrow
        window)."""
        cols = getattr(self, '_set_cols', None)
        if not cols:
            return
        left, right = cols
        if getattr(self, 'layout_stack', False):
            left.grid(row=0, column=0, columnspan=2, sticky='new', padx=20)
            right.grid(row=1, column=0, columnspan=2, sticky='new', padx=20)
        else:
            left.grid(row=0, column=0, columnspan=1, sticky='new', padx=(20, 6))
            right.grid(row=0, column=1, columnspan=1, sticky='new', padx=(6, 20))

    def _build_settings_box(self):
        """The page, built once (two columns of panels); shown by toggle_settings_view."""
        c = _c()
        self.settings_box = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)
        scroll = tiles.ScrollArea(self.settings_box, c.BG)   # (taller than the window, one column on a narrow one: it scrolls)
        scroll.outer.pack(fill='both', expand=True)
        box = scroll.inner
        self._switches = []
        k = self.root.winfo_fpixels('1i') / 96
        self._text_w = round(TEXT_W * k)
        for col in (0, 1):
            box.columnconfigure(col, weight=1, uniform='settings')
        left, right = tk.Frame(box, bg=c.BG), tk.Frame(box, bg=c.BG)
        self._set_cols = (left, right)
        self._settings_layout()                     # (side by side; a narrow window: one under the other)
        o = self.s.setdefault('overlay', {})

        p = self._set_panel(left, _('Language'))
        self._set_row(p, _('Language'), _('The app\'s words in your language. ACR Daily starts again to switch.'),
                      lambda r: self._lang_picker(r, c.PANEL))

        p = self._set_panel(left, _('Window'))
        self._set_row(p, _('Window size'), _("The app's window is always this size, so nothing on its pages moves or gets cut "
                      "off. Sizes are at Windows' display scale; only the ones that fit your screen are listed. Resizable: "
                      "drag its edges as you like."), lambda r: self._window_size_picker(r, c.PANEL))

        p = self._set_panel(left, _('Drive'))
        self._set_row(p, _('Auto-drive'), _('After every DRIVE (dailies, leagues, 1V1s, cups) the app goes on through the game\'s '
                      'menus to the Service Park; you press START STAGE. Touch the keyboard or mouse to take over.'),
                      lambda r: self._build_auto_switch(r, bg=c.PANEL))

        p = self._set_panel(left, _('Timer'))
        # (0.1.6: no windows over the game any more, widgets.WINDOWS: "Move the overlays", "Hide while driving" and the
        # delta trend went with them; what is left works on the displays the game draws)
        self._set_row(p, _('Show the timer'), _("ACR Daily's timer in the game, with the split standings under it."),
                      lambda r: self._switch(r, lambda: bool(o.get('visible', True)),
                                             lambda: self.toggle_overlay(not o.get('visible', True))))
        self._set_row(p, _('Size'), _("How big ACR Daily's displays are in the game."), self._size_buttons)
        self._set_row(p, _('Only on a stage'), _("ACR Daily's displays show only while a daily's, an event's or a time trial "
                      'stage is loaded in the game.'),
                      lambda r: self._switch(r, lambda: bool(o.get('onlyOnDaily', True)), lambda: self.toggle_only_daily()))
        self._set_row(p, _('Place in the game'), _("The game draws ACR Daily's displays next to its own HUD, with the game mod "
                      'the app adds (UE4SS): nothing sits over the game, and they show in VR. Their place: by the '
                      "game's timer, top or bottom."), self._ingame_controls)
        self._set_row(p, _('Our clock in the game'), _("Only if you hide the game's HUD: ACR Daily's clock under its displays."),
                      lambda r: self._switch(r, lambda: bool(o.get('inGameClock')), lambda: self.toggle_ingame_clock()))
        self._set_row(p, _('In replays and Photo Mode'), _("ACR Daily's displays are hidden in the game's replay and Photo "
                      'Mode unless this is on.'),
                      lambda r: self._switch(r, lambda: bool(o.get('showInReplay')), lambda: self.toggle_ingame_replay()))
        self._set_row(p, _('Keys in the game'), _('The keys for the buttons on the cards the game draws: DRIVE the next one, '
                      'write a comment, close.'), self._key_pickers)

        p = self._set_panel(right, _('In-game displays'))
        self._set_row(p, _('Ghost cars (test)'), _('The drivers on your stage right now, as cars in the game.'),
                      self._ghost_controls)

        p = self._set_panel(right, _('Account'))
        row = self._set_row(p, '', _('Your runs go on the boards under the Steam account signed in here.'),
                            lambda r: self._btn(r, _('SIGN OUT'), lambda: self.login_click(), surface=c.PANEL))
        self.set_acct_l, self.set_acct_b = row

        p = self._set_panel(right, _('Phone'))
        self._phone_setup_ui(p)

        p = self._set_panel(right, _('Game save'))
        self._set_row(p, _('Restore the save'), _('DRIVE keeps a backup of the game\'s save before each set-up: this puts back the '
                      'one from before the last.'), lambda r: self._btn(r, _('RESTORE'), lambda: self.restore_click(), surface=c.PANEL))
        self._set_row(p, _('Send diagnostics'), _('A time did not arrive, or a run went in as a DNF for no reason? Send ACR Daily '
                      "the app's notes and the game's save, with a line on what happened. You get a number to quote."),
                      lambda r: self._btn(r, _('SEND'), lambda: self.diagnostics_click(), surface=c.PANEL))

        p = self._set_panel(right, _('About'))
        self._set_row(p, _('ACR Daily %s (beta)') % __version__, _('Two daily stages, random cars and one leaderboard for Assetto '
                      'Corsa Rally. Open source (MIT licence).'),
                      lambda r: self._btn(r, _("WHAT'S NEW"), lambda: whatsnew.reopen(self), surface=c.PANEL))
        lr = tk.Frame(p, bg=c.PANEL)
        lr.pack(fill='x', padx=14, pady=(0, 12))
        for text, cmd in ((_('How to play ›'), self.open_guide), (_('Website ›'), self.open_site), (_('Discord ›'), self.open_discord),
                          (_('Photo credits ›'), self.show_credits)):
            ln = self._link(lr, text, cmd)
            ln.configure(bg=c.PANEL)
            ln.pack(side='left', padx=(0, 16))
        self._lbl(p, _('A fan project, not affiliated with the makers of Assetto Corsa Rally. Photos: Wikimedia Commons '
                  '(CC BY, CC0, public domain). Icons: Lucide (ISC licence).'), fg=c.MUTED,
                  font=(c.FONT, 8), bg=c.PANEL, wraplength=self._text_w).pack(anchor='w', padx=14, pady=(0, 12))


        if self.s.get('admin'):                      # recording a stage's route by hand (admin.py uploads them too)
            p = self._set_panel(right, _('Admin'))
            r = tk.Frame(p, bg=c.PANEL)
            r.pack(fill='x', padx=14, pady=(0, 12))
            self._btn(r, _('RECORD ROUTE'), self.record_click, surface=c.PANEL).pack(side='left')
            self._btn(r, _('UPLOAD ROUTE'), self.upload_click, surface=c.PANEL).pack(side='left', padx=(8, 0))
            self.adm_l = self._lbl(p, _('Admin'), fg=c.MUTED, font=(c.FONT, 8), bg=c.PANEL, wraplength=self._text_w)
            self.adm_l.pack(anchor='w', padx=14, pady=(0, 12))
        self._overlay_buttons()                      # (each control as its setting is)
        self._account_ui()

    # -------------------------------------------------------------- the language
    def _lang_picker(self, parent, bg):
        """A drop-down of the languages, each in its own words; picking one switches the app to it (set_language).
        On the settings page and the sign-in screen."""
        c = _c()
        names = [n for _code, n in i18n.LANGS]
        f = tk.Frame(parent, bg=bg)
        icon = None
        try:
            from . import icons
            icon = icons.get(f, 'globe', 18, c.FG2)
        except Exception:
            icon = None
        if icon:
            tk.Label(f, image=icon, bg=bg).pack(side='left', padx=(0, 6))
        var = tk.StringVar(f, value=i18n.NAMES.get(i18n.lang(), 'English'))
        box = ttk.Combobox(f, textvariable=var, values=names, state='readonly', width=max(len(n) for n in names) + 1,
                           font=(c.FONT, 10))
        box.pack(side='left')

        def picked(_e=None):
            box.selection_clear()
            code = next((k for k, n in i18n.LANGS if n == var.get()), 'en')
            if not self.set_language(code):
                var.set(i18n.NAMES.get(i18n.lang(), 'English'))
        box.bind('<<ComboboxSelected>>', picked)
        f._var = var
        return f

    def _window_size_picker(self, parent, bg):
        """A drop-down of the window's sizes that fit this screen, and Resizable (app.WINDOW_SIZES, set_window_size)."""
        c = _c()
        k, room = self.window_room()
        fit = c.sizes_anywhere(k, [room] + [c.room_of(a) for a in c.work_areas()])   # (every screen: a vertical one too)
        keys = [kk for kk, _w, _h in c.WINDOW_SIZES if kk in fit] + ['free']
        names = {kk: '%d × %d' % (w, h) + ('  ·  ' + _('vertical') if h > w else '') for kk, w, h in c.WINDOW_SIZES}
        names['free'] = _('Resizable')
        cur = self.s.get('windowSize') or c.WINDOW_DEFAULT
        if cur not in keys:                          # (saved on a bigger screen: the biggest that fits is on)
            cur = fit[-1]
        f = tk.Frame(parent, bg=bg)
        var = tk.StringVar(f, value=names[cur])
        box = ttk.Combobox(f, textvariable=var, values=[names[kk] for kk in keys], state='readonly', width=22,
                           font=(c.FONT, 10))
        box.pack(side='left')

        def picked(_e=None):
            box.selection_clear()
            key = keys[[names[kk] for kk in keys].index(var.get())]
            if key != (self.s.get('windowSize') or c.WINDOW_DEFAULT):
                self.set_window_size(key)
        box.bind('<<ComboboxSelected>>', picked)
        f._var, f._keys = var, keys
        return f

    def set_language(self, code):
        """The language picked: saved, and the app starts again in it now (asked, in that language), or the next time
        it starts. -> False when nothing changed."""
        if code not in i18n.CODES or code == self.s.get('lang', i18n.lang()) and code == i18n.lang():
            return False
        self.s['lang'] = code
        c = _c()
        c.settings.save(self.s)
        say = lambda text: i18n.word_in(code, text)
        name = i18n.NAMES[code]
        busy = (getattr(self, '_driving', None) and self._driving()) or (getattr(self, '_waiting_text', None) and
                                                                          self._waiting_text())
        if busy:
            messagebox.showinfo('ACR Daily', say('ACR Daily will be in %s the next time it starts.') % name)
        elif messagebox.askyesno('ACR Daily', say('Start ACR Daily again now, in %s?') % name):
            self.restart()
        else:
            messagebox.showinfo('ACR Daily', say('ACR Daily will be in %s the next time it starts.') % name)
        return True

    def restart(self):
        """Start a new copy of the app and quit this one (the new one waits for this one to go: single.py)."""
        if getattr(sys, 'frozen', False):
            args = [sys.executable, '--restarted']
        else:
            args = [sys.executable, os.path.abspath(sys.argv[0]), '--restarted']
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT='1')   # a fresh one-file app, not a child of this one
        flags = 0x00000008 | 0x00000200 if sys.platform == 'win32' else 0   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(args, cwd=os.path.dirname(os.path.abspath(args[1] if len(args) > 2 else args[0])), env=env,
                             close_fds=True, creationflags=flags)
        except OSError as e:
            messagebox.showwarning('ACR Daily', str(e))
            return
        self.quit(ask=False)

    def show_credits(self):
        """Who took the photos behind the cards (photos.py) and under which licence, each linked to its page."""
        from . import photos
        c = _c()
        w = tk.Toplevel(self.root, bg=c.BG)
        w.title(_('Photo credits'))
        w.transient(self.root)
        self._lbl(w, _('PHOTO CREDITS'), fg=c.WHITE, font=(c.FONT_C, 14)).pack(anchor='w', padx=20, pady=(16, 8))
        for what, title, author, licence, url in photos.credits():
            row = tk.Frame(w, bg=c.BG)
            row.pack(fill='x', padx=20, pady=(0, 6))
            self._lbl(row, what.replace('-', ' ').upper(), fg=c.FG2, font=(c.FONT_C, 10), width=12).pack(side='left', anchor='n')
            text = '%s · %s · %s' % (title.rsplit('.', 1)[0] if title.lower().endswith('.jpg') else title, author, licence)
            self._link(row, text + '  ›', lambda u=url: c.webbrowser.open(u) if u else None).pack(side='left', anchor='w')
        self._lbl(w, _('Cut to size and darkened for the words on them.'), fg=c.MUTED, font=(c.FONT, 8)).pack(
            anchor='w', padx=20, pady=(6, 16))
        row = tk.Frame(w, bg=c.BG)                       # (bundled software: its licence said, liveries.seven_zip)
        row.pack(fill='x', padx=20, pady=(0, 12))
        self._lbl(row, _('SOFTWARE'), fg=c.FG2, font=(c.FONT_C, 10), width=12).pack(side='left', anchor='n')
        self._link(row, _('7-Zip by Igor Pavlov · GNU LGPL, unRAR restriction · unpacks .rar and .7z liveries') + '  ›',
                   lambda: c.webbrowser.open('https://www.7-zip.org/license.txt')).pack(side='left', anchor='w')
        self._btn(w, _('CLOSE'), w.destroy).pack(anchor='e', padx=20, pady=(0, 16))

    # -------------------------------------------------------------- PHONE: streaming set up (streamsetup.py)
    def _phone_setup_ui(self, p):
        """Each part phone streaming needs here, ready or not, and SET UP WHAT IS MISSING (the user, 19 Dec 2026: ACR
        Daily's own "sunshine-adapter")."""
        c = _c()
        from . import streamsetup
        self._lbl(p, _('Menus on your phone, the game streamed to it when you drive: the ACR Daily app for Android. '
                       'ACR Daily sets up what it needs here, from the makers\' own downloads.'),
                  font=(c.FONT, 9), fg=c.FG2, bg=c.PANEL, wraplength=self._text_w).pack(anchor='w', padx=14, pady=(2, 6))
        self._ps_rows = {}
        for key in streamsetup.STEPS:
            row = tk.Frame(p, bg=c.PANEL)
            row.pack(fill='x', padx=14, pady=(2, 2))
            mark = tk.Label(row, text='·', width=2, anchor='w', bg=c.PANEL, fg=c.MUTED, font=(c.FONT_C, 12))
            mark.pack(side='left')
            body = tk.Frame(row, bg=c.PANEL)
            body.pack(side='left', fill='x', expand=True)
            tk.Label(body, text=streamsetup.NAMES[key], bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 12), anchor='w').pack(anchor='w')
            words = tk.Label(body, text=streamsetup.ABOUT[key], bg=c.PANEL, fg=c.FG2, font=(c.FONT, 9), anchor='w',
                             justify='left', wraplength=self._text_w)
            words.pack(anchor='w')
            self._ps_rows[key] = (mark, words)
        bar = tk.Frame(p, bg=c.PANEL)
        bar.pack(fill='x', padx=14, pady=(10, 4))
        self._ps_go = self._btn(bar, _('SET UP WHAT IS MISSING'), self._phone_setup_click, surface=c.PANEL)
        self._ps_go.pack(side='left')
        self._btn(bar, _('CHECK AGAIN'), lambda: streamsetup.refresh(self, self._phone_setup_draw),
                  surface=c.PANEL).pack(side='left', padx=(8, 0))
        self._ps_words = self._lbl(p, '', font=(c.FONT, 9), fg=c.SOFT, bg=c.PANEL, wraplength=self._text_w)
        self._ps_words.pack(anchor='w', padx=14, pady=(2, 4))
        login = self._link(p, _("Sunshine's login (for its own page, never needed for the phone)") + '  ›',
                           self._phone_show_login)
        login.configure(bg=c.PANEL)
        login.pack(anchor='w', padx=14, pady=(0, 12))
        streamsetup.refresh(self, self._phone_setup_draw)

    def _phone_setup_draw(self):
        """Each part as it stands (the last check), and where a set-up under way is."""
        c = _c()
        from . import streamsetup
        rows = getattr(self, '_ps_rows', None)
        if not rows:
            return
        st = streamsetup.cached() or {}
        for key, (mark, words) in rows.items():
            s = st.get(key)
            if s is None:
                continue
            try:
                mark.configure(text='✓' if s['ok'] else '✕', fg=c.GOOD if s['ok'] else c.ACC_TEXT)
                words.configure(text=s['words'], fg=c.FG2 if s['ok'] else c.SOFT)
            except tk.TclError:
                return
        job = streamsetup.last_setup()
        missing = streamsetup.missing(st) if st else []
        if job is not None and not job.over:
            pct = '  %d%%' % int(100 * job.frac) if job.frac is not None else ''
            text, fg = job.words + pct, c.WHITE
            self.root.after(500, self._phone_setup_draw)
        elif job is not None and job.error:
            text, fg = job.error, c.ACC_TEXT
        elif st and not missing:
            text, fg = _('All set. On your phone: the ACR Daily app, Tailscale with the same account, then pair this PC.'), c.GOOD
        elif job is not None:
            text, fg = job.words, c.SOFT
        else:
            text, fg = '', c.SOFT
        try:
            self._ps_words.configure(text=text, fg=fg)
            busy = job is not None and not job.over
            self._ps_go.configure(text=_('SETTING UP…') if busy else _('SET UP WHAT IS MISSING'))
        except (tk.TclError, AttributeError):
            pass

    def _phone_setup_click(self):
        from . import streamsetup
        if streamsetup.running() is not None:
            return
        st = streamsetup.cached()
        if st is None:                               # (not looked at yet: looked at, then this press again)
            streamsetup.refresh(self, lambda: (self._phone_setup_draw(), streamsetup.cached() is not None and
                                               self._phone_setup_click()))
            return
        need = streamsetup.missing(st)
        if not need:
            messagebox.showinfo('ACR Daily', _('Everything is set up on this PC.'))
            return
        gets = streamsetup.plan_words(st)
        lines = [_('ACR Daily sets up: %s.') % ', '.join(streamsetup.NAMES[k] for k in need)]
        if gets:
            lines.append(_('It downloads, from their makers, and checks before running:') + '\n• ' + '\n• '.join(gets))
        lines += streamsetup.plan_notes(st)
        lines.append(_('Windows asks once for permission (press Yes).'))
        if not streamsetup.exe_path():
            lines.append(_('(Running from the source: Sunshine\'s ACR Daily app is left as it is.)'))
        if not messagebox.askyesno('ACR Daily', '\n\n'.join(lines) + '\n\n' + _('Go?')):
            return
        streamsetup.start(self, self._phone_setup_draw)
        self.root.after(300, self._phone_setup_draw)

    def _phone_show_login(self):
        """The login ACR Daily made for Sunshine, for Sunshine's own page (never needed for the phone). Only here, in
        the window on the desktop: never on the game's pages or the phone's."""
        from . import phonelink
        login = phonelink.sunshine_login(self.s)
        if not login:
            messagebox.showinfo('ACR Daily', _("ACR Daily hasn't made Sunshine's login yet: SET UP WHAT IS MISSING makes "
                                               "it."))
            return
        messagebox.showinfo('ACR Daily', _("Sunshine's page on this PC: %s\n\nUser name: %s\nPassword: %s\n\nACR Daily "
                                           "pairs your phone with it; you never need to type it.")
                            % (phonelink.SUNSHINE, login[0], login[1]))

    def _set_panel(self, col, title):
        """A panel of the page: its title spaced out, a hairline after it (as the status box)."""
        c = _c()
        p = tk.Frame(col, bg=c.PANEL, highlightthickness=1, highlightbackground=c.LINE)
        p.pack(fill='x', pady=(0, 10))
        head = tk.Frame(p, bg=c.PANEL)
        head.pack(fill='x', padx=14, pady=(12, 4))
        self._k(head, title, bg=c.PANEL).pack(side='left')
        tk.Frame(head, bg=c.LINE2, height=1).pack(side='left', fill='x', expand=True, padx=(10, 0))
        return p

    def _set_row(self, panel, title, text, control):
        """A setting: its name and what it does on the left, its control (control(parent) makes it) on the right.
        -> (the name's label, the control)."""
        c = _c()
        row = tk.Frame(panel, bg=c.PANEL)
        row.pack(fill='x', padx=14, pady=(6, 8))
        made = control(row) if control else None
        if isinstance(made, tk.Widget) and not made.winfo_manager():
            made.pack(side='right', anchor='n', pady=(2, 0))
        body = tk.Frame(row, bg=c.PANEL)
        body.pack(side='left', fill='x', expand=True)
        name = self._lbl(body, title, font=(c.FONT_C, 13), fg=c.WHITE, bg=c.PANEL)
        name.pack(anchor='w')
        if text:
            words = self._lbl(body, text, font=(c.FONT, 9), fg=c.FG2, bg=c.PANEL, wraplength=self._text_w)
            words.pack(anchor='w', pady=(1, 0))
            # wrapped in the room its control leaves (a wide button: fewer words a line)
            room = lambda e: words.configure(wraplength=max(120, e.width - (made.winfo_reqwidth() + 16 if made else 6)))
            row.bind('<Configure>', room)
        return name, made

    def _size_buttons(self, parent):
        """− 100 % +: the displays' size in the game (ingamehud.panels' scale)."""
        c = _c()
        f = tk.Frame(parent, bg=c.PANEL)
        self._btn(f, '−', lambda: self.overlay.resize(1 / 1.15), surface=c.PANEL).pack(side='left')
        self.size_l = tk.Label(f, text='', bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 12), width=6)
        self.size_l.pack(side='left')
        self._btn(f, '+', lambda: self.overlay.resize(1.15), surface=c.PANEL).pack(side='left')
        return f

    def _ingame_controls(self, parent):
        """The displays in the game (ingamehud.py): their place (by the game's timer / top / bottom). (Always drawn by
        the game: app.IN_GAME, no switch.)"""
        c = _c()
        f = tk.Frame(parent, bg=c.PANEL)
        self.place_bs = {}
        for key, text in reversed((('dock', _('BY THE TIMER')), ('top', _('TOP')), ('bottom', _('BOTTOM')))):
            b = self._btn(f, text, lambda k=key: self.set_ingame_place(k), surface=c.PANEL)
            b.pack(side='right', anchor='n', padx=(0, 6 if key != 'bottom' else 0))
            self.place_bs[key] = b
        self._overlay_buttons()
        return f

    def _key_pickers(self, parent):
        """The in-game cards' keys (app.set_ingame_key): DRIVE / COMMENT / CLOSE, each a drop-down of F1 to F12; a key
        another button had goes to that one (they swap)."""
        from .nextcard import GAME_KEYS
        c = _c()
        f = tk.Frame(parent, bg=c.PANEL)
        keys = self.ingame_keys()
        self.key_vars = {}
        for action, text in (('drive', _('DRIVE')), ('comment', _('COMMENT')), ('close', _('CLOSE'))):
            tk.Label(f, text=text, bg=c.PANEL, fg=c.FG2, font=(c.FONT_C, 10)).pack(side='left', padx=(10, 4))
            var = tk.StringVar(f, value=keys[action])
            box = ttk.Combobox(f, textvariable=var, values=list(GAME_KEYS), state='readonly', width=4, font=(c.FONT, 10))
            box.pack(side='left')

            def picked(_e=None, a=action, v=var, b=box):
                b.selection_clear()
                self.set_ingame_key(a, v.get())
            box.bind('<<ComboboxSelected>>', picked)
            self.key_vars[action] = var
        return f

    def _ghost_controls(self, parent):
        """Ghost cars (ghostui.py): its set-up, and on / off."""
        c = _c()
        f = tk.Frame(parent, bg=c.PANEL)
        self._switch(f, self.ghost_cars_on, self.toggle_ghosts).pack(side='right', anchor='n', pady=(2, 0))
        self._btn(f, _('SET UP'), self.open_ghost_setup, surface=c.PANEL).pack(side='right', anchor='n', padx=(0, 10))
        return f

    # -------------------------------------------------------------- switches
    def _switch(self, parent, get, toggle):
        """A switch as AUTO's (app.py _draw_switch): red with the knob on the right while get() is true; a click
        toggles it and the knob slides across."""
        c = _c()
        k = self.root.winfo_fpixels('1i') / 96
        w, h = round(c.App.AUTO_SW[0] * k), round(c.App.AUTO_SW[1] * k)
        cv = tk.Canvas(parent, width=w, height=h, bg=parent.cget('bg'), highlightthickness=0, cursor='hand2')

        def click(_e):
            toggle()
            self._slide_switch(cv, get())
        cv.bind('<Button-1>', click)
        cv.bind('<Enter>', lambda _e: self._draw_switch(cv, get(), hover=True))
        cv.bind('<Leave>', lambda _e: self._draw_switch(cv, get()))
        self._switches.append((cv, get))
        self._draw_switch(cv, get())
        return cv

    def _draw_switches(self):
        for cv, get in self._switches:
            if cv.winfo_exists():
                self._draw_switch(cv, get())
