# The drivers' mods

Drivers share their own stages and cars for the game, and nothing else: no sounds, no graphics, and no mod that changes one of
the game's own cars or stages. **Where the file is, its author chooses**: at a link of their own (overtake.gg, Google Drive, Dropbox, a
GitHub release, MEGA, MediaFire, their own site), or uploaded to ACR Daily ([below](#where-the-file-is)). Either way the site
holds what the mod is and the size and SHA-256 of the file. Everyone else finds it on the website's `/mods` page
and in the app's DOWNLOADS, installs it, rates it, and drives it in community time trials and in the events organizers make.

This is one of several ways a mod gets into the pool: ACR Launcher's library is the other (a mod somebody only has in their game isn't shown), and
[acr-launcher.md](acr-launcher.md) has the whole picture.

App 0.2.33 or newer (`MODS_APP` in `server/src/modset.js`); older apps don't get the drivers' mods in their lists.

## The weekly check

Since January 2027 the check runs in rounds, like the submissions of a conference (31 December 2026). `/mods/submit` (`server/src/modcallpage.js`) is the
page before the form: the dates, what a mod needs, a template of the zip, how it is checked and what the answer can be.

| When | What |
|---|---|
| Monday 23:59 in Poland | The round closes. What comes later is in the next one. |
| Until Wednesday 23:59 | Everything in the round is installed, loaded and driven, and gets its answer. |

- The days are in `server/src/modrounds.js`; `MODS_ROUND_DAY`, `MODS_ROUND_ZONE`, `MODS_ROUND_ANSWER` and `MODS_ROUNDS_FROM` (2027-01-04) in `wrangler.toml` change them.
  The form's last word, *Your mods* and the Mods tab say which round a mod is in. Nothing is published or turned down by itself.
- **The template** (`/mods/template/stage.zip`, `car.zip`; `server/src/modtemplate.js`) holds a folder for the mod's files, `mod.json`, a README, a licence and the
  checklist. The form reads `mod.json` and `cover.jpg` out of the zip and fills itself in (`sheetIn` in `modfile.js`). Neither has to be there.
- **The maker's list.** The form's last step asks them to tick each line: driven with this very file, nobody in the way, pace notes to the finish, nothing else in
  the file (`ANSWERS` in `mods.js`, kept in `mods.answers`). It's their word, not a proof: the Mods tab shows it beside the check.
- **Only a .zip or a .tcacr**, for each new file. In a .7z or .rar nobody can see that the stage list is missing, which was the most common fault. A file whose
  stage list isn't in it is refused by the form and by the server.
- **"Checked"** is a mark on the card, not a condition: every stage has been driven cleanly to the finish by somebody (a car: once, anywhere). The others say
  "New". *Checked only* on `/mods` leaves those out. Once two drivers report the same fault (it crashes, something can't be avoided, something is left
  on the road, the pace notes are wrong), the mark goes and the maker gets a message. *Clear* on the Mods tab, or a new version, takes the reports away.

## End to end

1. **Sending one.** On `/mods/new` (*Share your mod*), signed in, one small step at a time with Back and Next: the file, how people get it, the details, its stages' names, a picture, and a last look at the card. What it asks for: a stage or a car; the file; its link, or *Upload it here*; name, author,
   version; for a stage its place, surface and the stages in it, for a car its class; a preview picture. The browser reads the file on the
   driver's own PC (`server/src/modfile.js`): its size, its SHA-256 and, in a `.zip` or a `.tcacr`, the ids of its stages.
   With a link, the file is never uploaded, only the preview is. Five a day, and five at most that aren't up yet.
2. **Driving it.** Nobody else sees it yet: it's in the sender's own DOWNLOADS, at the top, and they install it from their own
   link like everyone will. **No run is needed before the check** (28 December 2026). A stage or a car
   opens for events with its first clean run: the sender's before it is up, or anybody's after. Then it's in the forms and in every template.
   A car's run says its id and its name in the game; anybody's does that from app 0.2.34 (`carMod` in `POST /api/pool/run`).
   Another file for one that is open already waits for the check at once too, but its road or its id may have changed. So it goes up with its
   sender's clean run, with its road read from its files (`admin.py mod 12 publish --roads roads.json`: a list of {stageId, track, points}, see
   `tools/gamefiles`), or with your word that nothing moved (`--same`). `set --roads` gives a stage that is up and has no road one, so it opens
   for events without a run. The first clean run of anybody takes the place of a road read from files.
   The app sends each run by itself, and says how many are left. See below.
