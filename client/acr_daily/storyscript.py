"""DON'T STOP: the story mode's script (the plot, who is who and why: docs/story-mode.md). Every word the player reads or,
later, hears is in this file; what does something with them is story.py.

A scene is a list of beats (say, pic, cue, cut, music, sfx, card, title, wait, ask, flag); a stage is a list of events, on(metres
along its route, or 'line' / 'finish', *beats). when='lasse' / '!lasse' / 'a&!b': only with those flags of the save.

A line's id is its speaker and a hash of its words (line_id): its recording is story/voice/<id>.mp3, played when it is
there. Reworded lines are new lines, so an old recording is never played over new words. English only.
"""
import hashlib
import re

TITLE = "DON'T STOP"
TAGLINE = 'Someone else will.'
WARNING = ("This is a thriller for adults. It has murder, bodies, manipulation, strong language and grief, sudden loud "
           "sounds, figures in the road and moments when your lights go out.")
WARNING2 = ("The scares never touch your steering, your brakes or your car. You can soften them or switch them off, here "
            "or at any time in the story's settings. Every scene can be skipped.")

# who: (the name over the words, colour, 'voice': how it is to be spoken, for the recording)
CAST = {
    'dan': ('DANIEL', 'F4F4F5', 'Daniel Kerr, 34. English, dry, tired. Makes a joke where an answer should be. Never as calm as he sounds.'),
    'danv': ('DANIEL', 'B8B8C0', 'Daniel, telling it. Close to the microphone, low, no hurry.'),
    'gareth': ('GARETH', '7FD1AE', 'Gareth Pryce, 55, mid Wales. Warm, funny, unhurried. When he goes flat, it is worse than shouting. His "There we are, then" is a door being closed gently.'),
    'signe': ('SIGNE', '8EC5FF', 'Signe Falk, 32, Swedish. Precise and amused: she says exactly what she means. She never raises her voice.'),
    'ava': ('AVA', 'FF9FB2', 'Ava, 32. Quick, warm, clever; asks more than she tells. Privately a trace of mid Wales, more of it as the '
                             'story goes on, until she says "There we are, then" just as Gareth does.'),
    'avatv': ('AVA, ON AIR', 'FF9FB2', 'Ava live on television: bright, polished, every trace of an accent gone.'),
    'mikko': ('MIKKO', 'E8D28A', 'Mikko Aaltola, 38, Finnish. Few words. In chapter 5 he is badly hurt and does not hide it.'),
    'lasse': ('LASSE', 'E0B48A', 'Lasse Ek, 68, Swedish. A retired driver, kind, a little deaf.'),
    'helen': ('HELEN', 'CDB4F6', 'Helen Marsh, 54, the rally director. Correct, exhausted. A secret in every pause.'),
    'vaughan': ('DI VAUGHAN', 'C9CDD6', 'Detective Inspector Rhian Vaughan, 45, Welsh. Patient. Lets people finish.'),
    'amory': ('DR AMORY', 'C9CDD6', 'Dr Philip Amory, 74, English. Charming until he sees Gareth.'),
    'alastair': ('ALASTAIR', 'FFC46B', 'Alastair Kerr in 1993, 37, English. Charm like a good coat. Never doubts anything aloud.'),
    'ron': ('RON', 'C9CDD6', "Ron Tully, Alastair's co-driver in 1993, 40, Londoner. Decent, and not brave."),
    'brandt': ('BRANDT, ON THE RADIO', 'C9CDD6', 'Roland Brandt in 1993, 38, German. Ice.'),
    'owenbro': ('GARETH, 22', '7FD1AE', 'Gareth in 1993, 22. Screaming over an engine, in the rain.'),
    'control': ('RALLY CONTROL', 'C9CDD6', 'A tired man on a radio.'),
    'nurse': ('NURSE', 'C9CDD6', 'A nurse, 50, Welsh. Kind, busy.'),
    'q': ('Q', '85858E', None),          # (typed, never spoken: whose voice it is, is the story)
    'a': ('A', 'F4F4F5', None),
    'text': ('', 'D4D4D8', None),        # (words on the screen, nobody's)
}


# ---------------------------------------------------------------------- the beats
def say(who, text, **o):
    return dict(o, do='say', who=who, text=text)


def pic(name, **o):
    """A place: the set of that name, played in the game's own engine (cinesets.py); its photograph (story/pics/<name>.jpg,
    taken in the game) shown wherever it can't be built."""
    return dict(o, do='pic', name=name)


def cue(name, **o):
    """Something people or cars do on the set now: one of its moves (cinesets.py)."""
    return dict(o, do='cue', name=name)


def cut(name, **o):
    """The camera on one of the set's own shots, by its name."""
    return dict(o, do='cut', name=name)


def music(name, **o):
    return dict(o, do='music', name=name)


def sfx(name, **o):
    return dict(o, do='sfx', name=name)


def title(big, small='', **o):
    return dict(o, do='title', big=big, small=small)


def wait(s, **o):
    return dict(o, do='wait', s=s)


def card(kind, **o):
    """A thing to read: 'phone' (from, words), 'paper' (picture name), 'data' (rows), 'count' (car)."""
    return dict(o, do='card', kind=kind)


def ask(key, text, *options, **o):
    return dict(o, do='ask', key=key, text=text, options=[list(x) for x in options])


def flag(name, value=True, **o):
    return dict(o, do='flag', name=name, value=value)


def dark(s, level=0.93, **o):
    """The lights go: the picture darkened for s seconds, or until the car is `until` metres along (level 0..1). keep: part
    of the story, there with the scares off as well (softer)."""
    return dict(o, do='dark', s=s, level=level)


def hush(on=True, **o):
    """The co-driver says nothing at all: the game's own pace notes off (True), back on (False)."""
    return dict(o, do='hush', on=on)


def figure(kind, **o):
    """Somebody (or something) on the road at this event's place. kind: 'back', 'face', 'board', 'line' (a row, their
    backs turned), 'car', 'cardead', 'tent', 'candles'. off: metres right of the road's middle; show: seen once the car
    is this near; gone: taken away once it is this near (none: it stays); keep: part of the story, there with the scares
    off as well."""
    return dict({'off': 0.0, 'show': 170.0, 'gone': None}, **dict(o, do='figure', kind=kind))


def on(at, *beats, **o):
    """An event of a stage: at metres, 'line' (standing at the start) or 'finish'. alt: the other place it can be, drawn
    once per attempt; scare: left out with the scares off; scares: 'on' for words that speak of them, 'off' for what is said
    in their place to who has them off."""
    return dict({'at': at, 'beats': list(beats), 'alt': None, 'scare': False, 'scares': None, 'when': None}, **o)


def interview(n, *lines):
    """Between the chapters: typed on black, a car going past, the count going up."""
    out = [music('interview'), pic('black'), sfx('pass'), card('count', car=n), wait(1.2)]
    for who, text in lines:
        out.append(say(who, text))
    return out + [wait(0.8)]


