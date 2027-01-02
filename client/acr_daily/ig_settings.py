"""SETTINGS in the game (ingamekit.py says how a page is made): the window's settings page (settingsui.py) in its panels,
in five sub-tabs (the user, 15 Dec 2026: "it's too long to scroll"): GENERAL, IN-GAME DISPLAYS, MICROPHONE, WATCH, ABOUT;
each setting's control as small buttons (ON / OFF, the choices, the one on highlighted). Every button calls the app's own
method, as the window's control does (its questions are asked in the game: ingameapp.questions).

Not as the window: picking a language asks first, in the game (YES starts the app again in it, NO changes nothing);
ghost cars switched on don't open the SET UP window (it would sit behind the game): its settings are here, under the
switch; WHAT'S NEW and the photo credits open in the page; signing in is the launcher's."""
import threading
import webbrowser

from . import __version__, i18n
from .i18n import _
from .ingamekit import (ACC, BG, FG2, GOOD, LINE2, MUTED, PANEL, PANEL2, SOFT, WHITE, box, btn, col, edit,
                        kicker, link, quiet, row, rule, size, sp, tab_id, tabs, txt)

TAB = 'settings'
SUBS = (('general', _('GENERAL')), ('displays', _('In-game displays').upper()), ('mic', _('Microphone').upper()),
        ('watch', _('WATCH')), ('about', _('About').upper()))
GAP = 28                             # between the two columns (each half of the page's 1840 less it)
SIZE_STEP = 1.15                     # (the window's − / +: Overlay.resize)
NEWS_EARLIER = 4                     # WHAT'S NEW: this many versions before this one


def _id(action, arg=None):
    return tab_id(TAB, action, arg)


# ---------------------------------------------------------------------- the parts of a panel
def choice(action, arg, label, on, colour=WHITE, **o):
    """A small button of a choice: filled while it is the one on."""
    return btn(_id(action, arg), label, **dict(dict(bg=colour if on else '-', hov=colour if on else PANEL2,
                                                    fg=BG if on else FG2, hfg=BG if on else WHITE, sz=16, f='bold',
                                                    sp=60, p=[12, 6, 12, 6], r=2, ol=None if on else LINE2), **o))


def choices(action, items, on, colour=WHITE, per_row=None, **o):
    """A row (or rows of per_row) of choices: items [(arg, label)], on the arg that's on."""
    per_row = per_row or len(items) or 1
    rows = []
    for i in range(0, len(items), per_row):
        part = items[i:i + per_row]
        rows.append(row(*[choice(action, arg, label, arg == on, colour, pad=[0 if j == 0 else 6, 0, 0, 0])
                          for j, (arg, label) in enumerate(part)], pad=[0, 0 if not rows else 6, 0, 0]))
    return col(*rows, **o)


def switch(action, on, **o):
    """ON / OFF: ON green while on."""
    return row(choice(action, 'on', _('ON'), on, GOOD), choice(action, 'off', _('OFF'), not on, SOFT, pad=[6, 0, 0, 0]),
               **o)


def setting(name, words, control=None, under=None):
    """A setting: its name and what it does, its control at the right (a wide one under them)."""
    head = row(col(txt(name, 20, 'bold', WHITE) if name else None,
                   txt(words, 15, 'medium', FG2, wrap=True, pad=[0, 3, 0, 0]) if words else None, fill=1),
               sp(24), control, va='t')
    return col(head, col(under, pad=[0, 10, 0, 0]) if under else None, pad=[0, 16, 0, 0])


def panel(title, *rows):
    return box(col(row(kicker(title), rule(fill=1, va='c', pad=[12, 0, 0, 0])), *rows),
               bg=PANEL, p=[24, 18, 24, 20], ol=LINE2)


def column(*panels):
    """A column of panels, a gap between them (none over the first: the two columns start level)."""
    return col(*[dict(p, pad=[0, 16 if i else 0, 0, 0]) for i, p in enumerate(x for x in panels if x)], fill=1)


# ---------------------------------------------------------------------- the page
def sub_of(ig):
    """The sub-tab on screen: the one last shown (GENERAL at first)."""
    sub = ig.mem(TAB).get('sub')
    return sub if sub in dict(SUBS) else 'general'


def scroll_key(ig):
    """(ingameapp.page) Each sub-tab keeps its own place: a short one never opens scrolled down past its end."""
    return sub_of(ig)


def page(ig):
    sub = sub_of(ig)
    left, right = columns(ig, sub)
    return col(row(tabs(_id('sub'), SUBS, sub, va='c'), sp(fill=1), pad=[0, 0, 0, 18]),
               row(left, sp(GAP), right))


def columns(ig, sub):
    """A sub-tab's panels, in its two columns."""
    a = ig.app
    m = ig.mem(TAB)
    o = a.s.get('overlay') or {}
    # (0.2: no window to size, no AUTO, no Windows sound: DRIVE goes straight to the Service Park, the app sits in the
    # game; the user, 20 Nov 2026: "most settings are outdated")
    from . import ig_copilot
    if sub == 'displays':
        return column(timer_panel(a, o)), column(displays_panel(a))
    if sub == 'mic':                     # (the microphone, then what speaks through it: CODRIVER's voice)
        return column(ig_copilot.mic_panel(ig)), column(ig_copilot.settings_panel(ig))
    if sub == 'watch':                   # (WATCH's commentators, replays, the overlay for OBS, a motion rig)
        return column(commentary_panel(a), stream_panel(a)), column(replays_panel(a), motion_panel(a))
    if sub == 'about':
        return column(about_panel(a, m)), sp(fill=1)
    return column(language_panel(a), interview_panel(a)), column(account_panel(a), save_panel(), admin_panel(a))


