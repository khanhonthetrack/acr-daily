// What can be told of a mod that waits without anybody trying it (30 Dec 2026: nine stages tried by hand in one afternoon, and the same
// few things were wrong with most of them). The sender's browser looks into the file (src/modfile.js): the ids as the game has them, whether
// it can be opened, whether a stage has an entry in the game's stage list. The sender's own clean run says the rest: with that very file it
// installs, loads and can be finished, and the id is the game's. The admin's page has it as one word, with why.

/** The first app that makes the entry of an ACR Builder stage that brings none, and puts a mod's list under its own (client stageentry.py). */
export const ENTRY_APP = '0.2.38';
/** entry: 'list' (the package has the game's stage list with them in), 'app' (the app makes it), 'none' (nobody would see them), or not known. */
export const ENTRIES = ['list', 'app', 'none'];
const BUILDER = /^Acrb[A-Z0-9]/, ENDS = /Full(Forward|Reverse)$/;         // (AcrbOlympusRallyReverse: its name ends so, no direction)

/** Its stages as the game has them: ACR Builder names a stage's one way FullForward, whatever its pace notes are called. entry: of the file. */
export const tidy = (stages, entry = null) => (stages || []).map((s) => ({ ...s, ...(BUILDER.test(s.stageId) && !ENDS.test(s.stageId) ? { stageId: `${s.stageId}FullForward` } : {}),
  ...(ENTRIES.includes(entry) ? { entry } : {}) }));
/** One never up before, whose file nobody looked into for this (sent before 30 Dec 2026, a .rar): an ACR Builder stage's entry is the app's. */
export const asNew = (stages) => tidy(stages).map((s) => (BUILDER.test(s.stageId) && !s.entry ? { ...s, entry: 'app' } : s));
/** An older app can put it in, and nobody would find it in the game. */
export const needsNewApp = (stages) => (stages || []).some((s) => s.entry === 'app');

const plain = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ł/g, 'l').replace(/[^a-z0-9]/g, '');
/** The name of one the site has already that may be the same stage or car, by its name, or null. known: their names. */
export function twinOf(title, known) {
  const t = plain(title);
  return known.find((n) => { const k = plain(n); return Math.min(k.length, t.length) >= 6 && (t.includes(k) || k.includes(t)); }) || null;
}

/** {say: 'ok' | 'no' | 'try', why: [{ok: true | false | null, text}]}. v: the version to look at; drive: mods.js toDrive of it. */
export function verdict(v, drive, twin = null) {
  const why = [], say = (ok, text) => why.push({ ok, text });
  if (v.kind === 'track') {
    const e = (v.stages || []).map((s) => s.entry), n = (v.stages || []).length;
    if (e.includes('none')) say(false, "no entry for the game's stage list in it: nobody would see it in the game");
    else if (e.includes('app')) say(true, `ACR Daily makes its entry in the game's stage list (app ${ENTRY_APP})`);
    else if (n && e.every((x) => x === 'list')) say(true, 'its list of stages is in it');
    else say(null, "whether the game would list it isn't known (a .7z or .rar, or sent before this was looked at)");
  }
  if (drive.total && drive.done === drive.total) say(true, `its sender drove ${drive.total > 1 ? `all ${drive.total}` : 'it'} to the finish with this very file: it installs, loads, and the id is the game's`);
  else say(null, `not driven by its sender yet: ${drive.done} of ${drive.total}`);
  // (what its maker ticked before sending: a promise, no proof. Sent before there was a list: nothing said)
  if (v.answers) say(v.answers.includes('driven') ? true : null, `its maker ticked: ${v.answers.join(', ') || 'nothing'}`);
  if (!drive.ready) say(null, 'an update of what is open already, not driven by its sender: it goes up with its road from its files (--roads), or with --same if nothing moved');
  if (twin) say(null, `may be the same as ${twin}, which is on the site already`);
  return { say: why.some((x) => x.ok === false) ? 'no' : why.every((x) => x.ok) ? 'ok' : 'try', why };
}
