"""The photos behind the cards (photos.py) and the icons (icons.py): each photo credited and on disk, cut to the size
asked; each icon drawn at each size; an event's figures beside its card (leagueui.event_figures)."""
import io
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acr_daily import icons, leagueui, photos  # noqa: E402
from test_app import tk_root  # noqa: E402

PARTS = ('dailies', 'tt', 'leagues', 'h2h', 'cups', 'community', 'london')     # (london: ACR DAILY London's card)
# (WRC Generations' stages on the COMMUNITY page: their country's, 19 Nov 2026; Greece and Sweden use the rallies')
PARTS += ('spain', 'corsica', 'italy', 'kenya', 'mexico', 'germany', 'portugal')
PARTS += ('replay', 'codriver')          # (26 Nov 2026: the REPLAY tile, a TV helicopter over the car; the CODRIVER
                                         # tile, a driver and his co-driver)
# (Oxmod's Thierache stages: in-game screenshots of his stages, credited to him, 25 Nov 2026)
SCREENSHOTS = ('thierache', 'chemin-erables')
PARTS += SCREENSHOTS
# (the overtake.gg stages' banners: in-game screenshots of each from its start, credited to whose stage it is, its page
# linked, 14 Dec 2026)
OVERTAKE_SHOTS = {'neyte-frencq-widehem': "Neyte's", 'neyte-bernieulles-rollez': "Neyte's",
                  'neyte-camiers-longvilliers': "Neyte's", 'neyte-rallye-du-touquet': "Neyte's",
                  'neyte-camiers-longvilliers-2': "Neyte's", 'neyte-bernieulles-rollez-2': "Neyte's",
                  'neyte-verlincthun-halinghen': "Neyte's", 'neyte-verchocq-ergny': "Neyte's", 'seby31-crequy': "Seby31's", 'janvi-demo': "JAnVi Sim Tech's"}
PARTS += tuple(OVERTAKE_SHOTS)
# (Fafe, Ouninpohja and Laukaa: in-game screenshots, credited to whose stage it is, the maker's own page linked, 22 Dec 2026)
MAKER_SHOTS = {'balti-fafe': ('Balti Racing', 'https://www.patreon.com/cw/BaltiRacingTracks'),
               'balti-ouninpohja': ('Balti Racing', 'https://www.patreon.com/cw/BaltiRacingTracks'),
               'lari-laukaa': ('Lari Hoppula', 'https://acr.lari.dev/'),
               'acrp-goworow': ('Marcin Steblej', 'https://mega.nz/file/eWJFDYwI#kmYHmA6vlVfhnWMUeGrE8Xg2aEcZV7Mc1o56pn7cRPM'),
               'acrp-goworow-gravel': ('Marcin Steblej', 'https://mega.nz/file/Ha4w3QiY#oafAWpArptKqglilvwuiZXzKc7lr3EkrCV3k6v60Vmk'),
               'acrp-goworow-snow': ('Marcin Steblej', 'https://mega.nz/file/yOoDGZ4K#l-y711PPtAKV50FcDKVta5oUiI3KLTOW9XTtpxDAgwI'),
               'acrp-jaszkowa': ('Marcin Steblej', 'https://mega.nz/file/uaohVQwJ#4jydgrGb1sed2VfthU6tHqUMxV_xHrCJRPt3dnVDHp0'),
               'acrp-spalona': ('Marcin Steblej', 'https://mega.nz/file/jCZUSJzB#cCuduT3xBXamWZSdBbZuTwpaF1fQfA_KiUGJZXMnqgc'),
               'acrp-spalona-1983': ('Marcin Steblej', 'https://mega.nz/file/TK5lwb7Q#bDdpE74zMjHXTT0ihf1vZ5OwFN0XA3xpMv3_k0ePTMc'),
               'contour-el-habal': ('generaljudas', 'https://generaljudas.github.io/contour-track-painter/'),
               'contour-panuco': ('generaljudas', 'https://generaljudas.github.io/contour-track-painter/'),
               'contour-kuri-bush': ('generaljudas', 'https://generaljudas.github.io/contour-track-painter/'),
               'contour-free-draw-hairpin': ('generaljudas', 'https://generaljudas.github.io/contour-track-painter/'),
               'pf-fafe': ('PF track creator', 'https://www.youtube.com/@PF_track_creator'),
               'vbrdjgreg-giraglia': ('vbrdjgreg', 'https://www.overtake.gg/threads/giraglia-2006-macinaggio-centuri-corsica.303728/'),
               'x7r1-puma-rally1': ('X7R1', 'https://www.patreon.com/X7R1/posts/ford-puma-rally1-179073256')}
