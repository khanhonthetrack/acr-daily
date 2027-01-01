-- Two gaps found as the career's seeding was checked on 1 Jan 2027. Run again, each changes nothing more.
-- 1. A career driver without a place among their championship's members: its rallies were on no list of theirs, and no way back in (three
--    drivers; leaving is refused from now on, src/leaguesapi.js). Not whoever the stewards keep out (league_bans).
INSERT OR IGNORE INTO league_members (league_id, steam_id, joined, role)
  SELECT l.id, d.steam_id, CAST(strftime('%s', 'now') AS INTEGER) * 1000, 'member' FROM career_drivers d JOIN leagues l ON l.career = d.champ
  WHERE NOT EXISTS (SELECT 1 FROM league_bans b WHERE b.league_id = l.id AND b.steam_id = d.steam_id);
-- 2. The championship rallies made before src/career.js SHOWN_BEFORE: their itinerary for everyone 24 hours before they open, as Rally 1's.
UPDATE league_events SET hide = json_set(hide, '$.until', opens - 86400000)
  WHERE hide IS NOT NULL AND json_extract(hide, '$.until') IS NULL AND opens > CAST(strftime('%s', 'now') AS INTEGER) * 1000
    AND id IN (SELECT event_id FROM career_rounds WHERE kind = 'round');
