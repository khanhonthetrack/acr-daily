"""ACR Launcher beside this app (acrlauncher.py): its program found and opened, or its page; what it put in the game or switched off
recognised by the game's folder; its library's stages and cars, and the ones only their makers have, in DOWNLOADS and at DRIVE; a clean
run on a stage or in a car the site doesn't know sent to it with the mod's file. (docs/acr-launcher.md)"""
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import acrlauncher, app as app_mod, community, communityui, downloads, modhealth, setups, settings, trackfilter  # noqa: E402
from acr_daily.api import ApiError  # noqa: E402

GET = 'https://github.com/VictorLab75/AssettoCorsaRally-Launcher/releases/latest'
POLAND = {'id': 'pool-poland', 'kind': 'track', 'name': 'Gmina Mragowo', 'install': 'launcher', 'library': True, 'page': GET, 'group': 'pool-poland',
          'stages': [{'stageId': 'RallyMikolajkiFullForward', 'name': 'Mikolajki'}], 'paks': ['PolandGminaMragowo_P']}
FOCUS = {'id': 'pool-focus', 'kind': 'car', 'name': 'Ford Focus WRC 2001', 'install': 'launcher', 'library': True, 'page': GET, 'group': 'pool-focus',
         'stages': [], 'paks': ['FordFocusWRC01_P'], 'carFiles': ['FordFocusWRC01_P.' + x for x in ('pak', 'ucas', 'utoc')], 'asks': True}
MEMBERS = {'id': 'pool-x-gravel', 'kind': 'track', 'name': 'Supporters Stage', 'install': 'launcher', 'library': False, 'members': True,
           'page': 'https://www.patreon.com/amaker', 'group': 'pool-x-gravel', 'stages': [{'stageId': 'SupStageFullForward', 'name': 'S'}], 'paks': ['Sup_P']}


