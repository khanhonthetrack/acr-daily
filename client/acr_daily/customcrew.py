"""A CUSTOM crew event's co-driver (MULTIPLAYER > CUSTOM, server src/customevents.js): the two sign up as a crew, the
driver drives the session's stages as any entrant, the co-driver watches the driver's car from the passenger seat
(ig_watch.start_ranked crew=...) with the stage's pace notes over it, as the CODRIVER daily's co-driver does (the same
notes panel and keys: ig_copilot.overlay, copilot.Copilot.key). No lobby and no link of its own: the session is the
crew's, its relay room the session's ('live:<event>')."""
from .copilot import Copilot


class CustomCrew(Copilot):
    MODE = 'custom'
    HOLD = False

    def __init__(self, app, key, no, crew):
        super().__init__(app)
        self.key_ = key                  # the session (series, starts)
        self.no = no                     # the stage watched (1..)
        self.driver = crew.get('driver')
        self.notes = list(crew.get('notes') or [])
        self.lobby = {'myRole': 'codriver', 'state': 'started', 'id': None}

    def role(self):
        return 'codriver'

    def started(self):
        return True

    def room(self):
        return None                      # (the session's room: watch.room, 'live:<event>')

    def mod_on(self):
        return False                     # (the driver's game's own co-driver is the driver's to keep off)

    def on_my_stage(self):
        w = getattr(self.app, 'watch', None)
        ev = getattr(w, 'event', None) if w is not None and w.on else None
        return bool(ev and (ev.get('crew') or {}).get('driver') == self.driver)

    def partner(self):
        return {'steamId': self.driver, 'role': 'driver'}

    def tick(self, now=None):
        pass                             # (nothing to poll: the session is polled by MULTIPLAYER)

    def speakers(self):
        return []

    def link_text(self):
        return ''

    def refresh(self, force=False):
        pass


def begin(a, key, no, crew):
    """The co-driver's crew for stage no of session key (ig_watch.start_ranked)."""
    a.custom_crew = CustomCrew(a, key, no, crew)
    return a.custom_crew


def owner(a):
    """The CUSTOM crew while its co-driver watches the driver's car, else None (ttui.crew_owner)."""
    c = getattr(a, 'custom_crew', None)
    return c if isinstance(c, CustomCrew) and c.on_my_stage() else None
