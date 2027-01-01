-- Rookie is one group (the user, 1 Jan 2027; src/careerdata.js PYRAMID.rookie): everyone in it in group 1, whoever joins later too (the
-- smallest group there is). Its season's points are its own (ROOKIE_POINTS, ROOKIE_POWER). Right before the server's deploy.
UPDATE career_drivers SET grp = 1 WHERE champ = 'rookie-m' AND COALESCE(grp, 0) <> 1;
UPDATE league_seasons SET power = '[50,45,40,35,30,25,20,15,10,5]', points = json_object('table', json((WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 410)
  SELECT json_group_array(CASE WHEN i <= 10 THEN json_extract('[500,480,460,445,435,428,422,416,410,405]', '$[' || (i - 1) || ']') ELSE 411 - i END) FROM n)), 'finisher', 1)
  WHERE name = 'Winter 2027' AND league_id IN (SELECT id FROM leagues WHERE career = 'rookie-m');