3. **The check.** It waits on the admin page's Mods tab at once. One nobody has driven is marked there: only a try in the game shows that it
   loads and, for a stage, that its ids are right. The admin downloads it from its link like anyone would, tries it in
   the game, and publishes it or turns it down with a note. The sender is told in their inbox. *Check a download* on that tab (or
   `admin.py mod 12 publish --file mod.zip`) says whether the file you downloaded is the one the sender picked.
   **Most of the check is done by itself** (30 December 2026, `server/src/modcheck.js`). Beside each one stands OK, NOT OK or NEEDS A TRY, with why:
   the sender's browser has looked into the file (its ids as the game has them; whether the game would list the stages; a zip Windows packed as Deflate64,
   which few programs open, isn't taken), and the sender's own clean run with that very file shows that it installs, loads, can be finished, and what its id is.
   OK is all of that; NEEDS A TRY is mostly one its sender hasn't driven. It may also say that the site seems to have the same stage already, by its name.
4. **In the app.** Published, it's in DOWNLOADS under TRACKS or CARS, after ACR
   Daily's own items: installed ones first, then the best rated. INSTALL ALL leaves them out: they're picked one by one.
5. **Rating it.** 1 to 5 stars, with a click on them in DOWNLOADS or on the site, where a few words can go with them; not your own. "Report a problem" says the link
   is dead, the file isn't the one described, it breaks the game, or it's someone else's work (then with whose, and where the original is). The
   admin sees the reports.
6. **Racing on it.** Community time trials and organizers' events: see [the pool](#the-pool).
7. **A new version.** The sender changes theirs from *Your mods*. The version that is up stays up until the admin has looked.
   A new file needs a new version number, and all its runs again; new words, a new link to the same file or a new picture need
   none. Apps then show UPDATE.

**For supporters only.** *Only my supporters can get it* on the form: the link is then the page where they get it (Patreon, Ko-fi), not
the file, and ACR Daily gives nobody the file. Its author drives it first and the admin checks it like any other. Its card says
*Supporters only*, the app opens that page, and organizers are warned that nobody else can drive an event on it.

## Where the file is

The form asks (26 Dec 2026): **Upload it here** or **Use my own link**. `server/src/modhost.js`.

| | Upload it here | Use my own link |
|---|---|---|
| The file | uploaded from the form, up to 6 GB | stays at the author's link |
| Installing | always one click | one click when the link is the file itself, else through the browser |
| If the link dies | there is none | nobody new can install it, until the author mends it |
| Off the site | with the mod, at once | not ours |

- **Only its author's own upload is ever kept.** Nothing is copied here from a link, from ACR Launcher's library or from a driver's game, and a mod *for
  supporters only* can't be hosted. The box they tick says that ACR Daily can keep the file and pass it on until they delete it.
- **A Steam account is needed** (an email address can make many accounts). Limits: 6 GB a file, 15 GB a driver, 200 GB for everyone (`HOST` in `modhost.js`;
  `MODS_MAX_GB` in `wrangler.toml` changes the last one). 200 GB is about 3 dollars a month on R2.
- **Uploading**: in parts of 48 MB, one after the other. A part that fails is sent again; after a closed page, sending the same file again goes on where it was,
  within two days. The form is checked before the first byte goes up.
- **No programs in it** (27 Dec 2026; R2 scans nothing for viruses). A `.zip` can hold the mod's files, pictures and plain text, and nothing else; a `.tcacr`, whose
  format has files of its own, nothing Windows would run or open as a page. The form says so before the upload, and the site looks at the zip's list again once it
  is all in: a file with anything else is deleted. A `.7z` or `.rar` can't be looked into, so it's a link only. The rules: `server/src/zipcheck.js`. It isn't a virus
  scanner, and a mod at its author's own link isn't looked at.
- **Is it the right file?** The site reads nothing else of it. Its checksum is the one the sender's browser read, the app installs a download only if it has that checksum, and the
  sender installs it from here to drive it before anyone else can.
