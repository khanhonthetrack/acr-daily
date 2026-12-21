"""After a run, on the game's menu pages only, a questionnaire: one multiple-choice question of many (questions.json)
(the user, 1 Dec 2026: "make a questionare ... This multiple choice question is a from a pool of a lot of question"),
then the comment on the run (the user, 1 Dec 2026: "There should be a MCQ, AND THEN (by clicking next), write a
comment"). The free text is the run's comment only: TV's reporter never reads it out.

The question is picked by the run (the same one each time the pages open), in the app's language. NEXT: the comment box
(the line sent on that run before in it); BACK: the question again. SEND: the answer and the comment to the server
(api.comment with q, a and the text; the box left empty: a line written on that run before stays as it was,
src/comments.js). LATER: put away (it is not asked again for that run). TV's reporter tells the answers in recorded
words (tvshow.Reporter: the booth's handover with the driver's name and time, then hers for that answer)."""
import hashlib
import json
import os
import re
import threading

from . import i18n
from .i18n import _

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'questions.json')
_pool = None


def pool():
    global _pool
    if _pool is None:
        try:
            with open(PATH, encoding='utf-8') as f:
                _pool = [q for q in json.load(f).get('questions') or () if q.get('id') and q.get('a')]
        except (OSError, ValueError):
            _pool = []
    return _pool


def words(d, lang=None):
    """A question's or an answer's words in the app's language (English where it has none)."""
    lang = lang or i18n.lang()
    return (d or {}).get(lang) or (d or {}).get('en') or ''


RATE_ONLY = ('hc',)               # REMIX's daily: its score alone, 1 to 10 (no comments on it: hardcore.py on_result)
FULL_KINDS = ('daily', 'live')    # the whole interview (question, voice, text): a daily and a ranked stage only (the user,
                                  # 2 Dec 2026: "only daily and ranked get 3 questions. The rest gets only 1 question (text
                                  # a comment about the stage)")


def question_for(on, sid=''):
    """The question asked on a daily / a ranked stage: one of the pool, the same for every driver of it (the user,
    2 Dec 2026: "The same MCQ question should be asked on the daily. So, there is one global mcq for daily 1, global mcq
    for daily 2. Similar for ranked. Then survey makes sense"). sid: not used any more (it made one each)."""
    qs = pool()
    if not qs:
        return None
    k = int(hashlib.sha1(str(on).encode('utf-8')).hexdigest()[:8], 16)
    return qs[k % len(qs)]


def by_id(qid):
    return next((q for q in pool() if q['id'] == qid), None)


def wanted(app):
    """SETTINGS > Post-race interview: asked after a run (on at first), or never."""
    return (getattr(app, 's', None) or {}).get('interview', True) is not False


def turned_off(app):
    """Switched off in SETTINGS: the one up goes, as LATER does it (one being sent still goes)."""
    z = pending(app)
    if z is not None and z.get('state') in ('ask', 'failed'):
        later(app)


HELD_KINDS = ('live',)            # a ranked session's stages: their interviews once the session is over (#159)


def _session_on(app, on):
    """Is the ranked session the run `on` ('event:<id>/<k>') belongs to still going for me (a stage of it left to drive,
    not out)? Its break is a minute or two: no time for the interview ("there's no chance im taking the time to write out
    a thing when I've got 1min to get ready for the next stage", strandedcomrade, #159, 18 Dec 2026)."""
    m = re.match(r'^event:(\d+)/(\d+)$', str(on or ''))
    run = getattr(app, 'league_run', None)
    if not m or not run or run.get('over'):
        return False
    ev = run.get('ev') or {}
    if str(ev.get('id')) != m.group(1):
        return False
    return int(m.group(2)) + 1 < len(ev.get('stages') or ())


def _held(app):
    h = getattr(app, 'quiz_held', None)
    if not isinstance(h, list):
        h = app.quiz_held = []
    return h


def release(app):
    """The held interviews (a ranked session's stages), the session over: the next one up, if none is (called as the
    interview is looked for: pending). One after another, SS1 first: each stage still gets its own answers."""
    h = getattr(app, 'quiz_held', None)
    if not isinstance(h, list) or not h:
        return
    z = getattr(app, 'quiz', None)
    if isinstance(z, dict) and z.get('state') in ('ask', 'sending', 'failed', 'queued'):
        return
    if _session_on(app, h[-1][0]['on']):              # (the latest stage held: one after it still to drive)
        return
    o, title = h.pop(0)
    o = dict(o)
    offer(app, o, title, early=bool(o.pop('_early', False)), held=True)


