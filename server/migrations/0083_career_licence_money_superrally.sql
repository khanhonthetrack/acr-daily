-- CAREER (docs/career.md, the user, 14 Dec 2026): the superrally.
-- Needs 0082 first. Apply:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0083_career_licence_money_superrally.sql
ALTER TABLE league_entries ADD COLUMN superrally INTEGER; -- the stage (0-based) a DNF rejoined the rally at, under the event's rules.superrally (once)
