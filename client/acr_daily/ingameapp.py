"""ACR DAILY inside the game (0.2, a private build for now): the app's pages drawn by the game itself.

The app stays the brain (the server, the game's save, the timing, the judge); the game draws its pages. In the game's
main menu, MULTIPLAYER gets an ACR DAILY tile (the game's own tile); clicking it puts the game's menu away and shows
these pages in its place (mod/ACRDailyGhosts/Scripts/appui.lua). Esc or BACK TO THE GAME brings the game's menu back.

What the pages show goes to the mod as a tree of boxes, words, pictures and buttons (ingamekit.py makes them), in
%APPDATA%\\ACR Daily\\ingame-app.txt:

    ACRAPP 1 <seq> <rev>       seq: each write (the app is alive while it changes, at least every ALIVE_S)
    <json>                     rev: what the pages say: the mod draws them again only for a new one
    end <seq>

and what was done there comes back in ingame-app-events.txt: "ACRAPP <session>.<n> <what> [<id> [<words>]]" (open,
close, click <id>, text <id> <words>).

Each tab is a module, ig_<tab>.py (PAGES; ingamekit.py says what one has). A page is made from the app's own state and
its buttons call the app's own methods, as its window does: the same data, the same actions. Whatever the app would ask
or say in a window while the pages are on screen in the game is asked there instead (questions()): its window would sit
unseen behind the game. A question asked during a click shows in the game with YES / NO; YES does the click again with
that question answered yes (and a question that wants words, simpledialog.askstring, gets a box to type them in).
"""
import hashlib
import importlib
import json
import os
import time
import tkinter.messagebox as tk_messagebox

from . import liverally, photos, saveslot, settings
from .i18n import _
from . import ingamekit
from .ingamekit import (ACC, BG, FG2, LINE2, MUTED, PANEL, PANEL2, PICS_DIR, SOFT, WHITE, box, btn, col, count_chip, edit,
                        empty, kicker, primary, quiet, row, rule, scroll, size, sp, stack, txt)

try:
    from PIL import Image
except ImportError:                     # (an app built without Pillow: no pictures in the game)
    Image = None

FILE = 'ingame-app.txt'
EVENTS_FILE = 'ingame-app-events.txt'
ALIVE_S = 1.0                           # written at least this often: the mod takes the app for gone after 4 s
TICK_MS = 100
FLASH_S = 2.0                           # InGameApp.flash: how long it stays
NAV_MS = 30                             # the wheel / pad looked at this often while the pages are on screen
KEY_LATER_MS = 60                       # a wheel's arrow sent as a key this long after its press (appui.lua focus_guard)
STATUS_S = 15.0                         # the app's status line shown over the pages this long after it changed
QUIZ_W, QUIZ_TOP = 860, 150             # the post-race interview over the stage: its width, its top off the screen's
                                        # (top left, under the timer, where the comment card was: the user, 2 Dec 2026,
                                        # "make post race interview window on the left as before, not on the right")

# the app's own nav (tabsui.NAV: RANKED in the builds that have it), then its icons as words
# (the user, 22 Nov 2026: EVENTS (the dailies and the time trials, two sub-tabs: ig_events.py), RANKED, ONLINE RALLIES
# (championships, 1V1s, cups), WATCH (everyone on a stage now); no COMMUNITY
# since 17 Dec 2026: the app's DOWNLOADS only, downloads.py)
# (17 Dec 2026, the user: CAREER "coming soon", a new PRACTICE with two tiles, LICENCES and the SCHOOL: PRACTICE in
# CAREER's place; 22 Dec 2026, the user: CAREER a tile on HOME, ROAD TO PRO and LICENCES in it; PRACTICE's tab the SCHOOL;
# later that day: "Add a career tab on top of the menu as well!")
# (27 Dec 2026, the user: STORY, a mode of its own with "its own tile and header at the top": ig_story.py)
TABS = (('home', _('HOME')), ('events', _('EVENTS'))) + (
    (('live', _('MULTIPLAYER')),) if liverally.ON else ()) + (
    ('story', _('STORY')), ('career', _('CAREER')), ('comp', _('ONLINE RALLIES')), ('practice', _('SCHOOL')), ('watch', _('WATCH')),
    ('inbox', _('INBOX')), ('profile', _('PROFILE')), ('settings', _('SETTINGS')))
# each tab's page (ig_<name>.py); 'daily' and 'tt' are EVENTS' sub-tabs, each its own page still
PAGES = {'home': 'ig_home', 'events': 'ig_events', 'daily': 'ig_daily', 'tt': 'ig_tt', 'copilot': 'ig_copilot', 'casual': 'ig_casual', 'party': 'ig_party',
         'live': 'ig_ranked', 'comp': 'ig_comp', 'watch': 'ig_watchlist', 'interviews': 'ig_interviews',
         'watchtabs': 'ig_watchtabs', 'inbox': 'ig_inbox',
         'profile': 'ig_profile', 'settings': 'ig_settings', 'replay': 'ig_replay',
         'prep': 'ig_prep', 'career': 'ig_career', 'practice': 'ig_practice', 'story': 'ig_story'}   # (prep: DRIVE's set-up screen, no tab)
EVENT_SUBS = ('daily', 'tt', 'copilot')
# WATCH's sub-tabs (the user, 4 Dec 2026: "Inside Watch you can have three tabs. One is LIVE. Next is REPLAY (instead of
# having 2 separate pages). The third one can be interviews"): ig_watchtabs.py; 'watch' itself is LIVE's page
WATCH_SUBS = ('watch', 'replay', 'interviews')
FIRST_TAB = 'home'                      # (where ACR DAILY opens, as the app's window: HOME)


# the tile's picture: ACR DAILY's banner (photos/banner.webp, 1640 x 624), cut to the tile (532 x 175, drawn from twice
# that for sharpness). The game's label bar covers the tile from 55 % down: the logo's top and the headline ("YOUR DAILY
# COMPETITIVE PORTAL") sit above it. (left, top, bottom) in the banner; the width follows from the shape.
TILE_W, TILE_H = 532, 175
BANNER_CUT = (107, 150, 611)


def tile_picture():
    """-> the tile's picture (a PNG, made once), or None."""
    if Image is None:
        return None
    out_dir = os.path.join(settings.DIR, PICS_DIR)
    out = os.path.join(out_dir, 'tile-banner-%dx%d-%d-%d-%d.png' % ((TILE_W * 2, TILE_H * 2) + BANNER_CUT))
    if os.path.exists(out):
        return out
    try:
        im = Image.open(os.path.join(photos.DIR, 'banner.webp')).convert('RGB')
        x0, y0, y1 = BANNER_CUT
        w = round((y1 - y0) * TILE_W / TILE_H)
        x0 = max(0, min(x0, im.width - w))
        im = im.crop((x0, y0, x0 + w, y1)).resize((TILE_W * 2, TILE_H * 2), Image.LANCZOS)
        os.makedirs(out_dir, exist_ok=True)
        im.save(out + '.tmp', 'PNG')
        os.replace(out + '.tmp', out)
        return out
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------------- a game pad's B (back)
_xinput = None
PAD_B = 0x2000


