"""DON'T STOP: the story mode's script (the plot, who is who and why: docs/story-mode.md). Every word the player reads or,
later, hears is in this file; what does something with them is story.py.

A scene is a list of beats (say, pic, music, sfx, card, title, wait, ask, flag); a stage is a list of events, on(metres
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
    """A picture (story/pics/<name>.jpg). set: played in the game's own engine where it can be (cinesets.py), the picture
    shown wherever it can't."""
    return dict(o, do='pic', name=name)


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
    'id': 'c1', 'n': 1, 'title': 'WAVING', 'place': 'MONTE CARLO', 'date': 'JANUARY 2026', 'pic': 'sospel',
    'about': "Fourteen below in Sospel, the night before the Turini. On a third floor balcony a man in a dress shirt is "
             "waving at the crowd.",
    'goal': 10, 'rally': 'mc',
    'open': interview(
        3,
        ('q', 'Say your name.'),
        ('a', 'Daniel Kerr.'),
        ('q', 'And what do you do, Daniel?'),
        ('a', 'I drive rally cars.'),
        ('q', 'Are you comfortable?'),
        ('a', 'No.'),
        ('q', 'Start with the first one.'),
        ('a', 'Roland. The balcony.'),
        ('q', 'Start with him waving.')) + [
        title('1', 'WAVING'),
        music('cold'), pic('sospel'),
        say('danv', "January. Sospel, the night before the Turini. Fourteen below, and the whole town out in the street to look at the cars."),
        say('danv', 'On the third floor of the Hôtel des Alpes there was a man in a dress shirt, waving.'),
        say('gareth', "That's Roland Brandt, that is. Half cut already, look at him."),
        say('signe', 'Wave back, Daniel. He used to sign your cheques.'),
        say('danv', 'So I waved. We all did. There must have been forty of us down there, waving.'),
        say('gareth', "Keen, isn't he? Both arms."),
        say('signe', "It's cold, for a shirt."),
        say('dan', "He'll go in when he's cold."),
        say('danv', "That was ten past nine. I know because I've been asked."),
        pic('service_snow', set='c1_service'),
        say('danv', "Signe reads the notes for Mikko Aaltola. I drive against Mikko Aaltola. We'd been doing that, and sharing a bed, for five years."),
        say('signe', "Don't be late, don't be stupid, don't be second."),
        say('dan', "That's my line."),
        say('signe', 'I know. You never use it.'),
        say('danv', "There was a ring in my helmet bag. There'd been a ring in my helmet bag since June."),
        sfx('phone'),
        card('phone', who='AVA', words='41 steps from the lift to your door. I counted. x'),
        say('gareth', 'Who\'s that, this time of night?'),
        say('dan', 'Nobody. Television.'),
        say('gareth', "Mm. Get your hat on, Dan."),
    ],
    'stages': [{
        'id': 'c1s1', 'name': 'TURINI', 'stageId': 'MonteCarloS1BolleneShort2Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_CLOUDS', 'start': 20 * 3600 + 1800, 'music': 'drive1',
        'say': 'Night. Dry, mostly. Gareth has a table booked for ten.',
        'events': [
            on('line', say('avatv', "Twenty cars through, and nobody's found the limit yet. Or they've found it, and they're not telling us.")),
            on(180, say('gareth', "Nice and tidy, now. I've a dinner booked.")),
            on(900, say('gareth', 'My brother used to say the Turini was a staircase with ideas.')),
            on(1500, say('dan', 'Which brother?'), say('gareth', 'Only had the one.')),
            on(2500, say('gareth', 'Your dad won this, twice. He ever tell you how?'), say('dan', 'Constantly.')),
            on(4260, figure('back', off=0.6, show=190, gone=17), sfx('sting1'), dark(1.6), alt=5600, scare=True),
            on(4460, say('dan', 'Jesus. There was someone in the road.'),
               say('gareth', "There was nobody in the road, Dan."), alt=5800, scare=True),
            on(5150, say('gareth', "You're tired. Sleep tonight, will you? In your own bed.")),
            on('finish', say('gareth', "There we are. Both of us still ugly.")),
        ],
        'after': [
            music('ava'), pic('corridor'),
            say('ava', 'Forty-one.'),
            say('dan', 'What?'),
            say('ava', "Steps. From the lift. I count things. Don't look at me like that, you drive at trees for a living."),
            say('danv', "I should say now that I loved Signe. People always want it to be one or the other."),
            say('ava', 'Tell me a secret.'),
            say('dan', "You've had my best one."),
            say('ava', "I know. I'm taking very good care of it."),
            pic('room'),
            say('ava', "What's this? In with your gloves."),
            say('dan', 'Put it back.'),
            say('ava', "It isn't my size."),
            say('ava', 'How long has it been in there?'),
            say('dan', 'A while.'),
            say('ava', "You do like to leave things, don't you?"),
            wait(1.0), sfx('glass'), wait(0.8),
            say('dan', 'What was that?'),
            say('ava', "Somebody else's problem. Come here."),
            say('danv', 'I looked at the clock. Ten to five.'),
        ],
    }, {
        'id': 'c1s2', 'name': "PRA D'ALART", 'stageId': 'MonteCarloS1BolleneShort3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 21 * 3600 + 900, 'music': 'drive2',
        'say': 'The next night. Snow on the pass. They did not stop the rally.',
        'before': [
            music('cold'), pic('morning'),
            say('danv', "They brought Roland down at seven in the morning. The balcony door had locked behind him. His phone was inside, on the bed."),
            say('danv', "He'd frozen in the shape of it. They couldn't get the arm to go down."),
            say('signe', "He wasn't waving."),
            say('dan', "We didn't know."),
            say('signe', 'No. There were forty of us, and we all thought somebody would.'),
            pic('service_snow', set='c1_service'),
            say('dan', 'What have you done to your hand?'),
            say('gareth', 'Door.'),
            say('dan', 'What door?'),
            say('gareth', "One that wouldn't open."),
            say('avatv', "Roland Brandt was seventy-one. The organisers say he'd have wanted them to race. Somebody really ought to have asked him."),
            say('danv', "They didn't stop the rally. They never do."),
        ],
        'events': [
            on(200, say('gareth', 'Go home after this one, Dan.')),
            on(620, say('dan', "We're having a good rally. Why would I go home?")),
            on(900, say('gareth', "Go home to Signe. While there's one there.")),
            on(1120, figure('face', off=-0.8, show=150, gone=16), sfx('sting2'), dark(2.2), scare=True, alt=1270),
            on(1420, say('dan', 'What the hell does that mean?')),
            on(1500, hush(True)),
            on(2150, say('dan', "Gareth? You've stopped talking.")),
            on(2500, sfx('breath')),
            on(2900, hush(False), say('gareth', 'Do you know how long it takes a man to freeze?')),
            on(3250, say('dan', 'Gareth.'), say('gareth', 'Seven hours and forty minutes. I looked it up.')),
            on(4045, dark(1.8), sfx('knock1'), scare=True, alt=4350),
            on('finish', say('gareth', "Don't mind me. I didn't sleep.")),
        ],
        'after': [
            music('low'), pic('list'),
            say('danv', "When my father died they gave me a box. Trophies, mostly. Some tapes. And a sheet of paper from Wales, from 1993."),
            card('paper', name='statement'),
            say('danv', "\"The undersigned state that no board was shown.\" Forty-one crews. My father's name was the first."),
            say('danv', "Roland's was the second."),
            say('danv', "I'd had it three years. I'd never shown it to anybody."),
        ],
    }],
}

