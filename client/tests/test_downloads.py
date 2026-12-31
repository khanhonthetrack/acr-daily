"""The download manager (downloads.py; the user, 16 Dec 2026): one line for every kind, each with how far it is, the ones that
wait for the player letting the others go on, and what went wrong said on its row."""
import os
import sys
import unittest
from types import SimpleNamespace as NS
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import commentator, community, downloads, liveries  # noqa: E402
from acr_daily.communityui import CommunityUI  # noqa: E402

LV = [{'id': i, 'title': 'Livery %d' % i, 'author': 'Ann', 'carName': 'Lancia Delta' if i % 2 else 'VW Polo', 'go': 'https://x/%d' % i,
       'direct': i != 3, 'stars': i, 'votes': 1} for i in range(1, 51)]


class Packs:
    def __init__(self):
        self.jobs, self.here = {}, {'en': 'new'}

    def manifest(self):
        return {c: {'size': 200_000_000, 'version': 'new', 'label': 'X'} for c in ('en', 'de', 'fr')}

    def state(self, c):
        return self.jobs.get(c) or {'state': 'ready' if self.here.get(c) == 'new' else 'update' if c in self.here else 'missing'}

    def download(self, c):
        self.jobs[c] = {'state': 'downloading', 'progress': 0.0}
        return True

    def cancel(self, c):
        self.jobs.pop(c, None)


class App(CommunityUI):
    def __init__(self):
        self.root = NS(after=lambda ms, fn, *a: self.later.append(fn))
        self.later, self.s, self.calls = [], {}, []
        self.community_data = {'categories': [{'id': 'tracks', 'items': [{'id': 'london', 'name': 'London', 'author': 'Us'},
                                                                         {'id': 'lousa', 'name': 'Lousa'}]}]}
        self.liveries_data = {'liveries': LV}
        self._community_man, self._community_busy, self._community_cancel, self._community_pending = {'london': {}, 'lousa': {}}, {}, {}, {}
        self.st = {'london': 'install', 'lousa': 'update'}
        self.licences = mock.Mock(data={'licences': [{'id': 'rookie', 'name': 'Rookie', 'open': True}, {'id': 'club', 'name': 'Club'}]}, batch=None, phase='idle')
        self.licences.batching.side_effect = lambda: bool(self.licences.batch) and not self.licences.batch.get('done')
        self.licences.busy.side_effect = self.licences.batching
        self.licences.built_count.side_effect = lambda i: (4, 15) if i == 'rookie' else (0, 15)
        self.licences.batch_status.side_effect = lambda: 'Building 5 of 15'
        self.licences.batch_fraction.side_effect = lambda: 0.3
        self.licences.build_all.side_effect = lambda i, drive=True: setattr(self.licences, 'batch', {'lic': i, 'drive': drive})
        self.downloads = downloads.Downloads(self)

    def save_settings(self):
        self.calls.append('saved')

    def _community_status(self, it):
        return self.st[it['id']]

    def community_install(self, it, man, quiet=False):
        self._community_busy[it['id']] = 'Step 1 of 2'
        self._community_frac = {it['id']: 0.25}
        self._community_cancel[it['id']] = mock.Mock()

    def livery_install(self, lv):
        self._livery_busy = {lv['id']: 'Downloading'}
        self._livery_say(lv['id'], 'Downloading', 0.5)

    def _livery_redraw(self, i):
        pass

    def _community_redraw(self, i):
        pass