def interview_panel(a):
    """The post-race interview (questionnaire.py) after a run, or never (a player, 15 Dec 2026: "it's annoying to have to
    skip everytime during a rally weekend")."""
    from . import questionnaire
    on, now = questionnaire.wanted(a), questionnaire.parts(a)
    names = (('question', _('QUESTION')), ('voice', _('VOICE')), ('text', _('TEXT')))
    which = row(*[choice('ask', t, (u'\u2713  ' if t in now else '') + name, t in now, pad=[0 if i == 0 else 6, 0, 0, 0])
                  for i, (t, name) in enumerate(names)])
    return panel(_('POST-RACE INTERVIEW'),
                 setting(_('Interview after each stage'),
                         _('Offers a question, a voice message or a comment after each run. When off, this '
                           'window is not shown.'),
                         switch('interview', on)),
                 setting(_('What to ask'), _('Show only the steps you use. At least one stays on.'),
                         under=which) if on else None)


def replays_panel(a):
    """REPLAYS (replays.py): every run kept, how many, and a steward's request sent by itself or asked first."""
    from . import replays
    o = replays.opts(a.s)
    keeps = [(str(n), str(n)) for n in (25, 50, 100, 250, 500)]
    return panel(_('Replays'),
                 setting(_('Keep a replay of every run'), _('Stored on this PC to watch, send or share. A replay '
                                                            'can also confirm a finish that the game did not '
                                                            'save.'),
                         switch('rpl_on', o['on'])),
                 setting(_('How many'), _('The newest replays are kept. Starred and received replays are never '
                                          'deleted.'),
                         under=choices('rpl_keep', keeps, str(o['keep']))),
                 setting(_("Stewards' requests"), _('Stewards can request the replay of a stage. Choose whether '
                                                    'it is sent automatically.'),
                         under=choices('rpl_send', [('auto', _('SEND AUTOMATICALLY')), ('ask', _('ASK FIRST'))], o['send'])))


COMMENTARY_VOLUMES = (25, 50, 75, 100)


def commentary_panel(a):
    """WATCH's commentators (commentator.py): on / off, their words on the broadcast, how loud."""
    from . import commentator
    o = commentator.opts(a.s)
    # (on or off, nothing else: the user, 1 Dec 2026, "In settings just have settings to turn off or on commentary. Dont
    # make it complicated with banter etc."; music, volume, chats and team radio keep their defaults)
    # (each language downloaded or uninstalled here by the player, never by itself: the user, 5 Dec 2026, "It cant just
    # download on the spot. Maybe in settings a player can choose commentary and decide if they need to download or
    # uninstall")
    note = commentator.pack_note(a.s)
    return panel(_('Commentary'),
                 setting(_('Commentators in WATCH'),
                         _('Two commentators and a stage reporter comment on the TV coverage.'),
                         switch('comm_on', o['on'])),
                 setting(_('Languages'), _('Download the ones you want, then USE one. Each takes space on this PC; '
                                           'UNINSTALL frees it.'),
                         under=col(txt(note, 15, 'bold', ACC, wrap=True, pad=[0, 0, 0, 8]) if note else None,
                                   *language_rows(a))))


def language_rows(a):
    """A row per commentary language: its name, how it stands (in use, downloaded, its size, downloading...), its
    buttons (USE, DOWNLOAD / UPDATE / CANCEL, UNINSTALL)."""
    from . import commentator
    using = commentator.lang_of_app(a.s) if commentator.bank_folder(commentator.lang_of_app(a.s)) else None
    rows = []
    for code, name in commentator.LANG_NAMES.items():
        entry = commentator.packs.manifest().get(code)
        st = commentator.packs.state(code)
        state = st['state']
        if entry is None and state != 'shipped':
            continue                                   # (not recorded yet: not offered)
        mb = round(entry['size'] / 1e6) if entry else 0
        here = state in ('shipped', 'ready', 'update')
        words = {'shipped': _('Downloaded'),
                 'ready': _('Downloaded · %d MB') % mb,
                 'update': _('Downloaded · a newer one is out (%d MB)') % mb,
                 'missing': _('%d MB') % mb,
                 'downloading': _('Unpacking %d%%…') % int(100 * (st.get('progress') or 0)) if st.get('step') == 'unpack' else
                 _('Downloading %d%% of %d MB') % (int(100 * (st.get('progress') or 0)), mb),
                 'removing': _('Uninstalling…'),
                 'failed': _('Error: %s') % (st.get('error') or '?')}.get(state, '')
        if code == using:
            words = _('IN USE') + ' · ' + words
        buttons = []
        if here and code != using:
            buttons.append(choice('comm_use', code, _('USE'), False))
        if state in ('missing', 'failed', 'update'):
            buttons.append(choice('comm_get', code, _('GET IT IN THE APP'), False, GOOD))
        if state == 'downloading':
            buttons.append(choice('comm_cancel', code, _('CANCEL'), False))
        if state in ('ready', 'update') or state == 'failed' and commentator.pack_version(code):
            buttons.append(choice('comm_remove', code, _('UNINSTALL'), False, SOFT))
        rows.append(row(size(txt(name, 17, 'bold', WHITE if code == using else SOFT), w=150, va='c'),
                        txt(words, 15, 'medium', GOOD if code == using else FG2, wrap=True, va='c', fill=1),
                        *[x for i, b in enumerate(buttons) for x in ((sp(6),) if i else ()) + (b,)],
                        va='c', pad=[0, 0 if not rows else 8, 0, 0]))
    return rows