# ---------------------------------------------------------------------- 1. WAVING
C1 = {
    'id': 'c1', 'n': 1, 'title': 'WAVING', 'place': 'MONTE CARLO', 'date': 'JANUARY 2026', 'pic': 'mc_street',
    'about': "The first rally of the season. Fourteen below, sheet ice on the Turini, and a man on a hotel balcony waving at "
             "the crowd.",
    'goal': 10, 'rally': 'mc',
    'open': interview(
        3,
        ('q', 'Can you tell me your name?'),
        ('a', 'Daniel Kerr.'),
        ('q', 'Good. And what do you do, Daniel?'),
        ('a', 'I drive rally cars.'),
        ('q', 'Okay. I need you to keep talking to me. Can you do that?'),
        ('a', "I think so. I'm really cold."),
        ('q', 'I know you are. Tell me about Monte Carlo.'),
        ('a', 'Which part?'),
        ('q', 'The night Roland died.')) + [
        title('1', 'WAVING'),
        music('cold'), pic('mc_service'),
        say('danv', "January. Monte Carlo, the first night of the season. I had a quick car, a ring in my pocket and a woman who trusted me. By November I'd wasted all three."),
        say('signe', "You're hiding."),
        say('dan', "I'm resting."),
        say('signe', 'Behind your own car.'),
        say('dan', "It's a very restful car. How's Mikko?"),
        say('signe', 'Wonderful. He hates the tyres, he hates the ice, and he hates France.'),
        say('dan', 'And me?'),
        say('signe', 'You have your own list.'),
        say('danv', "That was Signe. She was a co-driver, just not mine. She read the notes for Mikko Aaltola, who I'd spent ten years trying to beat. And then she came home to me."),
        say('signe', 'He thinks I tell you our secrets in my sleep.'),
        say('dan', "You do. It's all in Swedish."),
        say('signe', 'So what do you do?'),
        say('dan', 'I nod.'),
        say('signe', 'Five years, Daniel. You could learn some.'),
        say('dan', 'After the season.'),
        say('signe', 'Did you find my note?'),
        say('dan', 'In my helmet. Long left, opens, very late right, eighty. What road is that?'),
        say('signe', 'First letters, Daniel.'),
        say('dan', 'What?'),
        say('signe', "You'll get there. You always do. You're just late."),
        say('signe', 'Gareth. Bring him back in one piece, please.'),
        say('gareth', 'Which piece?'),
        cue('signe goes'),
        say('danv', "I'd bought the ring in June. I was waiting for the right moment. We'd had a lot of right moments since June."),
        sfx('phone'),
        card('phone', who='AVA', words='Good luck tonight. Come and find me after. A x'),
        say('gareth', "Who's that?"),
        say('dan', "Nobody. It's the telly. They want an interview."),
        say('gareth', 'Do they always put a kiss on it?'),
        say('dan', "It's France."),
        say('gareth', "Helmet on, then. We're out in ten."),
    ],
    'stages': [{
        'id': 'c1s1', 'name': 'TURINI', 'stageId': 'MonteCarloS1BolleneCut2Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_CLOUDS', 'start': 20 * 3600 + 1800, 'music': 'drive1',
        'say': "The first stage of the year, at night. It's dry down here and sheet ice at the top.",
        'events': [
            on('line', say('avatv', "That's twenty cars through, and nobody's put a foot wrong. And I can't even reverse park!")),
            on(180, say('gareth', "Steady away. The ice is at the top. Down here it's only being polite.")),
            on(900, say('gareth', "My brother loved this road. He said you don't drive it, you negotiate.")),
            on(1500, say('dan', 'Did he do the Monte, then?'), say('gareth', "Once. Nineteenth. You'd have thought he'd won the war.")),
            on(2500, say('gareth', "Your dad won this twice, didn't he?"), say('dan', 'Three times, if you asked him.')),
            on(3250, say('dan', 'Love.'), say('gareth', 'You what?'), say('dan', "Signe's note. The first letters. It says love."),
               say('gareth', 'Five years, and the boy can read.')),
            on(4260, figure('back', off=0.6, show=190, gone=17), sfx('sting1'), dark(1.6), alt=5600, scare=True),
            on(4460, say('dan', 'Jesus! There was a man in the road!'), say('gareth', "Where? I didn't see anybody."), alt=5800, scare=True),
            on(5150, say('gareth', 'Are you sleeping all right? You look shattered, mate.')),
            on('finish', say('gareth', "That'll do nicely. Come on, I'm starving.")),
        ],
        'after': [
            music('cold'), pic('mc_street'),
            say('danv', "The whole rally stays in Sospel, which is one street and a hotel. By nine o'clock we were all out in the cold, drinking, looking at each other's cars."),
            say('gareth', 'Hang on. Is that Roland Brandt? Up on the balcony?'),
            say('signe', 'In his shirt?'),
            cut('roland'),
            say('gareth', "It's fourteen below!"),
            say('dan', "He's had a bottle and a half. He thinks he's the Pope."),
            say('signe', "Didn't he run your father's team?"),
            say('dan', 'Twenty years. He bought our house.'),
            say('signe', 'Then wave to him, you rude man.'),
            cue('everyone waves'),
            say('danv', 'So I waved. We all did. Forty of us, down there in the street, waving up at him and laughing.'),
            cue('they stop'), cut('roland'),
            say('signe', "He isn't stopping. Is he all right?"),
            say('dan', "He's fine. He'll go in when he's cold."),
            say('gareth', 'Maybe somebody should go up.'),
            say('dan', "It's a hotel, Gareth. There's a man whose job that is. Come on, I'm buying."),
            cue('they leave'), cut('roland'),
            say('danv', 'That was ten past nine. The police asked me three times. Not one of us looked back up.'),
            music('ava'), pic('mc_yard'),
            say('danv', "I'd told Signe I was having an early night. It was nearly five in the morning."),
            say('danv', "And there was the voice. You'd know it, it does the rallies on the telly. It had started in December, and I kept meaning to stop."),
            say('ava', "You should go. Somebody'll see you."),
            say('dan', 'In a minute.'),
            say('ava', 'You said that at three.'),
            say('dan', 'Your hands are like ice. Here. Have my jacket.'),
            say('ava', "What a gentleman. Oh. What's this?"),
            say('dan', "What's what?"),
            say('ava', 'Small. Square. Velvet.'),
            say('dan', "Ava, don't open that."),
            say('ava', "Too late. Oh, Dan. It's beautiful."),
            wait(0.9),
            say('ava', "It's not for me, is it?"),
            say('dan', 'No.'),
            say('ava', 'How long have you been carrying it about?'),
            say('dan', 'Since June.'),
            say('ava', "It's January."),
            say('dan', "I'm waiting for the right moment."),
            say('ava', "And this is what you do while you're waiting."),
            wait(0.8), sfx('glass'), wait(0.9),
            say('dan', 'What was that?'),
            say('ava', 'Glass. Round the front.'),
            say('dan', 'Should somebody go and look?'),
            say('ava', 'At five in the morning? Somebody else will sort it out. Come here and say goodnight to me.'),
            say('danv', 'I looked at my watch. It was ten to five.'),
        ],
    }, {
        'id': 'c1s2', 'name': "PRA D'ALART", 'stageId': 'MonteCarloS1BolleneCut3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 21 * 3600 + 900, 'music': 'drive2',
        'say': "The next night. Roland is dead, it's snowing on the pass, and the rally is going ahead.",
        'before': [
            music('cold'), pic('mc_morning'),
            say('danv', 'They found him at seven. The balcony door had locked behind him. His phone was on the bed. He could see it through the glass, all night.'),
            say('signe', "He got one pane out, at the end. By then his hands didn't work."),
            say('dan', 'But we saw him. We stood right there and waved.'),
            say('signe', 'He was not waving, Daniel.'),
            say('dan', 'How were we supposed to know that?'),
            say('signe', 'You shout up. Are you okay? And then you know.'),
            wait(0.8),
            say('dan', "Gareth? What've you done to your hand?"),
            say('gareth', 'What? Oh. Caught it in a door.'),
            say('dan', 'What door?'),
            say('gareth', 'Just a door. Leave it, Dan.'),
            say('signe', 'Forty people. I counted us. Forty people looked straight at him, and then we went to dinner.'),
            say('avatv', "Roland Brandt was seventy-one. The organisers say tonight's stages will go ahead as planned. It's what he would have wanted."),
            say('gareth', 'What he wanted was for somebody to open the bloody door.'),
        ],
        'events': [
            on(200, say('gareth', 'Do you ever think about packing it in?')),
            on(620, say('dan', "What, now? We're having a good rally.")),
            on(900, say('gareth', "Go home, Dan. Go home to Signe, while she's still there.")),
            on(1120, figure('face', off=-0.8, show=150, gone=16), sfx('sting2'), dark(2.2), scare=True, alt=1270),
            on(1420, say('dan', "What's that supposed to mean?")),
            on(1500, hush(True)),
            on(2150, say('dan', "Gareth? You've stopped reading. Gareth!")),
            on(2500, sfx('breath')),
            on(2900, hush(False), say('gareth', 'Sorry. I was just working out how long it takes. To freeze.')),
            on(3250, say('dan', "Don't."), say('gareth', "Seven hours, they reckon. He'd have heard us, you know. Down in the street, laughing.")),
            on(4045, dark(1.8), sfx('knock1'), scare=True, alt=4350),
            on('finish', say('gareth', "Don't mind me. I didn't sleep.")),
        ],
        'after': [
            music('low'), pic('mc_desk'),
            say('danv', "I couldn't sleep either. So I got the envelope out again."),
            say('danv', 'My dad died three years ago, and he left me a box. Trophies, mostly. Some cassettes. And this.'),
            card('paper', name='statement'),
            say('danv', "In 1993 a driver went off the road in Wales, in the dark. When that happens, somebody stands in the road with a red SOS board, and the next car stops. That's the rule."),
            say('danv', 'Forty-one cars went past. The next day, all forty-one crews signed this. It says there was no board.'),
            say('danv', "They signed in the order they'd gone past him. My dad's is the first name."),
            say('danv', "There are two more at the bottom. They're the witnesses. One of them is Roland Brandt."),
            say('danv', "The driver was called Owen Pryce. He was Gareth's brother."),
            say('danv', "I'd had it for three years. I sat next to Gareth every day. I was waiting for the right moment."),
        ],
    }],
}

