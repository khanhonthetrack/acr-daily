"""FREE ROAM over the stage in the school (roam.py, catmouse.py, roamtalk.py): at the top in the middle, a result just
made (a speed trap, a drift zone, a lap, a daily task done) or the run going (its clock, its points); under it, CAT AND
MOUSE's word for me; at the right, the day's three tasks; at the top left, under the game's own bar, the nearest
activity's start and who is talking. The game's own displays (its gauge at the bottom right, the school's keys at the
bottom) are left free.

Pictures, not words alone (the user, 17 Dec 2026: "Can you put images as well? Writing 'speed trap' ... is just boring.
Look at forza horizon"): each activity's badge (roamart.py) beside its name, and a result's stars (1 to 3, as the open-
world games rate their stunts) as pictures. The game's font has no symbols (test_ingame_glyphs): stars are images."""
import time

from . import roamart
from .i18n import _
from .ingamekit import box, col, img, row, size, sp, txt

NAVY, NAVY3, RED, GOLD, GREEN = '0A1428', '1C2D4F', 'E30613', 'FFD60A', '30D158'
WHITE, SOFT, MUTED = 'FFFFFF', 'D4D4D8', '85858E'
NA = 0.86
TASKS_W = 380


def _pic(kind, s):
    p = roamart.path(kind)
    return img(p, s, s) if p else None


def _stars(n, s=26):
    """n of 3 stars as pictures (n None: none)."""
    if n is None:
        return None
    cells = []
    for k in range(3):
        p = roamart.path('star' if k < n else 'star_off')
        if p:
            cells.append(size(img(p, s, s), pad=[0 if k == 0 else 4, 0, 0, 0]))
    return row(*cells) if cells else None


def _banner(title, line, colour, kind=None, n_stars=None):
    """The activity's badge on the left; its title on its colour, its line on navy, its stars under."""
    head = box(txt(title, 17, 'bold', NAVY if colour in (GOLD, GREEN) else WHITE, sp=160, j=1), bg=colour, p=[22, 4, 22, 4])
    body = box(col(txt(line, 26, 'bold', WHITE, j=1, lv=True) if line else None,
                   row(sp(fill=1), _stars(n_stars), sp(fill=1), pad=[0, 6, 0, 0]) if n_stars is not None else None, al='c'),
               bg=NAVY, a=NA, p=[22, 6, 22, 8]) if line or n_stars is not None else None
    words = col(head, body, al='f')
    pic = _pic(kind, 84) if kind else None
    return row(pic, sp(10) if pic else None, words, va='c') if pic else words


def _tasks(roam, now):
    rows = [box(row(_pic('task', 22), sp(8), txt(_('DAILY TASKS'), 14, 'bold', NAVY, sp=140, va='c'), sp(fill=1),
                    txt(_('%d / 3') % sum(1 for t in roam.tasks() if t['done']), 14, 'bold', NAVY, va='c'), va='c'),
                bg=GOLD, p=[10, 3, 14, 3])]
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
    from .roam import icon, way_word
    now = time.monotonic() if now is None else now
    top = []
    ev = roam.recent(now)
    going = roam.now_line(now)
    if ev is not None:
        b = ev.get('board')
        top.append(_banner(ev['words'], ev['sub'], GOLD if ev.get('good') else NAVY3, icon(b) if b else 'task', ev.get('stars')))
    elif going is not None:
        r = roam.run or roam.zone
        top.append(_banner(going[0], going[1], RED, icon(r['def']['id']) if r else None))
    cm = getattr(a, 'catmouse', None)
    v = None
    try:
        v = cm.view(now) if cm is not None else None
    except Exception:
        v = None
    if v is not None:
        top.append(size(_banner(v['title'], v['line'], v['colour'], 'catmouse'), pad=[0, 10 if top else 0, 0, 0]))
    middle = col(*top, al='c') if top else None
    # the top left: the nearest start, and who is talking
    left = []
    f = getattr(a, 'last_frame', None)
    near = roam.nearest_start(f.x, f.z) if f is not None and roam.run is None and roam.zone is None else None
    if near is not None:
        left.append(box(row(_pic(icon(near[3]), 34), sp(8), txt(near[0], 15, 'bold', GOLD, sp=80, va='c'), sp(10),
                            txt('%d m  %s' % (near[1], way_word(getattr(f, 'heading', 0.0), f.x, f.z, near[2])), 15, 'semi',
                                WHITE, va='c', lv=True), va='c'),
                        bg=NAVY, a=NA, p=[8, 4, 12, 4]))
    talk = getattr(a, 'roamtalk', None)
    who = talk.speaking() if talk is not None else []
    if who:
        left.append(box(txt(_('VOICE  ') + ', '.join(who), 15, 'bold', GREEN, lv=True), bg=NAVY, a=NA, p=[12, 4, 12, 4],
                        pad=[0, 6, 0, 0]))
    left_col = col(*left) if left else None
    return col(sp(h=24),
               # (the left one under the game's own bar, its flag and place: over it in the game, 17 Dec 2026)
               row(sp(w=24), size(left_col, w=460, pad=[0, 56, 0, 0]) if left_col else sp(w=460), sp(fill=1),
                   middle if middle else sp(1), sp(fill=1), _tasks(roam, now), sp(w=24), va='t', al='f'),
               sp(fill=1), al='f')