def motion_panel(a):
    """A motion rig (motion.py): its seat moves with the car you WATCH, and with your driver's in COPILOT."""
    from . import motion
    o = motion.opts(a.s)
    strength = min(motion.STRENGTHS, key=lambda v: abs(v - o['strength']))
    words = _('Your seat moves with the car you watch, and with your driver\'s car in COPILOT. Set your motion '
              'software to DiRT Rally 2.0 while you watch (UDP port %d).') % o['port']
    if o['on'] and motion.sending():
        words += ' ' + _('Sending now.')
    got = getattr(a, '_motion_test', None)           # (TEST pressed: who had the port then)
    test = _('Tilts the seat gently to both sides, then forward and back, for 4 seconds.')
    if got:
        test = _('UDP port %d is used by %s. Only this program receives the data. If the seat does not move, forward the data from '
                 'this program to your motion software.') % (o['port'], ', '.join(got))
    elif got is not None:
        test = _('No program is listening on UDP port %d. Start your motion software and set it to DiRT Rally 2.0.') % o['port']
    return panel(_('Motion rig'),
                 setting(_('Motion in WATCH and COPILOT'), words, switch('mot_on', o['on'])),
                 setting(_('Test'), test, choice('mot_test', '', _('TEST'), False)),
                 setting(_('When'), _('WATCH only moves the seat with the camera in the car, or always. COPILOT always.'),
                         under=choices('mot_when', [('incar', _('CAMERA IN THE CAR')), ('always', _('ALWAYS'))],
                                       o['when'])),
                 setting(_('Strength'), None, under=choices('mot_str', [(str(v), '%d%%' % v) for v in motion.STRENGTHS],
                                                            str(strength))),
                 setting(_('Invert axes'), _('Inverts movements that are reversed on your motion rig.'),
                         under=row(*[choice('mot_flip', f, label, f in o['flip'], pad=[0 if i == 0 else 6, 0, 0, 0])
                                     for i, (f, label) in enumerate((('pitch', _('PITCH')), ('roll', _('ROLL')),
                                                                     ('surge', _('SURGE')), ('sway', _('SWAY')),
                                                                     ('heave', _('HEAVE'))))])))


def stream_panel(a):
    """The overlay for streaming (broadcastfeed.py): WATCH's car and its gauge in OBS, from this PC."""
    from . import broadcastfeed
    on = bool(a.s.get('streamOverlay'))
    return panel(_('Streaming'),
                 setting(_('Overlay for OBS'), _('While you WATCH, the TV graphics with the followed car\'s gauge: add %s '
                                                  'in OBS as a browser source, 1920 x 1080.') % broadcastfeed.url(),
                         switch('stream', on)))


def language_panel(a):
    langs = [(code, name) for code, name in i18n.LANGS]
    return panel(_('Language'),
                 setting(_('Language'), _('ACR Daily restarts to switch.'),
                         under=choices('lang', langs, i18n.lang(), per_row=5)))


def button_row(a, action, label, i=0, w=120):
    """A wheel's / pad's button for an action (cardbuttons.py): what it is, SET, CLEAR."""
    from . import cardbuttons
    now, cb = cardbuttons.bound(a.s).get(action), getattr(a, '_card_buttons', None)
    cap = cb is not None and bool(cb.capturing) and cb.capturing[0] == action
    return row(size(txt(label, 15, 'bold', FG2), w=w, va='c'), sp(8),
               size(txt(_('PRESS A BUTTON…') if cap else cardbuttons.name(now), 15, 'bold', WHITE if now or cap else FG2,
                        va='c'), w=170),
               choice('btn', 'set-' + action, _('SET'), cap, sz=15, p=[10, 5, 10, 5]), sp(4),
               choice('btn', 'clear-' + action, _('CLEAR'), False, sz=15, p=[10, 5, 10, 5]) if now else None,
               pad=[0, 0 if not i else 6, 0, 0])


def ghost_buttons(a, what='ghosts'):
    """The key and the wheel's / pad's button that hide and show the ghost cars (what 'names': only the names over them) while
    driving: none until set."""
    from . import cardbuttons
    key = cardbuttons.ghost_key(a, what)
    items = [('off', _('NONE'))] + [(k, k) for k in cardbuttons.ghost_keys(a, what)]
    return col(row(size(txt(_('KEY'), 15, 'bold', FG2), w=170, va='c'), sp(8),
                   row(*[choice('gkey' if what == 'ghosts' else 'nkey', arg, label, arg == (key or 'off'), sz=15, p=[8, 5, 8, 5], pad=[0 if i == 0 else 4, 0, 0, 0])
                         for i, (arg, label) in enumerate(items)])),
               button_row(a, what, _('WHEEL / PAD'), 1, w=170), pad=[0, 6, 0, 0])