def offer(app, o, title=None, early=False, held=False):
    """A run that can be answered on (commentui.offer_comment's offer: {on, what, kind, short}): the post-race
    interview, on the stage after the finish (stage_panel) and on the menu's pages. early: offered at the finish line,
    before the server has the run (the user, 1 Dec 2026: "I didn't see it at the stage, only back in main menu"); its
    SEND waits until the run is in (the server refuses a comment on a run it hasn't: 'drive that daily first'), the
    offer made then (early False) is the same interview, its answers kept."""
    z = getattr(app, 'quiz', None)
    if z and z.get('on') == o['on']:                  # (the same run: its words updated, what was done kept)
        z['what'], z['short'] = o['what'], o['short']
        if o.get('mode'):
            z['mode'] = o['mode']
        if title:
            z['title'] = title
        if not early:
            z['ready'] = True
            if z.get('state') == 'queued':            # (SEND pressed before the run was in: sent now)
                pump(app)
        return
    if not wanted(app):                               # (off in SETTINGS: no window after a run, of any kind)
        return
    if o.get('kind') in HELD_KINDS and not held and o['on'] not in (getattr(app, 'quiz_done', None) or ()):
        h = _held(app)
        mine = dict(o, _early=early)
        old = next((x for x in h if x[0]['on'] == o['on']), None)
        if old is not None:                           # (the same stage again: its words up to date, its place kept)
            if old[0].get('_early') is False:
                mine['_early'] = False                # (once the run is on the server, it stays so)
            h[h.index(old)] = (mine, title or old[1])
            return
        if _session_on(app, o['on']) or h:            # (a stage left to drive; or the last one: after the others)
            h.append((mine, title))
            if not _session_on(app, o['on']):
                release(app)
            return
    rate_only = o.get('kind') in RATE_ONLY
    full = o.get('kind') in FULL_KINDS
    q = question_for(o['on']) if full else None
    full = full and q is not None
    done = getattr(app, 'quiz_done', None)
    if done is None:
        done = app.quiz_done = set()
    if o['on'] in done:
        return
    if z and z.get('state') in ('ask', 'failed') and z.get('ready') and _filled(z):
        # (another run's interview, answered and not sent, the next stage of an event on its way: sent, not lost)
        send(app, z.get('_ui') or _app_ui(app))
    before = (getattr(app, '_comment_said', None) or {}).get(o['on']) or ''
    app.quiz = {'on': o['on'], 'what': o['what'], 'kind': o['kind'], 'short': o['short'],
                'title': title or _('%s · YOUR RUN') % o['short'], 'q': q['id'] if full else None, 'a': None,
                'state': 'ask', 'err': None, 'step': 'answer', 'text': before, 'before': before,
                'tab': 'question' if full else 'text', 'full': full, 'voice': None, 'ready': not early,
                'score': None, 'rate_only': rate_only, 'rate': rate_only or remixed(app, o['on']),
                'mode': o.get('mode') or None, 'open': None}


def remixed(app, on):
    """Is the run's stage one made by ACR Remixer (an event's remixed stage; REMIX's own is RATE_ONLY)? Only those get
    the 1 to 10 score (the user, 4 Dec 2026: "mark a stage from 1 to 10 only remixer. Not for daily stages")."""
    m = re.match(r'^event:(\d+)/(\d+)$', str(on or ''))
    if not m:
        return False
    from . import remix
    run = getattr(app, 'league_run', None) or {}
    ev = run.get('ev') or {}
    if str(ev.get('id')) != m.group(1):
        return False
    stages = ev.get('stages') or []
    k = int(m.group(2))
    sid = (stages[k] or {}).get('stageId') if 0 <= k < len(stages) else None
    return remix.spec_of(sid) is not None


def _filled(z):
    words = (z.get('text') or '').strip()
    return z.get('a') is not None or bool(z.get('voice')) or bool(z.get('score')) or \
        (bool(words) and words != (z.get('before') or '').strip())


