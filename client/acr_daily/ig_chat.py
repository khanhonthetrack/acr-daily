"""RANKED's chat on the stage (the user, 22 Nov 2026: "it was supposed to be while you're in the car, on stage"): the
session's lines drawn over the game, left of the middle, while I'm in a ranked session and the game is on a stage
(waiting for my turn, between stages); T writes a line (appui.lua: a box the keyboard types in, the car not driven
meanwhile), Enter sends it, Esc puts it away; Page Up / Page Down scroll back. On / off: its own TURN OFF / TURN ON
buttons on the stage, and SETTINGS (rankedchat.on).
The lines come and go through rankedchat.py (the server's: only the session's drivers)."""
import time

from . import rankedchat
from .i18n import _
from .ingamekit import box, btn, col, row, size, sp, txt

W = 520
SHOWN = 8                                  # lines on screen (Page Up: further back)
SHOWN_WATCHING = 6                         # ... while WATCH's broadcast is on too
BOTTOM, BOTTOM_WATCHING = 300, 110         # room under it: the game's own displays / WATCH's ACR DAILY mark and keys
ROAM_BOX_UP = 372                           # (the school's: the mod's box over its minimap, hud.lua's, 24 + 332)
ROAM_BOTTOM = ROAM_BOX_UP + 64              # (... and the lines over the box)
NAVY, LIVE_C, SOFT_C, MUTED_C = '0A1428', 'FF2D3A', 'D4D4D8', '85858E'


def session_key(app):
    """My ranked session while I drive it (registered, its rally not over, and the stage on screen its own: the app
    following its event), or None. Registered alone isn't enough: a time trial or a daily driven while signed up for
    the next hour showed the chat (the user, 28 Nov 2026: "why did I see chat in the time trial")."""
    try:
        key = app._lr_registered()
        following = app._lr_following()
    except Exception:
        return None
    if not key or following != key:
        return None
    v = (getattr(app, 'lr_data', None) or {}).get(key) or {}
    return None if v.get('phase') == 'over' or v.get('resultsOut') else key


def overlay(ig):
    """-> the chat's tree over the stage, or None (no session); the chat off: its TURN ON button alone."""
    a = ig.app
    key = session_key(a)
    if not key:
        return roam_overlay(ig)
    watching = bool(getattr(getattr(a, 'watch', None), 'on', False))
    if not rankedchat.on(a):
        # (turned off by its TURN OFF: a small button where it was, to bring it back; the user, 6 Dec 2026 "there is a
        # button to turn it off, but how to turn it back on?")
        pill = btn('chat:on', c=row(txt(_('CHAT'), 12, 'bold', 'FFFFFF', sp=120, va='c'), sp(8),
                                    txt(_('TURN ON'), 12, 'bold', LIVE_C, va='c')),
                   bg=NAVY, hov='1C2A48', p=[10, 3, 10, 3], r=2)
        return col(sp(fill=1), row(pill, sp(fill=1)), sp(h=BOTTOM_WATCHING if watching else BOTTOM))
    m = ig.mem('chat-stage')
    st = rankedchat.state(ig.mem('live'), key)
    rankedchat.poll(a, st, key)
    # (watching meanwhile: fewer lines, lower, just over the broadcast's ACR DAILY mark, under its tower: 28 Nov 2026)
    shown = SHOWN_WATCHING if watching else SHOWN
    back = max(0, min(m.get('back', 0), max(0, len(st['lines']) - shown)))
    m['back'] = back
    lines = st['lines'][max(0, len(st['lines']) - shown - back):len(st['lines']) - back]
    me = a.s.get('steamId')
    # (its own off button, outside the click-to-write part: the user, 28 Nov 2026 "add a turn off button for chat";
    # back on in SETTINGS)
    head = box(row(txt(_('CHAT'), 15, 'bold', 'FFFFFF', sp=120, va='c'), sp(fill=1),
                   txt(_('T or click to write · PgUp / PgDn scroll') if not m.get('typing') else _('Enter send · Esc cancel'),
                       12, 'semi', 'FFFFFF', va='c'), sp(10),
                   btn('chat:off', _('TURN OFF') + '  ×', bg=NAVY, hov='FFFFFF', fg='FFFFFF', hfg=NAVY, sz=12, f='bold',
                       p=[8, 2, 8, 2], r=2, va='c')),
               bg=LIVE_C, p=[12, 4, 8, 4])
    out = []
    for x in lines:
        mine = x.get('steamId') == me
        out.append(box(row(txt((x.get('name') or '?')[:16], 15, 'bold', LIVE_C if mine else 'FFFFFF', va='t'), sp(8),
                           txt(x.get('body') or '', 15, 'medium', SOFT_C, wrap=True, fill=1)),
                       bg=NAVY, a=0.78, p=[12, 3, 12, 3]))
    if not lines:
        out.append(box(txt(_('Nothing said yet.'), 14, 'medium', MUTED_C), bg=NAVY, a=0.78, p=[12, 4, 12, 4]))
    if back:
        out.append(box(txt(_('%d newer below') % back, 12, 'semi', MUTED_C), bg=NAVY, a=0.78, p=[12, 2, 12, 2]))
    if st['note']:
        out.append(box(txt(st['note'], 13, 'semi', 'FF9F0A', wrap=True), bg=NAVY, a=0.85, p=[12, 3, 12, 3]))
    # (a click on it opens the box to write, as T: the user, 24 Nov 2026 "press with a mouse on the chat/comment window
    # and start writing"; appui.lua chat_tick)
    panel = size(col(head, btn('chat:open', c=col(*out))), w=W)
    return col(sp(fill=1), row(panel, sp(fill=1)), sp(h=BOTTOM_WATCHING if watching else BOTTOM))