def timer_panel(a, o):
    keys = a.ingame_keys()
    from .nextcard import GAME_KEYS
    pickers = []
    for action, label in (('comment', _('COMMENT')), ('close', _('CLOSE'))):
        items = [('%s-%s' % (action, k), k) for k in GAME_KEYS]
        pickers.append(row(size(txt(label, 15, 'bold', FG2), w=120, va='c'), sp(8),
                           row(*[choice('key', arg, k, k == keys[action], sz=15, p=[8, 5, 8, 5],
                                        pad=[0 if i == 0 else 4, 0, 0, 0]) for i, (arg, k) in enumerate(items)]),
                           pad=[0, 0 if not pickers else 6, 0, 0]))
    # a wheel's / pad's buttons for the same (cardbuttons.py): SET, then the button
    buttons = [button_row(a, action, label, i) for i, (action, label) in enumerate((('comment', _('COMMENT')), ('close', _('CLOSE'))))]
    scale = '%d %%' % round(100 * float(o.get('scale') or 1.0))
    how_big = row(choice('size', 'down', '-', False, p=[14, 4, 14, 4]),
                  size(txt(scale, 18, 'bold', WHITE, j=1), w=80, va='c'),
                  choice('size', 'up', '+', False, p=[14, 4, 14, 4]))
    places = [('dock', _('BY THE TIMER')), ('top', _('TOP')), ('bottom', _('BOTTOM'))]
    return panel(_('Timer'),
                 setting(_('Show the timer'), _("ACR Daily's timer in the game, with the split standings under it."),
                         switch('timer', bool(o.get('visible', True)))),
                 setting(_('Show split times'), _('Shows your position at each split for a few seconds under the '
                                                  'timer. The finish is always shown.'),
                         switch('splitwin', a.split_window_on())),
                 setting(_('Show your gap'), _('Shows the gap to the leader under the timer while driving. When '
                                               'off, only LIVE and the stage progress are shown.'),
                         switch('gapline', a.gap_on())),
                 setting(_('Size'), _("Size of ACR Daily's displays in the game."), how_big),
                 setting(_('Only on a stage'), _('Hidden in menus.'),
                         switch('only', bool(o.get('onlyOnDaily', True)))),
                 setting(_('Place in the game'), _("Position of ACR Daily's displays: next to the game's timer, "
                                                   'top or bottom.'),
                         under=choices('place', places, a.ingame_place())),
                 setting(_('ACR Daily clock'), _("For when the game's HUD is off."),
                         switch('clock', bool(o.get('inGameClock')))),
                 setting(_('In replays and Photo Mode'), _("Hidden in the game's replay and Photo Mode unless this is on."),
                         switch('replay', bool(o.get('showInReplay')))),
                 setting(_('Keys in the game'), _('The keys for the comment card after a run: write a comment, close.'),
                         under=col(*pickers)),
                 setting(_('Wheel / pad buttons'), _('The same on your wheel or pad: SET, then press the button. '
                                                     'COMMENT again sends what you wrote. You can also click the box.'),
                         under=col(*buttons)))


def displays_panel(a):
    from . import ghostui
    rows = []
    on = a.ghost_cars_on()
    cfg = ghost_cfg(a)
    how_many = row(txt(_('Most cars at once'), 17, 'semi', SOFT, va='c', fill=1),
                   # (together as wide as ON and OFF over them: narrower, a wheel's DOWN from ON went past them)
                   row(*[choice('most', str(n), str(n), n == ghostui.most(cfg), p=[34, 6, 34, 6],
                                pad=[6 if i else 0, 0, 0, 0]) for i, n in enumerate(ghostui.MOST)]),
                   pad=[0, 8, 0, 0])
    fewer = txt(_('The nearest ones. If your frame rate drops, fewer are shown automatically.'), 15, 'medium', MUTED, wrap=True)
    under = col(how_many, fewer)                     # (off: still there. Drivers who had them off never found it, issue #249)
    if on:
        status = getattr(getattr(a, 'ghostcars', None), 'status', None) or ''
        keeper = getattr(a, 'gamemod', None)
        note = keeper.note() if keeper is not None and hasattr(keeper, 'note') else ''
        names = bool(cfg.get('names', True))
        under = col(row(txt(_("Drivers' names"), 17, 'semi', SOFT, va='c', fill=1), switch('names', names)),
                    txt(_('The name over each ghost car.'), 15, 'medium', MUTED, wrap=True),
                    row(txt(_('Show through trees and hills'), 17, 'semi', SOFT, va='c', fill=1),    # (the names)
                        switch('always', bool(cfg.get('always'))), pad=[0, 8, 0, 0]) if names else None,
                    row(txt(_('Transparent when close'), 17, 'semi', SOFT, va='c', fill=1),
                        switch('glass', bool(cfg.get('glass', True))), pad=[0, 8, 0, 0]),
                    txt(_('Ghost cars near your car become transparent. Turn this off if it reduces your frame rate.'), 15, 'medium', MUTED,
                        wrap=True),
                    how_many, fewer,
                    row(size(txt(_('Live server'), 17, 'semi', SOFT), w=160, va='c'),
                        box(edit(_id('liveServer'), cfg.get('liveServer') or '', '', fill=1), bg=PANEL2,
                            p=[12, 6, 12, 6], r=2, ol=LINE2, fill=1), pad=[0, 8, 0, 0])
                    if a.s.get('admin') else None,                     # (a tester's, not the players')
                    txt(' · '.join(x for x in (status, note) if x), 15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0])
                    if (status or note) else None)
    rows.append(setting(_('Ghost cars (test)'), _('The drivers on your stage right now, as cars in the game.'),
                        switch('ghosts', on), under))
    rows.append(setting(_('Ghost cars on / off while driving'), _('Pick a key, or a button on your wheel or pad: a press on the '
                                                                  'stage hides them, another shows them again.'),
                        under=ghost_buttons(a)))
    rows.append(setting(_("Drivers' names on / off while driving"), _('The same for the names alone: the cars stay.'),
                        under=ghost_buttons(a, 'names')))
    from . import rankedchat
    rows.append(setting(_('Ranked chat'), _('The drivers of your ranked session, on the stage. T to write.'),
                        switch('chat', rankedchat.on(a))))
    return panel(_('In-game displays'), *rows)