def _app_ui(app):
    def ui_(fn, *args):
        from .app import ui
        ui(app.root, fn, *args)
    return ui_


def pending(app):
    z = getattr(app, 'quiz', None)
    z = z if z and z.get('state') in ('ask', 'sending', 'failed', 'queued') else None
    if z is None and isinstance(getattr(app, 'quiz_held', None), list):   # (a ranked session over: its stages', #159)
        release(app)
        z = getattr(app, 'quiz', None)
        z = z if z and z.get('state') in ('ask', 'sending', 'failed', 'queued') else None
    return z


def running(app):
    """A run of mine going on now (a daily's, a league stage's, a time trial's): no interview over it."""
    try:
        if any(d.get('judge') is not None and d['judge'].state == 'running'
               for d in (getattr(app, 'dailies', None) or {}).values()):
            return True
        run = getattr(app, 'league_run', None)
        if run and not run.get('over') and run.get('judge') is not None and run['judge'].state == 'running':
            return True
        tt = getattr(app, '_tt_running', None)
        return bool(tt and tt())
    except Exception:
        return False


def on_stage(app):
    """The interview over the stage now: one to answer, the game on a stage (the results screen after the finish line,
    the next stage of an event before its start), not while driving, nor while watching."""
    if pending(app) is None or running(app):
        return False
    w = getattr(app, 'watch', None)
    if w is not None and getattr(w, 'on', False):
        return False
    try:
        return bool(app._on_stage())
    except Exception:
        return False


def pick(app, i):
    z = pending(app)
    q = by_id(z['q']) if z else None
    if q and 0 <= i < len(q['a']):
        z['a'] = i


def rate(app, n):
    """The stage's score, 1 to 10 (the user, 3 Dec 2026: "a question how would you vote this stage from 1 to 10"):
    on the interview's first step, or a text-only one's, or REMIX's alone; the same again: taken back."""
    z = pending(app)
    if z and z.get('rate') and 1 <= n <= 10:
        z['score'] = None if z.get('score') == n else n


TABS = ('question', 'voice', 'text')   # the interview's steps, in order (1 of 3, 2 of 3, 3 of 3)


def _to(z, t):
    z['tab'], z['err'] = t, None
    z['step'] = 'answer' if t == 'question' else 'comment'


def next_step(app):
    """NEXT (the user, 2 Dec 2026: "question 1 of 3, it's a multiple choice question, then there is a button NEXT, the
    second 2 of 3 it's record NEXT, 3 of 3 is text message. the users can then press SEND. Instead of having 3 tabs"):
    the question (an answer picked) -> the voice message (optional; a recording going on is stopped and kept) -> the
    text."""
    z = pending(app)
    if not z or not z.get('full', True):
        return
    t = z.get('tab', 'question')
    if t == 'question' and z['a'] is not None:
        _to(z, 'voice')
    elif t == 'voice':
        m = getattr(app, '_mic', None)
        if m is not None and m.state == 'recording':
            m.stop()
        _to(z, 'text')


def back(app):
    """BACK: the step before (what was done kept)."""
    z = pending(app)
    if not z or not z.get('full', True):
        return
    t = z.get('tab', 'question')
    if t == 'text':
        _to(z, 'voice')
    elif t == 'voice':
        m = getattr(app, '_mic', None)
        if m is not None and m.state == 'recording':
            m.stop()
        _to(z, 'question')


def tab(app, t):
    """A step of the post-race interview by name (no tabs drawn any more: NEXT / BACK; kept for the comment key)."""
    z = pending(app)
    if z and t in TABS and (z.get('full', True) or t == 'text'):
        _to(z, t)


def hotkey(app):
    """The comment key (F9, or the one picked in SETTINGS › Timer › Keys in the game; a wheel's COMMENT button) with the
    interview up, as the old comment card had it (the user, 2 Dec 2026: "for comment or record use also the old key
    binding (like F9 in my case)"): on the text, or a text-only interview, the box to type in (opened by the mod:
    stage_state's 'act'); else the voice message, recorded or stopped. -> 'type', 'rec' or None (none up)."""
    z = pending(app)
    if z is None or z.get('rate_only'):
        return None
    if not z.get('full', True) or z.get('tab') == 'text':
        return 'type'
    _to(z, 'voice')
    voice(app, 'rec')
    return 'rec'


