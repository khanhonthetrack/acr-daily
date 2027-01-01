# The website, the API and the Discord bot

The website is the same Cloudflare Worker as the API (`server/src/index.js` routes both). Pages are static shells that
fill themselves from the API in the browser, in the reader's language. Signing in uses Steam (OpenID; no password ever
reaches the site) and keeps a session cookie.

## Pages

| Page | What |
|---|---|
| `/` | Today's dailies (SS1 and SS2, with a tab for CODRIVER): the timing sheets, each stage's live map, past days, and the community spotlight. |
| `/stage/<date>/<slot>` | A daily's statistics: records, the field, a speed map, the spread of times, section times. |
| `/run/<id>` | A run's viewer: the map against the day's leader, speed, gap and inputs, section times, and Report this run. |
| `/tt` | The week's time trial: maps, boards, entering, past weeks. `/tt/p/<code>` is a private time trial. |
| `/rallies`, `/rallies/new` | Rallies and championships, and making a rally. |
| `/l/<id>`, `/e/<id>` | A championship (members, events, seasons, teams), and an event (itinerary, standings, stewards' decisions, drivers' comments, live map). `/join/<code>` is a private rally's invite. |
| `/1v1`, `/cups`, `/cup/<id>`, `/team1v1`, `/tcups`, `/tcup/<id>` | Challenges and cups. |
| `/ranked`, `/ranked/<key>` | The next ranked sessions and recent winners; a special event's page. |
| `/custom`, `/custom/new`, `/c/<id>` | Custom events. |
| `/career`, `/licences` | CAREER in the menu: Road to Pro, and the licence tests, their medal times and boards. |
| `/ranking`, `/teams`, `/t/<id>`, `/d/<steamId>`, `/me` | The world ranking, teams, and driver pages. |
| `/credits`, `/inbox` | Your credits and the shop, and your messages. |
| `/mods`, `/liveries`, `/setups` | Community content: the drivers' mods (see [mods.md](mods.md)), liveries and setups. |
| `/r/<code>` | A replay. |
| `/guide`, `/changelog`, `/report`, `/developers`, `/donate` | How to play, what's new, reporting a problem, the API, supporting the project. |
| `/admin` | The moderation page (see [admin.md](admin.md)). |
| `/lab/map` | Experimental: the stages on satellite imagery, with the drivers on them. |
| `/n/<token>` | A CODRIVER lobby's pace notes for a phone. |
| `/q/<code>` | Signing in ACR Daily on a PC from a phone: the page the app's QR code opens (see [ingame-app.md](ingame-app.md#signing-in-with-a-phone)). |

A page about one thing (an event, a championship, a cup, a driver, a team) has its own title and Open Graph tags, so a
link shared on Discord shows its name and banner. An address that isn't a page gets a proper 404.

## Public API, embeds and webhooks

All documented for organizers at `/developers`.

- **`/api/v1`**: read-only JSON, no key, open to every site (CORS): championships, standings, events with full
  results, live timing and maps, cups, dailies, time trials, the ranking, drivers and custom events. Tables also come as CSV
  (`?format=csv`). It shows exactly what the website shows anyone: a private rally needs its code, a hidden event keeps
  what it hides until it closes, and a hidden championship is read with its view key (`?view=`), which can read but not
  join. `server/src/publicapi.js`.
- **Embeds**: an `<iframe>` of an event's results or live timing, a championship's standings, every championship, the
  world ranking (`?country=it&limit=10`), today's dailies or the week's time trial (`?date=`/`?week=`, `slot=`), a cup's
  rounds, a driver's card, the custom events to come, or one custom event (its results once it runs). Theme, accent
  colour, `title=0`, `limit=` and language options. `server/src/embeds.js`.
- **Webhooks**: a championship's owner or a rally's maker can give their site's address, and each event's results are
  POSTed there as JSON once it closes, signed with HMAC-SHA256. Failed deliveries are retried every 5 minutes for a day.
  `server/src/sitehooks.js`.

## Broadcast overlays

Browser sources for OBS, Streamlabs or vMix at 1920 × 1080, transparent, in the same look as WATCH in the game.

