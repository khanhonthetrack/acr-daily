# Story mode: DON'T STOP

**This page gives the whole plot away. Play it first.**

A thriller for adults in seven chapters and fourteen stages, about ninety minutes, played in the game (ACR DAILY > STORY). Nothing in it counts for the dailies, RANKED, credits or the rating. English only for now; subtitles only until the voices are recorded (`docs/story-lines.md`).

## What it is about

Bystanders. A man waves from a balcony, a car stands with its hazard lights on, somebody bangs on a door, a woman calls on an open radio channel. Everybody sees. Everybody is sure somebody else has it in hand. *Keep going. Somebody else will stop.*

## Who is who

| | |
|---|---|
| **Daniel Kerr**, 34 | You. He tells the story, and leaves things out. Son of a famous driver. |
| **Gareth Pryce**, 55 | Your co-driver for three years. Warm, funny, sings, and since Monte Carlo not sleeping. |
| **Signe Falk**, 32 | You have been together for five years. She reads the notes for your rival, Mikko Aaltola. |
| **Ava**, 32 | The TV commentator. Your affair since December. |
| **Helen Marsh**, 54 | She runs the Welsh rally. In 1993 she was the girl who typed one page. |
| **Mikko Aaltola**, 38 | The quickest man here. |
| **DI Vaughan** | Asks short questions. |
| Roland Brandt, Lasse Ek, Dr Amory | The team manager, a driver and the doctor of 1993. |

## 21 November 1993

Rally of Wales, the last stage, a storm. Owen Pryce, 26, leaves the road at Cwmbiga where *left four tightens three over crest*. His brother and co-driver, Gareth, 22, stands on the crest with the red SOS board. Forty-one cars go past. The first is Alastair Kerr, Daniel's father: "Keep going. Somebody else will stop." Owen dies at ten to five in the morning. By lunchtime there is a statement, dictated by Brandt, typed by Helen, witnessed by Amory, signed by every crew: *no board was shown*.

Owen's girlfriend was pregnant. Gareth brought the girl up. She talks for a living.

## What happens

1. **WAVING** (Monte Carlo). After the first stage the whole rally is in the street under the hotel. Roland Brandt waves from his balcony in shirt sleeves, at fourteen below, and everybody waves back. He is locked out there. At ten to five Daniel is behind the same hotel with Ava when a window breaks: "Somebody else will sort it out." In the morning Gareth's hand is hurt: "I caught it in a door." Daniel has his father's copy of the statement, and has never told Gareth.
2. **SOMEBODY WILL STOP** (Sweden). Lasse Ek wants to tell Daniel something, after the stage. Then his car stands beside the road with its hazard lights on. *The first person who can be saved.* Signe asks what is wrong, and is told: after the stage.
3. **THE GOOD DAY** (Greece). Sun, shorts, a win in reach. In the night somebody bangs on a door for forty minutes; it is Dr Amory, in the hotel's sauna, with a chair wedged under the handle. Signe knows about Ava, and leaves.
4. **FLAT OVER CREST** (Wales). Signe needs a spare set of notes and Daniel gives her Gareth's. She has something to tell him about Ava: after the stage. The notes have been altered to *flat*. The intercom goes dead just as Gareth understands, and in the fog somebody stands on the crest with a board. It is Signe. Ten more cars go past her after Daniel.
5. **NO BOARD WAS SHOWN**. The stewards' form has one question: did you see an SOS board? YES or NO. Helen calls for help from the tent at post twelve, on the open channel. *The second.* Mikko hands over Signe's last page of notes. Gareth has known about the list since Sweden; there is a tape as well.
6. **1993**. You drive as Alastair, with Ron Tully reading. You go past Gareth. The interview that has been typed between the chapters turns out to be happening now, at a wreck, and the last question is who Owen Pryce was *to me*: the one asking is Ava.
7. **THE FORTY-SECOND CAR**. Gareth tells Daniel who she is, and that he let Roland die too. They mean to stop at the corner. On the way Daniel finally says all of it: he pulled the intercom's plug himself, "keep going" was his line, he had listened to the tape three years ago. Then the brakes are gone. Forty-one cars pass the wreck. The last car on the road, number 42, is **the player's**, under their own name, in fog, with nobody saying anything.
   - **You stop**: Daniel lives. Ava had one rule: if one person stops, they live. She holds the torch while they cut him out.
   - **You drive past**: he doesn't. Ava asks you, by your name, whether there was a board.

## The clues