def pad_b_pressed(holder):
    """B on any game pad pressed since the last look (XInput; the game's UI moves and presses with the pad itself, but
    its B would go to the game's own menu): -> True once per press. holder keeps whether it was held (_pad_b)."""
    global _xinput
    import ctypes
    if _xinput is None:
        _xinput = False
        for dll in ('xinput1_4', 'xinput1_3', 'xinput9_1_0'):
            try:
                _xinput = getattr(ctypes.windll, dll).XInputGetState
                break
            except (OSError, AttributeError):
                continue
    if not _xinput:
        return False

    class State(ctypes.Structure):
        _fields_ = [('packet', ctypes.c_uint32), ('buttons', ctypes.c_uint16), ('lt', ctypes.c_ubyte),
                    ('rt', ctypes.c_ubyte), ('lx', ctypes.c_short), ('ly', ctypes.c_short), ('rx', ctypes.c_short),
                    ('ry', ctypes.c_short)]
    held = False
    for i in range(4):
        st = State()
        if _xinput(i, ctypes.byref(st)) == 0 and st.buttons & PAD_B:
            held = True
    was, holder._pad_b = holder._pad_b, held
    return held and not was


# ---------------------------------------------------------------------- the files
HEAD_ROOM = 1400                        # (the header's 1840 less the logo, the X and a long driver name)


def head_size(labels):
    """The size of the header's tabs: 17, a little smaller in a language whose words would run into the driver's name."""
    for sz in (17, 16, 15, 14):
        if sum(ingamekit.ems(x) * sz + len(x) * sz * 0.08 + 30 for x in labels) <= HEAD_ROOM:
            break
    return sz


def gone_words():
    """What the mod says over a stage once the app has gone (closed or crashed: appui.lua GONE), sent while it runs. By
    where the run is: before the start, on the clock (a run the app didn't see start is never taken: judge.py), or past
    the finish line with the app there (the run waits on disk: waiting.py)."""
    return {'title': _('ACR DAILY IS CLOSED'),
            'start': _("Open it again before you start, or your run won't count."),
            'run': _("This run isn't being timed. Open ACR Daily again before your next start."),
            'finish': _('Open it again so your time can be sent.')}


class Writer:
    """ingame-app.txt, kept open and overwritten in place (opening a changed file costs the game ms: ghostui.open_kept),
    cut to what was just written."""

    def __init__(self, path, opener=None):
        self.path = path
        self.opener = opener
        self.fh = None
        self.seq = 0
        self.rev = None
        self.size = 0
        self.last_t = -1e9

    def write(self, body, now=None):
        """body: the JSON text. Written when it changed, or ALIVE_S after the last write. -> whether it was."""
        now = time.monotonic() if now is None else now
        rev = hashlib.md5(body.encode('utf-8')).hexdigest()[:12]
        if rev == self.rev and now - self.last_t < ALIVE_S:
            return False
        self.seq += 1
        data = ('ACRAPP 1 %d %s\n%s\nend %d\n' % (self.seq, rev, body, self.seq)).encode('utf-8')
        if self.fh is None:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.fh = self.opener(self.path) if self.opener else open(self.path, 'w+b')
        # (cut to its length: the mod reads the whole file every few frames on the game's thread, and a file only ever
        # padded kept the length of the biggest page ever sent, 218 KB read 8 times a second during a stage whose
        # update is 6 KB, measured 19 Dec 2026. A read between the write and the cut still stops at its "end <seq>")
        self.fh.seek(0)
        self.fh.write(data)
        self.fh.truncate()
        self.fh.flush()
        self.size = len(data)
        self.rev, self.last_t = rev, now
        return True

    def close(self):
        if self.fh is not None:
            try:
                self.fh.close()
            except OSError:
                pass
        self.fh = None


class Events:
    """ingame-app-events.txt as the mod writes it: its last events, oldest first, one a line, "ACRAPP <session>.<n>
    <what> [<rest>]", ended by a line "end <session>.<n>" (a read in the middle of a write is skipped). poll() -> the
    events since the last look, in order, [(what, rest)]; the first look only notes where the file is (what it says
    was for an earlier opening)."""

    def __init__(self, path, opener=None):
        self.path = path
        self.opener = opener
        self.fh = None
        self.last = None             # (session, n) of the last event taken
        self.before = []             # [(what, rest)]: what the first look found, not told as news

    def poll(self):
        try:
            if self.fh is None:
                self.fh = self.opener(self.path) if self.opener else open(self.path, 'rb')
            self.fh.seek(0)
            raw = self.fh.read(65536)
        except (OSError, ValueError):
            self.close()
            if self.last is None:
                self.last = ('', 0)
            return []
        text = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw
        lines = text.split('\n')
        events, end = [], None
        for line in lines:
            line = line.rstrip()
            if line.startswith('end '):
                end = line[4:].strip()
                break
            parts = line.split(' ', 3)
            if len(parts) >= 3 and parts[0] == 'ACRAPP' and '.' in parts[1]:
                session, _sep, n = parts[1].partition('.')
                if n.isdigit():
                    events.append(((session, int(n)), parts[2], parts[3] if len(parts) > 3 else ''))
        if not events or end != '%s.%d' % events[-1][0]:
            return []                                  # (half written, or nothing: the next look)
        if self.last is None:
            self.last = events[-1][0]
            self.before = [(what, rest) for _k, what, rest in events]
            return []
        session, n = self.last
        new = [e for e in events if e[0][0] != session or e[0][1] > n]
        if new and new[-1][0][0] != session:           # (the mod made again: a new session's events are all new)
            new = [e for e in events if e[0][0] == new[-1][0][0]]
        self.last = events[-1][0]
        return [(what, rest) for _k, what, rest in new]

    def close(self):
        if self.fh is not None:
            try:
                self.fh.close()
            except OSError:
                pass
        self.fh = None


