// ACR DAILY: Starting soon, the full-screen scene before a stream goes live (the user, 28 Nov 2026: "Also design
// starting soon acr daily scene").
//
//   /broadcast/soon   a 1920 x 1080 browser source, opaque: the ACR DAILY mark and STARTING SOON on the left, a card on
//                     the right (a special event's: its logo, the countdown to its start, how many registered; else
//                     today's two dailies), a ticker along the foot (the event's registered drivers, else the dailies'
//                     leaders)
//
// Options: special=<key> (a special event of src/liverallies.js SPECIALS), in=<minutes> (a countdown from when the
// source loads) or at=HH:MM (to that local time): the stream's own countdown under STARTING SOON, accent=RRGGBB.
// scene=brb (BE RIGHT BACK, the countdown BACK IN) or scene=end (THANKS FOR WATCHING, no countdown): the same page for
// the stream's break and its end (the user, 2 Dec 2026: "Prepare all necessary scenes").

import { forms, langTag, N_, PLURAL_JS, t } from './i18n.js';
import { SPECIALS } from './liverallies.js';
import { LOGO } from './dailiesoverlay.js';

const WORDS = [N_('STARTING SOON'), N_('LIVE IN'), N_('ANY MOMENT NOW'), N_('STARTS IN'), N_('UNDER WAY'), N_('REGISTERED'),
  N_('DRIVERS REGISTERED'), N_("TODAY'S DAILIES"), N_('LEADERS'), N_('{0} credits for every finisher'),
  N_('Free entry'), N_('No times yet.'), N_('NEW DAILIES IN'), N_('RALLY RACING EVERY DAY'),
  N_('BE RIGHT BACK'), N_('BACK IN'), N_('THANKS FOR WATCHING')];
const SCENES = { soon: ['STARTING SOON', 'LIVE IN', 'Starting soon'], brb: ['BE RIGHT BACK', 'BACK IN', 'Be right back'],
  end: ['THANKS FOR WATCHING', null, 'Ending'] };

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

