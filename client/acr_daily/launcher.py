"""The launcher (0.2): with ACR DAILY inside the game (ingameapp.py), the app's window is only a small one: a picture of
today's rally, who you are (or SIGN IN WITH STEAM), PLAY, WHAT'S NEW and an update when there is one (its settings are in the game's SETTINGS).
LICENCES: a licence's stages made here, the game not running (the user, 15 Dec 2026: "can someone build stages without being
in game at least?").
PLAY starts the game (or brings it to the front); ACR DAILY is then a tile on the game's MULTIPLAYER page, where all
the rest is (the user, 21 Nov 2026: "minimalistic: sign in, what's new and play, and some small settings").

It sits over the app's window (placed over everything in it) and makes the window small; the in-game pages' few
desktop-only things (a file to pick) put it away for a moment (hide)."""
import ctypes
import re
import tkinter as tk

from . import ghostui, saveslot
from .i18n import _

BG, PANEL, LINE2 = '#0A0A0B', '#141417', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD = '#E30613', '#30D158'
SIZE = (520, 680)               # (with the supporters' card: supporters.py)
PIC_H = 198                     # (the ACR DAILY banner, 1640 x 624, at the launcher's width)
EVERY_MS = 1500


class Bar(tk.Canvas):
    """How far something is, with a light running along it while it goes on: a build stands at one figure for half a minute,
    and looked stuck (the user, 15 Dec 2026: "add some progress bar or sth so its clear that its not stuck")."""
    STEP_MS = 60

    def __init__(self, parent, h=8):
        super().__init__(parent, height=h, bg=LINE2, highlightthickness=0, bd=0)
        self.h, self.frac, self.at, self._on = h, None, 0.0, False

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
            self.create_rectangle(x, 0, x + w * 0.12, self.h, fill='#8BE8A4' if x < w * self.frac else '#4A4A52', width=0)
            self.after(self.STEP_MS, self._go)
        except tk.TclError:                          # (the page put away)
            self._on = False


