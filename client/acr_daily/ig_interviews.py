"""INTERVIEWS in the game: the day's voice messages, daily by daily, to listen to after driving it (the user, 4 Dec 2026:
"For each daily, there should be a database (maybe below "WATCH" a button called "INTERVIEWS"?) where one can listen
to the voice messages of the day after driving. That would be nicer than waiting on TV to listen to someone").

Each daily: the drivers who left a message after their run (the post-race interview: questionnaire.py, radio.py), their
time, the question's answer, PLAY. The server's /api/comments/live (what TV's reporter plays) lists them; a message is
kept until its daily is over (midnight UTC, comments.js voiceCleanup). A daily not driven yet: its messages stay
closed (no hints before your own go)."""
import os
import threading
import time

from .i18n import _
from .ingamekit import (ACC, FG2, MUTED, PANEL, PANEL2, SOFT, WHITE, box, chip, col, empty, fmt_ms, kicker, primary,
                        quiet, row, size, sp, stage_name, tab_id, txt)

TAB = 'interviews'
EVERY_S = 30.0                       # each daily's messages fetched again this often while the page is on screen


def opened(ig):
    m = ig.mem(TAB)
    m['at'] = -1e9
    refresh(ig)


def _ons(a):
    """[(slot, challenge id, the daily)] of today's dailies."""
    out = []
    for slot, d in sorted((getattr(a, 'dailies', None) or {}).items(), key=lambda kv: str(kv[0])):
        cid = ((d or {}).get('ch') or {}).get('id') if isinstance(d, dict) else None
        if cid and not str(cid).startswith('event:'):
            out.append((slot, cid, d))
    return out


def driven(a, slot):
    try:
        return bool(a._driven(slot))
    except Exception:
        return False


def refresh(ig):
    """Every driven daily's voice messages, fetched in a thread (at most every EVERY_S): mem 'by' {cid: [answers]}."""
    a = ig.app
    m = ig.mem(TAB)
    now = time.monotonic()
    if m.get('busy') or now - m.get('at', -1e9) < EVERY_S or not a.api.configured or not a.s.get('token'):
        return
    ons = [(slot, cid) for slot, cid, _d in _ons(a) if driven(a, slot)]
    if not ons:
        return
    m['at'], m['busy'] = now, True

    def go():
        try:
            by = dict(m.get('by') or {})
            for _slot, cid in ons:
                r = a.api.comments_live(cid) or {}
                by[cid] = [x for x in r.get('answers') or () if isinstance(x, dict) and x.get('voice')]
            m['by'] = by
            # (a message deleted on the server (its daily over: comments.js voiceCleanup) is gone from the list: and
            # stopped if it was playing)
            live = {x.get('voice') for xs in by.values() for x in xs}
            if now_playing() is not None and now_playing() not in live:
                stop()
            m.pop('error', None)
        except Exception as e:
            m['error'] = str(e)
        finally:
            m['got'] = True
            m['busy'] = False
    threading.Thread(target=go, daemon=True).start()


# ---------------------------------------------------------------------- playing one
_playing = {'vid': None, 'until': 0.0}


def _file(a, vid):
    """A message's WAV made team radio (as TV plays it), fetched once into the settings folder -> its path."""
    from . import radio, settings
    folder = os.path.join(settings.DIR, 'commentary-radio')
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, 'r%d.wav' % int(vid))
    if os.path.exists(dst):
        return dst
    src = os.path.join(folder, 'v%d.wav' % int(vid))
    if not os.path.exists(src):
        data = a.api.voice_file(vid)
        with open(src + '.tmp', 'wb') as f:
            f.write(data)
        os.replace(src + '.tmp', src)
    try:
        radio.team_radio(src, dst, seed=int(vid))
        return dst
    except Exception:
        return src


def play(ig, vid):
    a = ig.app
    m = ig.mem(TAB)
    stop()
    _playing.update(vid=vid, until=time.monotonic() + 30.0, loading=True)

    def go():
        try:
            path = _file(a, vid)
            if _playing.get('vid') != vid:
                return
            from . import radio
            try:
                ms = radio.wav_ms(path) or 20000
            except Exception:
                ms = 20000
            _playing.update(until=time.monotonic() + ms / 1000.0 + 0.3, loading=False)
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception as e:
            _playing.update(vid=None, loading=False)
            m['error'] = _('That message could not be played (%s).') % e
    threading.Thread(target=go, daemon=True).start()


def stop():
    if _playing.get('vid') is not None:
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
    _playing.update(vid=None, loading=False)


def now_playing():
    if _playing.get('vid') is not None and time.monotonic() > _playing.get('until', 0):
        _playing.update(vid=None)
    return _playing.get('vid')