def ghost_cfg(a):
    from . import ghostui
    return ghostui.config(a.s)


def account_panel(a):
    signed = bool(a.s.get('token'))
    if not signed:                                   # (the sign-in is the launcher's: Steam in the browser)
        return panel(_('Account'), setting(None, _('Not signed in. Sign in on PROFILE.')))
    return panel(_('Account'),
                 setting(a.s.get('name') or _('Signed in'),
                         _('Your runs go on the boards under the account signed in here.'),
                         quiet(_id('signout'), _('SIGN OUT'))))


def save_panel():
    return panel(_('Game save'),
                 setting(_('Restore the save'), _('Puts back the save from before the last DRIVE.'),
                         quiet(_id('restore'), _('RESTORE'))),
                 setting(_('Send diagnostics'), _("Reports a missing time or an incorrect DNF. Sends the app's "
                                                  "log and the game's save."),
                         quiet(_id('diag'), _('SEND'))))


def about_panel(a, m):
    links = row(*[link(_id(action), label, pad=[0 if i == 0 else 22, 0, 0, 0])
                  for i, (action, label) in enumerate((('guide', _('How to play ›')), ('site', _('Website ›')),
                                                       ('discord', _('Discord ›')), ('credits', _('Photo credits ›'))))],
                pad=[0, 14, 0, 0])
    return panel(_('About'),
                 setting(_('ACR Daily %s (beta)') % __version__, _('Daily stages, time trials, rallies and cups for '
                                                                  'Assetto Corsa Rally. Open source (MIT).'),
                         quiet(_id('whatsnew'), _("WHAT'S NEW"))),
                 news(m) if m.get('news') else None,
                 links,
                 credits(m) if m.get('credits') else None,
                 txt(_('A fan project, not affiliated with the makers of Assetto Corsa Rally. Photos: Wikimedia Commons '
                       '(CC BY, CC0, public domain). Icons: Lucide (ISC licence).'), 14, 'medium', MUTED, wrap=True,
                     pad=[0, 14, 0, 0]))


