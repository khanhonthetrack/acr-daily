# Read replicas: more room for the database

All of ACR Daily is one D1 database, and one D1 database answers about 220 calls a second before it starts to refuse some ("D1 DB is overloaded",
1 January 2027). Everything else we do asks it less. This adds room: Cloudflare keeps copies of the database in other regions (replicas), and the
looks that may be a few seconds old are asked of the copy nearest to the player instead of the main one (the primary).

The code is in and **off**. It needs two switches, in this order: replication at Cloudflare, then `REPLICA_SHARE` in `server/wrangler.toml`. Either
one alone changes nothing for anybody.

## What is asked of a copy

With `REPLICA_SHARE` at 100, only these, and only as a GET (the list is `LOOKS` in `server/src/replicas.js`): the daily, time trial, CODRIVER, licence,
world ranking and career boards, the live maps, runs and their traces, the community list, mods, liveries, driver pages.

Always asked of the primary: everything a driver does, signing in, ranked, WRS and custom sessions, a driver's own events, credits, inbox and lobbies.
And in the requests above too:

- who the asker is;
- everything for a driver who did something in the last 30 seconds, so they see it done;
- a board or a list that is built to be kept for everybody;
- an answer that would be "not found" or an error, because the copy may not have it yet. Not "busy": that stays with the copy.

In a sample of 1 January 2027, 22:23 UTC (1,967 requests), these were half of the requests, about a third of the calls and two thirds of what the
database sent. The primary keeps part of that third, so count on a quarter of the calls less, not more. Ranked itself gets no copies, only the room.

## On

Not within an hour of another deploy, and not during a WRS session. Best between 04:00 and 08:00 UTC: how long Cloudflare takes to make the copies of
1 GB, and whether that loads the primary, isn't documented.

1. The server with this code is live, with `REPLICA_SHARE = "0"`.
2. Replication on. In the Cloudflare dashboard, on the [D1 page](https://dash.cloudflare.com/?to=/:account/workers/d1): **acr-daily > Settings >
   Enable Read Replication**. Or by the API, with a token that may edit D1:

   ```sh
   curl -X PUT "https://api.cloudflare.com/client/v4/accounts/ACCOUNT_ID/d1/database/DATABASE_ID" \
     -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"read_replication": {"mode": "auto"}}'
   ```

   (`DATABASE_ID` is in `server/wrangler.toml`, `ACCOUNT_ID` is what `npx wrangler whoami` says.) It is on when a GET of the same address says
   `"read_replication": {"mode": "auto"}`. It costs nothing extra.
3. `REPLICA_SHARE = "10"` in `server/wrangler.toml`, then `npx wrangler deploy`.
4. Look whether the copies really take the questions. Cloudflare doesn't promise that one in Western Europe does, where the primary is too:

   ```sh
   npx wrangler tail --format json | grep '"db {'
   ```

   One request in 25 writes such a line. The ones with `session` true were to be asked of a copy, and `by` says who answered: `{"WEUR": 3, "WEUR primary": 1}`
   is three questions by a copy, one by the primary. If they all say `primary` an hour after step 2, this brings nothing: go back.
5. After an hour without surprises `"50"`, after another one `"100"`.

## What to watch

- The share of 5xx answers, and `refused` in those lines. Refused with `session` true: the copy itself is full (most players are in Western Europe, so
  most go to one copy). Lower the share.
- The calls a second on the primary: in the dashboard, D1 > acr-daily > Metrics by region. They should fall. Cloudflare's figures come half an hour late.
- `Replica disconnected from primary` in the log is no harm by itself: the player got the primary's answer.
- Reports of "I did it and don't see it". A copy is mostly well under a second behind, but nothing guarantees it. Such a report more than once: lower the
  share to 0 and look first.

## Off

1. `REPLICA_SHARE = "0"`, then `npx wrangler deploy`. From then on nothing is asked of a copy. This is all it takes when something is wrong.
2. Replication itself, if it is to go: the same dashboard setting, or the same call with `{"read_replication": {"mode": "disabled"}}`. The copies may
   answer for up to 24 more hours, which doesn't matter with the share at 0, and nothing is lost: the primary has everything.

Cloudflare's own page: <https://developers.cloudflare.com/d1/best-practices/read-replication/>
