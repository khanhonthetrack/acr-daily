"""Whose run it is. A PC can have more than one driver: someone signs out and a friend signs in, or a hotseat party takes
turns on it (docs/party-mode.md). A run belongs to whoever was driving when it ended, so it carries their name from then
on, through the wait for the game's official time and through the queue of runs not sent yet, and it is never sent as
somebody else's.

    result['driver']   the driver's id ('' / missing: driven signed out, or by an app before this one: whoever signs in)
    result['seat']     hotseat: the party seat it was driven from (the server lets the host's app send it as theirs)
    result['host']     hotseat: the host whose sign-in sends it

api.Api.seat is the hotseat's driver of this turn, {'id', 'steamId', 'name'}, or None: the one signed in drives. It is set
between two runs, never during one (party.py)."""


def _seat(app):
    """app: the app, or its Api itself."""
    s = getattr(getattr(app, 'api', None) or app, 'seat', None)
    return s if isinstance(s, dict) and s.get('id') and s.get('steamId') else None


def seated(app):
    """Is this turn somebody else's, from their party seat?"""
    return _seat(app) is not None


def driver(app):
    """The id of whoever drives now: this turn's in a hotseat party, else the one signed in ('' when nobody is)."""
    seat = _seat(app)
    if seat:
        return str(seat['steamId'])
    s = getattr(app, 's', None)
    return str((s.get('steamId') if isinstance(s, dict) else '') or '')


def stamp(app, result):
    """A run that has just ended: whose it is, kept in it. -> result (changed in place; one that says so already stays)."""
    if 'driver' in result:
        return result
    result['driver'] = driver(app)
    seat = _seat(app)
    if seat:
        result['seat'] = str(seat['id'])
        result['host'] = str(app.s.get('steamId') or '')
    return result


def sendable(item, s):
    """May this run go out with the sign-in in s: the driver's own, or its party host's for a seat?"""
    me = str(s.get('steamId') or '')
    if item.get('seat'):
        return str(item.get('host') or '') == me
    owner = str(item.get('driver') or '')
    return not owner or not me or owner == me