# ---------------------------------------------------------------------- 2. SOMEONE WILL STOP
C2 = {
    'id': 'c2', 'n': 2, 'title': 'SOMEONE WILL STOP', 'place': 'SWEDEN', 'date': 'FEBRUARY 2026', 'pic': 'hazards',
    'about': 'Värmland, nineteen below. An old friend of the family drives the course car. He has something to say about '
             'Wales, if you ever ask.',
    'goal': 8, 'rally': 'se',
    'open': interview(
        9,
        ('q', "You said you'd never shown the list to anybody."),
        ('a', 'Yes.'),
        ('q', "We'll come back to that."),
        ('q', 'Can you feel your hands?'),
        ('a', "I'm cold."),
        ('q', 'It was colder in Sweden.')) + [
        title('2', 'SOMEONE WILL STOP'),
        music('low'), pic('service_snow'),
        say('danv', 'Lasse Ek drove against my father for eleven years. These days he drove the course car, first through the stage with the hazards going, to see that it was safe.'),
        say('lasse', "You have Alastair's hands. Coffee? My wife makes it. She also counts my insulin, so if I am dead it is my own fault."),
        say('dan', "Dad said you two went back a long way."),
        say('lasse', 'We had one very bad night together. In Wales.'),
        say('dan', 'Right.'),
        say('lasse', '...'),
        say('lasse', "You have his way of not asking the next question."),
        say('ava', "Lasse! I'm putting a camera in your car tonight. You won't know it's there."),
        say('ava', "Did you hear about Roland's funeral? Nobody came. Poor man. Standing out there in his socks."),
        say('danv', 'I remember her straightening his scarf for him. He was delighted.'),
        pic('trees'),
        say('signe', "You don't sleep."),
        say('dan', "I'm fine."),
        say('signe', 'You say it like a weather report.'),
        say('signe', "Is there something you want to tell me? Before the stage, or after?"),
        say('dan', 'After.'),
        say('signe', 'Okay. After.'),
    ],
    'stages': [{
        'id': 'c2s1', 'name': 'VARGÅSVÄGEN', 'stageId': 'SwedenS1VargasenCut3Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_CLEAR', 'start': 21 * 3600, 'music': 'drive1',
        'say': 'Night, minus nineteen. Lasse went through ahead of you with his hazards on.',
        'stop': {'at': 5640, 'flag': 'lasse', 'before': 60, 'past': 160},
        'events': [
            on(200, say('gareth', 'Minus nineteen. If we go off, nobody gets out for a wander.')),
            on(1200, say('gareth', 'What did Lasse want?'), say('dan', 'He said he knew Dad.')),
            on(1900, say('gareth', 'Lots of people knew your dad. After a fashion.')),
            on(3290, figure('back', off=-3.4, show=200, gone=20), sfx('whisper'), scare=True, alt=2420),
            on(3480, say('dan', 'Did you...'), say('gareth', 'Did I what?'), scare=True, alt=2610),
            on(5330, figure('car', off=5.2, show=420, keep=True, at=5640), say('gareth', 'Lights. Hazards, on the right.')),
            on(5480, say('gareth', 'Keep going. Someone will stop.', key='keepgoing')),
            on(5830, say('dan', 'That was the course car.', when='!lasse')),
            on(6100, say('dan', "Was he in it? Gareth? Was he sitting in it?", when='!lasse')),
            on(6500, say('gareth', 'Eyes front.', when='!lasse')),
            on(6350, say('gareth', "You stopped.", when='lasse'), say('dan', "Of course I stopped."),
               say('gareth', "Thirty-odd years I've been in these cars, boy. You stopped."), when='lasse'),
            on(7470, figure('face', off=0.4, show=220, gone=18), sfx('sting3'), dark(2.4), scare=True, alt=10260),
            on(7750, say('gareth', 'Breathe, Dan.'), alt=10480, scare=True),
            on(9000, say('gareth', "There's nobody behind us, is there? Not a light.")),
            on('finish', say('gareth', "I'm going for a walk. Don't wait up.")),
        ],
        'stopped': [
            music('low'), pic('hazards'), sfx('cardoor'),
            say('dan', "He's not moving. Gareth, he's not moving."),
            say('lasse', 'The pen. It is empty.'),
            say('gareth', "There's a Coke in the door pocket. Get it in him. Small sips."),
            say('lasse', "She counts them. It was full. At lunch, it was full."),
            say('dan', 'How long have you been here?'),
            say('lasse', 'I had my lights on.'),
            say('danv', 'I heard the next car coming a long way off. It slowed down to look at us. Then it went by.'),
            say('gareth', 'The doctor has him. Go on, Dan. Drive.'),
        ],
        'after': [
            music('cold'), pic('hazards'),
            say('danv', "They found him at a quarter to eleven, when the road opened. Forty-three crews had been past.", when='!lasse'),
            say('danv', "Everyone had seen the lights. Everyone thought they were on for a reason.", when='!lasse'),
            say('signe', "We went past him. Mikko said, what's that? And I said, someone will have called it in.", when='!lasse'),
            say('signe', "I said it, Daniel. I said it in between two notes. I didn't even take a breath.", when='!lasse'),
            say('danv', "His insulin pen was empty. Somebody had emptied it.", when='!lasse'),
            say('lasse', "Eleven cars, before you. I counted. A man in a course car with his hazards on, what could be more normal?", when='lasse'),
            say('lasse', "You are not so like him, after all.", when='lasse'),
            say('lasse', "Ask Gareth. Ask him what he was holding in his hands that night.", when='lasse'),
            say('dan', "What night?", when='lasse'),
            say('danv', "They shut the ambulance doors. I could have asked again.", when='lasse'),
            pic('corridor'),
            say('danv', "At four in the morning I went and knocked on Gareth's door. His bed hadn't been slept in."),
        ],
    }, {
        'id': 'c2s2', 'name': 'RANSBYSÄTTER', 'stageId': 'SwedenS1VargasenCut3Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_SNOW', 'start': 20 * 3600 + 2700, 'music': 'drive2',
        'say': 'The same road, the other way. They have left his car where it was.',
        'events': [
            on('line', say('avatv', "It's what makes this sport, isn't it? Whatever happens, they get back in the car.")),
            on(250, say('gareth', "That's two."), say('dan', 'Two what?'), when='!lasse'),
            on(250, say('gareth', "Nearly two."), say('dan', 'Two what?'), when='lasse'),
            on(650, say('gareth', 'Two hundred, to the crest. I was reading.')),
            on(1400, say('dan', "Where were you last night? I knocked."), say('gareth', "Walking.")),
            on(1900, say('dan', "At four in the morning. At minus twenty."), say('gareth', "Couldn't settle.")),
            on(3120, figure('line', off=5.0, show=260, gone=45), sfx('whisper'), scare=True, alt=7300),
            on(3700, say('dan', 'Tell me you saw them.'), say('gareth', 'Spectators, Dan. They come to watch.'), alt=7620, scare=True),
            on(4951, figure('cardead', off=-5.2, show=300, keep=True), sfx('hazard')),
            on(6370, dark(3.0), sfx('heart'), scare=True, alt=8330),
            on(6430, say('gareth', "Dan. Don't look in the mirror.", quiet=True), scare=True, alt=8390),
            on(6590, sfx('sting1'), say('dan', 'What did you say?'), say('gareth', 'I said right five.'), scare=True, alt=8570),
            on(8900, say('gareth', "You ever think you might owe somebody a sentence, Dan? Just the one.")),
            on(9450, say('dan', 'Read the notes, Gareth.')),
            on('finish', say('gareth', 'Notes read.')),
        ],
        'after': [
            music('ava'), pic('room'),
            say('ava', "You're shaking."),
            say('dan', "That's two men off my dad's old results sheets.", when='!lasse'),
            say('dan', "Somebody tried to kill Lasse.", when='lasse'),
            say('ava', "It's a cold country and he was an old man. Cwtch in.", when='!lasse'),
            say('ava', "And you stopped him being dead. Cwtch in, hero.", when='lasse'),
            say('dan', "What's a cwtch?"),
            say('ava', 'A cuddle. I had a gran in Swansea.'),
            pic('trees'),
            say('danv', "Signe was sitting on the bonnet of my car, in the snow, with her hood up. I don't know how long she'd been there."),
            say('signe', "It's after, Daniel."),
            wait(1.6),
            say('signe', 'Okay.'),
            say('danv', "I'd only had to say one sentence. I'd been saying it in my head since the lift."),
        ],
    }],
}

