"""DAILIES in the game (ingamekit.py says how a page is made): the day's stages as cards, each with its photo, car and
conditions, DRIVE, and today's times (mine pinned). DRIVE asks in the game (the stake too, on the wager daily), then
does the window's DRIVE (app.drive_click)."""
from . import photos
from .i18n import _
from .ingamekit import (ACC, BG, FG2, GOOD, MUTED, PAGE_W, PANEL, PANEL2, SOFT, WHITE, board, box, chip, col, conditions,
                        banner, fmt_ms, img, kicker, picture, primary, quiet, row, set_by, sp, stack, stage_name, tab_id,
                        txt)

TAB = 'daily'


def opened(ig):
    ig.app.refresh_board()
    hc = getattr(ig.app, 'hardcore', None)
    if hc is not None:
        hc.refresh(force=True)
    cp = getattr(ig.app, 'copilot', None)
    if cp is not None:
        cp.refresh(force=True)


def page(ig):
    a = ig.app
    if not a.dailies:
        msg = getattr(a, 'net_msg', '') or _('Loading today\'s dailies…')
        return col(kicker(_('Today')), txt(msg, 22, 'medium', SOFT, pad=[0, 10, 0, 0]))
    refresh_live(ig, 'daily')
    slots = sorted(a.dailies)
    hc = getattr(a, 'hardcore', None)
    if hc is not None:
        hc.refresh()
    cards = slots + (['hc'] if hc is not None and hc.on else [])     # (REMIX: the third, the user 2 Dec 2026)
    cp = getattr(a, 'copilot', None)
    if cp is not None:                                     # (CODRIVER DAILY: the last, the user 11 Dec 2026)
        cp.refresh()
        if (cp.day or {}).get('on'):
            cards.append('cp')
    gap = 28
    w = int((PAGE_W - gap * (len(cards) - 1)) / len(cards))
    out = []
    for i, s in enumerate(cards):
        pad = [0 if i == 0 else gap, 0, 0, 0]
        out.append(hc_card(ig, w, pad=pad) if s == 'hc' else cp_card(ig, w, pad=pad) if s == 'cp' else card(ig, s, w, pad=pad))
    return row(*out)


CP_ORANGE = 'FF9F0A'                    # CODRIVER's colour (ig_copilot.COLOUR)


def cp_card(ig, w, **o):
    """CODRIVER DAILY (copilot.py): the daily for two, its stage a '?' until driven. DRIVE opens its page (ig_copilot.py:
    the lobby, driver or co-driver), still under EVENTS (the user, 11 Dec 2026: "press drive and it moves to the codriver
    daily page")."""
    a = ig.app
    cp = a.copilot
    d = cp.day or {}
    st = d.get('stage') if d.get('revealed') else None
    name = ((st.get('menuName') or st.get('stageName') or '').upper() if st else _('HIDDEN UNTIL YOU DRIVE IT'))
    top = col(row(chip(_('CODRIVER'), fg=BG, bg=CP_ORANGE), sp(fill=1), reward_chip(d.get('reward'))),
              sp(h=1, fill=1),
              txt(name, 30, 'bold', WHITE, sh=True, wrap=True),
              txt(_('A DAILY FOR TWO · ONE DRIVES, ONE READS THE NOTES'), 16, 'semi', SOFT, sp=60, sh=True, wrap=True),
              pad=[22, 18, 22, 16], al='f', va='f')
    head = stack(img(picture('codriver', w, 300), w, 300), top)
    tries = d.get('tries') or {}
    done = lambda r: _('done') if tries.get(r) else _('not yet')       # noqa: E731
    what = (' · '.join(x for x in (st.get('rally'), st.get('car'), st.get('weatherLabel')) if x) if st
            else _('Stage, car and weather: ?'))
    info = col(txt(what, 20, 'semi', WHITE, wrap=True),
               txt(_('Once as the driver (%s), once as the co-driver (%s)') % (done('driver'), done('codriver')), 16,
                   'medium', FG2, wrap=True, pad=[0, 4, 0, 0]),
               row(primary(tab_id(TAB, 'cpdrive', 0), _('DRIVE  ›')), sp(fill=1), pad=[0, 16, 0, 0]),
               pad=[22, 16, 22, 18])
    b = cp.board
    rows = [{'name': ' + '.join(x for x in ((e.get('driver') or {}).get('name'), (e.get('codriver') or {}).get('name')) if x),
             'steamId': (e.get('driver') or {}).get('steamId'), 'totalMs': e.get('totalMs')}
            for e in (b or {}).get('entries') or []]
    sheet = board(None if b is None else {'entries': rows}, a.s.get('steamId'), rows=8, title=_('Crews'), sid='daily:board:cp')
    return col(head, box(info, bg=PANEL), box(sheet, bg=PANEL2, p=[22, 16, 22, 18]), fill=1, **o)


HC_RED = '8B0A14'                       # REMIX's colour (the website's #C8102E, darker on the game's pictures)


