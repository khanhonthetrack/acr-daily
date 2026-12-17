// ROAD TO PRO's press (docs/career.md): after each championship rally and at a pre-season media day, multiple-choice
// interviews whose answers are public quotes; a rival or a winner called out hears of it.
//
// What is said counts at the next rally the driver starts (the user, 17 Dec 2026: "Maybe we can make them affect sponsor
// money ... 20 % per bold answer and calling out your rival. Careful is 5%"; careerdata.js PRESS): a bold answer adds 20 % to
// what the sponsor pays there (the finish, the target, the rival) if the target is met and takes 20 % if it is missed; a
// call-out the same, by finishing ahead of the driver called out (nothing if they don't drive); a careful one adds 5 %; no
// comment, nothing. Answers given after a rally was started count at the one after. Never the prize money, and at most
// PRESS.max either way, so no pay goes below zero.
//
// A round's interview: made for each driver who started it as it settles, 3 questions picked for how it went (a win, a
// podium, points, the back of the field, a retirement; the rival beaten or not; the Finale), open until the next rally
// opens. The media day: 3 questions as the off-season starts (and as a career starts). Answers: POST /api/career/press.

import { PRESS, seeded } from './careerdata.js';

// QUESTIONS: id -> {when (the contexts it fits), q (the question: {rally}, {winner}, {rival}, {pos}, {next}), a: [{t (the
// quote), bold (about the target), rival ('rival' or 'winner': calls them out, and they are told); neither: careful}]}
export const QUESTIONS = {
  win1: { when: ['win'], q: 'You won {rally}. Where did you make the difference?', a: [
    { t: 'Everywhere. And I still had some left.', bold: true },
    { t: 'The second loop. We changed the setup at service and it worked.' },
    { t: 'No idea yet. I need to look at the splits.' }] },
  win2: { when: ['win'], q: 'Can anyone stop you in the championship?', a: [
    { t: 'No.', bold: true },
    { t: 'Of course. There is a long way to go.' },
    { t: 'Ask me after the Finale.' }] },
  pod1: { when: ['podium'], q: 'P{pos} in {rally}. Happy with that?', a: [
    { t: 'No. I came to win, and next time I will.', bold: true },
    { t: 'Yes, good points. We lost time in a few places we can fix.' },
    { t: 'Very happy. I didn\'t expect it.' }] },
  pod2: { when: ['podium', 'points'], q: '{winner} won. Were they just faster?', a: [
    { t: 'They got lucky. It won\'t happen twice.', rival: 'winner' },
    { t: 'Today, yes. We were too slow in the hairpins.' },
    { t: 'Yes. Well driven.' }] },
  pts1: { when: ['points'], q: 'P{pos}. A quiet rally?', a: [
    { t: 'Yes. The next one won\'t be.', bold: true },
    { t: 'Quiet is fine. Points and no damage.' },
    { t: 'Too quiet. I should have pushed more.' }] },
  back1: { when: ['back'], q: 'Only P{pos}. What went wrong?', a: [
    { t: 'Nothing. Next time I\'m at the front.', bold: true },
    { t: 'Wrong tyres. That was my call.' },
    { t: 'I was slow. It happens.' }] },
  dnf1: { when: ['dnf'], q: 'You are out of {rally}. What happened?', a: [
    { t: 'I was pushing. I will push again.', bold: true },
    { t: 'I braked too late. My mistake.' },
    { t: 'I don\'t want to talk about it.' }] },
  dnf2: { when: ['dnf'], q: 'The car looks bad. Can you afford the repairs?', a: [
    { t: 'Easily. I\'ll win it back in {next}.', bold: true },
    { t: 'Yes. It will be ready for {next}.' },
    { t: 'Not all of it. We will fix what we can.' }] },
  rivB: { when: ['rivalBeat'], q: 'You beat {rival}. How does that feel?', a: [
    { t: 'Normal. I\'m faster than {rival}.', rival: 'rival' },
    { t: 'Good, but it\'s one rally. {rival} will be back.' },
    { t: 'Great. It was close.' }] },
  rivL: { when: ['rivalLost'], q: '{rival} beat you. What now?', a: [
    { t: 'Enjoy it, {rival}. It won\'t last.', rival: 'rival' },
    { t: 'We look at the splits and find the time.' },
    { t: 'Nothing. They were better this time.' }] },
  gen1: { when: ['any'], q: '{next} is next. What do you expect?', a: [
    { t: 'To win.', bold: true },
    { t: 'A clean rally and some points.' },
    { t: 'Bad weather, probably.' }] },
  gen2: { when: ['any'], q: 'How is the team?', a: [
    { t: 'The best one here.', bold: true },
    { t: 'Very good. No mistakes at service.' },
    { t: 'Fine. Can we talk about the rally?' }] },
  gen3: { when: ['any'], q: 'Is Hardcore Mode too hard?', a: [
    { t: 'No. If you can\'t handle it, drive slower.', bold: true },
    { t: 'It\'s fair. Everyone has the same rules.' },
    { t: 'Sometimes. Ask me after a puncture.' }] },
  fin1: { when: ['finale'], q: 'The season is over. How was it?', a: [
    { t: 'Good. Next year I win it.', bold: true },
    { t: 'We learned a lot. Now we need more speed.' },
    { t: 'Long. I need a holiday.' }] },
  med1: { when: ['media'], q: 'What is your goal this season?', a: [
    { t: 'The title.', bold: true },
    { t: 'Finish every rally.' },
    { t: 'Have fun and keep the car in one piece.' }] },
  med2: { when: ['media'], q: 'Who is the favourite in your championship?', a: [
    { t: 'Me.', bold: true },
    { t: 'Last season\'s top three.' },
    { t: 'No idea. It looks very close.' }] },
  med3: { when: ['media'], q: 'What do you need to improve?', a: [
    { t: 'Nothing.', bold: true },
    { t: 'The second pass of a loop. I kill the tyres.' },
    { t: 'Braking. I\'m always too late.' }] },
  med4: { when: ['media'], q: 'Why should a sponsor pick you?', a: [
    { t: 'Because I win.', bold: true },
    { t: 'Because I finish.' },
    { t: 'Good question. I\'m cheap.' }] },
  med5: { when: ['media'], q: 'Snow, gravel or tarmac?', a: [
    { t: 'Anything. I\'m quick everywhere.', bold: true },
    { t: 'Gravel.' },
    { t: 'Snow. Until I hit a snowbank.' }] },
};

