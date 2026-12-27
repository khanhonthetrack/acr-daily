"""The story's voices, with Azure AI Speech: every line of client/acr_daily/storyscript.py said by its character's voice,
one MP3 each, into client/acr_daily/story/voice/<line id>.mp3. The app plays a line's file as soon as it is there; a line
without one stays a subtitle. A line is named by its speaker and a hash of its words: one reworded is a new line, and its
old file goes with --tidy.

    python tools/story/record.py --lines             docs/story-lines.md written: every line, who says it and how (no key)
    python tools/story/record.py --dry-run           what is missing, and its characters (no key)
    python tools/story/record.py --sample DIR        three lines in each candidate voice, to DIR, to choose from
    python tools/story/record.py [--who gareth]      record what is missing
    python tools/story/record.py --tidy              the files of lines no longer in the script removed

The key: AZURE_SPEECH_KEY in the environment (never an argument, never printed); its region: AZURE_SPEECH_REGION, else
uksouth. The free tier takes 20 requests a minute: GAP_S apart; a 429 waits as Azure says.
"""
import argparse
import os
import sys
import time
import urllib.error
import urllib.request
from xml.sax.saxutils import escape, quoteattr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'client'))
from acr_daily import storyscript  # noqa: E402

VOICE_DIR = os.path.join(ROOT, 'client', 'acr_daily', 'story', 'voice')
LINES_MD = os.path.join(ROOT, 'docs', 'story-lines.md')
FORMAT = 'audio-24khz-96kbitrate-mono-mp3'
GAP_S = 3.2
# who: (the voice, others worth hearing beside it (--sample), rate, pitch). Not heard yet: the first --sample decides.
# Ava is WATCH's own Ava, as on the air. The Welsh voices read English with their own sounds, or not at all: listen first
VOICES = {
    'dan': ('en-GB-Ollie:DragonHDLatestNeural', ('en-GB-RyanNeural', 'en-GB-ThomasNeural'), '-3%', None),
    'danv': ('en-GB-Ollie:DragonHDLatestNeural', ('en-GB-RyanNeural', 'en-GB-ThomasNeural'), '-9%', '-4%'),
    'gareth': ('cy-GB-AledNeural', ('en-GB-ElliotNeural', 'en-GB-OliverNeural'), '-6%', '-6%'),
    'signe': ('sv-SE-SofieNeural', ('sv-SE-HilleviNeural', 'en-GB-Ada:DragonHDLatestNeural'), '-4%', None),
    'ava': ('en-US-Ava:DragonHDLatestNeural', (), '-4%', None),
    'avatv': ('en-US-Ava:DragonHDLatestNeural', (), '+4%', '+2%'),
    'mikko': ('fi-FI-HarriNeural', (), '-8%', '-4%'),
    'lasse': ('sv-SE-MattiasNeural', (), '-10%', '-6%'),
    'helen': ('en-GB-SoniaNeural', ('en-GB-LibbyNeural', 'en-GB-Ada:DragonHDLatestNeural'), '-4%', '-3%'),
    'vaughan': ('cy-GB-NiaNeural', ('en-GB-OliviaNeural', 'en-GB-AbbiNeural'), '-5%', '-4%'),
    'amory': ('en-GB-ThomasNeural', ('en-GB-EthanNeural',), '-8%', '-5%'),
    'alastair': ('en-GB-RyanNeural', ('en-GB-ElliotNeural',), None, '-2%'),
    'ron': ('en-GB-NoahNeural', ('en-GB-AlfieNeural',), None, None),
    'brandt': ('de-DE-Florian:DragonHDLatestNeural', ('de-DE-ConradNeural',), '-6%', '-3%'),
    'owenbro': ('en-GB-AlfieNeural', ('cy-GB-AledNeural',), '+8%', '+10%'),
    'control': ('en-GB-EthanNeural', (), None, None),
    'nurse': ('cy-GB-NiaNeural', ('en-GB-HollieNeural',), None, None),
}


def missing(who=None):
    return [x for x in storyscript.lines() if (not who or x['who'] == who) and not os.path.exists(os.path.join(VOICE_DIR, x['id'] + '.mp3'))]


def ssml(voice, line):
    _v, _others, rate, pitch = VOICES[line['who']]
    body = escape(line['text'])
    if line['quiet']:
        body = '<prosody volume="-35%%" rate="-12%%">%s</prosody>' % body
    attrs = ''.join(' %s=%s' % (k, quoteattr(v)) for k, v in (('rate', rate), ('pitch', pitch)) if v)
    if attrs:
        body = '<prosody%s>%s</prosody>' % (attrs, body)
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-GB"><voice name=%s>'
            '<lang xml:lang="en-GB">%s</lang></voice></speak>') % (quoteattr(voice), body)


def say(key, region, voice, line):
    """One line's MP3 (bytes). Raises RuntimeError with Azure's answer."""
    req = urllib.request.Request('https://%s.tts.speech.microsoft.com/cognitiveservices/v1' % region, data=ssml(voice, line).encode('utf-8'),
                                 headers={'Ocp-Apim-Subscription-Key': key, 'Content-Type': 'application/ssml+xml',
                                          'X-Microsoft-OutputFormat': FORMAT, 'User-Agent': 'story-voices'})
    for _try in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                got = r.read()
            if len(got) < 1000:
                raise RuntimeError('nothing said (does %s speak English?)' % voice)
            return got
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise RuntimeError('Azure %d: %s' % (e.code, e.read()[:200].decode('utf-8', 'replace') or e.reason))
            time.sleep(int(e.headers.get('Retry-After') or 10))
    raise RuntimeError('Azure keeps saying wait (429)')


