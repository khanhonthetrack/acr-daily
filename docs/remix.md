# REMIX and ACR Remixer

[ACR Remixer](https://github.com/vale981/acr-remixer) (by hiro98 and contributors, GPL-3.0-or-later) cuts the game's
stages into pieces and joins them in a new order, so every seed is a stage nobody has driven. It runs on the player's
PC, from the player's own copy of the game: nothing of the game's is downloaded or uploaded. ACR Daily uses it in
three places: the REMIX daily, remixed stages in events, and the licence tests.

## The REMIX daily

A third daily next to SS1 and SS2, on a new stage every day. It's the hardcore one: Hardcore Mode, no manual respawn,
no ABS or traction control, one go. The full rules are in [rules.md](rules.md#remix).

A day is three numbers: the game stage it's cut from, a seed and a length (3.5 to 6 km). With the same three numbers
and the same remixer version, every PC builds exactly the same stage, with the same name in the game
(`SG<seed>L<length><stage>`). The numbers are only sent to a driver's app when it starts their go, so nobody can build
the stage early and practise it.

Pressing DRIVE on REMIX:

1. starts your go;
2. builds the stage into `%APPDATA%\ACR Daily\remix` (a minute or two; the first time, the app also downloads the
   remixer);
3. closes the game if it's running, installs the stage into the game's `Content\Paks\~mods`, and makes ACR Daily's
   stage list again so the new stage shows next to every other installed set;
4. starts the game and sets the stage up as usual.

The stage, car and conditions stay hidden ("?") until you've driven it or the day is over. The board, the map (sent by
the first app that built the stage) and the drivers on it live are visible to everyone from the start. If the stage
can't be built on your PC, the go is given back.

The stages it cuts from: Hafren South, Hafren North, Elatia, Loutraki, Munster, Saverne, Vargasen and
Fredriksberg. La Bollène is offered for events only; Sisteron doesn't build.

Code: `server/src/hardcore.js` (the day, its board and its rules), `client/acr_daily/remix.py` (running the remixer),
`ig_daily.py` (the card).

## Remixed stages in events

Rallies, championships, cups, 1V1s, custom events and private time trials can all use a remixed stage. The organizer
picks the game stage, a seed (up to six digits, or one drawn at random) and a length. The stage becomes a route of its own on the server (`Greece Elatia · remix 418302 · 6.0 km`) and from then on works like
any other stage. Each driver's app builds it before DRIVE, or when they register for a custom event.
`server/src/remixstages.js`.

## Stage scores and the community page

After a run on a remixed stage, the post-race interview asks for a score from 1 to 10. Only remixed stages are scored,
and only by drivers who drove them. The best-scored stages are listed on the website's `/remixer` page and in the game
under COMMUNITY › ACR REMIXER, each with its map, seed and length. DRIVE IT makes a rally of a stage you like, for you
and anyone you invite. `server/src/stagevotes.js`, `remixerpage.js`.

## ACR Daily's build of the remixer

`remixer/` holds ACR Daily's copy of ACR Remixer: the upstream's backend with fixes from players' reports on REMIX and
the licence tests (invisible walls, props without collision, gaps at the joins, finish lines and stop controls on
generated roads). It's a separate GPL program, not part of the MIT app. What changed and from which upstream commit is
in [remixer/ACRDAILY.md](../remixer/ACRDAILY.md).

- `.github/workflows/remixer.yml` builds `stagegen-backend.exe` on GitHub's Windows runners and publishes it as a
  release tagged `remixer-v<version>` (from `remixer/VERSION`). A published version is never rebuilt, so any change
  needs a new version.
- The app knows the builds it shipped with (`remix.VERSIONS`) and learns newer ones from the server's
  `/api/remixers`, downloading each from this repository's releases and checking its size and SHA-256. A new remixer
  reaches players without an app update.
- The server decides which version builds each day's stage (`HC_REMIXER`, and `HC_REMIXER_NEXT` with
  `HC_REMIXER_NEXT_FROM` for a newer one the apps that can fetch it should use; see [../SETUP.md](../SETUP.md)).
- For development, `ACR_DAILY_REMIXER` points the app at a remixer command line of your own (for example
  `python -m stagegen.cli` with `PYTHONPATH` set to the source).

The licence tests use the remixer's pace-notes mode, where a road is written as notes (`100 R1 80 L1 tightens 80`)
between a real stage's start and finish. See [career.md](career.md).