- **Who gets it**: anyone, while the mod is up. Before that only its sender and the admin know its address. A mod taken off isn't given out from that moment.
- **When a file goes**: with its mod; a day after a new version took its place or its author moved to a link; after 30 days of a mod nobody can get (turned down,
  taken off, never driven to the end), and *Your mods* then says to upload it again.
- **Deleting a mod that events need** is its author's right, and the page says first how many open or coming events need it.

**Switching it on.** On since 27 December 2026 (bucket `acr-daily-mods-eu`). A server of your own: `npx wrangler r2 bucket create <name>`, the three lines in `wrangler.toml`, migration `0115_mod_uploads.sql`, deploy. Without a bucket
the form asks for a link, as before.

**"Is this your work?"** At the end of `/mods`, anyone can ask for a mod to be taken down, without an account: their name, an email address and where the original is.
It waits on the admin page's Mods tab (*Is it their work?*) with a button that takes the mod off, or `admin.py claims`. The answer is yours, by email. Look there often: hosting a file makes this
yours to answer.

## Driving it first

The sender's runs are the proof that the link, the file and every stage in it work, and they give what the site can't know:

- **which stage it was**, by the id the game itself writes in its save. If the form has another id for a stage, the run is
  refused and the sender is told the one the game uses;
- **the stage's route**, start to finish, however long or short it is. It's what runs are checked against, so a stage can
  be raced on the moment the mod is published, and it's the line on every map of it;
- **the car's id and the name it reports**, for a car mod: this run is what puts the car in the pool. In one of the game's own
  cars it's refused, so a mod that only changes one of those can't get in.

A run counts when it's clean (start to finish, no resets), the sender is signed in, and the file in their game is the very one
the form was sent with (its SHA-256: `POST /api/mods/:id/run`). The app looks at the save right after the finish, so for a car
mod the other car mods have to be out for that one run: a save names the car, not the mod it's from.

Two stages of a mod driven over the same road can't both be right: the later run stays, and the earlier stage has to be driven
again. The admin can ask for a run again too (*Again* on the Mods tab, or `admin.py mod 12 redrive`). Nobody, the admin included, can publish
another file for open stages, or an open car, by a slip: it takes its sender's runs, its road from its files or `--same`.

## Installing one

INSTALL (`client/acr_daily/drivermods.py`) gets the file from the site when it's hosted here, or from the link when it leads to the file itself (a GitHub release, a
Google Drive or Dropbox file, an address ending in `.zip`, `.7z`, `.rar` or `.tcacr`). Otherwise it opens the author's page in
the browser and picks the file up from the Downloads folder. *Putting it into the game* counts its percent while the archive is
unpacked (minutes for 3 GB on a slow disk; not for a `.7z` or `.rar` that only Windows' own tar can open). CANCEL stops it, and an
older version of the mod stays in the game until all of the new one is there.

**Only the very file the admin approved goes in**, byte for byte. If the author has put another one at the link, nothing is
installed, the player is told why, and (signed in) the app reports it as *changed*.

From the archive only `.pak`, `.ucas` and `.utoc` files are taken, into `~mods`. Nothing in it is ever run. A mod is refused if

- it has a file with a name of the game's own, or of another mod that is installed (that one is named);
- its container is damaged, or files of it are missing;
- the same file is in it more than once (variants to pick from): the author shares each as a mod of its own.

A `.tcacr` is built into a stage on the player's PC, as Goworów is (see [community-content.md](community-content.md)).

What was put in is written down in `~mods\ACRDaily-community.json`, so REMOVE takes out exactly that. A mod taken off the site
while it's installed gets a row in MY MODS, so it can still be removed. One made for a stated build of the game comes out when
the game updates, until its author sends a new one; one with no build stated stays in.

**A stage made with ACR Builder needs no list of its own** (app 0.2.38). ACR Builder keeps the entries of all its stages in one more package,
`zz_acrb_registry_9999_P`, and a stage shared without it is in `~mods` and nowhere in the game (five of nine that waited on 30 December 2026). The app makes the entry itself
(`client/acr_daily/stageentry.py`): the level it was built on, its length, surface and map are read from its files, its name is the one the game reports for it once somebody has driven it,
else the one in its id. A stage made any other way needs its own list.

**A list a mod brings goes under ours** (`stagelist.lower`): `..._9999_P` and `..._999_P` get `_997_P` in `~mods`, and REMOVE knows. Stages it names that aren't in the game are left out.

Each mod is a set of its own (`stageswitch.learn`), whatever its files are called. Its stages are added to the one stage list
with a Rally Weekend calendar (`stagelist.is_open`), and a mod never writes over the game's own rows there.

## The map and the satellite picture

**The map** needs nothing from the sender: a stage's line is the road they, or the first driver, drove.

**The satellite picture** needs to know where on Earth that road is, and the game's files don't say. Once a stage is driven, *Put it on
the map* in *Your mods* shows its line on satellite pictures: the sender finds the place (a town, or coordinates), pulls the start
onto the real start, and the other end until the line lies on the road. The other stages of the mod come along unless they untick
it. It can be done or changed at any time, also when the mod is up, and a new version keeps it. An invented place has none: leave it.

What is kept (`mods.earth`) is what `geofits.js` has for the game's own stages, and the same pages use it: the stage maps' SATELLITE
thumbnail, `/lab/map`, the run viewer, the mod's card. Code: `server/src/modmap.js`.

## The pool

A mod's stages and its car go into the pool as it's published. The pool is for two things:

- **community time trials**: `admin.py tt-private "<track>|<car>"` takes a mod's stage, a mod's car or both, and `tt-random` draws from
  them too (`--car "Rally Goat"`: that car on every stage). `admin.py mods published` prints the track names to use. The time trial is then for app
  0.2.33 or newer;
- **what organizers make**: rallies, championships, cups and custom events, in the form and in the spreadsheet template
  (its lists of stages and cars, and a note in its Guide). A stage is listed under its place, with the mod's name; a car is the
  event's one car, one of a hand-picked list, or in a class of its maker's own, never in one of the game's classes.

**Nothing the site draws or schedules by itself uses it**: not the dailies, the week's own time trial, ranked, CAREER, the official
championships, or a cup's drawn rounds (`siteCatalog` in `leagues.js`, `rallyPool`, and refusals in the admin's own tools).

