// /p/<code>: a PARTY's page (src/party.js): on each player's phone the way in, READY and their stake; for everyone, on a TV
// too, who drives, who is next and the standings, live. The script is built in the page's language (tq), everything a person
// wrote goes in with textContent.

import { shell } from './leaguepages.js';
import { t, tq, tqp } from './i18n.js';
import { MODES } from './partymodes.js';

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const POLL_MS = 6000;

const CSS = `<style>
.pt .code{display:block;margin-top:10px;font:700 22px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:var(--fg)}
.pt .card{background:var(--panel);border:1px solid var(--line);padding:18px 20px;margin-top:18px}
.pt .act{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.pt .act p{flex:1 1 220px;margin:0;font-size:18px;line-height:1.35}
.pt .act .btn{min-height:50px;padding:0 24px;font-size:18px}
.pt .bad{color:#FF453A;margin:12px 0 0}.pt .bad:empty{display:none}
.pt .now{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}
.pt .now b{font:700 40px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase}
.pt .now span,.pt .then{color:var(--fg2);font-size:17px}
.pt .then{margin:8px 0 0}
.pt table{width:100%;border-collapse:collapse;font-size:17px}
.pt td,.pt th{padding:9px 8px;border-bottom:1px solid var(--line);text-align:left}
.pt th{font-size:13px;color:var(--fg2);font-weight:600}
.pt .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pt .st{display:none}.pt .me td{background:rgba(255,255,255,.05)}
.pt .tag{font-size:13px;font-weight:700;letter-spacing:.06em;color:var(--fg2);text-transform:uppercase}.pt .tag.on{color:#30D158}
@media(min-width:900px){.pt .st{display:table-cell}.pt table{font-size:20px}.pt .now b{font-size:60px}}
</style>`;