/** The contexts of a round's interview from its facts (career.js settleRound's f) and the rival's outcome. */
export function contextsOf(f, { finale = false, rival = null } = {}) {
  const out = [];
  if (!f || !f.finished) out.push('dnf');
  else if (f.pos === 1) out.push('win');
  else if (f.pos <= 3) out.push('podium');
  else if (f.pos <= 10 && f.pos * 2 <= Math.max(2, f.finishers || 0) + 1) out.push('points');
  else out.push('back');
  if (rival && f && f.rivalBeaten != null) out.push(f.rivalBeaten ? 'rivalBeat' : 'rivalLost');
  if (finale) out.push('finale');
  return out;
}
const pick = (ids, rand, n, taken = []) => {
  const pool = ids.filter((x) => !taken.includes(x));
  const out = [];
  while (pool.length && out.length < n) out.push(pool.splice(Math.floor(rand() * pool.length), 1)[0]);
  return out;
};
const fitting = (ctx) => Object.keys(QUESTIONS).filter((id) => QUESTIONS[id].when.includes(ctx));
/** A round's 3 questions (the same on every look): [{id, ctx}] — the result's, the rival's or the Finale's, a general one. */
export function roundQuestions(seed, contexts, ctx) {
  const rand = seeded(seed);
  const out = [];
  for (const c of contexts) {
    const id = pick(fitting(c), rand, 1, out.map((x) => x.id))[0];
    if (id) out.push({ id, ctx });
    if (out.length === 2) break;
  }
  for (const id of pick(fitting('any'), rand, 3 - out.length, out.map((x) => x.id))) out.push({ id, ctx });
  return out.slice(0, 3);
}
/** The media day's 3 questions. */
export const mediaQuestions = (seed, ctx = {}) => pick(fitting('media'), seeded(seed), 3).map((id) => ({ id, ctx }));

