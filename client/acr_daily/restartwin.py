"""While the app closes the game to set something up (a remixed stage put in, a licence test, a time trial stage, an
event's rally) and starts it again: a window on top of everything saying what happens, step by step (the user, 11 Dec
2026: "when game closes after building a remixed stage, there should be a window which gives progress about
installation or ANYTHING. DONT LET USER BE CONFUSED AFTER THE GAME JUST CLOSES").

    ACR DAILY · SETTING UP R4
    ✓  Closing the game
    ●  Putting the new stage into the game and setting it up     (the app's own words under it, as they come)
    ○  Starting the game again
    ▬▬▬▬▬▬▬▬▬──────────   46%
    1:12  ·  about 2 minutes left
    [ SHOW ACR DAILY ]  [ CLOSE ]

It follows what happens without being told: the game's process (saveslot.game_running), the app's status line (the
words every step already writes there) and saveslot.LAUNCHED_AT (the game started by the app). Once the game runs
again it says so and goes by itself; when nothing starts the game (a failure, a set-up left to the player), it stays
with the app's last words until closed.
"""
import time
import tkinter as tk

from . import i18n, saveslot, setupprogress
from .i18n import _
from .installprogress import span

BG, PANEL2, LINE2 = '#0A0A0B', '#1C1C20', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD, ACC_TEXT = '#E30613', '#30D158', '#FF4655'
FONT, FONT_C = i18n.font('Bahnschrift'), i18n.font('Bahnschrift SemiBold Condensed')
W = 520
POLL_MS = 400
STEAM_S = 40        # the game not up this long after Steam was asked to start it: Steam may be waiting for the player
DONE_S = 6           # the game running again this long: said, then the window goes
GIVE_UP_S = 20 * 60  # never left up for good (from the set-up's last sign of work on)
CLOSED, READY = 0.05, 0.9      # how far it is with the game closed, and set up


def steps(closed, launched, running_again):
    """The step under way: 0 closing the game, 1 setting up, 2 starting the game, 3 done."""
    if running_again:
        return 3
    if launched:
        return 2
    return 1 if closed else 0


