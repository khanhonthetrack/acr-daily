"""Records WATCH's built-in commentary (client/acr_daily/commentator.py) with Azure AI Speech: every line of
tools/commentary/<lang>/*.txt said by its commentator's voice, one MP3 each, into client/acr_daily/commentary/<lang>/,
with bank.json beside them (what the app reads: each line's event, voice, words, file and length).

The user, 30 Nov 2026: "Work on the in-game built-in commentary (english first), just like in FIFA/ EA FC. Record as
much variants of the commentary to be run ONLY IN THE WATCH MODE. Many many many lines, as long it's all in the free
limit of Azure. British commentary."

Azure's free tier (F0): 0.5 million characters a month for neural voices, 20 requests a minute. So:
  - only lines not recorded yet are sent (a line's file is named by a hash of its voice, energy and words);
  - every request's billable characters are logged by month in tools/commentary/usage.json, and a run that would take
    the month past --budget (default 400,000: room left for the stream overlay's voice) stops before it starts;
  - requests are spaced 3.2 s apart, and a 429 waits as Azure says.

    python tools/commentary/record.py --dry-run          what would be recorded, and its characters
    python tools/commentary/record.py --voices           the region's British voices (free)
    python tools/commentary/record.py --sample DIR       a few lines in each candidate voice, to DIR (to choose)
    python tools/commentary/record.py                    record what is missing, write bank.json

The key: AZURE_SPEECH_KEY, else the file named by --key-file (default D:\\ACR-Daily\\AZURE_SPEECH_KEY.txt). Never
printed."""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
USAGE = os.path.join(HERE, 'usage.json')
REGION = 'uksouth'
FORMAT = 'audio-24khz-48kbitrate-mono-mp3'
GAP_S = 3.2                       # F0: 20 requests a minute
VOICES = {                        # the two in the booth: a man calling it, a woman the analyst (the user, 30 Nov 2026,
    # "I personally like sonia hd"; Azure's HD voices, paid from the user's credits). temperature: an HD voice's
    # expressiveness (higher: livelier, more varied); the lead lively ("I want the man to be lively")
    # (the lead American, the user's pick after hearing them: "Davis HD + sonia HD in the end")
    # (the caption's label: their names, as they introduce themselves: 14_together.txt)
    # (1 Dec 2026, recast on the S0 key: "Keep Davis and Ava. Let them be "David" and "Ava""; the samples'
    # tools/commentary/rehost.py did the lines)
    'lead': {'name': 'en-US-Davis:DragonHDLatestNeural', 'label': 'DAVID', 'params': 'temperature=0.95'},
    'colour': {'name': 'en-US-Ava:DragonHDLatestNeural', 'label': 'AVA', 'params': None},
}
# the other languages (the user, 30 Nov 2026: "Do a few languages first (HD). Remember, male lead should be
# enthusiastic rally commentator, then female is more of analyst"): the languages most of the world ranking drives
# in (Japan 111, France and Belgium 92, Italy 56 of 568 on 30 Nov), each with its HD man calling it (lively) and its HD
# woman the analyst. Each language's lines: tools/commentary/<lang>/*.txt, its names there too (names.py --lang).
LANG_VOICES = {
    'en': VOICES,
    # (2 Dec 2026, the user: "Its ava and david and jamie now" -> "David, Ava, Jimmie everywhere": the English booth's
    # three HD voices speaking each language (their accents kept), recast one language at a time on the F0 key, French
    # first; the others keep their own pair until their turn)
    'fr': {'lead': {'name': 'en-US-Davis:DragonHDLatestNeural', 'label': 'DAVID', 'params': 'temperature=0.95',
                    'lang': 'fr-FR'},
           'colour': {'name': 'en-US-Ava:DragonHDLatestNeural', 'label': 'AVA', 'params': None, 'lang': 'fr-FR'}},
    'it': {'lead': {'name': 'it-IT-Alessio:DragonHDLatestNeural', 'label': 'ALESSIO', 'params': 'temperature=0.95'},
           'colour': {'name': 'it-IT-Isabella:DragonHDLatestNeural', 'label': 'ISABELLA', 'params': None}},
    'ja': {'lead': {'name': 'ja-JP-Masaru:DragonHDLatestNeural', 'label': 'マサル', 'params': 'temperature=0.95'},
           'colour': {'name': 'ja-JP-Nanami:DragonHDLatestNeural', 'label': 'ナナミ', 'params': None}},
    # (the user, 30 Nov 2026: "Continue working for all languages": the rest of the app's languages)
    'de': {'lead': {'name': 'de-DE-Florian:DragonHDLatestNeural', 'label': 'FLORIAN', 'params': 'temperature=0.95'},
           'colour': {'name': 'de-DE-Seraphina:DragonHDLatestNeural', 'label': 'SERAPHINA', 'params': None}},
    'es': {'lead': {'name': 'es-ES-Tristan:DragonHDLatestNeural', 'label': 'TRISTÁN', 'params': 'temperature=0.95'},
           'colour': {'name': 'es-ES-Ximena:DragonHDLatestNeural', 'label': 'XIMENA', 'params': None}},
    'pt': {'lead': {'name': 'pt-BR-Macerio:DragonHDLatestNeural', 'label': 'MACÉRIO', 'params': 'temperature=0.95'},
           'colour': {'name': 'pt-BR-Thalita:DragonHDLatestNeural', 'label': 'THALITA', 'params': None}},
    'zh': {'lead': {'name': 'zh-CN-Yunfan:DragonHDLatestNeural', 'label': '云帆', 'params': 'temperature=0.95'},
           'colour': {'name': 'zh-CN-Xiaochen:DragonHDLatestNeural', 'label': '晓辰', 'params': None}},
    # (no HD voice of their own in Polish or Hungarian; the standard ones were flat and slow. The user, 5 Dec 2026, from
    # F0 samples: Brian + Seraphina speaking Polish, Florian + Ava speaking Hungarian; the names on screen kept)
    # (6 Dec 2026, "Some words are pronounced very badly... There is NO energy": Polish = option C of the user's samples,
    # every line locked to Polish, steadier (temperature 0.7) and faster; Hungarian = its own Tamás and Noémi, faster:
    # word errors 12 % -> 5 % against Florian/Ava HD)
    'pl': {'lead': {'name': 'en-US-Brian:DragonHDLatestNeural', 'label': 'MAREK', 'params': 'temperature=0.7',
                    'lang': 'pl-PL', 'lock': 'pl-PL', 'prosody': {'rate': '+12%', 'pitch': '+5%'}},
           'colour': {'name': 'de-DE-Seraphina:DragonHDLatestNeural', 'label': 'ZOFIA', 'params': None, 'lang': 'pl-PL',
                      'lock': 'pl-PL', 'prosody': {'rate': '+10%', 'pitch': '+4%'}}},
    'hu': {'lead': {'name': 'hu-HU-TamasNeural', 'label': 'TAMÁS', 'params': None,
                    'prosody': {'rate': '+12%', 'pitch': '+6%'}},
           'colour': {'name': 'hu-HU-NoemiNeural', 'label': 'NOÉMI', 'params': None,
                      'prosody': {'rate': '+10%', 'pitch': '+4%'}}},
}
# TV's reporter on the stage (the user, 1 Dec 2026: "very lively and loud and on the stage"; then "you can just put
# predefined commentary without api"): a third voice, recorded with the stage's sound on (stagemic.py), her name on
# screen as tvshow.REPORTER_NAMES. Hungarian has no third voice: a multilingual one speaking Hungarian ('lang').
# (English, 1 Dec 2026: "Jimmie who will be the stage correspondent reporting results of the MCQ")
REPORTER = {'en': ('en-US-Jimmie:DragonHDLatestNeural', 'JIMMIE'),
            'fr': ('en-US-Jimmie:DragonHDLatestNeural', 'JIMMIE', 'fr-FR'),   # (recast 2 Dec 2026: Jimmie, in French)
            'it': ('it-IT-ElsaNeural', 'ELSA'), 'ja': ('ja-JP-AoiNeural', '葵'), 'de': ('de-DE-KatjaNeural', 'KATJA'),
            'es': ('es-ES-ElviraNeural', 'ELVIRA'), 'pt': ('pt-BR-FranciscaNeural', 'FRANCISCA'),
            'zh': ('zh-CN-XiaoxiaoNeural', '晓晓'), 'pl': ('pl-PL-AgnieszkaNeural', 'AGNIESZKA'),
            'hu': ('en-US-EmmaMultilingualNeural', 'EMMA', 'hu-HU')}