- Ava's line on the start line is the same in Monte Carlo and in Greece: she recorded it. She was not in the box.
- "In his socks": she knows it about Roland. Nobody could have seen it from the street.
- Lasse's tablets: she fastens his scarf by his open car door, and they are gone from the door.
- She counts under her breath while somebody knocks: thirty-eight, thirty-nine, forty.
- *Cwtch*: her gran's word. Gareth uses it about his niece.
- Gareth's niece "talks for a living", and always wanted the same story.
- Signe's last page of notes is not notes for any road: its first letters read **AVA IS OWENS**.
- Ten to five: Owen's hour, the hour the window broke, the card on Helen's heater.
- What Daniel says of himself is not all true until chapter 7: whose line it was in Sweden, how the intercom broke, whether he knew the tape.
- The number in the interview goes up with every chapter: 3, 9, 15, 22, 30, 38, 39, 40. Those are cars going past while Daniel lies there.

## What the player does that matters

Nothing says so, but a car standing still for a moment by Lasse (chapter 2), by Signe (4), by Helen's tent (5) and by Gareth (7) has stopped to help. The end counts them. Time stood helping is given back, and the chapter's goal counts as reached. The form's answer is remembered. A missed goal or a stage left never blocks the story.

## The scares

- Never touch the car, its steering or its brakes.
- Never with a slow corner (under 45 m radius) in the next 90 m, and each has a second place, drawn anew every attempt: `client/tests/test_story.py` checks every one.
- The lines before one leave a silence.
- FULL; SOFT (figures beside the road, quieter sounds, half the dark); OFF (no apparitions, no stings; only the people the story needs).

## How it is made

| File | What |
|---|---|
| `client/acr_daily/storyscript.py` | Every word, every event with its place on the road |
| `client/acr_daily/story.py` | The save, the scenes, the stage being driven and its judge |
| `client/acr_daily/storybots.py` | The other 42 crews and their times |
| `client/acr_daily/ig_story.py` | The pages in the game, the subtitles over a stage |
| `client/acr_daily/storyworld.py`, `mod/.../story.lua` | Who stands on the road; the lights going out |
| `client/acr_daily/cinesets.py`, `mod/.../cine.lua` | The scenes played in the game's own engine: the sets, and what builds and films them |
| `client/acr_daily/storysound.py` | Music, effects, later the voices |
| `client/acr_daily/story/` | Routes, sounds, pictures, `CREDITS.txt` |
| `tools/story/` | What makes those: `routes.py`, `sounds.py`, `pictures.py`, `record.py` |

The save is `%APPDATA%\ACR Daily\story.json`. Delete it for a story never begun.

## Scenes in the game's own engine

Every scene is played live by the game: its own people, cars, buildings, trees and light, far over the menu's level, behind
a page that turns clear once the set stands. Nothing is modelled or rendered elsewhere. A place in the script, `pic('mc_street')`,
is the set of that name in `cinesets.py`: where everything stands, who does what, how it is lit, what the camera does.

- **The camera** cuts to whoever speaks (`by`: often two shots of them, close and past the other's shoulder, in turn) and to
  the next wide one (`wides`) for a voice over it all. `cut('roland')` is a shot of the set's own (`named`), kept for the next
  line. `cue('signe goes')` is one of the set's moves: people walk, act, come and go, cars drive past, shots change.
- **People** wear a body, a head and its hair (`LOOKS`), dyed with two colours (`COLS`; `HAIR` for the ones gone grey), and
  act one of the game's movements (`ACT`). The still copies its own crowd is made of stand with their arms out: only the
  `SK_` ones move.
- **The rally cars** are put together of the game's own panels, windows and wheels (`rally`), a crew sat in them. Not the
  game's whole car blueprint: that starts sounds and paints itself, and crashed a weak PC.
- **Light**: the set's lamps, in candelas, a `sun` in lux, and `glow`, the light of the set's own sky (`sky`: walls that
  shine with the engine's cloud picture in the colour of the hour). The level's sun, sky and fog are out meanwhile. A shot's
  `eye` is a small lamp by the camera, for the eyes.
- **Until a set stands**, and wherever it can't be built, the page shows its photograph, `story/pics/<set>.jpg`: the engine's own
  picture of the set's first shot, taken in the game and cut to the page's shape by `tools/story/pictures.py stills`.
- **Never keep a loaded asset** in the mod from one set to the next: the engine clears away what nobody uses, and using it
  then is a crash (`tests/test_mod_cine.lua` watches for it).

What happens while the car stands on a stage is told in the dark, in words: a set is only built in the menus.

## Recording the voices

1. `python tools/story/record.py --dry-run` says how much there is.
2. Set `AZURE_SPEECH_KEY` (and `AZURE_SPEECH_REGION` if it isn't `uksouth`) in the window it is run from.
3. `python tools/story/record.py --sample samples` puts three lines in each candidate voice; pick, and put the picks in `VOICES`.
4. `python tools/story/record.py` records what is missing. The app plays each line from then on.