/** (Built in one go: inLang.) code: as cleaned; null: no such party. */
export function partyPage(env, code) {
  const title = `${esc(t('Party'))} · ACR Daily`;
  if (!code) {
    return shell(title, `${CSS}<div class="pt"><div class="top"><h1>${esc(t('No party here'))}</h1></div><p>${esc(t('It may be over. Scan the code on the host\'s screen again.'))}</p></div>`,
      'account().catch(function(){});', env);
  }
  const modes = Object.fromEntries(Object.entries(MODES).map(([k, v]) => [k, t(v)]));
  return shell(title, `${CSS}<div class="pt"><div class="top"><div class="kick" id="host"></div><h1>${esc(t('Party'))}</h1><span class="code">${code}</span></div>
  <div class="card" id="mine" hidden><div class="act" id="act"></div><p class="bad" id="bad" role="alert"></p></div>
  <div class="card" id="turn" hidden></div><div class="card" id="table" hidden></div><div class="card" id="who" hidden></div></div>`, `
var CODE='${code}',MODE=${JSON.stringify(modes).replace(/</g, '\\u003c')},SIGNED=null,last='';
account().catch(function(){return null}).then(function(me){SIGNED=!!me;load()});
function ms(v){if(v==null)return '–';var s=v/1000,m=Math.floor(s/60),r=(s-m*60).toFixed(1);return m+':'+(r<10?'0':'')+r}
function gap(v){return v?'+'+ms(v):''}
function post(a,b){$('bad').textContent='';return api('/api/party/'+CODE+'/'+a,b||{}).then(function(r){draw(r.party)},function(e){$('bad').textContent=e.message;throw e})}
function load(){api('/api/party/'+CODE).then(function(r){draw(r.party)},function(e){if(e.status===404)location.reload()})}
setInterval(function(){if(!document.hidden)load()},${POLL_MS});
document.addEventListener('visibilitychange',function(){if(!document.hidden)load()});
function say(text,label,fn,ghost){var a=$('act');add(a,el('p',null,text));if(label){var b=el('button','btn'+(ghost?' ghost':''),label);b.type='button';
  b.onclick=function(){b.disabled=true;Promise.resolve(fn()).then(function(){b.disabled=false},function(){b.disabled=false})};a.appendChild(b)}}
function leave(){return confirm(${tq('Leave this party?')})?post('leave'):null}
function pay(w,o){return api(w.pay==='tt'?'/api/tt/enter':'/api/credits/wager',w.pay==='tt'?{slot:w.slot}:{}).then(function(){return post('ready')},function(e){$('bad').textContent=e.message;throw e})}
function mine(p){var a=$('act');a.innerHTML='';$('mine').hidden=false;
  if(p.state!=='open'){say(${tq('This party is over.')});return}
  if(!p.me){if(!SIGNED){add(a,el('p',null,${tq('Sign in to take part. What you drive goes on your own account.')}));var l=el('a','btn',${tq('Sign in')});l.href='/login?next='+encodeURIComponent('/p/'+CODE);a.appendChild(l)}
    else if(p.seats.length+p.waiting>=p.max)say(${tq('This party is full.')});
    else say(${tq('Take turns on the host\'s PC. It can drive for you only after you press READY, and only until the party ends.')},${tq('Join')},function(){return post('join')});return}
  if(!p.me.ok){say(${tq('You asked to join. The host lets you in on their screen.')},${tq('Never mind')},function(){return post('leave')},true);return}
  var o=p.official&&p.official.mine;
  if(o){var what=MODE[p.official.what]||'';
    if(o.driving)say(F(${tq('You are driving {0} now. Good luck!')},what));
    else if(o.driven&&o.status==='finished')say(F(${tq('Your time in {0}: {1}. It is on your account.')},what,ms(o.totalMs)));
    else if(o.driven&&o.status)say(F(${tq('A DNF in {0}. It is on your account.')},what));
    else if(o.driven)say(F(${tq('You have driven {0}. Your time is on its way.')},what));
    else if(o.ready)say(F(${tq('You are ready for {0}. Take over at the service park when it is your turn.')},what),${tq('Not ready after all')},function(){return post('ready',{on:false})},true);
    else if(o.why&&o.why.pay)say(F(o.why.pay==='tt'?${tq('{0} has an entry fee. It is taken from your credits.')}:${tq('{0} needs a stake. It is taken from your credits.')},what),${tq('Pay and READY')},function(){return pay(o.why)});
    else if(o.why)say(what+': '+o.why.text);
    else say(F(p.official.what.indexOf('tt')===0?${tq('Next up: {0}.')}:${tq('Next up: {0}. You have one go today, and it counts.')},what),${tq('READY')},function(){return post('ready')});
    return}
  if(p.me.host)say(${tq('You are the host: the party runs in the game.')});
  else say(p.mode?${tq('You are in. Watch the screen for your turn.')}:${tq('You are in. The host is picking what to drive.')},${tq('Leave')},leave,true)}
function draw(p){var k=JSON.stringify(p,function(n,v){return n==='now'?undefined:v});if(k===last)return;last=k;
  $('host').textContent=F(${tq('{0} is hosting')},p.host);mine(p);
  var T=$('turn'),B=$('table'),W=$('who'),r=p.rally,o=p.official;T.innerHTML=B.innerHTML=W.innerHTML='';T.hidden=B.hidden=W.hidden=true;
  if(r){var s=r.stages[r.no-1],q=r.queue,n=el('div','now');T.hidden=false;
    if(r.over){var w=r.standings[0];add(n,el('b',null,w?w.name:''),el('span',null,${tq('wins the rally')}))}
    else if(q.length){add(n,el('b',null,q[0].name),el('span',null,'SS'+s.no+' · '+s.name+(s.lengthM?' · '+(s.lengthM/1000).toFixed(1)+' km':'')))}
    T.appendChild(n);if(!r.over&&q.length>1)T.appendChild(el('p','then',F(${tq('Then: {0}')},q.slice(1).map(function(x){return x.name}).join(', '))));
    var now={};r.times.forEach(function(x){if(x.no===r.no)now[x.seat]=x});
    if(!r.over&&Object.keys(now).length){var l=p.seats.filter(function(x){return now[x.seat]}).map(function(x){var y=now[x.seat];return [x.name,y.status==='finished'?y.totalMs:null]})
      .sort(function(a,b){return (a[1]==null)-(b[1]==null)||a[1]-b[1]});T.appendChild(el('p','then','SS'+r.no+': '+l.map(function(x){return x[0]+' '+(x[1]==null?'DNF':ms(x[1]))}).join(' · ')))}
    if(r.standings.length&&r.standings[0].stages.length){B.hidden=false;var tb=el('table'),h=el('tr');add(h,el('th',null,'#'),el('th',null,${tq('Driver')}));
      r.standings[0].stages.forEach(function(x){h.appendChild(el('th','n st','SS'+x.no))});add(h,el('th','n',${tq('Time')}),el('th','n',${tq('Gap')}));tb.appendChild(h);
      r.standings.forEach(function(x){var tr=el('tr',p.me&&p.me.seat===x.seat?'me':null);add(tr,el('td',null,String(x.place)),el('td',null,x.name+(x.left?' · '+${tq('left')}:'')));
        x.stages.forEach(function(y){tr.appendChild(el('td','n st',y.ms==null?'–':y.dnf?'DNF':ms(y.ms)))});add(tr,el('td','n',ms(x.totalMs)),el('td','n',gap(x.gapMs)));tb.appendChild(tr)});B.appendChild(tb)}}
  else if(o){B.hidden=false;B.appendChild(el('h2',null,MODE[o.what]||''));var t2=el('table');
    o.seats.forEach(function(x){var tr=el('tr',p.me&&p.me.seat===x.seat?'me':null),st=x.guest?${tq('needs an account')}:x.driving?${tq('driving')}:x.status?(x.status==='finished'?ms(x.totalMs):'DNF'):x.driven?${tq('driven')}:x.ready?${tq('ready')}:${tq('not ready')};
      add(tr,el('td',null,x.name),el('td','n tag'+(x.driving||x.ready&&!x.driven?' on':''),st));t2.appendChild(tr)});B.appendChild(t2);
    if(o.hidden)B.appendChild(el('p','then',${tq('Its stage is a secret until driven: whoever watches now has seen it before their own go.')}))}
  if(!r){W.hidden=false;W.appendChild(el('h2',null,P(${tqp('{0} driver', '{0} drivers')},p.seats.length)));W.appendChild(el('p','then',p.seats.map(function(x){return x.name}).join(', ')))}}`, env);
}
