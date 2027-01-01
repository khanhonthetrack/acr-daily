-- Four indexes against "D1 DB is overloaded. Too many resources consumed within a 10 second window" (1 Jan 2027: one request in ten refused in a
-- ranked session). No data changes. Safe to apply twice, and before or after the deploy. Making them reads four tables once: not during a session.
-- A kept copy's time without its body (src/cache.js cached).
CREATE INDEX IF NOT EXISTS cache_expires ON cache (key, expires);
-- Who did something lately (src/achievements.js achievementsTick): from the indexes alone, without the runs' traces, the entries' cars and the
-- whole of the credits' history.
CREATE INDEX IF NOT EXISTS runs_recent ON runs (date, steam_id, created);
CREATE INDEX IF NOT EXISTS league_entries_updated ON league_entries (updated, steam_id);
CREATE INDEX IF NOT EXISTS credit_ledger_created ON credit_ledger (created, steam_id);