# ---------------------------------------------------------------------- 2. SOMEBODY WILL STOP
C2 = {
    'id': 'c2', 'n': 2, 'title': 'SOMEBODY WILL STOP', 'place': 'SWEDEN', 'date': 'FEBRUARY 2026', 'pic': 'se_road',
    'about': "Nineteen below in Värmland. An old friend of your father's is driving the course car tonight, and he has "
             "something he'd like to tell you.",
    'goal': 8, 'rally': 'se',
    'open': interview(
        9,
        ('q', 'Can we go back to the window? The one you heard break.'),
        ('a', 'Okay.'),
        ('q', 'Who said somebody else would sort it out?'),
        ('a', 'Not me.'),
        ('q', 'Are you sure?'),
        ('a', 'No. It was me.'),
        ('q', 'Thank you. And the list. You had it for three years, and you saw Gareth every day.'),
        ('a', 'I was going to tell him.'),
        ('q', "Don't close your eyes, Daniel. Tell me about Sweden.")) + [
        title('2', 'SOMEBODY WILL STOP'),
        music('low'), pic('se_service'),
        say('danv', 'Sweden, three weeks later. Lasse Ek used to race against my dad. By then he was driving the course car, just ahead of us all, to see that the road was clear.'),
        say('lasse', 'Daniel! Come here, let me look at you. My God. Give you a cigarette and you are him.'),
        say('dan', 'So people keep telling me. How are you, Lasse?'),
        say('lasse', "Old. Coffee? My wife made it. She also counts my tablets, so if I die tonight it's entirely my own fault."),
        say('dan', "Nobody's dying tonight."),
        say('lasse', 'No. She would be furious.'),
        wait(0.6),
        say('lasse', 'I was sorry about Roland. I never liked him. But not like that.'),
        say('dan', 'I saw him up there. I thought he was waving.'),
        say('lasse', 'Yes. Well. That is what one thinks.'),
        say('lasse', 'Daniel. Your father and Roland and me, we did a bad thing once. In Wales. A long time ago.'),
        say('dan', 'What sort of thing?'),
        say('lasse', 'He never told you?'),
        say('dan', "He didn't talk much about Wales."),
        say('danv', "It was in my bag, in an envelope. I could have said, I know. It's two words. I just didn't want to hear the rest of it out loud."),
        say('lasse', 'Come and find me after the stage. I would like to say it to somebody while I can still remember it.'),
        say('dan', 'After the stage.'),
        cue('ava comes'), wait(2.8),
        say('ava', "There he is! Lasse, can I have your car for two minutes? We're putting a little camera on the dashboard."),
        say('lasse', 'As long as you film my good side.'),
        say('ava', 'Have you got one?'),
        say('ava', "And it's Daniel, isn't it? I don't think we've ever met."),
        say('dan', "No. I don't think we have."),
        say('ava', "Come here, Lasse. Look at the state of this scarf. You'll catch your death."),
        say('ava', 'I keep thinking about poor Roland. Stuck out there all night in his socks.'),
        say('lasse', 'Terrible. Just terrible.'),
        pic('se_woods'),
        say('signe', 'You got up again last night.'),
        say('dan', 'Sorry. Did I wake you?'),
        say('signe', 'You stand in the bathroom with the light off. For an hour. What do you do in there?'),
        say('dan', 'Not sleep.'),
        say('signe', 'Is it Roland?'),
        say('dan', "No. I don't know. Maybe."),
        say('signe', 'I read for a living, Daniel. I know when somebody has skipped a page.'),
        say('dan', "There isn't a page."),
        say('signe', 'Okay.'),
        wait(0.9),
        say('dan', 'Can we talk about it after the stage?'),
        say('signe', 'So there is a page.'),
        say('dan', 'After the stage. I promise.'),
        say('signe', "I'll wait by your car."),
    ],
    'stages': [{
        'id': 'c2s1', 'name': 'VARGÅSVÄGEN', 'stageId': 'SwedenS1VargasenCut3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_CLEAR', 'start': 21 * 3600, 'music': 'drive1',
        'say': 'Night, nineteen below. Lasse went through ahead of you, to see that the road is clear.',
        'stop': {'at': 5640, 'flag': 'lasse', 'before': 60, 'past': 160},
        'events': [
            on(200, say('gareth', 'Nineteen below. If we go off, we stay in the car and keep the engine on. Nobody goes for a walk.')),
            on(1200, say('gareth', 'What did Lasse want with you?'), say('dan', 'Nothing. Stories about my dad.')),
            on(1900, say('gareth', 'Good ones?'), say('dan', 'Old ones.')),
            on(3290, figure('back', off=-3.4, show=200, gone=20), sfx('whisper'), scare=True, alt=2420),
            on(3480, say('dan', 'There was somebody there! By the trees!'), say('gareth', "In this? There's nobody out there, Dan."),
               scare=True, alt=2610),
            on(5330, figure('car', off=5.2, show=420, keep=True, at=5640), say('gareth', 'Hazard lights. On the right, up there.')),
            on(5480, say('gareth', 'Keep going. Somebody else will stop.', key='keepgoing')),
            on(5830, say('dan', "That was Lasse's car.", when='!lasse')),
            on(6100, say('dan', 'Was he in it? Gareth, was he sitting in it?', when='!lasse')),
            on(6500, say('gareth', "I don't know. I was reading. Watch the road.", when='!lasse')),
            on(6350, say('gareth', 'You stopped.', when='lasse'), say('dan', 'Of course I stopped. He was unconscious.'),
               say('gareth', "I've sat next to a lot of drivers, Dan. There's no of course about it."), when='lasse'),
            on(7470, figure('face', off=0.4, show=220, gone=18), sfx('sting3'), dark(2.4), scare=True, alt=10260),
            on(7750, say('gareth', 'What? What is it?'), say('dan', 'Nothing. I thought I saw somebody.'), alt=10480, scare=True),
            on(9000, say('gareth', "They'll have sent somebody by now."), say('dan', 'Yeah. They will have.'), when='!lasse'),
            on(9000, say('dan', 'What did that cost us?'), say('gareth', "Ninety seconds. Best you'll ever spend."), when='lasse'),
            on('finish', say('gareth', "Don't wait up. I'm going for a walk."), say('dan', 'You said nobody goes for a walk.'), say('gareth', "I'll walk fast.")),
        ],
        'stopped': [
            music('low'), pic('se_road'), sfx('cardoor'),
            say('dan', "Lasse? Lasse! Gareth, he's not moving!"),
            say('gareth', "He's diabetic. His sugar's gone. There's a Coke in my door, give it here."),
            say('dan', 'Is he breathing?'),
            say('gareth', "He's breathing. Come on, old lad. Little sips. That's it."),
            say('lasse', 'My tablets. They are always in the door. The box is empty.'),
            say('dan', 'How long have you been sitting here?'),
            say('lasse', 'I put my lights on. I thought somebody would stop.'),
            say('danv', 'The next car came through while we were kneeling there. It slowed right down. I saw the driver look at us. Then he drove on.'),
            say('gareth', "That's the doctor now. He'll do. Go on, Dan, get back in."),
        ],
        'after': [
            music('cold'), pic('se_road', when='!lasse'), pic('se_saved', when='lasse'),
            say('danv', 'They found him at quarter to eleven, when they opened the road. Every car on the rally had been past him. All forty-three of us.', when='!lasse'),
            say('danv', "His sugar had dropped, and his tablets weren't in the car. So he put his hazard lights on, and sat there, and waited for somebody to stop.", when='!lasse'),
            pic('se_dead', when='!lasse'),
            say('signe', "We went past him too. Mikko said, what's that? And I said, somebody will have called it in.", when='!lasse'),
            say('dan', "You couldn't have known.", when='!lasse'),
            say('signe', "I said it, and I read him the next corner. I didn't even lose my place.", when='!lasse'),
            say('lasse', 'Eleven cars, before you. I counted them. I could see their faces.', when='lasse'),
            say('dan', 'You should rest, Lasse.', when='lasse'),
            say('lasse', "You stopped. Your father would not have. I'm sorry, but I know.", when='lasse'),
            say('dan', 'What happened in Wales?', when='lasse'),
            say('lasse', "I was the next car, after your father. I watched for his brake lights. They never came on. So I thought, it can't be so bad.", when='lasse'),
            say('lasse', 'Ask Gareth. Ask him what he was holding up.', when='lasse'),
            say('danv', 'Then they shut the ambulance doors. I could have gone with him. I could have asked him the rest.', when='lasse'),
            music('low'), pic('se_cabin'),
            say('danv', "At four in the morning I went to find Gareth. His bed hadn't been slept in."),
            say('dan', 'Where have you been?'),
            say('gareth', 'Walking. I said.'),
            say('dan', 'For six hours?'),
            say('gareth', "It's a big forest."),
            say('dan', "First Roland, and now Lasse. They both knew my dad. Doesn't that seem odd to you?"),
            say('gareth', 'It does, yeah.'),
            say('dan', 'Do you know something about it?'),
            say('gareth', 'Do you?'),
            wait(1.3),
            say('dan', 'No.'),
            say('gareth', 'Well. There we are, then. Goodnight, Dan.'),
        ],
    }, {
        'id': 'c2s2', 'name': 'RANSBYSÄTTER', 'stageId': 'SwedenS1VargasenCut3Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 20 * 3600 + 2700, 'music': 'drive2',
        'say': "The same road, the other way. Lasse's car is still where he left it.",
        'events': [
            on('line', say('avatv', "That's what I love about this sport. Whatever happens, they get back in the car and they go again.")),
            on(250, say('gareth', 'First Roland, and now Lasse.'), say('dan', "It's bad luck."), say('gareth', 'Is that what you think it is?'), when='!lasse'),
            on(250, say('gareth', "First Roland. Then somebody takes Lasse's tablets."), say('dan', 'Maybe he forgot them.'), say('gareth', 'Is that what you think?'),
               when='lasse'),
            on(950, say('gareth', 'Sorry. Two hundred, to a crest. I lost my place.')),
            on(1400, say('gareth', 'Can I ask you something?'), say('dan', 'Go on.')),
            on(1900, say('gareth', "If you knew something about somebody. Something they'd want to know. You'd tell them, wouldn't you?")),
            on(2450, say('dan', 'Course I would.')),
            on(3120, figure('line', off=5.0, show=260, gone=45), sfx('whisper'), scare=True, alt=7300),
            on(3700, say('dan', 'Please tell me you saw them.'), say('gareth', 'Saw who?'), alt=7620, scare=True),
            on(4951, figure('cardead', off=-5.2, show=300, keep=True), sfx('hazard')),
            on(5120, say('gareth', "That's his car. They've not even moved it.")),
            on(6370, dark(3.0), sfx('heart'), scare=True, alt=8330),
            on(6430, say('gareth', "Dan. Don't look in the mirror.", quiet=True), scare=True, alt=8390),
            on(6590, sfx('sting1'), say('dan', 'What did you just say?'), say('gareth', "I said right five. What's the matter with you?"), scare=True, alt=8570),
            on(8980, say('gareth', "You'd tell me, though. If it was about me.")),
            on(9450, say('dan', 'Can you just read the notes, please?')),
            on('finish', say('gareth', "Yeah. Sorry. That's us done.")),
        ],
        'after': [
            music('ava'), pic('se_van'),
            say('ava', "Hey. Come here. You're shaking."),
            say('dan', 'They knew my dad. Both of them. They were all in Wales together, in ninety-three.'),
            say('ava', 'So were a lot of people.'),
            say('dan', 'Somebody took his tablets, Ava.'),
            say('ava', 'Old men forget things, Dan.'),
            say('ava', "It isn't your fault. Everybody went past him. I was watching. Nobody even slowed down.", when='!lasse'),
            say('ava', 'You were the only one who stopped. I was watching, and I thought, oh, well done. Good for you.', when='lasse'),
            say('dan', "I don't know what to do."),
            say('ava', 'Is there somebody you ought to be telling?'),
            say('dan', 'Like who?'),
            say('ava', "I don't know, Dan. Whoever'd want to know."),
            wait(1.0),
            say('dan', 'After the rally.'),
            say('ava', 'After the rally. Okay. Cwtch in.'),
            say('dan', "What's a cwtch?"),
            say('ava', "It's Welsh. It's a cuddle you can hide in. My gran used to say it."),
            music('low'), pic('se_woods'), cue('signe waits'),
            say('danv', 'When I got back to the car, Signe was waiting. The snow had already filled in her footprints.'),
            say('signe', "It's after the stage, Daniel."),
            say('dan', 'What?'),
            say('signe', 'You said after the stage. It is after the stage.'),
            say('dan', "I'm so tired. Can we do it tomorrow?"),
            wait(1.5),
            say('signe', 'Sure. Tomorrow.'),
            say('danv', "She must have stood there an hour. I'd been practising it all the way back from Ava's van. All I had to do was open my mouth."),
        ],
    }],
}

