"""The launcher (0.2): with ACR DAILY inside the game (ingameapp.py), the app's window is only a small one: a picture of
today's rally, who you are (or SIGN IN WITH STEAM), PLAY, WHAT'S NEW and an update when there is one (its settings are in the game's SETTINGS).
DOWNLOADS: the download manager (downloads.py), in the place of COMMUNITY and LICENCES (the user, 16 Dec 2026).
ACR LAUNCHER: that program opened, whose mods are in this app's pool too (acrlauncher.py).
PLAY starts the game (or brings it to the front); ACR DAILY is then a tile on the game's MULTIPLAYER page, where all
the rest is (the user, 21 Nov 2026: "minimalistic: sign in, what's new and play, and some small settings").

It sits over the app's window (placed over everything in it) and makes the window small; the in-game pages' few
desktop-only things (a file to pick) put it away for a moment (hide)."""
import ctypes
import re
import tkinter as tk

from . import ghostui, proton, saveslot
from .i18n import _, n_

BG, PANEL, LINE2 = '#0A0A0B', '#141417', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD = '#E30613', '#30D158'
SIZE = (520, 680)               # (with the supporters' card: supporters.py)
PIC_H = 198                     # (the ACR DAILY banner, 1640 x 624, at the launcher's width)
EVERY_MS = 1500
DL_EVERY_MS = 500               # (DOWNLOADS' page drawn again)


# (Linux, proton.py: the game can't start while the app is open)
LINUX_PLAY = _('Starting the game… ACR Daily closes now and opens again with the game. If the game does not start, press PLAY '
               'in Steam.')
LINUX_HINT = _('Linux: start the game with PLAY here. To start it from Steam, close ACR Daily first: it opens with the game.')


class Bar(tk.Canvas):
    """How far something is, with a light running along it while it goes on: a build stands at one figure for half a minute,
    and looked stuck (the user, 15 Dec 2026: "add some progress bar or sth so its clear that its not stuck")."""
    STEP_MS = 60

    def __init__(self, parent, h=8):
        # (width 1: it fills what it is packed in, and asks no width of its own. A canvas asks for Tk's default, about
        # 380 px: a DOWNLOADS › LIVERIES card in the queue grew to it and pushed the next one out of the window, #155)
        super().__init__(parent, height=h, width=1, bg=LINE2, highlightthickness=0, bd=0)
        self.h, self.frac, self.at, self._on = h, None, 0.0, False
        self.still = False                           # (one in line: an empty bar, no light)

    def set(self, frac):
        self.frac = frac
        if frac is not None and not self._on:
            self._on = True
            self._go()

    def _go(self):
        try:
            if self.frac is None or not self.winfo_exists():
                self._on = False
                return
            w = max(1, self.winfo_width())
            self.at = (self.at + 0.02) % 1.3
            self.delete('all')
            self.create_rectangle(0, 0, round(w * self.frac), self.h, fill=GOOD, width=0)
            x = (self.at - 0.15) * w
            if not self.still:
                self.create_rectangle(x, 0, x + w * 0.12, self.h, fill='#8BE8A4' if x < w * self.frac else '#4A4A52', width=0)
            self.after(self.STEP_MS, self._go)
        except tk.TclError:                          # (the page put away)
            self._on = False


def launcher_logo(widget, px=18):
    """ACR Launcher's own icon for a button (acrlauncher.icon), `px` pixels at 100 % scaling; None while it isn't on this PC."""
    from . import acrlauncher
    try:
        pic = acrlauncher.icon(round(px * widget.winfo_fpixels('1i') / 96))
        if pic is None:
            return None
        from PIL import ImageTk
        return ImageTk.PhotoImage(pic, master=widget)
    except Exception:                                    # (a picture is never worth the window)
        return None


def launcher_name(frac=None):
    """Its button's name, and how far its setup is on its way."""
    return 'ACR LAUNCHER' if frac is None else 'ACR LAUNCHER  %d %%' % (100 * frac)


