-- Issue #170: a driver's time zone, as their browser says it on their calendar's page: a round open for days is an all-day
-- event in MY CALENDAR's feed, on the driver's own days (src/ics.js). NULL: their country's, else UTC. Apply before the deploy.
ALTER TABLE calendar_feeds ADD COLUMN tz TEXT;
