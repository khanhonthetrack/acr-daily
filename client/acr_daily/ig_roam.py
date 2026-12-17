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


def _banner(title, line, colour, kind=None, n_stars=None):
    """The activity's badge on the left; its title on its colour, its line on navy, its stars under."""
    head = box(txt(title, 17, 'bold', NAVY if colour in (GOLD, GREEN) else WHITE, sp=160, j=1), bg=colour, p=[22, 4, 22, 4])
    body = box(col(txt(line, 26, 'bold', WHITE, j=1, lv=True) if line else None,
                   row(sp(fill=1), _stars(n_stars), sp(fill=1), pad=[0, 6, 0, 0]) if n_stars is not None else None, al='c'),
               bg=NAVY, a=NA, p=[22, 6, 22, 8]) if line or n_stars is not None else None
    words = col(head, body, al='f')
    pic = _pic(kind, 84) if kind else None
    return row(pic, sp(10) if pic else None, words, va='c') if pic else words


def _toast(words):
    """A daily task done: a note at the right (the user, 17 Dec 2026: "Remove 'Daily Tasks' on the right hand side, it
    looks bad. If a daily task is done, show a notification on the right saying it's done")."""
    return box(row(_pic('task', 34), sp(10),
                   col(txt(_('DAILY TASK DONE'), 13, 'bold', GOLD, sp=140), txt(words, 16, 'semi', WHITE, wrap=True)),
                   va='c'),
               bg=NAVY, a=NA, p=[10, 6, 16, 6])


def overlay(ig, now=None):
    """-> the free roam's tree over the stage, or None (not driving freely in the school). At the top in the middle a
    result just made or the run going; at the right a daily task just done. Nothing else: no task list, no voice list
    (a mic over the talker's car, hud.lua), no CAT AND MOUSE words (its rules are on the SCHOOL page: the user, 17 Dec
    2026, "dont show these stupid notifications anymore")."""
    a = ig.app
    roam = getattr(a, 'roam', None)
    if roam is None:
        return None
    from .roam import icon
    now = time.monotonic() if now is None else now
    if not roam.on:
        return None
    top = None
    ev = roam.recent(now)
    going = roam.now_line(now)
    if ev is not None:
        b = ev.get('board')
        top = _banner(ev['words'], ev['sub'], GOLD if ev.get('good') else NAVY3, icon(b) if b else 'task', ev.get('stars'))
    elif going is not None:
        r = roam.run or roam.zone
        top = _banner(going[0], going[1], RED, icon(r['def']['id']) if r else None)
    toasts = roam.toasts_now(now) if hasattr(roam, 'toasts_now') else []
    right = col(*[size(_toast(x['words']), w=TOASTS_W, pad=[0, 0 if k == 0 else 8, 0, 0])
                  for k, x in enumerate(toasts[-3:])]) if toasts else None
    if top is None and right is None:
        return None
    return col(sp(h=24),
               row(sp(w=24 + TOASTS_W), sp(fill=1), top if top else sp(1), sp(fill=1),
                   right if right else sp(w=TOASTS_W), sp(w=24), va='t', al='f'),
               sp(fill=1), al='f')