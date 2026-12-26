"""SETUPS (setups.py, setupsui.py): the .acrsetup file, the setup picked for a car (and a stage) and DRIVE's preload,
the game mod's answer, and what the app's SETUPS page says and does (no game, the server faked)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import setupsui, ingamedrive, setups  # noqa: E402

DATA = {'id': 'Custom', 'by': {'Suspension.Front.Spring': '62000', 'Brakes.Bias': '0.58'}}
ONE = {'code': 'abcd2345ef', 'car': 'HyundaiI20NRally2', 'track': 'GreeceS4LoutrakiFullForward', 'surface': 'Gravel',
       'title': 'Loutraki safe', 'notes': 'Soft rear.', 'votes': 3, 'downloads': 7, 'author': {'name': 'Ann'}, 'mine': False}


class Files(unittest.TestCase):
    def test_a_setup_file_written_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            s = {'car': 'HyundaiI20NRally2', 'track': None, 'surface': 'Gravel', 'title': 'Any gravel / v2!', 'notes': 'x',
                 'author': 'Ann', 'code': 'abcd2345ef', 'setup': DATA}
            p = setups.write_file(s, d)
            self.assertTrue(os.path.basename(p).startswith('Any-gravel-v2-abcd2345ef'))
            got = setups.read_file(p)
            self.assertEqual((got['car'], got['track'], got['title'], got['code']), ('HyundaiI20NRally2', None,
                                                                                    'Any gravel / v2!', 'abcd2345ef'))
            self.assertEqual(got['setup'], DATA)
            self.assertNotEqual(setups.write_file(s, d), p, 'a second one of the same name: numbered')
            self.assertEqual(len(setups.files(d)), 2)
            with open(os.path.join(d, 'bad.acrsetup'), 'w') as f:
                f.write('{"format": "other"}')
            self.assertEqual(len(setups.files(d)), 2, 'not one: left out')

    def test_what_is_not_a_setup(self):
        for doc in ({}, {'format': 'acrsetup'}, {'format': 'acrsetup', 'car': '../x', 'setup': DATA},
                    {'format': 'acrsetup', 'car': 'HyundaiI20NRally2', 'setup': {'by': {}}}):
            with self.assertRaises(setups.SetupError):
                setups.from_file_data(doc)
        self.assertIsNone(setups.clean_setup({'by': {'a': True}}))
        self.assertEqual(setups.clean_setup({'by': {'a': 5}}), {'by': {'a': '5'}})


class Picks(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        p = mock.patch.object(setups, 'PICKS', os.path.join(self.d, 'picks.json'))
        p.start()
        self.addCleanup(p.stop)

    def test_the_stage_s_own_pick_first_else_any_stage(self):
        car = 'HyundaiI20NRally2'
        self.assertIsNone(setups.picked(car, 'GreeceS4LoutrakiFullForward'))
        setups.pick({'car': car, 'title': 'Any', 'setup': DATA})
        setups.pick({'car': car, 'title': 'Loutraki', 'code': 'abcd2345ef', 'setup': DATA}, 'GreeceS4LoutrakiFullForward')
        self.assertEqual(setups.picked(car, 'GreeceS4LoutrakiFullForward')['title'], 'Loutraki')
        self.assertEqual(setups.picked(car, 'WelesS4HafrenSouthFullForward')['title'], 'Any')
        self.assertIsNone(setups.picked(car, 'GreeceS4LoutrakiFullForward')['stage'] and None)
        setups.unpick(car, 'GreeceS4LoutrakiFullForward')
        self.assertEqual(setups.picked(car, 'GreeceS4LoutrakiFullForward')['title'], 'Any')
        setups.unpick(car)
        self.assertIsNone(setups.picked(car))
        self.assertEqual(setups.all_picks(), {})

    def test_drive_puts_the_pick_on_the_car(self):
        stages = [{'stage': 'GreeceS4LoutrakiFullForward', 'weather': 'WT_CLEAR', 'start': 43200, 'day': 0, 'service': True}]
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2', own_setup=True))
        setups.pick({'car': 'HyundaiI20NRally2', 'title': 'Any', 'setup': DATA})
        self.assertEqual(ingamedrive.setup_of(stages, 'HyundaiI20NRally2', own_setup=True)['carSetup'], DATA)
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'Peugeot208Rally4', own_setup=True), 'another car: its own')
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2'), 'WATCH, a replay, CODRIVER: none')
        self.assertNotIn('carSetup', ingamedrive.setup_of(stages, 'HyundaiI20NRally2', tail=True, own_setup=True),
                         'a leg carrying the car on: its own setup')


    def test_a_file_too_deep_to_read_is_left_out(self):
        with open(os.path.join(self.d, 'deep.acrsetup'), 'w') as f:
            f.write('[' * 100000 + ']' * 100000)
        self.assertEqual(setups.files(self.d), [])


class FakeIg:
    def __init__(self):
        self.app = mock.Mock()
        self.app.dailies = {1: {'ch': {'carId': 'HyundaiI20NRally2', 'car': 'Hyundai i20 N Rally2',
                                       'stageId': 'GreeceS4LoutrakiFullForward', 'menuName': 'Aghii Theodori - Loutraki'}}}
        self.app.tt = {}
        self.app.s = {'name': 'Me'}
        self.app.api.configured = True
        self.app.api.site = 'https://acrdaily.com'
        self.app.api.setups.return_value = [ONE]
        self.app.api.setup.return_value = dict(ONE, data=DATA)
        self.app.root.after.side_effect = lambda ms, fn: fn()
        self.cmd = {'n': 10}
        self.app.ingame_app.cmd = self.cmd
        self._mem = {}

    def mem(self, tab):
        return self._mem.setdefault(tab, {})


class Page(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for name, value in (('PICKS', os.path.join(self.d, 'picks.json')), ('DIR', self.d)):
            p = mock.patch.object(setups, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(setupsui.threading, 'Thread', side_effect=lambda target, daemon: mock.Mock(start=target))
        p.start()
        self.addCleanup(p.stop)

    def test_the_list_the_card_and_use(self):
        ig, car, stage = FakeIg(), 'HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward'
        setupsui._filters(ig)
        setupsui.refresh(ig)
        ig.app.api.setups.assert_called_once_with(car=car, track=None, surface=None, sort='top')
        self.assertEqual(setupsui.car_name(ig.app, car), 'Hyundai i20 N Rally2')
        self.assertEqual(setupsui._mem(ig)['list'], [ONE])
        setupsui.click(ig, 'setstage', '1')                           # today's daily's stage
        ig.app.api.setups.assert_called_with(car=car, track=stage, surface='Gravel', sort='top')
        self.assertEqual(setupsui.stage_label(ig.app, stage), 'Aghii Theodori - Loutraki')
        setupsui.click(ig, 'setuse', 'abcd2345ef')
        self.assertEqual(setups.picked(car, stage)['code'], 'abcd2345ef')
        self.assertEqual(ig.cmd, {'n': 11, 'do': 'putsetup', 'setup': DATA}, 'on the car now too, if it is there')
        setupsui.click(ig, 'setunuse', 'abcd2345ef')
        self.assertIsNone(setups.picked(car, stage))
        setupsui.click(ig, 'setfile', 'abcd2345ef')
        self.assertEqual(len(setups.files(self.d)), 1)
        with mock.patch.object(setupsui.acrlauncher, 'open_it') as opened:
            setupsui.click(ig, 'setedit', 'abcd2345ef')
        opened.assert_called_once_with()
        self.assertIn(os.path.join(self.d, 'ACR Launcher', 'Loutraki-safe-abcd2345ef.acrsetup'), setupsui._mem(ig)['msg'])

    def test_share_my_setup_named_by_the_driver(self):
        ig = FakeIg()
        setupsui.click(ig, 'setmode', 'share')
        last = [{'car': 'HyundaiI20NRally2', 'stage': None, 'at': 0, 'setup': DATA}]
        with mock.patch.object(setups, 'recent', return_value=last):
            setupsui.click(ig, 'setlast', '0')
        setupsui.click(ig, 'setsend', None)
        self.assertIn('name', setupsui._mem(ig)['msg'])                # (a name first)
        setupsui.text(ig, 'settitle', 'My Loutraki')
        setupsui.text(ig, 'setnotes', 'Fast')
        setupsui.click(ig, 'setpub', '0')
        ig.app.api.setup_share.return_value = {'code': 'zzzz2345ef'}
        setupsui.click(ig, 'setsend', None)
        body = ig.app.api.setup_share.call_args.args[0]
        self.assertEqual((body['car'], body['title'], body['notes'], body['public'], body['data']),
                         ('HyundaiI20NRally2', 'My Loutraki', 'Fast', False, DATA))
        self.assertIn('zzzz2345ef', setupsui._mem(ig)['msg'])
        self.assertEqual(setups.files(self.d)[0][1]['code'], 'zzzz2345ef', 'kept as a file too')
        # (the list shows it at once, picked, private as it is: not in the public list the refresh brings)
        s = setupsui._mem(ig)
        self.assertEqual((s['mode'], s['car'], s['pick']), ('list', 'HyundaiI20NRally2', 'zzzz2345ef'))
        self.assertIn('zzzz2345ef', [x['code'] for x in s['list']])

    def test_shared_from_a_finish_its_car_and_stage_with_it(self):
        # (the pages are in the game's menus: no car to read; the setup at each finish line is kept instead)
        finish = os.path.join(self.d, 'finish.json')
        import time as _t
        with open(finish, 'w') as f:
            json.dump({'v': 1, 'at': _t.time(), 'car': {}, 'setup': dict(DATA, n=2)}, f)
        last = os.path.join(self.d, 'last.json')
        with mock.patch.object(setups, 'LAST', last):
            setups.remember('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward', finish_file=finish)
            setups.remember('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward', finish_file=finish)   # (the same: once)
            self.assertEqual([(x['car'], x['stage']) for x in setups.recent()], [('Peugeot208Rally4', 'WelesS4HafrenSouthFullForward')])
            ig = FakeIg()
            setupsui.click(ig, 'setmode', 'share')
            setupsui.click(ig, 'setlast', '0')
            setupsui.click(ig, 'setwhere', 'any')
            setupsui.text(ig, 'settitle', 'Hafren 208')
            ig.app.api.setup_share.return_value = {'code': 'yyyy2345ef'}
            setupsui.click(ig, 'setsend', None)
        body = ig.app.api.setup_share.call_args.args[0]
        self.assertEqual((body['car'], body['track'], body['surface'], body['data']),
                         ('Peugeot208Rally4', None, 'Gravel', DATA))

    def test_a_private_one_by_its_code(self):
        ig = FakeIg()
        setupsui.click(ig, 'setopen', None)
        self.assertIn('10 letters', setupsui._mem(ig)['msg'])
        setupsui.text(ig, 'setcode', 'ABCD2345EF ')
        setupsui.click(ig, 'setopen', None)
        ig.app.api.setup.assert_called_with('abcd2345ef')
        self.assertEqual(setupsui._mem(ig)['pick'], 'abcd2345ef')
        # (private: not in the public list the refresh brings, kept listed all the same)
        ig.app.api.setups.return_value = []
        setupsui.refresh(ig, force=True)
        self.assertEqual([x['code'] for x in setupsui._mem(ig)['list']], ['abcd2345ef'])

    def test_a_code_for_a_car_the_filters_don_t_offer(self):
        ig = FakeIg()
        ig.app.api.setup.return_value = dict(ONE, car='ModCarXyz', data=DATA)
        setupsui.text(ig, 'setcode', 'abcd2345ef')
        setupsui.click(ig, 'setopen', None)
        setupsui._filters(ig)
        self.assertEqual(setupsui._mem(ig)['car'], 'ModCarXyz')

    def test_a_setup_that_fails_to_load_isn_t_asked_for_every_frame(self):
        ig = FakeIg()
        ig.app.api.setup.side_effect = RuntimeError('offline')
        for _ in range(3):
            self.assertIsNone(setupsui._detail(ig, 'abcd2345ef'))
        self.assertEqual(ig.app.api.setup.call_count, 1)

    def test_use_with_any_stage_goes_on_the_setup_s_stage(self):
        ig = FakeIg()
        setupsui._filters(ig)
        setupsui.refresh(ig)
        setupsui.click(ig, 'setuse', 'abcd2345ef')
        self.assertEqual(setups.picked('HyundaiI20NRally2', 'GreeceS4LoutrakiFullForward')['code'], 'abcd2345ef')
        self.assertIsNone(setups.picked('HyundaiI20NRally2', 'WelesS4HafrenSouthFullForward'), 'not on every stage')


if __name__ == '__main__':
    unittest.main()
