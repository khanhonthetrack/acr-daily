// ROAD TO PRO's press (docs/career.md; the user, 14 Dec 2026: "design that how you answer in interviews (multiple choice
// questions) affect the sponsors, similar as in F1"; their picks: after each championship rally and a pre-season media
// day, the answers public quotes, a rival called out told). Each answer moves the driver's image (careerdata.js TRAITS:
// Showman, Professional, Fan favourite, 0-100), and the image is what the sponsors' pitches look at (src/careermarket.js).
//
// A round's interview: made for each driver who started it as it settles (pressStmts), 3 questions picked for how it
// went (a win, a podium, points, the back of the field, a retirement; the rival beaten or not; the Finale), open until
// the next rally opens. The media day: 5 questions as the off-season starts (and as a career starts). Not answered by
// its close: "no comment" (careerdata.js IMAGE.noComment, a question). Answers: POST /api/career/press.

import { IMAGE, moveImage, imageOf, seeded, TRAITS } from './careerdata.js';

const S = (n) => ({ showman: n }), P = (n) => ({ professional: n }), F = (n) => ({ fans: n });
const mix = (...xs) => Object.assign({}, ...xs);

// QUESTIONS: id -> {when (the contexts it fits), q (the question: {rally}, {winner}, {rival}, {pos}, {next}), a: [{t (the
// quote), fx (the image's moves), rival ('rival' or 'winner': calls them out, and they are told)}]}
export const QUESTIONS = {
  win1: { when: ['win'], q: 'A win in {rally}. Where did you find the time?', a: [
    { t: 'Everywhere. I could have gone faster, honestly, but there was no need.', fx: mix(S(7), P(-2)) },
    { t: 'The second loop. We changed the set-up at the Service Park and the car came alive.', fx: P(7) },
    { t: 'In the noise from the fans. Every corner, they were there. This one is for them.', fx: F(7) }] },
  win2: { when: ['win'], q: 'Is the championship yours to lose now?', a: [
    { t: 'It was always mine. The others are racing for second.', fx: mix(S(8), F(-2)) },
    { t: 'One rally at a time. Nothing is won until the Finale closes.', fx: P(6) },
    { t: 'I just want to keep enjoying it. If the points come, they come.', fx: F(5) }] },
  pod1: { when: ['podium'], q: 'P{pos} in {rally}. Happy with that?', a: [
    { t: 'Happy? I came here to win. A podium is the least I expect.', fx: S(6) },
    { t: 'It\'s good points. We know where we lost time and we\'ll fix it.', fx: P(6) },
    { t: 'A podium in my first season? I\'ll be smiling all week.', fx: F(6) }] },
  pod2: { when: ['podium', 'points'], q: '{winner} won it. Was it simply quicker than you?', a: [
    { t: 'Quicker? They had the road open for them. Give me the same luck next time.', fx: S(6), rival: 'winner' },
    { t: 'They were quicker on the second loop. We lost time in the hairpins, and that\'s our homework.', fx: mix(P(6), S(-2)) },
    { t: 'Fair play to them. Great driving, and I\'ll take them on next time.', fx: F(6) }] },
  pts1: { when: ['points'], q: 'P{pos}: a quiet rally for you?', a: [
    { t: 'Quiet? Wait until you see the onboard. I was flat where others lifted.', fx: S(5) },
    { t: 'We banked points and kept the car in one piece. That matters over a season.', fx: P(6) },
    { t: 'Quiet on the clock maybe, but the crowd at the Service Park was something else.', fx: F(5) }] },
  back1: { when: ['back'], q: 'Down in P{pos}. What went wrong?', a: [
    { t: 'Nothing went wrong. Wait until the next one, then talk to me.', fx: mix(S(5), P(-2)) },
    { t: 'We got the tyres wrong and paid for it. Lesson learned.', fx: P(6) },
    { t: 'Not my day, but the fans stayed out in the cold for us. I owe them a better one.', fx: F(6) }] },
  dnf1: { when: ['dnf'], q: 'Your rally ended early. What happened?', a: [
    { t: 'I was pushing for the win. No regrets: that\'s how I drive.', fx: S(7) },
    { t: 'My mistake. I braked too late, and it cost the team a lot of work.', fx: mix(P(5), F(2)) },
    { t: 'I\'m gutted, mostly for the people who came to watch.', fx: F(6) }] },
  dnf2: { when: ['dnf'], q: 'That\'s a big repair bill. Worried about the money?', a: [
    { t: 'Money is for spending. Fast cars cost money.', fx: S(6) },
    { t: 'We have a plan for it. The car will be ready for {next}.', fx: P(6) },
    { t: 'The mechanics will be up all night. I\'ll be bringing the coffee.', fx: F(6) }] },
  rivB: { when: ['rivalBeat'], q: 'You finished ahead of {rival} this time. A message sent?', a: [
    { t: 'Message sent. {rival} knows where to find me: ahead.', fx: S(7), rival: 'rival' },
    { t: 'It\'s one rally. {rival} is quick and we\'ll be close all season.', fx: P(6) },
    { t: 'It makes the fight more fun for everyone watching.', fx: F(5) }] },
  rivL: { when: ['rivalLost'], q: '{rival} beat you again. Is that getting to you?', a: [
    { t: 'Again? Enjoy it while it lasts, {rival}.', fx: S(7), rival: 'rival' },
    { t: 'We study their times, stage by stage. The gap is getting smaller.', fx: P(6) },
    { t: 'Not at all. I love a proper rivalry, and so do the fans.', fx: F(5) }] },
  gen1: { when: ['any'], q: '{next} is next. What do you expect there?', a: [
    { t: 'A win. Write it down.', fx: S(6) },
    { t: 'Clean stages and points. The weather will decide a lot there.', fx: P(5) },
    { t: 'Big crowds, I hope. I want to give them a show.', fx: mix(F(5), S(1)) }] },
  gen2: { when: ['any'], q: 'How do you get on with your crew?', a: [
    { t: 'They build it, I make it look fast.', fx: mix(S(6), F(-2)) },
    { t: 'They are the reason we finish. Every repair was on time.', fx: P(6) },
    { t: 'They\'re family. We eat together, win together.', fx: F(6) }] },
  gen3: { when: ['any'], q: 'Some say Hardcore Mode is too harsh. Your view?', a: [
    { t: 'Harsh is good. It sorts the drivers from the passengers.', fx: S(6) },
    { t: 'It rewards preparation. You manage the car, not just drive it.', fx: P(6) },
    { t: 'It\'s why people watch: anything can happen.', fx: F(5) }] },
  fin1: { when: ['finale'], q: 'The Finale is done. How do you sum up the season?', a: [
    { t: 'A warning to everyone for next season.', fx: S(7) },
    { t: 'We learned a lot, and we know exactly what to work on.', fx: P(6) },
    { t: 'Thank you to everyone who followed us. It meant everything.', fx: F(7) }] },
  med1: { when: ['media'], q: 'A new season. What is the target?', a: [
    { t: 'The title. Anything else is a failure.', fx: S(7) },
    { t: 'Finish every rally, score every time, and see where it leaves us.', fx: P(7) },
    { t: 'To enjoy it, and to give the fans something to cheer.', fx: F(7) }] },
  med2: { when: ['media'], q: 'Who is the driver to beat in your championship?', a: [
    { t: 'Me. Next question.', fx: S(7) },
    { t: 'Last season\'s top three. They know the roads and they finish.', fx: P(6) },
    { t: 'Everyone has a chance. That\'s what makes it great to watch.', fx: F(5) }] },
  med3: { when: ['media'], q: 'What would you change about your driving?', a: [
    { t: 'Nothing. Others should change theirs.', fx: S(6) },
    { t: 'Consistency on the second pass of a loop. The tyres go off.', fx: P(7) },
    { t: 'More time with the fans at the Service Park.', fx: F(6) }] },
  med4: { when: ['media'], q: 'Sponsors are watching. What do you offer them?', a: [
    { t: 'Headlines. Put your name on my car and people will see it.', fx: S(7) },
    { t: 'Reliability: a car on the podium and in one piece.', fx: P(7) },
    { t: 'People. My supporters will buy what I drive for.', fx: F(7) }] },
  med5: { when: ['media'], q: 'Snow, gravel or tarmac?', a: [
    { t: 'Whatever the others hate most.', fx: S(5) },
    { t: 'Gravel. It rewards a good set-up.', fx: P(5) },
    { t: 'Snow: the crowds in Sweden are the best.', fx: F(5) }] },
};