class RestartWindow:
    """One at a time (open() reuses it). app: the app (root, sub_l; show() brings its window up)."""
    current = None

    @classmethod
    def open(cls, app, what):
        w = cls.current
        if w is not None and w.alive:
            w.what = what
            w._title()
            return w
        cls.current = w = cls(app, what)
        return w

    def __init__(self, app, what, now=time.time):
        self.app, self.what, self.now = app, what, now
        self.t0 = self.busy_at = now()
        self.closed = False            # the game seen closed
        self.launched = False          # the app started the game again (saveslot.LAUNCHED_AT)
        self.running_since = None      # ... and its process seen since
        self.first_text = self._status()
        self.top, self.worked = 0.0, False     # how far, never back; a set-up that says how far it is seen (setupprogress)
        self.closed_at = self.launched_at = None
        self.alive = True
        self.win = tk.Toplevel(app.root)
        self.win.title('ACR Daily')
        self.win.configure(bg=BG, highlightthickness=1, highlightbackground=LINE2)
        self.win.resizable(False, False)
        try:
            self.win.attributes('-topmost', True)
        except tk.TclError:
            pass
        self.win.protocol('WM_DELETE_WINDOW', self.close)
        top = tk.Frame(self.win, bg=BG)
        top.pack(fill='x', padx=22, pady=(18, 6))
        self.title_l = tk.Label(top, text='', bg=BG, fg=ACC_TEXT, font=(FONT_C, 12), anchor='w')
        self.title_l.pack(fill='x')
        tk.Label(top, text=_('The game closes and starts again: you don\'t need to do anything.'), bg=BG, fg=SOFT,
                 font=(FONT, 10), anchor='w', justify='left', wraplength=W - 44).pack(fill='x', pady=(4, 0))
        self.rows = []
        box = tk.Frame(self.win, bg=PANEL2)
        box.pack(fill='x', padx=22, pady=8)
        for i, words in enumerate((_('Closing the game'), _('Setting it up in the game'),
                                   _('Starting the game again'))):
            r = tk.Frame(box, bg=PANEL2)
            r.pack(fill='x', padx=12, pady=(10 if i == 0 else 4, 10 if i == 2 else 4))
            mark = tk.Label(r, text='○', bg=PANEL2, fg=MUTED, font=(FONT, 12), width=2)
            mark.pack(side='left')
            lab = tk.Label(r, text=words, bg=PANEL2, fg=MUTED, font=(FONT, 11), anchor='w', justify='left',
                           wraplength=W - 110)
            lab.pack(side='left', fill='x', expand=True)
            self.rows.append((mark, lab))
        self.detail = tk.Label(self.win, text='', bg=BG, fg=FG2, font=(FONT, 9), anchor='w', justify='left',
                               wraplength=W - 44)
        self.detail.pack(fill='x', padx=22)
        bar = tk.Frame(self.win, bg=BG)
        bar.pack(fill='x', padx=22, pady=(10, 4))
        self.track = tk.Canvas(bar, height=4, bg=LINE2, highlightthickness=0, width=W - 110)
        self.track.pack(side='left', fill='x', expand=True)
        self.dot = self.track.create_rectangle(0, 0, 0, 4, fill=ACC, width=0)
        self.pct = tk.Label(bar, text='0%', bg=BG, fg=WHITE, font=(FONT_C, 13), width=5, anchor='e')
        self.pct.pack(side='right')
        self.clock = tk.Label(self.win, text='0:00', bg=BG, fg=MUTED, font=(FONT, 9), anchor='w')
        self.clock.pack(fill='x', padx=22)
        btns = tk.Frame(self.win, bg=BG)
        btns.pack(fill='x', padx=22, pady=(8, 18))
        tk.Button(btns, text=_('SHOW ACR DAILY'), command=self._show_app, bg=PANEL2, fg=WHITE, relief='flat',
                  activebackground=LINE2, activeforeground=WHITE, font=(FONT_C, 11), padx=12, pady=4,
                  cursor='hand2').pack(side='left')
        tk.Button(btns, text=_('CLOSE'), command=self.close, bg=BG, fg=FG2, relief='flat', activebackground=LINE2,
                  activeforeground=WHITE, font=(FONT_C, 11), padx=12, pady=4, cursor='hand2').pack(side='right')
        self._title()
        self._place()
        self._tick()

    # ------------------------------------------------------------------
    def _status(self):
        try:
            return str(self.app.sub_l.cget('text') or '')
        except Exception:
            return ''

    def _title(self):
        self.title_l.configure(text=('ACR DAILY  ·  ' + _('SETTING UP %s') % str(self.what or '').upper()).strip())

    def _place(self):
        self.win.update_idletasks()
        h = self.win.winfo_reqheight()
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry('%dx%d+%d+%d' % (W, h, max(0, (sw - W) // 2), max(0, (sh - h) // 3)))
        self.win.lift()
        try:
            self.win.focus_force()
        except tk.TclError:
            pass

    def _show_app(self):
        a = self.app
        for name in ('to_front',):
            f = getattr(a, name, None)
            if callable(f):
                try:
                    f()
                    return
                except Exception:
                    pass
        try:
            a.root.deiconify()
            a.root.lift()
        except Exception:
            pass

    def state(self, running=None, launched_at=None, now=None):
        """Follow the game: -> the step under way (steps())."""
        now = self.now() if now is None else now
        running = saveslot.game_running() if running is None else running
        launched_at = getattr(saveslot, 'LAUNCHED_AT', None) if launched_at is None else launched_at
        if not running:
            if not self.closed:
                self.closed_at = now
                setupprogress.took('close', now - self.t0)
            self.closed = True
        if launched_at and launched_at >= self.t0:
            self.launched, self.launched_at = True, launched_at
        if self.closed and running:                  # (started again: by the app, or by the player when told to)
            if self.running_since is None:
                self.running_since = now
                if self.launched:
                    setupprogress.took('start', now - self.launched_at)
        else:
            self.running_since = None
        return steps(self.closed, self.launched, self.running_since is not None)

    def share(self, step, now):
        """How far it all is, 0..1 (never back): closing the game up to CLOSED, the set-up up to READY (its own count when
        it says, setupprogress), then the game's start, those two as long as they took on this PC the last time."""
        by, usual, job = setupprogress.by_clock, setupprogress.usual, setupprogress.current()
        if step == 0:
            f = CLOSED * by(now - self.t0, usual('close'))
        elif step == 1:
            if job is not None:
                self.worked = True
                f = CLOSED + (READY - CLOSED) * job.fraction()
            else:                                    # (nothing said yet, or all said: a little at most)
                f = 0.0 if self.worked else CLOSED + 0.1 * by(now - (self.closed_at or now), usual('setup'))
        elif step == 2:
            f = READY + (1 - READY) * by(now - (self.launched_at or now), usual('start'))
        else:
            f = 1.0
        self.top = max(self.top, f)
        return self.top

    def _tick(self):
        if not self.alive:
            return
        try:
            now = self.now()
            step = self.state(now=now)
            for i, (mark, lab) in enumerate(self.rows):
                if i < step:
                    mark.configure(text='✓', fg=GOOD)
                    lab.configure(fg=SOFT)
                elif i == step:
                    mark.configure(text='●', fg=ACC)
                    lab.configure(fg=WHITE)
                else:
                    mark.configure(text='○', fg=MUTED)
                    lab.configure(fg=MUTED)
            text = self._status()
            waited = now - self.launched_at if step == 2 and self.launched_at else 0
            if waited >= STEAM_S:
                text = _('Waiting for Steam to start the game. If Steam shows a question or an update, answer it there.')
            if step == 3:
                text = _('The game is starting. Your set-up is ready in it.')
            elif text == self.first_text and self.closed and waited < STEAM_S:
                text = ''                            # (still the words from before the game closed)
            self.detail.configure(text=text)
            el = int(now - self.t0)
            job = setupprogress.current() if step == 1 else None
            left = job.left() + setupprogress.usual('start') if job is not None else 0
            late = job.late() if job is not None else None
            self.clock.configure(text='%d:%02d' % (el // 60, el % 60) + (
                '  ·  ' + setupprogress.still(late) if late is not None else '  ·  ' + _('about %s left') % span(left) if left >= 30 else ''))
            wd = max(int(self.track.winfo_width()), 100)
            f = self.share(step, now)
            self.pct.configure(text='%d%%' % int(f * 100))
            self.track.coords(self.dot, 0, 0, wd * f, 4)
            if step == 3:
                self.track.itemconfigure(self.dot, fill=GOOD)
            if job is not None:
                self.busy_at = now
            if step == 3 and now - self.running_since >= DONE_S or now - self.busy_at > GIVE_UP_S:
                self.close()
                return
        except tk.TclError:
            self.alive = False
            return
        except Exception:
            pass
        self.win.after(POLL_MS, self._tick)

    def close(self):
        self.alive = False
        if RestartWindow.current is self:
            RestartWindow.current = None
        try:
            self.win.destroy()
        except Exception:
            pass


def open_for(app, what):
    """The window up (or the one up told the new `what`); never in the way of the set-up itself."""
    try:
        return RestartWindow.open(app, what)
    except Exception:
        return None