PARTS += tuple(MAKER_SHOTS)
STAGE_PICTURES = ('acrp-goworow-gravel', 'contour-kuri-bush', 'contour-free-draw-hairpin', 'pf-fafe', 'vbrdjgreg-giraglia')   # (the stage file's own)
PARTS += ('danielgonzalez-focus-wrc06',)   # (the real car, from Commons: Daniel González's Ford Focus RS WRC 06, 27 Dec 2026)
PARTS += ('jjsimlab-evo8',)             # (JJ SimLab's car, shot in the game, 17 Dec 2026)
PARTS += ('school-uzu',)                # (the school's own menu backdrop, from uzu's package: PRACTICE > SCHOOL, 17 Dec 2026)
PARTS += ('practice-l',)                # (PRACTICE's tile: a driving school's Polo with its L plates, CC0, 18 Dec 2026)
PARTS += ('remix',)                     # (CAREER's, when a page has none of its own: ig_careerpages.py)
# (CAREER's art, drawn for ACR DAILY: tools/career_art/render-tiles.cjs, 13 Dec 2026)
PARTS += ('career-ladder', 'career-pro', 'career-licence', 'career-banner')
PARTS += ('story',)                     # (STORY's tile: its cover set, shot in the game, 27 Dec 2026)
RALLIES = ('Monte Carlo', 'Greece', 'Alsace', 'Wales', 'Livigno')
FREE = ('CC0 1.0', 'CC BY 2.0', 'CC BY 3.0', 'CC BY 4.0', 'Public domain')
SHARE_ALIKE = {'community': 'CC BY-SA',   # (the photos under share-alike: COMMUNITY's and REPLAY's (26 Nov 2026, cropped,
               'replay': 'CC BY-SA 4.0'}  # the TV helicopter moved into the frame); CREDITS.md says each copy of ours is
                                         # shared under the same licence)
DAY, HOUR = 86400000, 3600000


