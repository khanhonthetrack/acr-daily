"""DOWNLOADS › TRACKS: the list narrowed down (the user, 25 Dec 2026: "maybe add filters or sth to pick based on country or
author or sth...the list is becoming very long"): by country, author, surface and what is installed, and by any word
(accents don't matter: 'lousa' finds Lousã).

match, choices: which tracks, and what each menu offers with how many it would leave (the other filters as they are).
TrackBar: the line of it over the list. What is picked stays while the app runs (the launcher keeps it: state())."""
import tkinter as tk
import unicodedata

from .i18n import _

NOWHERE = '-'                    # country: a track drawn by hand, in none
HERE = {'yes': lambda: _('Installed'), 'no': lambda: _('Not installed'), 'update': lambda: _('Update ready')}
FIELDS = ('country', 'author', 'surface', 'here')


def state():
    return {'find': '', 'country': '', 'author': '', 'surface': '', 'here': ''}


def plain(s):
    """Small letters, no accents."""
    s = unicodedata.normalize('NFKD', str(s or '').replace('ł', 'l').replace('Ł', 'L'))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower().strip()


def values(item, field, status=''):
    """An item's values for a menu: {value: the words for it}. status: community_status's word for it."""
    if field == 'country':
        got = item.get('countries')
        if got is None:                              # (a server that doesn't say yet)
            return {}
        return {str(c.get('code')): str(c.get('name') or c.get('code')) for c in got} or {NOWHERE: _('Not a real place')}
    if field == 'author':                            # ('Albert Palahi, Sando Rally': both made it)
        return {plain(a): a.strip() for a in str(item.get('author') or '').split(',') if a.strip()}
    if field == 'surface':
        s = str(item.get('surface') or '')
        return {s: _(s)} if s else {}
    vs = ('yes', 'update') if status == 'update' else ('yes',) if status == 'installed' else ('no',)
    return {v: HERE[v]() for v in vs}


def match(item, st, status='', skip=None):
    """Is it in the list as st has it? skip: a field not looked at (what its own menu offers)."""
    for f in FIELDS:
        if st[f] and f != skip and st[f] not in values(item, f, status):
            return False
    want = plain(st['find']).split()
    if not want:
        return True
    words = [item.get(k) for k in ('name', 'author', 'subtitle', 'location', 'surface')]
    words += [c.get('name') for c in item.get('countries') or ()] + [s.get('name') for s in item.get('stages') or ()]
    text = plain(' '.join(str(w or '') for w in words))
    return all(w in text for w in want)


def choices(items, st, field, status=lambda it: ''):
    """What a field's menu offers: [(value, words, how many)], by name (the made-up places last)."""
    words, count = {}, {}
    for it in items:
        s = status(it)
        on = match(it, st, s, skip=field)
        for v, w in values(it, field, s).items():
            # (one author spelled with and without accents: the one with them)
            if v not in words or sum(ord(c) > 127 for c in w) > sum(ord(c) > 127 for c in words[v]):
                words[v] = w
            count[v] = count.get(v, 0) + on
    order = list(HERE)
    return sorted(((v, w, count[v]) for v, w in words.items()),
                  key=lambda x: (order.index(x[0]) if field == 'here' else x[0] == NOWHERE, plain(x[1])))


def on(st):
    return any(str(v).strip() for v in st.values())


class TrackBar:
    """note: the tab's own words over the list: how many are shown takes their place while some are not. items() -> the tracks as they come; status(item) -> how each is; changed(): the list drawn again."""

    def __init__(self, page, parent, note, st, items, status, changed):
        from .downloads import ACC, BG, LINE2, MUTED, PANEL, WHITE
        self.page, self.st, self.items, self.status, self.changed = page, st, items, status, changed
        self.note, self._note = note, note.pack_info()
        self.names = {'country': _('Country'), 'author': _('Author'), 'surface': _('Surface'), 'here': _('Status')}
        line = self.f = tk.Frame(parent, bg=BG)
        line.pack(fill='x', pady=(8, 0))
        self.b = {}
        for f in FIELDS:
            b = self.b[f] = page.L._button(line, '', lambda f=f: self.menu(f), size=10)
            b.configure(padx=10)
        e = self.entry = tk.Entry(line, bg=PANEL, fg=WHITE, insertbackground=WHITE, relief='flat', font=(page.font, 10),
                                  width=20, highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACC)
        e.insert(0, st['find'])
        e.pack(side='right', ipady=4)
        tk.Label(line, text=_('Search'), bg=BG, fg=MUTED, font=(page.font, 9)).pack(side='right', padx=(8, 8))
        e.bind('<KeyRelease>', lambda _e: self.find(e.get()))
        # how many of them are shown, and all of them again (only while some are not)
        self.said = tk.Frame(note.master, bg=BG)
        self.count = tk.Label(self.said, bg=BG, fg=WHITE, font=(page.font, 10))
        self.count.pack(side='left')
        a = tk.Label(self.said, text=_('SHOW ALL'), bg=BG, fg=ACC, font=(page.cond, 11), cursor='hand2')
        a.pack(side='left', padx=(12, 0))
        a.bind('<Button-1>', lambda _e: self.clear())

    def find(self, words):
        if plain(words) != plain(self.st['find']):
            self.st['find'] = words
            self.changed()

    def pick(self, field, value):
        self.st[field] = value
        self.changed()

    def clear(self):
        self.st.update(state())
        self.entry.delete(0, 'end')
        self.changed()

    def menu(self, field):
        from .downloads import ACC, PANEL2, SOFT, WHITE
        m = tk.Menu(self.page.f, tearoff=0, bg=PANEL2, fg=SOFT, activebackground=ACC, activeforeground=WHITE, bd=0,
                    font=(self.page.font, 10))
        for words, fn in self.offers(field):
            if words is None:
                m.add_separator()
            else:
                m.add_command(label=words, command=fn)
        b = self.b[field]
        m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())

    def offers(self, field):
        """A menu's lines: [(words, what it does)], (None, None) a line between."""
        items = self.items()
        every = sum(match(it, self.st, self.status(it), skip=field) for it in items)
        out = [('%s (%d)' % (_('All'), every), lambda: self.pick(field, '')), (None, None)]
        # (one that would leave nothing isn't offered, but for the one picked)
        return out + [('%s (%d)' % (w, n), lambda v=v: self.pick(field, v))
                      for v, w, n in choices(items, self.st, field, self.status) if n or v == self.st[field]]

    def draw(self, shown, of):
        """The menus' words, and how many are shown."""
        from .downloads import LINE2, WHITE
        items = self.items()
        for f, b in self.b.items():
            have = choices(items, self.st, f, self.status)
            if self.st[f] and items and f != 'here' and self.st[f] not in [v for v, _w, _n in have]:
                self.st[f] = ''                      # (its last track is gone from the catalogue)
            words = dict([(v, w) for v, w, _n in have], **{'': self.names[f]}).get(self.st[f]) or HERE[self.st[f]]()
            words += '  ▾'
            if b['text'] != words:
                b.configure(text=words)
            b.configure(highlightbackground=WHITE if self.st[f] else LINE2)
            if have and not b.winfo_manager():       # (no menu for what no track says: an older server's countries)
                b.pack(side='left', padx=(0, 8))
            elif not have and b.winfo_manager():
                b.pack_forget()
        if on(self.st):
            self.count.configure(text=_('%d of %d tracks') % (shown, of))
            if not self.said.winfo_manager():
                self.note.pack_forget()
                self.said.pack(side='left')
        elif self.said.winfo_manager():
            self.said.pack_forget()
            self.note.pack(**self._note)
