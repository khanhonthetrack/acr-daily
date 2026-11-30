"""A listening reel of the recorded commentary: picked lines and drivers' names one after another in one MP3, with
the words in reel.txt beside it (to check the voices and the pronunciations without the game).

    python tools/commentary/reel.py OUT_DIR [--names N]"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'client', 'acr_daily', 'commentary', 'en')
EVENTS = ['welcome', 'intro_followup', 'loc_montecarlo', 'stage_turini', 'wx_storm', 'tod_dusk', 'launch',
          'split_fastest_small', 'pace_podium', 'big_moment', 'colour_moment', 'stop', 'colour_stop', 'moving_again',
          'jump', 'funny_drive', 'colour_funny', 'stage_hafren_n', 'stage_vargasen', 'stage_thierache', 'stage_london',
          'final_km', 'finish_fastest', 'colour_fastest']
TRICKY = ['uzuramcrae', 'Németh Roland', 'SyakeBiscuit', 'Kimi Häkkinen', 'Szőcs Szilárd', 'João Mendes',
          'Pierfrancesco Santacroce', 'ルカシェンコ', 'マウスブンブン星人だ', 'TNG.henka.andersson', 'Kovács Gábor',
          'DECANTER Romain', 'Gaspard Jallat', 'Sota Ito', 'EXR_Letar6000', 'oldtimer44', 'osiek', 'Pedrofff86',
          'Fehér Szabolcs', 'Régis Gosselin', 'ptilouis46', 'Giulio Turatti', 'sarukaiseki031', 'Charles Eclerc']


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    bank = json.load(open(os.path.join(BANK, 'bank.json'), encoding='utf-8'))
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
