"""The COMMUNITY page: tracks and cars made by the community (community.py, the server's src/community.js) and the
drivers' liveries (liveries.py, src/liveries.js), installed into the game in one click and taken out again.

The page: a photo across the top with what it is, the categories (TRACKS, CARS, LIVERIES: the one shown underlined),
and the category's items as a game's server browser (from 0.1.6; they were cards two by two): the one picked in full
over the list (its card: its picture, name, what it is, who made it, the size of its package, where it stands in this
game, its button), and every item a row under it, one under another (a click picks one; a double click takes its first
step: INSTALL, GET IT...). The page scrolls. Installing downloads the package (shown as it comes), checks it, and puts it into the
game's ~mods folder; the game must be closed (it keeps its packages open). An item a time trial or a daily needs
(their `requires`) is installed from here: DRIVE sends the driver here when it is missing (ttui.py, app.py).

Stages from other tools (the test builds, community.py): Sando Rally's original stages (INSTALL downloads the official
zip from sandorally.com, unpacks it and opens Sando's Stage Manager, where the player installs it; MANAGE opens the
manager again) and WRC Generations' stages, one row each, made on this PC (stageexport.py): INSTALL finds WRC
Generations and Sando's Stage Export Tool, puts Stage Exporter into the tool the first time, makes the stage (its
progress on the card and the row; CANCEL stops it, and more stages wait their turn) and it is INSTALLED; REMOVE takes it
out. Without the tool or its zip, INSTALL downloads it first (Sando no longer offers it: the catalogue's copy, the
Internet Archive's, checked byte for byte) and unpacks it here; with a catalogue that has no copy, FIND TOOL lets the
player show it once (its folder, or the zip it came in, unpacked here); FIND GAME, WRC Generations' folder when neither Steam nor the Epic Games launcher lists it. What is in the game is read from its packages (community.stage_packs, as the page opens); with stages
of more than one tool in the game the page warns that only one tool's show (the game's one stage list).

LIVERIES: the drivers' liveries from the website (/liveries, liveries.py): a car picked (or all), in an order (top
rated, newest, most downloaded); each a card with its preview, who painted it, the stars and the downloads, RATE (a
vote of 1 to 5 stars, signed in), and INSTALL (its zip downloaded and unzipped into the game's liveries folder; REMOVE
takes it out) or DOWNLOAD (a link to a page: the browser). The game's liveries folder opens from here too.
"""
import contextlib
import os
import threading
from threading import Event as _Event
import time
import tkinter as tk
import urllib.parse
import webbrowser
from tkinter import messagebox, ttk

from . import (acrlauncher, carlist, community, cpu, drivermods, liveries, modprint, photos, proton, rallyweekend, saveslot, settings, stagecalendars, stageexport, stagelist,
               stageswitch, setupprogress, tcstage, tiles)
from .i18n import N_, _, n_
from .stars import weight

CATEGORIES = (('tracks', _('TRACKS')), ('cars', _('CARS')), ('liveries', _('LIVERIES')))
ITEM_CATS = ('tracks', 'cars')
COMMUNITY_COLOUR = '#30D158'
HEAD_H = 170                   # the photo across the top
CARD_H = 250                   # an item's card, at least
STATUS = {'nogame': (_("Assetto Corsa Rally isn't found on this PC."), 'muted'),
          'unavailable': (_('Coming soon: its package is being made.'), 'muted'),
          'install': (_('Not installed.'), 'info'),
          'installed': (_("Installed: in the game's rally selection."), 'good'),
          'update': (_('An update is ready.'), 'good'),
          'wait': (_('The game has been updated: a package for this version is on its way.'), 'muted'),
          # (its package is built on the PC from the game's own files: community.status, not this app yet)
          'newer': (_('This version of it needs a newer ACR Daily: the app update that installs it is on its way.'), 'muted'),
          # (another tool's stages: community.status; _other_tool_words says more)
          'ready': (_('Downloaded. INSTALL has its Stage Manager install it.'), 'info'),
          'link': (_("Not in your game. Its tool builds it on your PC from a game you own: GET IT opens the tool's "
                     'page.'), 'info'),
          'nowrcg': (_("It is made from your own copy of WRC Generations, which isn't found on this PC (Steam or Epic "
                       'Games). If it is somewhere else, FIND GAME shows ACR Daily its folder.'), 'info'),
          'off': (_("In your game, but hidden: the game shows another set of stages now. SHOW swaps these back in a "
                    'second; nothing is made again.'), 'info'),
          'stale': (_("Hidden since the game's update: its stage list was made for the version before. MANAGE opens "
                      "Sando's Stage Manager, which makes it for this version."), 'info'),
          'notool': (_("It is made with Sando Rally's Stage Export Tool 0.3.7, which isn't found on this PC. Sando no "
                       'longer offers it: if you have it (its folder or its zip), FIND TOOL shows ACR Daily where it is.'),
                     'info'),
          # (one ACR Daily doesn't install: acrlauncher.py; _launcher_words says more)
          'launcher': (_("Not in your game. It is in ACR Launcher's library: install it there, and it shows here."), 'info'),
          'launcheroff': (_('On your PC, but switched off in ACR Launcher: switch it on there.'), 'info'),
          'maker': (_('Not in your game. Its maker has it: once it is in your game, it shows here.'), 'info')}
# a stage made on this PC (stageexport.py): its button, and what it is doing
EXPORT_BUTTON = {'install': _('INSTALL'), 'installed': _('REMOVE'), 'notool': _('FIND TOOL'), 'nowrcg': _('FIND GAME'),
                 'off': _('SHOW'), 'stale': _('REBUILD'), 'cantmake': _('TRY AGAIN'), 'update': _('UPDATE')}
# a stage the export tool couldn't convert (stageexport.cant_make_in): its card, and what the app says after a try
CANT_MAKE = _("Can't be made yet: the export tool can't convert a part of this stage. The other stages aren't affected. "
              'TRY AGAIN tries anyway.')
CANT_MAKE_NOW = _("%s can't be made: the export tool can't convert a part of it. The other WRC Generations stages "
                  "aren't affected, and the game keeps the stages it had.")
CANT_MAKE_ALL = _("These stages couldn't be made: the export tool can't convert a part of them. The others went on "
                  'as planned.\n\n%s')
STALE_WRCG = _("Hidden since the game's update: its stage list was made for the version before and could hide the "
               "game's own stages. REBUILD makes it for this version in about 2 minutes; no stage is made again.")
EXPORT_PHASE = {'get': _('Getting Stage Exporter'), 'setup': _('Setting up Stage Exporter'), 'prep': _('Preparing'),
                'wrcg': _('Taking it from WRC Generations'), 'build': _('Building it for Assetto Corsa Rally'),
                'pack': _('Putting it in the game'), 'remove': _('Taking it out'),
                'unpack': _('Unpacking the Stage Export Tool'), 'repack': _('Rebuilding for this game version'),
                'download': _('Downloading the Stage Export Tool')}
# (a card more than one tool makes: GET IT asks which, _community_page_open)
LINK_TOOLS = _('Not in your game. One of its tools builds it on your PC from a game you own: GET IT picks one and '
               'opens its page.')
BADGE = {'installed': (_('INSTALLED'), '#30D158'), 'update': (_('UPDATE'), '#1F6FD6'), 'unavailable': (_('SOON'), '#5A5A63'),
         'newer': (_('SOON'), '#5A5A63'), 'ready': (_('DOWNLOADED'), '#1F6FD6'), 'off': (_('HIDDEN'), '#5A5A63'),
         'stale': (_('GAME UPDATED'), '#1F6FD6'), 'cantmake': (_("CAN'T BE MADE"), '#5A5A63'),
         'launcheroff': (_('SWITCHED OFF'), '#5A5A63')}
# London or WRC Generations shown (stageswitch.py): the names its buttons say
SWITCH_NAMES = {'acrdaily': 'London', 'lousa': 'Lousã', 'wrcg': 'WRC Generations', 'sando': 'Sando Rally'}
# ...and the starts of their Rally Weekend calendars' and stages' names (Sando's have no calendars: Free Practice)
SET_NAMES = {'acrdaily': ('AcrXsLn',), 'lousa': ('AcrXsPtLousa', 'AcrXsPtWeekend'), 'wrcg': ('Wrcg',), 'sando': ('Sando',),
             'palahi': ('WrcgTossa', 'WrcgCostaBrava'), 'albert': ('WrcgTossa', 'WrcgCostaBrava', 'Semetin'),
             'neyte': ('FrencqWidehem', 'CamiersLongvilliers', 'BernieullesRollez', 'VerlincthunHalinghen', 'VerchocqErgny',
                       'LebiezCrequy', 'CoteOpale'),
             'janvi': ('Fafe', 'Bassacutena', 'Bessenay', 'Ouninpohja', 'JAnVi'), 'crequy': ('Crequy', 'Touquet'),
             'balti': ('RSFafeFade', 'RSOuninpohjaFade', 'BaltiRacing'), 'laukaa': ('RsgLaukaa', 'Finland'),
             'contour': ('ContourLidar', 'ContourCommunityStages'), 'pftrack': ('AcrXsPtFafe', 'PortugalFafe'),
             'acrmg': ('AcrMg',), 'dobka': ('AcrXsPlDobka', 'Polska')}
# settings: the game build each set's stage list was made for, and the sets hidden since an update (_check_stale)
STALE_BUILDS, STALE_SETS = 'stageSetBuilds', 'stageSetStale'
PAGE_HINT_S = 90                  # a browser's download waited for this long: how to hand the file over, said
CLOSE_GAME = _('Close Assetto Corsa Rally first: it keeps its packages open while it runs.')
BUTTON = {'install': _('INSTALL'), 'update': _('UPDATE'), 'installed': _('REMOVE'), 'off': _('SHOW')}
# another tool's stages: installed by its own manager, or a link to the tool (community.py)
MANAGER_BUTTON = {'install': _('INSTALL'), 'ready': _('INSTALL'), 'installed': _('MANAGE'), 'off': _('SHOW'),
                  'stale': _('MANAGE'), 'update': _('UPDATE')}
LINK_BUTTON = {'link': _('GET IT'), 'installed': _('OPEN PAGE')}
# one ACR Launcher installs, or only its maker has (acrlauncher.py): its window opened, or the maker's page. (Its name: no words)
LAUNCHER_BUTTON = {'launcher': 'ACR LAUNCHER', 'launcheroff': 'ACR LAUNCHER', 'installed': _('MANAGE'), 'maker': _('OPEN PAGE')}
# the list's columns (key, heading, width at 96 dpi, anchor, stretches): browserui.table
ITEM_COLS = ((('name', N_('NAME'), 230, 'w', True), ('by', N_('BY'), 150, 'w', False), ('what', N_('WHAT'), 300, 'w', True),
              ('size', N_('SIZE'), 80, 'center', False), ('state', N_('STATUS'), 160, 'w', False)))
LV_COLS = (('title', N_('LIVERY'), 230, 'w', True), ('car', N_('CAR'), 180, 'w', True), ('by', N_('BY'), 130, 'w', False),
           ('stars', N_('RATING'), 120, 'w', False), ('clicks', N_('DOWNLOADS'), 100, 'center', False),
           ('state', N_('STATUS'), 120, 'w', False))
ITEM_DROP, LV_DROP = ('by', 'size', 'what'), ('clicks', 'stars', 'by', 'car')   # (narrow: these go, the first first)
# a row: where it stands, short, and its bar's colour
SHORT = {'nogame': N_('No game found'), 'unavailable': N_('Coming soon'), 'install': N_('Not installed'),
         'installed': N_('Installed'), 'update': N_('Update ready'), 'wait': N_('After a game update'),
         'newer': N_('Coming soon'), 'ready': N_('Downloaded'), 'link': N_('Not installed'),
         'page': N_('On a web page'), 'showonly': N_('Shown only'), 'nowrcg': N_('Needs WRC Generations'),
         'notool': N_('Needs the export tool'), 'off': N_('Hidden'), 'stale': N_('Needs a rebuild'),
         'cantmake': N_("Can't be made yet"), 'launcher': N_('In ACR Launcher'), 'launcheroff': N_('Switched off'),
         'maker': N_('Not installed')}
ROW_COLOUR = {'installed': '#30D158', 'update': '#1F6FD6', 'ready': '#1F6FD6', 'install': '#D4D4D8', 'link': '#D4D4D8',
              'page': '#D4D4D8', 'off': '#8E8E93', 'stale': '#1F6FD6', 'launcher': '#D4D4D8', 'launcheroff': '#8E8E93',
              'maker': '#D4D4D8', 'other': '#5A5A63'}
NO_TOOL = _("There's no Stage Export Tool there: pick Sando-Rally-Stage-Export-Tool.exe in its folder, or the zip it "
            'came in.')
def quit_game(app, hard=False):
    """Close Assetto Corsa Rally for an install (then it is started again). The game mod is asked to quit it the
    engine's own way (appui.lua cmd "quit") and its window gets the close message too: that alone only opened the game's
    "quit?" question in it, and a driver saw nothing happen (24 Nov 2026). hard: it is still up a while later and in its
    menus (nothing being driven or saved): its process ended."""
    ig = getattr(app, 'ingame_app', None)
    if ig is not None and hasattr(ig, 'cmd'):
        ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'quit'}
    saveslot.ask_game_to_quit()
    if not hard:
        return
    try:
        menus = bool(app._pulse().in_menus())
    except Exception:
        menus = False
    if not menus:
        return
    import ctypes
    for pid in saveslot.game_pids():
        h = ctypes.windll.kernel32.OpenProcess(0x0001, False, pid)     # PROCESS_TERMINATE
        if h:
            ctypes.windll.kernel32.TerminateProcess(h, 0)
            ctypes.windll.kernel32.CloseHandle(h)


