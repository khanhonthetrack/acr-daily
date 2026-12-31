"""MY MODS, a tab of DOWNLOADS (22 Dec 2026), and what TRACKS and CARS show of it: how each mod in the game is (modhealth), a mod
dropped or picked put in (addmod), a PROBLEM REPORT made (problemfile). Mods does it (in threads, tk-free); ModsPane draws."""
import os
import subprocess
import threading
import time
import tkinter as tk

from . import addmod, community, drivermods, modfind, modhealth, problemfile, stagelist, stageswitch
from .dropfiles import Drop
from .i18n import _, n_

LOOK_S = 20.0                            # the mods looked at again at most this often while the page is open


class Mods:
    def __init__(self, app):
        self.app = app
        self.health = {}                 # item id -> (state, why)
        self.rows = None                 # modhealth.others' (None: not looked at yet)
        self.busy = None                 # what goes on, in words
        self.msg = ('', True)            # how the last thing went: (words, went well)
        self._at, self._looking, self._again = -1e9, False, False
        self._todo = []                  # mods still to put in: [paths of one]
        self.finder = modfind.Finder(app)

    def _ui(self, fn, *a):
        from .communityui import _c
        _c().ui(self.app.root, fn, *a)

    def _items(self):
        from .communityui import ITEM_CATS
        return [x for cat in ITEM_CATS for x in self.app._items(cat)]

    def look(self, force=False):
        """The mods looked at, in a thread."""
        game = getattr(self.app, '_community_game', None)
        if self._looking:
            self._again = self._again or force
            return
        if not game or (not force and time.monotonic() - self._at < LOOK_S):
            return
        self._looking, items = True, self._items()

        def go():
            try:
                self.scan(game, items)
            finally:
                self._at, self._looking = time.monotonic(), False
                if self._again:
                    self._again = False
                    self.look(True)
        threading.Thread(target=go, daemon=True, name='mod-health').start()

    def scan(self, game, items):
        notes, build, switch = stagelist.notes(), community.game_build(game), stageswitch.state(game)
        by = {str(x['id']): x for x in items}
        self.health = {k: modhealth.item(game, by[k], rec, build, switch, notes)
                       for k, rec in community.installed(game).items() if k in by}
        rows = modhealth.others(game, notes, items)
        self.health.update({x['item']: (x['state'], x['why']) for x in rows if x['item']})
        self.rows = [x for x in rows if not x['item']]

    # ---- a mod put in
    def add(self, paths):
        """What was dropped: a track or car of the catalogue goes in as that one; else each archive or folder is a mod, the
        loose files together one."""
        hit = addmod.given(paths, getattr(self.app, '_community_man', None))
        if hit:
            self.catalogue(*hit)
            paths = [p for p in paths if p != hit[1]]
        loose = [p for p in paths if not os.path.isdir(p) and p.rsplit('.', 1)[-1].lower() in addmod.EXTS]
        self._todo += [[p] for p in paths if p not in loose] + ([loose] if loose else [])
        self._next()

    def put(self, rows):
        """Ones it found on this PC (modfind), into the game: each one mod, one after another."""
        mans = dict(getattr(self.app, '_community_man', None) or {})

        def one(x, hit):
            x['err'] = ''
            if hit:
                self.catalogue(*hit)
                self.finder.took(x)
            elif x['paths'] not in self._todo:
                self._todo.append(x['paths'])
                self._next()

        def go():                                        # (a big zip's SHA-256 takes seconds)
            for x in list(rows):
                try:
                    hit = addmod.given(x['paths'], mans)
                except OSError:
                    hit = None
                self._ui(one, x, hit)
        threading.Thread(target=go, daemon=True, name='mod-put').start()

    def hand(self, ident, paths, tell):
        """The file a track or car waits for (its download is on a web page), dropped on its row: checked in a thread, then its install
        finds it by itself (community.find_page_download). Any other file is only said, never put in as a mod. tell(words)."""
        man = (getattr(self.app, '_community_man', None) or {}).get(ident)
        if not man or not paths:
            return
        tell(_('Looking at %s…') % os.path.basename(paths[0]))

        def go():
            try:
                hit = addmod.given(paths, {ident: man})
            except OSError:
                hit = None
            if hit:
                community.GIVEN[man['zip']['sha256'].lower()] = hit[1]
            self._ui(tell, _('File received. The installation continues automatically.') if hit else _("%s isn't the file this one needs. Drop another, or click to pick it") % os.path.basename(paths[0]))
        threading.Thread(target=go, daemon=True, name='mod-handed').start()

    def catalogue(self, ident, path):
        """A track's or car's own download, dropped: installed from there, as its INSTALL does."""
        man = self.app._community_man[ident]
        community.GIVEN[man['zip']['sha256'].lower()] = path
        d = self.app.downloads
        name, st = d.name(('item', ident)), d.status(('item', ident))
        if st['state'] == 'ready':
            self.msg = (_('%s is already installed.') % name, True)
            return
        d.press(('item', ident))                         # (waiting for that very zip already: it finds it by itself)
        self.msg = (_('%s: its install goes on in TRACKS.') % name, True)

    def _next(self):
        if self.busy or not self._todo:
            return
        paths, game = self._todo.pop(0), getattr(self.app, '_community_game', None)
        name = os.path.basename(os.path.normpath(paths[0]))
        self.busy, self.msg = _('Looking at %s…') % name, ('', True)
        mans, names = dict(getattr(self.app, '_community_man', None) or {}), {x['id']: x.get('name', x['id']) for x in self._items()}

        def go():
            err = None
            try:
                addmod.add(game, paths, mans, names, say=lambda w: setattr(self, 'busy', '%s: %s' % (name, w)))
            except addmod.AddError as e:
                err = str(e)
            except Exception as e:
                err = _('Installation failed: %s') % e
            for x in [x for x in self.finder.rows or [] if x['paths'] == paths]:
                if err is None:
                    self.finder.took(x)
                else:                                    # (on its row: the next one's words take the line above)
                    x['err'] = err
            self._ui(self._ended, err, _('%s has been installed.') % name)
        threading.Thread(target=go, daemon=True, name='add-mod').start()

    def _ended(self, err, words):
        self.busy, self.msg = None, (err or words, err is None)
        if err is None:
            self.app._lists_update(force=True)           # (its stages, if it has any, in the one list)
        self.look(True)
        self._next()

    def remove(self, ident, name):
        from tkinter import messagebox
        if self.busy:
            return
        # (one its maker took off the site can't be got again: the only one asked about, issue #241)
        if ident in drivermods.orphans(self.app._community_game, ()) and not messagebox.askyesno('ACR Daily', _('Remove %s from the game?') % name):
            return
        try:
            addmod.remove(self.app._community_game, ident)
            self._ended(None, _('%s has been removed.') % name)
        except addmod.AddError as e:
            self.msg = (str(e), False)

    def report(self):
        if self.busy:
            return
        self.busy, game, items = _('Making the report…'), getattr(self.app, '_community_game', None), self._items()

        def go():
            try:
                path = problemfile.make(game, items)
                self.msg = (_('Report saved: %s. It is not sent automatically. It does not contain your name, '
                              'Steam ID or sign-in data.')
                            % path, True)
                if os.name == 'nt':
                    subprocess.Popen('explorer /select,"%s"' % path)
            except Exception as e:
                self.msg = (_("Couldn't make the report: %s") % e, False)
            self.busy = None
            self._ui(self._next)
        threading.Thread(target=go, daemon=True, name='problem-report').start()


