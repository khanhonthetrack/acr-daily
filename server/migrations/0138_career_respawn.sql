-- CAREER's rallies with manual respawn on (src/careerdata.js CAREER_RULES; the user, 2 Jan 2027): the ones already made, not settled or closed yet
-- (Season 1's, the side events). The preseason's, driven without, is left as it was. Safe to apply twice.
UPDATE league_events SET rules = json_set(rules, '$.respawn', json('true'))
  WHERE id IN (SELECT event_id FROM career_rounds WHERE kind != 'preseason' AND settled IS NULL)
  AND closes > CAST(strftime('%s', 'now') AS INTEGER) * 1000;
