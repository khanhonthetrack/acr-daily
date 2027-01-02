# Running your own ACR Daily server

Everything runs on Cloudflare: one Worker (the website, the API, the cron jobs and the Discord bot) and one D1
database, plus an optional R2 bucket for run traces. The free plan is enough to start. Commands are for a Windows
Command Prompt, run from the repository folder.

## 1. What you need

- **Node.js 24** from <https://nodejs.org>, for `wrangler` (Cloudflare's CLI) and the server's tests.
- **Python 3.13** from <https://python.org>, for the app and `tools\admin.py`.
- A **Cloudflare account**: <https://dash.cloudflare.com/sign-up>.
- A **fork of this repository** on GitHub, if you want to build and release your own app.

## 2. Create the database and deploy

```bat
cd server
npm install
npx wrangler login
npx wrangler d1 create acr-daily
```

`d1 create` prints a `database_id`. Put it in `server\wrangler.toml` in place of the one there. Then create the
tables. `schema.sql` is always the full current schema; `migrations\` is only for upgrading an older database.

```bat
npx wrangler d1 execute acr-daily --remote --file=schema.sql
```

In `wrangler.toml`, change `routes` to your own domain on Cloudflare, or remove that line and use the `workers.dev`
address. Set `SITE_URL` to the address people will use, and `SOURCE_URL`, `DOWNLOAD_URL`, `SITE_DOWNLOAD_URL` and
`DISCORD_URL` to your own (or empty).

Make an admin key (treat it like a password) and store it as a secret:

```bat
python -c "import secrets; print(secrets.token_urlsafe(32))"
npx wrangler secret put ADMIN_KEY
npx wrangler deploy
```

`deploy` prints your address, for example `https://acr-daily.YOURNAME.workers.dev`.

## 3. Settings

Settings are the `[vars]` in `server\wrangler.toml`; each has a comment there. Change one, then deploy. The main ones:

| Setting | What it does |
|---|---|
| `LATEST_VERSION` | The app version players get: the website's download and every app's UPDATE button. Bump it only once the release is published. |
| `MIN_APP_VERSION`, `MIN_APP_FROM` | The oldest app whose runs are taken, from that daily on. |
| `LEAGUES_MIN_APP`, `HIDDEN_MIN_APP`, `COCKPIT_MIN_APP`, `CREDITS_MIN_APP` | The oldest app for events, hidden events, cockpit-only events and the wager daily. |
| `OFFICIAL_FROM` | From this day, dailies are Rally Weekends timed by the game. Leave it as it is. |
| `CREDITS_FROM`, `RATING_FROM`, `TIME_TRIAL_FROM`, `COPILOT_FROM`, `CAREER_FROM`, `LIVE_FROM` | Each switches a part on from a date: credits, the rating, the time trial, CODRIVER, the career, ranked sessions. Empty means off. |
| `LIVE_PUBLIC` | `1`: ranked sessions for every app; empty: test builds only. |
| `LIVE_SEND_S`, `LIVE_POLL_S`, `LIVE_IDLE_S`, `BOARD_S`, `BOARD_IDLE_S` | How often apps and pages talk to the server. Raise them if requests get close to the free plan's 100,000 a day; apps follow within 10 minutes. |
| `DISCORD_GUILD_ID`, `DISCORD_DAILY_EVENTS`, `TWITCH_*` | Discord and Twitch, below. |

## 4. Optional extras

**Steam names and avatars.** A Steam Web API key from <https://steamcommunity.com/dev/apikey>:
`npx wrangler secret put STEAM_API_KEY`.

**Run traces in R2.** Without a bucket, traces are kept gzipped in the database. Switch R2 on once in the Cloudflare
dashboard (*R2 Object Storage*), then `npx wrangler r2 bucket create acr-daily-traces`, remove the `#` in front of the
`[[r2_buckets]]` lines in `wrangler.toml`, deploy, and run `python tools\admin.py move-traces` once.

