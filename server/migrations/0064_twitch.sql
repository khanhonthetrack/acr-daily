-- Twitch (src/twitchsubs.js): drivers' linked Twitch accounts, the channel's current subscribers (kept from Twitch's
-- EventSub), the alerts the stream overlays show (subs, gifts, Bits, raids, follows, Channel Points sounds) and the
-- channel's own sign-in (kept, encrypted: the sound reward's redemptions are fulfilled or refunded with it).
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
  seq    INTEGER PRIMARY KEY AUTOINCREMENT,     -- the overlays' place in the list (never used twice)
  id     TEXT NOT NULL UNIQUE,                  -- Twitch's message id: a delivery sent twice is kept once
  kind   TEXT NOT NULL,                         -- sub | resub | gift | cheer | raid | follow | sound
  name   TEXT NOT NULL,                         -- who ("Anonymous" for an anonymous gift or cheer)
  amount INTEGER,                               -- gift: subs given; cheer: Bits; raid: viewers; resub: months
  tier   INTEGER,
  sound  TEXT,                                  -- sound: the sound's name
  at     INTEGER NOT NULL                       -- ms (a sound: when it plays)
);
CREATE INDEX IF NOT EXISTS twitch_alerts_at ON twitch_alerts (at);
CREATE TABLE IF NOT EXISTS twitch_channel (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  broadcaster_id TEXT NOT NULL,
  login      TEXT NOT NULL,
  refresh    TEXT,                              -- the channel's refresh token, AES-GCM with a key from TWITCH_CLIENT_SECRET
  reward_id  TEXT,                              -- the "Play a sound" Channel Points reward (made by this app)
  sound_cost INTEGER NOT NULL DEFAULT 300,
  sounds     TEXT NOT NULL DEFAULT '[]',        -- JSON: the names viewers may type (the sound board's file names)
  next_sound INTEGER NOT NULL DEFAULT 0,        -- ms: the earliest the next sound may play
  revoked    TEXT,                              -- what Twitch stopped (a revocation), null while all is well
  updated    INTEGER NOT NULL
);
