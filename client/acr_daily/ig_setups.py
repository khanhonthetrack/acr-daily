"""SETUPS (the user, 29 Nov 2026; setups.py says what a setup is). Not shown since 17 Dec 2026: COMMUNITY, whose tab it
was, left the game (the user), and the app's own place for it isn't made yet; ig_prep.py picks the best ones for DRIVE. Car setups the drivers share,
for a car and a stage: the list for the car and stage picked (the stage's own and the any-stage ones), the one picked
as a card (who, for what, its notes) with USE (DRIVE puts it on the car: on this stage, or on any), SAVE FILE (to send
to someone), VOTE, COPY LINK; over the list SHARE MY SETUP (the setup at one of the last finish lines, a name, notes,
public or private), OPEN A CODE (a private one) and MY FILES (the .acrsetup files in the folder, a friend's to open)."""
import os
import re
import threading
import time

from . import gear, setups
from .i18n import _, n_
from .ingamekit import (BG, COLOUR, LINE2, MUTED, PAGE_W, PANEL, PANEL2, SOFT, WHITE, box, btn, col, edit, empty,
                        pick_list, primary, quiet, row, scroll, size, sp, stage_name, tab_id, txt)

TAB = 'community'
GREEN = COLOUR['community']
LIST_W, GAP = 760, 28
CARD_W = PAGE_W - LIST_W - GAP
REFRESH_S = 30.0                          # the list asked for again at most this often (or on a change of filter)
SURFACE_OF = {'wales': 'Gravel', 'weles': 'Gravel', 'greece': 'Gravel', 'alsace': 'Tarmac', 'monte': 'Tarmac', 'london': 'Tarmac',
              'sweden': 'Snow', 'portugal': 'Gravel', 'livigno': 'Snow'}


def _mem(ig):
    m = ig.mem(TAB)
    return m.setdefault('setups', {'car': None, 'stage': None, 'sort': 'top', 'list': None, 'at': -1e9, 'key': None,
                                   'pick': None, 'detail': {}, 'msg': '', 'mode': 'list', 'form': {}, 'files': None})


# ---------------------------------------------------------------------- what the filters offer
# The server's catalog (its cars' and stages' names, as the event builder has them), asked for once in a thread
_NAMES = {'cars': {}, 'stages': {}, 'asked': False}


def _names(a):
    if not _NAMES['asked'] and getattr(a, 'api', None) is not None and a.api.configured:
        _NAMES['asked'] = True

        def go():
            try:
                cat = a.api.catalog() or {}
                cars = {c['id']: c['name'] for c in cat.get('cars') or () if c.get('id') and c.get('name')}
                stages = {s['stageId']: '%s · %s' % (r.get('name') or '', s.get('name') or s['stageId'])
                          for r in cat.get('rallies') or () for s in r.get('stages') or () if s.get('stageId')}
            except Exception:
                _NAMES['asked'] = False            # (asked again the next time the page is drawn)
                return
            _NAMES['cars'], _NAMES['stages'] = cars, stages
        threading.Thread(target=go, daemon=True).start()
    return _NAMES


def car_name(a, car_id):
    """A car's name: as a daily or a time trial names it, else the catalog's, else its id in words (HyundaiI20NRally2
    -> Hyundai I20 N Rally2)."""
    for x in list((a.dailies or {}).values()) + list((getattr(a, 'tt', None) or {}).values()):
        ch = x.get('ch') or {}
        if ch.get('carId') == car_id and ch.get('car'):
            return ch['car']
    known = _names(a)['cars'].get(car_id)
    return known or re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', car_id or '?')


def stage_options(a):
    """[(stage id or None, its name)]: any stage, then today's dailies' and the week's time trials' stages."""
    out, seen = [(None, _('Any stage'))], set()
    for x in list((a.dailies or {}).values()) + list((getattr(a, 'tt', None) or {}).values()):
        ch = x.get('ch') or {}
        sid = ch.get('stageId')
        if sid and sid not in seen:
            seen.add(sid)
            out.append((sid, stage_name(ch)))
    return out


