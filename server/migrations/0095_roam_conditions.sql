-- SCHOOL DAILY in any weather and time of day (the user, 18 Dec 2026: "School daily should count for any time and weather
-- condition, but in the leaderboard it should give this info", from 19 Dec 2026; src/roam.js): each best time's weather
-- (the school's: clear, overcast, drizzle, rain, fog) and time of day (minutes from midnight) kept with it.
ALTER TABLE roam_scores ADD COLUMN weather TEXT;
ALTER TABLE roam_scores ADD COLUMN tod INTEGER;
