"""The app's HOME, mixed into App (app.py) like the pages beside it (settingsui.py, profileui.py): where the app opens,
as RaceRoom's DRIVE screen, a photo tile for each part of ACR Daily, two big ones over four:

    [ DAILIES                        ]  [ TIME TRIAL                     ]
    [ LEAGUES      ]  [ 1V1          ]  [ CUPS         ]  [ COMMUNITY    ]

(with live rallies, liverally.ON: three big ones, DAILIES, TIME TRIAL and LIVE, over the four)

Each tile its photo (photos.py), its name big at the bottom, what it is under it, what is on now (today's stages, the
week's, a challenge to answer, a cup open for entries...) and a badge when something wants the driver (RaceRoom's red
FREE); a click goes there. The tiles are drawn again every few seconds while HOME is open (what they say changes).
"""
import time
import tkinter as tk

from . import liverally, tiles
from .i18n import _

REDRAW_S = 5
# (the user, 18 Dec 2026: the window "as consistent to the ingame menu as possible": the in-game HOME's tiles, ig_home.py,
# EVENTS and MULTIPLAYER over CAREER, ONLINE RALLIES, WATCH and the SCHOOL; no COMMUNITY, the launcher has it)
COLS = 4                       # (the grid: the big tiles 2 columns each, the small ones 1)
PLACES = (('events', 0, 0, 2), ('live', 0, 2, 2), ('career', 1, 0, 1), ('comp', 1, 1, 1), ('watch', 1, 2, 1),
          ('practice', 1, 3, 1))
if not liverally.ON:           # (no MULTIPLAYER: EVENTS the whole width)
    PLACES = (('events', 0, 0, COLS),) + PLACES[2:]
BIG = ('events', 'live')
IG_KEYS = ('events', 'live', 'career', 'comp', 'watch', 'practice')   # (their words: the in-game HOME's, ig_home.spec)


def _c():
    """The palette and helpers of app.py (imported late: app.py imports this module)."""
    from . import app
    return app


