"""The launcher (0.2): with ACR DAILY inside the game (ingameapp.py), the app's window is only a small one: a picture of
today's rally, who you are (or SIGN IN WITH STEAM), PLAY, WHAT'S NEW and an update when there is one (its settings are in the game's SETTINGS).
Under them four tiles, like a phone's home screen (Tile; the user, 26 Dec 2026: "make it all icons with buttons to click, like on a
smart phone ... instead of too much text"): DOWNLOADS, the download manager (downloads.py), in the place of COMMUNITY and LICENCES
(16 Dec 2026); ACR LAUNCHER, that program opened, whose mods are in this app's pool too (acrlauncher.py); LEGACY MENU; WHAT'S NEW.
PLAY starts the game (or brings it to the front); ACR DAILY is then a tile on the game's MULTIPLAYER page, where all
the rest is (the user, 21 Nov 2026: "minimalistic: sign in, what's new and play, and some small settings").

It sits over the app's window (placed over everything in it) and makes the window small; the in-game pages' few
desktop-only things (a file to pick) put it away for a moment (hide)."""
import ctypes
import os
import re
import time
import tkinter as tk

from . import ghostui, proton, saveslot
from .i18n import _

BG, PANEL, LINE2 = '#0A0A0B', '#141417', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD = '#E30613', '#30D158'
SIZE = (520, 696)               # (with the supporters' card, supporters.py, and an update's button over the tiles)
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
    """ACR Launcher's own icon for a button (acrlauncher.icon), `px` pixels at 100 % scaling; None when it can't be read."""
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


TILE, TILE_OVER, TILE_BOX = 80, 86, 100      # (a tile's side, under the pointer, and the room it has with its badge)
DOOR_W = 116                                 # (four of them beside each other in the window)


