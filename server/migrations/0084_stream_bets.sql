-- Stream bets (src/streambets.js): Twitch Predictions on the dailies for the channel's own stream, opened, closed and
-- settled by the site; the state of it all (one row), and today's best predictors (points won, from Twitch's top
-- predictors of each settled bet).
CREATE TABLE IF NOT EXISTS stream_bets (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  kind      TEXT NOT NULL,                      -- where | line | clean | h2h | record | count
  date      TEXT NOT NULL,                      -- the dailies' day
  slot      INTEGER NOT NULL,                   -- SS1 / SS2
  title     TEXT NOT NULL,
  outcomes  TEXT NOT NULL,                      -- JSON [{key, title, id (Twitch's), points, users, top, from?, to?}]
  subject   TEXT NOT NULL,                      -- JSON: the driver(s) {sid, name, country, seen}, the line
  twitch_id TEXT,                               -- the prediction on Twitch
  status    TEXT NOT NULL,                      -- open | locked | resolved | canceled
  opened    INTEGER NOT NULL,                   -- ms
  locks     INTEGER NOT NULL,                   -- ms: betting closes (or closed)
  deadline  INTEGER,                            -- ms: a quiet bet's end
  winner    TEXT,                               -- the winning outcome's key
  result    TEXT,                               -- what happened, in words
  top       TEXT,                               -- JSON: the best winners [{id, name, won}]
  settled   INTEGER                             -- ms
);
CREATE INDEX IF NOT EXISTS stream_bets_status ON stream_bets (status);
CREATE INDEX IF NOT EXISTS stream_bets_date ON stream_bets (date);
CREATE TABLE IF NOT EXISTS stream_bets_state (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  paused     INTEGER NOT NULL DEFAULT 0,
  kinds      TEXT NOT NULL DEFAULT '["where","line","clean","h2h","record","count"]',
  tick       INTEGER NOT NULL DEFAULT 0,        -- ms: the last time the bets moved on
  idle_since INTEGER NOT NULL DEFAULT 0,        -- ms: nobody on a stage since
  next_at    INTEGER NOT NULL DEFAULT 0,        -- ms: no new bet before
  force      INTEGER NOT NULL DEFAULT 0,        -- "a bet now" pressed
  last_kind  TEXT,
  quiet_slot INTEGER,
  cam        TEXT,                              -- the driver TV shows (the card on the streamer's PC says)
  cam_slot   INTEGER,
  cam_at     INTEGER,
  access     TEXT,                              -- the channel's access token, sealed (src/twitchsubs.js sealToken)
  access_exp INTEGER,
  error      TEXT,                              -- what Twitch said last time it refused
  error_at   INTEGER
);
CREATE TABLE IF NOT EXISTS stream_bet_wins (
  twitch_id TEXT NOT NULL,
  date      TEXT NOT NULL,                      -- the day (UTC) of the stream
  name      TEXT NOT NULL,
  won       INTEGER NOT NULL DEFAULT 0,         -- Channel Points won that day
  bets      INTEGER NOT NULL DEFAULT 0,         -- bets won that day
  PRIMARY KEY (twitch_id, date)
);
