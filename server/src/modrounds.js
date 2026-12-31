// The weekly rounds of the mods' check (the user, 31 Dec 2026: "I'm planning, for next year, to do mod checks weekly ... Think about it as a conference
// submission system"; "deadline is monday midnight"): what is in by the closing time is tried in the game over the days after, and its maker has an
// answer by the end of them. The one place that knows the days: /mods/submit (src/modcallpage.js), Your mods, the form's last word and the admin page
// all ask here. Each page shows them in its reader's own time.
//
//   MODS_ROUND_DAY     the day a round closes, 0 Sunday ... 6 Saturday, at 23:59 (1, Monday)
//   MODS_ROUND_ANSWER  how many days later the answers are out at the latest, at 23:59 (2, Wednesday)
//   MODS_ROUND_ZONE    whose 23:59 it is, summer time and all (Europe/Warsaw, where they are checked)
//   MODS_ROUNDS_FROM   no round closes before this day (2027-01-04)

const DAY = 86400000, ZONE = 'Europe/Warsaw', formats = new Map();
const num = (s, or, max) => (/^\d$/.test(String(s ?? '')) && +s <= max ? +s : or);
/** The clock of a zone at a moment, as if it were UTC. A zone nobody knows: ZONE. */
function clockAt(ms, zone) {
  let f = formats.get(zone);
  if (!f) {
    const make = (z) => new Intl.DateTimeFormat('en-GB', { timeZone: z, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' });
    try { f = make(zone); } catch { f = make(ZONE); }
    formats.set(zone, f);
  }
  const p = Object.fromEntries(f.formatToParts(ms).map((x) => [x.type, +x.value]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second);
}
/** The moment that zone's clock shows this (a time as if it were UTC). Twice: the first guess may lie across a change of the clocks. */
function momentOf(clock, zone) {
  let ms = clock;
  for (let i = 0; i < 2; i++) ms += clock - clockAt(ms, zone);
  return ms;
}

/** The round something sent at `at` is in: {closes, answer} (ms). */
export function roundOf(at, env = {}) {
  const from = Date.parse(env.MODS_ROUNDS_FROM || '2027-01-04') || 0, day = num(env.MODS_ROUND_DAY, 1, 6), days = num(env.MODS_ROUND_ANSWER, 2, 6), zone = env.MODS_ROUND_ZONE || ZONE;
  const t = Math.max(Math.floor(at / 1000) * 1000, from), today = Math.floor(clockAt(t, zone) / DAY) * DAY, last = DAY - 60000;
  let d = today + ((day - new Date(today).getUTCDay() + 7) % 7) * DAY;
  if (momentOf(d + last, zone) <= t) d += 7 * DAY;
  return { closes: momentOf(d + last, zone), answer: momentOf(d + days * DAY + last, zone) };
}
/** The next n rounds. */
export function rounds(now, n, env = {}) {
  const out = [roundOf(now, env)];
  while (out.length < n) out.push(roundOf(out.at(-1).closes + 1000, env));
  return out;
}
