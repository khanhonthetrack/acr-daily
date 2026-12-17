"""A CUSTOM crew event's crew (MULTIPLAYER > CUSTOM, server src/customevents.js): the two sign up as a crew, the driver
drives the session's stages as any entrant, the co-driver watches the driver's car from the passenger seat
(ig_watch.start_ranked crew=...) with the stage's pace notes over it, as the CODRIVER daily's co-driver does (the same
notes panel and keys: ig_copilot.overlay, copilot.Copilot.key). No lobby of its own: the session is the crew's, its relay
room the session's ('live:<event>').

Both apps keep one while the session runs (sync, from every poll of the session's view): the voice between the two
(crew.Crew, its link details through the session's 'signal' step, the relay's crew room cp:<ROOM_BASE + n> when the
apps can't reach each other directly), and the game's own co-driver kept off on the crew's stages (the mod's 'copilot'
state, ingameapp.state): the driver's while they drive a stage of it, the co-driver's while they co-drive. Gaps found
4 Dec 2026: none of that was there, the co-driver alone with the notes and the driver with the game's co-driver on."""
import json
import time
import zlib

from .copilot import STATUS_S, Copilot

ROOM_BASE = 900000000000           # the relay's crew room (relay.py CREW_ROOM: cp:<up to 12 digits>): far above COPILOT's
                                   # cp:<lobby> and CASUAL's cp:<1000000 + lobby>
EARLY_MS = 15 * 60 * 1000          # the voice on this long before the start (the two can talk it over)


def room_number(key, driver):
    """The crew's room number, the same in both apps: the session and the driver's Steam id."""
    return ROOM_BASE + zlib.crc32(('%s|%s|%s' % (key[0], key[1], driver)).encode('utf-8'))


class CustomCrew(Copilot):
    MODE = 'custom'
    HOLD = False

    def __init__(self, app, key, role, partner):
        super().__init__(app)
        self.key_ = key                  # the session (series, starts)
        self.no = None                   # the stage co-driven (1..), while the co-driver watches
        self.role_ = role
        self.mate = dict(partner or {})  # {steamId, name}
        self.driver = self.mate.get('steamId') if role == 'codriver' else str(app.s.get('steamId') or '')
        self.lobby = {'myRole': role, 'state': 'started', 'id': room_number(key, self.driver), 'signal': None}
        self.told = set()                # (the driver's turns told to the co-driver: _tell_turn)

    # ---- what the pages and the mod ask
    def role(self):
        return self.role_

    def started(self):
        return True

    def room(self):
        return None                      # (the ghost cars' room stays the session's: liverallyui.room_now)

    def crew_room(self):
        return 'cp:%d' % self.lobby['id']

    def mod_on(self):
        """The game's own co-driver kept off: the driver's on the session's stages, the co-driver's while co-driving."""
        return self.on_my_stage()

    def on_my_stage(self):
        a = self.app
        if self.role_ == 'driver':
            f = getattr(a, '_lr_following', None)
            try:
                return bool(f is not None and f() == self.key_)
            except Exception:
                return False
        w = getattr(a, 'watch', None)
        ev = getattr(w, 'event', None) if w is not None and w.on else None
        return bool(ev and (ev.get('crew') or {}).get('driver') == self.driver)

    def partner(self):
        return dict(self.mate, role='codriver' if self.role_ == 'driver' else 'driver')

    def speaking(self):
        v = self.voice
        if v is None:
            return []
        from .i18n import _
        return [_('You') if s == 'me' else self.mate.get('name') or '?' for s in sorted(v.speaking(), key=str)]

    def link_text(self):
        return Copilot.link_text(self)

    def status_line(self):
        return {True: '1', False: '0', None: '-'}[self.game_codriver_off()]

    def watch_run(self, t, j, evs):
        return []                        # (no time trial of its own: the session's stages are judged as any entrant's)

    def on_result(self, result):
        pass

    def refresh(self, force=False):
        pass

    # ---- the voice
    def _publish(self, lid, sid, data):
        """My link details, for my partner (the session's 'signal' step: the server keeps them on my sign-up)."""
        try:
            self.app.api.live_custom(self.key_[0], self.key_[1], 'signal', {'signal': json.loads(data)})
        except Exception:
            pass

    def take(self, view):
        """The session's view, polled: my partner's link details in it."""
        sig = ((view or {}).get('crew') or {}).get('signal')
        if sig and sig != self.lobby.get('signal'):
            self.lobby['signal'] = sig
            self._signals_in(self.lobby)

    def tick(self, now=None):
        """(ingameapp.step) The relay's crew room joined and the link tied to it; my game's own co-driver told."""
        now = time.monotonic() if now is None else now
        if self.crew is None:
            return
        link = getattr(getattr(self.app, 'ghostcars', None), 'live', None)
        if link is not None and hasattr(link, 'set_crew'):
            link.set_crew(self.crew_room())
        self.crew.wire()
        if now - self._status_at >= STATUS_S:
            self._status_at = now
            self.crew.send_status(self.status_line())
        if self.capturing:
            self._capture_tick(now)

    def close(self):
        self.stop_link()
        link = getattr(getattr(self.app, 'ghostcars', None), 'live', None)
        if link is not None and hasattr(link, 'set_crew') and getattr(link, 'crew_room', None) == self.crew_room():
            link.set_crew(None)


