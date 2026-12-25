# WATCH, TV and commentary

WATCH in the game has three tabs: **LIVE**, **REPLAY** and **INTERVIEWS**. Nothing you drive while watching counts.

## LIVE

Everyone on a stage right now: the dailies, the time trial, championships, ranked and custom sessions. Pick one and the
game sets the stage up and puts its camera on the drivers, who appear as real cars in their own liveries; you hear the
followed car's engine. They're shown five seconds behind real time, so their cars move smoothly.

- **Cameras**: roadside TV cameras placed along the road ahead, in-car, cockpit, onboard, bonnet, wheel, helicopter,
  chase and side. AUTO (the default) cuts between them like a TV director.
- **Graphics**: a standings tower, a LIVE bug, a splits panel comparing the followed driver with the leader, a dial
  with speed, gear, revs and pedals, and a driver bar with the stage, the gap and the running place.
- **Controls**: Left and Right change driver, Up and Down change camera (keyboard, or the wheel's or pad's menu arrows).
  Enter (or the wheel's Select) opens the spectator menu: driver, camera, AUTO DRIVER (follows whoever is closest to the
  lead), graphics (full, clean or off) and splits.

Drivers on an app that doesn't send its dash get speed, gear and revs worked out from how their car moves.

## TV

TV is the broadcast version of LIVE for the dailies, ranked sessions and custom events. It picks the cars itself, shows
titles and a studio between runs, replays big moments, and moves between stages on its own (daily TV goes back and
forth between the two dailies; ranked TV follows a session's stages). When two runs are close on the same road it
compares them, one car named in red and the other in blue.

**Commentary.** David and Ava call the action from the booth and Jimmie reports from the roadside, in English. Every
other language has a booth of its own. They talk about the drivers on screen by name (more than 1,300 drivers in
English and Japanese), the gaps, the weather, the cars, the stage and the day's results, and they play the drivers'
team radio messages from the post-race interview.

| Language | Booth | Pack size |
|---|---|---|
| English | David, Ava and Jimmie | about 1.3 GB (with drivers' names) |
| French | David, Ava and Jimmie | about 680 MB |
| German, Spanish, Italian, Portuguese, Polish, Hungarian, Japanese, Chinese | a booth of their own | 160 to 280 MB each |

Each language is a pack downloaded on demand from the `commentary-packs` release on GitHub, checked against its SHA-256
and unpacked into the app's folder. Pick, download, update or remove them in SETTINGS › Commentary. The default follows
the app's language.

## Interviews and team radio

After a daily or a ranked stage, a short post-race interview appears top left once your time is in. It has three
steps: a question (everyone on the same daily or ranked stage gets the same one, so TV's poll adds up), a voice message
of up to 20 seconds, and a line of text. After any other event's stage there's only the line of text.
SETTINGS › General › POST-RACE INTERVIEW turns it off, or shows only the steps you use (question, voice, text). The box
you type in stays open until you press Enter or Esc or click somewhere else, even when the game refreshes its menu.

The comment key (F9, or the one set in SETTINGS › Timer › Keys in the game, or a wheel button) records the voice
message or opens the text box. The microphone is the one in SETTINGS › Microphone.

Voice messages play on TV as team radio. INTERVIEWS plays the day's messages, daily by daily, once you've driven it.
What happens to a message and when it's deleted: [voice-messages.md](voice-messages.md). Text comments show with your
time on the timing sheet once the day is over; for events they go to the organizers (see
[competitions.md](competitions.md)).

## Streaming

- **SETTINGS › Streaming** serves the TV graphics for whatever you WATCH, with the followed car's dial, at
  `http://127.0.0.1:8833/`. Add it to OBS as a browser source at 1920 × 1080 over a game capture. Only this PC can open
  it, and only while the setting is on (`client/acr_daily/broadcastfeed.py`).
- The website has overlays of its own for any stream: dailies, time trials, events and ranked sessions, a "starting
  soon" scene and Twitch alerts. See [website.md](website.md#broadcast-overlays).
- **Motion rigs**: SETTINGS › Motion rig moves a motion seat in WATCH (in-car cameras only, or always) and for a
  co-driver.

## How it's made

| Part | Where |
|---|---|
| Who is on a stage, who to follow | `client/acr_daily/watch.py`, `livelink.py` (the relay), `ghostui.py` (the cars sent to the mod) |
| The broadcast graphics and TV | `client/acr_daily/ig_watch.py`, `ig_tv.py`, `tvshow.py`, `ig_rtv.py` (ranked TV) |
| Cameras, ghost cars and their sound | `mod/ACRDailyGhosts/Scripts/main.lua` |
| The commentators | `client/acr_daily/commentator.py`, `radio.py` (team radio) |
| The commentary lines | `tools/commentary/<lang>/*.txt` |
| Recording and packing | `tools/commentary/record.py` (Azure AI Speech, kept within the free tier's monthly characters), `names.py` (drivers' names), `pack.py` (the zips and `packs.json`) |

To publish a new pack: record what's missing, run `python tools/commentary/pack.py <lang>...`, attach the zips to the
`commentary-packs` release and commit the updated `client/acr_daily/commentary/packs.json`. Apps offer the update in
SETTINGS › Commentary.
