"""DAILIES in the game (ingamekit.py says how a page is made): the day's stages as cards, each with its photo, car and
conditions, DRIVE, and today's times (mine pinned). DRIVE asks in the game (the stake too, on the wager daily), then
does the window's DRIVE (app.drive_click)."""
from . import i18n, photos
from .i18n import _
from .ingamekit import (ACC, BG, FG2, GOOD, MUTED, PAGE_W, PANEL, PANEL2, SOFT, WHITE, board, box, chip, col, conditions,
                        banner, fmt_ms, img, kicker, picture, primary, quiet, row, set_by, size, sp, stack, stage_name,
                        tab_id, txt)

TAB = 'daily'

# ---------------------------------------------------------------------- one grid for every card
# Every card of DAILIES and TIME TRIAL (SS1, SS2, REMIX, CODRIVER, TT1...) on the same grid (the user, 14 Dec 2026: "Make
# the dailies windows align somehow, you can also see some overlap in text, it looks bad"; design canvas "ACR DAILY ·
# Dailies cards in the game"): the photo HEAD_H tall, the name and ONE meta line at its foot; under it a panel INFO_H
# tall whatever its words, its buttons on its last line, so DRIVE / DRIVEN and the boards under them start level across
# the cards. Before, each panel was as tall as its words (REMIX's three lines, CODRIVER's two), and REMIX's rules line,
# never wrapped, ran on over CODRIVER's card.
# (300 + 176 until the game check of 14 Dec 2026: REMIX's words need five lines in Spanish / Polish, its rules wrapped
# too; the card as tall as before, the photo gives the panel what it needs)
HEAD_H = 246
INFO_H = 244
INFO_PAD = [22, 16, 22, 18]
BTN_ROW_H = 54                          # (DRIVE's height in the game, primary(): 54 at 1080 high, measured 14 Dec 2026)
# the words' own room: what's left over the buttons' line, clipped to it, so the buttons sit at the same height on every
# card whatever the words (in the game 14 Dec 2026: REMIX's three lines pushed its DRIVE half off the panel, and
# CODRIVER's sat lower than SS1's; WORDS_H 148: the what line + four of 16 / 15)
WORDS_H = INFO_H - INFO_PAD[1] - INFO_PAD[3] - BTN_ROW_H - 8
CARD_BTN = dict(p=[14, 8, 14, 8], sz=16)  # (DRIVEN + WATCH · 1 LIVE + my time on one line of a 439 card: at 17 and 20 in
#                                           they ran into the time; French's ROULÉ + REGARDER · 1 EN DIRECT the longest)


def card_head(w, picture_node, chip_node, reward, name, meta=''):
    """The photo with the kind's chip (and FINISH +n CR) at the top, the name (up to 2 lines) and one meta line at the
    foot; clipped to the card, so no words run onto the next one."""
    top = col(row(chip_node, sp(fill=1), reward_chip(reward)),
              sp(h=1, fill=1),
              txt(name, 30, 'bold', WHITE, sh=True, wrap=True),
              txt(meta, 16, 'semi', SOFT, sp=60, sh=True, wrap=True) if meta else None,
              pad=[22, 18, 22, 16], al='f', va='f')
    return size(stack(picture_node, top), w=w, h=HEAD_H, clip=True)


def card_info(what, detail, buttons, right=None):
    """The panel under the photo, INFO_H tall on every card: what (one line), its detail (a line or two: words, or a
    node), then the buttons on its foot and `right` (my time, a kicker over a value) at the end of their line."""
    line = []
    for b in buttons:
        if b:
            line += ([sp(10)] if line else []) + [b]
    words = col(txt(what, 20, 'semi', WHITE),
                (txt(detail, 16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]) if isinstance(detail, str) else
                 (col(detail, pad=[0, 4, 0, 0]) if detail else None)),
                al='f')
    body = col(size(words, h=WORDS_H, clip=True),
               sp(h=1, fill=1),
               row(*line, sp(fill=1), right or sp(h=48)),
               al='f', va='f')
    return size(box(body, bg=PANEL, p=INFO_PAD, al='f', va='f'), h=INFO_H, clip=True)


def card_sheet(b, me, sid, title=None):
    return box(board(b, me, rows=8, title=title, sid=sid), bg=PANEL2, p=[22, 16, 22, 18])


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
    head = card_head(w, img(picture('codriver', w, HEAD_H), w, HEAD_H), chip(_('CODRIVER'), fg=BG, bg=CP_ORANGE),
                     d.get('reward'), name, _('A DAILY FOR TWO · ONE DRIVES, ONE READS THE NOTES'))
    tries = d.get('tries') or {}
    done = lambda r: _('done') if tries.get(r) else _('not yet')       # noqa: E731
    what = (' · '.join(i18n.data(x) for x in (st.get('rally'), st.get('car'), st.get('weatherLabel')) if x) if st
            else _('Stage, car and weather: ?'))
    info = card_info(what, _('Once as the driver (%s), once as the co-driver (%s)') % (done('driver'), done('codriver')),
                     [primary(tab_id(TAB, 'cpdrive', 0), _('DRIVE  ›'))])
    b = cp.board
    rows = [{'name': ' + '.join(x for x in ((e.get('driver') or {}).get('name'), (e.get('codriver') or {}).get('name')) if x),
             'steamId': (e.get('driver') or {}).get('steamId'), 'totalMs': e.get('totalMs')}
            for e in (b or {}).get('entries') or []]
    sheet = card_sheet(None if b is None else {'entries': rows}, a.s.get('steamId'), 'daily:board:cp', _('Crews'))
    return col(head, info, sheet, fill=1, **o)