NEW_S = 10.0                               # (the free drive: a line just written shows this long without T)


def roam_ready(ig):
    """Driving freely in the school with the chat on: T opens the box (the mod reads T only while the app says a chat
    is up, state 'chat'), whether anything is drawn or not."""
    a = ig.app
    roam, talk = getattr(a, 'roam', None), getattr(a, 'roamtalk', None)
    return roam is not None and talk is not None and getattr(roam, 'on', False) is True and rankedchat.on(a)


def roam_overlay(ig, now=None):
    """The school's free drive (roamtalk.py; the user, 17 Dec 2026: "Nearby chat is bad. Have a global chat", then
    "remove the chat strip, unless someone really presses T and then chat shows"): nothing on screen until T; then the
    box and everyone's recent lines. A line just written shows NEW_S on its own (the chat is everyone's: else nobody
    sees a word unless they look). Off (as the ranked chat's switch): nothing."""
    a = ig.app
    if not roam_ready(ig):
        return None
    talk = a.roamtalk
    now = time.monotonic() if now is None else now
    m = ig.mem('chat-stage')
    typing = bool(m.get('typing'))
    lines = talk.shown(now=now)[-SHOWN:]
    if not typing:
        lines = [x for x in lines if now - x.get('at', 0) < NEW_S]
        if not lines:
            return None
    head = box(row(txt(_('CHAT'), 15, 'bold', 'FFFFFF', sp=120, va='c'), sp(fill=1),
                   txt(_('Enter to send'), 12, 'semi', 'FFFFFF', va='c')),
               bg=LIVE_C, p=[12, 4, 12, 4]) if typing else None
    me = str(a.s.get('steamId') or '')
    out = []
    for x in lines:
        mine = x.get('sid') == me
        out.append(box(row(txt((x.get('name') or '?')[:16], 15, 'bold', LIVE_C if mine else 'FFFFFF', va='t'), sp(8),
                           txt(x.get('body') or '', 15, 'medium', SOFT_C, wrap=True, fill=1),
                           txt(x['note'], 12, 'semi', 'FF9F0A') if x.get('note') else None),
                       bg=NAVY, a=0.78, p=[12, 3, 12, 3]))
    panel = size(col(head, col(*out) if out else None), w=W)
    return col(sp(fill=1), row(panel, sp(fill=1)), sp(h=ROAM_BOTTOM))

def key(ig, what):
    """The mod's keys for the chat on the stage: 'up' / 'down' (Page Up / Down), 'typing' / 'idle' (the box opened /
    put away)."""
    m = ig.mem('chat-stage')
    if what == 'up':
        m['back'] = m.get('back', 0) + 3
    elif what == 'down':
        m['back'] = max(0, m.get('back', 0) - 3)
    elif what in ('typing', 'idle'):
        m['typing'] = what == 'typing'
    elif what in ('off', 'on'):            # (its TURN OFF / TURN ON buttons: as SETTINGS' Ranked chat switch)
        if rankedchat.on(ig.app) != (what == 'on'):
            rankedchat.toggle(ig.app)
        m['typing'] = False
    m['at'] = time.monotonic()


def send(ig, words):
    """A line typed on the stage (Enter in the mod's box): sent to my session's chat."""
    a = ig.app
    key_ = session_key(a)
    if not key_ and getattr(getattr(a, 'roam', None), 'on', False) is True and getattr(a, 'roamtalk', None) is not None:
        a.roamtalk.say(words)               # (the school's free drive: to those near me, roam_overlay)
        ig.mem('chat-stage')['typing'] = False
        return
    if not key_ or not ' '.join((words or '').split()):
        return
    st = rankedchat.state(ig.mem('live'), key_)
    st['draft'] = words
    ig.mem('chat-stage')['back'] = 0
    rankedchat.send(a, st, key_)
