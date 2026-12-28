# World Rally Series '27

ACR DAILY's season championship for the World Rally Cars. Its sessions run as ranked ones (see
[ranked-and-custom.md](ranked-and-custom.md)): register, the start list comes out, cars start one at a time.

## The year

Four seasons of 12 weekends, a week off between them, on CAREER's Road to Pro weeks (Tuesday to Monday from Tue 5 Jan 2027,
week 13 off): each event is that week's Friday to Sunday, and both are off the same week.

| Season | Weekends |
|---|---|
| Preseason (points and standings for practice; no trophies or badge) | 18–20 Dec (Gravel Shakedown: Wales → Greece), 25–27 Dec (Christmas Snow Rally: Sweden → Monte Carlo), 1–3 Jan (New Year Rally: Alsace) |
| Season 1 | 8 Jan – 28 Mar 2027 (off 2–4 Apr) |
| Season 2 | 9 Apr – 27 Jun 2027 (calendar to come) |
| Season 3 | 9 Jul – 26 Sep 2027 (calendar to come) |
| Season 4 | 8 Oct – 26 Dec 2027 (calendar to come) |

## The rules

- **One event a weekend**, driven in **six sessions**: Friday, Saturday and Sunday at 12:00 and 20:00 UTC. Same stages,
  weather and time of day in all six.
- **Registration** opens 30 minutes before each session (in the app or on the event's page). Enter as many as you like.
- **The itinerary** (stages, weather, time of day) is out on the event's Friday at 00:00 UTC.
- **Three days, six stages:** day 1 SS1–SS3; day 2 opens with a **short service park** (the game's Short: 30 min of
  repair time), SS4–SS5; day 3 opens with a **long service park** (Long: 90 min), then **SS6, the power stage**. When an
  event uses two countries, it changes country at the short service park. Some stages come back for a 2nd pass.
- **SS6 is a rally of its own in the game** (stage flag leg): finishers move on to it as to any next leg; a driver who
  **retired** in SS1–SS5 presses **BACK FOR SS6** (POST /api/liverallies/<key>/<hour>/rejoin): their entry runs again
  from SS6, each stage they didn't finish gets 30:00, and they join SS6's queue after the long service park's break. A
  driver who finished SS5 but **missed their SS6 start** has the button too: back in the queue, the car as it was. Once
  only; not after a DSQ or for someone who never started. A session stays under way while someone can still come back.
- **Breaks:** 2 minutes after each stage, 5 minutes at each service park.
- **Cars:** Peugeot 206 WRC or Citroen Xsara WRC, one table. **Hardcore Mode on, no ABS, no traction control**, the
  game's Complete start (as in every ranked session: [hardcore-and-assists.md](hardcore-and-assists.md)).
- **A stage you don't finish** (retired, restarted, not driven) counts as **30:00**. A start left unfinished still counts.
  A disqualified start counts every stage as 30:00. Registering and not starting is not a start.
- **Several starts in one event:** one or two, your best total counts; three or more, the average of all of them.
- **Points** to the top 100 of each event: 100, 90, 82, 76, 71, 67, 64, 61, 58, 55, then one less a place (50th: 15), then one less
  every five places (51st to 55th: 10, 96th to 100th: 1).
  Equal scores share a place.
- **Power stage points:** SS6's top 20 get 20 down to 1, from each driver's best SS6 of the weekend (any start, one
  back after retiring too). An event's points = its place's points + these.
- **Season standings:** your best 8 of the 12 events. Ties: most wins, then most 2nds, and so on, then all points.
- **Prizes:** 50 credits for every finished start (preseason too), a trophy on your driver page for each event won (and
  2nd/3rd), a 🏆 badge for the champion.
- Not counted for the daily rating.

## Pages

- `/wrs` (and `/wrs?season=N`): the series, this weekend's sessions, the calendar, the standings, how it works.
- `/wrs/s1r03`: an event: poster, facts, its six sessions (register here), the itinerary once out, the classification.
- `/api/wrs`, `/api/wrs/<s1r03>`: the same data as JSON.
- RANKED (website and app): one card for the round's next session, from its week's Monday 00:00 UTC (`WRS.listAheadMs`;
  the stages still only from Friday 00:00). The home page's strip: a preseason event's from Monday too, to `/wrs`; a season's from Friday.

## Code

- `server/src/wrs.js`: the calendars (`CALENDARS`, each stage a game stage id, its weather and time of day), the
  seasons, the session keys (`wrs<season><round><slot a-f>`, e.g. `wrs101a`; holder league `wrs1r01`), the scoring.
- `server/src/wrsapi.js`: the API, the awards (`wrsTick`, every 30 minutes from the cron: `wrs_awards`, migration 0085),
  the driver page's trophies.
- `server/src/wrspage.js`: the pages.
- `server/src/liverallies.js`: the sessions are special events (`seriesOf`, `specialsAt`); `drawSession` takes the
  round's fixed stages (`s.fixed`); `timingOf(ev).breaks` gives the service park its 5 minutes.
- Art: `tools/wrs_art` (art.html drawn by headless Edge: `node make_data.mjs <routes.json>`, then `.\render.ps1`).
  Posters show each place's whole road network, never the event's stages (they stay secret until the itinerary).
  The website loads them from `brand/wrs` on GitHub (`WRS_ART` to point elsewhere); the app has `series/wrs.png` and
  `series/wrs-logo.png`.

## A new season's calendar

Add `CALENDARS[n]` in `wrs.js` (12 events, 6 stages each, the service park before SS4; two countries only if they
change at the service park), run `make_data.mjs` and `render.ps1` for its posters, commit `brand/wrs/s<n>r*.jpg`.
The preseason tests the set-up: both events change country at the short service park, SS3 is SS1 again (a 2nd pass in one Rally Weekend) between them a long SS2, and SS6 is a stage of its own. Check in the game that all of it works (the Short/Long parks, the 2nd pass, SS6's own rally, BACK FOR SS6) before Season 1 relies on it.