# ---------------------------------------------------------------------- 3. THE GOOD DAY
C3 = {
    'id': 'c3', 'n': 3, 'title': 'THE GOOD DAY', 'place': 'GREECE', 'date': 'JUNE 2026', 'pic': 'seafront',
    'about': 'Sun, dust and the best driving of your life. Gareth sings. That night the hotel pipes keep you awake.',
    'goal': 3, 'rally': 'gr',
    'open': interview(
        15,
        ('q', 'Tell me about a good day.'),
        ('a', 'Why?'),
        ('q', 'People go quiet if you only ask about the bad ones.'),
        ('a', 'Greece. June.'),
        ('q', 'What was good about it?'),
        ('a', 'Gareth sang.')) + [
        title('3', 'THE GOOD DAY'),
        music('sun'), pic('seafront'),
        say('gareth', "Look at that. That's the sea, that is. They just leave it lying there."),
        say('dan', 'Are those shorts?'),
        say('gareth', 'These are heritage.'),
        say('danv', "Nobody had died since February. You'd be amazed how fast that starts to feel like something you've done."),
        say('gareth', "I raised a girl, you know. On my own. My brother's. Never told you that."),
        say('dan', "No. You didn't. What does she do?"),
        say('gareth', "Talks for a living. Like her uncle."),
        say('gareth', "We don't, though. Talk."),
        say('gareth', "Anything you want to tell me, Dan? Good day for it."),
        say('dan', 'No. Why?'),
        say('gareth', "No reason. It's just a nice day."),
    ],
    'stages': [{
        'id': 'c3s1', 'name': 'NEW LOUTRAKI', 'stageId': 'GreeceS4LoutrakiCut1Forward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_CLEAR', 'start': 11 * 3600, 'music': 'sun',
        'say': 'Morning, thirty-one degrees. For once there is nothing wrong.',
        'events': [
            on(150, say('gareth', "Go on then. Show the goats what you've got.")),
            on(900, say('gareth', "Oh, that's lovely. Do that again.")),
            on(1500, say('gareth', "(singing) Calon lân yn llawn daioni...")),
            on(2110, figure('board', off=-3.8, show=230, gone=26), scare=True, alt=2700),
            on(2330, say('dan', "Gareth. Was there a man there, with a board?"), scare=True, alt=2920),
            on(2520, say('gareth', "(singing) Tecach yw na'r lili dlos..."), alt=3080),
            on(3500, say('gareth', "Thing of beauty, that. You're wasted on winning.")),
            on(4400, say('gareth', "I'm going to remember today. I'm telling you now so you know.")),
            on('finish', say('gareth', "Beer. Sea. In that order.")),
        ],
        'after': [
            music('low'), pic('seafront'),
            say('amory', "Kerr! Alastair's boy. Philip Amory. I doctored half your father's rallies. I retired out here for my chest."),
            say('amory', "And who's your co-"),
            wait(1.0),
            say('gareth', 'Evening, Doctor.'),
            say('danv', "I've never seen a face shut like that. He left his glass. He left his change."),
            say('gareth', "That man signed my brother's death certificate. \"Immediate,\" he put. \"Death was immediate.\""),
            say('danv', "I knew. I had a copy of it at home, in a box. I said, I'm sorry."),
            say('gareth', 'Are you?'),
            music('ava'), pic('room'),
            say('danv', "Ava's room was over the hotel spa. We had the window open. About one in the morning the pipes started."),
            sfx('knock3'), wait(2.6),
            say('dan', "What's that?"),
            say('ava', 'Old pipes.'),
            sfx('knock3'), wait(2.6),
            say('ava', '...six, seven, eight...'),
            say('dan', 'What are you counting?'),
            say('ava', "How long since you looked at your phone. Go to sleep, Dan."),
            say('danv', "It went on for about forty minutes. It got slower. I remember thinking somebody ought to ring down."),
        ],
    }, {
        'id': 'c3s2', 'name': 'AGHII THEODORI', 'stageId': 'GreeceS4LoutrakiCut2Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_CLOUDS', 'start': 20 * 3600 + 900, 'music': 'drive2',
        'say': 'Dusk on the second day. You are quick, and you have not slept.',
        'before': [
            music('cold'), pic('steam'),
            say('signe', "He was in the steam room. Somebody had put a chair under the handle."),
            say('signe', "Half the hotel heard him knocking. They thought it was the pipes."),
            say('signe', 'You are on the first floor. What did you hear?'),
            say('dan', 'Nothing. I was asleep.'),
            say('signe', "You weren't in your room, Daniel. I knocked too."),
            wait(1.2),
            say('signe', "I'm not going to shout. I read notes for a living. I just tell people what's coming."),
            say('signe', "You will say it meant nothing. Then you will say it's over. Then you will ask me who told me."),
            say('signe', "Nobody told me. You smell of television make-up."),
            say('dan', 'Signe.'),
            say('signe', "Left, long, tightens. That's us. Go and drive your car."),
        ],
        'events': [
            on('line', say('avatv', "Twenty cars through, and nobody's found the limit yet. Or they've found it, and they're not telling us.")),
            on(300, say('avatv', "Aaltola, clean as you like through every split tonight. He makes it look so easy.")),
            on(900, say('gareth', "You've not said a word since breakfast.")),
            on(1600, say('dan', "Signe knows."), say('gareth', "Signe's known for months, mun. She was giving you room to be decent in.")),
            on(2560, sfx('knock1'), dark(0.5), scare=True, alt=2700),
            on(2650, sfx('knock1'), dark(0.6), scare=True, alt=2790),
            on(2740, sfx('knock1'), dark(0.9), scare=True, alt=2880),
            on(3080, say('dan', "What's that? In the back?"), say('gareth', "There's nothing in the back, Dan. There's no back seats.")),
            on(3490, figure('face', off=-0.6, show=165, gone=16), sfx('sting2'), dark(1.4), scare=True, alt=3890),
            on(4000, say('gareth', "He knocked for forty minutes, they reckon."), alt=4200),
            on(4550, say('gareth', "I'd want to know who heard him. Wouldn't you?")),
            on('finish', say('gareth', "Best we've ever driven. Funny, isn't it?")),
        ],
        'after': [
            music('low'), pic('seafront'),
            say('danv', "There's a photograph from that night. Everybody in it is looking at something outside the frame."),
            say('danv', "Mikko had lost over a minute with a puncture. He threw his helmet at the hedge."),
            say('gareth', "She's packed, Dan. She's gone to the airport with Mikko's lot."),
            say('dan', "I'll ring her."),
            say('gareth', "When?"),
            say('danv', "Brandt. Ek. Amory. The second name on the sheet, the fifth, and the doctor who witnessed it."),
            say('danv', "I got the ring out and looked at it. Then I looked at the list. I put them both back in the same bag."),
        ],
    }],
}