# ---------------------------------------------------------------------- 3. THE GOOD DAY
C3 = {
    'id': 'c3', 'n': 3, 'title': 'THE GOOD DAY', 'place': 'GREECE', 'date': 'JUNE 2026', 'pic': 'gr_sea',
    'about': 'Sun, dust, and the best driving of your life. Gareth is wearing shorts. Nothing has gone wrong since February.',
    'goal': 3, 'rally': 'gr',
    'open': interview(
        15,
        ('q', "You're doing really well. Stay awake for me."),
        ('a', "I'm so tired."),
        ('q', 'When you saw the hazard lights, Gareth said keep going.'),
        ('a', "That's what I told the police."),
        ('q', 'Okay. Tell me about something nice. Tell me about Greece.'),
        ('a', 'Greece was the best day we ever had.'),
        ('q', 'What did you do?'),
        ('a', 'Nothing. We just drove. Gareth sang.')) + [
        title('3', 'THE GOOD DAY'),
        music('sun'), pic('gr_sea'),
        say('gareth', "Look at that. That's the actual sea. We've got one at home, but it's brown."),
        say('dan', 'What are you wearing?'),
        say('gareth', 'Shorts.'),
        say('dan', 'How old are they?'),
        say('gareth', "Older than you. And they've never once let me down."),
        say('danv', "Nothing bad had happened since February. It's amazing how quickly you stop counting."),
        say('gareth', 'I brought a little girl up, you know. Did I ever tell you that?'),
        say('dan', 'What? No.'),
        say('gareth', "My niece. My brother's girl. He died before she was born, and her mam couldn't manage. So there's me, twenty-three, with a baby on the kitchen table."),
        say('dan', 'What did you do?'),
        say('gareth', 'Panicked. Then I told her a story.'),
        say('gareth', "Every night after that, a cwtch and a story. Same one every time. She wouldn't let me change a word."),
        say('dan', "Three years we've been sitting next to each other. You never said."),
        say('gareth', 'You never asked me about my brother.'),
        wait(1.0),
        say('dan', 'Where is she now?'),
        say('gareth', 'Oh, she talks for a living. God knows where she gets it from.'),
        say('gareth', "What about you? Anything you've never told me?"),
        say('dan', 'Like what?'),
        say('gareth', "Anything. It's a nice day for it."),
        say('dan', "No. I don't think so."),
        say('gareth', "No. Well, there we are, then. Come on. Let's go and frighten some goats."),
    ],
    'stages': [{
        'id': 'c3s1', 'name': 'NEW LOUTRAKI', 'stageId': 'GreeceS4LoutrakiCut1Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_CLEAR', 'start': 11 * 3600, 'music': 'sun',
        'say': "Morning, thirty-one degrees, not a cloud. For once there's nothing wrong at all.",
        'events': [
            on(150, say('gareth', "Go on, then. Show the goats what you've got.")),
            on(900, say('gareth', 'Oh, that was lovely. Do that again!')),
            on(1500, say('gareth', '(singing) Calon lân yn llawn daioni...')),
            on(2110, figure('board', off=-3.8, show=230, gone=26), scare=True, alt=2700),
            on(2330, say('dan', 'Gareth! Was that a man with a board?'), scare=True, alt=2920),
            on(2520, say('gareth', "(singing) Tecach yw na'r lili dlos..."), alt=3080),
            on(3500, say('gareth', "When you're like this, you're better than your dad. And I saw him from close up, once.")),
            on(4400, say('gareth', "I'm having a really good day, Dan. I just wanted to say that out loud.")),
            on('finish', say('gareth', 'Beer. Then the sea. Then another beer.')),
        ],
        'after': [
            music('low'), pic('gr_bar'),
            say('amory', "Forgive me. You have to be a Kerr. Philip Amory. I was the doctor on half your father's rallies. I've seen more of him than your mother has."),
            say('dan', 'Nice to meet you. Do you live out here?'),
            say('amory', 'I retired here, for my chest. A little wine, and an hour in the sauna every night. I fully intend to die here.'),
            say('amory', 'And this is your co-driver?'),
            wait(1.0),
            say('gareth', 'Evening, Doctor.'),
            say('amory', "I'm so sorry, have we..."),
            say('gareth', "Gareth Pryce. We've met. I was twenty-two, and I had my brother's blood all down my front."),
            wait(1.3),
            say('amory', "Would you excuse me? I'm not feeling terribly well."),
            cue('amory goes'),
            say('dan', 'What was all that about?'),
            say('gareth', "He signed Owen's death certificate. He put that he died instantly."),
            say('dan', "And he didn't?"),
            say('gareth', 'It took him five hours, Dan. And that man was there for the end of it.'),
            say('danv', "I knew that already. I'd known for three years. I told him how sorry I was."),
            say('gareth', "Thanks. I'm just going to go and make a phone call."),
            music('ava'), pic('gr_terrace'),
            say('danv', "Ava's room was over the hotel garden. She was late. She'd been on the phone, she said. It was one in the morning when the noise started."),
            sfx('knock3'), wait(2.6),
            say('dan', "What's that?"),
            say('ava', 'What does it sound like?'),
            say('dan', "Pipes. It's an old hotel."),
            sfx('knock3'), wait(2.6),
            say('ava', 'It sounds a bit like a door.'),
            say('dan', 'It does, a bit.'),
            say('ava', 'You could ring reception.'),
            say('dan', "They'll have heard it. Half the hotel must have heard it."),
            say('ava', "So somebody'll go and look."),
            sfx('knock3'), wait(2.2),
            say('ava', 'Thirty-eight, thirty-nine, forty...', quiet=True),
            say('dan', 'What are you counting?'),
            say('ava', 'Minutes since you last looked at your phone. Put it away. Come to bed.'),
            say('danv', 'It went on for forty minutes. It got slower, and then it stopped, and I was glad, because I wanted to sleep.'),
        ],
    }, {
        'id': 'c3s2', 'name': 'AGHII THEODORI', 'stageId': 'GreeceS4LoutrakiCut2Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_CLOUDS', 'start': 20 * 3600 + 900, 'music': 'drive2',
        'say': "The second evening. The doctor is dead, Signe has left you, and there's still a rally to finish.",
        'before': [
            music('cold'), pic('gr_sauna'),
            say('signe', "It's the English doctor. Somebody put a chair under the door of the sauna, and he couldn't get out."),
            say('dan', 'Oh, God.'),
            say('signe', 'He was knocking. Half the hotel heard him. They thought it was the pipes.'),
            say('signe', 'Your window is just there. Did you hear it?'),
            say('dan', 'No. I was asleep.'),
            say('signe', "You weren't in your room. I knocked on your door at one o'clock. I knocked for quite a long time."),
            wait(1.3),
            say('signe', 'Who is it?'),
            say('dan', 'Signe...'),
            say('signe', 'Is it Ava?'),
            wait(1.2),
            say('signe', 'You came home from Sweden smelling of her. And I thought, no. If it was that, he would tell me.'),
            say('dan', "It doesn't mean anything."),
            say('signe', "That's worse. You do know that's worse?"),
            say('dan', 'I was going to tell you.'),
            say('signe', 'When?'),
            wait(1.1),
            say('signe', "No, don't say it. After the stage."),
            say('signe', 'Five years, and I had to get it from a coat.'),
            say('dan', "Signe, please. Don't go."),
            say('signe', "Go and drive your car, Daniel. It's the only time you look where you're going."),
            cue('signe goes'), wait(1.4),
        ],
        'events': [
            on('line', say('avatv', "That's twenty cars through, and nobody's put a foot wrong. And I can't even reverse park!")),
            on(300, say('avatv', 'Mikko Aaltola, clean through every split tonight. He makes it look so easy.')),
            on(900, say('gareth', "You've not said a word since breakfast.")),
            on(1450, say('dan', 'Signe knows.'), say('gareth', 'About you and the telly girl? Dan, the caterers know. We were all just waiting for you to do the decent thing.')),
            on(2050, say('gareth', "They're saying he was knocking for forty minutes.")),
            on(2560, sfx('knock1'), dark(0.5), scare=True, alt=2700),
            on(2650, sfx('knock1'), dark(0.6), scare=True, alt=2790),
            on(2740, sfx('knock1'), dark(0.9), scare=True, alt=2880),
            on(3080, say('dan', "What's that noise? In the back?"), say('gareth', "There's nothing in the back.")),
            on(3490, figure('face', off=-0.6, show=165, gone=16), sfx('sting2'), dark(1.4), scare=True, alt=3890),
            on(4000, say('gareth', "You'd want to know who heard him, wouldn't you? If he was yours."), alt=4120),
            on(4480, say('gareth', 'I should never have told him who I was.'), say('dan', "You didn't put the chair there."), say('gareth', "No. I didn't do that.")),
            on(5080, say('dan', "How's Mikko doing?"), say('gareth', "Lost a minute. He's been in a ditch."),
               say('dan', 'She said he was clean.'), say('gareth', 'Yeah. She did say that.')),
            on('finish', say('gareth', "Beer, then the sea. You'd think I'd be happier.")),
        ],
        'after': [
            music('low'), pic('gr_end'),
            say('gareth', "She's gone, Dan. She got a lift to the airport with Mikko's lot."),
            say('dan', "I'll ring her."),
            say('gareth', 'And say what?'),
            say('dan', "That I'm sorry."),
            say('gareth', "There's sorry, and there's caught. They feel the same from the inside."),
            say('dan', "What's that supposed to mean?"),
            say('gareth', "It means I'm tired. Get some sleep."),
            cue('gareth goes'),
            say('danv', 'That night I got the list out again. Lasse Ek, the second name. And at the bottom, the two witnesses. Roland Brandt. Philip Amory.'),
            say('danv', 'Somebody was working their way through it. And I was the only one who had it.'),
            say('danv', "I should have gone to the police. They'd have asked me how long I'd known. And then Gareth would have asked me."),
        ],
    }],
}

