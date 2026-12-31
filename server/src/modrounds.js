// The weekly rounds of the mods' check (the user, 31 Dec 2026: "I'm planning, for next year, to do mod checks weekly ... Think about it as a conference
// submission system"): what is in by the closing time is tried in the game over the days after, and its maker has an answer by the end of them. The one
// place that knows the days: /mods/submit (src/modcallpage.js), Your mods, the form's last word and the admin page all ask here.
//
//   MODS_ROUND_DAY     the day a round closes, 0 Sunday ... 6 Saturday, at 20:00 UTC (5, Friday): the same day in Europe and in America
//   MODS_ROUND_ANSWER  how many days later the answers are out at the latest, at 20:00 UTC (2, Sunday)
//   MODS_ROUNDS_FROM   no round closes before this day (2027-01-04)

const DAY = 86400000, HOUR = 20;
const num = (s, or, max) => (/^\d$/.test(String(s ?? '')) && +s <= max ? +s : or);

/** The round something sent at `at` is in: {closes, answer} (ms). */
export function roundOf(at, env = {}) {
  const from = Date.parse(env.MODS_ROUNDS_FROM || '2027-01-04') || 0, day = num(env.MODS_ROUND_DAY, 5, 6), days = num(env.MODS_ROUND_ANSWER, 2, 6);
  const t = Math.max(at, from), start = Math.floor(t / DAY) * DAY, ahead = (day - new Date(start).getUTCDay() + 7) % 7;
  const closes = start + ahead * DAY + HOUR * 3600000;
  const c = t < closes ? closes : closes + 7 * DAY;
  return { closes: c, answer: c + days * DAY };
}
/** The next n rounds. */
export function rounds(now, n, env = {}) {
  const first = roundOf(now, env);
  return Array.from({ length: n }, (_x, i) => ({ closes: first.closes + i * 7 * DAY, answer: first.answer + i * 7 * DAY }));
}