# ---------------------------------------------------------------------- 4. FLAT OVER CREST
C4 = {
    'id': 'c4', 'n': 4, 'title': 'FLAT OVER CREST', 'place': 'WALES', 'date': 'SATURDAY 14 NOVEMBER 2026', 'pic': 'board',
    'about': "Hafren forest at night, in fog. Thirty-three years ago Gareth's brother died up here. Somebody has been in "
             "Gareth's bag.",
    'goal': 5, 'rally': 'wa',
    'open': interview(
        22,
        ('q', 'You keep calling it an accident.'),
        ('a', 'It was an accident.'),
        ('q', 'Which part?'),
        ('a', '...'),
        ('q', 'How fast were you going?'),
        ('a', "I don't remember."),
        ('q', 'I do.')) + [
        title('4', 'FLAT OVER CREST'),
        music('low'), pic('service_rain'),
        say('danv', 'Llanidloes. Rain, then fog. The last rally of the year, and the last stage of it would be Cwmbiga, on the Sunday night. It always is.'),
        say('gareth', "Hafren. They planted it so close together the birds have to walk."),
        say('danv', "I hadn't seen Signe in five months, except in results."),
        say('signe', "Mikko has dropped our notes in a puddle the size of Norway. They're soup. Do you have a spare set?"),
        say('dan', "Always. Here. They're Gareth's, copied fair."),
        say('signe', "Thank you. You look terrible."),
        say('dan', "You don't."),
        say('signe', "Daniel, there's a thing I have to say to you. It's about Ava."),
        say('dan', "Signe, please. Not in the rain."),
        say('signe', "It isn't about that. It's her name, her actual..."),
        say('control', "Car one to the time control. Car one."),
        say('dan', 'After. I promise. After the stage.'),
        wait(1.0),
        say('signe', 'After. Okay.'),
    ],
    'stages': [{
        'id': 'c4s1', 'name': 'SEVERN', 'stageId': 'WelesS4HafrenSouthFullReverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_FOG', 'start': 20 * 3600, 'music': 'drive2',
        'say': 'Night and fog. Gareth has found something in his notes.',
        'events': [
            on(180, say('gareth', "Can't see the end of the bonnet. Trust the book.")),
            on(700, figure('board', off=0.8, show=95, gone=15), sfx('sting1'), scare=True, alt=1240),
            on(950, say('dan', 'Somebody with a board...'), say('gareth', "I'd know, Dan. I'd know if there was a board."), alt=1500, scare=True),
            on(1980, say('gareth', "Hang on. That's not my writing.")),
            on(2300, say('dan', "What isn't?"), say('gareth', 'Somebody has been in my book.')),
            on(2820, figure('board', off=-0.8, show=95, gone=14), sfx('sting3'), dark(1.6), scare=True, alt=3690),
            on(3200, say('gareth', "There's a left four on the next one, over a crest. It's crossed out. It says flat."), alt=3950),
            on(4300, say('gareth', "I know that corner. I'd know that corner dead.")),
            on('finish', say('gareth', "Who had my bag on Thursday?")),
        ],
        'after': [
            music('cold'), pic('service_rain'),
            say('danv', "Forty minutes, and then Cwmbiga. We'd run it tonight, and once more on the Sunday to finish."),
            say('gareth', "Thursday night my bag was in your room."),
            say('dan', "You think I did it? I'd be killing myself."),
            say('gareth', "I think somebody was in your room, Dan. And I don't think it was the maid."),
            say('dan', "Leave Ava out of it."),
            say('gareth', "I never said a name."),
            wait(1.0),
            say('gareth', "There's one thing I've waited for you to say to me. All season. I'd have taken it on a bad day. I'd have taken it on a napkin."),
            say('danv', "So he knew. I understood that much, standing there. I didn't know how, and I didn't ask."),
            say('dan', "We're due out."),
        ],
    }, {
        'id': 'c4s2', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_FOG', 'start': 21 * 3600 + 2400, 'music': 'drive3',
        'say': 'Eleven and a half kilometres. Mikko and Signe are the car in front of you.',
        'stop': {'at': 7085, 'flag': 'signe', 'before': 70, 'past': 110},
        'events': [
            on(200, say('gareth', "I'll read. You drive. We'll do it like strangers.")),
            on(1750, say('gareth', "My brother died up here."), say('dan', 'I know.'), say('gareth', 'I know you know.')),
            on(3000, say('dan', "If you've got something to say, say it.")),
            on(3300, say('gareth', "It's not me that's got something to say.")),
            on(4100, say('dan', "Your notes are fine. I gave Signe the spare set, she's not complaining.")),
            on(4330, say('gareth', "You gave her the wh...", key='cutoff'), sfx('static'), hush(True)),
            on(4520, say('danv', "The intercom went, about four kilometres in.")),
            on(4850, figure('board', off=0.6, show=100, gone=15), sfx('sting2'), dark(1.6), scare=True, alt=5400),
            on(5900, sfx('breath')),
            on(6420, dark(0, level=0.45, until=7560, keep=True), sfx('powerdown')),
            on(6480, say('danv', 'Then the lights.')),
            on(6700, figure('board', off=1.2, show=90, keep=True, at=7085, still=True)),
            on(7330, say('danv', "There was another one on the crest. I'd stopped counting them.", when='!signe')),
            on(9200, sfx('static'), hush(False)),
            on(9900, say('dan', "Gareth? You're back. Gareth?")),
            on(10700, sfx('breath')),
            on('finish', wait(2.0), say('gareth', "That was Signe.")),
        ],
        'stopped': [
            music('none'), pic('board'), sfx('rain'),
            say('danv', 'I stopped. I want that written down. I stopped.'),
            say('danv', "She was standing in my one good headlight with the board held out in both hands. Her mouth was moving."),
            say('danv', "Gareth was hitting the dashboard. I thought, he's angry with me."),
            say('danv', "There's a clock. There's always a clock. I drove on."),
        ],
        'after': [
            music('grief'), pic('corner'),
            say('danv', "Their notes said flat."),
            say('helen', "Mikko Aaltola is alive. They're cutting him out."),
            say('helen', "She got herself out. She walked back up to the crest with the board, so nobody else would come over it and hit him. She stood there for forty minutes."),
            say('helen', "She was bleeding inside the whole time. The twelfth car stopped."),
            say('dan', 'The twelfth?'),
            say('helen', 'Eleven went past her, Mr Kerr. You were the first.'),
            card('data', rows='board'),
            wait(1.0),
            say('dan', "The intercom was out. I couldn't hear you."),
            say('gareth', 'I was shouting, Dan.'),
            say('gareth', 'I was shouting the whole time.'),
        ],
    }],
}

