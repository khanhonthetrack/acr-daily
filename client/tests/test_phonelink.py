"""DRIVE from a phone (phonelink.py): the link on 127.0.0.1 that the ACR Daily app for Android reaches through Tailscale.
Who may use it (the PC's own driver, by the server's word on the phone's sign-in), a DRIVE with the game running and
ready, with the game not running (started first, then the in-game DRIVE), the game not in its main menu yet (sent
again), a stake (asked in the game), a DRIVE that stops at a question, the steps told back, the PIN typed into
Sunshine, Tailscale's Serve set once, and the second copy Sunshine starts (--phone: no box over the stream)."""
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import ingamedrive, phonelink, saveslot  # noqa: E402
from acr_daily.ingamekit import col, img, primary, txt  # noqa: E402

REAL_LAUNCH = saveslot.launch_game
TOKEN = 'a' * 64
OTHER = 'b' * 64
ME = '76561190000000001'


class Root:
    """Tk's after(): 0 ms runs at once (the request's look at the app), later ones wait in `later` for the test."""
    def __init__(self):
        self.later = []

    def after(self, ms, fn, *a):
        if ms == 0:
            fn(*a)
        else:
            self.later.append((ms, fn, a))

    def run_later(self):
        jobs, self.later = self.later, []
        for _ms, fn, a in jobs:
            fn(*a)


class Label:
    def __init__(self):
        self.text = ''

    def cget(self, _k):
        return self.text

    def configure(self, text=''):
        self.text = text


class Ig:
    def __init__(self):
        self.cmd = {'n': 0}
        self.ask_open = False
        self.shown = False


class Judge:
    state = 'running'


class FakeApp:
    def __init__(self):
        self.s = {'token': 'c' * 64, 'steamId': ME, 'name': 'Driver'}
        self.root = Root()
        self.sub_l = Label()
        self.ingame_app = Ig()
        self.api = mock.Mock(base='https://server.test')
        ch = {'slot': 1, 'track': 'Greece Aghii Theodori Reverse', 'stageName': 'Aghii Theodori Reverse',
              'menuName': 'Aghii Theodori Reverse', 'rally': 'Greece', 'car': 'Fiat 131 Abarth',
              'weatherLabel': 'Light clouds', 'timeLabel': 'Afternoon (16:00)', 'mode': 'weekend'}
        self.dailies = {1: {'ch': ch, 'judge': None}, 2: {'ch': dict(ch, slot=2, wager={'stake': 100}), 'judge': None}}
        self.drives = []
        self.stake = None
        self.sends = True            # drive_click sends a DRIVE to the game (in-game DRIVE)

    def _tt_running(self):
        return False

    def _waiting_text(self):
        return None

    def _stake_offer(self, slot):
        return self.stake if slot == 2 else None

    def _driven(self, slot):
        return slot == 2

    def drive_click(self, slot, confirm=True, agreed=False):
        self.drives.append((slot, confirm))
        if self.sends:
            self.ingame_app.cmd = {'n': self.ingame_app.cmd['n'] + 1, 'do': 'drive'}


class Base(unittest.TestCase):
    def setUp(self):
        self.app = FakeApp()
        self.lk = phonelink.Link(self.app)
        phonelink._link = self.lk
        self.game = {'running': True, 'ready': True, 'why': None, 'launched': 0}
        g = self.game

        def launch(set_up=False):
            g['launched'] += 1
        for target, fn in ((saveslot, 'game_running'), (ingamedrive, 'ready'), (ingamedrive, 'not_ready_why'),
                           (saveslot, 'launch_game')):
            p = mock.patch.object(target, fn, {
                'game_running': lambda: g['running'],
                'ready': lambda app, allow_rally=False: g['running'] and g['ready'],
                'not_ready_why': lambda app: None if g['ready'] else (g['why'] or 'mod'),
                'launch_game': launch}[fn])
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        phonelink._link = None