# ---------------------------------------------------------------------- the pages
class InGameApp:
    """The app's pages in the game: tick() (on the app's Tk loop, TICK_MS apart) writes them and does what was
    clicked."""

    def __init__(self, app, opener=None, reader=None):
        self.app = app
        self.writer = Writer(os.path.join(settings.DIR, FILE), opener)
        self.events = Events(os.path.join(settings.DIR, EVENTS_FILE), reader)
        self.tab = FIRST_TAB
        self.shown = False           # the pages on screen in the game (the mod says: open / close)
        self.dialog = None           # {'title', 'lines', 'go': (label, fn), 'cancel', 'field': hint} or None
        self.ask_open = False        # the app asks the mod to show its pages (a notice to read)
        self._mem = {}               # each page's own state (ig_*.py: mem(tab))
        self.moves = False           # does the mod in the game play a page's movements (its word as the pages open)
        self._mods = {}              # tab -> its module, or None (not made yet)
        self._running = None         # the click being done (a question asked meanwhile can do it again: questions())
        self._agreed = {}            # the questions answered for the click being done again: (title, words) -> answer
        self._dialog_words = ''      # what's typed in a question that wants words
        self._card_id, self._card_words = None, ''   # the card up on the pages (card_bar) and its box's words
        self._patched = False
        self.cmd = {'n': 0, 'do': None}   # a command to the mod, done once each (n): 'close'
        self._status_words, self._status_at = None, -1e9   # the status line: its words and since when (status())
        self.focus = ''              # the button the keyboard / wheel / pad is on (the mod says: across())
        self.prep = None             # DRIVE's set-up screen on, over the tab ({'kind', 'key'}: ig_prep.py)
        self._last_page = None      # the page last sent to the mod (across())
        self._pad_b = False          # B on a game pad held at the last look
        from .ingamedrive import Drives
        self.drives = Drives()       # DRIVE done in the running game (ingamedrive.py): its answers
        self.nav = None              # the game's menu buttons on the wheel / pad (ingamenav.py), once the pages show
        self._front_at, self._front = -1e9, False
        self._stage_n, self._was_on_stage, self._down_since = 0, False, None   # (_dialog_upkeep)
        if getattr(app, 'copilot', None) is None:    # COPILOT, the daily for two (copilot.py, ig_copilot.py)
            from .copilot import Copilot
            app.copilot = Copilot(app)
        if getattr(app, 'casual', None) is None:     # CASUAL, up to four (casual.py, ig_casual.py)
            from .casual import Casual
            app.casual = Casual(app)
        if getattr(app, 'party', None) is None:      # PARTY, hotseat (party.py, ig_party.py)
            from .party import Party
            app.party = Party(app)
        if getattr(app, 'licences', None) is None:   # CAREER > LICENCES (licences.py, ig_career.py)
            from .licences import Licences
            app.licences = Licences(app)
        if getattr(app, 'career', None) is None:     # CAREER: seasons, money, garage (career.py, ig_careerpages.py)
            from .career import Career
            app.career = Career(app)
        if getattr(app, 'story', None) is None:      # STORY: DON'T STOP (story.py, ig_story.py)
            from .story import Story
            app.story = Story(app)
        try:                                         # PRACTICE > SCHOOL (school.py, ig_practice.py)
            from . import school
            sc = school.of(app)
            if getattr(app, 'roam', None) is None:   # its FREE ROAM: activities, CAT AND MOUSE, proximity chat / voice
                from .catmouse import CatMouse
                from .roam import Roam
                from .roamtalk import RoamTalk
                app.roam = Roam(app, game=sc.game())
                app.roamtalk = RoamTalk(app)
                app.catmouse = CatMouse(app, app.roamtalk, app.roam)
        except Exception:
            pass

    # ---- what a page has to hand
    def mem(self, tab):
        """A page's own state (a sub-tab picked, a draft...): kept while the app runs."""
        return self._mem.setdefault(tab, {})

    def ask(self, title, lines, go_label, fn, cancel=None, safe=False, expires_s=None):
        """A question over the page: go_label does fn. safe: the keyboard / wheel starts on CANCEL, not on go_label (a
        question that closes the game: one Enter or wheel press meant for something else never does it); expires_s:
        dropped after that long unanswered. Any question that does something goes once the game has been on a stage
        since it was asked, or has been closed (_dialog_upkeep)."""
        self.dialog = {'title': title, 'lines': [str(x) for x in lines], 'go': (go_label, fn),
                       'cancel': cancel or _('CANCEL'), 'safe': bool(safe), 'stage_n': self._stage_n,
                       'until': (time.monotonic() + expires_s) if expires_s else None}

    STALE_DOWN_S = 5.0               # the game gone this long: a question that does something is dropped

    def _dialog_upkeep(self, now=None):
        """A question that does something, left unanswered, never outlives what it was about: dropped (with the pages'
        call to open for it) once the game has been on a stage since it was asked, has been closed (or crashed) a while,
        or its time is up. (24 Nov 2026: a DRIVE that failed asked RESTART THE GAME, its button focused; the question
        waited through the stage and came up on the next main menu, where the Enter / wheel press meant for the game's
        menu restarted the game into the same daily: "clicking main menu, a user ended up on the same daily".)"""
        now = time.monotonic() if now is None else now
        on_stage = self._on_a_stage()
        if on_stage and not self._was_on_stage:
            self._stage_n += 1
        self._was_on_stage = on_stage
        up = self.game_up()
        if up:
            self._down_since = None
        elif self._down_since is None:
            self._down_since = now
        d = self.dialog
        if not d or not d.get('go'):
            return
        gone = self._down_since is not None and now - self._down_since > self.STALE_DOWN_S
        if d.get('stage_n', self._stage_n) != self._stage_n or gone or (d.get('until') and now > d['until']):
            self.dialog = None
            self.ask_open = False

    def say(self, title, lines):
        self.dialog = {'title': title, 'lines': [str(x) for x in lines], 'cancel': _('OK')}

    def note(self, words):
        """A line on the status line under the header, for STATUS_S (as the app's own status line)."""
        try:
            self.app.sub_l.configure(text=words)
        except Exception:
            return
        self._status_words = None                # (fresh again, the same words as before too)

    def browser(self):
        """A page just opened in the browser: said, since the browser opens behind the game (22 Nov 2026)."""
        self.note(_('Opened in your browser.'))

    def game_up(self):
        """The game running with the mod in it (its pulse): a note is kept for the pages then, not put in a window."""
        try:
            return bool(self.app._pulse().alive())
        except Exception:
            return False

    _held_at, _held = -1e9, False

    def _held_up(self):
        """No pulse, but the game's process is there: it is only busy (a STORY set drawn for the first time held a slow PC up
        for 17 s, 27 Dec 2026), and the pages are on its screen still. Looked at every 2 s at most."""
        now = time.monotonic()
        if now - self._held_at > 2.0:
            from . import saveslot
            self._held_at = now
            try:
                self._held = getattr(self.app._pulse(), 'moved_at', -1e9) > 0 and saveslot.game_running()   # (its pulse seen before)
            except Exception:
                self._held = False
        return self._held

    def window(self, tab=None):
        """What stays in the app's window (picking a file...): the window on that tab, in front."""
        self.open_window(tab or self.tab)

    def module(self, tab):
        if tab not in self._mods:
            name = PAGES.get(tab)
            try:
                self._mods[tab] = importlib.import_module('.' + name, __package__) if name else None
            except ImportError:
                self._mods[tab] = None
        return self._mods[tab]

    # ---- the loop
    def tick(self):
        try:
            self.step()
        except Exception as e:      # (never the app's end: the next tick tries again)
            self.writer.close()
            self.events.close()
            try:
                from . import waiting
                waiting.note('in-game pages: %r' % (e,))
            except Exception:
                pass
        self.app.root.after(TICK_MS, self.tick)

    def step(self, now=None):
        self.questions()
        new = self.events.poll()
        if self.events.before:
            # (the app started again with its pages up in the game: what this mod can do was said as they opened)
            self.moves = self.moves or any(what == 'open' and 'an' in (rest or '').split() for what, rest in self.events.before)
            self.events.before = []
        for what, rest in new:
            self.event(what, rest)
        self.drives.check(now)
        self._dialog_upkeep()
        try:
            self._school_back()
        except Exception as e:
            from . import waiting
            waiting.note('school back: %r' % (e,))
        for name in ('copilot', 'casual', 'custom_crew', 'party'):   # (COPILOT, CASUAL, a CUSTOM crew: its link and voice; PARTY)
            cp = getattr(self.app, name, None)
            if cp is not None:
                try:
                    cp.tick()
                except Exception as e:
                    from . import waiting
                    waiting.note('%s: %r' % (name, e))
        try:                                         # (TV: the dailies watched on their own, ig_tv.py)
            from . import ig_tv
            ig_tv.tick(self)
        except Exception as e:
            from . import waiting
            waiting.note('TV: %r' % (e,))
        try:                                         # (RANKED TV: a ranked session watched on its own, ig_rtv.py)
            from . import ig_rtv
            ig_rtv.tick(self)
        except Exception as e:
            from . import waiting
            waiting.note('RANKED TV: %r' % (e,))
        try:                                         # (WATCH's commentators: commentator.py)
            from . import commentator
            commentator.tick(self)
        except Exception as e:
            from . import waiting
            waiting.note('commentary: %r' % (e,))
        for name in ('roamtalk', 'catmouse'):        # (the school's free drive together: roamtalk.py, catmouse.py)
            part = getattr(self.app, name, None)
            if part is not None:
                try:
                    part.tick()
                except Exception as e:
                    from . import waiting
                    waiting.note('%s: %r' % (name, e))
        try:                                         # (a motion rig's seat with the car watched: motion.py)
            from . import motion
            motion.tick(self.app)
        except Exception as e:
            from . import waiting
            waiting.note('motion: %r' % (e,))
        try:                                         # (STORY: its scenes, the way back from its stages: story.py)
            self.app.story.tick(self)
        except Exception as e:
            from . import waiting
            waiting.note('story: %r' % (e,))
        if self.shown and not self.game_up() and not self._held_up():
            # the game gone (closed for a restart, crashed) with the pages on: they are not, and the app's questions go
            # to its window again (a review, 21 Nov 2026: they went to pages nobody saw and the set-up stopped)
            self.shown = False
        body = json.dumps(self.state(), ensure_ascii=False, separators=(',', ':'))
        self.writer.write(body, now)

    def event(self, what, rest):
        if what == 'ghosts':                         # (their key pressed on the stage: cardbuttons.ghost_key)
            self.app.flip_ghosts()
            return
        if what == 'open':
            self.shown = True
            self.ask_open = False
            self.moves = 'an' in (rest or '').split()   # (an older mod still in the running game: pages drawn still)
            self.opened()
        elif what == 'close':
            self.shown = False
            self.dialog = None
            self.prep = None                       # (DRIVE's set-up screen: not kept for the next opening)
        elif what == 'click':
            self.click(rest)
        elif what == 'text':
            id_, _sep, words = rest.partition(' ')
            self.text(id_, words)
        elif what == 'drive':
            self.drives.answer(rest)
        elif what == 'school':                     # (the school's card pressed, or not: school_start)
            words = rest.split(' ', 2)
            if len(words) > 1 and words[1] == 'error':
                w = getattr(self.app, 'watch', None)
                if w is not None and w.on and getattr(w, 'kind', None) == 'school':
                    w.stop()                       # (WATCH SCHOOL: never got there)
                self.shown = False
                self.say(_('SCHOOL'), [_("The school's card was not found in the game's menu: is the school installed "
                                         "and the game in its main menu?"),
                                       _('You can also start it yourself: PROFILE, SAPPORO TEINE RALLY SCHOOL.')])
                self.ask_open = True
        elif what == 'cine':                       # (STORY's set: building, on, failed: cine.lua)
            self.cine = rest.strip()
        elif what == 'service':                    # (a team budget's service park: drive.lua service_tick)
            f = getattr(self.app, 'league_service', None)
            if f:
                f(rest)
        elif what == 'tab':                       # (Q / E in the game, as its own menu's tabs: appui.lua)
            self.switch_tab(-1 if rest.strip() == 'prev' else 1)
        elif what == 'focus':                     # (the button the keyboard / wheel / pad is on: across())
            self.focus = rest.strip()
        elif what == 'back':                      # (Esc on DRIVE's set-up screen: appui.lua)
            self.back()
        elif what == 'watchkey':                  # (WATCH: the keyboard's arrows over the stage, appui.lua)
            self.watch_key(rest.strip())
        elif what == 'chat':                      # (RANKED's chat on the stage: a line typed in the mod's box)
            from . import ig_chat
            ig_chat.send(self, rest)
        elif what == 'screen':                    # (the game's screen in the overlay's units: appui.lua ov_scale)
            try:
                w, h, k = (float(x) for x in rest.split()[:3])
                if w > 0 and h > 0 and k > 0:
                    self.screen = (w, h, k)
            except ValueError:
                pass
        elif what == 'chatkey':                   # (its Page Up / Down, its box opened / put away)
            from . import ig_chat
            ig_chat.key(self, rest.strip())
        elif what == 'arrow':                     # (the keyboard's Left / Right: across a page's columns)
            to = self.across(-1 if rest.strip() == 'left' else 1)
            if to:
                self.cmd = {'n': self.cmd['n'] + 1, 'do': 'focus', 'id': to}

    # ---- over the stage: WATCH's broadcast, RANKED's chat
    _chat_on_stage = False
    screen = (1920.0, 1080.0, 1.0)              # (the overlay's screen: width, height (units), its scale; 'screen')

    def _chat_up(self):
        """Where the mod's chat box goes (its bottom, units over the screen's) in the school's free drive: over its
        minimap (hud.lua), under the chat's lines; None: its usual place."""
        try:
            from . import ig_chat
            return ig_chat.ROAM_BOX_UP if ig_chat.roam_ready(self) else None
        except Exception:
            return None

    def stage_overlay(self):
        """What the mod draws over the stage: WATCH's broadcast (watch_overlay) and RANKED's chat (ig_chat.py), either
        or both (one tree), or None."""
        if getattr(self.app, 'drive_target', None) == 'story':      # (a story stage: its words, nothing else over it)
            self._chat_on_stage = False
            from . import ig_story
            try:
                return ig_story.overlay(self) if not self._in_menus() else None
            except Exception as e:
                from . import waiting
                waiting.note('story overlay: %r' % (e,))
                return None
        from . import school
        in_school = school.on_stage(self.app)
        if in_school and school.menu_open(self.app):
            self._chat_on_stage = False           # (its box put away too: it stayed over the school's menu, 17 Dec 2026)
            return None                           # (the school's own menu: nothing of ours over it, the user 17 Dec 2026)
        watch = self.watch_overlay()
        chat = None
        if not self._in_menus() and self.app._on_stage():
            from . import ig_chat
            try:
                chat = ig_chat.overlay(self)
            except Exception as e:
                from . import waiting
                waiting.note('chat overlay: %r' % (e,))
            if watch is None:                      # (COPILOT's driver: their co-driver's voice and the link)
                from . import ig_copilot
                try:
                    watch = ig_copilot.overlay(self)
                except Exception as e:
                    from . import waiting
                    waiting.note('copilot overlay: %r' % (e,))
        from . import rankedchat                  # (off: only its TURN ON button shown, T writes nothing)
        # (the school's free drive: T opens its chat though nothing of it is drawn yet, ig_chat.roam_overlay)
        from . import ig_chat as _igc
        self._chat_on_stage = (chat is not None or (not self._in_menus() and _igc.roam_ready(self))) and rankedchat.on(self.app)
        # the post-race interview over the stage after the finish (the results screen; an event's next stage before its
        # start): the user, 1 Dec 2026, "Design such a window also in the results menu"
        quiz = None
        try:
            from . import questionnaire
            q = questionnaire.stage_panel(self.app, self._quiz_kit()) if not self._in_menus() and not in_school else None
            if q is not None:
                quiz = col(sp(h=QUIZ_TOP), row(sp(w=24), size(q, w=QUIZ_W), sp(fill=1)), sp(fill=1), fill=1)
        except Exception as e:
            from . import waiting
            waiting.note('interview overlay: %r' % (e,))
        roam = None                               # (the school's free drive: its activities over the stage, ig_roam.py)
        if watch is None and not self._in_menus():
            try:
                from . import ig_roam
                roam = ig_roam.overlay(self)
            except Exception as e:
                from . import waiting
                waiting.note('roam overlay: %r' % (e,))
        park = None                                    # (PARTY: whose turn it is, at the Service Park: ig_party.py)
        try:
            from . import ig_party
            park = ig_party.park(self)
        except Exception as e:
            from . import waiting
            waiting.note('party overlay: %r' % (e,))
        layers = [x for x in (roam, watch, chat, quiz, park) if x is not None]
        if len(layers) <= 1:
            return layers[0] if layers else None
        # (each across the whole screen: a stack's layers sit top left at their smallest otherwise, and the broadcast's
        # bottom row, the dash and the driver bar, came up to the middle of the screen with the chat on: the user's
        # screenshot, 28 Nov 2026)
        return stack(*[dict(x, al='f', va='f') for x in layers])

    # ---- WATCH (watch.py, ig_watch.py)
    def watch_overlay(self):
        """The broadcast over the stage while watching (and its end: back in the game's menus after the stage)."""
        w = getattr(self.app, 'watch', None)
        if w is None or not w.on:
            return None
        menus = self._in_menus()
        if not menus:
            w.on_stage = True
        elif getattr(w, 'on_stage', False) and callable(getattr(w, 'passing', None)) and w.passing(time.monotonic()):
            w.on_stage = False                          # (TV's NEXT STAGE to the other daily: the game between its
                                                        # stages, not WATCH left; it ended TV, nothing said or shown
                                                        # on the next stage: the user, 3 Dec 2026)
        elif getattr(w, 'on_stage', False):             # (left the stage: WATCH is over)
            w.stop()
            w.on_stage = False
            return None
        if menus or not self.app._on_stage():          # (the Service Park: the game's own menu, nothing over it)
            return None
        from . import ig_watch
        try:
            if w.copilot():                             # (COPILOT's co-driver: the notes, not the broadcast)
                from . import ig_copilot
                return ig_copilot.overlay(self)
            return ig_watch.overlay(self)
        except Exception as e:
            from . import waiting
            waiting.note('WATCH overlay: %r' % (e,))
            return None

    def watch_key(self, what):
        w = getattr(self.app, 'watch', None)
        if w is None or not w.on:
            return
        w.key(what)                                     # (watch.py: the driver, the camera, the spectator menu)

    def across(self, d):
        """Left (d -1) / right (+1) from a page's list to the one picked beside it and back: the game's own navigation
        can't go across columns whose rows don't line up (21 Nov 2026: the wheel's Right stayed in COMPETITIONS'
        list). -> the button id to put the focus on, or None (the game's own move then)."""
        if not self.focus or self.dialog or not isinstance(self._last_page, dict):
            return None
        lists = {}                               # 'list' / 'pick' -> [(button id, picked)] in the page's two columns

        def ids(n, out):
            if isinstance(n, dict):
                if n.get('t') == 'btn' and (n.get('id') or n.get('fid')):
                    out.append((n.get('id') or n.get('fid'), bool(n.get('ol'))))
                kids = n.get('c')
                for c in (kids if isinstance(kids, list) else [kids]):
                    ids(c, out)

        def walk(n):
            if isinstance(n, dict):
                sid = str(n.get('id') or '')
                if n.get('t') == 'scroll' and (':list:' in sid or ':pick:' in sid):
                    ids(n, lists.setdefault('list' if ':list:' in sid else 'pick', []))
                    return
                kids = n.get('c')
                for c in (kids if isinstance(kids, list) else [kids]):
                    walk(c)
        walk(self._last_page)
        left, right = lists.get('list') or [], lists.get('pick') or []
        if d > 0 and any(i == self.focus for i, _p in left) and right:
            main = [i for i, _p in right if '.drive' in i or '.join' in i]     # (its main button first: DRIVE, JOIN)
            return (main or [right[0][0]])[0]
        if d < 0 and any(i == self.focus for i, _p in right) and left:
            picked = [i for i, p in left if p]
            return (picked or [left[0][0]])[0]
        return None

    def click(self, id_):
        kind, _sep, arg = id_.partition(':')
        if kind == 'tab':
            if arg == 'career' and self.tab == 'career':   # (CAREER pressed again: its front, ROAD TO PRO and LICENCES)
                self.mem('career')['sub'] = 'menu'
            self.tab = self._sub_of(arg)
            self.dialog = None
            self.prep = None
            self.opened()
        elif kind == 'go' and self.dialog:
            fn = self.dialog.get('go', (None, None))[1]
            self.dialog = None
            if fn:
                self.run(fn)                      # (a question it asks: in the game too)
        elif kind == 'cancel':
            self.dialog = None
        elif kind == 'quiz':                      # the questionnaire after a run (questionnaire.py)
            from . import questionnaire
            what, _sep2, n = arg.partition(':')
            if what == 'pick' and n.isdigit():
                questionnaire.pick(self.app, int(n))
            elif what == 'next':                  # (the answer picked: on to the comment box)
                questionnaire.next_step(self.app)
            elif what == 'back':
                questionnaire.back(self.app)
            elif what == 'send':                  # (the answer, and the comment typed)
                from .app import ui
                questionnaire.send(self.app, lambda fn, *x: ui(self.app.root, fn, *x))
            elif what == 'close':
                questionnaire.later(self.app)
            elif what == 'tab':                   # (the post-race interview's tabs: question / voice / text)
                questionnaire.tab(self.app, n)
            elif what == 'open':                  # (a league stage's line: for everyone too, once it closes)
                questionnaire.toggle_open(self.app)
            elif what in ('rec', 'play', 'redo'):  # (its voice message: record / stop, listen as team radio, again)
                questionnaire.voice(self.app, what)
            elif what == 'hot':                   # (the comment key over the stage: appui.lua, questionnaire.hotkey)
                questionnaire.hotkey(self.app)
        elif kind == 'card':                      # the card up, on the pages (card_bar): SEND, DRIVE, CLOSE
            card = self._card()
            if card is not None and arg in ('comment', 'drive', 'close'):
                self.run(lambda: card.act(arg, self._card_words if arg == 'comment' else ''))
        elif '.' in kind:                         # a page's own: '<tab>.<action>[:<arg>]'
            tab, _sep, action = kind.partition('.')
            m = self.module(tab)
            if m is not None and hasattr(m, 'click'):
                self.run(lambda: m.click(self, action, arg or None))

    def text(self, id_, words):
        if id_ == 'card.words':                   # (the card's comment box on the pages)
            self._card_words = words
            return
        if id_ == 'quiz.words':                   # (the questionnaire's comment box: its second step)
            from . import questionnaire
            questionnaire.text(self.app, words)
            return
        if id_ == 'dialog.words':
            self._dialog_words = words
            if self.dialog and 'field' in self.dialog:      # (drawn again: the words typed, not the first ones)
                self.dialog['field'] = words
            return
        tab, _sep, field = id_.partition('.')
        m = self.module(tab)
        if m is not None and hasattr(m, 'text'):
            self.run(lambda: m.text(self, field, words))

    def drive(self, setup, on_ok, on_fail):
        """DRIVE in the running game (ingamedrive.py): the set-up to the mod; on_ok() once the game is on its way to
        the Service Park, on_fail(why) if it can't be done there."""
        n = self.cmd['n'] + 1
        self.drives.send(n, on_ok, on_fail)
        self.cmd = {'n': n, 'do': 'drive', 'setup': setup}
        w = getattr(self.app, 'watch', None)
        watching = w is not None and w.on
        if watching:
            # (WATCH's stage: never one that counts, the mod not marking it ours; the app restarted while watching
            # forgot it was WATCH and called the start line's run one that counts, 22 Nov 2026)
            self.cmd['watch'] = True
        from . import ingamedrive
        ingamedrive.note_setup(setup, watching)

    def _world(self):
        """The school's FREE ROAM drawn in the world (roamworld.py), or None (nothing there: world.lua takes all away)."""
        try:
            from . import roamworld
            return roamworld.world(self)
        except Exception as e:
            from . import waiting
            waiting.note('roam world: %r' % (e,))
            return None

    def school_start(self):
        """SCHOOL's START (school.py): the pages put away and the school's own card on the game's PROFILE
        page pressed by the mod (appui.lua cmd "school"), as the player would: its entry picker (the car, the tyres)
        comes up, its START takes the game to the school. The mod answers "school <n> ok" / "school <n> error <why>"."""
        from . import school
        self.cmd = {'n': self.cmd['n'] + 1, 'do': 'school', 'id': school.TILE_ID, 'label': school.NAME}
        self._school_from_app = True             # (left again: back to its page, _school_back)

    _school_from_app = False
    _was_in_school = False

    def _school_back(self):
        """The school left (EXIT SCHOOL: the game's menus again) after it was started here: ACR DAILY opens on its page
        (the user, 17 Dec 2026: "When leaving the school after coming from acr daily, it should go back to the school
        page in acr daily")."""
        from . import school
        if not self._school_from_app:
            return
        if self._on_a_stage() and school.on_stage(self.app):
            self._was_in_school = True
        elif self._was_in_school and self._in_menus():
            self._was_in_school = self._school_from_app = False
            self.click('tab:practice')
            self.ask_open = True

    def switch_tab(self, d):
        """The tab before (d -1) / after (+1) the one on screen: the game's tab keys and buttons (ingamenav.py)."""
        if self.dialog:                      # (a question up: answered first, not dropped by a tab key: a review)
            return
        keys = [k for k, _l in TABS]
        head = self.head_tab()
        i = keys.index(head) if head in keys else 0
        self.tab = self._sub_of(keys[(i + d) % len(keys)])
        self.prep = None
        self.opened()

    def head_tab(self):
        """The header's tab lit for the page on screen (EVENTS for its sub-tabs)."""
        if self.tab in EVENT_SUBS:
            return 'events'
        return 'watch' if self.tab in WATCH_SUBS else self.tab

    def _sub_of(self, tab):
        """EVENTS opens on its sub-tab last shown (ig_events.py)."""
        if tab == 'events':
            from . import ig_events
            return ig_events.last(self)
        if tab == 'watch':                        # (WATCH: its sub-tab last shown, ig_watchtabs.py)
            from . import ig_watchtabs
            return ig_watchtabs.last(self)
        return tab

    def nav_tick(self):
        """While the pages are on screen and the game is in front: the game's menu buttons on the player's wheel (or a
        pad's shoulders and B) work in them (ingamenav.py). A quicker loop than tick(): a button's press is short."""
        from . import ingamenav
        try:
            front = self._game_in_front()
            if self.nav is None and front:
                self.nav = ingamenav.MenuInputs()
            if self.nav is not None:
                watching = getattr(getattr(self.app, 'watch', None), 'on', False)
                if not front:
                    self.nav.reset()
                elif not self.shown and not self._in_menus() and watching:
                    # WATCH on the stage: the wheel's / pad's menu arrows: the driver before / after, the camera
                    for action in self.nav.poll():
                        if action in ('left', 'right', 'up', 'down', 'select', 'back', 'pad_a'):
                            self.watch_key('select' if action == 'pad_a' else action)
                elif not self.shown and not self._in_menus():
                    self.nav.reset()                   # (on a stage: the wheel is the player's, nothing looked at)
                elif not self.shown:
                    # the pages closed: the wheel's Select (or A on a pad) on the ACR DAILY tile opens them. The mod
                    # opens them only if the tile has the game's focus (21 Nov 2026: only the Enter key did)
                    if any(a in ('select', 'pad_a') for a in self.nav.poll()):
                        self.cmd = {'n': self.cmd['n'] + 1, 'do': 'select'}
                else:
                    for action in self.nav.poll():
                        to = self.across(-1 if action == 'left' else 1) if action in ('left', 'right') else None
                        if not to and action in ('up', 'down', 'left', 'right'):
                            # (the app finds the button that way itself: the game's own navigation stopped moving
                            # after a wheel's press, the user 21 Nov 2026: ignav.py)
                            from . import ignav
                            to = ignav.move(self._last_page, self.dialog_node(), self.focus, action)
                        if to:
                            self.focus = to                 # (at once: a second press before the mod says so)
                            self.cmd = {'n': self.cmd['n'] + 1, 'do': 'focus', 'id': to}
                        elif action in ingamenav.KEYS and action != 'select':
                            # (nothing that way the app knows of: the arrow key, a moment later: the focus back on
                            # the pages first: appui.lua focus guard)
                            vk = ingamenav.KEYS[action]
                            self.app.root.after(KEY_LATER_MS, lambda vk=vk: ingamenav.press_key(vk))
                        elif action == 'select':
                            self.cmd = {'n': self.cmd['n'] + 1, 'do': 'press'}   # (the focused button clicked)
                        elif action == 'back':
                            self.back()
                        elif action in ('tab_left', 'tab_right'):
                            self.switch_tab(-1 if action == 'tab_left' else 1)
        except Exception:
            self.nav = None
        # (quick while the game is in front: a wheel button's press is short, a slower look missed it)
        self.app.root.after(NAV_MS if getattr(self, '_front', False) else 250, self.nav_tick)

    def _on_a_stage(self):
        """The game on a stage (driving, watching), not in its menus nor the Service Park: as far as can be told."""
        try:
            return bool(self.app._on_stage()) and not self._in_menus()
        except Exception:
            return False

    def _in_menus(self):
        try:
            return bool(self.app._pulse().in_menus())
        except Exception:
            return False

    def _game_in_front(self):
        from . import ingamenav
        now = time.monotonic()
        if now - self._front_at > 0.5:
            self._front_at, self._front = now, ingamenav.game_in_front()
        return self._front

    def back(self):
        """B on a game pad: a question over the page goes; otherwise the pages go (the game's menu back)."""
        if self.dialog:
            self.dialog = None
        elif self.prep:                            # (DRIVE's set-up screen: back to the tab)
            self.prep = None
        else:
            self.cmd = {'n': self.cmd['n'] + 1, 'do': 'close'}

    def opened(self):
        """The tab on screen opened (or the pages): its data fetched again, as the window's tabs do."""
        m = self.module(self.tab)
        if m is not None and hasattr(m, 'opened'):
            try:
                m.opened(self)
            except Exception:
                pass

    def downloads(self, tab):
        """GET IT IN THE APP (the user, 16 Dec 2026: downloading "only in the app", liveries and what DRIVE needs aside):
        the app's download manager on that tab (downloads.py), in front, and said here: it opens over or behind the game."""
        a = self.app
        L = getattr(a, 'launcher', None)
        if L is None:
            return
        try:
            if not L.on:
                L.show()
            L.open_downloads(tab)
        except Exception as e:
            from . import waiting
            waiting.note('downloads: %r' % (e,))
            return
        a.to_front()
        self.note(_('DOWNLOADS is open in the ACR DAILY app.'))

    def open_window(self, tab):
        """A file to pick (a picture of one's own, a tool's folder): the app's window on that tab, in front, on the
        desktop (the only part of the pages left there: the pages' buttons say ON THE DESKTOP)."""
        a = self.app
        if getattr(a, 'launcher', None) is not None:
            a.launcher.hide()
        try:
            if tab == 'profile':
                a.open_profile()
            else:
                a.show_tab(tab)
        except Exception:
            pass
        to_front = getattr(a, 'to_front', None)
        if to_front:
            to_front()

    # ---- the app's questions and notes, in the game while its pages are there
    def run(self, fn, agreed=None):
        """Do a click (fn); a question the app asks meanwhile is put in the game and can do it again (questions())."""
        self._running, self._agreed = fn, dict(agreed or {})
        try:
            fn()
        finally:
            self._running, self._agreed = None, {}

    def questions(self):
        """messagebox / simpledialog, while the pages are on screen in the game: said and asked there. Once, for good:
        with the pages away (or the game closed) the windows are the app's as before."""
        if self._patched:
            return
        self._patched = True
        page = self

        def note(name):
            orig = getattr(tk_messagebox, name)

            def said(title=None, message=None, **kw):
                if not page.shown and not page.game_up():
                    return orig(title, message, **kw)
                # (the pages away but the game up: kept for them, no window behind the game and no Windows sound)
                page.say(title or 'ACR Daily', [message or ''])
                return 'ok'
            setattr(tk_messagebox, name, said)

        def question(name, yes, no):
            orig = getattr(tk_messagebox, name)

            def asked(title=None, message=None, **kw):
                if not page.shown:
                    return orig(title, message, **kw)
                key = (title, str(message))
                if key in page._agreed:
                    return yes
                run = page._running
                if run is None:                  # (asked later, not by a click: no way to do it again)
                    page.ask(title or 'ACR Daily', [message or ''], _('OK'), lambda: None)
                    return no
                agreed = dict(page._agreed)
                agreed[key] = yes
                page.ask(title or 'ACR Daily', [message or ''], _('YES'), lambda: page.run(run, agreed), _('NO'))
                return no
            setattr(tk_messagebox, name, asked)

        for n in ('showinfo', 'showwarning', 'showerror'):
            note(n)
        question('askyesno', True, False)
        question('askokcancel', True, False)
        question('askyesnocancel', True, None)
        question('askretrycancel', True, False)
        question('askquestion', 'yes', 'no')

        from tkinter import simpledialog
        orig_ask = simpledialog.askstring

        def askstring(title=None, prompt=None, **kw):
            if not page.shown:
                return orig_ask(title, prompt, **kw)
            key = ('words', title, str(prompt))
            if key in page._agreed:
                return page._agreed[key]
            run = page._running
            if run is None:
                return None
            page._dialog_words = kw.get('initialvalue') or ''
            before = dict(page._agreed)              # (the answers so far: kept for when it's done again)

            def go():
                agreed = dict(before)
                agreed[key] = page._dialog_words
                page.run(run, agreed)
            page.dialog = {'title': title or 'ACR Daily', 'lines': [prompt or ''], 'go': (_('OK'), go),
                           'cancel': _('CANCEL'), 'field': page._dialog_words}
            return None
        simpledialog.askstring = askstring

    # ---- what the mod gets
    def state(self):
        # On a stage with the pages closed (they can't open there: the tile is in the game's menu), no page at all: the
        # mod read and compared the whole page (85 KB) on the game's own thread ten times a second while WATCH ran, and
        # the app made it on the thread that moves the ghost cars (the user, 21 Nov 2026: "it is still laggy").
        if self.shown or self.ask_open or self.dialog or not self._on_a_stage():
            page = self._last_page = self.page()
        else:
            page = None
        return {'tile': {'label': 'ACR DAILY', 'img': tile_picture()},
                'open': self.ask_open, 'page': page, 'dialog': self.dialog_node(),
                'focus': ('dialog.words' if self.dialog and 'field' in self.dialog else
                          'go' if self.dialog and self.dialog.get('go') and not self.dialog.get('safe') else
                          'cancel' if self.dialog else 'prep.start' if self.prep else self._focus_first()),
                'cmd': self.cmd, 'prep': bool(self.prep), 'overlay': self.stage_overlay(),
                # (COPILOT: a crew's stage on, the game's own co-driver kept off: main.lua codriver_off)
                'copilot': 1 if any(getattr(getattr(self.app, n, None), 'mod_on', lambda: False)() for n in ('copilot', 'casual', 'custom_crew')) or
                self._story_hushed() else 0,
                'chat': self._chat_on_stage,       # (RANKED's chat over the stage: T opens the mod's box to write)
            'chat_up': self._chat_up(),        # (the box's bottom over the screen's: the school's free drive, over its minimap)
                'story': self._story_world(),      # (STORY: who stands on the road, the lights out: story.lua)
                'cine': self._cine(), 'clear': 1 if self.cine_seen() else 0,   # (its scene in the game's own engine, behind a clear page: cine.lua)
                'world': self._world(),            # (the school's FREE ROAM in the world: props and marks, world.lua)
                'quiz': self._quiz_state(),        # (the interview over the stage: its TYPE opens that box for it)
                # (an event without driving aids, its run on the start line: the mod switches them off, main.lua)
                'aidsOff': 1 if self._aids_off() else 0,
                # (a league season's team budget: the Service Park's repair time its credits buy, drive.lua service_tick)
                'service': self._service(),
                # (an event locked to interior cockpit views: main.lua hooks CycleCamera + enforces cockpit views)
                'cockpitOnly': 1 if self._cockpit_only() else 0,
                # (the game started by the app with its set-up in the save: its stages count, appui.lua's own)
                'own': int(saveslot.SET_UP_AT) if saveslot.SET_UP_AT else None,
                'gone': gone_words(),
                # (the ghost cars' key, told back as "ghosts"; what to say over the stage for a moment)
                'ghostKey': self._ghost_key(), 'flash': self._flash_now()}

    def _focus_first(self):
        """Where the keyboard / wheel / pad starts on the page: its tab, or the page's own say (STORY's NEXT)."""
        m = self.module(self.tab)
        try:
            first = m.focus(self) if self.tab == 'story' and m is not None else None
        except Exception:
            first = None
        return first or 'tab:' + self.head_tab()

    def _story_hushed(self):
        st = getattr(self.app, 'story', None)
        return bool(st is not None and st.on() and st.run.hush)

    def _story_world(self):
        st = getattr(self.app, 'story', None)
        if st is None or not st.on():
            return None
        from . import storyworld
        try:
            return storyworld.world(st)
        except Exception as e:
            from . import waiting
            waiting.note('story world: %r' % (e,))
            return None

    cine = ''                                   # (how the mod's set is: "building 3/40 <set>", "on <set>", "failed <set>", "off")

    def _film(self):
        """The film of the STORY scene playing on the page (cinesets.Film), or the one behind its front; or None."""
        st = getattr(self.app, 'story', None)
        if st is None or self.tab != 'story' or not self.shown or self.prep:
            return None
        if st.scene is not None:
            return st.scene.film
        from . import ig_story
        try:
            return ig_story.backdrop(self)
        except Exception as e:
            from . import waiting
            waiting.note('story backdrop: %r' % (e,))
            return None

    def _cine(self):
        film = self._film()
        return film.state() if film is not None else None

    def cine_seen(self):
        """Does the game's own engine play what is on the page now? (its set stands: the page is clear, not a picture)"""
        film = self._film()
        return bool(film is not None and film.on and self.cine == 'on ' + str(film.name))

    def _ghost_key(self):
        try:
            from . import cardbuttons
            return cardbuttons.ghost_key(self.app)
        except Exception:
            return None

    def flash(self, words):
        """Said over the stage for FLASH_S (appui.lua), in place of the one before."""
        self._flash = (words, time.monotonic() + FLASH_S)

    def _flash_now(self):
        words, until = getattr(self, '_flash', None) or (None, 0.0)
        return words if time.monotonic() < until else None

    def _service(self):
        try:
            from . import leagueui
            party = getattr(self.app, 'party', None)   # (a party rally whose damage stays: no repairs: party.py)
            if party is not None and party.service():
                return party.service()
            run = getattr(self.app, 'league_run', None)
            if not run or getattr(self.app, 'drive_target', None) != 'league':
                return None
            return leagueui.service_state(run, self.app._league_event(run['ev']['id']))
        except Exception:
            return None

    def _aids_off(self):
        try:
            return bool(self.app.aids_to_force())
        except Exception:
            return False

    def _cockpit_only(self):
        try:
            return bool(self.app.cockpit_required())
        except Exception:
            return False

    def page(self):
        m = self.module('prep' if self.prep else self.tab)       # (DRIVE's set-up screen over the tab: ig_prep.py)
        try:
            body = m.page(self)
        except Exception as e:                    # (a page that fails says so, the rest still works)
            body = col(kicker(dict(TABS).get(self.head_tab(), '')), empty(_('This page failed: %s') % e, pad=[0, 10, 0, 18]),
                       quiet('tab:' + self.tab, _('TRY AGAIN')), al='l')
        if self.tab in EVENT_SUBS and not self.prep:   # (EVENTS: its DAILIES / TIME TRIAL bar over the page)
            from . import ig_events
            body = col(ig_events.bar(self), body)
        elif self.tab in WATCH_SUBS and not self.prep:   # (WATCH: its LIVE / REPLAY / INTERVIEWS bar)
            from . import ig_watchtabs
            body = col(ig_watchtabs.bar(self), body)
        if not self.prep and hasattr(m, 'full') and m.full(self):   # (STORY's scenes: the whole page, no header)
            return body
        if getattr(m, 'OWN_SCROLL', False) and body.get('fill'):   # (its lists scroll on their own: ig_comp)
            return col(self.header(), rule(pad=[0, 14, 0, 0]), self.status(), self.card_bar(), sp(h=18), body)
        part = m.scroll_key(self) if hasattr(m, 'scroll_key') else None   # (a page's sub-tabs, each its own place)
        bare = {'bar': False} if not self.prep and hasattr(m, 'no_bar') and m.no_bar(self) else {}   # (a picture that fits)
        return col(self.header(), rule(pad=[0, 14, 0, 0]), self.status(), self.card_bar(), sp(h=18),
                   scroll(body, id='main:' + ('prep' if self.prep else self.tab) + (':' + part if part else ''), fill=1, **bare))

    def _card(self):
        """The card up now (the comment on a run, the next daily / time trial: app._cards_up), or None."""
        try:
            cards = self.app._cards_up()
        except Exception:
            return None
        return cards[0] if cards else None

    @staticmethod
    def _quiz_kit():
        return {'box': box, 'col': col, 'row': row, 'sp': sp, 'size': size, 'txt': txt, 'edit': edit,
                'primary': primary, 'quiet': quiet, 'btn': btn, 'kicker': kicker,
                'c': {'WHITE': WHITE, 'SOFT': SOFT, 'PANEL': PANEL, 'PANEL2': PANEL2, 'LINE2': LINE2,
                      'ACC': ACC, 'BG': BG, 'BAD': 'FF453A'}}

    def _quiz_state(self):
        try:
            from . import questionnaire
            return questionnaire.stage_state(self.app) if not self._in_menus() else None
        except Exception:
            return None

    def card_bar(self):
        """The card up (the comment on a run...) on the pages too: the game's own card is drawn under them, and the
        pages open by themselves back in the game's menus after a stage, so it was gone from sight there (the user,
        29 Nov 2026: "the comment box shouldn't disappear after the scene changes"). Its box and buttons work here."""
        from . import questionnaire                       # (the interview after a run; over the stage: stage_overlay)
        quiz = questionnaire.panel(self.app, self._quiz_kit())
        card = self._card()
        s = card.snapshot() if card is not None else None
        if not s:
            return quiz
        if quiz is not None:
            return col(quiz, self._card_panel(s))
        return self._card_panel(s)

    def _card_panel(self, s):
        if s.get('id') != self._card_id:                  # (another card: its own words)
            self._card_id, self._card_words = s.get('id'), s.get('text') or ''
        title_c = s.get('title_c')
        head = col(txt(s.get('title') or '', 20, 'bold', title_c if isinstance(title_c, str) and title_c else WHITE),
                   txt(s.get('what') or '', 17, 'medium', SOFT, wrap=True, pad=[0, 2, 0, 0]))
        field = None
        if 'max' in s:                                    # (a comment box: the card takes words)
            field = size(box(edit('card.words', self._card_words, s.get('line') or '', fill=1), bg=PANEL2,
                             p=[12, 7, 12, 7], r=2, ol=LINE2), w=520, va='c')
        buttons = []
        for _key, words, main, action in s.get('keys') or ():
            label = _('SEND') if action == 'comment' and field is not None else words
            buttons.append((primary if main else quiet)('card:' + action, label))
            buttons.append(sp(8))
        msg = s.get('msg')
        note = txt(msg[0], 15, 'medium', MUTED, wrap=True, pad=[0, 6, 0, 0]) \
            if isinstance(msg, (list, tuple)) and msg and msg[0] else None
        return box(col(row(head, sp(fill=1), field, sp(12) if field is not None else None, row(*buttons[:-1], va='c'),
                           va='c'), note),
                   bg=PANEL, p=[18, 12, 18, 12], r=3, ol=ACC, pad=[0, 12, 0, 0])

    def status(self):
        """The window's status line (what DRIVE is doing: "Game closed. Setting up the daily...", a stake on its way),
        under the header: in the game it would go unseen."""
        try:
            words = self.app.sub_l.cget('text')
        except Exception:
            words = ''
        # only a fresh one, for STATUS_S: an old line stayed on every page for hours, out of date (the user, 21 Nov
        # 2026: "why is this gray line there?")
        now = time.monotonic()
        if words != self._status_words:
            self._status_words, self._status_at = words, now
        if not words or now - self._status_at > STATUS_S:
            return None
        return box(txt(words, 17, 'medium', WHITE, wrap=True), bg=PANEL2, p=[16, 8, 16, 8], pad=[0, 12, 0, 0])

    def header(self):
        a = self.app
        tabs = []
        head = self.head_tab()
        sz = head_size([label for _k, label in TABS])
        for kind, label in TABS:
            on = kind == head
            # (the tab on screen is where the focus starts: red under it, as the main buttons, not white on white)
            tabs.append(btn('tab:' + kind, label, bg=WHITE if on else '-', hov=ACC if on else PANEL2, foc=ACC,
                            fg=BG if on else FG2, hfg=WHITE, sz=sz, f='bold', sp=80, p=[14, 7, 14, 7],
                            pad=[0 if not tabs else 2, 0, 0, 0]))
            if kind == 'inbox' and getattr(a, 'inbox_unread', 0):
                tabs.append(count_chip(a.inbox_unread, pad=[4, 0, 0, 0]))
        drv = getattr(a, 'driver', None) or {}
        name = drv.get('name') or a.s.get('name') or ''
        credits = (a.credits or {}).get('balance')
        who = col(txt(name, 18, 'bold', WHITE, j=2),
                  txt(_('%d credits') % credits, 14, 'medium', MUTED, j=2) if credits is not None else None,
                  va='c', pad=[20, 0, 20, 0])
        logo = box(txt('ACR DAILY', 24, 'bold', WHITE, sp=60), bg=ACC, p=[14, 4, 14, 4], va='c')
        # back to the game: an X, no words (the user, 26 Nov 2026: "everyone will get it"); a hairline square as the
        # tabs' height, red only under the mouse (a solid red block looked lame: the user, 29 Nov 2026)
        # ('×' is Latin-1: in the game's font, as 'é' / 'ü' are)
        close = btn('close', '×', bg='-', hov=ACC, foc=ACC, fg=SOFT, hfg=WHITE, sz=26, f='medium', p=[12, 0, 12, 2],
                    r=2, ol=LINE2, va='c')
        return row(logo, sp(22), row(*tabs, va='c'), sp(fill=1), who, close)

    def dialog_node(self):
        d = self.dialog
        if not d:
            return None
        lines = [txt(x, 20, 'medium', SOFT, wrap=True, pad=[0, 10, 0, 0]) for x in d.get('lines', []) if x]
        field = None
        if 'field' in d:
            field = box(edit('dialog.words', d.get('field') or '', '', fill=1), bg=PANEL2, p=[12, 8, 12, 8], r=2,
                        ol=LINE2, pad=[0, 14, 0, 0])
        buttons = []
        if d.get('go'):
            buttons.append(primary('go', d['go'][0]))
            buttons.append(sp(14))
        buttons.append(quiet('cancel', d.get('cancel') or _('CANCEL')))
        return size(box(col(txt(d.get('title', ''), 30, 'bold', WHITE, wrap=True), *lines, field,
                            row(*buttons, pad=[0, 26, 0, 0])),
                        bg=PANEL, p=[32, 26, 32, 28], r=4, ol=LINE2), w=760)