def stage_label(a, stage_id):
    """A stage's name: as today's events name it, else its id in words (GreeceS4LoutrakiFullForward -> Greece ·
    Loutraki · Full · Forward); None: any stage."""
    if not stage_id:
        return _('Any stage')
    named = dict(stage_options(a)).get(stage_id) or _names(a)['stages'].get(stage_id)
    if named:
        return named
    words = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', re.sub(r'S\d+', ' ', stage_id)).split()
    return ' · '.join(words) or stage_id


def car_options(a):
    """The game's cars, the dailies' first."""
    first = [((x.get('ch') or {}).get('carId')) for x in (a.dailies or {}).values()]
    return list(dict.fromkeys([c for c in first if c] + sorted(gear.GAME_CARS)))


def surface_of(stage_id):
    low = (stage_id or '').lower()
    return next((v for k, v in SURFACE_OF.items() if low.startswith(k)), None)


def _filters(ig):
    a, s = ig.app, _mem(ig)
    cars = car_options(a)
    cars += [c for c in dict.fromkeys(d['car'] for d in s.get('opened') or ()) if c not in cars]   # (a code's car)
    if s['car'] not in cars:
        s['car'] = cars[0] if cars else None
    stages = stage_options(a)
    if s['stage'] not in [k for k, _n in stages]:
        s['stage'] = None
    return cars, stages


# ---------------------------------------------------------------------- data
def refresh(ig, force=False):
    a, s = ig.app, _mem(ig)
    key = (s['car'], s['stage'], s['sort'])
    if not force and key == s['key'] and time.monotonic() - s['at'] < REFRESH_S:
        return
    if not a.api.configured or s.get('busy'):
        return
    s['busy'], s['key'], s['at'] = True, key, time.monotonic()

    def go():
        try:
            got, msg = a.api.setups(car=key[0], track=key[1], surface=surface_of(key[1]), sort=key[2]), ''
        except Exception as e:
            got, msg = None, str(e)
        s['busy'] = False
        if (s['car'], s['stage'], s['sort']) != key:
            return
        if got is not None:                      # (setups opened by their code stay listed for their car: private ones)
            have = {x['code'] for x in got}
            got = [d for d in s.get('opened') or () if d['car'] == key[0] and d['code'] not in have] + got
        s['list'] = got
        if msg:                                  # (a message of its own only: not over what a click just said)
            s['msg'] = msg
        if got and s['pick'] not in [x['code'] for x in got]:
            s['pick'] = got[0]['code']
    threading.Thread(target=go, daemon=True).start()


def _detail(ig, code):
    """One setup with its settings (fetched once, in a thread) -> it, or None while it comes."""
    a, s = ig.app, _mem(ig)
    d = s['detail'].get(code)
    if d is None and code not in s.setdefault('asking', set()):
        s['asking'].add(code)

        def go():
            try:
                s['detail'][code] = a.api.setup(code)
            except Exception as e:
                s['detail'][code] = False        # (not asked again every frame: a click asks again)
                s['msg'] = str(e)
            s['asking'].discard(code)
        threading.Thread(target=go, daemon=True).start()
    return d if isinstance(d, dict) else None


