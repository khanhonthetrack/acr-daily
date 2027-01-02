-- A turn of a ranked session counts as missed only when its driver's own app was told of it (src/liverallies.js turnsOf): when it last was.
-- On 1 Jan 2027 the database refused looks by the thousand, and drivers were out for turns they never saw.
ALTER TABLE live_slots ADD COLUMN told_at INTEGER;