class DropZone:
    """The box files are dropped on (a click: picked instead): MY MODS' own, or with ident a small one on the row of a track or car that
    waits for its zip from a web page (the user, 26 Dec 2026: ACR Launcher manages mods, ours takes what a race needs)."""

    def __init__(self, page, parent, ident=None):
        from .downloads import ACC, LINE2, PANEL, SOFT
        self.page, self.ident = page, ident
        words = _('Drop the zip here or click to select it') if ident else \
            _('Drop a mod here or click to select it') + '\n' + _('a .zip, .7z or .rar, a .tcacr stage, or its .pak, .ucas and .utoc files')
        # (a canvas: a label is a Windows button to Tk, whose window it takes over itself; the two took the app down
        # together as the page closed)
        c = self.l = tk.Canvas(parent, bg=PANEL, cursor='hand2', highlightthickness=1, highlightbackground=LINE2, bd=0,
                               height=round((34 if ident else 76) * page.k), width=100)
        t = self.t = c.create_text(0, 0, text=words, fill=SOFT, font=(page.font, 9 if ident else 10), justify='center')
        c.bind('<Configure>', lambda e: (c.coords(t, e.width / 2, e.height / 2), c.itemconfigure(t, width=max(80, e.width - 24))))
        c.pack(fill='x', pady=(6 if ident else 8, 0))
        c.bind('<Button-1>', lambda _e: self.pick())
        c.bind('<Enter>', lambda _e: c.configure(highlightbackground=ACC))
        c.bind('<Leave>', lambda _e: c.configure(highlightbackground=LINE2))
        self.drop = Drop(c)

    def draw(self):
        for paths in self.drop.take():
            self.took(paths)

    def pick(self):
        paths = self.page.pick_mod()
        if paths:
            self.took(paths)

    def took(self, paths):
        self.page.d.mods.hand(self.ident, paths, self.tell) if self.ident else self.page.d.mods.add(paths)

    def tell(self, words):
        if self.l.winfo_exists():                            # (its row may be gone by then)
            self.l.itemconfigure(self.t, text=words)