# ---------------------------------------------------------------------- the page
def part(ig):
    """The SETUPS part under COMMUNITY's tabs."""
    a, s = ig.app, _mem(ig)
    cars, stages = _filters(ig)
    refresh(ig)
    stage_label = dict(stages).get(s['stage'], _('Any stage'))
    pick = setups.picked(s['car'], s['stage'])
    bar = row(cyc('setcar', car_name(a, s['car']), 340), sp(14), cyc('setstage', stage_label, 380), sp(14),
              _toggle('setsort:top', _('BEST'), s['sort'] == 'top'), sp(6), _toggle('setsort:new', _('NEWEST'), s['sort'] == 'new'),
              sp(fill=1), quiet(tab_id(TAB, 'setmode', 'files'), _('MY FILES')), sp(8),
              quiet(tab_id(TAB, 'setmode', 'code'), _('OPEN A CODE')), sp(8),
              primary(tab_id(TAB, 'setmode', 'share'), _('SHARE MY SETUP')), va='c', pad=[0, 0, 0, 14])
    opened = s.get('open')
    if opened == 'setcar':                       # (the name clicked: every car to pick from, scrolling)
        bar = col(bar, row(pick_list(TAB, 'setcar', [car_name(a, c) for c in cars],
                                     cars.index(s['car']) if s['car'] in cars else -1, 340 + 2 * 46), pad=[0, 0, 0, 14]))
    elif opened == 'setstage':
        keys = [k for k, _n in stages]
        bar = col(bar, row(sp(w=340 + 2 * 46 + 14, h=1),
                           pick_list(TAB, 'setstage', [n for _k, n in stages],
                                     keys.index(s['stage']) if s['stage'] in keys else -1, 380 + 2 * 46),
                           pad=[0, 0, 0, 14]))
    using = txt(_('DRIVE puts on: %s') % pick['title'] if pick else _('On your car: your own setup. Pick one below, then LOAD ON MY CAR.'), 17,
                'medium', GREEN if pick else MUTED, pad=[0, 0, 0, 12])
    if s['mode'] == 'share':
        body = _share_form(ig, stages)
    elif s['mode'] == 'code':
        body = _code_form(ig)
    elif s['mode'] == 'files':
        body = _files(ig)
    else:
        body = _list_and_card(ig)
    return col(bar, using, txt(s['msg'], 16, 'medium', MUTED, wrap=True, pad=[0, 0, 0, 10]) if s['msg'] else None, body)


def cyc(field, label, w):
    """‹ name ›: the arrows step through; the name opens the whole list (pick_list)."""
    return row(quiet(tab_id(TAB, field, '-1'), '‹', p=[14, 8, 14, 8], va='c'),
               size(btn(tab_id(TAB, field, 'open'), label, bg=PANEL2, hov=LINE2, fg=WHITE, hfg=WHITE, sz=18,
                        f='semi', p=[10, 9, 10, 9], al='f'), w=w, va='c'),
               quiet(tab_id(TAB, field, '1'), '›', p=[14, 8, 14, 8], va='c'))


def _toggle(arg, label, on):
    return btn(tab_id(TAB, *arg.split(':', 1)), label, bg=WHITE if on else PANEL2, hov=WHITE, fg=BG if on else SOFT,
               hfg=BG, sz=16, f='semi', p=[12, 8, 12, 8])


def _row(x, on):
    where = x.get('track') and _('this stage') or (x.get('surface') or _('any stage'))
    # (in words: the game's font has no ▲ or ↓, they showed as "?", the user 29 Nov 2026)
    votes, dls = x.get('votes', 0) or 0, x.get('downloads', 0) or 0
    line = '%s · %s · %s · %s' % ((x.get('author') or {}).get('name') or '?', where,
                                  n_('%d vote', '%d votes', votes) % votes, n_('%d download', '%d downloads', dls) % dls)
    return btn(tab_id(TAB, 'setpick', x['code']), c=col(txt(x['title'], 19, 'semi', WHITE),
                                                         txt(line, 15, 'medium', MUTED)),
               bg=PANEL2 if on else PANEL, hov=PANEL2, p=[16, 10, 16, 10], pad=[0, 0, 0, 4], al='f')


def _list_and_card(ig):
    a, s = ig.app, _mem(ig)
    lst = s['list']
    if lst is None:
        left = empty(_('Couldn\'t load the setups.') if s['msg'] and not s.get('busy') else _('Loading…'))
    elif not lst:
        left = empty(_('No setups for this car and stage yet. Share yours: SHARE MY SETUP.'))
    else:
        left = col(*[_row(x, x['code'] == s['pick']) for x in lst])
    card = _card(ig, next((x for x in lst or () if x['code'] == s['pick']), None)) if lst else None
    # (no scroll bar standing alone beside an empty list)
    return row(size(scroll(left, id='setups:list', **({} if lst else {'bar': False})), w=LIST_W, fill=1),
               sp(GAP), size(card or sp(), w=CARD_W), fill=1)


