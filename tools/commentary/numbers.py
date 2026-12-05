"""The numbers the commentators say times with (the user, 1 Dec 2026: "I also want them to discuss times, by mentioning
times (minutes, seconds, milliseconds, what time it is etc.)"): short clips, one per number word, in each voice, put
together while watching (commentator.say_time): "three minutes, twenty-one point four five six", "two point three
seconds", "it's nine twenty".

    python tools/commentary/numbers.py [lang ...]      writes tools/commentary/<lang>/19_numbers.txt

Each clip is a group of its own, one line: '## nl_<key> | lead | normal' (Davis's), 'nc_<key>' (Sonia's). Keys:
  n<k>   the number k, 0..59, as said alone ("twenty-one"); its digits after the point are n0..n9
  m<k>   k minutes, 1..29 ("three minutes"); a stage's time
  s<k>   k seconds, 0..59, where a language says the word after each ("二十一秒"): Chinese, Japanese
  pt     the decimal point ("point")      sw   "seconds", after a gap's decimals
  h<k>   the hour on the clock, 0..23 ("nine", "neun Uhr", "dziewiąta")
  c<k>   the minutes on the clock, 0..59 ("oh five", "y veinte"); empty: not said (on the hour)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANGS = ('en', 'fr', 'it', 'ja', 'de', 'es', 'pt', 'zh', 'pl', 'hu')


# ---------------------------------------------------------------------- 0..59 in each language
def en(k):
    ones = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen ' \
           'seventeen eighteen nineteen'.split()
    tens = {2: 'twenty', 3: 'thirty', 4: 'forty', 5: 'fifty'}
    return ones[k] if k < 20 else tens[k // 10] + ('-' + ones[k % 10] if k % 10 else '')


def de(k):
    ones = 'null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn ' \
           'siebzehn achtzehn neunzehn'.split()
    tens = {2: 'zwanzig', 3: 'dreißig', 4: 'vierzig', 5: 'fünfzig'}
    if k < 20:
        return ones[k]
    u = k % 10
    return tens[k // 10] if not u else ('ein' if u == 1 else ones[u]) + 'und' + tens[k // 10]


def fr(k):
    ones = 'zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept ' \
           'dix-huit dix-neuf'.split()
    tens = {2: 'vingt', 3: 'trente', 4: 'quarante', 5: 'cinquante'}
    if k < 20:
        return ones[k]
    u = k % 10
    return tens[k // 10] + ('' if not u else ' et un' if u == 1 else '-' + ones[u])


def it(k):
    ones = 'zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici ' \
           'sedici diciassette diciotto diciannove'.split()
    tens = {2: 'venti', 3: 'trenta', 4: 'quaranta', 5: 'cinquanta'}
    if k < 20:
        return ones[k]
    t, u = tens[k // 10], k % 10
    if not u:
        return t
    if u in (1, 8):
        t = t[:-1]
    return t + ('tré' if u == 3 else ones[u])


def es(k):
    ones = 'cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis ' \
           'diecisiete dieciocho diecinueve'.split()
    twenties = 'veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho ' \
               'veintinueve'.split()
    tens = {3: 'treinta', 4: 'cuarenta', 5: 'cincuenta'}
    if k < 20:
        return ones[k]
    if k < 30:
        return twenties[k - 20]
    return tens[k // 10] + (' y ' + ones[k % 10] if k % 10 else '')


def pt(k):
    ones = 'zero um dois três quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezesseis ' \
           'dezessete dezoito dezenove'.split()
    tens = {2: 'vinte', 3: 'trinta', 4: 'quarenta', 5: 'cinquenta'}
    if k < 20:
        return ones[k]
    return tens[k // 10] + (' e ' + ones[k % 10] if k % 10 else '')


def pl(k):
    ones = 'zero jeden dwa trzy cztery pięć sześć siedem osiem dziewięć dziesięć jedenaście dwanaście trzynaście ' \
           'czternaście piętnaście szesnaście siedemnaście osiemnaście dziewiętnaście'.split()
    tens = {2: 'dwadzieścia', 3: 'trzydzieści', 4: 'czterdzieści', 5: 'pięćdziesiąt'}
    if k < 20:
        return ones[k]
    return tens[k // 10] + (' ' + ones[k % 10] if k % 10 else '')


def hu(k):
    ones = 'nulla egy kettő három négy öt hat hét nyolc kilenc'.split()
    if k < 10:
        return ones[k]
    if k == 10:
        return 'tíz'
    if k < 20:
        return 'tizen' + ones[k - 10]
    if k == 20:
        return 'húsz'
    if k < 30:
        return 'huszon' + ones[k - 20]
    tens = {3: 'harminc', 4: 'negyven', 5: 'ötven'}
    return tens[k // 10] + (ones[k % 10] if k % 10 else '')


def cjk(k, zero='零'):
    d = '零一二三四五六七八九'
    if k < 10:
        return zero if k == 0 else d[k]
    t, u = k // 10, k % 10
    return ('' if t == 1 else d[t]) + '十' + (d[u] if u else '')


NUM = {'en': en, 'de': de, 'fr': fr, 'it': it, 'es': es, 'pt': pt, 'pl': pl, 'hu': hu,
       'ja': lambda k: cjk(k, 'ゼロ'), 'zh': cjk}


# ---------------------------------------------------------------------- k minutes
def minutes(lang, k):
    n = NUM[lang](k)
    if lang == 'en':
        return 'one minute' if k == 1 else n + ' minutes'
    if lang == 'de':
        return 'eine Minute' if k == 1 else n + ' Minuten'
    if lang == 'fr':
        return 'une minute' if k == 1 else n + ' minutes'
    if lang == 'it':
        return 'un minuto' if k == 1 else n + ' minuti'
    if lang == 'es':
        return 'un minuto' if k == 1 else 'veintiún minutos' if k == 21 else n + ' minutos'
    if lang == 'pt':
        return 'um minuto' if k == 1 else n + ' minutos'
    if lang == 'pl':
        if k == 1:
            return 'jedna minuta'
        if k == 2:
            return 'dwie minuty'
        if k == 22:
            return 'dwadzieścia dwie minuty'
        u = k % 10
        return n + (' minuty' if u in (2, 3, 4) and not 12 <= k <= 14 else ' minut')
    if lang == 'hu':
        return n.replace('kettő', 'két') + ' perc'
    if lang == 'zh':
        return ('两' if k == 2 else n) + '分'
    if lang == 'ja':
        return n + '分'
    raise KeyError(lang)


# ---------------------------------------------------------------------- the clock
def hour(lang, h):
    """The hour as said on the clock (24 h where the language says it so on air)."""
    h12 = h % 12 or 12
    if lang == 'en':
        return en(h12)
    if lang == 'de':
        return ('ein' if h == 1 else de(h)) + ' Uhr'
    if lang == 'fr':
        return 'minuit' if h == 0 else ('une heure' if h == 1 else fr(h) + (' heures' if h != 21 else 'e heures'))
    if lang == 'it':
        return 'mezzanotte' if h == 0 else "l'una" if h == 1 else 'le ' + it(h)
    if lang == 'es':
        return 'la una' if h12 == 1 else 'las ' + es(h12)
    if lang == 'pt':
        return 'meia-noite' if h == 0 else 'meio-dia' if h == 12 else ('uma' if h12 == 1 else 'duas' if h12 == 2 else pt(h12))
    if lang == 'pl':
        o = ['północ', 'pierwsza', 'druga', 'trzecia', 'czwarta', 'piąta', 'szósta', 'siódma', 'ósma', 'dziewiąta',
             'dziesiąta', 'jedenasta', 'dwunasta', 'trzynasta', 'czternasta', 'piętnasta', 'szesnasta', 'siedemnasta',
             'osiemnasta', 'dziewiętnasta', 'dwudziesta', 'dwudziesta pierwsza', 'dwudziesta druga',
             'dwudziesta trzecia']
        return o[h]
    if lang == 'hu':
        return hu(h).replace('kettő', 'két') + ' óra'
    if lang == 'zh':
        return ('两' if h == 2 else cjk(h)) + '点'
    if lang == 'ja':
        return cjk(h, '零') + '時'
    raise KeyError(lang)


def clock_min(lang, m):
    """The minutes after the hour as said on the clock; '' when nothing is said (on the hour, in most)."""
    if lang == 'en':
        return "o'clock" if m == 0 else ('oh ' + en(m)) if m < 10 else en(m)
    if lang == 'pl':
        return '' if m == 0 else ('zero ' + pl(m)) if m < 10 else pl(m)
    if lang in ('de', 'hu'):
        return '' if m == 0 else NUM[lang](m)
    if lang == 'fr':
        return '' if m == 0 else fr(m)
    if lang == 'it':
        return '' if m == 0 else 'e ' + it(m)
    if lang == 'es':
        return 'en punto' if m == 0 else 'y ' + es(m)
    if lang == 'pt':
        return '' if m == 0 else 'e ' + pt(m)
    if lang == 'zh':
        return '整' if m == 0 else ('零' + cjk(m) if m < 10 else cjk(m)) + '分'
    if lang == 'ja':
        return 'ちょうど' if m == 0 else cjk(m) + '分'
    raise KeyError(lang)


POINT = {'en': 'point', 'de': 'Komma', 'fr': 'virgule', 'it': 'virgola', 'es': 'coma', 'pt': 'vírgula',
         'pl': 'przecinek', 'hu': 'egész', 'zh': '点', 'ja': '点'}
SECONDS = {'en': 'seconds', 'de': 'Sekunden', 'fr': 'secondes', 'it': 'secondi', 'es': 'segundos', 'pt': 'segundos',
           'pl': 'sekundy', 'hu': 'másodperc', 'zh': '秒', 'ja': '秒'}
CJK = ('zh', 'ja')


def en_extra():
    """English's gaps as a commentator says them (the user, 1 Dec 2026: "I want commentators to be able to say numbers
    (e.g. 7:16:8 but also 3 tenths of the leader)"): tn<k> "three tenths", hd<k> "four hundredths", hs "half a
    second", sw1 "second" (one second)."""
    out = [('tn1', 'a tenth')] + [('tn%d' % k, en(k) + ' tenths') for k in range(2, 10)]
    out += [('hd1', 'a hundredth')] + [('hd%d' % k, en(k) + ' hundredths') for k in range(2, 10)]
    out += [('hs', 'half a second'), ('sw1', 'second')]
    # a driver's world rank, rating, races (commentator.number_keys): 60..99, the hundreds, the thousands
    tens = {6: 'sixty', 7: 'seventy', 8: 'eighty', 9: 'ninety'}
    out += [('n%d' % k, tens[k // 10] + ('-' + en(k % 10) if k % 10 else '')) for k in range(60, 100)]
    out += [('hn%d' % k, en(k) + ' hundred') for k in range(1, 10)]
    out += [('th%d' % k, en(k) + ' thousand') for k in range(1, 10)]
    # their country, said (commentator slot COUNTRY): every country in the world ranking on 1 Dec 2026
    out += [('co_' + code.replace('-', '_'), name) for code, name in sorted(COUNTRIES.items())]
    return out


COUNTRIES = {'jp': 'Japan', 'fr': 'France', 'it': 'Italy', 'hu': 'Hungary', 'pl': 'Poland', 'be': 'Belgium',
             'gb': 'Great Britain', 'br': 'Brazil', 'pt': 'Portugal', 'us': 'the United States', 'se': 'Sweden',
             'ee': 'Estonia', 'nz': 'New Zealand', 'fi': 'Finland', 'ca': 'Canada', 'ch': 'Switzerland',
             'nl': 'the Netherlands', 'cz': 'the Czech Republic', 'ru': 'Russia', 'gb-nir': 'Northern Ireland',
             'gb-sct': 'Scotland', 'ar': 'Argentina', 'de': 'Germany', 'at': 'Austria', 'th': 'Thailand',
             'rs': 'Serbia', 'sk': 'Slovakia', 'sg': 'Singapore', 'ro': 'Romania', 'my': 'Malaysia', 'pk': 'Pakistan',
             'mg': 'Madagascar', 'hr': 'Croatia', 'li': 'Liechtenstein', 'kr': 'South Korea', 'jm': 'Jamaica',
             'ir': 'Iran', 'gr': 'Greece', 'ge': 'Georgia', 'gb-eng': 'England', 'es': 'Spain', 'cy': 'Cyprus',
             'cn': 'China', 'cl': 'Chile', 'au': 'Australia', 'al': 'Albania', 'lr': 'Liberia', 'za': 'South Africa',
             'gb-wls': 'Wales', 'ie': 'Ireland', 'dk': 'Denmark', 'no': 'Norway', 'mx': 'Mexico', 'in': 'India',
             'tr': 'Turkey', 'ua': 'Ukraine', 'lt': 'Lithuania', 'lv': 'Latvia', 'si': 'Slovenia', 'bg': 'Bulgaria'}


# ---------------------------------------------------------------------- the other languages' bigger numbers
# (the user, 2 Dec 2026: "Integrate what has been developed inside the game": a driver's world rank, rating and races,
# RANKED TV's entrants, said in every language, as English has since 1 Dec). Keys, put together by commentator.number_keys
# with each language's own rules:
#   n60..n99   the numbers 60..99            hn<k>  k hundred, followed by more   hx<k>  k hundred, alone (fr cents, es cien)
#   th<k>      k thousand, followed by more   tx<k>  k thousand, alone            and    pt 'e' between them
#   z0         zh 零 (a gap in the digits)     nt<k>  zh 一十k after a hundred (215: 二百一十五)
def big(lang, k):
    """60..99 in each language."""
    if lang == 'fr':
        if k < 70:
            return 'soixante' + ('' if k == 60 else ' et un' if k == 61 else '-' + fr(k - 60))
        if k < 80:
            return 'soixante' + (' et onze' if k == 71 else '-' + fr(k - 60))
        if k == 80:
            return 'quatre-vingts'
        return 'quatre-vingt-' + fr(k - 80)
    if lang == 'de':
        tens = {6: 'sechzig', 7: 'siebzig', 8: 'achtzig', 9: 'neunzig'}
        u = k % 10
        return tens[k // 10] if not u else ('ein' if u == 1 else de(u)) + 'und' + tens[k // 10]
    if lang == 'it':
        tens = {6: 'sessanta', 7: 'settanta', 8: 'ottanta', 9: 'novanta'}
        t, u = tens[k // 10], k % 10
        if not u:
            return t
        if u in (1, 8):
            t = t[:-1]
        return t + ('tré' if u == 3 else it(u))
    if lang == 'es':
        tens = {6: 'sesenta', 7: 'setenta', 8: 'ochenta', 9: 'noventa'}
        return tens[k // 10] + (' y ' + es(k % 10) if k % 10 else '')
    if lang == 'pt':
        tens = {6: 'sessenta', 7: 'setenta', 8: 'oitenta', 9: 'noventa'}
        return tens[k // 10] + (' e ' + pt(k % 10) if k % 10 else '')
    if lang == 'pl':
        tens = {6: 'sześćdziesiąt', 7: 'siedemdziesiąt', 8: 'osiemdziesiąt', 9: 'dziewięćdziesiąt'}
        return tens[k // 10] + (' ' + pl(k % 10) if k % 10 else '')
    if lang == 'hu':
        tens = {6: 'hatvan', 7: 'hetven', 8: 'nyolcvan', 9: 'kilencven'}
        return tens[k // 10] + (hu(k % 10) if k % 10 else '')
    if lang in CJK:
        return NUM[lang](k)
    raise KeyError(lang)


HUNDREDS = {
    'fr': ['cent', 'deux cent', 'trois cent', 'quatre cent', 'cinq cent', 'six cent', 'sept cent', 'huit cent', 'neuf cent'],
    'de': ['einhundert', 'zweihundert', 'dreihundert', 'vierhundert', 'fünfhundert', 'sechshundert', 'siebenhundert',
           'achthundert', 'neunhundert'],
    'it': ['cento', 'duecento', 'trecento', 'quattrocento', 'cinquecento', 'seicento', 'settecento', 'ottocento',
           'novecento'],
    'es': ['ciento', 'doscientos', 'trescientos', 'cuatrocientos', 'quinientos', 'seiscientos', 'setecientos',
           'ochocientos', 'novecientos'],
    'pt': ['cento', 'duzentos', 'trezentos', 'quatrocentos', 'quinhentos', 'seiscentos', 'setecentos', 'oitocentos',
           'novecentos'],
    'pl': ['sto', 'dwieście', 'trzysta', 'czterysta', 'pięćset', 'sześćset', 'siedemset', 'osiemset', 'dziewięćset'],
    'hu': ['száz', 'kétszáz', 'háromszáz', 'négyszáz', 'ötszáz', 'hatszáz', 'hétszáz', 'nyolcszáz', 'kilencszáz'],
    'ja': ['百', '二百', '三百', '四百', '五百', '六百', '七百', '八百', '九百'],
    'zh': ['一百', '两百', '三百', '四百', '五百', '六百', '七百', '八百', '九百'],
}
# (alone, where a language says them otherwise: fr "deux cents", es and pt "cien" / "cem")
HUNDREDS_ALONE = {'fr': {k: HUNDREDS['fr'][k - 1] + 's' for k in range(2, 10)}, 'es': {1: 'cien'}, 'pt': {1: 'cem'}}
THOUSANDS = {
    'fr': ['mille'] + ['%s mille' % fr(k) for k in range(2, 10)],
    'de': ['eintausend'] + ['%stausend' % de(k) for k in range(2, 10)],
    'it': ['mille'] + ['%smila' % it(k) for k in range(2, 10)],
    'es': ['mil'] + ['%s mil' % es(k) for k in range(2, 10)],
    'pt': ['mil', 'dois mil'] + ['%s mil' % pt(k) for k in range(3, 10)],
    'pl': ['tysiąc', 'dwa tysiące', 'trzy tysiące', 'cztery tysiące'] + ['%s tysięcy' % pl(k) for k in range(5, 10)],
    'hu': ['ezer'] + ['%sezer' % hu(k).replace('kettő', 'két') for k in range(2, 10)],
    'ja': ['千', '二千', '三千', '四千', '五千', '六千', '七千', '八千', '九千'],
    'zh': ['一千', '两千', '三千', '四千', '五千', '六千', '七千', '八千', '九千'],
}

# every country in the world ranking (COUNTRIES), as each language names it on air
COUNTRY_NAMES = {
    'fr': {'jp': 'le Japon', 'fr': 'la France', 'it': "l'Italie", 'hu': 'la Hongrie', 'pl': 'la Pologne', 'be': 'la Belgique',
           'gb': 'la Grande-Bretagne', 'br': 'le Brésil', 'pt': 'le Portugal', 'us': 'les États-Unis', 'se': 'la Suède',
           'ee': "l'Estonie", 'nz': 'la Nouvelle-Zélande', 'fi': 'la Finlande', 'ca': 'le Canada', 'ch': 'la Suisse',
           'nl': 'les Pays-Bas', 'cz': 'la République tchèque', 'ru': 'la Russie', 'gb-nir': "l'Irlande du Nord",
           'gb-sct': "l'Écosse", 'ar': "l'Argentine", 'de': "l'Allemagne", 'at': "l'Autriche", 'th': 'la Thaïlande',
           'rs': 'la Serbie', 'sk': 'la Slovaquie', 'sg': 'Singapour', 'ro': 'la Roumanie', 'my': 'la Malaisie',
           'pk': 'le Pakistan', 'mg': 'Madagascar', 'hr': 'la Croatie', 'li': 'le Liechtenstein', 'kr': 'la Corée du Sud',
           'jm': 'la Jamaïque', 'ir': "l'Iran", 'gr': 'la Grèce', 'ge': 'la Géorgie', 'gb-eng': "l'Angleterre",
           'es': "l'Espagne", 'cy': 'Chypre', 'cn': 'la Chine', 'cl': 'le Chili', 'au': "l'Australie", 'al': "l'Albanie",
           'lr': 'le Liberia', 'za': "l'Afrique du Sud", 'gb-wls': 'le pays de Galles', 'ie': "l'Irlande",
           'dk': 'le Danemark', 'no': 'la Norvège', 'mx': 'le Mexique', 'in': "l'Inde", 'tr': 'la Turquie',
           'ua': "l'Ukraine", 'lt': 'la Lituanie', 'lv': 'la Lettonie', 'si': 'la Slovénie', 'bg': 'la Bulgarie'},
    'de': {'jp': 'Japan', 'fr': 'Frankreich', 'it': 'Italien', 'hu': 'Ungarn', 'pl': 'Polen', 'be': 'Belgien',
           'gb': 'Großbritannien', 'br': 'Brasilien', 'pt': 'Portugal', 'us': 'den USA', 'se': 'Schweden', 'ee': 'Estland',
           'nz': 'Neuseeland', 'fi': 'Finnland', 'ca': 'Kanada', 'ch': 'der Schweiz', 'nl': 'den Niederlanden',
           'cz': 'Tschechien', 'ru': 'Russland', 'gb-nir': 'Nordirland', 'gb-sct': 'Schottland', 'ar': 'Argentinien',
           'de': 'Deutschland', 'at': 'Österreich', 'th': 'Thailand', 'rs': 'Serbien', 'sk': 'der Slowakei',
           'sg': 'Singapur', 'ro': 'Rumänien', 'my': 'Malaysia', 'pk': 'Pakistan', 'mg': 'Madagaskar', 'hr': 'Kroatien',
           'li': 'Liechtenstein', 'kr': 'Südkorea', 'jm': 'Jamaika', 'ir': 'dem Iran', 'gr': 'Griechenland',
           'ge': 'Georgien', 'gb-eng': 'England', 'es': 'Spanien', 'cy': 'Zypern', 'cn': 'China', 'cl': 'Chile',
           'au': 'Australien', 'al': 'Albanien', 'lr': 'Liberia', 'za': 'Südafrika', 'gb-wls': 'Wales', 'ie': 'Irland',
           'dk': 'Dänemark', 'no': 'Norwegen', 'mx': 'Mexiko', 'in': 'Indien', 'tr': 'der Türkei', 'ua': 'der Ukraine',
           'lt': 'Litauen', 'lv': 'Lettland', 'si': 'Slowenien', 'bg': 'Bulgarien'},
    'it': {'jp': 'il Giappone', 'fr': 'la Francia', 'it': "l'Italia", 'hu': "l'Ungheria", 'pl': 'la Polonia', 'be': 'il Belgio', 'gb': 'la Gran Bretagna', 'br': 'il Brasile', 'pt': 'il Portogallo', 'us': 'gli Stati Uniti', 'se': 'la Svezia', 'ee': "l'Estonia", 'nz': 'la Nuova Zelanda', 'fi': 'la Finlandia', 'ca': 'il Canada', 'ch': 'la Svizzera', 'nl': 'i Paesi Bassi', 'cz': 'la Repubblica Ceca', 'ru': 'la Russia', 'gb-nir': "l'Irlanda del Nord", 'gb-sct': 'la Scozia', 'ar': "l'Argentina", 'de': 'la Germania', 'at': "l'Austria", 'th': 'la Thailandia', 'rs': 'la Serbia', 'sk': 'la Slovacchia', 'sg': 'Singapore', 'ro': 'la Romania', 'my': 'la Malesia', 'pk': 'il Pakistan', 'mg': 'il Madagascar', 'hr': 'la Croazia', 'li': 'il Liechtenstein', 'kr': 'la Corea del Sud', 'jm': 'la Giamaica', 'ir': "l'Iran", 'gr': 'la Grecia', 'ge': 'la Georgia', 'gb-eng': "l'Inghilterra", 'es': 'la Spagna', 'cy': 'Cipro', 'cn': 'la Cina', 'cl': 'il Cile', 'au': "l'Australia", 'al': "l'Albania", 'lr': 'la Liberia', 'za': 'il Sudafrica', 'gb-wls': 'il Galles', 'ie': "l'Irlanda", 'dk': 'la Danimarca', 'no': 'la Norvegia', 'mx': 'il Messico', 'in': "l'India", 'tr': 'la Turchia', 'ua': "l'Ucraina", 'lt': 'la Lituania', 'lv': 'la Lettonia', 'si': 'la Slovenia', 'bg': 'la Bulgaria'},
    'es': {'jp': 'Japón', 'fr': 'Francia', 'it': 'Italia', 'hu': 'Hungría', 'pl': 'Polonia', 'be': 'Bélgica',
           'gb': 'Gran Bretaña', 'br': 'Brasil', 'pt': 'Portugal', 'us': 'Estados Unidos', 'se': 'Suecia', 'ee': 'Estonia',
           'nz': 'Nueva Zelanda', 'fi': 'Finlandia', 'ca': 'Canadá', 'ch': 'Suiza', 'nl': 'los Países Bajos',
           'cz': 'la República Checa', 'ru': 'Rusia', 'gb-nir': 'Irlanda del Norte', 'gb-sct': 'Escocia',
           'ar': 'Argentina', 'de': 'Alemania', 'at': 'Austria', 'th': 'Tailandia', 'rs': 'Serbia', 'sk': 'Eslovaquia',
           'sg': 'Singapur', 'ro': 'Rumanía', 'my': 'Malasia', 'pk': 'Pakistán', 'mg': 'Madagascar', 'hr': 'Croacia',
           'li': 'Liechtenstein', 'kr': 'Corea del Sur', 'jm': 'Jamaica', 'ir': 'Irán', 'gr': 'Grecia', 'ge': 'Georgia',
           'gb-eng': 'Inglaterra', 'es': 'España', 'cy': 'Chipre', 'cn': 'China', 'cl': 'Chile', 'au': 'Australia',
           'al': 'Albania', 'lr': 'Liberia', 'za': 'Sudáfrica', 'gb-wls': 'Gales', 'ie': 'Irlanda', 'dk': 'Dinamarca',
           'no': 'Noruega', 'mx': 'México', 'in': 'India', 'tr': 'Turquía', 'ua': 'Ucrania', 'lt': 'Lituania',
           'lv': 'Letonia', 'si': 'Eslovenia', 'bg': 'Bulgaria'},
    'pt': {'jp': 'o Japão', 'fr': 'a França', 'it': 'a Itália', 'hu': 'a Hungria', 'pl': 'a Polônia', 'be': 'a Bélgica', 'gb': 'a Grã-Bretanha', 'br': 'o Brasil', 'pt': 'Portugal', 'us': 'os Estados Unidos', 'se': 'a Suécia', 'ee': 'a Estônia', 'nz': 'a Nova Zelândia', 'fi': 'a Finlândia', 'ca': 'o Canadá', 'ch': 'a Suíça', 'nl': 'a Holanda', 'cz': 'a República Tcheca', 'ru': 'a Rússia', 'gb-nir': 'a Irlanda do Norte', 'gb-sct': 'a Escócia', 'ar': 'a Argentina', 'de': 'a Alemanha', 'at': 'a Áustria', 'th': 'a Tailândia', 'rs': 'a Sérvia', 'sk': 'a Eslováquia', 'sg': 'Singapura', 'ro': 'a Romênia', 'my': 'a Malásia', 'pk': 'o Paquistão', 'mg': 'Madagascar', 'hr': 'a Croácia', 'li': 'Liechtenstein', 'kr': 'a Coreia do Sul', 'jm': 'a Jamaica', 'ir': 'o Irã', 'gr': 'a Grécia', 'ge': 'a Geórgia', 'gb-eng': 'a Inglaterra', 'es': 'a Espanha', 'cy': 'Chipre', 'cn': 'a China', 'cl': 'o Chile', 'au': 'a Austrália', 'al': 'a Albânia', 'lr': 'a Libéria', 'za': 'a África do Sul', 'gb-wls': 'o País de Gales', 'ie': 'a Irlanda', 'dk': 'a Dinamarca', 'no': 'a Noruega', 'mx': 'o México', 'in': 'a Índia', 'tr': 'a Turquia', 'ua': 'a Ucrânia', 'lt': 'a Lituânia', 'lv': 'a Letônia', 'si': 'a Eslovênia', 'bg': 'a Bulgária'},
    'pl': {'jp': 'Japonia', 'fr': 'Francja', 'it': 'Włochy', 'hu': 'Węgry', 'pl': 'Polska', 'be': 'Belgia',
           'gb': 'Wielka Brytania', 'br': 'Brazylia', 'pt': 'Portugalia', 'us': 'Stany Zjednoczone', 'se': 'Szwecja',
           'ee': 'Estonia', 'nz': 'Nowa Zelandia', 'fi': 'Finlandia', 'ca': 'Kanada', 'ch': 'Szwajcaria', 'nl': 'Holandia',
           'cz': 'Czechy', 'ru': 'Rosja', 'gb-nir': 'Irlandia Północna', 'gb-sct': 'Szkocja', 'ar': 'Argentyna',
           'de': 'Niemcy', 'at': 'Austria', 'th': 'Tajlandia', 'rs': 'Serbia', 'sk': 'Słowacja', 'sg': 'Singapur',
           'ro': 'Rumunia', 'my': 'Malezja', 'pk': 'Pakistan', 'mg': 'Madagaskar', 'hr': 'Chorwacja',
           'li': 'Liechtenstein', 'kr': 'Korea Południowa', 'jm': 'Jamajka', 'ir': 'Iran', 'gr': 'Grecja', 'ge': 'Gruzja',
           'gb-eng': 'Anglia', 'es': 'Hiszpania', 'cy': 'Cypr', 'cn': 'Chiny', 'cl': 'Chile', 'au': 'Australia',
           'al': 'Albania', 'lr': 'Liberia', 'za': 'Republika Południowej Afryki', 'gb-wls': 'Walia', 'ie': 'Irlandia',
           'dk': 'Dania', 'no': 'Norwegia', 'mx': 'Meksyk', 'in': 'Indie', 'tr': 'Turcja', 'ua': 'Ukraina',
           'lt': 'Litwa', 'lv': 'Łotwa', 'si': 'Słowenia', 'bg': 'Bułgaria'},
    'hu': {'jp': 'Japán', 'fr': 'Franciaország', 'it': 'Olaszország', 'hu': 'Magyarország', 'pl': 'Lengyelország',
           'be': 'Belgium', 'gb': 'Nagy-Britannia', 'br': 'Brazília', 'pt': 'Portugália', 'us': 'az Egyesült Államok',
           'se': 'Svédország', 'ee': 'Észtország', 'nz': 'Új-Zéland', 'fi': 'Finnország', 'ca': 'Kanada', 'ch': 'Svájc',
           'nl': 'Hollandia', 'cz': 'Csehország', 'ru': 'Oroszország', 'gb-nir': 'Észak-Írország', 'gb-sct': 'Skócia',
           'ar': 'Argentína', 'de': 'Németország', 'at': 'Ausztria', 'th': 'Thaiföld', 'rs': 'Szerbia',
           'sk': 'Szlovákia', 'sg': 'Szingapúr', 'ro': 'Románia', 'my': 'Malajzia', 'pk': 'Pakisztán',
           'mg': 'Madagaszkár', 'hr': 'Horvátország', 'li': 'Liechtenstein', 'kr': 'Dél-Korea', 'jm': 'Jamaica',
           'ir': 'Irán', 'gr': 'Görögország', 'ge': 'Grúzia', 'gb-eng': 'Anglia', 'es': 'Spanyolország', 'cy': 'Ciprus',
           'cn': 'Kína', 'cl': 'Chile', 'au': 'Ausztrália', 'al': 'Albánia', 'lr': 'Libéria', 'za': 'Dél-Afrika',
           'gb-wls': 'Wales', 'ie': 'Írország', 'dk': 'Dánia', 'no': 'Norvégia', 'mx': 'Mexikó', 'in': 'India',
           'tr': 'Törökország', 'ua': 'Ukrajna', 'lt': 'Litvánia', 'lv': 'Lettország', 'si': 'Szlovénia',
           'bg': 'Bulgária'},
    'ja': {'jp': '日本', 'fr': 'フランス', 'it': 'イタリア', 'hu': 'ハンガリー', 'pl': 'ポーランド', 'be': 'ベルギー',
           'gb': 'イギリス', 'br': 'ブラジル', 'pt': 'ポルトガル', 'us': 'アメリカ', 'se': 'スウェーデン', 'ee': 'エストニア',
           'nz': 'ニュージーランド', 'fi': 'フィンランド', 'ca': 'カナダ', 'ch': 'スイス', 'nl': 'オランダ', 'cz': 'チェコ',
           'ru': 'ロシア', 'gb-nir': '北アイルランド', 'gb-sct': 'スコットランド', 'ar': 'アルゼンチン', 'de': 'ドイツ',
           'at': 'オーストリア', 'th': 'タイ', 'rs': 'セルビア', 'sk': 'スロバキア', 'sg': 'シンガポール', 'ro': 'ルーマニア',
           'my': 'マレーシア', 'pk': 'パキスタン', 'mg': 'マダガスカル', 'hr': 'クロアチア', 'li': 'リヒテンシュタイン',
           'kr': '韓国', 'jm': 'ジャマイカ', 'ir': 'イラン', 'gr': 'ギリシャ', 'ge': 'ジョージア', 'gb-eng': 'イングランド',
           'es': 'スペイン', 'cy': 'キプロス', 'cn': '中国', 'cl': 'チリ', 'au': 'オーストラリア', 'al': 'アルバニア',
           'lr': 'リベリア', 'za': '南アフリカ', 'gb-wls': 'ウェールズ', 'ie': 'アイルランド', 'dk': 'デンマーク',
           'no': 'ノルウェー', 'mx': 'メキシコ', 'in': 'インド', 'tr': 'トルコ', 'ua': 'ウクライナ', 'lt': 'リトアニア',
           'lv': 'ラトビア', 'si': 'スロベニア', 'bg': 'ブルガリア'},
    'zh': {'jp': '日本', 'fr': '法国', 'it': '意大利', 'hu': '匈牙利', 'pl': '波兰', 'be': '比利时', 'gb': '英国', 'br': '巴西',
           'pt': '葡萄牙', 'us': '美国', 'se': '瑞典', 'ee': '爱沙尼亚', 'nz': '新西兰', 'fi': '芬兰', 'ca': '加拿大',
           'ch': '瑞士', 'nl': '荷兰', 'cz': '捷克', 'ru': '俄罗斯', 'gb-nir': '北爱尔兰', 'gb-sct': '苏格兰', 'ar': '阿根廷',
           'de': '德国', 'at': '奥地利', 'th': '泰国', 'rs': '塞尔维亚', 'sk': '斯洛伐克', 'sg': '新加坡', 'ro': '罗马尼亚',
           'my': '马来西亚', 'pk': '巴基斯坦', 'mg': '马达加斯加', 'hr': '克罗地亚', 'li': '列支敦士登', 'kr': '韩国',
           'jm': '牙买加', 'ir': '伊朗', 'gr': '希腊', 'ge': '格鲁吉亚', 'gb-eng': '英格兰', 'es': '西班牙', 'cy': '塞浦路斯',
           'cn': '中国', 'cl': '智利', 'au': '澳大利亚', 'al': '阿尔巴尼亚', 'lr': '利比里亚', 'za': '南非', 'gb-wls': '威尔士',
           'ie': '爱尔兰', 'dk': '丹麦', 'no': '挪威', 'mx': '墨西哥', 'in': '印度', 'tr': '土耳其', 'ua': '乌克兰',
           'lt': '立陶宛', 'lv': '拉脱维亚', 'si': '斯洛文尼亚', 'bg': '保加利亚'},
}


def other_extra(lang):
    """A language's bigger numbers and countries (big, HUNDREDS, THOUSANDS, COUNTRY_NAMES): their keys above."""
    out = [('n%d' % k, big(lang, k)) for k in range(60, 100)]
    out += [('hn%d' % k, HUNDREDS[lang][k - 1]) for k in range(1, 10)]
    out += [('hx%d' % k, HUNDREDS_ALONE.get(lang, {}).get(k, HUNDREDS[lang][k - 1])) for k in range(1, 10)]
    out += [('th%d' % k, THOUSANDS[lang][k - 1]) for k in range(1, 10)]
    if lang == 'pt':
        out.append(('and', 'e'))
    if lang == 'zh':
        out += [('z0', '零')] + [('nt%d' % k, '一' + cjk(k)) for k in range(10, 20)]
    out += [('co_' + code.replace('-', '_'), COUNTRY_NAMES[lang][code]) for code in sorted(COUNTRIES)]
    return out


# ---------------------------------------------------------------------- times and gaps said as whole phrases
# (the user, 5 Dec 2026: "saying the times should be natural and fast ... '5 przecinek 20 dwukropek 322' sucks ... 'pięć
# dwadzieścia i 322 tysięczne'"): every language but English says a time in at most two clips, each a phrase recorded
# whole, never a word at a time:
#   ts<m>_<s>  the minutes and seconds, 1..TS_MAX_MIN minutes   "pięć dwadzieścia", "cinq minutes vingt", "五分二十秒"
#   tt<d>      the tenths after them, 1..9                      "i trzy dziesiąte", "Komma drei", "e tre decimi"
#   tq<k>      the thousandths after them, 1..999 (the lead's)   "i trzysta dwadzieścia dwie tysięczne"
#   gh<d>      a gap of d hundredths, 1..9                      "cztery setne", "vier Hundertstel"
#   gt<d>      a gap of d tenths, 1..9                          "trzy dziesiąte", "trois dixièmes"
#   gs<s>_<d>  a gap of s.d seconds, 1..9 s                     "dwie i trzy dziesiąte sekundy", "półtorej sekundy"
#   gs<s>      a gap of s whole seconds, 1..59                  "dwadzieścia cztery sekundy"
# (commentator.time_keys / gap_keys; a key not recorded: the old way, word by word)
TS_MAX_MIN = 15
SAY_LANGS = ('pl', 'hu', 'de', 'fr', 'it', 'es', 'pt', 'ja', 'zh')


def pl_card(k, fem=False):
    """0..999 in Polish (fem: 'jedna', 'dwie' as with a feminine noun: tysięczna, sekunda)."""
    h, r = divmod(k, 100)
    out = [HUNDREDS['pl'][h - 1]] if h else []
    if r or not out:
        w = pl(r) if r < 60 else big('pl', r)
        if fem:
            if r == 1 and not h:
                w = 'jedna'
            elif r % 10 == 2 and r != 12:
                w = w[:-3] + 'dwie' if w.endswith('dwa') else w
        out.append(w)
    return ' '.join(out)


def pl_form(k, one, few, many):
    """Polish noun form after k: one (1), few (2-4, 22-24... not 12-14), many."""
    if k == 1:
        return one
    if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14):
        return few
    return many


def hu_card(k):
    h, r = divmod(k, 100)
    out = HUNDREDS['hu'][h - 1] if h else ''
    if r:
        out += hu(r) if r < 60 else big('hu', r)
    return out or 'nulla'


def fr_card(k):
    h, r = divmod(k, 100)
    rw = (fr(r) if r < 60 else big('fr', r)) if r else ''
    if not h:
        return rw or 'zéro'
    hw = HUNDREDS['fr'][h - 1]
    if not r:
        return HUNDREDS_ALONE['fr'].get(h, hw)
    return hw + ' ' + rw


def it_card(k):
    h, r = divmod(k, 100)
    rw = (it(r) if r < 60 else big('it', r)) if r else ''
    if not h:
        return rw or 'zero'
    hw = HUNDREDS['it'][h - 1]
    if rw.startswith('o'):                # (centottanta, trecentotto)
        hw = hw[:-1]
    return hw + rw


def es_card(k, fem=False):
    h, r = divmod(k, 100)
    rw = (es(r) if r < 60 else big('es', r)) if r else ''
    if fem and rw:
        rw = re.sub(r'(^|\s)uno$', r'\1una', rw).replace('veintiuno', 'veintiuna')
    if not h:
        return rw or 'cero'
    hw = 'cien' if h == 1 and not r else HUNDREDS['es'][h - 1]
    if fem and h > 1:
        hw = hw[:-2] + 'as'               # (doscientas, quinientas)
    return (hw + ' ' + rw).strip()


def pt_card(k):
    h, r = divmod(k, 100)
    rw = (pt(r) if r < 60 else big('pt', r)) if r else ''
    if not h:
        return rw or 'zero'
    if h == 1 and not r:
        return 'cem'
    hw = HUNDREDS['pt'][h - 1]
    return hw + (' e ' + rw if rw else '')


def de_digits(k):
    return ' '.join(de(int(c)) for c in '%03d' % k).replace('eins', 'eins')


def cjk_digits(lang, k):
    d = '〇一二三四五六七八九' if lang == 'zh' else '〇一二三四五六七八九'
    return ''.join(d[int(c)] for c in '%03d' % k)


def say_time_head(lang, m, s):
    """ts<m>_<s>: the minutes and seconds of a stage's time, as commentators say them."""
    if lang == 'pl':
        if s == 0:
            return minutes('pl', m) + ' równo'
        return '%s %s%s' % ('jeden' if m == 1 else pl(m), 'zero ' if s < 10 else '', pl(s))
    if lang == 'hu':
        mm = hu(m).replace('kettő', 'két')
        if s == 0:
            return 'kerek %s perc' % mm
        return '%s perc %s' % (mm, hu(s)) if s < 10 else '%s %s' % (hu(m), hu(s))
    if lang == 'de':
        if s == 0:
            return 'genau ' + minutes('de', m)
        return '%s %s' % (minutes('de', m), de(s))
    if lang == 'fr':
        mm = re.sub(r'\bun minutes$', 'une minutes', minutes('fr', m))
        if s == 0:
            return mm + ' pile'
        return '%s %s%s' % (mm, 'zéro ' if s < 10 else '', fr(s))
    if lang == 'it':
        if s == 0:
            return minutes('it', m) + ' esatti' if m > 1 else 'un minuto esatto'
        return '%s e %s' % (minutes('it', m), it(s))
    if lang == 'es':
        if s == 0:
            return minutes('es', m) + (' clavados' if m > 1 else ' clavado')
        return '%s %s' % (minutes('es', m), es(s))
    if lang == 'pt':
        if s == 0:
            return minutes('pt', m) + (' cravados' if m > 1 else ' cravado')
        return '%s e %s' % (minutes('pt', m), pt(s))
    if lang == 'ja':
        return '%s分%s' % (cjk(m, '零'), 'ちょうど' if s == 0 else cjk(s, '零') + '秒')
    if lang == 'zh':
        return ('整' if s == 0 else '') + ('两' if m == 2 else cjk(m)) + '分' + ('' if s == 0 else cjk(s) + '秒')
    raise KeyError(lang)


def say_tenths(lang, d):
    """tt<d>: the tenths after the seconds."""
    if lang == 'pl':
        return 'i %s %s' % (pl_card(d, True), pl_form(d, 'dziesiąta', 'dziesiąte', 'dziesiątych'))
    if lang == 'hu':
        return 'egész ' + hu(d)
    if lang == 'de':
        return 'Komma ' + de(d)
    if lang == 'fr':
        return 'et un dixième' if d == 1 else 'et %s dixièmes' % fr(d)
    if lang == 'it':
        return 'e un decimo' if d == 1 else 'e %s decimi' % it(d)
    if lang == 'es':
        return 'y una décima' if d == 1 else 'y %s décimas' % es(d)
    if lang == 'pt':
        return 'e um décimo' if d == 1 else 'e %s décimos' % ('dois' if d == 2 else pt(d))
    if lang in CJK:
        return '〇一二三四五六七八九'[d]
    raise KeyError(lang)


def say_thousandths(lang, k):
    """tq<k>: the thousandths after the seconds, 1..999."""
    if lang == 'pl':
        return 'i %s %s' % (pl_card(k, True), pl_form(k, 'tysięczna', 'tysięczne', 'tysięcznych'))
    if lang == 'hu':
        return 'egész ' + hu_card(k)
    if lang == 'de':
        return 'Komma ' + de_digits(k)
    if lang == 'fr':
        return 'et un millième' if k == 1 else 'et %s millièmes' % fr_card(k)
    if lang == 'it':
        return 'e un millesimo' if k == 1 else 'e %s millesimi' % it_card(k)
    if lang == 'es':
        return 'y una milésima' if k == 1 else 'y %s milésimas' % es_card(k, True)
    if lang == 'pt':
        return 'e um milésimo' if k == 1 else 'e %s milésimos' % pt_card(k)
    if lang in CJK:
        return cjk_digits(lang, k)
    raise KeyError(lang)


def say_gap(lang, s, d=None, hundredths=None):
    """A gap: hundredths (gh), tenths (gt: s 0), seconds and tenths (gs<s>_<d>), whole seconds (gs<s>: d None)."""
    if lang == 'pl':
        if hundredths:
            return '%s %s' % (pl_card(hundredths, True), pl_form(hundredths, 'setna', 'setne', 'setnych'))
        if s == 0:
            return '%s %s' % (pl_card(d, True), pl_form(d, 'dziesiąta', 'dziesiąte', 'dziesiątych'))
        if d:
            if s == 1 and d == 5:
                return 'półtorej sekundy'
            return '%s i %s %s sekundy' % (pl_card(s, True), pl_card(d, True),
                                           pl_form(d, 'dziesiąta', 'dziesiąte', 'dziesiątych'))
        return '%s %s' % (pl_card(s, True), pl_form(s, 'sekunda', 'sekundy', 'sekund'))
    if lang == 'hu':
        two = lambda n: hu(n).replace('kettő', 'két')     # noqa: E731  (before a noun: két)
        if hundredths:
            return two(hundredths) + ' század'
        if s == 0:
            return two(d) + ' tized'
        if d:
            return '%s egész %s tized másodperc' % (two(s), two(d)) if s > 1 or d != 5 else 'másfél másodperc'
        return two(s) + ' másodperc'
    if lang == 'de':
        if hundredths:
            return '%s Hundertstel' % ('ein' if hundredths == 1 else de(hundredths))
        if s == 0:
            return '%s Zehntel' % ('ein' if d == 1 else de(d))
        if d:
            return 'anderthalb Sekunden' if (s, d) == (1, 5) else '%s Komma %s Sekunden' % (de(s), de(d))
        return 'eine Sekunde' if s == 1 else '%s Sekunden' % de(s)
    if lang == 'fr':
        if hundredths:
            return 'un centième' if hundredths == 1 else '%s centièmes' % fr(hundredths)
        if s == 0:
            return 'un dixième' if d == 1 else '%s dixièmes' % fr(d)
        sec = 'une seconde' if s == 1 else '%s secondes' % re.sub(r'\bun$', 'une', fr(s))
        if d:
            return 'une seconde et demie' if (s, d) == (1, 5) else '%s et %s' % (
                sec, 'un dixième' if d == 1 else '%s dixièmes' % fr(d))
        return sec
    if lang == 'it':
        if hundredths:
            return 'un centesimo' if hundredths == 1 else '%s centesimi' % it(hundredths)
        if s == 0:
            return 'un decimo' if d == 1 else '%s decimi' % it(d)
        sec = 'un secondo' if s == 1 else '%s secondi' % it(s)
        if d:
            return 'un secondo e mezzo' if (s, d) == (1, 5) else '%s e %s' % (
                sec, 'un decimo' if d == 1 else '%s decimi' % it(d))
        return sec
    if lang == 'es':
        if hundredths:
            return 'una centésima' if hundredths == 1 else '%s centésimas' % es(hundredths)
        if s == 0:
            return 'una décima' if d == 1 else '%s décimas' % es(d)
        sec = 'un segundo' if s == 1 else '%s segundos' % es(s).replace('veintiuno', 'veintiún')
        if d:
            return 'segundo y medio' if (s, d) == (1, 5) else '%s y %s' % (
                sec, 'una décima' if d == 1 else '%s décimas' % es(d))
        return sec
    if lang == 'pt':
        p2 = lambda n: 'dois' if n == 2 else pt(n)     # noqa: E731
        if hundredths:
            return 'um centésimo' if hundredths == 1 else '%s centésimos' % p2(hundredths)
        if s == 0:
            return 'um décimo' if d == 1 else '%s décimos' % p2(d)
        sec = 'um segundo' if s == 1 else '%s segundos' % p2(s)
        if d:
            return 'um segundo e meio' if (s, d) == (1, 5) else '%s e %s' % (
                sec, 'um décimo' if d == 1 else '%s décimos' % p2(d))
        return sec
    if lang == 'ja':
        if hundredths:
            return 'コンマ〇%s秒' % '〇一二三四五六七八九'[hundredths]
        if s == 0:
            return 'コンマ%s秒' % '〇一二三四五六七八九'[d]
        return '%s秒%s' % (cjk(s, '零'), '〇一二三四五六七八九'[d]) if d else cjk(s, '零') + '秒'
    if lang == 'zh':
        two = lambda n: '两' if n == 2 else cjk(n)     # noqa: E731
        if hundredths:
            return '零点零%s秒' % '〇一二三四五六七八九'[hundredths]
        if s == 0:
            return '零点%s秒' % '〇一二三四五六七八九'[d]
        return '%s秒%s' % (two(s), '〇一二三四五六七八九'[d]) if d else two(s) + '秒'
    raise KeyError(lang)


def say_clips(lang):
    """-> [(key, words, voices)] of the phrases above ('both' or 'lead')."""
    out = [('ts%d_%d' % (m, s), say_time_head(lang, m, s), 'both') for m in range(1, TS_MAX_MIN + 1) for s in range(60)]
    out += [('tt%d' % d, say_tenths(lang, d), 'both') for d in range(1, 10)]
    out += [('tq%d' % k, say_thousandths(lang, k), 'lead') for k in range(1, 1000)]
    out += [('gh%d' % d, say_gap(lang, 0, hundredths=d), 'both') for d in range(1, 10)]
    out += [('gt%d' % d, say_gap(lang, 0, d), 'both') for d in range(1, 10)]
    out += [('gs%d_%d' % (s, d), say_gap(lang, s, d), 'both') for s in range(1, 10) for d in range(1, 10)]
    out += [('gs%d' % s, say_gap(lang, s), 'both') for s in range(1, 60)]
    return out


def clips(lang):
    """-> [(key, words)] of this language."""
    out = [('n%d' % k, NUM[lang](k)) for k in range(60)]
    if lang == 'en':
        out += en_extra()
    else:
        out += other_extra(lang)
    out += [('m%d' % k, minutes(lang, k)) for k in range(1, 30)]
    if lang in CJK:
        out += [('s%d' % k, NUM[lang](k) + '秒') for k in range(60)]
    out += [('pt', POINT[lang]), ('sw', SECONDS[lang])]
    out += [('h%d' % h, hour(lang, h)) for h in range(24)]
    out += [('c%d' % m, clock_min(lang, m)) for m in range(60) if clock_min(lang, m)]
    return out


def write(lang):
    lines = ['# The numbers the two say times with (numbers.py writes this file: change it there). Each its own clip,',
             '# put together while watching: commentator.say_time.', '']
    for key, words in clips(lang):
        for voice, pre in (('lead', 'nl'), ('colour', 'nc')):
            lines += ['## %s_%s | %s | normal' % (pre, key, voice), words, '']
    if lang in SAY_LANGS:                 # (times and gaps as whole phrases: say_clips)
        lines += ['# Times and gaps said as whole phrases (say_clips).', '']
        for key, words, who in say_clips(lang):
            for voice, pre in (('lead', 'nl'), ('colour', 'nc')):
                if who == 'both' or voice == who:
                    lines += ['## %s_%s | %s | normal' % (pre, key, voice), words, '']
    path = os.path.join(HERE, lang, '19_numbers.txt')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines))
    return path


if __name__ == '__main__':
    for code in sys.argv[1:] or LANGS:
        print(write(code))
