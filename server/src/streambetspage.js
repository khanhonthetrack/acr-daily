// Stream bets' pages (src/streambets.js): the card over the game and the streamer's control page. English only: the
// bets themselves are Twitch Predictions in the channel's language.
//
//   /broadcast/bets?key=      a 1920 x 1080 browser source, see-through: the bet card over the game's top right while a
//                             bet runs (and its result, the day's best predictors, for a while after), nothing otherwise.
//                             feed=1 (served by the ACR DAILY app on the PC, 127.0.0.1:8833): the car TV shows is told
//                             to the server, so a new bet is on that driver. x=, y= (the card's distance from the right
//                             and the top, 28 / 110), sfx=0 (no chime for a new bet), vol=0..1, demo=1 (a pretend bet,
//                             to place the source), bg=1 (a stand-in picture behind it, to look at it in a browser).
//   /broadcast/bets/control?key=   pause, resume, a bet now, refund the bet now, which kinds; the last bets.
import { SURE_CSS, sureJs } from './sure.js';

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export const BETS_HEADERS = { 'Content-Type': 'text/html; charset=utf-8', 'X-Content-Type-Options': 'nosniff',
  'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; " +
    "font-src https://fonts.gstatic.com; img-src 'self' https://flagcdn.com data:; connect-src 'self'; frame-ancestors *; base-uri 'none'; form-action 'none'",
  'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' };

const keyOf = (q) => (/^[0-9a-f]{24}$/.test(q.get('key') || '') ? q.get('key') : '');

