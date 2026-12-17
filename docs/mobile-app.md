# ACR Daily on phones (iPhone and Android): feasibility

Status: a study, 17 Dec 2026. The native app was put aside for its cost. Of this plan, only §3.2 was built, through
the phone's browser with no app: see [ingame-app.md](ingame-app.md#signing-in-with-a-phone).

**Verdict: feasible, with no technical blockers.** The server already does almost everything a phone app needs. What
is missing is small and self-contained: a sign-in that returns to a phone, a QR sign-in, push notifications, a list of
signed-in devices, and account deletion. The real risks are not in the code. They are App Store review, the Cloudflare
free plan's request budget, and keeping two front ends (website and app) in step.

Recommended route: an **Expo (React Native, TypeScript)** app with native screens for the parts people open every day
and the website's own pages, signed in, in a WebView for everything else. The app does everything the website does from
its first release, and screens become native over time.

---

## 1. What we start from

| Fact | Where | Why it matters for an app |
|---|---|---|
| The website's pages are shells that fill themselves from JSON (`/api/...`). | `docs/website.md`, `server/src/*page*.js` | The data a phone needs already has endpoints; no scraping. |
| A session is one token. The website keeps it in the `acr_session` cookie; the PC app sends it as `Authorization: Bearer`. `playerFrom` accepts either. | `server/src/index.js` `playerFrom`, `sameSite` | A phone can use the same API as the PC app. A WebView signed in with the **same token as a cookie** is signed in to the website, with no second sign-in. |
| Bearer requests pass `sameSite` (no Origin check). | `index.js` | Writes (joining a rally, sending a message, buying a look) work from a native app as they do from the PC app. |
| `/api/v1` is a stable, read-only, CORS-open, edge-cached API. | `server/src/publicapi.js` | Use it for public screens (boards, standings, ranking, drivers). It is stable on purpose, so app releases don't break when the website's private endpoints change. |
| Sign-in is Steam OpenID. The PC app uses loopback + PKCE (RFC 8252); opening a sign-in writes nothing (signed tickets). | `index.js` `/auth/steam/*`, `/auth/exchange`; `client/acr_daily/api.py` `login` | The phone flow is a small variant of the existing one (§3.1). The same no-writes-until-confirmed design carries over to QR sign-in. |
| The app already makes QR codes and shows them in the game (CASUAL and CODRIVER: pace notes on a phone). | `client/acr_daily/qrcode_min.py`, `ig_casual.py` `qr_file`, `ingamekit.img` | A QR in the game is already solved. Limit: versions 1–6, so **at most 106 bytes** in the code. |
| Signing in happens only in the launcher; the game's PROFILE page says "Sign in from the ACR Daily launcher". | `signinui.py`, `ig_profile.py` | This is where QR sign-in goes: the launcher's sign-in screen and the game's own pages. |
| The website is in ten languages, its translations in JS. | `server/src/locales/*.js` | The app can reuse them directly (same language: JS). |
| The inbox already produces the events worth a push ("a challenge came in", "a cup match is ready", a result). | `server/src/social.js` | Push notifications are mostly a new delivery channel for existing notices. |
| Reporting, blocking and a word filter exist for messages and names. | `social.js`, `wordfilter.js` | Apple and Google require these for user-generated content. They already exist. |
| Credits are earned only, never bought or cashed out. | `server/src/credits.js` | Keeps the staked daily (SS2) clear of real-money gambling rules. Stores still rate "simulated gambling" (§6). |
| **No account deletion.** | (none found) | Required by Apple (5.1.1(v)) and Google Play for apps with accounts. Must be built. |

## 2. What the app does

### Same as the website

| Area | In the app | Native or WebView first |
|---|---|---|
| Today: both dailies, CODRIVER, boards, live map, past days | Home screen | **Native** (most-opened screen) |
| My profile: rating, rank, achievements, results, calendar feed | Profile tab | **Native** |
| Inbox: notices and messages, block, report | Inbox tab with a badge | **Native** (push goes here) |
| Time trial: the week's two stages, boards | Native in phase 2 | WebView |
| Ranked: next sessions, winners, special events, sign-up | Native in phase 2 | WebView |
| Rallies and championships, events, standings, stewards, comments; making and editing a rally | Viewing native in phase 2; making and editing stays in the WebView longest (long forms) | WebView |
| 1V1, cups, team 1V1, team cups, challenges | Native in phase 2 (they fit a phone well: accept or decline, see the bracket) | WebView |
| Custom events (list, page, making one) | WebView, then native viewing | WebView |
| Licences, ranking, teams, driver and team pages | Native in phase 2 | WebView |
| Credits and the shop | Native in phase 2 | WebView |
| Run viewer, stage stats (maps, charts) | WebView. These pages are chart-heavy and already built. | WebView |
| Liveries, setups, Remixer, replays | WebView. Installing stays on the PC. | WebView |
| Guide, What's new, Report a problem, Developers | WebView | WebView |
| Donate | Android: as on the website. iOS: probably hidden (§6). | — |
| Admin page | Leave out. Admins can use the browser. | — |

