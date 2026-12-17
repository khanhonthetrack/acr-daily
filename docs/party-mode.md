# Party mode: email sign-in, phone co-drivers and hotseat

Status, 17 Dec 2026: built on the branch `party-mode`, not merged, deployed or released. Where it says "today", it describes
main at 3db2f4bd.

| Part | State |
|---|---|
| 1. Email sign-in | Built and tested on a local server. Cloudflare sends for acrdaily.com since 17 Dec 2026, and `wrangler.toml` has the address. A test email sent with wrangler arrived; the website itself has not sent one yet. |
| 2. Phone co-driver | Built and tested on a local server. Translated. |
| 3. Party rallies | Built and run in the game (17 Dec 2026) with an autopilot: the PARTY page, START, finishes, DNFs and driver swaps. |
| 4. Hotseat for official events | Built. SS1 driven in the game from a guest's seat (17 Dec 2026): signed in by email, let in, READY, and the time on their own account, the host's SS1 still open. SS2, CODRIVER and the time trial not yet. |

Still to do:

- **SS2, CODRIVER and the time trial** from someone's seat, driven in the game.
- **The migrations' numbers**: branch road-to-pro has a 0089 and a 0090 too. Whichever is merged second renumbers its own.
- **Translations** of parts 1, 3 and 4 (about 150 texts; they show in English until then).
- **Picking the stages** of a party rally by hand. The server takes a list; the page offers a random rally only.
- **Ghosts and WATCH** still show the host's name while someone else drives from a seat.
- A party stage whose time the game loses is a DNF, with no way for the host to put it right.

Four parts, each useful on its own and built in this order:

1. **Email sign-in**, next to Steam, in the launcher, in the game and on the website.
2. **Phone co-driver**: someone without the game scans the driver's QR code, signs in and is named as the co-driver.
3. **Party rallies**: several people, one PC, taking turns stage by stage.
4. **Hotseat for official events**: the same people drive the dailies, the CODRIVER daily and the time trial one by one,
   each on their own account.

## Decided (the user, 17 Dec 2026)

| Question | Answer |
|---|---|
| What email-only drivers may do | They count on the boards but aren't rated. No stakes, entry fees or paid cups until they link Steam. |
| Hotseat runs on a daily's board | They count fully, with no mark. |
| Official events in the first version | SS1, SS2, the CODRIVER daily and the time trial. Rallies and championships later. |
| Turns in a party rally | Stage by stage. From SS2 on, last place drives first and the leader drives last. |
| Guests without an account in a party rally | Yes, with a name the host types. Nothing is kept for them. |
| Before an official hotseat run | READY on the driver's own phone, every turn. |
| Who sends the emails | Cloudflare. |

## 1. Email sign-in

### How it looks