def _card(ig, x):
    if not x:
        return None
    a, s = ig.app, _mem(ig)
    d = _detail(ig, x['code'])
    picked = setups.picked(x['car'], x.get('track') or s['stage'])
    used = picked and picked.get('code') == x['code']
    who = (x.get('author') or {}).get('name') or '?'
    where = stage_label(a, x['track']) if x.get('track') else (x.get('surface') or _('Any stage'))
    head = col(txt(x['title'], 30, 'bold', WHITE, wrap=True),
               txt('%s · %s · %s' % (car_name(a, x['car']), where, who), 17, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]),
               txt(_('%d votes · %d downloads') % (x.get('votes', 0), x.get('downloads', 0)), 15, 'medium', MUTED,
                   pad=[0, 4, 0, 0]))
    notes = txt(x.get('notes') or '', 17, 'medium', SOFT, wrap=True, pad=[0, 14, 0, 0]) if x.get('notes') else None
    n = len(((d or {}).get('data') or {}).get('by') or {})
    count = txt(_('%d settings') % n if d else _('Couldn\'t load its settings.') if s['detail'].get(x['code']) is False
                else _('Loading its settings…'), 15, 'medium', MUTED, pad=[0, 10, 0, 0])
    use = (primary(tab_id(TAB, 'setunuse', x['code']), _('ON MY CAR  (TAKE OFF)')) if used else
           primary(tab_id(TAB, 'setuse', x['code']), _('LOAD ON MY CAR')))
    more = row(quiet(tab_id(TAB, 'setfile', x['code']), _('SAVE FILE')), sp(8),
               quiet(tab_id(TAB, 'setcopy', x['code']), _('COPY LINK')), sp(8),
               None if x.get('mine') else quiet(tab_id(TAB, 'setvote', x['code']), _('VOTED') if x.get('voted') else _('VOTE')),
               quiet(tab_id(TAB, 'setdel', x['code']), _('DELETE')) if x.get('mine') else None, pad=[0, 10, 0, 0])
    tip = txt(_("LOAD ON MY CAR: DRIVE puts it on your car (already at the Service Park or on the start line: at "
                "once). DRIVE's own screen offers it too, under SETUP."), 15, 'medium', MUTED,
              wrap=True, pad=[0, 12, 0, 0])
    return box(col(head, notes, count, row(use, pad=[0, 16, 0, 0]), more, tip), bg=PANEL, p=[22, 18, 22, 18])


