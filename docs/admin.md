# Running the site: moderation and admin tools

Everything here needs the server's `ADMIN_KEY`. Setting up a server is in [../SETUP.md](../SETUP.md).

## The admin page

`/admin` on the website asks for the admin key (kept in that browser tab only) and calls the admin API with it. It
holds nothing itself, puts everything drivers wrote on screen as text, never as HTML, and runs under a strict Content
Security Policy, since a page holding the admin key must not run anyone's script. Its tabs:

| Tab | What |
|---|---|
| DNFs & lost times | Runs whose result the game lost, runs timed by the app's clock, and replays sent: reinstate or reject. |
| Reported runs | Runs drivers reported from the run viewer: clear or reject. |
| Bug reports | Reports from `/report` and from the app, with their files: set a status and a note for the driver. |
| Comments | The drivers' comments on their runs: hide or show. |
| Reported messages | Inbox messages drivers reported: dismiss, delete, or ban the sender. |
| Liveries | Liveries waiting to be published, and "link not working" reports. |
| Mods | The drivers' mods waiting to be published (every stage already driven by whoever sent it: their runs are listed), new versions of ones that are up, and reports; checks that a file you downloaded is the one its sender picked, and clears a car for events (see [mods.md](mods.md)). |
| Drivers | Find a driver: reset their name or picture to Steam's, ban or unban. |
| Teams | Close a team (an offensive name or tag). |
| Banned | Everyone banned. |
| Supporters | Buy Me a Coffee supporters, as the app's thank-you bar shows them. |
| Online | How many players are online, and in % of the game's players on Steam, counted every 5 minutes: 24 hours, 7 days, 30 days or everything (before 30 December 2026 estimates), and each day's highest. |
| Twitch | Connect the channel for subs and alerts. |
| Tools | Take a daily or time trial run off its board, put a lost daily DNF on the board, fix the coming 30 days' dailies now, run the Discord bot now. |

A run report or a message report changes nothing by itself: it's a note for the admin.

## The command line

`tools/admin.py` does the same and more. Set the server and key first:

```bat
set ACR_DAILY_SERVER=https://acrdaily.com
set ACR_DAILY_ADMIN_KEY=...
cd tools
python admin.py state
```

`python admin.py` with no arguments lists every command. The ones used most:

| Area | Commands |
|---|---|
| Overview | `state` (routes, the pool, the next 30 days, flagged runs) |
| Runs | `run <id>`, `reject <id> "reason"`, `reinstate <id> [penalty s]` (a daily the game lost, back on the board), `resets <id>` and `fix-run <id> <resets> ...` (older runs timed by the app), `tt-reject <id>` |
| Drivers | `ban <steamId> [--unban]`, `driver-reset <steamId> [--name\|--picture]`, `organizer <steamId> [--off]` (who may make championships) |
| Dailies | `pool "<track>" ["<car>"] [--off]` (the rotation), `schedule <date> <1\|2> "<track>" "<car>" [weather] [time]`, `ahead [--repick]` (the coming 30 days are fixed ahead every hour; `--repick` after changing the pool), `cars` |
| Stages | `route <file>`, `routes <folder>`, `stageid "<telemetry name>" <stage id>` |
| Time trial | `tt-schedule <monday> <1\|2> "<track>" "<car>\|*" [weather] [time]`, `tt-private ...` (a private time trial page) |
| Official competitions | `cup new\|set\|off`, `tcup new\|set\|off`, `league new\|set` from the JSON files in `tools/cups`, `tools/tcups` and `tools/leagues` |
| Content | `comments [days]`, `comment-hide <id> [--show]`, `rally-delete <id>`, `league-banner <id>`, `team-delete <id>`, `liveries`, `livery <id> publish\|reject\|hide\|clear\|delete`, `livery-import <list.json>`, `mods [status]`, `mod <id> publish\|reject\|redrive\|hide\|clear\|set\|delete ["note"] [--link <address>] [--events on\|off] [--file <path>] [--stage <id>]` |
| Other | `discord [force]` (run the Discord bot now and say what it did), `move-traces` (into R2 once a bucket exists) |

## Bug reports

Drivers send reports from `/report` (signed in with Steam) with screenshots, the game's log and save, and the app's
files, packed in the browser first. The app also files one by itself whenever the game loses a finished run's result,
and SETTINGS › Send diagnostics in the game files one on request, with the app's notes (for each run also how busy
the PC was, its free memory, and the share of the game, ACR Daily and a fixed list of known programs like Discord and
SimHub, `client/acr_daily/beside.py`; nothing else that runs is named), a diagnostics file (what the app saw of the
game, Windows' own records of the game crashing or hanging, the game's crash reports, the end of the mod's log) and the
game's save. A driver sees their reports and their status on `/report`, and gets an inbox notice when the
status changes.

Files are kept in D1 (1.9 MB each once packed, 150 MB in all) and deleted after 90 days; the text stays. Five reports a
driver a day, 200 for everyone. Statuses: new, seen, needs-info, pr, fixed, closed.

The admin reads them on the admin page or through `GET /api/admin/reports`. Someone who should read and answer reports
and nothing else can have a key of their own: the secret `REPORTS_KEY`, sent as the header `X-Reports-Key`.

Bugs posted on Discord's #bug-reports go through the bug bot instead: [../tools/bugbot/README.md](../tools/bugbot/README.md).

## Moderation tools built in

- Comments with swearing or slurs are refused when sent, in English and the site's nine other languages
  (`server/src/wordfilter.js`).
- A banned driver's runs leave the boards, new ones are refused, and their comments and public rallies are hidden.
- Messages between drivers can be blocked by the driver and reported to the admin.
