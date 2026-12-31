-- A season's class lock (src/classlock.js; issue #190): 1 = a driver keeps the class of the first round they start for the whole season,
-- 0 = any class of a round's, as before. Before the server's deploy: every read of a season names it.
ALTER TABLE league_seasons ADD COLUMN class_lock INTEGER NOT NULL DEFAULT 0;
