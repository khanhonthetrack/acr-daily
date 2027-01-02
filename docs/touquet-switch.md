# Rallye du Touquet: switching to the pack of five

Neyte's pack (v0.3.8) has new versions of the three stages ACR Daily offers one by one (Frencq - Widehem, Camiers -
Longvilliers, Bernieulles - Rollez) and two new ones (Verlincthun - Halinghen, Verchocq - Ergny). The game gives the
three the same names as before, and a run's track is known by its name, so only one set can be offered at a time.

**The switch happens by itself on 25 December 2026, 04:00 UTC** (`TOUQUET_FROM` in `server/src/community.js`), when the
last open event on the old stages closes. Community Showcase Round 2 opens on 29 December, 18:00 UTC: everyone then drives
it on the new ones. At that moment:

- the three old items go out of the catalogue and the pack comes in (`off`, by the clock);
- the first cron run moves the five routes from `routes_next` into `routes` (`server/src/routesnext.js`).

Until then, whoever makes an event on one of the three sees a warning, in the form and for a spreadsheet: a new version
comes on that date, so close the event before it or open it after.

## Before the day

1. Release the app, 0.2.27 or newer: it takes the old stages out when the pack goes in. If its version isn't 0.2.27,
   correct `TOUQUET_APP` in `server/src/community.js` and the tests that name it.
2. Run the one migration, any time before (never `migrations apply`). It makes `routes_next` and puts the routes in it:

   ```
   npx wrangler d1 execute acr-daily --remote --file=migrations/0103_touquet_pack_routes.sql
   ```

3. Deploy the server.
4. overtake.gg still has v0.3.8. If Neyte has put out a newer one, its name, size, checksums and routes have to be read again.
5. See which events are open at that moment. Créquy is Seby31's own stage: it stays as it is.

   ```sql
   SELECT id, name, opens, closes FROM league_events WHERE stages LIKE '%Rallye du Touquet%' AND closes > 1798171200000;
   ```

## After it

DOWNLOADS lists one Touquet item by Neyte, with UPDATE for those who have an old stage; the event builder lists five
stages under Rallye du Touquet besides Créquy, each asking for the pack; `/lab/map` shows them on their roads.
## What changes for past events

Their results stay as they are. Their stage maps and lengths come from the routes, so an old event on Frencq - Widehem
shows the new road, which stops 1.6 km earlier. Camiers and Bernieulles run on the same roads as before.

## v0.5: a sixth stage

Neyte's v0.5 (24 December 2026) adds Lebiez - Créquy (8.7 km), service parks, new road edges and TV cameras. The roads of the
other five are v0.3.8's, so their routes, events and times stay. overtake.gg only has the newest version: until the server asks
for v0.5, whoever downloads the pack is told it is the wrong version. Run its one migration, then deploy the server:

```
npx wrangler d1 execute acr-daily --remote --file=migrations/0112_lebiez_crequy.sql
```

Drivers with v0.3.8 then see UPDATE. No new app is needed (0.2.27 on); the next one hides the new stage's files with the pack's.

v0.5.2 (26 December 2026) reworks the wet roads and the lighting. Its six roads, stage list and houses are v0.5's, so there is no
migration of its own: deploy the server (after 0112, if that hasn't run yet). Drivers with an older one then see UPDATE.

## v0.8: eight stages

Neyte's v0.8 (2 January 2027) adds Bimont - Embry (8.5 km) and Aix-en-Issart - Sempy (13.5 km) and has new versions of the six. Their roads are
v0.5.2's to the centimetre, so their routes, events and times stay. Run its one migration, then deploy the server:

```
npx wrangler d1 execute acr-daily --remote --file=migrations/0137_touquet_v08.sql
```

Drivers with an older one then see UPDATE. No new app is needed (0.2.27 on); from 0.3.4 on HIDE hides the new stages' files with the pack's.

## Albert Palahí's full Tossa de Mar: the same moment

The full version (`palahi-tossa-full`, app 0.2.29 or newer) takes the demo's place on 25 December 2026, 04:00 UTC too
(`TOSSA_FROM`). The game calls the demo's stage "Costa Brava Rally Tram Nord" and the full one's "Costa Brava Tram Nord", so
the first cron run after that also moves the events that haven't opened yet over to the new name. Past events keep the
demo's road. His Semetín is offered from the deploy on.

Run its migration before the deploy, after 0103:

```
npx wrangler d1 execute acr-daily --remote --file=migrations/0107_palahi_tossa_semetin.sql
```

If the deploy comes after that moment, nothing else changes: the first cron run does it all.

## Albert Palahí's Semetín goes to ACR Launcher: 7 January 2027, 07:00 UTC

ACR Launcher's library has it since 30 December 2026 as *Barum Rally Zlín* (v0.9), and that one has priority: ours (v0.8.1 r3) goes. Its
road is another one: "Tam" starts 213 m further on, and both directions go round behind the bus stop at km 6.5. The last event open on r3
closes on 7 January, 06:00 UTC, so `SEMETIN_FROM` (`server/src/community.js`) makes the change an hour later, for results that come in late:

- our item goes out of DOWNLOADS and the library's comes in, with the names its two stages had;
- the next cron run puts the new road's routes in the place of r3's (read from r4: v0.9 has them to the centimetre) and moves the stars.

Until then DRIVE offers our version to anyone with the other one, which they may have from ACR Launcher or from his own installer. From then
on whoever still has ours sees it as not installed: the button takes ours out and opens ACR Launcher. Only the app from 0.2.38 does that, so
older ones aren't offered it. Whoever makes an event that is open at that moment is warned.

Run its two migrations once, before that moment, then deploy the server:

```
npx wrangler d1 execute acr-daily --remote --file=migrations/0117_semetin_r4.sql
npx wrangler d1 execute acr-daily --remote --file=migrations/0122_semetin_launcher.sql
```

On the day, see that app 0.2.38 is out, and which events are open:

```sql
SELECT id, name, opens, closes FROM league_events WHERE stages LIKE '%Barum Czech Rally%' AND closes > 1799305200000;
```
