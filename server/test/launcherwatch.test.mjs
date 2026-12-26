// ACR Launcher watched (src/launcherwatch.js): what the app counts on in it, its newest version, its setup.
import test from 'node:test';
import assert from 'node:assert/strict';
import { COUNTED_ON, launcherState, watchLauncher } from '../src/launcherwatch.js';
import { fakeD1 } from './faked1.mjs';

const SOURCE = { GameInstall: 'x "~mods" y "ACR-Disabled-Mods"', TableMods: 'const string Stem = "AcrLauncherTables_9_P";', Pacenotes: 'const string Stem = "AcrLauncherPacenotes_9_P";',
  CarSetups: 'ShareFormat = "acr-launcher-setup"; public int FormatVersion { get; set; } = 1;', Program: String.raw`@"Software\Microsoft\Windows\CurrentVersion\Uninstall\AcrLauncher"` };
const release = (v, more = {}) => ({ tag_name: 'v' + v, assets: [{ name: `AcrLauncher-Setup-${v}.exe`, digest: 'sha256:' + 'a'.repeat(64), ...more }] });
const web = (src, rel, status = 404) => async (url) => {
  if (url.includes('api.github.com')) return rel ? Response.json(rel) : new Response('slow down', { status: 403 });
  const s = src[/(\w+)\.cs$/.exec(url)[1]];
  return s == null ? new Response('no', { status }) : new Response(s);
};

test('as it was; a new version; what changed is named, since when, and ours to look at', async () => {
  const { env } = fakeD1({});
  assert.deepEqual(await launcherState(env), {});
  await watchLauncher(env, 1000, { get: web(SOURCE, release('0.1.21')) });
  assert.deepEqual(await launcherState(env), { at: 1000, error: null, version: '0.1.21', released: 1000, other: [], since: null });
  await watchLauncher(env, 2000, { get: web(SOURCE, null) });
  assert.deepEqual([(await launcherState(env)).version, (await launcherState(env)).other], ['0.1.21', []], 'GitHub too busy to say: no news');
  const changed = { ...SOURCE, CarSetups: SOURCE.CarSetups.replace('= 1', '= 2'), GameInstall: null };
  await watchLauncher(env, 3000, { get: web(changed, release('0.2.0', { digest: null })) });
  const s = await launcherState(env);
  assert.deepEqual([s.version, s.released, s.since, s.other.map((x) => x.what)], ['0.2.0', 3000, 3000,
    ['the folder its mods go in', 'the folder of the mods switched off', 'the version of its setup files', 'its setup in its newest release']]);
  assert.ok(s.other.every((x) => x.ours && x.where));
  // GitHub's own trouble is no change of ACR Launcher's: what was found stays
  await watchLauncher(env, 4000, { get: web({}, null, 500) });
  const t = await launcherState(env);
  assert.deepEqual([t.other.length, t.since, /500/.test(t.error)], [4, 3000, true]);
  await watchLauncher(env, 5000, { get: web(SOURCE, release('0.2.0')) });
  assert.deepEqual([(await launcherState(env)).other, (await launcherState(env)).since], [[], null]);
  assert.ok(COUNTED_ON.length >= 7);
});
