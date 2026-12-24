# The drivers' mods

Drivers share their own stages, cars and other mods for the game. ACR Daily **never hosts the file**: its author keeps it
at a link of their own (overtake.gg, Google Drive, Dropbox, a GitHub release, MEGA, MediaFire, their own site), and the site
holds what the mod is, that link, and the size and SHA-256 of the file. Everyone else finds it on the website's `/mods` page
and in the app's DOWNLOADS, installs it, rates it, and drives it in online rallies.

App 0.2.30 or newer (`MODS_APP` in `server/src/modset.js`); older apps don't get the drivers' mods in their lists.

## End to end

1. **Sending one.** On `/mods`, signed in with Steam: a stage, a car or something else; the file; its link; name, author,
   version; for a stage its place, surface and the stages in it; a preview picture. The browser reads the file on the
   driver's own PC (`server/src/modfile.js`): its size, its SHA-256 and, in a `.zip` or a `.tcacr`, the ids of its stages.
   **The file is never uploaded**, only the preview is. Five a day and five waiting at most.
2. **The check.** It waits on the admin page's Mods tab. The admin downloads it from its link like anyone would, tries it in
   the game, and publishes it or turns it down with a note. The sender is told in their inbox. *Check a download* on that tab (or
   `admin.py mod 12 publish --file mod.zip`) says whether the file you downloaded is the one the sender picked.
3. **In the app.** Published, it's in DOWNLOADS under TRACKS, CARS or OTHER (a tab that shows once there is one), after ACR
   Daily's own items: installed ones first, then the best rated. INSTALL ALL leaves them out: they're picked one by one.
4. **Rating it.** 1 to 5 stars and a few words, from the app (RATE) or the site; not your own. "Report a problem" says the link
   is dead, the file isn't the one described, it breaks the game, or it's someone else's work. The admin sees the reports.
5. **Racing on it.** See below.
6. **A new version.** The sender changes theirs from *Your mods*. The version that is up stays up until the admin has looked.
   A new file needs a new version number. Apps then show UPDATE.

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

- **A stage** can be in rallies, championships, cups, 1V1s, custom events and time trials once its route is known: the first
  clean run on it by anyone with the app gives it. Until then its card says so, and *Rally ready only* on `/mods` leaves it out.
  It's listed under its place, with the mod's name.
- **A car** can be a rally's one car once the admin has cleared it (`--events on`, or *Clear it for online events* on the Mods tab). For that the
  form asks for its id in the game's list of cars, the name it reports while driving, and its class. A new file takes the
  clearance back until the admin gives it again.
- **DRIVE** on an event with a mod the driver doesn't have offers to install it first.
- The dailies, ranked and CAREER never use them: not everyone has them.
- A mod taken off the site can't be picked for a new event. Events already made on it keep their stages' names and results.

## Moderation

The admin page's Mods tab, or:

```bat
python tools/admin.py mods                    :: waiting to be published (also: flagged, published, rejected, hidden, all)
python tools/admin.py mod 12 publish --file C:\Downloads\hill.zip
python tools/admin.py mod 12 reject "The link asks for a password"
python tools/admin.py mod 12 set --link https://... --events on
python tools/admin.py mod 12 clear            :: its reports looked at
python tools/admin.py mod 12 hide "Someone else's work"
```

Before publishing: does the link give that very file, does the game start with it, is the sender its author (or may they share
it), and is a car fair in its class? The checksum says the file is the one you looked at; it doesn't say the file is good.

## Code

| | |
|---|---|
| `server/src/mods.js` | The API, the form's rules, the ratings and reports, the admin's side |
| `server/src/modset.js` | The published mods as the rest of the server looks them up (which mod a stage or a car is of) |
| `server/src/modspage.js`, `modfile.js` | The `/mods` page; reading a file in the browser |
| `server/migrations/0108_mods.sql` | `mods`, `mod_shots`, `mod_votes`, `mod_flags` |
| `client/acr_daily/drivermods.py` | Installing, updating and removing one |
| `client/acr_daily/community.py`, `downloads.py`, `communityui.py` | Downloading it, its row in DOWNLOADS, asking before DRIVE |
| `server/test/mods.test.mjs`, `client/tests/test_drivermods.py` | The tests |

The migration goes in before the server that uses it: Actions → *deploy*, with `0108_mods.sql` as its migration.
