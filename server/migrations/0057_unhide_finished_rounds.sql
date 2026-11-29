-- A cup's round that is over shows everything (stages, weather, time of day, every driver's times): clear the hide flags
-- of the matches of rounds already over (the cups' ticks do it from now on, when a round ends).
UPDATE league_events SET hide = NULL WHERE hide IS NOT NULL AND id IN (
  SELECT m.event_id FROM cup_matches m JOIN cups c ON c.id = m.cup_id WHERE m.event_id IS NOT NULL AND (m.round < c.round OR c.status IN ('finished', 'cancelled')));
UPDATE league_events SET hide = NULL WHERE hide IS NOT NULL AND id IN (
  SELECT m.event_id FROM team_cup_matches m JOIN team_cups c ON c.id = m.cup_id WHERE m.event_id IS NOT NULL AND (m.round < c.round OR c.status IN ('finished', 'cancelled')));
