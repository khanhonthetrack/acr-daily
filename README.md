![ACR Daily: your daily competitive portal for Assetto Corsa Rally](client/acr_daily/photos/banner.webp)

# ACR Daily

Online competition for **Assetto Corsa Rally**: dailies, hourly ranked rallies, a career, championships, cups and a live
TV broadcast, all inside the game.

ACR Daily adds an ACR DAILY tile to the game's MULTIPLAYER menu. Everything happens from there: pick an event,
press DRIVE, and the game takes you straight to the Service Park with the right stage, car and conditions. A small
Windows app runs beside the game, times your run and sends the result. The website holds the timing sheets,
championship pages, driver profiles and the rest.

- Website and download: <https://acrdaily.com>
- How to play: <https://acrdaily.com/guide>
- What's new: <https://acrdaily.com/changelog>
- Discord: <https://acrdaily.com/discord>
- Report a problem: <https://acrdaily.com/report>

ACR Daily is a free fan project, open source under the [MIT licence](LICENSE). Issues and pull requests are welcome.

## What you can do

| | |
|---|---|
| Dailies | Two official stages a day, new at 00:00 UTC, each with its own car, weather and time of day. Your first run counts. SS1 is free, SS2 has a stake of credits. |
| CODRIVER | A daily for a crew of two: one drives, the other reads the pace notes in the game or on a phone. Casual lobbies too. |
| Time trial | Two stages a week. Drive them as often as you like; your best time counts. |
| Ranked | A live rally every hour, four car classes in turn. Cars start one at a time, as in a real rally. |
| World Rally Series | A season championship for World Rally Cars: one six-stage event a weekend, driven in six sessions. |
| Story | DON'T STOP, a thriller for adults in seven chapters, played on the game's stages against 42 other crews. |
| Road to Pro | A career in seasons of 13 weeks, with your own cars, money and sponsor. Five tiers from Rookie to World, with promotion and relegation. |
| Licences | 75 short tests from Rookie to World, each teaching one thing, with medals and leaderboards. |
| Rallies and championships | Multi-stage events with service parks, seasons, car classes, divisions, teams and stewards. Anyone can create a rally. |
| 1V1s and cups | Challenge a driver, or join a knockout cup for up to 128. Teams have their own versions of both. |
| Custom events | Live sessions anyone can set up on the website, for solo drivers or crews. |
| Party | Friends on one PC take turns at the Service Park, in a party rally or the dailies. |
| School | Sapporo Teine Rally School by Uzu Rally Lab: lessons, free drive with everyone online, and its own daily. |
| Watch | A TV-style broadcast of whoever is on a stage right now, with commentary in ten languages, a free camera and replays. |
| Downloads | Community tracks, a car, liveries and car setups, installed by the app. MY MODS adds your own mods and checks them. Drivers share their own stages and cars by link on the website's MODS page, for everyone to install, rate and race on. |
| Your profile | Rating and world ranking for the dailies, RANK for ranked sessions, teams, achievements, credits, a cosmetics shop, an inbox and a calendar feed of your events. |

ACR Daily is in ten languages: English, Polski, Magyar, 日本語, Deutsch, Français, Español, Italiano, Português (Brasil)
and 简体中文.

## Get started

You need Assetto Corsa Rally on Steam and a Windows PC.

