-- Switchback School R3 changes the 32-character telemetry name but keeps the same stage ID and road.
-- Keep the previous route for results. Only one name should offer the stage in new events.
-- Apply with the catalogue update, between events on this stage.
INSERT INTO routes (track, points, length, updated, stage_id, contributed_by)
  SELECT 'Contour Stages Switchback School', points, length, updated, stage_id, contributed_by
  FROM routes WHERE track = 'Contour Stages Free Draw Hairpin' AND stage_id = 'ContourLidarebbcea16b100FullForward'
  ON CONFLICT (track) DO NOTHING;
-- An older client must not reattach the ID by replacing the old game-files estimate.
UPDATE routes SET stage_id = NULL,
  contributed_by = CASE WHEN contributed_by = 'game-files' THEN NULL ELSE contributed_by END
  WHERE track = 'Contour Stages Free Draw Hairpin' AND stage_id = 'ContourLidarebbcea16b100FullForward'
  AND EXISTS (SELECT 1 FROM routes WHERE track = 'Contour Stages Switchback School' AND stage_id = 'ContourLidarebbcea16b100FullForward');

-- As in 0113, leave events that have already opened alone.
UPDATE league_events SET stages = replace(stages, '"Contour Stages Free Draw Hairpin"', '"Contour Stages Switchback School"')
  WHERE stages LIKE '%"Contour Stages Free Draw Hairpin"%' AND opens > CAST(strftime('%s', 'now') AS INTEGER) * 1000
  AND EXISTS (SELECT 1 FROM routes WHERE track = 'Contour Stages Switchback School' AND stage_id = 'ContourLidarebbcea16b100FullForward');
UPDATE custom_events SET spec = replace(spec, '"Contour Stages Free Draw Hairpin"', '"Contour Stages Switchback School"')
  WHERE spec LIKE '%"Contour Stages Free Draw Hairpin"%' AND starts > CAST(strftime('%s', 'now') AS INTEGER) * 1000
  AND EXISTS (SELECT 1 FROM routes WHERE track = 'Contour Stages Switchback School' AND stage_id = 'ContourLidarebbcea16b100FullForward');
