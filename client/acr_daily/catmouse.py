"""CAT AND MOUSE in the school's free drive (the user, 17 Dec 2026): one driver is the mouse, the others the cats. Who
plays: those parked in the meeting circle on the TARMAC PLAZA (CIRCLE_M around its spawn point), two or more. The
round: COUNT_S to go (everyone still in the circle), then the mouse runs; the cats are let go HEAD_S later; a cat
within CATCH_M of the mouse catches it (the cats win); the mouse still free after ROUND_S wins. Then END_S of the
result, and the next round with the next mouse (in turn) for whoever is in the circle again.

One app runs a round: the host, the driver in the circle with the lowest Steam id. It judges where everyone is (its own
car from the telemetry, the others' from the relay: a second or so late, so CATCH_M is generous) and says the round's
state to everyone in the school's room twice a second (roamtalk.py: {'k': 'cm', ...}); the others show it as said. The
host gone quiet for STALE_S: the round is off.
"""
import math
import time

from .i18n import _

CIRCLE_M = 30.0
GATHER_S = 5.0                      # two or more in the circle this long: the round is set up
COUNT_S = 10.0
HEAD_S = 10.0
ROUND_S = 180.0
CATCH_M = 10.0
END_S = 10.0
SAY_S = 0.5
STALE_S = 4.0
PLAZA = 'tarmac_plaza'


def in_circle(pos, centre):
    return pos is not None and centre is not None and math.hypot(pos[0] - centre[0], pos[1] - centre[1]) <= CIRCLE_M


