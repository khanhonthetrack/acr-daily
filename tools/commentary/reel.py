"""A listening reel of the recorded commentary: picked lines and drivers' names one after another in one MP3, with
the words in reel.txt beside it (to check the voices and the pronunciations without the game).

    python tools/commentary/reel.py OUT_DIR [--names N]"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANG = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--lang=')), 'en')   # (--lang=fr: that language's)
BANK = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'client', 'acr_daily', 'commentary', LANG) if LANG == 'en' \
    else os.path.join(HERE, 'recorded', LANG)                # (record.out_folder)
EVENTS = ['welcome', 'intro_followup', 'loc_montecarlo', 'stage_turini', 'wx_storm', 'tod_dusk', 'launch',
          'split_fastest_small', 'pace_podium', 'big_moment', 'colour_moment', 'stop', 'colour_stop', 'moving_again',
          'jump', 'funny_drive', 'colour_funny', 'stage_hafren_n', 'stage_vargasen', 'stage_thierache', 'stage_london',
          'final_km', 'finish_fastest', 'colour_fastest']
TRICKY = ['uzuramcrae', 'Németh Roland', 'SyakeBiscuit', 'Kimi Häkkinen', 'Szőcs Szilárd', 'João Mendes',
          'Pierfrancesco Santacroce', 'ルカシェンコ', 'マウスブンブン星人だ', 'TNG.henka.andersson', 'Kovács Gábor',
          'DECANTER Romain', 'Gaspard Jallat', 'Sota Ito', 'EXR_Letar6000', 'oldtimer44', 'osiek', 'Pedrofff86',
          'Fehér Szabolcs', 'Régis Gosselin', 'ptilouis46', 'Giulio Turatti', 'sarukaiseki031', 'Charles Eclerc']


# --together: the two talking to each other (14_together.txt) and some of their chats (15/16_banter.txt)
TOGETHER = [('welcome_named', 'intro_reply'), ('welcome_tv_named', 'intro_reply'), ('stop', 'ask_moment', 'colour_stop'),
            ('finish_podium', 'ask_finish', 'colour_finish'), ('ask_chat', 'colour_chat', 'ack_colour'),
            ('colour_funny', 'ack_funny'), ('colour_ask', 'lead_answer'), ('split_fastest_big', 'colour_good')]
TOGETHER += [('scream_bad', 'stop'), ('scream_good', 'finish_fastest'), ('scream_air', 'jump'),
             ('funny_drive', 'laugh_colour'), ('colour_funny', 'laugh_lead'), ('welcome_christmas', 'intro_reply'),
             ('signoff', 'signoff_reply')]
SCENES = ['cookies', 'cracker_joke', 'secret_santa', 'friday_takeaway', 'gerald_back', 'not_woken_up', 'cookies', 'tea_or_coffee', 'the_trees_win', 'tape', 'snowman', 'cinnamon_buns', 'sheep',
          'crossword', 'joke_codriver', 'favorite_word', 'had_their_coffee', 'custard_tarts', 'gerald_the_plant']


def together(out, bank):
    rnd = random.Random(3)
    by, scenes = {}, {}
    for x in bank['lines']:
        if x.get('sc'):
            scenes.setdefault(x['sc'], []).append(x)
        else:
            by.setdefault(x['e'], []).append(x)
    parts, words = [], []
    for run in TOGETHER:
        for e in run:
            xs = by.get(e) or []
            if e in ('split_fastest_big', 'stop', 'finish_podium'):   # (his line that names her, when there is one)
                her = (bank.get('voices', {}).get('colour', {}).get('label') or 'Sonia').title()
                xs = [x for x in xs if her in x['t']] or xs
            if xs:
                x = rnd.choice(xs)
                parts.append(x['f'])
                words.append('[%s] %s' % (e, x['t']))
        words.append('')
    for sc in SCENES:
        for x in sorted(scenes.get(sc) or (), key=lambda y: y['n']):
            parts.append(x['f'])
            words.append('[scene %s, %s] %s' % (sc, 'Davis' if x['v'] == 'lead' else 'Sonia', x['t']))
        words.append('')
    return parts, words


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    bank = json.load(open(os.path.join(BANK, 'bank.json'), encoding='utf-8'))
    if '--together' in sys.argv:
        parts, words = together(out, bank)
        with open(os.path.join(out, 'commentary-together.mp3'), 'wb') as f:
            for p in parts:
                f.write(open(os.path.join(BANK, p), 'rb').read())
        with open(os.path.join(out, 'commentary-together.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(words) + '\n')
        print(len(parts), 'clips ->', out)
        return
    by = {}
    for x in bank['lines']:
        by.setdefault(x['e'], []).append(x)
    rnd = random.Random(7)
    parts, words = [], []
    for e in EVENTS:
        if by.get(e):
            x = rnd.choice(by[e])
            parts.append(x['f'])
            words.append('[%s] %s' % (e, x['t']))
    names = {d['name']: d for d in bank.get('names', {}).values()}
    for n in TRICKY:
        d = names.get(n)
        if d:
            for kind in ('join', 'finish'):
                x = d['lines'].get(kind)
                if x:
                    parts.append(x['f'])
                    words.append('[name: %s] %s' % (n, x['t']))
    with open(os.path.join(out, 'commentary-reel.mp3'), 'wb') as f:
        for p in parts:
            f.write(open(os.path.join(BANK, p), 'rb').read())
    with open(os.path.join(out, 'commentary-reel.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join('%d. %s' % (i + 1, w) for i, w in enumerate(words)) + '\n')
    print(len(parts), 'clips ->', out)


if __name__ == '__main__':
    main()
