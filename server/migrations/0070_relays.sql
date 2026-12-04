-- COMMUNITY SERVERS (4 Dec 2026, the user: "Build community relay servers and dedicated servers app for it"): a relay
-- (live/relay.py, or the ACR Daily Server app) run by a player or a club. Its own key (secret: 32 bytes as hex) signs the
-- tickets of the drivers sent to it and its heartbeat; the events (a championship's, a custom event's) that pick it send
-- their drivers' ghost cars and crew voice through it (src/relays.js).
CREATE TABLE IF NOT EXISTS relays (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  owner    TEXT    NOT NULL,             -- steam_id of who runs it
  name     TEXT    NOT NULL,
  region   TEXT    NOT NULL,             -- RELAY.regions
  url      TEXT    NOT NULL,             -- ws://host:port/live or wss://host/live: where the apps connect
  secret   TEXT    NOT NULL,             -- its key (hex): the server's code is '<id>.<secret>', shown to its owner
  public   INTEGER NOT NULL DEFAULT 1,   -- 1: any organizer's events may use it; 0: its owner's only
  approved INTEGER,                      -- when it was approved (ms; an admin, or its owner a community organizer); NULL: not yet
  seen     INTEGER,                      -- its last heartbeat (ms)
  drivers  INTEGER NOT NULL DEFAULT 0,   -- connected at its last heartbeat
  version  TEXT,
  removed  INTEGER NOT NULL DEFAULT 0,
  created  INTEGER NOT NULL,
  updated  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS relays_owner ON relays (owner);
ALTER TABLE leagues ADD COLUMN relay_id INTEGER;         -- a championship's (or a rally's) server; NULL: ACR Daily's
ALTER TABLE custom_events ADD COLUMN relay_id INTEGER;   -- a custom event's server; NULL: ACR Daily's