# ---------------------------------------------------------------------- 4. FLAT OVER CREST
C4 = {
    'id': 'c4', 'n': 4, 'title': 'FLAT OVER CREST', 'place': 'WALES', 'date': 'SATURDAY 14 NOVEMBER 2026', 'pic': 'wa_crest',
    'about': "The Hafren forest, at night, in fog. Gareth's brother died up here, thirty-three years ago. And somebody has been "
             "in Gareth's bag.",
    'goal': 5, 'rally': 'wa',
    'open': interview(
        22,
        ('q', 'Daniel? Can you still hear me?'),
        ('a', 'Yes. Sorry.'),
        ('q', "You're all right. Tell me about Wales."),
        ('a', 'There was an accident.'),
        ('q', 'Was it an accident?'),
        ('a', "I didn't know it was her."),
        ('q', "That's not what I asked you.")) + [
        title('4', 'FLAT OVER CREST'),
        music('low'), pic('wa_service'),
        say('danv', "November. Wales, the last rally of the year. Signe hadn't spoken to me for five months. I was still seeing Ava. I was still meaning to stop."),
        say('gareth', 'I hate this forest.'),
        say('dan', "This is where it happened, isn't it? Your brother."),
        say('gareth', 'Who told you that?'),
        say('dan', "You did. Didn't you?"),
        say('gareth', "No. I don't think I did."),
        wait(0.7), cue('signe comes'),
        say('danv', "Then Signe came across the gravel, and I've never been so glad to see anybody in my life."),
        say('signe', "Hello, Daniel. I wouldn't ask. Mikko has dropped our notes in a puddle. Do you have a spare set?"),
        say('dan', "Of course. Here. They're Gareth's."),
        say('signe', 'Thank you. You look terrible.'),
        say('dan', "You don't."),
        say('signe', "Don't do that."),
        say('dan', 'Sorry.'),
        say('signe', 'Listen. I have to tell you something. About Ava.'),
        say('dan', 'Signe, please. Not now.'),
        say('signe', "It isn't that. I don't care about that. It's who she is. I saw her name on a form, her real name, and it..."),
        say('control', 'Car one to the time control, please. Car one.', radio=True),
        say('dan', "That's me. I've got to go. After the stage, okay? I promise."),
        say('signe', 'You always say that.'),
        wait(1.0),
        say('signe', 'Okay. After the stage.'),
    ],
    'stages': [{
        'id': 'c4s1', 'name': 'SEVERN', 'stageId': 'WelesS4HafrenSouthFullReverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_FOG', 'start': 20 * 3600, 'music': 'drive2',
        'say': "Night and thick fog. You can't see the road, so everything depends on the notes.",
        'events': [
            on(180, say('gareth', "I can't see a thing. Never mind the road. Drive the notes.")),
            on(700, figure('board', off=0.8, show=95, gone=15), sfx('sting1'), scare=True, alt=1240),
            on(950, say('dan', "There's somebody with a board!"), say('gareth', "Where? There's nobody there, Dan."), alt=1500, scare=True),
            on(1980, say('gareth', "Hang on. This isn't my writing.")),
            on(2300, say('dan', 'Whose is it, then?'), wait(1.4), say('gareth', 'Right four. Watch the road.')),
            on(2820, figure('board', off=-0.8, show=95, gone=14), sfx('sting3'), dark(1.6), scare=True, alt=3690),
            on(3200, say('gareth', "This next one's a left four, over a crest. Somebody's crossed it out and put flat."), say('dan', "That would've killed us!"), alt=3950),
            on(4480, say('gareth', "Yeah. I think that's the idea.")),
            on('finish', say('gareth', "Who's been in my bag, Dan?")),
        ],
        'after': [
            music('cold'), pic('wa_service'), cue('signe is gone'),
            say('gareth', 'My bag was in your room Thursday night.'),
            say('dan', "You think I did this? I'd have been killing myself as well."),
            say('gareth', 'No. I think you had company.'),
            say('dan', 'Leave Ava out of it.'),
            say('gareth', "I didn't say Ava."),
            wait(1.1),
            say('gareth', "Is there anything you want to tell me? I'm asking nicely, and I'm only asking the once."),
            say('dan', 'Is there anything you want to tell me?'),
            wait(1.4),
            say('gareth', 'No.'),
            say('danv', "He knew about the list. I could see he did. And there was something he wasn't telling me. And we stood there, the pair of us, and let it go."),
            say('dan', "We're out in five minutes."),
            say('gareth', "Right. There we are, then. Let's go."),
        ],
    }, {
        'id': 'c4s2', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_FOG', 'start': 21 * 3600 + 2400, 'music': 'drive3',
        'say': 'Eleven kilometres in the fog. Mikko and Signe are in the car right in front of you.',
        'stop': {'at': 7085, 'flag': 'signe', 'before': 70, 'past': 110},
        'events': [
            on('line', say('avatv', "Eleven kilometres of fog, and Daniel Kerr's next into it. Rather him than me. I'm staying in here, where it's warm.")),
            on(200, say('gareth', "I'll read, you drive. Let's just get it done.")),
            on(1750, say('gareth', 'My brother died on this stage.'), say('dan', 'I know.'), say('gareth', 'Yeah. So you said.')),
            on(3000, say('dan', "If you've got something to say to me, say it.")),
            on(3300, say('gareth', "I've been waiting for you to say it since February.")),
            on(4100, say('dan', "At least Signe's got good notes. I gave her your spares.")),
            on(4330, say('gareth', "My spares? Dan, they were in the same bag! You've got to st...", key='cutoff'), sfx('static'), hush(True)),
            on(4560, say('danv', 'And then the intercom went dead.')),
            on(4850, figure('board', off=0.6, show=100, gone=15), sfx('sting2'), dark(1.6), scare=True, alt=5400),
            on(5900, sfx('breath')),
            on(6420, dark(0, level=0.45, until=7560, keep=True), sfx('powerdown')),
            on(6480, say('danv', 'And then one of the headlights.')),
            on(6700, figure('board', off=1.2, show=90, keep=True, at=7085, still=True)),
            on(7330, say('danv', "There was somebody on the crest with a board. I'd been seeing them all year. I didn't even lift.", when='!signe'), scares='on'),
            on(7330, say('danv', "There was somebody on the crest with a board. And I thought, the next car'll stop. I didn't even lift.", when='!signe'), scares='off'),
            on(9200, sfx('static'), hush(False)),
            on(9900, say('dan', "Gareth? The intercom's back. Can you hear me?")),
            on(10700, sfx('breath')),
            on('finish', wait(2.0), say('gareth', 'That was Signe, Dan. On the crest. That was Signe.')),
        ],
        'stopped': [
            music('none'), pic('wa_crest'), sfx('rain'),
            say('danv', 'I did stop. I want that written down. I stopped.'),
            say('danv', "It was a woman, holding a board out in both hands. She was shouting something. I couldn't hear her over the engine."),
            say('danv', 'Gareth was hitting the dashboard. I thought he was angry with me.'),
            say('danv', "There's a clock running. There's always a clock running. So I drove on."),
        ],
        'after': [
            music('grief'), pic('wa_crest'), sfx('rain'),
            say('danv', "This is what I see when I close my eyes. She's standing on the crest, in the rain, and she's holding that board out in both hands."),
            say('danv', "And she's looking right at me."),
            wait(1.2),
            pic('wa_corner'),
            say('helen', 'Mr Kerr? Helen Marsh. I run the rally. I think you should sit down.'),
            say('dan', "Where's Signe?"),
            say('helen', "Mikko's alive. They're cutting him out now."),
            say('dan', "Where's Signe?"),
            say('helen', 'She got herself out. She took the board and walked back up to the crest, so that nobody else would hit him.'),
            say('helen', "She was up there for forty minutes. She was bleeding inside. I don't think she knew."),
            say('helen', 'When somebody finally stopped, it was too late.'),
            say('dan', 'What do you mean, finally?'),
            say('helen', 'The twelfth car stopped. Eleven went past her.'),
            wait(1.0),
            say('helen', 'You were the first, Mr Kerr.'),
            card('data', rows='board'),
            wait(1.0),
            say('dan', "I couldn't hear. The intercom was dead."),
            say('gareth', 'I was screaming at you, Dan.'),
            say('dan', "I didn't know it was her."),
            say('gareth', 'I was screaming at you the whole way.'),
        ],
    }],
}