/** Who an answer calls out (a steam id), or null. */
const targetOf = (a, ctx) => (!a.rival || !ctx ? null : a.rival === 'winner' ? ctx.winnerSid || null : ctx.rivalSid || null);
/** What an answer does to the sponsor's pay at the next rally: {on: 'target' | 'beat' | 'sure', pct, sid, name}. */
function effectOf(a, ctx) {
  const sid = targetOf(a, ctx);
  if (sid) return { on: 'beat', pct: PRESS.bold, sid, name: (a.rival === 'winner' ? ctx.winner : ctx.rival) || 'Driver' };
  return a.bold || a.rival ? { on: 'target', pct: PRESS.bold } : { on: 'sure', pct: PRESS.careful };
}
/** What answered press rows add up to: {target, sure, beat: [{sid, name, pct}]}, in %. */
export function promisesOf(rows) {
  const out = { target: 0, sure: 0, beat: [] };
  for (const r of rows) {
    const qs = JSON.parse(r.questions || '[]'), ans = r.answers ? JSON.parse(r.answers) : [];
    qs.forEach((x, i) => {
      const a = QUESTIONS[x.id] && Number.isInteger(ans[i]) && ans[i] >= 0 ? QUESTIONS[x.id].a[ans[i]] : null;
      if (!a) return;
      const e = effectOf(a, x.ctx);
      if (e.on !== 'beat') { out[e.on] += e.pct; return; }
      const b = out.beat.find((y) => y.sid === e.sid);
      if (b) b.pct += e.pct; else out.beat.push({ sid: e.sid, name: e.name, pct: e.pct });
    });
  }
  return out;
}
/** The % they come to at a rally: met: the target reached; ahead(sid): finished ahead of them (null: they didn't drive). */
export function promisesPct(p, met, ahead) {
  const n = p.sure + (met ? p.target : -p.target) + p.beat.reduce((a, b) => { const x = ahead(b.sid); return a + (x == null ? 0 : x ? b.pct : -b.pct); }, 0);
  return Math.max(-PRESS.max, Math.min(PRESS.max, n));
}
const fill = (s, ctx) => String(s).replace(/\{(\w+)\}/g, (_, k) => (ctx && ctx[k] != null ? ctx[k] : k === 'rival' ? 'your rival' : k === 'next' ? 'the next rally' : ''));
/** A question as the app shows it: {id, q, answers: [{t, rival, effect: {on, pct, name}}]} with its names filled in. */
export function questionOut(x) {
  const Q = QUESTIONS[x.id];
  if (!Q) return null;
  return { id: x.id, q: fill(Q.q, x.ctx), answers: Q.a.map((a) => {
    const { sid, ...effect } = effectOf(a, x.ctx);
    return { t: fill(a.t, x.ctx), rival: !!sid, effect };
  }) };
}
/** Answers [index or -1] to questions [{id, ctx}] -> {quotes [{q, t}], calls [{sid, t}: who is called out, and how]}. */
export function readAnswers(questions, answers) {
  const quotes = [], calls = [];
  questions.forEach((x, i) => {
    const Q = QUESTIONS[x.id];
    const k = answers && Number.isInteger(answers[i]) ? answers[i] : -1;
    const a = Q && k >= 0 && k < Q.a.length ? Q.a[k] : null;
    if (!a) return;
    quotes.push({ q: fill(Q.q, x.ctx), t: fill(a.t, x.ctx) });
    const sid = targetOf(a, x.ctx);
    if (sid && !calls.some((c) => c.sid === sid)) calls.push({ sid, t: fill(a.t, x.ctx) });
  });
  return { quotes, calls };
}

/** The press row of a driver (career_press) as the app shows it. */
export function pressOut(r, now) {
  const qs = JSON.parse(r.questions || '[]');
  const ans = r.answers ? JSON.parse(r.answers) : null;
  return { id: r.id, kind: r.kind, title: r.title, closes: r.closes, open: !r.done && now < r.closes, done: !!r.done,
    questions: qs.map(questionOut).filter(Boolean), answers: ans };
}
/** Public quotes from answered press rows [{steam_id, name, title, questions, answers, done}] -> [{steamId, name, title,
 *  q, t, at}] (the answered ones only, newest first). */
export function quotesOf(rows) {
  const out = [];
  for (const r of rows) {
    const qs = JSON.parse(r.questions || '[]'), ans = r.answers ? JSON.parse(r.answers) : [];
    qs.forEach((x, i) => {
      const Q = QUESTIONS[x.id], k = ans[i];
      if (Q && Number.isInteger(k) && k >= 0 && Q.a[k]) out.push({ steamId: r.steam_id, name: r.name || 'Driver', title: r.title,
        q: fill(Q.q, x.ctx), t: fill(Q.a[k].t, x.ctx), rival: !!targetOf(Q.a[k], x.ctx), at: r.done });
    });
  }
  return out;
}