1. Download ACR Daily from <https://acrdaily.com> or the
   [latest release](https://github.com/khanhonthetrack/acr-daily/releases/latest) and run `ACR-Daily-Setup.exe`.
2. Sign in with Steam and press PLAY.
3. In the game, go to MULTIPLAYER and press the ACR DAILY tile.
4. Pick an event and press DRIVE.

Releases are built by GitHub Actions from this repository. Each one lists its SHA-256 and how to check it.

## How it works

```
 Player's PC                                                 Cloudflare
┌──────────────────────────────────────────┐               ┌──────────────────────────────┐
│ Assetto Corsa Rally                      │               │ Worker  (server/src)         │
│   UE4SS + the ACR Daily mod  (mod/)      │               │   website, API, cron jobs,   │
│   draws ACR DAILY's pages and HUD,       │     HTTPS     │   Discord bot                │
│   sets up stages, runs WATCH's cameras   │ ◄───────────► │ D1 database  (schema.sql)    │
│          ▲  text files in %APPDATA%      │               └──────────────────────────────┘
│          ▼                               │
│ ACR Daily app  (client/)                 │   WebSocket   ┌──────────────────────────────┐
│   reads the telemetry and the save,      │ ◄───────────► │ Live relay  (live/relay.py)  │
│   judges runs, talks to the server       │               │   ghost cars, WATCH, voice   │
└──────────────────────────────────────────┘               └──────────────────────────────┘
```

### The app and the mod

The app (`client/`, Python 3.13 and tkinter, built with PyInstaller) is the brain. Its own window is a small
launcher: sign in with Steam, email or your phone, see what's new, get tracks and liveries in DOWNLOADS, press PLAY. Once the game is running, the app builds each ACR DAILY page
as a tree of boxes and text (`ingameapp.py`, one `ig_<tab>.py` module per tab) and writes it to a file the mod reads.
Clicks come back the same way.

The game mod (`mod/ACRDailyGhosts`, Lua on UE4SS) draws those pages and the in-game displays with the game's own
widgets, adds the ACR DAILY tile, and does the things only code inside the game can do: set up a Rally Weekend in the
running game, read the race settings and driving aids, place ghost cars and broadcast cameras. The app installs UE4SS
and the mod into the game folder by itself.

### A run, start to finish

1. You press DRIVE. The app sends the event's set-up to the mod, which builds the Rally Weekend through the game's own
   functions and takes you to the Service Park (`ingamedrive.py`, `drive.lua`). If that isn't possible, the app writes
   the set-up into the game's save instead and restarts the game.
2. You press START STAGE. The app reads the game's shared-memory telemetry 20 times a second and judges the run: the
   start, resets, pauses, the finish, and whether you followed the route (`judge.py`). The mod reports the game mode,
   the race settings, the driving aids and the camera; anything the event doesn't allow is caught before the start,
   and a change during the stage is a DNF.
3. After the finish the game saves its own result, the stage time plus its penalties. The app sends that result and a
   trace of the run to the server, which stores it as sent (`server/src/validate.js`). A replay of the run is kept on
   the PC and can prove a finish the game lost (`docs/replays.md`).
4. While you drive, your position goes to the server (the website's live maps) and to the live relay, which passes it
   to everyone else on the stage (ghost cars and WATCH).

The full rules, and what happens when the game crashes or closes on you, are in [docs/rules.md](docs/rules.md).

### What the server checks, and what it can't

The app is the only judge. The server checks that a run comes from a
signed-in, unbanned driver on a current app, for an event that's open, and otherwise takes the result as the app sent
it. It doesn't re-judge the trace: those checks (`server/src/realism.js`) refused real runs and were switched off. A
modified app could send a made-up run. Run viewer pages, replays and the report button exist so that people can spot
one.

## Repository

```
client/            the Windows app
  acr_daily/         app.py (the main window and the run loop), launcher.py, telemetry.py, judge.py, rallyweekend.py
                     and saveslot.py (the game's save), ingameapp.py + ig_*.py + ingamekit.py (the pages in the game),
                     ingamedrive.py (DRIVE in the running game), leagues.py (events), liverally.py (ranked and custom),
                     copilot.py (CODRIVER), career.py (Road to Pro), licences.py and remix.py (the licence tests and the
                     remixer that builds them), school.py, party.py, watch.py and ig_watch.py (WATCH),
                     commentator.py, replays.py, downloads.py, community.py and stagelist.py (community content), i18n.py
  acr_daily/locales/ the app's translations
  tests/             unit tests (python -m unittest)
  build.bat          a one-file build for testing; installer.iss and build_folder.bat make the installer
mod/               the game mod: ACRDailyGhosts/Scripts (main.lua, appui.lua, drive.lua, hud.lua, hudkit.lua,
                   freecam.lua, world.lua, stopsave.lua, wheels.lua), native/ (a small DLL the Lua calls), the pinned UE4SS build
server/            the Cloudflare Worker
  src/               index.js (routing, auth, dailies), one module per feature (leagues, cups, timetrial, liverallies,
                     wrs, copilot, licences, career, party, replays...), one per page (site.js, guidepage.js,
                     leaguepages.js...), locales/ for the website's translations
  test/              node --test unit tests, e2e*.py against a local wrangler dev
  schema.sql         the full schema for a new database; migrations/ upgrade an existing one
live/              the live relay (standard-library Python WebSocket server) and its systemd unit
remixer/           ACR Daily's build of ACR Remixer (GPL-3.0-or-later, a separate program the app downloads)
tools/             admin.py (the admin command line), i18n/ (translation checks), gamefiles/ (routes, pace notes and
                   stage data read from the game's files), commentary/ (the TV commentary packs), bugbot/ (Discord bug
                   reports to GitHub issues), cups/, tcups/, leagues/ (official competitions as JSON), stagebuilder/ (builds
                   community stages from .tcacr files), sunshine-play/ (starts the app and the game for streaming), signing/
routes/            three reference routes driven by hand
brand/             the logo, icon and banners
docs/              the documentation (start at docs/README.md)
CATALOG.md         the game's stages, cars, weather and times
SETUP.md           running your own server and releasing the app
```

## Development

```bat
:: app tests
cd client
python -m unittest discover -s tests

:: run the app from source against a local server, away from your real sign-in
set ACR_DAILY_HOME=%TEMP%\acr-daily-test
set ACR_DAILY_SERVER=http://127.0.0.1:8790
python run.py

:: replay a recorded telemetry dump instead of the game (from 55 s in)
set ACR_DAILY_REPLAY=C:\path\to\shm-dump.jsonl
set ACR_DAILY_REPLAY_FROM=55

:: server tests (Node 24: they use node:sqlite)
cd server
npm install
npm test

:: a local server with a local database
copy .dev.vars.example .dev.vars
npx wrangler d1 execute acr-daily --local --file=schema.sql
npx wrangler dev --port 8790 --ip 127.0.0.1 --local-upstream 127.0.0.1:8790
python test\e2e.py http://127.0.0.1:8790 local-test-admin-key-0123456789abcdef
```

`--local-upstream` matters: without it the Worker treats every request as one for acrdaily.com (the route in
`wrangler.toml`) and a Steam sign-in comes back to the real site.

Other switches for development: `ACR_DAILY_LANG=de` runs the app in one language, `ACR_DAILY_LIVE_SERVER` points it
at a local relay (`ws://127.0.0.1:8765/live`), and `ACR_DAILY_RECORDINGS` lets the judge tests run on raw recordings.

After changing any text a player sees, run `python tools/i18n/extract.py check` (see
[docs/translations.md](docs/translations.md)). A new app version needs an entry in `server/src/changelog.js`, or the
tests and the release workflow stop (see [docs/releasing.md](docs/releasing.md)).

## Documentation

[docs/README.md](docs/README.md) lists everything. The main pages:

- [docs/rules.md](docs/rules.md): how runs are timed and judged, and what counts
- [docs/ingame-app.md](docs/ingame-app.md): the app and its pages inside the game, and how they're built
- [docs/competitions.md](docs/competitions.md): rallies, championships, 1V1s and cups
- [docs/ranked-and-custom.md](docs/ranked-and-custom.md): ranked sessions, special events and custom events
- [docs/wrs.md](docs/wrs.md): World Rally Series '27
- [docs/career.md](docs/career.md): Road to Pro and the licences
- [docs/codriver.md](docs/codriver.md), [docs/party-mode.md](docs/party-mode.md)
- [docs/watch.md](docs/watch.md), [docs/replays.md](docs/replays.md)
- [docs/community-content.md](docs/community-content.md): tracks, cars, liveries and setups
- [docs/mods.md](docs/mods.md): the drivers' own mods, by link: sending, installing, rating and racing on them
- [SETUP.md](SETUP.md): running your own server

## Limits worth knowing

- **Game updates.** A patch can move the telemetry fields (`telemetry.py`), break UE4SS until it's updated, change
  the functions `stopsave.lua` finds by their bytes, or change the game's stage tables that community content copies.
  The app takes community stage lists out after a game update until they're rebuilt for it.
- **Without the mod** (UE4SS broken by an update, for example) the app can't tell the game mode, the settings or the
  aids during a run, and DRIVE has to restart the game.
- **Cloudflare's free plan.** The server is built to stay within it: 100,000 requests, 5 million rows read and
  100,000 written a day, 10 ms of CPU per request and 500 MB of database. Cron jobs batch their work to fit the plan's
  50 database queries per run. How often
  the app talks to the server is set on the server (`LIVE_SEND_S`, `BOARD_S` and friends in `wrangler.toml`), so it
  can be slowed down without a new app. Only counted runs keep a trace, gzipped, and after 14 days only each daily's
  top three. The paid plan ($5 a month) lifts all of this.

## Licence and disclaimer

ACR Daily is released under the [MIT licence](LICENSE). The ACR Remixer build in `remixer/` is GPL-3.0-or-later;
UE4SS is MIT. Community tracks and cars belong to their makers and are installed under their own terms.

ACR Daily is a fan-made project and is not affiliated with, endorsed by or connected to Kunos Simulazioni,
Supernova Games Studios, 505 Games or Valve. *Assetto Corsa Rally* and all car, stage and brand names are trademarks
of their respective owners.

What the app changes on your PC: the game's save, when DRIVE sets up an event (a backup is kept); UE4SS and the ACR
Daily mod in the game's `Binaries\Win64` folder; community content in `Content\Paks\~mods`, only when you install it;
liveries in `Documents\My Games\acr\Liveries`, only when you install them. It doesn't change the game's own files.
