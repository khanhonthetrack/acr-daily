-- PARTY: hotseat, several people on one PC (17 Dec 2026, src/party.js, docs/party-mode.md).
CREATE TABLE IF NOT EXISTS parties (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  code    TEXT NOT NULL UNIQUE,                  -- /p/<code>, the QR on the host's screen
  host    TEXT NOT NULL,                         -- whose app runs it
  state   TEXT NOT NULL DEFAULT 'open',          -- open | over
  mode    TEXT,                                  -- rally (a party rally) | official (a daily...); NULL: not picked yet
  spec    TEXT,                                  -- JSON: the rally (checkRally), or {what: 'ss1'...}
  created INTEGER NOT NULL,
  expires INTEGER NOT NULL,
  ended   INTEGER
);
CREATE INDEX IF NOT EXISTS parties_host ON parties (host, state);
-- Who takes turns. steam_id NULL: a guest, a name the host typed. ok: the host let them in. left_at: out (kept: the
-- standings have them). skipped: the stage they asked to drive later.
CREATE TABLE IF NOT EXISTS party_seats (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  party_id INTEGER NOT NULL,
  steam_id TEXT,
  name     TEXT NOT NULL,
  joined   INTEGER NOT NULL,
  ok       INTEGER NOT NULL DEFAULT 0,
  left_at  INTEGER,
  car      TEXT,
  skipped  INTEGER
);
CREATE INDEX IF NOT EXISTS party_seats_party ON party_seats (party_id);
CREATE UNIQUE INDEX IF NOT EXISTS party_seats_one ON party_seats (steam_id) WHERE left_at IS NULL AND steam_id IS NOT NULL;
-- A party rally's stage times.
CREATE TABLE IF NOT EXISTS party_times (
  party_id   INTEGER NOT NULL,
  seat_id    INTEGER NOT NULL,
  no         INTEGER NOT NULL,
  status     TEXT NOT NULL,                      -- finished | dnf
  total_ms   INTEGER,
  penalty_ms INTEGER,
  created    INTEGER NOT NULL,
  PRIMARY KEY (party_id, seat_id, no)
);
-- READY, pressed on the driver's own phone, for one official event: without it the host's PC can't drive it for them.
CREATE TABLE IF NOT EXISTS party_ready (
  seat_id INTEGER NOT NULL,
  cid     TEXT NOT NULL,                         -- '2026-12-18/1', 'cp:2026-12-18', 'tt:2026-12-14/1'
  at      INTEGER NOT NULL,
  PRIMARY KEY (seat_id, cid)
);