# ---------------------------------------------------------------------- 5. NO BOARD WAS SHOWN
C5 = {
    'id': 'c5', 'n': 5, 'title': 'NO BOARD WAS SHOWN', 'place': 'WALES', 'date': 'SUNDAY 15 NOVEMBER 2026', 'pic': 'form',
    'about': 'Eleven crews are given the same form, with one question on it. Ten of them have already answered.',
    'goal': 0, 'rally': 'wa',
    'open': interview(
        30,
        ('q', 'What did you say, when they told you she was dead?'),
        ('a', 'I asked if the stage would count.'),
        ('q', 'And did it?'),
        ('a', 'Yes.')) + [
        title('5', 'NO BOARD WAS SHOWN'),
        music('low'), pic('police'),
        say('vaughan', "Detective Inspector Vaughan. Let's start again, Mr Kerr. Somebody altered those pace notes. It was a set out of your bag."),
        say('dan', "I didn't write that."),
        say('vaughan', "You gave them to a woman who'd left you. Where was the bag on Thursday night?"),
        say('dan', 'In my hotel room.'),
        say('vaughan', 'And who was in the room?'),
        say('danv', "I thought, now it comes out. I was nearly glad."),
        say('dan', "Ava. The commentator. We've been... since December. She was with me all night."),
        say('vaughan', "I've spoken to her. She was very upset for you."),
        say('vaughan', "She says you've exchanged about ten words in your life."),
        wait(1.2),
        say('vaughan', "I can't stop you driving. I'd take it as a kindness if you didn't go far."),
        pic('form'),
        say('danv', "They hadn't stopped the rally. A tribute, they called it."),
        say('helen', "There were eleven of you. Everyone gets the form. It's one question."),
        say('helen', "The other ten have done theirs."),
        sfx('phone'),
        card('phone', who='AVA', words="I'm so sorry about the police. I panicked. Say no, Dan. They all said no. x"),
        ask('form', 'DID YOU SEE AN SOS BOARD?', ['yes', 'YES'], ['no', 'NO']),
        say('helen', "...", when='form_yes'),
        say('helen', "Thirty-three years I've been handing out these forms. You're the first person who ever ticked that.", when='form_yes'),
        say('helen', "I typed one, once. For forty-one people to sign. I was twenty-one. I typed what I was told.", when='form_yes'),
        say('helen', "\"No board was shown.\" Yes. That's what the others put.", when='form_no'),
        say('helen', "It's what they put the last time. I should know. I typed it.", when='form_no'),
        say('dan', 'What last time?', when='form_no'),
        say('helen', "I'm on post twelve this afternoon, we're short of marshals. Come and find me there. I'd like to tell somebody. I don't mind who."),
    ],
    'stages': [{
        'id': 'c5s1', 'name': 'AFON BIDNO', 'stageId': 'WelesS4HafrenSouthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_RAIN', 'start': 8 * 3600 + 1800, 'music': 'drive2',
        'say': "Sunday morning, rain. Gareth reads the notes. He doesn't say anything else.",
        'events': [
            on(300, say('dan', "Talk to me."), wait(1.5)),
            on(1000, say('dan', "Shout at me, then.")),
            on(1500, wait(1.0), say('danv', "He read me every corner of it. Beautifully. He might have been reading it to a wall.")),
            on(2230, sfx('whisper'), say('signe', 'Flat.', quiet=True), scare=True, alt=2330),
            on(2420, say('dan', 'What?')),
            on(3150, say('signe', 'Left. Long. Tightens.', quiet=True), scare=True, alt=3900),
            on(3300, hush(True), say('signe', "It's after, Daniel.", quiet=True), scare=True, alt=4060),
            on(3780, figure('board', off=0.3, show=190, gone=11), sfx('scream'), dark(2.6), scare=True, alt=4560),
            on(4000, hush(False), alt=4800),
            on('finish', say('danv', "He got out at the stop line and walked back to service. It was six miles.")),
        ],
        'after': [
            music('grief'), pic('hospital'),
            say('danv', "Mikko was awake. They'd pinned his legs into a sort of scaffolding."),
            say('mikko', "I was upside down. I could not see. But I can hear, Kerr."),
            say('mikko', "I know every engine on this rally. Yours has a whistle, when you are on full throttle."),
            say('mikko', "I hear her shouting to you. I hear the whistle. It comes, and it goes past. It did not even lift.", when='!signe'),
            say('mikko', "I hear it stop. I think, good, it's Kerr, it's Daniel. And then I hear it go up through the gears.", when='signe'),
            say('dan', "I didn't know it was her."),
            say('mikko', "No. You thought it was only somebody."),
            wait(1.0),
            say('mikko', "This was in her jacket. It has your name on. I have read it. It's not notes for any road that I know."),
            card('paper', name='notebook'),
            say('mikko', "All week she was reading to you. You should have listened, one time."),
        ],
    }, {
        'id': 'c5s2', 'name': 'OSPREYS', 'stageId': 'WelesS3HafrenNorthCut2Reverse', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_HEAVY_CLOUDS', 'start': 16 * 3600 + 900, 'music': 'drive3',
        'say': "Last light. This road goes past the corner the other way. Helen is on post twelve.",
        'stop': {'at': 2560, 'flag': 'helen', 'before': 60, 'past': 160},
        'events': [
            on(300, say('danv', "He came back for the start. He put his belts on. He didn't look at me.")),
            on(1000, sfx('static'), say('helen', 'Control... this is post twelve...', radio=True)),
            on(1550, say('helen', "...the heater... I can't seem to get up...", radio=True)),
            on(1900, say('dan', "Did you hear that?")),
            on(2150, say('helen', '...somebody... post twelve...', radio=True)),
            on(2250, say('dan', 'Control will have it.'), figure('tent', off=6.4, show=400, keep=True, at=2560)),
            on(2900, sfx('static'), when='!helen'),
            on(3620, figure('line', off=4.6, show=190, gone=30), sfx('whisper'), scare=True, alt=3780),
            on(4150, figure('candles', off=-4.8, show=260, keep=True, at=4390), music('none')),
            on(4400, dark(1.4, level=0.8), sfx('heart'), scare=True, alt=4450),
            on(4520, say('gareth', "She lit that crest up like a church, Dan.")),
            on(5000, music('drive3')),
            on('finish', say('gareth', 'Get your helmet bag. I want to show you something.')),
        ],
        'stopped': [
            music('low'), pic('tent12'), sfx('cardoor'),
            say('dan', "Helen? Christ. Gareth, get the flaps open. Get her out in the air."),
            say('helen', 'I did call. I did keep calling.'),
            say('dan', "I know. We heard you."),
            say('helen', "Everybody heard me. It's an open channel."),
            say('helen', "Somebody left me a heater. It had a ribbon on it. It said, stay warm. Ten to five."),
            say('gareth', '...'),
            say('gareth', "Drive, Dan. The medics have her. Drive."),
        ],
        'after': [
            music('cold'), pic('tent12'),
            say('danv', "They found Helen Marsh when they came to collect the tent. There was a gas heater in there with her, and somebody had stopped the vent.", when='!helen'),
            say('danv', "Every crew had her on the radio. We all thought Control had it. Control thought we did.", when='!helen'),
            say('danv', "Helen lived. She asked for a pen before she asked for water.", when='helen'),
            music('low'), pic('tape'),
            say('gareth', "Go on. Open the bag."),
            say('gareth', "Ring. List. And a cassette with your father's writing on. You've carried it round with you all year like a stone in your shoe."),
            say('dan', "How long have you known?"),
            say('gareth', 'Since Sweden. A girl told me.'),
            say('dan', "I was going to tell you."),
            say('gareth', "I know. I sat next to you while you were going to."),
            wait(0.8),
            say('gareth', "It's the in-car, from that night. I've never heard it. I've only ever been in it."),
            say('gareth', "Play it, Dan."),
            sfx('cassette'),
        ],
    }],
}

