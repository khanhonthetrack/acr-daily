// A rally's or championship's description: its http(s) addresses as links, never HTML (#113, 11 Dec 2026). The page's
// own aboutText, taken from the championship page and run on a tiny DOM.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { leaguePage } from '../src/leaguepages.js';

function aboutText() {
  const html = leaguePage('abc12345', {}).toString();
  const src = html.match(/function aboutText\(node,s\)\{[\s\S]*?return node\}/)[0];
  const document = {
    createTextNode: (t) => ({ text: t }),
    createElement: (tag) => ({ tag }),
  };
  return new Function('document', src + '; return aboutText;')(document);
}
const node = () => { const n = { kids: [] }; n.appendChild = (k) => n.kids.push(k); return n; };

test('a description\'s addresses are links; the rest stays text, markup too', async () => {
  const f = aboutText();
  const n = f(node(), 'Rules: https://example.com/rules.pdf. Discord (https://discord.gg/abc) <b>hi</b> http://x.y/a?b=1&c=2');
  const links = n.kids.filter((k) => k.tag === 'a');
  assert.deepEqual(links.map((a) => a.href), ['https://example.com/rules.pdf', 'https://discord.gg/abc', 'http://x.y/a?b=1&c=2']);
  assert.ok(links.every((a) => a.rel.includes('noopener') && a.target === '_blank'));
  const text = n.kids.map((k) => k.text ?? `[${k.textContent}]`).join('');
  assert.equal(text, 'Rules: [https://example.com/rules.pdf]. Discord ([https://discord.gg/abc]) <b>hi</b> [http://x.y/a?b=1&c=2]');
  assert.ok(n.kids.filter((k) => k.text).some((k) => k.text.includes('<b>hi</b>')));   // (as text, not markup)
  assert.equal(f(node(), 'javascript:alert(1) no link').kids.filter((k) => k.tag === 'a').length, 0);
  assert.equal(f(node(), '').kids.length, 0);
});