def mic(app):
    m = getattr(app, '_mic', None)
    from . import copilot, radio, settings
    c = copilot.settings_of(getattr(app, 's', {}) or {})      # (the microphone picked in SETTINGS, and its gain)
    if m is None or (m.state != 'recording' and (m.name, m.gain) != (c['mic'], c['micgain'])):
        m = app._mic = radio.Mic(os.path.join(settings.DIR, 'interview'), c['mic'], c['micgain'])
    return m


def voice(app, what):
    """The voice tab's buttons: 'rec' (record, or stop), 'play' (listen to it as TV will play it: team radio), 'redo'
    (put it away)."""
    z = pending(app)
    if z is None:
        return
    m = mic(app)
    if what == 'rec':
        if m.state == 'recording':
            m.stop()
        else:
            z['voice'] = None
            m.start(z.get('on'))
    elif what == 'redo':
        m.stop()
        z['voice'] = None
    elif what == 'play' and z.get('voice'):
        def go(path=z['voice']['path']):
            from . import radio
            out = path[:-4] + '-radio.wav'
            try:
                radio.team_radio(path, out)
                from . import commentator
                p = commentator.booth(app).player
                if p is not None:
                    p.play(out, 90)
            except Exception:
                pass
        threading.Thread(target=go, daemon=True).start()


def _voice_state(app, z):
    """The recording just saved: kept as the message to send (only one made for this interview: not the last run's).
    Taken once per recording (its take, not its path: every recording of a run is saved to the same file), so a
    deleted one doesn't come back, and one recorded after a DELETE is kept."""
    m = getattr(app, '_mic', None)
    took = (m.path, getattr(m, 'take', 0)) if m is not None else None
    if m is not None and m.state == 'saved' and m.path and z.get('_voice_taken') != took and \
            getattr(m, 'on', None) == z.get('on'):
        z['voice'] = {'path': m.path, 'ms': m.ms}
        z['_voice_taken'] = took
    return m


def may_open(z):
    """May the driver show this line to everyone (once the event has closed)? A league event's whose organizer left it
    to each driver (commentsMode 'driver')."""
    return bool(z) and str(z.get('on') or '').startswith('event:') and z.get('mode') == 'driver'


def toggle_open(app):
    """FOR EVERYONE: the line shown on the event's page to everyone too, once it has closed (server src/comments.js)."""
    z = pending(app)
    if may_open(z):
        z['open'] = not z.get('open')


def text(app, words):
    """The comment box's words as typed (one line, MAX at most)."""
    from .commentui import MAX
    z = pending(app)
    if z is not None:
        z['text'] = ' '.join(str(words or '').split())[:MAX]


def _vote(app, on, score):
    """The stage's score to the server (src/stagevotes.js) -> None, or why not (kept to itself: a score is a bonus)."""
    try:
        app.api.stage_vote(on, score)
        return None
    except Exception as e:                          # (ApiError: not a run of mine, an old server; the network)
        return str(e)


def later(app):
    z = getattr(app, 'quiz', None)
    m = getattr(app, '_mic', None)
    if m is not None:                               # (put away while recording: the microphone off)
        m.stop()
    if z and z.get('score') and z.get('ready', True) and z.get('state') in ('ask', 'failed'):
        # (a score picked, then LATER: it is still sent, on its own; the rest put away as before. A review, 3 Dec 2026)
        on, score = z['on'], z['score']
        threading.Thread(target=lambda: _vote(app, on, score), daemon=True).start()
    if z:
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None


def send(app, ui):
    """SEND: the answer to the server (a thread); ui(fn, *args): back on the app's own thread."""
    z = pending(app)
    if z is None:
        return
    # (the box as it was: nothing sent for the line, the one written before stays; changed, or emptied: that is sent)
    words = (z.get('text') or '').strip()
    line = None if words == (z.get('before') or '').strip() else words
    vo = z.get('voice')
    flip = z.get('open') is not None and may_open(z) and bool(words)   # (FOR EVERYONE changed, on a line)
    if z['a'] is None and line is None and not vo and not z.get('score') and not flip:   # (nothing to send yet)
        z['err'] = _('Score the stage first.') if z.get('rate_only') else \
            _('Answer the question, record a message or write a line first.') if z.get('full', True) else \
            _('Score the stage or write a line first.') if z.get('rate') else _('Write a line first.')
        return
    z['_ui'] = ui
    m = getattr(app, '_mic', None)
    if m is not None and m.state == 'recording':     # (SEND while recording: the message as it is, once saved)
        m.stop()
        z['state'], z['err'] = 'queued', None
        return
    if not z.get('ready', True):                     # (the run not on the server yet: sent once it is, offer)
        z['state'], z['err'] = 'queued', None
        return
    _go(app, z)