**The Discord webhook** (the #live-timing board and each day's results). In your Discord server, open the channel
(*Edit Channel › Integrations › Webhooks › New Webhook*), give it the icon from `brand\`, copy its URL, and
`npx wrangler secret put DISCORD_WEBHOOK_URL`. For official cups' posts in a channel of their own, do the same with
`DISCORD_CUPS_WEBHOOK_URL`.

**The Discord bot account**, for #faq, #changelog, `/event` sign-ups, the Twitch post and the daily server Events.

1. At <https://discord.com/developers/applications>, *New Application*, give it the icon from `brand\`, then
   *Bot › Reset Token* and copy the token.
2. Add the bot to your server:
   `https://discord.com/oauth2/authorize?client_id=<Application ID>&scope=bot+applications.commands&permissions=17600775979008`
   (Create Events and Manage Events).
3. `npx wrangler secret put DISCORD_BOT_TOKEN`, and set `DISCORD_GUILD_ID` to your server's id.
4. Deploy. Within 10 minutes the server reads the application's public key from Discord, registers `/event` and
   points the application's Interactions Endpoint URL at `SITE_URL/discord/interactions`. It also makes #faq and
   #changelog, read-only for everyone else, if they don't exist and the bot has Manage Channels; otherwise make them
   yourself. `python tools\admin.py discord` runs it at once and says what went wrong, if anything.

The bot needs Send Messages and Embed Links in the channels it posts in. `DISCORD_DAILY_EVENTS = "1"` also creates
the two dailies as server Events every day. Who may use `/event` is set in Server Settings › Integrations (Manage
Events by default). `/results` and `/results-channel` (the daily results of chosen teams) work in every server the bot is
in: for other servers to add it with `SITE_URL/discord/bot`, switch on *Bot › Public Bot* in the Developer Portal. For the bug bot, see [tools/bugbot/README.md](tools/bugbot/README.md).

**Signing in by email.** Besides Steam, drivers can sign in with an email address and a code. Cloudflare sends the emails,
which needs the Workers Paid plan (3,000 emails a month are included) and your domain on Cloudflare:

1. In the dashboard, Compute > Email Service > Email Sending > Onboard Domain. It adds the DNS records; give them a few
   minutes.
2. In `wrangler.toml`, set `EMAIL_FROM` to an address on that domain (the `[[send_email]]` lines at the end are its
   binding), and deploy.

With `EMAIL_FROM` empty the website and the app offer Steam only. To try it on your own PC, put `EMAIL_DEV=1` next to `DEV_LOGIN=1` in
`.dev.vars`: nothing is sent, and the code shows in the browser's console.

**Twitch.** Set `TWITCH_CHANNEL` and your Twitch application's `TWITCH_CLIENT_ID` in `wrangler.toml`, and
`npx wrangler secret put TWITCH_CLIENT_SECRET`. For subs and alerts, add `https://<your site>/auth/twitch/callback` as
the application's OAuth redirect URL, `npx wrangler secret put TWITCH_EVENTSUB_SECRET` (10 to 100 characters), then
CONNECT TWITCH on the admin page's Twitch tab, signed in as the channel. `TWITCH_DISCORD_CHANNEL` and
`TWITCH_DISCORD_PING` say where the "live now" post goes and whom it pings. Stream bets (Twitch Predictions on the
dailies) use the same sign-in with the predictions and chat permissions: on a server upgraded from before them, press
CONNECT TWITCH again.

**Buy Me a Coffee supporters** (the app's thank-you bar): point the Buy Me a Coffee webhook at
`https://<your site>/api/bmc/webhook` and `npx wrangler secret put BMC_WEBHOOK_SECRET` with its signing secret.

**A reports-only key**, for someone (or an agent) who should read and answer bug reports and nothing else:
`npx wrangler secret put REPORTS_KEY` (24 characters or more), sent as the header `X-Reports-Key`.

**The live relay** (ghost cars, WATCH, CODRIVER's voice fallback) is a second Worker, in `live/cloudflare/`, or runs on a
machine of yours. See [live/README.md](live/README.md). `LIVE_SERVER` in `server/wrangler.toml` is the address the apps are told.

## 5. Your own app

The app has its server baked in. In your fork:

- set `SERVER_URL` in `.github/workflows/release.yml` to your Worker's address;
- set `LIVE_SERVER` in `client/acr_daily/ghostcars.py` to your relay's address;
- release as described in [docs/releasing.md](docs/releasing.md).

To try a build on your own PC first: `client\build.bat https://acr-daily.YOURNAME.workers.dev` (the output is in
`client\dist`). To run the app from source against a local server without touching your real sign-in, see the
README's Development section.

## 6. Stages

Stages join the rotation by themselves: the first clean run on a stage without a route is sent by the app, checked by
the server, and becomes its route. To seed some at once:

```bat
cd tools
set ACR_DAILY_SERVER=https://acr-daily.YOURNAME.workers.dev
set ACR_DAILY_ADMIN_KEY=<your admin key>
python admin.py routes ..\routes
python admin.py state
```

Every other stage's route can be read from the game's own files and uploaded (`tools/gamefiles`, see its README). The
coming 30 days of dailies are fixed ahead every hour from the pool.

## 7. Keeping it running

- **Upgrading.** Pull, then apply each new file in `server\migrations` in order before deploying the code that needs it:
  `npx wrangler d1 execute acr-daily --remote --file=migrations/<file>.sql`. Each migration says at its top what it's
  for. Then `npx wrangler deploy`.
- **Deploying from GitHub.** Actions › deploy › Run workflow on main runs the tests and deploys, and applies one
  migration first if you give its file name. It needs the repository secrets `CLOUDFLARE_API_TOKEN` (made from
  Cloudflare's "Edit Cloudflare Workers" template, with Account › D1 › Edit added) and `CLOUDFLARE_ACCOUNT_ID`.
- **The free plan.** Watch the daily requests on the Cloudflare dashboard (Workers › acr-daily › Metrics). The cron
  runs every five minutes and each job keeps to 50 database queries per run.
- **Moderation and day-to-day admin**: [docs/admin.md](docs/admin.md).
