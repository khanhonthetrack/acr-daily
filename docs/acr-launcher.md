# ACR Daily beside ACR Launcher

[ACR Launcher](https://github.com/VictorLab75/AssettoCorsaRally-Launcher) is VictorLab75's mod manager for the game. ACR Daily opens
it, works with everything it puts in the game, and has its library's stages and cars in the pool. **Nothing in ACR Launcher is
changed or copied**, but its logo and its library's
pictures and descriptions ([what VictorLab75 said](#what-victorlab75-said)): we may use it, not alter it, and its licence allows no more. ACR Daily only looks at the game's folder and reads the public list of
its library.

## One pool, several ways into the game

A stage or a car is *one* thing to ACR Daily, however it got into the game:

```
 our own packages ─────┐  ACR Daily installs
 drivers' shared mods ─┤  ACR Daily installs, from the author's link
 kits, .tcacr, WRC G. ─┤  ACR Daily builds, on the player's PC
                       ├─►  the game's folder  ─►  one stage list, one car list  ─►  DRIVE, rallies, time trials
 ACR Launcher library ─┤  ACR Launcher installs
 any other mod ────────┘  the player installs (by hand, or with ACR Launcher)
```

- **What it is** is the game's own id: a stage's (`RallyMikolajkiFullForward`), a car's (`FordFocusWRC01`). The same id from two
  places is one entry in the pool. Ours comes first, then a driver's shared mod, then the rest.
- **Who installs it** is one program for each entry (`install` in the catalogue). ACR Daily never downloads, updates, moves or
  deletes what isn't its own; it says who has it and opens that.
- **Whether it's there** is read from the game's folder, never asked of ACR Launcher. So a mod put in by hand counts too, and a new version of
  ACR Launcher breaks nothing as long as the mods end up in `~mods`.

### Who does what

| | ACR Launcher | ACR Daily |
|---|---|---|
| Its library: download, install, update, remove | ✔ | shows them, opens it |
| Mods switched on and off, profiles, folders, duplicates, a mod's fixes | ✔ | sees the result |
| Pace notes edited, car pictures, its setup and livery editors | ✔ | reads its setup files |
| ACR DAILY London and other kits, WRC Generations, `.tcacr` stages, REMIX and licence stages | | ✔ built on the player's PC |
| The drivers' shared mods, and any track an event needs | | ✔ only the very file that was checked (SHA-256) |
| The one stage list and car list, with Rally Weekends for every stage | gives its rows | ✔ makes them |
| DRIVE, timing, routes, rankings, commentary, the school | | ✔ |

Why our downloader stays: a race needs everyone on the same road, and it installs one exact file and knows which version is in; a
general manager can't promise that. It can't promise it either once a mod is in: DRIVE takes any copy with the stage in it, whoever put it there, so each
time carries which files it was driven with ([mods.md](mods.md#which-files-a-time-was-driven-with)). What went to ACR Launcher is everything that is only *managing*: ACR Daily gets no
switches, profiles or folders of its own for other people's mods.

## The button

**ACR LAUNCHER** is a tile in the app's window, and at the top of DOWNLOADS › TRACKS and CARS (`client/acr_daily/acrlauncher.py`).
Its logo is on the button (`acrlauncher.icon`): read out of its own program when it is on the PC, else our copy, `client/acr_daily/acrlauncher.png`.
Its licence keeps its pictures to itself; VictorLab75 said yes to the logo ([below](#what-victorlab75-said)).

It starts the program, or brings its window to the front if it's open. It is looked for where its setup says it is (the registry's
uninstall entry), then in its usual folder, then by its Start menu shortcut.

**Not on the PC:** the app asks, then downloads the newest `AcrLauncher-Setup-<version>.exe` from ACR Launcher's own GitHub releases (nowhere
else, and we keep no copy: its licence says builds come from there only), checks it against the SHA-256 GitHub gives for it, and opens it. The
player sees its window and answers its questions; it is never run silently. The file is marked as downloaded from the web, so Windows warns
about it, or blocks it, as it would for a browser's. The percentage is under the tile; pressing it again stops the download, and the next one
goes on from there. Anything that goes wrong, a release without a checksum too, leads to the download page. On Linux it
is the page only: ACR Launcher has a Linux version of its own, unpacked by hand ([linux.md](linux.md#acr-launcher)).
The setup is deleted the next time the button opens ACR Launcher.

When ACR Daily's window is in front again, it looks at the mods' folders. If something was put in, switched or taken out meanwhile, it is
read at once, and the lists are made again as soon as the game is closed.

## In the pool by themselves

Server: `server/src/poolmods.js`, tables `pool_mods` and `pool_runs` (`migrations/0113_pool_mods.sql`). App 0.2.33 or newer.

**ACR Launcher's library.** Every hour the site reads its public list (`catalog/mods.json`). For each new or changed stage or car it
reads the names in the package's index from the library's own address: a few hundred KB, one package an hour, never the
whole file. Those are the stage and car ids. Then it's listed: in DOWNLOADS, on the site's MODS page, and for rallies and community time trials.
Liveries are left out. What our own catalogue has isn't listed twice. Costa Brava (Tossa de Mar) was ours until 28 December 2026: the library has
the same file, so it is the library's now, with the names, roads and stars it had (`migrations/0120_tossa_launcher.sql`).
Semetín (*Barum Rally Zlín* there) follows on 7 January 2027 ([touquet-switch.md](touquet-switch.md)).

- A stage can be picked for a rally from the first clean run on it, by anyone: that run gives its road and its name in the telemetry.
  (Poland's roads are in the migration, read from its files, so its maps show at once. Its names there are a guess, so it too waits for a run.)
- A car can be picked from the first clean run in it: that run gives its name in the telemetry. Its class is worked out from
  its name; the admin can change it. Events know it by the name it has then, for good, whatever its card says later.
- A package that can't be read is tried again after the others. If it never can be, the first driver's run says which stage it has.

**Any other mod** isn't shown until people can get it (27 December 2026). After a clean run on a stage or in a car the site has never heard of, the app sends
it (`POST /api/pool/run`), and that is only a note on the admin page. It comes onto the site when its maker shares it on `/mods` and drives it, or when the
admin lists it with a page where it can be downloaded: without one, listing it is refused. A new stage of a mod that's in already joins with its first clean run.

What the app sends with such a run: the stage's and the car's names and ids, the line driven, the time, and the name of the mod's file with the
stage ids in it. No list of the player's mods and no paths. A car is sent once from each PC.

A mod found this way that later comes into ACR Launcher's library is the library's from then on, and its events go on.

**In the app** the entry says where it stands: *Installed*, *In ACR Launcher*, *Switched off* (it's in `<game>\ACR-Disabled-Mods`), or *Not
installed*. Its button opens ACR Launcher or the maker's page. DRIVE on a rally that needs it asks the same way.

**The admin** has the list on the admin page's Mods tab (*In the pool, installed elsewhere*) and in `tools/admin.py poolmods`: list, hide, rename, set the
class, surface, place or access. What the admin set is kept when the library changes. `poolmods sync` reads the library now.

None of these ever get into the dailies, ranked, 1v1s or anything else the site schedules: only what a driver makes on purpose.

## Mods for supporters only

Some makers give a mod only to those who support them (Patreon, Ko-fi). ACR Daily's rule: **it never has the file, never links to it, never
unlocks it, and never checks who pays.** The maker's own page does that. What ACR Daily does:

- The entry is marked *Supporters only* and its button opens the maker's page (`access: 'members'`).
- A supporter installs it as the maker says. Their app sees it in the game, and DRIVE works like on any other stage.
- Anyone else is told whose it is when they press DRIVE on it, and nothing more.
- An organizer sees *supporters only* beside it in the lists, and a warning before saving: nobody else can drive that event.
- The site never picks one by itself, so no one ever has to pay to take part in something ACR Daily runs.

A maker who shares a mod on `/mods` ticks *Only my supporters can get it*. For one in the pool the admin sets it. In ACR Launcher's library
it's read from a field, when there is one (see below); until then an entry with no download and only a Patreon or Ko-fi page counts as one.

## Setups

**ACR Daily shares setups and puts them on the car; ACR Launcher edits them.** We build no setup editor, and it needs no sharing of its own.

- Both save them as `.acrsetup`, with different contents. ACR Daily opens ACR Launcher's (`setups.from_launcher`: put the file in MY FILES).
  ACR Launcher doesn't open ours, so a setup picked in DOWNLOADS › SETUPS has EDIT IN ACR LAUNCHER (when it is on the PC): the file is written as
  ACR Launcher reads it (`setups.for_launcher`), in `%APPDATA%\ACR Daily\setups\ACR Launcher`, and ACR Launcher opened. Import is the player's to press there.
- Imported, it is one of the game's own setups for that car. To share what came out of the editing: drive a stage with it, then SHARE MY SETUP.
- A setup loaded with LOAD ON MY CAR is put on the car by DRIVE, over the one picked in the game. TAKE OFF ends that.

## Pace notes

**ACR Launcher has the editor; ACR Daily builds none.** Two programs writing the same stage's notes into the game would undo each other's work.

- What it puts in the game (`AcrLauncherPacenotes_9_P`) replaces the co-driver's words on that stage, and nothing of the road. So edited notes may be used
  everywhere, dailies and ranked too. They aren't taken for a mod, nor shown to an organizer as a changed file.
- CODRIVER and the site's stage pages have the game's own notes, as before, not a player's edited ones.
- Sharing notes between players is the one thing neither does. It would be ours to do, as with setups (a file for a stage, stars, a code), with ACR Launcher
  putting them in the game. It needs a file its editor exports and imports, which it doesn't have yet (see below).

## When ACR Launcher changes

All of it goes on by itself as far as it can; what can't is named on the admin page's Mods tab, with a number on the tab.

| What changes | By itself | Left for us |
|---|---|---|
| A new version of the program | It tells the player. Our button opens whatever is installed, and gets the newest for who has none | Nothing |
| A new stage or car in its library | In the pool within hours, with its picture and words; raceable from the first clean run | A car whose class can't be read from its name: say it |
| A new version of a stage or car | The card, the package's ids and its files' fingerprints are read again; times carry which files they were driven with | Nothing |
| **The road of a stage changed** in that version | The apps send their first clean run on it again, for 60 days. Two drivers on the same new road: that is the road (`newRoad`). Runs on the old one change nothing | Nothing |
| A mod leaves the library | Off the pool. Events that have it go on | Nothing |
| A new kind of mod in the library | Left out, and named | Decide whether it is raced on: if not, add it to `KINDS` in `poolmods.js` |
| Its list gets another `version` | Read on, while every entry still says what it did; mods no longer in it are left alone meanwhile | Know the new version: `LIST_VERSION` |
| Its list moves, breaks, or says things another way | The pool stays as it was; since when and why is said | `readLibrary` in `poolmods.js` |
| Its setup files get another `FormatVersion` | Read all the same, if they still say it the same way | Else `setups.from_launcher`, `for_launcher` |
| Its folders, its containers' names, its setup's name, where it is installed | Seen in its public source and newest release, twice a day (`server/src/launcherwatch.js`), mostly before players have it; our file concerned is named | That file |
| A new feature | | If it manages or edits mods, it is theirs and we open it. If it is about racing against others, it is ours |

**The Car Tuner** on its roadmap (physics of modded cars) is the one to watch: a tuned car isn't the same car for everyone. The files a time was
driven with show it to the organizer when the tuning is written into the car's own files. If it goes into a container of its own named
`AcrLauncher...`, we'd leave it out as one of theirs. To be agreed with VictorLab75 before it comes out.

## What VictorLab75 said

| | |
|---|---|
| The logo on our buttons | **Yes** (26 Dec 2026) |
| The library's pictures and descriptions on our cards | **Yes** (told by the user, 26 Dec 2026) |

What it does: the cards of the library's stages and cars, in DOWNLOADS and on the MODS page, have the picture and the words of its list, with *Picture and
description: ACR Launcher* under them. Pictures are loaded from its own address; we keep no copy. Words stay in the language they're written in.

Should that ever change: `THEIRS.shown = false` in `server/src/poolmods.js`, and deploy. The cards are back to the stage's map or our own photo at once (the MODS page
within the hour), and the next reading empties what was kept. Nothing in the app needs changing.

## What would help, from VictorLab75

Nothing depends on these; each would replace a guess.

1. In `catalog/mods.json`: the stage ids and the car id of each entry, and `"access": "members"` for one that isn't for everyone.
2. An argument to open a mod's page (`AcrLauncher.exe --mod <id>`), so the button leads straight to it.
3. Pace notes exported to a file and imported from one, as its setups are: then they can be shared here.
4. The Car Tuner's changes in a container whose name says so (`AcrLauncherTuning...`), so an event can tell a tuned car.

## What the two apps agreed on (25 Dec 2026)

ACR Launcher merges the mods' tables too. The code: `client/acr_daily/stagelist.py`, `carlist.py`, `rebuild.py`, `modinstall.py`.

### The lists

| Container | Whose | Order |
|---|---|---|
| `AcrLauncherTables_998_P`, directly in `~mods` | ACR Launcher: the stages in its folders, while ACR Daily is installed | under ours |
| `zz_acrdaily_stagelist_999_P` | ACR Daily: every stage | loads last for stages |
| `zz_acrdaily_carlist_9000_P` | ACR Daily: every car, with two car mods or more | loads last for cars |
| `pakchunk99-Tables_Stagegen_9999_P` | ACR Remixer: a copy of our list with its own stages | over ours |
| `pakchunk99-Tables_Stagegen_9_P` | The same tables, put under our list when their program couldn't write them again (from 0.3.4, issue #251): ours then has their stages | under ours |

- ACR Launcher never reads ACR Daily's two nor ACR Remixer's, nor counts them for its own number.
- **These names and numbers don't change.** Another tool's list that would load over ours (seen: `zz_acrb_registry_9999_P`) is put under both, as
  `..._997_P`, from 0.2.38 on: only the number in its name changes, and its stages are in ours (issue #235, `stagelist.lower`).
- ACR Daily reads any `AcrLauncherTables_*_P` as one more stage set. It is never parked, nor taken for Sando Rally's list.
  Its rows only add to the other sets', and only while every stage it adds is in the game: otherwise none of them is read.
- ACR Daily also reads the mods in the folders of `~mods`.
- Since 26 Dec 2026 every stage in our list has a Rally Weekend, also one of a mod nobody here knows (most are Free Practice only on their own). A mod that
  only changes the game's own stages is left alone.
- ACR Launcher's own containers (`AcrLauncher...`: merged tables, a mod's fix, edited pace notes) are never taken for a mod.

- A remixed or licence stage (`pakchunk99-SG...`) switched off or on in ACR Launcher: ACR Remixer's menu tables are made
  again without it, or with it, by the command below and by the app itself.

### `ACR-Daily.exe --rebuild-lists`

Makes both lists right for the mods in the game now, with no window, then ends. Under a second when nothing changed, else
about a minute. Wait for it, then start the game.

| Exit code | |
|---|---|
| 0 | the lists are right (made again, or nothing to do) |
| 1 | they couldn't be made: none of ours is left for those mods. Why: `%APPDATA%\ACR Daily\logs\stagelist.log` |
| 2 | the game is running: nothing done |
| 3 | ACR Daily is open and busy, or didn't answer |
| 4 | the game wasn't found |

With ACR Daily open, the open one makes them, and the command waits for it.

`%APPDATA%\ACR Daily\app.json` says where the program is: `{"exe": "...", "version": "...", "rebuildLists": "--rebuild-lists"}`,
written at each start. **Without that file or `rebuildLists` in it, don't run the command**: an older ACR Daily doesn't know
it and opens its window.

### UE4SS

ACR Daily adds its own line to `ue4ss\Mods\mods.txt` and leaves every other line. When its game mod is taken out while other
mods are in the list, UE4SS stays.