# ---------------------------------------------------------------------- 6. 1993
C6 = {
    'id': 'c6', 'n': 6, 'title': '1993', 'place': 'WALES', 'date': 'SUNDAY 21 NOVEMBER 1993', 'pic': 'typewriter',
    'about': "Your father's tape. Your father's car. The last night stage, in the rain, eleven seconds behind a boy from "
             "Rhayader.",
    'goal': 0, 'rally': 'w93',
    'open': interview(
        38,
        ('q', 'What was on the tape?'),
        ('a', 'My father.'),
        ('q', 'What was he like?'),
        ('a', 'Everybody loved him.'),
        ('q', "Let's hear him.")) + [
        title('6', '1993'),
        music('tape'), pic('rain93'),
        say('alastair', "Is this thing on? Good. Roland wants a recording for the sponsors. Say something, Ron."),
        say('ron', "Something."),
        say('alastair', "Ladies and gentlemen, my co-driver, the wit."),
        say('brandt', "Pryce leads you by eleven seconds. A boy, in a car his brother painted. I have forty people on a payroll, Alastair.", radio=True),
        say('alastair', "He's quick, Roland. It's not a crime."),
        say('brandt', "It is not a crime. It is only expensive.", radio=True),
        say('ron', "He starts two minutes in front of us. Owen Pryce. His kid brother reads for him. Gareth."),
        say('alastair', "They say he sings in there."),
    ],
    'stages': [{
        'id': 'c6s1', 'name': 'FEDW FAIN', 'stageId': 'WelesS3HafrenNorthCut1Reverse', 'car': 'SubaruImprezaS3',
        'weather': 'WT_HEAVY_RAIN', 'start': 21 * 3600 + 1800, 'music': 'tape',
        'say': "You are Alastair Kerr. You are second, and you are not used to it.",
        'events': [
            on('line', say('brandt', 'I do not need to know how you do it.', radio=True)),
            on(200, say('ron', "It's running like a river up here.")),
            on(1100, say('alastair', "How old is he?"), say('ron', 'Pryce? Twenty-seven. Got a baby on the way, somebody said.')),
            on(1900, say('alastair', "I'd a boy last year. Daniel. Screams like a gearbox.")),
            on(2620, figure('back', off=2.8, show=190, gone=24), sfx('sting3'), scare=True, alt=4480),
            on(2850, say('ron', "Marshal. In the road, the bloody fool."), scare=True, alt=4720),
            on(4050, say('alastair', "What does he do that I don't?"), say('ron', 'Honest? He lifts for people.')),
            on(5450, say('alastair', "Then he'll lift tonight.")),
            on('finish', say('brandt', 'Still eleven. Still eleven, Alastair.', radio=True)),
        ],
        'after': [
            music('tape'), pic('rain93'),
            say('ron', "Last one. Cwmbiga. You could settle for second."),
            say('alastair', "Could I? You've met me."),
            say('ron', "It's just a rally, Al."),
            say('alastair', "It's never just the rally. It's whether they stop the car in the street and say, are you him?"),
        ],
    }, {
        'id': 'c6s2', 'name': 'CWMBIGA, 1993', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SubaruImprezaS3',
        'weather': 'WT_STORM', 'start': 23 * 3600 + 2400, 'music': 'drive3',
        'say': 'The last stage. Owen Pryce went in two minutes ago.',
        'stop': {'at': 7085, 'flag': 'past', 'before': 70, 'past': 110, 'overlay': True},
        'events': [
            on('line', say('ron', "That's him gone. Two minutes.")),
            on(300, say('alastair', "Read them early. I want them early.")),
            on(1900, say('ron', "He's not lifted anywhere. Look at the ruts. He's not lifted once.")),
            on(3750, say('brandt', "He is fourteen in front at the split. Fourteen.", radio=True)),
            on(4900, say('alastair', "Come on. Come on, you lovely thing.")),
            on(6350, say('ron', "Al, there's no more ruts. He was here, and there's no more ruts.")),
            on(6620, figure('board', off=0.9, show=150, keep=True, at=7085, still=True)),
            on(6930, say('ron', "There's a lad in the road. He's got the board out. Al, it's the red board!")),
            on(7030, say('alastair', "Keep going. Someone else will stop."), sfx('scream93')),
            on(7300, say('ron', '...')),
            on(7650, say('ron', "That was Gareth Pryce. That was Owen's brother.")),
            on(8300, say('alastair', "I didn't see a board.")),
            on(8750, say('ron', 'Al...')),
            on(9150, say('alastair', "Did you see a board, Ron?")),
            on(9750, say('ron', '...no.')),
            on(10200, say('alastair', "There we are, then.")),
            on('finish', say('brandt', "Congratulations, Alastair. You have won.", radio=True)),
        ],
        'stopped': [
            music('none'), pic('black'),
            say('q', "That isn't what he did."),
            say('q', 'Drive on.'),
        ],
        'after': [
            music('low'), pic('typewriter'),
            say('danv', "Forty-one cars, in an hour and twenty minutes. Then the road went quiet, and there was nobody left to show a board to."),
            say('danv', "By lunchtime there was a sheet of paper. Roland dictated. A girl from the radio room typed it. A doctor put \"immediate\"."),
            card('paper', name='statement'),
            pic('tape'),
            sfx('cassette'),
            say('gareth', "Five hours he took. Ten to five in the morning."),
            say('gareth', "He couldn't see the road, from where he was. He asked me what number we were up to. So I counted them for him. It gave us something to do."),
            say('gareth', "And after, they all told me I'd never held it up. Forty-one of them. I believed them, some years."),
            say('dan', "I hired you because..."),
            say('gareth', "I know why you hired me. I said yes because I wanted to see how long you could sit there."),
            wait(0.8),
            say('gareth', "And now there's people dying off that list, and I know who's doing it, and I haven't said. So that's the pair of us."),
            say('dan', 'Who, Gareth?'),
            music('interview'), pic('black'), sfx('pass'), card('count', car=39), wait(1.0),
            say('q', 'And the man in the car. In 1993.'),
            say('a', 'Owen Pryce.'),
            say('q', 'Say it properly.'),
            say('a', 'A driver. He was a driver.'),
            sfx('pass'), card('count', car=40),
            say('q', 'Properly, Dan.'),
            wait(1.6),
            music('none'),
            say('dan', 'Your father.'),
            wait(1.4),
            pic('wreck'), sfx('sting4'),
            say('ava', "There. That wasn't so hard, was it?"),
        ],
    }],
}