def hc_card(ig, w, **o):
    """REMIX (hardcore.py): a stage nobody has driven, made on this PC by ACR Remixer; one go. The stage, car and
    weather stay a '?' until I have driven it (the server says)."""
    a = ig.app
    hc = a.hardcore
    day = hc.day or {}
    st = day.get('stage') if day.get('revealed') else None
    rules = ' · '.join((_('HARDCORE'), _('NO ABS · TC · START ASSIST'), _('NO RESPAWNS'), _('ONE GO')))
    name = (_('%s, REMIXED') % ('%s %s' % (st.get('rally') or '', st.get('stageName') or '')).strip().upper() if st
            else _('A STAGE NOBODY HAS DRIVEN'))
    top = col(row(chip('REMIX', bg=HC_RED)),
              sp(h=1, fill=1),
              txt(name, 30, 'bold', WHITE, sh=True, wrap=True),
              txt(rules, 16, 'semi', SOFT, sp=60, sh=True),
              pad=[22, 18, 22, 16], al='f', va='f')
    # (REMIX's own banner, the website's: five remixed stages in slices; the user, 3 Dec 2026)
    # (picture() is the file's path: a page's node only through img(). The bare path was no node, so the card showed
    # no banner at all, 3 Dec 2026)
    head = stack(img(picture('remix', w, 300), w, 300), top)
    if st:
        what = st.get('car', '') + ('  ·  %s' % st['carClass'] if st.get('carClass') else '')
        cond = ' · '.join(x for x in ('%.1f KM' % (st['lengthM'] / 1000) if st.get('lengthM') else '',
                                      st.get('weatherLabel') or '') if x)
    else:
        what = _('Car and weather: ?')
        cond = _('Made on your PC by ACR Remixer when you start your go')
    driven = hc.driven() or hc.phase == 'sent'
    busy = hc.phase in ('starting', 'fetching', 'building', 'installing')
    if driven:
        button = quiet(tab_id(TAB, 'hcboard', 0), _('DRIVEN'), va='c')
    elif busy:
        button = quiet(tab_id(TAB, 'hcwait', 0), _('MAKING THE STAGE…'), va='c')
    else:
        button = primary(tab_id(TAB, 'hcdrive', 0), _('DRIVE  ›'))
    reward = day.get('reward')
    info = col(txt(what, 20, 'semi', WHITE),
               txt(cond, 16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]),
               txt(hc.status() or ' ', 16, 'semi', SOFT, wrap=True, pad=[0, 6, 0, 0]),
               row(button, sp(fill=1),
                   col(kicker(_('Finish')), txt('+%d CR' % reward, 20, 'bold', GOOD), va='c') if reward else sp(h=48),
                   pad=[0, 12, 0, 0]),
               pad=[22, 16, 22, 18])
    sheet = board(hc.board, a.s.get('steamId'), rows=8, title=_('Survivors'), sid='daily:board:hc')
    return col(head, box(info, bg=PANEL), box(sheet, bg=PANEL2, p=[22, 16, 22, 18]), fill=1, **o)


def card(ig, slot, w, **o):
    a = ig.app
    d = a.dailies[slot]
    ch = d['ch']
    km = '%.1f KM' % (ch['lengthM'] / 1000) if ch.get('lengthM') else ''
    photo = picture(photos.for_rally(ch.get('rally')) or 'dailies', w, 300)
    # (the country in the chip: on the picture alone it couldn't be read, 22 Nov 2026)
    top = col(row(chip(' · '.join(x for x in ('SS%d' % slot, (ch.get('rally') or '').upper()) if x)),
                  sp(fill=1), reward_chip(ch.get('reward'))),
              sp(h=1, fill=1),
              txt(stage_name(ch).upper(), 30, 'bold', WHITE, sh=True, wrap=True),
              txt(' · '.join(x for x in (km, (ch.get('surface') or '').upper()) if x), 16, 'semi', SOFT, sp=60, sh=True),
              pad=[22, 18, 22, 16], al='f', va='f')
    head = stack(banner(ch.get('stageId'), w, 300, photo), top)   # (the game's own picture of the stage)
    car = ch.get('car', '') + ('  ·  %s' % ch['carClass'] if ch.get('carClass') else '')
    info = col(txt(car, 20, 'semi', WHITE),
               txt(' · '.join(x for x in (conditions(ch), set_by(ch)) if x), 16, 'medium', FG2, wrap=True,
                   pad=[0, 4, 0, 0]),
               row(drive_btn(a, slot), sp(12), watch_btn(TAB, slot, d.get('live')),
                   sp(fill=1), mine(d, a.s.get('steamId')),
                   pad=[0, 16, 0, 0]),
               pad=[22, 16, 22, 18])
    sheet = board(d.get('board'), a.s.get('steamId'), rows=8, sid='daily:board:%s' % slot)   # (mine pinned on screen)
    return col(head, box(info, bg=PANEL), box(sheet, bg=PANEL2, p=[22, 16, 22, 18]), fill=1, **o)


def reward_chip(n):
    """The credits a finish pays (the event's reward from the server: SS1, a time trial stage, CODRIVER, as REMIX's
    FINISH +n CR), as a chip; nothing when it pays none."""
    return chip('%s  +%d CR' % (_('FINISH'), n), fg=BG, bg=GOOD) if n else None