def news(m):
    """WHAT'S NEW opened in the page: this version's changes (the server's changelog), and the versions before it."""
    from . import whatsnew
    n = m.get('news')
    if n == 'loading':
        return txt(_('Loading…'), 17, 'medium', MUTED, pad=[0, 12, 0, 0])
    if not isinstance(n, dict):
        return col(txt(_('The server can\'t be reached.'), 17, 'medium', MUTED),
                   link(_id('changelog'), _('Full changelog on the website ›'), pad=[0, 6, 0, 0]), pad=[0, 12, 0, 0])

    def lines(e, big):
        out = []
        kinds = e.get('kinds') or []
        for i, words in enumerate(e.get('changes') or []):
            kd = kinds[i] if i < len(kinds) else None
            tag = whatsnew.KINDS.get(kd)
            if tag:
                mark = size(box(txt(_(tag[0]), 13, 'bold', WHITE if tag[2] else _hex(tag[1]), sp=60, j=1),
                                bg=_hex(tag[1]) if tag[2] else '-', ol=None if tag[2] else _hex(tag[1]), p=[6, 1, 6, 1],
                                r=2), w=96, va='t')
            else:
                mark = size(box(None, bg=ACC), w=6, h=6, va='t', pad=[0, 8, 0, 0])
            out.append(row(mark,
                           sp(12), txt(words, 17 if big else 15, 'medium', SOFT if big else FG2, wrap=True, fill=1),
                           pad=[0, 6, 0, 0]))
        return out
    page = m.get('news_page')                        # (None: this version; 'list': every one before it; else one of them)
    before = m.get('news_before') or []
    if page == 'list':
        asked = m.get('news_asking')
        return box(col(kicker(_('EARLIER VERSIONS'), fg=WHITE),
                       *[link(_id('newspick', e['version']), '%s  ·  %s  ·  %s  ›' % (
                           e['version'], whatsnew.day(e.get('date')), e.get('title') or (e.get('changes') or [''])[0]),
                           pad=[0, 8, 0, 0]) for e in before],
                       txt(_('Loading…'), 17, 'medium', MUTED, pad=[0, 10, 0, 0]) if asked == 'going' else None,
                       link(_id('newslist'), _("The server can't be reached.") + '  ' + _('TRY AGAIN') + '  ›',
                            pad=[0, 10, 0, 0]) if asked == 'failed' else None,
                       link(_id('newsback'), _('‹  BACK'), pad=[0, 14, 0, 0])),
                   bg=PANEL2, p=[18, 14, 18, 16], pad=[0, 14, 0, 0])
    if page:
        n = next((dict(e, earlier=[]) for e in before if e['version'] == page), n)
    parts = [kicker(_("WHAT'S NEW IN %s") % n.get('version', __version__), fg=WHITE),
             txt(n.get('title') or '', 22, 'bold', WHITE, wrap=True, pad=[0, 4, 0, 0]) if n.get('title') else None,
             txt(whatsnew.day(n.get('date')), 15, 'medium', MUTED) if n.get('date') else None]
    parts += lines(n, True)
    earlier = (n.get('earlier') or [])[:NEWS_EARLIER]
    if earlier:
        parts.append(kicker(_('EARLIER VERSIONS'), pad=[0, 16, 0, 0]))
        for e in earlier:
            parts.append(txt('%s   ·   %s' % (e.get('version', ''), whatsnew.day(e.get('date'))), 15, 'bold', MUTED,
                             pad=[0, 10, 0, 0]))
            if e.get('title'):
                parts.append(txt(e['title'], 18, 'semi', WHITE, wrap=True))
            parts += lines(e, False)
    parts.append(link(_id('newsback'), _('‹  BACK'), pad=[0, 14, 0, 0]) if page else
                 link(_id('newslist'), _('Previously ›'), pad=[0, 14, 0, 0]))
    parts.append(link(_id('changelog'), _('Full changelog on the website ›'), pad=[0, 4, 0, 0]))
    return box(col(*parts), bg=PANEL2, p=[18, 14, 18, 16], pad=[0, 14, 0, 0])


def _hex(c):
    return (c or '').lstrip('#') or WHITE


def credits(m):
    """Photo credits opened in the page: who took each photo, its licence (each a link to its page), the software."""
    from . import photos
    rows = [kicker(_('PHOTO CREDITS'), fg=WHITE)]
    for i, (what, title, author, licence, _url) in enumerate(photos.credits()):
        name = title.rsplit('.', 1)[0] if title.lower().endswith('.jpg') else title
        rows.append(row(size(txt(what.replace('-', ' ').upper(), 14, 'bold', FG2), w=150, va='c'),
                        link(_id('photo', i), '%s · %s · %s  ›' % (name, author, licence), sz=15, fill=1),
                        pad=[0, 6, 0, 0]))
    rows.append(txt(_('Cropped and darkened for readability.'), 14, 'medium', MUTED, pad=[0, 8, 0, 0]))
    rows.append(row(size(txt(_('SOFTWARE'), 14, 'bold', FG2), w=150, va='c'),
                    link(_id('7zip'), _('7-Zip by Igor Pavlov · GNU LGPL, unRAR restriction · unpacks .rar and .7z '
                                        'liveries') + '  ›', sz=15, fill=1), pad=[0, 10, 0, 0]))
    return box(col(*rows), bg=PANEL2, p=[18, 14, 18, 16], pad=[0, 14, 0, 0])


def admin_panel(a):
    if not a.s.get('admin'):
        return None
    rec = getattr(a, 'recorder', None)
    msg = getattr(rec, 'message', '') if rec is not None else ''
    return panel(_('Admin'),
                 row(quiet(_id('record'), _('RECORD ROUTE')), sp(8), quiet(_id('upload'), _('UPLOAD ROUTE')),
                     pad=[0, 14, 0, 0]),
                 txt(msg, 15, 'medium', MUTED, wrap=True, pad=[0, 8, 0, 0]) if msg else None)


# ---------------------------------------------------------------------- the buttons
def _capture_wait(ig):
    """SET: the controllers looked at until a button is pressed (or CAPTURE_S has gone): the page shows it as it comes."""
    cb = getattr(ig.app, '_card_buttons', None)

    def go():
        if cb is not None and cb.capturing:
            cb.tick()
            ig.app.root.after(50, go)
    ig.app.root.after(50, go)


