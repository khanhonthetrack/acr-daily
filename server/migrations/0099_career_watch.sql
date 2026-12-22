-- CAREER's watchlist (src/careerwatch.js): car models a driver watches at the auction house and the dealer, and the
-- alerts already sent for them (each once). The user, 22 Dec 2026: "some kind of watchlist so people can mark as
-- watched and there is notification".
CREATE TABLE IF NOT EXISTS career_watch (
  steam_id TEXT NOT NULL,
  car      TEXT NOT NULL,                 -- a car model's id (cars.js)
  created  INTEGER NOT NULL,
  PRIMARY KEY (steam_id, car)
);
CREATE INDEX IF NOT EXISTS career_watch_car ON career_watch (car);
CREATE TABLE IF NOT EXISTS career_alerts (
  steam_id TEXT NOT NULL,
  ref      TEXT NOT NULL,                 -- l:<lot> listed, e:<lot> ending, b:<lot>:<hour> bids, s:<batch>:<car> low stock, r:<batch>:<car> new stock
  at       INTEGER NOT NULL,
  PRIMARY KEY (steam_id, ref)
);
