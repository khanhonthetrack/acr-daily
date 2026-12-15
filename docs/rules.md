# Rules and timing

How a run is timed, what counts, and what turns a run into a DNF. The website's guide (<https://acrdaily.com/guide>)
says the same in fewer words.

## The basics

- **The game's own time.** Every result is the game's: its stage time plus its penalties (respawns, cuts, jump
  starts), including a penalty it gives just after the finish line. ACR Daily never adds penalties of its own to a
  normal run.
- **Rally Weekend only.** Dailies, the time trial, events and ranked sessions are all Rally Weekends in the game, and
  only runs in that mode count. Licence tests are the exception: they are Single Rally Stages.
- **Only stages ACR DAILY took you to.** DRIVE (or CONTINUE) sets the stage up and takes the game there, and the mod
  remembers that until the game is back in its main menu. A Rally Weekend you set up by hand in the game's menus never
  counts, even with exactly the daily's settings. The start line says so in red: NOT SET UP BY ACR DAILY.
- **The event's settings, unchanged.** Before the start the app compares the game with the event: the game mode, the
  race settings (damage, wear, failures, respawn, penalties, Hardcore Mode), the driving aids the event forbids, and
  the camera for a cockpit-only event. Anything wrong is listed in red and the run won't count until it's fixed
  (usually by pressing DRIVE again). Changing any of them during the stage is a DNF. See
  [hardcore-and-assists.md](hardcore-and-assists.md) for what the mod reads.

## Judging a run

The app reads the game's telemetry 20 times a second and decides (`client/acr_daily/judge.py`):

| | |
|---|---|
| Start | The run starts when the stage clock starts, on the right stage in the right car, within 60 m of the route's start. A clock already running when the app first sees it doesn't count. |
| Finish | The clock stops within 80 m of the route's end while the car is still rolling. |
| Route | The car has to pass within 40 m of at least 90 % of the route's checkpoints (one every 100 m). Otherwise the run is INVALID. |
| Pause | Clock frozen and the car still: paused. A pause can last 15 minutes. |
| DNF | A restart (the clock going back), retiring, quitting, the stage or car changing, or the clock frozen away from the finish for 30 seconds while the car moves or the game is gone. |
| Resets | Counted for the record. The game's own respawn penalty is already in its time. |

Every route comes from a driven run: the first clean run on a stage with no route is sent by the app, checked by the
server (plausible length and speed, no jumps) and becomes that stage's route. Routes read from the game's files
(`tools/gamefiles`) stand in until then.

## When the time is sent

After the finish the game saves its result on the results screen, a few seconds after the line. The app sends that
result, so a penalty given just after the line counts. If the game saves nothing:

1. **The time at the finish line.** The mod reads the stage clock and the game's penalties as the car crosses the
   line. That goes instead once the game has left the stage, or 90 seconds after the finish if the game froze there.
2. **The app's own stage clock.** If even that is missing (the game closed or crashed before the line could be read),
   the app's clock is sent, but only for a run without respawns: the game's penalty is then nearly always zero. With
   respawns the penalty can't be known, so the run is a DNF. The admin can put such a run back on the board
   (`admin.py reinstate`).
3. **A replay.** The server follows every counted run while it's driven and can take a DNF back by itself when the
   replay proves the finish. See [replays.md](replays.md).

Whenever the game loses a result, the app files a bug report for the driver with the game's log and what it saw
(`client/acr_daily/gamelog.py`); the driver sees it on <https://acrdaily.com/report>.

## Dailies

Two dailies a day, SS1 and SS2, new at 00:00 UTC. Each has its own stage (never the same one twice in a day), a car
drawn from all the game's cars, and its own weather and time of day (time stands still during the run, so everyone
drives in the same light). The coming 30 days are fixed ahead.

| | |
|---|---|
| Settings | Light penalties, manual respawn on, damage on with light damage and wear, no mechanical failures. One AI car, and you're first on the road. |
| One go | Your first start is your run. Later runs are practice; the card says DRIVEN. A start that never sends a result becomes a DNF after an hour. |
| SS1 | Free. Finishing it pays 50 credits. |
| SS2 | Driven with a stake of 100 credits, placed before the first run (DRIVE asks). See [profile-and-credits.md](profile-and-credits.md). |
| Late results | A run finished just before midnight is still taken until 00:30 UTC. |
| App version | The server only takes runs from apps at or above `MIN_APP_VERSION`, from the day `MIN_APP_FROM` on, so every run on a board was judged by the same rules. Older apps show their UPDATE bar. |

