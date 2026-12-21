# CODRIVER

Rallying as a crew: one player drives, the other reads the pace notes, and they hear each other as if they were in the
same car. There are three ways to do it:

- the **CODRIVER daily**, a card on DAILIES with its own stage and timing sheet every day;
- **CASUAL** lobbies (MULTIPLAYER › CODRIVER), for any stage, any time, no results;
- **crew events**, custom events where drivers sign up in pairs (see [ranked-and-custom.md](ranked-and-custom.md)).

Only stages with the game's own pace notes can be used (all 58 of the game's stages have them).

## The CODRIVER daily

Each day has one stage, car and weather, kept hidden (a "?") until you've driven it, as driver or co-driver. Hardcore
Mode is on (damage, wear, failures and penalties at Realistic), with manual respawn allowed. You get one go a day as
the driver and one as the co-driver.

1. Open a lobby and pick your role, public (listed for anyone to join) or private (a six-letter code). The host can
   name up to three languages they're happy to speak; they show as flags in the lobby list.
2. The other player joins, both press READY, and the stage starts for both. Your go is used as the stage starts.
3. The driver's game goes to the stage, and the run is timed like any other (the game's own time and penalties). The
   co-driver's game goes to the same stage and watches the driver's car from the passenger seat, live, with the
   stage's notes beside it. Up and Down move one note, Left and Right five, on a keyboard, wheel or pad.

A lobby that hasn't started after 30 minutes closes. A run with no result 90 minutes after the start is a DNF, and so
is a driver who leaves. Each finisher, driver and co-driver alike, gets 100 credits.

**A co-driver on a phone.** Someone without the game can be the co-driver too. They scan the QR code in the driver's
lobby, sign in on the page it opens and press SIT IN. The driver sees their name, with DRIVE WITH <name> to start and
REMOVE to send them away. They use their go of the day, are named on the board and get their credits like any
co-driver. There's no voice link: they sit next to the driver, or are on a call. Somebody who only wants to read the
notes doesn't need to sign in, and the run then counts as driven alone.

**Driving alone.** A driver with nobody to join can press DRIVE ALONE. The run counts as the driver's only (the board
shows it as driven alone), and no microphone is needed.

**The game's own co-driver** is switched off for both players while a crew's stage runs; the mod reports it. If it's
on when the driver starts, the run doesn't count. If it comes back on for three seconds during the stage, it's a DNF.

## CASUAL

A lobby of up to four for any day and any stage with pace notes. The host drives and picks the stage, car, weather,
time of day, up to three languages, public or private, and can lock the camera to the cockpit. Up to three co-drivers
join and ride along with the notes. The host presses START whenever they like (alone too, and then the game's own
co-driver stays on). Only those in the lobby at that moment take part. There are no results. A lobby that never starts
closes after three hours; a started one ends three hours after its start.

## Notes on a phone

Someone without the game can still call the notes. Every lobby's driver and every crew event's driver gets a private
link, shown as a QR code: `https://acrdaily.com/n/<token>`. It opens a phone page with the stage's notes in big text,
the current one highlighted, with NEXT, BACK and JUMP. For the daily, the page waits until the lobby starts, so the
stage stays hidden until then. Before the start the page also has SIT IN, for whoever wants to be named as the co-driver:
in the daily (above), in a crew event (registered as the driver's co-driver at once, until the event starts) and in a
CASUAL lobby. The server marks that seat as a phone's (`guest_phone`, `phone`), so the app opens no voice link to it. The
notes come in the reader's language, in the words co-drivers there use
(`server/src/pacenotewords.js`).

## Voice

Push to talk (a key, or a wheel or pad button), open mic, or voice off. The microphone and its level are in SETTINGS ›
MICROPHONE, where TEST shows what it hears (the post-race interview uses the same microphone). The talk mode, the
push-to-talk key and button, your partner's volume and where the notes sit on screen are in SETTINGS › CODRIVER VOICE.
Headphones are recommended: there's no echo cancelling. With more than one co-driver, the driver's app passes each co-driver's voice on to the others. Small
speaker icons at the side of the stage show who is talking.

Windows asks for microphone access the first time a lobby's voice starts.

## How the connection works

The server only introduces the two apps. Each asks public STUN servers for its own address and posts it to the lobby,
then both send to each other until a packet gets through (UDP hole punching, IPv6 offered too). From then on the car's
position and the voice go straight between the two PCs. If no direct path opens within eight seconds (strict routers,
carrier-grade NAT), the voice goes through the live relay instead, in a room of the crew's own. Voice is IMA ADPCM at
16 kHz, about 8 KB a second.

| Part | Where |
|---|---|
| Lobbies, tries, runs and boards | `server/src/copilot.js` (the daily), `server/src/casual.js` (CASUAL) |
| The phone page, and sitting in from it | `server/src/casualpage.js`, `casual.js` (`seatFor`, `sit`), `copilot.js` (`takeSeat`), `liverallies.js` (`takeCrewSeat`) |
| The game's pace notes for every stage | `server/src/pacenotes.js`, made by `tools/gamefiles/pacenotes.py` (run it again after a game update) |
| Lobby and roles in the app | `client/acr_daily/copilot.py`, `casual.py`, `customcrew.py` |
| The direct link | `client/acr_daily/copilotlink.py` |
| Voice | `client/acr_daily/voice.py`, `crew.py` |
| The page and the notes over the stage | `client/acr_daily/ig_copilot.py`, `ig_casual.py` |
| The passenger seat camera, the game's co-driver off | `mod/ACRDailyGhosts/Scripts/main.lua` |
| Voice through the relay | `live/relay.py` (a `cp:<lobby>` room) |
