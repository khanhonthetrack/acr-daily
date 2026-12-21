-- A team's own words on its page (#163, 21 Dec 2026): a description (about, its links clickable on the page) and up to
-- five #labels (labels: a JSON list such as ["casual","oceania"], written by the captain as "#casual #oceania").
-- Apply: npx wrangler d1 execute acr-daily --remote --file=migrations/0097_team_about.sql
ALTER TABLE teams ADD COLUMN about TEXT;
ALTER TABLE teams ADD COLUMN labels TEXT;