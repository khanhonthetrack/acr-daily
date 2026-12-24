# The drivers' mods

Drivers share their own stages and cars for the game, and nothing else: no sounds, no graphics, and no mod that changes one of
the game's own cars or stages. ACR Daily **never hosts the file**: its author keeps it
at a link of their own (overtake.gg, Google Drive, Dropbox, a GitHub release, MEGA, MediaFire, their own site), and the site
holds what the mod is, that link, and the size and SHA-256 of the file. Everyone else finds it on the website's `/mods` page
and in the app's DOWNLOADS, installs it, rates it, and drives it in online rallies.

App 0.2.30 or newer (`MODS_APP` in `server/src/modset.js`); older apps don't get the drivers' mods in their lists.

## End to end

1. **Sending one.** On `/mods`, signed in with Steam: a stage or a car; the file; its link; name, author,
   version; for a stage its place, surface and the stages in it, for a car its class; a preview picture. The browser reads the file on the
   driver's own PC (`server/src/modfile.js`): its size, its SHA-256 and, in a `.zip` or a `.tcacr`, the ids of its stages.
   **The file is never uploaded**, only the preview is. Five a day, and five at most that aren't up yet.
2. **Driving it.** Nobody else sees it yet: it's in the sender's own DOWNLOADS, at the top, and they install it from their own
   link like everyone will. **Each stage in it needs one clean run of theirs** (24 stages, 24 runs); a car needs one, on any stage.
   The app sends each run by itself, and says how many are left. See below.
3. **The check.** With the last run in, it waits on the admin page's Mods tab. The admin downloads it from its link like anyone would, tries it in
   the game, and publishes it or turns it down with a note. The sender is told in their inbox. *Check a download* on that tab (or
   `admin.py mod 12 publish --file mod.zip`) says whether the file you downloaded is the one the sender picked.
4. **In the app.** Published, it's in DOWNLOADS under TRACKS or CARS, after ACR
   Daily's own items: installed ones first, then the best rated. INSTALL ALL leaves them out: they're picked one by one.
5. **Rating it.** 1 to 5 stars and a few words, from the app (RATE) or the site; not your own. "Report a problem" says the link
   is dead, the file isn't the one described, it breaks the game, or it's someone else's work. The admin sees the reports.
6. **Racing on it.** See below.
7. **A new version.** The sender changes theirs from *Your mods*. The version that is up stays up until the admin has looked.
   A new file needs a new version number, and all its runs again; new words, a new link to the same file or a new picture need
   none. Apps then show UPDATE.

## Driving it first

The sender's runs are the proof that the link, the file and every stage in it work, and they give what the site can't know:

- **which stage it was**, by the id the game itself writes in its save. If the form has another id for a stage, the run is
  refused and the sender is told the one the game uses;
- **the stage's route**, start to finish, however long or short it is. It's what online events check runs against, so a stage can
  be raced on the moment the mod is published;
- **the car's id and the name it reports**, for a car mod: this run is what puts the car in the pool. In one of the game's own
  cars it's refused, so a mod that only changes one of those can't get in.

A run counts when it's clean (start to finish, no resets), the sender is signed in, and the file in their game is the very one
the form was sent with (its SHA-256: `POST /api/mods/:id/run`). The app looks at the save right after the finish, so for a car
mod the other car mods have to be out for that one run: a save names the car, not the mod it's from.

Two stages of a mod driven over the same road can't both be right: the later run stays, and the earlier stage has to be driven
again. The admin can ask for a run again too (*Again* on the Mods tab, or `admin.py mod 12 redrive`), and nobody, the admin
included, can publish a mod with a run missing.

## Installing one

INSTALL (`client/acr_daily/drivermods.py`) gets the file from the link when it leads to the file itself (a GitHub release, a
Google Drive or Dropbox file, an address ending in `.zip`, `.7z`, `.rar` or `.tcacr`). Otherwise it opens the author's page in
the browser and picks the file up from the Downloads folder.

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

Each mod is a set of its own (`stageswitch.learn`), whatever its files are called. Its stages are added to the one stage list
with a Rally Weekend calendar (`stagelist.is_open`), and a mod never writes over the game's own rows there.

## In online rallies

- **A stage** can be in rallies, championships, cups, 1V1s, custom events and time trials as soon as its mod is published: its
  sender's run is its route. It's listed under its place, with the mod's name.
- **A car** goes into the pool of online rallies' cars as its mod is published: its sender has driven it, and that run gave its id
  in the game and the name it reports; its class comes from the form. A rally can then be all in that car. The admin can take
  it out of the pool and put it back (*Take it out of the online rallies' pool* on the Mods tab, or `--events off` / `on`), and
  it stays out through new versions. `mod 12 publish --events off` publishes one without the pool.
- **DRIVE** on an event with a mod the driver doesn't have offers to install it first.
- The dailies, ranked and CAREER never use them: not everyone has them.
- A mod taken off the site can't be picked for a new event. Events already made on it keep their stages' names and results.

## Moderation

The admin page's Mods tab, or:

```bat
python tools/admin.py mods                    :: waiting to be published (also: flagged, published, rejected, hidden, all)
python tools/admin.py mod 12 publish --file C:\Downloads\hill.zip
python tools/admin.py mods testing            :: still being driven by their senders
python tools/admin.py mod 12 reject "The link asks for a password"
python tools/admin.py mod 12 redrive --stage HillClimbForward "The run cut the first hairpin"
python tools/admin.py mod 12 set --link https://...
python tools/admin.py mod 12 set --events off  :: a car out of the online rallies' pool (on: back in)
python tools/admin.py mod 12 clear            :: its reports looked at
python tools/admin.py mod 12 hide "Someone else's work"
```

Before publishing: does the link give that very file, does the game start with it, is the sender its author (or may they share
it), and is a car fair in its class (publishing puts it in the pool)? The checksum says the file is the one you looked at; it doesn't say the file is good.

## Code

| | |
|---|---|
| `server/src/mods.js` | The API, the form's rules, the ratings and reports, the admin's side |
| `server/src/modset.js` | The published mods as the rest of the server looks them up (which mod a stage or a car is of) |
| `server/src/modspage.js`, `modfile.js` | The `/mods` page; reading a file in the browser |
| `server/migrations/0108_mods.sql` | `mods`, `mod_runs` (the senders' runs), `mod_shots`, `mod_votes`, `mod_flags` |
| `client/acr_daily/drivermods.py` | Installing, updating and removing one; which of mine a run was on |
| `client/acr_daily/app.py` (`_contribute`, `_mod_run`) | Sending the runs, saying how many are left |
| `client/acr_daily/community.py`, `downloads.py`, `communityui.py` | Downloading it, its row in DOWNLOADS, asking before DRIVE |
| `server/test/mods.test.mjs`, `client/tests/test_drivermods.py` | The tests |

The migration goes in before the server that uses it: Actions → *deploy*, with `0108_mods.sql` as its migration.