class Drives(Base):
    def test_ready_game_drives_at_once_without_the_restart_question(self):
        self.assertIsNone(self.lk.start_drive('daily', 1))
        self.assertEqual(self.app.drives, [(1, False)])
        self.assertEqual(self.lk.drive['state'], 'working')
        phonelink.note(self.app, 'ready', 'SS1 set up in the game.')
        self.assertEqual(self.lk.drive['state'], 'ready')
        self.assertFalse(phonelink.pending(self.app))

    def test_game_not_running_is_started_then_driven_once_its_mod_answers(self):
        self.game.update(running=False, ready=False)
        self.assertIsNone(self.lk.start_drive('daily', 1))
        self.assertEqual(self.game['launched'], 1)
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.assertEqual(self.app.drives, [])
        self.game['running'] = True                       # (up, the mod not answering yet: waits)
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [])
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.game['ready'] = True
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [(1, False)])
        self.assertEqual(self.lk.drive['state'], 'working')

    def test_not_in_the_main_menu_yet_is_sent_again(self):
        self.lk.start_drive('daily', 1)
        self.lk.started_game_at = __import__('time').time()
        self.assertTrue(phonelink.retry(self.app, "not in the game's main menu (title screen)"))
        self.assertEqual(self.lk.drive['state'], 'starting')
        self.app.root.run_later()
        self.assertEqual(len(self.app.drives), 2)
        self.assertFalse(phonelink.retry(self.app, 'rally in progress'))

    def test_a_stake_is_asked_in_the_game(self):
        self.app.stake = ('stake', 100)
        asked = []
        with mock.patch('acr_daily.ig_daily.ask_drive', lambda ig, slot: asked.append(slot)):
            self.assertIsNone(self.lk.start_drive('daily', 2))
        self.assertEqual(asked, [2])
        self.assertTrue(self.app.ingame_app.ask_open)
        self.assertEqual(self.lk.drive['state'], 'asked')
        self.assertEqual(self.app.drives, [])

    def test_a_drive_that_stops_at_a_question_says_so(self):
        self.app.sends = False
        self.app.sub_l.text = 'Downloading the stage…'
        self.lk.start_drive('daily', 1)
        self.assertEqual(self.lk.drive['state'], 'asked')
        self.assertIn('Downloading the stage', self.lk.drive['words'])

    def test_reasons_not_to(self):
        self.app.dailies[1]['judge'] = Judge()
        self.assertTrue(self.lk.start_drive('daily', 1))
        self.app.dailies[1]['judge'] = None
        self.assertTrue(self.lk.start_drive('daily', 9))
        self.assertTrue(self.lk.start_drive('tt', 1))
        self.app.stake = ('no', 'Not enough credits.')
        self.assertEqual(self.lk.start_drive('daily', 2), 'Not enough credits.')
        self.app.s['token'] = ''
        self.assertTrue(self.lk.start_drive('daily', 1))
        self.assertEqual(self.app.drives, [])

    def test_the_same_drive_asked_again_is_not_done_twice(self):
        self.game.update(running=False, ready=False)
        self.lk.start_drive('daily', 1)
        self.lk.start_drive('daily', 1)
        self.assertEqual(self.game['launched'], 1)

    def test_notes_of_a_drive_from_the_pc_itself_are_not_the_phones(self):
        phonelink.note(self.app, 'ready', 'x')
        self.assertEqual(self.lk.drive['state'], 'idle')

    def test_snapshot(self):
        st = phonelink.snapshot(self.app)
        self.assertEqual([d['slot'] for d in st['dailies']], [1, 2])
        d1, d2 = st['dailies']
        self.assertEqual((d1['title'], d1['rally'], d1['car'], d1['canDrive'], d1['driven']),
                         ('SS1', 'Greece', 'Fiat 131 Abarth', True, False))
        self.assertEqual((d2['stake'], d2['driven']), (100, True))
        self.assertIn('Light clouds', d1['conditions'])
        self.assertEqual(st['game'], {'running': True, 'ready': True})
        self.assertEqual(st['steamId'], ME)


