"""WATCH on an event's stage: the live gap to the stage's leader, as the dailies have it (the user, 2 Jan 2027).

A daily's leader has a full recording on the server; an event's has the time at 25, 50 and 75 % of the route and at the finish
(league_stage_times.live_splits). At those the gap is exact. Between them a straight line was up to 12 s off on the dailies of
2 January 2027 (fast and twisty parts), so the leader's time is shaped by the paces of cars WATCH has seen drive that part: the
middle of the MIDDLE closest to the leader's own time through it, within CLOSE. Tried with nine runs of an 11.5 km daily, each as the
leader of the others: typically 0.5 s off, 2.1 s or less 95 % of the time, 6 s where one of them had an incident. No such car
yet: no time between the splits, and the gap shown stays the one at the last split (watch.Watch.where)."""
import statistics

CLOSE = 0.12          # a pace is used when its time through the part is this close to the leader's
MIDDLE = 3            # the middle of so many (one alone: 8.5 s at worst)
KEEP = 24             # paces kept a part
SKIP = 30             # a car this many route points on from one look to the next: not followed there, begun again
SPLITS = (0.25, 0.5, 0.75)


def marks(route, split_at=SPLITS):
    """The route indexes the leader's times are known at: the splits and the finish."""
    last = len(route.cum) - 1
    return [next((i for i, c in enumerate(route.cum) if c >= f * route.length), last) for f in split_at] + [last]


class Paces:
    """The paces seen on one stage, part by part (between the marks)."""

    def __init__(self, route, split_at=SPLITS):
        self.ends = [0] + marks(route, split_at)
        self.parts = [[] for _ in self.ends[1:]]      # [(time through it, [ms since its start at each route index])]
        self.count = 0                                # (how many were ever added: PaceGhost looks again when it changes)

    def see(self, d, idx, ms, fin=None):
        """Driver d is at route index idx at their clock ms (looked at every frame). fin: their clock at the finish, once known
        (it stops a few metres before the route's last point, which the car passes rolling out)."""
        if fin is not None and ms >= fin:
            if self.ends[-1] - idx > SKIP:
                return
            idx, ms = self.ends[-1], fin
        got = d.__dict__.get('_pace')
        if got is None or got['of'] is not self or ms < got['ms'] - 500:       # (their first look, or a new run)
            got = d.__dict__['_pace'] = {'of': self, 'ms': ms, 'pts': [(0, 0)] if idx < 20 and ms < 3000 else []}
        got['ms'] = max(got['ms'], ms)
        pts = got['pts']
        if pts and idx <= pts[-1][0]:
            return
        if pts and idx - pts[-1][0] > SKIP:
            pts.clear()
        before = pts[-1][0] if pts else None
        pts.append((idx, ms))
        if before is None:
            return
        for k, (a, z) in enumerate(zip(self.ends, self.ends[1:])):
            if before < z <= idx and pts[0][0] <= a < z:
                self._add(k, a, z, pts)
                # (what lies behind this part is not needed again)
                keep = next(i for i in range(len(pts) - 1, -1, -1) if pts[i][0] <= z)
                del pts[:keep]

    def _add(self, k, a, z, pts):
        out, n = [], 0
        for i in range(a, z + 1):
            while n + 1 < len(pts) - 1 and pts[n + 1][0] < i:
                n += 1
            (i0, t0), (i1, t1) = pts[n], pts[n + 1]
            out.append(t0 + (t1 - t0) * (i - i0) / (i1 - i0))
        out = [t - out[0] for t in out]
        if out[-1] <= 0:
            return
        self.parts[k].append((out[-1], out))
        del self.parts[k][:-KEEP]
        self.count += 1

    def closest(self, k, ms):
        """The paces through part k closest to a time of ms, MIDDLE at most, or [] (none within CLOSE)."""
        return sorted((p for p in self.parts[k] if abs(p[0] - ms) <= CLOSE * ms), key=lambda p: abs(p[0] - ms))[:MIDDLE]


class PaceGhost:
    """The stage's leader by their times at the marks, as judge.Ghost is asked: total_at(route index), None where not known."""

    def __init__(self, times, paces):
        self.times, self.paces = [0] + [int(t) for t in times], paces
        self.at_mark = dict(zip(paces.ends, self.times))
        self._seen, self._shape = None, {}

    def total_at(self, idx):
        if idx in self.at_mark:
            return self.at_mark[idx]
        if self._seen != self.paces.count:
            self._seen, self._shape = self.paces.count, {}
        ends = self.paces.ends
        k = next((k for k in range(len(ends) - 1) if ends[k] < idx < ends[k + 1]), None)
        if k is None:
            return None
        t0, t1 = self.times[k], self.times[k + 1]
        if k not in self._shape:
            self._shape[k] = self.paces.closest(k, t1 - t0)
        shape = self._shape[k]
        if not shape:
            return None
        return int(round(t0 + (t1 - t0) * statistics.median(p[1][idx - ends[k]] / p[0] for p in shape)))


def leader(standings, k):
    """The fastest on stage k (0..) of a session's standings: (Steam id, [ms at the splits and the finish]) or None (nobody yet,
    their times kept from this viewer, or no splits of theirs: an older app)."""
    best = None
    for r in standings or []:
        cells = (r.get('stages') or []) if isinstance(r, dict) else []
        c = cells[k] if 0 <= k < len(cells) else None
        if not isinstance(c, dict) or c.get('retired') or c.get('timeMs') is None or c.get('totalMs') is None:
            continue
        if best is None or c['totalMs'] < best[1]['totalMs']:
            best = (str(r.get('steamId') or ''), c)
    if best is None:
        return None
    c = best[1]
    sp = c.get('liveSplits') or []
    if len(sp) != len(SPLITS):
        return None
    for end in (c['timeMs'], c['totalMs']):           # (the splits have the penalties the app saw on the way: then the total)
        times = list(sp) + [end]
        if all(a < b for a, b in zip([0] + times, times)):
            return best[0], times
    return None


def update(held, standings, no):
    """A session's stage watched (held: WATCH's dict of it; no 1..): its judge's ghost is the stage's leader now."""
    j = held.get('judge')
    route = getattr(j, 'route', None)
    if route is None or not route.length:
        return
    if held.get('paces') is None:
        held['paces'] = Paces(route)
    got = leader(standings, no - 1)
    if got != held.get('leader'):
        held['leader'] = got
        j.ghost = PaceGhost(got[1], held['paces']) if got else None
