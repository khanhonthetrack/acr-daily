// The championships' logos drawn again without Playwright (render.cjs's own sheet, by the Chrome on the PC): after a change to
// them alone. From the repository's root: node tools/career_art/champs.cjs
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));
const { sheet, CHAMPS, OUT } = require('./render.cjs');

const browser = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const JS = path.join(__dirname, '../../server/src/careerart.js');
(async () => {
  const html = sheet(), head = html.slice(0, html.indexOf('<body>')).replace('background:#0A0A0B;display:flex', 'background:transparent;display:flex');
  let js = fs.readFileSync(JS, 'utf8');
  for (const c of CHAMPS) {
    const id = `champ-${c.key}`, a = html.indexOf(`<div class="cell" id="${id}">`), b = html.indexOf('<div class="cell"', a + 10);
    const cell = html.slice(a, b < 0 ? html.indexOf('</body>') : b);
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'acrd-champ-')), src = path.join(tmp, 'a.html'), png = path.join(tmp, 'a.png');
    const fit = `<script>document.fonts.ready.then(()=>{for(const b of document.querySelectorAll('.word b')){let s=parseFloat(getComputedStyle(b).fontSize);while(b.scrollWidth>b.parentElement.clientWidth&&s>20){s-=1;b.style.fontSize=s+'px'}}})</script>`;
    fs.writeFileSync(src, `${head}<body>${cell}${fit}</body></html>`);
    execFileSync(browser, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--user-data-dir=${path.join(tmp, 'p')}`, '--no-first-run', '--default-background-color=00000000',
      '--force-device-scale-factor=2', '--window-size=980,400', '--virtual-time-budget=6000', `--screenshot=${png}`, 'file:///' + src.replace(/\\/g, '/')], { stdio: 'ignore', timeout: 60000 });
    const buf = await sharp(png).extract({ left: 0, top: 0, width: 960, height: 320 }).png().toBuffer();
    await sharp(buf).resize(480, 160).png({ palette: true, quality: 92, effort: 10 }).toFile(path.join(OUT, `${id}.png`));
    const web = (await sharp(buf).resize(300, 100).webp({ quality: 80, alphaQuality: 80, effort: 6 }).toBuffer()).toString('base64');
    js = js.replace(new RegExp(`'${id}': '[^']*'`), `'${id}': '${web}'`);
    fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 3 });
    console.log(id);
  }
  fs.writeFileSync(JS, js);
})();