class WithTheStream(Base):
    """Sunshine's "ACR Daily SS1": the phone's DRIVE comes with its stream (no answer from the link needed)."""
    def setUp(self):
        super().setUp()
        self.covers = []
        p = mock.patch.object(phonelink, 'Cover', lambda lk, slot: self.covers.append(slot) or mock.Mock())
        p.start()
        self.addCleanup(p.stop)

    def test_the_argument(self):
        self.assertEqual(phonelink.drive_arg(['x.exe', '--phone', '--drive', '2']), 2)
        self.assertEqual(phonelink.drive_arg(['x.exe', '--drive=1']), 1)
        self.assertIsNone(phonelink.drive_arg(['x.exe', '--phone']))
        self.assertIsNone(phonelink.drive_arg(['x.exe', '--drive', 'rm -rf']))
        self.assertIsNone(phonelink.drive_arg(['x.exe', '--drive']))

    def test_driven_as_the_phones_would_be(self):
        self.app.ingame_app.phone_until = 1e12
        self.assertIsNone(self.lk.local_drive(1))
        self.assertEqual(self.app.drives, [(1, False)])
        self.assertEqual((self.lk.drive['via'], self.lk.drive['slot'], self.lk.drive['state']), ('app', 1, 'working'))
        self.assertGreater(self.lk.drive['started'], 0)
        self.assertEqual(self.app.ingame_app.phone_until, 0.0)            # (its questions in the game, on the stream)
        self.assertEqual(self.covers, [])                                 # (the game on the stream already)

    def test_the_game_not_running_the_stage_shown_while_it_starts(self):
        self.game.update(running=False, ready=False)
        self.lk.local_drive(1)
        self.assertEqual(self.game['launched'], 1)
        self.assertEqual(self.covers, [1])

    def test_the_app_just_started_waits_for_its_dailies(self):
        dailies, self.app.dailies = self.app.dailies, {}
        self.assertIsNone(self.lk.local_drive(1))
        self.assertEqual(self.app.drives, [])
        self.app.root.run_later()                                         # (still none: looks again)
        self.assertEqual(self.app.drives, [])
        self.app.dailies = dailies
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [(1, False)])

    def test_why_not_is_said_on_the_stream_and_to_the_phone(self):
        self.app.dailies[1]['judge'] = Judge()
        self.assertIn('Finish', self.lk.local_drive(1))
        self.assertEqual((self.lk.drive['state'], self.lk.drive['via']), ('failed', 'app'))
        self.assertIn('Finish', self.lk.drive['words'])
        self.assertEqual(self.covers, [1])
        self.assertEqual(self.app.drives, [])

    def test_drive_later_in_the_copy_sunshine_started(self):
        self.assertTrue(phonelink.drive_later(self.app, 2))
        self.app.stake = None
        self.app.root.run_later()
        self.assertEqual(self.app.drives, [(2, False)])
        phonelink._link = None
        self.assertFalse(phonelink.drive_later(self.app, 1))


class CoverGoes(unittest.TestCase):
    """When the stage over the stream's desktop goes (its window itself is Tk's)."""
    def cover(self, state='starting'):
        app = FakeApp()
        lk = phonelink.Link(app)
        lk.drive = dict(phonelink.new_drive(), id=3, state=state)
        c = object.__new__(phonelink.Cover)
        c.lk, c.did, c.t0, c.game_at, c.failed_at = lk, 3, __import__('time').monotonic(), None, None
        c.top = mock.Mock()
        c.words = mock.Mock()
        lk.cover = c
        return c, lk, app

    def test_rules(self):
        with mock.patch.object(saveslot, 'game_running', lambda: False):
            c, lk, app = self.cover()
            c.tick()
            self.assertIsNotNone(c.top)                                   # (the game starting: stays)
            self.assertEqual(len(app.root.later), 1)
            lk.drive['state'] = 'ready'
            c.tick()
            self.assertIsNone(c.top)
            self.assertIsNone(lk.cover)
            c, lk, app = self.cover('failed')
            c.tick()
            self.assertIsNotNone(c.top)                                   # (why, a while)
            c.failed_at -= phonelink.COVER_FAILED_S + 1
            c.tick()
            self.assertIsNone(c.top)
            c, lk, app = self.cover()
            lk.drive['id'] = 4                                            # (another DRIVE)
            c.tick()
            self.assertIsNone(c.top)
        with mock.patch.object(saveslot, 'game_running', lambda: True):
            c, lk, app = self.cover()
            c.tick()
            self.assertIsNotNone(c.top)                                   # (the game up: its window a moment later)
            c.game_at -= phonelink.COVER_GAME_S + 1
            c.tick()
            self.assertIsNone(c.top)


