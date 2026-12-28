-- Two indexes for what the server read most (28 Dec 2026: the World Rally Series' prize check read the whole credit ledger each time the
-- live rally list was asked for, 5.8 of 8.3 billion rows on 27 Dec). No data changes. Safe to apply twice; any time, no deploy needed.
-- "Is this special event's prize paid?" (src/liverallies.js payPrize): only those rows of the ledger, by their event.
CREATE INDEX IF NOT EXISTS credit_ledger_special ON credit_ledger (ref) WHERE kind = 'special-prize';
-- A driver's own licence runs (src/licences.js).
CREATE INDEX IF NOT EXISTS lc_runs_driver ON lc_runs (steam_id);
