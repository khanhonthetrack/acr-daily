-- LIVE NOW in the app (src/presence.js): one row per open app, its own random id and when it last said it was open.
CREATE TABLE IF NOT EXISTS app_presence (
  id TEXT PRIMARY KEY,
  seen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS app_presence_seen ON app_presence (seen);