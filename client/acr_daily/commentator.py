"""WATCH's built-in commentary: two commentators in the booth (David and Ava, both American since the S0 recast of 1 Dec 2026; Jimmie the stage reporter), recorded lines played as things happen on the
stage watched (the user, 30 Nov 2026: "Work on the in-game built-in commentary (english first), just like in FIFA/ EA
FC. Record as much variants of the commentary to be run ONLY IN THE WATCH MODE ... British commentary. Make it look
nice and harmonic with the game").

The lines are recorded once (tools/commentary/record.py, Azure's neural voices) and shipped with the app:
commentary/<lang>/bank.json and one MP3 per line. Nothing is synthesised while watching, nothing is sent anywhere.

    lead     David, the play-by-play voice: the welcome, the launch, the splits, a stop, the finish...
    colour   Ava, the analyst beside him: a word after his (a follow-up), the stage, the car, quiet-moment chat

The two talk to each other, by name (the user, 30 Nov 2026: "synergy ... They refer to each other. They talk to each
other"): they introduce themselves (welcome_named, intro_reply), David asks her (ASK) and she always answers a question
of his, he has a word back after hers (ack_*), she asks him (colour_ask, lead_answer), he cuts in when something
happens mid-chat (cut_in); and now and then, in a quiet moment, a short conversation of theirs that fits it (a scene:
coffee for a sleepy run, tape after a crash, cinnamon buns in Sweden).

What is heard comes from what WATCH shows (watch.py): the car followed (its place on the route, its clock, its gap to
today's #1 at the same place, its dash, how it moves), the studio's pages between cars, TV moving to the other daily.
Spotter turns each tick into events ('stop', 'split_close', 'finish_podium'...), Booth picks what is said: the most
important event waiting (PRIO), never two lines at once, an important one cutting a filler short, the analyst now and
then after the lead (FOLLOW), a quiet run filled with chat. A line is picked among those of its event heard least
lately (history.json in the settings folder: the same line not again soon, from one session to the next).

Only while WATCH is on a stage (a REPLAY only while it plays at its own speed; not a COPILOT crew's co-driver), and only with
SETTINGS > Commentary on (settings 'commentary':
{'on', 'text', 'volume'}). The player is Windows' own (winmm's MCI, the MP3 decoder every Windows has)."""
import ctypes
import json
import os
import queue
import random
import re
import threading
import time

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'commentary')
DEFAULTS = {'on': True, 'text': False, 'music': True, 'volume': 80, 'banter': 'often',
            'radio': True,               # (radio: the drivers' voice messages played on TV as team radio: tvshow.Reporter)
            'lang': 'auto'}              # (the commentary's language: 'auto' the app's, else one picked in SETTINGS)
# The languages the booth speaks, as SETTINGS names them (each its own: a player picks the one they read). The user,
# 2 Dec 2026: "Make some way for user to pick commentary (and thus download)"; David, Ava and Jimmie in every one.
LANG_NAMES = {'en': 'ENGLISH', 'fr': 'FRANÇAIS', 'de': 'DEUTSCH', 'es': 'ESPAÑOL', 'it': 'ITALIANO', 'pt': 'PORTUGUÊS',
              'pl': 'POLSKI', 'hu': 'MAGYAR', 'ja': '日本語', 'zh': '中文'}
# how often the two chat (a scene) in a quiet moment, and the least time between two chats (s): SETTINGS > Commentary
# (the user, 1 Dec 2026, the S0 recast: "I want 2X more banter, they should talk at most every 5 seconds ... People
# talking back and forth": OFTEN the default, a chat about every half minute of quiet; RARE what OFTEN was)
BANTER = {'off': (0.0, 1e12), 'rare': (0.55, 75.0), 'often': (0.8, 25.0)}

# a test's own log of what is said and what the booth sees (a file named by ACR_DAILY_COMMENTARY_LOG; none: nothing)
DEBUG_LOG = os.environ.get('ACR_DAILY_COMMENTARY_LOG') or None


def debug_log(text):
    if not DEBUG_LOG:
        return
    try:
        with open(DEBUG_LOG, 'a', encoding='utf-8') as fh:
            fh.write('%s %s\n' % (time.strftime('%H:%M:%S'), text))
    except OSError:
        pass


def _r(x, n):
    return round(x, n) if isinstance(x, (int, float)) else x

# how much an event matters: the highest waiting is said first; 8 and up cut a filler / intro line short
PRIO = {
    'finish_first': 10, 'finish_fastest': 10, 'finish_close': 10, 'finish_podium': 10, 'finish_top10': 9,
    'finish_mid': 9, 'finish_slow': 9, 'tv_move': 9, 'stop': 9, 'reset': 9, 'impact': 8, 'retired': 8,
    'split_fastest_big': 8, 'split_fastest_small': 8, 'split_close': 7, 'split_down_small': 7, 'split_down_med': 7,
    'split_down_big': 7, 'split_down_huge': 7, 'launch': 7, 'moving_again': 7, 'big_moment': 7, 'on_for_win': 6,
    'stop_long': 6, 'welcome': 6, 'welcome_tv': 6, 'welcome_named': 6, 'welcome_tv_named': 6, 'final_km': 5,
    'welcome_christmas': 6, 'welcome_newyear': 6, 'welcome_halloween': 6, 'name_top': 3,
    'scream_bad': 12, 'scream_good': 12, 'scream_air': 12, 'signoff': 12,   # (a scream: at once, the call after it)
    'scene': 4,                   # (the two chatting: above the studio's pages and a car's small news, so it isn't
                                  # broken off by them; cut short like chat by anything big) 'jump': 5, 'flat_out': 4, 'gaining': 4,
    'losing': 4, 'start_line': 4, 'switch_car': 3, 'hairpin': 3, 'halfway': 3, 'studio_top': 3, 'studio_lines': 3,
    'studio_sectors': 3, 'studio_stage': 3, 'waiting': 2, 'cam_heli': 2, 'cam_onboard': 2,
    # a driver's own line (names.py) in place of the generic one; their finish called before where it puts them
    'name_join': 3, 'name_start': 4, 'name_go': 7, 'name_finish': 11, 'name_drive': 3, 'name_cdrive': 3,
    'name_cfinish': 6, 'name_rep': 6,
    # RANKED TV (ig_rtv): its welcome, the entry list and the standings on the studio, a new stage, its end
    'welcome_ranked': 6, 'welcome_special': 6, 'studio_entry': 3, 'studio_session': 3, 'ranked_stage': 6,
    'ranked_final_stage': 6, 'ranked_over': 10, 'name_winner': 9,
}
# their own names, more (the user, 1 Dec 2026: "I can't hear any driver names from commentators. Make it more often"):
# on every change of car, at the start and away, at the finish; now and then in a quiet moment, and back from a replay
NAME_FOR = {'switch_car': ('join', 1.0), 'start_line': ('start', 0.9), 'launch': ('go', 0.8)}
NAME_FINISH = 0.95                # a finish called with the driver's name first, this often
NAME_QUIET_P = 0.3                # a quiet moment over a car: "Here's X, out on the stage now", this often...
STOP_END_PROG = 0.97              # a car stopped past this much of the stage: at the finish / stop control, not a stop
STUDIO_ROLE_GAP_S = 600.0        # a driver's own studio line (top, second, stretch...): not again within this
STUDIO_PAGE_AGAIN_S = 150.0      # a studio page talked through: not again (come back up) within this
PRE_INTRO_GAP_S = 240.0          # Ava's word on the stage over a car at its start line: not again within this
RETIRE_STAND_S = 25.0            # a car standing mid-stage this long (no finish): their run over ('retired')
TWITCH_SUB_GAP_S = 240.0         # "...and a Twitch subscriber!" after a subscriber's name: at most this often,
TWITCH_SUB_P = 0.6                # this often
NAME_GAP_S = 90.0                # ...the same driver's name not again within this (but for their start, away, finish)
NAME_QUIET_GAP_S = 300.0          # (a quiet moment's: one recorded line a driver, "Let's see how Gomafu is getting on"
#                                   three times in five minutes in the TV test of 1 Dec 2026)
NAME_AFTER_REPLAY_P = 0.5         # back from TV's replay: "Over to X now", this often
# (the user, 1 Dec 2026: "I want commentators to refer to them once in a while (at least once while they are driving)"):
# a car followed while it drives: its driver named this long after it was picked up (their own 'drive' line, David's,
# or Ava's 'cdrive'), then again now and then while it drives on
NAME_DRIVE_FIRST_S = (6.0, 18.0)
NAME_DRIVE_EVERY_S = (60.0, 110.0)   # (40-80 s: six times in five minutes with the joins, in game 1 Dec 2026)
NAME_DRIVE_COLOUR_P = 0.35
NAME_CFINISH_P = 0.35             # a finish: Ava's word on the driver by name, in place of her generic one, this often
# quiet moments: (event, weight) with a car on the stage / between cars
# (the jokes less often since quiet moments come every few seconds: seven in three minutes, in game 1 Dec 2026)
QUIET_CAR = (('filler_drive', 0.38), ('colour_chat', 0.32), ('funny_drive', 0.06), ('colour_funny', 0.07),
             ('carx', 0.08), ('colour_fact', 0.07),         # (carx: the followed car's own story)
             ('colour_ask', 0.05))                           # (Ava asking David how this run ends)
CARX_GAP_S, CARX_FRESH_S = 300.0, 1800.0   # a car's own story: this far apart; skipped once all were heard this lately
QUIET_STUDIO = (('colour_studio', 0.5), ('colour_chat', 0.25), ('colour_funny', 0.1), ('colour_fact', 0.15))
CUTS = 8                          # an event this important cuts short a line under FILLER_MAX
HALT_EVENTS = ('stop', 'stop_long', 'impact', 'reset')          # (the car stopped, hit, put back: _say)
DRIVING_ON_EVENTS = ('big_moment', 'gaining', 'losing')        # (the run going on: not said after a halt)
REPORTER_EVENTS = ('reporter_call', 'reporter')   # Jimmie's segment: his call, the answer, the team radio (Booth._next)
FILLER_MAX = 3
# how long an event may wait to be said (s): after that it is no longer what the screen shows
EXPIRE = {'finish': 12.0, 'split': 6.0, 'welcome': 30.0, 'tv_move': 10.0, 'studio': 8.0, 'intro': 45.0}
EXPIRE_S = 4.0
# the analyst after the lead: (their event, chance); the chance of the first that is drawn
FOLLOW = {
    'welcome': [('intro_followup', 0.75)], 'welcome_tv': [('intro_followup', 0.6)],
    'stop': [('colour_stop', 0.55)], 'stop_long': [('colour_stop', 0.4)], 'reset': [('colour_reset', 0.5)],
    'impact': [('colour_impact', 0.55)], 'big_moment': [('colour_moment', 0.5)], 'launch': [('colour_launch', 0.3)],
    'jump': [('colour_jump', 0.3)], 'finish_fastest': [('colour_fastest', 0.8)], 'finish_first': [('colour_finish', 0.5)],
    'finish_close': [('colour_good', 0.5)], 'finish_podium': [('colour_finish', 0.5)],
    'finish_top10': [('colour_finish', 0.45)], 'finish_mid': [('colour_finish', 0.4)],
    'finish_slow': [('colour_finish', 0.35)], 'gaining': [('colour_good', 0.3)], 'losing': [('colour_bad', 0.3)],
    'on_for_win': [('colour_good', 0.35)], 'studio_top': [('colour_studio', 0.4)],
    'studio_lines': [('colour_studio', 0.35)], 'studio_sectors': [('colour_studio', 0.35)],
    'studio_stage': [('colour_intro', 0.45)],
    # the two by name (14_together.txt): Ava's hello to David; David's word back after her chat, her joke; his
    # answer to her question
    'welcome_named': [('intro_reply', 1.0)], 'welcome_tv_named': [('intro_reply', 1.0)],   # (named: she answers)
    'colour_chat': [('ack_colour', 0.15)], 'colour_fact': [('ack_colour', 0.15)], 'carx': [('ack_colour', 0.12)],
    'colour_funny': [('ack_funny', 0.3)], 'colour_ask': [('lead_answer', 1.0)],
    'welcome_christmas': [('intro_reply', 1.0)], 'welcome_newyear': [('intro_reply', 1.0)],
    'welcome_halloween': [('intro_reply', 1.0)], 'name_top': [('colour_studio', 0.4)],
    'signoff': [('signoff_reply', 0.7)],
    'welcome_ranked': [('intro_ranked', 0.8)], 'welcome_special': [('intro_special', 0.8)],
    'studio_entry': [('colour_entry', 0.7)], 'studio_session': [('colour_session', 0.6)],
    'ranked_stage': [('colour_ranked_stage', 0.45)], 'ranked_final_stage': [('colour_ranked_stage', 0.6)],
}
# a scream before the call, sometimes (the user, 30 Nov 2026: "make sure commentators scream sometimes when something
# happens or laugh when it's funny"): event -> (scream, chance); never two screams within SCREAM_GAP_S
SCREAM_OF = {'stop': ('scream_bad', 0.35), 'impact': ('scream_bad', 0.4), 'big_moment': ('scream_bad', 0.35),
             'reset': ('scream_bad', 0.2), 'jump': ('scream_air', 0.3), 'split_fastest_big': ('scream_good', 0.4),
             'finish_fastest': ('scream_good', 0.5), 'on_for_win': ('scream_good', 0.3),
             'finish_close': ('scream_good', 0.2)}
SCREAM_GAP_S = 25.0
# a laugh from the other one after a funny line (bank 'fun': 12_funny.txt, funny_drive, colour_funny), after a chat's
# last line
LAUGH_P, SCENE_LAUGH_P = 0.3, 0.22   # (fewer since the talk doubled: five laughs in three minutes, in game 1 Dec)
LAUGHING = re.compile(r'^\W*(ha|he|bwa|ah|ih|ja|rs|kk|rá|あは|はは|ふふ|わは|へへ|哈|嘿|呵|嘻)', re.I)   # (a laugh already)
SEASON_WELCOME_P = 0.5            # in its season (Christmas, the new year, Halloween), the welcome said for it
CALLBACK_P = 0.5                  # a running joke that can come back now, before any other chat
CALLBACK_AFTER_S = 600.0          # ...not sooner than this after its first part
JIMMIE_P = 0.2                   # a chat that's Jimmie's report from the roadside (J: lines), this often
LEADER_P = 0.6                    # the studio's board: the day's #1 by name, when their line is recorded
# the studio's pages talked through (Booth._studio_page): this many names a page at most, an extra name ('board') not
# again within STUDIO_NAME_GAP_S, a gap said after a name this often; its lines wait this long at most
STUDIO_NAMES_MAX, STUDIO_NAME_GAP_S, STUDIO_GAP_P, STUDIO_EXP_S = 4, 90.0, 0.7, 25.0
SIGNOFF_AFTER_S = 120.0           # WATCH left after this long: their goodbye
# David asking Ava first ("Ava, what happened there?"), this often, before her word: the event she answers with ->
# his question's
ASK = {'colour_stop': 'ask_moment', 'colour_impact': 'ask_moment', 'colour_moment': 'ask_moment',
       'colour_reset': 'ask_moment', 'colour_finish': 'ask_finish', 'colour_fastest': 'ask_finish',
       'colour_studio': 'ask_studio', 'colour_chat': 'ask_chat', 'colour_fact': 'ask_chat', 'carx': 'ask_car'}
ASK_P = 0.25
# David's open questions: the only ones asked before an answer not written for a question (her chat, a fact). "Ava, is
# this a stage for the brave or for the clever?" was answered with how many notes a co-driver reads (the TV test, 1 Dec
# 2026). English lines only; the other languages ask as before.
OPEN_ASKS = {
    "Ava, you've seen a few of these. What's going through your mind?",
    "Ava, give us a bit of wisdom while we watch.",
    "What do you make of it all so far, Ava?",
    "Ava, you've got that look. Something on your mind?",
    "Ava, what do people at home not realize about this?",
    "Quiet moment here, Ava. Tell us something we don't know.",
    "What's your take, Ava?",
    "Ava, educate me. I'm just the guy who shouts.",
    "Over to you, Ava. Anything catching your eye?",
    "Ava, what are you scribbling in that notebook?",
    "I can see you thinking, Ava. Go on.",
    "Give me your thoughts, Ava.",
    "Ava, you've been very quiet. That usually means you've spotted something.",
    # (the S0 recast's, 1 Dec 2026: 37_s0_follow.txt)
    "Ava, what are you seeing out there?", "Talk to me, Ava. What's catching your eye?", "Any thoughts on this run, Ava?",
    "Okay, Ava, teach me something.", "What's going on out there, Ava?", "Ava, help me out. What should I be watching for?",
    "Give me the inside scoop, Ava.", "Ava, you've got that thinking face on. What is it?",
    "What should our viewers be looking for, Ava?", "Ava, anything we're missing?", "So Ava, what's on your mind?",
    "Your thoughts, Ava?", "Tell us something, Ava. You've got the notes.", "Ava, what's impressing you so far today?",
    # (the 2x recast, 2 Dec 2026: 73_x2_show.txt)
    "Ava, what's caught your attention so far?", "Ava, anything on your mind while we watch?",
    "Tell me something interesting, Ava.", "Ava, what would you be thinking in that car?",
    "Go on, Ava. What's your thought for the moment?", "Ava, share some wisdom.", "What do you reckon, Ava?",
    "Ava, what's the thing to watch here?", "Ava, you've got the look. Out with it.", "Ava, what's the expert view?",
    "Quiet moment, Ava. What are you thinking?", "Ava, anything to add?", "What's the story so far, Ava?",
    "Ava, what's on your notepad?", "Ava, I'm all ears.",
}
OPEN_ASK_FOR = {'colour_chat', 'colour_fact', 'colour_funny'}


def _words(t):
    """A line's words, lower case, without punctuation: 'heute nicht ganz da'."""
    return ' '.join(re.findall(r'\w+', (t or '').lower()))