def _on(view):
    """The crew on: from EARLY_MS before the start until the results are out; paired (the voice), or a driver alone
    (4 Dec 2026: drivers without a co-driver start too; the game's own co-driver kept off for them as well: no notes
    but from a phone, their QR)."""
    v = view or {}
    c = v.get('crew') or {}
    paired = linked(c)
    alone = not paired and c.get('role') == 'driver'
    if not (paired or alone) or v.get('resultsOut'):
        return False
    if v.get('phase') == 'running':
        return True
    starts, now = v.get('starts') or v.get('firstStart'), v.get('now')
    return v.get('phase') == 'signup' and bool(starts and now) and starts - now <= EARLY_MS


def linked(c):
    """The partner of a crew who is in the game too, with a voice to link to: {steamId, name}, or {} (no partner yet, or a
    co-driver on a phone: docs/party-mode.md)."""
    p = (c or {}).get('partner') or {}
    return p if (c or {}).get('paired') and p.get('steamId') and not p.get('phone') else {}


def sync(a, key, view):
    """(liverallyui._lr_set_session) A CUSTOM session's view in: my crew's link and voice started, kept, or ended."""
    if not str(key[0]).startswith('cu') or view is None:
        return
    cur = getattr(a, 'custom_crew', None)
    mine = cur if isinstance(cur, CustomCrew) and cur.key_ == key else None
    if not _on(view):
        if mine is not None:
            mine.close()
            a.custom_crew = None
        return
    c = view['crew']
    role = c.get('role') or 'driver'
    p = linked(c)                                # (alone: nobody; the one asked is no partner yet)
    if mine is not None and (mine.role_ != role or mine.mate.get('steamId') != p.get('steamId')):
        mine.close()
        mine = None
    if mine is None:
        if isinstance(cur, CustomCrew):          # (another session's crew: one at a time)
            cur.close()
        mine = a.custom_crew = CustomCrew(a, key, role, p)
    mine.mate.update(p)
    if not p.get('steamId'):
        return                                    # (a driver alone: the game's co-driver off, no link, no microphone)
    if mine.crew is None:
        try:
            mine.start_link()
        except Exception as e:
            from . import waiting
            waiting.note('custom crew link: %r' % (e,))
    mine.take(view)
    if role == 'codriver':
        _tell_turn(a, mine, view)


def _tell_turn(a, mine, view):
    """The co-driver told once when their driver's turn on a stage comes and they aren't beside them yet (the driver's
    app tells the driver; nothing told the co-driver, 4 Dec 2026)."""
    nxt = (view.get('crew') or {}).get('driverNext') or {}
    if nxt.get('state') != 'turn' or nxt.get('no') is None or mine.on_my_stage():
        return
    no = int(nxt['no']) + 1
    if no in mine.told:
        return
    mine.told.add(no)
    from .i18n import _
    name = (view.get('event') or {}).get('name') or 'ACR DAILY'
    text = _('Your driver\'s turn on SS%d: CO-DRIVE (MULTIPLAYER › CUSTOM).') % no
    try:
        a.sub_l.configure(text='%s: %s' % (name, text))
    except Exception:
        pass
    notify = getattr(a, '_notify', None)
    if notify is not None:
        try:
            notify(True, name, text)
        except Exception:
            pass


def key_of(a):
    """The session my crew is in (polled while the crew is on, the pages closed too), else None."""
    c = getattr(a, 'custom_crew', None)
    return c.key_ if isinstance(c, CustomCrew) else None


def begin(a, key, no, crew):
    """The co-driver's stage no of session key (ig_watch.start_ranked): its notes on my crew (made here when the session's
    view hasn't made it yet)."""
    c = getattr(a, 'custom_crew', None)
    if not (isinstance(c, CustomCrew) and c.key_ == key and c.role_ == 'codriver'):
        if isinstance(c, CustomCrew):
            c.close()
        c = a.custom_crew = CustomCrew(a, key, 'codriver', {'steamId': crew.get('driver'), 'name': crew.get('name')})
    c.no = no
    c.notes = list(crew.get('notes') or [])
    c.cursor = 0
    return c


def owner(a):
    """The CUSTOM crew while it is on the crew's stage, or while its voice is on (the crew room is its then, not the
    other modes': ttui.crew_owner), else None."""
    c = getattr(a, 'custom_crew', None)
    return c if isinstance(c, CustomCrew) and (c.on_my_stage() or c.crew is not None) else None


def crew_name(row, view):
    """A crew event's entrant as the lists and results write it (the user, 4 Dec 2026: "the codriver should also be
    listed in the list and in results ... this is a team competition"): 'Driver / Co-driver', or 'Driver · alone';
    any other event's: the driver's name."""
    name = (row or {}).get('name') or '?'
    if not ((view or {}).get('custom') or {}).get('crew'):
        return name
    co = (row or {}).get('codriver') or {}
    from .i18n import _
    if co:
        return '%s / %s' % (name, co.get('name') or '?')
    # (before the start a co-driver may still come; from it, the driver is alone)
    return '%s · %s' % (name, _('alone') if (view or {}).get('eventId') else _('no co-driver yet'))
