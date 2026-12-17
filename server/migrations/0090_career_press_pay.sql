-- ROAD TO PRO's interviews change the sponsor's pay at the next rally (docs/career.md, The press; the user, 17 Dec 2026).
-- Needs 0082 first. Apply once:
--   npx wrangler d1 execute acr-daily --remote --file migrations/0090_career_press_pay.sql
ALTER TABLE career_press ADD COLUMN used INTEGER;   -- the rally (event id) its answers were paid or charged at