class Http(Base):
    def setUp(self):
        super().setUp()
        self.asked = []

        def whose(token):
            self.asked.append(token)
            return {TOKEN: ME, OTHER: '76561190000000099'}.get(token)
        self.lk._whose = whose
        self.key_file = os.path.join(tempfile.mkdtemp(), phonelink.KEY_FILE)
        p = mock.patch.object(phonelink, '_key_path', lambda: self.key_file)
        p.start()
        self.addCleanup(p.stop)
        with mock.patch.object(phonelink, 'PORT', 0), mock.patch.object(phonelink, 'ensure_serve', lambda: 'ok'):
            self.assertTrue(self.lk.start())
        self.addCleanup(self.lk.stop)
        self.base = 'http://127.0.0.1:%d' % self.lk.server.server_address[1]

    def call(self, path, body=None, token=TOKEN):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     method='POST' if body is not None else 'GET',
                                     headers=dict({'Content-Type': 'application/json'},
                                                  **({'Authorization': 'Bearer ' + token} if token else {})))
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_hello_needs_no_sign_in(self):
        self.assertEqual(self.call('/phone/v1/hello', token=None), (200, {'app': 'ACR Daily',
                                                                         'version': phonelink.__version__, 'link': 1}))

    def test_only_this_pcs_driver(self):
        self.assertEqual(self.call('/phone/v1/state', token=None)[0], 401)
        self.assertEqual(self.call('/phone/v1/state', token='c' * 64)[0], 401)     # (no one's)
        self.assertEqual(self.call('/phone/v1/state', token=OTHER)[0], 403)
        code, st = self.call('/phone/v1/state')
        self.assertEqual(code, 200)
        self.assertEqual(st['name'], 'Driver')
        self.call('/phone/v1/state')
        self.assertEqual(self.asked.count(TOKEN), 1)                                # (the server asked once)

    def test_drive_and_its_state(self):
        code, got = self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1})
        self.assertEqual((code, got['ok'], got['drive']['state'], got['drive']['slot']), (200, True, 'working', 1))
        self.assertEqual(self.app.drives, [(1, False)])
        self.app.dailies[1]['judge'] = Judge()
        code, got = self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1})
        self.assertEqual(code, 409)
        self.assertIn('Finish', got['error'])
        self.assertEqual(self.call('/phone/v1/drive', {'kind': 'daily', 'slot': 1}, token=OTHER)[0], 403)

    def test_the_pc_signed_out(self):
        self.app.s['token'] = ''
        self.assertEqual(self.call('/phone/v1/state')[0], 403)

    def test_unknown_paths(self):
        self.assertEqual(self.call('/phone/v1/nothing')[0], 404)
        self.assertEqual(self.call('/phone/v1/nothing', {})[0], 404)

    def local(self, slot, key):
        req = urllib.request.Request(self.base + '/phone/v1/local', data=json.dumps({'slot': slot}).encode(), method='POST',
                                     headers=dict({'Content-Type': 'application/json'}, **({'X-ACR-Local': key} if key else {})))
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_this_pcs_second_copy_only(self):
        with open(self.key_file, encoding='ascii') as f:
            key = f.read()
        self.assertEqual(key, self.lk.local_key)
        self.assertEqual(len(key), 64)
        self.assertEqual(self.local(1, None)[0], 403)
        self.assertEqual(self.local(1, 'f' * 64)[0], 403)
        self.assertEqual(self.app.drives, [])
        with mock.patch.object(phonelink, 'Cover', lambda lk, slot: mock.Mock()):
            code, got = self.local(1, key)
        self.assertEqual((code, got['drive']['via']), (200, 'app'))
        self.assertEqual(self.app.drives, [(1, False)])
        code, st = self.call('/phone/v1/state')                           # (the phone follows it, if it reaches here)
        self.assertEqual((st['drive']['via'], st['drive']['slot']), ('app', 1))

    def test_handed_over_by_the_second_copy(self):
        sent = []

        def opener(req, timeout=0):
            sent.append((req.full_url, req.get_header('X-acr-local'), json.loads(req.data)))
            return io.BytesIO(b'{}')
        self.assertTrue(phonelink.tell_drive(2, opener, self.key_file))
        self.assertEqual(sent, [('http://127.0.0.1:8834/phone/v1/local', self.lk.local_key, {'slot': 2})])
        self.assertFalse(phonelink.tell_drive(2, opener, self.key_file + '.none'))   # (no copy wrote one)

        def refused(code):
            def op(req, timeout=0):
                raise urllib.error.HTTPError(req.full_url, code, 'x', {}, io.BytesIO(b'{}'))
            return op
        self.assertFalse(phonelink.tell_drive(1, refused(403), self.key_file))      # (an old key: not that copy's)
        self.assertTrue(phonelink.tell_drive(1, refused(409), self.key_file))       # (taken, and said why not)

        def down(req, timeout=0):
            raise urllib.error.URLError('refused')
        self.assertFalse(phonelink.tell_drive(1, down, self.key_file))