# ---------------------------------------------------------------------- 7. THE FORTY-SECOND CAR
C7 = {
    'id': 'c7', 'n': 7, 'title': 'THE FORTY-SECOND CAR', 'place': 'WALES', 'date': 'SUNDAY 15 NOVEMBER 2026, NIGHT', 'pic': 'wreck',
    'about': 'Cwmbiga again, the last stage of the year. Forty-two cars start behind you.',
    'goal': 0, 'rally': 'wa',
    'open': [
        title('7', 'THE FORTY-SECOND CAR'),
        music('low'), pic('service_rain'),
        say('danv', "Two hours before that, I was still standing up."),
        say('gareth', "Other kids had Goldilocks. She had that. The board, the rain, the cars. I told it her every night until she was twelve."),
        say('gareth', "I thought it was grief. It was instructions."),
        say('dan', "The list. I told her about the list."),
        say('danv', "In December, at the test in Gap. The first night. I wanted somebody to know it and not mind."),
        say('gareth', "She minded."),
        card('paper', name='notebook'),
        say('gareth', "Read me that again. Signe's page. Just the first letters."),
        say('dan', "A. V. A."),
        say('danv', "It said it all the way down. She'd found it on an accreditation form. That was the thing she'd wanted to tell me in the rain."),
        say('dan', "But Ava was on air. Every time. She was live."),
        say('gareth', "Was she? \"Nobody's found the limit yet.\" She said it in Monte. She said it in Greece. Same breath in the same place. She records them, Dan. She was always very organised."),
        say('dan', "And the socks. Roland was behind a wall, up there. How did she know he was in his socks?"),
        say('gareth', "She asked him to go out on the balcony and give the camera a wave."),
        wait(0.8),
        say('gareth', "She's got a rule. She rang me up to tell me it, as if I'd be proud. If one person stops, they live. She won't lift a finger either way."),
        say('dan', "And you didn't tell the police."),
        say('gareth', "She's all there is of him."),
        say('gareth', "She'll be at the corner. So we'll go up there, and we'll stop the car, and we'll get out. The two of us. That's the plan. It's the only one anybody ever needed."),
    ],
    'stages': [{
        'id': 'c7s1', 'name': 'CWMBIGA', 'stageId': 'WelesS3HafrenNorthFullForward', 'car': 'SkodaFabiaRSRally2',
        'weather': 'WT_LIGHT_FOG', 'start': 22 * 3600, 'music': 'drive3',
        'say': 'First on the road. Seven kilometres to the corner. This time you mean to stop.',
        'crash': 7075,
        'events': [
            on('line', say('gareth', "Steady away. We're not racing.")),
            on(500, say('dan', "I unplugged you."), say('gareth', "What?")),
            on(850, say('dan', "Last night. The intercom didn't go. I pulled your lead out.")),
            on(1250, say('gareth', "I know you did, mun. I watched you do it.")),
            on(1900, say('dan', "And in Sweden. \"Someone will stop.\" That was me.")),
            on(2350, say('gareth', "That was you."), say('dan', "I've been telling it as if it was you.")),
            on(2950, say('gareth', "I expect he did that and all. Your dad.")),
            on(3750, say('dan', "I had the tape for three years. There was a board. You held it up. Everybody saw you.")),
            on(4150, wait(1.2), say('gareth', "Say it again.")),
            on(4450, say('dan', "There was a board, Gareth.")),
            on(4900, say('gareth', "There we are. That's all I wanted. That's thirty-three years, that is.")),
            on(5500, say('gareth', "(singing) Calon lân yn llawn daioni...")),
            on(6250, say('gareth', "Left four tightens three, over crest. And she'll be on the top of it.")),
            on(6500, figure('board', off=0.0, show=260, keep=True, at=7120, still=True)),
            on(6830, say('gareth', "There she is. Brake now, Dan. Nice and early.")),
            on(6950, say('dan', "There's nothing there. The pedal's gone to the floor."), sfx('pedal')),
            on(7040, say('gareth', 'Left! Go left!')),
        ],
        'after': [
            music('none'), pic('black'), sfx('crash'), wait(3.5),
            music('interview'), pic('wreck'),
            say('ava', "Don't move your neck. I'm not being kind, it's just that you'll faint, and then I'd have to wait."),
            say('dan', 'Gareth...'),
            say('ava', "Uncle Gar's asleep, up on the bank. I put my coat on him."),
            say('ava', "I only loosened a nut. There was brake fluid under your car all evening, a puddle like a dinner plate. Nine people walked round it, Dan. Nine."),
            say('dan', "Tell them. You've got a radio."),
            say('ava', "I did tell them. I said the crew are fine and the road's clear. They believed me. I've a lovely voice."),
            sfx('pass'), card('count', car=1),
            say('ava', "There's the first. He saw your lights down here, you know. He lifted. Then he didn't."),
            say('ava', "Forty-two cars start behind you tonight. That's one more than my father had. I'm fair."),
            say('dan', 'Signe never signed anything.'),
            say('ava', "No. Signe was meant to be you."),
            say('ava', "I was forty metres off, in the trees. I'd have liked her. I kept the rule, and I counted, and I thought, he'll stop. It's her. He'll stop."),
            say('dan', 'You could have stopped.'),
            say('ava', 'So could you.'),
            say('ava', "We've a while. So tell it me, and don't tidy it. Say your name."),
            wait(1.0), pic('black'),
            say('danv', "So I told her. You've heard it."),
            pic('wreck'),
            sfx('pass'), card('count', car=41), wait(0.8),
            say('ava', "Forty-one."),
            say('dan', 'Did you mean any of it?'),
            say('ava', "It was thirty-eight steps, from the lift. I just liked the number."),
            wait(1.0),
            say('ava', "One left. Last on the road. I don't even know who it is."),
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
            on(320, sfx('static'), say('control', "Car forty-two, you're the last one through. We're told the stage is clear. Go home safe.", radio=True)),
            on(400, figure('board', off=0.2, show=150, keep=True, at=960, still=True, light=True)),
        ],
        'after': [],
    }],
    # (the two ends: the 42nd car stopped, or it didn't)
    'end_stopped': [
        music('none'), pic('road42'), sfx('cardoor'), wait(1.2),
        say('gareth', "You stopped."),
        wait(1.4),
        say('gareth', "What's your name?"),
        card('name'),
        say('gareth', "There's a man down there. He's not... he did a bad thing. He did a lot of nothing, which is the same. Will you help me with him?"),
        music('end'), pic('wreck'),
        say('ava', '...'),
        say('ava', "There. That's all it ever took."),
        say('ava', "Forty-one, forty-two. That's all it was, Uncle Gar. One more car."),
        say('danv', "She held the torch for them while they cut me out. She held it very steady."),
        say('danv', "Then she sat down on the bank and waited for the police, with her hands in her lap, like somebody waiting to be collected."),
        pic('hospital'),
        say('nurse', "There's a gentleman here with a cassette player. I've told him it isn't visiting."),
        say('gareth', "I played it to Vaughan. I played it to the BBC. I played it to a woman in the car park."),
        say('dan', "They'll want a statement."),
        say('gareth', "They've got one. Look."),
        card('paper', name='form_yes'),
        say('danv', "Eleven crews filled in that form on the Sunday morning. Forty-two filled it in on the Monday."),
        say('danv', "One of them ticked yes."),
        say('danv', "I took mine back and did it again.", when='form_no'),
        pic('dawn'),
        say('danv', "They've put a sign up at the corner. It only says Owen's. They asked me what else it should say, and Gareth said, that'll do."),
        say('danv', "I still owe Signe a sentence. I go up there and say it. It takes no time at all. That's what I can't get past. It never took any time at all."),
        say('gareth', "Left four tightens three, over crest."),
        say('dan', 'Caution?'),
        say('gareth', "If there's somebody there, you stop."),
        title(TITLE, 'THE END'),
    ],
    'end_past': [
        music('none'), pic('black'), sfx('pass'), card('count', car=42), wait(2.2),
        pic('wreck'),
        say('gareth', "(a long way off) No. No, no, no. Come back!"),
        say('ava', "Forty-two."),
        say('dan', '...'),
        say('ava', "I know. I really thought that one might."),
        wait(1.0), music('grief'), pic('dawn'),
        card('data', rows='end'),
        wait(1.5),
        say('avatv', "And car forty-two is home, safe and sound, and that's everybody. What a night. Drive safely, wherever you are."),
        pic('police'),
        say('vaughan', "Forty-two crews. I've had forty-two forms back."),
        card('paper', name='form_no'),
        say('vaughan', "\"No board was shown.\""),
        wait(1.0), music('none'), pic('black'), wait(1.6),
        say('ava', 'One more thing.'),
        card('name'),
        ask('board', 'WAS THERE A BOARD?', ['yes', 'YES'], ['no', 'NO']),
        say('ava', "Then why didn't you stop?", when='board_yes'),
        say('ava', "That's what they all put.", when='board_no'),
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