for _l, _r in REPORTER.items():
    LANG_VOICES[_l]['reporter'] = {'name': _r[0], 'label': _r[1], 'params': None, 'lang': _r[2] if len(_r) > 2 else None}
REPORTER_STYLE = {'rate': '+6%', 'pitch': '+4%', 'style': 'excited'}   # (lively: a style the voice hasn't is dropped)
REPORTER_FORMAT = 'riff-24khz-16bit-mono-pcm'                          # (her WAV, the stage put on, then an MP3)
REPORTER_LUFS = -23                                                    # (her loudness: the booth's is about -26)
# energy -> prosody: a little quicker and higher as it gets exciting, never rushed (the user, 30 Nov 2026: "some
# lines seem a bit too quickly pronounced": the first samples were +4..+13 %)
ENERGY = {
    'calm': ('-4%', None),
    'normal': None,
    'high': ('+3%', '+2%'),
    'peak': ('+5%', '+4%'),
    # (the user, 30 Nov 2026: "make sure commentators scream sometimes when something happens or laugh when it's
    # funny"; samples measured: Davis's shouted words alone go up to ~300 Hz from his ~150, the shouting style the
    # loudest; Sonia raised +30 % clipped, so hers stay at her own volume: SCREAM)
    'scream': {'rate': '+6%', 'pitch': '+8%'},
    'laugh': {'pitch': '+3%'},
}
SCREAM = {'lead': {'volume': '+15%', 'style': 'shouting'}, 'colour': {}}   # (per voice, on top of ENERGY['scream'])
HEAD = re.compile(r'^##\s*(\w+)\s*\|\s*(lead|colour|reporter)\s*\|\s*(calm|normal|high|peak|scream|laugh)\s*$')
# a conversation of the two (15_banter.txt): "## scene <id> | <when> [| after <scene>]", then "L: ..." / "C: ..."
# ("L!:" livelier, "L~:" laughing); after: a running joke, only once that scene has been heard
SCENE_HEAD = re.compile(r'^##\s*scene\s+(\w+)\s*\|\s*(\w+)\s*(?:\|\s*after\s+(\w+)\s*)?$')
# ("J:" Jimmie, the reporter on the stage, in a chat with the two: the user, 1 Dec 2026, "sometimes you can call Jimmie
# to give a report (like the crowd is going crazy, it's hot here, it's cold here, some banter between the three)")
# ("L&:" said over the next line, the two at once; "L>:" the next one cuts in before this one's done: the user, 2 Dec
# 2026, "some arguing (sometimes with both parties saying at the same time)". The two clips are recorded as any others,
# then mixed into one (write_bank, ffmpeg): the booth plays one clip at a time)
SCENE_LINE = re.compile(r'^([LCJ])([!~]?)([&>]?):\s*(.+)$')
OVER_AT = {'&': lambda ms: 180, '>': lambda ms: int(ms * 0.62)}   # (when the next line starts, ms into this one)
SCENE_VOICE = {'L': 'lead', 'C': 'colour', 'J': 'reporter'}
WHEN = {'any', 'studio', 'car', 'slow', 'fast', 'crash', 'snow', 'rain', 'fog', 'night', 'morning', 'evening',
        'montecarlo', 'sweden', 'wales', 'greece', 'alsace', 'london', 'portugal', 'thierache', 'chile', 'spain',
        'corsica', 'kenya', 'mexico', 'germany', 'italy', 'groupb', 'wrc', 'rally2', 'rally4', 'groupa', 'classic',
        'christmas', 'newyear', 'halloween', 'monday', 'friday', 'weekend', 'hot', 'cold', 'nearsplit', 'aftersplit',
        'ranked', 'special'}