class PageIg(Ig):
    """The in-game pages (ingameapp.InGameApp) as phonelink uses them."""
    def __init__(self, pics):
        super().__init__()
        self.tab, self.prep, self.dialog, self.phone_until = 'live', None, None, 0.0
        self.clicks, self.texts, self.on_click = [], [], None
        self.pics = pics

    def head_tab(self):
        return self.tab

    def status(self):
        return None

    def card_bar(self):
        return None

    def inner(self):
        game_pic = {'t': 'img', 'src': 'ue:stage:7', 'alt': self.pics[1], 'w': 200, 'h': 100}
        return None, col(txt('RANKED', 20), img(self.pics[0], 100, 50), game_pic, img(r'C:\no\such.png', 10, 10),
                         primary('live.drive:x', 'DRIVE'))

    def click(self, id_):
        self.clicks.append(id_)
        if self.on_click:
            self.on_click(id_)

    def text(self, id_, words):
        self.texts.append((id_, words))


class Pages(Base):
    """The in-game pages on the phone (the user, 19 Dec 2026: "the app to do all the menu stuff and the only thing
    streaming is when driving")."""

    def setUp(self):
        super().setUp()
        d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, d, True)
        self.pics = [os.path.join(d, 'a.png'), os.path.join(d, 'b.jpg')]
        for i, p in enumerate(self.pics):
            with open(p, 'wb') as f:
                f.write(b'picture %d' % i)
        self.app.ingame_app = PageIg(self.pics)
        self.ran = []

    def test_the_page_its_pictures_only_as_keys(self):
        p = phonelink.page_of(self.app)
        text = json.dumps(p)
        self.assertNotIn(os.path.dirname(self.pics[0]).replace('\\', '\\\\'), text)    # (no path of the PC's)
        imgs = []

        def walk(n):
            if isinstance(n, dict):
                if n.get('t') == 'img':
                    imgs.append(n['src'])
                for c in n.get('c') or [] if isinstance(n.get('c'), list) else [n.get('c')]:
                    walk(c)
        walk(p['page'])
        self.assertEqual(len(imgs), 2)                                  # (the game's own: its fallback; none: room)
        self.assertEqual([self.lk.pic(k)[0] for k in imgs], [b'picture 0', b'picture 1'])
        self.assertEqual(self.lk.pic(imgs[1])[1], 'image/jpeg')
        self.assertIsNone(self.lk.pic('0' * 20 + '.png'))
        self.assertEqual((p['tab'], p['dialog'], p['drive']['state']), ('live', None, 'idle'))
        self.assertEqual(p['tabs'][-1][0], 'downloads')
        self.assertNotIn('home', [k for k, _l in p['tabs']])
        self.assertGreater(self.app.ingame_app.phone_until, 0)        # (the app's questions on the phone's page now)
        self.assertEqual(phonelink.page_of(self.app)['rev'], p['rev'])

    def test_the_question_over_the_page(self):
        self.app.ingame_app.dialog = {'title': 'SS1', 'lines': ['Stake 100 credits?'], 'go': ('DRIVE', lambda: None),
                                      'cancel': 'CANCEL', 'safe': False}
        d = phonelink.page_of(self.app)['dialog']
        self.assertEqual(d, {'title': 'SS1', 'lines': ['Stake 100 credits?'], 'go': 'DRIVE', 'cancel': 'CANCEL',
                             'field': None, 'safe': False})

    def test_a_drive_pressed_there_waits_for_the_phones_stream(self):
        ig = self.app.ingame_app
        ig.on_click = lambda id_: phonelink.hold(self.app, lambda: self.ran.append(id_), 'SS1')
        self.assertFalse(phonelink.hold(self.app, lambda: None, 'x'))       # (nothing pressed on the phone: as before)
        p = phonelink.click_of(self.app, 'go')
        self.assertEqual(ig.clicks, ['go'])
        self.assertEqual((p['drive']['state'], p['drive']['kind'], self.ran), ('stream', 'held', []))
        self.assertIsNone(self.lk.start_drive('held', None))              # (the phone: its stream is up)
        self.assertEqual(self.ran, ['go'])
        self.assertEqual(self.lk.drive['state'], 'working')
        self.assertEqual(ig.phone_until, 0.0)                              # (its questions in the game now)
        phonelink.note(self.app, 'ready', 'SS1 set up in the game.')
        self.assertEqual(self.lk.drive['state'], 'ready')
        self.assertTrue(self.lk.start_drive('held', None))                 # (nothing more held)
        phonelink.click_of(self.app, 'x')
        self.lk.streaming = True                                           # (the stream up: driven at once)
        self.assertFalse(phonelink.hold(self.app, lambda: None, 'x'))

    def test_one_drive_a_click(self):
        phonelink.click_of(self.app, 'x')
        self.assertTrue(phonelink.hold(self.app, lambda: None, 'a'))
        self.assertFalse(phonelink.hold(self.app, lambda: None, 'b'))

    def test_the_games_start_waits_for_the_stream_too(self):
        launched = []
        saveslot.LAUNCH_GATE = phonelink._gate
        self.addCleanup(setattr, saveslot, 'LAUNCH_GATE', None)
        with mock.patch.object(saveslot, '_launch', lambda set_up: launched.append(set_up)):
            REAL_LAUNCH(set_up=True)                                       # (not from the phone: at once)
            self.assertEqual(launched, [True])
            self.app.ingame_app.on_click = lambda id_: REAL_LAUNCH(set_up=True)
            self.app.sub_l.text = 'Starting the game... In the game: Racing › Rally.'
            self.assertEqual(phonelink.click_of(self.app, 'go')['drive']['state'], 'stream')
            self.assertEqual(launched, [True])
            self.lk.start_drive('held', None)
        self.assertEqual(launched, [True, True])
        self.assertEqual(self.lk.drive['state'], 'launched')
        self.assertIn('Racing', self.lk.drive['words'])

    def test_held_too_long_or_left(self):
        phonelink.click_of(self.app, 'x')
        phonelink.hold(self.app, lambda: self.ran.append(1), 'SS1')
        self.lk.held['at'] -= phonelink.HOLD_S + 1
        phonelink.page_of(self.app)
        self.assertEqual((self.lk.drive['state'], self.lk.held), ('failed', None))
        phonelink.click_of(self.app, 'x')
        phonelink.hold(self.app, lambda: self.ran.append(1), 'SS1')
        self.lk.start_drive('cancel', None)
        self.assertEqual((self.lk.drive['state'], self.lk.held, self.ran), ('failed', None, []))

    def test_typed(self):
        phonelink.text_of(self.app, 'downloads.find', 'skoda')
        self.assertEqual(self.app.ingame_app.texts, [('downloads.find', 'skoda')])