The conditions aren't checked: the game doesn't report the weather or the time of day, and its air temperature can't
stand in for them (the game draws it anew each time it sets a stage up).

## REMIX

A third daily, on a stage made that morning by ACR Remixer on every driver's PC (see [remix.md](remix.md)).

- Hardcore Mode: damage, wear, failures and penalties at Realistic. No manual respawn.
- No ABS and no traction control. The starting handbrake assist is allowed.
- One go a day, and it starts when your app starts making the stage, so nobody can build it and practise first. A go
  with no result after 90 minutes is a DNF. If the stage can't be built on your PC, the go is given back (a few times
  a day at most).
- The stage, car and conditions stay hidden until you've driven it or the day is over. Finishing pays 50 credits. Not
  rated.

## CODRIVER daily

A daily for a driver and a co-driver, on stages with the game's own pace notes. Hardcore Mode is on, but manual respawn
stays allowed. You can drive it once a day as the driver and once as the co-driver. The game's own co-driver must be
off: on at the start, the run doesn't count; back on for three seconds during the stage, it's a DNF. A start without a
result after 90 minutes is a DNF, and so is a driver who leaves. Each finisher gets 100 credits. Details in
[codriver.md](codriver.md).

## Time trial

Two stages a week, TT1 and TT2, Monday 00:00 UTC to the next Monday, each with its own car and conditions and the
dailies' settings. Drive them as often as you like: only finished runs are sent and your best time is the one on the
board. After a run, leave the game's results screen (that's when it saves your time) and press DRIVE again for another
go. TT1 is free. TT2 has an entry fee, and its pot goes to the top half of the board once the week is over. A run
finished just before the close can arrive up to 30 minutes later.

Private time trials (`/tt/p/<code>`) work the same way on stages of their own, for testing a stage with a few drivers.

## Events: rallies, championships, 1V1s, cups

An event is a Rally Weekend of up to 16 stages over up to four days, driven in order, in one sitting or across several
until it closes. The game carries the car's damage from stage to stage and repairs it in the service parks.

- **One entry per driver.** Your first start of a stage is the one that counts.
- **DNF:** retiring or restarting a stage, starting a stage a second time (also after finishing it), driving a stage
  without the app watching, a run outside the event's rally, or not finishing before the event closes. With the event's
  **retirement rule** on, a DNF stays in the results instead: each stage it missed counts as that stage's slowest time
  plus the rule's minutes.
- **Stop at a service park.** The game keeps a Rally Weekend under way only when you quit from a service park. Quit
  anywhere else and it takes the rally back a few stages. CONTINUE handles that: the stages already counted are driven
  again for nothing, and the next new stage counts as usual.
- **Stewards** (an event's owner and admins) can add time penalties, disqualify an entry, take a DNF back, retire an
  entry or set a stage's time. Every decision shows on the event page with its reason.
- **Hidden set-ups.** By default an event keeps its stages, weather and times (time of day and the drivers' results)
  hidden until it ends, so nobody can practise it first. A driver sees the set-up once they press DRIVE.

Everything an organizer can set is in [competitions.md](competitions.md).

## Ranked and custom sessions

Live sessions run one car at a time, in turns. On your turn you have 20 seconds to start. A jump start counts, with
the seconds you jumped added to your stage time. Miss your turn and you go to the back of the queue; miss it too often
and you're out. Restarting, retiring or changing settings is a DNF, and so is driving a session's stage before your
own run on it. See [ranked-and-custom.md](ranked-and-custom.md).

## Licence tests

Single Rally Stages, timed by the game's clock from the start line to the finish line. Drive each test as often as
you like (RESTART after the finish); your best time goes on its board and earns a medal. A run with a respawn doesn't
count. Driving aids are free. Not rated, no credits. See [career.md](career.md).

## What the server checks

`server/src/validate.js` and `submitRun` in `server/src/index.js` take the result as the app sends it, after checking:
a signed-in Steam account that isn't banned, an event that's open (today's daily, or yesterday's until 00:30 UTC),
the right stage and car, a known status, 0 to 99 resets, a stage clock under four hours, and at most 300 runs a day per
driver. A daily's trace is kept for the counted run only, gzipped; after 14 days only each daily's top three keep
theirs. Traces feed the run viewer (`/run/<id>`), the split standings, the live gap to the leader and the stats pages.
They aren't judged.

The server used to re-run the app's rules on the trace and test whether it looked like a real car (`realism.js`).
Those checks refused real runs and were removed. What remains is visible evidence: every counted run has a public
viewer page with a **Report this run** button, replays can be shared, and the admin reviews reported runs (see
[admin.md](admin.md)).