def _share_form(ig, stages):
    a, s = ig.app, _mem(ig)
    f = s['form']
    got = f.get('setup')
    if got is None:
        last = setups.recent()[:8]
        rows = [btn(tab_id(TAB, 'setlast', str(i)), c=col(txt('%s · %s' % (car_name(a, x['car']), stage_label(a, x.get('stage'))),
                                                            19, 'semi', WHITE),
                                                        txt(_('Your setup at the finish, %s') % time.strftime('%d %b %H:%M', time.localtime(x['at'])),
                                                            15, 'medium', MUTED)),
                    bg=PANEL2, hov=WHITE, hfg=BG, p=[16, 10, 16, 10], pad=[0, 0, 0, 4], al='f')
                for i, x in enumerate(last)]
        read = col(txt(_('Pick a stage you finished: its setup at the finish line is shared.'), 18, 'medium', SOFT, wrap=True),
                   col(*rows, pad=[0, 12, 0, 0]) if rows else
                   txt(_('Finish a stage with ACR DAILY first: its setup is kept at the line.'), 16, 'medium', MUTED,
                       wrap=True, pad=[0, 10, 0, 0]),
                   row(quiet(tab_id(TAB, 'setmode', 'list'), _('BACK')), pad=[0, 14, 0, 0]))
        return box(read, bg=PANEL, p=[22, 18, 22, 18])
    pub = f.get('public', True)
    where = stage_label(a, f.get('stage')) if 'stage' in f else dict(stages).get(s['stage'], _('Any stage'))
    return box(col(
        txt(_('%d settings, %s') % (len(got.get('by') or {}), car_name(a, f.get('car') or s['car'])), 18, 'medium', GREEN),
        txt(_('For: %s') % where, 16, 'medium', MUTED, pad=[0, 6, 0, 0]),
        row(_toggle('setwhere:stage', _('THIS STAGE'), f.get('stage') is not None), sp(6),
            _toggle('setwhere:any', _('ANY STAGE'), f.get('stage') is None), pad=[0, 10, 0, 0]) if f.get('stage0') else None,
        txt(_('NAME'), 14, 'semi', MUTED, pad=[0, 16, 0, 4]),
        size(box(edit(tab_id(TAB, 'settitle'), f.get('title') or '', _('Safe and stable'), fill=1), bg=PANEL2,
                 p=[12, 8, 12, 8], ol=LINE2), w=640),
        txt(_('NOTES'), 14, 'semi', MUTED, pad=[0, 14, 0, 4]),
        size(box(edit(tab_id(TAB, 'setnotes'), f.get('notes') or '', _('What it is good for'), multi=True, fill=1),
                 bg=PANEL2, p=[12, 8, 12, 8], ol=LINE2), w=640, h=120),
        row(_toggle('setpub:1', _('PUBLIC'), pub), sp(6), _toggle('setpub:0', _('PRIVATE: BY CODE ONLY'), not pub),
            pad=[0, 14, 0, 0]),
        row(primary(tab_id(TAB, 'setsend'), _('SHARE')), sp(8), quiet(tab_id(TAB, 'setsave'), _('SAVE FILE ONLY')), sp(8),
            quiet(tab_id(TAB, 'setmode', 'list'), _('BACK')), pad=[0, 16, 0, 0])), bg=PANEL, p=[22, 18, 22, 18])


def _code_form(ig):
    s = _mem(ig)
    return box(col(txt(_('A setup\'s code is the end of its link: acrdaily.com/setups/<code>.'), 18, 'medium', SOFT, wrap=True),
                   size(box(edit(tab_id(TAB, 'setcode'), s.get('code') or '', 'abcd2345ef', fill=1), bg=PANEL2,
                            p=[12, 8, 12, 8], ol=LINE2), w=420, pad=[0, 12, 0, 0]),
                   row(primary(tab_id(TAB, 'setopen'), _('OPEN')), sp(8), quiet(tab_id(TAB, 'setmode', 'list'), _('BACK')),
                       pad=[0, 14, 0, 0])), bg=PANEL, p=[22, 18, 22, 18])


def _files(ig):
    s = _mem(ig)
    if s['files'] is None:
        s['files'] = setups.files()
    rows = [btn(tab_id(TAB, 'setfileuse', str(i)), c=col(txt(x['title'], 19, 'semi', WHITE),
                                                        txt('%s · %s' % (x['car'], os.path.basename(p)), 15, 'medium', MUTED)),
                bg=PANEL, hov=PANEL2, p=[16, 10, 16, 10], pad=[0, 0, 0, 4], al='f')
            for i, (p, x) in enumerate(s['files'])]
    return col(txt(_('Setup files in your folder (a friend\'s: put the .acrsetup file there). Click one to USE it.'), 17,
                   'medium', SOFT, wrap=True, pad=[0, 0, 0, 10]),
               row(quiet(tab_id(TAB, 'setfolder'), _('OPEN FOLDER')), sp(8), quiet(tab_id(TAB, 'setmode', 'list'), _('BACK')),
                   pad=[0, 0, 0, 12]),
               scroll(col(*rows), id='setups:files') if rows else empty(_('No setup files yet.')))


