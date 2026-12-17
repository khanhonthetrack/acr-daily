-- FREE ROAM in SAPPORO TEINE RALLY SCHOOL (src/roam.js; the app's roam.py): each driver's best on each activity's board
-- (a speed trap's km/h, a drift zone's points, a timed run's ms, the longest airtime's ms), for fun, no credits.
CREATE TABLE IF NOT EXISTS roam_scores (
  board TEXT NOT NULL,
  steam_id TEXT NOT NULL,
  value INTEGER NOT NULL,
  car TEXT,
  at INTEGER NOT NULL,
  PRIMARY KEY (board, steam_id)
);
CREATE INDEX IF NOT EXISTS roam_scores_board ON roam_scores (board, value);
