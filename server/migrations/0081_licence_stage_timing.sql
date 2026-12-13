-- CAREER > LICENCES timed start to finish (src/licences.js LC.stageTimed, 13 Dec 2026, the user: "modify the licence
-- stages so that the time on the whole stage matters, not just a particular turn"). The runs so far were each test's
-- section alone (a flying start, the run-up not timed): not comparable with a run timed from a standing start at the
-- start line, so the boards and medals start again. The old runs are kept as they were, in lc_runs_section.
ALTER TABLE lc_runs RENAME TO lc_runs_section;
DROP INDEX IF EXISTS lc_runs_board;
CREATE INDEX IF NOT EXISTS lc_runs_section_board ON lc_runs_section (test, total_ms);
CREATE TABLE IF NOT EXISTS lc_runs (
  test        TEXT NOT NULL,
  steam_id    TEXT NOT NULL,
  total_ms    INTEGER NOT NULL,           -- the best run's time: the game's clock, start line to finish line
  clock_ms    INTEGER,
  resets      INTEGER NOT NULL DEFAULT 0,
  splits      TEXT,                       -- JSON [ms...]: the best run's clock at the split points
  app_version TEXT,
  at          INTEGER NOT NULL,           -- when the best run was sent
  runs        INTEGER NOT NULL DEFAULT 1, -- finished runs sent, all told
  PRIMARY KEY (test, steam_id)
);
CREATE INDEX IF NOT EXISTS lc_runs_board ON lc_runs (test, total_ms);