class Folder(unittest.TestCase):
    """A game's folder, with what ACR Launcher sorts into ~mods and what it switched off."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.game = os.path.join(self.tmp, 'ACR')
        self.mods = community.mods_dir(self.game)
        os.makedirs(self.mods)
        for p in (mock.patch.object(settings, 'DIR', os.path.join(self.tmp, 'app')), mock.patch.dict(acrlauncher._kept, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def put(self, folder, stem, index=b'x'):
        os.makedirs(folder, exist_ok=True)
        for x in ('utoc', 'ucas', 'pak'):
            with open(os.path.join(folder, stem + '.' + x), 'wb') as f:
                f.write(index if x == 'utoc' else b'x')

    def status(self, it):
        return community.status(it, None, self.game, '1', community.stage_packs(self.game))


class Game(Folder):
    def test_a_stage_it_put_in_and_one_switched_off(self):
        self.assertEqual(self.status(POLAND), 'launcher')
        at = os.path.join(self.mods, 'Stages', 'Poland')
        self.put(at, 'PolandGminaMragowo_P', b'..DT_PacenoteRallyMikolajkiFullForward\0')
        self.assertEqual(self.status(POLAND), 'installed')
        off = os.path.join(self.game, 'ACR-Disabled-Mods', 'Stages', 'Poland')
        shutil.move(at, off)
        self.assertEqual(self.status(POLAND), 'launcheroff')
        shutil.rmtree(off)
        self.assertEqual(self.status(POLAND), 'launcher')

    def test_a_car_in_a_folder_of_its_own(self):
        self.assertEqual(self.status(FOCUS), 'launcher')
        at = os.path.join(self.mods, 'Cars', 'Ford Focus RS WRC 01')
        self.put(at, 'FordFocusWRC01_P')
        self.assertEqual(self.status(FOCUS), 'installed')
        os.remove(os.path.join(at, 'FordFocusWRC01_P.ucas'))                     # (half of it is no car)
        self.assertEqual(self.status(FOCUS), 'launcher')
        self.put(os.path.join(self.game, 'ACR-Disabled-Mods', 'Cars', 'Focus'), 'FordFocusWRC01_P')
        self.assertEqual(self.status(FOCUS), 'launcheroff')

    def test_a_car_is_known_by_its_id_whatever_its_file_is_called(self):
        car = dict(FOCUS, carId='FordFocusWRC01')
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_2_P', b'..BC_FordFocusWRC01.uasset..')      # (its maker's next version)
        self.assertEqual((self.status(FOCUS), self.status(car)), ('launcher', 'installed'))
        shutil.move(os.path.join(self.mods, 'Cars', 'Focus'), os.path.join(self.game, 'ACR-Disabled-Mods', 'Focus'))
        self.assertEqual(self.status(car), 'launcheroff')
        # its index is read once, not at every look
        with mock.patch('builtins.open', side_effect=AssertionError('read again')):
            self.assertTrue(acrlauncher.switched_off(self.game, car))

    def test_a_stage_only_its_notes_were_edited_of_is_not_in_the_game(self):
        # (its pace note editor keeps the notes of every stage edited in one container, the stages gone or not)
        self.put(os.path.join(self.mods, 'AcrLauncher Pacenotes'), 'AcrLauncherPacenotes_9_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
        self.assertEqual(community.stage_packs(self.game, ['RallyMikolajkiFullForward']), {})
        self.assertEqual(self.status(POLAND), 'launcher')
        self.assertEqual(self.status(MEMBERS), 'maker')

    def test_which_file_a_stage_or_a_car_is_in(self):
        self.put(os.path.join(self.mods, 'Stages', 'X'), 'SomeStages_P', b'DT_PacenoteSomeStageForward\0DT_PacenoteOtherFullForward\0')
        self.put(os.path.join(self.mods, 'Cars', 'Y'), 'SomeCar_P', b'..BC_SomeCar.uasset..')
        self.put(os.path.join(self.mods, 'AcrLauncher Mod Fixes'), 'AcrLauncherFix-SomeCar_9_P', b'..BC_SomeCar.uasset..')
        self.assertEqual(community.pack_of(self.game, stage_id='SomeStageFullForward'), ('SomeStages_P', ['OtherFullForward', 'SomeStageForward']))
        self.assertEqual(community.pack_of(self.game, car_id='SomeCar'), ('SomeCar_P', []))
        self.assertIsNone(community.pack_of(self.game, stage_id='GoneFullForward'))
        self.assertIsNone(community.pack_of(self.game, car_id='SomeCarToo'))

    def test_my_mods_has_those_in_folders_but_none_twice(self):
        self.put(os.path.join(self.mods, 'Stages', 'Hill'), 'Hill_P')
        self.put(os.path.join(self.mods, 'Stages', 'Poland'), 'PolandGminaMragowo_P')
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_P')
        self.put(os.path.join(self.mods, 'AcrLauncher Merged Tables'), 'zz_AcrLauncherTables_998_P')
        self.put(os.path.join(self.mods, 'AcrLauncher Mod Fixes'), 'AcrLauncherFix-Hill_9_P')
        self.assertEqual([s for _d, s in modhealth.containers(self.game, [POLAND, FOCUS])], ['Hill_P'])


class Opened(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for p in (mock.patch.dict(os.environ, {'LOCALAPPDATA': self.tmp, 'APPDATA': self.tmp}), mock.patch.object(acrlauncher, '_said', return_value=[])):
            p.start()
            self.addCleanup(p.stop)

    def exe(self, *folder):
        p = os.path.join(self.tmp, *folder, 'AcrLauncher.exe')
        os.makedirs(os.path.dirname(p))
        open(p, 'wb').close()
        return p

    def test_where_its_setup_puts_it_or_says_it_is(self):
        self.assertIsNone(acrlauncher.path())
        p = self.exe('Programs', 'ACR Launcher')
        self.assertEqual(acrlauncher.path(), p)
        q = self.exe('D', 'Games')
        acrlauncher._said.return_value = [os.path.join(self.tmp, 'gone', 'AcrLauncher.exe'), os.path.join(self.tmp, 'other.exe'), q]
        self.assertEqual(acrlauncher.path(), q)

    def test_started_by_itself_or_its_page(self):
        with mock.patch.object(acrlauncher.webbrowser, 'open') as web, mock.patch.object(acrlauncher.subprocess, 'Popen') as run:
            self.assertEqual(acrlauncher.open_it(), 'page')
            web.assert_called_once_with(GET)
            p = self.exe('Programs', 'ACR Launcher')
            self.assertEqual(acrlauncher.open_it(), 'open')
            self.assertEqual((run.call_args.args[0], run.call_args.kwargs['cwd']), ([p], os.path.dirname(p)))
            run.side_effect = OSError
            self.assertEqual(acrlauncher.open_it(), 'page')

    def test_on_linux_it_is_told_where_the_game_is(self):
        from acr_daily import modinstall, proton
        self.exe('Programs', 'ACR Launcher')
        for wine, want in ((False, None), (True, 'Z:\\g')):
            with mock.patch.dict(os.environ), mock.patch.object(proton, 'is_wine', return_value=wine), \
                    mock.patch.object(modinstall, 'game_dir', return_value='Z:\\g'), mock.patch.object(acrlauncher.subprocess, 'Popen') as run:
                os.environ.pop('ACR_GAME_DIR', None)
                self.assertEqual(acrlauncher.open_it(), 'open')
                self.assertEqual(run.call_args.kwargs['env'].get('ACR_GAME_DIR'), want)


def program(*pics):
    """A Windows program with nothing in it but an icon of these pictures ([(side, PNG bytes)]): what acrlauncher.icon reads."""
    va, blobs = 0x1000, [p for _s, p in pics]
    blobs.append(struct.pack('<3H', 0, 1, len(pics)) + b''.join(struct.pack('<4B2HIH', s % 256, s % 256, 0, 0, 1, 32, len(p), n + 1) for n, (s, p) in enumerate(pics)))

    def folder(rows):
        return struct.pack('<IIHHHH', 0, 0, 0, 0, 0, len(rows)) + b''.join(struct.pack('<2I', *r) for r in rows)
    size, sub = lambda n: 16 + 8 * n, 0x80000000
    kinds, icons = size(2), size(2) + size(len(pics))
    langs = icons + size(1)                              # (one folder of a language for each picture, then the group's)
    leaves = langs + size(1) * len(blobs)
    data = leaves + 16 * len(blobs)
    tree = folder([(3, kinds | sub), (14, icons | sub)]) + folder([(n + 1, (langs + size(1) * n) | sub) for n in range(len(pics))])
    tree += folder([(1, (langs + size(1) * len(pics)) | sub)]) + b''.join(folder([(1033, leaves + 16 * n)]) for n in range(len(blobs)))
    at = data
    for b in blobs:
        tree += struct.pack('<4I', va + at, len(b), 0, 0)
        at += len(b)
    tree += b''.join(blobs)
    head = b'MZ'.ljust(0x3c, b'\0') + struct.pack('<I', 0x40) + b'PE\0\0' + struct.pack('<2H3I2H', 0x8664, 1, 0, 0, 0, 240, 0)
    head += (struct.pack('<H', 0x20b).ljust(112 + 16, b'\0') + struct.pack('<2I', va, len(tree))).ljust(240, b'\0')
    head += b'.rsrc\0\0\0' + struct.pack('<4I', len(tree), va, len(tree), 0x400) + b'\0' * 16
    return head.ljust(0x400, b'\0') + tree


class Icon(unittest.TestCase):
    """Its icon on our buttons: out of its own program, else the copy that comes with the app."""
    exe = Opened.exe

    def setUp(self):
        Opened.setUp(self)
        p = mock.patch.dict(acrlauncher._icon, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def png(self, side, colour):
        b = io.BytesIO()
        Image.new('RGBA', (side, side), colour).save(b, 'PNG')
        return side, b.getvalue()

    def test_the_largest_picture_in_its_program(self):
        self.assertIsNone(acrlauncher._own_icon(18))                # (not on this PC: the app's copy)
        self.assertEqual(acrlauncher.icon(18).size, (18, 18))
        with mock.patch.object(acrlauncher, 'LOGO', 'gone.png'):
            self.assertIsNone(acrlauncher.icon(18))
        p = self.exe('Programs', 'ACR Launcher')
        with open(p, 'wb') as f:
            f.write(program(self.png(16, 'blue'), self.png(256, 'red'), self.png(48, 'green')))
        pic = acrlauncher.icon(18)
        self.assertEqual((pic.size, pic.getpixel((9, 9))), ((18, 18), (255, 0, 0, 255)))

    def test_one_that_cant_be_read_is_no_picture(self):
        p, whole = self.exe('Programs', 'ACR Launcher'), program(self.png(32, 'red'))
        for n, bad in enumerate((b'', b'MZ', b'no program at all', whole[:0x60], whole[:0x410], whole[:-20], whole.replace(b'\x0e\0\0\0', b'\x0f\0\0\0'))):
            with self.subTest(n), open(p, 'wb') as f:
                f.write(bad)
                f.flush()
                acrlauncher._icon.clear()
                self.assertIsNone(acrlauncher._own_icon(18))


class Setup(unittest.TestCase):
    """Not on this PC: its setup from its own releases, checked, and opened with its window."""
    NAME = 'AcrLauncher-Setup-0.1.21.exe'

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.file = b'MZ' + os.urandom(3 << 20)
        self.asset = {'name': self.NAME, 'browser_download_url': acrlauncher.FILES + 'v0.1.21/' + self.NAME, 'size': len(self.file),
                      'digest': 'sha256:' + hashlib.sha256(self.file).hexdigest()}
        self.sent, self.asked = self.file, []
        from acr_daily import dlfolder
        for p in (mock.patch.object(dlfolder, 'root', return_value=self.tmp), mock.patch.object(acrlauncher.urllib.request, 'urlopen', self.answer)):
            p.start()
            self.addCleanup(p.stop)

    def answer(self, req, timeout=None):
        self.asked.append(req.full_url)
        body = json.dumps({'assets': [{'name': 'notes.txt'}, self.asset]}).encode() if req.full_url == acrlauncher.API else self.sent
        r = mock.MagicMock(headers={'Content-Length': str(len(body))}, status=200, read=io.BytesIO(body).read)
        r.__enter__.return_value = r
        return r

    def test_downloaded_checked_and_kept_for_the_next_time(self):
        seen = []
        p = acrlauncher.get_setup(lambda done, total: seen.append((done, total)))
        with open(p, 'rb') as f:
            self.assertEqual((os.path.basename(p), f.read() == self.file), (self.NAME, True))
        self.assertEqual(seen[-1], (len(self.file), len(self.file)))
        self.assertEqual(acrlauncher.get_setup(), p)
        self.assertEqual(self.asked, [acrlauncher.API, self.asset['browser_download_url'], acrlauncher.API])
        acrlauncher.drop_setups()
        self.assertFalse(os.path.exists(p))

    def test_another_file_or_none_to_trust_is_never_kept(self):
        self.sent = b'MZ' + bytes(len(self.file) - 2)
        with self.assertRaises(community.CommunityError) as e:
            acrlauncher.get_setup()
        self.assertEqual(e.exception.kind, 'checksum')
        self.sent = b'PK' + self.file[2:]                           # (the very file GitHub has, and no program)
        self.asset['digest'] = 'sha256:' + hashlib.sha256(self.sent).hexdigest()
        with self.assertRaises(community.CommunityError):
            acrlauncher.get_setup()
        self.assertEqual([n for _d, _s, names in os.walk(self.tmp) for n in names if n.endswith('.exe')], [])
        self.asked.clear()
        for bad in ({'digest': None}, {'digest': 'md5:1'}, {'browser_download_url': 'https://example.com/' + self.NAME}, {'size': 0},
                    {'name': '..\\' + self.NAME}, {'name': 'AcrLauncher-portable.zip'}):
            with self.subTest(bad), mock.patch.dict(self.asset, bad), self.assertRaises(community.CommunityError):
                acrlauncher.get_setup()
        self.assertEqual(set(self.asked), {acrlauncher.API})

    def test_stopped(self):
        with self.assertRaises(community.CommunityError) as e:
            acrlauncher.get_setup(cancel=lambda: True)
        self.assertEqual(e.exception.detail, 'cancelled')

    def test_opened_as_a_double_click_does_with_nothing_said_to_it(self):
        with mock.patch.object(acrlauncher.os, 'startfile', create=True) as start:
            acrlauncher.run_setup('C:\\s.exe')
        start.assert_called_once_with('C:\\s.exe')                  # (no /SILENT)


class Shown(Folder):
    """What DOWNLOADS and DRIVE say and do."""

    def setUp(self):
        super().setUp()
        a = self.a = communityui.CommunityUI()
        a.root = mock.Mock()
        a.community_data = {'categories': [{'id': 'tracks', 'items': [POLAND, MEMBERS]}, {'id': 'cars', 'items': [FOCUS]}]}
        a._community_man, a._community_busy, a._community_game, a._community_build = {}, {}, self.game, '1'
        a._community_packs, a._community_list = {}, True
        a.ingame_app, a.refresh_community, a.s = None, mock.Mock(), {}
        a.downloads = self.d = downloads.Downloads(a)
        self.d.mods = mock.Mock(health={})
        for name, p in (('path', mock.patch.object(acrlauncher, 'path', return_value='C:\\L\\AcrLauncher.exe')),
                        ('open', mock.patch.object(acrlauncher, 'open_it')), ('web', mock.patch.object(communityui.webbrowser, 'open')),
                        ('ask', mock.patch.object(communityui.messagebox, 'askyesno', return_value=True)),
                        ('info', mock.patch.object(communityui.messagebox, 'showinfo'))):
            setattr(self, name, p.start())
            self.addCleanup(p.stop)

    def row(self, it):
        self.a._community_packs = community.stage_packs(self.game)
        s = self.d.status(('item', it['id']))
        return s['state'], s['button'], s['remove']

    def test_its_row_opens_acr_launcher_and_never_takes_it_out(self):
        self.assertEqual(self.row(POLAND), ('none', 'ACR LAUNCHER', False))
        self.d.press(('item', 'pool-poland'))
        self.open.assert_called_once_with()
        self.assertEqual(self.d.queue, [])
        self.put(os.path.join(self.mods, 'Stages'), 'PolandGminaMragowo_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
        with mock.patch.object(communityui.rallyweekend, 'location_preset', return_value='PolandWeekendShort'):
            self.assertEqual(self.row(POLAND), ('ready', 'MANAGE', False))
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_P')
        self.assertEqual(self.row(FOCUS), ('ready', 'MANAGE', False))

    def test_a_makers_own_opens_their_page_and_says_whose_it_is(self):
        self.assertEqual(self.row(MEMBERS), ('none', 'OPEN PAGE', False))
        self.assertEqual(self.d.status(('item', MEMBERS['id']))['words'], 'For its maker’s supporters')
        self.d.press(('item', MEMBERS['id']))
        self.web.assert_called_once_with('https://www.patreon.com/amaker')
        self.open.assert_not_called()
        self.assertIsNone(communityui.launcher_button(dict(MEMBERS, page=None), 'maker'))
        self.assertIn('only to their supporters', self.a._launcher_words(MEMBERS, 'maker')[0])

    def get(self, **result):
        """Its button pressed, the player's yes said: its setup's download over at once."""
        self.path.return_value = None
        now = lambda _w, fn, *x: fn(*x)
        with mock.patch.object(communityui.proton, 'is_wine', return_value=False), mock.patch.object(app_mod, 'ui', now), \
                mock.patch.object(communityui.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)), \
                mock.patch.object(acrlauncher, 'get_setup', **result) as get, mock.patch.object(acrlauncher, 'run_setup') as run:
            self.a.launcher_open()
        return get, run

    def test_not_on_this_pc_its_setup_is_downloaded_and_opened(self):
        self.ask.return_value = False
        get, run = self.get(return_value='s.exe')
        self.assertEqual((get.called, run.called), (False, False))
        self.ask.return_value = True
        shown = self.a.launcher = mock.Mock()
        _get, run = self.get(side_effect=lambda progress, cancel: progress(1, 2) or 's.exe')
        run.assert_called_once_with('s.exe')
        self.assertEqual([c.args[0] for c in shown.mods_progress.call_args_list], [0.0, 0.5, None])
        self.assertIsNone(self.a._launcher_getting)
        self.open.assert_not_called()

    def test_its_setup_that_cant_be_had_its_page_instead(self):
        _get, run = self.get(side_effect=community.CommunityError('download', 'offline'))
        run.assert_not_called()
        self.assertIn('offline', self.ask.call_args.args[1])
        self.web.assert_called_once_with(GET)

    def test_pressed_again_while_it_comes_stops_it(self):
        def coming(progress, cancel):
            self.a.launcher_open()
            self.assertTrue(cancel())
            raise community.CommunityError('download', 'cancelled')
        get, run = self.get(side_effect=coming)
        get.assert_called_once()
        self.assertEqual((run.called, self.web.called, self.ask.call_count), (False, False, 1))

    def test_on_linux_its_own_version_from_its_page(self):
        """A Linux program since 0.1.21, outside the prefix: its Windows setup is never put there from here."""
        self.path.return_value = None
        with mock.patch.object(communityui.proton, 'is_wine', return_value=True), mock.patch.object(communityui.threading, 'Thread') as t:
            self.ask.return_value = False
            self.a.launcher_open()
            self.open.assert_not_called()
            self.assertIn('.tar.gz', self.ask.call_args.args[1])
            self.ask.return_value = True
            self.a.launcher_open()
            self.open.assert_called_once_with()
            t.assert_not_called()
            self.assertIsNone(self.a._launcher_words(POLAND, 'launcher'))     # (not "isn't on this PC": it can't be seen from here)

    def test_drive_without_it_says_who_has_it(self):
        ch = {'requires': 'pool-poland', 'stageId': 'RallyMikolajkiFullForward'}
        self.assertTrue(self.a.community_missing(ch, 'SS1'))
        self.assertIn('ACR Launcher installs it', self.ask.call_args.args[1])
        self.open.assert_called_once_with()
        self.put(os.path.join(self.game, 'ACR-Disabled-Mods', 'Stages'), 'PolandGminaMragowo_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
        self.assertTrue(self.a.community_missing(ch, 'SS1'))
        self.assertIn('switched off in ACR Launcher', self.ask.call_args.args[1])
        self.assertTrue(self.a.community_missing({'requires': MEMBERS['id'], 'stageId': 'SupStageFullForward'}, 'SS2'))
        self.assertIn('only to their supporters', self.ask.call_args.args[1])
        self.web.assert_called_once_with('https://www.patreon.com/amaker')
        # a car: its files say it is there
        car = {'requires': 'pool-focus', 'telemetry': 'Ford Focus'}
        self.assertTrue(self.a.community_missing(car, 'SS1'))
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_P')
        self.assertFalse(self.a.community_missing(car, 'SS1'))

    def test_in_the_game_but_not_in_its_rallies_yet(self):
        self.put(os.path.join(self.mods, 'Stages'), 'PolandGminaMragowo_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
        self.a._community_packs = community.stage_packs(self.game)
        self.assertIn('start the game from ACR Launcher once', self.a._list_missing(POLAND))     # (our list is right, and hasn't it)
        self.a._community_list = False
        self.assertEqual(self.a._list_missing(POLAND), '')                                       # (our list is to be made)
        self.a._lists_left_kept = {'other:polandgminamragowo_p': 'why'}
        self.assertIn('needs an update from its author', self.a._list_missing(POLAND))

    def test_filters(self):
        self.assertEqual([list(trackfilter.values({}, 'here', s)) for s in ('installed', 'launcher', 'launcheroff', 'maker')], [['yes'], ['no'], ['no'], ['no']])

    def test_mods_changed_meanwhile_are_seen_as_the_window_comes_back(self):
        a, seen = self.a, []
        a._set_community = lambda *x: seen.append(x)
        with mock.patch.object(communityui.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)), \
                mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            a._mods_stamp = acrlauncher.stamp(self.game)
            a._mods_changed()
            self.assertEqual(seen, [])
            self.put(os.path.join(self.mods, 'Stages'), 'PolandGminaMragowo_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
            a._mods_changed()
            self.assertEqual(seen, [], 'at most every 3 s')
            a._mods_seen_at = -1e9
            a._community_busy = {'x': 'Downloading'}
            a._mods_changed()
            self.assertEqual(seen, [], 'not while something goes in here')
            a._community_busy = {}
            a._mods_changed()
        self.assertEqual(len(seen), 1)
        self.assertEqual(list(seen[0][6].values()), [['RallyMikolajkiFullForward']])

    def test_a_list_that_failed_is_made_again_only_with_other_mods(self):
        a = self.a
        a._set_community = lambda *x: None
        with mock.patch.object(communityui.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)), \
                mock.patch('acr_daily.app.ui', side_effect=lambda w, fn, *x: fn(*x)):
            def look():
                a._mods_seen_at = -1e9
                a._mods_changed()
            self.put(self.mods, 'Broken_P')
            look()
            a._lists_failed = a._cars_failed = True
            self.put(self.mods, 'zz_acrdaily_stagelist_999_P')                   # (this app's own list, tried)
            look()
            self.assertTrue(a._lists_failed and a._cars_failed, 'the same mods: not tried again and again')
            os.remove(os.path.join(self.mods, 'Broken_P.utoc'))
            look()
            self.assertFalse(a._lists_failed or a._cars_failed)

    def test_the_set_of_a_row_is_looked_for_once(self):
        a = self.a
        self.put(os.path.join(self.mods, 'Stages'), 'PolandGminaMragowo_P', b'DT_PacenoteRallyMikolajkiFullForward\0')
        a._community_packs, a._lists_left_kept = community.stage_packs(self.game), {}
        with mock.patch.object(communityui.stagelist, 'group_of', side_effect=communityui.stagelist.group_of) as g:
            self.assertEqual({a._set_of(POLAND) for _ in range(5)}, {'other:polandgminamragowo_p'})
            self.assertEqual(g.call_count, 1)
            a._community_packs = dict(a._community_packs)                        # (the game's folder read again)
            a._set_of(POLAND)
            self.assertEqual(g.call_count, 2)

    def test_a_rally_in_a_car_the_library_has_no_more(self):
        a, car = self.a, {'name': 'Old Car', 'id': 'OldCar', 'telemetry': 'Old Car Gr.4', 'requires': 'pool-old-car'}
        with mock.patch.object(communityui.messagebox, 'showinfo') as said:
            self.assertTrue(a.community_missing(car, 'Night Rally'))
            self.assertIn("Night Rally needs Old Car, which isn't in your game", said.call_args.args[1])
            self.put(os.path.join(self.mods, 'Cars', 'Old'), 'OldCar_P', b'..BC_OldCar.uasset..')
            self.assertFalse(a.community_missing(car, 'Night Rally'), 'whoever has it drives on')
            said.assert_called_once()


class Runs(Folder):
    """App._contribute: what the site has never heard of."""
    REC = {'track': 'Poland Mikolajki', 'car': 'Lancia 037', 'clockMs': 300000, 'length': 9000, 'points': [[0, 0], [5, 0]]}

    def setUp(self):
        super().setUp()
        a = self.a = app_mod.App.__new__(app_mod.App)
        a.s, a.api, a.root, a.sub_l = {'token': 't'}, mock.Mock(configured=True), mock.Mock(), mock.Mock()
        a.known_routes, a.dailies, a._community_game, a.community_data = set(), {}, self.game, {'categories': []}
        self.save = ('SomeStageFullForward', 'LanciaRally037Evo2')
        for p in (mock.patch.object(app_mod.saveslot, 'read_save_idle'),
                  mock.patch.object(app_mod.saveslot, 'read_setup', lambda _b: {'stage': (0, self.save[0].encode()), 'car': (0, self.save[1].encode())}),
                  mock.patch.object(app_mod, 'ui', lambda _r, fn, kw: fn(**kw)), mock.patch.object(app_mod, 'MOD_SAVE_S', 0),
                  mock.patch.object(app_mod.threading, 'Thread', lambda target, daemon: mock.Mock(start=target))):
            p.start()
            self.addCleanup(p.stop)
        self.put(os.path.join(self.mods, 'Stages', 'X'), 'SomeStages_P', b'DT_PacenoteSomeStageForward\0DT_PacenoteOtherForward\0')

    def said(self):
        return self.a.sub_l.configure.call_args.kwargs['text'] if self.a.sub_l.configure.called else ''

    def test_a_stage_nobody_knows(self):
        a = self.a
        a.api.contribute_route.side_effect = ApiError('route refused: not a stage of the game', 422)
        a.api.pool_run.return_value = {'added': True, 'stage': {'name': 'Poland Mikolajki', 'listed': True}}
        a._contribute(self.REC)
        a.api.pool_run.assert_called_once_with({'track': 'Poland Mikolajki', 'car': 'Lancia 037', 'clockMs': 300000, 'points': [[0, 0], [5, 0]],
                                                'stageId': 'SomeStageFullForward', 'pak': 'SomeStages_P', 'ids': ['OtherForward', 'SomeStageForward']})
        self.assertIn('Poland Mikolajki is in the pool now', self.said())
        a._contribute(self.REC)
        self.assertEqual(a.api.pool_run.call_count, 1, 'once a stage a session')

    def test_a_stage_the_site_knows_or_a_run_it_does_not_take(self):
        a = self.a
        a.api.contribute_route.return_value = {'added': True, 'track': 'Poland Mikolajki', 'length': 9450, 'pool': 'mods'}
        a._contribute(self.REC)
        self.assertEqual(self.said(), 'New stage recorded: Poland Mikolajki (9.4 km). Rallies can be made on it now.')
        a.known_routes = set()
        a.api.contribute_route.side_effect = ApiError('server not reachable', unreachable=True)
        a._contribute(self.REC)
        a.api.pool_run.assert_not_called()
        a.known_routes, self.save = set(), ('GoneStageFullForward', 'LanciaRally037Evo2')        # (in no mod's file: nothing to say of it)
        a.api.contribute_route.side_effect = ApiError('route refused: average speed not plausible', 422)
        a._contribute(self.REC)
        a.api.pool_run.assert_not_called()
        self.assertIn('average speed not plausible', self.said())

    def test_a_car_nobody_knows_once(self):
        a, rec = self.a, dict(self.REC, track='Hafren North', car='Ford Focus RS WRC 01')
        a.known_routes, self.save = {app_mod.norm('Hafren North')}, ('WelesS3HafrenNorthFullForward', 'FordFocusWRC01')
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_P', b'..BC_FordFocusWRC01.uasset')
        a.api.pool_run.side_effect = ApiError('server not reachable', unreachable=True)
        a._contribute(rec)                                                       # (not sent: the next run in it)
        a.api.pool_run.side_effect = None
        a.api.pool_run.return_value = {'added': True, 'car': {'name': 'Ford Focus RS WRC 01', 'listed': True}}
        a._contribute(rec)
        body = a.api.pool_run.call_args.args[0]
        self.assertEqual({k: body.get(k) for k in ('carId', 'carPak', 'stageId', 'pak')}, {'carId': 'FordFocusWRC01', 'carPak': 'FordFocusWRC01_P', 'stageId': None, 'pak': None})
        self.assertEqual(self.said(), 'Ford Focus RS WRC 01 is in the pool now: rallies can be driven in it.')
        a._contribute(rec)
        self.assertEqual(a.api.pool_run.call_count, 2)
        a.api.contribute_route.assert_not_called()

    def test_a_drivers_car_put_up_without_a_run_is_named_with_the_run(self):
        """28 Dec 2026: a shared car needs no run of its sender's: the first driver's says which mod it was."""
        a, rec = self.a, dict(self.REC, track='Hafren North', car='Ford Focus RS WRC 01')
        a.known_routes, self.save = {app_mod.norm('Hafren North')}, ('WelesS3HafrenNorthFullForward', 'FordFocusWRC01')
        self.put(self.mods, 'FordFocusWRC01_P', b'..BC_FordFocusWRC01.uasset')
        a.api.pool_run.return_value = {'added': True, 'car': {'name': 'Focus 01', 'listed': True}}
        have = {'mod-7': {'files': ['FordFocusWRC01_P.pak', 'FordFocusWRC01_P.ucas', 'FordFocusWRC01_P.utoc']}, 'mod-8': {'files': ['Other_P.utoc']}}
        with mock.patch('acr_daily.drivermods._records', return_value=(have, {})):
            a._contribute(rec)
            self.assertEqual(a.api.pool_run.call_args.args[0]['carMod'], 'mod-7')
            a._contribute(rec)                                                   # (told: not again...)
            self.assertEqual(a.api.pool_run.call_count, 1)
            a.community_data = {'categories': [{'id': 'cars', 'items': [{'id': 'mod-7', 'kind': 'car', 'asks': True}]}]}
            a._contribute(rec)                                                   # (...unless the site still asks for it)
            self.assertEqual(a.api.pool_run.call_count, 2)

    def test_a_mod_named_like_one_of_the_games_cars_is_told_too(self):
        a, rec = self.a, dict(self.REC, track='Hafren North', car='Subaru Impreza 555')
        a.known_routes, self.save = {app_mod.norm('Hafren North')}, ('WelesS3HafrenNorthFullForward', 'SubaruImpreza555')
        self.put(self.mods, 'Impreza555_P', b'..BC_SubaruImpreza555.uasset')
        a.api.pool_run.return_value = {'added': True, 'car': {'name': 'Subaru Impreza 555', 'listed': False}}
        a._contribute(rec)
        self.assertEqual(a.api.pool_run.call_args.args[0]['carId'], 'SubaruImpreza555')
        # one of the game's own: its save is read once, nothing is sent
        self.save = ('WelesS3HafrenNorthFullForward', 'SubaruImprezaS3')
        with mock.patch.object(a, '_save_says', wraps=a._save_says) as read:
            for _ in range(3):
                a._contribute(dict(rec, car='Subaru Impreza S3'))
            self.assertLessEqual(read.call_count, 1)
        a.api.pool_run.assert_called_once()

    def test_a_car_of_the_pool_that_keeps_one_of_the_games_names(self):
        a, rec = self.a, dict(self.REC, track='Hafren North')
        a.known_routes, self.save = {app_mod.norm('Hafren North')}, ('WelesS3HafrenNorthFullForward', 'FordFocusWRC01')
        a._contribute(rec)
        a.api.pool_run.assert_not_called()                                       # (one of the game's own: nothing to look at)
        a.community_data = {'categories': [{'id': 'cars', 'items': [FOCUS]}]}
        self.put(os.path.join(self.mods, 'Cars', 'Focus'), 'FordFocusWRC01_P', b'..BC_FordFocusWRC01.uasset')
        a.api.pool_run.return_value = {'added': True, 'car': {'name': 'Lancia 037', 'listed': False}}
        a._contribute(rec)
        self.assertEqual(a.api.pool_run.call_args.args[0]['carId'], 'FordFocusWRC01')


class Setups(unittest.TestCase):
    DOC = {'Format': 'acr-launcher-setup', 'FormatVersion': 1, 'Setup': {'Car': 'SkodaFabiaRSRally2', 'Name': 'Fabia gravel', 'Author': 'Someone', 'Ticks': 1,
           'GameVersion': '0.7', 'Track': 'WelesS4HafrenSouthFullForward', 'Surfaces': ['Gravel'], 'Weathers': [], 'Tags': [],
           'Values': [{'Key': 'Wheels.FrontLeft.Camber', 'Value': '-3.300000'}, {'Key': 'Brakes.Discs', 'Value': '(Discs:Row)'}]}}

    def test_acr_launchers_file(self):
        s = setups.from_file_data(self.DOC)
        self.assertEqual((s['car'], s['track'], s['surface'], s['title'], s['author']),
                         ('SkodaFabiaRSRally2', 'WelesS4HafrenSouthFullForward', 'Gravel', 'Fabia gravel', 'Someone'))
        self.assertEqual(s['setup'], {'by': {'Wheels.FrontLeft.Camber': '-3.300000', 'Brakes.Discs': '(Discs:Row)'}})
        self.assertEqual(setups.from_file_data(setups.file_data(s))['setup'], s['setup'])

    def test_ours_for_its_import(self):
        s = {'car': 'SkodaFabiaRSRally2', 'track': None, 'surface': 'Gravel', 'title': 'Fabia: gravel', 'author': None, 'code': 'abcd2345ef',
             'setup': {'id': 'Custom', 'by': {'Wheels.FrontLeft.Camber': '-3.300000', 'Brakes.Discs': '(Discs:Row)'}}}
        doc = setups.for_launcher(s, now=0)
        self.assertEqual(set(doc['Setup']), set(self.DOC['Setup']), 'the same fields as its own files')
        self.assertEqual({k: type(v) for k, v in doc['Setup'].items()}, {k: type(v) for k, v in self.DOC['Setup'].items()}, 'no null: it takes none')
        self.assertEqual(doc['Setup']['Ticks'], 621355968000000000)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(setups, 'DIR', d):
            p = setups.write_file(s, launcher=True)
            self.assertEqual(setups.files(), [], 'not listed as one more setup')
            got = setups.read_file(p)
        self.assertEqual((got['car'], got['surface'], got['title'], got['setup']['by']), (s['car'], 'Gravel', s['title'], s['setup']['by']))
        with self.assertRaises(setups.SetupError):
            setups.for_launcher(dict(s, setup={}))

    def test_one_that_is_not_whole(self):
        self.assertEqual(setups.from_file_data(dict(self.DOC, FormatVersion=2))['car'], 'SkodaFabiaRSRally2', 'newer, said the same way')
        for bad in ({'FormatVersion': 0}, {'FormatVersion': 2, 'Setup': dict(self.DOC['Setup'], Values=[{'Path': 'a', 'Value': '1'}])}, {'Setup': None}, {'Setup': dict(self.DOC['Setup'], Values=[])}, {'Setup': dict(self.DOC['Setup'], Car='')},
                    {'Setup': dict(self.DOC['Setup'], Values=[{'Key': None, 'Value': '1'}])}, {'Setup': dict(self.DOC['Setup'], Values=[{'Key': 'a', 'Value': {}}])}):
            with self.assertRaises(setups.SetupError):
                setups.from_file_data(dict(self.DOC, **bad))


if __name__ == '__main__':
    unittest.main()