/** The contexts of a round's interview from its facts (careerdata.js objectiveUnits' f) and the rival's outcome. */
export function contextsOf(f, { finale = false, rival = null } = {}) {
  const out = [];
  if (!f || !f.finished) out.push('dnf');
  else if (f.pos === 1) out.push('win');
  else if (f.pos <= 3) out.push('podium');
  else if (f.pos <= 10 && f.pos * 2 <= Math.max(2, f.finishers || 0) + 1) out.push('points');
  else out.push('back');
  if (rival && f && f.finished != null) out.push(f.rivalBeaten ? 'rivalBeat' : 'rivalLost');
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
/** The media day's 5 questions. */
export const mediaQuestions = (seed, ctx = {}) => pick(fitting('media'), seeded(seed), 5).map((id) => ({ id, ctx }));

/** Who an answer calls out (a steam id), or null. */
const targetOf = (a, ctx) => (!a.rival || !ctx ? null : a.rival === 'winner' ? ctx.winnerSid || null : ctx.rivalSid || null);
const fill = (s, ctx) => String(s).replace(/\{(\w+)\}/g, (_, k) => (ctx && ctx[k] != null ? ctx[k] : k === 'rival' ? 'your rival' : k === 'next' ? 'the next rally' : ''));
/** A question as the app shows it: {id, q, answers: [{t, fx, rival}]} with its names filled in. */
export function questionOut(x) {
  const Q = QUESTIONS[x.id];
  if (!Q) return null;
  return { id: x.id, q: fill(Q.q, x.ctx), answers: Q.a.map((a) => ({ t: fill(a.t, x.ctx), fx: a.fx, rival: !!targetOf(a, x.ctx) })) };
}
/** Answers [index or -1] to questions [{id, ctx}] -> {image (moved), fx (the sum), quotes [{q, t}], rival (a sid called
 *  out, or null)}. */
export function applyAnswers(image, questions, answers) {
  let img = { ...image };
  const fx = Object.fromEntries(TRAITS.map((k) => [k, 0]));
  const quotes = [];
  let rival = null;
  questions.forEach((x, i) => {
    const Q = QUESTIONS[x.id];
    const k = answers && Number.isInteger(answers[i]) ? answers[i] : -1;
    const a = Q && k >= 0 && k < Q.a.length ? Q.a[k] : null;
    const move = a ? a.fx : IMAGE.noComment;
    img = moveImage(img, move);
    for (const t of TRAITS) fx[t] += move[t] || 0;
    if (a) quotes.push({ q: fill(Q.q, x.ctx), t: fill(a.t, x.ctx) });
    if (a && targetOf(a, x.ctx)) rival = targetOf(a, x.ctx);
  });
  return { image: img, fx, quotes, rival };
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

/** The image of a driver row, moved and clamped: the UPDATE's values. */
export const imageStmt = (env, sid, image, now) => env.DB.prepare('UPDATE career_drivers SET showman = ?, professional = ?, fans = ?, updated = ? WHERE steam_id = ?')
  .bind(image.showman, image.professional, image.fans, now, sid);
export { imageOf };
