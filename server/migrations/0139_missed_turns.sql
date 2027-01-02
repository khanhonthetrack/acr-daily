-- When a driver missed their first turn in a ranked stage's queue: nobody is out of a later stage within 5 minutes of it
-- (src/liverallies.js LIVE.graceMs, issue #266). Run before the deploy; the server works without it, as before.
ALTER TABLE live_slots ADD COLUMN missed_at INTEGER;