- **Every community car is in one class, Community** (`MOD_CLASS` in `modset.js`): a mod is as fast as its maker made it, so none is put with
  the game's own cars. In a championship with class standings, a round in one counts in the overall table only.
- A car's id in the game and the name it reports come from its sender's run. The admin can take a car out
  of the pool and put it back (*Take it out of the pool* on the Mods tab, or `--events off` / `on`), and it stays out through new
  versions. `mod 12 publish --events off` publishes one without the pool. A stage is out when its mod is hidden.
- **DRIVE** on an event or a time trial with a mod the driver doesn't have offers to install it first.
- A mod taken off the site can't be picked any more. Events already made on it keep their stages' names and results.

## Which files a time was driven with

A stage or a car is known by its id in the game, so DRIVE takes any copy of it: an older version, one put in by hand, one somebody
has changed. That's why each time on one says which files it was driven with (26 Dec 2026). It can't be asked for later, so it's kept from the first
run on.

- **What the app sends** (`client/acr_daily/modprint.py`): the names, sizes and CRC-32s of the containers that very stage and that very car are in,
  and the names of other mods in the game that change something in the same files. Never a file, and no list of the player's mods. A container is
  1 to 4 GB, so it's read from DRIVE on, in a thread, and once: what was read is kept in `modfiles.json` until the file changes. If it isn't read by the
  finish, the time goes without it.
- **Where**: every stage of an event, time trials, and dailies on a community track. The site keeps it apart from the times (`run_files`), after them: no time
  is ever refused or lost for it.