Every sign-in screen (launcher, the game's PROFILE, the website, the page a QR code opens) offers Steam and email.

- **On the website or a phone**: type the address, get an email with a one-time link and a six-digit code. Press the link,
  or type the code on the page that is still open. The code matters on phones: the mail app often opens links in a
  browser of its own, where the page you came from isn't open.
- **In the launcher and the game**: type the address, then the six-digit code. Nothing to open on the PC.
- **The QR code** works as it does today, with email added to the page it opens. The existing page, check code and
  `/auth/qr/*` calls stay as they are.
- **Steam from inside the game**: the same Steam page the launcher opens, from a button on PROFILE. It opens outside the
  game, so the QR code stays the first choice there.

The first time, the driver picks a name (today's rules: 3 to 20 characters, unique), since there is no Steam name to take.

### How it works

- **The account.** Every table is keyed by `steam_id`, and the code expects 17 digits in about fifteen places. Email
  drivers get a 17-digit id of our own starting with `1` (Steam's start with `7656119`). No table changes its key and the
  pages keep working. One helper, `isSteamId()`, decides what is Steam-only: the rating, stakes, the Steam profile link
  and fetching Steam's name and picture.
- **The address** goes in a table of its own (`emails`), never in `players`: `playerFrom` reads all of `players`, so a
  column there could end up in an answer by mistake. No page or API shows an address to anyone but its owner.
- **The link and code**: 10 minutes, one use, only their hashes kept, five wrong codes and it is void. Opening the link
  shows a SIGN IN button instead of signing in at once, because mail scanners open links by themselves.
- **Limits**: 3 emails per address and 10 per IP in an hour, and a daily total, so nobody can use us to flood a mailbox or
  burn the quota. The answer is the same whether or not the address has an account.

### What an email-only driver can do

| | Email only | Steam (or linked) |
|---|---|---|
| Driver page, name, picture, flag, team, inbox | yes | yes |
| SS1, CODRIVER, TT1, free events | yes | yes |
| SS2, TT2, 1V1 stakes, cups with a fee | no | yes |
| Credits | earned, not staked | yes |
| World rating | no | yes |

When a daily is rated, email-only drivers are left out of the field altogether. Otherwise every extra account that finishes
last would give rating to everyone above it.

### Linking Steam later

PROFILE › LINK STEAM. If that Steam account is new to ACR Daily, the email account simply becomes it, with everything it
has. If it has an account already, the email account's results move over wherever the Steam account has none for that day or
week. Credits don't move, so spare accounts can't collect daily bonuses for one driver.

### Sending the emails

Through Cloudflare's Email Sending, next to our Worker (the other choice was Resend, free up to 100 a day). It is still in
beta and needs the Workers Paid plan and DNS records on acrdaily.com. The sending sits behind one function
(`server/src/mail.js`), so changing later is one file. Without it set up, email sign-in stays off and every page offers
Steam only.

Storing addresses also means we need a **privacy page** and a way to **delete an email account**. The site has neither today.

## 2. The co-driver on a phone

Today a driver in the CODRIVER daily can press DRIVE ALONE, and the QR code opens the pace notes on a phone without a
sign-in. The board then says "alone".

**New:** the notes page has SIT IN AS CO-DRIVER.

1. The driver opens a lobby. The QR code is on screen, as now.
2. The other person scans it, presses SIT IN and signs in with Steam or email.
3. The driver's screen shows the name, with REMOVE next to it. DRIVE ALONE becomes DRIVE WITH <name>.
4. The stage starts and the phone shows the notes. The co-driver's one go of the day is used, as for anyone else.
5. The board, the website and the Discord post show driver and co-driver like any other crew. Each finisher gets 100
   credits, as now.

| Case | What happens |
|---|---|
| Doesn't want to sign in | Reads the notes as today. The board says "alone". |
| Already co-drove today | Told so, can still read the notes. The board says "alone". |
| Scans after the start | Can read the notes, but isn't named. |
| Scans their own lobby's code | Refused: you can't co-drive yourself. |

**Crew events** work the same way: a driver signed up without a partner is paired with whoever sits in before the event
starts, when its registration closes. **CASUAL** shows the name in the lobby; it has no results.

A phone co-driver counts as READY from the moment they sit in. The driver's READY then starts the stage, so this works in
the apps people already have; only DRIVE WITH <name> and REMOVE need the new one. More in [codriver.md](codriver.md).

## 3. Party rallies

MULTIPLAYER has a fourth page next to RANKED, CUSTOM and CODRIVER: **PARTY**.

### Setting up

1. The host, signed in, presses NEW PARTY. The screen shows a QR code (`acrdaily.com/p/<code>`) and the code in letters.
2. People join, up to 8:
   - **signed in**: scan, sign in, press JOIN. They appear on the screen, and the host presses OK. That step matters on a
     stream, where anyone can scan the code;
   - **as a guest**: the host types a name. Guests keep no results.
3. The host picks the rally: 2 to 12 stages, or RANDOM; one car for all, a class, or everyone's own choice; weather; and the
   damage rule.

### A turn

```
 SS3 · Elatia · 12.4 km                           STANDINGS AFTER SS2
 NEXT:  ANNA                                      1  Marek    9:41.2
 Peugeot 208 Rally4, front left damaged           2  Jo      +0:06.8
                                                  3  Anna    +0:31.0
 [ START ]   [ SKIP TURN ]
 Then: Jo, Marek
```

- START takes the game to the stage through today's DRIVE. The strip under the timer shows the driver's name and the gap to
  the best time so far on that stage.
- After the finish the card shows the time, the place and who is next. When everyone has driven, the standings come up.
- **Order**: SS1 in the order people joined (or shuffled). From SS2, last place first.
- **DNF**: the stage counts as its slowest time plus one minute, and the driver goes on with a repaired car. Nobody sits
  out for the rest of the evening.
- **SKIP TURN** moves someone to the end of that stage's queue; a second skip counts as a DNF.
- Someone can join late. They get that same DNF time for the stages missed and go on with everyone.

### Damage

Each driver's car carries over from stage to stage. The mod already reads the whole car at the finish line and can put it
back on another start line (`drive.lua`, the finish car and `load_whole`). Party mode keeps one such file per driver.
The host chooses DAMAGE CARRIES OVER with a repair every 2, 3 or 4 stages, or FRESH CAR EVERY STAGE.

### The party page

`acrdaily.com/p/<code>` is also the live scoreboard, for phones and for a TV in the room: standings, stage times, who drives
now and who is next. It stays up afterwards. Signed-in players find the party on their driver page. Party rallies give no
rating and no credits.

### Changing drivers in a daily (SS1, SS2)

At the **Service Park** (the user, 17 Dec 2026). The driver finishes, stops at the stop control and goes on from the game's
results to MAIN MENU, as on any daily, so the game's own time counts with every penalty in it. PARTY comes up by itself, names
the next driver and, if they are READY, sends the game to their Service Park after 5 seconds (HOLD keeps it there). A panel at
the Service Park says whose go it is: change seats, then START STAGE. Nothing of theirs is used until their clock starts.
Whoever is READY goes first, in the order they joined. The CODRIVER daily and the time trial are started from PARTY by hand.

### Changing drivers in a party rally

Each stage's first driver starts from PARTY with START, a full load. Everyone after them gets in with the game's own
**RESTART**: after the finish the line under the timer says "Next: Gran. Pause and RESTART before the stop control.", and
the car is back on the start line about 6 seconds later. Past the stop control the game shows its results, which have no
RESTART: then it's MAIN MENU, and START in PARTY. The app sees the restart and puts the next driver in: their name, a run of their own, and
their car. Once everyone has driven, the line says so and PARTY has the next stage. With a car each, the game can't change
the car on a restart, so every turn then starts from PARTY.

What the tests in the game showed, and what came of it (`party.py` `_swap`, `drive.lua` `read_car` / `put_car`):

| Seen | So |
|---|---|
| RESTART gives back the car the stage first started with. | Each driver's own car is put on from the app. A new one is read on the first start line and kept for whoever has none. |
| After a finish, the mod gave the finished car to the game's next start, so the third driver got the first one's wreck. | The mod lets the finished car go when the game restarts. |
| RESTART throws the game's result away before it is saved: a finished run became a DNF. | The time at the finish line counts as soon as the stage restarts, with the penalties as they stood at the line. The game adds 15 s for standing still after it. |
| Calling the game's restart from the mod crashed the game. | The host presses RESTART. |
| RESTART during a run | It is that driver's DNF, and the next one is in. |

## 4. Hotseat for official events

The same party, another choice of what to drive: **TODAY'S DAILIES**, **CODRIVER DAILY** or **TIME TRIAL**.

```
 SS1 · TODAY                       Anna    DRIVEN   4:12.8   P37
                                   Jo      READY               [ START ]
                                   Marek   waiting for Marek's phone
```

Each person drives on their own account: their one go, their place on the board, their credits, their rating if they have
Steam. Everyone else sees an ordinary result.

### Whose go is it

A daily can be driven once, so using someone's go by mistake can't be undone. Before each turn the driver presses **READY on
their own phone**. The game then shows START for that person. The host can't start an official run for someone who hasn't
pressed it. Party rallies don't need it.

SS2's 100-credit stake and TT2's fee are confirmed on the phone in the same step, on the driver's own session. The host's PC
never spends anyone's credits.

### How a PC drives for somebody else

Guests' sign-ins are **not** stored on the host's PC. The app stays signed in as the host and names the seat with each
request (`X-ACR-Seat`). The server checks that the host runs that party and that the person joined it, then treats the
request as theirs.

- A seat can only do what driving needs: say the run has started, send live positions, send the run. Anything else (inbox,
  credits, profile, teams) is refused in one place, before any page's code runs.
- It ends when the party ends, after 12 hours, or when the person presses LEAVE on their phone.
- A run started before that can still arrive up to 24 hours later, within the event's own deadline, so a lost connection
  loses nothing.

### What changes in the app

The app assumes one driver per PC in places that would mix people up. These come first, with tests:

| Today | Problem | Change |
|---|---|---|
| Runs waiting to be sent (`pending.json`) go out with whoever is signed in. | Anna's run, sent late, becomes Jo's. | Each waiting run names its seat. |
| A daily counts as driven if a run of it waits to be sent, or if it was started since the app opened (`_driven`). | After the first person, everyone is told DRIVEN. | Both are kept per driver. |
| The judge, the official-time wait and the replay follow "me". | A result arriving during the next person's turn goes to the wrong one. | The driver is fixed when the run starts and stays with it to the end. |
| Ghosts and WATCH use the host's live ticket. | Others see the wrong name. | A ticket per seat. |

The first row is a problem already: sign out with a run waiting, sign in as someone else, and it is sent as theirs.

### Fairness

Later drivers have seen the stage. That is accepted: a daily's stage, car and weather are public, and anyone can practise
them in the game beforehand. The CODRIVER daily is the exception, because its stage is secret until driven. In a party,
everyone in the room has seen it after the first crew. The party page says so before the first start.

Two limits keep it honest: one account per person in a party, and an account can only be in one party at a time.

## Building it

| Step | What | Depends on |
|---|---|---|
| 1 | Email sign-in: accounts, emails, all sign-in screens, the limits for email-only drivers, LINK STEAM, the privacy page, deleting an email account | an email service |
| 2 | Phone co-driver: CODRIVER daily, crew events, CASUAL. **Built.** | works with Steam before step 1 is live |
| 3 | The app's state per driver (the table above) | nothing |
| 4 | The two tests in the game | the PC, with the game free |
| 5 | Party rallies and the party page | 3 and 4 |
| 6 | Hotseat for the dailies, CODRIVER and the time trial | 3 and 5 |

Migrations, to be run in this order before the server is deployed: `0089_phone_codriver`, `0090_email_signin`,
`0091_party`. (On main `0088_qr_logins` comes before them.)

| Part | Where |
|---|---|
| Email sign-in | `server/src/emaillogin.js`, `accounts.js` (the two kinds of account, LINK STEAM), `mail.js`; `client/acr_daily/emailsignin.py` |
| Phone co-driver | `server/src/copilot.js` (`takeSeat`), `casual.js` (`seatFor`), `liverallies.js` (`takeCrewSeat`), `casualpage.js` |
| Parties | `server/src/party.js` (turns, standings, seats, `seatGate`), `partypage.js`; `client/acr_daily/party.py`, `ig_party.py` |
| Whose run it is | `client/acr_daily/who.py` |

Each step can be released by itself. The server part of steps 1 and 2 goes live first; apps that don't know them keep
working as they do now.