# ---------------------------------------------------------------------- what is clicked, typed
def click(ig, action, arg):
    a, s = ig.app, _mem(ig)
    s['msg'] = ''
    cars, stages = _filters(ig)
    if action in ('setcar', 'setstage'):
        opts = cars if action == 'setcar' else [k for k, _n in stages]
        key = 'car' if action == 'setcar' else 'stage'
        if arg == 'open':                        # (the name: its list opened, or closed again)
            s['open'] = None if s.get('open') == action else action
            return
        s['open'] = None
        i = opts.index(s[key]) if s[key] in opts else 0
        if arg and arg.startswith('p') and arg[1:].isdigit():
            if int(arg[1:]) >= len(opts):
                return
            s[key] = opts[int(arg[1:])]
        else:
            s[key] = opts[(i + (1 if arg == '1' else -1)) % len(opts)] if opts else None
        s['list'], s['pick'] = None, None
        refresh(ig, force=True)
    elif action == 'setsort':
        s['sort'] = 'new' if arg == 'new' else 'top'
        s['list'] = None
        refresh(ig, force=True)
    elif action == 'setmode':
        s['mode'] = arg if arg in ('list', 'share', 'code', 'files') else 'list'
        if s['mode'] == 'files':
            s['files'] = None
        if s['mode'] == 'share':
            s['form'] = {'public': True}
    elif action == 'setpick':
        s['pick'] = arg
    elif action in ('setuse', 'setunuse', 'setfile', 'setcopy', 'setvote', 'setdel'):
        _on_setup(ig, action, arg)
    elif action == 'setlast':                    # (a finish's setup: its car and stage come with it)
        try:
            x = setups.recent()[int(arg)]
        except (IndexError, ValueError, TypeError):
            return
        s['form'].update(setup=x['setup'], car=x['car'], stage=x.get('stage'), stage0=x.get('stage'))
    elif action == 'setwhere':
        s['form']['stage'] = s['form'].get('stage0') if arg == 'stage' else None
    elif action == 'setpub':
        s['form']['public'] = arg == '1'
    elif action in ('setsend', 'setsave'):
        _share(ig, action == 'setsave')
    elif action == 'setopen':
        _open_code(ig, (s.get('code') or '').strip().lower())
    elif action == 'setfolder':
        os.makedirs(setups.DIR, exist_ok=True)
        os.startfile(setups.DIR)          # noqa (Windows: the folder in Explorer, over the game)
    elif action == 'setfileuse':
        try:
            _p, x = s['files'][int(arg)]
            setups.pick(x, x.get('track'))
            s['msg'] = _('%s: DRIVE puts it on the %s.') % (x['title'], car_name(a, x['car']))
        except (IndexError, ValueError, TypeError, setups.SetupError) as e:
            s['msg'] = str(e)


def text(ig, field, words):
    s = _mem(ig)
    if field == 'settitle':
        s['form']['title'] = words
    elif field == 'setnotes':
        s['form']['notes'] = words
    elif field == 'setcode':
        s['code'] = words


def _on_setup(ig, action, code):
    a, s = ig.app, _mem(ig)
    x = next((y for y in s['list'] or () if y['code'] == code), None) or s['detail'].get(code)
    if not x:
        return
    if action == 'setcopy':
        try:
            a.root.clipboard_clear()
            a.root.clipboard_append('%s/setups/%s' % (a.api.site, code))
            s['msg'] = _('Link copied.')
        except Exception:
            pass
        return
    if action == 'setunuse':                     # (the pick that shows, the stage's or the any-stage one)
        got = setups.picked(x['car'], x.get('track') or s['stage'])
        if got and got.get('code') == code:
            setups.unpick(x['car'], got.get('stage'))
        s['msg'] = _('Taken off: DRIVE keeps your own setup.')
        return

    def go():
        try:
            if action == 'setvote':
                r = a.api.setup_vote(code, not x.get('voted'))
                x['voted'], x['votes'] = r.get('voted'), r.get('votes', x.get('votes'))
                return
            if action == 'setdel':
                a.api.setup_delete(code)
                s['list'] = [y for y in s['list'] or () if y['code'] != code]
                s['msg'] = _('Deleted.')
                return
            d = s['detail'].get(code) or a.api.setup(code)
            s['detail'][code] = d
            full = dict(x, setup=d['data'], author=(d.get('author') or {}).get('name'))
            if action == 'setuse':
                setups.pick(full, x.get('track'))    # (a stage's setup: on its stage; else on any)
                s['msg'] = _('%s: DRIVE puts it on the %s.') % (x['title'], car_name(a, x['car']))
                _put_now(ig, d['data'])
            else:
                path = setups.write_file(full)
                s['msg'] = _('Saved: %s') % path
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


