"""DOWNLOADS › TRACKS and CARS: the list narrowed down (the user, 25 Dec 2026: "maybe add filters or sth to pick based on country or
author or sth...the list is becoming very long"): by country, author, surface and what is installed, and by any word
(accents don't matter: 'lousa' finds Lousã).

match, choices: which tracks, and what each menu offers with how many it would leave (the other filters as they are). Each takes several
values, any of them good enough (issue #198). TrackBar: the line of it over the list, with the order they come in. What is picked is kept
with the settings, but for the words looked for (kept, keep).

A track or a car the player doesn't care for can be hidden (HIDDEN: their ids): out of the list and of INSTALL ALL until Status has
"Hidden by me", or it is shown again. Only here: an event on it still offers to install it."""
import tkinter as tk
import unicodedata

from .i18n import _, n_

NOWHERE = '-'                    # country: a track drawn by hand, in none
HERE = {'yes': lambda: _('Installed'), 'no': lambda: _('Not installed'), 'update': lambda: _('Update ready'), 'hidden': lambda: _('Hidden by me')}
HIDDEN, FILTERS = 'hiddenItems', 'itemFilters'     # settings: [item ids]; {tab: what is picked}
FIELDS = ('country', 'author', 'surface', 'here')
SORTS = {'': lambda: _('Sort'), 'top': lambda: _('Top rated'), 'new': lambda: _('Newest'), 'upd': lambda: _('Last updated'), 'name': lambda: _('Name')}


def state():
    return {'find': '', 'country': [], 'author': [], 'surface': [], 'here': [], 'sort': ''}


def kept(s, tab):
    """What was picked on a tab when the app ran last (s: the settings)."""
    out = state()
    was = (s.get(FILTERS) or {}).get(tab) if isinstance(s.get(FILTERS), dict) else None
    for f in FIELDS if isinstance(was, dict) else ():
        if isinstance(was.get(f), list):
            out[f] = [str(v) for v in was[f] if f != 'here' or v in HERE]
    if isinstance(was, dict) and was.get('sort') in SORTS:
        out['sort'] = was['sort']
    return out


def keep(s, tab, st):
    """It into the settings. -> whether they changed."""
    old = s.get(FILTERS) if isinstance(s.get(FILTERS), dict) else {}
    new = dict(old, **{tab: {f: st[f] for f in (*FIELDS, 'sort')}})
    s[FILTERS] = new
    return new != old


def hidden(s):
    got = s.get(HIDDEN)
    return {str(i) for i in got} if isinstance(got, list) else set()


def hide(s, ident, on=True):
    ids = hidden(s)
    (ids.add if on else ids.discard)(str(ident))
    s[HIDDEN] = sorted(ids)


def plain(s):
    """Small letters, no accents."""
    s = unicodedata.normalize('NFKD', str(s or '').replace('ł', 'l').replace('Ł', 'L'))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower().strip()


def order(how, rank):
    """What a list sorts by as picked (SORTS). rank(item): its stars'. One the site has no date for comes after those with one, by name."""
    def when(x):
        return -((x.get('updated') if how == 'upd' else 0) or x.get('added') or 0), plain(x.get('name'))
    return rank if how == 'top' else when if how in ('new', 'upd') else lambda x: plain(x.get('name'))


def values(item, field, status='', off=()):
    """An item's values for a menu: {value: the words for it}. status: community_status's word for it. off: the hidden ones' ids."""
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
    vs = ('hidden',) if str(item.get('id')) in off else ('yes', 'update') if status == 'update' else ('yes',) if status == 'installed' else ('no',)
    return {v: HERE[v]() for v in vs}


def match(item, st, status='', skip=None, off=()):
    """Is it in the list as st has it? skip: a field not looked at (what its own menu offers). off: the hidden ones' ids."""
    if str(item.get('id')) in off and 'hidden' not in st['here'] and skip != 'here' and not st.get('all'):
        return False
    for f in FIELDS:
        if st[f] and f != skip and not set(st[f]) & set(values(item, f, status, off)):
            return False
    want = plain(st['find']).split()
    if not want:
        return True
    words = [item.get(k) for k in ('name', 'author', 'subtitle', 'location', 'surface')]
    words += [c.get('name') for c in item.get('countries') or ()] + [s.get('name') for s in item.get('stages') or ()]
    text = plain(' '.join(str(w or '') for w in words))
    return all(w in text for w in want)


