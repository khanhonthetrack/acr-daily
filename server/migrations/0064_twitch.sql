-- Twitch (src/twitchsubs.js): drivers' linked Twitch accounts, the channel's current subscribers (kept from Twitch's
-- EventSub), and the alerts the stream overlay shows (subs, gifts, Bits, raids, follows).
CREATE TABLE IF NOT EXISTS twitch_links (
  steam_id  TEXT PRIMARY KEY,                   -- the driver
  twitch_id TEXT NOT NULL UNIQUE,               -- their Twitch user id (one driver per Twitch account)
  login     TEXT NOT NULL,                      -- twitch.tv/<login>
  name      TEXT NOT NULL,                      -- their Twitch display name
  linked    INTEGER NOT NULL                    -- ms
);
CREATE TABLE IF NOT EXISTS twitch_subs (
  twitch_id TEXT PRIMARY KEY,                   -- a subscriber to the channel, linked or not
  login     TEXT,
  tier      INTEGER NOT NULL,                   -- 1, 2 or 3 (Twitch's 1000 / 2000 / 3000)
  gift      INTEGER NOT NULL DEFAULT 0,
  updated   INTEGER NOT NULL                    -- ms
);
CREATE TABLE IF NOT EXISTS twitch_alerts (
  id     TEXT PRIMARY KEY,                      -- Twitch's message id: a delivery sent twice is kept once
  kind   TEXT NOT NULL,                         -- sub | resub | gift | cheer | raid | follow
  name   TEXT NOT NULL,                         -- who ("Anonymous" for an anonymous gift or cheer)
  amount INTEGER,                               -- gift: subs given; cheer: Bits; raid: viewers; resub: months
  tier   INTEGER,
  at     INTEGER NOT NULL                       -- ms
);
CREATE INDEX IF NOT EXISTS twitch_alerts_at ON twitch_alerts (at);