class Photos(unittest.TestCase):
    def test_each_part_and_rally_has_a_credited_photo(self):
        m = photos.meta()
        # (CAREER's own, 17 Dec 2026: ig_careerpages names them; a share-alike one's copy says so in CREDITS.md)
        from acr_daily import ig_careerpages as cp
        known = PARTS + tuple(photos.for_rally(r) for r in RALLIES)
        career = {k for group in (cp.RALLY_PHOTOS, cp.PAGE_PHOTOS, cp.SIDE_PHOTOS) for keys in group.values() for k in keys} - set(known)
        with open(os.path.join(photos.DIR, 'CREDITS.md'), encoding='utf-8') as f:
            credit = {ln.split('`')[1]: ln for ln in f if ln.startswith('- `')}
        self.assertEqual(sorted(m), sorted(set(known) | career))
        for key, p in m.items():
            self.assertTrue(os.path.isfile(os.path.join(photos.DIR, p['file'])), key)
            # (nothing non-free, no share-alike but the one named: from Wikimedia Commons, or a render of ours)
            if key in SCREENSHOTS:
                self.assertEqual(p['licence'], 'In-game screenshot', key)
                self.assertTrue('Oxmod' in p['author'] and p['url'] == 'https://www.patreon.com/cw/oxmod', key)
                continue
            if key == 'story':                   # (the story's own set in the game)
                self.assertEqual(p['licence'], 'In-game screenshot', key)
                continue
            if key in OVERTAKE_SHOTS:
                self.assertEqual(p['licence'], 'In-game screenshot', key)
                self.assertIn(OVERTAKE_SHOTS[key], p['author'])
                self.assertTrue(p['url'].startswith('https://www.overtake.gg/downloads/'), key)
                continue
            if key in MAKER_SHOTS:
                # (Goworów Gravel's: the stage file's own picture, until it is shot in the game)
                self.assertEqual((p['licence'], p['url']), ('Stage picture' if key in STAGE_PICTURES else 'In-game screenshot', MAKER_SHOTS[key][1]))
                self.assertIn(MAKER_SHOTS[key][0] + "'s", p['author'])
                continue
            if key == 'school-uzu':              # (no public page yet: its package is shared by link only)
                self.assertEqual(p['licence'], 'In-game screenshot')
                self.assertIn('Uzu Rally Lab', p['author'])
                continue
            if key == 'jjsimlab-evo8':
                self.assertEqual((p['licence'], p['url']), ('In-game screenshot', 'https://github.com/JJSimLab/Mitsubishi-Evo-VIII-ACR'))
                self.assertIn('JJ SimLab', p['author'])
                continue
            if key in career:
                self.assertRegex(p['licence'], r'^(CC BY(-SA)? [234]\.0( de)?|CC0.*)$', key)
                self.assertEqual('SA' in p['licence'], 'this copy under the same licence' in credit[p['file']], key)
                self.assertTrue(p['author'] and p['author'] in credit[p['file']] and p['url'].startswith('https://commons.wikimedia.org/'), key)
                continue
            self.assertIn(p['licence'], FREE + ((SHARE_ALIKE[key],) if key in SHARE_ALIKE else ()), key)
            self.assertTrue(p['author'] and p['title'] and p['url'].startswith(
                ('https://commons.wikimedia.org/', 'https://github.com/khanhonthetrack/')), key)
        self.assertEqual(len(photos.credits()), len(m))
        self.assertEqual((photos.for_rally('Monte Carlo'), photos.for_rally('Nowhere'), photos.for_rally(None)),
                         ('monte-carlo', None, None))
        # (an event across several places: its first place's photo, the preseason's "Sweden · Alsace · Greece")
        self.assertEqual(photos.for_rally('Sweden · Alsace · Greece'), 'sweden-3')
        self.assertEqual(photos.for_rally('Sweden'), 'sweden-3', 'Sweden\'s photos are numbered')
        self.assertEqual(photos.for_rally('Monte Carlo · Wales'), 'monte-carlo')

    def test_every_community_stage_and_place_has_a_photo(self):
        # (the server's catalogue: each item's stages and its place, as the game names it and as events do)
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'server', 'src',
                               'community.js'), encoding='utf-8') as f:
            js = f.read()
        import re
        ids = set(re.findall(r"stageId: '(\w+)'", js)) - {'SandoChlBioFull', 'SandoChlBioRevFull'}      # (off the list)
        ids |= {i + 'FullForward' for i in re.findall(r"level: '(\w+)'", js)}                            # (Contour's)
        self.assertGreater(len(ids), 8)
        for i in ids:
            self.assertIn(photos.for_stage(i), photos.meta(), i)
        for place in ('Finland', 'Portugal', 'Costa Brava', 'Costa Brava Rally', 'Thiérache', "Côte d'Opale", 'Côte d’Opale',
                      'Rallye du Touquet', 'JAnVi Stages', 'London', 'World: Finland', 'World: Portugal', 'Poland',
                      'Contour Stages', 'Portugal - PEC de Fafe', 'Giraglia 2006'):
            self.assertIsNotNone(photos.for_rally(place), place)
        # (its own before its place's: two sets in Finland; another stage: its rally's)
        self.assertEqual(photos.for_stage({'stageId': 'RsgLaukaa01R2Forward', 'rally': 'Finland'}), 'lari-laukaa')
        self.assertEqual(photos.for_stage('AcrXsVp53xa7835a88FullForward'), 'acrp-spalona')
        self.assertEqual(photos.for_stage('AcrXsPtFafeFullForward'), 'pf-fafe')
        self.assertEqual(photos.for_stage('AcrMgGiragliaSS1FullForward'), 'vbrdjgreg-giraglia')
        self.assertEqual(photos.for_stage('AcrXsPtLousaFullForward'), 'portugal')
        self.assertEqual(photos.for_stage('ContourLidar50fc9107d53dFullForward'), 'contour-panuco')
        self.assertEqual(photos.for_stage('AcrXsLf27xd53532deFullForward'), 'acrp-goworow-gravel')
        self.assertEqual(photos.for_stage('AcrXsSx31x31acf99cFullForward'), 'acrp-goworow-snow')
        self.assertEqual(photos.for_stage({'stageId': 'RSOuninpohjaFadeCut1Forward', 'rally': 'Finland'}), 'balti-ouninpohja')
        self.assertEqual(photos.for_stage({'stageId': 'WalesS4HafrenSouthFullForward', 'rally': 'Wales'}), 'wales')
        self.assertEqual((photos.for_stage({}), photos.for_stage(None)), (None, None))

    @unittest.skipIf(photos.Image is None, 'Pillow (with ImageTk) not installed')
    def test_cut_to_the_cards_size(self):
        img = photos.compose('wales', 300, 120, active=True, road=[10, 10, 100, 50, 200, 30])
        self.assertEqual(img.size, (300, 120))
        self.assertGreater(img.getpixel((5, 60))[0], img.getpixel((5, 60))[2])    # (red from the left while on screen)
        self.assertIsNone(photos.compose('nowhere', 300, 120))
        root = tk_root()
        self.addCleanup(root.destroy)
        a = photos.card(root, 'wales', 200, 100)
        self.assertIs(photos.card(root, 'wales', 200, 100), a)              # (made once for each size)
        self.assertEqual((a.width(), a.height()), (200, 100))