export function betsCardPage(q) {
  const num = (k, d, lo, hi) => Math.max(lo, Math.min(hi, Number.isFinite(+q.get(k)) && q.get(k) !== null && q.get(k) !== '' ? +q.get(k) : d));
  const cfg = { key: keyOf(q), feed: q.get('feed') === '1', x: num('x', 28, 0, 1400), y: num('y', 110, 0, 1000), sfx: q.get('sfx') !== '0',
    vol: num('vol', 0.5, 0, 1), demo: q.get('demo') === '1', bg: q.get('bg') === '1', board: num('board', 4, 0, 60), demoBoard: q.get('demo') === 'board' };
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>ACR DAILY: Predictions</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&display=swap">
<style>
:root{--navy:#0A1428;--navy2:#13213D;--navy3:#1C2D4F;--line:#2A3B60;--red:#E30613;--tw:#9146FF;--white:#fff;--soft:#C9D1E0;--dim:#8391AB;--win:#2BD96B}
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent}
#S{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;font-family:"Barlow Condensed",system-ui,sans-serif;color:var(--white);font-variant-numeric:tabular-nums}
.card{position:absolute;right:${cfg.x}px;top:${cfg.y}px;width:470px;background:linear-gradient(180deg,rgba(19,33,61,.97),rgba(10,20,40,.97));
  box-shadow:0 10px 40px rgba(0,0,0,.55),0 0 0 1px rgba(255,255,255,.08);transform:translateX(560px);opacity:0;transition:transform .55s cubic-bezier(.2,.9,.25,1.1),opacity .4s}
.card.in{transform:none;opacity:1}
.card:before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--tw)}
.hd{display:flex;align-items:center;height:38px;background:var(--navy3);padding-left:5px}
.chip{height:38px;display:flex;align-items:center;gap:8px;padding:0 13px;background:var(--tw);font-size:19px;font-weight:800;letter-spacing:.12em}
.chip svg{width:18px;height:18px}
.ss{height:38px;display:flex;align-items:center;padding:0 11px;background:var(--red);font-size:20px;font-weight:800}
.st{margin-left:auto;padding:0 14px;font-size:19px;font-weight:700;letter-spacing:.1em;color:var(--soft);display:flex;align-items:center;gap:8px}
.st b{color:#fff;font-size:24px;letter-spacing:.02em}
.st.open b{color:#FFD23F}
.st i{width:9px;height:9px;border-radius:50%;background:#FFD23F;animation:bl 1.1s infinite}
@keyframes bl{50%{opacity:.2}}
.ti{padding:12px 18px 4px 20px;font-size:29px;font-weight:800;line-height:1.05;letter-spacing:.01em}
.sub{display:flex;align-items:center;gap:10px;padding:4px 18px 10px 20px;font-size:19px;font-weight:700;color:var(--soft);min-height:30px}
.sub img{width:26px;height:17px;object-fit:cover;border-radius:2px;box-shadow:0 0 0 1px rgba(255,255,255,.15)}
.sub .pb{flex:1;height:6px;background:rgba(255,255,255,.12);position:relative;min-width:60px}.sub .pb b{position:absolute;left:0;top:0;bottom:0;background:#fff;transition:width 1s linear}
.sub .ck{font-size:22px;color:#fff;min-width:74px;text-align:right}
.os{padding:2px 14px 8px 20px}
.o{position:relative;display:flex;align-items:center;height:38px;margin:5px 0;background:rgba(255,255,255,.05);overflow:hidden;transition:opacity .4s,background .4s}
.o .f{position:absolute;left:0;top:0;bottom:0;opacity:.32;transition:width .8s ease}
.o .k{position:relative;width:6px;align-self:stretch}
.o .n{position:relative;flex:1;padding:0 12px;font-size:22px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.o .p{position:relative;padding:0 10px;font-size:23px;font-weight:800;min-width:66px;text-align:right}
.o .u{position:relative;padding:0 12px 0 4px;font-size:16px;font-weight:600;color:var(--soft);min-width:96px;text-align:right;white-space:nowrap}
.o.lose{opacity:.38}
.o.win{background:rgba(43,217,107,.18);box-shadow:inset 0 0 0 2px var(--win)}
.o.win .n:before{content:"✓ ";color:var(--win)}
.res{margin:4px 14px 0 20px;padding:9px 12px;background:rgba(43,217,107,.14);border-left:4px solid var(--win);font-size:21px;font-weight:700;display:none}
.res.on{display:block}.res.cx{background:rgba(255,255,255,.07);border-left-color:var(--dim);color:var(--soft)}
.ft{display:flex;align-items:center;gap:10px;padding:10px 18px 12px 20px;font-size:17px;font-weight:600;letter-spacing:.04em;color:var(--soft);border-top:1px solid var(--line);margin-top:6px}
.ft b{color:#fff}
.ft .tw{color:#BF94FF;font-weight:700}
.ft.how{display:block;padding-top:9px}.ft.how .h1{display:flex;gap:9px;align-items:baseline;color:#fff;font-size:17px;line-height:1.15}
.ft.how .h1 .tw{flex:none;letter-spacing:.12em}.ft.how .h2{margin-top:4px;font-size:15px;color:var(--dim);letter-spacing:.03em}
.lb{padding:8px 18px 12px 20px;display:none}.lb.on{display:block}
.lb h4{margin:0 0 6px;font-size:18px;letter-spacing:.14em;color:#BF94FF}
.lr{display:flex;align-items:center;gap:10px;height:30px;font-size:21px;font-weight:700}
.lr span:first-child{width:28px;height:22px;display:flex;align-items:center;justify-content:center;background:#fff;color:var(--navy);font-size:16px;font-weight:800}
.lr:first-of-type span:first-child{background:#FFD23F}
.lr .x{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.lr .w{color:var(--win)}
.lr .b{font-size:16px;font-weight:600;color:var(--dim)}
.flash{position:absolute;left:0;right:0;top:-34px;height:30px;display:flex;align-items:center;justify-content:flex-end;opacity:0}
.flash span{background:#FFD23F;color:var(--navy);font-weight:800;font-size:18px;letter-spacing:.16em;padding:3px 12px;transform:skewX(-10deg)}
.flash.go{animation:fl 4s ease-out}
@keyframes fl{0%{opacity:0;transform:translateY(8px)}10%{opacity:1;transform:none}80%{opacity:1}100%{opacity:0}}
.lock .o .f{opacity:.22}
${cfg.bg ? 'body{background:linear-gradient(180deg,#5d7590 0%,#a9b9c6 38%,#d9e0e4 47%,#6f7766 49%,#3d4434 70%,#22261d 100%)}' : ''}</style></head><body><div id="S"><div class="card" id="card">
<div class="flash" id="flash"><span>NEW PREDICTION</span></div>
<div class="hd"><span class="chip"><svg viewBox="0 0 20 20" aria-hidden="true"><path fill="#fff" d="M10 1.5l2.3 5.2 5.7.5-4.3 3.8 1.3 5.6L10 13.7l-5 2.9 1.3-5.6L2 7.2l5.7-.5z"/></svg>PREDICTION</span><span class="ss" id="ss"></span><span class="st" id="st"></span></div>
<div class="ti" id="ti"></div><div class="sub" id="sub"></div><div class="os" id="os"></div><div class="res" id="res"></div>
<div class="lb" id="lb"></div><div class="ft" id="ft"></div></div></div>
<script>(function(){
var C=${JSON.stringify(cfg)};
var S=document.getElementById('S');function fit(){var k=Math.min(innerWidth/1920,innerHeight/1080);S.style.transform='scale('+k+')';S.style.left=((innerWidth-1920*k)/2)+'px';S.style.top=((innerHeight-1080*k)/2)+'px'}
fit();addEventListener('resize',fit);
function $(i){return document.getElementById(i)}
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function n(v){v=v||0;return v>=10000?(Math.round(v/100)/10)+'k':v>=1000?(Math.round(v/100)/10).toFixed(1)+'k':String(v)}
function cl(ms){if(ms==null)return '';var t=Math.floor(ms/100),m=Math.floor(t/600),s=Math.floor(t%600/10),d=t%10;return m+':'+String(s).padStart(2,'0')+'.'+d}
function mmss(ms){ms=Math.max(0,ms);var s=Math.ceil(ms/1000);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
var RULE={where:'Official place on the daily board.',line:'Official stage time vs the line.',clean:'Clean = no reset to the finish.',
  h2h:'Faster official time wins.',record:'Any driver, official board.',count:'New finished times on the board.'};
var RULE_EV={where:"Place in tonight's times for the stage.",line:'Official stage time vs the line.',h2h:'Faster official stage time wins.',
  win:"Tops tonight's session after the power stage."};
var COL2=['#387AFF','#F5009B'],COLN=['#387AFF','#F5009B','#FFB31A','#2BD96B','#A970FF','#8391AB'];
var B=null,SKEW=0,LV=null,F=null,SHOWN=null,AC=null;
function chime(){if(!C.sfx)return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();var t=AC.currentTime;
  [[880,0],[1175,.09],[1568,.18]].forEach(function(p){var o=AC.createOscillator(),g=AC.createGain();o.type='triangle';o.frequency.value=p[0];
    g.gain.setValueAtTime(0,t+p[1]);g.gain.linearRampToValueAtTime(C.vol*.35,t+p[1]+.02);g.gain.exponentialRampToValueAtTime(.001,t+p[1]+.5);o.connect(g);g.connect(AC.destination);o.start(t+p[1]);o.stop(t+p[1]+.55)})}catch(e){}}
function draw(){var card=$('card');var now=Date.now()+SKEW;
  $('ss').style.display='';
  if(!B){SHOWN=null;if(!board(now))card.classList.remove('in');return}
  if(SHOWN!==B.id){SHOWN=B.id;if(B.status==='open'){var f=$('flash');f.classList.remove('go');void f.offsetWidth;f.classList.add('go');chime()}}
  card.classList.add('in');card.classList.toggle('lock',B.status!=='open');
  $('ss').textContent='SS'+B.slot;$('ti').textContent=B.title;
  var st=$('st');st.className='st'+(B.status==='open'?' open':'');st.innerHTML='';
  if(B.status==='open'){st.appendChild(el('i'));st.appendChild(document.createTextNode('OPEN '));st.appendChild(el('b',null,mmss(B.locks-now)))}
  else if(B.status==='locked'){st.appendChild(document.createTextNode(B.deadline&&now<B.deadline?'LOCKED · ENDS ':'LOCKED'));if(B.deadline&&now<B.deadline)st.appendChild(el('b',null,mmss(B.deadline-now)))}
  else st.appendChild(el('b',null,B.status==='resolved'?'RESULT':'REFUNDED'));
  // the subject: the driver (flag, progress, clock) / the two drivers / the line
  var sub=$('sub');sub.innerHTML='';var s=B.subject||{};
  function fl(c){var i=el('img');i.src=c?'https://flagcdn.com/w80/'+String(c).toLowerCase()+'.png':'/brand/no-flag.png';return i}
  function live(sid){return LV&&LV.drivers?LV.drivers.filter(function(d){return d.steamId===sid})[0]:null}
  if(s.sid){var d=live(s.sid);var f1=fl(s.country);if(f1)sub.appendChild(f1);sub.appendChild(el('span',null,String(s.name||'').toUpperCase()));
    if(B.kind==='line')sub.appendChild(el('span',null,'· LINE '+cl(s.line)));if(B.kind==='win'&&s.gap!=null)sub.appendChild(el('span',null,'· LEADS BY '+cl(s.gap)));
    if(d&&d.state==='live'&&!B.settled){var pb=el('span','pb'),bb=el('b');bb.style.width=Math.round((d.progress||0)*100)+'%';pb.appendChild(bb);sub.appendChild(pb);
      var ck=el('span','ck',cl((d.totalMs||0)+(Date.now()-LV.at)));sub.appendChild(ck)}}
  else if(s.drivers&&s.drivers.length){s.drivers.forEach(function(x,i){if(i)sub.appendChild(el('span',null,'vs'));var f2=fl(x.country);if(f2)sub.appendChild(f2);sub.appendChild(el('span',null,String(x.name).toUpperCase()))})}
  else if(B.kind==='record')sub.appendChild(el('span',null,'TO BEAT: '+cl(s.line)+(s.holder?' · '+String(s.holder).toUpperCase():'')));
  else if(B.kind==='count')sub.appendChild(el('span',null,'LINE '+s.line+' NEW TIMES'));
  // the outcomes: each one's share of the points
  var os=$('os');os.innerHTML='';var tot=0,users=0;B.outcomes.forEach(function(o){tot+=o.points;users+=o.users});
  var cols=B.outcomes.length===2?COL2:COLN;
  B.outcomes.forEach(function(o,i){var r=el('div','o'+(B.winner?(o.key===B.winner?' win':' lose'):(B.status==='canceled'?' lose':'')));
    var c=cols[i%cols.length];var f=el('span','f');f.style.background=c;f.style.width=(tot?Math.round(o.points/tot*100):0)+'%';
    var k=el('span','k');k.style.background=c;r.appendChild(f);r.appendChild(k);r.appendChild(el('span','n',o.title));
    r.appendChild(el('span','p',tot?Math.round(o.points/tot*100)+'%':'–'));r.appendChild(el('span','u',o.users?n(o.points)+' · '+o.users+'👤':''));os.appendChild(r)});
  var res=$('res');res.className='res';res.textContent='';
  if(B.status==='resolved'||B.status==='canceled'){res.className='res on'+(B.status==='canceled'?' cx':'');res.textContent=(B.status==='canceled'?'Points back: ':'')+(B.result||'')}
  // after a result: its best winners, then the day's best predictors
  var lb=$('lb');lb.className='lb';lb.innerHTML='';var ft=$('ft');ft.innerHTML='';ft.className='ft';
  var late=B.settled&&now-B.settled>16000;
  if(B.settled&&late&&LEAD.length){lb.className='lb on';lb.appendChild(el('h4',null,"TODAY'S BEST PREDICTORS"));
    LEAD.slice(0,5).forEach(function(x,i){var r=el('div','lr');r.appendChild(el('span',null,String(i+1)));r.appendChild(el('span','x',x.name));r.appendChild(el('span','w','+'+n(x.won)));lb.appendChild(r)});
    $('os').innerHTML='';res.className='res'}
  if(B.status==='open'){ft.className='ft how';var h=el('div','h1');h.appendChild(el('span','tw','HOW TO BET'));
    h.appendChild(el('span',null,'Click the prediction above chat, pick an answer, stake Channel Points'));ft.appendChild(h);
    ft.appendChild(el('div','h2',(((B.subject&&B.subject.event)?RULE_EV:RULE)[B.kind]||'')+' Points are free, earned by watching.'))}
  else if(B.status==='locked'){ft.appendChild(el('span',null,'Betting closed ·'));ft.appendChild(el('b',null,n(tot)+' points'));ft.appendChild(el('span',null,'· '+users+' predictor'+(users===1?'':'s')))}
  else if(B.status==='resolved'&&B.top&&B.top[0]&&!late){ft.appendChild(el('span',null,'🏆'));ft.appendChild(el('b',null,B.top[0].name));ft.appendChild(el('span',null,'won '+n(B.top[0].won)+' points'))}
  else if(B.status==='resolved'){ft.appendChild(el('b',null,n(tot)+' points'));ft.appendChild(el('span',null,'paid out'))}
  else if(!late)ft.appendChild(el('span',null,'Everyone gets their points back'))}
var LEAD=[],ALL=[];
// between bets, every C.board minutes for 20 s: the best predictors, today and all time in turn
function board(now){if(!C.board)return false;var per=C.board*60000,k=Math.floor(now/per);if(now-k*per>=20000)return false;
  var today=k%2===0&&LEAD.length,list=today?LEAD:ALL;if(!list.length)return false;
  var card=$('card');card.classList.add('in');card.classList.remove('lock');$('ss').style.display='none';
  var st=$('st');st.className='st';st.textContent='LEADERBOARD';
  $('ti').textContent=today?"TODAY'S BEST PREDICTORS":'ALL-TIME BEST PREDICTORS';
  $('sub').innerHTML='';$('sub').appendChild(el('span',null,'Channel Points won on ACR DAILY predictions'));
  $('os').innerHTML='';$('res').className='res';
  var lb=$('lb');lb.className='lb on';lb.innerHTML='';
  list.slice(0,5).forEach(function(x,i){var r=el('div','lr');r.appendChild(el('span',null,String(i+1)));r.appendChild(el('span','x',x.name));
    r.appendChild(el('span','b',x.bets+' win'+(x.bets===1?'':'s')));r.appendChild(el('span','w','+'+n(x.won)));lb.appendChild(r)});
  var ft=$('ft');ft.className='ft';ft.innerHTML='';ft.appendChild(el('span','tw','Next prediction:'));ft.appendChild(el('span',null,'when a driver starts a stage'));
  return true}
function camQ(){if(!C.feed||!F||!F.on||!F.driver||!F.driver.name)return '';var m=F.page&&String(F.page).match(/\\/broadcast\\/daily\\/(\\d)/);
  return '&cam='+encodeURIComponent(F.driver.name)+(m?'&camslot='+m[1]:'')}
function poll(){var t0=Date.now();fetch('/api/broadcast/bets?key='+encodeURIComponent(C.key)+camQ(),{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
  SKEW=j.now-Date.now()+(Date.now()-t0)/2;var was=B&&B.id;B=j.bet;LEAD=j.leaders||[];ALL=j.allTime||[];
  if(B&&B.date&&(B.subject.sid)&&!B.settled)liveOf(B);else LV=null;draw()}).catch(function(){}).then(function(){setTimeout(poll,3000)})}
function liveOf(b){var ev=b.subject&&b.subject.event;fetch(ev?'/api/v1/events/'+ev+'/live':'/api/v1/dailies/'+b.date+'/'+b.slot+'/live',{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){if(ev)j.drivers=(j.drivers||[]).filter(function(d){return d.stageNo===b.slot});LV=j;LV.at=Date.now()}).catch(function(){})}
function feed(){fetch('/feed.json',{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){F=j}).catch(function(){F=null})}
if(C.demo){var t=Date.now();B={id:1,kind:'where',slot:1,date:'',title:'Where does KHANH finish SS1?',status:'open',opened:t,locks:t+60000,
  outcomes:[{key:'b1',title:'Top 3',points:12400,users:9},{key:'b2',title:'P4-10',points:8150,users:14},{key:'b3',title:'P11 or lower',points:2300,users:4},{key:'dnf',title:'No time (DNF)',points:900,users:3}],
  subject:{name:'Khanh',country:'fr',sid:'demo'}};LV={at:Date.now(),drivers:[{steamId:'demo',state:'live',progress:.08,totalMs:21400}]};LEAD=[{name:'GravelGremlin',won:15400},{name:'FlatOutFinn',won:9020},{name:'RallyFan_99',won:4100}];draw();setInterval(draw,500);return}
if(C.demoBoard){LEAD=[{name:'GravelGremlin',won:15400,bets:3},{name:'FlatOutFinn',won:9020,bets:2},{name:'RallyFan_99',won:4100,bets:1}];
  ALL=[{name:'FlatOutFinn',won:88200,bets:14},{name:'GravelGremlin',won:61950,bets:9},{name:'Sideways_Sam',won:30010,bets:6},{name:'RallyFan_99',won:12500,bets:4},{name:'PaceNotePete',won:7300,bets:2}];
  C.board=1/3;draw();setInterval(draw,500);return}
poll();setInterval(draw,500);if(C.feed){feed();setInterval(feed,1000)}
})();</script></body></html>`;
}

export function betsControlPage(q) {
  const key = keyOf(q);
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACR DAILY: Predictions control</title><meta name="robots" content="noindex">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700;800&display=swap">
<style>${SURE_CSS}
body{margin:0;background:#0A1428;color:#fff;font-family:"Barlow Condensed",system-ui,sans-serif;font-size:19px}
main{max-width:860px;margin:0 auto;padding:22px}
h1{margin:0 0 4px;font-size:34px;letter-spacing:.04em}h1 span{color:#BF94FF}
h2{font-size:20px;letter-spacing:.14em;color:#C9D1E0;margin:26px 0 8px;border-bottom:1px solid #2A3B60;padding-bottom:4px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
button{font:inherit;font-weight:700;letter-spacing:.08em;border:0;padding:10px 18px;background:#1C2D4F;color:#fff;cursor:pointer}
button:hover{background:#2A3B60}button.p{background:#9146FF}button.r{background:#E30613}
.st{padding:10px 14px;background:#13213D;border-left:4px solid #9146FF;margin:12px 0}
.err{padding:10px 14px;background:rgba(227,6,19,.2);border-left:4px solid #E30613;margin:12px 0}
label{display:inline-flex;gap:6px;align-items:center;background:#13213D;padding:6px 12px;cursor:pointer}
table{width:100%;border-collapse:collapse}td{padding:6px 8px;border-bottom:1px solid #1C2D4F;vertical-align:top}
.d{color:#8391AB}.w{color:#2BD96B}
code{background:#13213D;padding:2px 6px;word-break:break-all;font-size:15px}
</style></head><body><main>
<h1>PREDICTIONS <span>· ACR DAILY</span></h1><div class="d">Twitch Predictions on the dailies, run by acrdaily.com while the bets card is on the stream.</div>
<div id="st" class="st">…</div><div id="err"></div>
<div class="row"><button class="p" data-a="next">A BET NOW</button><button data-a="pause" id="pz">PAUSE</button><button class="r" data-a="skip">REFUND THE BET NOW</button></div>
<h2>KINDS</h2><div class="row" id="kinds"></div>
<h2>TODAY'S BEST PREDICTORS</h2><table id="lead"></table>
<h2>LAST BETS</h2><table id="bets"></table>
<h2>ADDRESSES</h2><div class="d">Streamlabs browser source (Dailies TV scene), with the app's TV feed:</div><p><code id="u1"></code></p>
<div class="d">Without the app (no "car on TV" hint):</div><p><code id="u2"></code></p>
</main><script>(function(){${sureJs("'Press again to confirm.'")}
var KEY=${JSON.stringify(key)};var NAMES={where:'Driver: where they finish',line:'Driver: beat the line',clean:'Driver: clean run',h2h:'Head to head',record:'Quiet: new fastest time',count:'Quiet: how many new times'};
function $(i){return document.getElementById(i)}function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function ago(t){if(!t)return '';var s=Math.round((Date.now()-t)/1000);return s<90?s+' s ago':Math.round(s/60)+' min ago'}
var A=null;
function load(){fetch('/api/broadcast/bets/admin?key='+KEY,{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){A=j;draw()}).catch(function(e){$('st').textContent='Not reachable: '+e})}
function draw(){var j=A;if(j.error&&!j.bets){$('st').textContent=j.error;return}
  var cur=j.bets.filter(function(b){return b.status==='open'||b.status==='locked'})[0];
  $('st').textContent=(j.connected?'':'TWITCH NOT CONNECTED (admin page: CONNECT TWITCH). ')+(j.paused?'PAUSED: no new bets. ':'ON. ')+
    (cur?'Running: "'+cur.title+'" ('+cur.status+'). ':'No bet running. ')+(j.tick?'Card last seen '+ago(j.tick)+'.':'The card has not been on yet.')+
    (j.cam?' TV shows '+j.cam.name+' ('+ago(j.cam.at)+').':'');
  $('pz').textContent=j.paused?'RESUME':'PAUSE';$('pz').setAttribute('data-a',j.paused?'resume':'pause');
  $('err').innerHTML='';if(j.error)$('err').appendChild(el('div','err','Twitch, '+ago(j.error.at)+': '+j.error.text));
  var k=$('kinds');k.innerHTML='';j.allKinds.forEach(function(x){var l=el('label'),c=el('input');c.type='checkbox';c.checked=j.kinds.indexOf(x)>=0;c.onchange=function(){
    var ks=[].slice.call(k.querySelectorAll('input')).map(function(i,n){return i.checked?j.allKinds[n]:null}).filter(Boolean);post({action:'kinds',kinds:ks})};
    l.appendChild(c);l.appendChild(document.createTextNode(NAMES[x]||x));k.appendChild(l)});
  var lt=$('lead');lt.innerHTML='';if(!j.leaders.length)lt.appendChild(el('tr')).appendChild(el('td','d','Nobody yet today.'));
  j.leaders.forEach(function(x,i){var r=el('tr');r.appendChild(el('td',null,String(i+1)));r.appendChild(el('td',null,x.name));r.appendChild(el('td','w','+'+x.won.toLocaleString('en-US')));r.appendChild(el('td','d',x.bets+' won'));lt.appendChild(r)});
  var bt=$('bets');bt.innerHTML='';j.bets.forEach(function(b){var r=el('tr');var win=b.outcomes.filter(function(o){return o.key===b.winner})[0];
    var pts=b.outcomes.reduce(function(a,o){return a+o.points},0);
    r.appendChild(el('td','d',new Date(b.opened).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})));r.appendChild(el('td',null,b.title));
    r.appendChild(el('td',b.status==='resolved'?'w':'d',b.status==='resolved'?(win?win.title:'')+(b.result?' · '+b.result:''):b.status+(b.result?' · '+b.result:'')));
    r.appendChild(el('td','d',pts.toLocaleString('en-US')+' pts'));bt.appendChild(r)});
  $('u1').textContent=j.overlayApp;$('u2').textContent=j.overlay}
function post(b){b.key=KEY;fetch('/api/broadcast/bets/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){return r.json()}).then(function(j){if(j.error)alert(j.error);load()})}
document.querySelectorAll('button[data-a]').forEach(function(b){b.onclick=function(){var a=b.getAttribute('data-a');if(a==='skip'&&!sure(b,'Cancel the running bet? Everyone gets their points back.'))return;post({action:a})}});
load();setInterval(load,4000)})();</script></body></html>`;
}
