"""CAREER's data in the app (server src/career.js): the driver's career as GET /api/career has it (the season, the
championship and its standings, the calendar, the sponsor with its target and rival, the cars, the money, the news), fetched in a
thread and kept for the in-game pages (ig_career.py), and the actions (start, sign, buy, repair...) posted the same way:
each answer is the career as it is after it.

A career round is an event like any other in RALLIES: DRIVE there (or on CAREER's NEXT RALLY) sets it up with the career car
(leagueui._league_car) and its damage at SS1's Service Park (leagueui.career_damage)."""
import re
import threading
import time

from . import leagues
from .api import ApiError
from .i18n import _

REFRESH_S = 60.0
# every part the game keeps a life for, by the names it uses (read off a car retired in a career rally, 17 Dec 2026: till
# then only the first three were known here, and SUSPENSIONFRONTRIGHT was drawn over its own bar)
PART_NAMES = {'Engine': _('Engine'), 'GearBox': _('Gearbox'), 'Radiator': _('Radiator'), 'Turbo': _('Turbo'), 'Intercooler': _('Intercooler'),
              'Exhaust': _('Exhaust'), 'Clutch': _('Clutch'), 'Bodywork': _('Bodywork'), 'WindShield': _('Windscreen'), 'Gauge': _('Gauges'),
              'FrontLights': _('Front lights'), 'RearLights': _('Rear lights'), 'AdditionalLights': _('Extra lights')}
PART_KINDS = (('WheelGeometry', _('Geometry')), ('Suspension', _('Suspension')), ('Brake', _('Brake')), ('Differential', _('Differential')))
CORNERS = (('FrontLeft', _('FL')), ('FrontRight', _('FR')), ('RearLeft', _('RL')), ('RearRight', _('RR')))
# (the differentials named whole: 'front' alone is WATCH's word for the car in the lead, one English text with one
# translation; found translating, 21 Dec 2026)
DIFFS = (('Front', _('Front differential')), ('Rear', _('Rear differential')), ('Center', _('Centre differential')))
LEDGER_NAMES = {
    'start': _('Savings'), 'finish': _('Sponsor: finish'), 'target': _('Sponsor: target'), 'rival': _('Sponsor: rival'),
    'prize': _('Prize money'), 'season': _('Season prize'), 'promotion': _('Promotion'), 'licence': _('Licence'), 'gold': _('Licence gold'),
    'bonus': _('Better contract'), 'pack': _('Packs opened'), 'packcash': _('Cash from packs'),
    'medal': _('Licence medal'), 'rent': _('Car borrowed'),
    'goldlicence': _('Gold licence'), 'side': _('Side event'), 'sale': _('Car sold'),
    'service': _('Service Park'), 'garage': _('Garage'), 'recovery': _('Recovery truck'), 'car': _('Car bought'),
    'press': _('Interview'), 'auction': _('Won at auction'), 'commission': _('Auction house commission'), 'adjust': _('Adjustment'),
}


def eur(n, sign=False):
    """'€12,400' (sign: '+€500' / '-€500'; a hyphen: the game's font has no minus sign, test_ingame_glyphs.py)."""
    n = int(round(n or 0))
    s = '€{:,}'.format(abs(n))
    return ('+' if n > 0 else '-' if n < 0 else '') + s if sign else ('-' + s if n < 0 else s)


def part_name(p):
    """A part's name: 'Gearbox', 'Suspension FL'; one not known here, its own name with its words apart."""
    if p in PART_NAMES:
        return PART_NAMES[p]
    if 'Differential' in p:
        whole = next((w for k, w in DIFFS if k in p), None)
        if whole:
            return whole
    for key, kind in PART_KINDS:
        if key in p:
            at = next((w for k, w in CORNERS if k in p), '')
            return ('%s %s' % (kind, at)).strip()
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', str(p))


def condition_words(cond):
    """'ENGINE 62 % · RADIATOR 80 %' (the parts not new), or 'AS NEW'."""
    rows = sorted((k, v) for k, v in (cond or {}).items() if isinstance(v, (int, float)) and v < 99.95)
    return ' · '.join('%s %d %%' % (part_name(k).upper(), round(v)) for k, v in rows) or _('AS NEW')


def worst(cond):
    """The lowest part life (100: as new)."""
    vals = [v for v in (cond or {}).values() if isinstance(v, (int, float))]
    return min(vals) if vals else 100


