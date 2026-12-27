# Story mode: DON'T STOP

**This page gives the whole plot away. Play it first.**

A thriller for adults in seven chapters and fourteen stages, about ninety minutes, played in the game (ACR DAILY > STORY). Nothing in it counts for the dailies, RANKED, credits or the rating. English only for now; subtitles only until the voices are recorded (`docs/story-lines.md`).

## What it is about

Bystanders. A man waves from a balcony, a car stands with its hazards on, a pipe knocks in the wall, a woman calls on an open radio channel. Everybody sees. Everybody is sure someone else has it in hand. *Don't stop. Someone else will.*

## Who is who

| | |
|---|---|
| **Daniel Kerr**, 34 | You. He tells the story, and leaves things out. Son of a famous driver. |
| **Gareth Pryce**, 55 | Your co-driver. Warm, funny, and since Monte Carlo not sleeping. |
| **Signe Falk**, 32 | You live together. She reads the notes for your rival, Mikko Aaltola. |
| **Ava**, 32 | The commentator. Your affair since December. |
| **Helen Marsh**, 54 | The rally director. In 1993, the girl from the radio who typed one page. |
| **Mikko Aaltola**, 38 | The quickest man here. |
| **DI Vaughan** | Lets people finish. |
| Roland Brandt, Lasse Ek, Dr Amory | The team manager, a driver and the doctor of 1993. |

## 21 November 1993

Rally of Wales, the last stage, a storm. Owen Pryce, 26, leaves the road at Cwmbiga where *left four tightens three over crest*. His brother and co-driver, Gareth, 22, stands on the crest with the red SOS board. Forty-one cars go past. The first is Alastair Kerr, Daniel's father: "Keep going. Someone else will stop." Owen dies at 04:50. By lunchtime there is a statement, dictated by Brandt, typed by Helen, witnessed by Amory, signed by every crew: *no board was shown*.

Owen's girlfriend was pregnant. Gareth brought the girl up. She talks for a living.

## What happens

1. **WAVING** (Monte Carlo). Brandt waves from a third-floor balcony, in a dress shirt, at fourteen below. Everyone waves back. He is locked out there. Somebody has put a ring that isn't Signe's size in Daniel's gloves. Gareth has a hurt hand: "a door that wouldn't open".
2. **SOMEONE WILL STOP** (Sweden). Lasse Ek's course car stands beside the road with its hazards on. *The first person who can be saved.*
3. **THE GOOD DAY** (Greece). Sun, shorts, a win in reach. Dr Amory knocks for forty minutes behind the door of a steam room. Signe knows about Ava.
4. **FLAT OVER CREST** (Wales). Daniel can't bear Gareth's silence any more and pulls his intercom plug. In the fog at Cwmbiga somebody stands on the crest with a board. It is Signe: Mikko's notes had been altered to *flat*. Daniel drives past her. The next car does not see her. "I was shouting the whole time," says Gareth.
5. **NO BOARD WAS SHOWN**. The stewards' form has one question: was a board shown? YES or NO. Helen calls for help from the marshals' tent at post twelve, on the open channel. *The second.* Gareth has known about the tape in Daniel's bag since Sweden: "a girl told me".
6. **1993**. You drive as Alastair, with Ron Tully reading. You go past Gareth. Alastair kept a tape of it all his life. The interview that has been typed between the chapters turns out to be happening now, at a wreck, and the last question calls Gareth's brother *your father*: the one asking is Ava.
7. **THE FORTY-SECOND CAR**. Daniel and Gareth leave the road where Owen did. The brakes are gone: Ava loosened a nut, and nine people walked round the puddle under the car. Forty-one cars pass. The last car on the road, number 42, is **the player's**, under their own name, in fog, with nobody saying anything.
   - **You stop**: Daniel lives. Ava had one rule: if one person stops, they live. She holds the torch while they cut him out.
   - **You drive past**: he dies at 04:50. Ava asks you, by your name, whether there was a board.

## The clues

- Ava's line on the start line is the same every time: she recorded it. She was not in the box.
- "In his socks": she knows it about Brandt before anyone has said it.
- She counts steps, and gets forty-one. There are thirty-eight.
- *Cwtch*: a word only people from mid Wales use. Gareth says it too.
- Gareth's niece "talks for a living".
- Signe's last page of notes is not notes for any road: its first letters read **AVA IS OWENS**.
- Ten to five: on the tape, on the heater's ribbon, on the clock.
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

A picture in the script can name a set: `pic('service_snow', set='c1_service')`. The set is built of the game's own pieces
and people, far over the menu's level, while the page still shows what comes before it. Once it stands the page turns clear
and the scene plays live behind the words; the camera cuts to whoever speaks (`by`), and to the next wide shot (`wides`) for
Daniel's voice over it. Until it stands, and wherever it can't be built, the page shows the picture.

So far one set is live: the service park in Monte Carlo (chapter 1, twice). The other scenes are pictures.

- **People** wear a body, a head and its hair (`LOOKS`), dyed with two colours (`COLS`), and act one of the game's
  movements (`ACT`). The still copies its own crowd is made of stand with their arms out: only the `SK_` ones move.
- **Light**: only the set's lamps, in candelas. The level's sun, sky and fog are out meanwhile. A shot's `eye` is a small lamp
  by the camera, for the eyes.
- **Never keep a loaded asset** in the mod from one set to the next: the engine clears away what nobody uses, and using it
  then is a crash (`tests/test_mod_cine.lua` watches for it).

## Recording the voices

1. `python tools/story/record.py --dry-run` says how much there is.
2. Set `AZURE_SPEECH_KEY` (and `AZURE_SPEECH_REGION` if it isn't `uksouth`) in the window it is run from.
3. `python tools/story/record.py --sample samples` puts three lines in each candidate voice; pick, and put the picks in `VOICES`.
4. `python tools/story/record.py` records what is missing. The app plays each line from then on.
