-- Stages ACR Remixer makes (src/remixstages.js; the user, 2 Dec 2026: "include stage remixer in events and championships
-- and cups 1v1 and others. Organizers could just put a seed/random number"): a remixed stage an organizer picked is a
-- route of its own (its track a name of ACR DAILY's, its stage id the remixer's SG<seed>L<length><Stage>FullForward, no
-- points: each driver's app makes the stage and its route on their PC), with what makes it again: {level, seed,
-- length, version}. Every event, cup, 1V1 or time trial then takes it as any other stage.
ALTER TABLE routes ADD COLUMN remix TEXT;
