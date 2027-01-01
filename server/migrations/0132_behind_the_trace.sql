-- Two indexes against "D1 DB is overloaded" (1 Jan 2027). No data changes. Safe to apply twice, and before or after the deploy. Making them reads
-- every run's row once, its trace with it: some seconds in which other questions wait.
-- The live table has `slot` and `started_at` behind `trace` (added to it later), and SQLite reads a row from its front: a daily's 471 runs for the
-- board took 85 ms (2 ms for the columns before the trace), after every run anyone sent.
CREATE INDEX IF NOT EXISTS runs_day ON runs (date, slot, created, id, steam_id, status, started_at, total_ms);
-- A driver's runs of a daily: on every start, run and look at it.
CREATE INDEX IF NOT EXISTS runs_driver_day ON runs (steam_id, date, slot, created, status, started_at, total_ms);
