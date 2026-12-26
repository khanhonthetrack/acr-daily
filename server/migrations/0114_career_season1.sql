-- ROAD TO PRO's Season 1 made again by the current rules (26 Dec 2026).
-- The live database still has Season 1's championship rallies as the cron made them on 7 December, by the calendar of
-- then: ten championships (five are no longer any), Rally 1 already over, Rally 2 (Sweden) open from 28 December, a
-- Finale with a whole rally's stages, no shakedown. Their marks ('made:0...') tell src/career.js makeSeason the season is
-- made, so the real one (Monte Carlo from 5 January 2027) would never be. Taken away here: those nobody has started,
-- made before the career opens (1 January 2027, 01:00 UTC = 1798765200000), with their marks and their season row (its
-- old points). The cron makes the season again from the opening on. Safe to run twice, and after the opening: what the
-- cron makes then is newer.
DELETE FROM league_events WHERE id IN (SELECT x.event_id FROM career_rounds x WHERE x.kind = 'round' AND x.season = 0
  AND x.created < 1798765200000 AND NOT EXISTS (SELECT 1 FROM league_entries n WHERE n.event_id = x.event_id));
DELETE FROM career_rounds WHERE kind = 'round' AND season = 0 AND created < 1798765200000
  AND NOT EXISTS (SELECT 1 FROM league_events e WHERE e.id = career_rounds.event_id);
DELETE FROM career_marks WHERE at < 1798765200000 AND (key = 'made:0' OR (key LIKE 'made:0:%'
  AND NOT EXISTS (SELECT 1 FROM career_rounds r WHERE r.kind = 'round' AND r.season = 0 AND career_marks.key = 'made:0:' || r.no)));
DELETE FROM league_seasons WHERE name = 'Winter 2027' AND created < 1798765200000
  AND league_id IN (SELECT id FROM leagues WHERE career IS NOT NULL)
  AND NOT EXISTS (SELECT 1 FROM league_events e WHERE e.season_id = league_seasons.id);
