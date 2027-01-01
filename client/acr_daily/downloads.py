"""The download manager (the user, 16 Dec 2026: "instead of community and licences just have 'download manager' in the app,
have multiple tabs to download stuff - commentary, tracks, all community, licence", "make sure each has some progress bars
stuff so it's clear to the user"): everything that is downloaded or made on this PC in one place, on the launcher.

Downloads: one line of things to do, one after another, whatever their kind. Each is done by what the in-game pages use
(the same files, the same checks, so nothing is had twice): a commentary language (commentator.packs), a community track
or car and a livery (communityui.py), a licence's stages (licences.build_all). It says where each one stands: not here,
in line, going (its words, how far, how long still), waiting for the player (the game to close, a page in the browser),
here, an update out, or why it failed (no window pops up for each: the row says it).

DownloadsPage: the page over the launcher: the tabs, a row per thing with a bar of its own while it goes, and at the
bottom what is going on now, seen from every tab (nothing there while nothing does), and FOLDERS. Each track, car, livery
and setup has its stars, given with a click on them (stars.py), and one place for its button, as wide on every row. LIVERIES are picked by car, as in the game (the user, 16 Dec 2026: "the
liveries should be like in game, so you can filter cars etc. not a whole list"): the cars first, then one's liveries.
SETUPS: the car setups the drivers share (setupsui.py).

The in-game pages send here for everything but liveries and what DRIVE needs (the user, the same day): a track DRIVE asks
for goes at once, beside the line (beside()), and is seen here too.

Where they are kept: the player's to pick (FOLDERS; dlfolder.py), what is here already moved along with it, in the
background, nothing else started meanwhile.
"""
import contextlib
import os
import shutil
import threading
import time
import tkinter as tk
import webbrowser

from . import dlfolder, opener, photos, settings, setupprogress, trackfilter
from .i18n import _, n_
from .stars import Stars, weight
from .trackfilter import put

BG, PANEL, PANEL2, LINE2 = '#0A0A0B', '#141417', '#1C1C21', '#2B2B31'
WHITE, SOFT, FG2, MUTED = '#F4F4F5', '#D4D4D8', '#A1A1AA', '#85858E'
ACC, GOOD, BAD, WAIT = '#E30613', '#30D158', '#FF6961', '#FFD60A'
# (the user, 22 Dec 2026: "for launcher, move commentary tab between licences and my mods"; it opens on the first)
TABS = (('tracks', _('TRACKS')), ('cars', _('CARS')), ('liveries', _('LIVERIES')), ('setups', _('SETUPS')),
        ('lic', _('LICENCES')), ('comm', _('COMMENTARY')), ('mods', _('MY MODS')))
ITEM_TABS = ('tracks', 'cars')
SIZE = (900, 720)
TICK_MS = 400
LV_PAGE = 30                    # liveries shown at a time (SHOW MORE)
EVERY = '*'                     # LIVERIES: every car's in one list
SIZES_S = 30                    # what the downloads' folder and the game's ~mods hold: measured again at most this often
TILE, TILES = (268, 151), 3     # LIVERIES: a picture's size, how many beside each other
THUMB = (112, 63)
STARS_W = 128                   # the room a row's stars have beside its button
LICENCE_GB = 18                 # a licence's fifteen stages (remix.STAGE_GB)


def _school_open(app):
    """The school's row for this player: they have it or its zip (school.School.unlocked); COMING SOON to the others."""
    from . import school
    try:
        return school.of(app).unlocked()
    except Exception:
        return False

