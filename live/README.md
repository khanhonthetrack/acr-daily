# The live relay

There are two, and the app can't tell them apart:

- **[`cloudflare/`](cloudflare/README.md)**: a Cloudflare Worker, the official relay from 0.3.1 on.
- **`relay.py`**: the same in Python, for a machine of your own. It was the official one before. The rest of this page is
  about it, and "How it behaves" holds for both, but for the slow connections' queues.

`relay.py` passes each driver's position on to everyone else on the same stage, so the app can show them where they
are right now: ghost cars, WATCH, and the voice fallback for CODRIVER crews. It's a small WebSocket server in
standard-library Python (3.9 or newer) that stores nothing. The protocol is described at the top of `relay.py`; the
app's side is `client/acr_daily/livelink.py`.

Every signed-in app sends its car while on a stage. With ghost cars off it only sends (`"watch": false` in its hello),
and the relay sends it nobody else's.

## Run it

```bash
python3 relay.py --key-file ~/acr-live/live.key --host 127.0.0.1 --port 8765
```

Apps connect to `ws://<host>:8765/live` (or `wss://` behind a TLS proxy). `GET /` answers with how many drivers are
connected. The address the app uses is the one the server gives it with its ticket (`LIVE_SERVER` in
`server/wrangler.toml`), else `LIVE_SERVER` in `client/acr_daily/ghostcars.py`; a player can override it in SETTINGS, and `ACR_DAILY_LIVE_SERVER` overrides it while developing.

**Names are checked.** Before connecting, the app gets a ticket from the ACR Daily server (`POST /api/live/ticket`):
its driver's Steam id and name, signed, valid for six hours (`server/src/livetickets.js`). The relay checks the
signature with a key derived from the server's admin key, which lets it check tickets and nothing else. Make the key
file once:

```bash
read -rs -p 'ADMIN_KEY: ' K; echo
printf 'live-relay|%s' "$K" | sha256sum | cut -d' ' -f1 > ~/acr-live/live.key
unset K
```

Changing `ADMIN_KEY` means updating this file. Without a key the relay takes the names it's told, which is only for
testing on one PC. One connection per driver: a new one closes the old.

## Keeping it running (systemd)

Copy `relay.py` and `live.key` to `~/acr-live/` and `acr-live.service` to `~/.config/systemd/user/`, then:

```bash
systemctl --user daemon-reload
systemctl --user enable --now acr-live.service
sudo loginctl enable-linger "$USER"     # keeps it running without anyone logged in
```

After updating `relay.py`: `systemctl --user restart acr-live.service`.

The official relay ran on a Raspberry Pi until 0.3.0, published over HTTPS with Tailscale Funnel
(`sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8765`). Any TLS reverse proxy works the same way.

## How it behaves

- **Rooms.** Drivers are grouped by stage. A message can carry a `room` tag (a ranked session, a custom event, a CODRIVER
  crew as `cp:<lobby>`), and then only drivers with the same tag on that stage hear each other.
- **Stage names in every language.** The game reports each stage in its player's language ("Grèce Elatia inversé",
  "希腊 埃拉蒂亚反向"). The relay loads the server's `/api/stagenames` at start and every hour, keeps a copy in
  `stagenames.json`, and keys its rooms by the stage itself, so every driver sees every other whatever their game's
  language. `--stage-names <url>` points elsewhere; empty turns it off.
- **Bandwidth.** Each driver gets the 12 nearest drivers within 600 m in full and everyone else once a second. Thirty
  drivers on one stage take about 0.8 MB/s out and 14 % of a Pi 5 core.
- **WATCH** can ask for one driver's every message however far away (`follow`), or a list of drivers whatever room
  they're in (`want`), which is how TV follows an event's drivers.
- **Slow connections.** Each connection has its own bounded send queue that drops the oldest frames, so one slow player
  can't stall anyone else.

## Several regions

Relays can form a mesh so players connect to one near them: `--node-id` (a unique id), `--peer-port` (a port for other
relays only, on a private network), and `--peer ws://<other relay>:<peer port>/live` for each other relay. Peers
authenticate with a key derived from the same key file. `--drain-peer` hands drivers over to another relay when this one
is stopped.
