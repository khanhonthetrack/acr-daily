-- World Rally Series '27 (src/wrs.js loadItineraries): each event's six stages, kept off the public repository so they
-- stay secret until the event's itinerary is out (its Friday 00:00 UTC). stages: JSON [{id, weather, time}] (game stage
-- id, weather key of src/conditions.js WEATHER, 'HH:MM'). Filled by tools/wrs_itinerary.mjs from a private file.
CREATE TABLE IF NOT EXISTS wrs_itineraries (
  season INTEGER NOT NULL,
  round INTEGER NOT NULL,
  stages TEXT NOT NULL,
  updated INTEGER NOT NULL,
  PRIMARY KEY (season, round)
);