class ModsPane:
    def __init__(self, page):
        from .downloads import BG, FG2, MUTED
        self.page, self.mods, self._shown = page, page.d.mods, None
        one = tk.Frame(page.head, bg=BG)
        one.pack(fill='x')
        tk.Label(one, bg=BG, fg=FG2, font=(page.font, 10), anchor='w', justify='left', wraplength=round(640 * page.k), text=_(
            'Other mods in your game that were not installed from TRACKS or CARS, and their status.')).pack(side='left')
        page.L._button(one, _('PROBLEM REPORT'), self.mods.report, size=10).pack(side='right')
        self.zone = DropZone(page, page.head)
        low = tk.Frame(page.head, bg=BG)
        low.pack(fill='x', pady=(8, 0))
        page.launcher_button(low).pack(side='right')
        tk.Label(low, bg=BG, fg=FG2, font=(page.font, 10), anchor='w', text=_('To manage all your mods, use ACR Launcher.')).pack(side='left')
        # a mod on this PC that isn't in the game (modfind.py): the usual places, or a folder the player picks
        look = tk.Frame(page.head, bg=BG)
        look.pack(fill='x', pady=(8, 0))
        self.find_b = page.L._button(look, _('FIND MODS ON THIS PC'), self.find, size=10)
        self.find_b.pack(side='left')
        self.pick_b = page.L._button(look, _('LOOK IN A FOLDER…'), self.find_in, size=10)
        self.pick_b.pack(side='left', padx=(8, 0))
        self.at = tk.Label(look, bg=BG, fg=MUTED, font=(page.font, 9), anchor='w')
        self.at.pack(side='left', fill='x', expand=True, padx=(12, 0))
        self.said = tk.Label(page.head, bg=BG, font=(page.font, 10), anchor='w', justify='left', wraplength=round(820 * page.k))
        self.said.pack(fill='x', pady=(8, 0))

    def find(self):
        f = self.mods.finder
        f.stop() if f.looking else f.start()
        self.draw()

    def find_in(self):
        from tkinter import filedialog
        if self.mods.finder.looking:
            return
        d = filedialog.askdirectory(parent=self.page.app.root, mustexist=True, title=_('Where to look for mods'))
        if d:
            self.mods.finder.start(os.path.normpath(d))
            self.draw()

    @staticmethod
    def _about(x):
        """What a found one is: where, and what is in it."""
        kind = {'game': _('in a folder the game loads nothing from'), 'copy': _('in another copy of the game'),
                'vortex': _('in Vortex')}.get(x['kind'], '')
        what = n_('%d stage', '%d stages', len(x['stages'])) % len(x['stages']) if x['stages'] else _('a car') if x['cars'] else ''
        return what, kind

    def _found(self, inner):
        """The found ones, over the ones in the game."""
        from .downloads import BAD, BG, FG2, MUTED, PANEL, SOFT, WAIT, WHITE, _size
        m, page = self.mods, self.page
        f = m.finder
        if f.rows is None:
            return
        head = tk.Frame(inner, bg=BG)
        head.pack(fill='x', pady=(4, 6), padx=(0, 6))
        tk.Label(head, text=_('ON THIS PC, NOT IN YOUR GAME'), bg=BG, fg=WHITE, font=(page.cond, 13)).pack(side='left')
        ready = [x for x in f.rows if not x['why']]
        if len(ready) > 1:
            page.L._button(head, _('INSTALL ALL'), lambda: m.put(ready), size=10).pack(side='right')
        if not f.rows:
            tk.Label(inner, bg=BG, fg=MUTED, font=(page.font, 10), anchor='w', justify='left', wraplength=round(820 * page.k), text=_(
                'No mods found. Use LOOK IN A FOLDER to search another folder, or drop the file in the box above.')).pack(fill='x', pady=(0, 10))
        for x in f.rows:
            box = tk.Frame(inner, bg=PANEL)
            box.pack(fill='x', pady=(0, 8), padx=(0, 6))
            if not x['why']:
                page.L._button(box, _('INSTALL'), lambda x=x: m.put([x]), primary=True, size=10).pack(side='right', padx=14)
            mid = tk.Frame(box, bg=PANEL)
            mid.pack(side='left', fill='x', expand=True, padx=14, pady=8)
            tk.Label(mid, text=x['name'], bg=PANEL, fg=WHITE, font=(page.cond, 13), anchor='w').pack(fill='x')
            tk.Label(mid, text='  \u00b7  '.join(w for w in (*self._about(x), _size(x['size'])) if w), bg=PANEL, fg=SOFT, font=(page.font, 9),
                     anchor='w').pack(fill='x')
            tk.Label(mid, text=x['where'], bg=PANEL, fg=FG2, font=(page.font, 9), anchor='w', justify='left', wraplength=round(640 * page.k)).pack(fill='x')
            if x['why'] or x.get('err'):
                tk.Label(mid, text=x['why'] or x['err'], bg=PANEL, fg=BAD, font=(page.font, 9), anchor='w', justify='left',
                         wraplength=round(640 * page.k)).pack(fill='x')
        if f.off:
            tk.Label(inner, bg=BG, fg=WAIT, font=(page.font, 10), anchor='w', justify='left', wraplength=round(820 * page.k), text=_(
                'Switched off in ACR Launcher, switch them on there: %s') % (', '.join(f.off[:8]) + ('…' if len(f.off) > 8 else ''))).pack(
                    fill='x', pady=(0, 8))
        tk.Label(inner, text=_('IN YOUR GAME'), bg=BG, fg=WHITE, font=(page.cond, 13), anchor='w').pack(fill='x', pady=(8, 6))

    def draw(self):
        from .downloads import BAD, BG, FG2, GOOD, MUTED, PANEL, SOFT, WAIT, WHITE, _size
        m, page = self.mods, self.page
        self.zone.draw()
        m.look()
        words, well = (m.busy, None) if m.busy else m.msg
        self.said.configure(text=words, fg=SOFT if well is None else GOOD if well else BAD)
        f = m.finder
        self.find_b.configure(text=_('STOP') if f.looking else _('FIND MODS ON THIS PC'))
        self.at.configure(text=(_('Looking in %s') % f.at if f.at else _('Looking…')) if f.looking else '')
        sig = None
        if m.rows is not None or f.rows is not None:
            sig = [f.rows is None, f.off, [(x['name'], x['where'], x['at'], x['why'], x.get('err')) for x in f.rows or ()]] + \
                [tuple(x[k] for k in ('key', 'name', 'size', 'state', 'why', 'added')) for x in m.rows or ()]
        if sig == self._shown and self._shown is not None:
            return
        self._shown, inner = sig, page.area.inner
        for w in inner.winfo_children():
            w.destroy()
        self._found(inner)
        if not m.rows:
            tk.Label(inner, bg=BG, fg=MUTED, font=(page.font, 11), anchor='w', text=_('Loading…') if m.rows is None else _(
                'No other mods in the game.')).pack(fill='x', pady=20)
            return
        for x in m.rows:
            box = tk.Frame(inner, bg=PANEL)
            box.pack(fill='x', pady=(0, 8), padx=(0, 6))
            colour = {'good': GOOD, 'warn': WAIT, 'bad': BAD}[x['state']]
            tk.Label(box, text='●', bg=PANEL, fg=colour, font=(page.font, 13)).pack(side='left', padx=(14, 0))
            if x['added']:
                page.L._button(box, _('REMOVE'), lambda x=x: m.remove(x['added'], x['name']), size=10).pack(side='right', padx=14)
            mid = tk.Frame(box, bg=PANEL)
            mid.pack(side='left', fill='x', expand=True, padx=12, pady=8)
            tk.Label(mid, text=x['name'], bg=PANEL, fg=WHITE, font=(page.cond, 13), anchor='w').pack(fill='x')
            about = '  ·  '.join(w for w in (_size(x['size']), _('You added it here') if x['added'] else _('Not from ACR Daily')) if w)
            tk.Label(mid, text=about, bg=PANEL, fg=FG2, font=(page.font, 9), anchor='w').pack(fill='x')
            tk.Label(mid, text=x['why'] or _('No problem found.'), bg=PANEL, fg=colour if x['why'] else MUTED, font=(page.font, 9),
                     anchor='w', justify='left', wraplength=round(680 * page.k)).pack(fill='x')
