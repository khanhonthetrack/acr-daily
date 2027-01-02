# When the database is busy

On 1 January 2027 D1, the site's one database, refused questions for hours ("D1 DB is overloaded", #257, #258): one request in five failed in the
evening's rally. What the limit is, how to see it coming, and what to do.

## The limit

One D1 database answers one question after another. What counts most is how many **calls** it gets a second, less how large the answers are, and hardly how
long the SQL takes (that was 17 % of the time). Measured over 765 minutes, 30 December to 1 January:

| calls served a second | requests that failed |
| --- | --- |
| under 220 | 0.2 % |
| 240 to 260 | 1.4 % |
| 280 to 300 | 5 % |
| 320 to 340 | 16 % |
| 346 | the most it ever served |

**Stay under 220.** No paid plan raises it. A `batch` is one call however much is in it, so asking together is the cheapest fix; whether D1 minds a batch of
twelve more than a single question has not been measured.

A refused call never ran, so it may be asked again, a write too. After any other error (a timeout, "Network connection lost") nobody knows: never ask a
write again then.

## How to see it

- **The alarm** (`server/src/loadalarm.js`). Over 2 % of requests failed in each of the last two runs of the 5-minute cron: one message in the staff's
  Discord channel, and one when it is over, never two within 30 minutes. If the database answers the check nothing at all for half a minute, it says so at
  once. To turn it on: a channel that @everyone can't see and the bot can (see it, send messages, read its history), best one of its own, as the alarm looks
  there for what it said last; then its id in `ALARM_CHANNEL` (`server/wrangler.toml`). It is worked out from a sample: every two minutes one instance of
  the Worker in each location writes down what it counted. The log has a line every five minutes either way: `load {"n":…,"bad":…,"busy":…}` (requests,
  failed, of those refused by the database).
- **Now, in numbers**: `python tools/dbload.py`. Calls a second from Cloudflare (a few minutes late, without what was refused), then half a minute of the
  log: what share failed, and which routes ask most (one request in `DB_METER` says what it asked).
- **Before a deploy**: `server/test/budgets.test.mjs`, in `npm test`, has the calls of the most asked routes as upper limits. Over one: ask together
  (`env.DB.batch`) or keep what is the same for everybody near the askers (`nearby`, `server/src/cache.js`). Under one: write the new number in.
- **Before a big evening**: `node test/sim/evening.mjs` in `server/`, so many apps and full sessions against a database in memory, with the apps' real
  intervals. It prints calls a second by route, also for another version or other settings (`--vars`).

How far to trust the simulator, for 450 apps and a session of 58 drivers half an hour in:

| | calls a second | a request | requests a second |
| --- | --- | --- | --- |
| simulated, the Worker of that evening (23fa9498) | 390 | 4.7 | 82 |
| measured that evening, 20:40 UTC | 330 to 360 served, 8 % more refused | 4.1 to 4.4 | 95 |
| simulated, after the first changes (d515d909) | 249 | 3.1 | 80 |

So it is 8 to 18 % above what was served and close to what was asked for, the refused calls included. That is partly luck: it has fewer requests than there
were (no website pages, no starting apps) and more calls in each (none is cut short by a refusal). Good for comparing two versions; for the real figure
allow a fifth either way.

## What to do, and when

All but the last take effect with `npx wrangler deploy` in `server/`. A deploy empties every instance's memory, so the load goes up for a minute: change what
you need in one go, look again after 15 minutes, and put it back the next day.

| | When | What it does | What it costs |
| --- | --- | --- | --- |
| `SHED` (`wrangler.toml`) | The alarm, and a ranked session under way or soon | The addresses listed answer "busy" at once and ask nothing. Start with `/api/career,/api/replays/wanted,/api/stats`, then add `/api/community,/api/copilot,/api/tt`. Starts, finishes, sign-ups, sessions and a driver's events can't be closed | Those pages don't load |
| `LIVE.pollS` (`server/src/liverallies.js`) | Most of the calls are `GET /api/liverallies/<series>/<start>` | How often an app in a session asks again. Raise `running`, `signup` and `idle` first, then `far`. Apps follow with their next look | The start list is older. Leave `turn` (2 s): drivers would see their turn late |
| `LIVE_SEND_S` | `POST …/live` is high, a hundred and more on a stage | A driver's position every so many seconds: 10 halves it. Little to win since a position is one call | The cars on the website's maps are further behind |
| `LIVE_POLL_S`, `LIVE_IDLE_S`, `BOARD_S`, `BOARD_IDLE_S` | `GET /api/live`, `/api/tt/live` or `/api/leaderboard` are high | How often maps and boards are asked for. The apps take all these times over within 10 minutes | Maps and boards are older |
| `BUSY_GET_TRIES = "1"` | Only **under** 220 calls a second, when a few ranked looks still fail | Those are asked once more | 2 to 5 % more calls: never during an overload |
| Read replicas | The load stays over 220 after all that | Copies of the database in other regions answer the reads, each with a limit of its own. Free; off so far | Needs code first: only what is asked through `env.DB.withSession` goes to a copy, and a copy can be a moment old: never for sign-in, turns or results. Switch it on in a quiet hour, not together with a deploy |

What they give in the simulator's evening (249 calls a second after the first changes): `SHED` with the addresses above 45 less; `pollS` doubled but for `turn`
35 less; `LIVE_SEND_S = "10"` 6 less. Three sessions of 100 drivers at once, with 500 apps, come to 658: three times the limit, and no lever here makes up
for that.

What doesn't help: memory in the Worker (some 900 instances, each with six requests a minute: nearly every one finds its memory empty), and asking polls or
positions again after a refusal, as the next one comes anyway. Smaller answers help a little: at 300 calls a second 4 % failed instead of 8.

## What it costs: rows read

D1 is paid by the row read ($0.001 a million after 25 billion a month), and nothing else on the bill grows as fast: a question that counts through a whole
list costs twice as much with twice the drivers, and is asked twice as often. On 2 January 2027 seven of them were 70 % of all rows. Now each is asked once
for everybody and kept (`cached`, `server/src/cache.js`):

| | at most every | where |
| --- | --- | --- |
| a driver's place in the ranking, both kinds | 5 min | `rating.js` `worldPlaces`, `bothPlaces` |
| the countries on the ranking page | 10 min | `drivers.js` |
| leagues and rallies with their numbers | 2 min, at once for whoever changes one | `leaguesapi.js` `leagueLists` |
| how many have started each event | 1 min | `leaguesapi.js` `startersOf` |
| how many passed each licence test | 10 min | `licences.js` |
| the career's groups | 5 min | `career.js` `groupsSeen` |

Together at most 15 million rows a day, however many drivers there are; they read several hundred million before. A driver's own rating, times, leagues and
entries are never kept this way. Before adding a `COUNT(*)` to an answer: does it read a list that grows with the drivers? Then keep it too.
