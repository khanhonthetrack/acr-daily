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
    'dan': ('DANIEL', 'F4F4F5', 'Daniel Kerr, 34. English, dry, tired. Never as calm as he sounds.'),
    'danv': ('DANIEL', 'B8B8C0', 'Daniel, telling it. Close to the microphone, low, no hurry.'),
    'gareth': ('GARETH', '7FD1AE', 'Gareth Pryce, 55, mid Wales. Warm, funny, unhurried. When he goes flat, it is worse than shouting.'),
    'signe': ('SIGNE', '8EC5FF', 'Signe Falk, 32, Swedish. Precise and amused. She never raises her voice.'),
    'ava': ('AVA', 'FF9FB2', 'Ava, 32. Quick, warm, clever. Privately a trace of mid Wales, more of it as the story goes on.'),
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
    once per attempt; scare: left out with the scares off."""
    return dict({'at': at, 'beats': list(beats), 'alt': None, 'scare': False, 'when': None}, **o)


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
        ('a', "I'm a rally driver."),
        ('q', 'Okay. I need you to keep talking to me. Can you do that?'),
        ('a', "I think so. I'm really cold."),
        ('q', 'I know you are. Tell me about Monte Carlo.'),
        ('a', 'Which part?'),
        ('q', 'The night Roland died.')) + [
        title('1', 'WAVING'),
        music('cold'), pic('mc_service'),
        say('danv', "January. Monte Carlo, the first night of the season. The car was quick, I felt good, and I was in love. With two people, which was the problem."),
        say('signe', "There you are. I've been looking for you everywhere."),
        say('dan', "I'm hiding from the press. How's Mikko?"),
        say('signe', 'Grumpy. He hates the tyres, he hates the ice, and he hates you.'),
        say('dan', 'Good. Tell him I said hello.'),
        say('danv', "That's Signe. She's a co-driver, just not mine. She reads the notes for Mikko Aaltola, who I've spent most of my life trying to beat."),
        say('signe', 'He thinks I give you all our secrets when I talk in my sleep.'),
        say('dan', "You do. It's all in Swedish. I just nod."),
        say('danv', "We'd been together for five years."),
        say('signe', "Be careful tonight, okay? It's sheet ice at the top."),
        say('dan', "I'm always careful."),
        say('signe', 'You are never careful. Gareth, will you please bring him back in one piece?'),
        say('gareth', "I'll do my best, love. I can't promise which piece."),
        cue('signe goes'),
        say('danv', "I had a ring in my jacket. I'd bought it in June, and I was waiting for the right moment. We'd had a lot of right moments since June."),
        sfx('phone'),
        card('phone', who='AVA', words='Good luck tonight. Come and find me after. A x'),
        say('gareth', "Who's that?"),
        say('dan', "Nobody. It's just someone from the TV. They want an interview."),
        say('gareth', 'What, now?'),
        say('dan', 'After the stage.'),
        say('gareth', "Right. Well, get your helmet on. We're out in ten minutes."),
    ],
    'stages': [{
        'id': 'c1s1', 'name': 'TURINI', 'stageId': 'MonteCarloS1BolleneShort2Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_CLOUDS', 'start': 20 * 3600 + 1800, 'music': 'drive1',
        'say': "The first stage of the year, at night. It's dry down here and sheet ice at the top.",
        'events': [
            on('line', say('avatv', "That's twenty cars through, and nobody's put a foot wrong yet. I honestly don't know how they do it.")),
            on(180, say('gareth', 'Nice and steady to start with. The ice is at the top, not down here.')),
            on(900, say('gareth', "My brother loved this road. He used to say you don't drive it, you just hang on.")),
            on(1500, say('dan', 'Did he do the Monte, then?'), say('gareth', 'Once. He came nineteenth, and he talked about it for years.')),
            on(2500, say('gareth', "Your dad won this twice, didn't he?"), say('dan', 'Three times, if you asked him.')),
            on(4260, figure('back', off=0.6, show=190, gone=17), sfx('sting1'), dark(1.6), alt=5600, scare=True),
            on(4460, say('dan', 'Jesus! There was a man in the road!'), say('gareth', "Where? I didn't see anybody."), alt=5800, scare=True),
            on(5150, say('gareth', 'Are you sleeping all right? You look shattered, mate.')),
            on('finish', say('gareth', "That'll do nicely. Come on, I'm starving.")),
        ],
        'after': [
            music('cold'), pic('mc_street'),
            say('danv', "The whole rally stays in Sospel, which is tiny. By nine o'clock everybody was out in the street, looking at the cars and drinking."),
            say('gareth', 'Hang on. Is that Roland Brandt up there? On the balcony?'),
            say('signe', "Where? Oh, God, it is. What's he doing?"),
            cut('roland'),
            say('gareth', "Waving, by the look of it. In his shirt sleeves. It's fourteen below!"),
            say('dan', "He'll have had a few. He always does at the Monte."),
            say('signe', "Didn't he use to run your dad's team?"),
            say('dan', 'For years. He practically paid for our house.'),
            say('signe', 'Then wave back to him, you rude man.'),
            cue('everyone waves'),
            say('danv', 'So I waved. Everybody did. There must have been forty of us down there, waving at him and laughing.'),
            cue('they stop'), cut('roland'),
            say('signe', "He's really going for it, isn't he? Do you think he's all right?"),
            say('dan', "He's fine. He'll go in when he gets cold."),
            say('gareth', 'Maybe somebody should go up.'),
            say('dan', "Gareth, he's got a whole hotel looking after him. Come on, let's eat."),
            cue('they leave'), cut('roland'),
            say('danv', 'That was ten past nine. I remember, because the police asked me about it three times.'),
            music('ava'), pic('mc_yard'),
            say('danv', "I told Signe I was having an early night. I wasn't."),
            say('danv', "Her name was Ava. You'd know the voice, she commentates on the rallies. It had started in December, and I kept meaning to end it."),
            say('ava', "You should go. It's nearly five. Somebody's going to see you."),
            say('dan', 'In a minute.'),
            say('ava', "You've been saying that for an hour."),
            say('dan', 'Your hands are freezing. Here, have my jacket.'),
            say('ava', 'Very gallant. Oh. What\'s this?'),
            say('dan', "What's what?"),
            say('ava', "There's a little box in your pocket."),
            say('dan', "Ava, don't open that."),
            say('ava', "Too late. Wow. It's beautiful."),
            wait(0.9),
            say('ava', "It's not for me, is it?"),
            say('dan', 'No.'),
            say('ava', 'How long have you had it?'),
            say('dan', 'Since June.'),
            say('ava', "It's January, Dan."),
            say('dan', 'I know what month it is.'),
            say('ava', "You really do put things off, don't you?"),
            wait(0.8), sfx('glass'), wait(0.9),
            say('dan', 'What was that?'),
            say('ava', "Somebody's broken a window. It came from round the front."),
            say('dan', 'Should we go and have a look?'),
            say('ava', "At five in the morning? Somebody else will sort it out. Come here and say goodnight to me."),
            say('danv', 'I looked at my watch. It was ten to five.'),
        ],
    }, {
        'id': 'c1s2', 'name': "PRA D'ALART", 'stageId': 'MonteCarloS1BolleneShort3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 21 * 3600 + 900, 'music': 'drive2',
        'say': "The next night. Roland is dead, it's snowing on the pass, and the rally is going ahead.",
        'before': [
            music('cold'), pic('mc_morning'),
            say('danv', 'They found Roland at seven. The balcony door had locked behind him, and his phone was inside, on the bed.'),
            say('signe', 'He was out there all night. He tried to break the glass, at the end. His hand was all cut.'),
            say('dan', 'But we saw him. We stood right there and waved at him.'),
            say('signe', "He wasn't saying hello, Daniel. He was asking for help."),
            say('dan', 'How were we supposed to know that?'),
            say('signe', "I don't know. We could have asked him."),
            wait(0.8),
            say('dan', "Gareth? What's happened to your hand?"),
            say('gareth', 'What? Oh. I caught it in a door.'),
            say('dan', 'What door?'),
            say('gareth', "Just a door. It doesn't matter."),
            say('signe', 'Forty people saw him. I keep thinking about that. Forty people, and every single one of us went to dinner.'),
            say('avatv', "Roland Brandt was seventy-one. The organisers say tonight's stages will go ahead as planned. It's what he would have wanted."),
            say('gareth', 'What he wanted was for somebody to open the bloody door.'),
        ],
        'events': [
            on(200, say('gareth', 'Do you ever think about packing it in?')),
            on(620, say('dan', "What, now? We're having a good rally.")),
            on(900, say('gareth', "I just think you should go home to Signe. While she's still there.")),
            on(1120, figure('face', off=-0.8, show=150, gone=16), sfx('sting2'), dark(2.2), scare=True, alt=1270),
            on(1420, say('dan', "What's that supposed to mean?")),
            on(1500, hush(True)),
            on(2150, say('dan', "Gareth? You've stopped reading. Gareth!")),
            on(2500, sfx('breath')),
            on(2900, hush(False), say('gareth', 'Sorry. I was just wondering how long it takes. To freeze to death.')),
            on(3250, say('dan', "Don't."), say('gareth', "Seven hours, they reckon. He'd have been able to hear us, you know. Down in the street.")),
            on(4045, dark(1.8), sfx('knock1'), scare=True, alt=4350),
            on('finish', say('gareth', "Don't mind me. I didn't sleep.")),
        ],
        'after': [
            music('low'), pic('mc_desk'),
            say('danv', "I couldn't sleep either. So I got the envelope out again."),
            say('danv', 'My dad died three years ago, and he left me a box of his old things. Trophies, mostly. Some cassettes. And this.'),
            card('paper', name='statement'),
            say('danv', "In 1993 a driver was killed on the Rally of Wales. There should have been somebody on the road with a red SOS board, to make the other cars stop."),
            say('danv', "Forty-one crews drove past. Then they all signed this. It says nobody ever showed them a board."),
            say('danv', "My dad's name is the first one. Roland's is the second."),
            say('danv', 'The driver who died was called Owen Pryce. He was Gareth\'s brother.'),
            say('danv', "I'd had that piece of paper for three years, and I'd never told Gareth. I kept thinking I'd find the right time."),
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
        ('q', 'So you found that list three years ago.'),
        ('a', 'Yes.'),
        ('q', 'And you worked with Gareth every day.'),
        ('a', 'Yes.'),
        ('q', 'And you never said anything to him.'),
        ('a', 'I was going to.'),
        ('q', "Okay. Don't close your eyes. Tell me about Sweden.")) + [
        title('2', 'SOMEBODY WILL STOP'),
        music('low'), pic('se_service'),
        say('danv', 'Sweden, three weeks later. Lasse Ek used to race against my dad. Now he drives the course car, ahead of us all, to check the road is clear.'),
        say('lasse', "Daniel! Come here, let me look at you. My God, you're just like him."),
        say('dan', 'So everybody tells me. How are you, Lasse?'),
        say('lasse', "Old. Do you want coffee? My wife made it. She also counts my tablets, so if I die tonight it's my own fault."),
        say('dan', "You're not going to die tonight."),
        say('lasse', 'No, no. She would be furious.'),
        wait(0.6),
        say('lasse', 'I was sorry about Roland. I never liked him. But nobody should go like that.'),
        say('dan', 'I saw him up there. I thought he was waving.'),
        say('lasse', "Don't do that to yourself. You couldn't have known."),
        say('lasse', 'Daniel, can I tell you something? Your father and me and Roland, we did something very bad once. In Wales. A long time ago.'),
        say('dan', 'What sort of thing?'),
        say('lasse', 'He never told you?'),
        say('dan', "No. He didn't really talk about Wales."),
        say('danv', "That was a lie. I could have asked him anything I wanted right then. I just didn't want to hear it."),
        say('lasse', "Come and find me after the stage. I'd like to tell somebody before I'm too old to remember it."),
        say('dan', 'After the stage. Sure.'),
        cue('ava comes'), wait(2.8),
        say('ava', "Lasse, there you are! I need to borrow your car for two minutes. We're putting a little camera on the dashboard."),
        say('lasse', 'As long as you film my good side.'),
        say('ava', "Have you got one? Come here, your scarf's undone. You'll catch your death."),
        say('ava', 'I keep thinking about poor Roland. Stuck out there all night in his socks.'),
        say('lasse', 'Terrible. Just terrible.'),
        pic('se_woods'),
        say('signe', 'You were up again last night.'),
        say('dan', 'Sorry. Did I wake you?'),
        say('signe', "You always wake me. You go and stand in the bathroom with the light off. What do you do in there?"),
        say('dan', "I just can't sleep."),
        say('signe', 'Is it about Roland?'),
        say('dan', "No. I don't know. Maybe."),
        say('signe', "Daniel, look at me. If there's something wrong, I'd like to hear it from you. Not from somebody else."),
        say('dan', "There's nothing wrong."),
        say('signe', 'Okay.'),
        wait(0.9),
        say('dan', 'Can we talk about it after the stage?'),
        say('signe', 'So there is something.'),
        say('dan', 'After the stage. I promise.'),
    ],
    'stages': [{
        'id': 'c2s1', 'name': 'VARGÅSVÄGEN', 'stageId': 'SwedenS1VargasenCut3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_CLEAR', 'start': 21 * 3600, 'music': 'drive1',
        'say': 'Night, nineteen below. Lasse went through ahead of you to check that the road is clear.',
        'stop': {'at': 5640, 'flag': 'lasse', 'before': 60, 'past': 160},
        'events': [
            on(200, say('gareth', "It's minus nineteen out there. If we go off, stay in the car and keep the engine running.")),
            on(1200, say('gareth', 'What did Lasse want with you?'), say('dan', 'Nothing. He was just talking about my dad.')),
            on(1900, say('gareth', 'What did he say about him?'), say('dan', 'Just old stories.')),
            on(3290, figure('back', off=-3.4, show=200, gone=20), sfx('whisper'), scare=True, alt=2420),
            on(3480, say('dan', 'Did you see that? There was somebody standing there!'), say('gareth', "In this? There's nobody out there, Dan."),
               scare=True, alt=2610),
            on(5330, figure('car', off=5.2, show=420, keep=True, at=5640), say('gareth', 'Hazard lights. On the right, just up there.')),
            on(5480, say('gareth', 'Keep going. Somebody else will stop.', key='keepgoing')),
            on(5830, say('dan', "That was Lasse's car.", when='!lasse')),
            on(6100, say('dan', 'Was he in it? Gareth, was he still sitting in it?', when='!lasse')),
            on(6500, say('gareth', "I don't know. I was reading. Watch the road.", when='!lasse')),
            on(6350, say('gareth', 'You stopped.', when='lasse'), say('dan', 'Of course I stopped. He was unconscious.'),
               say('gareth', "I've sat next to a lot of drivers, Dan. You'd be surprised how many wouldn't have."), when='lasse'),
            on(7470, figure('face', off=0.4, show=220, gone=18), sfx('sting3'), dark(2.4), scare=True, alt=10260),
            on(7750, say('gareth', 'What? What is it?'), say('dan', 'Nothing. I thought I saw somebody.'), alt=10480, scare=True),
            on(9000, say('gareth', "There's no lights behind us. There should be somebody behind us by now.")),
            on('finish', say('gareth', "Don't wait up for me. I'm going for a walk."), say('dan', "It's minus nineteen!"), say('gareth', "Then I'll walk fast.")),
        ],
        'stopped': [
            music('low'), pic('se_road'), sfx('cardoor'),
            say('dan', "Lasse? Lasse! Gareth, he's not moving!"),
            say('gareth', "He's diabetic. His sugar's gone. There's a Coke in our door, pass it here."),
            say('dan', 'Is he breathing?'),
            say('gareth', "He's breathing. Come on, Lasse. Little sips. That's it."),
            say('lasse', 'My tablets... I always keep them in the door. The box is empty.'),
            say('dan', 'How long have you been sitting here?'),
            say('lasse', "I don't know. I put my lights on. I thought somebody would stop."),
            say('danv', 'While we were kneeling there the next car came through. It slowed right down. I saw the driver look at us. Then he drove on.'),
            say('gareth', "That's the doctor now. He'll be all right. Go on, Dan, get back in."),
        ],
        'after': [
            music('cold'), pic('se_road', when='!lasse'), pic('se_saved', when='lasse'),
            say('danv', 'They found Lasse at quarter to eleven, when they opened the road. Every car on the rally had gone past him. Forty-three of them.', when='!lasse'),
            say('danv', "He was diabetic. His sugar had dropped, his tablets weren't in the car, so he put his hazard lights on and waited for somebody to stop.", when='!lasse'),
            pic('se_dead', when='!lasse'),
            say('signe', "We went past him too. Mikko said, what's that? And I said, somebody will have called it in.", when='!lasse'),
            say('dan', "You couldn't have known.", when='!lasse'),
            say('signe', "That's what I keep telling myself. But I didn't even think about it, Daniel. I said it, and I read out the next corner.", when='!lasse'),
            say('lasse', 'Eleven cars, before you. I counted them. I could see their faces.', when='lasse'),
            say('dan', 'You should rest, Lasse.', when='lasse'),
            say('lasse', "You stopped. Your father wouldn't have. I'm sorry, but it's true.", when='lasse'),
            say('dan', 'What happened in Wales?', when='lasse'),
            say('lasse', 'Ask Gareth. Ask him what he was holding up, the night his brother died.', when='lasse'),
            say('danv', 'Then they shut the ambulance doors. I could have gone with him. I could have asked him the rest.', when='lasse'),
            music('low'), pic('se_cabin'),
            say('danv', "At four in the morning I went to find Gareth. His bed hadn't been slept in."),
            say('dan', 'Where have you been?'),
            say('gareth', 'I told you. Walking.'),
            say('dan', 'For six hours?'),
            say('gareth', "I couldn't settle. Go back to bed, Dan."),
            say('dan', "First Roland, and now this. They both knew my dad. Doesn't that seem weird to you?"),
            say('gareth', 'Yeah. It does.'),
            say('dan', 'Do you know something about it?'),
            say('gareth', 'Do you?'),
            wait(1.3),
            say('dan', 'No.'),
            say('gareth', 'Well, then. Goodnight.'),
        ],
    }, {
        'id': 'c2s2', 'name': 'RANSBYSÄTTER', 'stageId': 'SwedenS1VargasenCut3Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 20 * 3600 + 2700, 'music': 'drive2',
        'say': "The same road, the other way. Lasse's car is still where he left it.",
        'events': [
            on('line', say('avatv', "That's what I love about this sport. Whatever happens, they get back in the car and they go again.")),
            on(250, say('gareth', 'First Roland, and now Lasse.'), say('dan', "It's just bad luck."), say('gareth', 'Is that what you think?'), when='!lasse'),
            on(250, say('gareth', "First Roland, and then somebody takes Lasse's tablets."), say('dan', 'Maybe he forgot them.'), say('gareth', 'Is that what you think?'),
               when='lasse'),
            on(950, say('gareth', 'Sorry. Two hundred, to a crest. I lost my place.')),
            on(1400, say('gareth', 'Can I ask you something?'), say('dan', 'Go on.')),
            on(1900, say('gareth', "If you knew something about somebody. Something they'd really want to know. You'd tell them, wouldn't you?")),
            on(2450, say('dan', 'Course I would.')),
            on(3120, figure('line', off=5.0, show=260, gone=45), sfx('whisper'), scare=True, alt=7300),
            on(3700, say('dan', 'Please tell me you saw them.'), say('gareth', 'Saw who?'), alt=7620, scare=True),
            on(4951, figure('cardead', off=-5.2, show=300, keep=True), sfx('hazard')),
            on(5120, say('gareth', "That's his car. They've not even moved it yet.")),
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
            say('dan', 'They knew my dad. Roland and Lasse. They were all there together, in Wales, in ninety-three.'),
            say('ava', 'So were a lot of people.'),
            say('dan', 'Somebody took his tablets, Ava.'),
            say('ava', "Or he's an old man and he forgot them. Come on. You're exhausted."),
            say('ava', "It's very sad. But it isn't your fault. Everybody drove past him. I was watching, and nobody even slowed down.", when='!lasse'),
            say('ava', 'And you saved him. You were the only one who stopped. I was watching, and I thought, oh, well done. Good for you.', when='lasse'),
            say('dan', "I don't know what to do."),
            say('ava', "You don't have to do anything. Cwtch in."),
            say('dan', "What's a cwtch?"),
            say('ava', "It's Welsh. It's a cuddle. My gran used to say it."),
            music('low'), pic('se_woods'), cue('signe waits'),
            say('danv', 'When I got back, Signe was waiting by my car. The snow had already covered her footprints.'),
            say('signe', "It's after the stage, Daniel."),
            say('dan', 'What?'),
            say('signe', "You said we'd talk. After the stage."),
            say('dan', "I'm so tired, Signe. Can we do it tomorrow?"),
            wait(1.5),
            say('signe', 'Sure. Tomorrow.'),
            say('danv', "She must have stood out there for an hour. All I had to do was tell her. I'd been practising it the whole way back."),
        ],
    }],
}

# ---------------------------------------------------------------------- 3. THE GOOD DAY
C3 = {
    'id': 'c3', 'n': 3, 'title': 'THE GOOD DAY', 'place': 'GREECE', 'date': 'JUNE 2026', 'pic': 'gr_sea',
    'about': 'Sun, dust, and the best driving of your life. Gareth is wearing shorts. Nobody has died since February.',
    'goal': 3, 'rally': 'gr',
    'open': interview(
        15,
        ('q', "You're doing really well. Stay awake for me."),
        ('a', "I'm so tired."),
        ('q', 'I know. Tell me about something nice. Tell me about Greece.'),
        ('a', 'Greece was great. Greece was the best day we ever had.'),
        ('q', 'What did you do?'),
        ('a', 'Nothing. We just drove. Gareth sang the whole way.')) + [
        title('3', 'THE GOOD DAY'),
        music('sun'), pic('gr_sea'),
        say('gareth', "Look at that. That's the actual sea. We've got one of those at home, but it's brown."),
        say('dan', 'What are you wearing?'),
        say('gareth', 'Shorts.'),
        say('dan', 'How old are they?'),
        say('gareth', "Older than you, probably. They've never let me down."),
        say('danv', "Nobody had died since February. It's amazing how quickly that starts to feel normal."),
        say('gareth', 'I brought a little girl up, you know. Did I ever tell you that?'),
        say('dan', "What? No! You've got a daughter?"),
        say('gareth', "My niece. My brother's girl. He died before she was born, and her mum couldn't manage, so she came to me. I was twenty-three."),
        say('gareth', 'Every night it was a cwtch and a story. The same story, for years.'),
        say('dan', "Three years we've been sitting next to each other, and you never said."),
        say('gareth', 'Well. You never asked me about my brother.'),
        wait(1.0),
        say('dan', 'Where is she now?'),
        say('gareth', 'She talks for a living. God knows where she gets it from.'),
        say('gareth', "What about you? Is there anything you've never told me?"),
        say('dan', 'Like what?'),
        say('gareth', "I don't know. Anything. It's a nice day for it."),
        say('dan', "No. I don't think so."),
        say('gareth', "No? All right, then. Come on. Let's go and frighten some goats."),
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
            on(3500, say('gareth', "You know, when you're like this, you're better than your dad was.")),
            on(4400, say('gareth', "I'm having a really good day, Dan. I just wanted to say that out loud.")),
            on('finish', say('gareth', 'Beer. Then the sea. Then another beer.')),
        ],
        'after': [
            music('low'), pic('gr_bar'),
            say('amory', "Excuse me. It's Kerr, isn't it? You're Alastair's boy! Philip Amory. I was the doctor on half your father's rallies."),
            say('dan', 'Oh, hi. Nice to meet you. Do you live out here?'),
            say('amory', "I retired here, for my chest. Best thing I ever did. And who's this, your co-driver?"),
            wait(1.0),
            say('gareth', 'Evening, Doctor.'),
            say('amory', "I'm sorry, have we..."),
            say('gareth', "Gareth Pryce. You've met me before. I was a lot younger, and I was covered in my brother's blood."),
            wait(1.3),
            say('amory', "I'm so sorry. I think my wife's waiting for me."),
            cue('amory goes'),
            say('dan', 'What was all that about?'),
            say('gareth', "He signed Owen's death certificate. He put that he died instantly."),
            say('dan', "And he didn't?"),
            say('gareth', 'No, Dan. It took him five hours.'),
            say('danv', "I knew that already. I'd known for three years. I just told him how sorry I was."),
            say('gareth', 'Thanks.'),
            music('ava'), pic('gr_terrace'),
            say('danv', "Ava's room was over the hotel garden. We sat outside with a bottle of wine. It was about one in the morning when the noise started."),
            sfx('knock3'), wait(2.6),
            say('dan', "What's that?"),
            say('ava', "It's just the pipes. It's an old hotel."),
            sfx('knock3'), wait(2.6),
            say('dan', 'It sounds like somebody banging on a door.'),
            say('ava', 'So ring reception.'),
            say('dan', 'They must have heard it. Half the hotel must have heard it.'),
            say('ava', "Then somebody'll go and look, won't they?"),
            sfx('knock3'), wait(2.2),
            say('ava', 'Thirty-eight, thirty-nine, forty...', quiet=True),
            say('dan', 'What are you counting?'),
            say('ava', 'How many minutes since you last looked at your phone. Put it away. Come to bed.'),
            say('danv', 'It went on for about forty minutes. It got slower, and then it stopped, and I was glad, because I wanted to sleep.'),
        ],
    }, {
        'id': 'c3s2', 'name': 'AGHII THEODORI', 'stageId': 'GreeceS4LoutrakiCut2Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_CLOUDS', 'start': 20 * 3600 + 900, 'music': 'drive2',
        'say': "The second evening. The doctor is dead, Signe has left you, and you're about to win.",
        'before': [
            music('cold'), pic('gr_sauna'),
            say('signe', "It's that English doctor. Somebody wedged a chair under the door of the sauna, and he couldn't get out."),
            say('dan', 'Oh, God.'),
            say('signe', 'He was in there all night, with the heat right up. Half the hotel heard him knocking. They all thought it was the pipes.'),
            say('signe', 'Your room is right there. Did you hear anything?'),
            say('dan', 'No. I was asleep.'),
            say('signe', "You weren't in your room, Daniel. I knocked on your door at one o'clock."),
            wait(1.3),
            say('signe', 'Who is it?'),
            say('dan', 'Signe...'),
            say('signe', 'Is it Ava?'),
            wait(1.2),
            say('signe', "You came home from Sweden smelling of her perfume. And I thought, no. He'd tell me. He wouldn't let me find out like that."),
            say('dan', "It doesn't mean anything."),
            say('signe', 'Then why did you do it?'),
            say('dan', 'I was going to tell you.'),
            say('signe', 'When? After the stage?'),
            wait(1.1),
            say('signe', "Five years. And you couldn't even give me one honest sentence."),
            say('dan', "Signe, please. Don't go."),
            say('signe', "Go and drive your car. It's the only thing you're any good at."),
            cue('signe goes'), wait(1.4),
        ],
        'events': [
            on('line', say('avatv', "That's twenty cars through, and nobody's put a foot wrong yet. I honestly don't know how they do it.")),
            on(300, say('avatv', 'Mikko Aaltola, clean through every split tonight. He makes it look so easy.')),
            on(900, say('gareth', "You've not said a word since breakfast.")),
            on(1600, say('dan', 'Signe knows.'), say('gareth', 'About you and the telly girl? Dan, everybody knows. We were all waiting for you to do the decent thing.')),
            on(2560, sfx('knock1'), dark(0.5), scare=True, alt=2700),
            on(2650, sfx('knock1'), dark(0.6), scare=True, alt=2790),
            on(2740, sfx('knock1'), dark(0.9), scare=True, alt=2880),
            on(3080, say('dan', "What's that noise? In the back?"), say('gareth', "There's nothing in the back.")),
            on(3490, figure('face', off=-0.6, show=165, gone=16), sfx('sting2'), dark(1.4), scare=True, alt=3890),
            on(4000, say('gareth', "They're saying he was knocking for forty minutes."), alt=4200),
            on(4550, say('gareth', "You'd want to know who heard him, wouldn't you? If he was your family.")),
            on('finish', say('gareth', "That's the best we've ever driven. You'd think I'd be happier.")),
        ],
        'after': [
            music('low'), pic('gr_end'),
            say('gareth', "She's gone, Dan. She got a lift to the airport with Mikko's lot."),
            say('dan', "I'll ring her."),
            say('gareth', 'And say what?'),
            say('dan', "I don't know. That I'm sorry."),
            say('gareth', 'Are you?'),
            say('dan', "What's that supposed to mean?"),
            say('gareth', 'Nothing. Get some sleep.'),
            cue('gareth goes'),
            say('danv', 'That night I got the list out again. Roland Brandt, second name. Lasse Ek, third name. And at the bottom, as the witness, Dr Philip Amory.'),
            say('danv', 'Somebody was going after the people on that list. And as far as I knew, I was the only one who had it.'),
            say('danv', "I should have gone to the police. But they'd have asked me why I'd kept it. And then I'd have had to tell Gareth."),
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
        ('q', "You're doing fine. Tell me about Wales."),
        ('a', 'There was an accident.'),
        ('q', 'Was it an accident?'),
        ('a', "I didn't know it was her."),
        ('q', "That's not what I asked you.")) + [
        title('4', 'FLAT OVER CREST'),
        music('low'), pic('wa_service'),
        say('danv', "November. Wales, the last rally of the year. I hadn't spoken to Signe for five months."),
        say('gareth', 'I hate this forest.'),
        say('dan', "This is where it happened, isn't it? Your brother."),
        say('gareth', 'Who told you that?'),
        say('dan', "You did. Didn't you?"),
        say('gareth', "No. I don't think I did."),
        wait(0.7), cue('signe comes'),
        say('danv', "Then Signe came over, and I've never been so glad to see anybody."),
        say('signe', "Hi. Sorry, I wouldn't ask, but Mikko's dropped our notes in a puddle. They're ruined. Have you got a spare set?"),
        say('dan', "Of course. Here, take these. They're Gareth's."),
        say('signe', 'Thank you. You look terrible, by the way.'),
        say('dan', "You don't."),
        say('signe', "Don't do that."),
        say('dan', 'Sorry.'),
        say('signe', 'Listen. I need to tell you something. It\'s about Ava.'),
        say('dan', 'Signe, not now. Please.'),
        say('signe', "It's not about that. It's about who she is. I saw her real name on a form, and it's..."),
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
            on(180, say('gareth', "I can't see a thing. Just trust the notes.")),
            on(700, figure('board', off=0.8, show=95, gone=15), sfx('sting1'), scare=True, alt=1240),
            on(950, say('dan', "There's somebody with a board!"), say('gareth', "Where? There's nobody there, Dan."), alt=1500, scare=True),
            on(1980, say('gareth', "Hang on. This isn't my writing.")),
            on(2300, say('dan', "What do you mean, it's not your writing?"), say('gareth', "Somebody's changed it.")),
            on(2820, figure('board', off=-0.8, show=95, gone=14), sfx('sting3'), dark(1.6), scare=True, alt=3690),
            on(3200, say('gareth', "This next one's a left four, over a crest. Somebody's crossed it out and written flat."), say('dan', "We'd have been killed!"), alt=3950),
            on(4480, say('gareth', "I think that's the idea.")),
            on('finish', say('gareth', "Who's been in my bag, Dan?")),
        ],
        'after': [
            music('cold'), pic('wa_service'), cue('signe is gone'),
            say('gareth', 'My bag was in your room on Thursday night.'),
            say('dan', "You think I did this? I'd have been killing myself as well."),
            say('gareth', 'No. I think you had somebody in there with you.'),
            say('dan', 'Leave Ava out of it.'),
            say('gareth', "I didn't say Ava."),
            wait(1.1),
            say('gareth', "Is there anything you want to tell me? Anything at all? I'm asking you nicely, and I'm only going to do it once."),
            say('dan', 'Like what?'),
            say('gareth', 'You tell me.'),
            say('danv', "He knew. I don't know how, but he knew about the list. All I had to do was say yes."),
            say('dan', "We're due out in five minutes."),
            say('gareth', "Right. Fine. Let's go, then."),
        ],
    }, {
        'id': 'c4s2', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_FOG', 'start': 21 * 3600 + 2400, 'music': 'drive3',
        'say': 'Eleven kilometres in the fog. Mikko and Signe are in the car right in front of you.',
        'stop': {'at': 7085, 'flag': 'signe', 'before': 70, 'past': 110},
        'events': [
            on(200, say('gareth', "I'll read, you drive. Let's just get it done.")),
            on(1750, say('gareth', 'My brother died on this stage.'), say('dan', 'I know.'), say('gareth', 'Yeah. So you said.')),
            on(3000, say('dan', "If you've got something to say to me, say it.")),
            on(3300, say('gareth', "I've been waiting three years for you to say something to me.")),
            on(4100, say('dan', "At least Signe's got good notes. I gave her the spare set.")),
            on(4330, say('gareth', "The spares? Dan, they were in the same bag! You've got to st...", key='cutoff'), sfx('static'), hush(True)),
            on(4560, say('danv', 'Then the intercom went dead.')),
            on(4850, figure('board', off=0.6, show=100, gone=15), sfx('sting2'), dark(1.6), scare=True, alt=5400),
            on(5900, sfx('breath')),
            on(6420, dark(0, level=0.45, until=7560, keep=True), sfx('powerdown')),
            on(6480, say('danv', 'And then one of the headlights.')),
            on(6700, figure('board', off=1.2, show=90, keep=True, at=7085, still=True)),
            on(7330, say('danv', "There was somebody on the crest with a board. I'd been seeing them all year. I didn't even lift.", when='!signe')),
            on(9200, sfx('static'), hush(False)),
            on(9900, say('dan', "Gareth? The intercom's back. Can you hear me?")),
            on(10700, sfx('breath')),
            on('finish', wait(2.0), say('gareth', 'That was Signe, Dan. With the board. That was Signe.')),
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
            say('danv', "This is what I see when I close my eyes. She's standing on the crest, in the rain, holding that board out with both hands."),
            say('danv', "And she's looking right at me."),
            wait(1.2),
            pic('wa_corner'),
            say('helen', "Mr Kerr? I'm Helen Marsh. I run the rally. I think you should sit down."),
            say('dan', "Where's Signe?"),
            say('helen', "Mikko's alive. They're cutting him out of the car now."),
            say('dan', "Where's Signe?"),
            say('helen', "She got herself out. She took the SOS board and walked back up to the crest, so that nobody else would hit him. She stood there for forty minutes."),
            say('helen', "She was bleeding inside. She probably didn't even know. When somebody finally stopped, it was too late."),
            say('dan', 'What do you mean, when somebody finally stopped?'),
            say('helen', 'The twelfth car stopped. Eleven went past her.'),
            wait(1.0),
            say('helen', 'You were the first one, Mr Kerr.'),
            card('data', rows='board'),
            wait(1.0),
            say('dan', "I couldn't hear you. The intercom was dead."),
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
        say('vaughan', "I'm Detective Inspector Vaughan. I'm sorry about your friend, Mr Kerr. I'm afraid I have to ask you some questions."),
        say('dan', "She wasn't my friend. She was... We were together for five years."),
        say('vaughan', 'But not any more.'),
        say('dan', 'No.'),
        say('vaughan', 'The notes in her car had been changed. Every warning at that corner was crossed out. And they came from you.'),
        say('dan', "I didn't do that. I didn't know!"),
        say('vaughan', 'Who else could have got at them?'),
        say('dan', "They were in my hotel room on Thursday. I wasn't on my own."),
        say('vaughan', 'Who was with you?'),
        say('danv', 'I thought, here it comes. And I was almost glad.'),
        say('dan', "Ava. The commentator. We've been seeing each other since December."),
        say('vaughan', "I've just spoken to her. She was very kind about you."),
        say('vaughan', 'She says the two of you have hardly ever spoken. She thinks you might be having some sort of breakdown.'),
        wait(1.3),
        say('dan', "That's not true. Ask anybody. Ask Gareth!"),
        say('vaughan', 'I did ask Gareth. He told me to ask you.'),
        say('vaughan', "I can't stop you from driving. But don't leave Wales."),
        pic('stewards'),
        say('danv', "They didn't cancel the rally. They never do. They called the last day a tribute."),
        say('helen', "There were eleven of you who went past her. Everyone gets the same form. There's only one question on it."),
        say('dan', 'What did the others put?'),
        say('helen', "I'm not supposed to tell you that."),
        wait(0.8),
        say('helen', 'They all put no.'),
        sfx('phone'),
        card('phone', who='AVA', words="I'm so sorry about the police. I panicked. Just say no, Dan. Everyone else has. x"),
        cut('form'),
        ask('form', 'DID YOU SEE AN SOS BOARD?', ['yes', 'YES'], ['no', 'NO']),
        say('helen', 'You put yes.', when='form_yes'),
        say('dan', 'There was a board. She was holding it. I saw her.', when='form_yes'),
        say('helen', "I've been handing out these forms for thirty-three years. You're the first person who's ever done that.", when='form_yes'),
        say('helen', "No board was shown. Right. That's what they all put in ninety-three, as well.", when='form_no'),
        say('dan', 'What do you mean, in ninety-three?', when='form_no'),
        say('helen', 'There was another one, you know. On that same corner. I typed the statement. I was twenty-one, and Roland Brandt stood behind me and told me what to put.'),
        say('helen', "I'm on post twelve this afternoon, we're short of marshals. Come and find me there. I'd like to tell somebody the truth before I retire."),
    ],
    'stages': [{
        'id': 'c5s1', 'name': 'AFON BIDNO', 'stageId': 'WelesS4HafrenSouthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_RAIN', 'start': 8 * 3600 + 1800, 'music': 'drive2',
        'say': "Sunday morning, in the rain. Gareth reads you the notes. He won't say anything else.",
        'events': [
            on(300, say('dan', 'Gareth, please talk to me.'), wait(1.5)),
            on(1000, say('dan', 'Shout at me, then. Say something!')),
            on(1500, wait(1.0), say('danv', 'He read me every corner of that stage. He never said one other word.')),
            on(2230, sfx('whisper'), say('signe', 'After the stage, Daniel.', quiet=True), scare=True, alt=2330),
            on(2420, say('dan', 'What?')),
            on(3150, say('signe', 'You promised me.', quiet=True), scare=True, alt=3900),
            on(3300, hush(True), say('signe', "Why didn't you stop?", quiet=True), scare=True, alt=4060),
            on(3780, figure('board', off=0.3, show=190, gone=11), sfx('scream'), dark(2.6), scare=True, alt=4560),
            on(4000, hush(False), alt=4800),
            on('finish', say('danv', 'When we got to the end he undid his belts, got out, and walked back. It was six miles.')),
        ],
        'after': [
            music('grief'), pic('hospital'),
            say('danv', "Mikko was awake. They'd put metal pins in both his legs."),
            say('dan', "I'm so sorry, Mikko."),
            say('mikko', "I was upside down. I couldn't see anything. But I could hear her. She was up on the road, shouting for somebody to stop."),
            say('mikko', "And then I heard your car. I know your car, Kerr. It's got that whistle."),
            say('mikko', "She was shouting your name. She knew it was you. And you didn't even slow down.", when='!signe'),
            say('mikko', "I heard you stop. I thought, thank God, it's Daniel. And then I heard you drive away.", when='signe'),
            say('dan', "I didn't know it was her."),
            say('mikko', 'So what? You knew it was somebody.'),
            wait(1.2),
            say('mikko', "This was in her jacket. It's got your name on it."),
            card('paper', name='notebook'),
            say('mikko', "I've read it, and it makes no sense. Those aren't notes for any road I know."),
            say('mikko', 'Five years she read to me, and she never made one mistake. So if I were you, I would read it again.'),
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
            say('helen', "Everyone heard me. It's an open channel. The whole rally can hear it."),
            say('gareth', "Somebody's blocked up the vent on this heater."),
            say('helen', 'It was a present. It had a ribbon on it, and a little card. It said, stay warm.'),
            say('gareth', 'Did it say anything else?'),
            say('helen', "Ten to five. I didn't know what that meant."),
            say('gareth', "That's when Owen died."),
            say('gareth', 'The medics are here. Get back in the car, Dan.'),
        ],
        'after': [
            music('cold'), pic('post12'),
            cue('helen is saved', when='helen'),
            say('danv', 'They found Helen when they went to collect the tent. Somebody had given her a gas heater as a present, and blocked up the vent.', when='!helen'),
            say('danv', 'Every crew on the rally had heard her on the radio. We all thought Control was dealing with it. Control thought we were.', when='!helen'),
            say('danv', 'Helen lived. The first thing she asked for was a pen.', when='helen'),
            music('low'), pic('wa_bag'),
            say('gareth', 'Open it.'),
            say('dan', 'Gareth...'),
            say('gareth', 'Open the bag, Dan.'),
            wait(1.0),
            say('gareth', "A ring. My brother's name on a bit of paper. And a tape, with your dad's handwriting on it."),
            say('dan', 'How long have you known?'),
            say('gareth', "Since Sweden. Somebody rang me up and told me to look in your bag. I didn't believe her."),
            say('dan', 'Her?'),
            say('gareth', 'I looked anyway. And then I waited for you to tell me. I gave you so many chances, Dan.'),
            say('dan', 'I was going to.'),
            say('gareth', 'Is that why you gave me the job?'),
            say('dan', 'What?'),
            say('gareth', 'Three years ago. You could have had anybody. But you found out what your dad did, and you felt bad, so you gave me a job.'),
            wait(1.2),
            say('dan', 'Yes.'),
            say('gareth', "Well. At least that's honest."),
            say('gareth', "What's on the tape?"),
            say('dan', "It's from inside his car. From that night."),
            say('gareth', 'Have you listened to it?'),
            say('dan', 'No.'),
            say('gareth', "Then let's listen to it."),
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
        ('a', 'Everybody loved him.'),
        ('q', 'Did you?'),
        ('a', 'Of course I did. He was my dad.')) + [
        title('6', '1993'),
        music('tape'), pic('w93_car'),
        say('alastair', 'Is this thing recording? Good. Roland wants a tape for the sponsors. Say hello, Ron.'),
        say('ron', 'Hello, Ron.'),
        say('alastair', "Ladies and gentlemen, my co-driver. He also does children's parties."),
        say('brandt', 'Alastair, you are eleven seconds behind. Eleven seconds, to a boy who painted his own car.', radio=True),
        say('alastair', "He's quick, Roland. What do you want me to do about it?"),
        say('brandt', "I have forty people to pay. If you lose, I can't pay them. So I would like you to win.", radio=True),
        say('ron', "He's a nice lad, you know. Owen Pryce. His little brother reads the notes for him. Gareth. They sing."),
        say('alastair', 'They sing?'),
        say('ron', 'In the car. Hymns, mostly.'),
        say('alastair', "God help us. We're losing to a choir."),
    ],
    'stages': [{
        'id': 'c6s1', 'name': 'FEDW FAIN', 'stageId': 'WelesS3HafrenNorthCut1Reverse', 'car': 'SubaruImprezaS3',
        'weather': 'WT_HEAVY_RAIN', 'start': 21 * 3600 + 1800, 'music': 'tape',
        'say': "You are Alastair Kerr. You're second, by eleven seconds, and you're not used to it.",
        'events': [
            on('line', say('brandt', "Just win, Alastair. I don't need to know how.", radio=True)),
            on(200, say('ron', "It's like a river up here. Take it easy.")),
            on(1100, say('alastair', 'How old is he, this Pryce?'), say('ron', "Twenty-six. His girlfriend's having a baby.")),
            on(1900, say('alastair', "Daniel's one next week. He screams like a gearbox.")),
            on(2620, figure('back', off=2.8, show=190, gone=24), sfx('sting3'), scare=True, alt=4480),
            on(2850, say('ron', 'Bloody hell! Was that a marshal?'), scare=True, alt=4720),
            on(3900, say('alastair', "What's he doing that I'm not?"), say('ron', "Do you want me to be honest? Nothing. He's just quicker than you.")),
            on(5450, say('alastair', "Nobody's quicker than me.")),
            on('finish', say('brandt', 'Still eleven seconds, Alastair.', radio=True)),
        ],
        'after': [
            music('tape'), pic('w93_car'),
            say('ron', 'Last one now. Cwmbiga. You could always just finish second, you know.'),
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
            on('line', say('ron', "That's him gone. Two minutes, and then it's us.")),
            on(300, say('alastair', "Give me the notes early. I'm going to push.")),
            on(1900, say('ron', "Look at his tracks. He's not backing off anywhere.")),
            on(3750, say('brandt', 'Pryce is fourteen seconds ahead at the split. Fourteen!', radio=True)),
            on(4900, say('alastair', 'Come on. Come on, you lovely thing.')),
            on(6250, say('ron', "Al, his tracks have stopped. He was here, and now there's nothing.")),
            on(6620, figure('board', off=0.9, show=150, keep=True, at=7085, still=True)),
            on(6900, say('ron', "There's a boy in the road! He's got the red board! Al, stop!")),
            on(7030, say('alastair', 'Keep going. Somebody else will stop.'), sfx('scream93')),
            on(7650, say('ron', "That was Gareth Pryce. That was Owen's little brother.")),
            on(8250, say('alastair', "I didn't see anybody.")),
            on(8700, say('ron', 'Al, he was standing right there.')),
            on(9200, say('alastair', 'Did you see a board, Ron?')),
            on(9800, say('ron', "No. I didn't see a board.")),
            on(10250, say('alastair', 'Good. Neither did I.')),
            on('finish', say('brandt', "Congratulations, Alastair. You've won.", radio=True)),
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
            say('gareth', 'He was still alive, you see. Down there. He kept asking me what number we were on. It gave us something to talk about.'),
            say('gareth', 'He died at ten to five in the morning. He asked me to look after the baby.'),
            pic('w93_office'),
            say('danv', 'By lunchtime there was a statement. Roland told them what to put. Helen typed it. The doctor wrote that Owen had died instantly.'),
            say('danv', 'And forty-one crews queued up and signed it, one after the other, and went home.'),
            card('paper', name='statement'),
            pic('wa_bag'),
            say('gareth', "They all told me I'd never held it up. The police, the papers, everybody. After a few years I started to wonder if they were right."),
            wait(1.2),
            say('dan', 'Who rang you, Gareth? Who told you to look in my bag?'),
            say('gareth', "You're not going to like it."),
            say('dan', 'Who was it?'),
            music('interview'), pic('black'), sfx('pass'), card('count', car=39), wait(1.2),
            say('q', "And the man who died, in 1993. What was his name?"),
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
            say('ava', "There we are. That wasn't so hard, was it?"),
        ],
    }],
}

# ---------------------------------------------------------------------- 7. THE FORTY-SECOND CAR
C7 = {
    'id': 'c7', 'n': 7, 'title': 'THE FORTY-SECOND CAR', 'place': 'WALES', 'date': 'SUNDAY 15 NOVEMBER 2026, NIGHT', 'pic': 'wreck',
    'about': "The last stage of the year, back at Owen's corner. You're the first car on the road. There are forty-two behind you.",
    'goal': 0, 'rally': 'wa',
    'open': [
        title('7', 'THE FORTY-SECOND CAR'),
        music('low'), pic('wa_bag'),
        say('danv', 'That came later. Two hours before that I was still in one piece, and Gareth was telling me who it was.'),
        say('gareth', "It's Ava, Dan."),
        say('dan', "What's Ava?"),
        say('gareth', "My niece. The one who talks for a living. Her name's Ava Pryce."),
        wait(1.3),
        say('dan', 'No.'),
        say('gareth', "When she was little she'd ask me for a story, and I'd tell her that one. The board, and the rain, and the cars going past. Every night till she was twelve."),
        say('gareth', "I thought I was helping. I thought she'd want to know about her dad."),
        say('dan', 'I told her about the list. In December. The first night we met.'),
        say('gareth', 'I know. She told me.'),
        card('paper', name='notebook'),
        say('dan', 'Signe worked it out. Look. The first letter of every line.'),
        say('gareth', 'Ava is Owen\'s. Oh, you clever, clever girl.'),
        say('dan', "That's what she was trying to tell me. And I said, after the stage."),
        wait(0.9),
        say('dan', 'But Ava was on air every time. I heard her!'),
        say('gareth', "She records it. She said exactly the same thing in Monte and in Greece. Twenty cars through, and nobody's put a foot wrong."),
        say('dan', "She knew Roland was in his socks. You couldn't see that from the street."),
        say('gareth', 'She told him to go out and wave for the camera. Then she locked the door behind him.'),
        say('dan', 'How do you know that?'),
        say('gareth', 'Because I went up there. That night. I tried to break his door down, that\'s how I did my hand. And she was standing at the end of the corridor.'),
        say('gareth', 'She said, leave it, Uncle Gar. Somebody else will come. And I went to bed.'),
        wait(1.2),
        say('dan', 'You let him die.'),
        say('gareth', "Yeah. I did. And you've had my brother's name in your bag for three years. So that's the pair of us."),
        say('dan', 'We have to tell the police.'),
        say('gareth', "She's got a rule. If one person stops, they live. That's all it takes, one person. She says that's all she ever wanted to see."),
        say('gareth', "She'll be up at the corner tonight. I know she will. So we'll drive up there, and we'll stop, and we'll get out and talk to her. You and me."),
        say('dan', 'And what if nobody\'s there?'),
        say('gareth', 'Then we stop anyway. For Owen. And for Signe.'),
    ],
    'stages': [{
        'id': 'c7s1', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_FOG', 'start': 22 * 3600, 'music': 'drive3',
        'say': "You're first on the road. It's seven kilometres to the corner, and this time you're going to stop.",
        'crash': 7075,
        'events': [
            on('line', say('gareth', "Nice and gentle. We're not racing anybody.")),
            on(500, say('dan', "I've got to tell you something. It's about the intercom.")),
            on(850, say('dan', "It didn't break. I pulled your lead out. I just wanted you to stop talking.")),
            on(1250, say('gareth', 'I know. I watched you do it.')),
            on(1900, say('dan', "And in Sweden. Keep going, somebody else will stop. I've been telling people you said that.")),
            on(2350, say('gareth', "I know who said it, Dan. I was sitting next to you.")),
            on(2950, say('dan', "It's what my dad said. It's on the tape. Word for word.")),
            on(3750, say('dan', "I'd already listened to it. Three years ago. There was a board. You held it up, and every one of them saw you.")),
            on(4150, wait(1.2), say('gareth', 'Say that again.')),
            on(4450, say('dan', 'There was a board, Gareth. You did everything right.')),
            on(4900, say('gareth', "Thank you. That's all I ever wanted anybody to say.")),
            on(5500, say('gareth', '(singing) Calon lân yn llawn daioni...')),
            on(6250, say('gareth', 'Left four tightens three, over crest. This is it. Slow down now.')),
            on(6500, figure('board', off=0.0, show=260, keep=True, at=7120, still=True)),
            on(6830, say('gareth', 'There she is. Brake, Dan.')),
            on(6950, say('dan', "I am braking! There's nothing there!"), sfx('pedal')),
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
            say('dan', "Please. You've got a radio. Call somebody."),
            say('ava', 'I did. I said you were both fine and the road was clear. They believed me. People do. I think it\'s the voice.'),
            cue('a car goes past'), sfx('pass'), card('count', car=1), wait(1.0),
            say('ava', "That's the first one. He saw your lights down here. Look, he's slowing down. And now he's going."),
            say('dan', 'Ava, please.'),
            say('ava', "There's forty-two cars behind you tonight. That's one more than my dad got. So you can't say I'm not fair."),
            say('dan', 'Signe never did anything to you.'),
            say('ava', "No. She didn't."),
            wait(1.0),
            say('ava', 'I changed those notes for you, Dan. You gave them to her. I was standing in the trees when she came back up the road with that board.'),
            say('ava', "And I heard your car coming, and I thought, oh, it's all right. He'll stop. It's Signe. Of course he'll stop."),
            say('dan', 'You could have helped her!'),
            say('ava', 'So could you.'),
            wait(1.0),
            say('ava', "We've got a while. So tell me about it. All of it, from the beginning. Can you tell me your name?"),
            wait(1.0), pic('black'),
            say('danv', "So I told her. That's what you've been listening to."),
            pic('wreck'),
            cue('a car goes past'), sfx('pass'), card('count', car=41), wait(1.0),
            say('ava', 'Forty-one.'),
            say('dan', 'Was any of it real? You and me?'),
            say('ava', 'Some of it.'),
            say('ava', 'I kept hoping you\'d tell him, you know. Or her. Anybody. I gave you a whole year.'),
            wait(1.0),
            say('ava', "There's one left. The last car on the road. I don't even know who it is."),
        ],
    }, {
        'id': 'c7s2', 'name': 'BANC GWYN', 'stageId': 'WelesS3HafrenNorthCut2Forward', 'car': 'Peugeot208Rally4',
        'weather': 'WT_HEAVY_FOG', 'start': 23 * 3600 + 1500, 'music': 'none', 'last': True,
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
        say('gareth', "There's a man down there, trapped in his car. He's not been a very good friend to me. Will you help me get him out?"),
        music('end'), pic('wreck'), cue('gareth comes down'),
        wait(1.2),
        say('ava', "Well. There you go. That's all anybody ever had to do."),
        say('gareth', 'Hold the torch, Ava.'),
        wait(1.4),
        say('ava', 'Okay, Uncle Gar.'),
        say('danv', 'She held the torch while they cut me out. Her hand never shook.'),
        say('danv', 'Then she sat down on the bank, and put her hands in her lap, and waited for the police.'),
        pic('hospital_end'),
        say('nurse', "There's a man here with a cassette player. I've told him it's not visiting time."),
        say('gareth', "I've played it to the police. I've played it to the BBC. I played it to a lady in the car park."),
        say('dan', 'What did she say?'),
        say('gareth', 'She said, was that you, shouting? And I said, yes. That was me.'),
        wait(1.2),
        say('dan', "They'll want a statement from me."),
        say('gareth', 'I know. I brought you a form.'),
        card('paper', name='form_yes'),
        say('danv', "I'd ticked no, the first time. I tore it up and did it again.", when='form_no'),
        say('danv', 'Everybody who drove past me that night filled in the same form. One of them ticked yes. I never got to say thank you.'),
        pic('dawn'),
        say('danv', "There's a sign up at the corner now. It just says Owen's."),
        say('danv', 'I go up there most weeks. I talk to Signe. I tell her all the things I was going to tell her after the stage.'),
        say('danv', "It takes about a minute. That's the bit I can't get past. It only ever would have taken a minute."),
        wait(0.8),
        say('gareth', 'Are you ready? Left four tightens three, over crest.'),
        say('dan', "And what if there's somebody there?"),
        say('gareth', 'Then you stop, you daft sod.'),
        title(TITLE, 'THE END'),
    ],
    'end_past': [
        music('none'), pic('black'), sfx('pass'), card('count', car=42), wait(2.2),
        pic('wreck'),
        say('gareth', 'No! No, come back! Come back!', quiet=True),
        say('ava', 'Forty-two.'),
        wait(1.4),
        say('ava', 'I really thought that one was going to stop.'),
        say('dan', "Don't go. Please."),
        say('ava', "I'm not going anywhere."),
        wait(1.0), music('grief'), pic('dawn'), cue('nobody there'),
        card('data', rows='end'),
        wait(1.5),
        say('avatv', "And that's car forty-two home, safe and sound, and that's everybody in. What a night. Drive safely, wherever you are."),
        pic('police'), cue('vaughan alone'),
        say('vaughan', "Forty-two crews went past that corner. I've had forty-two forms back."),
        card('paper', name='form_no'),
        say('vaughan', 'Not one of them saw a thing.'),
        wait(1.0), music('none'), pic('black'), wait(1.6),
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