The WebView loads `https://acrdaily.com/...` with the `acr_session` cookie set to the app's token, plus `?app=1` so the
site can hide its own header and footer inside the app. Links between pages that have a native screen open that screen.

### Only on the phone

1. **QR sign-in for the game** (§3), in both directions.
2. **Push notifications**: a challenge or a message came in, a cup match is ready, an event I'm in opens or is about to
   start, my time was beaten on a daily, the day's results. Each can be switched off separately.
3. **Live timing in your pocket**: someone on stage now, the live map and the gap, using what the website's live map
   already reads.
4. **Second screen while driving**: CODRIVER pace notes (`/n/<token>`, already made for phones) and the live board of
   the event you are driving, opened by scanning the QR the game already shows.
5. Later ideas: queue a livery or community stage to install on my PC next time the app starts; home-screen widgets
   (today's two stages, my position).

### Not on the phone

Driving, judging, telemetry, replays files, WATCH's in-game cameras, installing mods or community content. These are
the PC app's.

## 3. Sign-in

### 3.1 Steam sign-in on the phone (small server change)

The same flow as the PC app (state, PKCE challenge, one-time code, `/auth/exchange`). The only difference is where the
browser goes back to: a **universal link / Android App Link**, `https://acrdaily.com/app/signed-in?state&code`, instead
of `http://127.0.0.1:port`. The app opens Steam's page in the system's sign-in browser (`ASWebAuthenticationSession`
on iOS, Custom Tabs on Android; Expo `AuthSession`), so the player types their Steam password on Steam's own page, or
approves it in the Steam Mobile app.

Server: `/auth/steam/start` takes `return=app` instead of `port`. The ticket carries that, and `appSignedIn` redirects
to the universal link. `/auth/exchange` is unchanged. The site serves `/.well-known/apple-app-site-association` and
`/.well-known/assetlinks.json`. PKCE means that if another app catches the redirect, it still cannot exchange the code.

### 3.2 QR: sign in the game from the phone (the main case)

You are at the PC, the game is running, the app is signed out (new PC, token lost, a friend's rig, a LAN event). The
sign-in screen in the launcher, and the game's PROFILE page, show a QR code. You scan it with the phone, which is already
signed in, tap **Sign in this PC**, and the game is signed in. You don't need a browser or Steam's page on the PC, or to
alt-tab out of a fullscreen game.

```
 PC app (signed out)                      server                              phone (signed in)
 d = 32 random bytes, kept in memory
 POST /auth/qr/start {h: sha256(d), label}
                          ───────────────►  signs  c = h ‖ expiry ‖ country ‖ HMAC   (writes nothing)
                          ◄───────────────  {c, words: "RED-OAK-71"}
 shows QR  https://acrdaily.com/q/<c>
 and the words RED-OAK-71
                                                                 scan ─► app opens /q/<c>  (universal link)
                                                                         shows: "Sign in ACR Daily on a PC?
                                                                         Windows PC · Poland · 20 s ago
                                                                         Check the game shows RED-OAK-71"
                                            POST /auth/qr/approve {c}  ◄── tap Sign in this PC  (Bearer)
                                            checks c, writes ONE row:
                                            qr_logins(h, steam_id, token = a NEW session)
 POST /auth/qr/poll {d}  every 2 s
                          ───────────────►  sha256(d) = h ? → hands over the token once, clears it
                          ◄───────────────  {token, steamId, name}
```

Why it's built this way:

- **Safe on a stream.** The QR holds only `h`, a hash. The token goes to whoever knows `d`, and `d` never leaves the
  PC. Someone who screenshots the QR from a Twitch stream and approves it signs *their own* account into *your* PC; they
  cannot steal yours. This matters for ACR Daily because the community streams the game.
- **Nothing is written until someone approves.** This matches the Steam sign-in's tickets, so opening the screen
  repeatedly can't fill the database. Polling only reads, so it stays within the free plan: about 150 reads for a
  5-minute code.
- **It fits the existing QR maker.** `c` is about 48 bytes in binary (32-byte hash, 4-byte expiry, 2-byte country,
  10-byte HMAC), so about 64 characters in base64url. With `https://acrdaily.com/q/` that is about 87 bytes, under
  `qrcode_min`'s 106-byte limit.
- **A new session for the PC.** The PC never receives the phone's token, so signing out one device doesn't sign out the
  other.
- **It works without the app.** `/q/<c>` is also a website page. A phone with no ACR Daily app opens it in the browser,
  signs in with Steam if needed, and approves there.

The real risk is **QR phishing**: someone convinces a player to scan *their* QR and approve, which signs the attacker's
PC into the player's account. Mitigations:
- The approve screen says plainly what happens ("This gives a PC access to your ACR Daily account").
- It shows the PC's label, country (from Cloudflare, signed into `c`) and age, and the three words to check against the
  game.
- Codes expire after 5 minutes.
- An inbox notice and a push are sent: "A PC was signed in to your account".
- The new **Signed-in devices** list (§3.4) can sign any session out.

### 3.3 QR: sign in the phone from the game (the reverse)

Steam sign-in on a phone can be awkward: password, Steam Guard, the Steam app. If the PC is already signed in, the game's
PROFILE page (and the launcher's account menu) can offer **Sign in on your phone**:

1. The game shows a QR containing `https://acrdaily.com/q/<c>`, where `c` is signed by the server for this driver, lasts
   2 minutes and works once.
2. The phone scans it and asks to redeem.
3. The game shows **"An iPhone wants to sign in to your account. ALLOW / NO"**. On ALLOW, the phone gets a new session.

The confirmation step in the game is what keeps this safe on a stream. A QR seen by viewers is useless without a click in
your own game. It uses the same `qr_logins` table and endpoints, with the roles swapped.

### 3.4 Also needed for sign-in

- **Signed-in devices**: the `sessions` table gets `label`, `kind` (pc, web, ios, android) and `last_used` (written at
  most once a day per session, to stay within the write budget). Profile → Devices lists them, each with Sign out.
- **Delete my account**: required by both stores, and good for GDPR anyway. It removes the player's row, sessions,
  messages and personal data, and anonymises their results on the boards ("Deleted driver"), so standings stay
  correct.
- **Sign in with Apple (guideline 4.8)**: Apple asks apps with third-party login to also offer a privacy-friendly login.
  ACR Daily accounts *are* Steam accounts, and the app is a companion to a Steam game, which is the kind of case review
  usually accepts. The review notes should say so. If Apple refuses anyway, the fallback is QR sign-in from the game
  (§3.3) presented as the main way in, so the app itself starts no third-party login.

## 4. Technical choices

| Option | For | Against | Verdict |
|---|---|---|---|
| **Expo / React Native, native core + WebView for the rest** | One TypeScript codebase for both stores. Same language as the server, so `locales/*.js` and formatting helpers can be shared. EAS builds in the cloud, so **no Mac is needed** (the project's machines are Windows). EAS Update ships JS fixes without store review, which suits ACR Daily's frequent releases. Includes a camera/QR scanner, push, AuthSession and SVG/Skia for maps. | Two front ends to keep in step over time. | **Recommended** |
| Fully native screens for everything from day one | Best feel. | Rewrites about 9,000 lines of page code and their inline JS first. Months before release. | No. Do it gradually instead. |
| PWA (the website, installable) | Cheapest. Camera QR scanning works in the browser. Web push works on iOS 16.4+ when installed. | Not in the App Store or Play Store, which is what was asked for. Weaker push on iOS. | Do the cheap part anyway: a web manifest, and `/q/<c>` working in the browser. |
| Capacitor / thin WebView wrapper | Fast. | Apple rejects "a website in a wrapper" (4.2 minimum functionality). | No. |
| Flutter | Good UI toolkit. | Dart: nothing shared with the JS server or its translations. | No. |

Structure: a new top-level `mobile/` folder (Expo, TypeScript). The API client is typed from the endpoints in use:
`/api/v1` for public data, and the same private endpoints the website uses for "me" things. Tests use Jest, plus a
Maestro flow for sign-in and QR.

Push: a `push_tokens` table (steam_id, Expo push token, platform, language, which notices). The existing notice code
sends through Expo's push service (a single HTTPS call; Expo forwards to APNs and FCM), batched in the existing 5-minute
cron, plus straight away for 1V1 challenges and messages.

## 5. Load on the server (the Cloudflare free plan)

The free plan allows 100,000 Worker requests and 100,000 rows written a day. Edge-cached answers still run the Worker,
so they count. As a rough guide, 1,000 daily phone users each opening the app a few times (home, a board, the inbox
badge) is **30,000–50,000 requests a day**, on top of what the PC apps and website use now.

- The app must not poll in the background. Push replaces polling. In the foreground: the badge every 60 s, live timing
  only while that screen is open, using the `LIVE_SEND_S`/`BOARD_S`-style server-set intervals so they can be slowed
  remotely.
- `/api/v1`'s edge cache keeps database reads down, but not request counts.
- **Realistically, plan for the $5/month Workers Paid plan from launch.** It raises the request limit to 10 million a
  month and removes the 10 ms CPU limit.

## 6. App Store and Google Play

| Topic | Risk | What to do |
|---|---|---|
| Developer accounts | — | Apple Developer Program $99/year; Google Play $25 once. A **new personal Play account must run a closed test with at least 12 testers for 14 days** before it can publish. Start this early, for example with Discord members. Publishing as an organisation needs a D-U-N-S number. |
| Trademarks (Apple 5.2, Play IP policy) | **Medium** | The app is named "ACR Daily", never "Assetto Corsa Rally …". No Kunos, Supernova or 505 logos in the icon or screenshots. The README's disclaimer goes in the description and the About screen. Store screenshots show ACR Daily's own UI. |
| Minimum functionality (Apple 4.2) | Low with the plan above | Native home, profile and inbox, push and QR sign-in are clearly more than a wrapped website. |
| Sign in with Apple (4.8) | Low–medium | §3.4. |
| Account deletion (5.1.1(v), Play data deletion) | Blocker until built | §3.4. Google also wants a deletion web page: `/account/delete`. |
| User content (1.2) | Low | Report, block and the word filter already exist. Add a visible "Report" on messages and comments in the app. |
| Simulated gambling (SS2's credit stakes, Twitch predictions) | Rating only | Credits are never bought or cashed out (`credits.js` already insists on this). Declare "simulated gambling" in the content rating questionnaires, which likely means 12+ / PEGI 12–16. Never sell credits in the app. |
| Donations / supporter perks (3.1.1, 3.2.2) | Medium on iOS | Buy Me a Coffee links that give a supporter badge count as buying a digital perk outside IAP. Hide Donate in the iOS build, or link to it only where the storefront allows external links. Android: allowed. |
| Privacy | Low | Privacy policy page (none found on the site; needed by both stores). Apple's privacy labels and Play's Data safety form: Steam ID, name, avatar, country, push token. No tracking, no ads. |

## 7. Plan and effort

Estimates are for one developer who knows the codebase, working with Claude.

| Phase | Work | Effort |
|---|---|---|
| **0. Server** | `/auth/steam/start?return=app`; `/q/<c>` page and `/auth/qr/start`, `/approve`, `/poll`, `/redeem` (migration `0088_qr_logins`); device columns on `sessions` and the Devices list; account deletion; `push_tokens` and sending push from notices; `.well-known` files; privacy policy; `?app=1` mode for pages. Plus tests in `server/test`. | 1.5–2 weeks |
| **1. PC app** | QR on the launcher's sign-in screen (`signinui.py`) and on the game's PROFILE page when signed out (`ig_profile.py`, `qrcode_min` + `img`); "Sign in on your phone" with ALLOW/NO in the game; strings in all languages (`tools/i18n/extract.py check`); changelog entry. **This phase is useful on its own:** with only phases 0 and 1, QR sign-in already works using the phone's browser. | 3–5 days |
| **2. App MVP** | Expo project; sign-in (Steam and QR); Home (dailies, boards, live), Profile, Inbox, QR scanner, push, settings and language; WebView for everything else; store listings; TestFlight and Play closed testing. | 3–4 weeks + 2 weeks of store review/testing elapsed |
| **3. More native screens** | Time trial, ranked, rallies, events and standings, cups and 1V1s, ranking, driver and team pages, shop, live maps (SVG from `/api/v1/events/<id>/map`). | 4–8 weeks, released as they are ready |

Order: 0 → 1 (ship QR sign-in to PC players early) → 2 → 3.

## 8. Decisions needed

1. **QR direction.** I read "log in in the game via QR" as *the phone signs the game in* (§3.2). Also building the
   reverse (§3.3) costs little. Both, or just §3.2?
2. **App approach.** Native core plus WebView (recommended), or something else?
3. **Store accounts.** Whose name the Apple and Google accounts are in: personal, or an organisation (which needs a
   D-U-N-S number).
4. **Cloudflare paid plan** ($5/month) from the app's launch: yes or no?
5. **Donate on iOS**: hide it (recommended), or check external-link rules per storefront?
