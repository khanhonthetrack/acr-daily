"""The download manager (the user, 16 Dec 2026: "instead of community and licences just have 'download manager' in the app,
have multiple tabs to download stuff - commentary, tracks, all community, licence", "make sure each has some progress bars
stuff so it's clear to the user"): everything that is downloaded or made on this PC in one place, on the launcher.

Downloads: one line of things to do, one after another, whatever their kind. Each is done by what the in-game pages use
(the same files, the same checks, so nothing is had twice): a commentary language (commentator.packs), a community track
or car and a livery (communityui.py), a licence's stages (licences.build_all). It says where each one stands: not here,
in line, going (its words, how far, how long still), waiting for the player (the game to close, a page in the browser),
here, an update out, or why it failed (no window pops up for each: the row says it).

DownloadsPage: the page over the launcher: the tabs, a row per thing with a bar of its own while it goes, and at the
bottom what is going on now, seen from every tab.
"""
import os
import shutil
import time
import tkinter as tk

from . import photos
from .i18n import _

BG, PANEL, PANEL2, LINE2 = '#0A0A0B', '#141417', '#1C1C21', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD, BAD, WAIT = '#E30613', '#30D158', '#FF6961', '#FFD60A'
TABS = (('comm', _('COMMENTARY')), ('tracks', _('TRACKS')), ('cars', _('CARS')), ('liveries', _('LIVERIES')),
        ('lic', _('LICENCES')))
SIZE = (900, 720)
TICK_MS = 400
LV_PAGE = 30                    # liveries shown at a time (SHOW MORE)
THUMB = (112, 63)
LICENCE_GB = 18                 # a licence's fifteen stages (remix.STAGE_GB)


