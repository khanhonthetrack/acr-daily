-- The post-race interview's voice message (the app's POST-RACE INTERVIEW, src/comments.js; the user, 1 Dec 2026: "use
-- microphone for any comments to the interviewer (max 30secs) ... Then the recording can be played (and introduced by
-- Jimmie) with a radio sound just like in F1"): one per driver and run, a short WAV (8 or 16 kHz, mono, 16-bit).
-- DELETED as soon as its daily is over (midnight UTC; the cron's voiceCleanup, src/comments.js), a time trial's when its
-- week is, anything else after three days. Shown to nobody when its comment is hidden or its driver banned.
CREATE TABLE IF NOT EXISTS comment_voice (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  target    TEXT    NOT NULL,              -- what it's on, as comments.target ('2026-12-01/1', 'tt:...', 'event:...')
  steam_id  TEXT    NOT NULL,
  ms        INTEGER NOT NULL,              -- its length
  data      BLOB    NOT NULL,              -- the WAV
  created   INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS comment_voice_one ON comment_voice (target, steam_id);
CREATE INDEX IF NOT EXISTS comment_voice_created ON comment_voice (created);
