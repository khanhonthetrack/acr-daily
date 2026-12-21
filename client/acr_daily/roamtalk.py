"""The school's free drive, together (the user, 17 Dec 2026: "add a proximity based chat for the freeroam"): what goes
between the drivers there, through the live relay's room of the school (school.ROAM: its 'x' messages go to everyone in
it, live/relay.py X_ROOMS), each message 'S' + a kind:

    Sj<json>     a game's or the chat's: {'k': 'chat', 'b': words} (everyone in the school's free drive sees it),
                 {'k': 'cm', ...} CAT AND MOUSE's round (catmouse.py)
    Sv<base64>   voice: voice.py's packets, heard louder the nearer (VOICE_NEAR_M full, VOICE_FAR_M silent)

The voice: COPILOT's settings (copilot.settings_of: push to talk on its key, V unless changed, or an open mic; the
microphone; the volume), its own switch in the school (school.opts 'voice'). No rally intercom on it: voices as they are.
"""
import base64
import json
import math
import time
from collections import deque

from .i18n import _

VOICE_NEAR_M, VOICE_FAR_M = 40.0, 300.0     # (wider: the user, 17 Dec 2026, "Increase proximity of the voice chat")
KEEP = 40
SHOWN_S = 60.0                     # a line on screen this long


def voice_gain(m):
    """How loud a driver m metres away is heard: 1 near, nothing past VOICE_FAR_M, smoothly between."""
    if m is None or m >= VOICE_FAR_M:
        return 0.0
    if m <= VOICE_NEAR_M:
        return 1.0
    f = 1.0 - (m - VOICE_NEAR_M) / (VOICE_FAR_M - VOICE_NEAR_M)
    return f * f


def my_pos(app):
    f = getattr(app, 'last_frame', None)
    return (f.x, f.z) if f is not None else None


def others(app, now=None):
    """The drivers in the school's room with me: {Steam id: {'name', 'x', 'z', 'id'}} (where their cars are drawn)."""
    now = time.monotonic() if now is None else now
    live = getattr(getattr(app, 'ghostcars', None), 'live', None)
    out = {}
    if live is None:
        return out
    try:
        ds = live.others(now)
    except Exception:
        return out
    for d in ds:
        sid = str(getattr(d, 'sid', '') or '')
        try:
            p = d.pose(now)
        except Exception:
            p = None
        if not sid or p is None:
            continue
        out[sid] = {'name': getattr(d, 'name', '') or '?', 'x': p[0], 'z': p[2], 'h': p[1], 'id': getattr(d, 'id', None)}
    return out