# ---------------------------------------------------------------------- 5. NO BOARD WAS SHOWN
C5 = {
    'id': 'c5', 'n': 5, 'title': 'NO BOARD WAS SHOWN', 'place': 'WALES', 'date': 'SUNDAY 15 NOVEMBER 2026', 'pic': 'stewards',
    'about': 'Eleven crews are given the same form. It has one question on it, and ten of them have already answered.',
    'goal': 0, 'rally': 'wa',
    'open': interview(
        30,
        ('q', 'What did you say, when they told you she was dead?'),
        ('a', "I don't want to talk about this."),
        ('q', "I know you don't. What did you say?"),
        ('a', 'I asked if the stage would count.'),
        ('q', 'And did it?'),
        ('a', 'Yes.')) + [
        title('5', 'NO BOARD WAS SHOWN'),
        music('low'), pic('police'),
        say('vaughan', "Detective Inspector Vaughan. I'm sorry about your friend, Mr Kerr."),
        say('dan', "She wasn't my friend. We were together for five years."),
        say('vaughan', 'Were.'),
        say('dan', 'Were.'),
        say('vaughan', 'Somebody had been at her notes. Every warning for that corner was crossed out. And they came from you.'),
        say('dan', "I didn't know. I swear to God, I didn't know."),
        say('vaughan', 'Who else could have got at them?'),
        say('dan', "They were in my hotel room on Thursday. I wasn't on my own."),
        say('vaughan', 'Who was with you?'),
        say('danv', 'I thought, here it comes. And I was almost glad.'),
        say('dan', "Ava. The commentator. We've been seeing each other since December."),
        say('vaughan', "I've just had a cup of tea with her. She was very kind about you."),
        say('vaughan', 'She says you spoke once, in Sweden, and you told her the two of you had never met. She thinks you might be having some sort of breakdown.'),
        wait(1.3),
        say('dan', "That's not true. I've got her messages. Look."),
        say('vaughan', "There's no name on that number, Mr Kerr. And she showed me her phone. You're not in it."),
        say('dan', 'Then ask Gareth. Ask anybody!'),
        say('vaughan', 'I did ask Gareth. He said, ask Daniel.'),
        wait(0.9),
        say('vaughan', "My dad used to do this rally. He read the notes for a man called Wyn Probert. One November he came home, and he never went back. He'd never tell us why."),
        say('vaughan', 'So I always ask. Is there anything else you want to tell me?'),
        say('dan', "No. That's everything."),
        say('danv', "The list was in the bag between my feet. Wyn Probert's the thirtieth name on it."),
        say('vaughan', "I can't stop you from driving. But don't leave Wales."),
        pic('stewards'),
        say('danv', "They didn't cancel the rally. They never do. They called the last day a tribute."),
        say('helen', "Eleven of you went past her. You all get the same form. There's only the one question on it."),
        say('dan', 'What about the car that stopped?'),
        say('helen', "They've gone home. They're the only ones who have."),
        say('dan', 'And the others? What did they put?'),
        say('helen', "I'm not supposed to tell you that."),
        wait(0.8),
        say('helen', 'They all put no.'),
        sfx('phone'),
        card('phone', who='AVA', words="I'm so sorry about the police. I panicked. Just say no, Dan. Everyone else has. x"),
        cut('form'),
        ask('form', 'DID YOU SEE AN SOS BOARD?', ['yes', 'YES'], ['no', 'NO']),
        say('helen', "You've put yes.", when='form_yes'),
        say('dan', 'There was a board. She was holding it. I saw her.', when='form_yes'),
        say('helen', "Thirty-three years I've been handing these out. You're the first.", when='form_yes'),
        say('helen', "No board was shown. That's what they put in ninety-three, as well. Word for word.", when='form_no'),
        say('dan', 'What do you mean, in ninety-three?', when='form_no'),
        say('helen', 'There was another one, on that same corner. I was twenty-one. I was the typist. Roland Brandt stood behind me and told me what to put.'),
        say('helen', 'And then I sat there and watched my own dad queue up and sign it.'),
        say('helen', "I'm on post twelve this afternoon, we're short of marshals. Come and find me there. I'd like to say it out loud to somebody."),
    ],
    'stages': [{
        'id': 'c5s1', 'name': 'AFON BIDNO', 'stageId': 'WelesS4HafrenSouthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_RAIN', 'start': 8 * 3600 + 1800, 'music': 'drive2',
        'say': "Sunday morning, in the rain. Gareth reads you the notes. He won't say anything else.",
        'events': [
            on(300, say('dan', 'Gareth, please. Talk to me.'), wait(1.5)),
            on(1000, say('dan', 'Shout at me, then. Say something!')),
            on(1500, wait(1.0), say('danv', 'He read me every corner of that stage. He never said one other word.')),
            on(2230, sfx('whisper'), say('signe', 'After the stage, Daniel.', quiet=True), scare=True, alt=2330),
            on(2420, say('dan', 'What?')),
            on(3150, say('signe', 'You promised me.', quiet=True), scare=True, alt=3900),
            on(3300, hush(True), say('signe', "Why didn't you stop?", quiet=True), scare=True, alt=4060),
            on(3780, figure('board', off=0.3, show=190, gone=11), sfx('scream'), dark(2.6), scare=True, alt=4560),
            on(4000, hush(False), alt=4800),
            on('finish', say('danv', 'At the finish he undid his belts, got out, and walked back. It was six miles.')),
        ],
        'after': [
            music('grief'), pic('hospital'),
            say('danv', "Mikko was awake. They'd pinned both his legs."),
            say('dan', "Mikko. I'm so sorry."),
            say('mikko', 'I was upside down. I could see nothing. But I could hear her. She was up on the road, shouting at the cars.'),
            say('mikko', 'And then I heard you. I know your car, Kerr. It has that whistle.'),
            say('mikko', "She wasn't shouting stop. She was shouting Daniel. And you didn't even lift.", when='!signe'),
            say('mikko', "You stopped. I thought, thank God, it's Daniel. And then I heard you find first gear.", when='signe'),
            say('dan', "I didn't know it was her."),
            say('mikko', 'You knew it was somebody.'),
            wait(1.2),
            say('mikko', "She wrote this at the start line. I said, what is it? She said, it's for Daniel. He'll get there."),
            card('paper', name='notebook'),
            say('mikko', "I've read it ten times. That is not a road."),
            say('mikko', 'Five years she read for me. She never made one mistake. So you read it again.'),
        ],
    }, {
        'id': 'c5s2', 'name': 'OSPREYS', 'stageId': 'WelesS3HafrenNorthCut2Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_CLOUDS', 'start': 16 * 3600 + 900, 'music': 'drive3',
        'say': 'The light is going. This road takes you back past the corner where Signe died, and Helen is waiting at post twelve.',
        'stop': {'at': 2560, 'flag': 'helen', 'before': 60, 'past': 160},
        'events': [
            on(300, say('danv', "Gareth was there at the start. He did his belts up. He didn't look at me.")),
            on(1000, sfx('static'), say('helen', "Control, this is Helen at post twelve. I don't feel very well.", radio=True)),
            on(1550, say('helen', "There's a heater in here, and... I can't seem to stand up.", radio=True)),
            on(1900, say('dan', 'Did you hear that?')),
            on(2150, say('helen', 'Please. Could somebody come to post twelve?', radio=True)),
            on(2250, say('dan', 'Control will have heard it.'), figure('tent', off=6.4, show=400, keep=True, at=2560)),
            on(2900, sfx('static'), when='!helen'),
            on(3000, sfx('whisper'), say('signe', 'First letters, Daniel.', quiet=True), scare=True, alt=3080),
            on(3620, figure('line', off=4.6, show=190, gone=30), sfx('whisper'), scare=True, alt=3780),
            on(4150, figure('candles', off=-4.8, show=260, keep=True, at=4390), music('none')),
            on(4400, dark(1.4, level=0.8), sfx('heart'), scare=True, alt=4450),
            on(4560, say('gareth', "That's where she stood. Right there.")),
            on(5000, music('drive3')),
            on('finish', say('gareth', 'Go and get your helmet bag. We need to talk.')),
        ],
        'stopped': [
            music('low'), pic('post12'), sfx('cardoor'),
            say('dan', 'Helen? Christ. Gareth, get the tent open. Get her outside!'),
            say('helen', 'I called them. I kept on calling.'),
            say('dan', 'I know. We heard you.'),
            say('helen', "Everybody heard me. It's an open channel. The whole rally can hear it."),
            say('gareth', "Somebody's blocked up the vent on this heater."),
            say('helen', 'It was a present. It had a ribbon on it, and a little card. Stay warm, it said.'),
            say('gareth', 'Did it say anything else?'),
            say('helen', "Ten to five. I didn't know what that meant."),
            say('gareth', "That's when Owen died."),
            say('gareth', 'The medics are here. Get back in the car, Dan.'),
        ],
        'after': [
            music('cold'), pic('post12'),
            cue('helen is saved', when='helen'),
            say('danv', 'They found Helen when they went to take the tent down. Somebody had sent her a heater, with a ribbon on it, and blocked the vent.', when='!helen'),
            say('danv', 'Every crew on the rally had heard her on the radio. We all thought Control had it. Control thought we did.', when='!helen'),
            say('danv', 'Helen lived. The first thing she asked for was a pen.', when='helen'),
            music('low'), pic('wa_bag'),
            say('gareth', 'Open it.'),
            say('dan', 'Gareth...'),
            say('gareth', 'Open the bag, Dan.'),
            wait(1.0),
            say('gareth', "A ring. My brother's name on a bit of paper. And a tape, with your dad's writing on it."),
            say('dan', 'How long have you known?'),
            say('gareth', 'Since Sweden. Somebody told me to look in your bag. I told her she was wrong about you.'),
            say('dan', 'Her?'),
            say('gareth', 'And then I looked. So I waited. I gave you Sweden. I gave you Greece. I gave you last night, in the rain, on a plate.'),
            say('dan', 'I was going to tell you.'),
            say('gareth', 'Is that why you gave me the job?'),
            say('dan', 'What?'),
            say('gareth', "Three years ago. You could've had anybody. You opened that envelope, and you felt bad, and you couldn't say it. So you paid me."),
            wait(1.2),
            say('dan', 'Yes.'),
            say('gareth', "Well. That's the first straight answer I've had out of you."),
            say('dan', 'Why did you take it? You knew whose son I was.'),
            say('gareth', "I thought, if I sit next to him for long enough, one day he'll say it."),
            wait(1.0),
            say('gareth', "What's on the tape?"),
            say('dan', "It's from inside his car. That night."),
            say('gareth', 'Have you played it?'),
            say('dan', 'No.'),
            say('gareth', "Then let's play it."),
            sfx('cassette'),
        ],
    }],
}

# ---------------------------------------------------------------------- 6. 1993
C6 = {
    'id': 'c6', 'n': 6, 'title': '1993', 'place': 'WALES', 'date': 'SUNDAY 21 NOVEMBER 1993', 'pic': 'w93_crest',
    'about': "Your father's tape, your father's car. The last night stage in a storm, eleven seconds behind a boy from "
             "Rhayader.",
    'goal': 0, 'rally': 'w93',
    'open': interview(
        38,
        ('q', 'What was on the tape?'),
        ('a', 'My dad.'),
        ('q', 'What was he like?'),
        ('a', 'Everybody loved him. I always wanted to be him.'),
        ('q', 'And did you manage it?'),
        ('a', 'Yes.')) + [
        title('6', '1993'),
        music('tape'), pic('w93_car'),
        say('alastair', 'Is this thing on? Good. Roland wants a tape for the sponsors. Say hello, Ron.'),
        say('ron', 'Hello, Ron.'),
        say('alastair', "My co-driver, ladies and gentlemen. He also does children's parties."),
        say('brandt', 'Alastair. You are eleven seconds behind. To a boy who painted his own car.', radio=True),
        say('alastair', "He's made rather a nice job of it, Roland."),
        say('brandt', 'I have forty people to pay. If you lose, I cannot pay them. So I would like you to win.', radio=True),
        say('ron', "He's a nice lad, you know. Owen Pryce. His little brother reads for him. They sing."),
        say('alastair', 'They what?'),
        say('ron', 'In the car. Hymns, mostly.'),
        say('alastair', "God help us. We're losing to a choir."),
    ],
    'stages': [{
        'id': 'c6s1', 'name': 'FEDW FAIN', 'stageId': 'WelesS3HafrenNorthCut1Reverse', 'car': 'SubaruImprezaS3',
        'weather': 'WT_HEAVY_RAIN', 'start': 21 * 3600 + 1800, 'music': 'tape',
        'say': "You are Alastair Kerr. You're second, by eleven seconds, and you're not used to it.",
        'events': [
            on('line', say('brandt', 'Just win, Alastair. I do not need to know how.', radio=True)),
            on(200, say('ron', "It's like a river up here. Take it easy.")),
            on(1100, say('alastair', 'How old is he, this Pryce?'), say('ron', "Twenty-six. Girlfriend's expecting.")),
            on(1900, say('alastair', 'Daniel was one last week. He screams like a gearbox.')),
            on(2620, figure('back', off=2.8, show=190, gone=24), sfx('sting3'), scare=True, alt=4480),
            on(2850, say('ron', 'Bloody hell! Was that a marshal?'), scare=True, alt=4720),
            on(3900, say('alastair', "What's he doing that I'm not?"), say('ron', "Honestly? Nothing. He's just quicker than you.")),
            on(5450, say('alastair', "You're supposed to say it's the tyres, Ron.")),
            on('finish', say('brandt', 'Still eleven seconds, Alastair.', radio=True)),
        ],
        'after': [
            music('tape'), pic('w93_car'),
            say('ron', 'Last one. Cwmbiga. You could always just finish second, you know.'),
            say('alastair', 'Could I?'),
            say('ron', "It's only a rally, Al. You've got a wife and a baby at home."),
            say('alastair', "Nobody stops you in the street and says, weren't you second?"),
        ],
    }, {
        'id': 'c6s2', 'name': 'CWMBIGA, 1993', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SubaruImprezaS3',
        'weather': 'WT_STORM', 'start': 23 * 3600 + 2400, 'music': 'drive3',
        'say': 'The last stage. Owen and Gareth Pryce went in two minutes ago.',
        'stop': {'at': 7085, 'flag': 'past', 'before': 70, 'past': 110, 'overlay': True},
        'events': [
            on('line', say('ron', "That's them gone. Two minutes, and then it's us.")),
            on(300, say('alastair', "Give me the notes early. I'm going to push.")),
            on(1900, say('ron', "Look at his tracks. He's not backing off anywhere.")),
            on(3750, say('brandt', 'Pryce is fourteen seconds ahead at the split. Fourteen.', radio=True)),
            on(4900, say('alastair', 'Come on. Come on, you lovely thing.')),
            on(6250, say('ron', "Al, his tracks have stopped. He was here, and now there's nothing.")),
            on(6620, figure('board', off=0.9, show=150, keep=True, at=7085, still=True)),
            on(6900, say('ron', "There's a boy in the road! He's got the red board! Al, stop!")),
            on(7030, say('alastair', 'Keep going. Somebody else will stop.'), sfx('scream93')),
            on(7650, say('ron', 'That was Gareth Pryce. That was the little brother.')),
            on(8250, say('alastair', "I didn't see anybody.")),
            on(8700, say('ron', 'Al, he was standing right there.')),
            on(9200, say('alastair', 'Did you see a board, Ron?')),
            on(9800, say('ron', "No. No, I didn't see a board.")),
            on(10250, say('alastair', 'Good. Neither did I.')),
            on('finish', say('brandt', 'Congratulations, Alastair. You have won.', radio=True)),
        ],
        'stopped': [
            music('none'), pic('black'),
            say('q', "He didn't stop, Daniel."),
            say('q', 'Keep driving.'),
        ],
        'after': [
            music('low'), pic('wa_bag'), sfx('cassette'),
            say('gareth', "That's me. On the tape. That's me, shouting."),
            say('dan', 'I know.'),
            say('gareth', 'I was twenty-two.'),
            pic('w93_crest'), cue('cars go past'),
            say('gareth', 'I held that board up for an hour and twenty minutes. Forty-one cars went past me. I counted them for him.'),
            say('gareth', 'He was still alive, see. Down there in the dark. He kept asking me what number we were on. It gave us something to talk about.'),
            say('gareth', "When the last one had gone I walked out for help. Six miles. And they said, if there'd been a board, son, somebody would have stopped."),
            say('gareth', 'It was half past four before I got a doctor down to him. He asked me to look after the baby. And then he was gone.'),
            say('gareth', 'The doctor looked at his watch. He said it out loud. Ten to five.'),
            pic('w93_office'),
            say('danv', 'By lunchtime there was a statement. Roland dictated it. Helen typed it. The doctor wrote down that Owen had died instantly.'),
            say('danv', 'And forty-one crews queued up and signed it, one after the other, and went home.'),
            card('paper', name='statement'),
            pic('wa_bag'),
            say('gareth', "They told me I'd never held it up. The police, the papers, everybody. You hear that for long enough, you start to wonder."),
            wait(1.2),
            say('dan', 'Who was it, Gareth? Who told you to look in my bag?'),
            say('gareth', "You're not going to like it."),
            say('dan', 'Who?'),
            music('interview'), pic('black'), sfx('pass'), card('count', car=39), wait(1.2),
            say('q', 'And the man who died, in 1993. What was his name?'),
            say('a', 'Owen Pryce.'),
            say('q', 'Who was he?'),
            say('a', 'He was a rally driver.'),
            sfx('pass'), card('count', car=40),
            say('q', 'Who was he to me, Dan?'),
            wait(1.8),
            music('none'),
            say('dan', 'He was your father.'),
            wait(1.5),
            pic('wreck'), sfx('sting4'),
            say('ava', "There we are, then. That wasn't so hard, was it?"),
        ],
    }],
}