def pump(app):
    """A SEND waiting (state 'queued'): sent once the recording is saved and the run is on the server. Called as the
    interview is drawn (its panels, a few times a second)."""
    z = getattr(app, 'quiz', None)
    if not z or z.get('state') != 'queued' or not z.get('ready', True):
        return
    m = getattr(app, '_mic', None)
    if m is not None and m.state == 'recording':
        return
    _go(app, z)


def _go(app, z):
    ui = z.get('_ui') or _app_ui(app)
    words = (z.get('text') or '').strip()
    line = None if words == (z.get('before') or '').strip() else words
    _voice_state(app, z)
    vo = z.get('voice')
    score = z.get('score')
    z['state'], z['err'] = 'sending', None

    def go():
        try:
            if z['on'].startswith('event:'):
                app.flush_leagues()
            if z.get('rate_only'):                  # (REMIX: the score is all there is: its error is the interview's)
                app.api.stage_vote(z['on'], score)
            elif score:                             # (else on its own: a score refused never loses the rest)
                _vote(app, z['on'], score)
            op = z.get('open') if may_open(z) else None
            if not z.get('rate_only') and (z['a'] is not None or line is not None):
                app.api.comment(z['on'], line if line is not None or z['a'] is None else None,
                                z['q'] if z['a'] is not None else None, z['a'], **({'open_': op} if op is not None else {}))
            elif op is not None and words:          # (FOR EVERYONE alone, on the line sent before)
                app.api.comment(z['on'], None, open_=op)
            if vo and not z.get('rate_only'):       # (the voice message, as recorded: TV makes it team radio)
                with open(vo['path'], 'rb') as f:
                    app.api.comment_voice(z['on'], f.read())
            err = None
        except Exception as e:                      # (ApiError, the network)
            err = str(e)
        ui(done, err)

    def done(err):
        if err:
            z['state'], z['err'] = 'failed', err
            return
        z['state'] = 'sent'
        if vo:                                      # (theirs played back on TV if they watch soon: tvshow.Reporter)
            import time
            app._my_voice = {'on': z['on'], 'path': vo['path'], 'at': time.monotonic(), 'played': False}
        app.quiz_done = getattr(app, 'quiz_done', None) or set()
        app.quiz_done.add(z['on'])
        app.quiz = None
        if line is not None:                        # (the comment as sent: the box starts from it next time)
            app._comment_said = getattr(app, '_comment_said', None) or {}
            app._comment_said[z['on']] = line
        try:
            app.sub_l.configure(text=_('Thanks! Your answer is in.'))
            if z['kind'] == 'daily':
                app.refresh_board()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def panel(app, kit):
    """The questionnaire on the menu's pages (ingameapp.card_bar) -> node, or None: nothing to answer."""
    pump(app)
    z = pending(app)
    if z is None:
        return None
    q = by_id(z['q']) if z.get('q') else None
    if 'tab' in z:                                     # (the post-race interview: three tabs, or its text alone)
        return _interview(app, z, q, kit)
    if q is None:
        return None
    box, col, row, sp, txt, primary, quiet, btn = (kit[k] for k in (
        'box', 'col', 'row', 'sp', 'txt', 'primary', 'quiet', 'btn'))
    c = kit['c']
    head = col(txt(z['title'], 20, 'bold', c['WHITE']), txt(z['what'], 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    sending = z['state'] == 'sending'
    note = z['err'] and txt(_('Not sent: %s') % z['err'], 15, 'medium', c['BAD'], wrap=True, pad=[0, 6, 0, 0])
    if z.get('step') == 'comment' and z['a'] is not None:
        # the second step: their answer, then a line of their own on the run (empty: none, or the one before kept)
        size, edit = kit['size'], kit['edit']
        field = size(box(edit('quiz.words', z.get('text') or '', _('How did it go? One line.'), fill=1),
                         bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=640, va='c')
        buttons = row(primary('quiz:send', _('SENDING…') if sending else _('SEND')), sp(8),
                      quiet('quiz:back', _('BACK')), sp(8), quiet('quiz:close', _('LATER')), va='c')
        said = txt('%s  ·  %s' % (words(q['q']), words(q['a'][z['a']])), 16, 'medium', c['SOFT'], wrap=True,
                   pad=[0, 10, 0, 8])
        return box(col(row(head, sp(fill=1), buttons, va='c'), said,
                       txt(_('Your comment on the run (optional): everyone sees it on the results.'), 17, 'semi',
                           c['WHITE'], pad=[0, 0, 0, 8]),
                       field, note),
                   bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 12, 0, 0])
    choices = []
    for i, a in enumerate(q['a']):
        on = z['a'] == i
        choices.append(btn('quiz:pick:%d' % i, words(a), bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'],
                           foc=c['ACC'], fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='semi',
                           p=[14, 7, 14, 7], r=2, ol=c['LINE2'], pad=[0 if not choices else 8, 0, 0, 0]))
    nxt = primary('quiz:next', _('NEXT')) if z['a'] is not None else None
    buttons = row(nxt, sp(8) if nxt else None, quiet('quiz:close', _('LATER')), va='c')
    return box(col(row(head, sp(fill=1), buttons, va='c'),
                   txt(words(q['q']), 19, 'semi', c['WHITE'], pad=[0, 12, 0, 8]),
                   row(*choices, va='c'), note),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 12, 0, 0])


def _interview(app, z, q, kit):
    """POST-RACE INTERVIEW: one window, three steps one after the other (the user, 2 Dec 2026, instead of 3 tabs):
    1 OF 3 the multiple choice (NEXT once one is picked), 2 OF 3 the voice message (20 s at most, played on TV as team
    radio; NEXT with or without one), 3 OF 3 the line on the run (on the results) and SEND, which sends what was done of
    the three. BACK: the step before; LATER puts it away. Another event's: the text alone, SEND."""
    box, col, row, sp, txt, primary, quiet, btn, size = (kit[k] for k in (
        'box', 'col', 'row', 'sp', 'txt', 'primary', 'quiet', 'btn', 'size'))
    c = kit['c']
    stage = kit.get('stage')                           # (over the stage: stage_panel)
    full = z.get('full', True)                         # (a daily, a ranked stage: the three tabs; else the text alone)
    key = kit.get('key')                               # (over the stage: the comment key does TYPE / RECORD, hotkey)

    def keyed(words_):
        return '%s  ·  %s' % (words_, key) if key else words_
    sending = z['state'] in ('sending', 'queued')
    m = _voice_state(app, z)
    head = col(txt(_('POST-RACE INTERVIEW') if full else z.get('title') or _('YOUR COMMENT'), 20, 'bold', c['WHITE']),
               txt(z['what'], 16, 'medium', c['SOFT'], pad=[0, 2, 0, 0]))
    step = TABS.index(z['tab']) if full and z.get('tab') in TABS else len(TABS) - 1
    last = step == len(TABS) - 1
    if last:                                           # (3 OF 3, or the text alone: SEND)
        go = primary('quiz:send', _('SENDING…') if sending else _('SEND'))
    elif z['tab'] == 'question':                       # (1 OF 3: NEXT once an answer is picked)
        go = primary('quiz:next', _('NEXT')) if z['a'] is not None else None
    else:                                              # (2 OF 3: NEXT, a message recorded or not)
        go = primary('quiz:next', _('NEXT'))
    buttons = row(quiet('quiz:back', _('BACK')) if full and step > 0 else None, sp(8) if full and step > 0 else None,
                  go, sp(8) if go else None, quiet('quiz:close', _('LATER')), va='c')
    if full:                                           # ('QUESTION  ·  1 OF 3' and three marks, the step's lit)
        label = (_('QUESTION'), _('VOICE'), _('TEXT'))[step]
        marks = [box(sp(w=28, h=4), bg=c['WHITE'] if i <= step else c['PANEL2'], r=2,
                     pad=[0 if not i else 4, 0, 0, 0]) for i in range(len(TABS))]
        steps = row(txt('%s  ·  %s' % (label, _('%d OF %d') % (step + 1, len(TABS))), 15, 'bold', c['SOFT']),
                    sp(12), *marks, va='c', pad=[0, 12, 0, 12])
    else:
        steps = sp(h=12)
    if z['tab'] == 'voice':
        rec = m is not None and m.state == 'recording'
        if rec:
            from .radio import MAX_S
            left = int(max(0, MAX_S - m.elapsed()))
            status = txt(_('Recording… %d s left') % left, 18, 'bold', 'FF453A')
        elif z.get('voice'):
            status = txt(_('Your message: %d s') % max(1, round(z['voice']['ms'] / 1000.0)), 18, 'bold', c['WHITE'])
        elif m is not None and m.state == 'failed':
            status = txt(_('Could not record: %s') % (m.err or ''), 16, 'semi', c['BAD'], wrap=True)
        else:
            status = txt(_('Nothing recorded yet.'), 16, 'semi', c['SOFT'])
        controls = row(primary('quiz:rec', keyed(_('■  STOP') if rec else _('●  RECORD'))), sp(8),
                       quiet('quiz:play', _('▶  LISTEN AS TEAM RADIO')) if z.get('voice') and not rec else None,
                       sp(8) if z.get('voice') and not rec else None,
                       quiet('quiz:redo', _('DELETE')) if z.get('voice') and not rec else None, va='c')
        # (a line, no more: the user, 1 Dec 2026, "For voice, don't put too much text, just record your impressions
        # for TV"; how messages are played and deleted: docs/voice-messages.md)
        body = col(txt(_('Record your impressions for TV. 20 seconds at most.'),
                       16, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 10]),
                   row(controls, sp(16), status, va='c'))
    elif z['tab'] == 'text' and stage:
        # (over the stage: the line typed in the mod's box, appui.lua chat_open; kept when the game loads the menu)
        typed = (z.get('text') or '').strip()
        body = col(txt(_text_note(z), 17, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 8]),
                   row(size(box(txt(typed or _('How did it go? One line.'), 16, 'medium',
                                    c['WHITE'] if typed else c['SOFT'], wrap=True),
                                bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=400, va='c'), sp(8),
                       quiet('quiz:type', keyed(_('EDIT') if typed else _('TYPE'))), va='c'), _open_btn(z, kit))
    elif z['tab'] == 'text':
        edit = kit['edit']
        body = col(txt(_text_note(z), 17, 'semi', c['WHITE'], wrap=True, pad=[0, 0, 0, 8]),
                   size(box(edit('quiz.words', z.get('text') or '', _('How did it go? One line.'), fill=1),
                            bg=c['PANEL2'], p=[12, 7, 12, 7], r=2, ol=c['LINE2']), w=640, va='c'), _open_btn(z, kit))
    else:
        choices = []
        for i, a in enumerate(q['a']):
            on = z['a'] == i
            choices.append(btn('quiz:pick:%d' % i, words(a), bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'],
                               foc=c['ACC'], fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='semi',
                               p=[14, 7, 14, 7], r=2, ol=c['LINE2'], pad=[0 if not choices else 8, 0, 0, 0]))
        body = col(txt(words(q['q']), 19, 'semi', c['WHITE'], pad=[0, 0, 0, 8]), row(*choices, va='c'),
                   _rating(z, kit, pad=[0, 14, 0, 0]) if z.get('rate') else None)
    if z.get('rate_only'):                             # (REMIX: its score alone)
        body = _rating(z, kit, big=True)
    elif z['tab'] == 'text' and not full and z.get('rate'):   # (an event's remixed stage: its score above the line)
        body = col(_rating(z, kit, pad=[0, 0, 0, 12]), body)
    note = z['err'] and txt(_('Not sent: %s') % z['err'], 15, 'medium', c['BAD'], wrap=True, pad=[0, 6, 0, 0])
    if z['state'] == 'queued':
        note = txt(_('Sent as soon as your time is in.'), 15, 'medium', c['SOFT'], wrap=True, pad=[0, 6, 0, 0])
    return box(col(row(head, sp(fill=1), buttons, va='c'), steps, body, note),
               bg=c['PANEL'], p=[18, 12, 18, 14], r=3, ol=c['ACC'], pad=[0, 0 if stage else 12, 0, 0])


