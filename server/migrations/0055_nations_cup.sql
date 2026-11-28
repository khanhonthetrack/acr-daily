-- A nations cup (src/nations.js): the country a driver joined for, kept for the whole cup whatever flag they pick
-- later. NULL in every other cup. A nations cup's matches (cup_matches.a, b, winner) hold the countries' codes.
ALTER TABLE cup_entries ADD COLUMN nation TEXT;
