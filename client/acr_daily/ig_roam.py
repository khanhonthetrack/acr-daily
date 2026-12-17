"""FREE ROAM over the stage in the school (roam.py, catmouse.py, roamtalk.py): at the top in the middle, a result just
made (a speed trap, a drift zone, a lap, a daily task done) or the run going (its clock, its points); under it, CAT AND
MOUSE's word for me; at the right, the day's three tasks; at the top left, under the game's own bar, the nearest
activity's start and who is talking. The game's own displays (its gauge at the bottom right, the school's keys at the
bottom) are left free. The game's font: no symbols (test_ingame_glyphs)."""
import time

from .i18n import _
from .ingamekit import box, col, row, size, sp, txt

NAVY, NAVY3, RED, GOLD, GREEN = '0A1428', '1C2D4F', 'E30613', 'FFD60A', '30D158'
WHITE, SOFT, MUTED = 'FFFFFF', 'D4D4D8', '85858E'
NA = 0.86
TASKS_W = 380


def _banner(title, line, colour):
    """A title on its colour, its line under it on navy."""
    head = box(txt(title, 17, 'bold', NAVY if colour in (GOLD, GREEN) else WHITE, sp=160, j=1), bg=colour, p=[22, 4, 22, 4])
    body = box(txt(line, 26, 'bold', WHITE, j=1, lv=True), bg=NAVY, a=NA, p=[22, 6, 22, 8]) if line else None
    return col(head, body, al='c')


def _tasks(roam, now):
    rows = [box(row(txt(_('DAILY TASKS'), 14, 'bold', NAVY, sp=140, va='c'), sp(fill=1),
                    txt(_('%d / 3') % sum(1 for t in roam.tasks() if t['done']), 14, 'bold', NAVY, va='c')),
                bg=GOLD, p=[14, 3, 14, 3])]
    for t in roam.tasks():
        if t['done']:
            state, colour = _('DONE'), GREEN
        elif t['kind'] in ('distance', 'drift', 'air'):
            state, colour = '%.1f / %d' % (min(float(t['have']), t['need']), t['need']), SOFT
        elif t['kind'] == 'visit':
            state, colour = '%d / %d' % (t['have'], t['need']), SOFT
        elif t['kind'] in ('speed', 'trap', 'driftzone'):
            state, colour = '%d' % t['have'], SOFT
        else:
            state, colour = '', SOFT
        rows.append(box(row(txt(t['words'], 15, 'semi', WHITE if not t['done'] else MUTED, wrap=True, fill=1, va='c'), sp(10),
                            txt(state, 14, 'bold', colour, va='c', lv=True)),
                        bg=NAVY, a=NA, p=[14, 5, 14, 5]))
    return size(col(*rows), w=TASKS_W)


def overlay(ig, now=None):
    """-> the free roam's tree over the stage, or None (not driving freely in the school)."""
    a = ig.app
    roam = getattr(a, 'roam', None)
    if roam is None or not roam.on:
        return None
    now = time.monotonic() if now is None else now
    top = []
    ev = roam.recent(now)
    going = roam.now_line(now)
    if ev is not None:
        top.append(_banner(ev['words'], ev['sub'], GOLD if ev.get('good') else NAVY3))
    elif going is not None:
        top.append(_banner(going[0], going[1], RED))
    cm = getattr(a, 'catmouse', None)
    v = None
    try:
        v = cm.view(now) if cm is not None else None
    except Exception:
        v = None
    if v is not None:
        top.append(size(_banner(v['title'], v['line'], v['colour']), pad=[0, 10 if top else 0, 0, 0]))
    middle = col(*top, al='c') if top else None
    # the top left: the nearest start, and who is talking
    left = []
    f = getattr(a, 'last_frame', None)
    near = roam.nearest_start(f.x, f.z) if f is not None and roam.run is None and roam.zone is None else None
    if near is not None:
        from .roam import way_word
        left.append(box(row(txt(near[0], 15, 'bold', GOLD, sp=80, va='c'), sp(10),
                            txt('%d m  %s' % (near[1], way_word(getattr(f, 'heading', 0.0), f.x, f.z, near[2])), 15, 'semi',
                                WHITE, va='c', lv=True)),
                        bg=NAVY, a=NA, p=[12, 4, 12, 4]))
    talk = getattr(a, 'roamtalk', None)
    who = talk.speaking() if talk is not None else []
    if who:
        left.append(box(txt(_('VOICE  ') + ', '.join(who), 15, 'bold', GREEN, lv=True), bg=NAVY, a=NA, p=[12, 4, 12, 4],
                        pad=[0, 6, 0, 0]))
    left_col = col(*left) if left else None
    return col(sp(h=24),
               # (the left one under the game's own bar, its flag and place: over it in the game, 17 Dec 2026)
               row(sp(w=24), size(left_col, w=420, pad=[0, 56, 0, 0]) if left_col else sp(w=420), sp(fill=1),
                   middle if middle else sp(1), sp(fill=1), _tasks(roam, now), sp(w=24), va='t', al='f'),
               sp(fill=1), al='f')
