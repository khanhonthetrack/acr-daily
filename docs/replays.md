# Replays

Every run is kept on the driver's PC as a replay. A replay can be watched again in the game, sent to the server, shared
as a public page, and it can prove a finish the game lost, which takes the DNF back without anyone having to ask.

In the game, replays are under WATCH › REPLAY: the list (all, counted, starred, sent to me), the selected one's time,
checks and stats, and WATCH IN THE GAME, SEND (private: you, the admin and your event's stewards), SHARE (a public
link, copied for Discord), STAR and DELETE. OPEN A CODE opens someone else's replay; OPEN FOLDER is where a received
file goes (`replays\import`). CHECK MY DNFS asks the server whether any of your DNFs can be taken back.

## Why not the game's own replay

The game records a replay in memory (the Replay button after a run), but its menus can't save one, the format is
Kunos' own and only the game can read it, and nothing in it can be checked by a server. So ACR Daily keeps its own: the
car's pose and dash from the telemetry the app already reads. It plays back in the game through WATCH (a real car moved
by the mod, with the TV cameras), and on the website on the stage's map.

## The file

`%APPDATA%\ACR Daily\replays\*.acrreplay`, gzipped JSON:

| Part | What |
|---|---|
| `head` | Driver, kind (`daily`, `event`, `tt`, `practice`), ref (`2026-11-26/1`, `event:<id>:<stage index>`), track, car, the game's stage and car ids, status, the clock at the finish (`finMs`), resets, the game's penalty, and the car's damage at the line. |
| `rows` | `[clockMs, x, y, z (cm), heading, pitch, roll (1e-4 rad), km/h × 10, gear, rpm, throttle, brake (0–1000), steering (−1000..1000), airborne]`, one every 100 ms of stage clock, integers only. A five-minute stage is about 55 KB. |
| `live` | `{rid, nonce, commits: [[count, hash]]}` when the server followed the run (below). |
| `sig` | Ed25519 over `sha256("acr-replay/1\n" + canon(head) + "\n" + sha256(rows) + "\n" + rid)`, made with the PC's own key (`replay-key.json`, created once; `ed25519.py` is pure Python). |
| `stamp` | The server's verdict once it has checked the replay: `{code, verdict, at, mac}`. |

`canon` is `json.dumps(sort_keys=True, separators=(',', ':'), ensure_ascii=True)`; the server has the same function
(`server/src/replays.js` `canon`). `server/test/fixtures/replay-py.acrreplay` is made by the Python code and checked by
the JavaScript tests.

The newest 100 are kept (SETTINGS › Replays: 25 to 500, or off). Starred replays and ones sent to you are never
dropped. A run under way is written to `recording.part` every 5 seconds, so a crash keeps it.

## The proof