| Address | What |
|---|---|
| `/broadcast/daily/<1\|2>`, `/broadcast/tt/<1\|2>` | Today's daily or this week's time trial stage. |
| `/broadcast/event/<id>`, `/broadcast/championship/<id>` | An event, or a championship's current round. |
| `/broadcast/ranked/<series>` | A ranked session, or a special event. |
| `/broadcast/dailies` | A frame for a 21:9 game: the game on top, both dailies' boards and highlights underneath. |
| `/broadcast/soon` | A "starting soon" scene. |
| `/broadcast/alerts` | Twitch alerts (follows, subs, gifts, Bits, raids) with their own effects and sounds. |
| `/broadcast/bets?key=` | Twitch Predictions on the dailies, for ACR Daily's own channel: a card that opens, locks and settles each bet by itself. `/broadcast/bets/control?key=` pauses it, starts or refunds a bet, and picks the kinds of bet. |

The standings tower, the LIVE bug and the driver on the stage while cars run; between cars, a studio that cycles
through the entry list, the queue, stage times, overall standings and the championship table. Options include
`parts=`, `pages=`, `rotate=`, `accent=`, `lang=`, `bg=1` (a dark backdrop for previewing in a browser) and `code=`
for a private rally. The app can also serve these from the streamer's PC with the followed car's dial (see
[watch.md](watch.md#streaming)). Code: `server/src/broadcast.js`, `dailiesoverlay.js`, `startingsoon.js`,
`twitchalerts.js`, `streambets.js` and `streambetspage.js`.

## Discord

Two ways in: a webhook (`DISCORD_WEBHOOK_URL`) for posting, and a bot account (`DISCORD_BOT_TOKEN`) for everything a
webhook can't do. Set-up is in [../SETUP.md](../SETUP.md).

| What | How |
|---|---|
| #live-timing | One message kept up to date with who's on stage and today's timing sheets, and each day's final results posted once the day is settled (`discord.js`, every 5 minutes). |
| Official cups | Sign-ups, each round with its stages, reminders and results, in their own channel if `DISCORD_CUPS_WEBHOOK_URL` is set (`cupdiscord.js`). |
| A championship's own channel | Its owner's webhook: an event opening, 24 hours left, results with standings (`leaguediscord.js`). |
| #faq | One message the bot keeps up to date from the text in `discordfaq.js`, edited in place whenever it changes. |
| #changelog | Each app version's release notes, posted once when the server hands that version out (`changelog.js`). |
| `/event` | Anyone with Manage Events types `/event`, fills in a form, and the bot posts a card with Attending / Maybe / Not attending buttons and creates the matching server Event (`discordrsvp.js`). |
| `/results` | The daily results of up to ten teams (`teams:EXR VBR GFX`), today's or yesterday's, with the places of the whole field. The teams are kept for the member; without any, every driver is shown (`discordteams.js`). |
| `/results-channel` | Anyone with Manage Channels has each day's final results of chosen teams posted in the channel; `stop:True` ends it. Both commands work in every Discord server the bot is in: `/discord/bot` adds it. |
| #stream | A post when ACR Daily goes live on Twitch (`twitchdiscord.js`). |
| Daily events | Optionally, the two dailies as Discord server Events every day (`DISCORD_DAILY_EVENTS`, `discordevents.js`). |

The bug bot that turns #bug-reports posts into GitHub issues is separate: see
[../tools/bugbot/README.md](../tools/bugbot/README.md).

## Twitch

While ACR Daily's channel is live, the home page and RANKED show a LIVE ON TWITCH strip (`twitch.js`). Subscribers who
link their Twitch account on their driver page get a purple name and badge, an achievement that stays, and looks of
their own (`twitchsubs.js`). Nothing Twitch-related gives credits or changes a time.

On the channel's own stream, the site also runs Twitch Predictions on the dailies while the bets card is on screen:
where a driver will finish, whether they beat the time their rating suggests, a clean run, which of two drivers on the
stage is faster, and, when nobody is driving, a new fastest time or how many new times in the next ten minutes. Viewers
bet Channel Points in Twitch's own box. Each bet is settled from the official timing sheet; one that can't be settled
fairly is cancelled, which gives everyone their points back (`streambets.js`). The card's and the control page's
addresses, with their key, come from `GET /api/admin/bets` with the admin key.

## Languages

The website follows `?lang=`, then the `lang` cookie the header's picker sets, then the browser's Accept-Language. See
[translations.md](translations.md).
