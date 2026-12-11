-- Exact car lists and class results (#119): an event's maker can pick its cars one by one ("RWD without the Audi"),
-- and, with several classes, choose whether its results are split by class or in one table. Apply:
-- npx wrangler d1 execute acr-daily --remote --file=migrations/0078_event_cars.sql
ALTER TABLE league_events ADD COLUMN cars TEXT;
ALTER TABLE league_events ADD COLUMN one_table INTEGER NOT NULL DEFAULT 0;