class Launcher:
    def __init__(self, app):
        self.app = app
        self.f = None
        self.on = False
        self._geom = None
        self._loop = False            # (its look kept up to date while it is on)
        self._pic_key = None
        self._pic = None              # (the PhotoImage kept: Tk drops one nobody holds)
        self.dl = None                # DOWNLOADS' page over the launcher
        self._dl_filter = self._dl_cars = None      # its TRACKS' and CARS' filters, kept while the app runs (trackfilter.py)
        if getattr(app, 'downloads', None) is None:
            from .downloads import Downloads
            app.downloads = Downloads(app)

    # ---- on and off
    def show(self):
        a = self.app
        if self.f is None:
            self._build()
        if not self.on:
            self._geom = a.root.geometry()
            self._min = a.root.minsize()
            self._zoomed = a.root.state() == 'zoomed'
        self.on = True
        self.f.place(x=0, y=0, relwidth=1, relheight=1)
        self.f.lift()
        if getattr(a, '_gate', None) is not None:          # (the window's own sign-in screen: the launcher has its own)
            try:
                a._hide_gate()
            except Exception:
                pass
        if self._zoomed:
            a.root.state('normal')
        self._fit()
        if a.root.state() == 'withdrawn':                   # (the app's start: on the screen only now, as the launcher)
            a.root.deiconify()
            a.root.update_idletasks()
        # (the app puts its saved size back as it starts: the launcher's size set again once that is done)
        for ms in (600, 1500):
            a.root.after(ms, lambda: self.on and self._fit())
        a.root.bind('<Return>', lambda _e: self.on and self.play_click())
        if not self._loop:
            self._loop = True
            self._refresh()
        self.bar.roll()                                     # (it stops while the launcher is put away)

    def hide(self):
        """The whole window back, its size as it was (a desktop-only thing from the in-game pages)."""
        if not self.on:
            return
        self.close_downloads()
        self.on = False
        self.f.place_forget()
        r = self.app.root
        if getattr(self, '_min', None):
            r.minsize(*self._min)
        if self._geom:
            k = r.winfo_fpixels('1i') / 96
            mw, mh = round(960 * k), round(720 * k)
            m = re.match(r'^(\d+)x(\d+)(.*)$', self._geom)
            if m and (int(m.group(1)) < mw or int(m.group(2)) < mh):
                r.geometry('%dx%d%s' % (max(int(m.group(1)), mw), max(int(m.group(2)), mh), m.group(3)))
            else:
                r.geometry(self._geom)
        if getattr(self, '_zoomed', False):
            r.state('zoomed')

    def open_legacy(self):
        """LEGACY MENU: the app's whole window, as the launcher's COMMUNITY opened it before 0.2.19 (6d09b2cd put
        DOWNLOADS in its place): HOME, DAILIES, TIME TRIAL, COMPETITIONS and COMMUNITY browsed and DRIVE started from
        the desktop, the game not needed first (a player, 18 Dec 2026: the in-game menu's RANKED had trouble in Japanese,
        the desktop's DRIVE still worked). Its header's LAUNCHER comes back here (tabsui)."""
        self.hide()
        a = self.app
        try:
            a.open_home()
        except Exception:
            pass
        to_front = getattr(a, 'to_front', None)
        if to_front:
            to_front()

    # ---- the window
    def _fonts(self):
        try:
            from . import app as app_mod
            return app_mod.FONT, app_mod.FONT_C
        except Exception:
            return 'Segoe UI', 'Segoe UI'

    def _button(self, parent, text, cmd, primary=False, size=11):
        font, cond = self._fonts()
        bg, fg = (WHITE, BG) if primary else (BG, SOFT)
        b = tk.Label(parent, text=text, bg=bg, fg=fg, font=(cond, size), padx=14, pady=5, cursor='hand2',
                     highlightthickness=0 if primary else 1, highlightbackground=LINE2)
        b.bind('<Button-1>', lambda _e: cmd())
        b.bind('<Enter>', lambda _e: b.configure(bg=ACC, fg=WHITE))
        b.bind('<Leave>', lambda _e: b.configure(bg=bg, fg=fg))
        return b

    def _build(self):
        a = self.app
        font, cond = self._fonts()
        f = self.f = tk.Frame(a.root, bg=BG)
        # ACR DAILY's banner
        self.cv = tk.Canvas(f, bg=BG, highlightthickness=0, height=PIC_H)
        self.cv.pack(fill='x')
        self.cv.bind('<Configure>', lambda _e: self._draw_picture())
        body = tk.Frame(f, bg=BG)
        body.pack(fill='both', expand=True, padx=28)
        # who you are, or the Steam button
        acct = tk.Frame(body, bg=BG)
        acct.pack(fill='x', pady=(18, 0))
        # (the flag and the team with the name: the user, 22 Nov 2026 "next to the nickname and credits, also show
        # flag and team")
        self.flag = tk.Label(acct, bg=BG, bd=0)             # (packed once known: _show_flag, _show_team)
        self.team = tk.Label(acct, text='', bg=BG, fg=WHITE, font=(cond, 11), padx=6, pady=0)
        self.who = tk.Label(acct, text='', bg=BG, fg=WHITE, font=(cond, 15), anchor='w')
        self.who.pack(side='left')
        self.coins = tk.Label(acct, text='', bg=BG, fg=MUTED, font=(font, 10), anchor='w')
        self.coins.pack(side='left', padx=(10, 0))
        self._flag_key, self._flag_pic = None, None
        self.signin = self._button(acct, _('SIGN IN WITH STEAM'), self.sign_in, primary=True)

        self.play = tk.Label(body, text=_('PLAY'), bg=WHITE, fg=BG, font=(cond, 30), cursor='hand2', pady=14)
        self.play.pack(fill='x', pady=(16, 8))
        self.play.bind('<Button-1>', lambda _e: self.play_click())
        self.play.bind('<Enter>', lambda _e: self.play.configure(bg=ACC, fg=WHITE))
        self.play.bind('<Leave>', lambda _e: self.play.configure(bg=WHITE, fg=BG))
        self.state = tk.Label(body, text='', bg=BG, fg=MUTED, font=(font, 10), wraplength=SIZE[0] - 56, justify='left',
                              anchor='w')
        self.state.pack(fill='x')
        self.state_bar = Bar(body)                   # (a licence being made, the page put away: _refresh)

        # how to get to it in the game (the user, 22 Nov 2026: the steps, numbered)
        steps = tk.Frame(body, bg=BG)
        steps.pack(fill='x', pady=(14, 0))
        # LEGACY MENU: the app's whole window as before 0.2.19 (open_legacy), beside the steps: the row of buttons at the
        # foot is full in French already, and a line more doesn't fit 680 px while an update is offered
        self.legacy = self._button(steps, _('LEGACY MENU'), self.open_legacy, size=10)
        self.legacy.pack(side='right', anchor='s', pady=(0, 3))
        for k, words in enumerate((_('Press PLAY to start the game.'), _('In its main menu, go to MULTIPLAYER.'),
                                   _('Press the ACR DAILY tile.')), start=1):
            line = tk.Frame(steps, bg=BG)
            line.pack(fill='x', pady=(0, 3))
            tk.Label(line, text=str(k), bg=ACC, fg=WHITE, font=(cond, 10), width=2).pack(side='left')
            tk.Label(line, text=words, bg=BG, fg=SOFT, font=(font, 10), anchor='w').pack(side='left', padx=(8, 0))

        # an update, when there is one, and ACR LAUNCHER (the user, 26 Dec 2026: "in the app, not in game, design a button to open ACR
        # LAUNCHER directly"), one line for the two: 680 px have no room for a line each
        doors = tk.Frame(body, bg=BG)
        doors.pack(fill='x', pady=(10, 0))
        self.upd = self._button(doors, '', self.update, primary=True)
        self.mods = self._mods_card(doors)
        self.mods.pack(side='right', fill='both', expand=True)

        low = tk.Frame(f, bg=BG)
        low.pack(side='bottom', fill='x', padx=28, pady=(0, 18))
        self._button(low, _("WHAT'S NEW"), self.whats_new).pack(side='left')
        self.dl_button = self._button(low, _('DOWNLOADS'), self.open_downloads)
        self.dl_button.pack(side='left', padx=(8, 0))
        # which version this is (the user, 27 Nov 2026: "launcher should specify what version this is")
        from . import __version__
        self.version = tk.Label(low, text='v' + __version__, bg=BG, fg=MUTED, font=(font, 10))
        self.version.pack(side='right')
        # LIVE NOW: how many ACR Daily apps are open (app.poll_presence); packed once the server has said
        self.live = tk.Frame(low, bg=BG)
        tk.Label(self.live, text='●', bg=BG, fg=GOOD, font=(font, 8)).pack(side='left', padx=(0, 5))
        self.live_l = tk.Label(self.live, text='', bg=BG, fg=FG2, font=(cond, 10))
        self.live_l.pack(side='left')
        # the supporters on Buy Me a Coffee rolling by, with SUPPORT (supporters.py), over those buttons
        from .supporters import SupportBar
        self.bar = SupportBar(f, a, font, cond, is_on=lambda: self.on)
        self.bar.f.pack(side='bottom', fill='x', padx=28, pady=(0, 16))

    def _mods_card(self, parent):
        """ACR LAUNCHER: that program opened (acrlauncher.py), with what it is to this app in a few words (left out beside an update).
        Its name is the same in every language; the arrow: it leads out of here."""
        font, cond = self._fonts()
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE2, cursor='hand2')
        logo = self.mods_logo = tk.Label(f, bg=PANEL, bd=0, padx=0, pady=0)   # (its icon, once it is on this PC: _show_mods_logo)
        name = self.mods_name = tk.Label(f, text='ACR LAUNCHER', bg=PANEL, fg=WHITE, font=(cond, 11), padx=0, pady=5)
        name.pack(side='left', padx=(14, 0))
        arrow = tk.Label(f, text='\u2197', bg=PANEL, fg=FG2, font=(font, 11), padx=0, pady=5)
        arrow.pack(side='right', padx=(10, 14))
        said = self.mods_said = tk.Label(f, text=_('Its tracks and cars can be driven here'), bg=PANEL, fg=FG2, font=(font, 10), padx=0, pady=5,
                                         anchor='w')
        said.pack(side='left', padx=(12, 0))

        bar = self.mods_bar = Bar(f, h=3)                # (its setup on its way: mods_progress)

        def look(bg, *fgs):
            f.configure(bg=bg, highlightbackground=ACC if bg == ACC else LINE2)
            for w, fg in zip((name, arrow, said), fgs):
                w.configure(bg=bg, fg=fg)
            logo.configure(bg=bg)
        # (the pointer over the words inside it is still over it)
        f.bind('<Enter>', lambda _e: look(ACC, WHITE, WHITE, WHITE))
        f.bind('<Leave>', lambda e: None if f.winfo_containing(e.x_root, e.y_root) in (f, logo, name, arrow, said, bar) else look(PANEL, WHITE, FG2, FG2))
        for w in (f, logo, name, arrow, said, bar):
            w.bind('<Button-1>', lambda _e: self.app.launcher_open())
        self._show_mods_logo()
        # (put on this PC meanwhile: its icon is there as this window is in front again)
        self.app.root.bind('<FocusIn>', lambda _e: self._show_mods_logo() if self.on and not self.mods_logo.image else None, add='+')
        return f

    def _show_mods_logo(self):
        """ACR Launcher's icon before its name, read from its program (acrlauncher.icon); its name alone while it isn't on this PC."""
        pic = launcher_logo(self.app.root)
        self.mods_logo.configure(image=pic or '')
        self.mods_logo.image = pic                       # (tkinter keeps no picture by itself)
        if pic and not self.mods_logo.winfo_manager():
            self.mods_logo.pack(side='left', padx=(10, 0), before=self.mods_name)
        elif not pic:
            self.mods_logo.pack_forget()
        self.mods_name.pack_configure(padx=(7 if pic else 14, 0))

    def mods_progress(self, frac):
        """ACR Launcher's setup is being downloaded (frac: how far; None: not, or not any more), on its card and on DOWNLOADS' button."""
        if self.f is not None:
            self.mods_name.configure(text=launcher_name(frac))
            self.mods_said.configure(text=_('Its tracks and cars can be driven here') if frac is None else _('Downloading its setup…'))
            self.mods_bar.set(frac)
            if frac is None:
                self.mods_bar.place_forget()
            else:
                self.mods_bar.place(relx=0, rely=1, relwidth=1, anchor='sw')
        if self.dl is not None:
            self.dl.launcher_progress(frac)

    def _offer(self, version):
        """UPDATE TO <version> at the left of ACR LAUNCHER, or gone again (None)."""
        if version:
            self.upd.configure(text=_('UPDATE TO %s') % version)
            if not self.upd.winfo_manager():
                self.mods_said.pack_forget()
                self.mods.pack_configure(expand=False)
                self.upd.pack(side='left', fill='both', expand=True, padx=(0, 8))
        elif self.upd.winfo_manager():
            self.upd.pack_forget()
            self.mods.pack_configure(expand=True)
            self.mods_said.pack(side='left', padx=(12, 0))

    def _draw_picture(self):
        """ACR DAILY's banner across the top (the user, 22 Nov 2026: "just put the banner of ACR DAILY, your daily
        competitive portal")."""
        cv = self.cv
        w = max(1, cv.winfo_width())
        if self._pic_key != w:
            try:
                import os
                from PIL import Image, ImageTk
                src = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'photos', 'banner.webp'))
                h = round(src.height * w / src.width)
                self._pic = ImageTk.PhotoImage(src.convert('RGB').resize((w, h), Image.LANCZOS))
                cv.configure(height=h)
                self._pic_key = w
            except Exception:
                self._pic = None
        cv.delete('all')
        if self._pic is not None:
            cv.create_image(0, 0, image=self._pic, anchor='nw')

    def _refresh(self):
        if not self.on or self.f is None:
            self._loop = False
            return
        a = self.app
        try:
            running = saveslot.game_running()
        except Exception:
            running = False
        signed = bool(a.s.get('token'))
        if signed:
            self.signin.pack_forget()
            drv = getattr(a, 'driver', None) or {}
            self.who.configure(text=drv.get('name') or a.s.get('name') or '')
            bal = (getattr(a, 'credits', None) or {}).get('balance')
            self.coins.configure(text=(_('%d credits') % bal) if bal is not None else '')
            self._show_flag(drv.get('country') or '' if drv else None)
            self._show_team((drv.get('look') or {}).get('tag'))
        else:
            self.who.configure(text='')
            self.coins.configure(text='')
            self._show_flag(None)
            self._show_team(None)
            if not self.signin.winfo_ismapped():
                self.signin.pack(side='left')
        self.play.configure(text=_('TO THE GAME') if running else _('PLAY'))
        busy = getattr(a, 'update_busy', '') or next(iter((getattr(a, '_community_busy', None) or {}).values()), '')
        if not busy and getattr(a, '_community_closing', False):
            try:
                busy = a.sub_l.cget('text')
            except Exception:
                busy = ''
        lc = getattr(a, 'licences', None)
        far = None
        if not busy and lc is not None and lc.batching():   # (a licence being made, whichever page started it)
            busy, far = lc.batch_status(), lc.batch_fraction()
        going = a.downloads.current()
        if going is not None:                               # (the same as DOWNLOADS' foot)
            name, words, far, more = going
            busy, far = name + '  ·  ' + words + ('  (+%d)' % more if more else ''), far or 0.0
        self._show_bar(self.state_bar, far, after=self.state, pady=(6, 0))
        n = a.downloads.updates()
        self.dl_button.configure(text=_('DOWNLOADS') + ('  (%s)' % (n_('%d update', '%d updates', n) % n) if n else ''))
        if not (proton.SESSION is not None and proton.SESSION.leaving):     # (Linux: PLAY's words until it closes)
            self.state.configure(text=busy or (_('Sign in to use ACR DAILY in the game.') if not signed else
                                               LINUX_HINT if proton.is_wine() and not running else ''))
        info = getattr(a, 'update_info', None)
        self._offer((info.get('version') or '?') if info and not busy else None)
        live = getattr(a, 'presence_n', 0)
        if live:
            self.live_l.configure(text=_('%d LIVE NOW') % live)
            if not self.live.winfo_manager():
                self.live.pack(side='right', padx=(0, 14))      # (left of the version)
        elif self.live.winfo_manager():
            self.live.pack_forget()
        a.root.after(EVERY_MS, self._refresh)

    def _show_flag(self, code):
        """The driver's flag before their name (ig_ranked.flag_png: fetched once; '': the "?"), none while signed out."""
        path = None
        if code is not None:
            try:
                from .ig_ranked import flag_png
                path = flag_png(code)
            except Exception:
                path = None
        if path == self._flag_key:
            return
        self._flag_key = path
        if path:
            try:
                from PIL import Image, ImageTk
                k = self.app.root.winfo_fpixels('1i') / 96
                self._flag_pic = ImageTk.PhotoImage(Image.open(path).convert('RGB').resize((round(27 * k), round(18 * k)),
                                                                                         Image.LANCZOS))
                self.flag.configure(image=self._flag_pic)
                if not self.flag.winfo_ismapped():
                    self.flag.pack(side='left', padx=(0, 8),
                                   before=self.team if self.team.winfo_ismapped() else self.who)
                return
            except Exception:
                self._flag_key = None
        self.flag.configure(image='')
        if self.flag.winfo_ismapped():
            self.flag.pack_forget()

    def _show_team(self, tag):
        """The driver's team tag (its colour behind it) before their name, none when they have no team."""
        text = ''
        if tag and tag.get('text'):
            try:
                from . import tmtext
                text = tmtext.plain(str(tag['text'])).strip()[:8].upper()
            except Exception:
                text = str(tag['text'])[:8].upper()
        if text:
            from .ig_watch import tag_colours
            bg, fg = tag_colours(tag)
            self.team.configure(text=text, bg='#' + bg, fg='#' + fg)   # (white words on a white team: unreadable)
            if not self.team.winfo_ismapped():
                self.team.pack(side='left', padx=(0, 8), before=self.who)
        elif self.team.winfo_ismapped():
            self.team.pack_forget()

    @staticmethod
    def _show_bar(bar, frac, **pack):
        bar.set(frac)
        if frac is None:
            if bar.winfo_manager():
                bar.pack_forget()
        elif not bar.winfo_manager():
            bar.pack(fill='x', **pack)

    # ---- DOWNLOADS: everything downloaded or made on this PC (downloads.py), over the launcher, the window wider for it
    def open_downloads(self, tab=None):
        """tab: the one to show (GET IT IN THE APP, from the in-game pages), else the last one."""
        if tab:
            self._dl_tab = tab
            mine = {'tracks': self._dl_filter, 'cars': self._dl_cars}.get(tab)
            if mine:                                         # (sent here for a track: none hidden by an earlier filter)
                from . import trackfilter
                mine.update(trackfilter.state())
        if self.dl is not None:
            if tab and (self.dl.tab != tab or tab == 'tracks'):
                self.dl.show(tab)
            return
        a = self.app
        from .downloads import DownloadsPage
        lc = getattr(a, 'licences', None)
        if lc is not None:
            lc.refresh()
        if a.liveries_data is None or a.community_data is None:
            a.refresh_community()
        self.dl = DownloadsPage(self, self.f)
        self.dl.f.place(x=0, y=0, relwidth=1, relheight=1)
        self._fit()
        self._refresh_downloads()

    def close_downloads(self):
        if self.dl is not None:
            self.dl.f.destroy()
        self.dl = None
        if self.on:
            self._fit()

    def _refresh_downloads(self):
        if self.dl is None or not self.on:
            return
        self.app.look_mods()                                 # (one I sent in on the website a moment ago: communityui.py)
        self.dl.draw()
        self.app.root.after(DL_EVERY_MS, self._refresh_downloads)

    def _fit(self):
        """The window as big as what is on it."""
        from .downloads import SIZE as wide
        r = self.app.root
        k = r.winfo_fpixels('1i') / 96                       # (the screen's scale: 150 % is 1.5)
        w, h = (round(x * k) for x in (wide if self.dl is not None else SIZE))
        r.minsize(w, h)
        r.geometry('%dx%d' % (w, h))

    # ---- what it does
    def play_click(self):
        if saveslot.game_running():
            h = ghostui.find_game_window()
            if h:
                try:
                    ctypes.windll.user32.ShowWindow(h, 9)          # SW_RESTORE
                    ctypes.windll.user32.SetForegroundWindow(h)
                except Exception:
                    pass
            return
        saveslot.launch_game()
        self.state.configure(text=LINUX_PLAY if proton.is_wine() else _('Starting the game…'))

    def sign_in(self):
        try:
            self.app.sign_in()
        except Exception:
            pass

    def whats_new(self):
        from . import whatsnew
        whatsnew.reopen(self.app)

    def update(self):
        try:
            self.app.do_update()
        except Exception:
            pass
