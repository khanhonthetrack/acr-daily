// The site as it is packed for the server (wrangler's esbuild: every file in one). A name two files have is numbered in one of them there,
// and a function put into a page as its text (achievementIcon.toString()) then asks for a name the page hasn't got. On 30 Dec 2026 a new
// import changed the files' order, TIERS became TIERS2, and every driver's page stood empty below the rating for eight hours; every other
// test runs the files as they are. So: each page of the packed site has no name in its scripts that the unpacked one hasn't.
// node --test test/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import worker from '../src/index.js';
import { fakeD1, sid } from './faked1.mjs';

const esbuild = await import('esbuild').catch(() => null);          // (wrangler's own; without npm ci: no test)
const PAGES = ['/', '/tt', '/rallies', '/wrs', '/cups', '/ranked', '/custom', '/1v1', '/career', '/licences', '/ranking', '/teams', '/mods', '/mods/new',
  '/liveries', '/setups', '/stats', '/donate', '/guide', '/changelog', '/credits', '/shop', '/report', '/inbox', '/developers', '/admin', '/lab/map',
  `/d/${sid(1)}`, '/t/1', '/e/1', '/l/abcdefgh', '/run/1', '/calendar', '/me'];
const names = (html) => new Set([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].flatMap((m) => m[1].match(/[A-Za-z_$][\w$]*/g) || []));

test('packed for the server, no page asks for a name it hasn\'t got', { skip: !esbuild && 'no esbuild here' }, async () => {
  const dir = await mkdtemp(join(tmpdir(), 'acr-bundle-'));
  try {
    const out = join(dir, 'worker.mjs');
    await esbuild.build({ entryPoints: [fileURLToPath(new URL('../src/index.js', import.meta.url))], outfile: out, bundle: true, format: 'esm', target: 'es2022',
      platform: 'node', conditions: ['workerd', 'worker', 'browser'], logLevel: 'silent' });
    // (a file's own names stand at the start of a line there; one numbered inside a function is numbered in all of it, and harmless)
const text = await readFile(out, 'utf8'), top = new Set([...text.matchAll(/^(?:var|let|const|class|(?:async )?function\*?) ([\w$]+)/gm)].map((m) => m[1]));
    // (files that import each other: all their names in one line, `var A, B, C;`)
    for (const [, list] of text.matchAll(/^var ([\w$]+(?:, [\w$]+)+);$/gm)) list.split(', ').forEach((n) => top.add(n));
    assert.ok(top.size > 1000, 'the packed file reads otherwise now: look at this test');
    const packed = (await import(pathToFileURL(out))).default, { env, db } = fakeD1(), ctx = { waitUntil() {} };
    db.prepare("INSERT INTO players (steam_id, name, created) VALUES (?, 'Ann', 1)").run(sid(1));
    const get = async (w, path) => { const r = await w.fetch(new Request('https://acrdaily.com' + path), env, ctx); return r.status === 200 ? r.text() : ''; };
    let seen = 0;
    for (const path of PAGES) {
      const [a, b] = [await get(worker, path), await get(packed, path)], have = names(a);
      assert.equal(!!a, !!b, path);
      if (!a) continue;
      seen++;
      const odd = [...names(b)].filter((n) => !have.has(n) && top.has(n));
      assert.deepEqual(odd, [], `${path}: numbered by the packing: give them names no other file has`);
    }
    assert.match(await get(packed, `/d/${sid(1)}`), /achievementIcon/, 'a driver\'s page is among them');
    assert.ok(seen > 20, `${seen} pages looked at`);
  } finally { await rm(dir, { recursive: true, force: true }); }
});
