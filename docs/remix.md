# ACR Remixer

[ACR Remixer](https://github.com/vale981/acr-remixer) (by hiro98 and contributors, GPL-3.0-or-later) cuts the game's
stages into pieces and joins them in a new order, so every seed is a stage nobody has driven. It runs on the player's
PC, from the player's own copy of the game: nothing of the game's is downloaded or uploaded. ACR Daily uses it in
two places: remixed stages in events, and the licence tests.

REMIX, a hardcore daily on a new remixed stage every day, ran from 2 to 15 December 2026 and has ended. Its stages are
still in the ranking below.

## Remixed stages in events

Rallies, championships, cups, 1V1s, custom events and private time trials can all use a remixed stage. The organizer
picks the game stage, a seed (up to six digits, or one drawn at random) and a length. The stage becomes a route of its own on the server (`Greece Elatia · remix 418302 · 6.0 km`) and from then on works like
any other stage. Each driver's app builds it before DRIVE (a minute or two), or when they register for a custom event: it
restarts the game with the stage in `Content\Paks\~mods`. The same three numbers and remixer version make exactly the
same stage on every PC. It can be cut from Hafren South, Hafren North, Elatia, Loutraki, Munster, Saverne, Vargasen,
Fredriksberg and La Bollène; Sisteron doesn't build.
`server/src/remixstages.js`.

## Stage scores and the community page

After a run on a remixed stage, the post-race interview asks for a score from 1 to 10. Only remixed stages are scored,
and only by drivers who drove them. The best-scored stages are listed on the website's `/remixer` page and in the game
under COMMUNITY › ACR REMIXER, each with its map, seed and length. DRIVE IT makes a rally of a stage you like, for you
and anyone you invite. `server/src/stagevotes.js`, `remixerpage.js`.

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
- The server decides which version builds a new remixed stage (`HC_REMIXER`, see [../SETUP.md](../SETUP.md)); the stage
  keeps that version.
- A version that only makes the same stages faster is used in the older one's place (`remix.MADE_BY`): the stages stay
  the older version's, so nobody builds one again. 0.4.5-acrd.17 does that for acrd.15 and acrd.16.
- BUILD ALL makes up to three stages at once, as many as the PC's threads and free memory allow (`remix.at_once`).
- Licence stages stay installed, all 75 if a player builds them (`remix.LC_KEEP`, about 90 GB). Their big files are only in
  the game's `~mods`; the app keeps each one's layout and offset (`remix._once`). ✕ in the launcher's DOWNLOADS takes a
  licence out (`remix.take_out`).
- For development, `ACR_DAILY_REMIXER` points the app at a remixer command line of your own (for example
  `python -m stagegen.cli` with `PYTHONPATH` set to the source).

The licence tests use the remixer's pace-notes mode, where a road is written as notes (`100 R1 80 L1 tightens 80`)
between a real stage's start and finish. See [career.md](career.md).