FUN_GROUPS = ('funny_drive', 'colour_funny')     # (and every line of a *funny* file: the other one may laugh after it)


def parse(lang):
    """-> [{'e', 'v', 'energy', 't'}] from tools/commentary/<lang>/*.txt, in file order; a scene's lines also carry
    'sc' (its id), 'n' (its place in it, from 0) and 'when'. Raises ValueError."""
    out, seen, scenes = [], set(), set()
    folder = os.path.join(HERE, lang)
    for name in sorted(os.listdir(folder)):
        if not name.endswith('.txt'):
            continue
        group, scene = None, None
        with open(os.path.join(folder, name), encoding='utf-8') as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if line.startswith('##'):
                    sm = SCENE_HEAD.match(line)
                    if sm:
                        if sm.group(2) not in WHEN:
                            raise ValueError('%s:%d: no such when %r' % (name, n, sm.group(2)))
                        if sm.group(1) in scenes:
                            raise ValueError('%s:%d: scene %s twice' % (name, n, sm.group(1)))
                        scenes.add(sm.group(1))
                        group, scene = None, {'sc': sm.group(1), 'when': sm.group(2), 'n': 0, 'after': sm.group(3)}
                        continue
                    m = HEAD.match(line)
                    if not m:
                        raise ValueError('%s:%d: bad group line %r' % (name, n, line))
                    group, scene = m.groups(), None
                    continue
                if not line or line.startswith('#'):
                    continue
                if scene is not None:
                    lm = SCENE_LINE.match(line)
                    if not lm:
                        raise ValueError('%s:%d: a scene line is "L: ..." or "C: ...": %r' % (name, n, line))
                    x = {'e': 'scene', 'v': SCENE_VOICE[lm.group(1)],
                         'energy': {'!': 'high', '~': 'laugh'}.get(lm.group(2), 'normal'), 't': lm.group(4).strip(),
                         'sc': scene['sc'], 'n': scene['n'], 'when': scene['when']}
                    if scene['after']:
                        x['after'] = scene['after']
                    prev = out[-1] if out and out[-1].get('sc') == scene['sc'] else None
                    if lm.group(3):
                        if SLOT.search(x['t']):
                            raise ValueError('%s:%d: a line said over another has no number in it' % (name, n))
                        if prev is not None and prev.get('over'):
                            raise ValueError('%s:%d: only two lines at once' % (name, n))
                        x['over'] = lm.group(3)
                    if prev is not None and prev.get('over') and SLOT.search(x['t']):
                        raise ValueError('%s:%d: a line said over another has no number in it' % (name, n))
                    out.append(x)
                    scene['n'] += 1
                    continue
                if group is None:
                    raise ValueError('%s:%d: a line before any group' % (name, n))
                key = (group[0], line.lower())
                if key in seen:
                    raise ValueError('%s:%d: said twice in %s: %r' % (name, n, group[0], line))
                seen.add(key)
                x = {'e': group[0], 'v': group[1], 'energy': group[2], 't': line}
                if 'funny' in name or group[0] in FUN_GROUPS:
                    x['fun'] = True
                out.append(x)
    for i, x in enumerate(out):
        if x.get('over') and not (i + 1 < len(out) and out[i + 1].get('sc') == x['sc']):
            raise ValueError('scene %s: its last line said over nothing' % x['sc'])
        if x.get('after') and x['after'] not in scenes:
            raise ValueError('scene %s: after %s, no such scene' % (x['sc'], x['after']))
    return out