# The other languages' ask_chat lines: the first 16 of English's translated in the same order, so the open ones there
# are these places ("Ava, qu'est-ce qui sépare le top dix…?" answered with the forest: the French TV watch, 5 Dec 2026)
OPEN_ASK_IDX = {0, 2, 3, 6, 7, 8, 10, 11, 13, 14, 15}
# Ava asking David (colour_ask -> lead_answer): his answers are "no predictions" ones, but for four questions that
# have their own; the questions none of them answers ("David, would you be this quick?" -> "I'll keep my prediction to
# myself!", the TV test of 1 Dec 2026) are not asked. English lines only.
ASK_OWN_ANSWER = {
    "David, who do you think will be top by the end of the day?": "The bravest one, Ava!",
    "David, would you rather drive this stage or watch it?": "Watch it, definitely! I like being alive!",
    "David, what's your favorite moment so far today?": "That big jump earlier! Easily!",
    "David, are you as nervous as I am?": "More nervous, Ava! Much more!",
}
ASK_PREDICT = {
    "What do you think, David, can they keep this pace to the end?", "David, honestly, how do you think this run ends?",
    "So David, is this a top-ten run or not?", "What's your gut feeling on this one, David?",
    "David, if you had to bet, where do they finish?", "David, how are you feeling about this run?",
    "David, any predictions?", "Do you think they can find a bit more, David?",
    "Go on then, David. Where's this one going to end up?", "David, do you think they can hold on to this?",
    "David, what's your gut feeling here?", "David, top five or not?", "David, how do you think this one finishes?",
    "David, do you think they'll go top?", "David, what's your prediction?",
    # (the S0 recast's, 1 Dec 2026: 37_s0_follow.txt)
    "David, how do you think this run will end?", "What's your gut telling you, David?", "David, can they keep this up?",
    "So David, where do you think they'll finish?", "David, are you feeling good about this run?",
    "David, any guesses on the final time?", "David, top ten or not?", "What do you think, David, is this a podium run?",
    "David, how's this one looking to you?", "Be honest, David. Where does this one end up?",
    "David, care to make a prediction?", "What's your feeling, David?", "David, are they going to go top?",
    "David, would you bet on this one?", "How do you see this ending, David?",
    "David, what do you reckon? Sorry, what do you think? Britain again.", "David, is this the one?",
    "David, can they beat the leader?", "David, honest opinion. Where do they finish?", "David, what's your hunch?",
}
# (the other languages: Ava's questions translated in order, the four with their own answers last, his answers too, the
# four own ones last in the same order. Asked: the prediction ones at these places, and those four. "云帆，能把这个节奏
# 保持到最后吗？" -> "刚才那个大飞跃！毫无疑问！", the Chinese TV watch of 5 Dec 2026)
ASK_PREDICT_IDX = {0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12}
ASK_OWN_N = 4
ANSWER_YES = {"I'd love to say yes!", "My heart says yes, my head says wait!", "I'd never bet against them, Ava!"}
YES_NO_ASK = re.compile(r'\b(can they|do you think they|is this|or not)\b', re.I)
# a line of David's that asks Ava by name ("Ava, are you seeing this split?") always gets her answer: hers after
# the event's own (FOLLOW), else this
REPLY_TO = {'split_fastest_big': 'colour_good', 'split_fastest_small': 'colour_good', 'split_close': 'colour_good',
            'jump': 'colour_jump', 'stop': 'colour_stop', 'impact': 'colour_impact', 'big_moment': 'colour_moment',
            'finish_fastest': 'colour_fastest', 'reset': 'colour_reset'}
# (what they call her when they talk to her: the user, 1 Dec 2026, 'calling someone "Zofio" is very weird, too formal.
# "Zosiu" is better')
CALLED = {'ZOFIA': ('Zosi',)}
NAMED_P = 0.7                    # the welcome with their names ("I'm David, and alongside me is Ava"), this often
# the two chatting (15_banter.txt...): now and then in a quiet moment, never two close together (BANTER: how often)
SLOW_MS, FAST_MS = 4000.0, 500.0  # the car followed this far behind the day's #1: slow; this close or ahead: fast
CRASH_S = 90.0                    # a stop, a reset, a hit this recent: the crash's banter fits
# let it breathe (Booth._tense): no chat this close before a split not reached yet, nor in the last this many meters
TENSE_SPLIT_M, TENSE_FINAL_M = 250.0, 350.0
NEAR_SPLIT_M = 1500.0             # (Booth.when 'nearsplit': a split this close ahead, but not yet within TENSE_SPLIT_M)
# a chat cut short: gone back to (Booth._resume) after this much quiet, if no older than this, with this many lines left
RESUME_QUIET_S, RESUME_WITHIN_S, RESUME_MIN_LINES, RESUME_GAP_S = 1.5, 45.0, 3, 90.0
# the driver's facts (Booth._fact): within this long of their name, not again for them within, any driver's within
FACT_AFTER_NAME_S, FACT_GAP_S, FACT_ANY_GAP_S, FACT_P = 40.0, 300.0, 45.0, 0.35
# a battle on the clock (Booth._battle): this close (ms), not again within
BATTLE_MS, BATTLE_GAP_S = 1500.0, 75.0
HOT_PLACES = {'greece', 'kenya', 'mexico', 'spain', 'corsica', 'portugal'}   # (Booth.when: 'hot')
STUDIO_CHAT_GAP_X, STUDIO_PAGE_QUIET_S = 2.5, 10.0   # (_chat: the studio's chats further apart, not as a page comes)
CUT_IN_P, CUT_IN_GAP_S = 0.5, 60.0  # "Sorry Ava, hold that thought!" before what cuts the chat short
# what the stage is (scene_events) -> the banter that fits it
WHEN_OF = {'wx_snow': 'snow', 'wx_lightsnow': 'snow', 'wx_blizzard': 'snow', 'wx_rain': 'rain', 'wx_lightrain': 'rain',
           'wx_storm': 'rain', 'wx_fog': 'fog', 'tod_night': 'night', 'tod_morning': 'morning',
           'tod_evening': 'evening', 'tod_dusk': 'evening'}
GAP_S = {'chain': 0.35, 'high': 0.8, 'low': 2.2}   # silence before a line: a follow-up / an important one / the rest
# a line with a number that can't be said, and none of its own kind can: one of these said instead (Booth._instead)
INSTEAD = {'reporter_anon_time': 'reporter_call', 'reporter_time': 'reporter_call'}
SAME_S = 14.0                     # the same event not again sooner (splits and finishes excepted)
QUIET_S = (2.5, 5.0)              # a run with nothing said this long: chat (the user, 1 Dec 2026: "talk at most every
#                                   5 seconds"; was 13-22 s)
CAPTION_LINGER_S = 0.9            # a caption stays this long after its line
HOLD_PRIO = 5                     # a line this important holds WATCH's AUTO cut to another car while said
REPLAY_END_S = 15.0               # a REPLAY held at its end (the finish line): still said this long (the finish call)
REPLAY_JUMP_MS = 1500.0           # a REPLAY's clock this far off the wall clock between two looks: moved (a jump, a seek)
LIVE_WORD = re.compile(r'\blive\b|\ben direct\b|\bin diretta\b|生中継|生放送|ライブ|\ben directo\b|\bao vivo\b|直播|'
                       r'na żywo|\bélő', re.I)   # (a line that says
#                                                                     it's live, in any language: not over a replay)
# the analyst's chat and jokes said between cars (the studio) too: their lines about a car on screen are not said then
# (the TV test, 1 Dec 2026: "The co-driver's notes probably just say 'help' at this point" over the studio's pages).
# English words only: other languages' lines are said as before.
ON_CAR_EVENTS = {'colour_chat', 'colour_funny'}
ON_CAR_WORD = re.compile(r"\b(that car|this car|the car|those tyres|these tyres|like this|like that|keep up with this|"
                         r"at this point|this bit|this corner|this section|these corners|right now|by now|here|out there|"
                         r"calmer driving|they|they're|they've|their|them|he|she|his|her|look at|look how|watch|"
                         r"watching|slide|this is|not today|that's the most|that line|that one)\b", re.I)
DUST_WORD = re.compile(r'\bdust', re.I)   # (English: not on snow or tarmac)
# a line about the dailies (not the show's own name, "ACR Daily TV"): never on RANKED TV (the user, 1 Dec 2026: "the
# commentators still mention DAILY even though it's a ranked"; 171 English lines, 10 chats)
# a chat saying what day or time it is (Booth._wrong_day): "It's only Tuesday.", "Happy Monday", Halloween, "Good morning,
# Jimmie! You're up early" (English: the other languages' chats aren't marked)
WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
WEEKDAY_WORD = re.compile(r"(?:\bit'?s|\bhappy|\bjust a|\bon a)\s+(?:just\s+|only\s+|a\s+)?(%s)\b|^(?:%s)(?=[,!])"
                          % ('|'.join(WEEKDAYS), '|'.join(WEEKDAYS)), re.I | re.M)
HALLOWEEN_WORD = re.compile(r'\bhalloween\b|\bpumpkin\b|\btrick or treat', re.I)
MORNING_WORD = re.compile(r"\bgood morning\b(?!, good afternoon)|\bup early\b|\bbefore nine\b|\bearly start\b|"
                          r"\b(?:have|had) (?:you )?(?:had )?breakfast\b|\bfor breakfast, ava\b|\bit'?s early\b", re.I)
DAILY_WORD = re.compile(r"(?<!ACR )\bdail(?:y|ies)\b|\bquotidien|\bgiornalier|デイリー|\btägliche|\bdiari[ao]s?\b|"
                        r"每日|\bcodzienn|\bnapi\b", re.I)
TREND_AFTER_SPLIT_S = 15.0       # no "losing time" / "gaining" this soon after a split's call (the TV test, 1 Dec 2026)
WELCOME_AGAIN_S = 600.0          # welcomed this recently: a new WATCH (TV's move to the other daily) isn't again
TIME_SAID_P = 0.55               # a finish, a split: the time or the gap said after the call, this often
CLOCK_P = 0.08                   # a quiet moment: the time of day said ("It's twenty past nine here in the booth")
# a quiet moment over a car driving: its gap to the day's #1 at this point said ("Three tenths off the leader right now")
GAP_LEADER_P, GAP_LEADER_GAP_S = 0.15, 30.0
GAP_EVENTS = ('gap_leader', 'gap_leader_up', 'colour_gap_leader', 'split_time_up', 'split_time_down',
              'colour_split_up', 'colour_split_down')
_welcomed_at = -1e9
_tv_seen_at = -1e9                   # TV last looked at (Booth.look): a new watch this soon after is TV moving on
TV_GAP_S = 120.0                     # (a stage loads in ~30 s; TV left and started again later: welcomed again)


def opts(s):
    o = dict(DEFAULTS)
    v = (s or {}).get('commentary')
    if isinstance(v, dict):
        o.update({k: v[k] for k in DEFAULTS if k in v})
    o['volume'] = max(0, min(100, int(o.get('volume') or 0)))
    if o.get('banter') not in BANTER:
        o['banter'] = DEFAULTS['banter']
    if o.get('lang') != 'auto' and o.get('lang') not in LANG_NAMES:
        o['lang'] = 'auto'
    return o


# ---------------------------------------------------------------------- the lines
class Bank:
    """commentary/<lang>/bank.json: {'voices': {lead: {label}}, 'lines': [{id, e, v, t, f, ms}]}."""

    def __init__(self, lang='en', folder=None):
        self.lang = lang
        self.folder = folder or bank_folder(lang) or os.path.join(DIR, lang)   # (shipped, or its downloaded pack)
        self.by_event, self.voices = {}, {}
        try:
            with open(os.path.join(self.folder, 'bank.json'), encoding='utf-8') as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        self.voices = data.get('voices') or {}
        self.scenes = {}                     # id -> {'id', 'when', 'lines': in order}: the two chatting
        self.nums = {'lead': {}, 'colour': {}}   # voice -> numbers.py's key ('n21', 'm3', 'pt'...) -> its clip
        for x in data.get('lines') or ():
            if not (isinstance(x, dict) and x.get('e') and x.get('f')):
                continue
            if x['e'].startswith(('nl_', 'nc_')):
                self.nums['lead' if x['e'][1] == 'l' else 'colour'][x['e'][3:]] = x
                continue
            if x.get('sc'):
                self.scenes.setdefault(x['sc'], {'id': x['sc'], 'when': x.get('when') or 'any', 'lines': [],
                                                 'after': x.get('after')})['lines'].append(x)
                continue
            self.by_event.setdefault(x['e'], []).append(x)
        for s in self.scenes.values():
            s['lines'].sort(key=lambda x: x.get('n') or 0)
        # (a chat with a line missing (not recorded: only a number, "{GAP}.", no words of its own to record): not played,
        # its question left hanging, "Mekkora volt a különbség…, Noémi?" then "Megfordíthatják?", the Hungarian TV
        # watch of 5 Dec 2026)
        for k in [k for k, s in self.scenes.items()
                  if all(isinstance(x.get('n'), int) and not x.get('t2') for x in s['lines']) and
                  [x['n'] for x in s['lines']] != list(range(len(s['lines'])))]:
            del self.scenes[k]
        self.names = data.get('names') if isinstance(data.get('names'), dict) else {}

    def name_line(self, sid, name, kind, history=None, rnd=random):
        """A driver's own line ('join', 'drive', 'start', 'go', 'finish', 'cdrive', 'rep'...: names.py), as a line of
        the bank, or None: none recorded for them, or they are called something else now (a name changed since: not
        the old one said). English has several of a kind (a list): the one heard least lately."""
        d = self.names.get(str(sid or '')) if sid else None
        x = (d or {}).get('lines', {}).get(kind)
        if not x or _norm(d.get('name')) != _norm(name):
            return None
        if isinstance(x, list):
            history = history if history is not None else getattr(self, 'history', None)   # (booth() sets it)
            x = pick([y for y in x if isinstance(y, dict) and y.get('f')], history, rnd)
            if x is None:
                return None
        return dict(x, e='name_' + kind, v=x.get('v') or 'lead')

    def __bool__(self):
        return bool(self.by_event)

    def has(self, event):
        return bool(self.by_event.get(event))

    def path(self, line):
        return os.path.join(self.folder, line['f'])

    def label(self, voice):
        return (self.voices.get(voice) or {}).get('label') or 'COMMENTARY'


def _norm(name):
    import html
    return html.unescape(str(name or '')).strip().lower()


# ---------------------------------------------------------------------- times said aloud
# (the user, 1 Dec 2026: "discuss times, by mentioning times (minutes, seconds, miliseconds, what time it is etc.)"):
# a line with {TIME} / {GAP} / {CLOCK} in it was recorded in pieces (record.py); the number between them is put together
# from numbers.py's clips in the same voice, all of it one MP3 (MP3 frames follow each other: reel.py does the same)
CJK_TIMES = ('zh', 'ja')               # (the seconds' word after the seconds, the thousandths after it: 三分二十一秒四五六)


# (every language but English, from 5 Dec 2026: a time in at most two clips, each a phrase recorded whole: "pięć
# dwadzieścia" + "i trzysta dwadzieścia dwie tysięczne" (numbers.py say_clips); the user: "saying the times should be
# natural and fast ... '5 przecinek 20 dwukropek 322' sucks". A phrase not recorded: the old way, word by word)
PHRASE_LANGS = ('pl', 'hu', 'de', 'fr', 'it', 'es', 'pt', 'ja', 'zh')
TS_MAX_MIN = 15