class PagesHttp(Http):
    def setUp(self):
        super().setUp()
        d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, d, True)
        self.pics = [os.path.join(d, 'a.png'), os.path.join(d, 'b.png')]
        for p in self.pics:
            with open(p, 'wb') as f:
                f.write(b'\x89PNG')
        self.app.ingame_app = PageIg(self.pics)

    def test_page_click_text_and_pictures(self):
        code, p = self.call('/phone/v1/page')
        self.assertEqual(code, 200)
        self.assertEqual(self.call('/phone/v1/page?rev=' + p['rev'])[1], {'rev': p['rev'], 'same': True,
                                                                          'drive': p['drive']})
        self.assertEqual(self.call('/phone/v1/page', token=OTHER)[0], 403)
        code, p2 = self.call('/phone/v1/click', {'id': 'live.sub:custom'})
        self.assertEqual((code, self.app.ingame_app.clicks), (200, ['live.sub:custom']))
        self.assertIn('page', p2)
        self.assertEqual(self.call('/phone/v1/click', {'id': 5})[0], 400)
        self.assertEqual(self.call('/phone/v1/text', {'id': 'x.find', 'words': 'abc'})[0], 200)
        key = next(iter(self.lk.pics))
        req = urllib.request.Request(self.base + '/phone/v1/pic/' + key, headers={'Authorization': 'Bearer ' + TOKEN})
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual((r.read(), r.headers['Content-Type']), (b'\x89PNG', 'image/png'))
        for bad in ('0' * 20 + '.png', '..%2F..%2Fsecret.txt', key + '/x'):
            self.assertEqual(self.call('/phone/v1/pic/' + bad)[0], 404)
        self.assertEqual(self.call('/phone/v1/pic/' + key, token=None)[0], 401)