class Line(unittest.TestCase):
    def setUp(self):
        self.packs = Packs()
        for p in (mock.patch.object(commentator, 'packs', self.packs), mock.patch.object(commentator, 'lang_of_app', return_value='en'),
                  mock.patch.object(commentator, 'bank_folder', return_value='x'),
                  mock.patch.object(liveries, 'installed', return_value={}), mock.patch.object(community, 'game_running', return_value=False),
                  mock.patch('tkinter.messagebox.showinfo'), mock.patch('tkinter.messagebox.showwarning')):
            p.start()
            self.addCleanup(p.stop)
        self.a = App()
        self.d = self.a.downloads

    def st(self, *key):
        return self.d.status(key)

    def test_one_after_another_whatever_the_kind(self):
        d = self.d
        for key in (('comm', 'de'), ('item', 'london'), ('livery', '5'), ('lic', 'rookie')):
            d.press(key)
        self.assertEqual(d.now, ('comm', 'de'))
        self.assertEqual([self.st(*k)['state'] for k in d.queue], ['queued'] * 3)
        self.packs.jobs['de'].update(progress=0.4)
        self.assertEqual((self.st('comm', 'de')['state'], self.st('comm', 'de')['frac']), ('busy', 0.4))
        self.assertEqual(d.current()[2:], (0.4, 3))
        self.packs.jobs['de'].update(progress=0.1, step='unpack')
        self.assertIn('Unpacking 10%', self.st('comm', 'de')['words'], 'not "100 %" for minutes')
        self.packs.jobs.pop('de')
        self.packs.here['de'] = 'new'
        d.step()
        self.assertEqual(d.now, ('item', 'london'))
        self.assertEqual(self.st('item', 'london')['frac'], 0.25)
        self.a._community_busy.clear()
        self.a.st['london'] = 'installed'
        self.assertTrue(d.ended(('item', 'london')), 'ours: no window for it')
        d.step()
        self.assertEqual((d.now, self.st('livery', '5')['frac']), (('livery', '5'), 0.5))
        self.a._livery_busy = {}
        d.step()
        self.assertEqual(self.a.licences.batch, {'lic': 'rookie', 'drive': False}, 'the game left closed')
        self.a.licences.batch = {'lic': 'rookie', 'done': True}
        d.step()
        self.assertFalse(d.active())
        self.assertIsNone(d.current())

    def test_a_row_says_which_version_is_here(self):
        """Issue #239: the installed one, and the new one beside it."""
        self.a.st, self.a._community_game = {'london': 'installed', 'lousa': 'update'}, 'G'
        self.a._community_man['lousa'] = {'version': '1.1', 'zip': {'size': 5_000_000}}
        self.a._list_missing = lambda it: None
        with mock.patch.object(community, 'record', return_value={'london': {'version': '2'}, 'lousa': {'version': '1.0'}}), \
                mock.patch('acr_daily.tcstage.of_item', return_value={}):
            self.assertEqual(self.st('item', 'london')['words'], 'Installed  ·  version 2')
            self.assertTrue(self.st('item', 'lousa')['words'].endswith('  ·  version 1.0 → 1.1'))
        with mock.patch.object(community, 'record', return_value={}), mock.patch('acr_daily.tcstage.of_item', return_value={}):
            self.assertEqual(self.st('item', 'london')['words'], 'Installed')       # (put in by hand: nobody knows)

    def test_all_liveries_in_one_list(self):
        """Issue #239: the newest of every car, without picking one."""
        p = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        xs = [{'id': i, 'title': 'L%d' % i, 'carName': c, 'published': w} for i, c, w in ((1, 'Stratos', 5), (2, '037', 9), (3, 'Stratos', 7))]
        p.app, p.tab, p.car, p.sort, p.find, p.upto, p.rank = NS(liveries_data={'liveries': xs}), 'liv', '', 'top', '', 30, {}
        p.L, p.entry, p.draw, p._rating = NS(), mock.Mock(), lambda: None, lambda k: {}
        self.assertEqual([k[0] for k in p.keys()[0]], ['car', 'car'])
        p.pick_car(downloads.EVERY)
        self.assertEqual((p.sort, [k[1] for k in p.keys()[0]]), ('new', ['2', '3', '1']))
        p.pick_car('Stratos')
        self.assertEqual([k[1] for k in p.keys()[0]], ['3', '1'])

    def test_a_tracks_row_links_its_makers_own_page(self):
        # (vbrdjgreg's Giraglia, 25 Dec 2026: "Put credits and link to overtake page")
        page = downloads.DownloadsPage.__new__(downloads.DownloadsPage)
        page.d = mock.Mock()
        url = 'https://www.overtake.gg/threads/x/'
        for sup, want in (({'name': 'overtake.gg', 'url': url}, ('overtake.gg', url)), ('https://youtube.com/@x', ('YouTube', 'https://youtube.com/@x')),
                          ({'name': 'x', 'url': 'file:///C:/x.exe'}, ('', '')), (None, ('', ''))):
            page.d.item.return_value = {'id': 'x', 'support': sup}
            self.assertEqual(page._page(('item', 'x')), want)
        self.assertEqual(page._page(('school', '')), ('', ''))

    def test_waiting_for_the_player_lets_the_next_go(self):
        d = self.d
        d.press(('item', 'london'))
        d.press(('comm', 'fr'))
        self.a._community_busy.clear()
        self.a._community_pending['london'] = {'path': 'x'}               # (downloaded, the game runs)
        d.step()
        self.assertEqual((d.waiting, d.now), ([('item', 'london')], ('comm', 'fr')))
        self.assertEqual(self.st('item', 'london')['state'], 'waiting')
        self.a._community_pending.clear()
        self.assertTrue(d.ended(('item', 'london'), community.CommunityError('running')), 'still ours')
        self.assertEqual(self.st('item', 'london')['state'], 'failed')
        d.press(('lic', 'rookie'))
        d.stop(('comm', 'fr'))
        d.step()
        self.a.licences.batch['waiting'] = True                           # (the stages made, the game still open)
        d.press(('comm', 'fr'))
        d.press(('lic', 'rookie'))
        d.step()
        self.assertEqual(d.now, ('comm', 'fr'))
        self.assertEqual(self.st('lic', 'rookie')['state'], 'waiting')

    def test_a_failure_is_on_its_row_until_tried_again(self):
        d = self.d
        d.press(('item', 'london'))
        self.a._community_busy.clear()
        self.a._community_done(self.a._items('tracks')[0], community.CommunityError('files', 'disk full'))
        d.step()
        s = self.st('item', 'london')
        self.assertEqual((s['state'], s['button']), ('failed', 'TRY AGAIN'))
        self.assertIn('disk full', s['words'])
        from tkinter import messagebox
        messagebox.showwarning.assert_not_called()
        d.press(('item', 'london'))
        self.assertEqual(self.st('item', 'london')['state'], 'busy')
        # one started elsewhere (the in-game page): its own window, as before
        self.assertFalse(d.ended(('item', 'lousa'), community.CommunityError('files', 'x')))

    def test_cancel_one_and_stop_all(self):
        d = self.d
        for i in ('7', '8', '9'):
            d.press(('livery', i))
        d.stop(('livery', '9'))
        self.assertEqual(d.queue, [('livery', '8')])
        ev = mock.Mock()
        self.a._livery_cancel = {7: ev}
        d.stop_all()
        ev.set.assert_called_once_with()
        self.assertEqual(d.queue, [])

    def test_what_can_be_pressed(self):
        self.assertEqual(self.st('comm', 'en')['words'].split('  ')[0], 'IN USE')
        self.assertIsNone(self.st('comm', 'en')['button'])
        self.assertEqual(self.st('item', 'lousa')['button'], 'UPDATE')
        self.assertIsNone(self.st('lic', 'club')['button'], 'not open yet')
        self.assertEqual(self.st('lic', 'rookie')['button'], 'BUILD')
        self.packs.here['de'] = 'new'
        self.d.press(('comm', 'de'))
        self.assertEqual(self.a.s['commentary']['lang'], 'de', 'USE, at once')
        with mock.patch.object(self.a, 'livery_page') as page:
            self.d.press(('livery', '3'))
            page.assert_called_once()
        self.assertFalse(self.d.active())
        self.packs.here['en'] = 'old'
        self.assertEqual(self.d.updates(), 2, 'English and Lousa')

    def test_how_long_still(self):
        d, k = self.d, ('comm', 'de')
        self.assertIsNone(d.left(k, 0.0, 100))
        self.assertIsNone(d.left(k, 0.1, 105), 'too soon')
        self.assertAlmostEqual(d.left(k, 0.2, 120), 80)
        self.assertIsNone(d.left(k, 0.01, 121), 'another step: from its start')