def _rating(z, kit, pad=None, big=False):
    """THE STAGE, 1 TO 10: the stage's score (optional; its own pick again takes it back). Sent with SEND to the ranking
    on the website's ACR Remixer page (server src/stagevotes.js)."""
    btn, row, col, txt, sp = (kit[k] for k in ('btn', 'row', 'col', 'txt', 'sp'))
    c = kit['c']
    cur = z.get('score')
    marks = []
    for n in range(1, 11):
        on = cur == n
        marks.append(btn('quiz:rate:%d' % n, str(n), bg='FFD60A' if on else c['PANEL2'], hov=c['ACC'], foc=c['ACC'],
                         fg=c['BG'] if on else c['SOFT'], hfg=c['WHITE'], sz=16, f='bold', p=[11, 6, 11, 6], r=2,
                         ol=c['LINE2'], pad=[0 if n == 1 else 5, 0, 0, 0]))
    head = txt(_('How was the stage? 1 to 10') if big else _('THE STAGE, 1 TO 10 (optional)'), 19 if big else 15,
               'semi' if big else 'bold', c['WHITE'] if big else c['SOFT'], pad=[0, 0, 0, 8])
    return col(head, row(*marks, va='c'), pad=pad or [0, 0, 0, 0])


def _open_btn(z, kit):
    """FOR EVERYONE, on and off: a league stage's line shown to every driver too once the event has closed."""
    if not may_open(z):
        return None
    c, on = kit['c'], bool(z.get('open'))
    return kit['btn']('quiz:open', (u'\u2713  ' if on else '') + _('FOR EVERYONE ONCE IT CLOSES'),
                      bg=c['WHITE'] if on else c['PANEL2'], hov=c['ACC'], foc=c['ACC'], fg=c['BG'] if on else c['SOFT'],
                      hfg=c['WHITE'], sz=14, f='semi', p=[10, 5, 10, 5], r=2, ol=c['LINE2'], pad=[0, 8, 0, 0])