class Downloads:
    """The line, and where each thing stands. A key: (kind, id), kind 'comm' | 'item' | 'livery' | 'lic'."""

    def __init__(self, app):
        self.app = app
        self.queue = []              # keys still to do, in order
        self.now = None              # the one going
        self.waiting = []            # started, and now waiting for the player (the game, a page): the next ones go on
        self.why = {}                # key -> why it failed, until it is tried again
        self.asked = set()           # the ones DRIVE started (beside): the player is in the game, so what happens is said there
        self._stood = setupprogress.Stood()     # (the bars that stand still say they are still working)
        self._clock = {}             # key -> [time, fraction at that time, the last one]
        self._ticking = False
        self.moving = None           # the downloads on their way to another folder: {to, done, total, stop, over, error, left}
        from .modsui import Mods
        self.mods = Mods(app)        # how each mod in the game is, one added by hand (modsui.py)
        self.moved = None            # how the last move ended: (words, went well)

    # ---- what there is
    def item(self, ident):
        a = self.app
        return next((x for cat in ITEM_TABS for x in a._items(cat) if str(x['id']) == ident), None)

    def livery(self, ident):
        return next((x for x in (self.app.liveries_data or {}).get('liveries') or [] if str(x['id']) == ident), None)

    def name(self, key):
        kind, ident = key
        if kind == 'school':
            from . import school
            return school.NAME
        if kind == 'lang':
            from . import langpack
            return langpack.NAME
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
        s = {'comm': self._comm, 'item': self._item, 'livery': self._livery, 'lic': self._licence,
             'school': self._school, 'lang': self._lang}[key[0]](key[1])
        s = dict({'state': 'none', 'words': '', 'frac': None, 'button': None, 'remove': False, 'stop': False, 'dot': None}, **s)
        if key in self.queue and s['state'] not in ('busy', 'waiting'):
            s.update(state='queued', words=_('Queued'), button=None, remove=False, stop=True)
        elif key in self.why and s['state'] in ('none', 'update'):
            s.update(state='failed', words=self.why[key], button=_('TRY AGAIN'))
        if s['state'] != 'busy':
            self._stood.over(key)
        else:
            more = self._stood.on(key, s['words'])
            if more:
                s['words'] = '  ·  '.join(x for x in (s['words'], more) if x)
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
            return {'state': 'failed', 'words': _('Error: %s') % (st.get('error') or '?'), 'button': _('TRY AGAIN'),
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
        from .communityui import action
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
        words = '  ·  '.join(x for x in (_(SHORT.get(st, st)), size if st in ('install', 'update') else '',
                                       _('free sign-up on %s') % it['signup'] if it.get('signup') and st in ('install', 'update') else '') if x)
        has, new = self._version(i) if st in ('installed', 'update') else '', str(man.get('version') or '')
        if has:                                          # (which one is here, and which one is to be had)
            words += '  ·  ' + _('version %s') % (has if st == 'installed' or not new or new == has else '%s → %s' % (has, new))
        act = action(a, it, st)
        label = EXPORT_BUTTON.get(st) if act and act[0] == 'window' else act[0].rstrip(' ›') if act else None
        theirs = it.get('install') == 'launcher'         # (in the game, but not by this app: it takes nothing of it out)
        if theirs and it.get('members') and st == 'maker':
            words = _('For its maker’s supporters')
        if st == 'installed' and it.get('install') not in ('manager', 'link'):
            miss = a._list_missing(it)                   # (an overtake.gg set the game's Rally Weekend hasn't yet)
            if miss is not None:
                if getattr(a, '_lists_tools_busy', False) or getattr(a, '_lists_busy', False):
                    job = setupprogress.current() if getattr(a, '_lists_busy', False) else None
                    f = job.fraction() if job is not None else getattr(a, '_lists_tools_frac', None)
                    late = job.late() if job is not None else None
                    return {'state': 'busy', 'words': _('Installed') + '  ·  ' + miss + (' %d%%' % int(f * 100) if f is not None else '') +
                            ('  ·  ' + setupprogress.still(late) if late is not None else ''),
                            'frac': f}
                return {'state': 'failed', 'remove': not theirs, 'button': _('TRY AGAIN'), 'listfix': True, 'dot': 'bad',
                        'words': _('Installed, but not in the game yet.') + '  ' + (
                            miss or _('Close Assetto Corsa Rally: ACR Daily then adds it to the game.'))}
            if theirs:
                return {'state': 'ready', 'words': words, 'button': label, 'dot': 'good'}
            dot, why = self.mods.health.get(str(i)) or ('good', '')
            words = '  ·  '.join(x for x in (words, self._to_drive(it)) if x)
            fix = dot == 'bad' and bool(man) and not it.get('install')
            return {'state': 'ready', 'words': why or words, 'remove': True, 'dot': dot, 'button': _('REPAIR') if fix else None,
                    'repair': fix}
        if label:
            words = '  ·  '.join(x for x in (words, self._to_drive(it, here=False)) if x)
        return {'state': {'installed': 'ready', 'update': 'update'}.get(st, 'none' if label else 'no'), 'words': words, 'button': label,
                'remove': st == 'update' and not it.get('install')}      # (older items it takes the place of go this way too)

    def _version(self, ident):
        """The version of an item the app put in, as its package calls it, or ''."""
        from . import community, tcstage
        game = getattr(self.app, '_community_game', None)
        if not game:
            return ''
        rec = community.record(game).get(ident) or next(iter(tcstage.of_item(game, ident).values()), None) or {}
        return str(rec.get('version') or '')

    @staticmethod
    def _to_drive(it, here=True):
        """A mod I sent in that isn't up yet: what I have to do with it now. ('' for any other)"""
        from . import drivermods
        t = drivermods.test(it)
        if not t:
            return ''
        if t.get('ready'):
            return _('Under review by an admin.')
        if it.get('kind') == 'car':
            return _('Test run required: complete one clean run on any stage without resets. The review begins '
                     'afterwards.') if here \
                else _('Install it and complete one clean run. The review begins afterwards.')
        if not here:
            return n_('Install it and complete its %d stage once. The review begins afterwards.',
                      'Install it and complete each of its %d stages once. The review begins afterwards.', t['total']) % t['total']
        return _('Test run required: complete each of its stages once without resets.') + ' ' + drivermods.progress(t)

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


    def _school(self, _ident):
        """SAPPORO TEINE RALLY SCHOOL (school.py): its package checked, unpacked and its script run, all on this PC."""
        from . import school
        sc = school.of(self.app)
        if sc.busy:
            return {'state': 'busy', 'words': sc.busy, 'frac': sc.frac, 'stop': sc.can_stop()}
        st = sc.state()
        if sc.error and st != 'ready':
            return {'state': 'failed', 'words': sc.error, 'button': _('TRY AGAIN'), 'remove': st != 'none'}
        if st == 'ready':
            return {'state': 'ready', 'words': _('Installed') + '  ·  ' + _('in the game: SCHOOL'), 'remove': True}
        if st == 'update':
            if not school.available():
                # (its new zip not here yet: say which, not an UPDATE that then can't find it; uzu, 18 Dec 2026)
                return {'state': 'update', 'remove': True,
                        'words': _('School %s is out: download %s from the link you were given into your Downloads '
                                   'folder, then UPDATE shows here.') % (school.PACKAGE['version'], school.PACKAGE['file'])}
            return {'state': 'update', 'words': _('An update is ready.'), 'button': _('UPDATE'), 'remove': True}
        if st == 'broken':
            return {'words': _('The game was updated, or files of it are gone: install it again.'), 'button': _('INSTALL'),
                    'remove': True}
        miss = school.near_miss() if not school.available() else None
        if miss:
            # (named like it, but not it: this version cut short, or another version's zip, e.g. 0.9.1's still in
            # Downloads after 0.9.3: the user's friend, 17 Dec 2026; 18 Dec 2026)
            mb, want = miss[1] / 1e6, school.PACKAGE['size'] / 1e6
            why = (_('%s is only %d MB of %d MB: its download did not finish. Download it again.') % (
                os.path.basename(miss[0]), mb, want)) if miss[1] < school.PACKAGE['size'] and \
                school.PACKAGE['version'] in os.path.basename(miss[0]) else \
                (_('%s is not the school version %s this app needs (%s).') % (
                    os.path.basename(miss[0]), school.PACKAGE['version'], school.PACKAGE['file']))
            return {'state': 'no', 'words': why}
        if not school.available():
            # (its package isn't public: those who play get its link from its author or the one who asked them, put the
            # zip in their Downloads folder, and it is found there: the user, 17 Dec 2026, "keep it link private")
            return {'state': 'no', 'words': _('Download %s from the link you were given into your Downloads folder: '
                                              'INSTALL shows here once it is there.') % school.PACKAGE['file']}
        return {'words': _('Built on your PC from your own game in about two minutes. Needs %d GB free.') % school.FREE_GB,
                'button': _('INSTALL')}

    def _lang(self, _ident):
        """Uzu Rally Lab's Japanese for the game itself (langpack.py)."""
        from . import langpack
        lp = langpack.of(self.app)
        if lp.busy:
            return {'state': 'busy', 'words': lp.busy, 'frac': lp.frac, 'stop': lp.can_stop()}
        if not lp.game():
            return {'state': 'no', 'words': _("Can't find the game.")}
        st = lp.state()
        there = st != 'none'
        if lp.error:
            return {'state': 'failed', 'words': lp.error, 'button': _('TRY AGAIN') if st != 'ready' else None, 'remove': there}
        if st == 'ready':
            return {'state': 'ready', 'remove': True,
                    'words': _('Installed') + '  ·  ' + _("Pick it in the game's settings: Text Language, Co-Driver Language.")}
        if not langpack.fits(lp.game()):
            return {'state': 'no', 'words': _('Made for another version of the game: wait for a newer one.'), 'remove': there}
        if st == 'update':
            return {'state': 'update', 'words': _('An update is ready.'), 'button': _('UPDATE'), 'remove': True}
        if st == 'broken':
            return {'words': _('The game was updated, or files of it are gone: install it again.'), 'button': _('INSTALL'),
                    'remove': True}
        return {'words': _size(langpack.PACK['zip']['size']), 'button': _('INSTALL')}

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
        if lc.phase in ('fetching', 'building', 'installing') and not lc.batching() and any(
                t.get('test') == lc.test for t in x.get('tests') or []):     # (one test's stage, DRIVE in the game)
            return {'state': 'busy', 'words': '  ·  '.join(w for w in (words, lc.msg) if w)}
        if b.get('done') and b.get('lic') == ident and b.get('error') and made < n:
            return {'state': 'failed', 'words': b['error'], 'button': _('TRY AGAIN'), 'remove': made > 0}
        if not n or not (x.get('open') or x.get('earned')):
            return {'state': 'ready' if made and made == n else 'no', 'remove': made > 0,
                    'words': words if made else _('Requires the previous licence')}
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
        if kind == 'item' and st.get('listfix'):             # (installed, not in the game yet: the tools and the list)
            from tkinter import messagebox
            from . import community
            from .communityui import CLOSE_GAME
            if community.game_running():
                messagebox.showinfo('ACR Daily', CLOSE_GAME)
                return
            a.lists_retry()
            return
        if not self.moving and dlfolder.ready():             # (its drive isn't plugged in)
            self.why[key] = dlfolder.ready()
            return
        if kind == 'livery':
            from . import liveries
            if liveries.status(self.livery(ident)) == 'page':
                a.livery_page(self.livery(ident))
                return
        if kind == 'item' and not st.get('repair') and not self._in_line(self.item(ident)):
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
        from .communityui import action
        a = self.app
        st, how = a._community_status(it), it.get('install')
        man = (a._community_man or {}).get(it['id'])
        if not how and st in ('install', 'update'):
            return True
        if how == 'manager' and st in ('install', 'ready', 'update') and man:
            size = community.size_text((man.get('zip') or {}).get('size') or 0)
            return not it.get('terms') or bool(messagebox.askyesno('ACR Daily', '\n\n'.join((      # (only its terms need a yes)
                _('Install %s? %s to download.') % (it.get('name', it['id']), size), _('Its terms: %s') % it['terms']))))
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
        if not self.status(key)['remove'] or key == self.now or self.moving:
            return
        if kind == 'item':
            a.community_remove(self.item(ident))
        elif kind == 'livery':
            a.livery_remove(self.livery(ident))
        elif kind == 'comm':
            from . import commentator
            commentator.packs.uninstall(ident)
        elif kind == 'school':
            from . import school
            if saveslot.game_running():
                messagebox.showinfo('ACR Daily', _('Close the game first.'))
            else:
                school.of(a).uninstall()
        elif kind == 'lang':
            from . import langpack
            if saveslot.game_running():
                messagebox.showinfo('ACR Daily', _('Close the game first.'))
            elif messagebox.askyesno('ACR Daily', _("Uninstall %s? If you use it, first pick another Text Language and Co-Driver "
                                                    "Language in the game's settings.") % self.name(key)):
                langpack.of(a).uninstall()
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
        elif kind == 'school':
            from . import school
            school.of(a).stop()
        elif kind == 'lang':
            from . import langpack
            langpack.of(a).stop()
        else:
            it = self.item(ident)
            if it.get('install') == 'export' and a._export_mine(it):
                a.community_export_cancel(it)
            else:
                a.community_cancel(it)

    def stop_all(self):
        self.queue.clear()
        if self.moving:
            self.moving['stop'] = True
        for key in [self.now] + list(self.waiting):
            if key is not None:
                self.stop(key)

    # ---- the line
    def active(self):
        return self.now is not None or bool(self.queue) or bool(self.waiting) or self.moving is not None

    def ended(self, key, e=None):
        """(communityui) One ended, e: why not. -> True when it is one of ours: said on its row."""
        if key != self.now and key not in self.waiting:
            return False
        if e is not None:
            it = self.item(key[1]) if key[0] == 'item' else None
            self.why[key] = self.app._community_why(it, e) if it is not None else str(e)
        if key in self.asked:
            self.asked.discard(key)
            return False
        return True

    def beside(self, key, start):
        """DRIVE needs it (start(): what gets it going): now, not after what is in line, and seen here like the others."""
        if key in self.queue:
            self.queue.remove(key)
        self.why.pop(key, None)
        self.asked.add(key)
        start()
        if key != self.now and key not in self.waiting and self._on(key):
            self.waiting.append(key)
        if not self._on(key):
            self.asked.discard(key)
        self.go()

    def todo(self, tab, only=None):
        """INSTALL ALL: the tab's tracks or cars that only need pressing. Of two versions of one car (`swap`: only one fits
        in the game), the one there stays; with neither there, the first. only: just these keys (TRACKS' filter)."""
        out = []
        items = self.app._items(tab)
        taken = {str(x['id']) for x in items if self.app._community_status(x) in ('installed', 'update')}
        for x in items:
            key = ('item', str(x['id']))
            if only is not None and key not in only:
                continue
            rep = ((self.app._community_man or {}).get(x['id']) or {}).get('replaces') or {}
            if rep.get('swap') and taken & {str(i) for i in rep.get('items') or ()}:
                continue
            st = self.app._community_status(x)
            if x.get('mod') and st == 'install':             # (a driver's mod: picked one by one, never all of them at once)
                continue
            if not x.get('install') and st in ('install', 'update') and self.status(key)['button']:
                out.append(key)
                taken.add(key[1])
        return out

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
        self.asked &= set(self.waiting) | {self.now}
        if self.moving is not None:                          # (the folder first: what is in line then goes to the new one)
            if not self.moving['over']:
                return
            self._move_ended()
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
        elif kind == 'school':
            from . import school
            school.of(a).install()
        elif kind == 'lang':
            from . import langpack
            langpack.of(a).install()
        else:
            it = self.item(ident)
            man = (a._community_man or {}).get(it['id'])
            if it.get('install') == 'manager':
                a.community_manager(it, man, auto=True)
            else:
                a.community_install(it, man)

    # ---- the folder they are kept in (dlfolder.py)
    def cant_move(self):
        """Why the folder can't be changed now, or None: nothing may be reading or writing there."""
        from . import commentator, saveslot
        a = self.app
        sc = getattr(a, 'school', None)
        if self.active() or a.licences.busy() or any((getattr(a, n, None) or {}) for n in (
                '_community_busy', '_community_pending', '_livery_busy', '_export_now')) or getattr(sc, 'busy', None) or getattr(
                getattr(a, 'langpack', None), 'busy', None) or any(
                commentator.packs.state(c)['state'] in ('downloading', 'removing') for c in commentator.packs.manifest()):
            return _('Wait until the downloads are done, then change the folder.')
        if saveslot.game_running():
            return _('Close the game first.')
        return None

    def move_to(self, folder):
        """The downloads to another folder (dlfolder.target()'s), in the background."""
        m = self.moving = {'from': dlfolder.root(), 'to': folder, 'done': 0, 'total': 0, 'stop': False, 'over': False, 'error': None,
                           'left': False}
        self.moved = None
        self.why.clear()

        def tell(done, total):
            m['done'], m['total'] = done, total

        def let_go():
            from . import commentator
            b = commentator._booth
            if b is not None and b.bank is not None:         # (the voices' files: the booth takes the new ones next time)
                commentator.release(b.bank.lang)

        def go():
            try:
                m['left'] = not dlfolder.move(folder, tell, lambda: m['stop'], let_go)
            except dlfolder.FolderError as e:
                m['error'] = e
            except Exception as e:
                m['error'] = dlfolder.FolderError(str(e) or e.__class__.__name__)
            m['over'] = True
        threading.Thread(target=go, daemon=True, name='downloads-folder').start()
        self.go()

    def _move_ended(self):
        m, self.moving = self.moving, None
        self._clock.pop('folder', None)
        if m['error'] is not None:
            self.moved = (str(m['error']), m['error'].stopped)
            return
        self.moved = ((_('Moved. Some old files were in use: they are deleted the next time you open DOWNLOADS.') if m['left']
                       else _('Done: your downloads are in %s.') % m['to']), True)
        from . import settings, stageexport
        a = self.app
        for s in (settings.load(), a.s):                     # (the Stage Export Tool, when it is one of them: where it is now)
            was = s.get(stageexport.SETTING)
            if was and dlfolder._inside(was, os.path.join(m['from'], 'tools')):
                s[stageexport.SETTING] = os.path.join(m['to'], os.path.relpath(was, m['from']))
                if s is a.s:
                    a.save_settings()
                else:
                    settings.save(s)
        env = getattr(a, '_export_env', None)
        if env:
            a._export_env = {k: os.path.join(m['to'], os.path.relpath(v, m['from'])) if k in ('tool', 'toolZip') and v and any(
                dlfolder._inside(v, os.path.join(m['from'], t)) for t in dlfolder.FOLDERS) else v for k, v in env.items()}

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
        if self.moving is not None:
            m = self.moving
            f = m['done'] / m['total'] if m['total'] else None
            words = _('%s of %s') % (_size(m['done']) or '0 MB', _size(m['total'])) if m['total'] else _('Checking the folder…')
            left = self.left('folder', f)
            if left:
                from .communityui import _span
                words += '  ·  ' + _('about %s left') % _span(left)
            return _('Moving your downloads'), words, f, len(self.queue)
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
        for cat in ITEM_TABS:
            n += sum(1 for x in a._items(cat) if a._community_status(x) == 'update')
        return n


_SIZES = {}                     # the downloads' folder -> its bytes, as last measured (DownloadsPage._measure)


def _tree_size(top):
    """Bytes in the downloads' folders under top (dlfolder.FOLDERS, the files it keeps in the app's folder left out as
    dlfolder.files does), by scandir: its entries' sizes come with the listing on Windows, no look at each file."""
    total = 0
    for name in dlfolder.FOLDERS:
        base = os.path.join(top, name)
        stack = [base]
        while stack:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_dir(follow_symlinks=False):
                                stack.append(e.path)
                            elif not dlfolder._kept(name, os.path.relpath(e.path, base)):
                                total += e.stat(follow_symlinks=False).st_size
                        except OSError:
                            pass
            except OSError:
                pass
    return total


def _size(n):
    from .community import size_text
    return size_text(int(n)) if n else ''


# ---------------------------------------------------------------------- the page
class DownloadsPage:
    SLICE_S = 0.03               # a long list is made this long at a time, the window answering in between; None: all at once
    FIRST = 7                    # ... after these rows, more than fit in the window

    def __init__(self, launcher, parent):
        self.L, self.app, self.d = launcher, launcher.app, launcher.app.downloads
        self.font, self.cond = launcher._fonts()
        self.k = launcher.app.root.winfo_fpixels('1i') / 96
        self.tab = getattr(launcher, '_dl_tab', TABS[0][0])
        self.find, self.upto = '', LV_PAGE
        self.car, self.sort = getattr(launcher, '_dl_car', ''), 'top'    # LIVERIES: '' the cars, 'here' the installed ones, EVERY
        self.rows, self._shown, self._slow = {}, None, -1e9
        self._todo, self._making, self._grid, self._end = [], None, None, None     # (rows still to be made: _more_rows)
        self._drawing = None                                 # (the pictures' next turn: _pictures)
        # TRACKS: what they are narrowed down to (trackfilter.py), and the ones whose credits are open
        # (CARS have theirs)
        if getattr(launcher, '_dl_filter', None) is None:
            launcher._dl_filter = trackfilter.kept(self.app.s, 'tracks')
        if getattr(launcher, '_dl_cars', None) is None:
            launcher._dl_cars = trackfilter.kept(self.app.s, 'cars')
        self.filter, self.tbar, self.wide = launcher._dl_filter, None, set()
        self.rank = {}                                       # (top rated, as it was when the list was opened: _rank)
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
        # the last line: a word of help or what went wrong, and FOLDERS: where the downloads are and another folder picked (the
        # user, 17 Dec 2026: "allow the user to pick where to choose downloads (not just disk c)"), and where what's installed is:
        # the game's own folder (a player who moved the downloads off a full C: found the community folder empty and asked where the
        # tracks were, #160). In a menu: four lines of paths and three buttons took a fifth of the window, whatever one came for
        where = self.last = tk.Frame(f, bg=BG)
        where.pack(side='bottom', fill='x', padx=28, pady=(10, 16))
        self.folders = launcher._button(where, _('FOLDERS') + '  ▾', self._folder_menu, size=10)
        self.folders.pack(side='right', padx=(12, 0))
        self._sizes, self._sized = None, -1e9
        self.where = tk.Label(where, text='', bg=BG, fg=MUTED, font=(self.font, 10), anchor='w', justify='left',
                              wraplength=round(560 * self.k))
        self.where.pack(side='left', fill='x', expand=True)
        # (wrapped to the room it has beside its button, not a set width)
        self.where.bind('<Configure>', lambda e: self.where.configure(wraplength=max(200, e.width - 4)))
        # what goes on now, under every tab, while something does (packed before the list: it keeps its place on a small window)
        low = self.low = tk.Frame(f, bg=PANEL2, highlightthickness=1, highlightbackground=LINE2)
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
        if not self.d.active():                              # (what an earlier move left there: deleted now)
            threading.Thread(target=dlfolder.tidy, daemon=True).start()

    # ---- the folder
    def open_folder(self):
        try:
            opener.start(dlfolder.root())
        except (AttributeError, OSError):
            self.d.moved = (dlfolder.ready() or _("Couldn't open %s.") % dlfolder.root(), False)
            self._foot()

    def _mods(self):
        """The game's folder of what is installed (its ~mods), or None (no game found)."""
        game = getattr(self.app, '_community_game', None)
        return os.path.join(game, 'acr', 'Content', 'Paks', '~mods') if game else None

    def open_game_folder(self):
        p = self._mods()
        try:
            opener.start(p if p and os.path.isdir(p) else os.path.dirname(p or ''))
        except (AttributeError, OSError, TypeError):
            self.d.moved = (_("Couldn't open %s.") % (p or '~mods'), False)
            self._foot()

    def _measure(self):
        """(a thread, every SIZES_S at most) What the downloads' folder and the game's ~mods hold, for the line: the game's
        first (one folder: at once), then the downloads' (thousands of commentary files: dlfolder.size took a minute on
        the user's PC, 19 Dec 2026; scandir's sizes come with the listing). Kept for the page opened again (_SIZES)."""
        mods = self._mods()
        try:
            here = sum(e.stat().st_size for e in os.scandir(mods) if e.is_file()) if mods and os.path.isdir(mods) else 0
        except OSError:
            here = 0
        before = _SIZES.get(dlfolder.root())
        self._sizes = (before, mods, here)
        n = _tree_size(dlfolder.root())
        _SIZES[dlfolder.root()] = n
        self._sizes = (n, mods, here)

    def places(self):
        """Where the downloads are, and where what is installed is (#160): [(what, folder, its bytes)]."""
        s = getattr(self, '_sizes', None)
        out = [(_('Downloads, commentary and licence stages'), dlfolder.root(), s and s[0])]
        if s and s[1]:
            out.append((_('Installed tracks, cars and liveries'), s[1], s[2]))
        return out

    def _folder_menu(self):
        m = tk.Menu(self.f, tearoff=0, bg=PANEL2, fg=SOFT, activebackground=ACC, activeforeground=WHITE, disabledforeground=MUTED, bd=0,
                    font=(self.font, 10))
        for (what, folder, n), words, fn in zip(self.places(), (_('Open this folder'),) * 2, (self.open_folder, self.open_game_folder)):
            m.add_command(label=what + ('  (%s)' % _size(n) if n else ''), state='disabled')
            m.add_command(label='%s:  %s' % (words, folder), command=fn)
            m.add_separator()
        m.add_command(label=_('Change the download folder…'), command=self.change_folder)
        b = self.folders
        m.update_idletasks()
        m.tk_popup(b.winfo_rootx() + b.winfo_width() - m.winfo_reqwidth(), b.winfo_rooty() - m.winfo_reqheight())

    def change_folder(self):
        from tkinter import filedialog, messagebox
        root = self.app.root
        why = self.d.cant_move()
        if why:
            messagebox.showinfo('ACR Daily', why, parent=root)
            return
        now = dlfolder.root()
        picked = filedialog.askdirectory(parent=root, mustexist=True, title=_('Download folder'),
                                         **({'initialdir': now} if os.path.isdir(now) else {}))
        if not picked:
            return
        try:
            new = dlfolder.target(picked, self.app._community_game)
        except dlfolder.FolderError as e:
            messagebox.showwarning('ACR Daily', str(e), parent=root)
            return
        if dlfolder._same(new, now):
            return
        here = _size(dlfolder.size())
        if not messagebox.askyesno('ACR Daily', '\n\n'.join(x for x in (
                _('Use %s as the download folder?') % new,
                _('Existing downloads (%s) will be moved there.') % here if here else '',
                _("Tracks, cars, liveries and licence stages that are installed stay in the game's folder.")) if x), parent=root):
            return
        why = self.d.cant_move()                             # (the game may have been started over the question)
        if why:
            messagebox.showinfo('ACR Daily', why, parent=root)
            return
        self.d.move_to(new)
        self._foot()

    launcher_b = None                                        # (ACR Launcher's button, on the tabs that have it)

    def launcher_progress(self, frac):
        """ACR Launcher's button: its name, and how far its setup is on its way (None: it isn't)."""
        from .launcher import launcher_name
        b = self.launcher_b
        if b is not None and b.winfo_exists():
            b.configure(text=(' ' if b.image else '') + launcher_name(frac) + ('  \u2197' if frac is None else ''))

    def launcher_button(self, where):
        """The button that opens ACR Launcher (or gets it), with its logo: TRACKS, CARS and MY MODS."""
        from .launcher import launcher_logo
        b = self.launcher_b = self.L._button(where, '', lambda: self.app.launcher_open(), size=10)
        b.image = launcher_logo(b, 16)
        if b.image:
            b.configure(image=b.image, compound='left')
        getting = getattr(self.app, '_launcher_getting', None)
        self.launcher_progress(getting['frac'] if getting else None)
        return b

    # ---- a tab
    def show(self, tab):
        self.tab = self.L._dl_tab = tab
        self.upto, self.rank = LV_PAGE, {}
        for key, (w, line, _l) in self.tabs.items():
            w.configure(fg=WHITE if key == tab else FG2)
            line.configure(bg=ACC if key == tab else BG)
        for w in self.head.winfo_children():
            w.destroy()
        note = {'comm': _('The voices of WATCH and TV. Download the languages you want, then USE one.'),
                'lic': _('The stages of the licence tests, made on your PC from your own game. The game doesn\'t need to run for this.')}.get(tab, '')
        self.every = None
        self.pane = self.tbar = None
        if tab == 'setups':                                  # (car setups: picked, not downloaded; setupsui.py)
            from .setupsui import SetupsPane
            for w in self.area.inner.winfo_children():
                w.destroy()
            self.rows, self.pane = {}, SetupsPane(self)
        elif tab == 'mods':
            from .modsui import ModsPane
            for w in self.area.inner.winfo_children():
                w.destroy()
            self.rows, self.pane = {}, ModsPane(self)
        elif tab == 'liveries':
            self._lv_head()
        else:
            one = tk.Frame(self.head, bg=BG)
            one.pack(fill='x')
            if tab in ITEM_TABS:                             # (ACR Launcher and one of your own shared: in the line that says how many there are)
                self.filter = self.L._dl_filter if tab == 'tracks' else self.L._dl_cars
                self.tbar = trackfilter.TrackBar(self, self.head, self.filter, self._list, self._track_status, self._refilter, self._off)
                self.launcher_button(self.tbar.row).pack(side='right', padx=(8, 0))
                self.L._button(self.tbar.row, _('SUBMIT A MOD'), self._share, size=10).pack(side='right', padx=(8, 0))
                self.every = self.L._button(self.tbar.row, _('INSTALL ALL'), lambda: self._press_all(tab), size=10)
                tk.Frame(self.tbar.row, bg=BG, width=1, height=self.every.winfo_reqheight()).pack(side='right')   # (as tall without it)
            else:
                tk.Label(one, text=note, bg=BG, fg=FG2, font=(self.font, 10), anchor='w', justify='left',
                         wraplength=round(820 * self.k)).pack(side='left')
        self._shown = None
        self.draw()

    def _share(self):
        """The website's form to send in a mod of one's own (server src/modspage.js): seen and rated by all, here once it is up."""
        import webbrowser
        webbrowser.open(self.app.api.site + '/mods/new')

    def pick_mod(self):
        """A mod's files picked, for who doesn't drop them -> their paths."""
        from tkinter import filedialog
        got = filedialog.askopenfilenames(parent=self.app.root, title=_('Pick a mod'), filetypes=[
            (_('Mods'), '*.zip *.7z *.rar *.tcacr *.pak *.ucas *.utoc'), (_('All files'), '*.*')])
        return [os.path.normpath(p) for p in got or ()]

    def _press_all(self, tab):
        for key in self.d.todo(tab, self._only()):           # (what is shown: the filter's)
            self.d.press(key)
        self.draw()

    # ---- TRACKS: the filter (trackfilter.py)
    def _tracks(self):
        """Every track, the school among them where it is shown (it is no item of the catalogue's)."""
        xs = list(self.app._items('tracks'))
        if _school_open(self.app):                           # (first: its own mode, school.py; only for those who have it
            from . import school                             # or its zip: COMING SOON to the others)
            xs.insert(0, {'id': 'uzu', '_key': ('school', 'uzu'), 'name': school.NAME, 'author': school.AUTHOR,
                          'countries': [{'code': 'jp', 'name': _('Japan')}]})
        return xs

    def _list(self):
        """The tab's, all of them: TRACKS or CARS."""
        return self._tracks() if self.tab == 'tracks' else list(self.app._items('cars'))

    @staticmethod
    def _track_key(it):
        return it.get('_key') or ('item', str(it['id']))

    def _track_status(self, it):
        if it.get('_key'):
            return {'ready': 'installed', 'update': 'update'}.get(self.d.status(it['_key'])['state'], '')
        return self.app._community_status(it)

    def _off(self):
        """The ids of the tracks and cars the player hid (trackfilter.HIDDEN)."""
        return trackfilter.hidden(self.app.s)

    def _hide(self, key, on):
        trackfilter.hide(self.app.s, key[1], on)
        settings.save(self.app.s)
        if self.filter.get('all'):                           # (still on the list: its word turned round)
            self._shown = None
        self.draw()

    def _refilter(self):
        if trackfilter.keep(self.app.s, self.tab, self.filter):
            settings.save(self.app.s)
        self.rank = {}
        self._shown = None                                   # (another list: from its top)
        self.draw()

    def _only(self):
        """INSTALL ALL's keys while the list is narrowed down or some are hidden, else None (all)."""
        if self.tab not in ITEM_TABS or not (trackfilter.on(self.filter) or self._off()):
            return None
        off = self._off()
        return {self._track_key(x) for x in self._list() if trackfilter.match(x, self.filter, self._track_status(x), off=off)}

    def close(self):
        """The page put away: gone from the window at once, its rows after that (a third of a second for a full list)."""
        self._stop_making()
        self.f.place_forget()
        self._drop([self.f])

    def _drop(self, old):
        """Widgets off the window, let go bit by bit."""
        root = self.app.root
        for w in old:
            w.pack_forget()
        left = [x for w in old for x in w.winfo_children() if not isinstance(x, tk.Menu)] if self.SLICE_S else []

        def some():
            end = time.monotonic() + 0.01
            try:
                while left and time.monotonic() < end:
                    w = left.pop()
                    kids = w.winfo_children()
                    if len(kids) > 6:
                        left.extend([w, *kids])
                    else:
                        w.destroy()
                if left:
                    root.after(5, some)
                    return
                for w in old:
                    w.destroy()
            except tk.TclError:                              # (the window closed)
                pass
        some() if not self.SLICE_S else root.after(5, some)

    def _stop_making(self):
        self._todo = []
        for what in ('_making', '_drawing'):
            if getattr(self, what) is not None:
                self.app.root.after_cancel(getattr(self, what))
                setattr(self, what, None)

    def _more_rows(self):
        """The rows not made yet, for SLICE_S; the end of the list after them."""
        self._making = None
        if not self.f.winfo_exists():
            return
        end, new = time.monotonic() + (self.SLICE_S or 1e9), []
        while self._todo and time.monotonic() < end:
            key = self._todo.pop(0)
            r = self.rows[key] = self._row(key) if self._grid is None else self._tile(self._grid, key, len(self.rows))
            self._look(key, r)
            new.append(r)
        self._even()
        if self._todo:
            self._making = self.app.root.after(1, self._more_rows)
        else:
            if self._end:
                self._end()
                self._end = None
            if self._drawing is None:
                self._drawing = self.app.root.after(1, self._pictures)

    def _look(self, key, r):
        if key[0] != 'car':
            self._fill(key, r)

    def _pictures(self, left=None):
        """The pictures not on their rows yet, a few at a time (one can take 50 ms to be cut to size), those in sight first."""
        self._drawing = None
        if not self.f.winfo_exists():
            return
        left = [(k, r) for k, r in self.rows.items() if r['pic'] is not None and r['key'] is None] if left is None else left
        end = time.monotonic() + (self.SLICE_S or 1e9)
        while left and time.monotonic() < end:
            key, r = left.pop(0)
            if self.rows.get(key) is r and r['key'] is None:
                self._picture(key, r)
        if left:
            self._drawing = self.app.root.after(5, self._pictures, left)

    def _found(self, words):
        if words.strip().lower() != self.find.strip().lower():
            self.find, self.upto = words, LV_PAGE
            self.draw()

    # ---- LIVERIES: the car picked, as on the in-game page
    def _lv_head(self):
        one, two = tk.Frame(self.head, bg=BG), tk.Frame(self.head, bg=BG)
        one.pack(fill='x')
        self.prev = self.L._button(one, '‹', lambda: self._step_car(-1))
        self.prev.pack(side='left')
        self.carname = self.L._button(one, '', self._car_menu, size=12)
        self.carname.configure(width=26, anchor='w')
        self.carname.pack(side='left', padx=6)
        self.L._button(one, '›', lambda: self._step_car(1)).pack(side='left')
        e = self.entry = tk.Entry(one, bg=PANEL, fg=WHITE, insertbackground=WHITE, relief='flat', font=(self.font, 10),
                                  width=22, highlightthickness=1, highlightbackground=LINE2, highlightcolor=ACC)
        e.insert(0, self.find)
        e.pack(side='right', ipady=4)
        tk.Label(one, text=_('Find a car, livery or painter'), bg=BG, fg=MUTED, font=(self.font, 9)).pack(side='right', padx=(0, 8))
        e.bind('<KeyRelease>', lambda _e: self._found(e.get()))
        two.pack(fill='x', pady=(8, 0))
        self.hint = tk.Label(two, text=_('Pick your car.'), bg=BG, fg=FG2, font=(self.font, 10))
        self.all_lv = tk.Label(two, text='', bg=BG, fg=WHITE, font=(self.font, 10), cursor='hand2')
        self.all_lv.bind('<Button-1>', lambda _e: self.pick_car(EVERY))
        self.sorts = {}
        from .communityui import LV_SORTS
        for key, label in LV_SORTS:
            w = self.sorts[key] = tk.Label(two, text=label, bg=BG, font=(self.font, 10), cursor='hand2')
            w.bind('<Button-1>', lambda _e, key=key: self._order(key))

    def _order(self, key):
        self.sort, self.upto, self.rank = key, LV_PAGE, {}
        self.draw()

    def cars(self):
        """[(id, name, how many liveries, its best one's picture)], by name."""
        out = {}
        for x in self._sorted((self.app.liveries_data or {}).get('liveries') or [], 'top'):
            i = x.get('car') or x.get('carName') or ''
            c = out.setdefault(i, [x.get('carName') or i, 0, None])
            c[1] += 1
            c[2] = c[2] or x.get('shot')
        return sorted(((i, *c) for i, c in out.items()), key=lambda c: c[1].lower())

    def _here(self):
        from . import liveries
        return {str(i) for i in liveries.installed()}

    def pick_car(self, car):
        if car == EVERY and self.car != EVERY:               # (the whole list is opened to see what is new)
            self.sort = 'new'
        self.car = self.L._dl_car = car
        self.upto, self.find, self.rank = LV_PAGE, '', {}
        self.entry.delete(0, 'end')
        self.draw()

    def _step_car(self, by):
        ids = ['', EVERY] + [c[0] for c in self.cars()]
        self.pick_car(ids[((ids.index(self.car) if self.car in ids else 0) + by) % len(ids)])

    def _car_menu(self):
        m = tk.Menu(self.f, tearoff=0, bg=PANEL2, fg=SOFT, activebackground=ACC, activeforeground=WHITE, bd=0,
                    font=(self.font, 10))
        m.add_command(label=_('All cars (%d)') % len((self.app.liveries_data or {}).get('liveries') or []), command=lambda: self.pick_car(''))
        m.add_command(label=_('All liveries (%d)') % len((self.app.liveries_data or {}).get('liveries') or []), command=lambda: self.pick_car(EVERY))
        m.add_command(label='%s (%d)' % (_('Installed'), len(self._here())), command=lambda: self.pick_car('here'))
        m.add_separator()
        for i, name, n, _shot in self.cars():
            m.add_command(label='%s (%d)' % (name, n), command=lambda i=i: self.pick_car(i))
        m.tk_popup(self.carname.winfo_rootx(), self.carname.winfo_rooty() + self.carname.winfo_height())

    def _lv_fill(self):
        """The head as it is: the car's name and how many, the order (not over the cars themselves)."""
        xs = (self.app.liveries_data or {}).get('liveries') or []
        name = next(('%s (%d)' % (c[1], c[2]) for c in self.cars() if c[0] == self.car), None)
        if self.car == 'here':
            name = '%s (%d)' % (_('Installed'), len(self._here()))
        if self.car == EVERY:
            name = _('All liveries (%d)') % len(xs)
        self.carname.configure(text=(name or _('All cars (%d)') % len(xs)) + '  ▾')
        tiles = not self.car and not self.find.strip()
        for w in (self.hint, self.all_lv, *self.sorts.values()):
            w.pack_forget()
        if tiles:
            self.hint.pack(side='left')
            self.all_lv.configure(text=_('All liveries (%d)') % len(xs) + '  ›')
            self.all_lv.pack(side='left', padx=(18, 0))
        else:
            for key, w in self.sorts.items():
                w.configure(fg=WHITE if key == self.sort else MUTED)
                w.pack(side='left', padx=(0, 18))

    def _rank(self, key, stars):
        """What top rated sorts by. Kept while the list is on: a star given would move its row away from under the mouse."""
        if key not in self.rank:
            self.rank[key] = (-weight(stars), -(stars.get('votes') or 0))
        return self.rank[key]

    def _sorted(self, xs, how):
        return sorted(xs, key={'top': lambda x: (*self._rank(('livery', x['id']), x), -(x.get('published') or 0)),
                               'new': lambda x: -(x.get('published') or 0),
                               'clicks': lambda x: (-(x.get('clicks') or 0), -(x.get('published') or 0))}[how])

    def keys(self):
        """The tab's things, in order, and how many more there are."""
        a = self.app
        if self.tab == 'comm':
            from . import commentator
            ks = [('comm', c) for c in commentator.LANG_NAMES if c in commentator.packs.manifest()
                  or commentator.packs.state(c)['state'] == 'shipped']
            from . import i18n                           # (the game in Japanese: first for who reads it, else last)
            ks.insert(0 if i18n.lang() == 'ja' else len(ks), ('lang', 'ja'))
            return ks, 0
        if self.tab in ITEM_TABS:
            # (the catalogue's own, then the drivers' mods: mine that aren't up yet, the ones in the game, then the best rated, a page at a time)
            # (or by their stars, dates or names, all of them alike)
            off = self._off()
            shown = [x for x in self._list() if trackfilter.match(x, self.filter, self._track_status(x), off=off)]
            how, rank = self.filter.get('sort'), lambda x: self._rank(x['id'], a.rating(x['id']))
            if how:
                shown.sort(key=trackfilter.order(how, rank))
                return [self._track_key(x) for x in shown[:self.upto]], max(0, len(shown) - self.upto)
            mods = [x for x in shown if x.get('mod')]
            mods.sort(key=lambda x: (not x['mod'].get('test'), a._community_status(x) not in ('installed', 'update', 'off'), rank(x)))
            more, mods = max(0, len(mods) - self.upto), mods[:self.upto]
            return [self._track_key(x) for x in [x for x in shown if not x.get('mod')] + mods], more
        if self.tab == 'lic':
            return [('lic', x['id']) for x in (a.licences.data or {}).get('licences') or []], 0
        want = self.find.strip().lower().split()
        if not self.car and not want:                        # (the cars first, not one long list)
            return [('car', c[0]) for c in self.cars()], 0
        here, every = self._here() if self.car == 'here' else None, self.car in ('', EVERY)
        xs = [x for x in (a.liveries_data or {}).get('liveries') or []
              if (every or (str(x['id']) in here if here is not None else (x.get('car') or x.get('carName') or '') == self.car))
              and all(w in ' '.join(str(x.get(k) or '') for k in ('title', 'carName', 'author')).lower() for w in want)]
        ks = [('livery', str(x['id'])) for x in self._sorted(xs, self.sort)]
        return ks[:self.upto], max(0, len(ks) - self.upto)

    def draw(self):
        """The page as it is now (every half second, launcher._refresh_downloads)."""
        kept = getattr(type(self.app), 'statuses_kept', None)
        with kept(self.app) if kept else contextlib.nullcontext():
            self._draw()

    def _draw(self):
        if self.pane is not None:
            self.pane.draw()
            self._foot()
            return
        if self.tab in ITEM_TABS:
            self.d.mods.look()                               # (the dots)
        keys, more = self.keys()
        if self.tbar is not None:
            self.tbar.draw(len(keys) + more, len(self._list()))
        sig = (self.tab, tuple(keys), more)
        if sig != self._shown:
            if self.tab == 'liveries':
                self._lv_fill()
            top = self._shown is None or keys[:1] != list(self._shown[1][:1])
            if top:
                self.area.cv.yview_moveto(0)                 # (another list: from its top)
            self._shown = sig
            self._stop_making()
            self._drop(self.area.inner.winfo_children())
            self.rows, self._grid, self._end = {}, None, None
            if self.tab == 'liveries' and keys:
                grid = self._grid = tk.Frame(self.area.inner, bg=BG)
                grid.pack(fill='x')
                for c in range(TILES):                   # (the cards' columns alike, whatever one holds: #155)
                    grid.columnconfigure(c, uniform='tile')
            # (the ones in sight at once, the others in slices; a list that keeps its place has to be whole for it)
            now = len(keys) if not (top and self.SLICE_S) else 2 * TILES if self._grid is not None else self.FIRST
            for i, key in enumerate(keys[:now]):
                self.rows[key] = self._row(key) if self._grid is None else self._tile(self._grid, key, i)
            self._todo = list(keys[now:])
            if self._todo:
                self._making = self.app.root.after(1, self._more_rows)
            if not keys:
                a = self.app
                text = {'tracks': a.community_msg or (_('Nothing found.') if a._items('tracks') else
                                                      _('No tracks available yet.')
                                                      if a.community_data is not None else _('Loading…')),
                        'cars': a.community_msg or (_('Nothing found.') if a._items('cars') else
                                                    _('No cars available yet.')
                                                    if a.community_data is not None else _('Loading…')),
                        'liveries': a.liveries_msg or (_('Nothing found.') if self.find.strip() else _('None installed yet.') if a.liveries_data is not None else _('Loading…')),
                        }.get(self.tab, _('Loading…'))
                tk.Label(self.area.inner, text=text, bg=BG, fg=MUTED, font=(self.font, 11), anchor='w').pack(fill='x', pady=20)
            if more:
                def on():
                    self.upto += LV_PAGE
                    self.draw()


                def last():
                    self.L._button(self.area.inner, _('SHOW MORE') + '  (%d)' % more, on).pack(anchor='w', pady=(4, 16))
                if self._todo:
                    self._end = last
                else:
                    last()
        for key, r in self.rows.items():
            self._look(key, r)
        if self._drawing is None:
            if self.SLICE_S:
                self._drawing = self.app.root.after(1, self._pictures)
            else:
                self._pictures()
        self._even()
        if self.every is not None:
            n = len(self.d.todo(self.tab, self._only()))
            put(self.every, text=_('INSTALL ALL') + '  (%d)' % n)
            if n > 1 and not self.every.winfo_manager():
                self.every.pack(side='right', padx=(8, 0))
            elif n < 2 and self.every.winfo_manager():
                self.every.pack_forget()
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
            return '  ·  '.join(w for w in (x.get('carName') or x.get('car') or '', _('by %s') % x.get('author', ''), x.get('hostName') or '') if w)
        if kind == 'school':
            from . import school
            return _('by %s') % school.AUTHOR + '  ·  ' + _('Hokkaido, Japan. Lessons, free drive with everyone and a daily leaderboard.')
        if kind == 'lang':
            from . import langpack
            return _('by %s') % langpack.AUTHOR + '  ·  ' + _("The game's own menus in Japanese, and two Japanese co-drivers for its pace notes.")
        about = (self.d._lic(ident) or {}).get('about') or ''
        return about.split('. ')[0].rstrip('.') + '.' if '. ' in about else about

    def _credits(self, key):
        """Who made it, as they ask to be named: whole, never cut."""
        x = (self.d.item(key[1]) if key[0] == 'item' else None) or {}
        return _('Credits: %s') % x['credits'] if x.get('credits') else ''

    def _page(self, key):
        """Its maker's own page, as (its site's name, its address), or ('', '')."""
        from . import community
        sup = community.support_of((self.d.item(key[1]) if key[0] == 'item' else None) or {})
        url = str(sup.get('url') or '')
        return (str(sup['name']), url) if sup.get('name') and url.startswith('https://') else ('', '')

    def _row(self, key):
        box = tk.Frame(self.area.inner, bg=PANEL)
        box.pack(fill='x', pady=(0, 8), padx=(0, 6))
        line = tk.Frame(box, bg=PANEL)
        line.pack(fill='x')
        r = {'box': box, 'pic': None, 'key': None}
        if key[0] in ('item', 'livery', 'school'):
            r['pic'] = tk.Label(line, bg=PANEL2, bd=0)
            blank = tk.PhotoImage(master=box, width=round(THUMB[0] * self.k), height=round(THUMB[1] * self.k))
            r['pic'].configure(image=blank)
            r['pic'].image = blank
            r['pic'].pack(side='left')
        # (its button's place, as wide on every row: _even)
        act = r['act'] = tk.Frame(line, bg=PANEL, width=1)
        act.pack(side='right', fill='y', padx=(16, 14))
        act.pack_propagate(False)
        r['in'] = tk.Frame(act, bg=PANEL)
        r['in'].place(relx=0, rely=0.5, anchor='w', relwidth=1)
        self._acts(key, r, r['in'])
        mod = (self.d.item(key[1]) if key[0] == 'item' else None) or {}
        own = bool((mod.get('mod') or {}).get('test'))       # (mine, not up yet: nothing to rate; where it stands, on the site)
        if key[0] in ('item', 'school'):
            room = tk.Frame(line, bg=PANEL, width=round(STARS_W * self.k))
            room.pack(side='right', fill='y')
            room.pack_propagate(False)
            if not own:
                r['stars'] = self._stars(key, room)
                r['stars'].place(relx=0, rely=0.5, anchor='w')
                r['stars'].said.configure(wraplength=round(STARS_W * self.k))
        mid = tk.Frame(line, bg=PANEL)
        mid.pack(side='left', fill='x', expand=True, padx=14, pady=8)
        r['mid'] = mid
        wide = [tk.Label(mid, text=self.d.name(key), bg=PANEL, fg=WHITE, font=(self.cond, 13), anchor='w', justify='left')]
        wide[0].pack(fill='x')
        about = ' '.join(self._about(key).split())
        if about:
            r['about'] = tk.Label(mid, text=about, bg=PANEL, fg=FG2, font=(self.font, 9), anchor='w', justify='left')
            r['about'].pack(fill='x')
            wide.append(r['about'])
        if mod.get('about'):                                 # (what ACR Launcher's library says of its own: server/src/poolmods.js)
            r['desc'] = tk.Label(mid, text=mod['about'], bg=PANEL, fg=FG2, font=(self.font, 9), anchor='w', justify='left')
            r['desc'].pack(fill='x')
            wide.append(r['desc'])
        if own:
            tk.Label(mid, text=_('Only you can see this one'), bg=PANEL, fg=WAIT, font=(self.font, 9, 'bold'), anchor='w').pack(fill='x')
        said = tk.Frame(mid, bg=PANEL)
        said.pack(fill='x')
        r['dot'] = tk.Label(said, text='●', bg=PANEL, bd=0, padx=0, font=(self.font, 10)) if key[0] == 'item' else None
        r['words'] = tk.Label(said, text='', bg=PANEL, fg=MUTED, font=(self.font, 9), anchor='w', justify='left')
        r['words'].pack(side='right', fill='x', expand=True)
        wide.append(r['words'])
        # its small links, all in one line of their own: what others say of it, who made it, their page
        links = []
        if mod.get('mod'):
            links.append((_('Your mods') if own else _('Reviews and problems'), lambda: self.app.mod_page(self.d.item(key[1]) or mod)))
        name, url = self._page(key)
        if url:                                              # (its maker's own page: overtake.gg, Patreon, Ko-fi)
            links.append((name, lambda: webbrowser.open(url)))
        by = self._credits(key)
        can = key[0] == 'item' and not own                   # (off this list: only here, trackfilter.py)
        if links or by or can:
            low = tk.Frame(mid, bg=PANEL)
            low.pack(fill='x', pady=(2, 0))

            def link(text, fn):
                w = tk.Label(low, text=text, bg=PANEL, fg=SOFT, font=(self.font, 9), cursor='hand2')
                w.pack(side='left', padx=(0, 16))
                w.bind('<Button-1>', lambda _e: fn())
                w.bind('<Enter>', lambda _e: w.configure(fg=WHITE))
                w.bind('<Leave>', lambda _e: w.configure(fg=SOFT))
                return w

            def boxed(text, fn):                             # (HIDE, as grey as the links beside it, was never seen: the user, 1 Jan 2027)
                w = tk.Label(low, text=text.upper(), bg=PANEL, fg=WAIT, font=(self.font, 9, 'bold'), cursor='hand2', padx=10, pady=2,
                             highlightthickness=1, highlightbackground=WAIT)
                w.pack(side='left', padx=(0, 16))
                w.bind('<Button-1>', lambda _e: fn())
                w.bind('<Enter>', lambda _e: w.configure(bg=WAIT, fg=PANEL))
                w.bind('<Leave>', lambda _e: w.configure(bg=PANEL, fg=WAIT))
                return w
            for text, fn in links:
                link(text + '  ›', fn)
            if can:
                gone = key[1] in self._off()
                r['hide'] = boxed(_('Show again') if gone else _('Hide'), lambda: self._hide(key, not gone))
            if by:                                           # (whole, a click away: five lines of them on every row made the list two
                full = tk.Label(mid, text=by, bg=PANEL, fg=MUTED, font=(self.font, 8), anchor='w', justify='left')      # screens longer)
                wide.append(full)

                def credits(turn=True):
                    if turn:
                        self.wide ^= {key}
                    c.configure(text=_('Credits') + ('  ▴' if key in self.wide else '  ▾'))
                    full.pack(fill='x') if key in self.wide else full.pack_forget()
                c = link('', credits)
                credits(False)

        def fit(e):                                          # (words wrap to the room there is, whatever is beside them)
            for w in wide:
                w.configure(wraplength=max(120, e.width - round((18 if w is r['words'] else 2) * self.k)))
        mid.bind('<Configure>', fit)
        from .launcher import Bar
        r['bar'] = Bar(box, h=6)
        return r

    def _acts(self, key, r, where):
        """Its buttons, one under the other: what it does (go), or CANCEL while it goes; REMOVE, small under it, or as a button
        when there is nothing else to press."""
        r['go'] = self.L._button(where, '', lambda: self._press(key), primary=True)
        r['stop'] = self.L._button(where, _('CANCEL'), lambda: self.d.stop(key))
        r['out'] = self.L._button(where, _('REMOVE'), lambda: self.d.remove(key))
        x = r['less'] = tk.Label(where, text=_('Remove'), bg=PANEL, fg=FG2, font=(self.font, 9), cursor='hand2', pady=2)
        x.bind('<Button-1>', lambda _e: self.d.remove(key))
        x.bind('<Enter>', lambda _e: x.configure(fg=WHITE))
        x.bind('<Leave>', lambda _e: x.configure(fg=FG2))

    def _stars(self, key, where, **o):
        a = self.app

        def give(n):
            if key[0] == 'livery':
                lv = self.d.livery(key[1])
                if lv:
                    a.livery_vote(lv, n, w.tell)
            else:
                a.item_rate(key[1], n, w.tell)
        w = Stars(where, give, self.k, self.font, **o)
        w.show(self._rating(key))
        return w

    def _rating(self, key):
        return (self.d.livery(key[1]) or {}) if key[0] == 'livery' else self.app.rating(key[1])

    def _even(self):
        """Every row's button as wide as the widest there is now."""
        rows = [r for r in self.rows.values() if r.get('act') is not None]
        w = max([x.winfo_reqwidth() for r in rows for x in (r['go'], r['stop'], r['out']) if x.winfo_manager()] or [1])
        for r in rows:
            if int(r['act'].cget('width')) != w:
                r['act'].configure(width=w)

    def _tile(self, grid, key, i):
        """LIVERIES: a car, or one of its liveries: its picture, its name, whose it is, its stars, where it stands, its button and bar."""
        w, h = (round(x * self.k) for x in TILE)
        box = tk.Frame(grid, bg=PANEL)
        box.grid(row=i // TILES, column=i % TILES, sticky='nsew', padx=(0, 10), pady=(0, 10))
        pic = tk.Label(box, bg=PANEL2, bd=0)
        pic.image = tk.PhotoImage(master=box, width=w, height=h)
        pic.configure(image=pic.image)
        pic.pack()
        r = {'box': box, 'pic': pic, 'key': None, 'size': (w, h)}

        def words(text, fg, font, **o):
            x = tk.Label(box, text=text, bg=PANEL, fg=fg, font=font, anchor='w', justify='left', wraplength=w - round(20 * self.k))
            x.pack(fill='x', padx=10, **o)
            return x
        if key[0] == 'car':
            _i, name, n, r['shot'] = next(c for c in self.cars() if c[0] == key[1])
            words(name, WHITE, (self.cond, 13), pady=(6, 0))
            words(n_('%d livery', '%d liveries', n) % n, MUTED, (self.font, 9), pady=(0, 8))
            for x in (box, *box.winfo_children()):
                x.configure(cursor='hand2')
                x.bind('<Button-1>', lambda _e: self.pick_car(key[1]))
            return r
        x = self.d.livery(key[1]) or {}
        words(self.d.name(key), WHITE, (self.cond, 12), pady=(6, 0))
        car = (x.get('carName') or x.get('car') or '') if self.car in ('', 'here', EVERY) else ''
        words('  ·  '.join(t for t in (car, _('by %s') % x.get('author', ''), x.get('hostName') or '') if t), FG2, (self.font, 9))
        from .launcher import Bar
        r['bar'] = Bar(box, h=6)
        low = tk.Frame(box, bg=PANEL)
        low.pack(side='bottom', fill='x', padx=10, pady=(6, 10))
        self._acts(key, r, low)
        r['stars'] = self._stars(key, box, lines=False)
        r['stars'].pack(side='bottom', fill='x', padx=12, pady=(4, 0))
        r['words'] = words('', MUTED, (self.font, 9))
        return r

    def _press(self, key):
        self.d.press(key)
        self.draw()

    def _fill(self, key, r):
        st = self.d.status(key)
        state = st['state']
        # (as it was when it was last looked at: left alone, but for a picture on its way)
        waits = key[0] == 'item' and state == 'waiting' and key[1] in getattr(self.app, '_community_paging', ())
        sig = (dict(st), dict(self._rating(key) or {})) if r.get('stars') is not None else (dict(st), None)
        if state != 'busy' and not waits and r.get('zone') is None and r.get('sig') == sig:
            return
        r['sig'] = sig
        words = st['words']
        if state == 'busy':
            left = self.d.left(key, st['frac'])
            if left:
                from .communityui import _span
                words += '  ·  ' + _('about %s left') % _span(left)
        r['words'].configure(text=words, fg={'busy': SOFT, 'waiting': WAIT, 'failed': BAD, 'ready': GOOD, 'update': WAIT,
                                             'queued': SOFT}.get(state, MUTED) if st['dot'] in (None, 'good') else
                             {'warn': WAIT, 'bad': BAD}[st['dot']])
        if r.get('dot') is not None:
            if st['dot']:
                r['dot'].configure(fg={'good': GOOD, 'warn': WAIT, 'bad': BAD}[st['dot']])
                if not r['dot'].winfo_manager():
                    r['dot'].pack(side='left', padx=(0, 6), anchor='n')
            elif r['dot'].winfo_manager():
                r['dot'].pack_forget()
        if st['button']:
            r['go'].configure(text=st['button'])
        if r.get('stars') is not None:
            r['stars'].show(self._rating(key))
        alone = not st['button'] and not st['stop']
        for w, on in ((r['go'], bool(st['button'])), (r['stop'], st['stop']), (r['out'], st['remove'] and alone), (r['less'], st['remove'] and not alone)):
            if on and not w.winfo_manager():
                w.pack(fill='x', pady=(round(4 * self.k), 0) if w is r['stop'] and st['button'] else 0)
            elif not on and w.winfo_manager():
                w.pack_forget()
        # (a bar for each one going on: empty but moving while it isn't known how far)
        self.L._show_bar(r['bar'], (st['frac'] or 0.0) if state == 'busy' else 0.0 if state == 'queued' else None, side='bottom')
        r['bar'].still = state == 'queued'
        # its zip comes from a web page and the app waits for it: a place to drop it, on this row alone
        if waits and r.get('zone') is None:
            from .modsui import DropZone
            r['zone'] = DropZone(self, r['mid'], key[1])
        elif r.get('zone') is not None:
            if waits:
                r['zone'].draw()
            else:
                r.pop('zone').l.destroy()

    def _picture(self, key, r):
        w, h = r.get('size') or (round(THUMB[0] * self.k), round(THUMB[1] * self.k))
        if key[0] == 'school':                    # (its sign on its photo, as its tile: the user, 18 Dec 2026, "it has
            from . import ig_practice             # no pic")
            art = ig_practice.school_art(w, h, sign_w=0.9, sign_top=max(0.0, 0.5 - 0.45 * (w * 459 / 1443) / h),
                                         dim=0.3)
            im = photos.thumb(r['pic'], 'file:' + art, w, h) if art else None
            if im is not None:
                r['pic'].configure(image=im)
                r['pic'].image, r['key'] = im, art
            return
        x = {'shot': r['shot']} if key[0] == 'car' else self.d.item(key[1]) if key[0] == 'item' else self.d.livery(key[1])
        x = x or {}
        own = x.get('photo') if photos.has(x.get('photo')) else None
        k = photos.fetch(x.get('image') or x.get('shot')) or own
        if not k and x.get('stages'):                 # (no picture given: its stages')
            k = photos.for_stage(x['stages'][0].get('stageId'))
        im = photos.thumb(r['pic'], k, w, h) if k else None
        if im is not None:
            r['pic'].configure(image=im)
            r['pic'].image, r['key'] = im, k

    def _foot(self):
        c = self.d.current()
        gone = dlfolder.ready()
        said, well = self.d.moved or ('', True)
        if time.monotonic() - self._sized > SIZES_S and not self.d.active():
            self._sized = time.monotonic()
            threading.Thread(target=self._measure, daemon=True).start()
        tip = {'tracks': _('You can install several items; they are processed one after another. New tracks '
                           "appear in the game's rally menu."),
               'cars': _('You can install several items; they are processed one after another.'),
               'liveries': _('You can install several items; they are processed one after another.')}.get(self.tab, '')
        put(self.where, text=gone or said or tip, fg=BAD if gone or not well else SOFT if said else MUTED)
        if c is None:
            self.low.pack_forget()
        else:
            name, words, frac, after = c
            self.now_name.configure(text=name, fg=WHITE)
            self.now_words.configure(text=words + ('  ·  %d%%' % int(100 * frac) if frac is not None and '%' not in words else ''))
            self.after.configure(text=_('Queued: %d') % after if after else '')
            if not self.low.winfo_manager():
                self.low.pack(side='bottom', fill='x', padx=28, pady=(10, 0), after=self.last)
        for w, on in ((self.stop, c is not None), (self.after, c is not None and c[3] > 0)):
            if on and not w.winfo_manager():
                w.pack(side='right', padx=(12, 0))
            elif not on and w.winfo_manager():
                w.pack_forget()
        self.L._show_bar(self.bar, (c[2] or 0.0) if c else None, padx=16, pady=(0, 14))
        for tab, (w, _line, label) in self.tabs.items():
            n = self._going(tab)
            put(w, text=label + ('  %d' % n if n else ''))
        now = time.monotonic()
        if now - self._slow > 5:
            self._slow = now
            self.free.configure(text=self._free())

    def _going(self, tab):
        """How many of a tab's things go on or are in line: beside its name."""
        n = 0
        for kind, ident in ([self.d.now] if self.d.now else []) + self.d.waiting + self.d.queue:
            if kind == 'item':
                n += any(str(x['id']) == ident for x in self.app._items(tab)) if tab in ITEM_TABS else 0
            else:
                n += {'comm': 'comm', 'livery': 'liveries', 'lic': 'lic', 'school': 'tracks', 'lang': 'comm'}[kind] == tab
        return n

    def _free(self):
        out = []
        for path in (self.app._community_game, dlfolder.root()):
            drive = os.path.splitdrive(os.path.abspath(path))[0] if path else ''
            drive = drive.upper()                            # (c: and C: are one: listed twice, Woldy4, 24 Dec 2026)
            if drive and drive not in [d for d, _n in out]:
                try:
                    out.append((drive, shutil.disk_usage(drive + os.sep).free))
                except OSError:
                    pass
        return '   '.join(_('%s free on %s') % (_size(n), d) for d, n in out)