def line_id(x, voices):
    v = voices[x['v']]
    key = '%s|%s|%s|%s|%s' % (v['name'], v.get('params') or '', x['energy'], json.dumps(ENERGY.get(x['energy'])), x['t'])
    if v.get('lock') or v.get('prosody'):          # (a voice locked to its language and/or its own pace: new takes)
        key += '|%s|%s' % (v.get('lock') or '', json.dumps(v.get('prosody'), sort_keys=True))
    return hashlib.sha1(key.encode('utf-8')).hexdigest()[:10]


def voice_spec(s):
    """'en-US-Andrew:DragonHDLatestNeural|temperature=0.95' -> (name, params or None)."""
    name, _sep, params = s.partition('|')
    return name.strip(), (params.strip() or None)


SAY = re.compile(r'\{([^{}|]+)\|([^{}]+)\}')
LANG = re.compile(r'^([a-z]{2}-[A-Z]{2}):(.+)$')


def shown(text):
    """The words as the caption shows them: {shown|spoken} -> shown."""
    return SAY.sub(lambda m: m.group(1), text)


def spoken(text):
    """The words as the voice gets them (SSML-escaped): {shown|spoken} -> spoken; spoken 'fr-FR:Peïra Cava' -> said in
    that language's own pronunciation, in the same voice (<lang>)."""
    out, at = [], 0
    for m in SAY.finditer(text):
        out.append(escape(text[at:m.start()]))
        say = m.group(2)
        lm = LANG.match(say)
        out.append('<lang xml:lang="%s">%s</lang>' % (lm.group(1), escape(lm.group(2))) if lm else escape(say))
        at = m.end()
    out.append(escape(text[at:]))
    return ''.join(out)


def _pct(a, b):
    """'+3%' + '+12%' -> '+15%' (None counts as 0)."""
    n = sum(float(str(v).rstrip('%')) for v in (a, b) if v)
    return '%+d%%' % round(n) if n else None


def ssml(voice, energy, text, params=None, role=None, speak=None, lock=None, base=None):
    body = spoken(text)
    # (a multilingual voice speaking this language: the reporter in hu, David, Ava and Jimmie in a recast language:
    # said on the <speak> itself, as the F0 probe of 2 Dec 2026 did; a <lang> around every line cost ~30 billable
    # characters a line)
    # lock: a <lang> around the line as well. An HD voice ignores the <speak>'s language and guesses each line's: Brian
    # and Seraphina said "Zosiu" right one time and "zociu" the next (the user, 6 Dec 2026: "Some words are pronounced
    # very badly"). Speech-to-text on F0 takes: word errors 17 % -> 6 % with it, as low as the native Polish voices.
    # base: the voice's own pace on top of each energy's (the user, 6 Dec 2026: "There is NO energy in this commentary.
    # THEY ARE COMMENTATING RALLY, NOT GOING TO SLEEP"; HD voices do follow rate: Brian 5.3 -> 5.9 syllables/s at +12 %)
    root_lang = speak or None
    p = dict(REPORTER_STYLE) if role == 'reporter' else ENERGY.get(energy)
    if base:
        if isinstance(p, dict):
            p = dict(p, rate=_pct(p.get('rate'), base.get('rate')), pitch=_pct(p.get('pitch'), base.get('pitch')))
        else:
            p = (_pct(p[0] if p else None, base.get('rate')), _pct(p[1] if p else None, base.get('pitch')))
    if isinstance(p, dict):                       # (scream, laugh: prosody, a louder voice, a speaking style)
        p = dict(p, **(SCREAM.get(role) or {})) if energy == 'scream' else dict(p)
        style = p.pop('style', None)
        attrs = ' '.join('%s="%s"' % (k, p[k]) for k in ('rate', 'pitch', 'volume') if p.get(k))
        if attrs:
            body = '<prosody %s>%s</prosody>' % (attrs, body)
        if style:
            body = '<mstts:express-as style="%s" styledegree="2">%s</mstts:express-as>' % (style, body)
    elif p:
        attrs = ' '.join('%s="%s"' % (k, v) for k, v in (('rate', p[0]), ('pitch', p[1])) if v)
        body = '<prosody %s>%s</prosody>' % (attrs, body)
    if lock:
        body = '<lang xml:lang="%s">%s</lang>' % (lock, body)
    lang = root_lang or voice[:5]                 # (the voice's own: en-GB, en-US; or the language it speaks)
    extra = ' parameters="%s"' % escape(params) if params else ''
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="https://www.w3.org/2001/mstts"'
            ' xml:lang="%s"><voice name="%s"%s>%s</voice></speak>' % (lang, voice, extra, body))


CJK_CHAR = re.compile(r'[぀-ヿ㐀-䶿一-鿿豈-﫿＀-￯]')


def billable(doc):
    """Azure bills the SSML's characters but its <speak> and <voice> tags: counted high (all the rest); a Chinese or
    Japanese character counts twice (as Azure bills them: the F0 key's monthly 500,000 must not be overrun)."""
    inner = re.sub(r'</?speak[^>]*>|</?voice[^>]*>', '', doc)
    return len(inner) + len(CJK_CHAR.findall(inner))