def _span(sec):
    """A time to go, as people say it: '25 minutes', '3 h 20 min'."""
    m = max(1, int(round(sec / 60)))
    return n_('%d minute', '%d minutes', m) % m if m < 60 else _('%d h %02d min') % (m // 60, m % 60)


SWITCH_CLASH = _('The game has %s in it, and it shows only one set of stages at a time. Pick the one to show: the '
                 'others stay on your PC, hidden, and come back in a second.')
CLASH = _("Only one tool's stages show in the game at a time, and the game has stages from %s. Keep one: remove the "
          'others with the tool that put them in.')
# a livery's card (liveries.status)
LV_STATUS = {'install': (_('Not in your game yet: INSTALL puts it in.'), 'info'),
             'installed': (_("In your game: in the car's liveries once the game (re)starts."), 'good'),
             'page': (_('Its link is a download page: DOWNLOAD opens it in your browser.'), 'muted'),
             'showonly': (_('Shown only: its author has not shared the file.'), 'muted')}
LV_BUTTON = {'install': _('INSTALL'), 'page': _('DOWNLOAD'), 'installed': _('REMOVE')}
LV_ROWS = 50                       # the liveries' list: rows at a time (MORE for the next)
LV_SORTS = (('top', _('Top rated')), ('new', _('Newest')), ('clicks', _('Most downloaded')))


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


def launcher_button(it, st):
    """An `install` 'launcher' item's button in this state, or None: no page is known for it, or nothing to press."""
    if st == 'maker' and not it.get('page') or st == 'installed' and not (it.get('library') or acrlauncher.path()):
        return None
    return LAUNCHER_BUTTON.get(st)


# ---------------------------------------------------------------------- an item's button (the download manager's: downloads.py)
def action(a, it, st):
    """The card's button: (label, fn, primary, game_closed: it changes the game's files), ('window', label) for a file to
    pick in the window, or None."""
    man = (a._community_man or {}).get(it['id'])
    busy = (a._community_busy or {}).get(it['id'])
    how = it.get('install')
    mine = a._export_mine(it) if how == 'export' else None
    if (getattr(a, '_community_cancel', None) or {}).get(it['id']):
        return _('CANCEL'), lambda: a.community_cancel(it), False, False
    pending = (getattr(a, '_community_pending', None) or {}).get(it['id'])
    go = '  ›'
    if pending and not busy:
        return (_('CLOSE GAME & INSTALL') + go, lambda: a.community_install(it, man), True, False)
    if how == 'launcher':
        label = launcher_button(it, st)
        if not label or busy:
            return None
        return label + ('' if st == 'installed' else go), lambda: a.launcher_open(it), st != 'installed', False
    buttons = {'manager': MANAGER_BUTTON, 'link': LINK_BUTTON, 'export': EXPORT_BUTTON}.get(how, BUTTON)
    if not (st in buttons and not busy) and mine is None:
        return None
    if how == 'manager':
        if st == 'off':
            return MANAGER_BUTTON[st] + go, lambda: a.community_show(it), True, True
        need_closed = bool(community.manager_exe(man)) or st not in ('install', 'update')
        return (MANAGER_BUTTON[st] + ('' if st == 'installed' else go), lambda: a.community_manager(it, man),
                st != 'installed', need_closed)
    if how == 'export':
        if mine is not None:
            return _('CANCEL'), lambda: a.community_export_cancel(it), False, False
        if st == 'installed':
            return EXPORT_BUTTON[st], lambda: a.community_export_remove(it), False, True
        if st in ('notool', 'nowrcg'):
            return 'window', EXPORT_BUTTON[st]
        if st == 'off':
            return EXPORT_BUTTON[st] + go, lambda: a.community_show(it), True, True
        if st == 'stale':
            return EXPORT_BUTTON[st] + go, lambda: a.community_export_rebuild(it), True, True
        # (made once the game is closed: put in line now, it starts by itself then, as in the window)
        return EXPORT_BUTTON[st] + go, lambda: a.community_export(it), True, False
    if how == 'link':
        return LINK_BUTTON[st] + ('' if st == 'installed' else go), None, st != 'installed', False
    if st == 'off':
        return BUTTON[st] + go, lambda: a.community_show(it), True, True
    if st == 'installed':
        return BUTTON[st], lambda: a.community_remove(it), False, True
    return BUTTON[st] + go, lambda: a.community_install(it, man), True, False


class CommunityUI:
    community_view = False
    community_box = None
    community_cat = 'tracks'
    community_data = None          # /api/community: {categories: [{id, name, items}]}
    community_msg = ''             # why the list could not be loaded
    _community_man = None          # item id -> its package's manifest (None: none yet)
    _community_busy = None         # item id -> what it is doing ("Downloading 40 %...")
    _community_cancel = None       # item id -> threading.Event to cancel download / page wait
    _community_pending = None      # item id -> {'it', 'man', 'path', 'force', 'quiet'} waiting for game close
    _community_close_job = None    # root.after id while waiting for the game to close
    _community_poll_job = None     # root.after id while polling for manual game close
    _community_hid = ()
    _community_game = None         # the game's folder (looked up as the page opens)
    _community_build = None
    _community_packs = None        # the stage packages in the game: {path: [stage ids]} (community.stage_packs)
    community_picks = None         # category -> the item picked, over the list (its id)
    livery_pick = None             # the livery picked, over the list (its id)
    liveries_data = None           # /api/liveries: {liveries: [...], cars: [{id, name, count}], limits}
    liveries_msg = ''              # why they could not be loaded
    livery_car = ''                # the car picked ('' all)
    livery_sort = 'top'
    _livery_upto = 0               # the list's rows shown (LV_ROWS more a MORE); 0: the first LV_ROWS
    _livery_busy = None            # livery id -> what it is doing ("Downloading 12.0 MB...")

    # -------------------------------------------------------------- open / close
    def _build_community_box(self):
        c = _c()
        self.community_box = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)
        self._community_man, self._community_busy = {}, {}
        self.root.bind('<FocusIn>', lambda _e: self._mods_changed(), add='+')

    def open_community(self, cat=None):
        if cat:
            self.community_cat = cat
        self.toggle_community_view(True)

    def toggle_community_view(self, on=None):
        on = (not self.community_view) if on is None else on
        if on == self.community_view:
            if on:
                self._render_community()
            return
        if not on:
            self._community_leave()
            self._view_box().pack(fill='x', before=self._view_end)
            self._render_strip()
            return
        self._pages_leave()                          # (HOME, the inbox, the settings, the driver page give way: app.py)
        self.community_view = True
        self._community_hid = self._page_show(self.community_box)
        side = getattr(self, '_side', None)          # (the whole width, as HOME)
        if side is not None and side.winfo_manager():
            side.pack_forget()
        self._mark_tabs()
        self._render_community()
        self.refresh_community()

    def _community_leave(self):
        if not self.community_view:
            return
        self.community_view = False
        self._page_hide(self.community_box, self._community_hid)
        self._community_hid = ()
        if getattr(self, '_side', None) is not None:
            self._pack_side()
        self._mark_tabs()

    # -------------------------------------------------------------- a stage that needs an item (DRIVE)
    def community_ready(self, need, look=False, stage_id=None, car_id=None):
        """Is the item a stage needs (its `requires`) installed? look: find the game now if it isn't known yet, and look
        at its packages afresh (DRIVE); else (a card being drawn) not known yet reads as not installed, and the
        packages are the ones looked at in the last minute. stage_id: the stage (one another tool put in the game is
        found in its packages: community.requires_ok). car_id: the event's car: one of the pool's is found by it, also when the
        catalogue has it no more (off ACR Launcher's library since: the rally goes on for those who have it)."""
        if not need:
            return True
        game = self._community_game
        if game is None and not look:
            return False
        it = self.community_item(need)
        if it is not None and it.get('install') == 'launcher' and it.get('kind') == 'car':   # (no record of it here: its files)
            return community.car_in_game(it, game or community._game())
        if it is not None and community.was_ours(it, game or community._game()):      # (our old version of it, on another road)
            return False
        if car_id and str(need).startswith('pool-'):
            return bool(community.pack_of(game or community._game(), car_id=car_id))
        return community.requires_ok(need, game, stage_id, self._stages_in_game(game or community._game(), look)
                                     if stage_id else None)

    def _stages_in_game(self, game, fresh=False):
        """community.stage_packs() of the game, kept a minute (a card is drawn often; DRIVE looks afresh)."""
        kept = getattr(self, '_stage_scan', None)
        now = time.monotonic()
        if fresh or not kept or kept[1] != game or now - kept[0] > 60:
            kept = self._stage_scan = (now, game, community.stage_packs(game, self._catalogue_stage_ids()) if game else {})
        return kept[2]

    def community_item(self, item_id):
        """An item of the catalogue by its id, or None."""
        return next((it for cat in ITEM_CATS for it in self._items(cat) if it['id'] == item_id), None) if item_id else None

    def community_name(self, item_id):
        return (self.community_item(item_id) or {}).get('name') or item_id

    def mod_files_read(self, stages, car=None):
        """DRIVE on these stages (and this car): which files of a mod's they are is read now, in a thread, to be there with the times
        (modprint.py). Those of no mod: nothing is read."""
        jobs = [modprint.job(s, car) for s in stages]
        if any(j[2] or j[3] for j in jobs):
            modprint.warm(self._community_game or community._game(), jobs)

    def mod_files(self, stage, car=None):
        """What goes with a time on this stage in this car: the mod's files it was driven with, or None (no mod's, or not read yet: read
        now, for the next time it is asked)."""
        j = modprint.job(stage, car)
        if not (j[2] or j[3]):
            return None
        game = self._community_game or community._game()
        got = modprint.now(game, j[0], j[1]) if game else None
        if got is None:
            modprint.warm(game, [j])
        return got or None

    def community_missing(self, ch, what):
        """DRIVE on a stage of a community item not installed in the game (ch['requires']), or in a driver's car that isn't
        (ch: the event's car): asked whether to install it now; yes: its install started (_community_start), the app's
        download manager open on it, DRIVE again once it is in. -> True when DRIVE stops here."""
        need = (ch or {}).get('requires')
        it = self.community_item(need)
        if self.community_ready(need, look=True, stage_id=(ch or {}).get('stageId'), car_id=None if (ch or {}).get('stageId') else (ch or {}).get('id')):
            it = next((x for x in self._items('tracks') if x['id'] == need), None) if need else None
            if it is not None and community.old_road(self._community_game or community._game(),
                                                     (self._community_man or {}).get(need)):
                return self._community_offer(it, _(
                    '%s is on %s, and your version of it has another road: your time could not be compared.\n\n'
                    'Get the right version now? DOWNLOADS opens in the ACR DAILY app and shows how it goes; when it is in, click DRIVE '
                    'again.') % (what, self.community_name(need)))
            if it is None or self._list_missing(it) is None:
                return False
            return self._not_in_game_yet(it, what)
        car = 'telemetry' in ch and not ch.get('stageId')
        if it is None and str(need).startswith('pool-'):
            messagebox.showinfo('ACR Daily', _("%s needs %s, which isn't in your game. Its maker has it.") % (what, ch.get('name') or ch.get('stageName') or need)
                                + '\n\n' + _('Once it is in your game, click DRIVE again.'))
            return True
        if it is None and str(need).startswith(stageswitch.MOD):
            # (the list not here yet, or the mod off the site since the rally was made)
            messagebox.showinfo('ACR Daily', _("%s needs a driver's mod (%s) that isn't in your game, and DOWNLOADS doesn't have it now. "
                                               'Look at its page on the website.') % (what, ch.get('name') or ch.get('stageName') or need))
            self.refresh_community()
            return True
        if it is not None and it.get('install') == 'launcher':
            return self._launcher_offer(it, what)
        words = (_("%s is driven in %s, a car that isn't in your game yet.\n\nInstall it now? DOWNLOADS opens in "
                   'the ACR DAILY app and shows how it goes; when it is in, click DRIVE again.') if car else
                 _("%s is on %s, a community track that isn't in your game yet.\n\nInstall it now? DOWNLOADS opens in "
                   'the ACR DAILY app and shows how it goes; when it is in, click DRIVE again.')) % (what, self.community_name(need))
        if it is not None and it.get('install') == 'export':
            words += '\n\n' + _('It is made on your PC from your own WRC Generations: about %d minutes.') % int(
                (self._exporter(it) or {}).get('minutes') or 40)
        return self._community_offer(it, words, 'cars' if car else 'tracks')

    def _community_offer(self, it, words, tab='tracks'):
        """Asked; yes: the item's INSTALL or UPDATE started, the download manager open on it (its tab). -> True (DRIVE stops here)."""
        if messagebox.askyesno('ACR Daily', words):
            ig = getattr(self, 'ingame_app', None)
            if ig is not None and ig.shown:
                ig.prep = None
                ig.downloads(tab)
                if it is not None:
                    d = getattr(self, 'downloads', None)     # (seen in the app's download manager as well)
                    if d is not None:
                        d.beside(('item', str(it['id'])), lambda: self._community_start(it))
                    else:
                        self._community_start(it)
            else:
                self.open_community(tab)
                if it is not None:
                    self.community_pick(it['id'])
                    self._community_start(it)
        return True

    def _launcher_offer(self, it, what):
        """DRIVE on what this app doesn't install and the game hasn't (what: the rally's name): who has it, and that opened.
        -> True (DRIVE stops here)."""
        name, st = it.get('name') or it['id'], self._community_status(it)
        if st == 'launcheroff':
            ask = _('%s needs %s. It is on your PC, but switched off in ACR Launcher.\n\nOpen ACR Launcher now? Switch it on there, '
                    'then click DRIVE again.') % (what, name)
        elif it.get('library'):
            ask = _("%s needs %s, which isn't in your game yet. ACR Launcher installs it.\n\nOpen ACR Launcher now? Install it there, "
                    'then click DRIVE again.') % (what, name)
        else:
            who = _("%s needs %s, which isn't in your game, and its maker gives it only to their supporters.") if it.get('members') else \
                _("%s needs %s, which isn't in your game. Its maker has it.")
            ask = who % (what, name) + '\n\n' + (_("Open its maker's page now? Once it is in your game, click DRIVE again.") if it.get('page') else
                                                 _('Once it is in your game, click DRIVE again.'))
            if not it.get('page'):
                messagebox.showinfo('ACR Daily', ask)
                return True
        if messagebox.askyesno('ACR Daily', ask):
            self.launcher_open(it)
        return True

    def launcher_open(self, it=None):
        """ACR Launcher opened: the app window's button (it None), or an item of its library, one switched off there, one to
        manage there. One only its maker has: the maker's page."""
        if it is not None and self._community_status(it) == 'maker':
            if it.get('page'):
                webbrowser.open(it['page'])
            return
        if it is not None and not self._ours_out(it):
            return
        if acrlauncher.path() is not None:
            acrlauncher.drop_setups()
        elif proton.is_wine():                            # (Linux: a program of its own there, outside Proton, unpacked anywhere: docs/linux.md)
            if not messagebox.askyesno('ACR Daily', _(
                    'ACR Launcher, the free mod manager by VictorLab75, has a Linux version of its own: what you install with it can be '
                    'driven here too. If you have it, open it from its folder.\n\nOpen its download page? Take the .tar.gz: the README '
                    'in it says the rest.')):
                return
        else:
            return self._launcher_get()
        acrlauncher.open_it()

    def _ours_out(self, it):
        """Our own version of what ACR Launcher has now (community.was_ours), out of the game before it puts its one in: the two are files of
        the same names, in two folders. -> False: the game is open, it stays (said)."""
        game = self._community_game or community._game()
        try:
            gone = [community.uninstall(game, i) for i in community.was_ours(it, game)]
        except community.CommunityError as e:
            messagebox.showinfo('ACR Daily', CLOSE_GAME if e.kind == 'running' else str(e))
            return False
        if gone:
            self._lists_update(force=True)
            self.refresh_community()
        return True

    _launcher_getting = None                              # ACR Launcher's setup on its way: {'stop': pressed again, 'frac': how far}

    def _launcher_get(self):
        """ACR Launcher isn't on this PC: its setup downloaded from its own page and opened, once the player says yes. Pressed again
        meanwhile: stopped, if they want."""
        now = self._launcher_getting
        if now is not None:
            if messagebox.askyesno('ACR Daily', _('ACR Launcher is being downloaded. Stop it?')):
                now['stop'] = True
            return
        if not messagebox.askyesno('ACR Daily', _(
                "ACR Launcher isn't on this PC. It is a free mod manager by VictorLab75, made apart from ACR Daily: what you install with it "
                'can be driven here too.\n\nDownload it from its page on GitHub and open its setup? Windows may ask first whether you trust it.')):
            return
        now = self._launcher_getting = {'stop': False, 'frac': 0.0}
        self._launcher_show()
        ui, last = _c().ui, [0]

        def progress(done, total):
            pct = int(100 * done / total) if total else 0
            if pct != last[0]:
                last[0] = pct
                ui(self.root, at, pct / 100)

        def at(frac):
            now['frac'] = frac
            self._launcher_show()

        def go():
            try:
                p, err = acrlauncher.get_setup(progress, lambda: now['stop']), None
            except community.CommunityError as e:
                p, err = None, e
            except Exception as e:                        # (never a button that stays at 40 %)
                p, err = None, community.CommunityError('download', str(e))
            try:
                ui(self.root, done, p, err)
            except RuntimeError:                          # (the app closed meanwhile)
                pass

        def done(p, err):
            self._launcher_getting = None
            self._launcher_show()
            if now['stop']:
                return
            if err is None:
                try:
                    return acrlauncher.run_setup(p)
                except OSError as e:                      # (Windows wouldn't, or the player said no to its question)
                    if getattr(e, 'winerror', None) == 1223:
                        return
                    err = e
            if messagebox.askyesno('ACR Daily', _("ACR Launcher's setup couldn't be downloaded or opened (%s).\n\nOpen its download page?")
                                   % (getattr(err, 'detail', '') or err)):
                webbrowser.open(acrlauncher.PAGE)
        threading.Thread(target=go, daemon=True).start()

    def _launcher_show(self):
        """How far its download is, on both its buttons: the app window's and DOWNLOADS'."""
        L = getattr(self, 'launcher', None)
        if L is not None:
            L.mods_progress(self._launcher_getting and self._launcher_getting['frac'])

    def _mods_changed(self):
        """This window is in front again: mods put in, switched or taken out meanwhile (in ACR Launcher, or by hand) are seen at once,
        and the lists made right for them, with nothing to press. (Their folders' times say whether there is anything to read.)"""
        game, now = self._community_game, time.monotonic()
        if not game or now - getattr(self, '_mods_seen_at', -1e9) < 3 or getattr(self, '_mods_looking', False) or self._community_busy or \
                getattr(self, '_lists_busy', False) or getattr(self, '_lists_tools_busy', False) or getattr(self, '_export_now', None):
            return
        self._mods_seen_at = now
        stamp = acrlauncher.stamp(game)
        if stamp == getattr(self, '_mods_stamp', None):
            return
        self._mods_looking = True
        # (a list that couldn't be made with the mods there were is tried again with others: never again and again with the same)
        mods = acrlauncher.mods(game)
        if mods != getattr(self, '_mods_had', mods):
            self._lists_failed = self._cars_failed = False
        self._mods_had = mods
        ids = self._catalogue_stage_ids()

        def go():
            got = None
            try:
                got = (community.stage_packs(game, ids), stageswitch.state(game), stageswitch.parked_packs(game, ids))
            except OSError:                              # (being moved just now: the next time)
                pass
            _c().ui(self.root, done, got)

        def done(got):
            self._mods_looking = False
            if got is not None:
                self._stage_scan = None
                self._set_community(None, {}, self.community_msg, game, self._community_build, [], got[0], None, *got[1:])
                self._mods_stamp = stamp
        threading.Thread(target=go, daemon=True).start()

    def _not_in_game_yet(self, it, what):
        """DRIVE on a track installed but not in the game's Rally Weekend yet (_list_missing): said, and the tools and the
        list started when the game is closed (before, the game was closed and set up, and DRIVE ended on "unexpected
        stage id": a player, 17 Dec 2026). -> True (DRIVE stops here)."""
        name = it.get('name') or self.community_name(it['id'])
        if community.game_running():
            messagebox.showinfo('ACR Daily', _("%s is on %s: it is installed, but not in the game yet.\n\nClose Assetto "
                                               "Corsa Rally: ACR Daily then adds it to the game (DOWNLOADS shows how it "
                                               "goes). Then click DRIVE again.") % (what, name))
            return True
        self.lists_retry()
        problem = self._list_missing(it)
        busy = getattr(self, '_lists_tools_busy', False) or getattr(self, '_lists_busy', False)
        if busy or not problem:
            messagebox.showinfo('ACR Daily', _('%s is on %s: it is installed, but not in the game yet. ACR Daily is '
                                               'adding it now (DOWNLOADS shows how it goes): click DRIVE again once it is '
                                               'done.') % (what, name))
        else:
            messagebox.showwarning('ACR Daily', _("%s is on %s: it is installed, but not in the game yet.\n\n%s") % (
                what, name, problem))
        return True

    def _community_pending_of(self, item_id):
        return (getattr(self, '_community_pending', None) or {}).get(item_id)

    def _community_cancelling(self, item_id):
        return (getattr(self, '_community_cancel', None) or {}).get(item_id)

    def _community_start(self, it):
        """What a track's card button does to get it into the game, started as if clicked: INSTALL, UPDATE, SHOW (hidden by
        the stage switch), REBUILD (after a game update), FIND TOOL / FIND GAME (a WRC Generations stage's needs). Not
        for one that can't go in yet (its card says why)."""
        st = self._community_status(it)
        man = (self._community_man or {}).get(it['id'])
        how = it.get('install')
        if st == 'off':
            self.community_show(it)
        elif how == 'launcher':
            if st != 'installed':
                self.launcher_open(it)
        elif how == 'export':
            if st == 'stale':
                self.community_export_rebuild(it)
            elif st == 'notool':
                self.community_find_tool(it)
            elif st == 'nowrcg':
                self.community_find_wrcg()
            elif st in ('install', 'update', 'cantmake') and not self._export_mine(it):
                self.community_export(it)
        elif how == 'manager':
            if man is not None and st in ('install', 'ready', 'update'):
                self.community_manager(it, man)
        elif not how and man is not None and st in ('install', 'update'):
            self.community_install(it, man)

    def community_select(self, cat):
        if cat != self.community_cat:
            self.community_cat = cat
            self._render_community()

    def _cat_count(self, cat):
        return len((self.liveries_data or {}).get('liveries') or []) if cat == 'liveries' else len(self._items(cat))

    # -------------------------------------------------------------- the list
    def refresh_community(self):
        """The list from the server, each item's package from GitHub, the game's folder and build (in a thread)."""
        def go():
            msg, data, mans = '', None, {}
            try:
                data = community.catalog(self.api)
            except Exception as e:                   # (no internet, the server down: said on the page)
                msg = _("Couldn't load the community's content (%s).") % e
            for cat in (data or {}).get('categories', []):
                for it in cat.get('items', []):
                    try:
                        mans[it['id']] = community.manifest(it)
                    except community.CommunityError as e:
                        # (GitHub not reached: the package known already stays, not "coming soon" for a lost answer)
                        mans[it['id']] = (getattr(self, '_community_man', None) or {}).get(it['id']) \
                            if e.kind == 'download' else None
            try:
                from .modinstall import game_dir
                game = game_dir()
            except Exception:
                game = None
            build = community.game_build(game)
            gone = community.guard(game, build) if game else []
            from . import langpack
            langpack.guard(game)
            packs = community.stage_packs(game, self._catalogue_stage_ids(data)) if game else {}
            switch = stageswitch.state(game) if game else {}
            parked = stageswitch.parked_packs(game, self._catalogue_stage_ids(data)) if game else {}
            env = None
            if any(it.get('install') == 'export' for cat in (data or {}).get('categories', []) for it in cat.get('items', [])):
                s = settings.load()
                env = stageexport.environment(s.get(stageexport.SETTING), search=not getattr(self, '_export_searched', False),
                                              wrcg=s.get(stageexport.WRCG_SETTING))
                self._export_searched = True             # (the PC looked through once a session, unless shown)
            self._list_current(game)                     # (the mods' files read here once: the window asks again and has it at once)
            _c().ui(self.root, self._set_community, data, mans, msg, game, build, gone, packs, env, switch, parked)
            try:
                lv, lmsg = self.api.liveries(), ''
            except Exception as e:                   # (no internet, an older server: said on its tab)
                lv, lmsg = None, _("Couldn't load the liveries (%s).") % e
            _c().ui(self.root, self._set_liveries, lv, lmsg)
        threading.Thread(target=go, daemon=True).start()

    def look_mods(self, every=30):
        """The list again while DOWNLOADS is open, or after a run on a mod of mine: one I sent in on the website a moment ago is
        there to install and drive, what is left of it to drive. Only the list: no package is fetched again. (Signed out there
        is nothing of mine in it.)"""
        now = time.monotonic()
        if now - getattr(self, '_mods_at', -1e9) < every or not (getattr(self, 's', None) or {}).get('token'):
            return
        self._mods_at = now

        def go():
            try:
                data = community.catalog(self.api)
            except Exception:                        # (no internet: what is there stays)
                return
            have, mans = getattr(self, '_community_man', None) or {}, {}
            for cat in data.get('categories', []):
                for it in cat.get('items', []):
                    if it.get('mod') or it['id'] not in have:
                        try:
                            mans[it['id']] = community.manifest(it)
                        except community.CommunityError:
                            mans[it['id']] = have.get(it['id'])
            _c().ui(self.root, self._mods_looked, data, mans)
        threading.Thread(target=go, daemon=True).start()

    def _mods_looked(self, data, mans):
        self.community_data = data
        self._community_man = dict(self._community_man or {}, **mans)
        self._names_renewed()
        if self.community_view:
            self._render_community()

    def _names_renewed(self):
        """What the site calls the installed drivers' stages by now, kept with them: our list names a stage it made the entry of the same
        way (stageentry.py), so it is looked at again when one changed."""
        from . import drivermods
        if self._community_game and drivermods.renew(self._community_game, self._community_man or {}):
            self._lists_update()

    def _set_liveries(self, data, msg):
        if data is not None:
            self.liveries_data = data
        self.liveries_msg = msg
        if self.community_view and self.community_cat == 'liveries':
            self._render_community()

    def _set_community(self, data, mans, msg, game, build, gone, packs=None, env=None, switch=None, parked=None):
        if data is not None:
            self.community_data = data
        self._community_man = dict(self._community_man or {}, **mans)
        self.community_msg = msg
        self._community_game, self._community_build = game, build
        if data is not None:
            self._names_renewed()
        self._mods_stamp = acrlauncher.stamp(game)
        self._mods_had = acrlauncher.mods(game)
        if packs is not None:
            self._community_packs = packs
        if switch is not None:
            self._community_switch, self._community_parked = switch, parked or {}
            self._check_stale(game, build)
        if env is not None:
            self._export_set_env(env)                   # (a stage still being made from before: followed again)
        if switch is not None and game:
            self._community_list = self._list_current(game)
            self._lists_update()                        # (a set changed elsewhere: its calendars, the one list made again)
        if switch is not None and not getattr(self, '_lists_busy', False):
            self._rally_weekend_guard()                 # (a set hidden elsewhere: its calendar not left in the save)
        if gone:
            names = {it['id']: it.get('name') or it['id'] for cat, _l in CATEGORIES for it in self._items(cat)}
            messagebox.showinfo('ACR Daily', _('Assetto Corsa Rally has been updated, so these were taken out of the '
                                               'game until a package for this version is up: %s.') % ', '.join(names.get(g, g) for g in gone))
        if self.community_view:
            self._render_community()
        if getattr(self, 'home_view', False):
            self._render_home()                      # (its COMMUNITY tile: what is new)
        if getattr(self, 'tt_view', False):
            self._render_tt()                        # (a time trial on a community track: installed or not)

    def _items(self, cat):
        """A category's tracks or cars (the liveries: _livery_list)."""
        for c in (self.community_data or {}).get('categories', []):
            if c.get('id') == cat:
                return c.get('items', [])
        return []

    def _ids_now(self):
        """The ids of all the site's list has, or None while it isn't here (drivermods.older)."""
        cats = (self.community_data or {}).get('categories')
        return {x.get('id') for c in cats for x in c.get('items') or ()} if cats else None

    # -------------------------------------------------------------- drawing
    def _render_community(self):
        if self.community_box is None or not self.community_view:
            return
        c = _c()
        box = self.community_box
        for w in box.winfo_children():
            w.destroy()
        self._community_tiles = {}
        k = box.winfo_fpixels('1i') / 96
        scroll = tiles.ScrollArea(box, c.BG)             # (more items than the window has room for: it scrolls)
        scroll.outer.pack(fill='both', expand=True)
        page = self._community_page = scroll.inner
        # the photo across the top, the words on it (a tile as HOME's)
        head = tiles.Tile(page)
        head.min_h = round(HEAD_H * k)
        head.frame.pack(fill='x', padx=20, pady=(0, 12))
        head.render({'photo': 'community', 'bottom': True, 'title': _('COMMUNITY'), 'sizes': (34, 30, 26), 'button': False,
                     'lines': [(_('Tracks, cars and liveries made by the community'), 'sub'),
                               (_("Installed into the game in one click, taken out as easily. Find them in the game's "
                                  "rally selection and the cars' liveries."), 'info')]})
        # the categories: the one shown underlined
        row = tk.Frame(page, bg=c.BG)
        row.pack(fill='x', padx=20, pady=(0, 12))
        for cat, label in CATEGORIES:
            on = cat == self.community_cat
            f = tk.Frame(row, bg=c.BG, cursor='hand2')
            f.pack(side='left', padx=(0, 22))
            l = tk.Label(f, text='%s  %d' % (label, self._cat_count(cat)), bg=c.BG, fg=c.WHITE if on else c.FG2,
                         font=(c.FONT_C, 14), cursor='hand2')
            l.pack()
            tk.Frame(f, bg=COMMUNITY_COLOUR if on else c.BG, height=3).pack(fill='x')
            for x in (f, l):
                x.bind('<Button-1>', lambda _e, kk=cat: self.community_select(kk))
        if self.community_cat == 'liveries':
            self._render_liveries(page)
            return
        # the category's items: cards two by two
        if self.community_data is None:
            tk.Label(page, text=self.community_msg or _('Loading…'), bg=c.BG, fg=c.MUTED, font=(c.FONT, 10)).pack(
                anchor='w', padx=20)
            return
        items = self._items(self.community_cat)
        if not items:
            said = {'tracks': _('No tracks yet. They will be here as the community makes them.'),
                    'cars': _('No cars yet. They will be here as the community makes them.')}
            tk.Label(page, text=said.get(self.community_cat, ''), bg=c.BG,
                     fg=c.MUTED, font=(c.FONT, 10)).pack(anchor='w', padx=20)
            return
        clash = self._community_clash()
        if clash and self.community_cat == 'tracks':     # (the game's one stage list: one tool's stages show)
            sets = self._switchable()
            words = SWITCH_CLASH % self._and([SWITCH_NAMES[g] for g in sets]) if sets and len(clash) == len(sets) \
                else CLASH % self._and(clash)
            warn = tk.Label(page, text=words, bg='#3A2A00', fg=c.WHITE, font=(c.FONT, 10), anchor='w',
                            justify='left', wraplength=round(600 * k), padx=12, pady=8)
            warn.pack(fill='x', padx=20, pady=(0, 0 if self._switchable() else 12))
            warn.bind('<Configure>', lambda e, w=warn: w.configure(wraplength=max(200, e.width - round(24 * k)))
                      if abs(int(w.cget('wraplength')) - (e.width - round(24 * k))) > 4 else None)
            if self._switchable():                       # (London and WRC Generations both in: one click each way)
                row = tk.Frame(page, bg='#3A2A00')
                row.pack(fill='x', padx=20, pady=(0, 12))
                for g in self._switchable():
                    self._btn(row, _('SHOW ONLY %s') % SWITCH_NAMES[g].upper(), lambda g=g: self._community_show_group(g),
                              surface='#3A2A00').pack(side='left', padx=(12, 0), pady=(0, 10))
        if self.community_picks is None:
            self.community_picks = {}
        ids = [it['id'] for it in items]
        if self.community_picks.get(self.community_cat) not in ids:
            self.community_picks[self.community_cat] = ids[0]
        pick = items[ids.index(self.community_picks[self.community_cat])]
        if self.community_cat == 'tracks' and len(items) > 1:
            self._export_strip(page, items)              # (over the card: INSTALL ALL and how far, seen first)
        grid = tk.Frame(page, bg=c.BG)                   # the one picked, in full
        grid.pack(fill='x', pady=(0, 12))
        t = tiles.TileRow(grid, 1, base=round(CARD_H * k)).add(tiles.Tile(grid, restyle=self._btn_style))
        self._community_tile = t
        self._community_tiles[pick['id']] = t
        self._community_fill(t, pick)
        self._community_table(page, items, pick['id'])

    # each item's status while the list is drawn: asked for five times over, worked out once (statuses_kept)
    _status_kept = None

    @contextlib.contextmanager
    def statuses_kept(self):
        was, self._status_kept = self._status_kept, {} if self._status_kept is None else self._status_kept
        try:
            yield
        finally:
            self._status_kept = was

    def _community_status(self, it):
        kept = self._status_kept
        if kept is None:
            return self._status_now(it)
        if it['id'] not in kept:
            kept[it['id']] = self._status_now(it)
        return kept[it['id']]

    def _status_now(self, it):
        man = (self._community_man or {}).get(it['id'])
        st = community.status(it, man, self._community_game, self._community_build, self._community_packs,
                              getattr(self, '_export_env', None))
        group = drivermods.group(self._community_game, it)
        if group in stageswitch.GROUPS and (getattr(self, '_community_switch', None) or {}).get(group) == 'off':
            if st == 'installed' and not it.get('install'):            # (London: ours, its files parked)
                return 'off'
            if it.get('install') in ('export', 'manager') and st != 'installed' and \
                    community.stages_in_game(it, getattr(self, '_community_parked', None)):
                return 'stale' if group in self._stale_sets() else 'off'
        return st

    def _community_spec(self, it):
        """An item's card: its picture behind, where it stands in this game (badge, last line), its button."""
        man = (self._community_man or {}).get(it['id'])
        st = self._community_status(it)
        busy = (self._community_busy or {}).get(it['id'])
        info = [_('by %s') % it['author']] if it.get('author') else []
        if self.rating(it['id']).get('votes'):
            info.append(liveries.stars_text(self.rating(it['id'])))
        if man and (man.get('zip') or {}).get('size'):
            info.append(community.size_text(man['zip']['size']))
        if man and man.get('version'):
            info.append(_('version %s') % man['version'])
        key = photos.fetch(it.get('image'), then=lambda: _c().ui(self.root, self._community_redraw, it['id']))
        pending = self._community_pending_of(it['id'])
        if pending and not busy:
            words, kind = _('Downloaded. Ready to install once Assetto Corsa Rally closes.'), 'info'
            badge = BADGE['ready']
            button = True
        else:
            words, kind = (busy, 'info') if busy else self._other_tool_words(it, man, st) or STATUS[st]
            badge = BADGE.get(st)
            buttons = {'manager': MANAGER_BUTTON, 'link': LINK_BUTTON, 'export': EXPORT_BUTTON}.get(it.get('install'), BUTTON)
            button = bool(st in buttons and not busy) or self._export_mine(it) is not None or bool(
                self._community_cancelling(it['id']))
            if it.get('install') == 'launcher':
                button = bool(launcher_button(it, st))
        frac = (getattr(self, '_community_frac', None) or {}).get(it['id']) if busy else None
        own = it.get('photo') if photos.has(it.get('photo')) else \
            photos.for_stage(it['stages'][0].get('stageId')) if it.get('stages') else None     # (bundled with the app: London's render)
        credits = _('Credits: %s') % it['credits'] if it.get('credits') else ''
        return st, {'photo': key or own or 'community', 'bottom': True, 'badge': badge, 'title': it.get('name', ''),
                    'sizes': (26, 23, 20), 'button': button, 'progress': frac,
                    'lines': [(it.get('subtitle'), 'sub'), (' '.join(w for w in (it.get('about'), it.get('description')) if w), 'info'),
                              ('   ·   '.join(info), 'muted'), (credits, 'muted'), (words, kind)]}

    def _community_fill(self, t, it):
        st, spec = self._community_spec(it)
        if t.button is not None:
            t.button.destroy()
            t.button = None
        if spec['button'] and self._community_cancelling(it['id']):
            t.button = self._btn(t.cv, _('CANCEL'), lambda: self.community_cancel(it))
        elif spec['button'] and self._community_pending_of(it['id']) and not (self._community_busy or {}).get(it['id']):
            label = (_('CLOSE GAME & INSTALL') if community.game_running() else BUTTON['install']) + '  ›'
            t.button = self._btn(t.cv, label, lambda: self.community_install(
                it, (self._community_man or {}).get(it['id'])), primary=True)
        elif spec['button'] and it.get('install') == 'manager' and st == 'off':
            t.button = self._btn(t.cv, MANAGER_BUTTON[st] + '  ›', lambda: self.community_show(it), primary=True)
        elif spec['button'] and it.get('install') == 'manager':
            man = (self._community_man or {}).get(it['id'])
            t.button = self._btn(t.cv, MANAGER_BUTTON[st] + ('' if st == 'installed' else '  ›'),
                                 lambda: self.community_manager(it, man), primary=st != 'installed')
        elif spec['button'] and it.get('install') == 'export':
            if self._export_mine(it) is not None:
                t.button = self._btn(t.cv, _('CANCEL'), lambda: self.community_export_cancel(it))
            elif st == 'installed':
                t.button = self._btn(t.cv, EXPORT_BUTTON[st], lambda: self.community_export_remove(it))
            elif st == 'notool':
                t.button = self._btn(t.cv, EXPORT_BUTTON[st] + '  ›', lambda: self.community_find_tool(it), primary=True)
            elif st == 'nowrcg':
                t.button = self._btn(t.cv, EXPORT_BUTTON[st] + '  ›', self.community_find_wrcg, primary=True)
            elif st == 'off':
                t.button = self._btn(t.cv, EXPORT_BUTTON[st] + '  ›', lambda: self.community_show(it), primary=True)
            elif st == 'stale':
                t.button = self._btn(t.cv, EXPORT_BUTTON[st] + '  ›', lambda: self.community_export_rebuild(it),
                                     primary=True)
            else:
                t.button = self._btn(t.cv, EXPORT_BUTTON[st] + '  ›', lambda: self.community_export(it), primary=True)
        elif spec['button'] and it.get('install') == 'launcher':
            t.button = self._btn(t.cv, launcher_button(it, st) + ('' if st == 'installed' else '  ›'), lambda: self.launcher_open(it),
                                 primary=st != 'installed')
        elif spec['button'] and it.get('install') == 'link':
            t.button = self._btn(t.cv, LINK_BUTTON[st] + ('' if st == 'installed' else '  ›'),
                                 lambda: self._community_page_open(it, t.button), primary=st != 'installed')
        elif spec['button']:
            if st == 'off':
                t.button = self._btn(t.cv, BUTTON[st] + '  ›', lambda: self.community_show(it), primary=True)
            elif st == 'installed':
                t.button = self._btn(t.cv, BUTTON[st], lambda: self.community_remove(it))
            else:
                t.button = self._btn(t.cv, BUTTON[st] + '  ›', lambda: self.community_install(
                    it, (self._community_man or {}).get(it['id'])), primary=True)
        # its author's own page for it (Hattori Rally's Patreon post for Lousã): a link under its words
        sup = community.support_of(it)
        link = getattr(t, '_support', None)
        if link is not None and getattr(link, '_url', None) != sup.get('url'):
            link.destroy()
            link = t._support = None
        if link is None and sup.get('name') and str(sup.get('url') or '').startswith('https://'):
            link = t._support = self._link(t.cv, _('%s on %s') % (it.get('author') or it.get('name', ''),
                                                                   sup['name']) + '  ›',
                                           lambda u=sup['url']: webbrowser.open(u))
            link._url = sup['url']
        spec['below'] = [[link]] if link is not None else []
        t.render(spec, t._w or None)

    def _community_redraw(self, item_id):
        """Its card again if it is the one picked (its download's progress, its picture come), and its row."""
        t = (getattr(self, '_community_tiles', None) or {}).get(item_id)
        it = next((x for cat, _l in CATEGORIES for x in self._items(cat) if x['id'] == item_id), None)
        if self.community_view and t is not None and it is not None and t.frame.winfo_exists():
            self._community_fill(t, it)
        tree = getattr(self, '_community_tree', None)
        if it is not None and tree is not None and tree.winfo_exists() and tree.exists(item_id):
            st, values = self._community_row(it)
            tree.item(item_id, values=values, image=self._row_img(st))
        if it is not None and it.get('kind', 'track') == 'track' and (
                not (self._community_busy or {}).get(item_id)
                or getattr(self, '_all_queue', None) is not None
                or getattr(self, '_export_now', None) is not None):
            self._export_strip_show()

    # -------------------------------------------------------------- the list (a server browser, browserui.table)
    def _row_img(self, st):
        if getattr(self, '_row_imgs', None) is None:
            from .browserui import bar_images
            self._row_imgs = bar_images(self.root, ROW_COLOUR)
        return self._row_imgs.get(st) or self._row_imgs['other']

    def _community_row(self, it):
        """An item's row: name, who made it, what it is, its package's size, where it stands (short)."""
        man = (self._community_man or {}).get(it['id'])
        st = self._community_status(it)
        busy = (self._community_busy or {}).get(it['id'])
        size = community.size_text(man['zip']['size']) if man and (man.get('zip') or {}).get('size') else ''
        mine = self._export_mine(it) if it.get('install') == 'export' else None
        prog = (self._export_now or {}).get('progress') if mine == 'now' else None
        if prog is not None and prog.phase != 'remove':
            busy = _('Making it: %d%%') % int(100 * prog.fraction())      # (the card says the rest)
        elif mine == 'next':
            busy = _('Next in line')
        elif mine == 'wait':
            busy = _('Waiting for the game to close')
        if not busy and self._community_pending_of(it['id']):
            busy = _(SHORT['ready'])
        return st, (it.get('name') or it['id'], it.get('author') or '', it.get('subtitle') or '', size,
                    busy or _(SHORT.get(st, st)))

    def _community_table(self, page, items, picked):
        """Every item of the category a row, one under another (the page scrolls); the one picked selected."""
        from .browserui import table
        c = _c()
        f = tk.Frame(page, bg=c.BG)
        f.pack(fill='x', padx=20, pady=(0, 20))
        t = self._community_tree = table(f, self.root, ITEM_COLS, ITEM_DROP)
        t.pack(fill='x')
        for i, it in enumerate(items):
            st, values = self._community_row(it)
            t.insert('', 'end', iid=it['id'], image=self._row_img(st), values=values, tags=('odd',) if i % 2 else ())
        t.configure(height=len(items))
        t.selection_set(picked)
        t.bind('<<TreeviewSelect>>', lambda _e: self._community_row_picked())
        t.bind('<Double-1>', self._community_row_go)
        t.bind('<Return>', self._community_row_go)

    def community_pick(self, item_id):
        """Show that item over the list (its card), the list as it is."""
        it = next((x for x in self._items(self.community_cat) if x['id'] == item_id), None)
        t = getattr(self, '_community_tile', None)
        if it is None or t is None or not t.frame.winfo_exists():
            return
        (self.community_picks or {}).update({self.community_cat: item_id})
        self._community_tiles = {item_id: t}
        self._community_fill(t, it)
        tree = getattr(self, '_community_tree', None)
        if tree is not None and tree.exists(item_id) and tuple(tree.selection()) != (item_id,):
            tree.selection_set(item_id)

    def _community_row_picked(self):
        sel = self._community_tree.selection()
        if sel and sel[0] not in self._community_tiles:
            self.community_pick(sel[0])

    def _community_row_go(self, e=None):
        """A double click (or Enter): its card's first step, when it puts something in (never REMOVE or MANAGE)."""
        t = self._community_tree
        iid = t.identify_row(e.y) if e is not None and e.type == tk.EventType.ButtonPress else (t.selection() or [None])[0]
        it = next((x for x in self._items(self.community_cat) if x['id'] == iid), None)
        if it is None:
            return
        self.community_pick(iid)
        man = (self._community_man or {}).get(iid)
        st = self._community_status(it)
        if st == 'off':
            self.community_show(it)
        elif st == 'stale':
            self.community_export_rebuild(it) if it.get('install') == 'export' else self.community_manager(it, man)
        elif it.get('install') == 'export' and self._export_mine(it) is None and st in ('install', 'notool', 'nowrcg'):
            {'install': self.community_export, 'notool': self.community_find_tool,
             'nowrcg': lambda _it: self.community_find_wrcg()}[st](it)
        elif it.get('install') == 'manager' and st in ('install', 'ready'):
            self.community_manager(it, man)
        elif it.get('install') == 'link' and st == 'link':
            self._community_page_open(it)
        elif it.get('install') == 'launcher' and st != 'installed' and launcher_button(it, st):
            self.launcher_open(it)
        elif not it.get('install') and st in ('install', 'update'):
            self.community_install(it, man)

    # -------------------------------------------------------------- install / remove
    def _progress(self):
        """The window saying what goes on while the game is closed for an install (installprogress.py)."""
        p = getattr(self, '_install_progress', None)
        if p is None:
            from .installprogress import InstallProgress
            p = self._install_progress = InstallProgress(self.root)
        return p

    def _dl_ended(self, kind, ident, e=None):
        """One of the download manager's (downloads.py) done (e: why not): told there, no window of its own for each.
        -> True when it was one of its."""
        d = getattr(self, 'downloads', None)
        return bool(d is not None and d.ended((kind, str(ident)), e))

    def _progress_close(self):
        p = getattr(self, '_install_progress', None)
        if p is not None:
            p.close()

    def _community_say(self, item_id, text, frac=None):
        """What the item's card says it is doing (None: nothing), and how far (0..1: a bar under it; None: no bar)."""
        p = getattr(self, '_install_progress', None)
        if text and p is not None and p.shown:        # (the game closed for it: the progress window says it too)
            try:
                p.show(step=text, frac=frac)
            except tk.TclError:
                pass
        if self._community_busy is None:
            self._community_busy = {}
        if getattr(self, '_community_frac', None) is None:
            self._community_frac = {}
        if text:
            self._community_busy[item_id] = text
            self._community_frac[item_id] = frac
        else:
            self._community_busy.pop(item_id, None)
            self._community_frac.pop(item_id, None)
        self._community_redraw(item_id)

    def community_install(self, it, man, quiet=False):
        """INSTALL (or UPDATE): its package downloaded, built here if it is made so, and put into the game. quiet:
        INSTALL ALL's (asks nothing: what stops it is its error, _community_done)."""
        game = self._community_game
        if not game or not man:
            return
        pending = self._community_pending_of(it['id'])
        if pending:
            if not community.game_running():
                self._community_finish_pending(it['id'], relaunch=False)
            elif not quiet:
                self._community_prompt_close_install(it, pending)
            else:
                self._community_done(it, community.CommunityError('running'))
            return
        if self._community_cancelling(it['id']):
            return
        clash = community.clashes(game, man)
        force = False
        older = bool(clash) and set(clash) <= set(community.older_files(game, man))   # (its own stages, put in by hand before)
        if clash and quiet:
            self._community_done(it, community.CommunityError('clash', (
                _('another version of it is in the way (%s)') if older else _('other converted stages are in the way (%s)'))
                % ', '.join(clash[:4])))
            return
        if older:
            if not messagebox.askyesno('ACR Daily', _('Another version of this is in the game already (%s). Installing %s '
                                                      'takes it out.\n\nInstall it?') % (
                    ', '.join(clash[:4]) + (' …' if len(clash) > 4 else ''), it.get('name', it['id']))):
                return
            force = True
        elif clash:
            if not messagebox.askyesno('ACR Daily', _('Other converted stages are installed in the game (%s). Only one '
                                                      'set of converted stages works at a time, so installing %s takes them out.\n\n'
                                                      'Install it?') % (', '.join(clash[:4]) + (' …' if len(clash) > 4 else ''),
                                                                        it.get('name', it['id']))):
                return
            force = True
        ui = _c().ui
        last = [None]
        # its steps: downloading, building it on this PC (a package made from the player's own game files: manifest
        # 'assemble'), putting it into the game; each with how far it is (the words and a bar on the card)
        steps = 3 if community.builds(man) else 2
        if self._community_cancel is None:
            self._community_cancel = {}
        cancel_ev = self._community_cancel[it['id']] = _Event()

        def say(n, what, frac):
            pct = int(100 * min(1.0, max(0.0, frac)))
            if (n, pct) != last[0]:                    # (each percent: the card drawn again, not each megabyte)
                last[0] = (n, pct)
                ui(self.root, self._community_say, it['id'], _('Step %d of %d · %s') % (n, steps, what) + ' · %d%%' % pct,
                   frac)

        def progress(done, total):
            if total:
                say(1, _('downloading %s of %s') % (community.size_text(done), community.size_text(total)), done / total)
            else:
                ui(self.root, self._community_say, it['id'], _('Downloading %s…') % community.size_text(done))

        def step(which, frac):
            if which == 'build':
                say(2, _('building it on your PC'), frac)
            else:
                say(steps, _('putting it into the game'), frac)
        ids = self._ids_now()

        def go():
            try:
                path = community.download(man, progress=progress, cancel=cancel_ev.is_set)
                if community.game_running() and not quiet:
                    ui(self.root, self._community_downloaded, it, man, path, force, quiet)
                    return
                community.install(game, man, path, force=force, progress=step, cancel=cancel_ev.is_set, ids=ids)
                ui(self.root, self._community_done, it, None)
            except community.CommunityError as e:
                if e.kind == 'download' and e.detail == 'cancelled':
                    ui(self.root, self._community_cancelled, it, cancel_ev)
                else:
                    ui(self.root, self._community_done, it, e)
            except Exception as e:                     # (anything else: said, nothing half done is left as ours)
                ui(self.root, self._community_done, it, community.CommunityError('files', str(e)))
        self._community_say(it['id'], _('Starting…'))
        threading.Thread(target=go, daemon=True).start()

    def community_cancel(self, it):
        """CANCEL on a package download, page wait, or downloaded-pending install."""
        item_id = it['id']
        ev = (self._community_cancel or {}).pop(item_id, None)
        if ev is not None:
            ev.set()
        if getattr(self, '_community_pending', None) is not None:
            self._community_pending.pop(item_id, None)
        self._community_say(item_id, None)

    def _community_cancelled(self, it, ev=None):
        if ev is not None and self._community_cancelling(it['id']) not in (None, ev):
            return                                       # (begun again meanwhile: that one's words and its CANCEL stay)
        (self._community_cancel or {}).pop(it['id'], None)
        self._community_say(it['id'], None)

    def _community_downloaded(self, it, man, path, force, quiet):
        (self._community_cancel or {}).pop(it['id'], None)
        if self._community_pending is None:
            self._community_pending = {}
        pending = self._community_pending[it['id']] = {'it': it, 'man': man, 'path': path, 'force': force, 'quiet': quiet}
        self._community_say(it['id'], None)
        self._community_poll_game()
        if not quiet:
            self._community_prompt_close_install(it, pending, from_download=True)

    def _community_poll_game(self):
        """While downloaded packages wait for the game to close, check every 2 s and install them once it has."""
        if getattr(self, '_community_poll_job', None) is not None:
            return
        if not getattr(self, '_community_pending', None):
            return

        def check():
            self._community_poll_job = None
            if getattr(self, '_community_closing', False) or getattr(self, '_community_close_job', None) is not None:
                return
            pending = getattr(self, '_community_pending', None) or {}
            if not pending:
                return
            if not community.game_running() and not getattr(self, '_community_installing', False):
                self._community_finish_pending(next(iter(pending)), relaunch=False)
                if getattr(self, '_community_pending', None):
                    self._community_poll_game()
                return
            self._community_poll_job = self.root.after(2000, check)
        self._community_poll_job = self.root.after(2000, check)

    def _community_prompt_close_install(self, it, pending, from_download=False):
        msg = _('%s is downloaded and ready to install.\n\nAssetto Corsa Rally must close to put the files into the game '
                'and will restart automatically once it is ready.') % it.get('name', it['id'])
        ig = getattr(self, 'ingame_app', None)
        if ig is not None and ig.shown:
            ig.ask(it.get('name', it['id']), [msg], _('CLOSE GAME & INSTALL'),
                   lambda: self._community_close_and_run(
                       lambda relaunch=True: self._community_finish_pending(it['id'], relaunch=relaunch), relaunch=True),
                   _('WHEN I CLOSE THE GAME'), safe=True)   # (comes up by itself: never closes the game on a stray press)
        elif ig is None or not ig.game_up() or not from_download:
            if messagebox.askyesno('ACR Daily', msg):
                self._community_close_and_run(
                    lambda relaunch=True: self._community_finish_pending(it['id'], relaunch=relaunch), relaunch=True)

    def _community_finish_pending(self, item_id, relaunch=False):
        pending = (getattr(self, '_community_pending', None) or {}).pop(item_id, None)
        game = self._community_game
        if not pending or not game:
            return
        it, man, path, force = pending['it'], pending['man'], pending['path'], pending['force']
        if community.game_running():
            if self._community_pending is None:
                self._community_pending = {}
            self._community_pending[item_id] = pending
            self._community_redraw(item_id)
            return
        self._community_installing = True
        p = getattr(self, '_install_progress', None)
        if p is not None and p.shown:
            try:
                p.show(what=it.get('name', it['id']), step=_('Installing…'), frac=None)
            except tk.TclError:
                pass
        ui = _c().ui
        last = [None]
        steps = 3 if community.builds(man) else 2

        def say(n, what, frac):
            pct = int(100 * min(1.0, max(0.0, frac)))
            if (n, pct) != last[0]:
                last[0] = (n, pct)
                ui(self.root, self._community_say, it['id'], _('Step %d of %d · %s') % (n, steps, what) + ' · %d%%' % pct,
                   frac)

        def step(which, frac):
            if which == 'build':
                say(2, _('building it on your PC'), frac)
            else:
                say(steps, _('putting it into the game'), frac)

        ids = self._ids_now()

        def go():
            err = None
            try:
                community.install(game, man, path, force=force, progress=step, ids=ids)
            except community.CommunityError as e:
                err = e
            except Exception as e:
                err = community.CommunityError('files', str(e))
            ui(self.root, self._community_done, it, err, relaunch)
        self._community_say(it['id'], _('Installing…'))
        threading.Thread(target=go, daemon=True).start()

    def _community_close_and_run(self, fn, relaunch=True):
        """Close Assetto Corsa Rally cleanly, wait for exit, then run fn(relaunch=...)."""
        pjob = getattr(self, '_community_poll_job', None)
        if pjob is not None:
            try:
                self.root.after_cancel(pjob)
            except Exception:
                pass
            self._community_poll_job = None
        job = getattr(self, '_community_close_job', None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
            self._community_close_job = None
        self._community_closing = True
        try:
            self.sub_l.configure(text=_('Closing Assetto Corsa Rally…'))
        except Exception:
            pass
        try:                                        # (up until the game is back: installprogress.py)
            self._progress().show(what='', step=_('Closing Assetto Corsa Rally…'), clock='close')
        except tk.TclError:
            pass
        quit_game(self)
        t0 = time.monotonic()

        def wait():
            if 25 < time.monotonic() - t0 < 27 and community.game_running():
                quit_game(self, hard=True)               # (still up: its own "quit?" question, or the mod not there)
            if not community.game_running():
                def go():
                    self._community_close_job = None
                    self._community_closing = False
                    to_front = getattr(self, 'to_front', None)
                    if to_front is not None:
                        try:
                            to_front()
                        except Exception:
                            pass
                    fn(relaunch=relaunch)
                self._community_close_job = self.root.after(1500, go)
                return
            if time.monotonic() - t0 > 120:
                self._community_close_job = None
                self._community_closing = False
                self._progress_close()
                try:
                    self.sub_l.configure(text=_('Assetto Corsa Rally did not close in time. Close it, then try again.'))
                except Exception:
                    pass
                return
            self._community_close_job = self.root.after(1000, wait)
        self._community_close_job = self.root.after(1000, wait)

    def community_remove(self, it):
        game = self._community_game
        if not game:
            return
        if not messagebox.askyesno('ACR Daily', _('Take %s out of the game?') % it.get('name', it['id'])):
            return
        try:
            community.remove(game, it)
        except community.CommunityError as e:
            messagebox.showinfo('ACR Daily', CLOSE_GAME if e.kind == 'running' else str(e))
        self._lists_update(force=True)                   # (its rows out of the one list for all sets)
        self._render_community()

    def _community_wait_page(self, it, man, page):
        """Its zip downloads only in a browser (manifest zip 'page'): the page opened, and the install goes on by
        itself once the zip is where downloads go (community.find_page_download: its size and SHA-256), for 30 minutes. One that
        looks like it but isn't it is said (community.other_download), and after PAGE_HINT_S that a file can be dropped."""
        webbrowser.open(page)
        ig = getattr(self, 'ingame_app', None)
        if ig is not None and ig.shown:
            ig.browser()
        words = _('Download %s on its page (your browser opened it): the install goes on by itself.') % it.get('name', it['id'])
        if it.get('signup'):                             # (Balti Racing's: their Patreon's members only, a free sign-up)
            words = _('Your browser opened %s: sign up there (free) or sign in, then download %s. The install goes on by itself.') % (
                it['signup'], it.get('name', it['id']))
        self._community_paging = set(getattr(self, '_community_paging', ())) | {it['id']}     # (waiting for the player)
        if self._community_cancel is None:
            self._community_cancel = {}
        cancel_ev = self._community_cancel[it['id']] = _Event()
        self._community_say(it['id'], words)
        began = time.time()
        until = began + 30 * 60
        ui = _c().ui
        probing, saying = [False], [words]

        def found(path, other=None, changed=None):
            probing[0] = False
            if cancel_ev.is_set() or (self._community_busy or {}).get(it['id']) != saying[0]:
                return
            mine = getattr(self, '_all_queue', None) is not None and (self._all_now or {}).get('id') == it['id']
            if path:
                self._community_paging.discard(it['id'])
                (self._community_cancel or {}).pop(it['id'], None)
                self._community_say(it['id'], None)
                self.community_install(it, man, quiet=mine)
                return
            if changed:                                  # (a driver's mod: its page gave another file than the approved one)
                self._community_paging.discard(it['id'])
                (self._community_cancel or {}).pop(it['id'], None)
                self._community_done(it, community.CommunityError('changed', page))
                return
            if time.time() > until:
                (self._community_cancel or {}).pop(it['id'], None)
                self._community_say(it['id'], None)
                late = community.CommunityError('page', _('not downloaded from its page'))
                if mine:                                 # (INSTALL ALL: the next one)
                    self._all_step_done(it, late)
                else:
                    self._dl_ended('item', it['id'], late)
                return
            say = self._page_words(it, man, other, began) or words
            if say != saying[0]:
                saying[0] = say
                self._community_say(it['id'], say)
            self.root.after(3000, look)

        def probe():
            path = other = changed = None
            try:
                path = community.find_page_download(man)
                # (a driver's mod: its page may give another file than the approved one under the very same name)
                other = None if path else community.other_download(man, it.get('author') or '')
                changed = None if path else community.find_changed(man, began)
            except Exception:
                path = other = changed = None
            ui(self.root, found, path, other, changed)

        def look():
            if cancel_ev.is_set() or (self._community_busy or {}).get(it['id']) != saying[0]:
                return                                   # (something else since, or cancelled)
            if not probing[0]:
                probing[0] = True
                threading.Thread(target=probe, daemon=True).start()
        self.root.after(3000, look)

    @staticmethod
    def _page_words(it, man, other, began):
        """What the wait for a browser's download says beside its first words: the file found isn't the one (other:
        community.other_download; one from before the wait, maybe an old version, only after PAGE_HINT_S), or then how to hand it
        over. None: nothing more."""
        late = time.time() - began > PAGE_HINT_S
        if other and (late or other[2] >= began):
            name = os.path.basename(other[0])
            if other[1] == 'damaged':
                return _('%s is damaged. Download it again.') % name
            return _('Found %s, but ACR Daily needs %s. Is there a newer version on its page? Tell us: acrdaily.com/report') % (
                name, man['zip'].get('name') or it.get('name', it['id']))
        if late:
            return _('%s not found in your downloads yet. Have the file? Drop it on its box in DOWNLOADS, or click the box to pick it.') % (
                it.get('name', it['id']))
        return None

    def _community_done(self, it, e, relaunch=False):
        self._community_installing = False
        if (e is not None or not relaunch) and getattr(self, '_all_queue', None) is None:
            self._progress_close()                   # (failed, or no start to wait for: its words in the window)
        if not (e is not None and e.kind == 'page'):
            (self._community_cancel or {}).pop(it['id'], None)
        if e is not None and e.kind == 'page':
            if not self._community_cancelling(it['id']):
                self._community_say(it['id'], None)
                return
            self._community_say(it['id'], None)
            self._community_wait_page(it, (self._community_man or {}).get(it['id']), e.detail)
            return
        if e is not None and e.kind == 'changed':
            self._mod_changed(it)
        game = self._community_game
        if e is None and game:
            self._community_packs = community.stage_packs(game, self._catalogue_stage_ids())
            self._community_switch = stageswitch.state(game)
        self._community_say(it['id'], None)
        group = drivermods.group(game, it)
        if e is None and group in stageswitch.GROUPS:
            self._show_installed(group)                            # (just installed: shown, with the others or alone)
        elif e is None and it.get('kind') == 'car':
            self._lists_update(force=True)                         # (one list for all the cars in the game)
        if getattr(self, '_all_queue', None) is not None:
            self._all_step_done(it, e)                             # (INSTALL ALL: the next one, said once at the end)
            return
        if e is None and relaunch:
            try:
                self.sub_l.configure(text=_('%s is installed. Starting Assetto Corsa Rally…') % it.get('name', it['id']))
            except Exception:
                pass
            self._launch_game_after_lists()
            if getattr(self, '_community_pending', None) and not community.game_running():
                self._community_poll_game()
            return
        if not relaunch:
            try:
                if self.sub_l.cget('text') == _('Closing Assetto Corsa Rally…'):
                    self.sub_l.configure(text='')
            except Exception:
                pass
        if self._dl_ended('item', it['id'], e):
            if getattr(self, '_community_pending', None) and not community.game_running():
                self._community_poll_game()
            return
        if e is None:
            messagebox.showinfo('ACR Daily', _('%s is installed. Start the game: it is in the rally selection.')
                                % it.get('name', it['id']))
        else:
            (messagebox.showinfo if e.kind in ('running', 'build', 'gamefiles') else messagebox.showwarning)(
                'ACR Daily', self._community_why(it, e))
        if getattr(self, '_community_pending', None) and not community.game_running():
            self._community_poll_game()

    @staticmethod
    def _community_why(it, e):
        """Why an item couldn't go in, in words."""
        kind = getattr(e, 'kind', '')
        if kind == 'running':
            return CLOSE_GAME
        if kind == 'build':
            return _('This package was made for another version of the game (%s). A package for yours is on its way.') % e.detail
        if kind == 'changed' and (it.get('mod') or {}).get('test'):         # (my own, before it is up)
            return _("The file at your link isn't the one you picked in the form for %s. Put that file at the link, or pick the new one "
                     'with "change" on the MODS page.') % it.get('name', it['id'])
        if kind == 'changed':
            return _("The file at %s's link isn't the one that was checked any more: its author has put another there, and it hasn't "
                     'been checked yet. Nothing was installed. Try again in a day or two.') % it.get('name', it['id'])
        if kind == 'gamefiles':
            return _("%s is built from your game's own files, and yours are not the ones it was made from. Check the game's "
                     'files in Steam (Properties › Installed Files › Verify), then install it again.') % it.get('name', it['id'])
        return _("Couldn't install %s: %s") % (it.get('name', it['id']), e)

    # -------------------------------------------------------------- other tools' stages (community.py)
    def _catalogue_stage_ids(self, data=None):
        """Every stage id of the catalogue's items (looked for in the game's packages)."""
        return [s.get('stageId') for cat in (data or self.community_data or {}).get('categories', [])
                for it in cat.get('items', []) for s in it.get('stages') or []]

    @staticmethod
    def _and(names):
        return names[0] if len(names) == 1 else _('%s and %s') % (', '.join(names[:-1]), names[-1])

    def _community_clash(self):
        """The tools whose stages are in the game, when there are more than one (only one tool's show), else []. With
        one list for all of them in the game (stagelist.py), none: they all show."""
        if getattr(self, '_community_list', False):
            return []
        groups = community.pack_groups(self._items('tracks'), self._community_packs, self._community_game,
                                       getattr(self, '_community_switch', None))
        if len(groups) < 2:
            return []
        return [' / '.join(names) for names in groups.values()]

    def _other_tool_words(self, it, man, st):
        """Another tool's item: its last line, as it stands in this game (None: STATUS's)."""
        if it.get('install') == 'export':
            return self._export_words(it, st)
        if it.get('install') == 'launcher':
            return self._launcher_words(it, st)
        if it.get('install') not in ('manager', 'link'):
            return None
        if st == 'stale':
            return STATUS['stale']
        tool = it.get('managerName') or _('its Stage Manager')
        words, kind = None, None
        if st == 'installed' and it['install'] == 'link':
            n, of = len(community.stages_in_game(it, self._community_packs)), len(it.get('stages') or [])
            words, kind = n_('%d of its %d stages is in your game.', '%d of its %d stages are in your game.', n) % (n, of), 'good'
        elif st == 'link' and len([t for t in it.get('tools') or [] if t.get('page')]) > 1:
            words, kind = LINK_TOOLS, 'info'
        elif st == 'installed':
            words, kind = _('Installed. %s updates or removes it: MANAGE opens it.') % tool, 'good'
        elif st == 'update' and man:
            words, kind = _('Version %s is out (yours: %s). UPDATE downloads it (%s), and %s installs it.') % (
                man['version'], self._version_in(it, man), community.size_text(man['zip']['size']), tool), 'good'
        elif st == 'install' and man:
            words, kind = _('Not installed. INSTALL downloads it from %s (%s), and %s installs it.') % (
                urllib.parse.urlsplit(man['zipUrl']).hostname or '', community.size_text(man['zip']['size']), tool), 'info'
        elif st == 'ready':
            words, kind = _('Downloaded. INSTALL has %s install it.') % tool, 'info'
        if words is None:
            return None
        build = self._community_build
        if man and man.get('acrBuild') and build and str(man['acrBuild']) != str(build):
            words += ' ' + _('Made for game build %s, yours is %s: %s says whether it works.') % (man['acrBuild'], build, tool)
        if st == 'installed' and it.get('kind') != 'car' and self._community_clash():
            words += ' ' + _("Another tool's stages are in the game too: only one tool's show at a time.")
            kind = 'muted'
        return words, kind

    def _launcher_words(self, it, st):
        """The last line of one this app doesn't install (None: STATUS's)."""
        if st == 'installed':
            miss = self._list_missing(it)
            if miss is not None:
                return _('In your game, but not in its rallies yet.') + ' ' + (
                    miss or _('Close Assetto Corsa Rally: ACR Daily then adds it to the game.')), 'info'
            return (_('In your game. ACR Launcher updates it or takes it out.') if it.get('library') else
                    _("In your game. ACR Daily didn't put it there, and doesn't take it out.")), 'good'
        if st == 'launcher' and acrlauncher.path() is None and not proton.is_wine():     # (Linux: it can be there, unseen)
            return _("Not in your game. ACR Launcher installs it, and that isn't on this PC yet: the button gets it."), 'info'
        if st == 'maker' and it.get('members'):
            return _("Not in your game. Its maker gives it only to their supporters: get it from them, and once it is in your game it shows "
                     'here.'), 'info'
        return None

    def _version_in(self, it, man):
        """The version in the game of an item its own manager puts in (a car: its files', community.car_version)."""
        car = it.get('kind') == 'car'
        return (community.car_version(it, self._community_game) if car else community.manager_version(man)) or '?'

    def _community_page_open(self, it, anchor=None):
        """GET IT / OPEN PAGE: the tool's page in the browser. A card more than one tool makes (its `tools`: WRC
        Generations' stages, by Stage Studio or Stage-Exporter) asks which first: a menu of them under anchor (its
        button), else at the mouse (a double click on its row), each with who made it, its stages and its site.
        -> the menu, or None."""
        tools = [t for t in it.get('tools') or [] if t.get('page')]
        if len(tools) < 2:
            page = tools[0]['page'] if tools else it.get('page')
            if page:
                webbrowser.open(page)
            return None
        c = _c()
        m = tk.Menu(self.root, tearoff=0, bg=c.PANEL, fg=c.SOFT, activebackground=c.ACC, activeforeground=c.WHITE,
                    font=(c.FONT, 10))
        for t in tools:
            host = (urllib.parse.urlsplit(t['page']).hostname or '').removeprefix('www.')
            words = [t.get('name') or host, _('by %s') % t['author'] if t.get('author') else '',
                     n_('%d stage', '%d stages', t['stages']) % t['stages'] if t.get('stages') else '', host]
            m.add_command(label='  ·  '.join(w for w in words if w), command=lambda u=t['page']: webbrowser.open(u))
        if anchor is not None and anchor.winfo_exists():
            x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height()
        else:
            x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()
        return m

    def community_manager(self, it, man, auto=False):
        """An item installed by its own manager: INSTALL (download it, unpack it, and its manager installs it, run for
        the player: community.manager_install), OPEN MANAGER, or MANAGE (the manager again, for the player: to update,
        change pace notes, remove; its download again first if it went). auto: INSTALL ALL's (asks nothing)."""
        game = self._community_game
        if not game or not man:
            return
        car = it.get('kind') == 'car'                     # (a car: its maker's installer, opened for the player)
        installing = not (community.car_in_game(it, game) if car else community.stages_in_game(it, self._community_packs))
        updating = not installing and self._community_status(it) == 'update'   # (UPDATE: as INSTALL, the new version)
        if community.manager_exe(man):
            self._manager_open(it, man, auto=not car and (
                auto or updating or (installing and self._community_status(it) == 'ready')))
            return
        tool = it.get('managerName') or _('its Stage Manager')
        size = community.size_text(man['zip']['size'])
        host = urllib.parse.urlsplit(man['zipUrl']).hostname or ''
        if updating:
            ask = _('%s %s is out (yours: %s). ACR Daily downloads it from %s (%s), checks it, and %s installs it.'
                    '\n\nIts terms: %s\n\nDownload and install the update?') % (
                it.get('name', it['id']), man['version'], self._version_in(it, man), host, size, tool,
                it.get('terms') or '')
        elif not installing and car:
            ask = _("%s comes with the car's download, which isn't on this PC any more. Download it again (%s)?") % (tool, size)
        elif not installing:
            ask = _("%s comes with the stage's download, which isn't on this PC any more. Download it again (%s)?") % (tool, size)
        else:
            ask = _('%s comes from %s (%s to download, and about twice that in free space while it unpacks).\n\n'
                    'ACR Daily downloads it, checks it, and %s installs it.\n\nIts terms: %s\n\n'
                    'Download and install it?') % (it.get('name', it['id']), host, size, tool, it.get('terms') or '')
        if not auto and not messagebox.askyesno('ACR Daily', ask):
            return
        short = community.space_needed(man, game)
        if short:
            words = '\n'.join(_('Not enough free space: %s more is needed in %s.') % (
                community.size_text(n), folder) for folder, n in short)
            if auto:
                self._manager_failed(it, community.CommunityError('files', words))
            else:
                messagebox.showinfo('ACR Daily', words)
            return
        auto = not car and (auto or installing or updating)
        if self._community_cancel is None:
            self._community_cancel = {}
        cancel_ev = self._community_cancel[it['id']] = _Event()
        ui = _c().ui
        last = [-1]

        def progress(done, total):
            pct = 100 * done // total if total else done >> 24
            if pct != last[0]:
                last[0] = pct
                ui(self.root, self._community_say, it['id'], _('Downloading %s of %s…') % (
                    community.size_text(done), community.size_text(total)) if total else _('Downloading %s…')
                    % community.size_text(done), done / total if total else None)

        def unpacking(done, total):
            pct = 100 * done // total if total else 0
            if pct != last[0]:
                last[0] = pct
                ui(self.root, self._community_say, it['id'], _('Unpacking %d%%…') % pct, pct / 100)

        def go():
            try:
                path = community.download(man, progress=progress, cancel=cancel_ev.is_set)
                last[0] = -1
                ui(self.root, lambda: (self._community_cancel or {}).pop(it['id'], None))     # (no CANCEL as it unpacks)
                community.unpack(man, path, progress=unpacking)
                ui(self.root, self._manager_open, it, man, auto)
            except community.CommunityError as e:
                if e.kind == 'download' and e.detail == 'cancelled':
                    ui(self.root, self._community_cancelled, it)
                else:
                    ui(self.root, self._manager_failed, it, e)
            except Exception as e:                     # (anything else: said)
                ui(self.root, self._manager_failed, it, community.CommunityError('files', str(e)))
        self._community_say(it['id'], _('Starting…'))
        threading.Thread(target=go, daemon=True).start()

    def _manager_failed(self, it, e):
        (self._community_cancel or {}).pop(it['id'], None)
        self._community_say(it['id'], None)
        if getattr(self, '_all_queue', None) is not None:
            self._all_step_done(it, e)                   # (INSTALL ALL: said once at the end)
            return
        if self._dl_ended('item', it['id'], e):
            return
        messagebox.showwarning('ACR Daily', _("Couldn't get %s: %s") % (it.get('name', it['id']), e))

    def _manager_run_and_relaunch(self, it, man, auto=False, relaunch=True):
        self._manager_relaunch = relaunch
        self._manager_open(it, man, auto=auto)

    def _manager_open(self, it, man, auto=False):
        """Its manager started; as it closes, the game's packages are looked at again. auto: the stage installed by
        the manager, run for the player (community.manager_install: its window shows it working, then it closes)."""
        tool = it.get('managerName') or _('its Stage Manager')
        self._community_say(it['id'], None)
        if community.game_running():
            if auto and getattr(self, '_all_queue', None) is not None:
                self._all_step_done(it, community.CommunityError('running'))
                return
            ig = getattr(self, 'ingame_app', None)
            if ig is not None and (ig.shown or ig.game_up()):
                msg = _('%s must close Assetto Corsa Rally before it can change the game.\n\n'
                        'Close the game now, run it, and restart the game when done?') % it.get('name', it['id'])
                ig.ask(it.get('name', it['id']), [msg], _('CLOSE GAME & CONTINUE'),
                       lambda: self._community_close_and_run(
                           lambda relaunch=True: self._manager_run_and_relaunch(it, man, auto, relaunch), relaunch=True),
                       _('CANCEL'))
                return
            messagebox.showinfo('ACR Daily', _('Close Assetto Corsa Rally first: %s changes nothing while the game runs.') % tool)
            return
        if (getattr(self, '_community_switch', None) or {}).get(it.get('group')) == 'off':
            try:                                          # (his files as he put them, before his manager looks)
                stageswitch.unpark(self._community_game, it['group'])
            except stageswitch.SwitchError as e:
                messagebox.showwarning('ACR Daily', _("Couldn't switch: %s") % e)
                return
        ui = _c().ui
        game, ids = self._community_game, self._catalogue_stage_ids()
        if auto:
            stagelist.remove(game)                        # (his manager sees the game as it is: no list of ours)
            self._community_say(it['id'], _('%s is installing it…') % tool)

            def run():
                err = None
                try:
                    with stagelist.launcher_aside(game):
                        community.manager_install(man, game, it)
                except community.CommunityError as e:
                    err = e
                except Exception as e:                   # (anything else: said)
                    err = community.CommunityError('files', str(e))
                ui(self.root, self._manager_closed, it, man, community.stage_packs(game, ids), err)
            threading.Thread(target=run, daemon=True).start()
            return
        if it.get('kind') == 'car':
            carlist.remove(game)                          # (its installer sees the game as it is: no list of ours)
        try:
            proc = community.open_manager(man)
        except community.CommunityError as e:
            messagebox.showwarning('ACR Daily', _("Couldn't open %s: %s") % (tool, e))
            return
        self._community_say(it['id'], _('%s is open: install, remove or restore the car there, then close it.') % tool
                            if it.get('kind') == 'car' else
                            _('%s is open: update or remove the stage there, then close it.') % tool)

        def wait():
            try:
                proc.wait()
            except Exception:
                pass
            ui(self.root, self._manager_closed, it, man, community.stage_packs(game, ids))
        threading.Thread(target=wait, daemon=True).start()

    def _manager_closed(self, it, man, packs, err=None):
        """Its manager closed: the game looked at again. Its download stays, asked nothing: the manager needs it to
        update or remove the stage, or change its pace notes. err: why the install run for the player didn't go."""
        relaunch = getattr(self, '_manager_relaunch', False)
        self._manager_relaunch = False
        self._community_packs = packs
        self._community_say(it['id'], None)
        if it.get('kind') == 'car':                       # (a car: no stage list to make, the card says where it stands)
            if not relaunch:
                self._progress_close()
            self._lists_update(force=True)                # (put in or taken out: the one list for all cars)
            if relaunch:
                self._launch_game_after_lists()
            self._render_community()
            return
        ok = it.get('group') in stageswitch.GROUPS and community.stages_in_game(it, packs)
        if ok:
            self._set_built(it['group'])                            # (his manager made its list for this version)
            self._show_installed(it['group'])                       # (just installed or managed: shown)
        if getattr(self, '_all_queue', None) is not None:
            self._all_step_done(it, err if err is not None or ok else community.CommunityError(
                'files', _('its manager put no stage in the game')))
            return
        if err is not None or not relaunch:
            self._progress_close()
        told = self._dl_ended('item', it['id'], err)
        if err is not None and not told:
            messagebox.showwarning('ACR Daily', _("Couldn't install %s: %s") % (it.get('name', it['id']), err))
        if relaunch and err is None:
            self._launch_game_after_lists()
        if ok:
            return
        self._community_switch = stageswitch.state(self._community_game)
        self._lists_update(force=True)                  # (taken out by its manager: the one list made again)
        self._render_community()
        if getattr(self, 'home_view', False):
            self._render_home()

    # -------------------------------------------------------------- one set of stages shown (stageswitch.py)
    def _switchable(self):
        """The sets of stages in the game together (London's, WRC Generations', Sando Rally's): the ones a click can
        show alone."""
        sw = getattr(self, '_community_switch', None) or {}
        on = [g for g in SWITCH_NAMES if sw.get(g) == 'on']
        return on if len(on) > 1 else []

    def _stale_sets(self):
        """The sets hidden since a game update (their stage list made for the version before): kept in the settings."""
        if getattr(self, '_stage_stale', None) is None:
            self._stage_stale = set(settings.load().get(STALE_SETS) or [])
        return self._stage_stale

    def _set_built(self, group):
        """A set's stage list made for this game version (Stage Exporter's run, Sando's manager): no longer stale."""
        build = getattr(self, '_community_build', None)
        s = settings.load()
        builds = dict(s.get(STALE_BUILDS) or {})
        if build:
            builds[group] = str(build)
        stale = self._stale_sets()
        stale.discard(group)
        s[STALE_BUILDS], s[STALE_SETS] = builds, sorted(stale)
        settings.save(s)

    def _check_stale(self, game, build):
        """After a game update, the sets whose stage list was made for the version before (WRC Generations', Sando
        Rally's) are hidden: each list carries its own copy of the game's stage tables, and an old copy can hide or
        break the game's own stages, and the dailies on them. London's is taken out by community.guard. Their builds
        are kept (the first look: as they are); with the game open, looked at again next time."""
        if not game or not build:
            return
        s = settings.load()
        builds, stale = dict(s.get(STALE_BUILDS) or {}), self._stale_sets()
        sw, hid = getattr(self, '_community_switch', None) or {}, []
        for g in ('wrcg', 'sando'):
            if sw.get(g) != 'on' or g in stale:
                continue
            if not builds.get(g):
                builds[g] = str(build)
            elif builds[g] != str(build):
                try:
                    stageswitch.park(game, g)
                except stageswitch.SwitchError:
                    continue
                stale.add(g)
                hid.append(g)
        if builds != (s.get(STALE_BUILDS) or {}) or hid:
            s[STALE_BUILDS], s[STALE_SETS] = builds, sorted(stale)
            settings.save(s)
        if hid:
            ids = self._catalogue_stage_ids()
            self._community_packs = community.stage_packs(game, ids)
            self._community_switch = stageswitch.state(game)
            self._community_parked = stageswitch.parked_packs(game, ids)
            messagebox.showinfo('ACR Daily', _(
                "Assetto Corsa Rally was updated, so %s are hidden for now: their stage list was made for the version "
                "before and could hide the game's own stages. Rebuild them in DOWNLOADS › TRACKS.") % self._and(
                [SWITCH_NAMES[g] for g in hid]))

    def community_export_rebuild(self, it):
        """REBUILD (WRC Generations' set, hidden since a game update): Stage Exporter makes its stage list again for this
        version from the stages it made (wr repack: a couple of minutes, no stage made again), and it is shown."""
        game, env = self._community_game, getattr(self, '_export_env', None) or {}
        if not game or not env.get('tool'):
            return
        if getattr(self, '_export_now', None) is not None:
            messagebox.showinfo('ACR Daily', _('Wait until %s is done, then switch.') % self._export_now['it'].get('name', ''))
            return
        if community.game_running():
            messagebox.showinfo('ACR Daily', CLOSE_GAME)
            return
        self._export_go(it, ['repack'], env, None, game)

    def community_show(self, it):
        """SHOW on a hidden one: its set in the game, the other parked (a second; nothing made again)."""
        group = drivermods.group(self._community_game, it)
        if group in stageswitch.GROUPS:
            self._community_show_group(group)

    def _community_show_group(self, group, quiet=False):
        """Only this set of ours in the game. quiet: after an install (nothing said unless it can't)."""
        game = self._community_game
        if not game:
            return
        if not quiet and getattr(self, '_export_now', None) is not None:
            messagebox.showinfo('ACR Daily', _('Wait until %s is done, then switch.') % self._export_now['it'].get('name', ''))
            return
        try:
            stageswitch.show(game, group)
        except stageswitch.SwitchError as e:
            if not quiet:
                messagebox.showinfo('ACR Daily', CLOSE_GAME if e.kind == 'running' else _("Couldn't switch: %s") % e)
            return
        self._rally_weekend_guard()                     # (a calendar of the set just hidden: not left in the save)
        self._community_rescan()

    def _rally_weekend_guard(self):
        """The save's Rally Weekend (one not in progress) on a calendar or stage of a set not in the game now (hidden by
        the stage switch, or WRC Generations' calendars out): set back to one of the game's own, since the game's
        calendar editor crashes on it (rallyweekend.calendar_gone). Only with the game closed; nothing said."""
        game = self._community_game
        if not game or community.game_running():
            return
        shown = [g for g, s in stageswitch.state(game).items() if s == 'on']
        stages = tuple(p for g in shown for p in SET_NAMES.get(g, ()))
        presets = tuple(p for g in shown if g != 'sando' and (g not in stagecalendars.PACKS or stagecalendars.present(game, g))
                        for p in SET_NAMES.get(g, ()))
        if 'tcacr' in shown:                            # (the stages made here from .tcacr files, tcstage.py, and their calendars)
            made = tuple(tcstage.installed(game))
            stages += made
            presets += tuple(p[:-len('Short')] for p in map(rallyweekend.location_preset, made) if p)
        mods = tuple(drivermods.shown_stages(game))     # (the drivers' mods' stages, and the calendars their own lists bring)
        stages += mods
        presets += tuple(p[:-len('Short')] for p in map(rallyweekend.location_preset, mods) if p)
        if self._list_current(game):                    # (the calendars our one list adds: stagelist.OPEN, 14 Dec 2026)
            presets += tuple(set((settings.load().get(stagelist.LOCATIONS) or {}).values()))
        try:
            b = saveslot.read_save()
            if rallyweekend.calendar_gone(b, presets, stages):
                saveslot.replace(rallyweekend.reset_to_game(b))
        except (saveslot.SaveError, OSError, ValueError):
            pass

    def _community_rescan(self):
        """The game's packages looked at again (after a switch: renames only, so at once) and the page drawn."""
        game, ids = self._community_game, self._catalogue_stage_ids()
        self._community_packs = community.stage_packs(game, ids)
        self._community_switch = stageswitch.state(game)
        self._community_parked = stageswitch.parked_packs(game, ids)
        self._community_list = self._list_current(game)
        self._render_community()
        if getattr(self, 'home_view', False):
            self._render_home()

    # -------------------------------------------------------------- stages made on this PC (stageexport.py)
    def _exporter(self, it):
        """The tool an item's INSTALL runs (the catalogue's `tools`), or None."""
        return ((self.community_data or {}).get('tools') or {}).get(it.get('exporter'))

    def _export_mine(self, it):
        """'now' (being made or taken out), 'wait' (to start once the game is closed), 'next' (waiting its turn),
        or None."""
        now, wait = getattr(self, '_export_now', None), getattr(self, '_export_waiting', None)
        if now is not None and now['it']['id'] == it['id']:
            return 'now'
        if wait is not None and wait['id'] == it['id']:
            return 'wait'
        if now is None and wait is None:
            return None
        return 'next' if any(x['id'] == it['id'] for x in getattr(self, '_export_queue', None) or []) else None

    def _export_ahead(self):
        """The stage being made, or waiting for the game to close, or None."""
        return (getattr(self, '_export_now', None) or {}).get('it') or getattr(self, '_export_waiting', None)

    def _export_set_env(self, env, attach=True):
        """What the two games and the tool are now (found tool kept in the settings); attach: a stage this app was making
        before it was closed, still being made, followed again. Its 'toolUrl': the catalogue's copy of Sando's tool
        (an exporter's base.download), downloaded by INSTALL when neither the tool nor its zip is on this PC."""
        tools = ((getattr(self, 'community_data', None) or {}).get('tools') or {}).values()
        env = dict(env, toolUrl=next((t['base']['download'] for t in tools if (t.get('base') or {}).get('download')), None),
                   # (the Stage Exporter the catalogue has now: a stage made by another shows UPDATE, community.status)
                   payload=next((t['payloadSha256'] for t in tools if t.get('payloadSha256')), None))
        self._export_env = env
        tool = env.get('tool')
        s = settings.load()
        if tool and s.get(stageexport.SETTING) != tool:
            s[stageexport.SETTING] = tool               # (found once: the next look starts there)
            settings.save(s)
        run = stageexport.current_run() if attach else None
        if run and getattr(self, '_export_now', None) is None:
            self._export_attach(run)

    def _export_words(self, it, st):
        """A stage made on this PC: its last line."""
        ex = self._exporter(it) or {}
        env = getattr(self, '_export_env', None) or {}
        mine = self._export_mine(it)
        if mine == 'next':
            return _('Next in line: it starts when %s is done.') % self._export_ahead().get('name', ''), 'info'
        if mine == 'wait':
            return _('Waiting for Assetto Corsa Rally to close: it starts by itself then.'), 'info'
        if st == 'stale':
            return STALE_WRCG, 'info'
        if st == 'cantmake':
            return CANT_MAKE, 'muted'
        if st == 'installed':
            if env.get('tool') and it.get('slug') not in (env.get('pack') or []):
                words = _('In your game, from another copy of the export tool: take it out with that one.')
            else:
                words = _('Installed. REMOVE takes it out; the other stages stay.')
            if self._community_clash():
                words += ' ' + _("Another tool's stages are in the game too: only one tool's show at a time.")
                return words, 'muted'
            return words, 'good'
        if st == 'install':
            return _('Not installed. INSTALL makes it on your PC from your WRC Generations: about %d minutes, with the '
                     'game closed. You can keep using ACR Daily meanwhile.') % int(ex.get('minutes') or 40), 'info'
        if st == 'update':
            return _('Made with an older %s. UPDATE makes it again with %s %s: about %d minutes, with the game '
                     'closed.') % (ex.get('name') or 'Stage Exporter', ex.get('name') or 'Stage Exporter',
                                   ex.get('version') or '', int(ex.get('minutes') or 40)), 'good'
        return None

    def _export_busy_text(self, prog):
        words = '%s…  %d%%' % (EXPORT_PHASE.get(prog.phase, ''), int(100 * prog.fraction()))
        eta = prog.eta()
        if eta:
            words += '  ·  ' + _('about %s left') % _span(eta)
        return words

    # ---------------------------------------------- INSTALL ALL, and how far the stages being made are (a bar)
    def _export_strip(self, page, items):
        """Over the list: how many of the tracks are in the game, INSTALL ALL (every one that isn't, one after
        another: community_install_all) or STOP ALL, and while they go in, which one and how far; while WRC
        Generations' stages are being made a bar: how far all of them are, the one being made (its step, how far), and
        the time left."""
        c = _c()
        k = page.winfo_fpixels('1i') / 96
        f = tk.Frame(page, bg=c.PANEL, highlightthickness=1, highlightbackground=c.LINE2)
        f.pack(fill='x', padx=20, pady=(0, 12))
        top = tk.Frame(f, bg=c.PANEL)
        top.pack(fill='x', padx=14, pady=(10, 4))
        title = tk.Label(top, bg=c.PANEL, fg=c.WHITE, font=(c.FONT_C, 14), anchor='w')
        title.pack(side='left')
        count = tk.Label(top, bg=c.PANEL, fg=c.MUTED, font=(c.FONT, 10), anchor='w')
        count.pack(side='left', padx=(12, 0))
        bar = tk.Canvas(f, bg=c.PANEL, height=round(10 * k), highlightthickness=0, bd=0)
        words = tk.Label(f, bg=c.PANEL, fg=c.SOFT, font=(c.FONT, 10), anchor='w', justify='left')
        self._export_ui = {'frame': f, 'top': top, 'title': title, 'count': count, 'bar': bar, 'words': words,
                           'button': None, 'items': list(items), 'k': k}
        bar.bind('<Configure>', lambda _e: self._export_bar_draw())
        self._export_strip_show()

    def _export_overall(self):
        """How far the stages being made are, all of them: {done, total, fraction, name, phase, cur, eta} or None."""
        now, wait = getattr(self, '_export_now', None), getattr(self, '_export_waiting', None)
        queue = getattr(self, '_export_queue', None) or []
        prog = (now or {}).get('progress')
        if now is not None and (prog is None or prog.phase == 'remove'):
            return None                                   # (one taken out: quick, said on its card)
        pending = (1 if now is not None or wait is not None else 0) + len(queue)
        if not pending:
            return None
        batch = getattr(self, '_export_batch', None) or {'done': 0, 'took': []}
        ex = next((self._exporter(x) for x in self._items('tracks') if x.get('install') == 'export'), None) or {}
        each = sum(batch['took']) / len(batch['took']) if batch['took'] else 60 * int(ex.get('minutes') or 40)
        cur = prog.fraction() if prog is not None else 0.0
        eta_now = prog.eta() if prog is not None else None
        eta = (eta_now if eta_now is not None else each * (1 - cur)) + each * (pending - 1)
        total = batch['done'] + pending
        ahead = self._export_ahead() or {}
        return {'done': batch['done'], 'total': total, 'fraction': (batch['done'] + cur) / total, 'cur': cur,
                'name': ahead.get('name', ''), 'phase': prog.phase if prog is not None else 'wait', 'eta': eta}

    def _export_strip_show(self):
        u = getattr(self, '_export_ui', None)
        if not u or not u['frame'].winfo_exists():
            return
        items = u['items']
        sts = {x['id']: self._community_status(x) for x in items}
        have = [x for x in items if sts[x['id']] in ('installed', 'off', 'stale', 'update')]
        hidden = [x for x in items if sts[x['id']] == 'off']
        stale = [x for x in items if sts[x['id']] == 'stale' and x.get('install') == 'export']
        todo = self._all_todo(items, sts)
        ups = [x for x in todo if sts[x['id']] == 'update']
        u['title'].configure(text=_('ALL TRACKS'))
        u['count'].configure(text=_('%d of %d installed') % (len(have), len(items))
                             + ('   ·   ' + n_('%d update', '%d updates', len(ups)) % len(ups) if ups else '')
                             + ('   ·   ' + _('Hidden') if hidden or stale else ''))
        o = self._export_overall()
        going = getattr(self, '_all_queue', None) is not None
        if u['button'] is not None:
            u['button'].destroy()
            u['button'] = None
        if o is not None or going:
            u['button'] = self._btn(u['top'], _('STOP ALL'), self.community_export_stop_all, surface=_c().PANEL)
        elif stale:
            u['button'] = self._btn(u['top'], _('REBUILD') + '  ›', lambda: self.community_export_rebuild(stale[0]),
                                    primary=True, surface=_c().PANEL)
        elif hidden and not self._lists_possible():
            u['button'] = self._btn(u['top'], _('SHOW') + '  ›', lambda: self.community_show(hidden[0]),
                                    primary=True, surface=_c().PANEL)
        elif todo:
            label = _('UPDATE ALL') if len(ups) == len(todo) else _('INSTALL / UPDATE ALL') if ups else _('INSTALL ALL')
            u['button'] = self._btn(u['top'], label + '  (%d)  ›' % len(todo), self.community_install_all,
                                    primary=True, surface=_c().PANEL)
        if u['button'] is not None:
            u['button'].pack(side='right')
        if going and o is None:                          # (a track going in: which, of how many; its card says how far)
            a = self._all_now or {}
            u['top'].pack_configure(pady=(10, 4))
            u['bar'].pack_forget()
            u['words'].pack(fill='x', padx=14, pady=(0, 10))
            u['words'].configure(text=_('Installing %s   ·   track %d of %d') % (
                a.get('name', ''), a.get('n', 1), a.get('of', 1)))
            return
        if o is None:
            u['bar'].pack_forget()
            u['words'].pack_forget()
            u['top'].pack_configure(pady=(10, 10))
            return
        u['top'].pack_configure(pady=(10, 4))
        u['bar'].pack(fill='x', padx=14, pady=(2, 4))
        u['words'].pack(fill='x', padx=14, pady=(0, 10))
        # (the step it is on is said on its card and its row: here only how far)
        parts = ['%s  %d%%' % (o['name'], int(100 * o['cur'])) if o['phase'] != 'wait' else
                 '%s: %s' % (o['name'], _('Waiting for the game to close'))]
        if o['total'] > 1:
            parts.append(_('stage %d of %d') % (o['done'] + 1, o['total']))
            parts.append(_('%d%% in all') % int(100 * o['fraction']))
        if o['eta']:
            parts.append(_('about %s left') % _span(o['eta']))
        u['words'].configure(text='   ·   '.join(parts))
        u['overall'] = o
        self._export_bar_draw()

    def _export_bar_draw(self):
        """The bar: all of them (green), the one being made over it (white, thin)."""
        u = getattr(self, '_export_ui', None)
        if not u or not u['bar'].winfo_exists() or not u.get('overall'):
            return
        cv, o, c = u['bar'], u['overall'], _c()
        w, h = max(cv.winfo_width(), 1), max(cv.winfo_height(), 1)
        cv.delete('all')
        cv.create_rectangle(0, 0, w, h, fill=c.LINE2, width=0)
        cv.create_rectangle(0, 0, round(w * o['fraction']), h, fill=COMMUNITY_COLOUR, width=0)
        if o['total'] > 1:                                 # (the stage being made: its share, how far)
            x0 = w * o['done'] / o['total']
            cv.create_rectangle(round(x0), h - max(2, h // 3), round(x0 + w * o['cur'] / o['total']), h,
                                fill=c.WHITE, width=0)

    def community_export_all(self):
        """INSTALL ALL: every WRC Generations stage not in the game, made one after another."""
        items = [x for x in self._items('tracks') if x.get('install') == 'export'
                 and self._community_status(x) == 'install' and not self._export_mine(x)]
        if not items:
            return
        ex = self._exporter(items[0]) or {}
        minutes = int(ex.get('minutes') or 40)
        if not messagebox.askyesno('ACR Daily', _(
                "Install the %d WRC Generations stages that aren't in your game yet? Each takes about %d minutes, so all "
                'of them take about %s, one after another, with the game closed. You can stop them at any time.') % (
                len(items), minutes, _span(60 * minutes * len(items)))):
            return
        if self._export_ahead() is None:
            self._export_batch = {'done': 0, 'took': []}
        for it in items:
            self.community_export(it)
            if self._export_ahead() is None:                # (it couldn't start: its terms said no, no room...)
                return
        self._export_strip_show()

    # -------------------------------------------------------------- INSTALL ALL: every track not in the game
    _all_queue = None              # the tracks still to go in (INSTALL ALL), or None
    _all_now = None                # the one going in: {id, name, n, of}

    def _all_todo(self, items=None, sts=None):
        """The tracks INSTALL ALL puts in or updates: every one not in the game, or in it with an update out, that this
        PC can put in by itself (a package, Sando Rally's stages through his manager, WRC Generations' with the game
        found), in the list's order."""
        from . import trackfilter
        off = trackfilter.hidden(self.s)
        items = [x for x in (self._items('tracks') if items is None else items) if str(x['id']) not in off]
        out = []
        for x in items:
            st = (sts or {}).get(x['id']) or self._community_status(x)
            how = x.get('install')
            if x.get('mod') and st == 'install':        # (a driver's mod: picked one by one, never all of them at once)
                continue
            if (not how and st in ('install', 'update')) or (how == 'manager' and st in ('install', 'ready', 'update')) or \
                    (how == 'export' and st in ('install', 'update') and not self._export_mine(x)):
                out.append(x)
        return out

    def community_install_all(self, confirmed=False, relaunch=False):
        """INSTALL ALL: every track not in the game, one after another, with one question first: the packages
        (downloaded, built here), Sando Rally's (his Stage Manager run for the player), then WRC Generations' (made
        here, the longest). The game must stay closed; STOP ALL stops after the one going in."""
        items = self._all_todo()
        game = self._community_game
        if not items or not game:
            return
        if community.game_running():
            messagebox.showinfo('ACR Daily', CLOSE_GAME)
            return
        exports = [x for x in items if x.get('install') == 'export']
        rest = [x for x in items if x.get('install') != 'export']
        size = sum(((self._community_man or {}).get(x['id']) or {}).get('zip', {}).get('size') or 0 for x in rest)
        ex = self._exporter(exports[0]) if exports else {}
        minutes = int((ex or {}).get('minutes') or 40) * len(exports)
        ups = {x['id'] for x in items if self._community_status(x) == 'update'}
        what = '\n'.join('·  %s%s' % (x.get('name', x['id']), '  (%s)' % _('update') if x['id'] in ups else '')
                         for x in items[:12]) + ('\n·  …' if len(items) > 12 else '')
        if len(ups) == len(items):
            ask = _('Update this track?') if len(items) == 1 else _('Update these %d tracks?') % len(items)
        elif ups:
            ask = _('Install or update these %d tracks?') % len(items)
        else:
            ask = _('Install this track?') if len(items) == 1 else _('Install these %d tracks?') % len(items)
        words = ask + '\n\n' + what + '\n\n'
        if size:
            words += _('%s to download.') % community.size_text(size) + ' '
        if exports:
            words += _("The WRC Generations stages are made on your PC from your own copy: about %s for them.") % \
                _span(60 * minutes) + ' '
        words += _('One after another, with the game closed. STOP ALL stops them.') + '\n\n' + _(
            'Their terms are on their cards: by installing them you agree to them.')
        if not confirmed and not messagebox.askyesno('ACR Daily', words):
            return
        if exports:
            s = settings.load()
            s[stageexport.OK_SETTING] = True               # (the one question asked: none per stage)
            settings.save(s)
        self._all_queue = list(rest)
        self._all_exports = exports
        self._all_total = len(items)
        self._all_result = {'done': [], 'failed': []}
        self._all_relaunch = relaunch
        self._all_next()

    def _all_next(self):
        """The next track of INSTALL ALL in (its own INSTALL, asking nothing), or, the packages done, WRC Generations'
        stages put in line (made one after another as their own INSTALL ALL does), and what happened said."""
        q = self._all_queue
        if q is None:
            return
        if q:
            it = q.pop(0)
            self._all_now = {'id': it['id'], 'name': it.get('name', it['id']),
                             'n': self._all_total - len(q) - len(self._all_exports or []), 'of': self._all_total}
            self._export_strip_show()
            man = (self._community_man or {}).get(it['id'])
            if not man:
                self._all_step_done(it, community.CommunityError('manifest', _('its package is not up yet')))
            elif it.get('install') == 'manager':
                self.community_manager(it, man, auto=True)
            else:
                self.community_install(it, man, quiet=True)
            return
        exports, res = getattr(self, '_all_exports', None) or [], getattr(self, '_all_result', None) or {}
        relaunch = getattr(self, '_all_relaunch', False)
        self._all_queue = self._all_now = self._all_exports = None
        self._all_relaunch = False
        if exports:
            if self._export_ahead() is None:
                self._export_batch = {'done': 0, 'took': []}
            for it in exports:
                self.community_export(it)
                if self._export_ahead() is None:           # (it couldn't start: no room, WRC Generations not found...)
                    break
        else:
            self._lists_update(force=True)                 # (the one list for all of them, now they are in)
        self._export_strip_show()
        if res.get('failed') or not relaunch or exports:
            self._progress_close()
        if res.get('failed'):
            messagebox.showwarning('ACR Daily', _("These couldn't be installed:") + '\n\n' + '\n'.join(
                '·  %s: %s' % (name, why) for name, why in res['failed']))
        elif relaunch and not exports:
            self._launch_game_after_lists()

    def _all_step_done(self, it, e):
        """One track of INSTALL ALL done (e: why not): the next."""
        res = getattr(self, '_all_result', None)
        if res is not None:
            if e is None:
                res['done'].append(it.get('name', it['id']))
            elif getattr(e, 'kind', '') == 'running':
                self._all_queue = []                       # (the game was started: the rest wait for another go)
                res['failed'].append((it.get('name', it['id']), CLOSE_GAME))
            else:
                res['failed'].append((it.get('name', it['id']), str(e)))
        self._all_next()

    def community_export_stop_all(self):
        """STOP ALL: the one being made stops (the game keeps what it had), the ones waiting are taken off; INSTALL ALL's
        tracks still to go in too (the one going in finishes)."""
        if not messagebox.askyesno('ACR Daily', _(
                'Stop installing? The one going in now finishes (a stage being made stops: the game keeps the stages '
                'it had), and the ones waiting are taken off.')):
            return
        if getattr(self, '_all_queue', None):
            self._all_queue = []
            self._all_exports = []
        queue, self._export_queue = getattr(self, '_export_queue', None) or [], []
        for x in queue:
            self._community_redraw(x['id'])
        wait, self._export_waiting = getattr(self, '_export_waiting', None), None
        if wait is not None:
            self._community_redraw(wait['id'])
        state = getattr(self, '_export_now', None)
        if state is not None:
            state['stop'] = True
            if state.get('job') is not None:
                state['job'].cancel()
            self._community_say(state['it']['id'], _('Stopping…'))
        self._export_strip_show()

    def community_export(self, it):
        """INSTALL on a stage made on this PC: the two games and the tool there, Stage Exporter in it (the first time),
        the stage made and the pack installed; with one being made already, it waits its turn."""
        game, ex = self._community_game, self._exporter(it)
        env = getattr(self, '_export_env', None) or {}
        if not game or not ex:
            return
        if not env.get('wrcg'):
            self.community_find_wrcg()
            return
        if not env.get('tool') and not env.get('toolZip') and not env.get('toolUrl'):
            self.community_find_tool(it)
            return
        if self._export_mine(it):
            return
        if self._export_ahead() is not None:
            self._export_queue = (getattr(self, '_export_queue', None) or []) + [it]
            self._community_redraw(it['id'])
            return
        s = settings.load()
        if not s.get(stageexport.OK_SETTING):
            base = ex.get('base') or {}
            words = _(
                '%s is made on your PC from your own WRC Generations with %s (by %s) and %s %s. The first time, ACR '
                'Daily gets %s from GitHub and sets it up. Each stage then takes about %d minutes, with the game '
                'closed, and the PC works hard meanwhile.\n\nIts terms: %s\n\nMake it?') % (
                it.get('name', it['id']), ex.get('name'), ex.get('author'), base.get('name', ''), base.get('version', ''),
                ex.get('name'), int(ex.get('minutes') or 40), it.get('terms') or '')
            if not env.get('tool') and not env.get('toolZip') and env.get('toolUrl'):
                words = _("Sando Rally's Stage Export Tool isn't on this PC: ACR Daily downloads it first (%d MB, the "
                          "Internet Archive's copy of his file).") % (int(env['toolUrl'].get('size') or 0) >> 20) + '\n\n' + words
            if not messagebox.askyesno('ACR Daily', words):
                return
            s[stageexport.OK_SETTING] = True
            settings.save(s)
        if community.game_running():                       # (it starts by itself once the game is closed)
            self._export_waiting = it
            self._community_redraw(it['id'])
            self.root.after(3000, self._export_poll_game)
            return
        self._export_go(it, ['export', it['slug']], env, ex, game)

    def _export_poll_game(self):
        it = getattr(self, '_export_waiting', None)
        if it is None:
            return
        if community.game_running():
            self.root.after(3000, self._export_poll_game)
            return
        self._export_waiting = None
        self.community_export(it)

    def community_export_remove(self, it, confirmed=False, relaunch=False):
        game = self._community_game
        env = getattr(self, '_export_env', None) or {}
        if not game or not env.get('tool'):
            return
        if it.get('slug') not in (env.get('pack') or []):
            messagebox.showinfo('ACR Daily', _('%s was put in the game by another copy of the export tool: take it out '
                                               'with that one.') % it.get('name', it['id']))
            return
        if getattr(self, '_export_now', None) is not None:
            messagebox.showinfo('ACR Daily', _('Wait until %s is done, then REMOVE.') % self._export_now['it'].get('name', ''))
            return
        if community.game_running():
            messagebox.showinfo('ACR Daily', CLOSE_GAME)
            return
        if not confirmed and not messagebox.askyesno('ACR Daily', _('Take %s out of the game?') % it.get('name', it['id'])):
            return
        self._export_relaunch = relaunch
        self._export_go(it, ['remove', it['slug']], env, None, game)

    def _export_go(self, it, args, env, ex, game):
        """A run of Stage Exporter for it (in a thread): Stage Exporter put in first when making one."""
        prog = stageexport.Progress(it.get('slug'))
        if args[0] in ('remove', 'repack'):
            prog.phase = args[0]
        env = dict(env)
        state = self._export_now = {'it': it, 'job': None, 'progress': prog, 'stop': False, 't0': time.time(),
                                    'args': args}
        ui = _c().ui
        shown = [0.0, -1]
        ids = self._catalogue_stage_ids()

        def phase(name):
            prog.phase = name
            ui(self.root, self._community_say, it['id'], EXPORT_PHASE[name] + '…')

        def line(text):
            prog.feed(text)
            if args[0] != 'export':
                return
            now = time.time()
            if now - shown[0] >= 1.0:                    # (the card drawn again each second, not each line)
                shown[0] = now
                ui(self.root, self._community_say, it['id'], self._export_busy_text(prog))

        def counting(name):
            def show(done, total):
                pct = 100 * done // total if total else 0
                if pct != shown[1]:
                    shown[1] = pct
                    ui(self.root, self._community_say, it['id'], '%s…  %d%%' % (EXPORT_PHASE[name], pct))
            return show

        def go():
            err = None
            try:
                if not env.get('tool'):                  # (its zip, where downloads go, else downloaded: unpacked here)
                    fetched = None
                    if not env.get('toolZip'):
                        phase('download')
                        env['toolZip'] = fetched = stageexport.fetch_tool(env.get('toolUrl'), counting('download'))
                    phase('unpack')
                    try:
                        env['tool'] = stageexport.unpack_tool(env['toolZip'], counting('unpack'))
                    finally:
                        if fetched:                      # (the download: unpacked, not kept)
                            try:
                                os.remove(fetched)
                            except OSError:
                                pass
                try:                                     # (Stage Exporter reads Paks as the game's own: no other set)
                    state['parked'] = stageswitch.park_others(game, 'wrcg')
                except stageswitch.SwitchError as e:
                    raise stageexport.ExportError('running' if e.kind == 'running' else 'export', str(e))
                if ex is not None:
                    stageexport.ensure_addon(env['tool'], ex, game, env['wrcg'], say=phase)
                if state['stop']:
                    raise stageexport.ExportError('cancelled')
                if args[0] == 'export':
                    phase('prep')
                # (our Rally Weekend calendars and the one list for all sets out while it works: it reads the game's
                # tables, not ours; made again once the line is done, _lists_update)
                stagecalendars.remove(game)
                stagelist.remove(game)
                watch = [env['tool'], os.path.join(game, 'acr', 'Content', 'Paks')]
                with stagelist.launcher_aside(game):      # (nor ACR Launcher's)
                    job = state['job'] = stageexport.start(env['tool'], args, line, watch)
                    if state['stop']:
                        job.cancel()
                    err = self._export_wait(job, game)
            except stageexport.ExportError as e:
                err = e
            except Exception as e:                       # (anything else: said)
                err = stageexport.ExportError('export', str(e))
            if args[0] == 'export' and it.get('slug'):   # (one it can't convert: remembered, left out of INSTALL ALL)
                if err is not None and err.kind == 'cantmake':
                    stageexport.note_failed(env.get('tool'), it['slug'], err.why)
                elif err is None:
                    stageexport.forget_failed(it['slug'])
                    stageexport.note_made(env.get('tool'), it['slug'])   # (made by this Stage Exporter: UPDATE gone)
            elif args[0] == 'remove' and it.get('slug') and err is None:
                stageexport.forget_made(it['slug'])
            packs = community.stage_packs(game, ids)
            after = stageexport.environment(env.get('tool'), search=False, wrcg=env.get('wrcg'))
            ui(self.root, self._export_done, it, err, packs, after, state['job'].log if state['job'] else None)
        self._community_say(it['id'], EXPORT_PHASE[args[0]] + '…' if args[0] in ('remove', 'repack') else _('Starting…'))
        threading.Thread(target=go, daemon=True).start()

    @staticmethod
    def _export_wait(job, game):
        """None when it went through, else why not (stopped: the game's pack put back)."""
        ok = job.wait()
        if job.no_space is not None:                     # (a drive full: stopped, the game's pack put back)
            if job.cancelled:
                stageexport.restore_aside(game)
            return stageexport.ExportError('space', job.no_space)
        if job.cancelled:
            stageexport.restore_aside(game)
            return stageexport.ExportError('cancelled')
        if not ok:
            why = stageexport.cant_make_in(stageexport.log_lines(job.log))
            if why:                                      # (the stage itself: the game keeps what it had)
                stageexport.restore_aside(game)
                return stageexport.ExportError('cantmake', why['part'], why=why)
            return stageexport.ExportError('export', ' / '.join(job.last()) or _('it stopped'))
        return None

    def _export_attach(self, run):
        """A stage this app started making before it was closed, still being made: followed again to its end."""
        slug = run['args'][1] if len(run['args']) > 1 else None
        it = next((x for x in self._items('tracks') if x.get('slug') == slug), None)
        if it is None:
            return
        prog = stageexport.Progress(slug)
        state = self._export_now = {'it': it, 'job': None, 'progress': prog, 'stop': False}
        ui = _c().ui
        game, ids = self._community_game, self._catalogue_stage_ids()
        tool, wrcg = (self._export_env or {}).get('tool'), (self._export_env or {}).get('wrcg')
        shown = [0.0]

        def line(text):
            prog.feed(text)
            now = time.time()
            if now - shown[0] >= 1.0:
                shown[0] = now
                ui(self.root, self._community_say, it['id'], self._export_busy_text(prog))

        def go():
            job = state['job'] = stageexport.Job(attach=run, on_line=line)
            err = self._export_wait(job, game)
            ui(self.root, self._export_done, it, err, community.stage_packs(game, ids),
               stageexport.environment(tool, search=False, wrcg=wrcg), job.log)
        threading.Thread(target=go, daemon=True).start()

    def _export_done(self, it, err, packs, env, log):
        state = getattr(self, '_export_now', None) or {}
        relaunch = getattr(self, '_export_relaunch', False)
        self._export_relaunch = False
        if err is not None and state.get('parked'):
            for g in state['parked']:                     # (it didn't go through: the sets shown before, back)
                try:
                    stageswitch.unpark(self._community_game, g)
                except stageswitch.SwitchError:
                    pass
            packs = community.stage_packs(self._community_game, self._catalogue_stage_ids())
        if err is None:
            self._set_built('wrcg')                               # (its list made for this game version)
            self._community_packs = packs
            if not self._lists_possible():                         # (made or taken out: its set shown, alone; with
                self._community_show_group('wrcg', quiet=True)     # one list for all, every set once the line is done)
            packs = self._community_packs
        if err is None and (state.get('args') or ['export'])[0] == 'export':
            batch = self._export_batch = getattr(self, '_export_batch', None) or {'done': 0, 'took': []}
            batch['done'] += 1
            if state.get('t0'):
                batch['took'].append(time.time() - state['t0'])
        self._export_now = None
        self._community_packs = packs
        self._export_set_env(env, attach=False)         # (a tool unpacked from its zip: kept)
        self._community_say(it['id'], None)
        queue = getattr(self, '_export_queue', None) or []
        if err is not None and err.kind == 'cantmake':
            # (the stage itself, not this PC: the next one in line goes on; said once, when the line is done)
            batch = self._export_batch = getattr(self, '_export_batch', None) or {'done': 0, 'took': []}
            batch['done'] += 1
            batch.setdefault('cant', []).append(it.get('name', it['id']))
        if err is not None and err.kind not in ('cancelled', 'cantmake'):
            self._export_queue = []
            for x in queue:
                self._community_say(x['id'], None)
            if err.kind == 'busy':
                messagebox.showinfo('ACR Daily', _('Stage Exporter is already working on this PC (its own window is '
                                                   'open, or a stage is still being made): let it finish, then try again.'))
            elif err.kind == 'space':
                messagebox.showwarning('ACR Daily', _('The drive of %s is full, so %s was stopped. Free some space there, '
                                                      'then INSTALL again.') % (err.detail, it.get('name', it['id'])))
            elif err.kind == 'running':
                messagebox.showinfo('ACR Daily', CLOSE_GAME)
            else:
                messagebox.showwarning('ACR Daily', _("Couldn't finish %s: %s") % (it.get('name', it['id']), err)
                                       + ('\n\n' + _('What happened is in %s.') % log if log else ''))
        elif queue:
            self._export_queue = queue[1:]
            self.community_export(queue[0])
            if self._export_ahead() is None:            # (it couldn't start: no room...)
                self._export_queue = []
        cant = []
        if self._export_ahead() is None:
            cant = (getattr(self, '_export_batch', None) or {}).get('cant') or []
            self._export_batch = None                   # (all done: the next INSTALL counts from one again)
            self._lists_update(force=True)              # (the pack changed: its calendars, the one list made again)
        self._render_community()
        if getattr(self, 'home_view', False):
            self._render_home()
        if cant:
            messagebox.showwarning('ACR Daily', CANT_MAKE_NOW % cant[0] if len(cant) == 1 else
                                   CANT_MAKE_ALL % '\n'.join('·  ' + n for n in cant))
        if err is None and relaunch and self._export_ahead() is None:
            self._launch_game_after_lists()
        elif err is not None or not relaunch:
            self._progress_close()

    # -------------------------------------------------------------- every set in the game: one list (stagelist.py)
    # the game started at most this long after an install, waiting for the lists. (240 until 0.2.37: on a slow PC, or with many mods, the
    # game was started in the middle of it, the list was given up and the tracks weren't in the game; its programs end by themselves)
    LISTS_WAIT_S = 1800

    def _launch_game_after_lists(self, waited=0.0):
        """The game started again once the sets' lists are made (the one stage list for every set, WRC Generations'
        calendars: _lists_update, in the background). The game reads them as it starts: started before (it was, 30 s
        before the list, 24 Nov 2026) it ran with none, a stage set up in it had no rows, and DRIVE crashed it on the tyre
        allocation."""
        p = getattr(self, '_install_progress', None)
        if getattr(self, '_lists_busy', False) and waited < self.LISTS_WAIT_S:
            if p is not None and p.shown and waited == 0:
                p.show(step=_('Making the stage list for all your stages…'), job=setupprogress.current())
            self.root.after(500, lambda: self._launch_game_after_lists(waited + 0.5))
            return
        try:
            saveslot.launch_game()
            if p is not None and p.shown:
                p.game_starting()                    # (goes once the game's window is up)
        except OSError as err:
            self._progress_close()
            messagebox.showwarning('ACR Daily', _("Couldn't start Assetto Corsa Rally: %s") % err)
    def _tool_dir(self):
        return (getattr(self, '_export_env', None) or {}).get('tool')

    def _lists_possible(self):
        """One stage list for all the sets can be made on this PC (Sando's tools are here, the game's build is one it
        reads right)."""
        game = self._community_game
        return bool(game) and stagelist.supported(game) and stagelist.tools(self._tool_dir()) is not None

    @staticmethod
    def _list_current(game):
        """Our list for all the sets is in the game and made from the sets there now."""
        try:
            return bool(game) and stagelist.present(game) and not stagelist.stale(game)
        except OSError:
            return False

    def _show_installed(self, group):
        """A set just installed, made or managed: in the game with the others (one list for all), else alone."""
        if self._lists_possible():
            self._lists_update(force=True)
        else:
            self._community_show_group(group, quiet=True)

    def _lists_after_game(self):
        """(a thread, once a minute) The game closed since the last look: the one stage list looked at again. It was only
        as the app started, so an app started (or updated) with the game open left the game without its list until the
        next start, the community's tracks showing one set at a time (the user's PC, 17 Dec 2026)."""
        was, self._game_was_on = getattr(self, '_game_was_on', False), community.game_running()
        if was and not self._game_was_on:
            # (the school refused for its row missing from the game's stage table, ig_practice._can_start: made again)
            if getattr(self, '_school_relist', False):
                _c().ui(self.root, lambda: self._lists_update(force=True))
            else:
                _c().ui(self.root, self._lists_update)

    def _lists_update(self, force=False):
        """The sets' stage lists kept right, in the background, with the game closed, no stage being made and no
        INSTALL ALL going on: WRC Generations' Rally Weekend calendars (stagecalendars.py: made again when the pack
        isn't the one they were made for) and one list for all the sets in the game (stagelist.py). When that list
        can be made, every set is in the game: the ones the stage switch hid come back, save the ones hidden since a game
        update. A failure leaves the calendars or the list out (the sets then show one at a time, as before, and the
        page doesn't try again by itself: force, a set installed, made or taken out, does)."""
        game, tool = self._community_game, self._tool_dir()
        if not game or getattr(self, '_lists_busy', False) or self._export_ahead() is not None \
                or getattr(self, '_all_queue', None) is not None:
            return
        try:
            # (a set's stage list left with none of its stages, before the hidden sets come back: Thiérache's, parked
            # when it was taken out, came back on its own, listed with no stages, and the game crashed on it, 5 Dec 2026)
            community.drop_orphan_registries(game)
        except OSError:
            pass
        from . import remix
        dropped = False                                 # (the stages of events that are over: remix.drop_events)
        if not getattr(self, '_events_dropped', False) and not community.game_running():
            self._events_dropped = True
            dropped = bool(remix.drop_events(game))
        tables_due = remix.tables_due(game)             # (ACR Remixer's menu tables written by an older app: remix.py)
        # (or older than a stage list under them: a set put in since, its rows not in the game; made again, forced)
        tables_due = tables_due or dropped or remix.tables_behind(game)
        # (the school's row missing from the table the game loads, said as it was started (ig_practice._can_start): our
        # list and ACR Remixer's tables made again, whatever their notes say; the remixer's say "up to date" without
        # looking at what they hold)
        relist = bool(getattr(self, '_school_relist', False))
        # (or found here: the flag above is only in memory, so an app closed with the game (a PC restarted) forgot it and
        # the next start found nothing to do; the player was told "close the game: ACR Daily adds it" again and again,
        # Christian Grave, 19 Dec 2026. Looked at once a run (each look reads a container's .ucas); the refusal sets the
        # flag again)
        if not relist and not getattr(self, '_school_row_looked', False) and not community.game_running():
            self._school_row_looked = True
            try:
                from . import school as school_mod
                if school_mod.state(game) in ('ready', 'update') and school_mod.table_without_row(game):
                    relist = True
            except Exception:
                pass
        lt =stagelist.tools(tool) if stagelist.supported(game) else None
        if not lt:
            if self._lists_fetch_tools(game, force):    # (Sando's tools fetched first, then this again)
                return
            gone = False
            if carlist.stale(game) and not community.game_running():
                carlist.remove(game)                    # (the cars': it may name cars not there)
            if stagelist.present(game) and stagelist.stale(game) and not community.game_running():
                stagelist.remove(game)                  # (no tools to make it again: an old one would name gone stages)
                self._community_list = False
                gone = True                             # (ACR Remixer's tables were written from it: made again too)
            if (tables_due or gone or relist) and not community.game_running():
                self._lists_busy = True
                self._school_relist = False
                job = setupprogress.job(['tables']).begin()

                def tables():
                    try:
                        with job:
                            remix.refresh_tables(game, force=True)
                    finally:
                        self._lists_busy = False
                threading.Thread(target=tables, daemon=True).start()
            return
        if getattr(self, '_lists_failed', False) and not force:
            return
        # (a container an older app put in under a name of its own with only its index's id changed: made again under
        # its name, community.repack_container; Bernieulles - Rollez's pictures were white in the game's menus)
        try:
            broken = community.renamed_broken(game)
        except OSError:
            broken = []
        stale = self._stale_sets()
        hidden = [g for g, s in stageswitch.state(game).items() if s == 'off' and g not in stale]
        if not community.game_running():
            stagecalendars.drop_orphans(game)               # (a pack taken out: its calendars of ours with it)
        # (each pack's calendars: Stage Exporter's, Albert Palahí's Tossa: stagecalendars.PACKS, the kind its set)
        def cal_due(k):
            return bool(stagecalendars.tools(tool) and stagecalendars.pack_dir(game, k)) and \
                (not stagecalendars.present(game, k) or stagecalendars.stale(game, k))
        need, have = stagelist.needed(game), stagelist.present(game)
        stages_due = bool(hidden or any(cal_due(k) for k in stagecalendars.PACKS) or tables_due or broken or
                          (need != have) or (have and stagelist.stale(game)) or relist)
        # (the community's cars: one list for all of them, carlist.py)
        cars_due = carlist.due(game) and (force or not getattr(self, '_cars_failed', False))
        if not stages_due and not cars_due:
            return                                      # (all as it should be: no thread started for nothing)
        if community.game_running():
            return
        self._lists_busy = True
        self._school_relist = False
        ui, failed = _c().ui, []
        cals = [k for k in stagecalendars.PACKS if cal_due(k)]
        # (how far it is: the progress windows and DOWNLOADS, setupprogress.py)
        after = stages_due and (os.path.isfile(os.path.join(remix.mods(game), remix.REMIXER_TABLES + '.utoc')) or remix.tables_wrong(game))
        tool_due = after and not remix.tables_tool_here()          # (downloaded first: a step of its own, counted)
        job = setupprogress.job((['cars'] if cars_due else []) + (['calendars'] * len(cals) + ['list'] + ['tool'] * tool_due + ['tables'] * after
                                                                  if stages_due else [])).begin()

        def go():
            with job:
                work()

        def work():
            try:
                if cars_due:
                    self._cars_failed = False
                    try:
                        carlist.build(game, tool)
                    except carlist.ListError as e:
                        if e.kind != 'running':          # (the game started meanwhile: made once it is closed)
                            failed.append(e)
                            self._cars_failed = True
                if not stages_due:
                    return
                for g in hidden:
                    try:
                        stageswitch.unpark(game, g)
                    except stageswitch.SwitchError:
                        pass
                if broken:
                    community.repair_renamed(game, broken)
                for k in stagecalendars.PACKS:
                    if cal_due(k):
                        if k in cals:
                            job.step(int(bool(cars_due)) + cals.index(k))
                        try:
                            stagecalendars.build(game, tool, kind=k)
                        except stagecalendars.CalendarError as e:
                            failed.append(e)
                # (made again while a set changed as it was made: two installs at once, 14 Dec 2026, Neyte's Frencq -
                # Widehem waiting for the game to close went in as Bernieulles - Rollez's list was being made, and the
                # list left it out; the call its install made meanwhile found the lists busy and did nothing. The game
                # is started again only after this: _launch_game_after_lists waits for _lists_busy)
                made = False                            # (our list made from the sets as they are now)
                for _pass in range(3):
                    try:
                        stagelist.build(game, tool, tell=lambda f: job.tell('list', f))
                    except stagelist.ListError as e:
                        if e.kind != 'running':                 # (the game started meanwhile: made once it is closed)
                            failed.append(e)
                            self._lists_failed = True
                        break
                    else:
                        self._lists_failed = False
                    try:
                        made = stagelist.present(game) and not stagelist.stale(game)
                        if made or not stagelist.present(game) or community.game_running():
                            break
                    except OSError:
                        break
                # (ACR Remixer's menu tables rank above every list and hold a copy of every set's rows: made again,
                # or a set just put in or taken out wasn't in the game's menu until the next remixed stage; made from
                # the same sets, the list stays theirs: stagelist.resign)
                if after and not community.game_running():
                    if tool_due:
                        try:
                            remix.fetch(remix.INSTALLER, lambda f, _what: job.tell('tool', f))
                        except remix.RemixError:         # (tried again below, and left out if it can't be had)
                            pass
                    job.tell('tables')
                    if remix.refresh_tables(game, force=tables_due or relist) and made:
                        try:
                            stagelist.resign(game)
                        except OSError:
                            pass
                if relist:                              # (still without the school's row: which container, in the log)
                    try:
                        from . import school as school_mod
                        still = school_mod.table_without_row(game)
                        if still:
                            self._lists_log("school: its row is still not in %s, the stage table the game loads"
                                            % still)
                    except Exception:
                        pass
            finally:
                self._lists_busy = False
                ui(self.root, self._lists_done, failed)
        threading.Thread(target=go, daemon=True).start()

    def _lists_done(self, failed):
        """The lists made (or not: the sets then show one at a time, the page says so): the page and the save."""
        self._community_list = self._list_current(self._community_game)
        self._lists_left_kept = None
        d = getattr(self, 'downloads', None)
        if d is not None:
            d.mods.look(True)                           # (the dots)
        lists = [e for e in failed if isinstance(e, stagelist.ListError)]
        if lists:
            self._lists_problem = str(lists[-1])        # (said on the cards of the sets it leaves out: _list_missing)
        elif self._community_list:
            self._lists_problem = None
        if failed:
            self._lists_log(' / '.join(str(e) for e in failed))
        if stagelist.lowered():                         # (issue #235: which program's list was put under ours)
            self._lists_log("put under ACR Daily's list: " + ', '.join('%s (it was %s)' % x for x in sorted(stagelist.lowered().items())))
        if carlist.left():
            self._lists_log('car list, left out: ' + ' / '.join('%s: %s' % x for x in sorted(carlist.left().items())))
        if self._lists_left():
            self._lists_log('left out: ' + ' / '.join('%s: %s' % x for x in sorted(self._lists_left().items())))
        self._rally_weekend_guard()                     # (a calendar or stage not in the game: not left in the save)
        if self._community_game:
            self._community_rescan()

    @staticmethod
    def _lists_log(text):
        """A line in logs\\stagelist.log: what kept the lists out (the player's logs say why, issue of 17 Dec 2026)."""
        try:
            os.makedirs(os.path.join(settings.DIR, 'logs'), exist_ok=True)
            with open(os.path.join(settings.DIR, 'logs', 'stagelist.log'), 'a', encoding='utf-8') as f:
                f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), text))
        except OSError:
            pass

    def _tools_url(self):
        """Where Sando's tools are downloaded from: the catalogue's Stage Exporter, else an installed set's own `tools`
        (Neyte's, Créquy, JAnVi's: the same download)."""
        tools = ((getattr(self, 'community_data', None) or {}).get('tools') or {}).values()
        url = next((t['base']['download'] for t in tools if (t.get('base') or {}).get('download')), None)
        return url or next((m['tools'] for m in (getattr(self, '_community_man', None) or {}).values()
                            if isinstance(m, dict) and m.get('tools')), None) or stageexport.BASE_DOWNLOAD

    def _lists_fetch_tools(self, game, force=False):
        """The one list is needed (an OPEN set in the game) and Sando's tools to make it aren't on this PC: fetched in
        the background, then the lists looked at again. -> True when that started (or the game's build is one the list
        can't be made for: said once, nothing to fetch). Before, a set's INSTALL fetched them and went on without them
        when that failed (community._install), and nothing ever tried again or said so: Neyte's Frencq - Widehem
        "Installed", Côte d'Opale missing from the game, DRIVE "unexpected stage id" (a player, 17 Dec 2026). Once a run
        of the app, or again when forced (a set installed, TRY AGAIN, DRIVE on a stage not in the game)."""
        if getattr(self, '_lists_tools_busy', False):
            return True
        if community.game_running():
            return False
        try:
            # (two sets or more, shown or hidden, need it too: London and the school alone got no list, their two tables
            # side by side, and the school's rows were lost, Uzu Rally Lab, 18 Dec 2026)
            # (and sets in ~mods' folders, or ACR Launcher's merged tables: stagelist.needed)
            if not stagelist.open_present(game) and len(stageswitch.state(game)) < 2 and not stagelist.needed(game) and \
                    not carlist.wanted(game):
                return False
            if not stagelist.supported(game):
                why = _("This version of Assetto Corsa Rally is one ACR Daily can't add these stages to yet.")
                if getattr(self, '_lists_problem', None) != why:
                    self._lists_problem = why
                    self._lists_log('the game build %s: no stage list for it' % community.game_build(game))
                return False
        except OSError:
            return False
        if getattr(self, '_lists_tools_tried', False) and not force:
            return False
        url = self._tools_url()
        if not url:                                     # (the catalogue not in yet: the next look, once it is)
            return False
        self._lists_tools_tried = self._lists_tools_busy = True
        self._lists_problem = self._lists_tools_frac = None
        ui = _c().ui

        def far(done, total):                           # (84 MB, slow at times: DOWNLOADS says how far, downloads.py)
            self._lists_tools_frac = done / float(total) if total else None

        def go():
            err = None
            try:
                community.registry_tools(game, {'tools': url}, progress=far)
            except community.CommunityError as e:
                err = e
            except Exception as e:                      # (whatever it was: said, and the lists go on without them)
                err = e
            finally:
                self._lists_tools_busy, self._lists_tools_frac = False, None
            ui(self.root, lambda: self._lists_tools_done(err))
        threading.Thread(target=go, daemon=True).start()
        return True

    def _lists_tools_done(self, err):
        """Sando's tools fetched (the list made now) or not (said on the cards, logged, TRY AGAIN fetches again)."""
        if err is not None:
            self._lists_problem = _("Couldn't get the tools that add it to the game: %s") % err
            self._lists_log('the tools for the stage list: %s' % err)
            self._lists_update()                        # (what is done without them: ACR Remixer's tables)
            return
        self._lists_update(force=True)

    def lists_retry(self):
        """TRY AGAIN on a set not in the game yet, and DRIVE on a stage not in the game: the tools and the list again."""
        self._lists_problem = None
        self._lists_update(force=True)

    def _list_missing(self, it):
        """An installed set of OPEN's whose stages aren't in the game's Rally Weekend yet (no list made with them) ->
        what to say on its card, or None. Any set whose stage list the game's one couldn't take in too."""
        theirs = it.get('install') == 'launcher'         # (whoever's: the set is the one its stages are found in)
        if theirs and it.get('kind') == 'car':
            return None
        group = self._set_of(it) if theirs else it.get('group')
        left = self._lists_left().get(group)
        if left and not getattr(self, '_lists_busy', False):
            return _("Its stage list can't be read with this version of the game: it needs an update from its author.")
        if not theirs and not stagelist.is_open(group):
            return None
        if it.get('mod') and getattr(self, '_community_list', False):
            # (a driver's mod: the list in the game was made with it, whatever id its card has for the stage. Two makers were told to
            # close a game that was closed all evening, their stages in the game: 27 Dec 2026)
            return None
        ids = [s.get('stageId') for s in it.get('stages') or [] if s.get('stageId')]
        # (Tossa's places are known by their names, list or no list, and the others' stay in the settings when the mods are
        # deleted by hand: the card said Installed, and no rally of the game had it; Discord, 27 Dec 2026)
        here = theirs or stagelist._anyones(group) or not self._community_game or stagelist.present(self._community_game)
        if not ids or here and all(rallyweekend.location_preset(s) is not None for s in ids):
            return None
        if getattr(self, '_lists_tools_busy', False):
            return _('Getting the tools that add it to the game…')
        if getattr(self, '_lists_busy', False):
            return _('Adding it to the game…')
        if theirs and not getattr(self, '_lists_problem', None) and getattr(self, '_community_list', False):
            # (its files bring no menu entry: ACR Launcher makes one as it starts the game, and the list takes it from there)
            return _('It brings no entry for the game\'s menus: start the game from ACR Launcher once, which makes one.')
        return getattr(self, '_lists_problem', None) or ''

    def _set_of(self, it):
        """The set the stages of an item nobody here installs are part of in this game (stagelist.group_of), or None. Kept until the
        game's packages or the lists' notes are read again: DOWNLOADS asks for every row, twice a second."""
        game = self._community_game
        if not game:
            return None
        now, kept = (self._community_packs, self._lists_left()), getattr(self, '_sets_kept', None)
        if kept is None or kept[0][0] is not now[0] or kept[0][1] is not now[1]:
            kept = self._sets_kept = (now, {})
        if it['id'] not in kept[1]:
            kept[1][it['id']] = self._set_looked(it, game)
        return kept[1][it['id']]

    def _set_looked(self, it, game):
        want = {k for s in it.get('stages') or [] for k in community._stage_keys(s.get('stageId'))}
        paks, left = os.path.dirname(community.mods_dir(game)), self._lists_left()
        at = [os.path.join(paks, path)[:-len('.utoc')] for path, ids in (self._community_packs or {}).items()
              if want & {k for i in ids for k in community._stage_keys(i)}]
        if left:                                         # (its stage list may be a file of its own, beside the stage's)
            dirs = {os.path.dirname(s) for s in at}
            at += [s for s, _t in stagelist.carriers(game) if os.path.dirname(s) in dirs and stagelist.in_subfolder(game, s)]
        sets = [stagelist.group_of(s) for s in at]
        return next((g for g in sets if g in left), sets[0] if sets else None)

    def _lists_left(self):
        """The sets the list in the game was made without (stagelist.notes), read again after each one made."""
        got = getattr(self, '_lists_left_kept', None)
        if got is None:
            got = self._lists_left_kept = stagelist.notes()['left']
        return got

    _calendars_update = _lists_update

    def community_export_cancel(self, it):
        """CANCEL: one waiting its turn leaves the line; the one being made stops (the game keeps what it had)."""
        mine = self._export_mine(it)
        if mine == 'next':
            self._export_queue = [x for x in self._export_queue if x['id'] != it['id']]
            self._community_redraw(it['id'])
            return
        if mine == 'wait':                              # (not started yet: the next one waits in its place)
            self._export_waiting = None
            self._community_redraw(it['id'])
            queue = getattr(self, '_export_queue', None) or []
            if queue:
                self._export_queue = queue[1:]
                self._community_redraw(queue[0]['id'])
                self.community_export(queue[0])
            return
        if mine != 'now' or not messagebox.askyesno('ACR Daily', _('Stop %s? The game keeps the stages it had.')
                                                    % it.get('name', it['id'])):
            return
        state = self._export_now
        state['stop'] = True
        if state.get('job') is not None:
            state['job'].cancel()
        self._community_say(it['id'], _('Stopping…'))

    def community_find_tool(self, it=None):
        """FIND TOOL: the player shows where Sando's Stage Export Tool is: its .exe in its folder, or the zip it came in
        (unpacked into the app's folder; how far on the card). Kept in the settings."""
        from tkinter import filedialog
        path = filedialog.askopenfilename(parent=self.root, title=_("Sando Rally's Stage Export Tool, or its zip"),
                                          filetypes=[(_('Stage Export Tool, or its zip'),
                                                      (stageexport.TOOL_EXE, '*.zip')), (_('All files'), '*.*')])
        if not path:
            return
        if not path.lower().endswith('.zip'):
            tool = stageexport.tool_of(os.path.dirname(path)) or stageexport.tool_of(path)
            if not tool:
                messagebox.showwarning('ACR Daily', NO_TOOL)
                return
            self._export_tool_found(tool)
            return
        ui, key, last = _c().ui, (it or {}).get('id'), [-1]

        def unpacking(done, total):
            pct = 100 * done // total if total else 0
            if key and pct != last[0]:
                last[0] = pct
                ui(self.root, self._community_say, key, _('Unpacking %d%%…') % pct)

        def go():
            try:
                tool, err = stageexport.unpack_tool(path, unpacking), None
            except stageexport.ExportError as e:
                tool, err = None, e
            ui(self.root, self._export_tool_unpacked, key, tool, err)
        if key:
            self._community_say(key, _('Starting…'))
        threading.Thread(target=go, daemon=True).start()

    def _export_tool_unpacked(self, key, tool, err):
        if key:
            self._community_say(key, None)
        if err is not None:
            messagebox.showwarning('ACR Daily', NO_TOOL if err.kind == 'notool' else _("Couldn't unpack it: %s") % err)
            return
        self._export_tool_found(tool)

    def _export_tool_found(self, tool):
        env = dict(getattr(self, '_export_env', None) or {}, tool=tool, pack=stageexport.pack(tool))
        self._export_set_env(env)
        self._render_community()

    def community_find_wrcg(self):
        """FIND GAME: the player shows where WRC Generations is (one Steam and the Epic Games launcher don't list). Kept
        in the settings."""
        from tkinter import filedialog
        path = filedialog.askdirectory(parent=self.root, mustexist=True, title=_('WRC Generations: its folder'))
        if not path:
            return
        if not stageexport.looks_like_wrcg(path) and not messagebox.askyesno('ACR Daily', _(
                "That folder doesn't look like WRC Generations: nothing in it has WRC in its name. Use it anyway?")):
            return
        path = os.path.normpath(path)
        s = settings.load()
        s[stageexport.WRCG_SETTING] = path
        settings.save(s)
        self._export_env = dict(getattr(self, '_export_env', None) or {}, wrcg=path)
        self._render_community()

    # -------------------------------------------------------------- LIVERIES (liveries.py)
    def _livery_list(self):
        """The liveries shown: the car picked, in the order picked."""
        items = [x for x in (self.liveries_data or {}).get('liveries') or [] if not self.livery_car or x.get('car') == self.livery_car]
        key = {'top': lambda x: (-weight(x), -(x.get('votes') or 0), -(x.get('published') or 0)),
               'new': lambda x: -(x.get('published') or 0),
               'clicks': lambda x: (-(x.get('clicks') or 0), -(x.get('published') or 0))}[self.livery_sort]
        return sorted(items, key=key)

    def livery_filter(self, car=None, sort=None):
        self._livery_upto = 0                            # (another car / order: from its first ones again)
        if car is not None:
            self.livery_car = car
        if sort is not None:
            self.livery_sort = sort
        self._render_community()

    def _render_liveries(self, page):
        c = _c()
        k = page.winfo_fpixels('1i') / 96
        self._livery_tiles = {}
        if self.liveries_data is None:
            tk.Label(page, text=self.liveries_msg or _('Loading…'), bg=c.BG, fg=c.MUTED, font=(c.FONT, 10)).pack(anchor='w', padx=20)
            return
        data = self.liveries_data
        everyone = data.get('liveries') or []
        # the bar: the car, the order; the game's folder, publishing one (the website)
        bar = tk.Frame(page, bg=c.BG)
        bar.pack(fill='x', padx=20, pady=(0, 6))
        cars = sorted((x for x in data.get('cars') or [] if x.get('count') or x.get('id') == self.livery_car),
                      key=lambda x: x.get('name') or '')
        ids = [''] + [x['id'] for x in cars]
        # (each bound to its own box: the car's lambda read `pick`, which was the livery picked by the time it was
        # chosen, so picking a car did nothing; issue #110, 11 Dec 2026)
        carbox = ttk.Combobox(bar, state='readonly', width=30,
                              values=[_('All cars (%d)') % len(everyone)] + ['%s (%d)' % (x['name'], x.get('count') or 0) for x in cars])
        carbox.current(ids.index(self.livery_car) if self.livery_car in ids else 0)
        carbox.bind('<<ComboboxSelected>>', lambda _e, b=carbox: self.livery_filter(car=ids[b.current()]))
        carbox.pack(side='left')
        order = ttk.Combobox(bar, state='readonly', width=18, values=[label for _k, label in LV_SORTS])
        order.current([key for key, _l in LV_SORTS].index(self.livery_sort))
        order.bind('<<ComboboxSelected>>', lambda _e, b=order: self.livery_filter(sort=LV_SORTS[b.current()][0]))
        order.pack(side='left', padx=(10, 0))
        self._livery_pickers = (carbox, order)
        self._link(bar, _('Publish yours ›'), lambda: webbrowser.open(self.api.site + '/liveries#send')).pack(side='right')
        self._link(bar, _('Open the liveries folder'), self.livery_open_folder).pack(side='right', padx=(0, 18))
        tk.Label(page, text=_('INSTALL puts one into Documents\\My Games\\acr\\Liveries\\<car>: the game sees a new livery '
                 'when it starts, %d a car at most. Rate them, and publish yours, on the website.')
                 % liveries.PER_CAR, bg=c.BG, fg=c.MUTED, font=(c.FONT, 9), anchor='w', justify='left').pack(
            fill='x', padx=20, pady=(0, 12))
        items = self._livery_list()
        if not items:
            tk.Label(page, text=_('No liveries for this car yet.') if everyone else _('No liveries yet: publish the first one on '
                                                                          'the website!'), bg=c.BG, fg=c.MUTED, font=(c.FONT, 10)).pack(anchor='w', padx=20)
            return
        if self.livery_pick not in [lv['id'] for lv in items]:
            self.livery_pick = items[0]['id']
        shown = next(lv for lv in items if lv['id'] == self.livery_pick)
        grid = tk.Frame(page, bg=c.BG)                   # the one picked, in full
        grid.pack(fill='x', pady=(0, 12))
        t = tiles.TileRow(grid, 1, base=round(CARD_H * k)).add(tiles.Tile(grid, restyle=self._btn_style))
        self._livery_tile = t
        self._livery_tiles[shown['id']] = t
        self._livery_fill(t, shown)
        self._livery_table(page, items, shown['id'])

    def _livery_spec(self, t, lv):
        st = liveries.status(lv)
        busy = (self._livery_busy or {}).get(lv['id'])
        key = photos.fetch(lv.get('shot'), then=lambda: _c().ui(self.root, self._livery_redraw, lv['id']))
        info = [liveries.stars_text(lv), n_('%d download', '%d downloads', lv.get('clicks') or 0) % (lv.get('clicks') or 0)]
        if lv.get('hostName'):
            info.append(_('from %s') % lv['hostName'])
        words, kind = (busy, 'info') if busy else LV_STATUS[st]
        desc = ' '.join((lv.get('description') or '').split())
        if len(desc) > 150:
            desc = desc[:147].rstrip() + '…'
        if getattr(t, '_lv_links', None) is not None and getattr(t, '_lv_for', None) != lv['id']:
            for w in t._lv_links:                        # (the card shows another livery now: its own links)
                w.destroy()
            t._lv_links = None
        if getattr(t, '_lv_links', None) is None:      # (made once a livery: the card is drawn again and again)
            t._lv_for = lv['id']
            t._lv_links = [self._link(t.cv, '', lambda: self.livery_rate(lv)),
                           self._link(t.cv, _('ON THE WEBSITE'), lambda: webbrowser.open(self.api.site + '/liveries?car=%s' % lv.get('car')))]
        t._lv_links[0].configure(text=_('YOUR VOTE %s  ›') % ('★' * int(lv['mine'])) if lv.get('mine') else _('RATE IT  ›'))
        return st, {'photo': key or 'community', 'bottom': True, 'badge': (_('INSTALLED'), COMMUNITY_COLOUR) if st == 'installed' else None,
                    'chips': [lv.get('carName') or lv.get('car') or ''], 'title': lv.get('title', ''), 'sizes': (26, 23, 20),
                    'button': bool(st in LV_BUTTON and not busy),
                    'lines': [(_('by %s') % lv.get('author', ''), 'sub'), (desc, 'info'), ('   ·   '.join(info), 'muted'), (words, kind)],
                    'below': [t._lv_links]}

    def _livery_fill(self, t, lv):
        st, spec = self._livery_spec(t, lv)
        if t.button is not None:
            t.button.destroy()
            t.button = None
        if spec['button']:
            if st == 'installed':
                t.button = self._btn(t.cv, LV_BUTTON[st], lambda: self.livery_remove(lv))
            elif st == 'page':
                t.button = self._btn(t.cv, LV_BUTTON[st] + '  ›', lambda: self.livery_page(lv))
            else:
                t.button = self._btn(t.cv, LV_BUTTON[st] + '  ›', lambda: self.livery_install(lv), primary=True)
        t.render(spec, t._w or None)

    def _livery_redraw(self, livery_id):
        """Its card again if it is the one picked (its download's progress, its preview come, a vote), and its row."""
        t = (getattr(self, '_livery_tiles', None) or {}).get(livery_id)
        lv = next((x for x in (self.liveries_data or {}).get('liveries') or [] if x['id'] == livery_id), None)
        if self.community_view and t is not None and lv is not None and t.frame.winfo_exists():
            self._livery_fill(t, lv)
        tree = getattr(self, '_livery_tree', None)
        if lv is not None and tree is not None and tree.winfo_exists() and tree.exists(str(livery_id)):
            st, values = self._livery_row(lv)
            tree.item(str(livery_id), values=values, image=self._row_img(st))

    def _livery_row(self, lv):
        """A livery's row: its name, car, painter, stars, downloads, where it stands (short)."""
        st = liveries.status(lv)
        busy = (self._livery_busy or {}).get(lv['id'])
        return st, (lv.get('title') or '', lv.get('carName') or lv.get('car') or '', lv.get('author') or '',
                    liveries.stars_text(lv), lv.get('clicks') or 0, busy or _(SHORT.get(st, st)))

    def _livery_table(self, page, items, picked):
        """The list under the card: LV_ROWS rows, MORE (n) for the next (700+ rows, the table as tall as all of them, made
        the page crawl to scroll: issue #110, 11 Dec 2026)."""
        from .browserui import table
        c = _c()
        f = tk.Frame(page, bg=c.BG)
        f.pack(fill='x', padx=20, pady=(0, 20))
        t = self._livery_tree = table(f, self.root, LV_COLS, LV_DROP)
        t.pack(fill='x')
        at = next((i for i, lv in enumerate(items) if lv['id'] == picked), 0)
        self._livery_upto = max(self._livery_upto or LV_ROWS, at + 1)   # (the one picked always in it)
        self._livery_items = items
        self._livery_more_link = None
        self._livery_rows(0)
        t.selection_set(str(picked))
        t.bind('<<TreeviewSelect>>', lambda _e: self._livery_row_picked())
        t.bind('<Double-1>', self._livery_row_go)
        t.bind('<Return>', self._livery_row_go)

    def _livery_rows(self, start):
        """The list's rows from start up to _livery_upto, and its MORE (n) under it while there are more."""
        t, items = self._livery_tree, self._livery_items
        upto = min(self._livery_upto, len(items))
        for i in range(start, upto):
            lv = items[i]
            st, values = self._livery_row(lv)
            t.insert('', 'end', iid=str(lv['id']), image=self._row_img(st), values=values, tags=('odd',) if i % 2 else ())
        t.configure(height=max(1, upto))
        more = len(items) - upto
        link = self._livery_more_link
        if more > 0 and link is None:
            link = self._livery_more_link = self._link(t.master, '', self.livery_more)
            link.pack(anchor='w', pady=(10, 0))
        if link is not None:
            if more > 0:
                link.configure(text=_('MORE (%d)') % more)
            else:
                link.destroy()
                self._livery_more_link = None

    def livery_more(self):
        """MORE: the next LV_ROWS rows of the list, put under the ones there (the page stays where it is)."""
        tree = getattr(self, '_livery_tree', None)
        if tree is None or not tree.winfo_exists():
            return
        start = len(tree.get_children())
        self._livery_upto = start + LV_ROWS
        self._livery_rows(start)

    def _livery_of(self, iid):
        return next((x for x in (self.liveries_data or {}).get('liveries') or [] if str(x['id']) == str(iid)), None)

    def livery_pick_one(self, livery_id):
        """Show that livery over the list (its card), the list as it is."""
        lv = self._livery_of(livery_id)
        t = getattr(self, '_livery_tile', None)
        if lv is None or t is None or not t.frame.winfo_exists():
            return
        self.livery_pick = lv['id']
        self._livery_tiles = {lv['id']: t}
        self._livery_fill(t, lv)
        tree = getattr(self, '_livery_tree', None)
        if tree is not None and tree.exists(str(lv['id'])) and tuple(tree.selection()) != (str(lv['id']),):
            tree.selection_set(str(lv['id']))

    def _livery_row_picked(self):
        sel = self._livery_tree.selection()
        if sel and self.livery_pick is not None and sel[0] != str(self.livery_pick):
            self.livery_pick_one(sel[0])

    def _livery_row_go(self, e=None):
        """A double click (or Enter): INSTALL it (or DOWNLOAD: its page), never REMOVE."""
        t = self._livery_tree
        iid = t.identify_row(e.y) if e is not None and e.type == tk.EventType.ButtonPress else (t.selection() or [None])[0]
        lv = self._livery_of(iid)
        if lv is None:
            return
        self.livery_pick_one(iid)
        st = liveries.status(lv)
        if st == 'install':
            self.livery_install(lv)
        elif st == 'page':
            self.livery_page(lv)

    _livery_frac = None            # livery id -> how far (0..1; None: not known)
    _livery_cancel = None          # livery id -> threading.Event: its download stopped

    def livery_cancel(self, lv):
        ev = (self._livery_cancel or {}).get(lv['id'])
        if ev is not None:
            ev.set()

    def _livery_say(self, livery_id, text, frac=None):
        self._livery_frac = dict(self._livery_frac or {}, **{str(livery_id): frac})
        if self._livery_busy is None:
            self._livery_busy = {}
        if text:
            self._livery_busy[livery_id] = text
        else:
            self._livery_busy.pop(livery_id, None)
        self._livery_redraw(livery_id)

    def livery_open_folder(self):
        try:
            liveries.open_folder()
        except OSError as e:
            messagebox.showwarning('ACR Daily', _("Couldn't open the liveries folder: %s") % e)

    def livery_page(self, lv):
        """A link to a page (Overtake.gg, MEGA...): the browser, through the website (counted as a download)."""
        if lv.get('go'):
            webbrowser.open(lv['go'])
            lv['clicks'] = (lv.get('clicks') or 0) + 1
            self._livery_redraw(lv['id'])

    def livery_install(self, lv):
        ui = _c().ui
        last = [-1]
        cars = (self.liveries_data or {}).get('cars') or []
        game = self._community_game

        def progress(done, total):
            pct = 100 * done // total if total else done >> 22
            if pct != last[0]:
                last[0] = pct
                ui(self.root, self._livery_say, lv['id'], _('Downloading %s of %s…') % (
                    liveries.size_text(done), liveries.size_text(total)) if total else _('Downloading %s…')
                    % liveries.size_text(done), done / total if total else None)

        def go():
            try:
                path = liveries.download(lv, progress=progress, cancel=cancel_ev.is_set)
                ui(self.root, self._livery_say, lv['id'], _('Unzipping…'))
                made = liveries.install(lv, path, cars, game=game)
                ui(self.root, self._livery_done, lv, made, None)
            except liveries.LiveryError as e:
                ui(self.root, self._livery_done, lv, [], e)
            except Exception as e:                     # (anything else: said; nothing half done is left as ours)
                ui(self.root, self._livery_done, lv, [], liveries.LiveryError('files', str(e)))
        if self._livery_cancel is None:
            self._livery_cancel = {}
        cancel_ev = self._livery_cancel[lv['id']] = _Event()
        self._livery_say(lv['id'], _('Starting…'))
        threading.Thread(target=go, daemon=True).start()

    def _livery_done(self, lv, made, e):
        self._livery_say(lv['id'], None)
        stopped = (self._livery_cancel or {}).pop(lv['id'], None)
        if e is not None and stopped is not None and stopped.is_set():
            self._dl_ended('livery', lv['id'])           # (CANCEL: nothing to say)
            return
        name = lv.get('title', '')
        if self._dl_ended('livery', lv['id'], e):
            if e is None and getattr(self, 'ingame_app', None) is not None and community.game_running():
                self.ingame_app.cmd = {'n': self.ingame_app.cmd['n'] + 1, 'do': 'liveries'}     # (the game reads them again)
            return
        if e is None:
            lv['clicks'] = (lv.get('clicks') or 0) + 1
            self._livery_redraw(lv['id'])
            ig = getattr(self, 'ingame_app', None)
            if ig is not None and community.game_running():
                # (0.2: the game reads its liveries again at once, no restart: drive.lua rescan_liveries, 21 Nov 2026)
                ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'liveries'}
                messagebox.showinfo('ACR Daily', _('%s is ready: pick it on DRIVE, or in the garage.') % name)
                return
            where = '\n'.join('   ' + '\\'.join(p.replace('/', '\\').split('\\')[-2:]) for p in made)
            messagebox.showinfo('ACR Daily', _('%s is in your game:') % name + '\n%s\n\n%s' % (
                where, _('Restart Assetto Corsa Rally: it reads new liveries when it starts.') if community.game_running()
                else _('Start the game: pick the %s, it is among its liveries.') % (lv.get('carName') or _('car'))))
        elif e.kind == 'page':
            if messagebox.askyesno('ACR Daily', _("%s's link doesn't give the zip itself (%s).\n\nOpen it in your browser?")
                                   % (name, e.detail or _('a download page'))):
                webbrowser.open(lv.get('go') or self.api.site + '/liveries')
        elif e.kind == 'full':
            messagebox.showinfo('ACR Daily', _("Couldn't install %s: %s.") % (name, cpu.CANT_RUN.rstrip('.') if cpu.cant_run(e.detail)
                                                                             else e.detail))
        elif e.kind == 'unpack':                       # (a .rar this Windows can't read: its page, by hand)
            if messagebox.askyesno('ACR Daily', _("%s comes as a .rar or .7z file, and Windows on this PC can't unpack it "
                                                  '(%s).\n\nOpen its page to download it by hand?') % (name, e.detail)):
                webbrowser.open(lv.get('go') or lv.get('link') or self.api.site + '/liveries')
        else:
            messagebox.showwarning('ACR Daily', _("Couldn't install %s: %s") % (name, e))

    def livery_remove(self, lv):
        if not messagebox.askyesno('ACR Daily', _('Take %s out of the game?') % lv.get('title', '')):
            return
        try:
            liveries.uninstall(lv['id'])
        except OSError as e:
            messagebox.showwarning('ACR Daily', _("Couldn't take it out: %s") % e)
        self._livery_redraw(lv['id'])

    # -------------------------------------------------------------- a driver's mod (drivermods.py)
    def _mod_changed(self, it):
        """The file at its link isn't the approved one any more: the admin told (signed in; nothing said if it can't be)."""
        n = (it.get('mod') or {}).get('id')
        if n and not it['mod'].get('test'):                  # (my own, before it is up: nobody else has it)
            threading.Thread(target=lambda: self._quietly(self.api.mod_flag, n, 'changed'), daemon=True).start()

    @staticmethod
    def _quietly(fn, *a):
        try:
            fn(*a)
        except Exception:
            pass

    def mod_page(self, it):
        """Its card on the website's MODS page: what drivers say of it, a rally on it, a problem with it reported. One of mine that
        isn't up yet: where it stands, there, to change or delete."""
        mod = it.get('mod') or {}
        webbrowser.open('%s/mods#%s' % (self.api.site, 'mine' if mod.get('test') else 'm%d' % int(mod.get('id') or 0)))

    # ---- stars (stars.py): a stage's or car's, whoever made it
    def rating(self, ident):
        """{'votes', 'stars', 'mine'} of an item, or {}."""
        got = (self.community_data or {}).get('ratings')
        if got is not None:
            return got.get(str(ident)) or {}
        # (a server that doesn't send them yet: the drivers' mods only)
        it = next((x for cat in ITEM_CATS for x in self._items(cat) if str(x['id']) == str(ident)), None) or {}
        return {k: it['mod'][k] for k in ('votes', 'stars', 'mine') if k in it['mod']} if it.get('mod') else {}

    def _give(self, ask, keep, said):
        """A vote sent, in a thread: keep(its answer), or said(why it couldn't be) where the stars are."""
        ui = _c().ui
        if not (self.s or {}).get('token'):
            said(_('Sign in to rate it'))
            return

        def go():
            try:
                r = ask()
            except Exception as e:
                ui(self.root, said, _('Sign in to rate it') if getattr(e, 'code', None) == 401 else str(e))
                return
            ui(self.root, keep, r)
        threading.Thread(target=go, daemon=True).start()

    def item_rate(self, ident, n, said=lambda _w: None):
        """n stars for an item; the page shows them as it is drawn next."""
        it = next((x for cat in ITEM_CATS for x in self._items(cat) if str(x['id']) == str(ident)), None) or {}

        def keep(r):
            if self.community_data is not None:
                self.community_data.setdefault('ratings', {})[str(ident)] = {
                    'votes': r.get('votes', 0), 'stars': r.get('stars', 0), 'mine': r.get('mine', n)}
            self._community_redraw(ident)
        self._give(lambda: self.api.mod_vote(it['mod']['id'], n) if it.get('mod') else self.api.rate(str(ident), n), keep, said)

    def livery_rate(self, lv):
        """RATE: 1 to 5 stars from a menu at the mouse (signed in; never one's own)."""
        self._stars_menu(lambda n: self.livery_vote(lv, n))

    def _stars_menu(self, vote):
        m = tk.Menu(self.root, tearoff=0)
        for n in (5, 4, 3, 2, 1):
            m.add_command(label='%s%s   %d' % ('★' * n, '☆' * (5 - n), n), command=lambda n=n: vote(n))
        try:
            m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            m.grab_release()

    def livery_vote(self, lv, stars, said=None):
        def keep(r):
            lv.update(votes=r.get('votes', lv.get('votes')), stars=r.get('stars', lv.get('stars')), mine=r.get('mine', stars))
            self._livery_redraw(lv['id'])
        self._give(lambda: self.api.livery_vote(lv['id'], stars), keep, said or (
            lambda why: messagebox.showinfo('ACR Daily', _("Couldn't rate it: %s.") % why)))