class Unpacking(unittest.TestCase):
    def test_a_packs_files_one_by_one(self):
        import hashlib
        import io
        import tempfile
        import zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            z.writestr('bank.json', '{}')
            for i in range(200):
                z.writestr('a/%d.ogg' % i, 'x')
        raw = b.getvalue()
        entry = {'file': 'x.zip', 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'version': 'v1'}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(commentator, 'pack_root', return_value=t):
            far = []
            commentator.fetch_pack('de', entry, opener=lambda u: io.BytesIO(raw), unpacking=far.append)
            self.assertEqual(len(os.listdir(os.path.join(t, 'de', 'a'))), 200)
            self.assertEqual(far, sorted(far))
            self.assertGreater(len(far), 2)
            n = [0]

            def stop():
                n[0] += 1
                return n[0] > 3
            with self.assertRaises(commentator.Cancelled):
                commentator.fetch_pack('fr', entry, opener=lambda u: io.BytesIO(raw), cancel=stop)
            self.assertEqual(sorted(os.listdir(t)), ['de'], 'nothing half there')


if __name__ == '__main__':
    unittest.main()


class CardWidth(unittest.TestCase):
    """#155 (nemethr, 18 Dec 2026): DOWNLOADS › LIVERIES, the cards in the queue (a bar and CANCEL on them) grew to
    about 380 px and pushed the next one out of the window: a progress bar is a canvas, which asks for Tk's default
    width unless told."""

    def test_a_bar_asks_for_no_width_of_its_own(self):
        import tkinter as tk
        from acr_daily.launcher import Bar
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        try:
            root.withdraw()
            card = tk.Frame(root)
            tk.Label(card, text='x', width=20).pack()
            card.update_idletasks()
            before = card.winfo_reqwidth()
            Bar(card, h=6).pack(fill='x', side='bottom')
            card.update_idletasks()
            self.assertEqual(card.winfo_reqwidth(), before, 'the card as wide as before its bar')
        finally:
            root.destroy()
