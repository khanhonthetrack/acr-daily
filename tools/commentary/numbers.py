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


def clips(lang):
    """-> [(key, words)] of this language."""
    out = [('n%d' % k, NUM[lang](k)) for k in range(60)]
    if lang == 'en':
        out += en_extra()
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
    path = os.path.join(HERE, lang, '19_numbers.txt')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines))
    return path


if __name__ == '__main__':
    for code in sys.argv[1:] or LANGS:
        print(write(code))