def tile_picture(side, box, colours, glyph, badge=0, own=None):
    """A tile as a phone's: a rounded square, lighter at its top, with a white drawing of ours in it (icons/) or a picture of its own, and
    a count on its corner. -> a PIL picture `box` pixels a side, on the window's colour."""
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    from . import icons
    n = 4                                                # (drawn four times as big: smooth edges)
    big = side * n
    shape = Image.new('L', (big, big), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, big - 1, big - 1), radius=round(big * 0.225), fill=255)
    shape = shape.resize((side, side), Image.LANCZOS)
    if own is not None:
        face = Image.new('RGB', (side, side), PANEL)
        own = own.convert('RGBA').resize((side, side), Image.LANCZOS)
        face.paste(own, (0, 0), own)
    else:
        shade = Image.linear_gradient('L').resize((side, side))
        face = Image.composite(Image.new('RGB', (side, side), colours[1]), Image.new('RGB', (side, side), colours[0]), shade)
        g = round(side * 0.5)
        with Image.open(os.path.join(os.path.dirname(os.path.abspath(icons.__file__)), 'icons', glyph + '-96.png')) as f:
            white = f.convert('RGBA').resize((g, g), Image.LANCZOS)
        face.paste(white, ((side - g) // 2, (side - g) // 2), white)
    # (a hair of light round it: a dark one is seen on the dark window too)
    line = Image.new('L', (big, big), 0)
    ImageDraw.Draw(line).rounded_rectangle((n // 2, n // 2, big - 1 - n // 2, big - 1 - n // 2), radius=round(big * 0.225), outline=70, width=max(n, big // 70))
    face.paste('#FFFFFF', (0, 0), ImageChops.multiply(line.resize((side, side), Image.LANCZOS), shape))
    out, at = Image.new('RGB', (box, box), BG), (box - side) // 2
    out.paste(face, (at, at), shape)
    if badge:
        words, h = '9+' if badge > 9 else str(badge), round(box * 0.25) * n
        dot = Image.new('L', (h, h), 0)
        ImageDraw.Draw(dot).ellipse((0, 0, h - 1, h - 1), fill=255)
        disc = Image.new('RGB', (h, h), WHITE)
        ImageDraw.Draw(disc).text((h / 2, h / 2), words, fill=ACC, font=ImageFont.load_default(h * 0.62), anchor='mm', stroke_width=n // 3, stroke_fill=ACC)
        dot, disc = (x.resize((h // n, h // n), Image.LANCZOS) for x in (dot, disc))
        out.paste(disc, (box - h // n, 0), dot)
    return out


class Tile:
    """One of the window's four: its picture and its name under it, all of it the button. A little bigger under the pointer."""

    def __init__(self, parent, text, cmd, fonts, colours=None, glyph=None, own=None):
        self.colours, self.glyph, self.own, self.badge, self.over = colours, glyph, own, 0, False
        k = self.k = parent.winfo_fpixels('1i') / 96
        f = self.f = tk.Frame(parent, bg=BG, cursor='hand2')
        self.pic = tk.Label(f, bg=BG, bd=0, padx=0, pady=0)
        self.pic.pack()
        self.name = tk.Label(f, text=text, bg=BG, fg=SOFT, font=(fonts[1], 11), padx=0, pady=0, wraplength=round(DOOR_W * k))
        self.name.pack(pady=(2, 0))
        self.bar = Bar(f, h=4)                           # (something on its way: progress)
        self._pics = {}
        for w in (f, self.pic, self.name, self.bar):
            w.bind('<Button-1>', lambda _e: cmd())
        f.bind('<Enter>', lambda _e: self.look(True))
        # (the pointer over what is inside it is still over it)
        f.bind('<Leave>', lambda e: None if f.winfo_containing(e.x_root, e.y_root) in (self.pic, self.name, self.bar) else self.look(False))
        self.look(False)

    def look(self, over):
        self.over = over
        self.name.configure(fg=WHITE if over else SOFT)
        key = (over, self.badge)
        if key not in self._pics:
            try:
                from PIL import ImageTk
                side, box = round((TILE_OVER if over else TILE) * self.k), round(TILE_BOX * self.k)
                own = self.own(side) if self.own else None
                self._pics[key] = ImageTk.PhotoImage(tile_picture(side, box, self.colours, self.glyph, self.badge, own), master=self.f)
            except Exception:                            # (a picture is never worth the window: its name alone)
                self._pics[key] = None
        self.pic.configure(image=self._pics[key] or '')

    def count(self, n):
        """How many wait there, on its corner (0: nothing)."""
        if n != self.badge:
            self.badge = n
            self._pics.clear()                           # (the old counts' pictures aren't kept)
            self.look(self.over)

    def progress(self, frac):
        self.bar.set(frac)
        if frac is None:
            self.bar.place_forget()
        else:
            self.bar.place(in_=self.pic, relx=0.22, rely=0.78, relwidth=0.56, anchor='w')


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
        from .tiles import Tile
        Tile.covered = staticmethod(lambda: self.on)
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
        from .tiles import Tile
        for late in (Tile.uncover, getattr(self.app, '_home_sized', None), getattr(self.app, '_render_home', None)):
            if callable(late):                               # (what wasn't drawn behind the launcher)
                r.after_idle(late)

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

        # an update, when there is one (_offer)
        self.upd = self._button(body, '', self.update, primary=True, size=12)

        # what this window opens, as a phone's home screen
        doors = self.doors = tk.Frame(body, bg=BG)
        doors.pack(expand=True)
        from . import acrlauncher
        fonts = (font, cond)
        self.dl_button = Tile(doors, _('DOWNLOADS'), self.open_downloads, fonts, ('#FF3B46', '#B0040F'), 'download')
        self.mods = Tile(doors, launcher_name(), lambda: self.app.launcher_open(), fonts, ('#3A3A42', '#1C1C21'), 'wrench', own=acrlauncher.icon)
        self.legacy = Tile(doors, _('LEGACY MENU'), self.open_legacy, fonts, ('#6C7486', '#3A3F4C'), 'window')
        self.news = Tile(doors, _("WHAT'S NEW"), self.whats_new, fonts, ('#FFB02E', '#E06500'), 'sparkles')
        k = a.root.winfo_fpixels('1i') / 96
        for n, t in enumerate((self.dl_button, self.mods, self.legacy, self.news)):
            doors.columnconfigure(n, minsize=round(DOOR_W * k), uniform='door')
            t.f.grid(row=0, column=n, sticky='n')

        low = tk.Frame(f, bg=BG)
        low.pack(side='bottom', fill='x', padx=28, pady=(0, 12))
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
        self.bar = SupportBar(f, a, font, cond, is_on=self._names_roll)
        self.bar.f.pack(side='bottom', fill='x', padx=28, pady=(0, 16))

    def mods_progress(self, frac):
        """ACR Launcher's setup is being downloaded (frac: how far; None: not, or not any more), on its tile and on DOWNLOADS' button."""
        if self.f is not None:
            self.mods.name.configure(text=launcher_name() if frac is None else '%d %%' % (100 * frac))
            self.mods.progress(frac)
        if self.dl is not None:
            self.dl.launcher_progress(frac)

    def _offer(self, version):
        """UPDATE TO <version> under PLAY, or gone again (None)."""
        if version:
            self.upd.configure(text=_('UPDATE TO %s') % version)
            if not self.upd.winfo_manager():
                self.upd.pack(fill='x', pady=(8, 0), before=self.doors)
        elif self.upd.winfo_manager():
            self.upd.pack_forget()

    def _draw_picture(self):
        """ACR DAILY's banner across the top (the user, 22 Nov 2026: "just put the banner of ACR DAILY, your daily
        competitive portal")."""
        cv = self.cv
        w = max(1, cv.winfo_width())
        if self._pic_key != w:
            try:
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
        if self._running != running:                         # (behind the game nobody sees them roll: _names_roll)
            self._running = running
            self.bar.roll()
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
        self.dl_button.count(a.downloads.updates())
        if not (proton.SESSION is not None and proton.SESSION.leaving):     # (Linux: PLAY's words until it closes)
            self.state.configure(text=busy or (_('Sign in to use ACR DAILY in the game.') if not signed else
                                               LINUX_HINT if proton.is_wine() and not running else
                                               running and getattr(getattr(a, 'mod_start', None), 'words', '') or
                                               _('In the game: MULTIPLAYER, then the ACR DAILY tile.')))
        info = getattr(a, 'update_info', None)
        self._offer((info.get('version') or '?') if info and not busy else None)
        live = getattr(a, 'presence_n', 0)
        if live:
            self.live_l.configure(text=_('%d LIVE NOW') % live)
            if not self.live.winfo_manager():
                self.live.pack(side='left')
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
                mine.update(trackfilter.state(), all=True)   # (nor one the player hid)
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
            self.dl.close()
        self.dl = None
        if self.on:
            self._fit()
            self.bar.roll()

    def _refresh_downloads(self):
        if self.dl is None or not self.on:
            return
        from .tiles import ScrollArea
        now = time.monotonic()
        if now - ScrollArea.wheeled_at < 0.3 and now - self._dl_drawn < 3.0:       # (while it is scrolled: once that is over)
            self.app.root.after(100, self._refresh_downloads)
            return
        self._dl_drawn = now
        self.app.look_mods()                                 # (one I sent in on the website a moment ago: communityui.py)
        self.dl.draw()
        self.app.root.after(DL_EVERY_MS, self._refresh_downloads)

    _dl_drawn, _running = -1e9, False

    def _names_roll(self):
        """The supporters' names roll by while they can be seen: not under DOWNLOADS, nor while the game runs."""
        return self.on and self.dl is None and not self._running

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