def _text_note(z):
    """Who sees the line: everyone on a daily's results; an event's, whoever runs it (commentui.NOTE), and everyone
    once it has closed when its organizer opened them all."""
    if z.get('kind') == 'daily':
        return _('Your comment on the run (optional): everyone sees it on the results.')
    if z.get('mode') == 'open' and str(z.get('on') or '').startswith('event:'):
        return _('Whoever runs the event sees it, and everyone once it has closed.')
    from .commentui import NOTE
    return NOTE.get(z.get('kind')) or (NOTE['h2h'] if z.get('kind') == 'live' else NOTE['league'])


def stage_panel(app, kit):
    """The post-race interview over the stage (ingameapp.stage_overlay): the same three tabs, its line typed in the
    mod's box (quiz:type). -> node, or None (none to answer, or not now: on_stage)."""
    if not on_stage(app):
        return None
    pump(app)
    z = pending(app)
    if z is None or (z.get('full', True) and by_id(z.get('q')) is None):
        return None
    return _interview(app, z, by_id(z.get('q')), dict(kit, stage=True, key=comment_key(app)))


def comment_key(app):
    """The comment key the old card had (F9, or the one picked in SETTINGS › Timer › Keys in the game)."""
    try:
        return app.ingame_keys().get('comment') or 'F9'
    except Exception:
        return 'F9'


def stage_state(app):
    """What the mod needs for the interview's box over the stage (appui.lua data.quiz): its words, its hint, the comment
    key and what it does now ('type': the mod opens the box itself; 'rec': it tells the app, quiz:hot -> hotkey); None
    while it isn't up."""
    z = pending(app) if on_stage(app) else None
    if z is None:
        return None
    # (REMIX's, a score alone: no box to type in; the key does nothing, hotkey)
    act = 'rec' if z.get('rate_only') else 'type' if not z.get('full', True) or z.get('tab') == 'text' else 'rec'
    return {'text': z.get('text') or '', 'hint': _('How did it go? One line. Enter to keep it.'),
            'key': comment_key(app), 'act': act}