def _put_now(ig, data):
    """Already in that car on a start line or at a Service Park: on it now too (the game mod answers if it can)."""
    def put():                                   # (on the app's own thread: the command's number isn't raced)
        try:
            ig.cmd = {'n': ig.cmd['n'] + 1, 'do': 'putsetup', 'setup': data}
        except Exception:
            pass
    try:
        ig.app.root.after(0, put)
    except Exception:
        pass


def _share(ig, file_only):
    a, s = ig.app, _mem(ig)
    f = s['form']
    title = (f.get('title') or '').strip()
    if len(title) < 2:
        s['msg'] = _('Give it a name first.')
        return
    car = f.get('car') or s['car']
    stage = f['stage'] if 'stage' in f else s['stage']
    doc = {'car': car, 'track': stage, 'surface': surface_of(stage or f.get('stage0')), 'title': title,
           'notes': f.get('notes') or '', 'setup': f['setup'], 'author': a.s.get('name')}
    if file_only:
        s['msg'] = _('Saved: %s') % setups.write_file(doc)
        return

    def go():
        try:
            r = a.api.setup_share({'car': doc['car'], 'track': doc['track'], 'surface': doc['surface'], 'title': title,
                                   'notes': doc['notes'], 'data': doc['setup'], 'public': bool(f.get('public', True))})
            setups.write_file(dict(doc, code=r['code']))
            s['msg'] = (_('Shared. Its link: %s') % ('%s/setups/%s' % (a.api.site, r['code'])) if f.get('public', True)
                        else _('Shared privately. Its code: %s (send it, or the file).') % r['code'])
            # (the list shows it at once, picked: its car and stage in the filters; a private one kept listed, as one
            # opened by its code)
            mine = {'code': r['code'], 'car': doc['car'], 'track': doc['track'], 'surface': doc['surface'], 'title': title,
                    'notes': doc['notes'], 'public': bool(f.get('public', True)), 'votes': 0, 'downloads': 0,
                    'author': {'name': a.s.get('name')}, 'mine': True, 'data': doc['setup']}
            s['detail'][r['code']] = mine
            s['opened'] = [mine] + [x for x in s.get('opened') or () if x['code'] != r['code']]
            s['car'] = doc['car']
            s['stage'] = doc['track'] if doc['track'] in [k for k, _n in stage_options(a)] else None
            s['mode'], s['list'], s['pick'] = 'list', [mine], r['code']
            refresh(ig, force=True)
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()


def _open_code(ig, code):
    a, s = ig.app, _mem(ig)
    if not re.match(r'^[a-z0-9]{10}$', code):
        s['msg'] = _('A code is 10 letters and numbers.')
        return

    def go():
        try:
            d = a.api.setup(code)
            s['detail'][code] = d
            s['opened'] = [d] + [x for x in s.get('opened') or () if x['code'] != code]
            same_car = s['car'] == d['car']
            s['car'], s['stage'] = d['car'], d.get('track') if d.get('track') in [k for k, _n in stage_options(a)] else None
            s['list'] = [d] + [x for x in (s['list'] or ()) if same_car and x['code'] != code]
            s['pick'], s['mode'] = code, 'list'
            s['key'], s['at'] = (s['car'], s['stage'], s['sort']), time.monotonic()
            refresh(ig, force=True)              # (the car's public ones under it)
        except Exception as e:
            s['msg'] = str(e)
    threading.Thread(target=go, daemon=True).start()
