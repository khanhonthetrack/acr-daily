"""Stars, 1 to 5, given and seen where the thing itself is ("introduce a ratings thing so everyone can rate and see rating, up
to 5 stars", the user, 26 Dec 2026): on every row and card of DOWNLOADS, no menu to open first. The stars are the average,
yellow; over them, the ones a click would give; one's own, once given, in orange, with "Your vote" under the average, as the
website has it (server src/modcard.js). Drawn by Pillow, as Tk's own shapes have ragged edges."""
import math
import tkinter as tk

from . import photos
from .i18n import _, n_

GIVEN, MINE, EMPTY, SAID, NOTE = '#FFD60A', '#FF9F0A', '#3A3A42', '#A1A1AA', '#FF9F0A'
N, GAP, TIMES = 5, 0.18, 4               # stars; the room between two, in stars; drawn this much bigger, then made small
NOTE_MS = 6000                           # why it couldn't be, shown this long
_kept = {}


def weight(x):
    """What "Top rated" sorts by: one five doesn't beat twenty fours and fives (each starts with three votes of 3.5; the
    server's the same, src/ratings.js)."""
    n = x.get('votes') or 0
    return ((x.get('stars') or 0) * n + 10.5) / (n + 3)


def _points(at, cy, s):
    return [(at + (r := s * (0.5 if j % 2 == 0 else 0.215)) * math.sin(j * math.pi / 5), cy - r * math.cos(j * math.pi / 5)) for j in range(2 * N)]


def one(size, colour, line=None):
    """One star on nothing, size px, as a Pillow image; line: its outline alone, this thick (in stars)."""
    from PIL import ImageDraw
    s = size * TIMES
    shape = photos.Image.new('L', (s, s), 0)
    d = ImageDraw.Draw(shape)
    d.polygon(_points(s / 2, s * 0.53, s), fill=255)
    if line:
        d.polygon(_points(s / 2, s * 0.53, s * (1 - 2.6 * line)), fill=0)
    out = photos.Image.new('RGBA', (s, s), colour)
    out.putalpha(shape)
    return out.resize((size, size), photos.Image.LANCZOS)


def picture(widget, value, size, colour, bg):
    """value (0 to 5, parts of a star too) of five stars, each size px, as a Tk image; None without Pillow."""
    if photos.Image is None:
        return None
    key = (id(widget.tk), round(value * 10), size, colour, bg)
    if key not in _kept:
        from PIL import ImageDraw
        s, step = size * TIMES, size * TIMES * (1 + GAP)
        w, h = round(step * N - s * GAP), s
        shape = photos.Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(shape)
        for i in range(N):
            d.polygon(_points(i * step + s / 2, s * 0.53, s), fill=255)
        full, part = int(value), value - int(value)
        fill = photos.Image.new('RGB', (w, h), EMPTY)
        fill.paste(colour, (0, 0, min(w, round(full * step + part * s)), h))
        out = photos.Image.new('RGB', (w, h), bg)
        out.paste(fill, (0, 0), shape)
        out = out.resize((round(w / TIMES), size), photos.Image.LANCZOS)
        _kept[key] = photos.ImageTk.PhotoImage(out, master=widget)
    return _kept[key]


class Stars(tk.Frame):
    """The five of them, and in words. give(n): the driver's vote. show(): how they are now."""

    def __init__(self, parent, give, k, font, size=17, side=False, lines=True):
        super().__init__(parent, bg=parent['bg'])
        self.give, self.k, self.size, self.lines = give, k, round(size * k), lines
        self.at, self.over, self.note = (0, 0.0, 0), 0, ''
        self.l = tk.Label(self, bg=self['bg'], bd=0, padx=0, pady=0, cursor='hand2', font=(font, size - 4))
        self.l.pack(side='left' if side else 'top', anchor='w')
        self.said = tk.Label(self, bg=self['bg'], bd=0, padx=0, pady=0, fg=SAID, font=(font, 9), anchor='w', justify='left')
        self.said.pack(side='left' if side else 'top', anchor='w', padx=(round(8 * k), 0) if side else 0, pady=0 if side else (round(3 * k), 0))
        self.l.bind('<Motion>', lambda e: self._hover(self.star(e.x)))
        self.l.bind('<Leave>', lambda _e: self._hover(0))
        self.l.bind('<Button-1>', lambda e: self.give(self.star(e.x)))
        self._draw()

    def star(self, x):
        """Which one the mouse is on."""
        return max(1, min(N, 1 + int(x / max(1, self.l.winfo_width()) * N)))

    def _hover(self, n):
        if n != self.over:
            self.over = n
            self._draw()

    def show(self, x):
        """x: {'votes', 'stars', 'mine'}, as far as known."""
        at = (x.get('votes') or 0, float(x.get('stars') or 0), int(x.get('mine') or 0))
        if at != self.at:
            self.at, self.note = at, ''
            self._draw()

    def tell(self, words):
        """Why a vote didn't go through, in place of the words, for a while."""
        self.note = words
        self._draw()

        def over():
            try:
                if self.note == words:
                    self.note = ''
                    self._draw()
            except tk.TclError:                          # (the page put away)
                pass
        self.after(NOTE_MS, over)

    def words(self):
        votes, stars, mine = self.at
        if self.note:
            return self.note
        # (over them: what a click gives, in the first line's place, so that nothing moves under the mouse)
        out = [n_('Give it %d star', 'Give it %d stars', self.over) % self.over] if self.over else [(('%.1f  ·  ' % stars if stars else '') + n_('%d vote', '%d votes', votes) % votes) if votes else _('No votes yet')]
        return ('\n' if self.lines else '  ·  ').join(out + ([_('Your vote: %d') % mine] if mine else []))

    def _draw(self):
        votes, stars, mine = self.at
        n, colour = (self.over, MINE) if self.over else (mine, MINE) if mine else (stars, GIVEN)
        im = picture(self, n, self.size, colour, self['bg'])
        if im is not None:
            self.l.configure(image=im)
            self.l.image = im
        else:
            self.l.configure(text='★' * round(n) + '☆' * (N - round(n)), fg=colour)
        self.said.configure(text=self.words(), fg=NOTE if self.note else SAID)