class PhoneQuestions(unittest.TestCase):
    def test_asked_on_the_phone_with_the_game_closed_is_kept(self):
        from acr_daily import ingameapp
        ig = ingameapp.InGameApp.__new__(ingameapp.InGameApp)
        ig.dialog, ig.ask_open, ig.prep = None, False, None
        ig._stage_n, ig._was_on_stage, ig._down_since = 0, False, None
        ig._on_a_stage = lambda: False
        ig.game_up = lambda: False
        ig.ask('SS1', ['Stake?'], 'DRIVE', lambda: None)
        ig._dialog_upkeep(100.0)
        ig._dialog_upkeep(200.0)
        self.assertIsNotNone(ig.dialog)
        ig.phone_until = 0.0
        self.assertFalse(ig.phone_on())


class Downloads(unittest.TestCase):
    """DOWNLOADS on the phone (ig_downloads.py): the app's download manager as a page."""

    def test_the_page(self):
        import types
        from acr_daily import ig_downloads
        from acr_daily.ingamekit import check

        class D:
            now, waiting, queue, moved = ('lic', 'rookie'), [], [('lic', 'pro')], None

            def status(self, key):
                return {'state': 'busy', 'words': 'Making 3 of 15', 'frac': 0.2, 'button': None, 'remove': False,
                        'stop': True} if key == self.now else {'state': 'none', 'words': '', 'frac': None,
                                                               'button': 'BUILD', 'remove': False, 'stop': False}

            def name(self, key):
                return key[1].upper()

            def left(self, key, frac):
                return None

            def current(self):
                return ('ROOKIE', 'Making 3 of 15', 0.2, 1)

            def _lic(self, ident):
                return {'about': 'Fifteen stages. Made here.'}

            def press(self, key):
                pressed.append(key)

            def todo(self, tab):
                return []
        pressed = []
        mem = {}
        a = types.SimpleNamespace(downloads=D(), licences=types.SimpleNamespace(data={'licences': [{'id': 'rookie'}, {'id': 'pro'}]}),
                                  community_msg='', community_data={}, liveries_msg='', liveries_data={})
        ig = types.SimpleNamespace(app=a, mem=lambda t: mem.setdefault(t, {}), browser=lambda: None)
        ig_downloads.click(ig, 'sub', 'lic')
        p = ig_downloads.page(ig)
        self.assertEqual(check(p), [])
        text = json.dumps(p)
        for words in ('ROOKIE', 'PRO', 'BUILD', 'downloads.go:lic|pro', 'downloads.stop:lic|rookie', 'downloads.stopall'):
            self.assertIn(words, text)
        ig_downloads.click(ig, 'go', 'lic|pro')
        self.assertEqual(pressed, [('lic', 'pro')])


