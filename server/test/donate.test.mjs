// /donate (src/donatepage.js): COMMUNITY's Donate, Buy Me a Coffee (no PayPal).
import test from 'node:test';
import assert from 'node:assert/strict';
import { donatePage } from '../src/donatepage.js';

test('the donate page: Buy Me a Coffee only in a new tab, and the supporters under them', () => {
  const h = donatePage({});
  assert.match(h, /<a class="go bmc" href="https:\/\/www\.buymeacoffee\.com\/acrdaily" target="_blank" rel="noopener"><img src="https:\/\/cdn\.buymeacoffee\.com\/buttons\/v2\/default-yellow\.png"/);
  assert.doesNotMatch(h, /paypal/i);
  assert.match(h, /fetch\('\/api\/supporters'\)/);
  assert.match(h, /THANK YOU TO OUR SUPPORTERS/);
  assert.match(h, /class="roll"/);
  assert.match(h, /data-k="donate"/);
});