def time_phrase_keys(lang, ms, style='full'):
    """'5:20.322' -> ['ts5_20', 'tq322'] ('full': the thousandths) or ['ts5_20', 'tt3'] ('tenths'). None: out of range."""
    ms = int(round(ms))
    m, s, k = ms // 60000, (ms // 1000) % 60, ms % 1000
    if lang not in PHRASE_LANGS or not 1 <= m <= TS_MAX_MIN:
        return None
    out = ['ts%d_%d' % (m, s)]
    if style == 'full':
        if k:
            out.append('tq%d' % k)
    elif k // 100:
        out.append('tt%d' % (k // 100))
    return out


def gap_phrase_keys(lang, ms):
    """A gap as one phrase: 40 -> ['gh4'] "four hundredths", 300 -> ['gt3'], 2345 -> ['gs2_3'], 24000 -> ['gs24']."""
    ms = abs(int(round(ms)))
    if lang not in PHRASE_LANGS or ms >= 60000:
        return None
    s, tenth = ms // 1000, ms // 100 % 10
    if ms < 95:
        return ['gh%d' % max(1, min(9, int(round(ms / 10.0))))]
    if s == 0:
        return ['gt%d' % max(1, tenth)]
    if s < 10 and tenth:
        return ['gs%d_%d' % (s, tenth)]
    return ['gs%d' % s]


def slot_ways(lang, slot, value, rnd=None):
    """The ways a slot's value can be said, best first: [keys...] (compose takes the first all recorded)."""
    out = []
    if value is None:
        return out
    if slot == 'TIME' and lang in PHRASE_LANGS:
        style = (rnd.choice(('full', 'tenths', 'tenths')) if rnd else 'full')
        for st in (style, 'tenths'):
            ks = time_phrase_keys(lang, value, st)
            if ks and ks not in out:
                out.append(ks)
    elif slot == 'GAP' and lang in PHRASE_LANGS:
        ks = gap_phrase_keys(lang, value)
        if ks:
            out.append(ks)
    old = slot_keys(lang, slot, value, rnd)
    if old:
        out.append(old)
    return out


def time_keys(lang, ms, style='full', rnd=random):
    """A run's time, '3:21.456' -> the clips' keys: three minutes, twenty-one point four five six. None: too long.
    English says it one of three ways (the user, 1 Dec 2026: "7:16:8"): 'full' as above, 'tenths' "seven minutes,
    sixteen point eight", 'bare' "seven sixteen point eight" (the seconds as the clock's minutes: "seven oh five")."""
    ms = int(round(ms))
    m, s, k = ms // 60000, (ms // 1000) % 60, ms % 1000
    if ms < 0 or m >= 30:
        return None
    digits = ['n%d' % d for d in (k // 100, k // 10 % 10, k % 10)]
    head = ['m%d' % m] if m else []
    if lang in CJK_TIMES:
        return head + ['s%d' % s] + digits
    if lang == 'en':
        style = style or rnd.choice(('full', 'tenths', 'tenths', 'bare', 'bare'))
        if style == 'bare' and m and s:
            return ['n%d' % m, 'c%d' % s, 'pt', digits[0]]
        if style in ('tenths', 'bare'):
            return head + ['n%d' % s, 'pt', digits[0]]
    return head + ['n%d' % s, 'pt'] + digits


def gap_keys(lang, ms, rnd=None):
    """A gap, 2345 -> two point three seconds; under a second, two decimals: zero point four two seconds. English as a
    commentator says it: "three tenths", "four hundredths", "half a second", "one second", "two point three seconds",
    "twenty-four seconds"."""
    ms = abs(int(round(ms)))
    s = ms // 1000
    if s >= 60:
        m, s = s // 60, s % 60
        return None if m >= 30 else ['m%d' % m, 'n%d' % s, 'sw']
    tenth, hundredth = ms // 100 % 10, ms // 10 % 10
    if lang == 'en':
        if ms < 95:
            return ['hd%d' % max(1, min(9, int(round(ms / 10.0))))]
        if ms < 1000:
            if 450 <= ms < 550 and rnd is not None and rnd.random() < 0.5:
                return ['hs']
            return ['tn%d' % max(1, tenth)]
        if s >= 20:
            return ['n%d' % s, 'sw']
        if tenth == 0:
            return ['n%d' % s, 'sw1' if s == 1 else 'sw']
        return ['n%d' % s, 'pt', 'n%d' % tenth, 'sw']
    return ['n%d' % s, 'pt', 'n%d' % tenth] + (['n%d' % hundredth] if s == 0 else []) + ['sw']


def clock_keys(lang, h, m):
    """The time of day, 21:05 -> nine oh five ('c<m>' not recorded: nothing said for the minutes, on the hour)."""
    return ['h%d' % h, 'c%d' % m]


def number_keys(lang, n):
    """A whole number 0..9999 as the language says it, from numbers.py's clips: 34 -> thirty-four, 312 -> three
    hundred twelve, 3465 -> three thousand four hundred sixty-five. Each language its own way (numbers.py other_extra,
    the user 2 Dec 2026: every language as rich as English): a hundred alone where it is said otherwise (hx: fr "deux
    cents", es "cien", pt "cem"), Portuguese's "e" between the parts, Chinese's 零 for a gap and 一十 after a hundred.
    None: out of range."""
    n = int(n)
    if n < 0 or n > 9999:
        return None
    th, rest = divmod(n, 1000)
    hu_, low = divmod(rest, 100)
    out = []
    if lang == 'en':
        if th:
            out.append('th%d' % th)
        if hu_:
            out.append('hn%d' % hu_)
        if low or not out:
            out.append('n%d' % low)
        return out
    if th:
        out.append('th%d' % th)
    if hu_:
        out.append(('hn%d' if low else 'hx%d') % hu_)
    if lang == 'pt':
        # (mil e cinco, mil e duzentos, duzentos e quarenta e cinco: "e" before the last part, and between the hundreds
        # and what follows them)
        if th and (low and not hu_ or hu_ and not low):
            out.insert(1, 'and')
        if hu_ and low:
            out.append('and')
    if lang == 'zh':
        if low and (th or hu_):
            if (th and not hu_) or low < 10:
                out.append('z0')                    # (两千零五, 二百零五, 两千零三十)
            if 10 <= low < 20 and (hu_ or th):
                out.append('nt%d' % low)            # (二百一十五)
                return out
    if low or not out:
        out.append('n%d' % low)
    return out


def slot_keys(lang, slot, value, rnd=None):
    """rnd: the way it's said drawn (English: time_keys' styles, "half a second"); None: the full time, the plain gap."""
    if value is None:
        return None
    if slot == 'TIME':
        return time_keys(lang, value, None if rnd else 'full', rnd or random)
    if slot == 'GAP':
        return gap_keys(lang, value, rnd)
    if slot == 'CLOCK':
        return clock_keys(lang, value[0], value[1])
    if slot in ('RANK', 'RATING', 'RACES', 'COUNT', 'STAGE'):   # (a driver's facts; RANKED TV's entrants, stage)
        return number_keys(lang, value)
    if slot == 'COUNTRY':                             # (their country's name, a clip of its own: numbers.py co_<code>)
        return ['co_' + str(value).lower().replace('-', '_')]
    return None


# ---------------------------------------------------------------------- who the drivers are
# (the paper's background commentary, grounded in real data: GameCommBench, Oct 2026, found models' background lines the
# most factual when retrieved; the user, 1 Dec 2026: "Apply suggestions 1 to 9": the world ranking's facts said)
RANKING_TTL_S = 3 * 3600.0


class Facts:
    """The world ranking (the public /api/v1/ranking), fetched in the background now and then and kept in the settings
    folder: of(sid) -> {'rank', 'rating', 'races', 'country', 'team'} or None."""

    def __init__(self):
        self.by_sid, self.at, self.busy = {}, -1e9, False
        self._loaded = False

    def _path(self):
        from . import settings
        return os.path.join(settings.DIR, 'commentary-ranking.json')

    def _load(self):
        self._loaded = True
        try:
            with open(self._path(), encoding='utf-8') as f:
                d = json.load(f)
            self.by_sid = d.get('by_sid') or {}
            self.at = float(d.get('at') or 0)
        except (OSError, ValueError, TypeError, ImportError):
            pass

    def ensure(self, base):
        """Fetched again when older than RANKING_TTL_S (a thread; nothing waits for it)."""
        if not self._loaded:
            self._load()
        if self.busy or not base or time.time() - self.at < RANKING_TTL_S:
            return
        self.busy = True
        threading.Thread(target=self._fetch, args=(base,), daemon=True, name='ranking').start()

    def _fetch(self, base):
        import urllib.request
        try:
            got, page = {}, 1
            while page < 20:
                req = urllib.request.Request('%s/api/v1/ranking?page=%d' % (base.rstrip('/'), page),
                                             headers={'User-Agent': 'acr-daily-commentary'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    rows = json.load(r).get('rows') or []
                for x in rows:
                    if x.get('steamId'):
                        got[str(x['steamId'])] = {'rank': x.get('rank'), 'rating': x.get('rating'),
                                                  'races': x.get('races'), 'country': x.get('country') or '',
                                                  'team': ((x.get('team') or {}).get('tag') or '')}
                if len(rows) < 100:
                    break
                page += 1
            if got:
                self.by_sid, self.at = got, time.time()
                path = self._path()
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump({'at': self.at, 'by_sid': got}, f, separators=(',', ':'))
                os.replace(path + '.tmp', path)
        except (OSError, ValueError):
            self.at = time.time() - RANKING_TTL_S + 600.0     # (failed: again in ten minutes)
        finally:
            self.busy = False

    def of(self, sid):
        if not self._loaded:
            self._load()
        return self.by_sid.get(str(sid or '')) if sid else None


facts = Facts()


SAY_DIR_N = 4                          # (the put-together files, in turn: the one playing is never written over)
_say_n = 0


def compose(bank, line, vals, rnd=None):
    """A line with a number in it, said with these values ({'TIME': ms, 'GAP': ms, 'CLOCK': (h, m)}) -> (its MP3's
    path, its length ms), or None: a value missing, or a clip of it not recorded. rnd: slot_keys'."""
    global _say_n
    nums = bank.nums.get(line.get('v') or 'lead') or {}
    files, ms = [], 0
    for p in line.get('parts') or ():
        if 'f' in p:
            files.append(os.path.join(bank.folder, p['f']))
            ms += p.get('ms') or 0
            continue
        got = None
        for keys in slot_ways(bank.lang, p.get('slot'), (vals or {}).get(p.get('slot')), rnd):
            clips = []
            for k in keys:
                clip = nums.get(k)
                if clip is None:
                    if k.startswith('c') and not k.startswith('co_'):   # (the clock on the hour: no minutes said)
                        continue
                    clips = None
                    break
                clips.append(clip)
            if clips:
                got = clips
                break
        if not got:
            return None
        for clip in got:
            files.append(os.path.join(bank.folder, clip['f']))
            ms += clip.get('ms') or 0
    if not files:
        return None
    try:
        from . import settings
        folder = os.path.join(settings.DIR, 'commentary-say')
        os.makedirs(folder, exist_ok=True)
        _say_n = (_say_n + 1) % SAY_DIR_N
        out = os.path.join(folder, 'say%d.mp3' % _say_n)
        with open(out, 'wb') as f:
            for p in files:
                with open(p, 'rb') as g:
                    f.write(g.read())
    except (OSError, ImportError):
        return None
    return out, ms


def slots_of(line):
    return {p['slot'] for p in line.get('parts') or () if 'slot' in p}


class History:
    """When each line was last heard (epoch seconds), kept in the settings folder between sessions."""

    def __init__(self, path):
        self.path, self.when, self._dirty, self._saved = path, {}, False, 0.0
        try:
            with open(path, encoding='utf-8') as f:
                v = json.load(f)
            self.when = {k: float(t) for k, t in v.items()} if isinstance(v, dict) else {}
        except (OSError, ValueError, TypeError):
            self.when = {}

    def heard(self, line_id, now=None):
        self.when[line_id] = time.time() if now is None else now
        self._dirty = True

    def save(self, force=False):
        if not self._dirty or (not force and time.monotonic() - self._saved < 30.0):
            return
        self._dirty, self._saved = False, time.monotonic()
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(self.when, f, separators=(',', ':'))
            os.replace(tmp, self.path)
        except OSError:
            pass


def _said(x):
    """A line's words, both lines of two said at once (record.mix: 't2')."""
    return (x.get('t') or '') + (' ' + x['t2'] if x.get('t2') else '')


def pick(lines, history, rnd=random):
    """A line of these: one among the least lately heard (never heard first), so a line comes back only after most of
    the others have had their turn."""
    if not lines:
        return None
    when = history.when if history is not None else {}
    fresh = [x for x in lines if not when.get(x['id'])]
    if fresh:                                    # (a line never heard first, always: none again while one is left)
        return rnd.choice(fresh)
    order = sorted(lines, key=lambda x: (when.get(x['id'], 0.0), rnd.random()))
    pool = order[:max(1, int(len(order) * 0.4))]
    return rnd.choice(pool)


# ---------------------------------------------------------------------- what happens, from what WATCH shows
def split_event(gap_ms):
    """A split against today's #1 (ms, + slower) -> its event."""
    if gap_ms <= -2000:
        return 'split_fastest_big'
    if gap_ms < 0:
        return 'split_fastest_small'
    if gap_ms < 1000:
        return 'split_close'
    if gap_ms < 3000:
        return 'split_down_small'
    if gap_ms < 8000:
        return 'split_down_med'
    if gap_ms < 20000:
        return 'split_down_big'
    return 'split_down_huge'


GLOOMY_SPLITS = ('split_down_big', 'split_down_huge')       # (their lines give the run up)

# The word after a split's deficit, said with the gap: one pool for any gap, so "A huge gap at the split." had "That's
# 12.4. A small mistake, maybe." after it (the TV watch of 2 Dec 2026, B1). English lines by their text: SMALL only under
# 3 s, MILD under 8 s, GRAVE from 3 s (split_tone_ok); the other languages' lines aren't told apart: none after 8 s.
SPLIT_SMALL_GAP_MS, SPLIT_BIG_GAP_MS = 3000, 8000
SPLIT_TONE = {
    'small': {"That's {GAP}. A small mistake, maybe.", '{GAP} off. A small mistake, maybe.',
              '{GAP} down, David. Not the end of the world.', '{GAP} down, David. Not a disaster.',
              '{GAP} down. Not a disaster on a stage this long.', '{GAP}. Not bad, but not quite there.'},
    'mild': {'{GAP} down, but plenty of road left.', '{GAP} slower here. Not over yet.',
             "{GAP} behind. They're being careful, I think.", '{GAP} down. The second half suits them better.',
             '{GAP}. Too cautious through the first part.', '{GAP} down. Still very much in the game.',
             '{GAP} adrift. Patience will be key now.', '{GAP} down. Still plenty of stage.',
             '{GAP} off the leader. Plenty of time to recover.', '{GAP} down on the leader. A bit cautious, maybe.',
             '{GAP} behind. The second half suits some drivers better.', '{GAP} off the best. Still in the fight.',
             "{GAP} down. It's not over yet.", '{GAP} down, David. Still plenty of stage left.',
             "{GAP} back. It's not over yet.", '{GAP} behind. A little cautious so far.',
             '{GAP} back. Still in the fight.', '{GAP} behind. They can still recover.',
             '{GAP} behind. Steady, but not quick enough yet.'},
    'grave': {'{GAP}. A lot to claw back.', "{GAP}. That's a lot to find in a few kilometers.",
              "{GAP}, David. They'll need a perfect finish.", "{GAP} down. That's quite a lot.",
              "{GAP} down. That's a hard gap to close.", "{GAP} down. That's a fair gap.",
              '{GAP} down, and the clock keeps ticking.'},
}


def move_key(mv):
    """TV's move to the other daily, as one move: where to (its phase and time change as it goes: 'notice', 'leaving'...
    made it a new move each time, "Let's see what's going on at the other stage." then "The action is elsewhere." 10 s
    later, the TV watch of 4 Dec 2026)."""
    if isinstance(mv, dict):
        return mv.get('to'), mv.get('name')
    return mv


def split_tone_ok(text, gap_ms):
    """An English deficit line fits a gap this size."""
    if gap_ms is None:
        return True
    if text in SPLIT_TONE['small']:
        return gap_ms < SPLIT_SMALL_GAP_MS
    if text in SPLIT_TONE['mild']:
        return gap_ms < SPLIT_BIG_GAP_MS
    if text in SPLIT_TONE['grave']:
        return gap_ms >= SPLIT_SMALL_GAP_MS
    return True
GOOD_PACE = ('pace_p1', 'pace_podium', 'pace_top5')


def split_follow(ev):
    """The analyst's word after a split: good after the fastest / a close one, bad after a deficit, none after a
    small one. Never a finish line mid-stage (it was: "That split is miles off." -> "They'll be happy with that, I
    reckon.", 30 Nov 2026 live)."""
    if ev.startswith('split_fastest') or ev == 'split_close':
        return 'colour_good'
    if ev in ('split_down_med', 'split_down_big', 'split_down_huge'):
        return 'colour_bad'
    return None


def pace_event(place):
    if not place:
        return None
    return 'pace_p1' if place == 1 else 'pace_podium' if place <= 3 else 'pace_top5' if place <= 5 else \
        'pace_top10' if place <= 10 else 'pace_back'


def finish_event(fin_ms, times):
    """A finish (their time, ms) against today's board (the others' times, ms) -> its event."""
    times = sorted(t for t in times if t is not None)
    if not times:
        return 'finish_first'
    place = 1 + sum(1 for t in times if t < fin_ms)
    if place == 1:
        return 'finish_fastest'
    if fin_ms - times[0] <= 1000:
        return 'finish_close'
    if place <= 3:
        return 'finish_podium'
    if place <= 10:
        return 'finish_top10'
    return 'finish_mid' if place <= max(12, 0.6 * (len(times) + 1)) else 'finish_slow'


# the stage's road by its game id (the start of it) -> its lines (stage_<road>) and its country's (loc_<place>)
ROADS = (('MonteCarloS1Bollene', 'turini', 'montecarlo'), ('MonteCarloS2Sisteron', 'sisteron', 'montecarlo'),
         ('AlsaceS2Munster', 'munster', 'alsace'), ('AlsaceS4Saverne', 'saverne', 'alsace'),
         ('GreeceS3Elatia', 'elatia', 'greece'), ('GreeceS4Loutraki', 'loutraki', 'greece'),
         ('WelesS3HafrenNorth', 'hafren_n', 'wales'), ('WelesS4HafrenSouth', 'hafren_s', 'wales'),
         ('SwedenS1Vargasen', 'vargasen', 'sweden'), ('SwedenS3Fredriksberg', 'fredriksberg', 'sweden'),
         ('AcrXsLn', 'london', 'london'), ('AcrXsPtLousa', 'lousa', 'portugal'), ('AcrXsPtFafe', None, 'portugal'), ('AcrMgGiraglia', None, 'corsica'), ('AcrXsThi04', 'thierache', 'thierache'),
         ('AcrXsThi05', 'erables', 'thierache'), ('AcrXsThi06', 'erables', 'thierache'), ('SandoChl', 'chile', 'chile'),
         ('WrcgEs', 'catalunya', 'spain'), ('WrcgFr', 'corsica', 'corsica'), ('WrcgGr', 'greece_wrc', 'greece'),
         ('WrcgIt', None, 'italy'), ('WrcgKe', 'kenya', 'kenya'), ('WrcgMx', 'mexico', 'mexico'),
         ('WrcgDePanzer', 'panzerplatte', 'germany'), ('WrcgPt', 'arganil', 'portugal'), ('WrcgSe', 'umea', 'sweden'),
         ('WrcgTossa', None, 'spain'))                    # (Albert Palahí's Tossa de Mar: Spain's lines, none of its own)
WEATHER = {'WT_CLEAR': 'wx_clear', 'WT_LIGHT_CLOUDS': 'wx_cloud', 'WT_HEAVY_CLOUDS': 'wx_cloud', 'WT_LIGHT_FOG': 'wx_fog',
           'WT_HEAVY_FOG': 'wx_fog', 'WT_LIGHT_RAIN': 'wx_lightrain', 'WT_HEAVY_RAIN': 'wx_rain', 'WT_STORM': 'wx_storm',
           'WT_LIGHT_SNOW': 'wx_lightsnow', 'WT_HEAVY_SNOW': 'wx_snow', 'WT_BLIZZARD': 'wx_blizzard'}


def road_of(ch):
    """(stage_<road> or None, loc_<place> or None) by the stage's game id."""
    sid = str((ch or {}).get('stageId') or '')
    for start, road, place in ROADS:
        if sid.startswith(start):
            return ('stage_' + road) if road else None, 'loc_' + place
    return None, None


def scene_events(ch):
    """The stage's own (said after the welcome): [the rally's place, its road, the surface, the weather, the time of
    day, the car's kind], each an event name (those the bank has none of are skipped by the caller)."""
    ch = ch or {}
    road, place = road_of(ch)
    track = ' '.join(str(ch.get(k) or '') for k in ('track', 'rally', 'menuName', 'stageId')).lower()
    out = []
    if place:
        out.append(place)
    else:
        for words, ev in ((('monte', 'turini', 'sisteron'), 'loc_montecarlo'), (('swed',), 'loc_sweden'),
                          (('wales', 'weles', 'welsh', 'hafren'), 'loc_wales'), (('greece', 'greek', 'elatia', 'loutraki'), 'loc_greece'),
                          (('alsace', 'munster', 'saverne'), 'loc_alsace'), (('london',), 'loc_london'),
                          (('lous', 'portugal'), 'loc_portugal'), (('thi',), 'loc_thierache')):
            if any(w in track for w in words):
                out.append(ev)
                break
        else:
            out.append('loc_generic')
    out.append(road)
    surface = str(ch.get('surface') or '').lower()
    out.append('surf_snow' if ('snow' in surface or 'ice' in surface) else 'surf_gravel' if ('gravel' in surface or 'dirt' in surface)
               else 'surf_tarmac' if ('tarmac' in surface or 'asphalt' in surface) else None)
    wx = WEATHER.get(str(ch.get('weatherGame') or ''))
    if wx is None:
        w = str(ch.get('weatherLabel') or '').lower()
        wx = ('wx_blizzard' if 'blizzard' in w else 'wx_fog' if 'fog' in w else 'wx_lightsnow' if 'light snow' in w else
              'wx_snow' if 'snow' in w else 'wx_storm' if 'storm' in w else 'wx_lightrain' if 'light rain' in w else
              'wx_rain' if 'rain' in w else 'wx_cloud' if 'cloud' in w else 'wx_clear' if 'clear' in w else None)
    out.append(wx)
    secs = ch.get('startSeconds')
    tod = str(ch.get('timeLabel') or '').lower()
    if isinstance(secs, (int, float)):
        h = (secs / 3600.0) % 24
        out.append('tod_night' if (h >= 21 or h < 5) else 'tod_evening' if h >= 18.5 else 'tod_dusk' if h >= 17.5 else
                   'tod_afternoon' if h >= 14.5 else 'tod_midday' if h >= 10.5 else 'tod_morning')
    else:
        out.append('tod_night' if 'night' in tod else 'tod_dusk' if 'dusk' in tod else 'tod_evening' if 'evening' in tod
                   else 'tod_afternoon' if 'afternoon' in tod else 'tod_midday' if 'midday' in tod else
                   'tod_morning' if 'morning' in tod else None)
    cid = car_id(ch.get('carId')) or car_id(ch.get('car'))
    out.append(('carx_' + cid) if cid else None)                  # (the car's own story; its kind's, below, if none)
    out.append(car_event(ch.get('car') or '', ch.get('carClass') or ''))
    return [e for e in out if e]


def season_of(t):
    """The time of year by the viewer's calendar (a time.struct_time): 'christmas', 'newyear', 'halloween' or None."""
    m, d = t.tm_mon, t.tm_mday
    if m == 12 and d <= 26:
        return 'christmas'
    if (m == 12 and d >= 27) or (m == 1 and d <= 3):
        return 'newyear'
    if m == 10 and d >= 24:
        return 'halloween'
    return None


CHRISTMAS_WELCOME_FROM = 18      # "Merry Christmas, everybody" from this day of December (the season's chats all month)


def welcome_season(t):
    """The season the welcome is for: season_of, but Christmas's ("Ho ho ho! ... the tree's up") only from
    CHRISTMAS_WELCOME_FROM (heard on 1 Dec in the TV test, 1 Dec 2026: too early)."""
    s = season_of(t)
    if s == 'christmas' and t.tm_mday < CHRISTMAS_WELCOME_FROM:
        return None
    return s


def day_of(t):
    """'monday', 'friday', 'weekend' or None."""
    return {0: 'monday', 4: 'friday', 5: 'weekend', 6: 'weekend'}.get(t.tm_wday)


# each car of the game (server cars.js ids) by words of its name, the most particular first -> its own facts (carx_<id>)
CARS = (('LanciaDeltaS4Evo2', ('s4 evo2', 'italtecnica', 'evo2 group')), ('LanciaDeltaS4', ('delta s4',)),
        ('LanciaDeltaIntegraleEvo', ('integrale',)), ('LanciaRally037Evo2', ('037',)),
        ('LanciaStratosHF', ('stratos',)), ('LanciaFulviaHF', ('fulvia',)), ('Fiat131Abarth', ('131',)),
        ('Fiat124Abarth', ('124',)), ('AlfaRomeoGTA1300', ('gta', 'giulia')), ('MiniCooperS1275', ('mini',)),
        ('AlpineA110', ('alpine', 'a110')), ('AudiQuattroGr4', ('quattro',)), ('SubaruImprezaS3', ('impreza',)),
        ('Peugeot306IIMaxiKitCar', ('306',)), ('Peugeot206', ('206',)), ('CitroenXsaraWRC', ('xsara',)),
        ('VWPoloGTIR5', ('polo',)), ('HyundaiI20NRally2', ('i20',)), ('SkodaFabiaRSRally2', ('fabia',)),
        ('Peugeot208Rally4', ('208',)))


def car_id(car_id_or_name):
    """A car's game id from its id or its name (the telemetry's, the event's), or None."""
    s = str(car_id_or_name or '')
    for cid, words in CARS:
        if s.lower() == cid.lower() or s.lower().startswith(cid.lower()):
            return cid
    low = s.lower()
    for cid, words in CARS:
        if any(w in low for w in words):
            return cid
    return None


def car_event(car, cls=''):
    c, k = (car or '').lower(), (cls or '').upper()
    if k in ('B1', 'B2', 'S') or 'delta s4' in c or '037' in c:
        return 'car_groupb'
    if k.startswith('WR') or 'wrc' in c:
        return 'car_wrc'
    if 'rally2' in c or 'r5' in c or 'RALLY2' in k:
        return 'car_rally2'
    if 'rally4' in c or k == 'RALLY4':
        return 'car_rally4'
    if k.startswith('A8') or k == 'K11' or 'integrale' in c or 'impreza' in c or 'maxi' in c:
        return 'car_groupa'
    if k.startswith('H') or any(w in c for w in ('mini', 'alpine', 'fulvia', 'stratos', 'abarth', 'gta', 'quattro')):
        return 'car_classic'
    return None


def answers_for(asked, lines):
    """David's answers (lead_answer lines) that fit what Ava asked (ASK_OWN_ANSWER, ASK_PREDICT): its own answer, or
    a "no predictions" one (a "yes" only to a yes-or-no question). A question not known (another language): all."""
    own = ASK_OWN_ANSWER.get(asked)
    if own:
        return [x for x in lines if x.get('t') == own] or lines
    if asked not in ASK_PREDICT:
        return lines
    special = set(ASK_OWN_ANSWER.values())
    yes = bool(YES_NO_ASK.search(asked))
    return [x for x in lines if x.get('t') not in special and (yes or x.get('t') not in ANSWER_YES)] or lines


def fin_none(snap):
    return snap.get('fin_ms') is None


class Spotter:
    """Each tick's look at the car followed -> the events it makes (names of PRIO / the bank). State per driver (by
    the relay's id), so a driver followed again later isn't told twice what was told, nor late what was missed."""

    STOP_S, STOP_CLOCK_MS, STOP_M = 3.0, 2500.0, 3.0      # hardly moving this long, their clock running: stopped
    LONG_STOP_S = 25.0
    TELEPORT_M, TELEPORT_MS = 12.0, 120.0                 # moved this far in a tick, at over 430 km/h: put back
    IMPACT_KMH, IMPACT_MS = 50.0, 600.0                   # this much speed gone this fast: hit something
    MOMENT_MS, MOMENT_WIN_MS = 3000.0, 10000.0            # this much more behind #1 within this much clock
    MOMENT_GAP_S, TREND_GAP_S = 25.0, 120.0               # (s) a big moment, a trend: not again this soon (a slow
    #                                                       driver's "losing time" came every 60 s: TV test, 1 Dec 2026)
    TREND_WIN_MS, GAIN_MS, LOSE_MS = 20000.0, 1500.0, 2500.0
    FLAT_KMH, FLAT_S = 160.0, 2.0
    JUMP_DV, JUMP_FALL = 6.0, -3.0                        # m/s: rising to falling this much within 0.8 s: in the air

    def __init__(self):
        self.cars = {}
        self.fol_id = None
        self.fol_state = None

    def car(self, did):
        c = self.cars.get(did)
        if c is None:
            c = self.cars[did] = {'new': True, 'splits': set(), 'told': {}, 'hist': [], 'gaps': [], 'kmh': [],
                                  'vy': [], 'stop': None, 'pre': None, 'fin': False, 'prog': 0.0}
        return c

    def look(self, snap, now):
        """snap: what WATCH shows this tick (Booth.snapshot), or None (no car followed). -> [event]."""
        out = []
        fid = snap.get('id') if snap else None
        if fid != self.fol_id:
            old = self.cars.get(self.fol_id) if self.fol_id is not None else None
            if old is not None and fid is not None:
                gone = self.fol_id not in (snap.get('ids') or ())
                if gone and not old['fin'] and 0.02 < old['prog'] < 0.95 and not old.get('standing'):
                    out.append('retired')
                else:
                    out.append('switch_car')
            elif fid is not None and not snap.get('pre') and not snap.get('standing'):
                out.append('switch_car')                 # (a car picked up from nobody: the studio, the start: its name)
            self.fol_id = fid
        if not snap:
            return out
        c = self.car(fid)
        first = c.pop('new', False)
        told = c['told']
        prog = snap.get('progress')
        clock = snap.get('ms')
        length = snap.get('length') or 0.0
        pre = bool(snap.get('pre'))
        standing = bool(snap.get('standing'))
        # (standing mid-stage, no finish: their run is over, the relay keeps the car where it stopped; the TV test, 1 Dec
        # 2026: a car stopped at 12 % then "No one on the stage", nothing about its end)
        # (...but only once it has stood RETIRE_STAND_S: a driver's game paused, or a spin, sends the car standing too, and
        # "That's the end of their run" came before the car drove on to a finish, the TV watch of 2 Dec 2026)
        if standing and not c.get('standing'):
            c['stand_at'] = None if first else now
        elif not standing:
            c['stand_at'] = None
        if standing and c.get('stand_at') is not None and now - c['stand_at'] >= RETIRE_STAND_S and not c['fin'] \
                and fin_none(snap) and 0.02 < c['prog'] < 0.95 and not told.get('retired'):
            told['retired'] = now
            out.append('retired')
        c['standing'] = standing

        # the start: standing at the line; away
        if pre:
            if not told.get('start_line'):
                told['start_line'] = now
                if random.random() < 0.6:
                    out.append('start_line')
            c['pre'] = True
            return out
        if c['pre'] and (prog or 0) < 0.08:
            out.append('launch')
            told['launched'] = now
        c['pre'] = False

        # the finish: once the car on screen gets there (their app may tell it seconds before their playback does)
        fin = snap.get('fin_ms')
        if not c['fin'] and fin is not None and (prog or 0) > 0.9 and clock is not None and clock >= fin - 1:
            c['fin'] = True
            if not first:
                out.append(finish_event(fin, snap.get('times') or ()))
            return out
        if c['fin'] or c['standing']:
            return out
        if prog is None or clock is None:
            return out
        c['prog'] = prog
        if snap.get('held'):
            # (just joined: its playback's clock still before the first sample that came, the car held on it a few
            # seconds while the clock runs. Read as hardly moving with the clock running, it was called a stop at every
            # TV start and move, and its 'moving again' never came: 30 Nov 2026, live)
            c['hist'].clear()
            return out

        pose = snap.get('pose')
        kmh = snap.get('kmh')
        hist = c['hist']
        hist.append((now, clock, pose))
        while hist and now - hist[0][0] > 6.0:
            hist.pop(0)

        # put back on the road: the car's place jumping, faster than any car goes (not its place along the route: at a
        # hairpin the nearest bit of road can be the other side of it)
        if pose is not None and len(hist) >= 2 and hist[-2][2] is not None:
            p0 = hist[-2][2]
            moved = ((pose[0] - p0[0]) ** 2 + (pose[2] - p0[2]) ** 2) ** 0.5
            dt = max(0.05, (clock - hist[-2][1]) / 1000.0)
            if moved > self.TELEPORT_M and moved / dt > self.TELEPORT_MS:
                if now - told.get('reset', -1e9) > 8.0:
                    told['reset'] = now
                    out.append('reset')
                c['stop'] = None
                c['gaps'].clear()
                c['kmh'].clear()
                c['vy'].clear()

        # stopped / moving again
        if pose is not None:
            old = next((h for h in hist if now - h[0] <= self.STOP_S + 0.05), None)
            if old is not None and old[2] is not None and now - old[0] >= self.STOP_S - 0.05:
                moved = ((pose[0] - old[2][0]) ** 2 + (pose[2] - old[2][2]) ** 2) ** 0.5
                # (not in the stage's last metres: the car braking to the stop control after the line, its finish not
                # come yet, was "OH MY GOODNESS! Halted!" and a crash replay, then "A strong top ten finish!": the TV
                # watch of 3 Dec 2026)
                if moved < self.STOP_M and clock - old[1] >= self.STOP_CLOCK_MS and 0.005 < prog < STOP_END_PROG:
                    if c['stop'] is None:
                        c['stop'] = {'at': now, 'long': False}
                        if now - told.get('reset', -1e9) > 4.0:
                            out.append('stop')
                    elif not c['stop']['long'] and now - c['stop']['at'] >= self.LONG_STOP_S:
                        c['stop']['long'] = True
                        out.append('stop_long')
            if c['stop'] is not None and kmh is not None and kmh > 20.0:
                c['stop'] = None
                told['moving'] = now
                out.append('moving_again')
                c['gaps'].clear()
        if c['stop'] is not None:
            return out

        # a hit: a lot of speed gone in a moment (the dash's own speed only, not one worked out from the car's moves)
        ks = c['kmh']
        if kmh is not None and snap.get('dash_real'):
            ks.append((clock, kmh))
            while ks and clock - ks[0][0] > 5000.0:
                ks.pop(0)
            top = max((k for t, k in ks if clock - t <= self.IMPACT_MS), default=kmh)
            if top - kmh >= self.IMPACT_KMH and now - told.get('impact', -1e9) > 10.0 and \
                    now - told.get('reset', -1e9) > 3.0:
                told['impact'] = now
                out.append('impact')

        # the splits passed (only ones just passed: one missed while another car was followed is not news)
        for k, s in enumerate(snap.get('splits') or ()):
            if s.get('ms') is None or k in c['splits']:
                continue
            c['splits'].add(k)
            if first or k == len(snap['splits']) - 1 or s.get('gap') is None or clock - s['ms'] > 6000.0:
                continue
            out.append(split_event(s['gap']))
            c['last_split'] = {'gap': s['gap'], 'place': snap.get('place_of', lambda g: None)(s['gap'])}

        # the gap to #1 moving: a big moment, gaining, losing; on for the win late on
        gap = snap.get('gap')
        gs = c['gaps']
        if gap is not None:
            gs.append((clock, gap))
            while gs and clock - gs[0][0] > self.TREND_WIN_MS + 1000.0:
                gs.pop(0)
            recent = [(t, g) for t, g in gs if clock - t <= self.MOMENT_WIN_MS]
            # (time lost beyond their own pace: a driver slower than #1 all the way lost 3 s every 10 s with nothing
            # happening, "Big moment!" every 15 s in the TV test, 1 Dec 2026; their steady loss over the 10 s before
            # is taken off)
            lost = 0.0                       # (their pace before not known yet: none; a crash then is a stop, a hit)
            older = [(t, g) for t, g in gs if clock - t > self.MOMENT_WIN_MS]
            if recent and len(older) >= 2 and older[-1][0] - older[0][0] >= 5000.0:
                t_min, g_min = min(recent, key=lambda x: x[1])
                rate = max(0.0, (older[-1][1] - older[0][1]) / (older[-1][0] - older[0][0]))
                lost = (gap - g_min) - rate * (clock - t_min)
            if lost >= self.MOMENT_MS and now - told.get('moment', -1e9) > self.MOMENT_GAP_S and \
                    now - max(told.get('impact', -1e9), told.get('reset', -1e9)) > 8.0:
                told['moment'] = now
                out.append('big_moment')
            elif gs and clock - gs[0][0] >= self.TREND_WIN_MS - 500.0 and now - told.get('moment', -1e9) > 20.0:
                d = gap - gs[0][1]
                if d <= -self.GAIN_MS and now - told.get('trend', -1e9) > self.TREND_GAP_S:
                    told['trend'] = now
                    out.append('gaining')
                elif d >= self.LOSE_MS and now - told.get('trend', -1e9) > self.TREND_GAP_S:
                    told['trend'] = now
                    out.append('losing')
            if gap < 0 and prog >= 0.6 and snap.get('times') and not told.get('win'):
                told['win'] = now
                out.append('on_for_win')

        # the road: halfway, the last kilometre
        if prog >= 0.5 and not told.get('half'):
            told['half'] = now
            if not first and random.random() < 0.5:
                out.append('halfway')
        if length >= 3000 and (1.0 - prog) * length <= 1000.0 and not told.get('last_km'):
            told['last_km'] = now
            if not first:
                out.append('final_km')

        # speed: flat out; a big stop for a hairpin
        if kmh is not None:
            if kmh >= self.FLAT_KMH:
                c.setdefault('flat_at', now)
                if now - c['flat_at'] >= self.FLAT_S and now - told.get('flat', -1e9) > 90.0:
                    told['flat'] = now
                    if random.random() < 0.6:
                        out.append('flat_out')
            else:
                c.pop('flat_at', None)
            fast = [k for t, k in ks if clock - t <= 5000.0] if snap.get('dash_real') else []
            if fast and max(fast) >= 95.0 and kmh <= 45.0 and now - told.get('hairpin', -1e9) > 50.0:
                told['hairpin'] = now
                if random.random() < 0.35:
                    out.append('hairpin')

        # in the air: rising, then falling fast (a ballistic arc, not a crest's shape)
        vy = snap.get('vy')
        if vy is not None and (kmh or 0) > 60.0:
            vs = c['vy']
            vs.append((now, vy))
            while vs and now - vs[0][0] > 0.8:
                vs.pop(0)
            if max(v for _t, v in vs) - vy >= self.JUMP_DV and vy <= self.JUMP_FALL and now - told.get('jump', -1e9) > 25.0:
                told['jump'] = now
                if random.random() < 0.75:
                    out.append('jump')
        return out


# ---------------------------------------------------------------------- the player
class Player:
    """MP3s through Windows' MCI (winmm), in a thread of its own: one at a time, its volume 0..100."""

    def __init__(self):
        self.q = queue.Queue()
        self.busy = False
        self._thread = None
        self._n = 0

    def _mci(self, cmd, want=False):
        try:
            winmm = ctypes.windll.winmm
        except (AttributeError, OSError):
            return None
        buf = ctypes.create_unicode_buffer(128)
        err = winmm.mciSendStringW(cmd, buf, 127, 0)
        if err:
            return None
        return buf.value if want else ''

    def play(self, path, volume):
        self.busy = True
        self._start()
        self.q.put(('play', path, volume))

    def stop(self):
        if self._thread is not None:
            self.q.put(('stop',))
        self.busy = False

    def _start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True, name='commentary')
            self._thread.start()

    def _loop(self):
        alias, started = None, 0.0
        while True:
            try:
                cmd = self.q.get(timeout=0.05)
            except queue.Empty:
                cmd = None
            if cmd is not None:
                if alias:
                    self._mci('close %s' % alias)
                    alias = None
                if cmd[0] == 'play':
                    self._n += 1
                    alias = 'acrcomm%d' % self._n
                    ok = self._mci('open "%s" type mpegvideo alias %s' % (cmd[1], alias)) is not None
                    if ok:
                        self._mci('setaudio %s volume to %d' % (alias, int(cmd[2]) * 10))
                        ok = self._mci('play %s' % alias) is not None
                    if not ok:
                        self._mci('close %s' % alias)
                        alias = None
                        self.busy = False
                    started = time.monotonic()
                else:
                    self.busy = False
                continue
            if alias and time.monotonic() - started > 0.25:
                mode = self._mci('status %s mode' % alias, want=True)
                if mode != 'playing':
                    self._mci('close %s' % alias)
                    alias = None
                    if self.q.empty():
                        self.busy = False


# ---------------------------------------------------------------------- the booth
class Booth:
    """What is said, and when. tick() every step of the in-game pages (ingameapp.step)."""

    def __init__(self, bank=None, player=None, history=None, clock=time.monotonic, rnd=random):
        self.bank = bank
        self.player = player
        self.history = history
        if bank is not None:                     # (a driver's lines: the one heard least lately, Bank.name_line)
            bank.history = history
        self.clock, self.rnd = clock, rnd
        self.last_scene = -1e9               # (kept from one WATCH to the next: never two chats close together)
        self.banter = DEFAULTS['banter']     # (SETTINGS > Commentary: tick)
        self.today = time.localtime          # (the viewer's calendar: Christmas, Fridays...)
        self.reset(None)

    def reset(self, session):
        self.session = session
        self.spotter = Spotter()
        self.pending = []
        self.now_line = None                 # {'line', 'event', 'prio', 'at', 'until', 'voice'}
        self.last_end = -1e9
        self.last_said = {}                  # event -> when
        self.quiet_s = self.rnd.uniform(*QUIET_S)
        self.studio_page = None
        self.move_to = None
        self.shot = None
        self.welcomed = False
        self.road = None                     # the stage's road (stage_<road>), once known
        self.replay = False                  # a REPLAY watched (tick): no line that says it's live
        self.started = self.clock()          # (watched this long: their goodbye when it's left, tick)
        # the numbers a line can say now (look): the time of day, the time to beat, the car's last gap at a split
        self.vals = {'CLOCK': None, 'TIME': None, 'GAP': None}
        self.named = False                   # (tvshow: the titles' strip is up, the welcome says their names)
        self._cut = None                     # (a chat cut short, to go back to: _resume)

    # ---- what is heard
    def push(self, event, now, prio=None, chain=False, exp=None, line=None, then=None, rest=None, vals=None,
             rest_event='scene', studio=False):
        """An event waiting to be said (line: that very line, a driver's own, not one picked from the event's; then:
        Ava's event answering this question of David's; rest: the lines of a chat still to come after this one; vals:
        the numbers its line may say, {'TIME': ms, 'GAP': ms}, over the moment's own: self.vals)."""
        if line is None and self.bank is not None and not self.bank.has(event):
            return
        kind = event.split('_')[0]
        exp = exp if exp is not None else EXPIRE.get(event, EXPIRE.get(kind, EXPIRE_S))
        self.pending.append({'event': event, 'prio': PRIO.get(event, 1) if prio is None else prio, 'at': now,
                             'exp': now + exp, 'chain': chain, 'line': line, 'then': then, 'rest': rest,
                             'vals': vals, 'rest_event': rest_event, 'studio': studio})

    def chatting(self):
        """The two in the middle of a chat (a scene): its line on now, or its next one waiting."""
        n = self.now_line
        return (n is not None and n['event'] == 'scene' and not n.get('ended')) or \
            any(p['event'] == 'scene' for p in self.pending)

    def weighted(self, choices):
        """One event of (event, weight), among those the bank has."""
        have = [(e, w) for e, w in choices if self.bank is None or self.bank.has(e)]
        if not have:
            return None
        r = self.rnd.random() * sum(w for _e, w in have)
        for e, w in have:
            r -= w
            if r <= 0:
                return e
        return have[-1][0]

    def speaking(self, now=None):
        now = self.clock() if now is None else now
        n = self.now_line
        if n is None:
            return False
        if self.player is not None and not self.player.busy and now - n['at'] > 0.3:
            return False
        return now < n['until']

    def talking(self, now=None):
        """A line important enough that WATCH's AUTO cut waits for its end (watch.followed); a chat too, to its end
        (the two talking about the car on screen)."""
        if self.speaking(now) and self.now_line['prio'] >= HOLD_PRIO:
            return True
        return self.chatting() and (self.speaking(now) or any(p['event'] == 'scene' for p in self.pending))

    def caption(self, now=None):
        """The line being said, for the broadcast: {'text', 'label', 'voice'} or None."""
        now = self.clock() if now is None else now
        n = self.now_line
        if n is None or now > n['until'] + CAPTION_LINGER_S:
            return None
        x = n['line']
        label = self.bank.label(x.get('v')) if self.bank is not None else 'COMMENTARY'
        if x.get('t2'):                              # (two at once, one clip: record.mix) "DAVID & AVA", both lines
            return {'text': '%s / %s' % (x['t'], x['t2']), 'voice': x.get('v') or 'lead',
                    'label': '%s & %s' % (label, self.bank.label(x.get('v2')) if self.bank is not None else '')}
        return {'text': x['t'], 'voice': x.get('v') or 'lead', 'label': label}

    def stop(self):
        if self.player is not None:
            self.player.stop()
        if self.now_line is not None:
            self.now_line['until'] = min(self.now_line['until'], self.clock())
        self.pending = []

    def _say(self, item, now, volume):
        line = item.get('line')
        vals = dict(self.vals, **(item.get('vals') or {}))
        if line is None and self.bank is not None:
            lines = self.bank.by_event.get(item['event']) or []
            if self.replay:                                  # ("live from the stage": not over a replay)
                lines = [x for x in lines if not LIVE_WORD.search(x.get('t') or '')] or lines
            if item.get('then') in OPEN_ASK_FOR:            # (her answer not written for a question: an open one)
                every = self.bank.by_event.get(item['event']) or []
                open_ = [x for x in every if x.get('t') in OPEN_ASKS] or \
                        [x for i, x in enumerate(every) if i in OPEN_ASK_IDX]
                lines = [x for x in lines if x in open_] or lines
            if self.now_line is not None:                    # (not the words just said: "Heute nicht ganz da." by
                said = _words(self.now_line['line'].get('t'))  # him, then "Heute nicht ganz da, oder?" by her: 5 Dec)
                lines = [x for x in lines if not said or not _words(x.get('t')).startswith(said)] or lines
            if item['event'] in ('colour_split_down', 'split_time_down'):      # (fits the gap: B1)
                lines = [x for x in lines if split_tone_ok(x.get('t'), vals.get('GAP'))] or lines
            if item['event'] == 'colour_ask':
                every = self.bank.by_event.get('colour_ask') or []
                n = len(every)
                english = [x for x in lines if x.get('t') in ASK_PREDICT or x.get('t') in ASK_OWN_ANSWER]
                if english:
                    lines = english
                elif n > 2 * ASK_OWN_N:
                    lines = [x for i, x in enumerate(every)
                             if (i in ASK_PREDICT_IDX or i >= n - ASK_OWN_N) and x in lines] or lines
            elif item['event'] == 'lead_answer':
                asked = getattr(self, 'asked', None)
                if asked in ASK_OWN_ANSWER or asked in ASK_PREDICT:
                    lines = answers_for(asked, lines)
                else:                                    # (another language: by place, ASK_PREDICT_IDX)
                    asks = [x.get('t') for x in self.bank.by_event.get('colour_ask') or []]
                    every = self.bank.by_event.get('lead_answer') or []
                    if asked in asks and len(every) > ASK_OWN_N and len(asks) > ASK_OWN_N:
                        i = asks.index(asked)
                        own = i - (len(asks) - ASK_OWN_N)
                        fit = [every[len(every) - ASK_OWN_N + own]] if own >= 0 else every[:-ASK_OWN_N]
                        lines = [x for x in lines if x in fit] or fit
            surf = getattr(self, 'surface', '')
            if item['event'] != 'scene' and any(k in surf for k in ('snow', 'ice', 'tarmac', 'asphalt')):
                # ("Look at the dust hanging in the air behind them!" on Sweden's snow: the TV test, 1 Dec 2026)
                lines = [x for x in lines if not DUST_WORD.search(x.get('t') or '')] or lines
            if getattr(self, 'ranked_on', False):         # (RANKED TV: nothing about the dailies, nor a fallback to it)
                lines = [x for x in lines if not DAILY_WORD.search(x.get('t') or '')]
            if item['event'] in ON_CAR_EVENTS and not getattr(self, 'car_on', True):
                # (no car driving on screen: not "the car is moving around a lot", "help at this point")
                lines = [x for x in lines if not ON_CAR_WORD.search(x.get('t') or '')] or lines
            # (a line with a number: only with that number known, and its clips recorded)
            can = [x for x in lines if slots_of(x) <= {k for k, v in vals.items() if v is not None}]
            line = pick(can, self.history, self.rnd)
        if line is None:
            return self._skip(item, now)
        path, ms = line.get('path') or (self.bank.path(line) if self.bank is not None else None), line.get('ms') or 2500
        if line.get('parts') and self.bank is not None:
            made = compose(self.bank, line, vals, self.rnd)
            if made is None:                                 # (its number can't be said now: another line of it)
                line, made = self._instead(line, item, vals)
                if line is None:
                    return self._skip(item, now)
            path, ms = made
        if self.player is not None and path:
            self.player.play(path, volume)
        if self.history is not None:
            self.history.heard(line['id'])
        debug_log('%-22s %-8s %s' % (item['event'][:22], line.get('v') or '', line.get('t') or line.get('id')))
        if item['event'] == 'colour_ask':                # (what she asked: his answer to it, answers_for)
            self.asked = line.get('t')
        if item['event'].startswith('carx_'):            # (a car's story: CARX_GAP_S from when it was said)
            self._carx_at = now
        self.now_line = {'line': line, 'event': item['event'], 'prio': item['prio'], 'at': now,
                         'until': now + max(0.8, ms / 1000.0) + 0.15, 'voice': line.get('v'),
                         'studio': item.get('studio')}
        self.last_said[item['event']] = now
        exp = (line.get('ms') or 2500) / 1000.0 + 5.0
        if item['event'] != 'scene':                     # (something else said: the chat is over, for now)
            if item['event'] not in ('cut_in',) and not item['event'].startswith(('resume_', 'laugh_')):
                self._keep_cut(now)                      # (gone back to after: _resume)
            self.pending = [p for p in self.pending if p['event'] != 'scene']
        if item['event'] in HALT_EVENTS:                 # (a "save" or a trend waiting: said after, it contradicts)
            # ("Oh man! The car's not moving!" then "Big slide! Big save!", queued a tick before: the TV watch of 4 Dec)
            self.pending = [p for p in self.pending if p['chain'] or p['event'] not in DRIVING_ON_EVENTS]
        if item.get('rest'):                             # (the chat's next line, straight after)
            ev_next = item.get('rest_event') or 'scene'
            self.push(ev_next, now, prio=item['prio'], chain=True, exp=exp + 4.0, line=item['rest'][0],
                      rest=item['rest'][1:], rest_event=ev_next, vals=item.get('vals'))
            return True
        if item['event'] == 'reporter':                  # (the reporter on the stage handed back: a word from the booth)
            # (not after the booth's word on a team radio: "Thanks for the message!" then "Thanks for that! Great stuff
            # from the stage!", two thanks in a row, the TV watch of 4 Dec 2026)
            if line.get('e') != 'radio_react' and self.rnd.random() < 0.85:
                self.push('reporter_thanks', now, prio=item['prio'], chain=True, exp=exp)
            return True
        if item['event'] == 'scene':                     # (its last line: the other one laughs, now and then)
            if self.rnd.random() < SCENE_LAUGH_P and self._scene_is_fun(line):
                self._laugh_at(line, now, item['prio'], exp)
            return True
        if item.get('then'):                             # (David asked her: Ava answers; before a studio page come up
            # meanwhile, as important and pushed later: "何か目に留まりましたか？" then the sectors' page, no answer, the
            # Japanese TV watch of 5 Dec 2026)
            self.push(item['then'], now, prio=max(item['prio'], PRIO['studio_top']), chain=True, exp=exp)
            return True
        ev = item['event']
        fin = getattr(self, '_fin_car', None)
        if ev.startswith('finish_') and fin and self.bank is not None and self.rnd.random() < NAME_CFINISH_P:
            own = self.bank.name_line(fin.get('sid'), fin.get('name'), 'cfinish')
            if own is not None:                          # ("A solid run from X, David.")
                self.push('name_cfinish', now, prio=max(1, item['prio'] - 1), chain=True, exp=exp, line=own)
                return True
        follow = FOLLOW.get(ev) or (FOLLOW.get('carx') if ev.startswith('carx_') else None) or []
        if ev == 'studio_stage' and self.road and (self.bank is None or self.bank.has(self.road)):
            follow = [(self.road, 0.8)] + follow           # (the stage page: the analyst on this very road)
        if self._asks_her(line):                         # ("Ava, did you see that?": she always answers)
            reply = follow[0][0] if follow else REPLY_TO.get(ev)
            if reply and not any(p['chain'] for p in self.pending):
                self.push(reply, now, prio=max(1, item['prio'] - 1), chain=True, exp=exp)
            return True
        p = max(1, item['prio'] - 1)
        for f_ev, chance in follow:
            if self.rnd.random() < chance:
                ask = ASK.get(f_ev)
                if ask and self.rnd.random() < ASK_P and (self.bank is None or self.bank.has(ask)):
                    self.push(ask, now, prio=p, chain=True, exp=exp, then=f_ev)
                else:
                    self.push(f_ev, now, prio=p, chain=True, exp=exp)
                break
        else:
            if line.get('fun') and self.rnd.random() < LAUGH_P:     # (a funny one: the other one laughs)
                self._laugh_at(line, now, p, exp)
        return True

    def _instead(self, line, item, vals):
        """A line with a number that can't be said now (the number unknown, or a clip of it missing): another line of
        the same kind that can, else of INSTEAD's kind ("Jimmie's found a driver who did {TIME}!" -> "Over to Jimmie!").
        -> (line, (path, ms)) or (None, None)."""
        for ev in (line.get('e'), item['event'], INSTEAD.get(line.get('e'))):
            others = [x for x in (self.bank.by_event.get(ev) or ()) if x.get('id') != line.get('id')] if ev else []
            self.rnd.shuffle(others)
            others.sort(key=lambda x: self.history.when.get(x['id'], 0) if self.history is not None and
                        hasattr(self.history, 'when') else 0)
            for x in others[:12]:
                if not x.get('parts'):
                    return x, (self.bank.path(x), x.get('ms') or 2500)
                made = compose(self.bank, x, vals, self.rnd)
                if made is not None:
                    return x, made
        return None, None

    def _skip(self, item, now):
        """A line of a chain that can't be said (its number not sayable now, none left to pick): the rest of the chain
        goes on without it (it was dropped with it: Jimmie named a driver, then nothing, their voice message never
        played, the user, 2 Dec 2026). -> False (nothing said now)."""
        rest = item.get('rest')
        if rest:
            ev_next = item.get('rest_event') or 'scene'
            self.push(ev_next, now, prio=item['prio'], chain=True, exp=12.0, line=rest[0], rest=rest[1:],
                      rest_event=ev_next, vals=item.get('vals'))
        return False

    def _scene_is_fun(self, line):
        """A chat with a joke in it: someone in it laughs already ("Hahaha!"). A serious one (how sim racers train) had
        "Ha! That's terrible!" after it, the TV watch of 3 Dec 2026. Scenes don't say otherwise what they are."""
        s = (getattr(self.bank, 'scenes', None) or {}).get(line.get('sc')) if self.bank is not None else None
        if not s:
            return True                                  # (not known: as before)
        return any(LAUGHING.match(x.get('t') or '') or LAUGHING.match(x.get('t2') or '') for x in s['lines'])

    def _laugh_at(self, line, now, prio, exp):
        """The other one laughing at this line (not at a laugh)."""
        if LAUGHING.match(line.get('t') or ''):
            return
        self.push('laugh_colour' if line.get('v', 'lead') == 'lead' else 'laugh_lead', now, prio=prio, chain=True,
                  exp=exp)

    def _asks_her(self, line):
        """A line of David's asking Ava something, by name."""
        t = line.get('t') or ''
        if line.get('v', 'lead') != 'lead' or not ('?' in t or '？' in t):
            return False
        name = self.bank.label('colour').title() if self.bank is not None else 'Ava'
        if name in ('Analysis', 'Commentary'):
            return False
        if not name.isascii():                           # (ナナミ: no word boundaries in Japanese)
            return name in t
        # the stem, so a name that changes its ending still counts; and what they call her (Polish "Zosiu?" for ZOFIA)
        # (a short name whole: "Av" would be "available", "avoid")
        stems = (name[:-1] if len(name) > 4 else name,) + CALLED.get(name.upper(), ())
        return any(re.search(r'\b%s\w*' % re.escape(s), t, re.I) for s in stems)

    def _next(self, now):
        self.pending = [p for p in self.pending if p['exp'] > now]
        if not self.pending:
            return None
        # Jimmie's interview or a team radio under way: its next line before anything else (a stop, a finish, a scream
        # about another car came in the middle of it and the rest was lost: "OHHH, THAT'S NOT GOOD!" between his
        # question and the driver's answer, the TV watch of 2 Dec 2026, C3)
        if (self.now_line or {}).get('event') in REPORTER_EVENTS:
            held = [p for p in self.pending if p['chain'] and p['event'] in REPORTER_EVENTS]
            if held:
                return min(held, key=lambda p: p['at'])
        # most important first; a follow-up of the line just said before anything as important; then the oldest
        self.pending.sort(key=lambda p: (-p['prio'], not p['chain'], p['at']))
        return self.pending[0]

    def step(self, now, volume):
        """Say the next line when it's time. -> the line started (its event), or None."""
        if self.speaking(now):
            cur = self.now_line
            top = self._next(now)
            if top is None or not ((cur['prio'] <= FILLER_MAX or cur['event'] == 'scene') and top['prio'] >= CUTS):
                return None
            if self.player is not None:                  # (an important moment cuts the chat short, said at once)
                self.player.stop()
            cur['until'], cur['ended'] = now, True
            self.last_end = now
            self.pending.remove(top)
            # Ava (or the two chatting) cut off: "Sorry Ava, hold that thought!", then what happened
            # (not for TV's move: "Wait, wait, look at this!" then "Let's go to the other stage", 3 Dec 2026)
            if (cur['event'] == 'scene' or cur.get('voice') == 'colour') and \
                    not top['event'].startswith('scream') and top['event'] != 'tv_move' and \
                    self.rnd.random() < CUT_IN_P and \
                    now - self.last_said.get('cut_in', -1e9) > CUT_IN_GAP_S and \
                    (self.bank is None or self.bank.has('cut_in')):
                if self._say({'event': 'cut_in', 'prio': top['prio'], 'line': None}, now, volume):
                    top.update(chain=True, at=now, exp=max(top['exp'], now + 8.0))
                    self.pending.append(top)
                    return 'cut_in'
            return self._said(top, now, volume)
        if self.now_line is not None and self.now_line.get('ended') is None:
            self.now_line['ended'] = True
            self.last_end = min(now, self.now_line['until'])
        top = self._next(now)
        if top is None:
            return None
        screamed = self.now_line is not None and self.now_line['event'].startswith('scream')
        gap = GAP_S['chain'] if top['chain'] or screamed else GAP_S['high'] if top['prio'] >= 6 else GAP_S['low']
        if now - self.last_end < gap:
            return None
        self.pending.remove(top)
        if not top['chain'] and not top['event'].startswith(('split_', 'finish_')) and \
                now - self.last_said.get(top['event'], -1e9) < SAME_S:
            return None
        return self._said(top, now, volume)

    def _said(self, top, now, volume):
        """top said -> its event, or None. An important moment said (a crash, a stop...): the small talk queued before it
        dropped (TV 5 Dec 2026: "That's damage, surely!" then at once "I remember standing at a corner like this as a
        kid", her answer to the question asked just before the hit)."""
        if not self._say(top, now, volume):
            return None
        if top['prio'] >= CUTS:
            self.pending = [p for p in self.pending if p['prio'] > FILLER_MAX or p.get('at', now) >= now]
        return top['event']

    # ---- what WATCH shows
    def look(self, view, now):
        """view: Booth.view_of()'s, this tick. Turns it into events waiting to be said."""
        t = self.today()
        car = view.get('car') or {}
        self.car_on = bool(car) and not car.get('standing') and not car.get('pre')   # (a car driving on screen)
        self.surface = str((view.get('ch') or {}).get('surface') or '').lower()
        c = self.spotter.cars.get(self.spotter.fol_id) or {}
        rk = view.get('ranked') or {}
        self.ranked_on = bool(rk)
        self.vals = {'CLOCK': (t.tm_hour, t.tm_min), 'TIME': (view.get('leader') or {}).get('ms'),
                     'GAP': (c.get('last_split') or {}).get('gap'),
                     'COUNT': rk.get('entrants') or None, 'STAGE': rk.get('stage') or None}   # (RANKED TV's)
        global _tv_seen_at
        tv_went_on = bool(view.get('tv')) and time.monotonic() - _tv_seen_at < TV_GAP_S
        if view.get('tv'):
            _tv_seen_at = time.monotonic()
        if not self.welcomed:
            self.welcomed = True
            global _welcomed_at
            # (welcomed once: TV going to the other daily, or another WATCH soon after, is not welcomed again; nor TV's
            # own move to another stage however long it has been on: "Hello and welcome!" again on SS3, 1 Dec 2026)
            if time.monotonic() - _welcomed_at > WELCOME_AGAIN_S and not tv_went_on:
                _welcomed_at = time.monotonic()
                ev = 'welcome_tv' if view.get('tv') and self.bank is not None and self.bank.has('welcome_tv') \
                    else 'welcome'
                season = welcome_season(self.today())
                if season and (self.bank is None or self.bank.has('welcome_' + season)) and \
                        self.rnd.random() < SEASON_WELCOME_P:
                    ev = 'welcome_' + season             # ("Merry Christmas, everybody, and welcome...")
                elif (self.bank is None or self.bank.has(ev + '_named')) and \
                        (self.named or self.rnd.random() < NAMED_P):     # (the titles' strip shows their names)
                    ev += '_named'                       # ("I'm David, and alongside me is Ava")
                rk = view.get('ranked')
                if rk:                                   # (RANKED TV: the session's own welcome, a special event's)
                    own = 'welcome_special' if rk.get('special') else 'welcome_ranked'
                    if self.bank is None or self.bank.has(own):
                        ev = own
                self.push(ev, now)
            self.road = road_of(view.get('ch'))[0]
            facts = [e for e in scene_events(view.get('ch')) if self.bank is None or self.bank.has(e)]
            # the place and its road, then one or two of the rest (the surface, the weather, the time of day, the car)
            head = [e for e in facts if e.startswith(('loc_', 'stage_'))][:2]
            if any(e.startswith('carx_') for e in facts):           # (the car's own story beats its kind's)
                facts = [e for e in facts if not e.startswith('car_')]
            rest = [e for e in facts if e not in head]
            self.rnd.shuffle(rest)
            for k, ev in enumerate(head + rest[:self.rnd.choice((1, 2))]):
                self.push(ev, now + 0.001 * k, prio=2, exp=EXPIRE['intro'])
        mv = view.get('move')
        if mv and not view.get('move_quiet') and move_key(mv) != move_key(self.move_to):
            self.push('tv_move', now)
        self.move_to = mv
        car = view.get('car') or {}
        for ev in self.spotter.look(view.get('car'), now):
            if ev == 'switch_car' and (self.replay or now - getattr(self, '_clip_over_at', -1e9) < 6.0):
                continue                                # (a REPLAY moved on or back, TV's replay just over: same car)
            if ev == 'switch_car' and self.rnd.random() > 0.6 and (
                    self.bank is None or self.bank.name_line(car.get('sid'), car.get('name'), 'join') is None):
                continue                                # (a driver with their own line: always joined by name)
            if ev in ('gaining', 'losing') and (now - max(
                    (t for e, t in self.last_said.items() if e.startswith('split_')), default=-1e9) < TREND_AFTER_SPLIT_S
                    or any(p['event'].startswith('split_') for p in self.pending)):
                continue                                # (the split just said it: "a long way down", then "time draining")
            if view.get('tv'):                           # (TV: a moment worth its replay, tvshow.director)
                from .tvshow import director
                director.note(ev, car.get('id'), car.get('ms'), now)
            self._scream(ev, now)                        # ("OHHHH NO!", then the call)
            # their own name, recorded: "Let's join Németh Roland" in place of the line for anyone
            kind, chance = NAME_FOR.get(ev, (None, 0))
            own = self.bank.name_line(car.get('sid'), car.get('name'), kind) if kind and self.bank is not None else None
            if own is not None and self.rnd.random() < chance:
                self.push('name_' + kind, now, prio=PRIO[ev], line=own)
                self.__dict__.setdefault('name_at', {})[str(car.get('sid') or car.get('name') or '')] = now
                continue
            fin_vals = {'TIME': car.get('fin_ms')} if ev.startswith('finish_') and car.get('fin_ms') else None
            if ev.startswith('finish_'):
                self._fin_car = {'sid': car.get('sid'), 'name': car.get('name')}   # (Ava's word on them by name: _say)
            if fin_vals and self.rnd.random() < TIME_SAID_P:   # (their time said: "They stop the clock at 3:21.456")
                self.push('finish_time' if self.rnd.random() < 0.65 else 'colour_finish_time', now + 0.002,
                          prio=PRIO['finish_mid'] - 1, chain=True, exp=EXPIRE['finish'] + 6.0, vals=fin_vals)
            if ev.startswith('finish_') and self.bank is not None and self.rnd.random() < NAME_FINISH:
                own = self.bank.name_line(car.get('sid'), car.get('name'), 'finish')
                if own is not None:                       # ("Here comes X to the finish!", then where it puts them)
                    self.push('name_finish', now, line=own, exp=EXPIRE['finish'])
                    self.push(ev, now + 0.001, chain=True, exp=EXPIRE['finish'] + 4.0, vals=fin_vals)
                    continue
            if ev.startswith('split_'):
                c = self.spotter.cars.get(self.spotter.fol_id) or {}
                gap = (c.get('last_split') or {}).get('gap')
                pe = pace_event((c.get('last_split') or {}).get('place'))
                if ev in GLOOMY_SPLITS and pe in GOOD_PACE:
                    # (a big deficit to #1 that still projects to the top five on a spread-out board: its lines give
                    # the run up, "Just bring it home now.", then "That would be a podium time." (30 Nov 2026 live,
                    # three times in an hour): the analyst says where it puts them instead)
                    self.push(pe, now, prio=PRIO[ev] - 1, exp=8.0)
                    continue
                self.push(ev, now)
                untold = gap is not None and gap >= SPLIT_BIG_GAP_MS and getattr(self.bank, 'lang', 'en') != 'en'
                if gap is not None and not untold and self.rnd.random() < TIME_SAID_P:   # ("Two point three seconds down")
                    self.push(('split_time_up' if gap < 0 else 'split_time_down') if self.rnd.random() < 0.6 else
                              ('colour_split_up' if gap < 0 else 'colour_split_down'), now + 0.001,
                              prio=PRIO[ev] - 1, chain=True, exp=8.0, vals={'GAP': gap})
                    continue
                if pe and self.rnd.random() < 0.5:
                    self.push(pe, now + 0.001, prio=PRIO[ev] - 1, chain=True, exp=8.0)
                elif split_follow(ev) and self.rnd.random() < 0.2:
                    self.push(split_follow(ev), now + 0.001, prio=PRIO[ev] - 1, chain=True, exp=8.0)
            else:
                self.push(ev, now, vals=fin_vals)
        page = view.get('studio')
        # (a page come up again after a car at its start line took the screen a moment, and back: not talked through
        # again; the lines page was called seven times in three minutes, "Look at the line Bughuul takes here", the TV
        # watch of 3 Dec 2026. A page not on a while, or the next one: said)
        pages = self.__dict__.setdefault('_pages_said', {})
        if page != self.studio_page and page and now - pages.get(page, -1e9) >= STUDIO_PAGE_AGAIN_S:
            self._page_at = now
            pages[page] = now
            self._studio_page(page, view, now)
        self.studio_page = page
        shot = view.get('shot')
        if shot != self.shot and shot and view.get('car'):
            ev = 'cam_heli' if shot == 'heli' else 'cam_onboard' if shot in ('onboard', 'incar', 'cockpit') else None
            if ev and now - self.last_said.get(ev, -1e9) > 120.0 and self.rnd.random() < 0.3:
                self.push(ev, now)
        self.shot = shot
        if self._ranked(view, now):                     # (RANKED TV: its stages, its end)
            return
        if self._battle(view.get('car'), now):          # (two on the stage close on the clock)
            return
        if self._tense(view.get('car')):
            # (let it breathe: no chat, no filler, no name just before a split or in the last few hundred meters; the
            # engine builds it, the call lands harder. Real broadcasts go quiet there: the TV test's suggestion 3)
            return
        if self._resume(now):                            # (a chat cut short by what happened: back to it)
            return
        if self._name_drive(view.get('car'), now):       # (their name while they drive: NAME_DRIVE_*)
            return
        if self._fact(view.get('car'), now):             # (who they are: world rank, country, rating)
            return
        # nothing said a while: chat
        if not self.pending and not self.speaking(now) and now - self.last_end >= self.quiet_s:
            self.quiet_s = self.rnd.uniform(*QUIET_S)
            car = view.get('car')
            if not (car and car.get('pre')) and self._chat(view, now):
                return
            gap = (car or {}).get('gap')
            if car and not car.get('standing') and gap is not None and abs(gap) < 30 * 60000 and \
                    self.rnd.random() < GAP_LEADER_P and \
                    now - max(self.last_said.get(e, -1e9) for e in GAP_EVENTS) > GAP_LEADER_GAP_S:
                # ("Three tenths off the leader right now": the user, 1 Dec 2026)
                ev = 'gap_leader_up' if gap < 0 else 'colour_gap_leader' if self.rnd.random() < 0.35 else 'gap_leader'
                if self.bank is None or self.bank.has(ev):
                    self.push(ev, now, prio=2, vals={'GAP': gap})
                    return
            if self.rnd.random() < CLOCK_P and now - self.last_said.get('clock_now', -1e9) > 900.0:
                self.push('clock_now' if self.rnd.random() < 0.6 else 'colour_clock_now', now, prio=1)
                return
            if car and not car.get('pre') and not car.get('standing') and self.rnd.random() < NAME_QUIET_P and \
                    self._say_name(car, 'join', now, prio=1, gap=NAME_QUIET_GAP_S):   # ("Here's X, on the stage now.")
                return
            if car and not car.get('pre') and not car.get('standing'):
                cid = car_id(car.get('car')) or car_id((view.get('ch') or {}).get('carId'))
                cid = cid if cid and self._carx_ok('carx_' + cid, now) else None
                ev = self.weighted(tuple((('carx_' + cid) if e == 'carx' and cid else e, w)
                                         for e, w in QUIET_CAR if e != 'carx' or cid))
                if ev and ev.startswith('carx_'):
                    self._carx_at = now
            elif car and car.get('pre'):
                # (a car at its start line: Ava's word on the stage ahead, once a while; a car stood there minutes had
                # her intro every 14 s, ten in a row: the TV watch, 3 Dec 2026)
                ev = 'colour_intro' if now - self.last_said.get('colour_intro', -1e9) > PRE_INTRO_GAP_S else \
                    self.weighted(QUIET_STUDIO)
            elif view.get('studio'):
                ev = self.weighted(QUIET_STUDIO)
            else:                                       # ("No one on the stage": not over a car stood still on it)
                ev = 'waiting' if not car and self.rnd.random() < 0.5 else self.weighted(QUIET_STUDIO)
            ask = ASK.get('carx' if ev and ev.startswith('carx_') else ev)
            if ev and ask and self.rnd.random() < ASK_P and (self.bank is None or self.bank.has(ask)) and \
                    (self.bank is None or self.bank.has(ev)):
                self.push(ask, now, prio=1, then=ev)    # ("Ava, what's the secret on a stage like this?")
            elif ev:
                self.push(ev, now, prio=1)

    # ---- pacing, who they are, battles (the user, 1 Dec 2026: "Apply suggestions 1 to 9")
    def _tense(self, car):
        """The car followed just before a split it hasn't reached, or in its last few hundred meters: no chat then."""
        if not car or car.get('pre') or car.get('standing') or car.get('fin_ms'):
            return False
        prog, length = car.get('progress'), car.get('length') or 0.0
        if prog is None or not length:
            return False
        at = prog * length
        if length - at < TENSE_FINAL_M:
            return True
        for s in car.get('splits') or ():
            if s.get('ms') is None and s.get('km') is not None and 0.0 < s['km'] * 1000.0 - at < TENSE_SPLIT_M:
                return True
        return False

    def _ranked(self, view, now):
        """RANKED TV (ig_rtv): a new stage of the session called ("On to stage two of the session"), the last one as
        such; the session over (every entrant with a time or out): concluded, once: David's word, Ava's, the winner by
        name, the thanks. -> pushed."""
        rk = view.get('ranked')
        if not rk or self.bank is None:
            return False
        if rk.get('key') != getattr(self, '_rk_key', None):     # (another session: from its start)
            self._rk_key, self._rk_stage, self._concluded = rk.get('key'), None, False
        if rk.get('over'):
            if getattr(self, '_concluded', False) or self.speaking(now) and self.now_line['prio'] >= CUTS:
                return False
            self._concluded = True
            self.pending = [p for p in self.pending if p['prio'] >= CUTS]
            self.push('ranked_over', now, prio=10, exp=20.0)
            self.push('colour_ranked_over', now + 0.001, prio=9, chain=True, exp=30.0)
            ld = rk.get('leader') or {}
            own = self.bank.name_line(ld.get('sid'), ld.get('name'), 'winner') if ld else None
            if own is not None:
                self.push('name_winner', now + 0.002, prio=9, chain=True, exp=40.0, line=own)
            elif self.bank.has('ranked_winner'):
                self.push('ranked_winner', now + 0.002, prio=9, chain=True, exp=40.0)
            self.push('ranked_thanks', now + 0.003, prio=8, chain=True, exp=50.0)
            return True
        st = rk.get('stage')
        if st and st != getattr(self, '_rk_stage', None):
            first = getattr(self, '_rk_stage', None) is None
            if first:                              # (the first one: the welcome says where we are)
                self._rk_stage = st
                return False
            if not (view.get('car') or view.get('studio')):
                return False                       # (the next stage still loading: called once it's on screen; the
                #                                    call made at NEXT STAGE was lost in the loading, in game 1 Dec 2026)
            self._rk_stage = st
            last = rk.get('stages') and st >= rk['stages']
            ev = 'ranked_final_stage' if last and self.bank.has('ranked_final_stage') else 'ranked_stage'
            self.push(ev, now, prio=6, exp=40.0, vals={'STAGE': st})
            return True
        return False

    def _keep_cut(self, now):
        """A chat cut short by what happened (its lines still to come): kept, to go back to (_resume)."""
        for p in self.pending:
            if p['event'] == 'scene' and p.get('line') is not None:
                lines = [p['line']] + list(p.get('rest') or ())
                sc = lines[0].get('sc')
                resumed = self.__dict__.setdefault('_resumed', set())
                # (once a chat, a few lines of it left, not again soon: five "where were we"s in six minutes, and one
                # chat of Jimmie's cut and gone back to twice, in game 1 Dec 2026)
                if len(lines) >= RESUME_MIN_LINES and sc not in resumed and \
                        now - getattr(self, '_resume_at', -1e9) >= RESUME_GAP_S:
                    self._cut = {'lines': lines, 'at': now}
                    resumed.add(sc)
                    self._resume_at = now
                return

    def _resume(self, now):
        """Back to the chat that was cut short, a moment later: "Anyway, as I was saying..." by whoever speaks next in it,
        then the rest of it. -> pushed."""
        cut = getattr(self, '_cut', None)
        if not cut or self.pending or self.speaking(now) or now - self.last_end < RESUME_QUIET_S:
            return False
        self._cut = None
        if now - cut['at'] > RESUME_WITHIN_S:
            return False
        v = _resume_voice(self.bank, cut['lines'])
        ev = {'colour': 'resume_colour', 'reporter': 'resume_reporter'}.get(v, 'resume_lead')
        if self.bank is not None and self.bank.has(ev):
            self.push(ev, now, prio=4, exp=6.0, rest=cut['lines'], rest_event='scene')
        else:
            self.push('scene', now, prio=4, exp=6.0, line=cut['lines'][0], rest=cut['lines'][1:])
        return True

    def _fact(self, car, now):
        """Who the driver followed is, from the world ranking, soon after their name was said: their rank, their country,
        their rating, their races (Facts). -> pushed."""
        if not car or car.get('pre') or car.get('standing') or self.bank is None or self.pending or self.speaking(now):
            return False
        if now - self.last_end < GAP_S['low']:
            return False
        key = str(car.get('sid') or car.get('name') or '')
        f = facts.of(car.get('sid'))
        said = self.__dict__.setdefault('fact_at', {})
        named = self.__dict__.setdefault('name_at', {}).get(key, -1e9)
        if not f or not (0.0 < now - named < FACT_AFTER_NAME_S) or now - said.get(key, -1e9) < FACT_GAP_S or \
                now - getattr(self, '_any_fact_at', -1e9) < FACT_ANY_GAP_S or self.rnd.random() >= FACT_P:
            return False
        rank = f.get('rank')
        choices = []
        if rank:
            choices += [('fact_top' if rank <= 10 else 'fact_rank', 3), ('colour_fact_rank', 1)]
        if f.get('country') and self.bank.nums['lead'].get('co_' + f['country'].replace('-', '_')):
            choices += [('fact_country', 2), ('colour_fact_country', 1)]
        if f.get('rating'):
            choices += [('fact_rating', 1)]
        if (f.get('races') or 0) >= 2:              # (never "one races")
            choices += [('fact_races', 1), ('colour_fact_races', 1)]
        ev = self.weighted(tuple(choices))
        if ev is None:
            return False
        said[key] = self._any_fact_at = now
        self.push(ev, now, prio=3, exp=6.0, vals={'RANK': rank, 'RATING': f.get('rating'), 'RACES': f.get('races'),
                                                   'COUNTRY': f.get('country')})
        return True

    def _battle(self, car, now):
        """Another car on the stage close to the one followed on the clock (each against the day's #1 where they are):
        "They're three tenths up on the car behind them!" -> pushed."""
        if not car or car.get('pre') or car.get('standing') or car.get('gap') is None or self.bank is None:
            return False
        if self.pending or self.speaking(now) or now - getattr(self, '_battle_at', -1e9) < BATTLE_GAP_S:
            return False
        best = None
        for r in car.get('rivals') or ():
            if r.get('id') == car.get('id'):
                continue
            diff = car['gap'] - r['gap']               # (minus: the one followed is ahead on the clock)
            if abs(diff) <= BATTLE_MS and (best is None or abs(diff) < abs(best[1])):
                best = (r, diff)
        if best is None:
            return False
        r, diff = best
        self._battle_at = now
        ev = 'battle_ahead' if diff < 0 else 'battle_behind'
        self.push(ev, now, prio=5, exp=6.0, vals={'GAP': abs(diff)})
        if self.rnd.random() < 0.4:
            self.push('colour_battle', now + 0.001, prio=4, chain=True, exp=10.0)
        return True

    def _name_drive(self, car, now):
        """The driver of the car followed named while it drives: once NAME_DRIVE_FIRST_S after it was picked up,
        then every NAME_DRIVE_EVERY_S while it drives on; David's 'drive' line or Ava's 'cdrive' (names.py). Waits for
        a quiet moment (nothing important waiting, no chat on), and never right after their name was said. -> pushed."""
        # (not past the finish: "なぽりたん is making this look easy" after "Across the line. Not their day", TV 3 Dec 2026)
        if self.bank is None or not car or car.get('pre') or car.get('standing') or self.replay or \
                car.get('fin_ms') is not None:
            self._drive_key = None
            return False
        key = str(car.get('sid') or car.get('name') or '')
        if key != getattr(self, '_drive_key', None):
            self._drive_key, self._drive_next = key, now + self.rnd.uniform(*NAME_DRIVE_FIRST_S)
            return False
        if now < self._drive_next or self.chatting() or any(p['prio'] >= 5 for p in self.pending) or \
                (self.speaking(now) and self.now_line['prio'] >= 5):
            return False
        said = self.__dict__.setdefault('name_at', {})
        if now - said.get(key, -1e9) < 12.0:             # (just named: "Let's join X" then "X, pushing now")
            self._drive_next = now + 12.0
            return False
        kinds = ('cdrive', 'drive') if self.rnd.random() < NAME_DRIVE_COLOUR_P else ('drive', 'cdrive')
        own = None
        for kind in kinds:
            own = self.bank.name_line(car.get('sid'), car.get('name'), kind)
            if own is not None:
                break
        self._drive_next = now + self.rnd.uniform(*NAME_DRIVE_EVERY_S)
        if own is None:
            return False
        said[key] = now
        self.push('name_' + kind, now, line=own, exp=6.0)
        return True

    def _studio_page(self, page, view, now):
        """A studio page come up between cars: its call ("Here's the leaderboard!"), then the drivers it shows by name,
        in its order (view['cast'], ig_watch.studio_cast): "X is top of the board today." "Y is second." "Four tenths
        back." ... each their own recorded line (names.py: top, second, third, board, sector, stretch); the gaps from
        the page's times. All of it marked 'studio': the page stays up until it's said (ig_watch._studio)."""
        p = PRIO['studio_' + page] if 'studio_' + page in PRIO else PRIO['studio_top']
        seq = []                                         # (event, line, vals)
        cast = view.get('cast') or []
        if view.get('ranked') and page == 'session':     # (RANKED: the session's leader, from its own view too)
            cast = cast or ([dict(view['ranked']['leader'], role='top', gap=None)]
                            if (view['ranked'] or {}).get('leader') else [])
        if not cast and page == 'top' and view.get('leader'):   # (no cast from WATCH: the day's #1 at least)
            cast = [dict(view['leader'], role='top', gap=None)]
        lead_first = bool(cast) and cast[0]['role'] == 'top' and page == 'top' and self.bank is not None and \
            self.bank.name_line(cast[0].get('sid'), cast[0].get('name'), 'top') is not None and self.rnd.random() < 0.35
        if not lead_first:
            seq.append(('studio_' + page, None, None))
        said = self.__dict__.setdefault('name_at', {})
        names = 0
        for c in cast:
            if names >= STUDIO_NAMES_MAX or self.bank is None:
                break
            own = self.bank.name_line(c.get('sid'), c.get('name'), c['role'])
            if own is None:
                continue
            key = str(c.get('sid') or c.get('name') or '')
            if c['role'] == 'board' and now - said.get(key, -1e9) < STUDIO_NAME_GAP_S:
                continue                                 # (an extra name, not one just said)
            # (a driver has one recorded line a kind: "Top of the pile today, Rob Russo" heard four times in eleven
            # minutes between cars, the TV watch of 3 Dec 2026; the same one not again within STUDIO_ROLE_GAP_S)
            roles = self.__dict__.setdefault('name_role_at', {})
            if now - roles.get((key, c['role']), -1e9) < STUDIO_ROLE_GAP_S:
                continue
            roles[(key, c['role'])] = now
            said[key] = now
            names += 1
            seq.append(('name_' + c['role'], own, None))
            if c['role'] == 'top' and page in ('top', 'stage') and self.vals.get('TIME') and \
                    self.rnd.random() < TIME_SAID_P:     # ("The time to beat: seven sixteen point eight.")
                seq.append(('leader_time' if self.rnd.random() < 0.5 else 'colour_leader_time', None, None))
            gap = c.get('gap')
            if gap and 0 < gap < 10 * 60000 and self.rnd.random() < STUDIO_GAP_P:
                seq.append(('studio_gap', None, {'GAP': gap}))       # ("Four tenths back.")
        if not names and self.rnd.random() < 0.2:        # (nobody named: sometimes the page goes by unsaid, as before)
            return
        for i, (ev, line, vals) in enumerate(seq):       # (all chained: said in this order, _next)
            if line is None and self.bank is not None and not self.bank.has(ev):
                continue
            self.push(ev, now + i * 0.001, prio=p, chain=True, exp=STUDIO_EXP_S, line=line, vals=vals, studio=True)

    def studio_talk(self, now=None):
        """Still talking a studio page through (its call, its names): ig_watch keeps the page up meanwhile."""
        now = self.clock() if now is None else now
        n = self.now_line
        return (n is not None and n.get('studio') and self.speaking(now)) or \
            any(p.get('studio') and p['exp'] > now for p in self.pending)

    def _say_name(self, car, kind, now, prio=3, gap=NAME_GAP_S):
        """The driver's own recorded line of this kind ("Let's join Németh Roland on the stage."), if they have one and
        their name wasn't said in the last `gap` s -> pushed."""
        if self.bank is None or not car:
            return False
        key = str(car.get('sid') or car.get('name') or '')
        said = self.__dict__.setdefault('name_at', {})
        if now - said.get(key, -1e9) < gap:
            return False
        own = self.bank.name_line(car.get('sid'), car.get('name'), kind)
        if own is None:
            return False
        said[key] = now
        self.push('name_' + kind, now, prio=prio, line=own)
        # (a Twitch subscriber of ACR DAILY: said after their name, now and then: the user, 3 Dec 2026, "Record
        # additional lines to say "...twitch subscriber"")
        if car.get('sub') and self.bank.has('twitch_sub') and \
                now - self.last_said.get('twitch_sub', -1e9) >= TWITCH_SUB_GAP_S and self.rnd.random() < TWITCH_SUB_P:
            self.push('twitch_sub', now + 0.001, prio=prio, chain=True, exp=12.0)
        return True

    def _scream(self, ev, now):
        """Sometimes a scream first, for this event: said at once, the call straight after it (step)."""
        kind, chance = SCREAM_OF.get(ev, (None, 0.0))
        if kind is None or (self.bank is not None and not self.bank.has(kind)):
            return
        if now - max(self.last_said.get(k, -1e9) for k in ('scream_bad', 'scream_good', 'scream_air')) < SCREAM_GAP_S:
            return
        if any(p['event'].startswith('scream') for p in self.pending) or self.rnd.random() >= chance:
            return
        if any(p['event'].startswith('welcome') for p in self.pending):   # (TV opened on a split: "OH YES! FASTEST!"
            return                                       # before "Welcome to ACR Daily TV", the TV watch of 3 Dec 2026)
        self.push(kind, now, exp=3.0)

    # ---- the two chatting
    def when(self, view, now):
        """What this moment is, for the banter that fits it: {'any', 'car' or 'studio', 'slow' / 'fast', 'crash', the
        weather, the time of day, the place, the kind of car}."""
        out = {'any'}
        car = view.get('car')
        if car and not car.get('pre') and not car.get('standing'):
            out.add('car')
            c = self.spotter.cars.get(self.spotter.fol_id) or {}
            gap = car.get('gap')
            if gap is None:
                gap = (c.get('last_split') or {}).get('gap')
            if gap is not None:
                out.add('slow' if gap >= SLOW_MS else 'fast' if gap <= FAST_MS else 'mid')
            told = c.get('told') or {}
            if c.get('stop') is not None or \
                    now - max(told.get(k, -1e9) for k in ('reset', 'impact', 'moving')) < CRASH_S:
                out.add('crash')
            # (a chat about the split coming, or the one just passed: only then. "They're nearly at the last split,
            # David" was said anywhere: the TV test's suggestion 9)
            at = (car.get('progress') or 0.0) * (car.get('length') or 0.0)
            for s in car.get('splits') or ():
                d = (s.get('km') or 0.0) * 1000.0 - at
                if s.get('ms') is None and TENSE_SPLIT_M < d < NEAR_SPLIT_M:
                    out.add('nearsplit')
            if now - max((t for e, t in self.last_said.items() if e.startswith('split_')), default=-1e9) < 60.0:
                out.add('aftersplit')
        elif not car:
            out.add('studio')
        for e in scene_events(view.get('ch')):
            if e in WHEN_OF:
                out.add(WHEN_OF[e])
            elif e.startswith(('loc_', 'car_')):
                out.add(e.split('_', 1)[1])
        rk = view.get('ranked')
        if rk:                                       # (RANKED TV: its own chats, a special event's)
            out.add('special' if rk.get('special') else 'ranked')
        # (hot, cold: Jimmie's reports from the roadside, "it's hot here, it's cold here": the user, 1 Dec 2026)
        evs = set(scene_events(view.get('ch')))
        if out & {'snow', 'sweden'} or 'tod_night' in evs or evs & {'wx_blizzard', 'wx_lightsnow', 'wx_snow'}:
            out.add('cold')
        elif not out & {'rain', 'fog'} and (out & HOT_PLACES or (
                'wx_clear' in evs and evs & {'tod_midday', 'tod_afternoon'})):
            out.add('hot')
        t = self.today()
        out |= {x for x in (season_of(t), day_of(t)) if x}
        return out

    def _wrong_day(self, s):
        """A chat that says what day or time it is, said on another (the viewer's calendar and clock): "It's only
        Tuesday." on a Wednesday, a Halloween costume in December, "Good morning, Jimmie! Four coffees before nine?" at
        7 pm (the TV watch of 2 Dec 2026, E). The stage's own time of day stays for lines about the road."""
        t = self.today()
        text = '\n'.join(_said(x) for x in s['lines'])
        for m in WEEKDAY_WORD.finditer(text):
            if WEEKDAYS.index((m.group(1) or m.group(0)).lower()) != t.tm_wday:
                return True
        if HALLOWEEN_WORD.search(text) and season_of(t) != 'halloween':
            return True
        if MORNING_WORD.search(text) and not 4 <= t.tm_hour < 12:
            return True
        return False

    def heard_scene(self, sc):
        """That chat heard before (by anyone on this PC, any day): its running joke may come back."""
        s = self.bank.scenes.get(sc) if self.bank is not None and sc else None
        return bool(s and s['lines'] and self.history is not None and s['lines'][0]['id'] in self.history.when)

    def _heard_at(self, sc):
        """When that chat's first line was last heard (epoch s), or 0."""
        s = self.bank.scenes.get(sc) if self.bank is not None and sc else None
        if not (s and s['lines'] and self.history is not None):
            return 0.0
        return self.history.when.get(s['lines'][0]['id'], 0.0)

    def _chat(self, view, now):
        """Now and then, a chat of the two that fits the moment (a scene). -> started."""
        chance, gap = BANTER.get(self.banter, BANTER['rare'])
        if not view.get('car'):
            # (the studio's pages between cars: each page called, so chats further apart there and never just as a
            # page comes up; with chats every half minute the pages went unsaid, 1 Dec 2026)
            gap *= STUDIO_CHAT_GAP_X
            if now - getattr(self, '_page_at', -1e9) < STUDIO_PAGE_QUIET_S:
                return False
        if self.bank is None or not getattr(self.bank, 'scenes', None) or now - self.last_scene < gap or \
                self.rnd.random() >= chance:
            return False
        ctx = self.when(view, now)
        known = {k for k, v in self.vals.items() if v is not None}
        fit = [s for s in self.bank.scenes.values() if s['when'] in ctx and s['lines'] and
               (not s.get('after') or self.heard_scene(s['after'])) and
               all(slots_of(x) <= known for x in s['lines']) and      # (a chat saying a time: only with it known)
               not (self.replay and any(LIVE_WORD.search(_said(x)) for x in s['lines'])) and
               not (getattr(self, 'ranked_on', False) and any(DAILY_WORD.search(_said(x)) for x in s['lines'])) and
               not self._wrong_day(s)]
        if not fit:
            return False
        own = [s for s in fit if s['when'] != 'any']     # (one made for this moment, more often than not)
        # (a running joke, not heard yet, its first part a while ago: "Is my mistakes list getting longer?" came straight
        # after the list was first told, in game 1 Dec 2026)
        back = [s for s in fit if s.get('after') and not self.heard_scene(s['id']) and
                time.time() - self._heard_at(s['after']) >= CALLBACK_AFTER_S]
        # Jimmie at the roadside, now and then (the user, 1 Dec 2026: "sometimes you can call Jimmie to give a report"):
        # his chats are few among hundreds, so a share of their own; the ones made for this moment first
        jim = [s for s in fit if any(x.get('v') == 'reporter' for x in s['lines'])]
        if jim and self.rnd.random() < JIMMIE_P:
            jim_own = [s for s in jim if s['when'] != 'any']
            pool = jim_own if jim_own and self.rnd.random() < 0.6 else jim
        else:
            fit = [s for s in fit if s not in jim] or fit
            own = [s for s in own if s not in jim]
            pool = back if back and self.rnd.random() < CALLBACK_P else own if own and self.rnd.random() < 0.6 else fit
        first = pick([s['lines'][0] for s in pool], self.history, self.rnd)
        s = self.bank.scenes[first['sc']]
        self.last_scene = now
        self.push('scene', now, exp=8.0, line=s['lines'][0], rest=s['lines'][1:])
        return True

    def _carx_ok(self, ev, now):
        """A car's own story in a quiet moment: not within CARX_GAP_S of the last, and only while one of its lines
        hasn't been heard in CARX_FRESH_S. A daily's drivers all drive the same car: its few stories came round every
        10-15 minutes (30 Nov 2026 live: the S4's "spaceframe chassis" at 16:18 and 16:29)."""
        if now - getattr(self, '_carx_at', -1e9) < CARX_GAP_S:
            return False
        lines = self.bank.by_event.get(ev) if self.bank is not None else None
        if not lines:
            return False
        when = self.history.when if self.history is not None else {}
        wall = time.time()
        return any(wall - when.get(x['id'], 0.0) >= CARX_FRESH_S for x in lines)


def _resume_voice(bank, lines):
    """Who says "as I was saying" going back to a cut chat: whoever speaks next in it if they had spoken in it already,
    else whoever spoke last before the cut (Jimmie's "As I was saying" before he had said a word: Ava had asked him a
    question from the Twitch chat, TV 3 Dec 2026)."""
    nxt = lines[0].get('v') or 'lead'
    s = bank.scenes.get(lines[0].get('sc')) if bank is not None and getattr(bank, 'scenes', None) else None
    ids = [x.get('id') for x in (s or {}).get('lines') or ()]
    if lines[0].get('id') not in ids:
        return nxt
    before = s['lines'][:ids.index(lines[0].get('id'))]
    if not before or any((x.get('v') or 'lead') == nxt for x in before):
        return nxt
    return before[-1].get('v') or 'lead'


def _held_at_first(d, now):
    """A car just joined, its playback's clock still before the first sample that came (livelink's broadcast delay
    behind, with nothing older to play): drawn standing on that sample meanwhile. Not a REPLAY's (no trace)."""
    tr = getattr(d, 'trace', None)
    first = tr.ms[0] if tr is not None and getattr(tr, 'ms', None) else None
    if first is None or not hasattr(d, 'play_clock'):
        return False
    try:
        c = d.play_clock(now)
    except Exception:
        return False
    return c is not None and c < first


def _is_sub(w, d):
    """The driver a Twitch subscriber of ACR DAILY now (ig_watch.who_facts: their look)."""
    try:
        from .ig_watch import who_facts
        return bool(who_facts(w, getattr(d, 'name', ''), getattr(d, 'sid', None))['sub'])
    except Exception:
        return False


def view_of(w, now):
    """What WATCH shows this tick, for Booth.look: {'tv', 'ch', 'move', 'studio', 'shot', 'car': snapshot or None}."""
    from . import ig_tv, watch as watch_mod
    a = w.app
    fol = w.followed()
    view = {'tv': bool(getattr(w, 'tv', False)), 'ch': w.ch(), 'shot': getattr(w, 'shot', None), 'car': None,
            'move': None, 'studio': None, 'leader': None}
    board = [e for e in ((w.held() or {}).get('board') or {}).get('entries') or () if e.get('totalMs') is not None]
    if board:                                            # (the day's #1: the studio names them)
        top = min(board, key=lambda e: e['totalMs'])
        view['leader'] = {'sid': str(top.get('steamId') or ''), 'name': top.get('name') or '', 'ms': top['totalMs']}
    from . import ig_rtv
    mv = (ig_tv.notice(a) or ig_rtv.notice(a)) if view['tv'] else None
    if mv:
        view['move'] = mv.get('to')
        view['move_quiet'] = bool(mv.get('quiet'))      # (the same daily set up again, a new day's stage: not said)
    rk = (w.held() or {}).get('ranked') if w.kind == 'event' else None
    if rk and ig_rtv.on(a):            # (RANKED TV: the session, for the booth's ranked lines: Booth._ranked)
        t = ig_rtv.state(a)
        v = ig_rtv.view(a, t.get('key'))
        ld = ig_rtv.leader(v)
        view['ranked'] = dict(rk, key=t.get('key'), entrants=v.get('entrants') or len(v.get('standings') or ()),
                              over=bool(t.get('over')),
                              stage=int(w.slot), leader={'sid': str(ld.get('steamId') or ''), 'name': ld.get('name') or ''}
                              if ld else None)
    if fol is None:
        page = (w.__dict__.get('_studio_now') or (None, None))[0]
        view['studio'] = page if page in ('top', 'lines', 'sectors', 'stage', 'entry', 'session') else None
        view['cast'] = list(w.__dict__.get('_studio_cast') or ()) if view['studio'] else []
        return view
    at = w.where(fol, now) or {}
    j = w.judge()
    length = j.route.length if j is not None and getattr(j, 'route', None) else 0.0
    dash = fol.dash_at(now) if hasattr(fol, 'dash_at') else None
    m = fol.motion(now) if hasattr(fol, 'motion') else None
    name = (fol.name or '').strip().lower()
    sid = str(getattr(fol, 'sid', '') or '')
    times = []
    for e in (w.held().get('board') or {}).get('entries') or ():
        if e.get('totalMs') is None:
            continue
        if (sid and str(e.get('steamId') or '') == sid) or (name and (e.get('name') or '').strip().lower() == name):
            continue                                     # (their own time, once it is on the board: not against itself)
        times.append(e['totalMs'])
    view['car'] = {
        'id': fol.id, 'ids': [d.id for d in w.drivers()], 'pre': watch_mod.before_start(fol),
        'sid': sid, 'name': fol.name or '', 'car': getattr(fol, 'car', '') or '',
        'standing': bool(getattr(fol, 'standing', False)) and not watch_mod.before_start(fol),
        'progress': at.get('progress'), 'ms': at.get('ms'), 'gap': at.get('gap'), 'length': length,
        'fin_ms': getattr(fol, 'fin_ms', None), 'times': times,
        'kmh': dash.get('kmh') if dash else None, 'dash_real': bool(dash) and not dash.get('guess'),
        'pose': m[0] if m else None, 'vy': m[1][1] if m else None,
        'held': _held_at_first(fol, now),
        'splits': w.splits_of(fol, now), 'place_of': w.running_place,
        'sub': _is_sub(w, fol),
    }
    # the others on the stage now, for a battle on the clock (Booth._battle): their gap to the day's #1 where they are
    rivals = []
    for d in w.drivers():
        if d is fol or watch_mod.before_start(d) or getattr(d, 'fin_ms', None) or getattr(d, 'standing', False):
            continue
        da = w.where(d, now) or {}
        if da.get('gap') is not None and 0.05 < (da.get('progress') or 0) < 0.98:
            rivals.append({'id': d.id, 'name': d.name or '', 'sid': str(getattr(d, 'sid', '') or ''),
                           'gap': da['gap'], 'progress': da['progress']})
    view['car']['rivals'] = rivals
    return view


# ---------------------------------------------------------------------- the app's one booth
_booth = None


def app_lang():
    try:
        from . import i18n
        return i18n.lang()
    except Exception:
        return 'en'


def wanted_lang(s=None):
    """The language the player wants the booth in: the one picked in SETTINGS, else ('auto') the app's."""
    code = opts(s)['lang'] if s is not None else 'auto'
    return app_lang() if code == 'auto' else code


def lang_of_app(s=None):
    """The commentary's language: the one picked in SETTINGS (s: the app's settings), else the app's own, when it is on
    this PC (shipped in commentary/<lang>/, or its pack downloaded in SETTINGS: packs), else English (when that one is
    here; else the booth has nothing to say). Nothing is ever downloaded from here (the user, 5 Dec 2026: "It cant just
    download on the spot. Maybe in settings a player can choose commentary and decide if they need to download or
    uninstall")."""
    code = wanted_lang(s)
    if bank_folder(code) is not None:
        return code
    return 'en'


# ---------------------------------------------------------------------- the languages, downloaded in SETTINGS
# A language's recorded folder is ~90 MB (English, re-recorded on S0 with every player's name, ~700 MB); none ships in
# the app. Each is a pack (tools/commentary/pack.py) attached to the GitHub release PACK_TAG, listed with its version,
# size and SHA-256 in commentary/packs.json (shipped). The player downloads (and uninstalls) each in SETTINGS >
# Commentary: checked, unpacked into the settings folder (commentary/<lang>/, its version in VERSION). A newer app's
# packs.json naming a newer pack: the one here is still used, UPDATE offered.
PACK_TAG = 'commentary-packs'    # (a pre-release, so GitHub never shows it as the latest app release; the updater only
                                  # reads v<four-part> tags)
PACK_URL = 'https://github.com/khanhonthetrack/acr-daily/releases/download/%s/' % PACK_TAG
SWAP_TRIES = 20                   # an update / uninstall: the folder in use (a clip playing) tried again, this many times
SWAP_WAIT_S = 0.25


def pack_root():
    from . import dlfolder
    return dlfolder.path('commentary')


def pack_version(code):
    """The version of the language's pack on this PC (None: not downloaded)."""
    got = os.path.join(pack_root(), code)
    if not os.path.exists(os.path.join(got, 'bank.json')):
        return None
    try:
        with open(os.path.join(got, 'VERSION'), encoding='utf-8') as f:
            return f.read().strip() or None
    except OSError:
        return None


def bank_folder(code):
    """Where a language's recorded lines are: shipped with the app, or its pack downloaded (an older one too: UPDATE is
    the player's to press); else None (and None while its folder is being replaced or removed)."""
    shipped = os.path.join(DIR, code)
    if os.path.exists(os.path.join(shipped, 'bank.json')):
        return shipped
    if packs.swapping(code) or pack_version(code) is None:
        return None
    return os.path.join(pack_root(), code)


class Cancelled(Exception):
    pass


class Packs:
    """Each language's pack: downloaded, updated, uninstalled only by the player's buttons in SETTINGS.
    jobs: {code: {'state': 'downloading' | 'failed' | 'removing', 'progress', 'error', 'cancel'}}."""

    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}
        self._manifest = None

    def manifest(self):
        if self._manifest is None:
            try:
                with open(os.path.join(DIR, 'packs.json'), encoding='utf-8') as f:
                    m = json.load(f)
                self._manifest = m if isinstance(m, dict) else {}
            except (OSError, ValueError):
                self._manifest = {}
        return self._manifest

    def swapping(self, code):
        with self.lock:
            return bool((self.jobs.get(code) or {}).get('swap'))

    def state(self, code):
        """'shipped', 'ready' (downloaded, the newest), 'update' (downloaded, a newer one out), 'missing', or a job's
        'downloading' / 'failed' / 'removing' (+ progress, error)."""
        with self.lock:
            job = dict(self.jobs.get(code) or {})
        if job.get('state') in ('downloading', 'removing'):
            return job
        if os.path.exists(os.path.join(DIR, code, 'bank.json')):
            return {'state': 'shipped'}
        have, want = pack_version(code), (self.manifest().get(code) or {}).get('version')
        if have is not None:
            return {'state': 'ready' if not want or have == want else 'update'}
        if job.get('state') == 'failed':
            return job
        return {'state': 'missing'}

    def download(self, code):
        """DOWNLOAD / UPDATE: fetch that language's pack in the background (unless on its way already)."""
        entry = self.manifest().get(code)
        if not entry or self.state(code)['state'] in ('downloading', 'removing', 'shipped', 'ready'):
            return False
        with self.lock:
            self.jobs[code] = {'state': 'downloading', 'progress': 0.0, 'error': None, 'cancel': False}
        threading.Thread(target=self._fetch, args=(code, entry), daemon=True, name='commentary-pack').start()
        return True

    def cancel(self, code):
        with self.lock:
            job = self.jobs.get(code)
            if job and job.get('state') == 'downloading':
                job['cancel'] = True

    def uninstall(self, code):
        """UNINSTALL: the pack's folder removed (the booth lets go of it first). In the background."""
        if self.state(code)['state'] not in ('ready', 'update', 'failed'):
            return False
        with self.lock:
            self.jobs[code] = {'state': 'removing', 'swap': True}
        threading.Thread(target=self._remove, args=(code,), daemon=True, name='commentary-pack').start()
        return True

    def _set(self, code, **k):
        with self.lock:
            self.jobs.setdefault(code, {}).update(k)

    def _cancelled(self, code):
        with self.lock:
            return bool((self.jobs.get(code) or {}).get('cancel'))

    def _fetch(self, code, entry):
        try:
            fetch_pack(code, entry, progress=lambda p: self._set(code, progress=p),
                       unpacking=lambda p: self._set(code, progress=p, step='unpack'),
                       cancel=lambda: self._cancelled(code), swap=lambda on: self._swap(code, on))
            with self.lock:
                self.jobs.pop(code, None)
        except Cancelled:
            with self.lock:
                self.jobs.pop(code, None)
        except Exception as e:                          # (no internet, a bad download: said; DOWNLOAD again)
            self._set(code, state='failed', error=str(e) or e.__class__.__name__, swap=False)

    def _swap(self, code, on):
        """Around replacing the folder: the booth lets go of it (bank_folder says None meanwhile)."""
        self._set(code, swap=on)
        if on:
            release(code)

    def _remove(self, code):
        import shutil
        release(code)
        dst = os.path.join(pack_root(), code)
        for _i in range(SWAP_TRIES):
            shutil.rmtree(dst, ignore_errors=True)
            if not os.path.exists(dst):
                break
            time.sleep(SWAP_WAIT_S)                      # (a clip still open: the player closes it in a moment)
        with self.lock:
            if os.path.exists(dst):
                self.jobs[code] = {'state': 'failed', 'error': 'files in use: try again'}
            else:
                self.jobs.pop(code, None)


def release(code):
    """The booth stops and lets go of that language's files (an update or uninstall is about to replace them)."""
    b = _booth
    if b is not None and b.bank is not None and b.bank.lang == code:
        try:
            b.stop()
        except Exception:
            pass
        b.bank = Bank(code, folder=os.path.join(pack_root(), '.none'))   # (empty: booth() takes the new one later)
        b.bank.history = b.history
        time.sleep(SWAP_WAIT_S)                          # (the player's thread closes the clip it had open)


def fetch_pack(code, entry, progress=None, url=None, opener=None, cancel=None, swap=None, unpacking=None):
    """Download a pack, check its size and SHA-256 against packs.json, unpack it (only plain relative paths) into
    <downloads>/commentary/<code>, replacing what was there (swap(True) first, swap(False) after: the booth lets go of
    it). unpacking(0..1): its files being unpacked, after the download. cancel(): True stops it (raises Cancelled). Raises on any problem (nothing half-installed is used: VERSION is
    written last)."""
    import hashlib
    import shutil
    import urllib.request
    import zipfile
    from . import USER_AGENT
    root = pack_root()
    os.makedirs(root, exist_ok=True)
    part = os.path.join(root, '%s.zip.part' % code)
    url = url or PACK_URL + entry['file']
    opener = opener or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': USER_AGENT}),
                                                         timeout=60))
    h, done = hashlib.sha256(), 0
    tmp = os.path.join(root, code + '.new')
    try:
        with opener(url) as r, open(part, 'wb') as f:
            while True:
                if cancel and cancel():
                    raise Cancelled()
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if done > entry['size']:
                    raise ValueError('the download is bigger than expected')
                if progress:
                    progress(done / float(entry['size']))
        if done != entry['size'] or h.hexdigest() != entry['sha256']:
            raise ValueError('the download is damaged (checksum mismatch)')
        dst = os.path.join(root, code)
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(part) as z:
            for info in z.infolist():
                name = info.filename
                if name.startswith(('/', '\\')) or '..' in name.replace('\\', '/').split('/') or ':' in name:
                    raise ValueError('a file in the pack has an unsafe name')
            infos = z.infolist()
            for i, info in enumerate(infos):
                if i % 64 == 0:
                    if cancel and cancel():
                        raise Cancelled()
                    if unpacking:
                        unpacking(i / max(1, len(infos)))
                z.extract(info, tmp)
        if not os.path.exists(os.path.join(tmp, 'bank.json')):
            raise ValueError('the pack has no bank.json')
        with open(os.path.join(tmp, 'VERSION'), 'w', encoding='utf-8') as f:
            f.write(entry['version'])
        if swap:
            swap(True)
        try:
            for _i in range(SWAP_TRIES):
                shutil.rmtree(dst, ignore_errors=True)
                if not os.path.exists(dst):
                    break
                time.sleep(SWAP_WAIT_S)
            os.replace(tmp, dst)
        finally:
            if swap:
                swap(False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            os.remove(part)
        except OSError:
            pass


packs = Packs()


def pack_note(s=None):
    """For SETTINGS > Commentary: what TV's booth speaks now (s: the app's settings), said plainly."""
    from .i18n import _
    want, code = wanted_lang(s), lang_of_app(s)
    if bank_folder(code) is None:
        return _('No commentary on this PC yet: download a language below.')
    if code != want and want in LANG_NAMES:
        return _('%s is not downloaded: %s meanwhile.') % (LANG_NAMES[want].title(), LANG_NAMES[code].title())
    return None


def booth(a=None):
    global _booth
    code = lang_of_app(getattr(a, 's', None) if a is not None else None)
    if _booth is not None and _booth.bank is not None and not _booth.speaking() and (
            _booth.bank.lang != code or (not _booth.bank and bank_folder(code) is not None)):
        # (the app's language changed: the other pair in the booth; or its pack just arrived: its lines now)
        _booth.stop()
        _booth.bank = Bank(code)
        _booth.bank.history = _booth.history
        _booth.reset(None)
    if _booth is None:
        from . import settings
        _booth = Booth(Bank(code), Player(), History(os.path.join(settings.DIR, 'commentary-heard.json')))
    return _booth


def tick(ig, now=None):
    """Every step of the in-game pages: WATCH on a stage -> the booth looks and talks; else quiet."""
    a = ig.app
    now = time.monotonic() if now is None else now
    w = getattr(a, 'watch', None)
    o = opts(getattr(a, 's', {}))
    b = _booth
    # (only on TV: the dailies' (ig_tv) and a ranked session's (ig_rtv); the user, 1 Dec 2026, "commentary is only in tv
    # mode for dailies and in ranked events": not a WATCH of one driver, a time trial, a replay, a league's stage)
    on = (o['on'] and w is not None and w.on and tv_on(a, w) and not w.copilot() and not ig._in_menus() and
          _stage_up(a))
    from .tvshow import show
    if not on:
        watching = o['on'] and w is not None and w.on and tv_on(a, w) and not w.copilot() and not ig._in_menus()
        if watching:                                     # (WATCH on, its stage not up yet: the stand-by card)
            show.tick(a, (w.kind, w.slot, getattr(w, 'since', None)), False, b, o['music'], False, now)
        elif b is None or b.session != 'signoff':
            show.tick(a, None, False, b, o['music'], False, now)
        if b is not None and b.session == 'signoff':     # (their goodbye, and hers, to its end)
            b.step(now, o['volume'])
            if b.pending or b.speaking(now):
                return
            b.reset(None)
        # WATCH left (not the game's menus over it) after a while: "That's all from us for now..." (not TV moving to
        # the other daily, WATCH off while the game sets its stage up: "Egyelőre ennyi a fülkéből" between "Irány a
        # másik daily" and the other stage, the Hungarian TV watch of 5 Dec 2026)
        from . import ig_tv
        if b is not None and b.session is not None and b.session != 'signoff' and o['on'] and \
                (w is None or not w.on) and not ig_tv.on(a) and \
                now - b.started >= SIGNOFF_AFTER_S and b.bank and b.bank.has('signoff'):
            b.stop()
            b.reset('signoff')
            b.push('signoff', now, exp=3.0)
            b.step(now, o['volume'])
            if o['music']:                               # (the closing music under their goodbye)
                show.music.play('outro', 30, fade_s=1.0)
            return
        if b is not None and (b.session is not None or b.speaking(now)):
            b.stop()
            b.reset(None)
            if b.history is not None:
                b.history.save(force=True)
        return
    b = booth(a)
    if not b.bank:
        return
    try:                                                 # (the drivers' facts: the world ranking, now and then)
        facts.ensure(a.api.base)
    except Exception:
        pass
    session = (w.kind, w.slot, getattr(w, 'since', None))
    if session != b.session:
        fresh = b.session in (None, 'signoff')           # (TV's move to the other daily: still the same watching)
        started = b.started
        b.stop()
        b.reset(session)
        from .tvshow import director                     # (another stage: its own replays; the runs seen kept while
        director.stop(w)                                 # TV is on, by stage: back on one, its replays again, the
        if not getattr(w, 'tv', False):                  # user, 3 Dec 2026; ig_tv's start / stop forget them)
            director.forget()
        b.started = now if fresh else started
        # (WATCH given back its car too: the commentary's language changed during a TV replay, the clip dropped and
        # WATCH left on its car, paused at its end, for 20 minutes: the Spanish TV watch of 5 Dec 2026)
    b.banter = o['banter']
    r = getattr(w, 'replay', None)
    view = view_of(w, now)
    # the show: nothing said while the stage loads, nor over the titles (tvshow.py); a REPLAY opened is its own
    show.tick(a, session, True, b, o['music'] and r is None, view.get('car') is None, now)
    if show.quiet() and r is None:
        if b.speaking(now) or b.pending:
            b.stop()
        return
    if view.get('move') is not None and r is None:
        # (TV moving to the other daily: "We're moving" once, then nothing till the other stage is up; no chat, no
        # studio's page, no replay, no reporter: the user, 3 Dec 2026, "When its moving, say "we're moving" and stay
        # silent. Dont talk")
        if b.speaking(now) and (b.now_line or {}).get('voice') == 'radio':
            # (a driver's team radio playing: to its end, then "we're moving"; the move cut it off or talked over it,
            # "Nobody here. Off to the other stage we go." 7 s into a message, the TV watch of 2 Dec 2026, C2)
            b.pending = [p for p in b.pending if p['event'] == 'tv_move']
            return
        if view.get('move_quiet'):                 # (the same daily set up again: silent)
            b.move_to = view['move']
            b.pending = []
            return
        if move_key(view['move']) != move_key(b.move_to):
            b.move_to = view['move']
            b.pending = []
            b.push('tv_move', now)
        else:
            b.pending = [p for p in b.pending if p['event'] == 'tv_move']
        b.step(now, o['volume'])
        b.pending = [p for p in b.pending if p['event'] == 'tv_move']   # (nor what follows it: Ava's answer)
        return
    from .tvshow import director
    if getattr(w, 'tv', False):                          # (TV's replays: a moment again, slowed down; a run looked back at)
        director.tick(w, b, now)
        r = getattr(w, 'replay', None)
        from .tvshow import reporter                     # (the reporter on the stage; the drivers' poll)
        reporter.tick(a, w, b, now)
    clip = getattr(director, 'clip', None) if getattr(w, 'tv', False) else None
    if r is not None and getattr(r, 'tv_clip', False) and (clip is None or clip.driver is not r):
        w.replay = None                                  # (a TV replay's car nobody plays any more: back to live)
        w.target = None
        r = None
    if (r is not None and getattr(r, 'tv_clip', False)) or (clip is not None and r is None and not clip.cut_back):
        # (a TV replay on: its own lines, said as it plays; also from its start to its cut, the wipe in: the studio's
        # page was called in that moment and said over the replay, the TV watch of 3 Dec 2026)
        b.replay = True
        b._clip_on = True
        b._clip_name = (clip.name if clip is not None else getattr(r, 'name', '')) or ''
        b.step(now, o['volume'])
        return
    if getattr(b, '_clip_on', False):                    # (back from TV's replay, ended inside director.tick above: the
        b._clip_on = False                               # view taken before it still showed the clip's car, whose
        view = view_of(w, now)                           # going was called "we've lost that car"; in game, 1 Dec 2026.
        for c in b.spotter.cars.values():                # The live car's motion starts afresh (a jump back to now is not
            c['hist'].clear()                            # a crash); what was told stays told: no second "final km")
            c['stop'] = None
            for k in ('gaps', 'kmh', 'vy'):
                c[k].clear()
        b.pending = [p for p in b.pending if p['event'] not in ('retired', 'switch_car')]
        b._clip_over_at = now                            # (the live car seen again soon after: not "another car", look)
        # ("Over to Kalle now."; not after a replay of Kalle's own car: "Pasamos a Ochi344" back on Ochi344, the Spanish
        # TV watch of 5 Dec 2026)
        if view.get('car') and (view['car'].get('name') or '') != getattr(b, '_clip_name', '') and \
                b.rnd.random() < NAME_AFTER_REPLAY_P:
            b._say_name(view['car'], 'join', now, prio=4, gap=30.0)
    b.replay = r is not None
    if r is not None and not _replay_plays(b, r, now):
        return
    if DEBUG_LOG and now - getattr(b, '_dbg_at', -1e9) >= 5.0:
        b._dbg_at = now
        c = view.get('car') or {}
        debug_log('  . %s car=%s %s prog=%s kmh=%s ms=%s fin=%s standing=%s pending=%s' % (
            show.phase, c.get('id'), (c.get('name') or '')[:16], _r(c.get('progress'), 3), _r(c.get('kmh'), 0),
            c.get('ms'), c.get('fin_ms'), c.get('standing'), [p['event'] for p in b.pending][:4]))
    b.look(view, now)
    b.step(now, o['volume'])
    if b.history is not None:
        b.history.save()


def _replay_plays(b, r, now):
    """A REPLAY watched (replayplay.ReplayDriver): the booth talks only while it plays at its own speed. Paused, faster or
    slower: quiet, the line cut. Moved on or back (a jump, a seek, the end and again): the spotter starts afresh, so a
    jump of the car is not called a reset or a crash. -> True while it plays."""
    c = r.clock(now)
    playing = not getattr(r, 'waiting', False) and not r.paused and r.rate == 1.0
    last, b._replay_at = getattr(b, '_replay_at', None), (c, now) if playing else None
    moved = last is None or abs((c - last[0]) - (now - last[1]) * 1000.0) > REPLAY_JUMP_MS
    # (played to its end, it holds there, paused, on the finish line: the finish called and the word after it, a while)
    at_end = r.paused and not getattr(r, 'waiting', False) and r.rate == 1.0 and c >= getattr(r, 'last', float('inf'))
    if at_end:
        if getattr(b, '_replay_end', None) is None:     # (got there playing; one opened at its end: not)
            b._replay_end = now if last is not None else -1e9
        if now - b._replay_end < REPLAY_END_S:
            b._replay_at = (c, now)
            return True
    else:
        b._replay_end = None
    if not playing:
        if b.speaking(now) or b.pending:
            b.stop()
        return False
    if moved and b.welcomed:
        b.spotter = Spotter()
        b.pending = []
    return True


def tv_on(a, w):
    """WATCH as TV: the dailies' (a daily, TV on) or a ranked session's (an event, RANKED TV on)."""
    if not getattr(w, 'tv', False):
        return False
    if w.kind == 'daily':
        return True
    if w.kind == 'event':
        from . import ig_rtv
        return ig_rtv.on(a)
    return False


def _stage_up(a):
    """A stage loaded in the game: the mod says so (its mode, not the menus). Not the telemetry alone: watching, your
    own car stands parked and the game's telemetry goes still, read as no stage (found in the game, 30 Nov 2026: TV on
    Sweden with three drivers on it, and not a word)."""
    try:
        if a._on_stage():
            return True
    except Exception:
        pass
    try:
        p = a._pulse()
        return bool(p.alive()) and getattr(p, '_mode', None) not in (None, 'none')
    except Exception:
        return False


def studio_talk(now=None):
    """The booth still talking the studio's page through: ig_watch keeps it up."""
    return _booth is not None and _booth.session is not None and bool(_booth.studio_talk(now))


def talking(now=None):
    """A commentator saying something about the car on screen: WATCH holds its AUTO cut meanwhile."""
    return _booth is not None and _booth.session is not None and _booth.talking(now)


def caption(a, now=None):
    """The line being said, for the broadcast's caption (SETTINGS > Commentary > subtitles), or None."""
    if _booth is None or _booth.session is None or not opts(getattr(a, 's', {}))['text']:
        return None
    return _booth.caption(now)
