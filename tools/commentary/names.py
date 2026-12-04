"""Drivers' names for WATCH's commentary (the user, 30 Nov 2026: "one can record names for everyone currently in the
world ranking (some usernames can be of foreign language so maybe you can learn how to pronounce?)").

Each driver in the world ranking (the public API) gets a few lines of the lead's with their name in them (KINDS:
joining their run, at the start, away, coming to the finish), so the commentator says "Let's join Németh Roland" as
FIFA's do. How a name is said:
  - SAY in names_say.txt: a hand-written pronunciation (Steam id or name -> spoken), first;
  - else the rules: team prefixes and tags dropped ([GFnR], VBR_, TNG-), junk numbers dropped (Letar6000 -> Letar),
    camelCase and underscores split, a jumble of consonants spelled out (sbrdn -> S B R D N), a real two-word name
    from a country with its own language said in it (<lang>: hu-HU Németh Roland), the rest read as English.
A default name ("Driver 12345") or one that comes out empty gets no lines.

    python tools/commentary/names.py --list        every driver and how their name will be said (to check)
    python tools/commentary/names.py               -> tools/commentary/en/names.json (record.py records them)
"""
import argparse
import hashlib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://acrdaily.com'
# English (1 Dec 2026, the S0 recast: "I want pronounciation of drivers on world ranking and 4 its different variation.
# I want commentators to refer to them once in a while (at least once while they are driving)"; "Jimmie should also
# record the world ranking and 3-4 different variations"): VARIANTS of each kind per driver, picked from many, in the
# voice of KIND_VOICE ('drive' / 'cdrive': said while they drive, commentator.Booth._name_drive)
KINDS = {
    'join': ['Let\'s join {n} on the stage.', 'Here\'s {n}, out on the stage now.', 'Over to {n} now.',
             'Let\'s see how {n} is getting on.', 'And now, it\'s {n}.', 'Let\'s pick up {n} out on the stage.',
             'We\'re with {n} now.', 'Time to check in on {n}.', 'Here\'s {n}, already out there.',
             'Let\'s ride along with {n} for a bit.', 'Now we join {n}.', 'Our cameras are with {n} now.'],
    'drive': ['{n}, really pushing now.', 'This is {n}, and it\'s looking committed.', '{n} is right on it here.',
              'Look at {n} go!', 'Still flat out for {n}.', '{n} is having a real go at this stage.',
              'Nice and smooth from {n} through here.', 'Come on, {n}, keep it going!',
              '{n}, finding a rhythm now.', 'Plenty of speed from {n}.', '{n} is not hanging around!',
              'That\'s {n}, attacking every corner.'],
    'start': ['{n} is on the start line.', 'And here\'s {n}, ready to go.', '{n} is lined up at the start.',
              '{n}, waiting for the lights.', 'Next up, it\'s {n}.', '{n} rolls up to the start.',
              'At the start line now, {n}.', 'Deep breaths for {n} at the start.'],
    'go': ['And {n} is away!', '{n} is off and running!', 'There goes {n}!', 'And we\'re off with {n}!',
           'Away goes {n}!', '{n} launches off the line!', 'Go, go, go, {n}!', 'And {n} is on the way!'],
    'finish': ['Here comes {n} to the finish!', 'And here\'s {n} at the finish!', '{n}, bringing it home!',
               '{n} crosses the line!', 'Into the finish, it\'s {n}!', 'And that\'s {n} home!',
               '{n} stops the clock!', 'Through the finish goes {n}!'],
    # (the day's #1 named on the studio's board: "the studio talking about the day's leader by name")
    'top': ['{n} is top of the board today.', 'The time to beat today belongs to {n}.', '{n} sets the pace today.',
            'Leading the way today, it\'s {n}.', 'Everybody\'s chasing {n} today.', 'Top of the pile today, {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    # (the studio's pages between cars, talked through by name: commentator.Booth._studio_page; the user, 1 Dec 2026:
    # "why dont commentators mention player names at all? There is a leaderboard and stuff"): the board's 2nd and 3rd
    # (David), one more of the top ten, a sector's quickest, the quickest through the key stretch shown (Ava)
    'second': ['{n} is second.', 'In second place, {n}.', 'Then it\'s {n} in second.', '{n} sits second for now.',
               'Second on the board, {n}.'],
    'third': ['{n} is third.', 'Rounding out the top three, {n}.', 'Third place belongs to {n}.',
              'And {n} completes the podium.', 'In third, it\'s {n}.'],
    'board': ['Don\'t forget {n}, right up there too.', 'Keep an eye on {n} on this board.',
              '{n} has a very tidy time in there.', 'A strong run from {n} as well.',
              'I like the time {n} has set.'],
    'sector': ['{n} owns that sector.', 'Fastest through there, {n}.', 'Nobody beats {n} in that sector.',
               'That sector belongs to {n}.', '{n} is the quickest there.'],
    'stretch': ['{n} is quickest through this bit.', 'Look at the line {n} takes here.',
                '{n} carries the most speed through here.', 'This is where {n} makes the difference.',
                'Watch {n} through this part. So committed.'],
    'interview': ['Our reporter has just spoken to {n}!','Down at the stage, Jimmie has caught up with {n}!',
                  "Jimmie's been chatting with {n}!", 'Jimmie grabbed a word with {n}!',
                  'Down at the stage, Jimmie is with {n}!'],
    # RANKED TV's winner of a session (ig_rtv, commentator.Booth._ranked)
    'winner': ['And the winner of the session is {n}!', '{n} takes the session!', '{n} wins it! What a session!',
               'The session goes to {n}!', 'Congratulations, {n}! Session winner!'],
    # Ava's (the analyst) while they drive, and after their finish
    'cdrive': ['{n} is making this look easy.', 'I like what I\'m seeing from {n}.', 'Very clean so far from {n}.',
               '{n} is reading the road really well.', 'Watch the hands on {n}. So calm.', '{n} is carrying great speed.',
               'You can tell {n} has done some homework on this stage.', '{n} is being brave through here, David.',
               'Smart driving from {n}. Not a wasted meter.', '{n} has found a real rhythm.'],
    'cfinish': ['Good drive from {n}.', 'A solid run from {n}, David.', '{n} will be pleased with that.',
                'That\'s a run {n} can be proud of.', 'Well driven, {n}.', '{n} gave it everything there.'],
    # Jimmie's (the reporter) with the driver beside him
    'rep': ['Thanks, David! I\'m here with {n}!', 'I\'ve just grabbed {n}, fresh out of the car!',
            'Thanks, guys! {n} is right here with me!', 'I caught up with {n} at the finish!',
            'Big smile on {n} down here!', 'I\'ve got {n} with me at the stage!', '{n} came straight over to see us!',
            'Thanks, David! I\'ve just been speaking to {n}!'],
}
KIND_VOICE = {'cdrive': 'colour', 'cfinish': 'colour', 'rep': 'reporter', 'board': 'colour', 'sector': 'colour',
              'stretch': 'colour'}
VARIANTS = {'top': 2, 'interview': 2, 'cfinish': 2, 'winner': 2, 'second': 3, 'third': 3, 'board': 2, 'sector': 2,
            'stretch': 2}      # (the rest: 4 each)
VARIANTS_N = 4
# the other languages' lines (record.LANG_VOICES); a name is never "he" or "she" (the lines fit anyone)
KINDS_BY = {'en': KINDS, 'fr': {
    'join': ['Rejoignons {n} sur la spéciale.', 'Voici {n}, en pleine spéciale.', 'Direction {n} maintenant.',
             'Voyons comment ça se passe pour {n}.', 'Et maintenant, place à {n}.'],
    'start': ['{n} attend le départ.', '{n} est en place sur la ligne de départ.', 'Au départ maintenant, {n}.'],
    'go': ['Et c\'est parti pour {n} !', '{n} s\'élance !', 'Top départ pour {n} !'],
    'finish': ['Voici {n} à l\'arrivée !', 'Et voilà {n} sur la ligne d\'arrivée !', '{n} boucle la spéciale !'],
    'top': ['{n} est en tête du classement aujourd\'hui.', 'Le temps à battre aujourd\'hui appartient à {n}.',
            '{n} donne le rythme aujourd\'hui.', 'En tête aujourd\'hui, c\'est {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Notre reporter vient de parler avec {n} !', 'Au bord de la spéciale, notre reporter a retrouvé {n} !', 'Notre reporter a discuté avec {n} !'],
}, 'it': {
    'join': ['Andiamo da {n} sulla prova.', 'Ecco {n}, in piena prova speciale.', 'Passiamo a {n}.',
             'Vediamo come va per {n}.', 'E adesso tocca a {n}.'],
    'start': ['{n} attende il via.', 'Sulla linea di partenza c\'è {n}.', 'Al via adesso, {n}.'],
    'go': ['Via! Tocca a {n}!', 'Scatta {n}!', 'Ecco che parte {n}!'],
    'finish': ['Ecco {n} al traguardo!', 'Ed ecco {n} all\'arrivo!', '{n} porta a casa la prova!'],
    'top': ['{n} è in testa alla classifica oggi.', 'Il tempo da battere oggi è di {n}.', '{n} detta il ritmo oggi.',
            'Al comando oggi c\'è {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Il nostro inviato ha appena parlato con {n}!', 'A bordo prova, il nostro inviato ha raggiunto {n}!', 'Il nostro inviato ha fatto due chiacchiere con {n}!'],
}, 'ja': {
    'join': ['{n}の走りを見てみましょう。', 'ステージ上の{n}です。', 'ここで{n}に切り替えます。',
             '{n}の様子はどうでしょうか。', 'さあ、{n}です。'],
    'start': ['{n}がスタートラインにつきました。', 'さあ、{n}、スタートを待ちます。', 'スタート地点には{n}。'],
    'go': ['{n}、スタート！', '{n}、行ったー！', '{n}が飛び出していきました！'],
    'finish': ['{n}がフィニッシュへ！', 'さあ{n}、ゴールです！', '{n}、フィニッシュラインに帰ってきた！'],
    'top': ['今日のトップは{n}です。', '今日のターゲットタイムは{n}。', '今日のペースを作っているのは{n}。',
            '首位に立つのは{n}です。'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['リポーターが{n}に話を聞いてきました！', 'ステージ脇で、リポーターが{n}をつかまえました！', 'リポーターが{n}とお話ししてきました！'],
}, 'de': {
    'join': ['Schauen wir zu {n} auf der Prüfung.', 'Hier ist {n}, gerade auf der Strecke.', 'Wir schalten zu {n}.',
             'Mal sehen, wie es bei {n} läuft.', 'Und jetzt: {n}.'],
    'start': ['{n} steht am Start.', 'Am Start jetzt: {n}.', '{n} wartet auf das Startsignal.'],
    'go': ['Und {n} ist unterwegs!', 'Los geht es für {n}!', 'Da fliegt {n} davon!'],
    'finish': ['Hier kommt {n} ins Ziel!', 'Und da ist {n} im Ziel!', '{n} bringt sie nach Hause!'],
    'top': ['{n} führt heute die Wertung an.', 'Die Zeit, die es heute zu schlagen gilt, gehört {n}.',
            '{n} gibt heute das Tempo vor.', 'An der Spitze heute: {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Unser Reporter hat gerade mit {n} gesprochen!', 'An der Strecke hat unser Reporter {n} getroffen!', 'Unser Reporter hat sich mit {n} unterhalten!'],
}, 'es': {
    'join': ['Vamos con {n} en el tramo.', 'Aquí está {n}, en pleno tramo.', 'Pasamos a {n}.',
             'Veamos cómo le va a {n}.', 'Y ahora, turno de {n}.'],
    'start': ['{n} espera la salida.', 'En la línea de salida, {n}.', 'Turno de salida para {n}.'],
    'go': ['¡Y sale {n}!', '¡Arranca {n}!', '¡Allá va {n}!'],
    'finish': ['¡Aquí llega {n} a meta!', '¡Y ahí está {n} en la llegada!', '¡{n} cruza la meta!'],
    'top': ['{n} lidera la clasificación hoy.', 'El tiempo a batir hoy es de {n}.', '{n} marca el ritmo hoy.',
            'En cabeza hoy, {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['¡Nuestro reportero acaba de hablar con {n}!', '¡A pie de tramo, nuestro reportero ha pillado a {n}!', '¡Nuestro reportero ha charlado con {n}!'],
}, 'pt': {
    'join': ['Vamos com {n} na especial.', 'Aqui está {n}, em plena especial.', 'Vamos para {n} agora.',
             'Vamos ver como está {n}.', 'E agora é a vez de {n}.'],
    'start': ['{n} aguarda a largada.', 'Na linha de largada, {n}.', 'Hora da largada para {n}.'],
    'go': ['E lá vai {n}!', 'Largou {n}!', 'Partiu, {n}!'],
    'finish': ['Lá vem {n} para a chegada!', 'E aí está {n} na chegada!', '{n} cruza a linha de chegada!'],
    'top': ['{n} lidera a classificação hoje.', 'O tempo a ser batido hoje é de {n}.', '{n} dita o ritmo hoje.',
            'Na liderança hoje, {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Nosso repórter acabou de falar com {n}!', 'Na beira da especial, nosso repórter encontrou {n}!', 'Nosso repórter bateu um papo com {n}!'],
}, 'zh': {
    'join': ['我们来看{n}在赛段上的表现。', '这是{n}，正在赛段上飞驰。', '镜头切换到{n}。', '看看{n}跑得怎么样。',
             '现在轮到{n}。'],
    'start': ['{n}已经来到起点。', '起点线上是{n}。', '{n}正在等待发车。'],
    'go': ['{n}出发了！', '{n}冲出去了！', '{n}，起步！'],
    'finish': ['{n}冲向终点！', '{n}到达终点！', '{n}冲过终点线！'],
    'top': ['今天领跑的是{n}。', '今天要挑战的目标时间属于{n}。', '{n}主导着今天的节奏。', '今天排名第一的是{n}。'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['我们的记者刚刚采访了{n}！', '在赛段边，我们的记者找到了{n}！', '我们的记者刚和{n}聊了聊！'],
}, 'pl': {
    'join': ['Na trasie: {n}.', 'Teraz zobaczmy, jak jedzie {n}.', 'Przełączamy się. Kierowca: {n}.',
             'Sprawdźmy, jak idzie. Na odcinku {n}.', 'A teraz {n}.'],
    'start': ['Na starcie: {n}.', 'Przy linii startu stoi {n}.', 'Czeka na start: {n}.'],
    'go': ['Rusza {n}!', 'I startuje {n}!', 'Pojechał! {n} na trasie!'],
    'finish': ['Na mecie: {n}!', 'I jest na mecie {n}!', 'Linię mety przecina {n}!'],
    'top': ['Dziś prowadzi {n}.', 'Czas do pobicia dziś ustanowił {n}.', 'Tempo dziś dyktuje {n}.',
            'Na czele dzisiaj: {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Nasza reporterka właśnie rozmawiała z kierowcą. Oto {n}!', 'Przy trasie nasza reporterka złapała kierowcę: {n}!', 'Reporterka ma dla nas rozmowę. Kierowca: {n}!'],
}, 'hu': {
    'join': ['Nézzük: {n} a gyorsaságin.', 'Itt van {n}, épp a pályán.', 'Kapcsoljuk: {n}.',
             'Lássuk, hogy halad. A pályán: {n}.', 'És most: {n}.'],
    'start': ['A rajtnál: {n}.', 'A rajtvonalnál áll: {n}.', 'Rajtra vár: {n}.'],
    'go': ['Elrajtolt: {n}!', 'Indul: {n}!', 'Rajt! Megy {n}!'],
    'finish': ['Célba ér: {n}!', 'És itt van a célban: {n}!', 'Áthajt a célvonalon: {n}!'],
    'top': ['Ma az élen: {n}.', 'A mai megverendő idő tulajdonosa: {n}.', 'Ma {n} diktálja a tempót.',
            'Az első helyen ma: {n}.'],
    # (TV's reporter: the booth hands over with the driver's name, tvshow.Reporter)
    'interview': ['Riporterünk épp beszélt egy versenyzővel: {n}!', 'A pálya szélén riporterünk elcsípett valakit: {n}!', 'Riporterünk interjút készített. A versenyző: {n}!'],
}}
# The languages recast as English's three (record.LANG_VOICES: David, Ava and Jimmie; the user, 2 Dec 2026, "Do fully
# language by language"): every kind English has, several of each per driver (picks), each said by its own voice
# (KIND_VOICE: Ava's while they drive and at the finish, Jimmie's beside them). DEFAULT: how a default name ("Driver
# 66534") is said, its digits one by one.
KINDS_FULL = {'fr': {
    'join': ['Rejoignons {n} sur la spéciale.', 'Voici {n}, en pleine spéciale.', 'Direction {n} maintenant.',
             'Voyons comment ça se passe pour {n}.', 'Et maintenant, place à {n}.', 'Allons retrouver {n} sur la spéciale.',
             'On est avec {n} maintenant.', 'Petit tour du côté de {n}.', 'Voici {n}, déjà lancé.',
             'Faisons un bout de route avec {n}.', 'On rejoint {n}.', 'Nos caméras sont avec {n} maintenant.'],
    'drive': ['{n} attaque fort maintenant.', 'C\'est {n}, et ça a l\'air engagé.', '{n} est à fond ici.',
              'Regardez-moi {n} !', 'Toujours à fond pour {n}.', '{n} se donne vraiment sur cette spéciale.',
              'Tout en douceur de la part de {n} ici.', 'Allez, {n}, continue !', '{n} trouve son rythme.',
              'Beaucoup de vitesse pour {n}.', '{n} ne traîne pas !', 'C\'est {n}, qui attaque chaque virage.'],
    'start': ['{n} attend le départ.', '{n} est en place sur la ligne de départ.', 'Au départ maintenant, {n}.',
              '{n} attend le signal.', 'Le prochain, c\'est {n}.', '{n} s\'avance jusqu\'au départ.',
              'Sur la ligne de départ, {n}.', 'On respire un grand coup pour {n} au départ.'],
    'go': ['Et c\'est parti pour {n} !', '{n} s\'élance !', 'Top départ pour {n} !', 'Et voilà {n} lancé !',
           'Ça y est, {n} est parti !', '{n} jaillit de la ligne !', 'Allez, allez, {n} !', 'Et {n} est en route !'],
    'finish': ['Voici {n} à l\'arrivée !', 'Et voilà {n} sur la ligne d\'arrivée !', '{n} boucle la spéciale !',
               '{n} franchit la ligne !', 'À l\'arrivée, c\'est {n} !', 'Et {n} est rentré !', '{n} arrête le chrono !',
               'Et {n} passe l\'arrivée !'],
    'top': ['{n} est en tête du classement aujourd\'hui.', 'Le temps à battre aujourd\'hui appartient à {n}.',
            '{n} donne le rythme aujourd\'hui.', 'En tête aujourd\'hui, c\'est {n}.',
            'Tout le monde court après {n} aujourd\'hui.', 'Tout en haut aujourd\'hui, {n}.'],
    'second': ['{n} est deuxième.', 'En deuxième position, {n}.', 'Ensuite, c\'est {n}, deuxième.',
               '{n} est deuxième pour l\'instant.', 'Deuxième au classement, {n}.'],
    'third': ['{n} est troisième.', 'Pour compléter le top trois, {n}.', 'La troisième place est pour {n}.',
              'Et {n} complète le podium.', 'En troisième, c\'est {n}.'],
    'board': ['N\'oublions pas {n}, tout là-haut aussi.', 'Gardez un œil sur {n} dans ce classement.',
              '{n} a un temps très propre là-dedans.', 'Une belle spéciale de {n} aussi.',
              'J\'aime bien le temps de {n}.'],
    'sector': ['Ce secteur appartient à {n}.', 'Le plus rapide là-dedans, {n}.', 'Personne ne bat {n} dans ce secteur.',
               'Ce secteur, c\'est {n}.', '{n} est le plus rapide à cet endroit.'],
    'stretch': ['{n} est le plus rapide sur ce passage.', 'Regardez la trajectoire de {n} ici.',
                '{n} passe ici avec le plus de vitesse.', 'C\'est ici que {n} fait la différence.',
                'Regardez {n} dans ce passage. Tellement engagé.'],
    'interview': ['Notre reporter vient de parler avec {n} !', 'Au bord de la spéciale, Jimmie a retrouvé {n} !',
                  'Jimmie a discuté avec {n} !', 'Jimmie a pu dire un mot à {n} !', 'Au bord de la spéciale, Jimmie est avec {n} !'],
    'winner': ['Et le vainqueur de la session, c\'est {n} !', '{n} remporte la session !', '{n} gagne ! Quelle session !',
               'La session revient à {n} !', 'Félicitations, {n} ! Vainqueur de la session !'],
    'cdrive': ['{n} rend ça facile.', 'J\'aime ce que je vois de {n}.', 'Très propre jusqu\'ici pour {n}.',
               '{n} lit vraiment bien la route.', 'Regardez les mains de {n}. Tellement calme.', '{n} porte beaucoup de vitesse.',
               'On sent que {n} a bien préparé cette spéciale.', '{n} est courageux ici, David.',
               'Un pilotage intelligent de {n}. Pas un mètre de perdu.', '{n} a trouvé un vrai rythme.'],
    'cfinish': ['Belle spéciale de {n}.', 'Une spéciale solide de {n}, David.', '{n} sera content de ça.',
                'Une spéciale dont {n} peut être fier.', 'Bien piloté, {n}.', '{n} a tout donné là.'],
    'rep': ['Merci, David ! Je suis avec {n} !', 'Je viens d\'attraper {n}, tout juste sorti de la voiture !',
            'Merci, les amis ! {n} est juste là avec moi !', 'J\'ai retrouvé {n} à l\'arrivée !',
            'Un grand sourire pour {n} ici !', 'J\'ai {n} avec moi sur la spéciale !', '{n} est venu tout droit nous voir !',
            'Merci, David ! Je viens de parler avec {n} !'],
}}
KINDS_FULL['ja'] = {
    'join': ['{n}の走りを見てみましょう。', 'ステージ上の{n}です。', 'ここで{n}に切り替えます。', '{n}の様子はどうでしょうか。',
             'さあ、{n}です。', 'ステージ上の{n}を追いましょう。', '今は{n}と一緒です。', '{n}をチェックしましょう。',
             'すでに走っている{n}です。', 'しばらく{n}の走りに同行しましょう。', '{n}に合流します。', 'カメラは{n}をとらえています。'],
    'drive': ['{n}、攻めています！', 'これが{n}、気合いが入っています。', '{n}、ここは全開です。', '見てください、{n}！',
              '{n}、まだ全開！', '{n}、このステージに全力です。', '{n}、ここはスムーズ。', 'いけ、{n}、その調子！',
              '{n}、リズムをつかんできました。', '{n}、スピードがあります。', '{n}、ためらいがありません！',
              '{n}、すべてのコーナーを攻めています。'],
    'start': ['{n}がスタートラインにつきました。', 'さあ、{n}、スタートを待ちます。', 'スタート地点には{n}。',
              '{n}、合図を待っています。', '次は{n}です。', '{n}がスタートへ進みます。', 'スタートラインに{n}。',
              'スタートで深呼吸、{n}。'],
    'go': ['{n}、スタート！', '{n}、行ったー！', '{n}が飛び出していきました！', 'そして{n}、出発！', 'さあ{n}、走り出した！',
           '{n}、ラインから飛び出す！', 'いけいけ、{n}！', '{n}、走り出しました！'],
    'finish': ['{n}がフィニッシュへ！', 'さあ{n}、ゴールです！', '{n}、フィニッシュラインに帰ってきた！', '{n}がラインを越えた！',
               'フィニッシュに飛び込んだのは{n}！', '{n}、帰ってきました！', '{n}、タイムを止めた！', '{n}がフィニッシュを通過！'],
    'top': ['今日のトップは{n}です。', '今日のターゲットタイムは{n}。', '今日のペースを作っているのは{n}。', '首位に立つのは{n}です。',
            'みんなが今日追いかけているのは{n}。', '今日の一番上は{n}。'],
    'second': ['2位は{n}。', '2番手に{n}。', '続いて2位、{n}。', '{n}が今のところ2位。', '順位表の2位は{n}。'],
    'third': ['3位は{n}。', 'トップスリーを締めくくるのは{n}。', '3位は{n}のもの。', 'そして{n}が表彰台を完成させます。',
              '3位には{n}。'],
    'board': ['{n}も忘れてはいけません。', 'この順位表では{n}に注目です。', '{n}はとてもきれいなタイムです。',
              '{n}もいい走りでした。', '{n}のタイム、好きですね。'],
    'sector': ['そのセクターは{n}のものです。', 'そこで最速は{n}。', 'そのセクターで{n}に勝てる人はいません。',
               'あのセクターは{n}。', 'そこでは{n}が一番速いです。'],
    'stretch': ['この区間は{n}が最速です。', 'ここでの{n}のラインを見てください。', 'ここを一番速く抜けるのは{n}です。',
                'ここで{n}が差をつけます。', 'この区間の{n}を見てください。思い切りがいい。'],
    'interview': ['リポーターが{n}に話を聞いてきました！', 'ステージ脇で、ジミーが{n}をつかまえました！',
                  'ジミーが{n}とお話ししてきました！', 'ジミーが{n}に一言もらいました！', 'ステージ脇で、ジミーが{n}と一緒です！'],
    'winner': ['セッションの勝者は{n}！', '{n}がセッションを制しました！', '{n}の勝利！なんというセッション！',
               'セッションは{n}のもの！', 'おめでとう、{n}！セッション優勝！'],
    'cdrive': ['{n}、簡単そうに見せますね。', '{n}の走り、いいですね。', 'ここまで{n}はとてもクリーン。',
               '{n}は道をよく読んでいます。', '{n}の手元を見てください。とても落ち着いています。', '{n}、いいスピードを保っています。',
               '{n}はこのステージをよく研究してきましたね。', '{n}、ここは勇敢です、デイビッドさん。',
               '{n}の賢い走り。1メートルも無駄がありません。', '{n}、本当のリズムを見つけました。'],
    'cfinish': ['{n}、いい走りでした。', '{n}の堅実な走りですね、デイビッドさん。', '{n}も満足でしょう。',
                '{n}が誇れる走りです。', 'よく走りました、{n}。', '{n}、全部出し切りました。'],
    'rep': ['ありがとう、デイビッド！{n}と一緒です！', '車から降りたばかりの{n}をつかまえました！',
            'ありがとう！{n}がここにいます！', 'フィニッシュで{n}に会えました！', 'こちら、{n}が満面の笑みです！',
            'ステージで{n}と一緒です！', '{n}がまっすぐ会いに来てくれました！', 'ありがとう、デイビッド！今{n}と話しました！'],
}
KINDS_FULL['pl'] = {        # (the name in the nominative: after a colon, or as the subject)
    'join': ['Na trasie: {n}.', 'Teraz zobaczmy, jak jedzie {n}.', 'Przełączamy się. Kierowca: {n}.',
             'Sprawdźmy, jak idzie. Na odcinku {n}.', 'A teraz {n}.', 'Na odcinku jest już {n}.', 'Jesteśmy z kierowcą: {n}.',
             'Zaglądamy na trasę. Jedzie {n}.', 'Już na trasie: {n}.', 'Przejedźmy się kawałek. Za kierownicą {n}.',
             'Dołączamy. Na trasie {n}.', 'Nasze kamery pokazują: {n}.'],
    'drive': ['Mocno atakuje {n}.', 'To {n}, i widać zaangażowanie.', 'Pełny gaz! To {n}.', 'Patrzcie, jak jedzie {n}!',
              'Wciąż na pełnym gazie: {n}.', 'Daje z siebie wszystko na tym odcinku {n}.', 'Płynnie tutaj jedzie {n}.',
              'Dawaj, dawaj! Jedzie {n}!', 'Łapie rytm {n}.', 'Dużo prędkości! To {n}.', 'Nie zwalnia {n}!',
              'Atakuje każdy zakręt {n}.'],
    'start': ['Na starcie: {n}.', 'Przy linii startu stoi {n}.', 'Czeka na start: {n}.', 'Czeka na sygnał {n}.',
              'Następny: {n}.', 'Podjeżdża do startu {n}.', 'Na linii startu teraz: {n}.', 'Głęboki oddech na starcie. To {n}.'],
    'go': ['Rusza {n}!', 'I startuje {n}!', 'Pojechał! {n} na trasie!', 'Jedzie {n}!', 'I ruszył! To {n}!',
           'Wystrzelił z linii startu {n}!', 'Dawaj, dawaj! Jedzie {n}!', 'Już w drodze: {n}!'],
    'finish': ['Na mecie: {n}!', 'I jest na mecie {n}!', 'Linię mety przecina {n}!', 'Dojeżdża do mety {n}!',
               'Na metę wpada {n}!', 'Jest w domu! {n}!', 'Zatrzymuje zegar {n}!', 'Przez metę przejeżdża {n}!'],
    'top': ['Dziś prowadzi {n}.', 'Czas do pobicia dziś ustanowił {n}.', 'Tempo dziś dyktuje {n}.', 'Na czele dzisiaj: {n}.',
            'Dziś wszyscy gonią tego kierowcę: {n}.', 'Na samej górze dzisiaj: {n}.'],
    'second': ['Drugie miejsce: {n}.', 'Na drugiej pozycji {n}.', 'Dalej, na drugim miejscu, {n}.',
               'Na razie drugi jest {n}.', 'Drugi w tabeli: {n}.'],
    'third': ['Trzecie miejsce: {n}.', 'Pierwszą trójkę zamyka {n}.', 'Trzecie miejsce zajmuje {n}.',
              'I podium uzupełnia {n}.', 'Na trzecim miejscu {n}.'],
    'board': ['Nie zapominajmy, wysoko jest też {n}.', 'W tej tabeli warto obserwować kierowcę: {n}.',
              'Bardzo czysty czas ma tu {n}.', 'Mocny przejazd zaliczył też {n}.', 'Podoba mi się czas, który ustanowił {n}.'],
    'sector': ['Ten sektor należy do kierowcy: {n}.', 'Najszybszy tam: {n}.', 'Nikt nie pokonał w tym sektorze kierowcy: {n}.',
               'Ten sektor wygrał {n}.', 'Najszybszy w tym miejscu jest {n}.'],
    'stretch': ['Najszybszy na tym fragmencie jest {n}.', 'Zobaczcie, jaką linię jedzie tu {n}.',
                'Najwięcej prędkości przenosi tu {n}.', 'Tutaj różnicę robi {n}.',
                'Patrzcie na ten fragment. Jedzie {n}. Pełne zaangażowanie.'],
    'interview': ['Nasz reporter właśnie rozmawiał z kierowcą. Oto {n}!', 'Przy trasie Jimmie złapał kierowcę: {n}!',
                  'Jimmie ma dla nas rozmowę. Kierowca: {n}!', 'Jimmie zamienił słowo z kierowcą: {n}!',
                  'Przy odcinku jest z Jimmiem kierowca: {n}!'],
    'winner': ['A zwycięzca sesji to {n}!', 'Sesję wygrywa {n}!', 'Wygrywa {n}! Co za sesja!', 'Sesja dla kierowcy: {n}!',
               'Gratulacje! Zwycięzca sesji: {n}!'],
    'cdrive': ['Sprawia, że to wygląda łatwo: {n}.', 'Podoba mi się, jak jedzie {n}.', 'Bardzo czysto do tej pory jedzie {n}.',
               'Świetnie czyta drogę {n}.', 'Spójrzcie na ręce. To {n}. Pełen spokój.', 'Świetną prędkość niesie {n}.',
               'Widać, że odrobił lekcje z tego odcinka {n}.', 'Odważnie tu jedzie {n}, Davidzie.',
               'Mądra jazda. To {n}. Ani metra straty.', 'Prawdziwy rytm złapał {n}.'],
    'cfinish': ['Dobry przejazd. To był {n}.', 'Solidny przejazd, Davidzie. Za kierownicą {n}.', 'Będzie zadowolony {n}.',
                'Z tego przejazdu może być dumny {n}.', 'Dobrze pojechane. Brawo, {n}.', 'Dał z siebie wszystko {n}.'],
    'rep': ['Dzięki, Davidzie! Jest ze mną {n}!', 'Właśnie złapałem kierowcę prosto z auta: {n}!',
            'Dzięki! Tuż obok mnie stoi {n}!', 'Na mecie spotkałem kierowcę: {n}!', 'Wielki uśmiech tutaj na dole! To {n}!',
            'Jest ze mną na odcinku {n}!', 'Prosto do nas przyszedł {n}!', 'Dzięki, Davidzie! Właśnie rozmawiałem z kierowcą: {n}!'],
}
DEFAULT = {'en': 'Driver', 'fr': 'Pilote', 'ja': 'ドライバー', 'pl': 'Kierowca'}
LANGS = {'fr': 'fr-FR', 'be': 'fr-FR', 'it': 'it-IT', 'hu': 'hu-HU', 'pt': 'pt-PT', 'br': 'pt-BR', 'es': 'es-ES',
         'de': 'de-DE', 'at': 'de-DE', 'pl': 'pl-PL', 'cz': 'cs-CZ', 'ar': 'es-AR', 'cl': 'es-ES'}
PREFIX = re.compile(r'^(?:VBR|TNG|EXR|ZZT|BVR|MSC|GFnR|BP|LBR|3 TS|SRR|RFRO|NTF|CQS)(?:[ _.\-]+|(?=[A-Z]))', re.I)


def fetch():
    out, page = [], 1
    while True:
        req = urllib.request.Request('%s/api/v1/ranking?page=%d' % (SITE, page), headers={'User-Agent': 'acr-daily-commentary'})
        with urllib.request.urlopen(req, timeout=30) as r:
            rows = json.load(r).get('rows') or []
        out += rows
        if len(rows) < 100:
            return out
        page += 1


def load_say():
    say = {}
    p = os.path.join(HERE, 'names_say.txt')
    if os.path.exists(p):
        for line in open(p, encoding='utf-8'):
            line = line.rstrip('\n')
            if not line.strip() or line.startswith('#') or '\t' not in line:
                continue
            k, v = line.split('\t', 1)
            say[k.strip()] = v.strip()
    return say


def is_default(name):
    return bool(re.match(r'^Driver \d+$', name.strip()))


def leet(w):
    if re.search(r'[a-z]', w, re.I) and re.search(r'\d', w) and not re.search(r'\d{2,}', w):
        return w.translate(str.maketrans({'1': 'i', '0': 'o', '3': 'e', '4': 'a', '5': 's', '7': 't'}))
    return w


def rule_say(name, country, lang='en'):
    """-> (spoken text for record.py's {shown|spoken} or plain, or None for no lines)."""
    s = html.unescape(name)
    s = re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', s)                 # [GFnR], (FR)
    s = ''.join(ch for ch in s if unicodedata.category(ch)[0] in 'LNZ' or ch in " .-_'")
    s = s.strip()
    s = PREFIX.sub('', s).strip()
    if s and lang == 'ja' and re.search(r'[぀-ヿ一-鿿]', s):
        return s                                                  # (Japanese script: the Japanese voice reads it)
    if not s or re.search(r'[぀-ヿ一-鿿]', s):
        return None                                               # (Japanese script: names_say.txt only)
    words = []
    for w in re.split(r'[\s_.\-]+', s):
        if not w:
            continue
        w = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', w)                 # camelCase
        for part in w.split():
            part = re.sub(r'\d{2,}$', '', part)                    # Letar6000 -> Letar
            part = leet(part)
            part = re.sub(r'\d+$', '', part) if re.search(r'[a-z]', part, re.I) else part
            if not part:
                continue
            if not re.search(r'[aeiouyáéíóöőúüűàèìòùâêîôûãõäëïåæø]', part, re.I) and len(part) <= 6:
                part = ' '.join(part.upper())                     # sbrdn -> S B R D N
            elif part.isupper() and len(part) > 1:
                part = part.capitalize()
            words.append(part)
    if not words:
        return None
    spoken = ' '.join(words)
    real = len(words) >= 2 and all(re.match(r'^[A-ZÁÉÍÓÖŐÚÜŰÀÈÌÒÙÂÊÎÔÛÃÕÇ][\w\'.]*$', w, re.U) for w in words[:2])
    tag = LANGS.get((country or '').lower()[:2])
    if real and tag and not tag.startswith(lang + '-') and not re.search(r'\d', spoken):
        return '%s:%s' % (tag, spoken)
    return spoken


def say_of(row, say, lang='en'):
    sid, name = str(row.get('steamId') or ''), row.get('name') or ''
    if is_default(name):
        # (no name of their own: "Driver 66534" said digit by digit, the way it shows; the user, 1 Dec 2026: every
        # player's name said)
        return (DEFAULT[lang] + ' ' + ' '.join(re.sub(r'\D', '', name))) if lang in DEFAULT else None
    v = say.get(sid) or say.get(name)
    if v is not None and not (lang == 'ja' and re.search(r'[぀-ヿ一-鿿]', name)):
        return v or None                                          # (an empty override: no lines)
    return rule_say(name, row.get('country'), lang)


# the languages whose names are recorded at full depth (several lines of every kind): French only; the others one
# line of each of their 6 kinds (the user, 4 Dec 2026: "it doesn't need to be as complex as english"; ja and pl
# in full were ~2.4M characters each)
FULL_ON = {'fr'}


def pick(sid, kind, lang='en'):
    opts = KINDS_BY[lang][kind]
    return opts[int(hashlib.sha1(('%s|%s' % (sid, kind)).encode()).hexdigest(), 16) % len(opts)]


def picks(sid, kind, lang='en'):
    """English (and a recast language, KINDS_FULL): the driver's VARIANTS of this kind, different lines, the same every
    run (by their Steam id)."""
    if lang != 'en' and lang not in FULL_ON:
        return [pick(sid, kind, lang)]
    opts = (KINDS_FULL.get(lang) or KINDS_BY[lang])[kind]
    order = sorted(opts, key=lambda t: hashlib.sha1(('%s|%s|%s' % (sid, kind, t)).encode()).hexdigest())
    return order[:min(len(opts), VARIANTS.get(kind, VARIANTS_N))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--from-file', help='the ranking as JSON (rows), not fetched')
    ap.add_argument('--lang', default='en', choices=sorted(KINDS_BY))
    a = ap.parse_args()
    rows = json.load(open(a.from_file, encoding='utf-8-sig')) if a.from_file else fetch()
    say = load_say()
    out = []
    for r in rows:
        sp = say_of(r, say, a.lang)
        name = html.unescape(r.get('name') or '').strip()
        if a.list:
            print('%s\t%s\t%s\t%s' % (r.get('steamId'), r.get('country') or '-', name, sp if sp else '(none)'))
        if not sp or not r.get('steamId'):
            continue
        token = '{%s|%s}' % (name.replace('{', '').replace('}', '').replace('|', '/'), sp)
        if a.lang == 'en' or a.lang in FULL_ON:   # (several of each kind: a list)
            kinds = KINDS if a.lang == 'en' else KINDS_FULL[a.lang]
            lines = {k: [t.replace('{n}', token) for t in picks(r['steamId'], k, a.lang)] for k in kinds}
        else:
            lines = {k: pick(r['steamId'], k, a.lang).replace('{n}', token) for k in KINDS_BY[a.lang]}
        out.append({'sid': str(r['steamId']), 'name': name, 'lines': lines})
    if not a.list:
        os.makedirs(os.path.join(HERE, a.lang), exist_ok=True)
        p = os.path.join(HERE, a.lang, 'names.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=0)
        print('%d drivers with lines -> %s' % (len(out), p))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
