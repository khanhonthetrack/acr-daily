-- The questionnaire after a run (the app's questionnaire.py, src/comments.js): the question asked (its id in
-- src/questions.js) and the answer picked (its index), kept with the run's comment. NULL: an older comment, a line alone.
ALTER TABLE comments ADD COLUMN q TEXT;
ALTER TABLE comments ADD COLUMN a INTEGER;