class HomeUI:
    # what an App has before anything sets its own (the tests build bare ones: App.__new__)
    home_view = False
    home_box = None
    _home_hid = ()
    _home_drawn = 0.0

    def open_home(self):
        self.toggle_home_view(True)

    def toggle_home_view(self, on=None):
        on = (not self.home_view) if on is None else on
        if on == self.home_view:
            return
        if not on:
            self._home_leave()
            self._pack_view(self._view_box())
            self._render_strip()
            return
        self._pages_leave()                          # (the inbox, the settings or the driver page give way)
        self.home_view = True
        self._home_hid = self._page_show(self.home_box)
        side = getattr(self, '_side', None)          # (the whole width, as RaceRoom's DRIVE: no driver's panel)
        if side is not None and side.winfo_manager():
            side.pack_forget()
        self._mark_tabs()
        self._render_home()

    def _home_leave(self):
        if not self.home_view:
            return
        self.home_view = False
        self._page_hide(self.home_box, self._home_hid)
        self._home_hid = ()
        if getattr(self, '_side', None) is not None:  # (the driver's panel back: on the left, or across the top)
            self._pack_side()
        self._mark_tabs()

    def _build_home_box(self):
        """The tiles: two big ones over four, as tall as the view has room for (_home_sized)."""
        c = _c()
        self.home_box = box = tk.Frame(getattr(self, '_main', self.root), bg=c.BG)
        for col in range(COLS):
            box.columnconfigure(col, weight=1, uniform='home')
        box.rowconfigure(0, weight=3)
        box.rowconfigure(1, weight=2)
        self._home_tiles = {}
        for key, row, col, span in PLACES:
            t = tiles.Tile(box, on_click=lambda k=key: self.nav(k), restyle=self._btn_style)
            t.frame.grid(row=row, column=col, columnspan=span, sticky='nsew',
                         padx=(20 if col == 0 else 5, 20 if col + span == COLS else 5), pady=(0, 10))
            self._home_tiles[key] = t
        box.bind('<Configure>', lambda e: self._home_sized())
        vs = getattr(self, '_view_scroll', None)
        if vs is not None:
            vs.cv.bind('<Configure>', lambda e: self._home_sized(), add='+')

    def _home_sized(self, h=None):
        """The big tiles 3/5 of the view's height, the small ones the rest: the height the window has for it (not the
        box's own, which grows with them once the view scrolls)."""
        if h is None:
            h = self._view_room_h() if hasattr(self, '_view_room_h') else self.home_box.winfo_height()
        if h < 50 or self._home_covered():
            return
        big, small = round((h - 32) * 0.58), round((h - 32) * 0.42)   # (less the rows' gaps, borders, the view's end)
        for key, t in self._home_tiles.items():
            want = big if key in BIG else small
            if t.min_h != want:
                t.min_h = want
                if t.spec is not None:
                    t.render(t.spec, t._w or None)

    def _home_covered(self):
        """The launcher over all of the window: HOME's pictures are drawn once it is put away (launcher.hide), not at each new size of
        the launcher's and every few seconds for nobody (half of the app's start, 30 Dec 2026)."""
        lc = getattr(self, 'launcher', None)
        on = getattr(self, 'start_hidden', False) if lc is None else getattr(lc, 'on', False)
        return on is True

    def _render_home(self):
        if self.home_box is None or not self.home_view or self._home_covered():
            return
        self._home_drawn = time.monotonic()
        for key, t in self._home_tiles.items():
            t.render(self._home_tile_spec(key) if key in IG_KEYS else self._home_spec(key))

    def _home_tick(self):
        """(from the app's tick) While HOME is open: its tiles again every REDRAW_S seconds."""
        if self.home_view and time.monotonic() - self._home_drawn >= REDRAW_S:
            self._render_home()

    def _home_tile_spec(self, key):
        """A HOME tile of the window: the in-game HOME's (ig_home.spec), drawn as the window's tiles are."""
        from types import SimpleNamespace
        from . import ig_home
        ig = getattr(self, 'ingame_app', None)
        if getattr(ig, 'app', None) is not self:
            ig = SimpleNamespace(app=self)            # (its words need the window only)
        s = ig_home.spec(ig, key)
        big = key in BIG
        badge = s.get('badge')
        if badge and badge[1] and not str(badge[1]).startswith('#'):
            badge = (badge[0], '#' + str(badge[1])[:6])        # (the game's colours: hex without its #)
        return dict(s, bottom=True, button=False, badge=badge, sizes=(34, 30, 26) if big else (24, 21, 18),
                    lines=[(t, kind) for t, kind in (s.get('lines') or [])])

    def _home_spec(self, key):
        """What a tile says: its name, what it is, what is on now, and its badge."""
        c = _c()
        if key == 'daily':
            names = ['SS%s %s' % (s, c.stage_name(d['ch'])) for s, d in sorted(self.dailies.items())]
            ch = self.challenge or {}
            left = int((ch.get('endsAt') or 0) / 1000 - time.time())
            from .i18n import time_left
            badge = (_('CLOSES IN %s') % time_left(left), c.ACC) if left > 0 else None
            return {'photo': 'dailies', 'bottom': True, 'badge': badge, 'title': _('DAILIES'), 'sizes': (34, 30, 26),
                    'lines': [(_('Two stages a day · random cars · one official run') if c.COMMIT_REQUIRED else
                               _('Two stages a day · random cars · your first run counts'), 'sub'),
                              ('   ·   '.join(names) or _('Loading today\'s stages…'), 'info')], 'button': False}
        if key == 'tt':
            info = getattr(self, 'tt_info', None) or {}
            from .ttui import listed
            names = ['TT%s %s' % (s, c.stage_name(t['ch'])) for s, t in sorted(listed(getattr(self, 'tt', None)).items())]
            entered = any(((t.get('ch') or {}).get('me') or {}).get('entered') for t in listed(getattr(self, 'tt', None)).values())
            badge = (_('ENTERED'), c.GOOD) if entered else (_('NEW WEEK'), '#BF5AF2') if names else None
            return {'photo': 'tt', 'bottom': True, 'badge': badge, 'title': _('TIME TRIAL'), 'sizes': (34, 30, 26),
                    'lines': [(_('Two stages all week · unlimited runs · best time counts'), 'sub'),
                              ('   ·   '.join(names) or (_('No time trial this week') if info.get('on') is False else _('Loading the week…')),
                               'info')], 'button': False}
        if key == 'live':                            # live rallies (liverallyui.py)
            return self._lr_home_spec()
        if key == 'league':
            evs = [e for e in self.league_events if e.get('kind') in (None, 'league', 'event') and e.get('status') == 'open']
            badge = (_('%d OPEN') % len(evs), '#1F6FD6') if evs else None
            return {'photo': 'leagues', 'bottom': True, 'badge': badge, 'title': _('RALLIES'), 'sizes': (24, 21, 18),
                    'lines': [(_('Player-created rallies and championships'), 'sub')], 'button': False}
        if key == 'h2h':
            incoming = len((getattr(self, 'h2h_data', None) or {}).get('incoming') or [])
            mine = [e for e in self.league_events if e.get('kind') == 'h2h' and e.get('status') == 'open']
            badge = (_('%d TO ANSWER') % incoming, c.ACC) if incoming else (_('%d TO DRIVE') % len(mine), '#C46A12') if mine else None
            return {'photo': 'h2h', 'bottom': True, 'badge': badge, 'title': '1V1', 'sizes': (24, 21, 18),
                    'lines': [(_('Head-to-head matches with optional credit stakes'), 'sub')], 'button': False}
        if key == 'community':
            from . import community
            items = [it for cat in (getattr(self, 'community_data', None) or {}).get('categories', [])
                     for it in cat.get('items', []) if it.get('install') != 'export']   # (made on the PC: not "new")
            new = [it for it in items if community.status(it, (getattr(self, '_community_man', None) or {}).get(it['id']),
                                                          getattr(self, '_community_game', None),
                                                          packs=getattr(self, '_community_packs', None)) == 'install']
            badge = (_('%d NEW') % len(new), '#30D158') if new else None
            return {'photo': 'community', 'bottom': True, 'badge': badge, 'title': _('COMMUNITY'), 'sizes': (24, 21, 18),
                    'lines': [(_('Tracks, cars and liveries to install'), 'sub')], 'button': False}
        cups = getattr(self, 'cups_data', None) or {}
        open_ = [x for x in cups.get('open') or [] if (x.get('entrants') or 0) < (x.get('size') or 0)]
        mine = [e for e in self.league_events if e.get('kind') == 'cup' and e.get('status') == 'open']
        badge = (_('YOUR MATCH'), c.ACC) if mine else (_('OPEN FOR ENTRIES'), '#A88A00') if open_ else None
        return {'photo': 'cups', 'bottom': True, 'badge': badge, 'title': _('CUPS'), 'sizes': (24, 21, 18),
                'lines': [(_('1V1 knockout tournaments'), 'sub')], 'button': False}
