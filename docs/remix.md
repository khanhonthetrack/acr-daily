# ACR Remixer

[ACR Remixer](https://github.com/vale981/acr-remixer) (by hiro98 and contributors, GPL-3.0-or-later) cuts the game's
stages into pieces and joins them in a new order, so every seed is a stage nobody has driven. It runs on the player's
PC, from the player's own copy of the game: nothing of the game's is downloaded or uploaded. ACR Daily uses it
for the licence tests (see [career.md](career.md)).

Remixed stages in events, REMIX (the hardcore daily on one) and the `/remixer` page of best-scored stages were removed on
22 December 2026. Nothing new can take a remixed stage (`server/src/remixstages.js`). The last event with
one ended on 28 December 2026, so from app 0.2.36 on the app can't make one any more, and takes the ones it had put in the
game off the PC (`remix.drop_events`). Their results and routes stay on the website. The app has one build of the
remixer (`remix.VERSIONS`), the one the licences are made with; the older ones were dropped on 29 December 2026.

## ACR Daily's build of the remixer

`remixer/` holds ACR Daily's copy of ACR Remixer: the upstream's backend with fixes from players' reports on remixed stages and
the licence tests (invisible walls, props without collision, gaps at the joins, finish lines and stop controls on
generated roads). It's a separate GPL program, not part of the MIT app. What changed and from which upstream commit is
in [remixer/ACRDAILY.md](../remixer/ACRDAILY.md).

- `.github/workflows/remixer.yml` builds `stagegen-backend.exe` on GitHub's Windows runners and publishes it as a
  release tagged `remixer-v<version>` (from `remixer/VERSION`). A published version is never rebuilt, so any change
  needs a new version.
- The app knows the builds it shipped with (`remix.VERSIONS`) and learns newer ones from the server's
  `/api/remixers`, downloading each from this repository's releases and checking its size and SHA-256. A new remixer
  reaches players without an app update.
- The server decides which version builds the licence tests (`LC.build` in `server/src/licences.js`).
  A newer build that makes the same roads can take its place in the app alone (`remix.MADE_BY`: from app 0.3.1 on, acrd.21
  makes the stages asked for as acrd.19), so the stages players already have are kept.
- BUILD ALL makes up to three stages at once, as many as the PC's threads and free memory allow (`remix.at_once`).
- Licence stages stay installed, all 75 if a player builds them (`remix.LC_KEEP`, about 90 GB). Their big files are only in
  the game's `~mods`; the app keeps each one's layout and offset (`remix._once`). ✕ in the launcher's DOWNLOADS takes a
  licence out (`remix.take_out`).
- For development, `ACR_DAILY_REMIXER` points the app at a remixer command line of your own (for example
  `python -m stagegen.cli` with `PYTHONPATH` set to the source).

The licence tests use the remixer's pace-notes mode, where a road is written as notes (`100 R1 80 L1 tightens 80`)
between a real stage's start and finish. See [career.md](career.md).