class RoamTalk:
    def __init__(self, app):
        self.app = app
        self.lines = deque(maxlen=KEEP)   # {'sid', 'name', 'body', 'm', 'at'}
        self.voice = None
        self._wired = None
        self._prev = None
        self.handlers = {}                # kind -> fn(sid, name, dict): catmouse.py's 'cm'
        self.names = {}                   # Steam id -> name (from the relay's drivers)

    def live(self):
        from . import school
        link = getattr(getattr(self.app, 'ghostcars', None), 'live', None)
        if link is None or getattr(link, 'room', None) != school.ROAM:
            return None
        return link

    # ---- the relay's messages
    def _wire(self, link):
        if link is None or (self._wired is link and getattr(link.on_crew, '_roamtalk', False)):
            return
        self._wired = link
        self._prev = link.on_crew if not getattr(link.on_crew, '_roamtalk', False) else None   # (a crew's: kept)

        def got(sid, b):
            if isinstance(b, str) and b[:1] == 'S':
                self.got(sid, b[1:])
            elif self._prev is not None:
                self._prev(sid, b)
        got._roamtalk = True
        link.on_crew = got

    def got(self, sid, b, now=None):
        now = time.monotonic() if now is None else now
        kind, body = b[:1], b[1:]
        if kind == 'v':
            v = self.voice
            if v is not None:
                try:
                    v.heard(base64.b64decode(body), seat=sid)
                except (ValueError, TypeError):
                    pass
            return
        if kind != 'j':
            return
        try:
            d = json.loads(body)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        name = self.names.get(sid) or str(d.get('n') or '?')[:24]
        if d.get('k') == 'chat':                 # (everyone in the school's free drive: the user, 17 Dec 2026, "Have a
            #                                       global chat. But proximity VOICECHAT")
            self.lines.append({'sid': sid, 'name': name, 'body': str(d.get('b') or '')[:200], 'at': now})
            return
        fn = self.handlers.get(d.get('k'))
        if fn is not None:
            fn(sid, name, d)

    def send(self, d):
        link = self.live()
        if link is None:
            return False
        d = dict(d, n=self.app.s.get('name') or '')
        return link.send_crew('Sj' + json.dumps(d, separators=(',', ':')))

    def say(self, words, now=None):
        """A line typed on the stage (ig_chat: T, Enter): to those near me, and in my own list."""
        words = ' '.join((words or '').split())[:200]
        me = my_pos(self.app)
        if not words or me is None:
            return False
        ok = self.send({'k': 'chat', 'b': words, 'x': round(me[0], 1), 'z': round(me[1], 1)})
        self.lines.append({'sid': str(self.app.s.get('steamId') or ''), 'name': self.app.s.get('name') or _('You'),
                           'body': words, 'm': 0.0, 'at': time.monotonic() if now is None else now,
                           'note': None if ok else _('not sent: nobody else here')})
        return ok

    def shown(self, now=None):
        now = time.monotonic() if now is None else now
        return [x for x in self.lines if now - x['at'] < SHOWN_S]

    # ---- every tick (ingameapp.step)
    def tick(self, now=None):
        from . import school
        now = time.monotonic() if now is None else now
        link = self.live()
        self._wire(link)
        try:
            roaming = school.roaming(self.app)
        except Exception:
            roaming = False
        want_voice = bool(link is not None and roaming and school.opts(self.app.s).get('voice', True))
        if want_voice:
            from .copilot import settings_of
            c = settings_of(self.app.s)
            want_voice = c['talk'] != 'off'
        if want_voice and self.voice is None:
            self._start_voice()
        elif not want_voice and self.voice is not None:
            self.voice.close()
            self.voice = None
        ds = others(self.app, now)
        for sid, d in ds.items():
            self.names[sid] = d['name']
        v = self.voice
        if v is not None:
            me = my_pos(self.app)
            gains = {}
            for sid, d in ds.items():
                gains[sid] = voice_gain(math.hypot(d['x'] - me[0], d['z'] - me[1]) if me else None)
            v.seat_gain = gains
            from .copilot import settings_of
            c = settings_of(self.app.s)
            v.mode, v.gain = c['talk'], c['gain']

    def _start_voice(self):
        from .copilot import settings_of
        from .voice import Voice, key_held
        c = settings_of(self.app.s)

        def send(pkt):
            link = self.live()
            if link is not None:
                link.send_crew('Sv' + base64.b64encode(pkt).decode())
        try:
            self.voice = Voice(send, held=lambda: key_held(settings_of(self.app.s)['key']), mode=c['talk'], gain=c['gain'],
                               radio=False, mic_name=c['mic'], mic_gain=c['micgain'], seat='me')
            self.voice.seat_gain, self.voice.seat_default = {}, 0.0
        except Exception:
            self.voice = None

    def talking_ids(self, now=None):
        """The live cars (their ghost ids) whose drivers are heard now: a mic beside their name over the car (ghostui
        _write_ingame, hud.lua; the user, 17 Dec 2026: "the nickname of the person is like 'MaybeIWill <mic>'")."""
        v = self.voice
        if v is None:
            return set()
        heard = {s for s in v.speaking() if s != 'me' and v.seat_gain.get(s, 0) > 0.01}
        if not heard:
            return set()
        return {o['id'] for sid, o in others(self.app, now).items() if sid in heard and o.get('id') is not None}

    def speaking(self):
        """The names heard now (and 'You' while I talk)."""
        v = self.voice
        if v is None:
            return []
        out = []
        for s in v.speaking():
            if s == 'me':
                out.append(_('You'))
            elif v.seat_gain.get(s, 0) > 0.01:
                out.append(self.names.get(s, '?'))
        return out

    def close(self):
        if self.voice is not None:
            self.voice.close()
            self.voice = None
