# Rallye du Touquet: switching to the pack of five

Neyte's pack (v0.3.8) has new versions of the three stages ACR Daily offers one by one (Frencq - Widehem, Camiers -
Longvilliers, Bernieulles - Rollez) and two new ones (Verlincthun - Halinghen, Verchocq - Ergny). The game gives the
three the same names as before, and a run's track is known by its name, so only one set can be offered at a time. The
branch `touquet-pack` holds the switch in two commits:

1. **The app** (`client/`): installing a package can take out the older items it replaces; the photos, tyres and names of
   the stages. It changes nothing by itself: it can go into any release before the switch.
2. **The server** (`server/`): the pack in the catalogue, the three old items off, routes and satellite maps. Merge it on
   the day of the switch, not before: any deploy of it switches.

## The day

**25 December 2026, 04:00 UTC**, when the last open event on the old stages closes. Community Showcase Round 2 opens on 29
December, 18:00 UTC: everyone then drives it on the new ones.

1. The app with commit 1 is released. If its version isn't 0.2.27, correct `TOUQUET_APP` in `server/src/community.js`
   and the tests that name it.
2. overtake.gg still has v0.3.8. If Neyte has put out a newer one, its name, size, checksums and routes have to be read again.
3. Nothing still open uses the stages. Look at events, time trials, cups and custom events whose stages say
   `Rallye du Touquet Frencq`, `Camiers` or `Bernieulles` and that close after now:

   ```sql
   SELECT id, name, closes FROM league_events WHERE stages LIKE '%Rallye du Touquet%' AND closes > unixepoch() * 1000;
   ```

   (Créquy is Seby31's own stage: it stays as it is.) An event that is still open has to close first: its drivers have the old stages.
4. Merge commit 2, deploy the server, then right away run the one migration (never `migrations apply`):

   ```
   npx wrangler d1 execute acr-daily --remote --file=migrations/0103_touquet_pack_routes.sql
   ```

5. Check: DOWNLOADS lists one Touquet item by Neyte, with UPDATE for those who have an old stage; the event builder lists
   five stages under Rallye du Touquet besides Créquy, each asking for the pack; `/lab/map` shows them on their roads.

## What changes for past events

Their results stay as they are. Their stage maps and lengths come from the routes, so an old event on Frencq - Widehem
shows the new road, which stops 1.6 km earlier. Camiers and Bernieulles run on the same roads as before.
