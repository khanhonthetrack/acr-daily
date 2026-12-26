// ACR Launcher watched (the user, 26 Dec 2026: "Make sure everything thats possible can be automatised if an update to acr launcher takes
// place"; docs/acr-launcher.md "When ACR Launcher changes"). Its library is read every hour (src/poolmods.js); this looks at the program
// itself, twice a day: its newest version, that its setup can still be had the way the app gets it (client acr_daily/acrlauncher.py), and
// that the few names and formats the app counts on are still in its public source. That is reading it only: nothing of it is kept but which
// of these lines were found. It is ahead of its releases, so a change shows here before players have it.
//
// Nothing changes by itself on what it finds: the admin's Mods tab says what is another way now, and which file of ours that concerns.

const REPO = 'VictorLab75/AssettoCorsaRally-Launcher', RAW = `https://raw.githubusercontent.com/${REPO}/main/`, STATE = 'state:acrlauncher:app';

/** What the app counts on: [its file there, what must be in it, what that is, ours to look at]. */
export const COUNTED_ON = [
  ['src/AcrLauncher.Core/GameInstall.cs', /"~mods"/, 'the folder its mods go in', 'client acrlauncher.py mods'],
  ['src/AcrLauncher.Core/GameInstall.cs', /"ACR-Disabled-Mods"/, 'the folder of the mods switched off', 'client acrlauncher.py OFF_DIR'],
  ['src/AcrLauncher.Core/TableMods.cs', /Stem\s*=\s*"AcrLauncherTables_/, "the name of its merged tables", 'client acrlauncher.py OWN, stagelist.py'],
  ['src/AcrLauncher.Core/Pacenotes.cs', /Stem\s*=\s*"AcrLauncher/, 'the name of its pace notes in the game', 'client acrlauncher.py OWN'],
  ['src/AcrLauncher.Core/CarSetups.cs', /"acr-launcher-setup"/, 'the kind of its setup files', 'client setups.py from_launcher, for_launcher'],
  ['src/AcrLauncher.Core/CarSetups.cs', /FormatVersion\s*\{[^}]*\}\s*=\s*1\s*;/, 'the version of its setup files', 'client setups.py from_launcher, for_launcher'],
  ['src/AcrLauncher.Setup/Program.cs', /Uninstall\\AcrLauncher"/, 'where Windows says it is installed', 'client acrlauncher.py UNINSTALL'],
];
const SETUP = /^AcrLauncher-Setup-[0-9][0-9A-Za-z.]*\.exe$/;       // (as the app looks for it: client acrlauncher.py SETUP)

/** {at: when last looked, version: its newest, released: since when that is known here, other: [{what, where, ours}] what is another way now,
 *  since: from when, error: why it couldn't be looked at}. */
export async function launcherState(env) {
  const r = await env.DB.prepare('SELECT body FROM cache WHERE key = ?').bind(STATE).first();
  try { return r ? JSON.parse(r.body) : {}; } catch { return {}; }
}

export async function watchLauncher(env, now = Date.now(), { get = fetch } = {}) {
  const was = await launcherState(env), ask = (url) => get(url, { headers: { 'User-Agent': 'ACR-Daily' }, signal: AbortSignal.timeout(15000) });
  const to = { ...was, at: now, error: null }, other = [];
  try {
    const files = new Map();
    for (const f of new Set(COUNTED_ON.map((x) => x[0]))) {
      const r = await ask(RAW + f);
      if (!r.ok && r.status !== 404) throw new Error(`${f}: ${r.status}`);         // (GitHub's trouble, not a change)
      files.set(f, r.ok ? await r.text() : null);
    }
    for (const [f, re, what, ours] of COUNTED_ON) if (!re.test(files.get(f) || '')) other.push({ what, where: files.get(f) == null ? `${f} (gone)` : f, ours });
    // (its releases: GitHub answers only so many an hour, for everyone behind our address, so no answer says nothing)
    const r = await ask(`https://api.github.com/repos/${REPO}/releases/latest`).catch(() => null);
    if (r && r.ok) {
      const j = await r.json(), version = String(j.tag_name || '').replace(/^v/i, '').slice(0, 20), setup = (j.assets || []).find((a) => SETUP.test(a.name));
      if (version && version !== was.version) Object.assign(to, { version, released: now });
      if (!setup || !/^sha256:[0-9a-f]{64}$/i.test(setup.digest || '')) other.push({ what: 'its setup in its newest release', where: `release ${version}`, ours: 'client acrlauncher.py newest_setup: the button opens the download page meanwhile' });
    }
    Object.assign(to, { other, since: other.length ? was.since || now : null });
  } catch (e) {
    to.error = String((e && e.message) || e).slice(0, 200);
  }
  await env.DB.prepare('INSERT INTO cache (key, body, expires) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET body = excluded.body, expires = excluded.expires')
    .bind(STATE, JSON.stringify(to), now + 90 * 86400000).run();
  return to;
}