class Downloads:
    """The line, and where each thing stands. A key: (kind, id), kind 'comm' | 'item' | 'livery' | 'lic'."""

    def __init__(self, app):
        self.app = app
        self.queue = []              # keys still to do, in order
        self.now = None              # the one going
        self.waiting = []            # started, and now waiting for the player (the game, a page): the next ones go on
        self.why = {}                # key -> why it failed, until it is tried again
        self._clock = {}             # key -> [time, fraction at that time, the last one]
        self._ticking = False

    # ---- what there is
    def item(self, ident):
        a = self.app
        return next((x for cat in ('tracks', 'cars') for x in a._items(cat) if str(x['id']) == ident), None)

    def livery(self, ident):
        return next((x for x in (self.app.liveries_data or {}).get('liveries') or [] if str(x['id']) == ident), None)

    def name(self, key):
        kind, ident = key
        if kind == 'comm':
            from . import commentator
            return commentator.LANG_NAMES.get(ident, ident)
        if kind == 'lic':
            x = self._lic(ident)
            return (x.get('name') if x else ident) or ident
        x = self.item(ident) if kind == 'item' else self.livery(ident)
        return ((x or {}).get('name') or (x or {}).get('title') or ident)

    def _lic(self, ident):
        return next((x for x in (getattr(self.app.licences, 'data', None) or {}).get('licences') or [] if x['id'] == ident), None)

    # ---- where one stands
    def status(self, key):
        """{state, words, frac, button, remove, stop}: state 'none' | 'update' | 'ready' | 'busy' | 'queued' | 'waiting' |
        'failed' | 'no' (nothing to press); button: the main button's words or None; remove, stop: can it be."""
        s = {'comm': self._comm, 'item': self._item, 'livery': self._livery, 'lic': self._licence}[key[0]](key[1])
        s = dict({'state': 'none', 'words': '', 'frac': None, 'button': None, 'remove': False, 'stop': False}, **s)
        if key in self.queue and s['state'] not in ('busy', 'waiting'):
            s.update(state='queued', words=_('Waiting for its turn'), button=None, remove=False, stop=True)
        elif key in self.why and s['state'] in ('none', 'update'):
            s.update(state='failed', words=self.why[key], button=_('TRY AGAIN'))
        return s

    def _comm(self, code):
        from . import commentator as c
        entry, st = c.packs.manifest().get(code) or {}, c.packs.state(code)
        mb, state = _size(entry.get('size') or 0), st['state']
        if state == 'downloading':
            f = float(st.get('progress') or 0)
            if st.get('step') == 'unpack':
                return {'state': 'busy', 'words': _('Unpacking %d%%…') % int(100 * f), 'frac': f, 'stop': True}
            return {'state': 'busy', 'words': _('Downloading %s of %s…') % (_size(f * (entry.get('size') or 0)) or '0 MB', mb), 'frac': f,
                    'stop': True}
        if state == 'removing':
            return {'state': 'busy', 'words': _('Uninstalling…')}
        if state == 'failed':
            return {'state': 'failed', 'words': _("Couldn't: %s") % (st.get('error') or '?'), 'button': _('TRY AGAIN'),
                    'remove': bool(c.pack_version(code))}
        if state == 'missing':
            return {'words': mb, 'button': _('DOWNLOAD')}
        using = c.lang_of_app(self.app.s) == code
        words = _('IN USE') if using else _('Downloaded')
        if state == 'update':
            return {'state': 'update', 'words': words + '  ·  ' + _('An update is ready.') + '  ' + mb, 'button': _('UPDATE'),
                    'remove': True}
        return {'state': 'ready', 'words': words + ('  ·  ' + mb if entry else ''), 'button': None if using else _('USE'),
                'remove': state == 'ready'}

    def _item(self, ident):
        from .communityui import SHORT, EXPORT_BUTTON
        from .ig_community import action
        a, it = self.app, self.item(ident)
        if it is None:
            return {'state': 'no'}
        i = it['id']
        busy = (a._community_busy or {}).get(i)
        can_stop = bool((a._community_cancel or {}).get(i))
        if (a._community_pending or {}).get(i) and not busy:
            return {'state': 'waiting', 'words': _('Downloaded. Ready to install once Assetto Corsa Rally closes.'), 'frac': 1.0,
                    'stop': True}
        if busy and i in getattr(a, '_community_paging', ()):
            return {'state': 'waiting', 'words': busy, 'stop': can_stop}
        mine = a._export_mine(it) if it.get('install') == 'export' else None
        if mine == 'now':
            prog = (a._export_now or {}).get('progress')
            return {'state': 'busy', 'words': a._export_busy_text(prog) if prog is not None else busy or '',
                    'frac': prog.fraction() if prog is not None else None, 'stop': True}
        if mine:
            return {'state': 'queued', 'words': a._community_row(it)[1][-1], 'stop': True}
        if busy:
            return {'state': 'busy', 'words': busy, 'frac': (getattr(a, '_community_frac', None) or {}).get(i), 'stop': can_stop}
        st = a._community_status(it)
        man = (a._community_man or {}).get(i) or {}
        size = _size((man.get('zip') or {}).get('size') or 0)
        words = '  ·  '.join(x for x in (_(SHORT.get(st, st)), size if st in ('install', 'update') else '') if x)
        act = action(a, it, st)
        label = EXPORT_BUTTON.get(st) if act and act[0] == 'window' else act[0].rstrip(' ›') if act else None
        if st == 'installed' and it.get('install') not in ('manager', 'link'):
            return {'state': 'ready', 'words': words, 'remove': True}
        return {'state': {'installed': 'ready', 'update': 'update'}.get(st, 'none' if label else 'no'), 'words': words, 'button': label}

    def _livery(self, ident):
        from . import liveries
        from .communityui import LV_BUTTON, SHORT
        a, lv = self.app, self.livery(ident)
        if lv is None:
            return {'state': 'no'}
        busy = (a._livery_busy or {}).get(lv['id'])
        if busy:
            return {'state': 'busy', 'words': busy, 'frac': (a._livery_frac or {}).get(str(lv['id'])), 'stop': True}
        st = liveries.status(lv)
        if st == 'installed':
            return {'state': 'ready', 'words': _('Installed'), 'remove': True}
        return {'state': 'none' if st in LV_BUTTON else 'no', 'words': _(SHORT.get(st, st)), 'button': LV_BUTTON.get(st)}

    def _licence(self, ident):
        lc, x = self.app.licences, self._lic(ident)
        if x is None:
            return {'state': 'no'}
        if x.get('comingSoon'):
            return {'state': 'no', 'words': _('COMING SOON')}
        made, n = lc.built_count(ident)
        words = _('%d of %d stages made on this PC') % (made, n)
        b = lc.batch or {}
        if lc.batching() and b.get('lic') == ident:
            return {'state': 'waiting' if b.get('waiting') else 'busy', 'words': lc.batch_status(), 'frac': lc.batch_fraction(),
                    'stop': not b.get('installing') or bool(b.get('waiting'))}
        if lc.phase == 'installing' and getattr(lc, 'removing', None) == ident:
            return {'state': 'busy', 'words': lc.msg}
        if b.get('done') and b.get('lic') == ident and b.get('error') and made < n:
            return {'state': 'failed', 'words': b['error'], 'button': _('TRY AGAIN'), 'remove': made > 0}
        if not n or not (x.get('open') or x.get('earned')):
            return {'state': 'ready' if made and made == n else 'no', 'remove': made > 0,
                    'words': words if made else _('Opens once the licence before it is earned')}
        if made == n:
            return {'state': 'ready', 'words': words, 'remove': True}
        return {'words': words + '  ·  ' + _('about %d GB, made on your PC') % max(1, round(LICENCE_GB * (n - made) / n)),
                'button': _('BUILD'), 'remove': made > 0}

    # ---- pressed
    def press(self, key):
        """The main button: in line (it starts at once when nothing else goes), or what it does straight away."""
        kind, ident = key
        a, st = self.app, self.status(key)
        if st['state'] in ('busy', 'queued', 'waiting') or not st['button']:
            return
        if kind == 'comm' and st['state'] == 'ready':        # (USE)
            self._use(ident)
            return
        if kind == 'livery':
            from . import liveries
            if liveries.status(self.livery(ident)) == 'page':
                a.livery_page(self.livery(ident))
                return
        if kind == 'item' and not self._in_line(self.item(ident)):
            return
        self.why.pop(key, None)
        if kind == 'lic' and (a.licences.batch or {}).get('lic') == ident:
            a.licences.batch = None                          # (what it said of the last try)
        self.queue.append(key)
        self.go()

    def _in_line(self, it):
        """A track or car: goes in line (True), after its terms when it has some; else done here (its page opened, shown
        again, its manager...: what the in-game page's button does)."""
        from tkinter import messagebox
        from . import community
        from .ig_community import action
        a = self.app
        st, how = a._community_status(it), it.get('install')
        man = (a._community_man or {}).get(it['id'])
        if not how and st in ('install', 'update'):
            return True
        if how == 'manager' and st in ('install', 'ready', 'update') and man:
            size = community.size_text((man.get('zip') or {}).get('size') or 0)
            return bool(messagebox.askyesno('ACR Daily', '\n\n'.join(x for x in (
                _('Install %s? %s to download.') % (it.get('name', it['id']), size),
                _('Its terms: %s') % it['terms'] if it.get('terms') else '') if x)))
        act = action(a, it, st)
        if act and act[0] == 'window':
            (a.community_find_tool(it) if st == 'notool' else a.community_find_wrcg())
        elif how == 'link':
            a._community_page_open(it)
        elif act and act[1]:
            act[1]()
        return False

    def _use(self, code):
        a = self.app
        a.s.setdefault('commentary', {})['lang'] = code
        a.save_settings()

    def remove(self, key):
        from tkinter import messagebox
        from . import community, saveslot
        kind, ident = key
        a = self.app
        if not self.status(key)['remove'] or key == self.now:
            return
        if kind == 'item':
            a.community_remove(self.item(ident))             # (it asks)
        elif kind == 'livery':
            a.livery_remove(self.livery(ident))
        elif kind == 'comm':
            from . import commentator
            if messagebox.askyesno('ACR Daily', _('Uninstall %s?') % self.name(key)):
                commentator.packs.uninstall(ident)
        elif a.licences.busy():
            messagebox.showinfo('ACR Daily', _('Wait until the stages being made are done.'))
        elif saveslot.game_running():
            messagebox.showinfo('ACR Daily', _('Close the game first.'))
        else:
            made, _n = a.licences.built_count(ident)
            if messagebox.askyesno('ACR Daily', _('Remove the %d stages of this licence from the game and this PC? They can '
                                                  'be built again.') % made):
                a.licences.remove(ident)
        self.why.pop(key, None)

    def stop(self, key):
        """CANCEL: out of the line, or stopped."""
        kind, ident = key
        a = self.app
        if key in self.queue:
            self.queue.remove(key)
            return
        if not self.status(key)['stop']:
            return
        if kind == 'comm':
            from . import commentator
            commentator.packs.cancel(ident)
        elif kind == 'livery':
            a.livery_cancel(self.livery(ident))
        elif kind == 'lic':
            a.licences.stop_all()
        else:
            it = self.item(ident)
            if it.get('install') == 'export' and a._export_mine(it):
                a.community_export_cancel(it)
            else:
                a.community_cancel(it)

    def stop_all(self):
        self.queue.clear()
        for key in [self.now] + list(self.waiting):
            if key is not None:
                self.stop(key)

    # ---- the line
    def active(self):
        return self.now is not None or bool(self.queue) or bool(self.waiting)

    def ended(self, key, e=None):
        """(communityui) One ended, e: why not. -> True when it is one of ours: said on its row."""
        if key != self.now and key not in self.waiting:
            return False
        if e is not None:
            it = self.item(key[1]) if key[0] == 'item' else None
            self.why[key] = self.app._community_why(it, e) if it is not None else str(e)
        return True

    def go(self):
        self.step()
        if not self._ticking and self.active():
            self._ticking = True
            self.app.root.after(TICK_MS, self._tick)

    def _tick(self):
        self.step()
        self._ticking = self.active()
        if self._ticking:
            self.app.root.after(TICK_MS, self._tick)

    def step(self):
        """The line moved on: the one going done or waiting for the player, the next started."""
        self.waiting = [k for k in self.waiting if self._on(k)]
        if self.now is not None:
            st = self.status(self.now)['state']
            if st == 'busy':
                return
            if st == 'waiting':
                self.waiting.append(self.now)
            self._clock.pop(self.now, None)
            self.now = None
        for key in list(self.queue):
            if key[0] == 'lic' and self.app.licences.busy():     # (one waits for the game to close: the others go on)
                continue
            self.queue.remove(key)
            self.now = key
            self._start(key)
            if self.status(key)['state'] in ('busy', 'waiting'):
                return
            self.now = None                                  # (said no to a question, or failed at once)

    def _on(self, key):
        return self.status(key)['state'] in ('busy', 'waiting')

    def _start(self, key):
        kind, ident = key
        a = self.app
        if kind == 'comm':
            from . import commentator
            first = commentator.bank_folder(commentator.lang_of_app(a.s)) is None
            if commentator.packs.download(ident) and first:      # (the first one here: the one the booth speaks)
                self._use(ident)
        elif kind == 'livery':
            a.livery_install(self.livery(ident))
        elif kind == 'lic':
            a.licences.build_all(ident, drive=False)
        else:
            it = self.item(ident)
            man = (a._community_man or {}).get(it['id'])
            if it.get('install') == 'manager':
                a.community_manager(it, man, auto=True)
            else:
                a.community_install(it, man)

    # ---- for the page and the launcher's front
    def left(self, key, frac, now=None):
        """How long it still takes, from how fast it goes (None: too soon to say, or not known)."""
        now = time.monotonic() if now is None else now
        if frac is None:
            self._clock.pop(key, None)
            return None
        c = self._clock.get(key)
        if c is None or frac < c[2] - 0.005:                 # (another step, from its start)
            c = self._clock[key] = [now, frac, frac]
        c[2] = frac
        t, f = now - c[0], frac - c[1]
        return (1 - frac) * t / f if t > 8 and f > 0.01 and frac < 1 else None

    def current(self):
        """(name, words, fraction, how many after it) of what goes on now, or None."""
        key = self.now or (self.waiting[0] if self.waiting else None)
        if key is None:
            return None
        st = self.status(key)
        words = st['words']
        left = self.left(key, st['frac']) if st['state'] == 'busy' else None
        if left:
            from .communityui import _span
            words += '  ·  ' + _('about %s left') % _span(left)
        return self.name(key), words, st['frac'], len(self.queue)

    def updates(self):
        """How many of the things here have a newer one out."""
        from . import commentator
        n = sum(1 for c in commentator.packs.manifest() if commentator.packs.state(c)['state'] == 'update')
        a = self.app
        for cat in ('tracks', 'cars'):
            n += sum(1 for x in a._items(cat) if a._community_status(x) == 'update')
        return n