def choices(items, st, field, status=lambda it: '', off=()):
    """What a field's menu offers: [(value, words, how many)], by name (the made-up places last)."""
    words, count = {}, {}
    for it in items:
        s = status(it)
        on = match(it, st, s, skip=field, off=off)
        for v, w in values(it, field, s, off).items():
            # (one author spelled with and without accents: the one with them)
            if v not in words or sum(ord(c) > 127 for c in w) > sum(ord(c) > 127 for c in words[v]):
                words[v] = w
            count[v] = count.get(v, 0) + on
    order = list(HERE)
    return sorted(((v, w, count[v]) for v, w in words.items()),
                  key=lambda x: (order.index(x[0]) if field == 'here' else x[0] == NOWHERE, plain(x[1])))


def on(st):
    return bool(st['find'].strip()) or any(st[f] for f in FIELDS)


def put(w, **o):
    """w.configure(**o), only when it is another than last time: Tk draws and measures a label again whatever it is given, and a
    page that is looked at twice a second drew itself anew each time."""
    if getattr(w, '_put', None) != o:
        w._put = o
        w.configure(**o)


class TrackBar:
    """items() -> the tracks (or cars) as they come; status(item) -> how each is; changed(): another list. every: the
    page's INSTALL ALL, made in the line under the menus (row), beside how many are shown."""

    def __init__(self, page, parent, st, items, status, changed, off=lambda: ()):
        from .downloads import ACC, BG, FG2, LINE2, MUTED, PANEL, WHITE
        self.page, self.st, self.items, self.status, self.changed, self.off = page, st, items, status, changed, off
        self.names = {'country': _('Country'), 'author': _('Author'), 'surface': _('Surface'), 'here': _('Status')}
        line = self.f = tk.Frame(parent, bg=BG)
        line.pack(fill='x', pady=(8, 0))
        self.b = {}
        for f in (*FIELDS, 'sort'):
            b = self.b[f] = page.L._button(line, '', lambda f=f: self.menu(f), size=10)
            b.configure(padx=10)
        e = self.entry = tk.Entry(line, bg=PANEL, fg=WHITE, insertbackground=WHITE, relief='flat', font=(page.font, 10),
                                  width=18, highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACC)
        e.insert(0, st['find'])
        e.pack(side='right', fill='y')
        tk.Label(line, text=_('Search'), bg=BG, fg=MUTED, font=(page.font, 9)).pack(side='right', padx=(8, 8))
        e.bind('<KeyRelease>', lambda _e: self.find(e.get()))
        # how many of them are shown, and all of them again (only while some are not)
        self.row = tk.Frame(parent, bg=BG)
        self.row.pack(fill='x', pady=(8, 0))
        self.count = tk.Label(self.row, bg=BG, fg=FG2, font=(page.font, 10), pady=2)
        self.count.pack(side='left')
        a = self.all = tk.Label(self.row, text=_('Show all'), bg=BG, fg=WHITE, font=(page.font, 10, 'underline'), cursor='hand2')
        a.bind('<Button-1>', lambda _e: self.clear())
        h = self.gone = tk.Label(self.row, bg=BG, fg=MUTED, font=(page.font, 10, 'underline'), cursor='hand2')
        h.bind('<Button-1>', lambda _e: self.only_hidden())

    def find(self, words):
        if plain(words) != plain(self.st['find']):
            self.st['find'] = words
            self.changed()

    def pick(self, field, value):
        """A menu's line pressed: that value too, or not any more; '' all of them."""
        self.st.pop('all', None)
        if field == 'sort':
            self.st[field] = value
        else:
            self.st[field] = [] if not value else [v for v in self.st[field] if v != value] if value in self.st[field] else self.st[field] + [value]
        self.changed()

    def only_hidden(self):
        self.st.pop('all', None)
        self.st.update(state(), sort=self.st['sort'], here=['hidden'])
        self.entry.delete(0, 'end')
        self.changed()

    def clear(self):
        self.st.pop('all', None)
        self.st.update(state(), sort=self.st['sort'])
        self.entry.delete(0, 'end')
        self.changed()

    def menu(self, field):
        from .downloads import ACC, PANEL2, SOFT, WHITE
        m = tk.Menu(self.page.f, tearoff=0, bg=PANEL2, fg=SOFT, activebackground=ACC, activeforeground=WHITE, bd=0,
                    font=(self.page.font, 10))
        def then(fn):
            fn()
            if field != 'sort' and self.st[field]:       # (open again: another one may be ticked too)
                self.page.f.after(1, lambda: self.menu(field))
        for words, fn, ticked in self.offers(field):
            if words is None:
                m.add_separator()
            else:
                m.add_command(label=('✓  ' if ticked else '     ') + words, command=lambda fn=fn: then(fn))
        b = self.b[field]
        try:
            m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        finally:
            m.grab_release()

    def offers(self, field):
        """A menu's lines: [(words, what it does, whether it is ticked)], (None, None, False) a line between."""
        if field == 'sort':
            return [(w() if v else _('As they come'), lambda v=v: self.pick('sort', v), v == self.st['sort']) for v, w in SORTS.items()]
        items, off = self.items(), self.off()
        every = sum(match(it, dict(self.st, **{field: []}), self.status(it), off=off) for it in items)
        out = [('%s (%d)' % (_('All'), every), lambda: self.pick(field, ''), not self.st[field]), (None, None, False)]
        # (one that would leave nothing isn't offered, but for the ones picked)
        return out + [('%s (%d)' % (w, n), lambda v=v: self.pick(field, v), v in self.st[field])
                      for v, w, n in choices(items, self.st, field, self.status, off) if n or v in self.st[field]]

    def draw(self, shown, of):
        """The menus' words, and how many are shown."""
        from .downloads import LINE2, WHITE
        items, off = self.items(), self.off()
        for f, b in self.b.items():
            have = [(v, w(), 0) for v, w in SORTS.items()] if f == 'sort' else choices(items, self.st, f, self.status, off)
            says = {v: w for v, w, _n in have}
            if f != 'sort' and self.st[f] and items and f != 'here':     # (one's last track is gone from the catalogue)
                self.st[f] = [v for v in self.st[f] if v in says]
            words = says[self.st[f]] if f == 'sort' else self.names[f] if not self.st[f] else (
                says.get(self.st[f][0]) or HERE[self.st[f][0]]()) if len(self.st[f]) == 1 else '%s (%d)' % (self.names[f], len(self.st[f]))
            words += '  ▾'
            if b['text'] != words:
                b.configure(text=words)
            put(b, highlightbackground=WHITE if self.st[f] else LINE2)
            if have and not b.winfo_manager():       # (no menu for what no track says: an older server's countries)
                b.pack(side='left', padx=(0, 8))
            elif not have and b.winfo_manager():
                b.pack_forget()
        cars = self.page.tab == 'cars'
        put(self.count, text='' if not of else (_('%d of %d cars') if cars else _('%d of %d tracks')) % (shown, of) if on(self.st) else (
            (_('%d car') if of == 1 else _('%d cars')) if cars else n_('%d track', '%d tracks', of)) % of)
        if on(self.st) and not self.all.winfo_manager():
            self.all.pack(side='left', padx=(12, 0))
        elif not on(self.st) and self.all.winfo_manager():
            self.all.pack_forget()
        n = sum(str(it.get('id')) in off for it in items) if 'hidden' not in self.st['here'] else 0
        put(self.gone, text=n_('%d hidden', '%d hidden', n) % n if n else '')
        if n and not self.gone.winfo_manager():
            self.gone.pack(side='left', padx=(12, 0))
        elif not n and self.gone.winfo_manager():
            self.gone.pack_forget()
