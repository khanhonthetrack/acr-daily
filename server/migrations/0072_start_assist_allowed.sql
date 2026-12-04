-- No driving aids = no ABS or traction control: the starting handbrake assist is allowed in every event (as in REMIX).
-- New and edited events get startAssist from checkEvent; this gives it to the events made before (4 Dec 2026).
-- (0071 is taken by the proteam branch.)
UPDATE league_events SET rules = json_set(rules, '$.startAssist', json('true'))
WHERE json_extract(rules, '$.assists') = 'off' AND json_extract(rules, '$.startAssist') IS NULL;