class CatMouse:
    def __init__(self, app, talk, roam):
        self.app, self.talk, self.roam = app, talk, roam
        talk.handlers['cm'] = self.got
        self.state = None                 # the round as said (by the host, or by me as the host): see _say
        self.state_at = -1e9
        self.host = False
        self.gather_since = None
        self.round_no = 0
        self.mice = {}                    # Steam id -> rounds as the mouse (the host's, to take turns)
        self._said = -1e9
        self._played = None
        self.positions_cache = {}         # (where everyone was at the last tick: roamworld's mark over the mouse)

    def me(self):
        return str(self.app.s.get('steamId') or '')

    def centre(self):
        return (self.roam.spawns or {}).get(PLAZA) if self.roam is not None else None

    def got(self, sid, name, d):
        if self.host:
            return                        # (mine is the round: another host's word is old; the lowest id hosts)
        self.state, self.state_at = d, time.monotonic()

    def positions(self, now):
        """{Steam id: (x, z, name)}: me (telemetry) and the others in the room (the relay)."""
        from . import roamtalk
        out = {sid: (d['x'], d['z'], d['name'], d.get('h', 0.0)) for sid, d in roamtalk.others(self.app, now).items()}
        me = roamtalk.my_pos(self.app)
        if me is not None and self.me():
            f = getattr(self.app, 'last_frame', None)
            out[self.me()] = (me[0], me[1], self.app.s.get('name') or _('You'), getattr(f, 'y', 0.0) or 0.0)
        return out

    # ---- every tick (ingameapp.step)
    def tick(self, now=None):
        now = time.monotonic() if now is None else now
        roam = self.roam
        if roam is None or not roam.on:
            self.host, self.gather_since = False, None
            return
        pos = self.positions_cache = self.positions(now)
        c = self.centre()
        circle = sorted(sid for sid, p in pos.items() if in_circle(p, c))
        st = self.state
        if st is not None and not self.host and now - self.state_at > STALE_S:
            self.state = st = None        # (its host gone)
        if st is None or st.get('ph') == 'done':
            # nobody's round: the lowest id in the circle hosts one when two or more have been there GATHER_S
            if len(circle) >= 2 and circle[0] == self.me():
                if self.gather_since is None:
                    self.gather_since = now
                if now - self.gather_since >= GATHER_S:
                    self._new_round(circle, pos, now)
            else:
                self.gather_since = None
                self.host = False
            return
        if self.host:
            self._host_tick(st, pos, now)
        me = self.me()
        if st.get('ph') == 'end' and (me == st.get('mouse') or me in (st.get('cats') or ())) and self._played != st.get('r'):
            self._played = st.get('r')
            roam.catmouse_played()

    def _new_round(self, circle, pos, now):
        self.round_no += 1
        mouse = min(circle, key=lambda s: (self.mice.get(s, 0), circle.index(s) - self.round_no % len(circle)))
        self.mice[mouse] = self.mice.get(mouse, 0) + 1
        self.host, self.gather_since = True, None
        self.state = {'k': 'cm', 'r': '%s-%d' % (self.me(), self.round_no), 'ph': 'count', 'mouse': mouse,
                      'cats': [s for s in circle if s != mouse], 'names': {s: pos[s][2] for s in circle}}
        self.t0 = now                     # (the round's own clock: COUNT_S, then HEAD_S, then ROUND_S)
        self.state_at = now
        self._say(now, force=True)

    def _host_tick(self, st, pos, now):
        el = now - self.t0
        ph = st['ph']
        if ph == 'count':
            if el >= COUNT_S:
                st['ph'] = 'run'
            st['left'] = int((COUNT_S - el) * 1000)
        if st['ph'] == 'run':
            run_el = el - COUNT_S
            st['free_in'] = max(0, int((HEAD_S - run_el) * 1000))
            st['left'] = max(0, int((ROUND_S - run_el) * 1000))
            m = pos.get(st['mouse'])
            if m is None:
                st['ph'], st['win'], st['why'] = 'end', 'off', 'mouse left'
                self.t_end = now
            elif run_el >= HEAD_S:
                for cat in st['cats']:
                    p = pos.get(cat)
                    if p is not None and math.hypot(p[0] - m[0], p[1] - m[1]) <= CATCH_M:
                        st['ph'], st['win'], st['by'] = 'end', 'cats', cat
                        self.t_end = now
                        break
            if st['ph'] == 'run' and run_el >= ROUND_S:
                st['ph'], st['win'] = 'end', 'mouse'
                self.t_end = now
        if st['ph'] == 'end':
            st['left'] = max(0, int((END_S - (now - self.t_end)) * 1000))
            if now - self.t_end >= END_S:
                st['ph'] = 'done'
                self.host = False
        self.state_at = now
        self._say(now)

    def _say(self, now, force=False):
        if force or now - self._said >= SAY_S or self.state.get('ph') in ('end', 'done'):
            self._said = now
            self.talk.send(self.state)

    # ---- for the overlay
    def view(self, now=None):
        """What I am told now: {'title', 'line', 'colour'} or None. Near the plaza with nothing going: how to play."""
        now = time.monotonic() if now is None else now
        st = self.state
        me = self.me()
        names = (st or {}).get('names') or {}
        if st is None or st.get('ph') == 'done':
            pos = self.positions(now)
            c = self.centre()
            mine = pos.get(me)
            if c is None or mine is None:
                return None
            here = sum(1 for p in pos.values() if in_circle(p, c))
            d = math.hypot(mine[0] - c[0], mine[1] - c[1])
            if in_circle(mine, c):
                return {'title': _('CAT AND MOUSE'), 'colour': 'FFD60A',
                        'line': (_('%d in the circle: the round starts in a moment, stay parked') % here if here >= 2 else
                                 _('Waiting for one more driver in the circle'))}
            if d < 250:
                return {'title': _('CAT AND MOUSE'), 'colour': 'FFD60A',
                        'line': _('Park in the circle on the TARMAC PLAZA with a friend to play (%d m)') % d}
            return None
        playing = me == st.get('mouse') or me in (st.get('cats') or ())
        mouse_name = names.get(st.get('mouse'), '?')
        left = st.get('left', 0) / 1000.0
        if st['ph'] == 'count':
            role = _('You are the MOUSE') if me == st.get('mouse') else _('You are a CAT') if playing else \
                _('%s is the mouse') % mouse_name
            return {'title': _('CAT AND MOUSE'), 'colour': 'FFD60A', 'line': '%s  ·  %s' % (role, _('GO in %d') % math.ceil(left))}
        if st['ph'] == 'run':
            clock = '%d:%02d' % (int(left) // 60, int(left) % 60)
            if me == st.get('mouse'):
                near = self._nearest(st, now)
                return {'title': _('RUN, MOUSE!'), 'colour': 'FF2D3A',
                        'line': clock + ('  ·  ' + _('nearest cat %d m %s') % near if near else '')}
            if playing:
                if st.get('free_in', 0) > 0:
                    return {'title': _('WAIT, CAT'), 'colour': 'FFD60A',
                            'line': _('The mouse has a head start: go in %d') % math.ceil(st['free_in'] / 1000.0)}
                way = self._to_mouse(st, now)
                return {'title': _('CATCH %s') % mouse_name.upper(), 'colour': '30D158',
                        'line': clock + ('  ·  %d m %s' % way if way else '')}
            return {'title': _('CAT AND MOUSE'), 'colour': 'FFD60A', 'line': _('%s is the mouse  ·  %s') % (mouse_name, clock)}
        if st['ph'] == 'end':
            if st.get('win') == 'cats':
                line = _('%s caught %s!') % (names.get(st.get('by'), '?'), mouse_name)
            elif st.get('win') == 'mouse':
                line = _('%s escaped!') % mouse_name
            else:
                line = _('Round off: the mouse left')
            return {'title': _('CAT AND MOUSE'), 'colour': 'FFD60A', 'line': line + '  ·  ' + _('back to the circle for the next round')}
        return None

    def _nearest(self, st, now):
        from .roam import way_word
        pos = self.positions(now)
        me = pos.get(self.me())
        f = getattr(self.app, 'last_frame', None)
        best = None
        for cat in st.get('cats') or ():
            p = pos.get(cat)
            if p is None or me is None:
                continue
            d = math.hypot(p[0] - me[0], p[1] - me[1])
            if best is None or d < best[0]:
                best = (d, way_word(getattr(f, 'heading', 0.0), me[0], me[1], (p[0], p[1])))
        return (int(best[0]), best[1]) if best else None

    def _to_mouse(self, st, now):
        from .roam import way_word
        pos = self.positions(now)
        me, m = pos.get(self.me()), pos.get(st.get('mouse'))
        f = getattr(self.app, 'last_frame', None)
        if me is None or m is None:
            return None
        return int(math.hypot(m[0] - me[0], m[1] - me[1])), way_word(getattr(f, 'heading', 0.0), me[0], me[1], (m[0], m[1]))
