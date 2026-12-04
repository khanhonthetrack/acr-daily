"""WATCH in the game: three sub-tabs (the user, 4 Dec 2026: "Inside Watch you can have three tabs. One is LIVE. Next is
REPLAY (instead of having 2 separate pages). The third one can be interviews, where people can listen to other players
messages"): LIVE (ig_watchlist.py, the page 'watch'), REPLAY (ig_replay.py), INTERVIEWS (ig_interviews.py). Each is its
own page still (their buttons 'watch.*', 'replay.*', 'interviews.*'); ingameapp keeps the one on screen as its tab and
lights WATCH in its header, this bar over the page (as EVENTS: ig_events.py)."""
from .i18n import _
from .ingamekit import row, sp, tab_id, tabs

TAB = 'watchtabs'
SUBS = (('watch', _('LIVE')), ('replay', _('REPLAY')), ('interviews', _('INTERVIEWS')))


def last(ig):
    """The sub-tab WATCH opens on: the one last shown (LIVE at first)."""
    sub = ig.mem(TAB).get('sub')
    return sub if sub in dict(SUBS) else 'watch'


def bar(ig):
    ig.mem(TAB)['sub'] = ig.tab
    return row(tabs(tab_id(TAB, 'sub'), SUBS, ig.tab, va='c'), sp(fill=1), pad=[0, 0, 0, 18])


def page(ig):                       # (never on screen itself)
    return ig.module(last(ig)).page(ig)


def click(ig, action, arg):
    if action == 'sub' and arg in dict(SUBS):
        ig.tab = arg
        ig.mem(TAB)['sub'] = arg
        ig.opened()