1. **Begin.** As a counted run starts (a daily, an online rally's stage), the app calls `POST /api/replays/begin` with
   its public key. The server answers with a run id and a nonce, keeps the key with the driver, and notes its own clock.
2. **Commits.** Every 10 seconds while the stage runs, and at once at the finish line, the app sends the hash of the
   rows so far, chained from the nonce: `h₀ = sha256("acr-replay-chain|rid|nonce")`,
   `hₖ = sha256(hₖ₋₁ + "\n" + rows since)`. The server keeps each commit with its own clock, in order only, once each,
   for four hours.
3. **Upload.** The server recomputes the chain from the file's rows and checks that it matches every commit, that no
   commit's stage clock is ahead of the server's clock since the begin (5 s of slack), that the finish is inside what
   was committed at the line, that the signature matches the key the run began with, and that the head matches the run.
4. **The road.** The rows are checked against the stage's route: it starts at the start and reaches the end, passes at
   least 98 % of the checkpoints, spends no more than 3 seconds over 30 m off the road, never covers the road faster
   than the car moved (a cut), never goes faster than 330 km/h, and its jumps (respawns) agree with the resets counted.

The verdict is `refused` (the signature, the chain, the timing or the head failed), `clean` (everything holds) or
`review` (anything else: no route, not followed live, a flag on the road).

What this proves: the replay was recorded while the stage ran, by this driver's app, wasn't edited or sped up
afterwards, and is a clean drive of the whole road. What it can't prove is that the PC itself is honest: someone could
modify the open-source app to feed it a fake run in real time. That's the same bar the normal result has, since the
game's save is on the player's PC too. Every DNF taken back stays on the admin's and stewards' lists with the replay
attached.

## DNFs taken back automatically

`GET /api/replays/wanted` tells the app which replays the server wants. The app asks at start, 40 seconds, 2.5 minutes
and 6.5 minutes after a counted run, and then every 10 minutes.

- **A daily.** A DNF whose result the game lost (it closed, never saved, or the stage was restarted from the results
  screen), with the same stage clock as the replay's finish (±1.5 s). With a clean replay, the run goes back on the
  board: the clock plus the game's penalty, or 10 seconds per respawn if the penalty isn't known. The run is flagged
  `reinstated by replay <code>` and stays on the admin's DNF list.
- **An online rally** (championship, rally, cup, 1V1). A DNF on that stage, on the driver's first start of it. With a
  clean replay, the stage time is set by "replay check" (the finish plus the penalty), the entry goes on to the next
  stage, and the decision shows on the event page. An unknown penalty with resets goes to the stewards instead.
- At most five DNFs a week per driver are taken back this way. More, or a replay that isn't clean, goes to review on
  the admin page, and the rally's owner gets an inbox notice with the link.

## Every way a finish gets lost

| What went wrong | What happens |
|---|---|
| The game hangs on a loading screen, or closes, after the finish | The finish was committed at the line. The server asks for the replay and takes the DNF back. |
| The game freezes at the finish line before the app saw the finish | The app keeps a last row at the clock where it stopped. If the committed rows reach the road's end with every checkpoint passed, the DNF is taken back. |
| The connection drops mid-stage | Commits go out in order from their own thread and are retried until they get through. Late commits still count. |
| The connection is down at the start | The begin is made late and the server follows the run from that point. Up to 5 minutes into the stage, the DNF is still taken back automatically; later, it goes to review. |
| The app closes or crashes with commits unsent | At the next start the app sends them from the replay file. A counted run that never began is begun from its file, followed only from its end, so it goes to review. |
| The finish reaches the server more than 3 minutes late | It goes to review, never back automatically: its rows could have been made in the meantime. |
| No result ever comes from the app | 30 minutes after the start, if the finish is on the server and nothing for that run is waiting on the PC, the replay stands in. |
| A DNF the driver earned (a restart after the finish, settings changed, disqualified, retired by the stewards, missed) | Never taken back. Only listed reasons are. |
| A second attempt | Only the first start of a stage or daily can be proven. |

When an online rally's stage is taken back, the car's damage at the line (from the replay) is kept on the entry, and
CONTINUE goes on from the next stage with that car.

## Stewards and admins

- On an event's page, the stewards' form has **Ask for the replay** (a driver and a stage). The driver's app sends it by
  itself, or asks first (SETTINGS › Replays). The steward gets an inbox notice with `/r/<code>`, and the request is
  listed among the decisions. If the app has no replay of that stage, the steward is told.
- **Replays sent** on the event page lists every replay sent for it. A replay sent for an event is private to its
  driver, the admin and the event's owner and admins.
- The admin page's DNFs tab lists every replay sent, its verdict, what it did and the notes.

## Sharing

A replay of a stage that still counts can't be made public until it no longer does (a daily after its day, a rally
after it closes), so nobody's line can be copied while it matters.

`/r/<code>` on the website plays the run on the stage's map (0.5× to 16×, scrub, click the map to jump), with speed and
pedals under it, the checks with any cuts circled, and **race it against another replay** by its code: both cars, both
speed traces, and the gap at the same place on the road. It also offers the file to download and the link to copy. A
public replay's link shows the driver, stage and time where it's posted.

Limits: 1.5 MB per file, 40 files per driver on the server. Shared replays are kept 90 days, proofs a year.

## Watching in the game

`replayplay.ReplayDriver` is a live driver with the viewer's own clock. While a replay plays, WATCH follows only it;
`ghostui` sends it to the mod like a live driver, plus a playback rate, and the mod's path clock runs at that speed, so
0.25× to 8× and pause stay smooth. In the spectator menu (Select): play/pause, speed, camera, graphics and splits.
Left and Right outside the menu skip 10 seconds back or forward.

Tests: `server/test/replays.test.mjs`, `client/tests/test_replays.py`, and an end-to-end run of the app's real code
against the Worker's (`client/tests/e2e_replays.py` with `server/test/harness_replays_e2e.mjs`).