class Launcher:
    def __init__(self, app):
        self.app = app
        self.f = None
        self.on = False
        self._geom = None
        self._loop = False            # (its look kept up to date while it is on)
        self._pic_key = None
        self._pic = None              # (the PhotoImage kept: Tk drops one nobody holds)
        self.lic = None               # LICENCES' page over the launcher, its rows: licence id -> its labels
        self._lic_rows = {}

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
        k = a.root.winfo_fpixels('1i') / 96                  # (the screen's scale: 150 % is 1.5)
        w, h = round(SIZE[0] * k), round(SIZE[1] * k)
        a.root.minsize(w, h)
        a.root.geometry('%dx%d' % (w, h))
        if a.root.state() == 'withdrawn':                   # (the app's start: on the screen only now, as the launcher)
            a.root.deiconify()
            a.root.update_idletasks()
        # (the app puts its saved size back as it starts: the launcher's size set again once that is done)
        for ms in (600, 1500):
            a.root.after(ms, lambda: self.on and a.root.geometry('%dx%d' % (w, h)))
        a.root.bind('<Return>', lambda _e: self.on and self.play_click())
        if not self._loop:
            self._loop = True
            self._refresh()
        self.bar.roll()                                     # (it stops while the launcher is put away)

    def hide(self):
        """The whole window back, its size as it was (a desktop-only thing from the in-game pages)."""
        if not self.on:
            return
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
        for k, words in enumerate((_('Press PLAY to start the game.'), _('In its main menu, go to MULTIPLAYER.'),
                                   _('Press the ACR DAILY tile.')), start=1):
            line = tk.Frame(steps, bg=BG)
            line.pack(fill='x', pady=(0, 3))
            tk.Label(line, text=str(k), bg=ACC, fg=WHITE, font=(cond, 10), width=2).pack(side='left')
            tk.Label(line, text=words, bg=BG, fg=SOFT, font=(font, 10), anchor='w').pack(side='left', padx=(8, 0))

        # an update, when there is one: a line of its own (beside the buttons below it has no room in every language)
        self.upd = self._button(body, '', self.update, primary=True)

        low = tk.Frame(f, bg=BG)
        low.pack(side='bottom', fill='x', padx=28, pady=(0, 18))
        self._button(low, _("WHAT'S NEW"), self.whats_new).pack(side='left')
        self._button(low, _('COMMUNITY'), self.open_community).pack(side='left', padx=(8, 0))
        self._button(low, _('LICENCES'), self.open_licences).pack(side='left', padx=(8, 0))
        # which version this is (the user, 27 Nov 2026: "launcher should specify what version this is")
        from . import __version__
        self.version = tk.Label(low, text='v' + __version__, bg=BG, fg=MUTED, font=(font, 10))
        self.version.pack(side='right')
        # the supporters on Buy Me a Coffee rolling by, with SUPPORT (supporters.py), over those buttons
        from .supporters import SupportBar
        self.bar = SupportBar(f, a, font, cond, is_on=lambda: self.on)
        self.bar.f.pack(side='bottom', fill='x', padx=28, pady=(0, 16))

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
            self._show_flag(drv.get('country'))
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
        self._show_bar(self.state_bar, far, after=self.state, pady=(6, 0))
        if self.lic is not None:
            self._draw_licences()
        self.state.configure(text=busy or (_('Sign in to use ACR DAILY in the game.') if not signed else ''))
        info = getattr(a, 'update_info', None)
        if info and not busy:
            self.upd.configure(text=_('UPDATE TO %s') % info.get('version', ''))
            if not self.upd.winfo_ismapped():
                self.upd.pack(fill='x', pady=(8, 0))
        elif self.upd.winfo_ismapped():
            self.upd.pack_forget()
        a.root.after(EVERY_MS, self._refresh)

    def _show_flag(self, code):
        """The driver's flag before their name (ig_ranked.flag_png: fetched once), none when not set."""
        path = None
        if code:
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

    # ---- LICENCES: every stage of a licence made and put into the game (licences.build_all), the game not needed
    def open_licences(self):
        lc = getattr(self.app, 'licences', None)
        if lc is None or self.lic is not None:
            return
        lc.refresh(force=lc.data is None)
        font, cond = self._fonts()
        p = self.lic = tk.Frame(self.f, bg=BG)
        p.place(x=0, y=0, relwidth=1, relheight=1)
        top = tk.Frame(p, bg=BG)
        top.pack(fill='x', padx=28, pady=(22, 0))
        tk.Label(top, text=_('LICENCES'), bg=BG, fg=WHITE, font=(cond, 24)).pack(side='left')
        self._button(top, _('BACK'), self.close_licences).pack(side='right')
        tk.Label(p, text=_("The game doesn't need to run for this."), bg=BG, fg=FG2, font=(font, 10), anchor='w',
                 wraplength=SIZE[0] - 56, justify='left').pack(fill='x', padx=28, pady=(8, 12))
        self._lic_box = tk.Frame(p, bg=BG)
        self._lic_box.pack(fill='x', padx=28)
        self._lic_say = tk.Label(p, text='', bg=BG, fg=SOFT, font=(font, 10), anchor='w', justify='left',
                                 wraplength=SIZE[0] - 56)
        self._lic_say.pack(fill='x', padx=28, pady=(10, 0))
        self._lic_bar = Bar(p)
        self._draw_licences()

    @staticmethod
    def _show_bar(bar, frac, **pack):
        bar.set(frac)
        if frac is None:
            if bar.winfo_manager():
                bar.pack_forget()
        elif not bar.winfo_manager():
            bar.pack(fill='x', **pack)

    def close_licences(self):
        if self.lic is not None:
            self.lic.destroy()
        self.lic, self._lic_rows = None, {}

    def _draw_licences(self):
        """The page as it is now: each licence, how many of its stages are made here, its button."""
        lc = self.app.licences
        lc.refresh()
        lics = (lc.data or {}).get('licences') or []
        font, cond = self._fonts()
        for x in lics:
            row = self._lic_rows.get(x['id'])
            if row is None:
                box = tk.Frame(self._lic_box, bg=PANEL)
                box.pack(fill='x', pady=(0, 8))
                words = tk.Frame(box, bg=PANEL)
                words.pack(side='left', padx=14, pady=10)
                tk.Label(words, text=(x.get('name') or '').upper(), bg=PANEL, fg=WHITE, font=(cond, 14), anchor='w').pack(anchor='w')
                count = tk.Label(words, text='', bg=PANEL, fg=FG2, font=(font, 9), anchor='w')
                count.pack(anchor='w')
                button = self._button(box, '', lambda i=x['id']: self._licence_click(i), primary=True)
                out = self._button(box, '\u2715', lambda i=x['id']: self._licence_remove(i), size=10)   # (REMOVE: no room in words)
                row = self._lic_rows[x['id']] = (count, button, out)
            count, button, out = row
            made, n = lc.built_count(x['id'])
            here = lc.batching() and lc.batch.get('lic') == x['id']
            may = bool(x.get('open') or x.get('earned')) and not x.get('comingSoon') and n and made < n
            count.configure(text=_('COMING SOON') if x.get('comingSoon') else _('%d of %d stages made on this PC') % (made, n))
            button.configure(text=_('STOP') if here else _('BUILD ALL %d STAGES') % n if not made else
                             _('BUILD THE %d LEFT') % (n - made))
            if (here and not lc.batch.get('installing')) or (may and not lc.busy()):   # (nothing to stop once they go in)
                if not button.winfo_manager():
                    button.pack(side='right', padx=14)
            elif button.winfo_manager():
                button.pack_forget()
            if made and not lc.busy():
                if not out.winfo_manager():
                    out.pack(side='right', padx=(0, 14))
            elif out.winfo_manager():
                out.pack_forget()
        self._lic_say.configure(text=lc.batch_status() or lc.msg or ('' if lics else _('Loading…')))
        self._show_bar(self._lic_bar, lc.batch_fraction(), padx=28, pady=(8, 0))

    def _licence_click(self, lic):
        lc = self.app.licences
        if lc.batching():
            lc.stop_all()
        elif not lc.busy():
            made, n = lc.built_count(lic)
            from tkinter import messagebox
            if messagebox.askyesno('ACR Daily', '\n\n'.join((
                    _('Every stage of this licence still to make (%d) is made on this PC by ACR Remixer: a minute or two '
                      'each, up to three at once.') % (n - made), _('Each stage takes up to about 2 GB of disk space.')))):
                lc.build_all(lic, drive=False)
        self._draw_licences()

    def _licence_remove(self, lic):
        lc = self.app.licences
        if lc.busy():
            return
        from tkinter import messagebox
        if saveslot.game_running():
            messagebox.showinfo('ACR Daily', _('Close the game first.'))
            return
        made, _n = lc.built_count(lic)
        if made and messagebox.askyesno('ACR Daily', _('Remove the %d stages of this licence from the game and this PC? They can '
                                                      'be built again.') % made):
            lc.remove(lic)
        self._draw_licences()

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
        self.state.configure(text=_('Starting the game…'))

    def sign_in(self):
        try:
            self.app.sign_in()
        except Exception:
            pass

    def whats_new(self):
        from . import whatsnew
        whatsnew.reopen(self.app)

    def open_community(self):
        self.hide()
        self.app.open_community('tracks')

    def update(self):
        try:
            self.app.do_update()
        except Exception:
            pass