def mp3_ms(data):
    """An MP3's length from its frames (MPEG 1/2/2.5 layer III)."""
    rates = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
    br1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
    br2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
    i, samples, rate = 0, 0, 24000
    if data[:3] == b'ID3' and len(data) > 10:
        i = 10 + ((data[6] & 0x7f) << 21 | (data[7] & 0x7f) << 14 | (data[8] & 0x7f) << 7 | (data[9] & 0x7f))
    while i + 4 <= len(data):
        if data[i] != 0xFF or (data[i + 1] & 0xE0) != 0xE0:
            i += 1
            continue
        ver, layer = (data[i + 1] >> 3) & 3, (data[i + 1] >> 1) & 3
        bri, sri, pad = data[i + 2] >> 4, (data[i + 2] >> 2) & 3, (data[i + 2] >> 1) & 1
        if ver == 1 or layer != 1 or bri in (0, 15) or sri == 3:
            i += 1
            continue
        rate = rates[ver][sri]
        if ver == 3:
            size, n = 144000 * br1[bri] // rate + pad, 1152
        else:
            size, n = 72000 * br2[bri] // rate + pad, 576
        samples += n
        i += max(size, 4)
    return round(samples * 1000.0 / rate)


def load_usage():
    try:
        with open(USAGE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def add_usage(chars):
    # (one recorder at a time: two languages recorded at once overwrote each other's count, 30 Nov 2026)
    u = load_usage()
    m = time.strftime('%Y-%m')
    u[m] = u.get(m, 0) + chars
    with open(USAGE, 'w', encoding='utf-8') as f:
        json.dump(u, f, indent=1, sort_keys=True)


F0_KEY = r'D:\ACR-Daily\AZURE_SPEECH_KEY_F0.txt'
F0_USAGE = os.path.join(HERE, 'usage-f0.json')
F0_BUDGET = 490000                 # (F0's 500,000 characters a month, a little kept back: the user, 2 Dec 2026, "ONLY USE
                                   # MY F0 FREE PRICING. Only F0")


def key_of(path):
    k = os.environ.get('AZURE_SPEECH_KEY', '').strip()
    if not k and path and os.path.exists(path):
        with open(path, encoding='utf-8-sig') as f:
            k = f.read().strip()
    if not k:
        sys.exit('No Azure key: set AZURE_SPEECH_KEY or put it in %s' % path)
    return k


def on_stage(wav, seed):
    """The reporter's WAV -> an MP3 as the others, the stage's sound on (stagemic.py; ffmpeg encodes it)."""
    import subprocess
    import stagemic
    # (levelled a little above the booth: the hosts are around -26 LUFS; stage_mic alone came out at -10, far too loud)
    out = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'wav', '-i', 'pipe:0', '-af', 'loudnorm=I=%s:TP=-2:LRA=11'
                          % REPORTER_LUFS, '-ac', '1', '-ar', '24000', '-b:a', '48k', '-f', 'mp3', 'pipe:1'],
                         input=stagemic.stage_mic(wav, seed=seed),
                         capture_output=True, check=True)
    return out.stdout


def synth(key, doc, tries=6, fmt=FORMAT):
    req = urllib.request.Request('https://%s.tts.speech.microsoft.com/cognitiveservices/v1' % REGION,
                                 data=doc.encode('utf-8'), method='POST',
                                 headers={'Ocp-Apim-Subscription-Key': key, 'Content-Type': 'application/ssml+xml',
                                          'X-Microsoft-OutputFormat': fmt, 'User-Agent': 'acr-daily-commentary'})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            body = b''
            if e.code in (401, 403, 429):
                try:
                    body = e.read() or b''
                except OSError:
                    body = b''
            wait_h = float(e.headers.get('Retry-After') or 0)
            if e.code in (401, 403) or (e.code == 429 and (b'uota' in body or wait_h > 600)):
                # (F0's month used up: Azure refuses until the next one; never waited for)
                raise SystemExit('AZURE QUOTA: %d %s' % (e.code, body[:300].decode('utf-8', 'replace')))
            if e.code == 429 or e.code >= 500:
                wait = wait_h or 10.0 * (k + 1)
                print('  Azure %d: waiting %.0f s' % (e.code, wait), flush=True)
                time.sleep(wait)
                continue
            if e.code == 400 and 'express-as' in doc:      # (a style this voice hasn't: without it)
                return synth(key, re.sub(r'</?mstts:express-as[^>]*>', '', doc), tries, fmt)
            if e.code == 400 and '<lang ' in doc:          # (a language this voice can't switch to: said as written)
                return synth(key, re.sub(r'</?lang[^>]*>', '', doc), tries, fmt)
            raise SystemExit('Azure said %d: %s' % (e.code, (e.read() or b'')[:300].decode('utf-8', 'replace')))
        except OSError as e:
            print('  network: %s, again in 10 s' % e, flush=True)
            time.sleep(10)
    raise SystemExit('Azure kept refusing: stopped (what was recorded is kept; run again later)')