def click(ig, action, arg):
    a = ig.app
    o = a.s.setdefault('overlay', {})
    on = arg == 'on'
    if action == 'sub':
        if arg in dict(SUBS):
            ig.mem(TAB)['sub'] = arg
    elif action == 'lang':
        ig.app.set_language(arg)
    elif action == 'interview':                      # (after a run: questionnaire.py)
        from . import questionnaire
        if on != questionnaire.wanted(a):
            a.s['interview'] = on
            a.save_settings()
            if not on:
                questionnaire.turned_off(a)
    elif action == 'ask':                            # (which of its three steps)
        from . import questionnaire
        if questionnaire.set_part(a, arg, arg not in questionnaire.parts(a)):
            a.save_settings()
    elif action == 'timer':
        if on != bool(o.get('visible', True)):
            a.toggle_overlay(on)
    elif action == 'gapline':
        if on != a.gap_on():
            a.toggle_gap()
    elif action == 'splitwin':
        if on != a.split_window_on():
            a.toggle_split_window()
    elif action == 'size':
        ov = getattr(a, 'overlay', None)
        if ov is not None:
            ov.resize(SIZE_STEP if arg == 'up' else 1 / SIZE_STEP)
    elif action == 'only':
        if on != bool(o.get('onlyOnDaily', True)):
            a.toggle_only_daily()
    elif action == 'place':
        if arg != a.ingame_place():
            a.set_ingame_place(arg)
    elif action == 'clock':
        if on != bool(o.get('inGameClock')):
            a.toggle_ingame_clock()
    elif action == 'replay':
        if on != bool(o.get('showInReplay')):
            a.toggle_ingame_replay()
    elif action == 'key':
        what, _sep, key = (arg or '').partition('-')
        a.set_ingame_key(what, key)                  # (a key another button had: they swap)
    elif action == 'gkey':                           # (the ghost cars' own key on the stage: cardbuttons.ghost_key)
        from . import cardbuttons
        cardbuttons.set_ghost_key(a, None if arg == 'off' else arg)
    elif action == 'nkey':                           # (... and the one for their names alone)
        from . import cardbuttons
        cardbuttons.set_ghost_key(a, None if arg == 'off' else arg, 'names')
    elif action == 'btn':                            # (a wheel's / pad's button for the cards: cardbuttons.py)
        what, _sep, which = (arg or '').partition('-')
        from . import cardbuttons
        cb = getattr(a, '_card_buttons', None)
        if cb is None:
            cb = a._card_buttons = cardbuttons.CardButtons(a)
        if what == 'set':
            cb.capture(which)
            _capture_wait(ig)
        elif what == 'clear':
            cb.clear(which)
    elif action == 'ghosts':
        set_ghosts(a, on)
    elif action == 'chat':                           # (RANKED's chat on the stage: ig_chat.py)
        from . import rankedchat
        if on != rankedchat.on(a):
            rankedchat.toggle(a)
    elif action in ('rpl_on', 'rpl_keep', 'rpl_send'):   # (REPLAYS: replays.py)
        r = a.s.setdefault('replays', {})
        if action == 'rpl_on':
            r['on'] = on
        elif action == 'rpl_keep':
            r['keep'] = int(arg)
        else:
            r['send'] = 'ask' if arg == 'ask' else 'auto'
        a.save_settings()
    elif action in ('comm_get', 'comm_cancel', 'comm_remove'):   # (a commentary language's pack: commentator.packs)
        from . import commentator
        if arg not in commentator.LANG_NAMES:
            return
        if action == 'comm_get':                     # (the app's download manager: downloads.py)
            ig.downloads('comm')
        elif action == 'comm_cancel':
            commentator.packs.cancel(arg)
        else:
            name = commentator.LANG_NAMES[arg].title()
            ig.ask(_('Uninstall %s?') % name, [_('Its commentary is removed from this PC. You can download it '
                                                 'again later.')], _('UNINSTALL'),
                   lambda: commentator.packs.uninstall(arg), _('KEEP'))
    elif action in ('comm_on', 'comm_music', 'comm_vol', 'comm_banter', 'comm_radio', 'comm_lang', 'comm_use'):
        from . import commentator                    # (WATCH's commentators)
        c = a.s.setdefault('commentary', {})
        if action in ('comm_lang', 'comm_use'):      # (nothing downloaded from here: DOWNLOAD does that)
            c['lang'] = arg if arg in commentator.LANG_NAMES else 'auto'
        elif action == 'comm_vol':
            c['volume'] = max(0, min(100, int(arg)))
        elif action == 'comm_banter':
            c['banter'] = arg if arg in commentator.BANTER else commentator.DEFAULTS['banter']
        else:
            c[{'comm_on': 'on', 'comm_music': 'music', 'comm_radio': 'radio'}[action]] = on
        a.save_settings()
    elif action in ('mot_on', 'mot_when', 'mot_str', 'mot_flip'):   # (a motion rig: motion.py)
        mo = a.s.setdefault('motion', {})
        if action == 'mot_on':
            mo['on'] = on
        elif action == 'mot_when':
            mo['when'] = 'always' if arg == 'always' else 'incar'
        elif action == 'mot_str':
            mo['strength'] = max(0, min(100, int(arg)))
        else:
            from . import motion
            flips = [f for f in (mo.get('flip') or []) if f in motion.FLIPS]
            mo['flip'] = [f for f in flips if f != arg] if arg in flips else flips + [arg] if arg in motion.FLIPS else flips
        a.save_settings()
    elif action == 'mot_test':
        from . import motion
        motion.test(a)
        a._motion_test = motion.receivers(motion.opts(a.s)['port'])
    elif action == 'stream':                         # (broadcastfeed.py: the overlay for OBS)
        from . import broadcastfeed
        a.s['streamOverlay'] = on
        a.save_settings()
        if on:
            broadcastfeed.start(a.api.site)
        else:
            broadcastfeed.stop()
    elif action == 'always':
        cfg = ghost_cfg(a)
        if on != bool(cfg.get('always')):
            cfg['always'] = on
            a.save_settings()
    elif action == 'names':                          # (the drivers' names over the ghost cars)
        cfg = ghost_cfg(a)
        if on != bool(cfg.get('names', True)):
            cfg['names'] = on
            a.save_settings()
    elif action == 'glass':                          # (ghosts in see-through glass near your car: main.lua SEE)
        cfg = ghost_cfg(a)
        if on != bool(cfg.get('glass', True)):
            cfg['glass'] = on
            a.save_settings()
    elif action == 'most':                           # (how many ghost cars at once: ghostui.most)
        from . import ghostui
        cfg = ghost_cfg(a)
        if arg in map(str, ghostui.MOST) and int(arg) != ghostui.most(cfg):
            cfg['most'] = int(arg)
            a.save_settings()
    elif action == 'signout':
        if a.s.get('token'):
            ig.ask(_('Sign out?'), [a.s.get('name') or ''], _('SIGN OUT'),
                   lambda: a.login_click() if a.s.get('token') else None)
    elif action == 'restore':
        a.restore_click()                            # (asks first: in the game)
    elif action == 'diag':
        a.diagnostics_click()                        # (asks for a line: in the game)
    elif action == 'whatsnew':
        whats_new(ig)
    elif action == 'newslist':
        previous_news(ig)
    elif action == 'newspick':
        ig.mem(TAB)['news_page'] = arg
    elif action == 'newsback':
        m = ig.mem(TAB)
        m['news_page'] = 'list' if m.get('news_page') not in (None, 'list') else None
    elif action == 'changelog':
        from . import whatsnew
        m = ig.mem(TAB)
        n, page = m.get('news'), m.get('news_page')
        webbrowser.open(whatsnew.url(a, page if page not in (None, 'list') else
                                     n.get('version') if isinstance(n, dict) else __version__))
        ig.browser()
    elif action == 'credits':
        m = ig.mem(TAB)
        m['credits'] = not m.get('credits')
    elif action == 'photo':
        from . import photos
        try:
            url = photos.credits()[int(arg)][4]
        except (IndexError, TypeError, ValueError):
            url = None
        if url:
            webbrowser.open(url)
            ig.browser()
    elif action == '7zip':
        webbrowser.open('https://www.7-zip.org/license.txt')
        ig.browser()
    elif action in ('guide', 'site', 'discord'):
        {'guide': a.open_guide, 'site': a.open_site, 'discord': a.open_discord}[action]()
        ig.browser()
    elif action == 'record' and a.s.get('admin'):
        a.record_click()
    elif action == 'upload' and a.s.get('admin'):
        a.upload_click()


