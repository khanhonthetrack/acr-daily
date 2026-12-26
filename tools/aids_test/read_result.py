"""What a tester's aids-test-result.txt says: did the car really drive without ABS and traction control?

    python tools/aids_test/read_result.py aids-test-result.txt

The game's own words (options, race, dash) aren't trusted alone: in November they said off and the car went on with both. The wheels
are: without ABS a front wheel stops turning under hard braking, with it none does for long; without traction control the wheels
turn much faster than the car goes as it pulls away."""
import statistics
import sys

LOCK_KMH, LOCK = 30, 0.10        # going at least this fast, a wheel turning less than this share of what it should: locked
LOCKED_S = 0.25                  # this long in one go: no ABS lets that happen
HARD_G = 0.45                    # slowing down harder than this counts as hard braking
SPIN = 1.6                       # a wheel turning this many times too fast while pulling away
SPIN_S = 0.3


def stages(lines):
    """[{step, name, aids: [(clock, {options, race, dash})], w: [[clock, dt, metres, 4 turned, 4 raw]]}], and the other lines."""
    out, rest = [], []
    for x in lines:
        x = x.rstrip('\r\n')
        if x.startswith('stage step='):
            step, _s, name = x[len('stage step='):].partition(' ')
            out.append({'step': step, 'name': name.rsplit('.', 1)[-1], 'aids': [], 'w': []})
        elif x.startswith('aids clock=') and out:
            clock, _s, said = x[len('aids clock='):].partition(' ')
            out[-1]['aids'].append((float(clock), dict(p.strip().split(' ', 1) for p in said.split('|'))))
        elif x.startswith('W ') and out:
            try:
                v = [float(n) for n in x.split()[1:]]
            except ValueError:
                continue
            if len(v) == 11:
                out[-1]['w'].append(v)
        else:
            rest.append(x)
    return out, rest


def ratios(w):
    """Each line's four wheels: how fast each turns against how fast the car goes (1: rolling), or None for a slow one."""
    moving = [x for x in w if x[1] > 0 and x[2] / x[1] * 3.6 >= LOCK_KMH]
    if len(moving) < 40:
        return None
    speeds = [x[2] / x[1] for x in moving]
    raw = [statistics.fmean(abs(v) for v in x[7:11]) for x in moving]
    try:                                         # (the game's value may be the wheel's speed itself, not its angle)
        is_speed = abs(statistics.correlation(speeds, raw)) > 0.9
    except statistics.StatisticsError:
        is_speed = False
    turned = (lambda x, i: abs(x[7 + i])) if is_speed else (lambda x, i: x[3 + i] / x[1])
    per = [statistics.median(turned(x, i) / (x[2] / x[1]) for x in moving) for i in range(4)]
    if not all(p > 0 for p in per):
        return None
    return [[turned(x, i) / (x[2] / x[1]) / per[i] if x[2] / x[1] > 1 else None for i in range(4)] for x in w]


def longest(w, yes):
    best = now = 0.0
    for k, x in enumerate(w):
        now = now + x[1] if yes(k) else 0.0
        best = max(best, now)
    return best


def measure(w):
    """{'locked': the longest a front wheel stood still at speed (s), 'braked': seconds of hard braking, 'spun': the longest a wheel
    spun pulling away (s)}, or None (nothing usable)."""
    r = ratios(w)
    if r is None:
        return None
    v = [x[2] / x[1] if x[1] > 0 else 0.0 for x in w]

    def pull(k, by=5):                           # the car's own acceleration (m/s2), over a quarter of a second
        a, b = max(0, k - by), min(len(w) - 1, k + by)
        t = sum(x[1] for x in w[a:b])
        return (v[b] - v[a]) / t if t > 0 else 0.0
    return {'locked': longest(w, lambda k: v[k] * 3.6 >= LOCK_KMH and any(r[k][i] is not None and r[k][i] < LOCK for i in (0, 1))),
            'braked': sum(x[1] for k, x in enumerate(w) if v[k] * 3.6 >= LOCK_KMH and pull(k) < -HARD_G * 9.81),
            'spun': longest(w, lambda k: 5 < v[k] * 3.6 < 90 and pull(k) > 0.5 and any(q is not None and q > SPIN for q in r[k]))}


def verdict(got, what, limit):
    """What the stages with the aids on and with them off say together of one of them: ('yes' | 'no' | 'unclear', why)."""
    on = [m[what] for s, m in got if s['step'] == 'on' and m]
    off = [m[what] for s, m in got if s['step'] == 'off' and m]
    if not on or not off:
        return 'unclear', 'a stage with them on and one with them off are both needed'
    if min(off) >= limit and max(on) < limit:
        return 'yes', 'the car really drove without it, on each stage with it off'
    if max(on) >= limit:
        return 'unclear', 'the same was seen with it on: this car or stage tells nothing'
    if what == 'locked' and min(m['braked'] for s, m in got if s['step'] == 'off' and m) < 0.5:
        return 'unclear', 'there was no hard braking on a stage with it off'
    if max(off) >= limit:
        return 'no', 'not on every stage with it off: see which'
    return 'no', 'nothing changed in how the car drives: it may still have it'


def report(lines):
    all_, rest = stages(lines)
    got = [(s, measure(s['w'])) for s in all_ if s['w']]      # (a stage only loaded, or its results screen: nothing driven)
    out = [x for x in rest if x.startswith(('found', 'set', 'step', 'error', 'car', 'calls', 'ACR Daily'))] + ['']
    for s, m in got:
        said = s['aids'][-1][1] if s['aids'] else {}
        out.append('%-4s %-28s %s' % (s['step'].upper(), s['name'][:28], ' | '.join('%s: %s' % x for x in said.items()) or 'no aids read'))
        out.append('     ' + ('front wheel locked %.2f s, hard braking %.1f s, wheels spun %.2f s' % (m['locked'], m['braked'], m['spun'])
                              if m else 'not enough driving to measure'))
    out.append('')
    for name, what, limit in (('ABS', 'locked', LOCKED_S), ('Traction control', 'spun', SPIN_S)):
        v, why = verdict(got, what, limit)
        out.append('%s switched off for real: %s (%s)' % (name, v.upper(), why))
    n = sum(1 for s, m in got if s['step'] == 'off' and m)
    out.append('Stages with them off: %d%s' % (n, '' if n > 1 else ' (a rally of two is needed to know about SS2)'))
    back = any(x.startswith('step done') for x in rest)
    out.append("The driver's own settings put back: %s" % ('yes' if back else 'NOT YET (the game back in its main menu once more does it)'))
    return '\n'.join(out)


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8', errors='replace') as f:
        print(report(f.readlines()))
