// SETUPS on the website (src/setups.js): /setups lists the public ones (by car, by stage, the best voted first), and
// /setups/<code> shows one: what it is for, its notes, every setting, the file to download, its link to copy. In the
// game: ACR DAILY > COMMUNITY > SETUPS (USE puts it on the car for DRIVE; OPEN A CODE takes a private one).
import { FAVICON, logoSvg } from './logo.js';
import { langTag, t } from './i18n.js';

const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function shell(title, desc, body, script) {
  return `<!doctype html>
<html lang="${langTag()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title>
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta name="description" content="${esc(desc)}">
<link rel="icon" href="${FAVICON}">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--bg:#0A0A0B;--panel:#121215;--line:#1F1F23;--line2:#2B2B31;--white:#F4F4F5;--muted:#85858E;--fg2:#A1A1AA;--acc:#E30613;--ok:#30D158}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg2);font:15px/1.5 Barlow,system-ui,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:0 16px 64px}
a{color:var(--white)}
.top{display:flex;align-items:center;justify-content:space-between;height:76px;border-bottom:1px solid var(--line);margin-bottom:24px}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none}.brandmark{height:56px;width:auto}
h1{font:700 clamp(32px,5vw,52px)/.95 'Barlow Condensed',sans-serif;color:var(--white);text-transform:uppercase;margin:8px 0 6px}
.lbl{font:600 11px/1.3 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.bar{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}
select,input{background:var(--panel);color:var(--white);border:1px solid var(--line2);border-radius:2px;padding:9px 10px;font:500 15px Barlow,sans-serif;min-width:0}
input{flex:1 1 220px}
.row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 16px;padding:14px 16px;border-bottom:1px solid var(--line);text-decoration:none;color:inherit}
.row:hover{background:var(--panel)}
.t{font:600 20px/1.15 'Barlow Condensed',sans-serif;color:var(--white)}
.sub{font-size:13px;color:var(--muted)}
.n{font:600 18px 'Barlow Condensed',sans-serif;color:var(--white);text-align:right;white-space:nowrap}
.btn{display:inline-block;background:var(--white);color:#0A0A0B;border:0;border-radius:2px;padding:10px 18px;font:700 15px 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-decoration:none;cursor:pointer}
.btn.q{background:transparent;color:var(--white);border:1px solid var(--line2)}
.notes{white-space:pre-wrap;color:var(--white);margin:12px 0}
table{width:100%;border-collapse:collapse;margin-top:12px}
td{padding:7px 10px;border-bottom:1px solid var(--line);font-size:14px}
td:last-child{text-align:right;color:var(--white);font-feature-settings:'tnum'}
.empty{padding:24px 0;color:var(--muted)}
.st,.rate .on{color:#FFD60A}.bar{align-items:center}.rate{display:inline-flex;margin-left:8px}.rate button{border:0;background:none;padding:0 2px;color:#3A3A42;font-size:26px;line-height:1;cursor:pointer}.rate.mine .on,.rate:hover button{color:#FF9F0A}.rate button:hover~button{color:#3A3A42}
.code{font:600 15px ui-monospace,monospace;color:var(--white)}
</style>
</head>
<body><div class="wrap">
<div class="top"><a class="logo" href="/">${logoSvg('brandmark')}</a><a href="/setups">${esc(t('SETUPS'))}</a></div>
${body}
</div>
<script>${script}</script>
</body></html>`;
}

// (a stage id as the game names it, "GreeceS4LoutrakiFullForward", in words: "Greece · Loutraki · Full · Forward")
const STAGE_JS = `function stage(id){if(!id)return null;var w=String(id).replace(/S\\d+/,' ').replace(/([a-z])([A-Z0-9])/g,'$1 $2').trim().split(/\\s+/);return w.join(' · ');}`;

const STARS_JS = `function votes(n){return n+' '+(n===1?L.vote1:L.votes);}function score(x){return x.votes?x.stars.toFixed(1):'–';}`;

