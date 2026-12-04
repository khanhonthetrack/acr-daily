"""Which live relay the app connects to: ACR Daily's own, or the COMMUNITY SERVER the event picked (server
src/relays.js, acrdaily.com/servers; the user, 4 Dec 2026: "Build community relay servers and dedicated servers app").

A championship (and its rallies' events) or a custom event can send its drivers' ghost cars, WATCH and crew voice
through a server a player or a club runs (live/acrserver.py, live/relay.py). The app asks ACR Daily which one for the
room it is in (eventroom.py: 'ev:<event>', 'live:<event>'; a custom crew's 'cu:<custom event>'), on a thread of its own,
and keeps the answer a while; until it knows, and for everything else (the dailies, time trials, free practice), ACR
Daily's relay. The ticket is then asked for that server (api.live_ticket(relay=id)): no other relay takes it.
"""
import re
import threading
import time

ASKED = re.compile(r'^(ev|live|cu):\d{1,12}$')
KEEP_S = 600.0          # an answer kept this long
RETRY_S = 60.0          # a failed question asked again after this long


def key_of(app):
    """The room whose server counts now, or None (ACR Daily's relay): a custom crew's event ('cu:<id>': its voice
    goes through the same server for both of the crew, in the menus too), else the relay room when it is an event's."""
    owner = getattr(app, 'crew_owner', None)
    try:
        owner = owner() if callable(owner) else None
    except Exception:
        owner = None
    key = getattr(owner, 'key_', None) if owner is not None else None
    m = re.match(r'^cu(\d{1,12})$', str(key[0])) if isinstance(key, (tuple, list)) and key else None
    if m:
        return 'cu:' + m.group(1)
    room_now = getattr(app, 'room_now', None)
    try:
        room = room_now() if callable(room_now) else None
    except Exception:
        room = None
    return room if isinstance(room, str) and ASKED.match(room) else None


class Picker:
    """relay_for(key) -> {id, name, url} or None, never waiting: an answer not known yet is asked for on a thread
    (ask(key) -> the server's answer; an exception: asked again after RETRY_S)."""

    def __init__(self, ask, clock=time.monotonic, spawn=None):
        self.ask, self.clock = ask, clock
        self.known = {}                  # key -> (relay or None, when, good)
        self.asking = set()
        self.lock = threading.Lock()
        self.spawn = spawn or (lambda f: threading.Thread(target=f, name='relay-pick', daemon=True).start())

    def relay_for(self, key):
        if not key:
            return None
        now = self.clock()
        with self.lock:
            hit = self.known.get(key)
            fresh = hit is not None and now - hit[1] < (KEEP_S if hit[2] else RETRY_S)
            if not fresh and key not in self.asking:
                self.asking.add(key)
                self.spawn(lambda: self._fetch(key))
            return hit[0] if hit is not None else None

    def _fetch(self, key):
        try:
            r = self.ask(key)
            good = True
            r = r if isinstance(r, dict) and r.get('id') and str(r.get('url', '')).startswith(('ws://', 'wss://')) else None
        except Exception:
            r, good = None, False
        with self.lock:
            old = self.known.get(key)
            self.known[key] = (r if good else (old[0] if old else None), self.clock(), good)
            self.asking.discard(key)
