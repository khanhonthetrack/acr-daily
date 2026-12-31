# The live relay on Cloudflare

Ghost cars, WATCH and CODRIVER's voice fallback, at `wss://live.acrdaily.com/live`. It is a Worker of its own (`acr-daily-live`), so if it
stops, the website, the dailies and the rallies go on.

- `src/relay.js`: the rooms, who hears whom. The same words and rules as `../relay.py`, without its mesh of several relays.
- `src/index.js`: the connections, in one Durable Object. Nothing is stored.

## Deploy

The site first (`server/`): this Worker gets the tickets' key and the stages' names from its `liveInternal` entry, which only this Worker's
binding reaches. There is no secret to set. Then, here:

```bash
npx wrangler deploy
curl https://live.acrdaily.com/        # "ACR Daily live relay: 0 drivers ..."
```

The first deploy makes the address `live.acrdaily.com`. A later one restarts the relay: the apps are back by themselves within seconds.

**Order.** 1. the site, 2. this Worker, 3. an app that goes here (0.3.1 on). To move the relay later, change `LIVE_SERVER` in
`server/wrangler.toml` and deploy the site: those apps follow at their next ticket.

**Apps up to 0.3.0** know only the old address. Drivers there and here don't see each other.

## Cost

Durable Objects are part of Workers Paid. A driver on a stage sends 10 messages a second, and 20 count as one request ($0.15 a million after the
first): about $3 a month for 15 drivers on a stage day and night, $6 for 30. What goes out is free, and one object running all the time stays
within the plan. Cloudflare's dashboard has a spending limit for Durable Objects.

## Tests

`node --test live/cloudflare/test/*.test.mjs` (part of `npm test` in `server/`). The app's own link against this Worker, in Cloudflare's runtime:

```bash
npx wrangler dev --port 8801 --var LIVE_OPEN:1                                   # names not checked: tests only
npx wrangler dev --port 8802 --inspector-port 9302 --persist-to /tmp/w2 --var LIVE_KEY:$(printf '%02x' $(seq 0 31))
cd ../../client
ACR_TEST_LIVE=ws://127.0.0.1:8801/live ACR_TEST_LIVE_CHECKED=ws://127.0.0.1:8802/live \
  python3 -m unittest tests.test_livelink.Relay tests.test_livelink.CheckedNames
```