def drive_btn(a, slot):
    """DRIVE, or DRIVEN once today's daily is started (a result on the board, a run on this PC): one go a day, so
    no driving it again from here (REMIX's DRIVEN on every daily, the user 3 Dec 2026)."""
    try:
        driven = a._driven(slot)
    except Exception:
        driven = False
    if driven:
        return quiet(tab_id(TAB, 'driven', slot), _('DRIVEN'), va='c')
    return primary(tab_id(TAB, 'drive', slot), _('DRIVE  ›'))


LIVE_EVERY_S = 8.0                   # who is on each stage now: fetched this often while the page / WATCH is on


def refresh_live(ig, kind):
    """Who is on each daily's (kind 'daily') or time trial's ('tt') stage now, the website's live list, fetched every
    LIVE_EVERY_S (the WATCH · n LIVE buttons, WATCH's broadcast: the user, 21 Nov 2026, "should show live number of
    people on stage, not that I have to leave and return")."""
    import threading
    import time
    a = ig.app
    m = ig.mem('live:' + kind)
    now = time.monotonic()
    if m.get('busy') or now - m.get('at', -1e9) < LIVE_EVERY_S or not a.api.configured:
        return
    m['at'], m['busy'] = now, True
    from .ttui import listed
    held = dict(a.dailies or {}) if kind == 'daily' else listed(getattr(a, 'tt', None))

    def go():
        try:
            for slot, d in held.items():
                ch = d.get('ch') or {}
                try:
                    if kind == 'daily':
                        r = a.api.live_now(ch.get('date'), slot) or {}
                        a.root.after(0, a._take_live, d, r.get('drivers') or [])
                    else:
                        r = a.api.tt_live_now(ch.get('week'), slot) or {}
                        a.root.after(0, a._tt_take_live, d, r.get('drivers') or [])
                    d['live_at'] = time.monotonic()
                except Exception:
                    pass
        finally:
            m['busy'] = False
    threading.Thread(target=go, daemon=True).start()


def watch_btn(tab, slot, live=None):
    """WATCH: the others on this stage now, from the start line (ig_watch.py); how many, when known."""
    n = len([x for x in live or () if x.get('state') == 'live'])
    return quiet(tab_id(tab, 'watch', slot), (_('WATCH · %d LIVE') % n) if n else _('WATCH'), va='c')


def mine(d, me):
    """My place on the daily so far, or room for it."""
    entries = [e for e in (d.get('board') or {}).get('entries', []) if e.get('totalMs') is not None]
    for i, e in enumerate(entries):
        if e.get('steamId') == me:
            # (the time only: the place is on the board under it; with it, it ran off the card, the user 22 Nov 2026)
            return col(kicker(_('You')), txt(fmt_ms(e['totalMs']), 20, 'bold', WHITE), va='c')
    return sp(h=48)                            # (as tall: every card's box the same height)


def click(ig, action, arg):
    if action == 'cpdrive':                    # CODRIVER DAILY: its page (the lobby: driver or co-driver)
        ig.tab = 'copilot'
        ig.opened()
        return
    if action == 'hcdrive':                    # REMIX: asked first (it closes the game), then hardcore.drive
        a = ig.app
        ig.ask('REMIX',
               [_('One go. ACR Remixer makes today\'s stage on your PC (a minute or two), then the game starts again on '
                  'it.'),
                _('Hardcore Mode, no ABS or traction control, no respawns. Restart, retire or change a setting: DNF.'),
                _('Your go counts from now: the stage is yours to drive today, once.')],
               _('DRIVE'), a.hardcore.drive, safe=True)
        return
    if action in ('hcboard', 'hcwait', 'driven'):
        return
    if action == 'drive':                      # (its set-up screen first: car, tyres, livery, START: ig_prep.py)
        from . import ig_prep
        ig_prep.open_(ig, 'daily', int(arg))
    elif action == 'watch':                    # (WATCH: the others on its stage now, ig_watch.py)
        from . import ig_watch
        ig_watch.start(ig, 'daily', int(arg))


def ask_drive(ig, slot):
    a = ig.app
    d = a.dailies.get(slot)
    if not d:
        return
    ch = d['ch']
    from . import ingamedrive
    words = (_('Straight to the Service Park of SS%d: %s · %s · %s.') if ingamedrive.ready(a) else
             _('The game restarts on SS%d: %s · %s · %s.'))
    lines = [words % (slot, stage_name(ch), ch.get('car', ''), conditions(ch))]
    agreed = False
    try:
        offer = a._stake_offer(slot)
    except Exception:
        offer = None
    if offer and offer[0] != 'no' and (ch.get('wager') or {}).get('stake'):
        w, c = ch['wager'], a.credits or {}
        lines.append(_('Stake %d credits on SS%d? You have %d. The faster half get %d back.')
                     % (w['stake'], slot, c.get('balance') or 0, 2 * w['stake']))
        agreed = True
    ig.ask('SS%d' % slot, lines, _('DRIVE'), lambda: a.drive_click(slot, confirm=False, agreed=agreed))