# ---------------------------------------------------------------------- the page
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')


def day_words(cid):
    """'2026-12-04/1' -> '4 DEC 2026' (the daily's date, UTC)."""
    try:
        y, mo, d = str(cid).split('/')[0].split('-')
        return ('%d %s %s' % (int(d), _(MONTHS[int(mo) - 1]), y)).upper()
    except (ValueError, IndexError):
        return str(cid).split('/')[0]


def _answer(x):
    from . import questionnaire
    q = questionnaire.by_id(x.get('q')) if x.get('q') else None
    try:
        i = int(x.get('a'))
    except (TypeError, ValueError):
        return ''
    if not q or not 0 <= i < len(q.get('a') or ()):
        return ''
    return '%s  ›  %s' % (questionnaire.words(q), questionnaire.words(q['a'][i]))


def _line(x, k, me):
    vid = x.get('voice')
    playing = now_playing() == vid
    if playing and _playing.get('loading'):
        button = quiet(tab_id(TAB, 'stop', vid), _('LOADING…'), va='c')
    elif playing:
        button = primary(tab_id(TAB, 'stop', vid), _('STOP  ■'), va='c')
    else:
        button = primary(tab_id(TAB, 'play', vid), _('PLAY  ›'), va='c')
    if x.get('status') == 'finished' or x.get('ms') is not None:
        when = fmt_ms(x['ms'], 1) if x.get('ms') is not None else ''
    else:
        when = _('DNF') if x.get('status') else ''
    secs = '%d s' % round((x.get('voiceMs') or 0) / 1000.0) if x.get('voiceMs') else ''
    name = (x.get('name') or '') + ('  ' + _('(you)') if me and str(x.get('steamId') or '') == me else '')
    words = _answer(x)
    return box(row(size(col(txt(name, 22, 'bold', WHITE),
                            txt(words, 16, 'medium', SOFT, wrap=True, pad=[0, 4, 0, 0]) if words else None, va='c'),
                        w=900),
                   size(txt(when, 20, 'semi', WHITE, va='c'), w=150),
                   size(txt(secs, 16, 'semi', FG2, va='c'), w=70),
                   sp(fill=1), button, va='c'),
               bg=PANEL if k % 2 == 0 else PANEL2, p=[22, 12, 22, 12])


def page(ig):
    a = ig.app
    if ig.shown:
        refresh(ig)
    m = ig.mem(TAB)
    me = str(a.s.get('steamId') or '')
    head = col(kicker(_('Interviews')),
               txt(_('The drivers\' voice messages after their runs today. Drive a daily to hear its messages.'), 20,
                   'medium', SOFT, wrap=True, pad=[0, 8, 0, 18]))
    if not a.s.get('token'):
        return col(head, empty(_('Not signed in. Sign in from the ACR Daily launcher.')), al='l')
    days = _ons(a)
    if not days:
        msg = getattr(a, 'net_msg', '') or _('Loading today\'s dailies…')
        return col(head, empty(msg), al='l')
    parts = [head]
    for slot, cid, d in days:
        ch = d.get('ch') or {}
        # (the date and which daily: the user, 4 Dec 2026, "should show the date and which dailies")
        title = row(chip(_('DAILY %d') % int(slot) if str(slot).isdigit() else str(slot)), sp(10), chip(day_words(cid), fg=WHITE, bg='3A3A44'), sp(12),
                    txt(stage_name(ch).upper(), 24, 'bold', WHITE, va='c'), sp(12),
                    txt((ch.get('rally') or '').upper(), 16, 'semi', MUTED, va='c'), va='c', pad=[0, 18, 0, 10])
        parts.append(title)
        if not driven(a, slot):
            parts.append(box(txt(_('Drive this daily first: its interviews open once you have had your go.'), 18,
                                 'medium', FG2, wrap=True), bg=PANEL, p=[22, 14, 22, 14]))
            continue
        got = (m.get('by') or {}).get(cid)
        if got is None:
            parts.append(box(txt(m.get('error') or _('Looking…'), 18, 'medium', FG2), bg=PANEL, p=[22, 14, 22, 14]))
            continue
        if not got:
            parts.append(box(txt(_('No voice messages on this daily yet.'), 18, 'medium', FG2), bg=PANEL,
                             p=[22, 14, 22, 14]))
            continue
        parts += [_line(x, k, me) for k, x in enumerate(got)]
    if m.get('error') and m.get('by'):
        parts.append(txt(m['error'], 14, 'medium', MUTED, pad=[0, 10, 0, 0]))
    return col(*parts, al='l')


def click(ig, action, arg):
    try:
        vid = int(arg)
    except (TypeError, ValueError):
        return
    if action == 'play':
        play(ig, vid)
    elif action == 'stop':
        stop()