def names_lines(lang):
    """The drivers' name lines (names.py wrote en/names.json): [{'e': 'name_<kind>', 'v': 'lead', 'energy', 't', 'sid',
    'name', 'kind'}]."""
    p = os.path.join(HERE, lang, 'names.json')
    if not os.path.exists(p):
        return []
    out = []
    import names as names_mod
    with open(p, encoding='utf-8') as f:
        for d in json.load(f):
            for kind, ts in d['lines'].items():
                for t in (ts if isinstance(ts, list) else [ts]):     # (English: several of a kind, 1 Dec 2026)
                    v = names_mod.KIND_VOICE.get(kind, 'lead') if lang == 'en' or lang in names_mod.KINDS_FULL else 'lead'
                    energy = 'high' if kind in ('go', 'finish', 'interview', 'rep') else \
                        'high' if kind == 'drive' and t.rstrip().endswith('!') else 'normal'
                    out.append({'e': 'name_' + kind, 'v': v, 'energy': energy, 't': t, 'sid': d['sid'],
                                'name': d['name'], 'kind': kind})
    return out


SLOT = re.compile(r'\{(TIME|GAP|CLOCK|RANK|RATING|RACES|COUNTRY|COUNT|STAGE)\}')     # a number said in the line (numbers.py's clips, put in while watching)


def pieces(x):
    """A line with a number in it ("They stop the clock at {TIME}."): its words around the number, each recorded on its
    own -> [piece line or {'slot': 'TIME'}]; a piece with no word in it (".", "!") is left out. None: no number."""
    if not SLOT.search(x['t']):
        return None
    out, at = [], 0
    for m in SLOT.finditer(x['t']):
        out.append(x['t'][at:m.start()])
        out.append({'slot': m.group(1)})
        at = m.end()
    out.append(x['t'][at:])
    parts = []
    for p in out:
        if isinstance(p, dict):
            parts.append(p)
        elif re.search(r'\w', p):
            parts.append(dict(x, t=p.strip(' ,;:'), piece=True))
    return parts


def file_of(x, voices):
    if x.get('sid'):
        return 'names/%s-%s-%s.mp3' % (x['sid'], x['kind'], line_id(x, voices))
    return '%s-%s.mp3' % (x['e'], line_id(x, voices))


def out_folder(lang):
    """Every language, English too, is a pack downloaded on demand (pack.py), recorded into
    tools/commentary/recorded/<lang> (not in git, not in the app's build). (English shipped in the app until 1 Dec 2026:
    re-recorded on S0 it is ~700 MB with every player's name.)"""
    return os.path.join(HERE, 'recorded', lang)


def mix(folder, a, b, mode):
    """Two lines of a chat said at once (a's clip, b's starting OVER_AT into it) -> (the mixed clip's file, its ms), made
    once by ffmpeg; None: ffmpeg failed."""
    import subprocess
    f = 'mix-%s-%s.mp3' % (a['id'], b['id'])
    p = os.path.join(folder, f)
    delay = OVER_AT[mode](a['ms'])
    if not os.path.exists(p):
        try:
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(folder, a['f']), '-i',
                            os.path.join(folder, b['f']), '-filter_complex',
                            '[0]volume=0.9[a];[1]adelay=%d,volume=0.9[b];[a][b]amix=inputs=2:normalize=0:duration=longest,'
                            'alimiter=limit=0.95' % delay, '-ar', '24000', '-ac', '1', '-b:a', '48k', p],
                           check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError) as e:
            print('  mix %s: %s' % (f, e), flush=True)
            return None
    with open(p, 'rb') as fh:
        return f, mp3_ms(fh.read())


