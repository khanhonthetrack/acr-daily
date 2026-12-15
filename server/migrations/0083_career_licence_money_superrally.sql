-- CAREER (docs/career.md, the user, 14 Dec 2026): licences no longer required, every medal pays; the superrally.
-- Needs 0082 first. Apply:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0083_career_licence_money_superrally.sql
ALTER TABLE career_drivers ADD COLUMN lic_start TEXT;     -- the licence medals held as the career started ({test: medal}): those don't pay
ALTER TABLE league_entries ADD COLUMN superrally INTEGER; -- the stage (0-based) a DNF rejoined the rally at, under the event's rules.superrally (once)