def text(ig, field, words):
    if field == 'liveServer':
        cfg = ghost_cfg(ig.app)
        words = (words or '').strip()
        if words != (cfg.get('liveServer') or ''):
            cfg['liveServer'] = words
            ig.app.save_settings()


def set_ghosts(a, on):
    """Ghost cars on / off as the window's switch (app.toggle_ghosts), but turned on without its SET UP window (behind
    the game it would sit unseen; its settings are under the switch here)."""
    if on == a.ghost_cars_on():
        return
    if not on or getattr(a, 'ghost_setup', None) is not None:
        a.toggle_ghosts()
        return
    cfg = ghost_cfg(a)
    cfg['on'], cfg['hidden'] = True, False
    a.save_settings()
    a.ghost_buttons()
    a.poke_game_mod()


def previous_news(ig):
    """Previously: the list of every version before this one, asked of the server (in a thread) the first time; a click on
    one opens its own page (whatsnew.py's, in the game)."""
    from . import whatsnew
    m = ig.mem(TAB)
    n = m.get('news')
    if not isinstance(n, dict):
        return
    m['news_page'] = 'list'
    if m.get('news_asking') in ('going', 'all'):
        return
    m['news_asking'] = 'going'
    last = (m.get('news_before') or [n])[-1]['version']

    def got(some):
        m['news_before'] = (m.get('news_before') or []) + some

    def go():
        try:
            whatsnew.previous(ig.app, last, got)
            m['news_asking'] = 'all'
        except Exception:
            m['news_asking'] = 'failed'
    threading.Thread(target=go, daemon=True).start()


def whats_new(ig):
    """WHAT'S NEW: open in the page (the server's changelog, asked in a thread, as whatsnew.reopen), or closed again."""
    a = ig.app
    m = ig.mem(TAB)
    if m.get('news') not in (None, 'failed'):
        m['news'] = None
        return
    m['news'], m['news_page'] = 'loading', None

    def go():
        try:
            entry = a.api.changelog(__version__, since='0')
        except Exception:
            entry = None
        m['news'] = entry if entry and entry.get('changes') else 'failed'
    threading.Thread(target=go, daemon=True).start()