HC_RED = '8B0A14'                       # REMIX's colour (the website's #C8102E, darker on the game's pictures)


def hc_card(ig, w, **o):
    """REMIX (hardcore.py): a stage nobody has driven, made on this PC by ACR Remixer; one go. The stage, car and
    weather stay a '?' until I have driven it (the server says)."""
    a = ig.app
    hc = a.hardcore
    day = hc.day or {}
    st = day.get('stage') if day.get('revealed') else None
    name = (_('%s, REMIXED') % ('%s %s' % (st.get('rally') or '', st.get('stageName') or '')).strip().upper() if st
            else _('A STAGE NOBODY HAS DRIVEN'))
    # (REMIX's own banner, the website's: five remixed stages in slices; the user, 3 Dec 2026)
    # (picture() is the file's path: a page's node only through img(). The bare path was no node, so the card showed
    # no banner at all, 3 Dec 2026)
    # (its rules: HARDCORE · ONE GO on the photo, the assists and respawns in the panel; all six on one line ran over
    # CODRIVER's card, 14 Dec 2026. Its FINISH +n CR a chip as on the other cards, not a time's place in the panel)
    head = card_head(w, img(picture('remix', w, HEAD_H), w, HEAD_H), chip('REMIX', bg=HC_RED), day.get('reward'), name,
                     ' · '.join((_('HARDCORE'), _('ONE GO'))))
    rules = txt(' · '.join((_('NO ABS · TC · START ASSIST'), _('NO RESPAWNS'))), 15, 'semi', SOFT, sp=40, wrap=True)
    if st:
        what = st.get('car', '') + ('  ·  %s' % st['carClass'] if st.get('carClass') else '')
        cond = ' · '.join(x for x in ('%.1f KM' % (st['lengthM'] / 1000) if st.get('lengthM') else '',
                                      i18n.data(st.get('weatherLabel') or '')) if x)
    else:
        what = _('Car and weather: ?')
        cond = _('Made on your PC by ACR Remixer when you start your go')
    driven = hc.driven() or hc.phase == 'sent'
    busy = hc.phase in ('starting', 'fetching', 'building', 'installing')
    if driven:
        button = quiet(tab_id(TAB, 'hcboard', 0), _('DRIVEN'), va='c', **CARD_BTN)
    elif busy:
        button = quiet(tab_id(TAB, 'hcwait', 0), _('MAKING THE STAGE…'), va='c', **CARD_BTN)
    else:
        button = primary(tab_id(TAB, 'hcdrive', 0), _('DRIVE  ›'))
    status = hc.status()                       # (while the stage is made: in the place of its words)
    detail = [txt(status, 16, 'semi', SOFT, wrap=True)] if status else [
        rules, txt(cond, 16, 'medium', FG2, wrap=True, pad=[0, 4, 0, 0]) if cond else None]
    info = card_info(what, col(*detail), [button], mine({'board': hc.board}, a.s.get('steamId'), none=None))
    sheet = card_sheet(hc.board, a.s.get('steamId'), 'daily:board:hc', _('Survivors'))
    return col(head, info, sheet, fill=1, **o)


def card(ig, slot, w, **o):
    a = ig.app
    d = a.dailies[slot]
    ch = d['ch']
    km = '%.1f KM' % (ch['lengthM'] / 1000) if ch.get('lengthM') else ''
    photo = picture(photos.for_rally(ch.get('rally')) or 'dailies', w, HEAD_H)
    # (the country in the chip: on the picture alone it couldn't be read, 22 Nov 2026)
    head = card_head(w, banner(ch.get('stageId'), w, HEAD_H, photo),     # (the game's own picture of the stage)
                     chip(' · '.join(x for x in ('SS%d' % slot, (ch.get('rally') or '').upper()) if x)),
                     ch.get('reward'), stage_name(ch).upper(),
                     ' · '.join(x for x in (km, (ch.get('surface') or '').upper()) if x))
    car = ch.get('car', '') + ('  ·  %s' % ch['carClass'] if ch.get('carClass') else '')
    info = card_info(car, ' · '.join(x for x in (conditions(ch), set_by(ch)) if x),
                     [drive_btn(a, slot), watch_btn(TAB, slot, d.get('live'))], mine(d, a.s.get('steamId')))
    sheet = card_sheet(d.get('board'), a.s.get('steamId'), 'daily:board:%s' % slot)   # (mine pinned on screen)
    return col(head, info, sheet, fill=1, **o)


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
        return quiet(tab_id(TAB, 'driven', slot), _('DRIVEN'), va='c', **CARD_BTN)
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
    return quiet(tab_id(tab, 'watch', slot), (_('WATCH · %d LIVE') % n) if n else _('WATCH'), va='c', **CARD_BTN)


def mine(d, me, none=''):
    """My time on the daily so far (a kicker over it, at the end of the buttons' line), or room for it (none: '' a
    spacer as tall, None nothing)."""
    entries = [e for e in (d.get('board') or {}).get('entries', []) if e.get('totalMs') is not None]
    for i, e in enumerate(entries):
        if e.get('steamId') == me:
            # (the time only: the place is on the board under it; with it, it ran off the card, the user 22 Nov 2026)
            return col(kicker(_('You'), al='r'), txt(fmt_ms(e['totalMs']), 20, 'bold', WHITE, al='r'), va='c')
    return sp(h=48) if none == '' else none    # (as tall: every card's box the same height)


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
        from . import party
        party.release(ig.app)                  # (the host's own go: nobody else's seat)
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
