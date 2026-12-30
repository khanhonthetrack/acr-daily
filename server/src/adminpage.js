// /admin: the site's moderation page. The page itself holds nothing: it asks for the admin key (kept in this browser
// tab's sessionStorage only) and calls the admin API with it (src/index.js adminCall: /api/admin/review, drivers,
// message, runs/<id>/clear|reject, driver, ban, team-delete, league-banner). Everything drivers wrote (names, messages,
// reasons) goes in with textContent, never as HTML, and a strict Content-Security-Policy keeps anything else out: a
// page that holds the admin key must not run anyone's script.

import { FAVICON, logoSvg } from './logo.js';
import { modFileJs } from './modfile.js';

export const ADMIN_CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; " +
  "font-src https://fonts.gstatic.com; img-src 'self' https: data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

export function adminPage() {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer">
<title>ACR Daily Admin</title>
<link rel="icon" href="${FAVICON}">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--bg:#0A0A0B;--panel:#111113;--line:#1F1F23;--line2:#2B2B31;--fg:#F4F4F5;--fg2:#A1A1AA;--fg3:#85858E;--acc:#E30613;--acct:#FF4655;--good:#30D158;--warn:#FF9F0A}
*{box-sizing:border-box;margin:0}
html{background:var(--bg)}
body{color:var(--fg);font:15px/1.5 Barlow,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:1200px;margin:0 auto;padding:0 24px}
header{border-bottom:1px solid var(--line)}
header .wrap{display:flex;align-items:center;gap:16px;height:70px}
.brandmark{display:block;height:52px;width:auto}
.title{font:700 22px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase}
.title b{color:var(--acct,#FF4655)}
.out{margin-left:auto}
nav.tabs{display:flex;gap:4px;flex-wrap:wrap;margin:22px 0 4px;border-bottom:1px solid var(--line2)}
nav.tabs button{background:none;border:0;border-bottom:2px solid transparent;color:var(--fg2);font:600 14px/1 'Barlow Condensed',sans-serif;
  letter-spacing:.12em;text-transform:uppercase;padding:12px 14px;cursor:pointer}
nav.tabs button.on{color:var(--fg);border-bottom-color:var(--acc)}
nav.tabs .n{display:inline-block;min-width:18px;margin-left:6px;padding:2px 5px;background:var(--acc);color:#fff;font:700 11px/1 Barlow,sans-serif;letter-spacing:0}
nav.tabs .n[hidden]{display:none}
select{font:15px Barlow,sans-serif;color:var(--fg);background:#0C0C0E;border:1px solid var(--line2);padding:8px 10px}
h2{font:700 22px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em;margin:24px 0 6px}
.lead{color:var(--fg2);font-size:14px;margin-bottom:12px;max-width:80ch}.lead.bad{color:#FF6B6B}
.item{border:1px solid var(--line);background:var(--panel);padding:14px 16px;margin-top:10px}
.item .top{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline}
.item .t{font:600 18px/1.2 'Barlow Condensed',sans-serif}
.item .s{color:var(--fg3);font-size:13px}
.item .body{margin-top:10px;padding:10px 12px;background:#0C0C0E;border-left:3px solid var(--line2);white-space:pre-wrap;overflow-wrap:anywhere}
.item .acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.chip{font:600 12px/1 Barlow,sans-serif;padding:4px 7px;border:1px solid var(--line2);color:var(--fg2)}
.chip.flag{border-color:var(--warn);color:var(--warn)}.chip.rep{border-color:var(--acc);color:#FF6B6B}
button.b{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;padding:9px 12px;border:1px solid var(--line2);
  background:none;color:var(--fg);cursor:pointer}
button.b:hover{border-color:var(--fg2)}button.b:disabled{opacity:.4;cursor:default}
button.b.go{background:var(--good);border-color:var(--good);color:#06210f}
button.b.bad{border-color:var(--acc);color:#FF6B6B}button.b.bad:hover{background:var(--acc);color:#fff}
input{font:15px Barlow,sans-serif;color:var(--fg);background:#0C0C0E;border:1px solid var(--line2);padding:9px 11px;min-width:0}
input:focus{outline:1px solid var(--fg2)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.empty{color:var(--fg3);padding:18px 0}
.msg{margin-top:10px;min-height:22px;font-size:14px;color:var(--fg2)}.msg.err{color:#FF6B6B}
.av{width:40px;height:40px;border-radius:50%;object-fit:cover;background:#16161a;flex:none}
.drv{display:flex;gap:12px;align-items:center}
.tag{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em}
.badge{font:700 11px/1 Barlow,sans-serif;letter-spacing:.1em;padding:3px 6px;background:var(--acc);color:#fff}
.key{max-width:460px;margin:60px auto;padding:24px;border:1px solid var(--line2);background:var(--panel)}
.key p{color:var(--fg2);font-size:14px;margin:8px 0 14px}
[hidden]{display:none!important}
.stats{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.stat{border:1px solid var(--line);background:var(--panel);padding:12px 16px;min-width:150px}
.stat b{display:block;font:700 34px/1.1 'Barlow Condensed',sans-serif}.stat span{color:var(--fg2);font-size:13px}
button.b.on{border-color:var(--fg);background:var(--fg);color:var(--bg)}
.plot{position:relative;border:1px solid var(--line);background:var(--panel);padding:14px 16px 10px;margin-top:10px}
.plot h3{font:600 18px/1.2 'Barlow Condensed',sans-serif}.plot p{color:var(--fg3);font-size:13px}
.plot svg{display:block;width:100%;margin-top:8px;touch-action:pan-y}.plot svg text{font:12px Barlow,sans-serif;fill:var(--fg2)}
.tip{position:absolute;pointer-events:none;background:#000;border:1px solid var(--line2);padding:6px 9px;font-size:13px;white-space:nowrap}.tip b{font-weight:600}
table.on{border-collapse:collapse;margin-top:10px;font-size:14px}table.on th,table.on td{padding:5px 18px 5px 0;text-align:right;border-bottom:1px solid var(--line)}
table.on th:first-child,table.on td:first-child{text-align:left}table.on th{color:var(--fg2);font-weight:500}
@media (max-width:700px){.wrap{padding:0 16px}}
</style>
</head>
<body>
<header><div class="wrap"><a href="/">${logoSvg()}</a><div class="title">ACR Daily <b>Admin</b></div>
  <button class="b out" id="signout" hidden>Forget the key</button></div></header>
<main class="wrap">
  <form class="key" id="keyform" hidden>
    <div class="title">Admin key</div>
    <p>The key from the server's ADMIN_KEY secret. It stays in this tab only (gone when you close it) and goes nowhere but this site's admin API.</p>
    <div class="row"><input type="password" id="key" autocomplete="off" placeholder="Admin key" style="flex:1"><button class="b go" type="submit">Open</button></div>
    <div class="msg err" id="keymsg"></div>
  </form>
  <div id="app" hidden>
    <nav class="tabs" id="tabs"></nav>
    <div class="msg" id="m"></div>
    <section id="p-dnfs"></section>
    <section id="p-runs" hidden></section>
    <section id="p-reports" hidden></section>
    <section id="p-comments" hidden></section>
    <section id="p-tools" hidden></section>
    <section id="p-online" hidden></section>
    <section id="p-supporters" hidden></section>
    <section id="p-twitch" hidden></section>
    <section id="p-messages" hidden></section>
    <section id="p-drivers" hidden></section>
    <section id="p-teams" hidden></section>
    <section id="p-banned" hidden></section>
    <section id="p-liveries" hidden></section>
    <section id="p-mods" hidden></section>
  </div>
</main>
<script>
(function(){
var KEY=null,R=null,TAB='dnfs',D=null,RP=null,CM=null;
try{KEY=sessionStorage.getItem('acr-admin-key')}catch(e){}
function $(i){return document.getElementById(i)}
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=String(text);return e}
function add(p){for(var i=1;i<arguments.length;i++){var c=arguments[i];if(c==null)continue;p.appendChild(typeof c==='string'?document.createTextNode(c):c)}return p}
function when(t){return t?new Date(t).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):''}
function ms(t){if(t==null)return '–';var m=Math.floor(t/60000),s=(t%60000)/1000;return m+':'+(s<10?'0':'')+s.toFixed(3)}
${modFileJs()}
function link(text,href){var a=el('a',null,text);a.href=href;a.target='_blank';a.rel='noopener';return a}
function drv(p){return p&&p.steamId?link(p.name||p.steamId,'/d/'+encodeURIComponent(p.steamId)):el('span',null,'(nobody)')}
function say(t,bad){var m=$('m');m.textContent=t||'';m.className='msg'+(bad?' err':'')}
function api(path,body){
  return fetch(path,{method:body?'POST':'GET',headers:Object.assign({'Authorization':'Bearer '+KEY},body?{'Content-Type':'application/json'}:{}),
    body:body?JSON.stringify(body):undefined}).then(function(r){return r.json().catch(function(){return {}}).then(function(j){
      if(r.status===403){forget('That key was refused.');throw new Error('refused')}
      if(!r.ok)throw new Error(j.error||('error '+r.status));return j})})}
function act(btn,path,body,done){btn.disabled=true;say('');return api(path,body).then(function(j){say(done||'Done.');load();return j},
  function(e){btn.disabled=false;say(e.message,true)})}
function button(text,cls,fn){var b=el('button','b'+(cls?' '+cls:''),text);b.type='button';b.onclick=function(){fn(b)};return b}
function forget(why){KEY=null;try{sessionStorage.removeItem('acr-admin-key')}catch(e){}$('app').hidden=true;$('signout').hidden=true;$('keyform').hidden=false;$('keymsg').textContent=why||''}
$('keyform').onsubmit=function(ev){ev.preventDefault();var k=$('key').value.trim();if(k.length<24){$('keymsg').textContent='The key is at least 24 characters.';return}
  KEY=k;$('key').value='';try{sessionStorage.setItem('acr-admin-key',k)}catch(e){}start()};
$('signout').onclick=function(){forget('')};

var TABS=[['dnfs','DNFs & lost times'],['runs','Reported runs'],['reports','Bug reports'],['comments','Comments'],['messages','Reported messages'],
  ['liveries','Liveries'],['mods','Mods'],['drivers','Drivers'],['teams','Teams'],['banned','Banned'],['supporters','Supporters'],['twitch','Twitch'],['online','Online'],['tools','Tools']],LV=null,MD=null,SP=null,TW=null;
// what is left to us of ACR Launcher (src/poolmods.js, src/launcherwatch.js): its list not read, what changed in it, new kinds of mods
function launcherAsks(){var l=MD.pool.library||{},w=MD.pool.launcher||{};return (l.error?1:0)+(l.newer?1:0)+(l.other||[]).length+(w.other||[]).length}
function tabs(){var n=$('tabs');n.innerHTML='';TABS.forEach(function(t){var b=el('button',t[0]===TAB?'on':null,t[1]);b.type='button';
  var c=t[0]==='runs'?R&&R.runs.length:t[0]==='messages'?R&&R.messages.length:t[0]==='liveries'?LV&&LV.pending.length+LV.flagged.length:t[0]==='mods'?MD&&MD.pending.length+MD.flagged.length+MD.claims.filter(function(c){return c.status==='new'}).length+launcherAsks():
    t[0]==='dnfs'?D&&(D.lost.length+D.appTime.length):t[0]==='reports'?RP&&RP.filter(function(r){return r.status==='new'}).length:0;var s=el('span','n',c||'');s.hidden=!c;b.appendChild(s);
  b.onclick=function(){TAB=t[0];show()};n.appendChild(b)})}
function show(){tabs();TABS.forEach(function(t){$('p-'+t[0]).hidden=t[0]!==TAB});if(TAB==='online'&&!ON)loadOnline()}
function start(){$('keyform').hidden=true;$('app').hidden=false;$('signout').hidden=false;drivers();tools();load()}
function load(){return api('/api/admin/review').then(function(r){R=r;runs();messages();teams();banned();show();
  return Promise.all([loadLiveries(),loadMods(),loadDnfs(),loadReports(),loadComments(),loadSupporters(),loadTwitch()])},function(e){if(e.message!=='refused')say(e.message,true)})}

// ---- DNFs and lost times (the user, 24 Nov 2026: "I can see the DNF and dictate if I can remove the time or not")
var DAYS=14;
function loadDnfs(){return Promise.all([api('/api/admin/dnfs?days='+DAYS),api('/api/admin/replays').catch(function(){return {replays:[]}})])
  .then(function(x){D=x[0];D.replays=x[1].replays||[];dnfs();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
// ---- REPLAYS (src/replays.js): the ones sent as a DNF's proof or whose checks want a look. Opened in this tab: the
// replay's page uses this tab's admin key to show a private one (sessionStorage, never in its address)
function replaysPart(p){add(p,el('h2',null,'Replays sent (last 30 days)'),el('p','lead','A DNF\\'s proof (taken back by itself when its checks are clean and its finish reached the server in time, five a week a driver) '+
    'and replays whose checks want a look. Open one to watch it on the map: its checks are on its page.'));
  if(!D.replays.length){p.appendChild(el('div','empty','None.'));return}
  D.replays.forEach(function(r){var it=el('div','item');var a=el('a',null,'watch ›');a.href='/r/'+r.code;
    add(it,add(el('div','top'),add(el('span','t'),drv({steamId:r.steamId,name:r.name})),el('span','s',r.code+' · '+(r.ref||r.kind)+' · '+r.track+' · '+when(r.created)),a));
    var ch=el('div','chips');add(ch,el('span','chip'+(r.verdict==='clean'?'':' flag'),r.verdict),el('span','chip',r.why),r.action?el('span','chip',r.action):null);
    ((r.report||{}).notes||[]).forEach(function(n){ch.appendChild(el('span','chip flag',n))});it.appendChild(ch);
    // (left in review, its DNF still there: taken back in one click, the user 27 Nov 2026; the penalty only when the
    // replay doesn't know it: blank, a daily counts 10 s a respawn)
    var act_=r.action||'';if((r.why==='dnf'||r.why==='missing')&&!/^(DNF taken back|Result put in|SS\\d)/.test(act_)){var a=el('div','acts'),pen=el('input');
      pen.placeholder='penalty s (blank: the replay\\'s, or 10 s a respawn)';pen.style.width='300px';
      add(a,pen,button('Accept: take the DNF back','go',function(b){var v=pen.value.trim(),body={};if(v){var s=Number(v.replace(',','.'));if(!(s>=0)){say('The penalty: seconds, 0 or more.',true);return}body.penaltyMs=Math.round(s*1000)}
        if(confirm('Take back '+(r.name||'the driver')+'\\'s DNF on '+(r.ref||r.kind)+' with the finish in replay '+r.code+' ('+ms(r.finMs)+(body.penaltyMs!=null?' + '+ms(body.penaltyMs):'')+')?'))
          act(b,'/api/admin/replays/'+r.code+'/accept',body,'Taken back.')}));it.appendChild(a)}
    p.appendChild(it)})}
function stageOf(r){return r.date+' · SS'+r.slot+' · '+(r.track||'')+(r.car?' · '+r.car:'')}
function dnfs(){var p=$('p-dnfs');p.innerHTML='';
  var pick=el('select');[7,14,30,60].forEach(function(n){var o=el('option',null,'last '+n+' days');o.value=n;o.selected=n===DAYS;pick.appendChild(o)});
  pick.onchange=function(){DAYS=+pick.value;loadDnfs()};
  add(p,el('h2',null,'DNFs: the game lost the time'),el('p','lead','Daily runs that ended as a DNF with a stage clock. Where the game lost its result '+
    '(closed before saving, no official result, restarted from the results screen) you can put the run on the board: the app\\'s stage clock + '+
    'the game\\'s penalty if you know it (from the driver or their report), else + 10 s a respawn, flagged. Or keep the DNF: it goes off this list.'),add(el('div','row'),pick));
  if(!D.lost.length)p.appendChild(el('div','empty','No DNFs with a stage clock in these days.'));
  D.lost.forEach(function(r){var it=el('div','item');
    add(it,add(el('div','top'),add(el('span','t'),drv(r)),el('span','s','run '+r.id+' · '+stageOf(r)+' · '+when(r.created))));
    add(it,el('div','body',r.reason||'(no reason)'));
    add(it,add(el('div','chips'),el('span','chip','app clock '+ms(r.clockMs)),el('span','chip'+(r.resets?' flag':''),r.resets+' respawn'+(r.resets===1?'':'s')),
      link('the run ›','/run/'+r.id)));
    var a=el('div','acts');
    if(r.canReinstate){var pen=el('input');pen.placeholder='penalty s (blank: 10 s a respawn)';pen.style.width='240px';
      add(a,pen,button('Put on the board','go',function(b){var v=pen.value.trim(),body={};if(v){var s=Number(v.replace(',','.'));if(!(s>=0)){say('The penalty: seconds, 0 or more.',true);return}body.penaltyMs=Math.round(s*1000)}
        if(confirm('Put run '+r.id+' ('+(r.name||'')+') on the board with '+ms(r.clockMs+(body.penaltyMs!=null?body.penaltyMs:r.resets*10000))+'?'))
          act(b,'/api/admin/runs/'+r.id+'/reinstate',body,'Run '+r.id+' is on the board.')}))}
    add(a,button('Keep the DNF','',function(b){act(b,'/api/admin/runs/'+r.id+'/reviewed',{},'Run '+r.id+' stays a DNF.')}));
    it.appendChild(a);p.appendChild(it)});
  add(p,el('h2',null,'Times the app stood in with'),el('p','lead','Finished runs timed by the app\\'s stage clock (the game lost its result, no respawns) '+
    'or put back by you. Keep the time, or take it off the board.'));
  if(!D.appTime.length)p.appendChild(el('div','empty','None in these days.'));
  D.appTime.forEach(function(r){var it=el('div','item');
    add(it,add(el('div','top'),add(el('span','t'),drv(r)),el('span','s','run '+r.id+' · '+stageOf(r)+' · '+when(r.created))));
    var ch=el('div','chips');add(ch,el('span','chip','time '+ms(r.totalMs)),el('span','chip','app clock '+ms(r.clockMs)));
    (r.flags||[]).forEach(function(f){ch.appendChild(el('span','chip flag',f))});add(ch,link('the run ›','/run/'+r.id));it.appendChild(ch);
    var a=el('div','acts');add(a,button('Keep the time','go',function(b){act(b,'/api/admin/runs/'+r.id+'/reviewed',{},'Run '+r.id+' kept.')}),
      button('Take it off the board','bad',function(b){var why=prompt('Why (the driver sees it)?','the game lost its official result: not counted');
        if(why)act(b,'/api/admin/runs/'+r.id+'/reject',{reason:why},'Run '+r.id+' taken off.')}));it.appendChild(a);p.appendChild(it)});
  add(p,el('h2',null,'Championships, cups and ranked: DNFs'),el('p','lead','Entries that ended as a DNF. Their reason, their event and the driver\\'s report (Bug reports) tell what happened; the event\\'s stewards can act on its page.'));
  if(!D.events.length)p.appendChild(el('div','empty','None in these days.'));
  D.events.forEach(function(r){var it=el('div','item');
    add(it,add(el('div','top'),add(el('span','t'),drv(r)),el('span','s',(r.event||'')+' · '+r.done+' stage'+(r.done===1?'':'s')+' done · '+when(r.updated)),link('the event ›','/e/'+r.eventId)));
    add(it,el('div','body',r.reason||'(no reason)'));p.appendChild(it)});
  replaysPart(p)}

// ---- bug reports: read, set their status (the reporter is told), their files
var RS='open';
function loadReports(){return api('/api/admin/reports?status='+RS+'&limit=100').then(function(j){RP=j.reports||[];reports();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
function reports(){var p=$('p-reports');p.innerHTML='';
  var pick=el('select');['new','open','all'].forEach(function(s){var o=el('option',null,s);o.value=s;o.selected=s===RS;pick.appendChild(o)});pick.onchange=function(){RS=pick.value;loadReports()};
  add(p,el('h2',null,'Bug reports'),el('p','lead','Reports drivers sent, and the ones the app sends itself when the game loses a result (with its notes and the save). Set a status: the reporter is told in their inbox.'),add(el('div','row'),pick));
  if(!RP.length)p.appendChild(el('div','empty','No reports.'));
  RP.slice().reverse().forEach(function(r){var it=el('div','item');
    add(it,add(el('div','top'),el('span','t','#'+r.id+' '+r.title),el('span','s',[r.area,r.appVersion,when(r.created),r.status].filter(Boolean).join(' · ')),drv(r),r.eventUrl?link('event ›',r.eventUrl):null));
    var b=el('div','body',r.body||'');b.style.maxHeight='260px';b.style.overflow='auto';it.appendChild(b);
    if(r.files&&r.files.length){var ch=el('div','chips');r.files.forEach(function(f){var a=el('a','chip',f.name+' ('+Math.round(f.size/1024)+' KB)');a.href='#';
      a.onclick=function(ev){ev.preventDefault();fetch(f.url,{headers:{'Authorization':'Bearer '+KEY}}).then(function(x){return x.blob()}).then(function(bl){var u=URL.createObjectURL(bl),d=document.createElement('a');d.href=u;d.download=f.name;d.click();setTimeout(function(){URL.revokeObjectURL(u)},5000)})};ch.appendChild(a)});it.appendChild(ch)}
    var note=el('input');note.placeholder='a note for the reporter (optional)';note.style.flex='1';var a=el('div','acts');a.appendChild(note);
    ['seen','needs-info','fixed','closed'].forEach(function(s){a.appendChild(button(s,s==='fixed'?'go':'',function(btn){var body={status:s};if(note.value.trim())body.note=note.value.trim();
      btn.disabled=true;api('/api/admin/reports/'+r.id,body).then(function(){say('#'+r.id+': '+s);loadReports()},function(e){btn.disabled=false;say(e.message,true)})}))});
    it.appendChild(a);p.appendChild(it)})}

// ---- comments: hide or show
function loadComments(){return api('/api/admin/comments?days=7').then(function(j){CM=j.comments||[];comments();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
function comments(){var p=$('p-comments');p.innerHTML='';add(p,el('h2',null,'Comments'),el('p','lead','The drivers\\' comments of the last 7 days, every kind. Hide one: it goes off the boards and pages (its driver still sees it).'));
  if(!CM.length)p.appendChild(el('div','empty','No comments.'));
  CM.forEach(function(c){var it=el('div','item');add(it,add(el('div','top'),add(el('span','t'),drv(c)),el('span','s',[c.on,c.event,when(c.updated),c.hidden?'HIDDEN':''].filter(Boolean).join(' · '))),el('div','body',c.text));
    var a=el('div','acts');a.appendChild(c.hidden?button('Show it again','go',function(b){act(b,'/api/admin/comments/'+c.id,{action:'show'},'Shown.').then(loadComments)}):
      button('Hide','bad',function(b){act(b,'/api/admin/comments/'+c.id,{action:'hide'},'Hidden.').then(loadComments)}));it.appendChild(a);p.appendChild(it)})}

// ---- supporters (src/supporters.js): the launcher's thank-you card. Buy Me a Coffee's webhook adds new ones by itself;
// the ones from before it was set up go in by hand here (the user, 27 Nov 2026)
function loadSupporters(){return api('/api/admin/supporters').then(function(j){SP=j.supporters||[];supporters();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
function supporters(){var p=$('p-supporters');p.innerHTML='';
  add(p,el('h2',null,'Supporters'),el('p','lead','Who the launcher thanks. New ones come from Buy Me a Coffee by themselves once its webhook is set up; '+
    'put earlier ones in here. A coffee shows for 30 days from its date, a member until you take them off. The app asks every few minutes.'));
  var it=el('div','item'),row=el('div','row'),nm=el('input'),kind=el('select'),cf=el('input'),dt=el('input');
  nm.placeholder='name as shown (or Someone)';nm.style.width='240px';
  [['coffee','one-time coffee'],['member','member / monthly']].forEach(function(k){var o=el('option',null,k[1]);o.value=k[0];kind.appendChild(o)});
  cf.placeholder='coffees';cf.style.width='90px';dt.type='date';dt.title='a coffee: the day it was given (blank: today)';
  add(row,nm,kind,cf,dt,button('Add','go',function(b){var body={name:nm.value.trim(),kind:kind.value};if(!body.name){say('A name first.',true);return}
    if(cf.value.trim())body.coffees=Math.round(Number(cf.value));if(dt.value)body.date=dt.value;
    act(b,'/api/admin/supporters',body,'Added: '+body.name+'.').then(function(){nm.value='';cf.value='';dt.value='';loadSupporters()})}));
  it.appendChild(row);p.appendChild(it);
  if(!SP||!SP.length){p.appendChild(el('div','empty','Nobody on the list yet.'));return}
  SP.forEach(function(s){var it=el('div','item');
    add(it,add(el('div','top'),el('span','t',s.name),el('span','s',[s.kind,s.coffees?s.coffees+' coffee'+(s.coffees===1?'':'s'):null,s.level,when(s.at),s.byHand?'by hand':'Buy Me a Coffee'].filter(Boolean).join(' · '))));
    add(it,add(el('div','chips'),el('span','chip'+(s.shown?'':' flag'),s.shown?'shown in the app':'not shown now')));
    var a=el('div','acts');a.appendChild(button('Take off','bad',function(b){if(confirm('Take '+s.name+' off the list?'))
      act(b,'/api/admin/supporters/'+encodeURIComponent(s.id)+'/remove',{},s.name+' taken off.').then(loadSupporters)}));it.appendChild(a);p.appendChild(it)})}

// ---- how many are online (src/presence.js countOnline: a count every 5 minutes)
var ON=null,ODAYS=7,ORANGES=[[1,'24 hours'],[7,'7 days'],[30,'30 days'],[365,'1 year']];
function loadOnline(){return api('/api/admin/online?days='+ODAYS).then(function(j){ON=j;online()},function(e){if(e.message!=='refused')say(e.message,true)})}
function stamp(t){return new Date(t).toLocaleString(undefined,ODAYS===365?{weekday:'short',day:'numeric',month:'short'}:{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
function online(){var p=$('p-online');p.innerHTML='';
  add(p,el('h2',null,'Online'),el('p','lead','How many have ACR Daily open, and how many of them are on a stage of a daily, a time trial or an event (not practice). '+
    'Counted every 5 minutes; a point shows the highest count of its time. Times are yours.'));
  var r=el('div','row');ORANGES.forEach(function(o){r.appendChild(button(o[1],o[0]===ODAYS?'on':'',function(){ODAYS=o[0];loadOnline()}))});
  r.appendChild(button('Refresh','',function(){loadOnline()}));p.appendChild(r);
  var s=el('div','stats'),k=ON.peak;function stat(n,w){s.appendChild(add(el('div','stat'),el('b',null,n==null?'\u2013':n.toLocaleString()),el('span',null,w)))}
  stat(ON.now,'open right now');if(k){stat(k.apps[0],'most open, '+stamp(k.apps[1]));stat(k.driving[0],'most on a stage, '+stamp(k.driving[1]))}p.appendChild(s);
  if(!ON.points.length){p.appendChild(el('div','empty','Nothing counted yet. The first count comes within 5 minutes.'));return}
  plot(p,1,'ACR Daily open at the same time');plot(p,2,'Drivers on a stage at the same time');
  // (each day's highest: the same numbers to read)
  var days=[],by={};ON.points.forEach(function(q){var d=new Date(q[0]).toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'});
    if(!by[d]){by[d]=[d,0,0];days.push(by[d])}by[d][1]=Math.max(by[d][1],q[1]);by[d][2]=Math.max(by[d][2],q[2])});
  var t=el('table','on');t.appendChild(add(el('tr'),el('th',null,'Day'),el('th',null,'Most open'),el('th',null,'Most on a stage')));
  days.reverse().slice(0,60).forEach(function(d){t.appendChild(add(el('tr'),el('td',null,d[0]),el('td',null,d[1].toLocaleString()),el('td',null,d[2].toLocaleString())))});p.appendChild(t)}
function plot(p,c,title){var box=el('div','plot');add(box,el('h3',null,title));p.appendChild(box);
  var W=Math.max(280,box.clientWidth-32),H=220,L=40,B=24,T=10,P=ON.points,step=ON.stepMs,t1=P[P.length-1][0]+step,t0=Math.min(P[0][0],t1-6*step),hi=Math.max.apply(null,P.map(function(q){return q[c]}));
  // (round steps, at most 5 lines)
  var g=1;[1,2,5,10,20,50,100,200,500,1000,2000,5000,10000].some(function(x){g=x;return hi/x<=4});var top=Math.max(g,Math.ceil(hi/g)*g);
  function X(t){return L+(W-L-6)*(t-t0)/(t1-t0)}function Y(v){return T+(H-T-B)*(1-v/top)}
  var s='';for(var v=0;v<=top;v+=g)s+='<line x1="'+L+'" x2="'+(W-6)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="'+(v?'#26262b':'#474747')+'"/><text x="'+(L-8)+'" y="'+(Y(v)+4)+'" text-anchor="end">'+v+'</text>';
  // the days (or hours, months) along the bottom, where there is room for the word
  var d=new Date(t0),hrs=ODAYS===1,last=-1e9;d.setMinutes(0,0,0);if(!hrs)d.setHours(0);if(ODAYS===365)d.setDate(1);
  for(var i=0;i<400&&+d<=t1;i++){if(+d>=t0&&X(+d)-last>=(hrs?46:52)&&X(+d)<W-(hrs?66:44)&&(!hrs||d.getHours()%3===0)){last=X(+d);
      s+='<line x1="'+last+'" x2="'+last+'" y1="'+T+'" y2="'+(H-B)+'" stroke="#1f1f23"/><text x="'+(last+4)+'" y="'+(H-7)+'">'+
        d.toLocaleString(undefined,hrs?{hour:'2-digit',minute:'2-digit'}:ODAYS===365?{month:'short'}:{day:'numeric',month:'short'}).replace(/[<&]/g,'')+'</text>'}
    if(hrs)d.setHours(d.getHours()+1);else if(ODAYS===365)d.setMonth(d.getMonth()+1);else d.setDate(d.getDate()+1)}
  // (a break where nothing was counted)
  var runs=[],cur=null;P.forEach(function(q,i){if(!cur||q[0]-P[i-1][0]>2.5*step){cur=[];runs.push(cur)}cur.push([X(q[0]+step/2),Y(q[c])])});
  runs.forEach(function(r){var l=r.map(function(z){return z[0].toFixed(1)+','+z[1].toFixed(1)}).join('L');
    s+='<path d="M'+l+'L'+r[r.length-1][0].toFixed(1)+','+Y(0)+'L'+r[0][0].toFixed(1)+','+Y(0)+'Z" fill="#338ced" opacity=".14"/><path d="M'+l+'" fill="none" stroke="#338ced" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'});
  s+='<g class="at" visibility="hidden"><line y1="'+T+'" y2="'+(H-B)+'" stroke="#9c9c9c"/><circle r="5" fill="#338ced" stroke="#111113" stroke-width="2"/></g>';
  var h=el('div');h.innerHTML='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" role="img">'+s+'</svg>';var svg=h.firstChild;svg.setAttribute('aria-label',title);box.appendChild(svg);
  var tip=el('div','tip');tip.hidden=true;box.appendChild(tip);var at=svg.querySelector('.at');
  svg.onpointermove=function(e){var b=svg.getBoundingClientRect(),x=(e.clientX-b.left)*W/b.width,q=P[0];
    P.forEach(function(z){if(Math.abs(X(z[0]+step/2)-x)<Math.abs(X(q[0]+step/2)-x))q=z});var px=X(q[0]+step/2),py=Y(q[c]);
    at.setAttribute('visibility','visible');at.firstChild.setAttribute('x1',px);at.firstChild.setAttribute('x2',px);at.lastChild.setAttribute('cx',px);at.lastChild.setAttribute('cy',py);
    tip.textContent='';add(tip,el('b',null,q[c].toLocaleString()),'  '+stamp(q[0]));tip.hidden=false;
    tip.style.left=Math.max(4,Math.min(px+24,box.clientWidth-tip.offsetWidth-6))+'px';tip.style.top='34px'};
  svg.onpointerleave=function(){tip.hidden=true;at.setAttribute('visibility','hidden')}}
var OW=0;addEventListener('resize',function(){if(TAB==='online'&&ON&&innerWidth!==OW){OW=innerWidth;online()}});

// ---- Twitch (src/twitchsubs.js): the channel's sign-in (today's subscribers read, EventSub set up), and what is set up
var TWQ=(function(){var q=new URLSearchParams(location.search);if(!q.get('twitch'))return null;history.replaceState(null,'',location.pathname);
  return {twitch:q.get('twitch'),subs:q.get('subs'),failed:q.get('failed')}})();
if(TWQ)TAB='twitch';
function loadTwitch(){return api('/api/admin/twitch').then(function(j){TW=j;twitch();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
function twitch(){var p=$('p-twitch');p.innerHTML='';var j=TW||{};
  add(p,el('h2',null,'Twitch'),el('p','lead','Subscribers who link their Twitch on their driver page get the 💜 badge, the Twitch looks and the Twitch supporter achievement. '+
    'The Alerts source (/broadcast/alerts) shows subs, gifts, Bits, raids, follows and Channel Points sounds with their effects. CONNECT signs in to Twitch as the channel: '+
    'today\\'s subscribers are read, the "Play a sound" reward is made and Twitch is told to send everything here. The channel\\'s sign-in is kept (encrypted) '+
    'to fulfil or refund sounds. Connect again any time to read the list afresh.'));
  if(TWQ){say(TWQ.twitch==='connected'?'Twitch connected: '+(TWQ.subs||0)+' subscribers read.'+(TWQ.failed?' Not set up: '+TWQ.failed:''):'Twitch sign-in cancelled.',TWQ.twitch!=='connected'||!!TWQ.failed);TWQ=null}
  var it=el('div','item');add(it,add(el('div','chips'),el('span','chip'+(j.ready?'':' flag'),j.ready?'channel: '+j.channel:'TWITCH_CHANNEL / CLIENT_ID / CLIENT_SECRET missing'),
    el('span','chip'+(j.secret?'':' flag'),j.secret?'EventSub secret set':'TWITCH_EVENTSUB_SECRET missing'),
    el('span','chip'+(j.connected&&!j.revoked?'':' flag'),j.revoked?'Twitch stopped: '+j.revoked:j.connected?'channel signed in':'channel not connected'),
    el('span','chip'+(j.reward?'':' flag'),j.reward?'sound reward made':'no sound reward'),
    el('span','chip',(j.subs||0)+' subscribers'),el('span','chip',(j.linked||0)+' drivers linked'),el('span','chip',(j.linkedSubs||0)+' linked subscribers'),
    el('span','chip',(j.alerts||0)+' alerts (last day)')));
  var a=el('div','acts');a.appendChild(button(j.eventsub&&j.eventsub.length?'Connect again (read subscribers)':'Connect Twitch','go',function(b){b.disabled=true;
    api('/api/admin/twitch/connect',{}).then(function(r){location.href=r.url},function(e){b.disabled=false;say(e.message,true)})}));it.appendChild(a);p.appendChild(it);
  // the sounds viewers may play (the sound board's file names, D:\\ACR-Stream\\soundboard\\sounds) and the reward's price
  add(p,el('h2',null,'Channel Points sounds'));var sv=el('div','item');
  add(sv,el('p','lead','Names, one per line or comma separated: each one a file of the sound board (sounds\\\\<name>.mp3). A viewer types one when they redeem "Play a sound"; '+
    'an unknown name, or a wait over a minute, gives their points back. One sound every 12 s.'));
  var ta=el('textarea');ta.rows=4;ta.style.width='100%';ta.value=(j.sounds||[]).join(', ');var cost=el('input');cost.type='number';cost.min=1;cost.value=j.cost||300;cost.style.width='120px';
  var row=el('div','row');add(row,el('span',null,'points '),cost,button('Save sounds','go',function(b){act(b,'/api/admin/twitch/sounds',{sounds:ta.value,cost:+cost.value},'Saved.').then(loadTwitch)}));
  add(sv,ta,row);p.appendChild(sv);
  add(p,el('h2',null,'Test an alert'));var tr=el('div','acts');(j.tests||[]).forEach(function(k){tr.appendChild(button(k,'',function(b){act(b,'/api/admin/twitch/test',{kind:k},'Sent: on the Alerts source within 4 s.')}))});
  p.appendChild(add(el('div','item'),el('p','lead','A pretend alert, on every Alerts source and the dailies overlay\\'s HIGHLIGHTS (a sound: on the sound board too).'),tr));
  add(p,el('h2',null,'EventSub'));
  if(!j.eventsub){p.appendChild(el('div','empty',j.ready?'Twitch did not answer.':'Not set up.'));return}
  if(!j.eventsub.length){p.appendChild(el('div','empty','None yet: press Connect Twitch.'));return}
  var ch=el('div','chips');j.eventsub.forEach(function(s){ch.appendChild(el('span','chip'+(s.status==='enabled'?'':' flag'),s.type+' · '+s.status))});p.appendChild(ch)}

// ---- tools: the admin.py commands that change one thing, by number
function tools(){var p=$('p-tools');p.innerHTML='';
  function tool(title,lead,fields,label,cls,go){var it=el('div','item');add(it,el('div','t',title),el('p','lead',lead));var row=el('div','row'),ins={};
    fields.forEach(function(f){var i=el('input');i.placeholder=f[1];i.style.width=(f[2]||160)+'px';ins[f[0]]=i;row.appendChild(i)});
    row.appendChild(button(label,cls,function(b){go(ins,b)}));it.appendChild(row);p.appendChild(it)}
  add(p,el('h2',null,'Tools'),el('p','lead','The admin tool\\'s one-off actions, by a run\\'s or a player\\'s number.'));
  tool('Take a daily run off the board','Its number is in its link (/run/<id>). The driver sees the reason.',[['id','run id',120],['why','reason',320]],'Reject','bad',function(i,b){
    if(!i.id.value.trim())return;act(b,'/api/admin/runs/'+encodeURIComponent(i.id.value.trim())+'/reject',{reason:i.why.value.trim()||'rejected by admin'},'Rejected.')});
  tool('Take a time trial run off its board','The driver\\'s next best counts.',[['id','time trial run id',140],['why','reason',320]],'Reject','bad',function(i,b){
    if(!i.id.value.trim())return;act(b,'/api/admin/tt/runs/'+encodeURIComponent(i.id.value.trim())+'/reject',{reason:i.why.value.trim()||'rejected by admin'},'Rejected.')});
  tool('Put a lost daily DNF on the board','As on the DNFs tab, by number: the app\\'s clock + the penalty (blank: 10 s a respawn).',[['id','run id',120],['pen','penalty s',120]],'Reinstate','go',function(i,b){
    var body={};if(i.pen.value.trim())body.penaltyMs=Math.round(Number(i.pen.value.replace(',','.'))*1000);if(!i.id.value.trim())return;
    act(b,'/api/admin/runs/'+encodeURIComponent(i.id.value.trim())+'/reinstate',body,'On the board.')});
  tool('Fix the coming 30 days of dailies now','The server does it every hour anyway; "repick" picks the days not started yet again from the pool as it is.',[],'Fix ahead','',function(i,b){act(b,'/api/admin/schedule-ahead',{},'Done.')});
  tool('Run the Discord bot now','It runs every 5 minutes anyway.',[],'Run it','',function(i,b){act(b,'/api/admin/discord',{},'Done.')})}
function loadLiveries(){return Promise.all([api('/api/admin/liveries?status=pending'),api('/api/admin/liveries?status=flagged'),api('/api/admin/liveries?status=published')])
  .then(function(x){LV={pending:x[0].liveries,flagged:x[1].liveries,published:x[2].liveries};liveries();show()},function(e){if(e.message!=='refused')say(e.message,true)})}

// ---- runs drivers reported: clear (fine) or reject
function runs(){var p=$('p-runs');p.innerHTML='';add(p,el('h2',null,'Reported runs'),
  el('p','lead','Finished runs of the last 30 days that drivers reported. A report changes nothing by itself. Clear: it is fine (the reports go). Reject: off the timing sheet (its free-daily bonus goes back).'));
  if(!R.runs.length){p.appendChild(el('div','empty','No reported runs.'));return}
  R.runs.forEach(function(r){var it=el('div','item'),top=el('div','top');
    add(top,el('span','t',r.date+' · SS'+r.slot),drv({steamId:r.steamId,name:r.name}),el('span','s',r.track+' · '+r.car),el('span','t',ms(r.totalMs)),link('Run '+r.id+' ›','/run/'+r.id));it.appendChild(top);
    var ch=el('div','chips');r.flags.forEach(function(f){ch.appendChild(el('span','chip flag',typeof f==='string'?f:JSON.stringify(f)))});
    r.reports.forEach(function(x){ch.appendChild(el('span','chip rep','Report'+(x.reason?': '+x.reason:'')+' · '+when(x.at)))});it.appendChild(ch);
    var a=el('div','acts');add(a,button('Clear: it is fine','go',function(b){act(b,'/api/admin/runs/'+r.id+'/clear',{},'Run '+r.id+' cleared.')}),
      button('Reject','bad',function(b){var why=prompt('Why is run '+r.id+' rejected? (the driver sees it)','rejected by admin');if(why==null)return;
        act(b,'/api/admin/runs/'+r.id+'/reject',{reason:why},'Run '+r.id+' rejected.')}));it.appendChild(a);p.appendChild(it)})}

// ---- reported private messages: dismiss the report, delete the message, ban its sender
function messages(){var p=$('p-messages');p.innerHTML='';add(p,el('h2',null,'Reported messages'),el('p','lead','Messages a driver reported. Dismiss: the report goes, the message stays. Delete: the message goes too. Ban: its sender can\\'t drive or post any more (undo under Banned).'));
  if(!R.messages.length){p.appendChild(el('div','empty','No reports.'));return}
  R.messages.forEach(function(m){var it=el('div','item'),top=el('div','top');
    add(top,el('span','s','From'),drv(m.from),m.from.banned?el('span','badge','BANNED'):null,el('span','s','to'),drv(m.to),el('span','s','sent '+when(m.sent)));it.appendChild(top);
    it.appendChild(el('div','body',m.gone?'(the message is gone)':m.body));
    var r=el('div','top');r.style.marginTop='8px';add(r,el('span','s','Reported by'),drv(m.by),el('span','s',when(m.reported)+(m.reason?' · "'+m.reason+'"':'')));it.appendChild(r);
    var a=el('div','acts');add(a,button('Dismiss','',function(b){act(b,'/api/admin/message',{id:m.id,action:'dismiss'},'Report dismissed.')}),
      m.gone?null:button('Delete the message','bad',function(b){if(confirm('Delete this message?'))act(b,'/api/admin/message',{id:m.id,action:'delete'},'Message deleted.')}),
      m.from.steamId&&!m.from.banned?button('Ban '+(m.from.name||'the sender'),'bad',function(b){if(confirm('Ban '+(m.from.name||m.from.steamId)+'?'))act(b,'/api/admin/ban',{steamId:m.from.steamId,banned:true},'Banned.')}):null);
    it.appendChild(a);p.appendChild(it)})}

// ---- drivers: find one, put their name or picture back to Steam's, ban or unban
var LAST='';
function drivers(){var p=$('p-drivers');p.innerHTML='';add(p,el('h2',null,'Drivers'),el('p','lead','Find a driver by their name (as shown, or Steam\\'s) or Steam id. Reset name / picture: back to Steam\\'s (a name reset counts as their weekly change). Make organizer: a Community organizer, who can create championships (anyone can create a rally).'));
  var f=el('form','row'),q=el('input');q.placeholder='Name or Steam id';q.style.flex='1';q.style.maxWidth='420px';var go=el('button','b go','Find');go.type='submit';add(f,q,go);p.appendChild(f);
  var out=el('div');out.id='found';p.appendChild(out);
  f.onsubmit=function(ev){ev.preventDefault();LAST=q.value.trim();find()}}
function find(){var out=$('found');if(!LAST)return;out.innerHTML='';
  api('/api/admin/drivers?q='+encodeURIComponent(LAST)).then(function(r){
    if(!r.drivers.length){out.appendChild(el('div','empty','Nobody found.'));return}
    r.drivers.forEach(function(d){var it=el('div','item'),top=el('div','drv');var img=el('img','av');img.alt='';if(d.avatar)img.src=d.avatar;top.appendChild(img);
      var info=el('div');var l1=el('div','top');if(d.team){var tg=el('span','tag','['+d.team.tag+']');l1.appendChild(tg)}add(l1,drv(d),d.banned?el('span','badge','BANNED'):null,d.organizer?el('span','badge','COMMUNITY ORGANIZER'):null);
      add(info,l1,el('div','s','Steam: '+(d.steamName||'?')+(d.customName?' · own name: '+d.customName:'')+(d.ownAvatar?' · own picture':'')+' · '+d.steamId+(d.team?' · team '+d.team.name:'')));
      top.appendChild(info);it.appendChild(top);
      var a=el('div','acts');
      // a Community organizer makes championships (anyone makes rallies); the rank is the admin's to give
      add(a,button(d.organizer?'Not an organizer':'Make organizer',d.organizer?'':'go',function(b){act(b,'/api/admin/organizer',{steamId:d.steamId,on:!d.organizer},
        d.organizer?'No longer a Community organizer.':'Now a Community organizer.').then(find)}));
      add(a,d.customName?button('Reset name','',function(b){if(confirm('Put '+d.name+'\\'s name back to their Steam name?'))act(b,'/api/admin/driver',{steamId:d.steamId,name:true,avatar:false},'Name reset.').then(find)}):null,
        d.ownAvatar?button('Reset picture','',function(b){if(confirm('Put '+d.name+'\\'s picture back to their Steam picture?'))act(b,'/api/admin/driver',{steamId:d.steamId,name:false,avatar:true},'Picture reset.').then(find)}):null,
        d.banned?button('Unban','go',function(b){act(b,'/api/admin/ban',{steamId:d.steamId,banned:false},'Unbanned.').then(find)})
          :button('Ban','bad',function(b){if(confirm('Ban '+d.name+'? They can\\'t drive, post or join anything.'))act(b,'/api/admin/ban',{steamId:d.steamId,banned:true},'Banned.').then(find)}));
      it.appendChild(a);out.appendChild(it)})},function(e){say(e.message,true)})}

// ---- teams: close one (an offensive name or tag)
function teams(){var p=$('p-teams');p.innerHTML='';add(p,el('h2',null,'Teams'),el('p','lead','All teams, newest first. Close: the team goes, its drivers are teamless (for an offensive name or tag).'));
  if(!R.teams.length){p.appendChild(el('div','empty','No teams yet.'));return}
  R.teams.forEach(function(t){var it=el('div','item'),top=el('div','top');var tg=el('span','tag','['+t.tag+']');tg.style.color=t.color;
    add(top,tg,link(t.name,'/t/'+encodeURIComponent(t.id)),el('span','s',t.members+(t.members===1?' driver':' drivers')+' · captain'),drv(t.captain),el('span','s','since '+when(t.created)));
    it.appendChild(top);var a=el('div','acts');a.appendChild(button('Close the team','bad',function(b){if(confirm('Close '+t.name+' ['+t.tag+']? Its '+t.members+' drivers become teamless.'))act(b,'/api/admin/team-delete',{team:t.id},'Team closed.')}));
    it.appendChild(a);p.appendChild(it)})}

// ---- banned drivers, and a league banner to take down
function banned(){var p=$('p-banned');p.innerHTML='';add(p,el('h2',null,'Banned drivers'));
  if(!R.banned.length)p.appendChild(el('div','empty','Nobody is banned.'));
  R.banned.forEach(function(d){var it=el('div','item'),top=el('div','top');add(top,drv(d),el('span','s','Steam: '+(d.steamName||'?')+' · '+d.steamId));it.appendChild(top);
    var a=el('div','acts');a.appendChild(button('Unban','go',function(b){act(b,'/api/admin/ban',{steamId:d.steamId,banned:false},'Unbanned.')}));it.appendChild(a);p.appendChild(it)});
  add(p,el('h2',null,'A league banner'),el('p','lead','Take down a league\\'s (or a cup\\'s) banner by its id, the 8 characters in /l/<id>; its owner can set another.'));
  var f=el('form','row'),q=el('input');q.placeholder='League id';q.maxLength=8;var go=el('button','b bad','Take it down');go.type='submit';add(f,q,go);p.appendChild(f);
  f.onsubmit=function(ev){ev.preventDefault();var id=q.value.trim();if(!/^[a-z0-9]{8}$/.test(id)){say('A league id is 8 letters or digits.',true);return}
    if(confirm('Take down the banner of '+id+'?'))act(go,'/api/admin/league-banner',{league:id},'Banner taken down.').then(function(){q.value='';go.disabled=false})}}

// ---- liveries drivers sent (src/liveries.js): publish or turn down; a published one's link reported as not working
// (mend it, it is fine, take it off). The preview comes with the key, shown as a data: address (no blob: in the CSP).
function shot(img,path){fetch(path,{headers:{'Authorization':'Bearer '+KEY}}).then(function(r){return r.ok?r.blob():null}).then(function(b){
  if(!b)return;var fr=new FileReader();fr.onload=function(){img.src=fr.result};fr.readAsDataURL(b)},function(){})}
function livery(l,kind){var it=el('div','item'),top=el('div','top');
  add(top,el('span','t',l.title),el('span','s',l.carName+' · by '+l.author+' · sent by'),drv(l.by),el('span','s',when(l.created)),
    l.status!=='pending'?el('span','s',l.votes+' votes · '+l.stars+' stars · '+l.clicks+' downloads'):null);it.appendChild(top);
  var img=el('img');img.alt='';img.style.cssText='display:block;margin-top:10px;max-width:480px;width:100%;aspect-ratio:16/9;object-fit:cover;background:#0C0C0E';
  shot(img,l.shot);it.appendChild(img);
  if(l.description)it.appendChild(el('div','body',l.description));
  var ch=el('div','chips');
  if(l.link){var a=link(l.link,l.link);a.rel='noopener noreferrer nofollow';var c=el('span','chip');c.appendChild(a);ch.appendChild(c);
    ch.appendChild(el('span','chip',l.direct?'the app installs it (the zip itself)':'a page: opens in the browser'))}
  else ch.appendChild(el('span','chip','no link: shown only'));
  if(l.flags)ch.appendChild(el('span','chip rep',l.flags+(l.flags===1?' driver says':' drivers say')+' the link is not working'));
  it.appendChild(ch);
  var p='/api/admin/liveries/'+l.id,acts=el('div','acts');
  if(kind==='pending')add(acts,button('Publish','go',function(b){act(b,p,{action:'publish'},l.title+' published.')}),
    button('Turn down','bad',function(b){var why=prompt('Why is '+l.title+' not published? (the sender sees it)','');if(why==null)return;
      act(b,p,{action:'reject',note:why},l.title+' turned down.')}));
  else add(acts,kind==='flagged'?button('The link is fine','go',function(b){act(b,p,{action:'clear'},'Reports cleared.')}):null,
    button('Mend the link','',function(b){var u=prompt('The new link (https://...)',l.link||'');if(u==null)return;act(b,p,{action:'clear',link:u},'Link changed.')}),
    button('Take it off','bad',function(b){var why=prompt('Why is '+l.title+' taken off? (the sender sees it)','');if(why==null)return;
      act(b,p,{action:'hide',note:why},l.title+' taken off.')}));
  acts.appendChild(button('Delete','bad',function(b){if(confirm('Delete '+l.title+' for good (its votes and downloads too)?'))act(b,p,{action:'delete'},'Deleted.')}));
  it.appendChild(acts);return it}
function liveries(){var p=$('p-liveries');p.innerHTML='';
  add(p,el('h2',null,'Liveries to publish'),el('p','lead','Liveries drivers sent (/liveries). Publish: it shows on the page and in the app, the sender is told. Turn down: the sender sees why. Look at the link before publishing: the app downloads the zip itself where the link gives it.'));
  if(!LV.pending.length)p.appendChild(el('div','empty','Nothing waiting.'));
  LV.pending.forEach(function(l){p.appendChild(livery(l,'pending'))});
  add(p,el('h2',null,'Links reported as not working'));
  if(!LV.flagged.length)p.appendChild(el('div','empty','None.'));
  LV.flagged.forEach(function(l){p.appendChild(livery(l,'flagged'))});
  add(p,el('h2',null,'Published'));
  if(!LV.published.length)p.appendChild(el('div','empty','None yet.'));
  LV.published.forEach(function(l){p.appendChild(livery(l,'published'))})}

// ---- mods drivers sent (src/mods.js, docs/mods.md): look at one (its link, its file: CHECK A DOWNLOAD says whether what the
// link gives is the very file the sender's browser read), its sender's clean runs (every stage: it only comes here once all
// are in, and they are its routes), publish it or say why not; a new version of one that is up waits here beside it; reports with their reasons; what is wrong on a card put right; a car taken out of the pool, or put back.
function loadMods(){return Promise.all(['pending','flagged','published','hidden','testing'].map(function(s){return api('/api/admin/mods?status='+s)}).concat(api('/api/admin/poolmods'),api('/api/admin/mods/claims')))
  .then(function(x){MD={pool:x[5],claims:x[6].claims,storage:x[0].storage,pending:x[0].mods,flagged:x[1].mods,published:x[2].mods,hidden:x[3].mods,testing:x[4].mods,build:x[0].build};mods();show()},function(e){if(e.message!=='refused')say(e.message,true)})}
var MODWHY={link:'the link does not work',changed:'not the file described',broken:'crashes or breaks the game',stolen:"someone else's work"};
function mb(n){return n>=1e9?(n/1e9).toFixed(2)+' GB':(n/1e6).toFixed(1)+' MB'}
function stageLines(l){return (l||[]).map(function(s){return s.stageId+' = '+s.name}).join('\\n')}
// what one version says, whichever way it comes (the card's own, or the one waiting: the table's names)
function modFacts(m){return {version:m.version,build:m.build,title:m.title,author:m.author,location:m.location,surface:m.surface,link:m.link,fileAt:m.fileAt,direct:m.direct,description:m.description||'',
  file:m.file||{name:m.file_name,size:m.file_size,sha256:m.sha256},stages:m.stages||[],car:m.car}}
function modBody(it,f,old){var ch=el('div','chips'),a=f.link?link(f.link,f.link):el('span',null,'no page of its own');a.rel='noopener noreferrer nofollow';
  function chip(words,changed){ch.appendChild(el('span','chip'+(changed?' flag':''),words))}
  chip('version '+f.version,old&&old.version!==f.version);if(f.build)chip('for build '+f.build,old&&old.build!==f.build);
  if(f.location)chip(f.location+' · '+f.surface,old&&(old.location!==f.location||old.surface!==f.surface));
  var c=el('span','chip'+(old&&old.link!==f.link?' flag':''));c.appendChild(a);ch.appendChild(c);
  if(f.fileAt){var h=el('span','chip'+(old&&!old.fileAt?' flag':'')),g=link(f.fileAt,'hosted here: download it');g.rel='noopener noreferrer nofollow';h.appendChild(g);ch.appendChild(h)}
  else chip(f.direct?'the app downloads it itself':'a page: the app opens it in the browser',old&&!!old.fileAt);chip(f.file.name+' · '+mb(f.file.size),old&&old.file.sha256!==f.file.sha256);it.appendChild(ch);
  it.appendChild(el('div','s','SHA-256 '+f.file.sha256));
  if(f.description)it.appendChild(el('div','body',f.description));
  if(f.stages.length)it.appendChild(el('div','body',f.stages.map(function(s){return s.stageId+' = '+s.name}).join('\\n')));
  if(f.car)it.appendChild(el('div','body',(f.car.id?'Car '+f.car.id+' · reports "'+f.car.telemetry+'"':'Car not driven yet')+' · '+(f.car.cls||'no class given')));
  // the file the link gives, against the one approved
  var l=el('label','s','Check a download: '),i=el('input'),o=el('b');i.type='file';l.appendChild(i);l.appendChild(o);l.style.cssText='display:block;margin-top:8px';it.appendChild(l);
  i.onchange=function(){var x=i.files[0];if(!x)return;o.textContent=' reading…';Promise.all([fileSha(x,function(d){o.textContent=' '+Math.round(d*100)+'%'}),lookInside(x)]).then(function(r){
    o.textContent=r[0]===f.file.sha256?' It is the same file.'+(r[1].read?' Inside: '+(r[1].kind||(r[1].game?'game files':'nothing for the game'))+(r[1].stages.length?', '+r[1].stages.map(function(s){return s.stageId}).join(', '):''):''):' NOT the same file ('+mb(x.size)+', '+r[0]+')'},
    function(){o.textContent=' could not read it'})}}
// its sender's runs with that file: what the game called each stage, how long it is, the time; one that isn't right asked for again
function modRuns(it,m,p,kind){var d=m.drive;
  it.appendChild(el('h3',null,'Driven by its sender: '+d.done+' of '+d.total));var b=el('div','body');
  m.runs.forEach(function(r){var l=el('div',null,(r.name?r.name+' (in the game: '+r.track+')':r.track)+' · '+(r.length/1000).toFixed(2)+' km · '+ms(r.clockMs)+' · '+Math.round(r.length/r.clockMs*3600)+' km/h · '+r.car+(r.carId?' ('+r.carId+')':'')+' ');
    if(kind==='pending')l.appendChild(button('Again','',function(x){var w=prompt('Why does it need another run? (the sender sees it)','');if(w!=null)act(x,p,{action:'redrive',stageId:r.stageId||undefined,note:w},'Asked for again.')}));b.appendChild(l)});
  if(d.left.length)b.appendChild(el('div',null,(d.ready?'Not driven yet (the first clean run opens it for events). Try it in the game before you publish: ':'Still to drive: ')+d.left.join(', ')));it.appendChild(b)}
function modEdit(m,p){var d=el('details'),s=el('summary','s','Put its card right'),f=modFacts(m),i={};d.style.marginTop='10px';d.appendChild(s);
  [['title','Name'],['author','Made by'],['version','Version'],['build','Game build']].concat(m.kind==='track'?[['location','Place'],['surface','Surface (Tarmac, Gravel, Snow, Mixed)']]:[]).concat([['link','Link']]).forEach(function(x){
    var l=el('label','s',x[1]+' '),n=el('input');n.type='text';n.value=f[x[0]]||'';n.style.width='100%';i[x[0]]=n;l.appendChild(n);l.style.display='block';d.appendChild(l)});
  function area(k,words,v){var l=el('label','s',words+' '),n=el('textarea');n.value=v;n.rows=4;n.style.width='100%';i[k]=n;l.appendChild(n);l.style.display='block';d.appendChild(l)}
  area('description','Description',f.description);
  if(m.kind==='track')area('stages','Stages, one a line: id = name',stageLines(f.stages));
  if(m.kind==='car')area('car','Car: its id, the name it reports, a line each',f.car?[f.car.id||'',f.car.telemetry||''].join('\\n'):'');
  d.appendChild(button('Save','go',function(b){var o={action:'set'};Object.keys(i).forEach(function(k){o[k]=i[k].value});
    if(o.stages!==undefined)o.stages=o.stages.split('\\n').filter(function(x){return x.trim()}).map(function(x){var at=x.indexOf('=');return{stageId:x.slice(0,at<0?undefined:at).trim(),name:at<0?'':x.slice(at+1).trim()}});
    if(o.car!==undefined){var c=o.car.split('\\n').map(function(x){return x.trim()});o.car=c[0]?{id:c[0],telemetry:c[1]||''}:null}
    act(b,p,o,'Saved.')}));return d}
function mod(m,kind){var it=el('div','item'),top=el('div','top'),p='/api/admin/mods/'+m.id,next=m.next&&modFacts(m.next);
  add(top,el('span','t',m.title),el('span','s',{track:'stage',car:'car'}[m.kind]+' · by '+m.author+' · sent by'),drv(m.by),el('span','s',when(m.created)),
    m.status==='published'?el('span','s',m.votes+' votes · '+m.stars+' stars · '+m.clicks+' downloads'):null);it.appendChild(top);
  var img=el('img');img.alt='';img.style.cssText='display:block;margin-top:10px;max-width:480px;width:100%;aspect-ratio:16/9;object-fit:cover;background:#0C0C0E';
  shot(img,m.shot);it.appendChild(img);
  if(m.flags){var fl=el('div','chips');Object.keys(m.reasons).forEach(function(k){fl.appendChild(el('span','chip rep',m.reasons[k]+' × '+(MODWHY[k]||k)))});it.appendChild(fl)}
  (m.said||[]).forEach(function(s){var l=el('div','body',(MODWHY[s.reason]||s.reason)+', says ');l.appendChild(drv(s.by));l.appendChild(document.createTextNode(': '+s.text));it.appendChild(l)});
  modBody(it,modFacts(m));if(m.note)it.appendChild(el('div','body','Said to the sender: '+m.note));
  if(next&&kind==='pending'){it.appendChild(el('h3',null,'The new version waiting'));var im2=el('img');im2.alt='';im2.style.cssText=img.style.cssText;shot(im2,m.next.shot);im2.onerror=function(){im2.remove()};it.appendChild(im2);modBody(it,next,modFacts(m))}
  if((kind==='pending'||kind==='testing')&&m.check){var ck=el('div','chips');ck.appendChild(el('span','chip'+(m.check.say==='no'?' rep':''),{ok:'OK',no:'NOT OK',try:'NEEDS A TRY'}[m.check.say]));it.appendChild(ck);
    m.check.why.forEach(function(w){it.appendChild(el('div','body',(w.ok===true?'✓ ':w.ok===false?'✗ ':'? ')+w.text))})}
  if(kind==='pending'||kind==='testing')modRuns(it,m,p,kind);
  var acts=el('div','acts'),why=function(q){return prompt(q+' (the sender sees it)','')};
  if(kind==='pending')add(acts,button(next?'Publish the new version':'Publish','go',function(b){var v=next||m;
      if(m.kind==='car'&&!m.published&&v.car&&v.car.id&&!confirm('The game reports '+m.title+' as "'+v.car.telemetry+'". Publishing it puts it in the pool for community time trials and organizers, for events all in it. All right?'))return;
      act(b,p,{action:'publish'},m.title+' published.')}),
    button('Turn down','bad',function(b){var w=why('Why is '+m.title+' not published?');if(w!=null)act(b,p,{action:'reject',note:w},m.title+' turned down.')}));
  if(kind==='flagged')acts.appendChild(button('It is fine: clear the reports','go',function(b){act(b,p,{action:'clear'},'Reports cleared.')}));
  if(kind==='hidden')acts.appendChild(button('Put it back up','go',function(b){act(b,p,{action:'publish'},m.title+' is up again.')}));
  if(m.status==='published'){if(m.car&&m.car.id)acts.appendChild(button(m.events?'Take it out of the pool':'Put it in the pool','',function(b){
      if(m.events||confirm('The game reports '+m.title+' as "'+m.car.telemetry+'". An event can then be all in it. All right?'))act(b,p,{action:'set',events:!m.events},'Saved.')}));
    acts.appendChild(button('Take it off','bad',function(b){var w=why('Why is '+m.title+' taken off?');if(w!=null)act(b,p,{action:'hide',note:w},m.title+' taken off.')}))}
  if(m.votes)acts.appendChild(button('Reviews','',function(b){api('/api/mods/'+m.id+'/reviews').then(function(j){var box=el('div','body');
    if(!j.reviews.length)box.textContent='No words, stars only.';j.reviews.forEach(function(r){var l=el('div',null,r.stars+' stars · '+(r.by.name||'')+': '+r.text+' ');
      l.appendChild(button('Take the words down','bad',function(x){act(x,p,{action:'unreview',steamId:r.by.steamId},'Taken down.')}));box.appendChild(l)});b.disabled=true;it.appendChild(box)},function(e){say(e.message,true)})}));
  acts.appendChild(button('Delete','bad',function(b){if(confirm('Delete '+m.title+' for good (its stars and reviews too)?'))act(b,p,{action:'delete'},'Deleted.')}));
  it.appendChild(acts);it.appendChild(modEdit(m,p));return it}
// ---- the pool's stages and cars the app doesn't install (src/poolmods.js, docs/acr-launcher.md): ACR Launcher's library, read every
// hour, and what drivers have in their own games. What to do here: say a car's class, put a found one's name and place right, list or hide it.
var POOLSAYS={waiting:'seen in a game, not shown: nobody has shared it',listed:'in the pool',gone:'gone from the library',hidden:'hidden'};
function poolMod(m){var it=el('div','item'),top=el('div','top'),p='/api/admin/poolmods/'+m.ref,i={},car=m.car||{},ch=el('div','chips');
  add(top,el('span','t',m.title),el('span','s',{track:'stage',car:'car'}[m.kind]+' · by '+m.author+' · '+(m.source==='acrlauncher'?'ACR Launcher library':'found in drivers\\' games')+' · '+POOLSAYS[m.status]));it.appendChild(top);
  [m.version&&'version '+m.version,m.location&&m.location+(m.surface?' · '+m.surface:''),m.access==='members'&&'supporters only',m.paks.join(', '),m.roads&&(m.roads.done.length?'new road since its update: '+m.roads.done.join(', '):'updated '+when(m.roads.since)+': roads asked of drivers again'),m.held.length&&'set by you: '+m.held.join(', ')].forEach(function(x){if(x)ch.appendChild(el('span','chip',x))});
  it.appendChild(ch);
  if(m.stages.length)it.appendChild(el('div','body',m.stages.map(function(s){return s.name+' ('+s.stageId+')'+(s.track?' · '+(s.lengthM/1000).toFixed(2)+' km · '+(s.driven?'driven':'route from the game files, no run yet'):' · no route: the first clean run makes it')}).join('\\n')));
  if(m.kind==='car')it.appendChild(el('div','body','Car '+(car.id||'(id not known yet)')+' · '+(car.telemetry?'reports "'+car.telemetry+'"':'its name comes with the first run in it')));
  if(m.runs.length)it.appendChild(el('div','body','Runs: '+m.runs.map(function(r){return r.name+' ('+r.id+') × '+r.drivers}).join(', ')));
  var d=el('details'),s=el('summary','s','Put it right');d.style.marginTop='10px';d.appendChild(s);
  function field(k,words,n){var l=el('label','s',words+' ');n.style.width='100%';i[k]=n;l.appendChild(n);l.style.display='block';d.appendChild(l)}
  function pick(k,words,list,v){var n=el('select');[['','-']].concat(list.map(function(x){return [x,x]})).forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];if(x[0]===(v||''))o.selected=true;n.appendChild(o)});field(k,words,n)}
  function line(k,words,v){var n=el('input');n.type='text';n.value=v||'';field(k,words,n)}
  line('title','Name',m.title);line('author','Made by',m.author);line('author_url','Its maker\\'s page (https)',m.author_url);
  if(m.kind==='track'){line('location','Place',m.location);pick('surface','Surface',['Tarmac','Gravel','Snow','Mixed'],m.surface);
    if(m.stages.length){var n=el('textarea');n.rows=4;n.value=stageLines(m.stages);field('stages','Stages\\' names, one a line: id = name',n)}}
  else{line('telemetry','The name the game reports',car.telemetry)}
  pick('access','Who can get it (empty: anyone)',['members'],m.access);
  d.appendChild(button('Save','go',function(b){var o={action:'set'};Object.keys(i).forEach(function(k){if(k!=='stages'&&k!=='telemetry'&&i[k].value!==(m[k]||''))o[k]=i[k].value});
    if(i.stages)o.stages=i.stages.value.split('\\n').map(function(x){var at=x.indexOf('=');return{stageId:x.slice(0,at).trim(),name:x.slice(at+1).trim()}});
    if(i.telemetry)o.car={telemetry:i.telemetry.value};
    act(b,p,o,'Saved.')}));it.appendChild(d);
  var acts=el('div','acts');
  if(m.status!=='listed'&&m.status!=='gone')acts.appendChild(button('Put it in the pool','go',function(b){act(b,p,{action:'list'},m.title+' is in the pool.')}));
  if(m.status!=='hidden')acts.appendChild(button('Hide it','bad',function(b){act(b,p,{action:'hide'},m.title+' is hidden.')}));
  if(m.held.length&&m.source==='acrlauncher')acts.appendChild(button('Follow the library again','',function(b){act(b,p,{action:'free'},'The next reading puts it as the library has it.')}));
  it.appendChild(acts);return it}
// "this is my work, take it down" (/mods#claim): from anyone, with an address to answer
function claimed(c){var it=el('div','item'),top=el('div','top'),p='/api/admin/mods/claims/'+c.id,acts=el('div','acts'),a=link(c.email,'mailto:'+c.email);
  add(top,el('span','t',c.title||'(no mod picked)'),el('span','s',c.name+' ·'),a,el('span','s',when(c.created)+(c.status==='done'?' · done':'')));it.appendChild(top);it.appendChild(el('div','body',c.body));
  if(c.mod_status==='published')acts.appendChild(button('Take the mod off','bad',function(b){var w=prompt('Why is '+c.title+' taken off? (the sender sees it)','');if(w!=null)act(b,'/api/admin/mods/'+c.mod_id,{action:'hide',note:w},c.title+' taken off: nobody can download it any more.')}));
  if(c.status==='new')acts.appendChild(button('Done, answered','go',function(b){act(b,p,{action:'done'},'Done.')}));
  acts.appendChild(button('Delete it','',function(b){act(b,p,{action:'delete'},'Deleted.')}));it.appendChild(acts);return it}
function mods(){var p=$('p-mods');p.innerHTML='';var S=MD.storage;
  add(p,el('p','lead',S.on?'Files hosted here: '+S.files+', '+mb(S.bytes)+' of '+mb(S.max)+'.':'No files are hosted here: there is no storage bucket (docs/mods.md).'));
  if(MD.claims.length){add(p,el('h2',null,'Is it their work?'),el('p','lead','People who say a mod is theirs or has their work in it. Answer them by email.'));MD.claims.forEach(function(c){p.appendChild(claimed(c))})}
  [['pending','Mods to look at','Mods drivers sent (/mods), and new versions of the ones that are up, once their senders have driven every stage of them. The file is at its author\\'s link, or hosted here when they chose that: download it, CHECK A DOWNLOAD, try it in the game. Publish: it is on the page and in the app, which installs only the file with this checksum; the sender is told. The catalogue\\'s newest packages are for build '+MD.build+'.','Nothing waiting.'],
    ['flagged','Reported','What drivers say about ones that are up.','None.'],['published','Published','','None yet.'],['hidden','Taken off','','None.'],['testing','Being driven by their senders','Nothing to do yet: each comes to the top once every stage in it has a clean run.','None.']].forEach(function(s){
    add(p,el('h2',null,s[1]),s[2]?el('p','lead',s[2]):null);var l=MD[s[0]];if(!l.length)p.appendChild(el('div','empty',s[3]));l.forEach(function(m){p.appendChild(mod(m,s[0]))})});
  // (what waits for a decision first)
  var rank=function(m){return m.status==='waiting'?0:m.status==='listed'?1:2},pl=MD.pool.mods.slice().sort(function(a,b){return rank(a)-rank(b)});
  add(p,el('h2',null,'In the pool, installed elsewhere'),el('p','lead','ACR Launcher\\'s mod library (read every hour) and stages and cars drivers have in their own games. ACR Daily has no download of these. A stage found in games joins by itself after one clean run on it; a found car waits here for your word.'));
  var lb=MD.pool.library||{};if(lb.error)p.appendChild(el('p','lead bad','The library has not been read since '+(when(lb.ok)||'it was first tried, '+when(lb.since))+': '+lb.error+'. What is in the pool stays as it was.'));
  else if(lb.ok)p.appendChild(el('p','lead','Last read '+when(lb.ok)+'.'));
  if(lb.newer)p.appendChild(el('p','lead','Its list is of a new version, '+lb.newer+', and still reads as before: new mods go on joining. Mods taken off it stay in the pool until this version is known in poolmods.js.'));
  var lw=MD.pool.launcher||{};(lw.other||[]).forEach(function(x){p.appendChild(el('p','lead bad','Changed in ACR Launcher since '+when(lw.since)+': '+x.what+' ('+x.where+'). Ours to look at: '+x.ours+'.'))});
  if(lw.at)p.appendChild(el('p','lead',(lw.version?'ACR Launcher '+lw.version+'. ':'')+(lw.error?'It could not be looked at '+when(lw.at)+': '+lw.error+'.':'Looked at '+when(lw.at)+((lw.other||[]).length?'.':': all that ACR Daily counts on in it is as it was.'))));
  if((lb.other||[]).length)p.appendChild(el('p','lead bad','New kinds of mods in the library that ACR Daily leaves out: '+lb.other.join(', ')+'.'));
  p.appendChild(button('Read the library now','',function(b){b.disabled=true;api('/api/admin/poolmods/sync',{}).then(function(r){b.disabled=false;say(r.error||(r.added.length+' new, '+r.changed.length+' changed, '+r.gone.length+' gone'+(r.errors.length?' · '+r.errors.join(' / '):'')),!!r.error);loadMods()},function(e){b.disabled=false;say(e.message,true)})}));
  if(!pl.length)p.appendChild(el('div','empty','None.'));pl.forEach(function(m){p.appendChild(poolMod(m))})}

if(KEY)start();else forget('');
})();
</script>
</body>
</html>`;
}