- **Which version it is** (`server/src/modprints.js`): a shared mod's files are known from its sender's own runs, which are with the very file everyone
  gets; an ACR Launcher mod's from its package's own list, a few KB of it (a zip keeps every file's CRC-32). Older versions stay known. For the
  rest (the catalogue's own tracks, mods found in drivers' games) the drivers' files are compared with each other's. A stage built on the player's PC is
  different on each one, so only its version number is compared.
- **Who sees it**: whoever runs the event, on its page under *Stewards*: what most drove, who drove something else, whose app said nothing. The
  admin, for time trials and dailies too: `admin.py modfiles event 12`, `modfiles tt 2026-12-21 3`.

It changes no time and stops nobody: what an older version is worth is the organizer's to say. And it's no lock. An app can be changed to send anything; this finds the versions
that got mixed and the file somebody edited.

Not covered: a mod that changes one of the *game's own* cars or stages. Nothing looks for one yet, in dailies and ranked either.

## Moderation

The admin page's Mods tab, or:

```bat
python tools/admin.py mods                    :: waiting to be published (also: flagged, published, rejected, hidden, all)
python tools/admin.py mod 12 publish --file C:\Downloads\hill.zip
python tools/admin.py mods testing            :: still being driven by their senders
python tools/admin.py mod 12 reject "The link asks for a password"
python tools/admin.py mod 12 redrive --stage HillClimbForward "The run cut the first hairpin"
python tools/admin.py mod 12 set --link https://...
python tools/admin.py mod 12 set --events off  :: a car out of the pool (on: back in)
python tools/admin.py mod 12 clear            :: its reports looked at
python tools/admin.py mod 12 hide "Someone else's work"
```

Before publishing: does the link give that very file, does the game start with it, is the sender its author (or may they share
it), and is a car fair in its class (publishing puts it in the pool)? The checksum says the file is the one you looked at; it doesn't say the file is good.

## Stars

Everything in DOWNLOADS can be given 1 to 5 stars by anyone signed in, and everyone sees them (26 Dec 2026): on each row of TRACKS, CARS, LIVERIES and
SETUPS in the app, on each card of `/mods` and `/liveries`, and on `/setups`. One vote a driver; another one changes it. Not on your own.

| What | Its votes | Sent to |
|---|---|---|
| The catalogue's stages and cars, ACR Launcher's, the rally school | `item_votes`, the sums in `item_stars` | `POST /api/rate {item, stars}` |
| A driver's own mod | `mod_votes` (with a few words, on the site) | `POST /api/mods/:id/vote` |
| A livery | `livery_votes` | `POST /api/liveries/:id/vote` |
| A setup | `setup_votes` | `POST /api/setups/:code/vote {stars}`; an app before 0.2.33 sends `{up}`, which is five stars or none |

`GET /api/community` has them all in `ratings`: `{item id: {votes, stars, mine}}`. *Top rated* counts three votes of 3.5 more for each, so that one
driver's five doesn't come before twenty fours and fives. The votes setups had before there were stars count as fives.

## Code

| | |
|---|---|
| `server/src/mods.js` | The API, the form's rules, the ratings and reports, the admin's side |
| `server/src/modset.js` | The published mods as the rest of the server looks them up (which mod a stage or a car is of) |
| `server/src/modspage.js`, `modsendpage.js`, `modcard.js` | The `/mods` page; sharing one step by step (`/mods/new`, and `?edit=12`); the card both show |
| `server/src/modfile.js`, `modmap.js` | Reading a file in the browser; putting a stage on the map |
| `server/src/zipcheck.js` | What a file kept here may hold |
| `server/src/modhost.js`, `server/migrations/0115_mod_uploads.sql`, `server/test/modhost.test.mjs` | The files kept here, and "this is my work" |
| `server/src/ratings.js`, `client/acr_daily/stars.py`, `server/migrations/0116_ratings.sql`, `server/test/ratings.test.mjs` | Stars, on everything (below) |
| `server/src/modprints.js`, `client/acr_daily/modprint.py`, `server/migrations/0114_mod_files.sql` | Which files a time was driven with |
| `server/migrations/0112_mods.sql` | `mods`, `mod_runs` (the senders' runs), `mod_shots`, `mod_votes`, `mod_flags` |
| `client/acr_daily/drivermods.py` | Installing, updating and removing one; which of mine a run was on |
| `client/acr_daily/app.py` (`_contribute`, `_mod_run`) | Sending the runs, saying how many are left |
| `client/acr_daily/community.py`, `downloads.py`, `communityui.py` | Downloading it, its row in DOWNLOADS, asking before DRIVE |
| `server/test/mods.test.mjs`, `client/tests/test_drivermods.py` | The tests |

The migration goes in before the server that uses it: Actions → *deploy*, with `0112_mods.sql` as its migration (then `0113_pool_mods.sql`, `0114_mod_files.sql`, `0116_ratings.sql` and `0115_mod_uploads.sql`).