def write_lines():
    """docs/story-lines.md: every line in the story's order, for whoever records it."""
    rows = storyscript.lines()
    by = {}
    for x in rows:
        by.setdefault(x['who'], []).append(x)
    out = ['# DON\'T STOP: the lines to record', '',
           'Made by `python tools/story/record.py --lines` from `client/acr_daily/storyscript.py`: change the words there, not here.', '',
           '%d lines, %s characters. A recording is `client/acr_daily/story/voice/<id>.mp3`; the app plays it as soon as it is there.'
           % (len(rows), format(sum(len(x['text']) for x in rows), ',')), '',
           'The interview between the chapters (Q and A) is typed on the screen and never heard: whose voice asks is the story.', '',
           '## The voices', '', '| Who | Lines | Characters | How | Voice to try first |', '|---|---|---|---|---|']
    for who, xs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        out.append('| %s | %d | %d | %s | `%s` |' % (storyscript.CAST[who][0], len(xs), sum(len(x['text']) for x in xs), storyscript.CAST[who][2],
                                                   VOICES[who][0]))
    where = None
    for x in rows:
        if (x['chapter'], x['scene']) != where:
            if where is None or where[0] != x['chapter']:
                out += ['', '## Chapter %d: %s' % (x['chapter'], next(c['title'] for c in storyscript.CHAPTERS if c['n'] == x['chapter']))]
            where = (x['chapter'], x['scene'])
            out += ['', '### ' + x['scene'], '']
        how = ', '.join(w for w, on in (('whispered', x['quiet']), ('on the radio', x['radio'])) if on)
        out.append('- **%s**%s: %s `%s`' % (storyscript.CAST[x['who']][0], ' (%s)' % how if how else '', x['text'], x['id']))
    with open(LINES_MD, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('%s: %d lines' % (os.path.relpath(LINES_MD, ROOT), len(rows)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--lines', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--tidy', action='store_true')
    ap.add_argument('--sample', metavar='DIR')
    ap.add_argument('--who', choices=sorted(VOICES))
    a = ap.parse_args()
    if a.lines:
        return write_lines()
    if a.tidy:
        want = {x['id'] + '.mp3' for x in storyscript.lines()}
        for name in sorted(os.listdir(VOICE_DIR)) if os.path.isdir(VOICE_DIR) else ():
            if name.endswith('.mp3') and name not in want:
                os.remove(os.path.join(VOICE_DIR, name))
                print('removed', name)
        return None
    todo = missing(a.who)
    if a.dry_run:
        for who in VOICES:
            xs = [x for x in todo if x['who'] == who]
            if xs:
                print('%-9s %4d lines %6d characters  %s' % (who, len(xs), sum(len(x['text']) for x in xs), VOICES[who][0]))
        print('%d lines, %d characters, about %d minutes' % (len(todo), sum(len(x['text']) for x in todo), len(todo) * (GAP_S + 1.2) // 60 + 1))
        return None
    key, region = os.environ.get('AZURE_SPEECH_KEY', '').strip(), os.environ.get('AZURE_SPEECH_REGION', '').strip() or 'uksouth'
    if not key:
        raise SystemExit('AZURE_SPEECH_KEY is not set in this window.')
    jobs = []
    if a.sample:
        os.makedirs(a.sample, exist_ok=True)
        for who, (first, others, _r, _p) in VOICES.items():
            if a.who and who != a.who:
                continue
            xs = sorted((x for x in storyscript.lines() if x['who'] == who), key=lambda x: abs(len(x['text']) - 75))[:3]
            for v in (first,) + tuple(others):
                jobs += [(v, x, os.path.join(a.sample, '%s_%s_%d.mp3' % (who, v.split(':')[0], n))) for n, x in enumerate(xs, 1)]
    else:
        os.makedirs(VOICE_DIR, exist_ok=True)
        jobs = [(VOICES[x['who']][0], x, os.path.join(VOICE_DIR, x['id'] + '.mp3')) for x in todo]
    bad = 0
    for n, (voice, line, path) in enumerate(jobs, 1):
        t = time.monotonic()
        try:
            got = say(key, region, voice, line)
        except (RuntimeError, OSError) as e:
            bad += 1
            print('%d/%d %s: %s' % (n, len(jobs), os.path.basename(path), e))
            if 'Azure 401' in str(e) or 'Azure 403' in str(e):
                raise SystemExit('The key or its region is refused.')
            continue
        with open(path + '.tmp', 'wb') as f:
            f.write(got)
        os.replace(path + '.tmp', path)
        print('%d/%d %s' % (n, len(jobs), os.path.basename(path)))
        time.sleep(max(0.0, GAP_S - (time.monotonic() - t)))
    if bad:
        raise SystemExit('%d not recorded: run it again.' % bad)
    return None


if __name__ == '__main__':
    main()
