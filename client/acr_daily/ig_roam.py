"""FREE ROAM over the stage in the school (roam.py): at the top in the middle, a result just made (a speed trap, a
drift zone, a lap, SCHOOL DAILY) or the run going (its clock, its points); at the right, a daily task just done. The
game's own displays (its gauge at the bottom right, the school's keys at the bottom) are left free.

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
TOASTS_W = 420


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


def _toast(words, paid=None):
    """A daily task done: a tick and the task, at the right (the user, 17 Dec 2026: "it should be the name of the daily
    task and some TICK")."""
    return box(row(_pic('tick', 40), sp(12), txt(words, 19, 'bold', WHITE, wrap=True, fill=1, va='c'),
                   txt(_('+%d') % paid, 19, 'bold', GOLD, va='c') if paid else None, va='c'),
               bg=NAVY, a=NA, p=[10, 8, 18, 8])

# where the game's own top-left bar is (flag · place · FP · its clock: where its stage timer is on a stage), in the
# overlay's units: from the left of the screen's middle 16:9, measured in the game 17 Dec 2026 (3440 x 1440): 41 in,
# down to 68. The run's clock goes right under it, the rest under the clock (the user, 17 Dec 2026: "the windows should
# be more on the left hand side, the time could be at the place where orginial ACR time stop is")
BAR_X, BAR_BOTTOM = 41.0, 68.0
OV_LEFT, OV_TOP = 36.0, 30.0                  # (appui.lua's overlay: its tree this far in from the screen's corner)
LEFT_W = 440


def left_at(ig):
    """(x, y) of the left column's top left, in the overlay tree's own units (ingameapp.screen: the mod's 'screen')."""
    w, h, k = getattr(ig, 'screen', None) or (1920.0, 1080.0, 1.0)
    mid = max(0.0, (w - h * 16.0 / 9.0) / 2.0)
    return max(0, int((mid + BAR_X - OV_LEFT) / k)), max(0, int((BAR_BOTTOM + 10.0 - OV_TOP) / k))


def _clock(title, value, sub, kind):
    """A run going: its badge, its name, its clock (or points) big, my best under it."""
    return box(row(_pic(kind, 58) if kind else None, sp(12) if kind else None,
                   col(txt(title, 15, 'bold', GOLD, sp=120),
                       txt(value, 34, 'bold', WHITE, lv=True),
                       txt(sub, 14, 'semi', SOFT) if sub else None), va='c'),
               bg=NAVY, a=NA, p=[10, 8, 18, 8])


def _result(ev):
    """A result just made: its badge, its name on its colour, the line, its stars."""
    from .roam import icon
    b = ev.get('board')
    colour = GOLD if ev.get('good') else NAVY3
    head = box(txt(ev['words'], 15, 'bold', NAVY if colour == GOLD else WHITE, sp=120), bg=colour, p=[12, 3, 12, 3])
    body = col(txt(ev['sub'], 22, 'bold', WHITE, wrap=True) if ev.get('sub') else None,
               size(_stars(ev.get('stars'), 22), pad=[0, 4, 0, 0]) if ev.get('stars') is not None else None)
    return box(row(_pic(icon(b) if b else 'task', 58), sp(12), col(head, size(body, pad=[0, 4, 0, 0])), va='c'),
               bg=NAVY, a=NA, p=[10, 8, 18, 8])


def overlay(ig, now=None):
    """-> the free roam's tree over the stage, or None (not driving freely in the school). At the top left, right under
    the game's own bar: the run going (its clock) and a result just made; at the right a daily task just done. Nothing
    else: no task list, no voice list (a mic over the talker's car, hud.lua), no CAT AND MOUSE words (its rules are on
    the SCHOOL page: the user, 17 Dec 2026, "dont show these stupid notifications anymore")."""
    a = ig.app
    roam = getattr(a, 'roam', None)
    if roam is None or not roam.on:
        return None
    from .roam import icon
    now = time.monotonic() if now is None else now
    left = []
    going = roam.now_line(now)
    if going is not None:
        r = roam.run or roam.zone
        value, _s, sub = going[1].partition('   ')
        title, kind = going[0], icon(r['def']['id']) if r else None
        ds = roam.daily() if r is roam.run and r is not None and hasattr(roam, 'daily') else None
        if ds is not None and r['def']['id'] == ds['run']:
            title, kind = title + '  ·  ' + _('SCHOOL DAILY'), 'daily'
        left.append(_clock(title, value, sub, kind))
    ev = roam.recent(now)
    if ev is not None:
        left.append(size(_result(ev), pad=[0, 8 if left else 0, 0, 0]))
    toasts = roam.toasts_now(now) if hasattr(roam, 'toasts_now') else []
    right = col(*[size(_toast(x['words'], x.get('paid')), w=TOASTS_W, pad=[0, 0 if k == 0 else 8, 0, 0])
                  for k, x in enumerate(toasts[-3:])]) if toasts else None
    if not left and right is None:
        return None
    x, y = left_at(ig)
    return col(sp(h=y),
               row(sp(w=x), size(col(*left), w=LEFT_W) if left else sp(w=LEFT_W), sp(fill=1),
                   right if right else sp(w=TOASTS_W), sp(w=24), va='t', al='f'),
               sp(fill=1), al='f')