def write_bank(lang, lines, voices):
    folder = out_folder(lang)
    keep, names, over = [], {}, {}
    for x in lines:
        if x.get('piece'):
            continue
        parts = pieces(x)
        if parts is not None:                      # (a line with a number: its pieces, the number's slot between)
            got = []
            for p in parts:
                if 'slot' in p:
                    got.append(p)
                    continue
                pf = file_of(p, voices)
                if not os.path.exists(os.path.join(folder, pf)):
                    got = None
                    break
                with open(os.path.join(folder, pf), 'rb') as fh:
                    got.append({'f': pf, 'ms': mp3_ms(fh.read())})
            if not got or not any('f' in p for p in got):
                continue
            y = {'id': line_id(x, voices), 'e': x['e'], 'v': x['v'], 't': shown(x['t']),
                 'f': next(p['f'] for p in got if 'f' in p), 'ms': sum(p.get('ms', 0) for p in got), 'parts': got}
            if x.get('sc'):
                y.update(sc=x['sc'], n=x['n'], when=x['when'])
                if x.get('after'):
                    y['after'] = x['after']
            keep.append(y)
            continue
        f = file_of(x, voices)
        p = os.path.join(folder, f)
        if not os.path.exists(p):
            continue
        with open(p, 'rb') as fh:
            ms = mp3_ms(fh.read())
        if x.get('sid'):                           # (a kind's lines: a list, English several; 'v' its voice)
            d = names.setdefault(x['sid'], {'name': x['name'], 'lines': {}})
            d['lines'].setdefault(x['kind'], []).append({'id': line_id(x, voices), 't': shown(x['t']), 'f': f,
                                                         'ms': ms, 'v': x['v']})
            continue
        y = {'id': line_id(x, voices), 'e': x['e'], 'v': x['v'], 't': shown(x['t']), 'f': f, 'ms': ms}
        if x.get('sc'):
            y.update(sc=x['sc'], n=x['n'], when=x['when'])
            if x.get('after'):
                y['after'] = x['after']
        if x.get('fun'):
            y['fun'] = True
        first = over.pop(x.get('sc'), None) if x.get('sc') else None
        if first is not None:                      # (said over the line before: the two mixed, one line of the bank)
            a, mode = first
            made = mix(folder, a, y, mode)
            if made is None:
                continue
            keep.append(dict(a, f=made[0], ms=made[1], t2=y['t'], v2=y['v'], mix=[a['f'], y['f']]))
            continue
        if x.get('over'):                          # (the next line said over it: kept till then)
            over[x['sc']] = (y, x['over'])
            continue
        keep.append(y)
    bank = {'version': 1, 'lang': lang, 'voices': {k: {'label': v['label']} for k, v in voices.items()}, 'lines': keep,
            'names': names}
    with open(os.path.join(folder, 'bank.json'), 'w', encoding='utf-8') as f:
        json.dump(bank, f, ensure_ascii=False, indent=0, separators=(',', ':'))
    # files of lines no longer in the bank: gone
    wanted = {x['f'] for x in keep} | {x['f'] for d in names.values() for xs in d['lines'].values() for x in xs} | \
        {p['f'] for x in keep for p in x.get('parts') or () if 'f' in p} | \
        {f for x in keep for f in x.get('mix') or ()}       # (a mix's own two clips: kept, never recorded again)
    for sub in ('', 'names'):
        d = os.path.join(folder, sub)
        for name in os.listdir(d) if os.path.isdir(d) else ():
            rel = (sub + '/' + name) if sub else name
            if rel not in wanted and name.endswith('.mp3'):
                os.remove(os.path.join(d, name))
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lang', default='en')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--bank-only', action='store_true', help='record nothing: write bank.json again (after polish --pace)')
    ap.add_argument('--voices', action='store_true')
    ap.add_argument('--sample', metavar='DIR')
    ap.add_argument('--sample-voices', default='en-GB-Ryan:DragonHDLatestNeural|temperature=0.95,'
                                               'en-GB-Sonia:DragonHDLatestNeural',
                    help='comma-separated; a voice may carry its HD parameters after a |')
    ap.add_argument('--sample-role', choices=('lead', 'colour', 'both'), default='both',
                    help='the lines read: the lead\'s, the analyst\'s, or two of each')
    ap.add_argument('--budget', type=int, default=400000, help='most characters this month, logged ones included')
    ap.add_argument('--limit', type=int, default=0, help='record at most this many lines (0: all)')
    # (the S0 key: F0's audio may not be shipped, the user, 1 Dec 2026)
    ap.add_argument('--key-file', default=r'D:\ACR-Daily\AZURE_SPEECH_KEY_S0.txt')
    ap.add_argument('--lead')
    ap.add_argument('--colour')
    ap.add_argument('--workers', type=int, default=1, help='requests at once (the paid tier: 4 is fine)')
    ap.add_argument('--gap', type=float, default=GAP_S, help='seconds per request per worker (F0: 3.2)')
    ap.add_argument('--sample-events', help='comma-separated events to sample (name_join etc. too), instead of a role')
    ap.add_argument('--sample-count', type=int, default=1, help='lines of each sampled event')
    ap.add_argument('--no-names', action='store_true', help='the lines only, not the drivers\' names (nor their bank)')
    ap.add_argument('--f0', action='store_true', help='the F0 (free) key, its own monthly count (usage-f0.json) and '
                                                     'budget (%d), 20 requests a minute' % F0_BUDGET)
    ap.add_argument('--names-limit', type=int, default=0, help='names of at most this many drivers (the first in '
                                                                'names.json: the most active), 0: all')
    ap.add_argument('--no-new-names', action='store_true',
                    help='record no driver name not recorded yet (the bank keeps every name already recorded; '
                         'unlike --no-names, which writes the bank without them)')
    a = ap.parse_args()
    if a.f0:
        global USAGE
        USAGE = F0_USAGE
        a.key_file, a.workers, a.gap = F0_KEY, 1, max(a.gap, GAP_S)
        # (an explicit --budget is taken as given: the user, 2 Dec 2026, "Just do it until you get error from the API
        # key": F0 refuses when its month is used up, it never bills)
        a.budget = a.budget if a.budget != 400000 else F0_BUDGET
    voices = json.loads(json.dumps(LANG_VOICES[a.lang]))
    if a.lead:
        voices['lead']['name'], voices['lead']['params'] = voice_spec(a.lead)
    if a.colour:
        voices['colour']['name'], voices['colour']['params'] = voice_spec(a.colour)

    if a.voices:
        req = urllib.request.Request('https://%s.tts.speech.microsoft.com/cognitiveservices/voices/list' % REGION,
                                     headers={'Ocp-Apim-Subscription-Key': key_of(a.key_file)})
        with urllib.request.urlopen(req, timeout=30) as r:
            for v in json.load(r):
                if v.get('Locale') == 'en-GB':
                    print(v.get('ShortName'), v.get('Gender'), v.get('VoiceType'), v.get('StyleList') or '')
        return

    lines = parse(a.lang)
    if a.sample:
        os.makedirs(a.sample, exist_ok=True)
        events = {'lead': ('launch', 'split_fastest_big', 'stop', 'finish_fastest', 'filler_drive'),
                  'colour': ('colour_fastest', 'colour_stop', 'pace_podium', 'colour_chat'),
                  'both': ('split_fastest_big', 'stop', 'colour_chat', 'finish_fastest')}[a.sample_role]
        pool_lines = lines + names_lines(a.lang)
        if a.sample_events:
            events = tuple(e.strip() for e in a.sample_events.split(','))
        picks = [x for e in events for x in [y for y in pool_lines if y['e'] == e][:a.sample_count]]
        docs = []
        for spec in a.sample_voices.split(','):
            if spec == 'booth':                           # (each line in its own commentator's voice, one file)
                docs += [(spec, x, ssml(voices[x['v']]['name'], x['energy'], x['t'], voices[x['v']].get('params'),
                                        role=x['v'])) for x in picks]
                continue
            name, params = voice_spec(spec)
            docs += [(spec, x, ssml(name, x['energy'], x['t'], params)) for x in picks]
        chars = sum(billable(d) for _v, _x, d in docs)
        print('%d samples, %d characters' % (len(docs), chars))
        if a.dry_run:
            return
        key = key_of(a.key_file)
        per_voice = {}
        for v, x, d in docs:
            data = synth(key, d)
            add_usage(billable(d))
            per_voice.setdefault(v, []).append(data)
            time.sleep(a.gap)
        for v, parts in per_voice.items():            # (one file per voice, its lines one after another)
            with open(os.path.join(a.sample, re.sub(r'[^A-Za-z0-9-]+', '_', v) + '.mp3'), 'wb') as f:
                f.write(b''.join(parts))
        print('samples in', a.sample)
        return

    if not a.no_names:
        nl = names_lines(a.lang)
        if a.names_limit:
            keep_sids = []
            for x in nl:
                if x['sid'] not in keep_sids:
                    keep_sids.append(x['sid'])
            keep_sids = set(keep_sids[:a.names_limit])
            nl = [x for x in nl if x['sid'] in keep_sids]
        lines += nl
    # (a line with a number in it: its pieces are what is recorded)
    lines += [p for x in lines for p in (pieces(x) or ()) if 'slot' not in p]
    folder = out_folder(a.lang)
    os.makedirs(os.path.join(folder, 'names'), exist_ok=True)
    todo = []
    for x in lines:
        if not x.get('piece') and SLOT.search(x['t']):   # (its pieces are recorded instead)
            continue
        f = file_of(x, voices)
        if a.no_new_names and x.get('sid'):
            continue
        if not os.path.exists(os.path.join(folder, f)):
            v = voices[x['v']]
            todo.append((x, f, ssml(v['name'], x['energy'], x['t'], v.get('params'), role=x['v'], speak=v.get('lang'),
                                    lock=v.get('lock'), base=v.get('prosody'))))
    if a.limit:
        todo = todo[:a.limit]
    chars = sum(billable(d) for _x, _f, d in todo)
    month = load_usage().get(time.strftime('%Y-%m'), 0)
    print('%d lines in the bank (%d of them names), %d to record: %d characters (this month so far: %d, budget %d); '
          'about %d min' % (len(lines), sum(1 for x in lines if x.get('sid')), len(todo), chars, month, a.budget,
                            len(todo) * a.gap / 60 / max(1, a.workers)))
    if a.dry_run:
        return
    if a.bank_only:                       # (nothing recorded: bank.json again, every clip measured again)
        keep = write_bank(a.lang, lines, voices)
        print('bank.json: %d lines, %.1f min of speech' % (len(keep), sum(x['ms'] for x in keep) / 60000.0))
        return
    if month + chars > a.budget:
        sys.exit('Over the budget: nothing recorded. Use --limit or --budget, or wait for next month.')
    key = key_of(a.key_file)
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock, done = threading.Lock(), [0]
    polished = {}

    def one(item):
        x, f, d = item
        t0 = time.monotonic()
        if x['v'] == 'reporter':          # (her WAV, the stage's sound on, then an MP3 like the others)
            data = on_stage(synth(key, d, fmt=REPORTER_FORMAT), seed=int(f.split('-')[-1][:6], 16))
        else:
            data = synth(key, d)
        with open(os.path.join(folder, f), 'wb') as fh:
            fh.write(data)
        if True:                          # (trimmed and levelled as all the others: polish.py, every language)
            try:
                import polish
                polish.set_lang(a.lang)
                if polish.clip(os.path.join(folder, f), x['v']):
                    with lock:
                        polished[f] = x['v']
            except Exception as e:        # (no ffmpeg: as recorded; polish.py later)
                print('  polish: %s' % e, flush=True)
        with lock:
            add_usage(billable(d))
            done[0] += 1
            if done[0] % 50 == 0 or done[0] == len(todo):
                print('  %d / %d' % (done[0], len(todo)), flush=True)
        time.sleep(max(0.0, a.gap - (time.monotonic() - t0)))

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
        for r in pool.map(one, todo):
            pass
    if polished:                          # (polish.py's record of what is done: these too)
        import polish
        polish.set_lang(a.lang)
        got = polish.load_done()
        got.update(polished)
        with open(polish.DONE, 'w', encoding='utf-8') as fh:
            json.dump(got, fh, separators=(',', ':'))
    keep = write_bank(a.lang, lines, voices)
    print('bank.json: %d lines, %.1f min of speech' % (len(keep), sum(x['ms'] for x in keep) / 60000.0))


if __name__ == '__main__':
    main()