# ---------------------------------------------------------------------- 7. THE FORTY-SECOND CAR
C7 = {
    'id': 'c7', 'n': 7, 'title': 'THE FORTY-SECOND CAR', 'place': 'WALES', 'date': 'SUNDAY 15 NOVEMBER 2026, NIGHT', 'pic': 'wreck',
    'about': "The last stage of the year, back at Owen's corner. You're the first car on the road. There are forty-one behind you.",
    'goal': 0, 'rally': 'wa',
    'open': [
        title('7', 'THE FORTY-SECOND CAR'),
        music('low'), pic('wa_bag'),
        say('danv', 'That came later. Two hours before that I was still in one piece, and Gareth was giving me a name.'),
        say('gareth', "It's Ava, Dan."),
        say('dan', "What's Ava?"),
        say('gareth', "My niece. The one who talks for a living. Ava Pryce. She never wanted people thinking she'd got the job off her uncle."),
        wait(1.3),
        say('dan', 'No.'),
        say('gareth', "Has she ever said cwtch to you? That's my mother's word."),
        wait(1.0),
        say('dan', 'I thought it was you.'),
        say('gareth', 'I know you did. I let you.'),
        say('dan', 'You knew about me and her.'),
        say('gareth', "It's not been my favourite thing about you, no."),
        say('dan', 'Signe knew who she was. Look. First letters.'),
        card('paper', name='notebook'),
        say('gareth', "Ava is Owen's. Oh, you clever, clever girl."),
        say('dan', "She said I always get there. I'm just late."),
        wait(0.9),
        say('gareth', "She'd want a story, when she was little, and I'd tell her that one. The board, and the rain, and the cars going past. Every night, till she was twelve."),
        say('gareth', 'I thought I was giving her a dad.'),
        say('dan', 'I showed her the list. In December. The first night we met.'),
        say('gareth', 'I know. She told me. I gave her the story, Dan. You gave her the names.'),
        wait(0.9),
        say('dan', 'But she was on air. Every time. I heard her!'),
        say('gareth', "She tapes it. Twenty cars through, and I can't even reverse park. Same joke, Dan. Monte and Greece."),
        say('dan', "She had Mikko clean through every split, and he was in a ditch. She had Roland in his socks. You can't see a man's socks from the street."),
        say('gareth', 'She told him to pop out and wave for the camera. Then she locked the door behind him.'),
        say('dan', 'How do you know that?'),
        say('gareth', "Because I went up there. That's how I did my hand. I had my shoulder to that door, and there she was, at the end of the corridor."),
        say('gareth', 'She said, leave it, Uncle Gar. Somebody else will come. And I thought about who was behind it. And I went to bed.'),
        wait(1.2),
        say('dan', 'You let him die.'),
        say('gareth', 'Yeah. I did.'),
        say('dan', 'And Lasse?'),
        say('gareth', "That's where I was, all them hours. I went and found her. She said, I only moved some tablets, Uncle Gar. Forty-three cars did the rest.", when='!lasse'),
        say('gareth', "That's where I was, all them hours. I went and found her. She was crying. She said, somebody stopped, Uncle Gar. Somebody stopped.", when='lasse'),
        say('gareth', "She promised me that was the end of it. Why d'you think I was singing in Greece?"),
        say('dan', 'And the doctor?'),
        say('gareth', "I rang her, from the bar. I said, you'll never guess who I've just met."),
        # (out by the car, on the very spot where they stood the night before and let it go)
        music('cold'), pic('wa_service'), wait(2.0),
        say('dan', 'And Signe.'),
        say('gareth', 'I knew that writing, Dan. In the notes. I taught her to write. At my kitchen table.'),
        say('dan', 'I asked you. Right here. I said, is there anything you want to tell me? And you said no.'),
        say('gareth', 'I asked you first.'),
        say('dan', 'She was two hundred yards away, Gareth! She had the other set!'),
        say('gareth', "I didn't know that, because you never said. And you didn't know whose writing it was, because I never said."),
        wait(0.8),
        say('gareth', "One sentence each. That's all it wanted."),
        wait(1.4),
        say('dan', 'You could have told me in the car.'),
        say('gareth', 'I tried to, in the car. The intercom went. Remember?'),
        wait(1.4),
        say('dan', 'Yeah.'),
        wait(0.6),
        say('dan', "That's five people, Gareth."),
        say('gareth', "I know how many it is. I'm good at counting."),
        say('dan', 'Vaughan asked you. This morning. You told her to ask me.'),
        say('gareth', "I had her name in my mouth. I couldn't get it out."),
        say('dan', 'Why not?'),
        say('gareth', 'He asked me to look after the baby. So I looked after her. And I told myself somebody else would stop her.'),
        say('gareth', "Thirty-three years I've hated forty-one people for thinking that. And it's easy, Dan. It's the easiest thing in the world."),
        wait(1.2),
        say('dan', 'We have to tell the police.'),
        say('gareth', 'You did tell them. They had a cup of tea with her.'),
        say('gareth', "She's got a rule. If one person stops, they live. Just one. That's all she's ever wanted to see."),
        say('gareth', "She'll be up at that corner tonight. So we drive up there, and we stop, and we talk to her. And then I ring Vaughan, and I tell her the lot."),
        say('dan', "And what if nobody's there?"),
        say('gareth', 'Then we stop anyway. For Owen. And for Signe.'),
        wait(0.8),
        say('gareth', "Come on. Mind your feet, somebody's spilt something."),
        say('dan', "Somebody'll mop it up."),
        say('gareth', 'Ready?'),
        say('dan', 'No.'),
        say('gareth', 'No. Me neither.'),
    ],
    'stages': [{
        'id': 'c7s1', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_FOG', 'start': 22 * 3600, 'music': 'drive3',
        'say': "You're first on the road. It's seven kilometres to the corner, and this time you're going to stop.",
        # (told to brake at 'brakes', whoever does finds there are none: story.Run._foot; whoever doesn't, by the road's end)
        'crash': 7075, 'brakes': 6830,
        'early': {'at': 6250, 'beats': [say('gareth', "Not here, Dan. It's up there, over the crest.")]},      # (stopped before they are there)
        'events': [
            on('line', say('gareth', "Nice and gentle. We're not racing anybody tonight.")),
            on(500, say('dan', "I've got to tell you something. About the intercom.")),
            on(850, say('dan', "It didn't break. I pulled your lead out. I just wanted you to stop talking.")),
            on(1250, say('gareth', 'I know. I watched you do it.')),
            on(1900, say('dan', "And Sweden. Keep going, somebody else will stop. I've been telling people you said that.")),
            on(2350, say('gareth', 'I know who said it, Dan. I was sitting next to you.')),
            on(2950, say('dan', "It's what my dad said. It's on the tape. Word for word.")),
            on(3750, say('dan', "I'd already played it. Three years ago. There was a board. You held it up, and my dad saw you.")),
            on(4150, wait(1.2), say('gareth', 'Say that again.')),
            on(4450, say('dan', 'There was a board, Gareth. You did everything right.')),
            on(4900, wait(0.8), say('gareth', 'Thank you.'), wait(1.2), say('gareth', "Thirty-three years. And it's a bloody Kerr.")),
            on(5500, say('gareth', '(singing) Calon lân yn llawn daioni...')),
            on(6250, say('gareth', 'Left four tightens three, over crest. This is it. Slow down now.')),
            on(6500, figure('board', off=0.0, show=260, keep=True, at=7120, still=True)),
            on(6830, say('gareth', 'There she is. Brake, Dan.')),
            on(6950, sfx('pedal'), say('dan', "I am braking! There's nothing there!")),
            on(7040, say('gareth', 'Go left! Left!')),
        ],
        'after': [
            music('none'), pic('black'), sfx('crash'), wait(3.5),
            music('interview'), pic('wreck'),
            say('ava', "Don't try to move. You'll only pass out, and then we'll have to start again."),
            say('dan', "Where's Gareth?"),
            say('ava', "He's over there, by the tree. He banged his head. He'll be all right."),
            say('dan', 'What did you do to the car?'),
            say('ava', 'I loosened one nut. There was a puddle of brake fluid under it all evening, the size of a dinner plate. Nine people walked round it. I counted.'),
            say('ava', 'You were number nine.'),
            wait(0.9),
            say('dan', "Please. You've got a radio. Call somebody."),
            say('ava', "I did. I said you were both fine and the road was clear. They believed me. People do. I think it's the voice."),
            cue('a car goes past'), sfx('pass'), card('count', car=2), wait(1.0),
            say('ava', "That's number two. He's seen your lights. Look, he's slowing down."),
            wait(1.0),
            say('ava', 'And off he goes.'),
            say('dan', 'Ava, please.'),
            say('ava', "There's forty-one cars behind you tonight. That's what my dad got. So you can't say I'm not fair."),
            say('dan', 'Signe never did anything to you.'),
            say('ava', "No. She didn't."),
            wait(1.0),
            say('ava', 'I wrote on those notes for Uncle Gar. He taught me my letters. He was meant to take one look, and stop the car, and tell you who I was.'),
            say('ava', 'And you gave them to her.'),
            say('ava', "I was in the trees when she came back up the road with that board. I heard your car, and I thought, it's all right. It's Signe. Of course he'll stop."),
            say('dan', 'You could have helped her!'),
            say('ava', 'So could you.'),
            wait(1.0),
            say('ava', "We've got a while. So tell me about it. All of it, from the beginning. Can you tell me your name?"),
            wait(1.0), pic('black'),
            say('danv', "So I told her. That's what you've been listening to."),
            pic('wreck'),
            cue('a car goes past'), sfx('pass'), card('count', car=41), wait(1.0),
            say('dan', 'What number was that?'),
            say('ava', 'Forty-one.'),
            wait(0.8),
            say('ava', 'My dad used to ask that.'),
            say('dan', 'Was any of it real? You and me?'),
            say('ava', 'Some of it.'),
            say('ava', "You stopped for Lasse. I cried all night. I thought, that's him. He's the one.", when='lasse'),
            say('ava', "I kept hoping you'd tell him, you know. Or her. Anybody. I gave you a whole year."),
            wait(1.0),
            say('ava', "One left. The last car on the road. They're not even on my sheet."),
            say('dan', "Where's Gareth?"),
            cue('gareth is gone'), cut('tree'), wait(1.8),
            say('ava', 'Oh, Uncle Gar.'),
            say('ava', "He's gone back up. He's taken the board."),
            wait(1.2),
            say('ava', "Every night I had that story. I've never seen it."),
        ],
    }, {
        'id': 'c7s2', 'name': 'BANC GWYN', 'stageId': 'WelesS3HafrenNorthCut2Forward', 'car': 'Peugeot208Rally4',
        'weather': 'WT_HEAVY_FOG', 'start': 23 * 3600 + 1500, 'music': 'none', 'last': True,
        # (its own, not the chapter's: that is Daniel's stage, and Daniel's place on the road)
        'pic': 'road42', 'about': "You're the last car on the road. There are forty-one in front of you.",
        'say': '',
        'before': [
            music('none'), pic('road42'),
            card('entry'),
            wait(2.5),
        ],
        'stop': {'at': 960, 'flag': 'you', 'before': 110, 'past': 150, 'ends': True},
        'events': [
            on('line', hush(True)),
            on(320, sfx('static'), say('control', "Car forty-two, you're the last one through tonight. We've been told the road is clear. Safe home.", radio=True)),
            on(400, figure('board', off=0.2, show=150, keep=True, at=960, still=True, light=True)),
        ],
        'after': [],
    }],
    # (the two ends: the 42nd car stopped, or it didn't)
    'end_stopped': [
        music('none'), pic('end_crest'), sfx('cardoor'), wait(1.6),
        say('gareth', 'You stopped.'),
        wait(1.4),
        say('gareth', "Thank you. Thank you. What's your name?"),
        card('name'),
        say('gareth', "There's a man down there, trapped in his car. He's not been much of a friend to me, nor me to him. Will you help me get him out?"),
        music('end'), pic('wreck'), cue('gareth comes down'),
        wait(1.2),
        say('ava', 'Somebody stopped.'),
        say('gareth', 'They did, cariad. Hold the torch.'),
        wait(1.4),
        say('ava', 'Okay, Uncle Gar.'),
        say('danv', 'She held the torch while they cut me out. Her hand never shook.'),
        say('danv', 'Then she sat down on the bank, and put her hands in her lap, and waited for the police.'),
        pic('hospital_end'),
        say('nurse', "There's a man here with a cassette player. I've told him it's not visiting time."),
        say('gareth', 'Signe did ask me to bring you back in one piece.'),
        say('dan', 'Which piece?'),
        wait(1.4),
        say('gareth', "I've played it to the police. I've played it to the BBC. I played it to a lady in the car park."),
        say('dan', 'What did she say?'),
        say('gareth', 'She said, was that you, shouting? And I said, yes. That was me.'),
        wait(1.2),
        say('gareth', 'And I told Vaughan the rest. Monte, Sweden, Greece. All of it. She had to send out for more paper.'),
        say('dan', "What'll they do to you?"),
        say('gareth', 'Something, I hope.'),
        wait(0.9),
        say('dan', "They'll want a statement from me."),
        say('gareth', 'I know. I brought you a form.'),
        card('paper', name='form_yes'),
        say('danv', "I'd ticked no, the first time. I tore it up and did it again.", when='form_no'),
        say('danv', 'I gave Vaughan the list as well. I told her which line to look at.'),
        say('danv', 'Forty crews had driven past me that night. They all got the same form. The first one put yes. And then they all did.'),
        pic('dawn'),
        say('danv', "There's a sign up at the corner now. It just says Owen's. They did his inquest again, and it doesn't say instantly any more."),
        say('danv', 'Lasse flew over for it. He stood up and said, I was the second car. I saw the boy, and I saw the board.', when='lasse'),
        say('danv', "Helen had kept the carbon copy. Thirty-three years, in a drawer.", when='helen'),
        say('danv', 'Gareth told the court everything. It took him an hour and twenty minutes, and nobody interrupted.'),
        say('danv', 'He goes to see Ava on Sundays. She still wants the story. She lets him change the end of it now.'),
        say('danv', "And most weeks I go up to the corner and talk to Signe. The ring's there. It turns out the right moment was June."),
        say('danv', "I'm learning Swedish. I tell her all the things I was going to tell her after the stage."),
        say('danv', "It takes about a minute. That's the bit I can't get past. It only ever would have taken a minute."),
        wait(0.8),
        say('gareth', 'Ready? Left four tightens three, over crest.'),
        say('dan', "And what if there's somebody there?"),
        say('gareth', 'Then you stop, you daft sod.'),
        title(TITLE, 'THE END'),
    ],
    'end_past': [
        music('none'), pic('black'), sfx('pass'), card('count', car=42), wait(2.2),
        pic('wreck'), cue('gareth is gone'),
        say('gareth', 'No! No, come back! Come back!', quiet=True),
        say('ava', 'Forty-two.'),
        wait(1.4),
        say('ava', 'I really thought that one was going to stop.'),
        say('dan', "Where's Gareth going?"),
        say('ava', "For help. It's six miles. He knows the way."),
        wait(1.2),
        say('dan', "Don't go. Please."),
        say('ava', "I'm not going anywhere."),
        wait(1.0), music('grief'), pic('dawn'), cue('nobody there'),
        card('data', rows='end'),
        wait(1.5),
        say('avatv', "And that's car forty-two home, safe and sound, and that's everybody in. What a night. Look after each other out there."),
        pic('police'), cue('vaughan alone'),
        say('vaughan', "Forty-one crews went past that corner. I've had forty-one forms back."),
        card('paper', name='form_no'),
        say('vaughan', 'Not one of them saw a thing.'),
        say('vaughan', "There's a man out there says he stood in the road with a board. He walked in at two this morning, and they told him the road was clear."),
        say('vaughan', "He says it's the second time he's had to tell us."),
        say('vaughan', "He says he's known who she was since January. He kept thinking somebody else would stop her."),
        wait(1.0),
        say('vaughan', "He's given me the list, from the first time. My dad's car is on it. Thirtieth."),
        wait(1.4), music('none'), pic('black'), wait(1.6),
        say('ava', 'Can I ask you something?'),
        card('name'),
        ask('board', 'WAS THERE A BOARD?', ['yes', 'YES'], ['no', 'NO']),
        say('ava', "Then why didn't you stop?", when='board_yes'),
        say('ava', "That's what they all said.", when='board_no'),
        title(TITLE, 'THE END'),
    ],
}