export function setupsPage() {
  const L = { any: t('Any stage'), all: t('All cars'), none: t('No setups for that yet.'), votes: t('votes'), vote1: t('vote'),
    downloads: t('downloads'), by: t('by'), search: t('Search a name or a driver'), top: t('Top rated'), new: t('Newest') };
  const body = `<div class="lbl">${esc(t('Community'))}</div><h1>${esc(t('Setups'))}</h1>
<p>${esc(t('Car setups shared by the drivers. In the app: DOWNLOADS › SETUPS, then LOAD ON MY CAR puts one on your car for DRIVE.'))}</p>
<div class="bar"><select id="car"><option value="">${esc(L.all)}</option></select>
<select id="sort"><option value="top">${esc(L.top)}</option><option value="new">${esc(L.new)}</option></select>
<input id="q" placeholder="${esc(L.search)}"></div><div id="list" class="empty">…</div>`;
  const script = `var L=${JSON.stringify(L)};${STAGE_JS}${STARS_JS}
var cars={};function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
fetch('/api/cars').then(function(r){return r.json();}).then(function(d){(d.cars||d||[]).forEach(function(c){if(!c.id)return;cars[c.id]=c.name;var o=document.createElement('option');o.value=c.id;o.textContent=c.name;document.getElementById('car').appendChild(o);});load();}).catch(load);
var tm=null;function load(){var p=new URLSearchParams();['car','sort','q'].forEach(function(k){var v=document.getElementById(k).value;if(v)p.set(k,v);});
fetch('/api/setups?'+p).then(function(r){return r.json();}).then(function(d){var s=d.setups||[];var el=document.getElementById('list');
if(!s.length){el.className='empty';el.textContent=L.none;return;}el.className='';
el.innerHTML=s.map(function(x){return '<a class="row" href="/setups/'+x.code+'"><div><div class="t">'+e(x.title)+'</div><div class="sub">'+e(cars[x.car]||x.car)+' · '+e(stage(x.track)||(x.surface?x.surface+' · ':'')+L.any)+' · '+L.by+' '+e(x.author.name||'?')+'</div></div><div class="n"><span class="st">★</span> '+score(x)+' <span class="sub">'+votes(x.votes)+'</span><div class="sub">'+x.downloads+' '+L.downloads+'</div></div></a>';}).join('');});}
['car','sort'].forEach(function(k){document.getElementById(k).addEventListener('change',load);});
document.getElementById('q').addEventListener('input',function(){clearTimeout(tm);tm=setTimeout(load,300);});`;
  return shell(t('Setups · ACR DAILY'), t('Car setups shared by the ACR DAILY drivers.'), body, script);
}

export function setupPage(code) {
  const L = { any: t('Any stage'), gone: t('No such setup.'), votes: t('votes'), vote1: t('vote'), downloads: t('downloads'), by: t('by'),
    download: t('DOWNLOAD THE FILE'), copy: t('COPY LINK'), copied: t('COPIED'), rate: t('Rate it'),
    ingame: t('In the app: DOWNLOADS › SETUPS › OPEN A CODE:'), settings: t('Settings'), priv: t('Private: only people with this link see it.') };
  const body = `<div id="s" class="empty">…</div>`;
  const script = `var L=${JSON.stringify(L)},code=${JSON.stringify(code)};${STAGE_JS}${STARS_JS}
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
fetch('/api/setups/'+code).then(function(r){return r.json();}).then(function(d){var x=d.setup,el=document.getElementById('s');if(!x){el.textContent=L.gone;return;}
el.className='';document.title=x.title+' · ACR DAILY';
var rows=Object.keys(x.data.by).sort().map(function(k){return '<tr><td>'+e(k.replace(/[._]/g,' › '))+'</td><td>'+e(x.data.by[k])+'</td></tr>';}).join('');
el.innerHTML='<div class="lbl">'+e(x.car)+' · '+e(stage(x.track)||(x.surface?x.surface+' · ':'')+L.any)+'</div><h1>'+e(x.title)+'</h1>'+
'<div class="sub">'+L.by+' '+e(x.author.name||'?')+' · <span id="sc"></span> · '+x.downloads+' '+L.downloads+(x.public?'':' · '+L.priv)+'</div>'+
(x.notes?'<div class="notes">'+e(x.notes)+'</div>':'')+
'<div class="bar"><a class="btn" href="/api/setups/'+code+'/file">'+L.download+'</a><button class="btn q" id="cp">'+L.copy+'</button>'+(x.mine?'':'<span class="rate" id="rt" role="group" aria-label="'+L.rate+'"></span><span class="sub" id="rm">'+L.rate+'</span>')+'</div>'+
'<div class="sub">'+L.ingame+' <span class="code">'+code+'</span></div><div class="lbl" style="margin-top:22px">'+L.settings+'</div><table>'+rows+'</table>';
document.getElementById('cp').onclick=function(){navigator.clipboard.writeText(location.href);this.textContent=L.copied;};
var rt=document.getElementById('rt');function show(){document.getElementById('sc').innerHTML='<span class="st">★</span> '+score(x)+' · '+votes(x.votes);if(!rt)return;rt.className='rate'+(x.rated?' mine':'');rt.innerHTML='';
[1,2,3,4,5].forEach(function(n){var b=document.createElement('button');b.type='button';b.textContent='★';b.setAttribute('aria-label',n+' / 5');b.className=n<=(x.rated||Math.round(x.stars))?'on':'';
b.onclick=function(){fetch('/api/setups/'+code+'/vote',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({stars:n})}).then(function(r){return r.json();}).then(function(r){if(r.error){document.getElementById('rm').textContent=r.error;return;}x.rated=r.rated;x.votes=r.votes;x.stars=r.stars;document.getElementById('rm').textContent='';show();});};rt.appendChild(b);});}
show();});`;
  return shell(t('Setup · ACR DAILY'), t('A car setup shared on ACR DAILY.'), body, script);
}