@unittest.skipIf(photos.Image is None, 'Pillow (with ImageTk) not installed')
class Banners(unittest.TestCase):
    """A league's or a cup's banner, from the website: fetched once, its key good for the cards once here."""

    def png(self, w=300, h=100):
        b = io.BytesIO()
        photos.Image.new('RGB', (w, h), (10, 120, 200)).save(b, 'PNG')
        return b.getvalue()

    def setUp(self):
        p = mock.patch('acr_daily.photos.threading.Thread', side_effect=lambda target, daemon: mock.Mock(start=target))
        p.start()
        self.addCleanup(p.stop)

    def test_fetched_once_then_a_card_and_a_thumbnail(self):
        url = 'https://x.example/l/abcd1234/banner?v=%d' % id(self)
        then = mock.Mock()
        with mock.patch('acr_daily.photos.urllib.request.urlopen', return_value=io.BytesIO(self.png())) as get:
            with mock.patch('acr_daily.photos._busy', {'url:' + url}):
                self.assertIsNone(photos.fetch(url, then))          # (on its way: not asked for twice)
            get.assert_not_called()
            key = photos.fetch(url, then)                           # (here at once: the thread stood in for)
        self.assertEqual(get.call_args.args[0].full_url, url)
        then.assert_called_once_with()
        self.assertEqual((key, photos.fetch(url)), (None, 'url:' + url))
        from acr_daily.app import App
        a = App.__new__(App)
        a.api = mock.Mock(configured=True, base='https://x.example')
        self.assertEqual(a._event_photo({'rally': 'Wales', 'leagueBanner': url[len('https://x.example'):]}), {'banner': 'url:' + url})
        self.assertTrue(photos.has('url:' + url))
        self.assertEqual(photos.compose('url:' + url, 200, 90).size, (200, 90))
        root = tk_root()
        self.addCleanup(root.destroy)
        self.assertEqual((photos.thumb(root, 'url:' + url, 132, 44).width(), photos.thumb(root, 'url:' + url, 132, 44).height()), (132, 44))

    def test_none_to_be_had_the_rallys_photo_stays(self):
        url = 'https://x.example/l/gone0000/banner?v=%d' % id(self)
        with mock.patch('acr_daily.photos.urllib.request.urlopen', side_effect=OSError('404')) as get:
            self.assertIsNone(photos.fetch(url))
            self.assertIsNone(photos.fetch(url))                    # (not asked for again)
        get.assert_called_once()
        self.assertFalse(photos.has('url:' + url))
        from acr_daily.app import App
        a = App.__new__(App)
        a.api = mock.Mock(configured=True, base='https://x.example')
        self.assertEqual(a._event_photo({'rally': 'Wales', 'leagueBanner': '/l/gone0000/banner?v=%d' % id(self)}), {'photo': 'wales'})
        self.assertEqual(a._event_photo({'rally': 'Wales'}), {'photo': 'wales'})


class Icons(unittest.TestCase):
    NAMES = ('home', 'inbox', 'shop', 'settings', 'help', 'quit', 'discord', 'user')

    def test_each_icon_drawn_at_each_size(self):
        for name in self.NAMES:
            for px in icons.SIZES:
                self.assertTrue(os.path.isfile(os.path.join(icons.DIR, '%s-%d.png' % (name, px))), (name, px))
        self.assertEqual((icons.drawn_size(18), icons.drawn_size(20), icons.drawn_size(500)), (18, 27, 96))

    def test_a_tk_image_in_the_colour_asked(self):
        root = tk_root()
        self.addCleanup(root.destroy)
        img = icons.get(root, 'settings', 18)                    # (white: without Pillow too)
        self.assertIsNotNone(img)
        self.assertIs(icons.get(root, 'settings', 18), img)
        if icons.Image is not None:
            self.assertIsNotNone(icons.get(root, 'settings', 18, '#E30613'))


class Figures(unittest.TestCase):
    def ev(self, status, opens=0, closes=0, stages=4):
        return {'status': status, 'opens': opens, 'closes': closes, 'stages': [{}] * stages}

    def test_time_left_and_stages(self):
        f = leagueui.event_figures
        self.assertEqual(f(self.ev('open', closes=3 * DAY + HOUR), 0), [('3', 'DAYS LEFT'), ('4', 'STAGES')])
        self.assertEqual(f(self.ev('open', closes=DAY + 5), 0)[0], ('1', 'DAY LEFT'))
        self.assertEqual(f(self.ev('open', closes=5 * HOUR + 7), 0)[0], ('5', 'HOURS LEFT'))
        self.assertEqual(f(self.ev('open', closes=20 * 60000), 0)[0], ('<1', 'HOUR LEFT'))
        self.assertEqual(f(self.ev('upcoming', opens=2 * DAY + 9), 0)[0], ('2', 'DAYS TO GO'))
        self.assertEqual(f(self.ev('closed', closes=DAY, stages=1), 0), [('1', 'STAGE')])   # (nothing left to count)


if __name__ == '__main__':
    unittest.main()
