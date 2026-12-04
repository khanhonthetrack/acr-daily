# Live relay (ghost cars)

`relay.py` passes each driver's position on to everyone else on the same stage, so the app can draw them
where they are right now. Every signed-in app sends its car while on a stage, ghost cars on or off: with them on
you see every driver; with them off the app only sends (`"watch": false` in its hello) and the relay sends it nobody
else's. Standard library only (Python 3.9+), nothing stored. The protocol is at the top of
`relay.py`; the app's side is `client/acr_daily/livelink.py`.

## Run it

```bash
python3 relay.py --host 0.0.0.0 --port 8765
```

`GET /` answers how many drivers are connected. The app connects to `ws://<host>:8765/live` (the "Live server"
in the ghost car set-up; the default is the Raspberry Pi on the local network).

## On the Raspberry Pi, for good

Copy `relay.py` to `~/acr-live/` and `acr-live.service` to `~/.config/systemd/user/`, then:

```bash
systemctl --user daemon-reload && systemctl --user enable --now acr-live.service
sudo loginctl enable-linger indycheck      # keeps it running without anyone logged in
```

## For players outside the local network

Tailscale Funnel can publish it over HTTPS on the Pi's existing name (443 and 8443 are already Immich's):

```bash
sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8765
```

The app's live server is then `wss://immich.tail0d617f.ts.net:10000/live`. Anyone can connect: names are
not checked yet (a ticket from the ACR Daily server would do it).

## Rooms of their own

A `track` or `s` message may carry `"room": "<tag>"`: the driver is then in a room of that tag on the stage, apart from
everyone else on it (only the drivers with the same tag hear each other). A relay without this puts everyone in the
stage's own room: update `relay.py` on the Pi and restart it (`systemctl --user restart acr-live.service`).

## Community servers

Anyone can run a relay for their own events: a club, a championship, drivers far from the Pi. They register it on
acrdaily.com/servers (name, region, the address the apps connect to, public or for their own events only) and get a
SERVER CODE (`<id>.<64 hex digits>`, shown once). It can be used at once:
drivers see on the event's page which server it runs on, and who runs it. An admin can take a misused one off
(`POST /api/admin/relays/<id>/approve {"on": false}`).

- **Windows:** `ACR-Daily-Server.exe` (`acrserver.py` in a window, built by `client/build_server.bat` and the release
  workflow): paste the code, pick the port, START. It shows whether ACR Daily hears from it, and the drivers on it.
  `ACR-Daily-Server.exe --nogui` runs it without the window.
- **Linux or a Raspberry Pi:** `python3 relay.py --port 8765 --server-code <code>` (or `RELAY_SERVER_CODE`, or
  `--server-code-file`).

With a code, the relay only lets in drivers whose ticket was made for it (the site signs it with that server's key
and puts its id in it, `r`), and tells ACR Daily every minute that it is up and how many drivers it has
(`POST /api/relays/heartbeat`, signed with the same key). It is listed as online for 3 minutes after a heartbeat.

An organizer picks a server for a championship (its page, owner settings: the championship's events and its rallies'
events) or for a custom event (its form). The app asks `GET /api/live/relay?room=<its room>` for the rooms
`ev:<id>`, `live:<id>` and a custom crew's `cu:<id>`, and connects there with a ticket for that server; the dailies,
time trials and free practice stay on ACR Daily's relay. Results and standings never go through a community server:
it carries the ghost cars, WATCH and TV, and crew voice only.

At home the port (TCP 8765) must be forwarded on the router to the PC running it; the address registered must be the
public one (a private or local address is refused). Behind a tunnel that gives `wss://`, register that address.
