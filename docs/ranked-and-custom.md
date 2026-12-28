# Ranked, special events and custom events

Live rallies run the way real ones do: everyone registers, the start list comes out, and cars start one at a time.
They're under MULTIPLAYER in the game (its RANKED, CUSTOM and CODRIVER tabs). In the code they're *live rallies*
(`server/src/liverallies.js`, `client/acr_daily/liverally.py`, `ig_ranked.py`).

## Ranked

ACR Daily's own scheduled rallies, a session every hour. Four series take turns, so each comes round every four hours:

| Series | Cars |
|---|---|
| Rally2 | Polo GTI R5, i20 N Rally2, Fabia RS Rally2 |
| Rally4 Junior Cup | Peugeot 208 Rally4 |
| Group 4 Classics | Stratos HF, 131 Abarth, Quattro Gr4 (H1) |
| Sixties Heroes | Mini Cooper S, Fulvia HF, Giulia GTA Junior (H3) |

Each series spends a week in one country (Monday to Monday, UTC), and the four series are in four different countries
each week.

**How a session runs:**

1. **Registration** opens 30 minutes before the hour. Press REGISTER and pick a car of the series' class.
2. **At the hour** registration closes, three stages are drawn (within 30 km together, with their weather and time of
   day, so nobody can prepare them) and the start list comes out: best daily rating first, unrated drivers after them
   in the order they registered. Press DRIVE to get the game ready.
3. **Three minutes later** car 1's turn begins. A turn lasts 20 seconds. The game shows your place in the queue: red
   while you wait, green when it's your turn. The app beeps for the last five seconds.
4. After each stage there's a three-minute break, then you join the next stage's queue: first ready, first to go.
5. The session closes 1 hour 45 minutes after the hour. An entry that hasn't finished by then is a DNF.

**The start** is always the game's Complete start; ACR Daily sets it for you and puts your own setting back afterwards.
The car stands at the time control, some way before the line (200 m on Hafren North). Drive up to the start line before
your turn comes and stop there: the game waits for you. On green, press the throttle. The game counts five seconds down
and your clock starts. Don't wait for green at the time control, because the drive up takes longer than a turn. A
respawn on the way to the line costs the game's own time penalty (14 seconds when we tried it).

Starting on red counts, but the seconds you jumped are added to your stage time. A start up to 10 seconds after your
turn ends still counts in that turn, with the seconds late added. Miss your turn completely and you go to the back of
the queue; after three moves you're out. Restarting, retiring, changing settings, or driving one of the session's
stages before your own run on it is a DNF.

Ranked sessions aren't rated. Each one gets a results page (the RESULTS tab in the game, and the event's page on the
website), and `/ranked` on the website shows the next four sessions with how many have registered.

**On the stage:** ghost cars of the session's other drivers only, and a chat with them (press T, 200 characters a
line). WATCH LIVE on the RANKED page follows any stage of a session under way, with commentary (see
[watch.md](watch.md)).

## Special events

One-off ranked events with a date, a car and a logo of their own, outside the hourly grid. Registration opens days
ahead, and a special can pay credits or a shop item to every finisher. So far: the **Skoda Saturday Challenge**
(28 November 2026, four stages of Greece in the Fabia RS Rally2, 50 credits per finish) and the **Secret Santa
Event** (5 December 2026, two sessions, four stages of Sweden in a mystery car drawn at the start, a Santa badge for
every finisher). Each has a page at `/ranked/<key>`. Specials are defined in `SPECIALS` in `liverallies.js`, with their
logos in `client/acr_daily/series/`.

## World Rally Series '27

ACR DAILY's season championship for the World Rally Cars, one event a weekend in six ranked-style sessions. Its own
page: [wrs.md](wrs.md).

## Custom events

A live session anyone signed in can set up on the website (`/custom/new`), run exactly like a ranked one. The maker
chooses:

- the event: stages (up to 12, from one country or several), the car or classes, and the rules, with the same builder
  as rallies (see [competitions.md](competitions.md)), or from a spreadsheet;
- the session: when it starts (10 minutes to 60 days ahead), when registration opens, how many drivers (2 to 60), the
  interval between starts (up to 5 minutes), how long each driver has to start on their turn (10 to 120 seconds), the
  break between stages, when car 1 goes, and how long it runs (worked out from the stages if left empty);
- public, or private with a code to register;
- solo or **crews**, and a logo.

A maker can have three custom events coming at once. Drivers register in the app (MULTIPLAYER › CUSTOM) or on the
event's page (`/c/<id>`). WATCH TV follows every custom event under way; a private one is watched with its code.

**Crew events.** A driver and a co-driver sign up as a pair. The co-driver rides in the driver's car in the game and
reads the pace notes, or reads them from a phone page (`/n/<token>`, a private link shown as a QR code). The two hear
each other, and the game's own co-driver stays off on the event's stages. A driver without a co-driver drives alone.
Results list the co-driver beside the driver. More in [codriver.md](codriver.md).

**Championship rounds.** A championship's owner and admins can add a custom event as one of its rounds: it runs live
and the results count in the season.

Code: `server/src/customevents.js` (the event and its page), `customrules.js` (the session limits); the registration,
queues and standings are the ranked ones (`/api/liverallies/cu<id>/...`).