CHAPTERS = [C1, C2, C3, C4, C5, C6, C7]


# ---------------------------------------------------------------------- reading it
def line_id(who, text):
    """A line's name for its recording: who says it and a hash of its words. The same words by the same voice: the same
    recording (Ava's line said twice over is one: that is the point of it)."""
    who = {'danv': 'dan-told'}.get(who, who)
    return '%s-%s' % (who, hashlib.sha1(re.sub(r'\s+', ' ', text).strip().encode('utf-8')).hexdigest()[:10])


def spoken(beat):
    """Is this line to be recorded (somebody says it, and there are words in it)?"""
    return beat.get('do') == 'say' and bool(CAST[beat['who']][2]) and bool(re.search(r'[A-Za-z]{2}', beat['text']))


def scenes(ch):
    """Every scene of a chapter in order: [(its name, its beats)]. A stage's events are one scene, their beats in order."""
    out = [('open', ch['open'])]
    for st in ch['stages']:
        if st.get('before'):
            out.append((st['id'] + ' before', st['before']))
        out.append((st['id'] + ' driving', [b for e in st['events'] for b in e['beats']]))
        if st.get('early'):
            out.append((st['id'] + ' too early', st['early']['beats']))
        if st.get('stopped'):
            out.append((st['id'] + ' stopped', st['stopped']))
        if st.get('after'):
            out.append((st['id'] + ' after', st['after']))
    out += [(k, ch[k]) for k in ('end_stopped', 'end_past') if ch.get(k)]
    return out


def lines():
    """Every line to be recorded, once: [{id, who, text, chapter, scene, quiet, radio}] in the story's order."""
    seen, out = set(), []
    for ch in CHAPTERS:
        for name, beats in scenes(ch):
            for b in beats:
                if not spoken(b):
                    continue
                i = line_id(b['who'], b['text'])
                if i in seen:
                    continue
                seen.add(i)
                out.append({'id': i, 'who': b['who'], 'text': b['text'], 'chapter': ch['n'], 'scene': name,
                            'quiet': bool(b.get('quiet')), 'radio': bool(b.get('radio'))})
    return out


def seconds(text):
    """How long a line stays up without its recording: read at an easy pace."""
    return round(max(1.7, min(9.5, 1.05 + 0.056 * len(text))), 2)


def chapter(cid):
    return next((c for c in CHAPTERS if c['id'] == cid), None)


def stage(sid):
    """(its chapter, the stage) by its id ('c4s2')."""
    for c in CHAPTERS:
        for s in c['stages']:
            if s['id'] == sid:
                return c, s
    return None, None
