-- CUSTOM events (the user, 4 Dec 2026: "In custom, its like a server lobby. People can set up their own custom multistage
-- events ... A logo if needed, time, break interval, time interval for drivers, max drivers, public or private, which
-- stages"; "also allow codriver custom events where people can sign up in pairs"). Each one runs as a ranked session
-- does (src/liverallies.js: sign-up, the start list, one car at a time, DRIVE, the judging, the results) under the series
-- key 'cu<id>' and the hidden holder league 'cust<id>'; its own settings here (src/customevents.js).
CREATE TABLE IF NOT EXISTS custom_events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  owner       TEXT    NOT NULL,             -- its maker's Steam id
  name        TEXT    NOT NULL,
  about       TEXT,
  spec        TEXT    NOT NULL,             -- JSON: the event as checkEvent made it (rally, car / car_class, rules, stages, hide)
  starts      INTEGER NOT NULL,             -- ms: registration closes, the start list and the stages come out
  signup_from INTEGER NOT NULL,             -- ms: registration opens
  open_ms     INTEGER NOT NULL,             -- it runs this long from its start (then unfinished: DNF)
  first_ms    INTEGER NOT NULL,             -- the first turn this long after the start
  turn_ms     INTEGER NOT NULL,             -- a driver's turn: this long to start
  gap_ms      INTEGER NOT NULL,             -- the next driver's turn this long after the one before it opened, at least
  break_ms    INTEGER NOT NULL,             -- between stages: in the next stage's queue this long after the finish
  max_drivers INTEGER NOT NULL,             -- registrations taken at most (a crew event: crews)
  public      INTEGER NOT NULL DEFAULT 1,   -- 0: private, its code (or its invite link) to register
  code        TEXT    NOT NULL,
  crew        INTEGER NOT NULL DEFAULT 0,   -- 1: driver and co-driver pairs (only paired drivers start)
  logo        INTEGER,                      -- when its logo was set (custom_logos), null: none
  cancelled   INTEGER NOT NULL DEFAULT 0,
  created     INTEGER NOT NULL,
  updated     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS custom_events_starts ON custom_events (starts);
CREATE INDEX IF NOT EXISTS custom_events_owner ON custom_events (owner, starts);
CREATE TABLE IF NOT EXISTS custom_logos (
  id      INTEGER PRIMARY KEY,              -- the custom event's
  type    TEXT    NOT NULL,
  data    BLOB    NOT NULL,
  updated INTEGER NOT NULL
);
-- a crew event's sign-ups: each one a driver (a car) or a co-driver; partner: the one they asked or are paired with
ALTER TABLE live_signups ADD COLUMN role TEXT;          -- null / 'driver' / 'codriver'
ALTER TABLE live_signups ADD COLUMN partner TEXT;       -- the Steam id asked, or paired with
ALTER TABLE live_signups ADD COLUMN paired INTEGER NOT NULL DEFAULT 0;
ALTER TABLE live_signups ADD COLUMN signal TEXT;        -- a crew's link details for the partner (voice: client crew.py)
