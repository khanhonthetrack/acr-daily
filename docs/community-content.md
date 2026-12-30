# Community content: tracks, cars, liveries and setups

DOWNLOADS, in the app's launcher, has tabs for TRACKS, CARS, LIVERIES and SETUPS (they were COMMUNITY in the game until
0.2.20). The list of tracks and cars comes from the server (`server/src/community.js`, served at `GET /api/community`); the app does the installing (`client/acr_daily/community.py`, `communityui.py`,
`downloads.py`).

## Tracks

| Track | By | Where it comes from |
|---|---|---|
| ACR DAILY London: Westminster, both ways | ACR Daily | A package on this repository's releases |
| Lousã (Portugal, gravel) | Hattori Rally | Hattori Rally's installer kit, built on your PC |
| Thiérache: Le Bois du Mont, and Chemin des Érables (with and without ruts) | Oxmod | Oxmod's Patreon posts |
| Tossa de Mar - Sant Feliu (Costa Brava, tarmac): six stages, up to 19.9 km | Albert Palahí | ACR Launcher, from its library ([acr-launcher.md](acr-launcher.md)) |
| Semetín (Barum Czech Rally Zlín, tarmac, 11.8 km, both ways), beta | Albert Palahí | His Patreon post; from 7 January 2027 ACR Launcher, from its library ([acr-launcher.md](acr-launcher.md)) |
| Rallye du Touquet (Côte d'Opale): Frencq - Widehem, Camiers - Longvilliers, Bernieulles - Rollez, Verlincthun - Halinghen, Verchocq - Ergny, Lebiez - Créquy | Neyte | overtake.gg |
| Créquy - St-Michel-sous-Bois (Rallye du Touquet) | Seby31 | overtake.gg |
| JAnVi Stages demo: twelve stages in Portugal, Sardinia, France and Finland | JAnVi Sim Tech | overtake.gg |
| Fafe (Portugal, gravel): six stages, up to 11.1 km | Balti Racing | Their Patreon (free membership) |
| Ouninpohja (Finland, gravel): fourteen stages, up to 24 km | Balti Racing | Their Patreon (free membership) |
| Laukaa (Finland, gravel, 18.2 km) | Lari Hoppula | acr.lari.dev |
| Goworów (Poland, 14.5 km): tarmac, and gravel and snow from app 0.2.27; Spalona (Poland, 26.5 km): gravel, and its 1983 version on tarmac | Marcin Steblej | Their MEGA links |
| Contour Stages (gravel, desert): El Habal – La Noria 6.2 km, Pánuco – Copala 13.4 km, Switchback School 1.3 km (practice), from app 0.2.31 | generaljudas | The GitHub releases of their track editor, Contour |
| PEC de Fafe (Portugal, gravel, 11.1 km), from app 0.2.31 | PF track creator | Their MEGA link: an installer kit, built on your PC |
| Rally Poland 24: Olecko (Poland, gravel, 18.7 km), from app 0.2.33 (RP24 Szuter until its version 5) | SKNN | Their Google Drive link |
| Macinaggio - Centuri (Giraglia 2006, Corsica, tarmac, 13.4 km), from app 0.2.31 | vbrdjgreg | Their Google Drive link; if it gives nothing, their overtake.gg page |
| Dobka - Partecznik (Poland, tarmac and gravel, 5.7 km), from app 0.2.37 | Krzysztof Dej | Their Google Drive link |

All of them can be used in rallies, championships, cups, 1V1s, custom events and time trials, which get a Rally
Weekend set up on them. DRIVE on an event that needs a track you don't have offers to install it. The dailies never use
community tracks, since not everyone has them.

Switched off, for test builds too: stages made from the player's own copy of WRC Generations (through Albert Palahí's Stage
Exporter and Sando Rally's Stage Export Tool; since 26 December 2026), and Sando Rally's Chile BioBio. The site still knows
their names, for old results. A WRC Generations stage already in a game stays there: its files are `pakchunk99-wrcg...` in
`Paks\~mods`, deleted by hand with the game closed.

The drivers' own stages and cars come after these in the lists: see [mods.md](mods.md).

### How installing works

Every item says what it needs, and INSTALL does all of it with the game closed (in the game, it closes the game,
installs, and starts it again):

- **Packages** (London) are a GitHub release: a manifest, the zip and a card picture. London's package holds only its
  own files plus binary deltas against the game's files, put back together on the player's PC with `retoc`, so the
  download contains nothing of the game's.
- **Downloads from the maker's site** are taken from where the maker publishes them. When the site only lets a browser
  download (Patreon, overtake.gg), the app opens the page and then finds the file in your Downloads folder by its size
  and SHA-256.
- **Kits** (Lousã, PEC de Fafe) are built on the PC with the maker's own script, which reads your game and needs 15 to 20 GB of
  temporary space while it runs.

- **Stage files** (Goworów, Spalona) are `.tcacr` files: the stage's shape, textures and notes, not the game's packages. The app
  builds the stage on your PC (`tcstage.py`, 5 to 10 minutes, about 12 GB of memory for a long one) from it and your own copy of
  the game, with the stage builder in `tools/stagebuilder`, which it downloads once. Ground further than the game's physics reach
  round the route (400 m) is left out: however much that is, the stage is fine as long as all the rest is in it (`ground_kept`).
  The catalogue names the id the stage gets (`package.tcacr`). A `.tcacr` of your own, dropped on MY MODS, is built the same way.

Every download is checked against its SHA-256 before anything is copied. The game's containers go into
`acr\Content\Paks\~mods`, and the app records exactly what it put there in `~mods\ACRDaily-community.json`, so REMOVE
takes out exactly that. INSTALL ALL, over the TRACKS list (the app's DOWNLOADS), puts in every track you don't have, one after another,
after one question.

Over the TRACKS list are menus for the country, the author, the surface and what is installed, and a search
(`client/acr_daily/trackfilter.py`); INSTALL ALL then takes only the tracks shown. A new track needs its country: its
`location` in `COUNTRY_AT`, or its id in `COUNTRY_OF` (`server/src/community.js`; a test checks that each has one).

A pack can take the place of older items (`package.replaces`: their ids and their files): Neyte's Rallye du Touquet has new versions
of three stages that were put out one by one, under the same names in the game. A player with the old ones sees UPDATE; they come out
once the new files are in and checked. Old files put in by hand are asked about first.

A track whose maker asks for an account (Balti Racing: a free Patreon sign-up) has `signup` in the catalogue: its row says
so before INSTALL.

### Stages and cars other programs install

An item with `install: 'launcher'` is one ACR Daily knows but never installs, updates or removes: ACR Launcher's library, and
mods drivers have from elsewhere. Its row says whether it's in the game (by its stages' ids, or a car's files), and its button opens ACR Launcher
or the maker's page. [acr-launcher.md](acr-launcher.md) has who does what.

### Mods of your own, and how each one is

DOWNLOADS › MY MODS lists the other mods in the game's folder. A .zip, .7z or .rar, a folder, or a mod's .pak, .ucas and .utoc
files dropped there (or picked) go into `~mods` with the game closed (`addmod.py`, `dropfiles.py`): only those files, nothing
in an archive is run, a file already there is never written over, and `~mods\ACRDaily-added.json` lists them so ✕ takes out
exactly that. The zip of a track in the catalogue goes in as that track, wherever it was downloaded to.

FIND MODS ON THIS PC (`modfind.py`) looks for mods for this game that aren't in it: in Downloads, Desktop, Documents and the browsers'
own folders (archives too), folders on the PC's drives named after mods or the game, Vortex, another copy of the game, and folders of
the game it loads nothing from. LOOK IN A FOLDER looks in one the player picks. INSTALL puts a copy in; the player's own files stay.
Another Unreal game's mod is left out: one of this game's names the folder `acr` in its index. So is what is in the game already, by
its files' names or its stages or cars. Those switched off in ACR Launcher are named. A .7z or .rar over 3 GB isn't looked into.

That is all ours does with mods in general: managing them (switching off, order, profiles) is ACR Launcher's, and MY MODS says so and opens
it. TRACKS and CARS have no box of their own; a track or car whose zip comes from a web page has one on its row while the app waits
for that file, and takes only that file.

Each mod there, and each track and car the app put in, has a dot (`modhealth.py`): red for files missing, empty or damaged, or a
stage list the game's version can't read; yellow for one that is hidden, clashes with another or names parts that aren't
there; green otherwise. PROBLEM REPORT (`problemfile.py`) saves a .zip with the mods, their dots and the logs; the player's
name, Steam id, sign-in and Windows user are taken out, and it's never sent.

### One stage list for all of them

The game lists its stages in nine data tables (levels, tracks, variants, locations, their pictures, the Rally Weekend
calendars and the loading screens). Every stage set carries its own copy of those tables with its rows added, and the
game only loads one copy, so on their own only one set's stages would show. With two sets or more, the app makes one
more copy, `~mods\zz_acrdaily_stagelist_999_P`: the game's own tables with every set's rows added. The game loads it
last. No set's files are changed; they're only read.

It's built on the PC with retoc, UaTool and the game's mappings (Sando Rally's tools; the app downloads an archived
copy of his Stage Export Tool, checked by SHA-256, if they aren't already there), and rebuilt whenever a set is added,
removed or rebuilt. Sets that only come with Free Practice (the overtake.gg ones) are opened to the offline Rally
Weekend in it, with three calendars per location. So are the stages of any other mod in the game, ACR Launcher's too. `client/acr_daily/stagelist.py`, `stagecalendars.py`.

Before it goes in, the new list is read back and compared with what was meant to be in it; if they differ, the one before stays.
A set whose tables can't be read is left out and the others go in. Tables laid out for an older game version are read with
that version's mappings and written the way the game has them now.

When the list can't be made (a game build whose tables the mappings don't read yet), the app shows one set at a time
instead, renaming the others' files so the game skips them (`stageswitch.py`). Nothing is deleted or rebuilt for a
switch.

### After a game update

A stage set's copy of the tables is made for one version of the game, and an old copy can hide or break the game's own
stages. So after a game update the app takes out the sets made for the version before until they're rebuilt for the
new one, and the TRACKS page says which.

## Cars

JJ SimLab's **Mitsubishi Lancer Evolution VIII**, installed by its own installer, which the app runs for you. It's for
offline practice: dailies, events and CAREER use the game's own cars.

## Liveries

The website's `/liveries` page and DOWNLOADS › LIVERIES in the app. In the game a livery is a folder,
`Documents\My Games\acr\Liveries\<car>\<name>\` (what [ACR Livery Tool](https://github.com/agastal/AcrLiveryTool-Release)
exports), 25 per car at most.

- **On the website**, each livery is a card with its preview, car, painter, description, rating (1 to 5 stars, signed
  in, not your own) and a download link. Pick a car and an order (top rated, newest, most downloaded).
- **Sending one**: signed in with Steam, give the car, a name, who painted it, the link (Overtake.gg, Google Drive,
  Dropbox, MEGA, a GitHub release...), a description and a preview. The file stays where its author put it. It's
  published once the admin has looked at it; you're told in your inbox. Five a day and five waiting at most.
- **In the game**, INSTALL downloads and unzips it into the car's folder when the link gives a zip directly (a GitHub
  release, a Dropbox or Google Drive file, an address ending in `.zip`), and REMOVE takes exactly that out again
  (`%APPDATA%\ACR Daily\liveries.json` keeps track). Other links open in the browser. RAR and 7z files are unpacked
  with the 7-Zip the app ships with. A new livery works without restarting the game.
- **From ModsCloud.net**: its Assetto Corsa Rally skins are listed too, credited to their authors, with ModsCloud's own
  preview and a link to the post. Nothing is copied. The server picks up new ones every hour (`liveryimport.js`).
- Which livery goes on the car is picked on DRIVE's set-up screen: the game's pick, the official one, or one of your
  own folders.

Moderation is on the admin page's Liveries tab or `admin.py liveries` / `admin.py livery` (see [admin.md](admin.md)).
Code: `server/src/liveries.js`, `liverypage.js`; `client/acr_daily/liveries.py`, `gear.py`.

## Setups

Car setups shared by the drivers, for a car and a stage (or any stage of a surface). DOWNLOADS › SETUPS in the app,
`/setups` on the website.

- SHARE MY SETUP reads your car's setup from the game (the mod reads every setting) after a run.
- USE puts one on your car for the next DRIVE, which applies it when it sets up a daily or an event.
- A setup is also a file (`.acrsetup`) to send to someone. Public setups are listed, best voted first; private ones are
  reached by their code (`/setups/<code>`, or OPEN A CODE in the game).
- ACR Launcher's setup files, also `.acrsetup`, open here too.

Code: `server/src/setups.js`, `setupspage.js`; `client/acr_daily/setups.py`, `setupsui.py`.

## Credits and terms

Every item names its maker on its card and lists everyone it owes: the stage's author, the tools it was made with and
the data it uses (OpenStreetMap, Copernicus, ESA WorldCover and others, as the packages' own credits files say). Cards
link to the maker's Patreon, Ko-fi or page where they have one. Each maker's terms apply: link to their page, never
re-upload their files.

## Adding an item

An item is an entry in `server/src/community.js`: its id, kind, name, author and credits, the stage ids it adds, the
first app version that can install it, and where its files come from (a package release, a direct download, or a page
plus each file's name, size and SHA-256). A package release holds `manifest.json`, the zip (or its parts) and
`card.jpg`. A new version is a higher `version` in the manifest; apps then show UPDATE.