class Career:
    def __init__(self, app):
        self.app = app
        self.data = None             # GET /api/career (None: not in yet; {'closed': True}: CAREER not open yet)
        self.standings = {}          # champ -> GET /api/career/standings
        self.lots = {}               # lot id -> GET /api/career/lot (its bids, its model's last sales)
        self.msg = ''                # the last action's word (an error, or what was done)
        self.ok = None               # True: done; False: the server said no; None: on its way
        self.busy = False
        self._at = -1e9
        self._fetching = False

    # ---- the career
    def refresh(self, force=False):
        a = self.app
        if force:
            self._at = -1e9                      # (one on its way now may have been asked too early: once more after it)
        if self._fetching or (not force and time.monotonic() - self._at < REFRESH_S) or not a.api.configured:
            return
        self._at, self._fetching = time.monotonic(), True

        def go():
            try:
                d = a.api.career()
            except ApiError as e:
                # (404: CAREER not open on the server yet, CAREER_FROM: said on the page instead of loading for ever)
                d = {'closed': True} if e.code == 404 else None
            except Exception:
                d = None
            finally:
                self._fetching = False
            if d is not None:
                a.root.after(0, self._take, d)
        threading.Thread(target=go, daemon=True).start()

    def _take(self, d):
        self.data = d

    def standings_of(self, champ, grp=1, page=1, who='all'):
        """A page of a championship group's standings (api.career_standings; fetched in a thread; None until in)."""
        k = '%s:%d:%s:%s' % (champ, int(grp or 1), page, who)
        s = self.standings.get(k)
        if s is not None and time.monotonic() - s.get('_at', 0) < REFRESH_S:
            return s
        if not self.standings.get('_busy_' + k):
            self.standings['_busy_' + k] = True

            def go():
                try:
                    r = self.app.api.career_standings(champ, grp, page, who)
                    r['_at'] = time.monotonic()
                    self.standings[k] = r
                except Exception:
                    pass
                finally:
                    self.standings.pop('_busy_' + k, None)
            threading.Thread(target=go, daemon=True).start()
        return s

    def lot_of(self, lot_id):
        """A lot's bids and its model's last sales (fetched in a thread when its page opens; None until in)."""
        k = str(lot_id)
        s = self.lots.get(k)
        if s is not None and time.monotonic() - s.get('_at', 0) < REFRESH_S:
            return s
        if not self.lots.get('_busy_' + k) and str(lot_id).isdigit():
            self.lots['_busy_' + k] = True

            def go():
                try:
                    r = self.app.api.career_lot(int(lot_id))
                    r['_at'] = time.monotonic()
                    self.lots[k] = r
                except Exception:
                    pass
                finally:
                    self.lots.pop('_busy_' + k, None)
            threading.Thread(target=go, daemon=True).start()
        return s

    def watching(self):
        """The car models watched (ids): the overview's watch list, the auction house's own."""
        d = self.data or {}
        return set((d.get('watch') or {}).get('cars') or []) | set((d.get('auction') or {}).get('watching') or [])

    def open_press(self):
        """The first interview waiting for answers, or None."""
        return next(iter(((self.data or {}).get('press') or {}).get('open') or []), None)

    def act(self, what, body=None, done=None, then=None):
        """POST /api/career/<what>: the career after it (or the server's no, in msg). done: the word once it is done;
        (or done(the career after it) -> the word); then(): called on the UI thread after it (the events refreshed: a car changed, a round's entry...)."""
        if self.busy:
            return
        self.busy, self.msg, self.ok = True, _('Please wait…'), None
        a = self.app

        def go():
            try:
                d = a.api.career_post(what, body or {})
                a.root.after(0, self._acted, d, done or '', then)
            except ApiError as e:
                a.root.after(0, self._failed, str(e))
            except Exception as e:  # noqa: BLE001  (the network: said on the page)
                a.root.after(0, self._failed, str(e) or _('no answer'))
        threading.Thread(target=go, daemon=True).start()

    def _acted(self, d, done, then):
        self.busy, self.data, self.msg, self.ok = False, d, done(d) if callable(done) else done, True
        self._at = time.monotonic()
        self.lots = {k: v for k, v in self.lots.items() if k.startswith('_busy_')}   # (a bid: the lots' bids anew)
        if then:
            then()
        refresh = getattr(self.app, 'refresh_leagues', None) or getattr(self.app, '_refresh_leagues', None)
        if callable(refresh):            # (the rounds' budget and car on the RALLIES list as they are now)
            try:
                refresh()
            except Exception:  # noqa: BLE001
                pass

    def _failed(self, text):
        self.busy, self.msg, self.ok = False, text, False

    # ---- what the pages ask
    @property
    def started(self):
        return bool((self.data or {}).get('started'))

    def me(self):
        return (self.data or {}).get('me') or {}

    def car(self, cid):
        return next((c for c in (self.data or {}).get('cars') or [] if c.get('id') == cid), None)

    def active_car(self):
        return next((c for c in (self.data or {}).get('cars') or [] if c.get('active')), None)

    def preseason_event(self):
        """The preseason's rally (the server's src/careerpreseason.js) as the RALLIES list has it, or None."""
        r = (self.data or {}).get('preseason')
        if not r:
            return None
        ev_of = getattr(self.app, '_league_event', None)
        return ev_of(r['eventId']) if callable(ev_of) else None

    @staticmethod
    def run_of(mine, ev):
        """My run of a career rally: the overview's (`mine`), or the RALLIES list's entry (`ev`) when that is further on. The
        overview can be from before the stage just driven, the list has it at the finish line (osiek, 24 Dec 2026: the
        Warm-Up finished, its page still at 7 / 8)."""
        mine = mine or {}
        e = (ev or {}).get('entry') or {}
        done, was = max(0, (e.get('done') or 0) - leagues.shakedown_of(ev)), mine.get('done') or 0   # (the shakedown: none of them)
        if done > was or (done == was and e.get('status') == 'finished' and mine.get('status') == 'running'):
            return dict({k: v for k, v in mine.items() if k != 'warming'}, status=e.get('status'), done=done)
        if mine.get('warming') and (e.get('done') or 0) >= leagues.shakedown_of(ev) > 0:
            return dict(mine, warming='over')    # (the shakedown behind me: the overview is from before it)
        return mine

    def round_event(self):
        """This week's round as the RALLIES list has it (its budget, entry, DRIVE), or None."""
        r = (self.data or {}).get('round')
        if not r:
            return None
        ev_of = getattr(self.app, '_league_event', None)
        return ev_of(r['eventId']) if callable(ev_of) else None
