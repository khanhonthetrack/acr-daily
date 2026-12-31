// "Are you sure?" without the browser's window (src/sure.js, issue #241): the second press on the button does it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { sureJs } from '../src/sure.js';

test("no page asks with the browser's own window", () => {
  const dir = new URL('../src/', import.meta.url);
  for (const f of readdirSync(dir).filter((x) => x.endsWith('.js') && x !== 'sure.js')) {
    const hits = readFileSync(new URL(f, dir), 'utf8').split('\n').filter((l) => !/^\s*(\/\/|\*)/.test(l) && /(?<![\w.$])confirm\(/.test(l));
    assert.deepEqual(hits.map((l) => l.trim().slice(0, 120)), [], `${f}: sure(button, text), or no question at all (src/sure.js)`);
  }
});

function page() {
  let now = 1000;
  const on = {}, body = [];
  const node = () => ({ style: {}, kids: [], classList: { set: new Set(), add(c) { this.set.add(c); }, remove(c) { this.set.delete(c); } }, offsetWidth: 200, offsetHeight: 60,
    setAttribute() {}, appendChild(k) { this.kids.push(k); }, contains(x) { return x === this; }, remove() { body.splice(body.indexOf(this), 1); }, getBoundingClientRect: () => ({ left: 900, top: 700, bottom: 730 }) });
  const document = { createElement: node, body: { appendChild: (x) => body.push(x) }, documentElement: { clientWidth: 1000 }, addEventListener: (n, f) => { on[n] = f; } };
  const timers = [];
  const sure = new Function('document', 'Date', 'innerHeight', 'scrollX', 'scrollY', 'setTimeout', 'clearTimeout', `${sureJs("'Press again'")};return sure`)(
    document, { now: () => now }, 768, 0, 0, (f) => timers.push(f), () => {});
  return { sure, node, body, on, timers, wait: (ms) => { now += ms; } };
}

test('the first press says it, the second does it; a double click is one press', () => {
  const p = page(), b = p.node();
  assert.equal(p.sure(b, 'Delete it?'), false);
  assert.equal(p.body.length, 1);
  assert.equal(p.body[0].textContent, 'Delete it?');
  assert.equal(p.body[0].style.left, '788px', 'inside the window');
  assert.equal(p.body[0].style.top, '632px', 'above a button at the bottom');
  p.wait(100);
  assert.equal(p.sure(b, 'Delete it?'), false, 'the second click of a double click');
  p.wait(600);
  assert.equal(p.sure(b, 'Delete it?'), true);
  assert.equal(p.body.length, 0);
});

test('another button, another text, a click elsewhere, Escape or some time: asked anew', () => {
  const p = page(), a = p.node(), b = p.node();
  p.sure(a, 'Delete A?'); p.wait(600);
  assert.equal(p.sure(b, 'Delete B?'), false);
  assert.equal(p.body.length, 1, 'one line at a time');
  p.wait(600);
  assert.equal(p.sure(b, 'Bid 200?'), false, 'a different thing than was said');
  p.on.click({ target: p.node() });
  assert.equal(p.body.length, 0);
  p.wait(600);
  assert.equal(p.sure(b, 'Bid 200?'), false);
  p.on.keydown({ key: 'Escape' });
  assert.equal(p.body.length, 0);
  p.sure(b, 'Bid 200?'); p.timers.at(-1)();
  assert.equal(p.body.length, 0);
});
