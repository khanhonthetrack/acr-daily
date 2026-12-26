// The career tests' calls to an event, by SS number: a championship rally opens with a shakedown (its stage 0), which these
// skip before SS1. fromSs1(send) wraps a test's own send(path, body): 'start' is the skip and SS1's begin, `no` counts from
// SS1. A start refused is the server's own answer to 'start'. ssStages: an event's stages without the shakedown.
import { shakedownOf } from '../src/leagues.js';

export const APP = 'ACR-Daily/0.2.33 public';        // (the first app that knows a shakedown)
export const ssStages = (json) => { const s = JSON.parse(json); return JSON.stringify(s.slice(shakedownOf(s))); };
export const fromSs1 = (env, send) => async (path, body = null, ...rest) => {
  const m = path.match(/^\/api\/events\/(\d+)\/(\w+)$/);
  const ev = m && body && await env.DB.prepare('SELECT stages FROM league_events WHERE id = ?').bind(+m[1]).first();
  if (!ev || !shakedownOf(JSON.parse(ev.stages))) return send(path, body, ...rest);
  if (m[2] !== 'start') return send(path, body.no == null ? body : { ...body, no: body.no + 1 }, ...rest);
  const skipped = await send(`/api/events/${m[1]}/skip`, { car: body.car }, ...rest);
  if (skipped.status >= 300) return send(path, body, ...rest);
  return send(`/api/events/${m[1]}/begin`, { no: 1, at: body.at, car: body.car }, ...rest);
};
