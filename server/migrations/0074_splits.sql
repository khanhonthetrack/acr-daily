-- Splits (matchmaking, src/rating.js; the user, 11 Dec 2026): from SPLITS_FROM a daily's drivers are cut into splits of
-- about 30 by their rating when the day began, and each split is rated as a race of its own. Apply:
-- npx wrangler d1 execute acr-daily --remote --file=migrations/0074_splits.sql
-- Reverted on 13 Dec 2026 (the user): dailies are one race again. The columns stay (applied on the live D1) but are unused.
ALTER TABLE daily_done ADD COLUMN splits INTEGER;           -- how many splits (NULL: not split)
ALTER TABLE daily_results ADD COLUMN split INTEGER;         -- the driver's split, 1 = the top one (NULL: not split)
ALTER TABLE daily_results ADD COLUMN split_place INTEGER;   -- their place in it (NULL: DNF or not split)
ALTER TABLE daily_results ADD COLUMN split_field INTEGER;   -- drivers in it
ALTER TABLE daily_results ADD COLUMN locked_rating REAL;    -- the rating they were split by (when the day began)
ALTER TABLE daily_results ADD COLUMN rating_before REAL;    -- the rating the daily's change was added to
