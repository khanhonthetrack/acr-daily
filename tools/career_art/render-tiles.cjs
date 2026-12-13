// CAREER's tile pictures (the user picked them on the design canvas, 13 Dec 2026): tools/career_art/tiles/<key>.html,
// drawn at twice their size by a headless Chromium (Edge or Chrome on the PC: no Playwright needed) and saved as JPEG in
// the app's photos (client/acr_daily/photos/<key>.jpg; photos.json lists them). From the repository's root:
//   node tools/career_art/render-tiles.cjs
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));

const ROOT = path.join(__dirname, '../..');
const OUT = path.join(ROOT, 'client/acr_daily/photos');
const TILES = { 'career-ladder': [445, 350], 'career-pro': [908, 520], 'career-licence': [908, 520], 'career-banner': [1840, 230] };
const SCALE = 2;
// (Chrome first: headless Edge drew some pages and silently not others, 13 Dec 2026)
const BROWSERS = ['C:/Program Files/Google/Chrome/Application/chrome.exe', '/usr/bin/chromium', '/usr/bin/google-chrome',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'];
const browser = process.env.CHROME || BROWSERS.find((b) => fs.existsSync(b));
if (!browser) throw new Error('no Chromium found: set CHROME');

(async () => {
  for (const [key, [w, h]] of Object.entries(TILES)) {
    const src = path.join(__dirname, 'tiles', key + '.html');
    const png = path.join(os.tmpdir(), `acrd-${key}.png`);
    // (a profile of its own: with the user's browser open, the call went to it and nothing was drawn)
    const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'acrd-art-'));
    execFileSync(browser, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--user-data-dir=${profile}`,
      '--no-first-run', '--no-default-browser-check', `--force-device-scale-factor=${SCALE}`,
      `--window-size=${w},${h}`, '--virtual-time-budget=4000', `--screenshot=${png}`, 'file:///' + src.replace(/\\/g, '/')],
      { stdio: 'ignore', timeout: 60000 });
    fs.rmSync(profile, { recursive: true, force: true, maxRetries: 3 });
    const out = path.join(OUT, key + '.jpg');
    const meta = await sharp(png).metadata();
    await sharp(png).extract({ left: 0, top: 0, width: Math.min(meta.width, w * SCALE), height: Math.min(meta.height, h * SCALE) })
      .jpeg({ quality: 90, mozjpeg: true }).toFile(out);
    console.log(key, `${meta.width}x${meta.height} ->`, path.relative(ROOT, out), fs.statSync(out).size, 'bytes');
  }
})();
