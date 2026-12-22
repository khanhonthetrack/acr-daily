# RANK

A number of its own beside the dailies' rating (22 Dec 2026). `/ranking` has two tabs, RATING and RANK (`?tab=rank`). The driver
page and the app's PROFILE show the number, the place in the world and its graph, as for the rating.

## What counts

- Every hourly RANKED session and every World Rally Series session (each of a weekend's six on its own), starting from
  `RANK_FROM` on (`server/wrangler.toml`). Nothing before it is counted.
- 6 or more signed up when registration closes. Email accounts count as everyone's (since 22 Dec 2026).
- CUSTOM and special events never count.

## How it moves

- Everyone starts at 1200; it never resets. The maths is the rating's (`server/src/rating.js`: iRacing's iRating).
- The places are the session's results. RANKED: finishers by time, everyone else last together. World Rally Series: its own table,
  where a stage not finished counts as 30:00, so a DNF is placed by how far it got.
- Signed up and never started: last.

## When

The cron (`rankTick`, every 10 minutes) takes a session 35 minutes after it closes, once late results can no longer arrive, the
first closed first, each once (`rank_done`). A result changed by hand after that does not move RANK.

## Code

- `server/src/rankpoints.js`; tables `rank_ratings`, `rank_history`, `rank_done` (`migrations/0101_rank.sql`).
- `GET /api/ranking?kind=rank`, `GET /api/v1/ranking?kind=rank`; a driver's `rankRating`, `rankHistory`, `rankOn` and each ranked
  result's `rankDelta` (`/api/drivers/<id>`); a session's `rankRule` {min, have} (`/api/liverallies/...`).
- App: `ig_profile.py`, `profileui.py`, `liverally.rank_line`.

**Deploy:** apply `0101_rank.sql` to the live database before deploying the server (the driver page reads the new tables).