class Pairing(unittest.TestCase):
    def test_pin_into_sunshine(self):
        s = {}
        self.assertEqual(phonelink.pair(s, '12a4', 'S22')[0], 400)
        self.assertEqual(phonelink.pair(s, '1234', 'S22')[0], 409)                  # (no login kept)
        sent = []

        class Answer(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def opener(req, timeout=None, context=None):
            sent.append((req.full_url, json.loads(req.data), req.get_header('Authorization')))
            return Answer(b'{"status": true}')
        with mock.patch.object(phonelink, 'sunshine_login', lambda s: ('admin', 'pw')):
            self.assertEqual(phonelink.pair(s, '1234', 'Galaxy S22 <x>', opener=opener), (200, {'ok': True}))
            self.assertEqual(sent[0][0], 'https://localhost:47990/api/pin')
            self.assertEqual(sent[0][1], {'pin': '1234', 'name': 'Galaxy S22 x'})
            self.assertTrue(sent[0][2].startswith('Basic '))

            def refused(req, timeout=None, context=None):
                raise urllib.error.HTTPError(req.full_url, 401, 'no', {}, io.BytesIO(b''))
            code, said = phonelink.pair(s, '1234', 'S22', opener=refused)
            self.assertEqual(code, 409)
            self.assertNotIn('retry', said)                                         # (a login gone: no use again)

            def no_request_yet(req, timeout=None, context=None):                    # (the phone's request not there yet)
                return Answer(b'{"status": false}')
            code, said = phonelink.pair(s, '1234', 'S22', opener=no_request_yet)
            self.assertEqual(code, 409)
            self.assertTrue(said['retry'])

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI')
    def test_login_kept_encrypted(self):
        s = {}
        self.assertTrue(phonelink.set_sunshine_login(s, 'admin', 'pässword'))
        self.assertNotIn('admin', s['sunshineLogin'])
        self.assertEqual(phonelink.sunshine_login(s), ('admin', 'pässword'))
        self.assertTrue(phonelink.set_sunshine_login(s, '', ''))
        self.assertIsNone(phonelink.sunshine_login(s))
        self.assertIsNone(phonelink.sunshine_login({'sunshineLogin': 'bm90IGEgYmxvYg=='}))


class Serve(unittest.TestCase):
    def test_set_once(self):
        calls = []

        def run(args, **kw):
            calls.append(args[1:])
            out = '|-- tcp://100.1.2.3:8834\n|--> tcp://127.0.0.1:8834\n' if args[1:] == ['serve', 'status'] and len(calls) > 2 else ''
            return mock.Mock(returncode=0, stdout=out, stderr='')
        with tempfile.NamedTemporaryFile(delete=False) as f:
            exe = f.name
        self.addCleanup(os.remove, exe)
        self.assertEqual(phonelink.ensure_serve(run, exe), 'ok')
        self.assertEqual(calls[1], ['serve', '--bg', '--tcp', '8834', 'tcp://127.0.0.1:8834'])
        self.assertEqual(phonelink.ensure_serve(run, exe), 'ok')
        self.assertEqual(len(calls), 3)                                             # (already there: asked only)
        self.assertEqual(phonelink.ensure_serve(run, exe + '.none'), 'no tailscale')


class SecondCopy(unittest.TestCase):
    def test_sunshines_second_start_shows_no_box(self):
        from acr_daily import app as app_mod
        told, shown = [], []
        with mock.patch.object(app_mod.single, 'acquire', lambda wait_s=0.0: False), \
                mock.patch.object(app_mod.single, 'tell_running', lambda: told.append(1)), \
                mock.patch.object(app_mod.phonelink, 'show_running', lambda: shown.append(1)), \
                mock.patch.object(app_mod, 'record_crashes', lambda: None), \
                mock.patch.object(sys, 'argv', ['ACR-Daily.exe', '--phone']):
            app_mod.main()
        self.assertEqual((told, shown), ([], [1]))
        with mock.patch.object(app_mod.single, 'acquire', lambda wait_s=0.0: False), \
                mock.patch.object(app_mod.single, 'tell_running', lambda: told.append(1)), \
                mock.patch.object(app_mod, 'record_crashes', lambda: None), \
                mock.patch.object(sys, 'argv', ['ACR-Daily.exe']):
            app_mod.main()
        self.assertEqual(told, [1])

    def test_sunshines_ss1_hands_the_drive_over(self):
        from acr_daily import app as app_mod
        handed, shown = [], []
        for took in (True, False):
            with mock.patch.object(app_mod.single, 'acquire', lambda wait_s=0.0: False), \
                    mock.patch.object(app_mod.phonelink, 'tell_drive', lambda slot: handed.append(slot) or took), \
                    mock.patch.object(app_mod.phonelink, 'show_running', lambda: shown.append(1)), \
                    mock.patch.object(app_mod, 'record_crashes', lambda: None), \
                    mock.patch.object(sys, 'argv', ['ACR-Daily.exe', '--phone', '--drive', '1']):
                app_mod.main()
        self.assertEqual(handed, [1, 1])
        self.assertEqual(shown, [1])                                      # (only when no copy took it)


if __name__ == '__main__':
    unittest.main()
