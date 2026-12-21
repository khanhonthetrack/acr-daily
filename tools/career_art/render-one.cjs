// One logo of the sheet (render.cjs) drawn alone, by Microsoft Edge headless where Playwright isn't installed (the
// whole sheet again would redraw every logo): its PNG for the app (careerart/<id>.png, 480 x 160) and its WEBP put into
// server/src/careerart.js (300 x 100). From the repository's root: node tools/career_art/render-one.cjs champ-preseason
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const sharp = require(path.join(__dirname, '../../server/node_modules/sharp'));
const { sheet, OUT } = require('./render.cjs');

const ROOT = path.join(__dirname, '../..');
const id = process.argv[2];
if (!id) throw new Error('which logo? e.g. champ-preseason');
const EDGE = ['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe']
  .find((p) => fs.existsSync(p));
if (!EDGE) throw new Error('no Microsoft Edge');

(async () => {
  // the sheet with only this logo shown, on nothing; each word as large as fits, once the fonts are in (render.cjs's way)
  const only = `<style>body{background:transparent!important}.cell,.tile{display:none}#${id}{display:block}</style>
<script>document.fonts.ready.then(()=>{for(const b of document.querySelectorAll('#${id} .word b')){let s=parseFloat(getComputedStyle(b).fontSize);
while(b.scrollWidth>b.parentElement.clientWidth&&s>20){s-=1;b.style.fontSize=s+'px'}}})</script></body>`;
  const html = sheet().replace('</body>', only);
  if (!html.includes(`id="${id}"`)) throw new Error('no such logo on the sheet: ' + id);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'careerart-'));
  const page = path.join(dir, 'one.html'), shot = path.join(dir, 'one.png');
  fs.writeFileSync(page, html);
  execFileSync(EDGE, ['--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=2',
    '--default-background-color=00000000', '--virtual-time-budget=8000', '--window-size=480,160',
    `--screenshot=${shot}`, 'file:///' + page.replace(/\\/g, '/')], { stdio: 'ignore' });
  const buf = fs.readFileSync(shot);
  await sharp(buf).resize(480, 160).png({ palette: true, quality: 92, effort: 10 }).toFile(path.join(OUT, id + '.png'));
  const web = (await sharp(buf).resize(300, 100).webp({ quality: 80, alphaQuality: 80, effort: 6 }).toBuffer()).toString('base64');
  // into the website's logos: this one's line replaced, or added before the end
  const js = path.join(ROOT, 'server/src/careerart.js');
  let src = fs.readFileSync(js, 'utf8');
  const line = `  '${id}': '${web}',`;
  const at = new RegExp(`^  '${id}': '[^']*',$`, 'm');
  src = at.test(src) ? src.replace(at, line) : src.replace(/\n};\n?$/, `\n${line}\n};\n`);
  fs.writeFileSync(js, src);
  fs.copyFileSync(shot, path.join(dir, '..', `careerart-${id}-raw.png`));
  console.log('drew', id, ':', path.join(OUT, id + '.png'), '+ careerart.js;', (web.length / 1024).toFixed(1), 'KB webp');
})();