/** The scene's page; q: its URLSearchParams. */
export function startingSoonPage(q, site) {
  const words = { ...Object.fromEntries(WORDS.map((w) => [w, t(w)])), '{0} stages': forms('{0} stage', '{0} stages') };
  const accent = /^[0-9a-fA-F]{6}$/.test(q.get('accent') || '') ? '#' + q.get('accent') : '#E30613';
  const sp = SPECIALS.find((s) => s.key === q.get('special')) || null;
  const scene = SCENES[q.get('scene')] || SCENES.soon;
  const at = scene[1] && /^([01]?\d|2[0-3]):[0-5]\d$/.test(q.get('at') || '') ? q.get('at') : '';
  const cfg = { site, lang: langTag(), at, inMin: scene[1] ? Math.max(0, Math.min(600, +(q.get('in') || 0) || 0)) : 0,
    special: sp ? { key: sp.key, name: sp.name, car: sp.car || '', rally: sp.rally || '', stages: sp.stages || 4, prize: sp.prize || 0 } : null };
  const host = String(site || '').replace(/^https?:\/\//, '');
  return `<!doctype html><html lang="${esc(langTag())}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACR DAILY: ${esc(scene[2])}</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800;900&display=swap">
<style>
:root{--navy:#0A1428;--navy2:#13213D;--navy3:#1C2D4F;--line:#2A3B60;--red:${esc(accent)};--white:#fff;--soft:#C9D1E0;--dim:#8391AB;--mint:#6CF0A0}
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#050B17}
#stage{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;overflow:hidden;font-family:"Barlow Condensed",system-ui,sans-serif;color:var(--white);font-variant-numeric:tabular-nums;
  background:radial-gradient(ellipse 900px 700px at 22% 46%,rgba(227,6,19,.20),transparent 70%),radial-gradient(ellipse 900px 800px at 82% 50%,rgba(40,80,160,.25),transparent 70%),linear-gradient(160deg,#0F1D3A 0%,#0A1428 45%,#050B17 100%)}
.stripes{position:absolute;inset:-200px;background:repeating-linear-gradient(-62deg,rgba(255,255,255,.028) 0 22px,transparent 22px 44px);animation:drift 14s linear infinite}
@keyframes drift{to{transform:translateX(99.6px)}}
.mark{position:absolute;right:-120px;top:120px;width:760px;opacity:.035}.mark svg{width:100%;height:auto}
.top{position:absolute;left:0;right:0;top:0;height:6px;background:var(--red)}
.top:after{content:"";position:absolute;left:0;right:0;top:6px;height:1px;background:rgba(255,255,255,.2)}
.sweep{position:absolute;left:0;top:0;height:6px;width:240px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.85),transparent);animation:sw 3.2s ease-in-out infinite}
@keyframes sw{0%{transform:translateX(-260px)}100%{transform:translateX(1920px)}}
/* the left block */
.brand{position:absolute;left:140px;top:150px;display:flex;align-items:center;gap:30px}
.brand .logo{height:230px;width:auto;filter:drop-shadow(0 10px 30px rgba(0,0,0,.5))}
.brand b{display:block;font-size:104px;font-weight:900;letter-spacing:.03em;line-height:.9}
.brand .dl{display:inline-block;margin-top:14px;background:var(--red);padding:2px 22px 0 18px;font-size:34px;font-weight:700;letter-spacing:.2em;transform:skewX(-10deg)}
.brand .dl span{display:inline-block;transform:skewX(10deg)}
.soon{position:absolute;left:134px;top:470px}
.soon h1{margin:0;font-size:168px;font-weight:900;letter-spacing:.02em;line-height:.92;text-shadow:0 8px 40px rgba(0,0,0,.45)}
.soon h1 span{display:block}
.soon .bar{margin:22px 0 0 6px;display:flex;gap:10px;align-items:center}
.soon .bar i{display:block;height:12px;background:var(--red);transform:skewX(-24deg)}
.soon .bar i:nth-child(1){width:220px}.soon .bar i:nth-child(2){width:60px;opacity:.75}.soon .bar i:nth-child(3){width:28px;opacity:.5}
.soon .dots{display:inline-flex;gap:12px;margin-left:22px;vertical-align:middle}.soon .dots u{width:22px;height:22px;background:var(--red);transform:skewX(-18deg);animation:dt 1.2s infinite ease-in-out}
.soon .dots u:nth-child(2){animation-delay:.2s}.soon .dots u:nth-child(3){animation-delay:.4s}
@keyframes dt{0%,100%{opacity:.2}50%{opacity:1}}
.cd{position:absolute;left:140px;top:850px;display:flex;align-items:stretch;height:70px;opacity:0;transition:opacity .5s}.cd.on{opacity:1}
.cd span{display:flex;align-items:center;padding:0 22px;background:var(--navy3);font-size:26px;font-weight:700;letter-spacing:.18em;color:var(--soft);border-left:6px solid var(--red)}
.cd b{display:flex;align-items:center;padding:0 26px;background:var(--red);font-size:52px;font-weight:800;letter-spacing:.04em;min-width:200px;justify-content:center}
.cd b.wd{font-size:34px;letter-spacing:.12em}
/* the card */
.card{position:absolute;right:120px;top:150px;width:640px;background:rgba(10,20,40,.78);box-shadow:0 30px 80px rgba(0,0,0,.45);border-top:6px solid var(--red)}
.card.sp{border-top-color:var(--mint);background:linear-gradient(180deg,rgba(7,51,34,.88),rgba(3,23,15,.9))}
.card .lg{display:block;width:600px;margin:18px auto 0;height:auto;filter:drop-shadow(0 8px 20px rgba(0,0,0,.5))}
.card .k{display:flex;align-items:center;justify-content:space-between;margin:10px 26px 0;padding:16px 0 0;border-top:1px solid rgba(255,255,255,.12)}
.card .k span{font-size:24px;font-weight:700;letter-spacing:.18em;color:var(--soft)}
.card .k b{font-size:64px;font-weight:800;letter-spacing:.03em}
.card.sp .k b{color:var(--mint)}
.card .facts{margin:6px 26px 0;padding-bottom:22px;font-size:24px;font-weight:600;color:var(--soft);line-height:1.35}
.card .facts b{color:#fff;font-weight:800}
.card .reg{display:flex;align-items:center;gap:14px;background:rgba(255,255,255,.06);padding:14px 26px;font-size:24px;font-weight:700;letter-spacing:.14em;color:var(--soft)}
.card .reg b{font-size:44px;color:#fff;letter-spacing:.02em}
.card .hd{display:flex;align-items:center;gap:12px;padding:18px 26px 12px;font-size:26px;font-weight:800;letter-spacing:.18em}
.card .hd i{width:6px;height:26px;background:var(--red);transform:skewX(-18deg)}
.dy{margin:0 26px 18px;background:var(--navy2)}
.dy .h{display:flex;align-items:center;height:48px;background:var(--navy3)}
.dy .ss{height:48px;display:flex;align-items:center;padding:0 16px;background:var(--red);font-size:28px;font-weight:800}
.dy .nm{padding:0 16px;font-size:28px;font-weight:700;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dy .m{padding:10px 16px 4px;font-size:21px;font-weight:600;color:var(--soft)}
.dy .ld{display:flex;align-items:center;gap:10px;padding:4px 16px 14px;font-size:24px;font-weight:700}
.dy .ld em{font-style:normal;font-size:16px;letter-spacing:.16em;color:var(--dim)}.dy .ld .tm{margin-left:auto}
.fl{width:30px;height:20px;object-fit:cover;border-radius:2px;box-shadow:0 0 0 1px rgba(255,255,255,.15);flex:none}
.card .nd{display:flex;align-items:center;justify-content:space-between;padding:14px 26px 20px;font-size:22px;font-weight:700;letter-spacing:.16em;color:var(--soft)}.card .nd b{font-size:34px;color:#fff;letter-spacing:.04em}
/* the ticker */
.tick{position:absolute;left:0;right:0;bottom:0;height:84px;display:flex;align-items:center;background:rgba(5,11,23,.92);border-top:1px solid rgba(255,255,255,.12)}
.tick .lb{height:84px;display:flex;align-items:center;padding:0 28px;background:var(--red);font-size:26px;font-weight:800;letter-spacing:.18em;flex:none;z-index:1}
.tick.sp .lb{background:#1E8C55}
.tick .run{flex:1;overflow:hidden;height:84px;position:relative;-webkit-mask-image:linear-gradient(90deg,transparent,#000 60px,#000 calc(100% - 60px),transparent)}
.tick .in{position:absolute;left:0;top:0;height:84px;display:flex;align-items:center;white-space:nowrap;will-change:transform}
.tick .it{display:inline-flex;align-items:center;gap:12px;padding:0 30px;font-size:28px;font-weight:700}
.tick .it .rk{font-size:18px;color:var(--dim);letter-spacing:.1em}.tick .it .sep{width:8px;height:8px;background:var(--red);transform:rotate(45deg);margin-left:30px}
.tick .url{height:84px;display:flex;align-items:center;padding:0 30px;font-size:24px;font-weight:700;letter-spacing:.12em;color:var(--soft);flex:none;text-transform:lowercase;background:rgba(19,33,61,.9);z-index:1}
</style></head><body><div id="stage">
<div class="stripes"></div><div class="mark">${LOGO}</div><div class="top"><div class="sweep"></div></div>
<div class="brand">${LOGO}<div><b>ACR DAILY</b><div class="dl"><span>${esc(words['RALLY RACING EVERY DAY'])}</span></div></div></div>
<div class="soon"><h1><span>${esc(words[scene[0]]).replace(' ', '</span><span>')}${scene[1] ? '<span class="dots"><u></u><u></u><u></u></span>' : ''}</span></h1>
  <div class="bar"><i></i><i></i><i></i></div></div>
<div class="cd" id="cd"><span>${esc(words[scene[1] || 'LIVE IN'])}</span><b id="cdv">–</b></div>
<div class="card${sp ? ' sp' : ''}" id="card"></div>
<div class="tick${sp ? ' sp' : ''}"><div class="lb" id="tlb"></div><div class="run"><div class="in" id="tin"></div></div><div class="url">${esc(host)}</div></div>
</div>
<script>
(function(){
var C=${JSON.stringify(cfg).replace(/</g, '\\u003c')},W=${JSON.stringify(words).replace(/</g, '\\u003c')};
${PLURAL_JS()}
function T(w){var v=W[w]||w;if(typeof v!=='string')v=v[Math.min(PI(arguments[1]),v.length-1)];for(var i=1;i<arguments.length;i++)v=v.split('{'+(i-1)+'}').join(arguments[i]);return v}
var S=document.getElementById('stage');
function fit(){var k=Math.min(innerWidth/1920,innerHeight/1080);S.style.transform='scale('+k+')';S.style.left=((innerWidth-1920*k)/2)+'px';S.style.top=((innerHeight-1080*k)/2)+'px'}
addEventListener('resize',fit);fit();
function $(id){return document.getElementById(id)}
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function add(p){for(var i=1;i<arguments.length;i++)if(arguments[i]!=null)p.appendChild(arguments[i]);return p}
function flag(c){var i=el('img','fl');i.src=c?'https://flagcdn.com/w80/'+String(c).toLowerCase()+'.png':'/brand/no-flag.png';i.alt=c?String(c).toUpperCase():'?';return i}
function ms(v){if(v==null)return '';var t=Math.max(0,v),m=Math.floor(t/60000),s=Math.floor((t%60000)/1000*1000)/1000;return m+':'+s.toFixed(3).padStart(6,'0')}
function span(v){v=Math.max(0,v);var s=Math.floor(v/1000),h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+String(m).padStart(2,'0'):String(m).padStart(2,'0'))+':'+String(x).padStart(2,'0')}
function words(s){return String(s||'').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/_/g,' ')}
function low(s){s=words(s);return s.charAt(0)+s.slice(1).toLowerCase()}
function get(u){return fetch(u,{cache:'no-store'}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||('error '+r.status));return j})})}

// the stream's own countdown
var goLive=null;if(C.inMin)goLive=Date.now()+C.inMin*60000;
else if(C.at){var p=C.at.split(':'),d=new Date();d.setHours(+p[0],+p[1],0,0);if(d.getTime()<Date.now()-3600000)d.setDate(d.getDate()+1);goLive=d.getTime()}
if(goLive)$('cd').classList.add('on');

// the ticker: its items, scrolling at a steady speed
var TK={items:[],key:'',x:0,w:0,last:0};
function ticker(label,items){$('tlb').textContent=label;var key=JSON.stringify(items.map(function(i){return i.text}));if(key===TK.key)return;TK.key=key;
  var box=$('tin');box.innerHTML='';if(!items.length)return;var reps=items.length<8?3:2;
  for(var r=0;r<reps;r++)items.forEach(function(i){add(box,add(el('span','it'),i.rk?el('span','rk',i.rk):null,flag(i.country),el('span',null,i.text),i.tail?el('span','rk',i.tail):null,el('span','sep')))});
  TK.w=box.scrollWidth/reps}
function roll(ts){if(TK.last&&TK.w){TK.x-=(ts-TK.last)*0.09;if(-TK.x>=TK.w)TK.x+=TK.w;$('tin').style.transform='translateX('+TK.x+'px)'}TK.last=ts;requestAnimationFrame(roll)}
requestAnimationFrame(roll);

// a special event: its card, its registered drivers along the foot
var SP={starts:null,phase:null,n:0};
function spCard(){var c=$('card');c.innerHTML='';var s=C.special;
  var lg=el('img','lg');lg.src='/series/'+s.key+'-logo.webp';lg.alt=s.name;add(c,lg);
  var k=add(el('div','k'),el('span',null,T('STARTS IN')),el('b',null,'–'));k.id='spk';add(c,k);
  var f=el('div','facts');add(f,el('b',null,s.car),document.createTextNode('  ·  '+s.rally+'  ·  '+T('{0} stages',s.stages)));
  add(f,el('br'),document.createTextNode(s.prize?T('{0} credits for every finisher',s.prize)+'  ·  '+T('Free entry'):T('Free entry')));add(c,f);
  var r=add(el('div','reg'),el('b',null,'–'),el('span',null,T('DRIVERS REGISTERED')));r.id='spr';add(c,r)}
function loadSpecial(){return get('/api/liverallies').then(function(o){var s=(o.specials||[]).filter(function(x){return x.key===C.special.key})[0];if(!s)return;
    SP.starts=s.starts;return get('/api/liverallies/'+C.special.key+'/'+s.starts)}).then(function(v){if(!v)return;SP.phase=v.phase;
    var ppl=Array.isArray(v.entrants)?v.entrants:((v.queues||[])[0]||[]);SP.n=Array.isArray(v.entrants)?v.entrants.length:(v.entrants||ppl.length);
    var b=document.querySelector('#spr b');if(b)b.textContent=String(SP.n);
    ticker(T('REGISTERED'),ppl.map(function(p,i){return {country:p.country,text:p.name,rk:Array.isArray(v.entrants)?'#'+(i+1):null}}))}).catch(function(){})}

// else today's dailies: the two stages, their leaders, the next dailies' countdown
var DY={endsAt:null};
function loadDailies(){return get('/api/v1/dailies').then(function(d){var c=$('card');c.innerHTML='';
  add(c,add(el('div','hd'),el('i'),el('span',null,T("TODAY'S DAILIES"))));var lead=[];
  return Promise.all((d.dailies||[]).map(function(x){DY.endsAt=x.endsAt;return get('/api/v1/dailies/'+d.date+'/'+x.slot).then(function(b){return {x:x,rows:(b.results||[]).filter(function(r){return r.status==='finished'&&r.totalMs!=null}).sort(function(a,b){return a.totalMs-b.totalMs})}}).catch(function(){return {x:x,rows:[]}})}))
    .then(function(all){all.forEach(function(o){var x=o.x,r=o.rows;
      var bx=add(el('div','dy'),add(el('div','h'),el('span','ss','SS'+x.slot),el('span','nm',String(x.stage||'').toUpperCase())),
        el('div','m',[x.rally,x.lengthM?(x.lengthM/1000).toFixed(1)+' km':null,x.car,low(x.weather)].filter(Boolean).join('  ·  ')));
      add(bx,r.length?add(el('div','ld'),el('em','',T('LEADERS').replace(/S$/,'')),flag(r[0].country),el('span',null,r[0].name),el('span','tm',ms(r[0].totalMs))):el('div','m',T('No times yet.')));add(c,bx);
      r.slice(0,5).forEach(function(z,i){lead.push({country:z.country,text:z.name,rk:'SS'+x.slot+' P'+(i+1),tail:i?'+'+((z.totalMs-r[0].totalMs)/1000).toFixed(3):ms(z.totalMs)})})});
      var nd=add(el('div','nd'),el('span',null,T('NEW DAILIES IN')),el('b',null,'–'));nd.id='nd';add(c,nd);
      ticker(T('LEADERS'),lead)})}).catch(function(){})}

function tick(){var now=Date.now();
  if(goLive){var v=goLive-now,b=$('cdv');if(v>0){b.className='';b.textContent=span(v)}else{b.className='wd';b.textContent=T('ANY MOMENT NOW')}}
  if(C.special){var k=document.querySelector('#spk b'),l=document.querySelector('#spk span');if(k&&SP.starts){if(SP.starts>now){k.textContent=span(SP.starts-now)}else{l.textContent=T('UNDER WAY');k.textContent=''}}}
  else{var n=document.querySelector('#nd b');if(n&&DY.endsAt)n.textContent=span(DY.endsAt-now)}}
if(C.special){spCard();loadSpecial();setInterval(loadSpecial,60000)}else{loadDailies();setInterval(loadDailies,120000)}
tick();setInterval(tick,250);
})();
</script></body></html>`;
}