def _size(n):
    from .community import size_text
    return size_text(int(n)) if n else ''


# ---------------------------------------------------------------------- the page
class DownloadsPage:
    def __init__(self, launcher, parent):
        self.L, self.app, self.d = launcher, launcher.app, launcher.app.downloads
        self.font, self.cond = launcher._fonts()
        self.k = launcher.app.root.winfo_fpixels('1i') / 96
        self.tab = getattr(launcher, '_dl_tab', 'comm')
        self.find, self.upto = '', LV_PAGE
        self.rows, self._shown, self._slow = {}, None, -1e9
        f = self.f = tk.Frame(parent, bg=BG)
        top = tk.Frame(f, bg=BG)
        top.pack(fill='x', padx=28, pady=(20, 10))
        tk.Label(top, text=_('DOWNLOADS'), bg=BG, fg=WHITE, font=(self.cond, 24)).pack(side='left')
        launcher._button(top, _('BACK'), launcher.close_downloads).pack(side='right')
        self.free = tk.Label(top, text='', bg=BG, fg=MUTED, font=(self.font, 10))
        self.free.pack(side='right', padx=(0, 16))
        bar = tk.Frame(f, bg=BG)
        bar.pack(fill='x', padx=28)
        self.tabs = {}
        for key, label in TABS:
            t = tk.Frame(bar, bg=BG, cursor='hand2')
            t.pack(side='left', padx=(0, 22))
            w = tk.Label(t, text=label, bg=BG, font=(self.cond, 14), cursor='hand2')
            w.pack()
            line = tk.Frame(t, bg=BG, height=3)
            line.pack(fill='x', pady=(4, 0))
            for x in (t, w):
                x.bind('<Button-1>', lambda _e, key=key: self.show(key))
            self.tabs[key] = (w, line, label)
        tk.Frame(f, bg=LINE2, height=1).pack(fill='x', padx=28)
        # what goes on now, under every tab (packed before the list: it keeps its place on a small window)
        low = self.low = tk.Frame(f, bg=PANEL2, highlightthickness=1, highlightbackground=LINE2)
        low.pack(side='bottom', fill='x', padx=28, pady=(10, 20))
        line = tk.Frame(low, bg=PANEL2)
        line.pack(fill='x', padx=16, pady=(12, 0))
        self.now_name = tk.Label(line, bg=PANEL2, fg=WHITE, font=(self.cond, 14), anchor='w')
        self.now_name.pack(side='left')
        self.stop = launcher._button(line, _('STOP'), self.d.stop_all)
        self.after = tk.Label(line, bg=PANEL2, fg=MUTED, font=(self.font, 10))
        self.now_words = tk.Label(low, bg=PANEL2, fg=SOFT, font=(self.font, 10), anchor='w', justify='left',
                                  wraplength=round(800 * self.k))
        self.now_words.pack(fill='x', padx=16, pady=(4, 12))
        from .launcher import Bar
        self.bar = Bar(low)
        self.head = tk.Frame(f, bg=BG)
        self.head.pack(fill='x', padx=28, pady=(12, 0))
        from .tiles import ScrollArea
        self.area = ScrollArea(f, BG)
        self.area.outer.pack(fill='both', expand=True, padx=(28, 22), pady=(6, 0))
        self.show(self.tab)

    # ---- a tab
    def show(self, tab):
        self.tab = self.L._dl_tab = tab
        self.upto = LV_PAGE
        for key, (w, line, _l) in self.tabs.items():
            w.configure(fg=WHITE if key == tab else FG2)
            line.configure(bg=ACC if key == tab else BG)
        for w in self.head.winfo_children():
            w.destroy()
        note = {'comm': _('The voices of WATCH and TV. Download the languages you want, then USE one.'),
                'tracks': _('Tracks made by the community. They are in the game\'s rally selection once they are in.'),
                'cars': _('Cars made by the community.'),
                'liveries': _('Painted by the drivers, ready for your car'),
                'lic': _('The stages of the licence tests, made on your PC from your own game. The game doesn\'t need to run for this.')}[tab]
        tk.Label(self.head, text=note, bg=BG, fg=FG2, font=(self.font, 10), anchor='w', justify='left',
                 wraplength=round((480 if tab == 'liveries' else 820) * self.k)).pack(side='left')
        if tab == 'liveries':
            e = self.entry = tk.Entry(self.head, bg=PANEL, fg=WHITE, insertbackground=WHITE, relief='flat', font=(self.font, 10),
                                      width=26, highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACC)
            e.insert(0, self.find)
            e.pack(side='right', ipady=4)
            tk.Label(self.head, text=_('Find a car, livery or painter'), bg=BG, fg=MUTED, font=(self.font, 9)).pack(side='right', padx=(0, 8))
            e.bind('<KeyRelease>', lambda _e: self._found(e.get()))
        self._shown = None
        self.draw()

    def _found(self, words):
        if words.strip().lower() != self.find.strip().lower():
            self.find, self.upto = words, LV_PAGE
            self.draw()

    def keys(self):
        """The tab's things, in order, and how many more there are."""
        a = self.app
        if self.tab == 'comm':
            from . import commentator
            return [('comm', c) for c in commentator.LANG_NAMES if c in commentator.packs.manifest()
                    or commentator.packs.state(c)['state'] == 'shipped'], 0
        if self.tab in ('tracks', 'cars'):
            return [('item', str(x['id'])) for x in a._items(self.tab)], 0
        if self.tab == 'lic':
            return [('lic', x['id']) for x in (a.licences.data or {}).get('licences') or []], 0
        want = self.find.strip().lower().split()
        xs = [x for x in (a.liveries_data or {}).get('liveries') or []
              if all(w in ' '.join(str(x.get(k) or '') for k in ('title', 'carName', 'author')).lower() for w in want)]
        xs.sort(key=lambda x: (-(x.get('stars') or 0), -(x.get('votes') or 0), -(x.get('published') or 0)))
        # (the ones going on first: seen without looking for them)
        on = [k for k in ([self.d.now] if self.d.now else []) + self.d.waiting + self.d.queue if k[0] == 'livery']
        ks = on + [k for k in (('livery', str(x['id'])) for x in xs) if k not in on]
        return ks[:self.upto], max(0, len(ks) - self.upto)

    def draw(self):
        """The page as it is now (every half second, launcher._refresh_downloads)."""
        keys, more = self.keys()
        sig = (self.tab, tuple(keys), more)
        if sig != self._shown:
            self._shown = sig
            for w in self.area.inner.winfo_children():
                w.destroy()
            self.rows = {}
            for key in keys:
                self.rows[key] = self._row(key)
            if not keys:
                a = self.app
                text = {'tracks': a.community_msg or (_('No tracks yet. They will be here as the community makes them.')
                                                      if a.community_data is not None else _('Loading…')),
                        'cars': a.community_msg or (_('No cars yet. They will be here as the community makes them.')
                                                    if a.community_data is not None else _('Loading…')),
                        'liveries': a.liveries_msg or (_('Nothing found.') if a.liveries_data is not None else _('Loading…')),
                        }.get(self.tab, _('Loading…'))
                tk.Label(self.area.inner, text=text, bg=BG, fg=MUTED, font=(self.font, 11), anchor='w').pack(fill='x', pady=20)
            if more:
                def on():
                    self.upto += LV_PAGE
                    self.draw()
                self.L._button(self.area.inner, _('SHOW MORE') + '  (%d)' % more, on).pack(anchor='w', pady=(4, 16))
        for key, r in self.rows.items():
            self._fill(key, r)
        self._foot()

    def _about(self, key):
        """A row's second line: whose it is, what it is."""
        kind, ident = key
        if kind == 'comm':
            from . import commentator
            return (commentator.packs.manifest().get(ident) or {}).get('label', '').title()
        if kind == 'item':
            x = self.d.item(ident) or {}
            by, what = x.get('author') or '', x.get('subtitle') or ''
            if by and what.startswith(by):                   # ('Oxmod · 2.7 km · gravel': whose it is, said once)
                what = what[len(by):].lstrip(' ·')
            return '  ·  '.join(w for w in (_('by %s') % by if by else '', what) if w)
        if kind == 'livery':
            x = self.d.livery(ident) or {}
            from . import liveries
            return '  ·  '.join(w for w in (x.get('carName') or x.get('car') or '', _('by %s') % x.get('author', ''),
                                            liveries.stars_text(x) if x.get('votes') else '', x.get('hostName') or '') if w)
        about = (self.d._lic(ident) or {}).get('about') or ''
        return about.split('. ')[0].rstrip('.') + '.' if '. ' in about else about

    def _credits(self, key):
        """Who made it, as they ask to be named: whole, never cut."""
        x = (self.d.item(key[1]) if key[0] == 'item' else None) or {}
        return _('Credits: %s') % x['credits'] if x.get('credits') else ''

    def _row(self, key):
        box = tk.Frame(self.area.inner, bg=PANEL)
        box.pack(fill='x', pady=(0, 8), padx=(0, 6))
        line = tk.Frame(box, bg=PANEL)
        line.pack(fill='x')
        r = {'box': box, 'pic': None, 'key': None}
        if key[0] in ('item', 'livery'):
            r['pic'] = tk.Label(line, bg=PANEL2, bd=0)
            blank = tk.PhotoImage(master=box, width=round(THUMB[0] * self.k), height=round(THUMB[1] * self.k))
            r['pic'].configure(image=blank)
            r['pic'].image = blank
            r['pic'].pack(side='left')
        right = tk.Frame(line, bg=PANEL)
        right.pack(side='right', padx=(8, 14))
        r['out'] = self.L._button(right, '✕', lambda: self.d.remove(key), size=10)
        r['stop'] = self.L._button(right, _('CANCEL'), lambda: self.d.stop(key))
        r['go'] = self.L._button(right, '', lambda: self._press(key), primary=True)
        mid = tk.Frame(line, bg=PANEL)
        mid.pack(side='left', fill='x', expand=True, padx=14, pady=8)
        tk.Label(mid, text=self.d.name(key), bg=PANEL, fg=WHITE, font=(self.cond, 13), anchor='w').pack(fill='x')
        about = ' '.join(self._about(key).split())
        if about:
            tk.Label(mid, text=about, bg=PANEL, fg=FG2, font=(self.font, 9), anchor='w', justify='left',
                     wraplength=round(540 * self.k)).pack(fill='x')
        by = self._credits(key)
        if by:
            tk.Label(mid, text=by, bg=PANEL, fg=MUTED, font=(self.font, 8), anchor='w', justify='left',
                     wraplength=round(540 * self.k)).pack(fill='x')
        r['words'] = tk.Label(mid, text='', bg=PANEL, fg=MUTED, font=(self.font, 9), anchor='w', justify='left',
                              wraplength=round(520 * self.k))
        r['words'].pack(fill='x')
        from .launcher import Bar
        r['bar'] = Bar(box, h=6)
        return r

    def _press(self, key):
        self.d.press(key)
        self.draw()

    def _fill(self, key, r):
        st = self.d.status(key)
        state = st['state']
        words = st['words']
        if state == 'busy':
            left = self.d.left(key, st['frac'])
            if left:
                from .communityui import _span
                words += '  ·  ' + _('about %s left') % _span(left)
        r['words'].configure(text=words, fg={'busy': SOFT, 'waiting': WAIT, 'failed': BAD, 'ready': GOOD, 'update': WAIT,
                                             'queued': SOFT}.get(state, MUTED))
        if st['button']:
            r['go'].configure(text=st['button'])
        for w, on in ((r['go'], bool(st['button'])), (r['stop'], st['stop']), (r['out'], st['remove'])):
            if on and not w.winfo_manager():
                w.pack(side='right', padx=(8, 0))
            elif not on and w.winfo_manager():
                w.pack_forget()
        # (a bar for each one going on: empty but moving while it isn't known how far)
        self.L._show_bar(r['bar'], (st['frac'] or 0.0) if state == 'busy' else 0.0 if state == 'queued' else None, side='bottom')
        r['bar'].still = state == 'queued'
        if r['pic'] is not None and r['key'] is None:
            self._picture(key, r)

    def _picture(self, key, r):
        x = self.d.item(key[1]) if key[0] == 'item' else self.d.livery(key[1])
        x = x or {}
        own = x.get('photo') if photos.has(x.get('photo')) else None
        k = photos.fetch(x.get('image') or x.get('shot')) or own
        im = photos.thumb(r['pic'], k, round(THUMB[0] * self.k), round(THUMB[1] * self.k)) if k else None
        if im is not None:
            r['pic'].configure(image=im)
            r['pic'].image, r['key'] = im, k

    def _foot(self):
        c = self.d.current()
        if c is None:
            self.now_name.configure(text=_('Nothing is downloading'), fg=FG2)
            self.now_words.configure(text=_('Pick as many as you want: they are done one after another.'))
            self.after.configure(text='')
        else:
            name, words, frac, after = c
            self.now_name.configure(text=name, fg=WHITE)
            self.now_words.configure(text=words + ('  ·  %d%%' % int(100 * frac) if frac is not None and '%' not in words else ''))
            self.after.configure(text=_('In line: %d') % after if after else '')
        for w, on in ((self.stop, c is not None), (self.after, c is not None and c[3] > 0)):
            if on and not w.winfo_manager():
                w.pack(side='right', padx=(12, 0))
            elif not on and w.winfo_manager():
                w.pack_forget()
        self.L._show_bar(self.bar, (c[2] or 0.0) if c else None, padx=16, pady=(0, 14))
        for tab, (w, _line, label) in self.tabs.items():
            n = self._going(tab)
            w.configure(text=label + ('  %d' % n if n else ''))
        now = time.monotonic()
        if now - self._slow > 5:
            self._slow = now
            self.free.configure(text=self._free())

    def _going(self, tab):
        """How many of a tab's things go on or are in line: beside its name."""
        n = 0
        for kind, ident in ([self.d.now] if self.d.now else []) + self.d.waiting + self.d.queue:
            if kind == 'item':
                n += any(str(x['id']) == ident for x in self.app._items(tab)) if tab in ('tracks', 'cars') else 0
            else:
                n += {'comm': 'comm', 'livery': 'liveries', 'lic': 'lic'}[kind] == tab
        return n

    def _free(self):
        from . import settings
        out = []
        for path in (self.app._community_game, settings.DIR):
            drive = os.path.splitdrive(os.path.abspath(path))[0] if path else ''
            if drive and drive not in [d for d, _n in out]:
                try:
                    out.append((drive, shutil.disk_usage(drive + os.sep).free))
                except OSError:
                    pass
        return '   '.join(_('%s free on %s') % (_size(n), d) for d, n in out)
