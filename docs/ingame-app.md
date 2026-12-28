# ACR DAILY in the game

Since version 0.2 the app lives inside Assetto Corsa Rally. The Windows app is only a small launcher; everything else
is drawn by the game itself through the ACR Daily mod. This page covers what's where, then how it's built.

## The launcher

The app's window: sign in with Steam, your name, flag, team and credits, PLAY (starts the game, or brings it to the
front), WHAT'S NEW, DOWNLOADS (the download manager: commentary languages, community tracks and cars, liveries and the licences' stages, done
one after another with how far each is, the game not needed: `downloads.py`; liveries picked by car. The in-game pages only
send there, GET IT IN THE APP (`InGameApp.downloads(tab)`), but for liveries and what DRIVE needs: a missing track it asked for
goes at once beside the line, `Downloads.beside`; FOLDERS › *Keep my downloads somewhere else* keeps them on another drive, what is there already moved along:
`dlfolder.py`), the version and an UPDATE button when there is one, and a thank-you bar for the people
who support ACR Daily on Buy Me a Coffee (`client/acr_daily/launcher.py`, `supporters.py`). The steps it shows are the
whole set-up: press PLAY, go to MULTIPLAYER in the game's main menu, press the ACR DAILY tile.

Signing in: SIGN IN WITH STEAM opens Steam's own page, in the Steam app or the browser. SIGN IN WITH YOUR PHONE shows a
QR code instead (see [Signing in with a phone](#signing-in-with-a-phone)).

The first time, the app installs UE4SS and the mod into the game's `acr\Binaries\Win64` folder. Windows won't replace a
DLL the game is using, so if the game was already running, the mod starts with the next launch.

## What's where

| Tab | What's in it |
|---|---|
| HOME | A photo tile for each part, with what's new or waiting for you. |
| EVENTS | DAILIES (SS1, SS2 and the CODRIVER daily, each a card with DRIVE and the times) and TIME TRIAL. |
| MULTIPLAYER | RANKED (the series, your session, the start list and queues, RESULTS, WATCH LIVE), CUSTOM, CODRIVER (casual lobbies) and PARTY (people taking turns on this PC: [party-mode.md](party-mode.md)). |
| ONLINE RALLIES | RALLIES (rallies and championship rounds in one list, with filters), 1V1 and CUPS. |
| CAREER | ROAD TO PRO (seasons, dealer, packs, auction house, garage) and LICENCES (75 tests). |
| SCHOOL | Sapporo Teine Rally School: START, WATCH and who is driving there now. |
| WATCH | LIVE, REPLAY and INTERVIEWS. |
| INBOX | Notices and messages. |
| PROFILE | Your profile, CALENDAR, ACHIEVEMENTS, SHOP and CUSTOMIZE. |
| SETTINGS | Everything the app has (below). |

Keyboard, wheel and pad all work: arrows (or the wheel's D-pad) move, Enter or Select presses, Esc or B goes back.
Esc on the top level (or BACK TO THE GAME) puts the game's own menu back.

**DRIVE** opens a set-up screen first: the stage's banner, the car (for a class, a choice of its cars with the game's
own pictures), tyres for events (each compound the rally takes, or AUTO), and the livery. START sends you to the
Service Park; you press START STAGE.

**SETTINGS** in the game: the in-game displays (show the timer, size, only on a stage, where it sits, a clock of our
own for a hidden game HUD, in replays and Photo Mode, the keys and wheel buttons for the comment card, ghost cars, the
ranked chat), the microphone, CODRIVER voice, commentary languages, replays, a motion rig, the streaming overlay,
language, account, the game save (restore the save from before the last DRIVE, send diagnostics) and About (how to
play, the website, Discord, what's new, photo credits).

A few things stay in the desktop window, because the game can't do them: signing in with Steam, picking a picture
file, and the folder pickers some community installs ask for. Signing in with a phone works in the game too.

## Signing in with a phone

Signed out, the launcher's sign-in screen and PROFILE in the game offer SIGN IN WITH YOUR PHONE. The app shows a QR code
with a four-digit check code and the time it has left (5 minutes). Scanned with the phone's camera, it opens
`acrdaily.com/q/<code>`: the driver signs in there with Steam if the phone isn't signed in yet, checks the four digits
match, and taps SIGN IN MY PC. Within a few seconds the app is signed in, as after Steam. There's no browser on the PC
and no need to leave a fullscreen game.

What makes it safe to show on a stream:
- The QR carries only the hash of a secret that never leaves the PC. The app picks up its session with the secret
  itself, so whoever scans the QR can sign *their own* account into the PC, but nobody can take an account from it.
- The PC gets a session of its own, never the phone's.
- A code works once, and the driver gets an inbox notice each time a PC is signed in this way.

The page says what approving does, shows the PC's country and how old the code is, and warns against confirming a
code somebody else sent.

Code: `client/acr_daily/qrsignin.py` (shared by `signinui.py` and `ig_profile.py`, QR made by `qrcode_min.py`) and
`server/src/qrlogin.js`. Opening a code writes nothing to the database; only the phone's yes does (`qr_logins`). For a
local server, set `SITE_URL` in `.dev.vars` to its address, or the QR leads to acrdaily.com.

## While you drive

The game draws ACR Daily's displays next to its own HUD, in its own style, and in VR too (`hud.lua`, fed by
`client/acr_daily/ingamehud.py`):

- **the strip** under the game's timer: whether the run counts (READY, LIVE, NOT COUNTING, FINISHED...), your place at
  the last split, and the gap to P1 or what to do next;
- **notes and the split board**: saving your time, why a run won't count, each split's standings;
- **ticks** under the game's distance bar: the drivers on the stage now, the ghosts and the splits;
- **the start board** for ranked and custom sessions: the countdown, the queue, your turn;
- **cards that take keys** after a run: the post-race interview, and the next daily or time trial.

Ghost cars are the other drivers on your stage right now, as real cars in their own model, without physics or
collisions, hidden behind trees and crests like anything else. They go see-through when they come close to yours
(SETTINGS can turn that off if it costs frames).

## How it's built

The app stays the brain: it holds the server connection, the game's save, the judge and the timer, so nothing about
driving depends on the pages. The game only draws.

| Part | Where |
|---|---|
| The pages | `client/acr_daily/ingameapp.py` (the frame, the tabs, the questions), one `ig_<tab>.py` per tab, built from the app's own state with the nodes of `ingamekit.py` (its docstring is the contract; `ingamekit.check()` validates a page) |
| Drawing them | `mod/ACRDailyGhosts/Scripts/appui.lua`, with the building blocks in `hudkit.lua` |
| Wheel and pad | `client/acr_daily/ingamenav.py` (XInput and a wheel's POV hat), `ignav.py` (moving between buttons on a page) |
| DRIVE in the running game | `client/acr_daily/ingamedrive.py`, `mod/.../drive.lua` |
| The launcher | `client/acr_daily/launcher.py` |

**Files in `%APPDATA%\ACR Daily`.** The app and the mod talk through small text files, each kept open and overwritten
in place, with a sequence number on every write so a half-written one is skipped (opening a file that just changed
costs several milliseconds each time, because of the virus scanner).
The mod reads the app's three (`ingame-app.txt`, `ingame-hud.txt`, `ingame-ghosts.txt`) beside the game: each has a
thread of `acrnative.dll` that keeps the last copy in memory (`appfile.lua`), so a read that Windows holds up makes our
panels late and not the game (one took 3 seconds in the middle of a stage, issue #201). One of 20 ms or more is a line in
UE4SS.log: `slow file <ms> ms: <which>, the game didn't wait for it`.

| File | Direction | What |
|---|---|---|
| `ingame-app.txt` | app → mod | The page tree: `ACRAPP 1 <seq> <rev>`, the JSON, `end <seq>`. The mod redraws only for a new `rev`. |
| `ingame-app-events.txt` | mod → app | The last 20 events: open, close, click `<id>`, text `<id> <words>`, focus. |
| `ingame-hud.txt` | app → mod | What the in-game displays say. |
| `ingame-ghosts.txt` | app → mod | The ghost cars and WATCH's followed car, about 60 times a second. |
| `ingame-camera.txt` | mod → app | The game's camera and status line: the game mode (`M`), race settings (`S`), driving aids (`A`, `V`), the game's co-driver (`C`), WATCH's shot (`W`). |
| `ingame-setup.txt` | mod → app | The Rally Weekend set-up as the game runs it, and whether ACR DAILY took the game there. |
| `ingame-actions.txt` | mod → app | Keys pressed on the after-run cards. |
| `ingame-damage.txt`, `ingame-finishcar.json`, `ingame-startdamage.txt` | both | The car's damage on the stage, at the finish line, and to put back at a service park. |
| `ingame-tyres.txt`, `ingame-livery.txt`, `ingame-carlook.txt`, `ingame-carsetup.json` | both | Tyres, livery, the car's look, and its setup for SETUPS. |
| `ingame-stopsave.json` | mod → app | When the results screen came up and the game saved. |

**The app gone on a stage.** ACR Daily closed or crashed while the driver is on a stage it took the game to: about 12
seconds later the mod says so at the top of the screen (`appui.lua` `GONE`, the words sent ahead by the app: `gone` in the
JSON). Before the start it stays up (the app opened again in time, the run counts); on the clock it goes after 15 seconds
and comes back at the finish line; after a finish the app had seen, it asks to open the app so the time can be sent. Its X puts it
away for that stage. In a replay and in Photo Mode nothing of ours shows, with the game's own controls hidden (H) as well: the
mod asks the game's replay controller, not only which page is up (`hud.lua` `replaying`).

**Ghost cars hidden while driving.** SETTINGS › In-game displays sets a key (F1 to F12, not one of the cards') or a wheel's / pad's
button for it; none until then. The mod catches the key and tells the app (`ghosts`); the app reads the button itself
(`cardbuttons.py` `GhostButton`). Either way `app.flip_ghosts` stops telling the mod of the cars, keeps the connection to
the relay, and says GHOST CARS OFF / ON over the stage (`flash` in the JSON). WATCH and the school's free drive ignore it.

**Questions in the game.** While the pages are on screen, anything the app would ask in a window (a message box, a
typed answer) is asked in the game instead, since its window would sit unseen behind the game. YES repeats the click
with the question answered.

**Working on it.** While `%APPDATA%\ACR Daily\app-dev.on` exists, `appui.lua` reloads itself when it changes, without
restarting the game, and runs a `probe.lua` put next to it once. `hud-dev.on` does the same for `hud.lua` and
`hudkit.lua`, and `ghost-trace.on` makes the mod log every ghost car's position each frame. `tools/probe_mod/` is a
test-only UE4SS mod that runs `%APPDATA%\ACR Daily\probe\probe.lua` in the game; it's how most of what follows was
found. Install it by hand and take it out afterwards. UE4SS's own hot reload is off: it crashed the game.

## DRIVE without restarting the game

With the game in its menus and the mod running, DRIVE (a daily, a time trial, an event not started yet) sets the stage
up in the running game: the app sends the set-up to the mod, the mod builds it through the game's own calls, and the
game goes to the Service Park.

1. **App** (`ingamedrive.py`): the set-up as the save's Rally Weekend uses it (`rallyweekend.check_itinerary`,
   `rule_values`, the weathers and wetness): the calendar preset, each stage's track, day, service, weather, start time
   and wetness, the rules, one opponent, the running order, the car, the tyres and the livery. `ready()` needs the game
   running, the mod's pulse, and no Rally Weekend in progress in the save. When the mod can't, the app says why and
   offers RESTART THE GAME, the old way: the set-up written into the save and the game started again.
2. **Mod** (`drive.lua`), one step every few frames, each checked: in the main menu, pick the default rally race event
   and run the game's `SetupRaceEvent` flow; wait for the Rally Weekend's race event; set its calendar preset, add a
   sub-event per stage and write each one's day, service and weather, then read them back; select the first stage
   (the game copies its weather to the event) and check the event is consistent; write the rules on the event's
   settings and read them back; set the car (`ServerSetCar`); allocate the tyres; run the `StartRaceEvent` flow. It
   answers `drive <n> step|ok|error <why>`.
3. **CONTINUE** on a rally in progress presses the game's own buttons (RACING › RALLY › RALLY WEEKEND › RESUME), which
   goes straight to the next stage's start line.

Found while probing (Assetto Corsa Rally 0.7, UE 5.4, UE4SS 3.0.1):

- The car is set with `ServerSetCar` only. A car id the game doesn't have crashes it while the stage loads, and
  `IsRaceEventCarEligible` says yes to anything, so only the server's own car ids are sent.
- The game's `IsRallyInProgress` is true for any Rally Weekend set up in the menu; the save is the truth.
- Tyres: a map can't be passed from Lua, so the mod lets the game allocate them, then writes the counts in place and
  sends them with `ServerSetTiresAllocation`.
- Liveries: the game dresses the car from its own pick about 6 seconds after a level loads, so the mod applies the
  chosen one (`ApplyLivery`) a few times in the first 35 seconds.
- A Lua reference doesn't keep a texture or widget alive: after a level load the memory can hold something else that
  `IsValid()` still calls valid. Every widget reference is dropped when the world changes.
- UE4SS keeps a `require`d module past a reload, so `appui.lua` loads `drive.lua` and `hudkit.lua` with `dofile`.
- The game's main menu is a CommonUI screen with its own navigation; while ACR DAILY's pages are up it's deactivated,
  or a wheel's OK presses the game's buttons underneath.
- Reading a widget's SlateColor fields from Lua, walking struct fields of a ClassProperty's class, or a broad
  `ForEachProperty` with values crashed the game. Read names first, then single plain values.

## Only stages ACR DAILY took the game to

The mod keeps a flag, set after `drive <n> ok` (DRIVE or CONTINUE in the game) or, for the old way, in the first main
menu of a game the app started with its set-up. It's cleared when the game's main menu is back from a stage, and NEXT
STAGE and the Service Park keep it. The mod writes it on the set-up line, and while it's off a daily or time trial run
is practice and an event's stage is ignored. The start line says NOT SET UP BY ACR DAILY in red. This is why a Rally
Weekend set up by hand with exactly a daily's settings never counts.

Back in the main menu after a stage ACR DAILY took the game to, ACR DAILY opens again; the game's own modes go back to
the game's menu as usual.
