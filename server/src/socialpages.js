// The pages of messages, 1V1s (head-to-heads) and cups: /inbox, /1v1, /cups, /cup/:id. In the leagues' look (src/leaguepages.js
// shell), signed in with the website's Steam sign-in; their data comes from src/social.js, h2h.js and cups.js. A
// challenge's event and a cup's matches are made with the league event builder (leaguepages.js BUILDER_JS). Every
// name and message is put in with textContent (el, add), never as HTML.

import { WEATHER } from './conditions.js';
import { H2H } from './h2h.js';
import { MSG } from './social.js';
import { BUILDER_JS, IMPORT_JS, shell } from './leaguepages.js';
import { t, tq, tqp, ts } from './i18n.js';
import { EVENT_LIVE_CSS, EVENT_LIVE_JS } from './eventlive.js';

const CSS = `<style>
.av{width:22px;height:22px;border-radius:50%;object-fit:cover;vertical-align:-6px;margin-right:8px}
.picks{border:1px solid var(--line2);border-top:0;background:#0E0E10}
.picks:empty{display:none}
.pick{display:flex;align-items:center;width:100%;background:none;border:0;border-bottom:1px solid var(--line);color:var(--fg);font:500 15px/1.2 Barlow,sans-serif;padding:10px;text-align:left;cursor:pointer}
.pick:last-child{border-bottom:0}
.pick:hover{background:var(--panel)}
.pick.none{color:var(--fg3);cursor:default}.pick.none:hover{background:none}
.who{display:inline-flex;align-items:center;min-width:0}
/* the inbox: conversations on the left, the one open (or ACR Daily's notices) on the right */
.inbox{display:grid;grid-template-columns:minmax(260px,340px) minmax(0,1fr);gap:36px;margin-top:28px;align-items:start}
.threads{margin-top:20px;border-top:1px solid var(--line2)}
.th{display:flex;gap:12px;align-items:center;padding:12px 10px 12px 12px;border-bottom:1px solid var(--line);border-left:2px solid transparent;text-decoration:none}
.th.on{border-left-color:var(--acc);background:var(--panel)}
.th .grow{flex:1;min-width:0}
.th .tn{font:700 17px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em;color:var(--fg2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.th:hover .tn,.th.new .tn,.th.on .tn{color:var(--fg)}
.th .tl{color:var(--fg3);font-size:13px;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.th.new .tl{color:var(--fg2)}
.th .tr{flex:none;display:flex;flex-direction:column;align-items:flex-end;gap:6px}
.th .tt{font-size:12px;color:var(--fg3);white-space:nowrap}
.th .unread{margin-left:0}
.phead{display:flex;justify-content:space-between;align-items:center;gap:10px 14px;flex-wrap:wrap;padding-bottom:12px;border-bottom:1px solid var(--line2)}
.phead h2{margin:0;min-width:0;overflow-wrap:anywhere}
.phead .actions{flex-wrap:wrap}
.backl{display:none;margin-bottom:12px}
.nt{display:flex;gap:12px;padding:13px 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--fg2)}
.nt.new{color:var(--fg)}
.nt .dot{width:7px;height:7px;border-radius:50%;margin-top:8px;flex:none}
.nt.new .dot{background:var(--acc)}
.nt .grow{flex:1;min-width:0}
.nt .tt{font-size:12px;color:var(--fg3);margin-top:3px}
a.nt:hover .nb{text-decoration:underline}
.nt .chip{flex:none;align-self:flex-start;margin-top:2px}
.msgs{max-height:58vh;overflow-y:auto;padding-right:4px}
.m{max-width:80%;margin:12px 0;padding:10px 12px;border:1px solid var(--line)}
.m.mine{margin-left:auto;background:var(--panel);border-color:var(--line2)}
.mh{display:flex;justify-content:space-between;gap:12px;font:600 11px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--fg3)}
.mh .linkbtn{font:inherit;letter-spacing:inherit;text-transform:inherit;text-decoration:none}
.mb{margin-top:7px;white-space:pre-wrap;overflow-wrap:anywhere}
.blocked{margin-top:12px;padding:10px 12px;border:1px solid var(--line2);color:var(--fg2);font-size:14px}
.compose{margin-top:14px;padding-top:14px;border-top:1px solid var(--line2)}
.compose .row{justify-content:space-between;margin-top:8px}
.private{margin-top:12px;max-width:760px;padding:10px 12px;border-left:2px solid var(--slow);background:#151107;color:var(--fg2);font-size:14px}
.private b{color:var(--slow);font-weight:600}
/* head-to-heads */
.hh{display:flex;justify-content:space-between;gap:20px;padding:16px 0;border-bottom:1px solid var(--line)}
.hh .grow{flex:1;min-width:0}
.hh .t{font:700 20px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;overflow-wrap:anywhere}
.hh .s{color:var(--fg2);font-size:14px;margin-top:5px}
.hh .s b{color:var(--fg);font-weight:600}
.hh .chips{margin-top:10px}
.hh .hr{flex:none;max-width:44%;display:flex;flex-direction:column;align-items:flex-end;gap:10px;text-align:right;font-size:13px;color:var(--fg2)}
.res{font:700 16px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.04em;text-transform:uppercase;color:var(--fg)}
.res.won{color:var(--good)}
.res.off{color:var(--fg3)}
.opp{display:flex;align-items:center;justify-content:space-between;gap:10px;border:1px solid var(--line2);background:#0E0E10;padding:8px 10px}
.formcard{background:var(--panel);border:1px solid var(--line);padding:18px}
.formcard .builder .day{background:#0E0E10}
.formcard h3:first-child{margin-top:0}
/* cups */
.split{display:flex;flex-wrap:wrap;gap:6px}
.prizes{display:flex;flex-wrap:wrap;gap:0 14px;align-items:flex-end}
.prizes label{width:128px}.prizes .note{flex-basis:100%;max-width:none}
.prizes .tot{margin:12px 0 0;padding:9px 0;color:var(--fg2);font-size:14px}.prizes .tot.bad{color:var(--acct,#FF4655)}
.bracket{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(230px,1fr);gap:0 22px;overflow-x:auto;padding-bottom:6px}
.rnd{display:flex;flex-direction:column;min-width:0}
.rh{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg2);padding-bottom:10px;border-bottom:1px solid var(--line2)}
.rnd.now .rh{color:var(--fg)}
.rl{display:flex;flex-direction:column;justify-content:space-around;flex:1;gap:14px;padding-top:14px}
.mt{border:1px solid var(--line);background:var(--panel)}
.mt .sd{display:grid;grid-template-columns:20px minmax(0,1fr) auto;gap:8px;align-items:center;padding:8px 10px;border-left:2px solid transparent}
.mt .sd+.sd{border-top:1px solid var(--line)}
.mt .sn{font:600 12px/1 'Barlow Condensed',sans-serif;color:var(--fg3);text-align:right}
.mt .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}
.mt .tm{font:600 15px/1 'Barlow Condensed',sans-serif;font-feature-settings:'tnum';white-space:nowrap}
.mt .sd.won{border-left-color:var(--acc)}
.mt .sd.won .nm{font-weight:600}
.mt .sd.lost .nm,.mt .sd.lost .tm{color:var(--fg3)}
.mt .sd.me .nm{color:var(--acct,#FF4655)}
.mt .sd.bye .nm,.mt.tbd .nm{color:var(--fg3)}
.mt .mf{display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:29px;padding:6px 10px;border-top:1px solid var(--line);font-size:12px;color:var(--fg3)}
.mt .mf a{color:var(--fg2);text-decoration:none;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;white-space:nowrap}
.mt .mf a:hover{color:var(--fg)}
/* a match being driven right now: who is on which stage, and the way to watch it on the map */
.mt .sd.onstage{border-left-color:#FF453A}
.mt .lv{font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em;color:#FF453A;animation:lvb 1.4s infinite}
@keyframes lvb{50%{opacity:.45}}
.mt .mf .lvt,.livenow .lvt{font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:#fff;background:var(--acc);padding:3px 6px}
.mt .mf a.lvw{color:#FF453A}
.livenow{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;margin-top:22px;padding:10px 12px;border:1px solid var(--line2);border-left:3px solid var(--acc)}
.livenow[hidden]{display:none}
.livenow a{text-decoration:none;font-size:14px}.livenow a:hover{color:var(--acct,#FF4655)}
@media (max-width:760px){
  .inbox{grid-template-columns:minmax(0,1fr);gap:22px}
  body.convopen .side{display:none}body.convopen .backl{display:inline-block}
  .m{max-width:92%}
  .hh{flex-direction:column;gap:12px}.hh .hr{max-width:none;align-items:flex-start;text-align:left}
  .bracket{grid-auto-flow:row;grid-auto-columns:auto;gap:26px}.rl{justify-content:flex-start}
  .rtabs{margin:0 0 4px}.rtabs .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--acc);margin-left:7px}
  .byes{color:var(--fg2);font-size:13px;margin:4px 0 0;line-height:1.5}.byes b{color:var(--fg);font-weight:600}
  .formcard{padding:14px}
}
/* ACR Daily's own cups */
.badge.official{background:var(--acc);border-color:var(--acc);color:#fff}
</style>`;

// helpers of these pages' scripts (on top of the shell's: $, el, add, api, when, left, ms, cr, flag, steamBtn...)
const SOCIAL_JS = () => `
var WX=${JSON.stringify(Object.fromEntries(Object.entries(WEATHER).map(([k, w]) => [k, t(w.label)])))};
var LV={off:${tq('off')},light:${tq('light')},severe:${tq('severe')},realistic:${tq('realistic')}};
function who(p,x){var w=el('span','who');if(x.avatar){var i=el('img','av');i.src=x.avatar;i.alt='';w.appendChild(i)}else flag(w,x.country);teamTag(w,x);add(w,x.name||${tq('a driver')});p.appendChild(w);return p}
function short(t){var d=new Date(t);return d.toDateString()===new Date().toDateString()?d.toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'}):FDATE(t)}
function nth(n){return LANG==='en'?n+(n%100>10&&n%100<14?'th':({1:'st',2:'nd',3:'rd'})[n%10]||'th'):P(${tqp('{0}st', '{0}th')},n)}
function carText(x){return x.car||F(${tq('{0} class: each picks a car of it')},x.carClass)}
function stagesText(x){var t=x.stages.map(function(s,i){return 'SS'+(i+1)+' '+hid(s.name)+' ('+hid(s.time)+', '+(s.weather==null?${tq('hidden')}:(WX[s.weather]||s.weather).toLowerCase())+')'}).join(' · ');
  return t+(x.hidden&&!x.revealed?' · '+hiddenNote(x.hidden)+' '+${tq('You see them when you press DRIVE in the app.')}:x.hidden?' · '+hiddenNote(x.hidden):'')}
function ruleChips(R){var c=el('div','chips');[R.damage?F(${tq('Damage {0}')},LV[R.damageIntensity]||R.damageIntensity):${tq('No damage')},F(${tq('Wear {0}')},LV[R.wear]||R.wear),F(${tq('Failures {0}')},LV[R.failures]||R.failures),R.respawn?${tq('Respawn on')}:${tq('No respawn')},F(${tq('Penalties {0}')},LV[R.penalty]||R.penalty)]
  .concat(R.hardcore?[${tq('Hardcore Mode')}]:[]).concat(R.assists==='off'?[${tq('No ABS or traction control')}]:[])
  .concat(R.camera==='cockpit'?[${tq('Cockpit only')}]:[])
  .concat(R.splits?[${tq('Live splits')}]:[])
  .forEach(function(x){c.appendChild(el('span','chip',x))});return c}
// find a driver by name (GET /api/players): a text box and what it finds; onPick(player)
function picker(box,onPick,ph){box.innerHTML='';var inp=el('input'),res=el('div','picks'),t=null,seq=0;
  inp.type='text';inp.placeholder=ph||${tq('Find a driver by name')};inp.autocomplete='off';inp.maxLength=40;add(box,inp,res);
  inp.oninput=function(){clearTimeout(t);var q=inp.value.trim();if(q.length<2){seq++;res.innerHTML='';return}
    t=setTimeout(function(){var k=++seq;api('/api/players?q='+encodeURIComponent(q)).then(function(j){if(k!==seq)return;res.innerHTML='';
      var ps=j.players.filter(function(p){return !ME||p.steamId!==ME.steamId});
      if(!ps.length){res.appendChild(el('div','pick none',${tq('No driver by that name.')}));return}
      ps.forEach(function(p){var b=el('button','pick');b.type='button';who(b,p);b.onclick=function(){seq++;res.innerHTML='';inp.value='';onPick(p)};res.appendChild(b)})},function(){})},250)};
  return inp}
function roundName(r,n){return [${tq('Final')},${tq('Semi-final')},${tq('Quarter-final')}][n-r]||F(${tq('Round of {0}')},Math.pow(2,n-r+1))}
function roundLength(h){return h%24===0&&h>=48?P(${tqp('{0} day', '{0} days')},h/24):P(${tqp('{0} hour', '{0} hours')},h)}
function officialBadge(){var b=el('span','badge official',${tq('official')});b.title=${tq('Run by ACR Daily')};return b}
`;

// ------------------------------------------------------------------ /inbox
export function inboxPage(env) {
  return shell(t('Inbox') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily</div><h1>${t('Inbox')}</h1>
  <p class="note">${t('Challenges, cup matches, results and messages from other drivers.')}</p>
  <p class="private">${t("<b>Messages aren't private.</b> Admins can read them (that's how reports work), and they're deleted after {0} days. Don't send passwords or contact details.", MSG.keepDays)}</p>
  <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="m"></div></div>
  <div class="inbox" id="ib" hidden>
    <aside class="side"><label><span>${t('New message')}</span></label><div id="find"></div><div class="threads" id="threads"></div></aside>
    <section class="pane" id="pane"></section>
  </div>`, `${SOCIAL_JS()}
  var WITH=null,DATA=null,CONV=null,LAST=null;
  function target(ref){var m=/^(h2h|cup|ach|tt|report|event|livery|mod|th2h|tcup|league):(.+)$/.exec(ref||'');return !m?null:m[1]==='mod'?'/mods#m'+encodeURIComponent(m[2]):m[1]==='h2h'?'/1v1':m[1]==='th2h'?'/team1v1':m[1]==='tcup'?'/tcup/'+encodeURIComponent(m[2]):m[1]==='league'?'/l/'+encodeURIComponent(m[2]):m[1]==='ach'?'/d/'+encodeURIComponent(m[2])+'#achievements':m[1]==='tt'?'/tt?week='+encodeURIComponent(m[2]):m[1]==='report'?'/report#r'+encodeURIComponent(m[2]):m[1]==='event'?'/e/'+encodeURIComponent(m[2])+'#comments':m[1]==='livery'?'/liveries#l'+encodeURIComponent(m[2]):'/cup/'+encodeURIComponent(m[2])}
  function fromUrl(){var w=new URLSearchParams(location.search).get('with');WITH=w&&/^\\d{17}$/.test(w)?w:null}
  function load(){return api('/api/inbox').then(function(j){DATA=j;threads();if(!WITH)notices();unread(j.unread)},function(e){msg('m',e.message)})}
  function open(sid){if(sid===WITH)return;WITH=sid;history.pushState(null,'',sid?'/inbox?with='+sid:'/inbox');show()}
  function show(){document.body.classList.toggle('convopen',!!WITH);CONV=null;LAST=null;if(!DATA)return;threads();if(WITH)conv();else notices()}

  // ---- the list: ACR Daily's notices first, then the conversations, newest first
  function threads(){var box=$('threads');box.innerHTML='';var N=DATA.notices,nu=N.filter(function(n){return !n.read}).length;
    var a=el('a','th'+(!WITH?' on':'')+(nu?' new':''));a.href='/inbox';a.onclick=function(ev){ev.preventDefault();open(null)};
    var d=el('div','grow');add(d,el('div','tn','ACR Daily'),el('div','tl',N.length?N[0].body:${tq('Challenges, cup matches and results show here.')}));
    var r=el('div','tr');if(N.length)r.appendChild(el('span','tt',short(N[0].created)));if(nu)r.appendChild(el('b','unread',String(nu)));add(a,d,r);box.appendChild(a);
    DATA.threads.forEach(function(t){var a=el('a','th'+(t.with.steamId===WITH?' on':'')+(t.unread?' new':''));a.href='/inbox?with='+t.with.steamId;
      a.onclick=function(ev){ev.preventDefault();open(t.with.steamId)};
      var d=el('div','grow'),n=el('div','tn');who(n,t.with);if(t.blocked)add(n,' ',el('span','badge',${tq('blocked')}));
      add(d,n,el('div','tl',(t.last.mine?${tq('You:')}+' ':'')+t.last.body.replace(/\\s+/g,' ')));
      var r=el('div','tr');r.appendChild(el('span','tt',short(t.last.created)));if(t.unread)r.appendChild(el('b','unread',String(t.unread)));
      add(a,d,r);box.appendChild(a)});
    if(!DATA.threads.length)box.appendChild(el('div','empty',${tq('No messages yet: find a driver above to write to them.')}))}

  // ---- ACR Daily's notices: read ones grey, a click marks one read and goes to what it is about
  function notices(){var p=$('pane');p.innerHTML='';var N=DATA.notices,nu=N.filter(function(n){return !n.read});
    var h=el('div','phead');add(h,el('h2',null,${tq('Notices')}));
    if(nu.length){var all=el('button','btn ghost small',${tq('Mark all read')});all.onclick=function(){all.disabled=true;api('/api/inbox/read',{}).then(load,function(e){all.disabled=false;msg('m',e.message)})};h.appendChild(all)}
    p.appendChild(h);
    if(!N.length){p.appendChild(el('div','empty',${tq('Nothing yet.')}));return}
    N.forEach(function(n){var to=target(n.ref),it=el(to?'a':'div','nt'+(n.read?'':' new'));if(to)it.href=to;
      var d=el('div','grow');add(d,el('div','nb',n.body),el('div','tt',when(n.created)));
      add(it,el('span','dot'),el('span','chip',n.kind==='h2h'?'1V1':n.kind==='cup'?${tq('Cup')}:n.kind==='ach'?${tq('Achievement')}:n.kind==='tt'?${tq('Time trial')}:n.kind==='comment'?${tq('Comment')}:n.kind==='apply'||n.kind==='league'?${tq('Championship')}:'ACR Daily'),d);
      if(!n.read)it.onclick=function(ev){ev.preventDefault();api('/api/inbox/read',{ids:[n.id]}).then(function(){if(to)location.href=to;else load()},function(){if(to)location.href=to})};
      p.appendChild(it)})}

  // ---- a conversation: its messages (theirs read now), writing, block / unblock, report
  function conv(){var p=$('pane');p.innerHTML='';var sid=WITH;
    var bk=el('a','back backl',${tq('‹ Inbox')});bk.href='/inbox';bk.onclick=function(ev){ev.preventDefault();open(null)};p.appendChild(bk);
    var h=el('div','phead');h.id='ch';add(h,el('h2',null,'…'));p.appendChild(h);
    add(p,el('div'));p.lastChild.id='blk';add(p,el('div','msgs'));p.lastChild.id='msgs';
    var c=el('div','compose'),ta=el('textarea');ta.id='body';ta.maxLength=500;ta.placeholder=${tq('Write a message')};
    var row=el('div','row'),cnt=el('span','muted','0 / 500'),sb=el('button','btn',${tq('Send')});
    ta.oninput=function(){cnt.textContent=ta.value.length+' / 500'};
    ta.onkeydown=function(ev){if(ev.key==='Enter'&&(ev.ctrlKey||ev.metaKey)){ev.preventDefault();sb.click()}};
    sb.onclick=function(){var t=ta.value.trim();if(!t){msg('sm',${tq('Write something first.')});return}sb.disabled=true;
      api('/api/inbox/send',{to:sid,body:ta.value}).then(function(){sb.disabled=false;ta.value='';cnt.textContent='0 / 500';msg('sm','');
        loadConv();load()},function(e){sb.disabled=false;msg('sm',e.message)})};
    add(row,cnt,sb);add(c,ta,row,el('div','msg'));c.lastChild.id='sm';p.appendChild(c);
    loadConv()}
  function loadConv(quiet){var sid=WITH;return api('/api/inbox/with/'+sid).then(function(j){if(sid!==WITH)return;
      var first=!CONV;CONV=j;if(first)head(j);else blocked(j);
      var last=j.messages.length?j.messages[j.messages.length-1].id:0;if(quiet&&last===LAST)return;LAST=last;msgs(j);
      if(first&&DATA&&DATA.threads.some(function(t){return t.with.steamId===sid&&t.unread}))load()},
    function(e){if(sid!==WITH)return;$('pane').innerHTML='';add($('pane'),el('div','empty',e.status===404?${tq('No such driver.')}:e.message))})}
  function head(j){var h=$('ch');h.innerHTML='';var t=el('h2');who(t,j.with);h.appendChild(t);document.title=j.with.name+' · '+${tq('Inbox')}+' · ACR Daily';
    var a=el('div','actions'),ch=el('a','btn ghost small',${tq('Challenge')});ch.href='/1v1?to='+j.with.steamId+'&name='+encodeURIComponent(j.with.name);
    ch.title=${tq('A 1V1: an event of your making, maybe with a stake')};var pg=el('a','btn ghost small',${tq('Driver page')});pg.href='/d/'+j.with.steamId;add(a,pg,ch);
    var bb=el('button','btn small '+(j.blocked?'ghost':'danger'),j.blocked?${tq('Unblock')}:${tq('Block')});bb.id='bb';
    bb.onclick=function(){var on=!CONV.blocked;if(on&&!confirm(F(${tq("Block {0}? They won't be able to message or challenge you.")},j.with.name)))return;
      bb.disabled=true;api('/api/inbox/block',{steamId:j.with.steamId,block:on}).then(function(){bb.disabled=false;CONV.blocked=on;head(CONV);load()},function(e){bb.disabled=false;msg('sm',e.message)})};
    a.appendChild(bb);h.appendChild(a);blocked(j)}
  function blocked(j){var b=$('blk');b.innerHTML='';if(j.blocked)add(b,el('div','blocked',F(${tq("You have blocked {0}: they can't write to you or challenge you.")},j.with.name)))}
  function msgs(j){var box=$('msgs');box.innerHTML='';
    if(!j.messages.length){box.appendChild(el('div','empty',${tq('No messages yet. Say hello.')}));return}
    j.messages.forEach(function(x){var m=el('div','m'+(x.mine?' mine':'')),h=el('div','mh');add(h,el('span',null,(x.mine?${tq('You')}:j.with.name)+' · '+when(x.created)));
      if(!x.mine){var rb=el('button','linkbtn',${tq('Report')});rb.title=${tq("Report this message to the site's admins")};
        rb.onclick=function(){var why=prompt(${tq("Report this message to the site's admins. What is wrong with it? (optional)")},'');if(why==null)return;
          api('/api/inbox/report',{id:x.id,reason:why}).then(function(){rb.replaceWith(el('span',null,${tq('reported')}))},function(e){msg('sm',e.message)})};h.appendChild(rb)}
      add(m,h,el('div','mb',x.body));box.appendChild(m)});
    box.scrollTop=box.scrollHeight}

  window.addEventListener('popstate',function(){fromUrl();show()});
  fromUrl();
  account().then(function(me){
    if(!me){add($('acts'),el('span','muted',${tq('Sign in with Steam to see your inbox.')}));$('acts').appendChild(steamBtn());return}
    $('ib').hidden=false;document.body.classList.toggle('convopen',!!WITH);
    picker($('find'),function(p){open(p.steamId)},${tq('Find a driver by name')});
    load().then(function(){if(WITH)conv()});
    setInterval(function(){if(document.hidden)return;load();if(WITH&&CONV)loadConv(true)},30000)});
  `, env);
}

// ------------------------------------------------------------------ /1v1 (head-to-heads: h2h in the code and the API)
export function h2hPage(env) {
  const days = H2H.windowDays, hours = Math.round(H2H.answerMs / 3600000);
  return shell('1V1 · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily</div><h1>1V1</h1>
  <p class="note">${t("Pick the stages, car and conditions, add a stake or make it a friendly, and send it. They have {0} hours to accept. Then you both drive it in the app's <b>1V1</b> tab. Lower total wins the stakes.", hours)}</p>
  <p class="note"><a href="/team1v1">${t('Team 1V1s ›')}</a> ${t('Teams against teams: their captains and managers challenge each other.')}</p>
  <div class="facts" id="facts"></div><div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="m"></div></div>
  <h2>${t('Waiting for your answer')}</h2><div id="incoming"></div>
  <h2>${t('Sent')}</h2><div id="outgoing"></div>
  <h2>${t('Under way')}</h2><div id="active"></div>
  <h2>${t('Finished')}</h2><div id="past"></div>
  <h2 id="new">${t('Challenge a driver')}</h2><div class="formcard" id="form"></div>`, `${SOCIAL_JS()}${BUILDER_JS()}
  var Q=new URLSearchParams(location.search),H=null,CAT=null,B=null,OPP=null,FORM=false;
  var HS={name:'',opens:null,closes:null};   // the challenge's event: the builder fills in the rest
  function fact(k){var d=el('div'),b=el('b');for(var i=1;i<arguments.length;i++)add(b,arguments[i]);add(d,el('span','k',k),b);$('facts').appendChild(d)}
  function load(){return api('/api/h2h').then(render,function(e){msg('m',e.message)})}
  function balance(){if(!H||!H.credits)return;api('/api/credits').then(function(c){$('facts').innerHTML='';
    if(c.signedIn)fact(${tq('Your credits')},cr(c.balance||0));var b=$('bal');if(b){b.innerHTML='';add(b,FN(${tq('You have {0}. You get your stake back if they decline.')},cr(c.balance||0)))}},function(){})}
  function render(h){H=h;
    list('incoming',h.incoming,${tq('No challenges for you right now.')});list('outgoing',h.outgoing,${tq('Nothing sent and waiting.')});
    list('active',h.active,${tq('No 1V1 under way.')});list('past',h.past,${tq('None yet.')});
    if(!FORM){FORM=true;form();balance()}}
  function list(id,xs,empty){var box=$(id);box.innerHTML='';if(!xs.length){box.appendChild(el('div','empty',empty));return}
    xs.forEach(function(x){box.appendChild(item(x,id))})}
  function other(x){return x.mine==='challenger'?x.opponent:x.challenger}
  function nameOf(sid,x){return sid===x.challenger.steamId?x.challenger.name:x.opponent.name}
  function stake(x){return x.stake?add(el('span'),FN(${tq('{0} each')},cr(x.stake))):el('span',null,${tq('a friendly')})}
  function item(x,kind){var it=el('div','hh');it.id='h'+x.id;var g=el('div','grow'),o=other(x);
    add(g,el('div','t',x.name));
    var s1=el('div','s');add(s1,FN(kind==='incoming'?${tq('From {0}')}:kind==='outgoing'?${tq('To {0}')}:${tq('Against {0}')},who(el('span'),o)),' · ',stake(x));
    var s2=el('div','s');add(s2,el('b',null,TD(x.rally)),' · '+carText(x));
    var s3=el('div','s',stagesText(x));
    var s4=el('div','s',F(${tq('Open {0} – {1}')},when(x.opens),when(x.closes)));
    add(g,s1,s2,s3,s4,ruleChips(x.rules));
    var r=el('div','hr');
    if(kind==='incoming'){add(r,el('span',null,F(${tq('Answer by {0}')},when(x.answerBy))+(left(x.answerBy)?' ('+F(${tq('{0} left')},left(x.answerBy))+')':'')));
      var a=el('div','actions'),ok=el('button','btn',${tq('Accept')}),no=el('button','btn ghost',${tq('Decline')});
      ok.onclick=function(){if(!confirm(F(${tq('Accept {0} against {1}?')},x.name,o.name)+(x.stake?' '+F(${tq('Your stake of {0} credits is taken now; the winner takes both.')},x.stake):'')))return;
        ok.disabled=no.disabled=true;api('/api/h2h/'+x.id+'/accept',{}).then(function(j){msg('m',${tq('Accepted: drive it in the app, under 1V1.')},true);load();balance()},
          function(e){ok.disabled=no.disabled=false;msg('m',e.message)})};
      no.onclick=function(){if(!confirm(F(${tq('Decline {0}?')},x.name)))return;ok.disabled=no.disabled=true;
        api('/api/h2h/'+x.id+'/decline',{}).then(function(){load()},function(e){ok.disabled=no.disabled=false;msg('m',e.message)})};
      add(a,ok,no);r.appendChild(a)}
    else if(kind==='outgoing'){add(r,el('span',null,F(${tq('Waiting for {0} · until {1}')},o.name,when(x.answerBy))));
      var cb=el('button','btn ghost small',${tq('Cancel')});cb.onclick=function(){if(!confirm(F(${tq('Cancel {0}?')},x.name)+(x.stake?' '+${tq('Your stake comes back.')}:'')))return;cb.disabled=true;
        api('/api/h2h/'+x.id+'/cancel',{}).then(function(){load();balance()},function(e){cb.disabled=false;msg('m',e.message)})};r.appendChild(cb)}
    else if(kind==='active'){var on=Date.now()>=x.opens;
      add(r,el('span',null,on?F(${tq('Closes {0}')},when(x.closes))+(left(x.closes)?' ('+F(${tq('{0} left')},left(x.closes))+')':''):F(${tq('Opens {0}')},when(x.opens))));
      if(x.eventId){var mt=el('a','btn small',${tq('The match ›')});mt.href='/e/'+x.eventId;r.appendChild(mt)}else add(r,el('span','muted',${tq('The match is being set up.')}))}
    else{r.appendChild(result(x));if(x.eventId){var lk=el('a','btn ghost small',${tq('The match ›')});lk.href='/e/'+x.eventId;r.appendChild(lk)}
      // a rematch: the same again (stages, car, rules, stake), open as long, from now
      if(x.status==='settled'){var rb=el('button','btn small',${tq('Rematch')});rb.onclick=function(){
        if(!confirm(x.stake?F(${tq('Rematch {0}: the same stages, car and rules, {1} credits each (yours is taken now)?')},o.name,x.stake):F(${tq('Rematch {0}: the same stages, car and rules, a friendly?')},o.name)))return;rb.disabled=true;
        api('/api/h2h/'+x.id+'/rematch',{}).then(function(){msg('m',F(${tq('Rematch sent to {0}.')},o.name),true);load();balance()},function(e){rb.disabled=false;msg('m',e.message)})};r.appendChild(rb)}}
    add(it,g,r);return it}
  function result(x){var o=other(x),me=ME&&ME.steamId;
    if(x.status==='settled'){if(!x.winner)return el('span','res off',F(${tq('No contest ({0})')},x.note||''));
      var r=el('span','res'+(x.winner===me?' won':''),(x.winner===me?${tq('You won')}:F(${tq('{0} won')},nameOf(x.winner,x)))+(x.note?' ('+x.note+')':''));
      if(x.stake&&x.winner===me)add(r,' · ',cr(2*x.stake));return r}
    if(x.status==='declined')return el('span','res off',x.mine==='challenger'?F(${tq('{0} declined')},o.name):${tq('You declined')});
    if(x.status==='expired')return el('span','res off',${tq('Not answered in time')});
    if(x.status==='cancelled')return el('span','res off',x.mine==='challenger'?${tq('You cancelled it')}:F(${tq('{0} cancelled it')},o.name));
    return el('span','res off',x.status)}

  // ---- the challenge: who, the stake, the event (the league event builder, with its window)
  function form(){var f=$('form');f.innerHTML='';
    if(!ME){add(f,el('p','muted',${tq('Sign in with Steam to challenge a driver.')}));f.appendChild(steamBtn());return}
    var bx=el('div','builder');f.appendChild(bx);add(bx,el('div','empty',${tq('Loading…')}));
    api('/api/catalog').then(function(c){CAT=c;var now=Date.now();HS.opens=Math.ceil(now/900000)*900000;HS.closes=HS.opens+3*86400000;
      B=eventBuilder(bx,{cat:CAT,state:HS,name:{label:${tq('Name (optional)')},placeholder:namePh,optional:true},window:true,
        windowNote:${tq('Up to {0} days. They have {1} hours to answer.', days, hours)},msg:'hm',send:{label:${tq('Send the challenge')},fn:send},
        before:[{id:'who',name:${tq('Opponent')},title:${tq('Opponent')},keep:true,draw:rival,check:rivalCheck,
          sum:function(){return [OPP?OPP.name:'',+stakeNow()?F(${tq('{0} credits each')},stakeNow()):${tq('a friendly')}]}}]});
      B.draw();if(Q.get('to'))$('new').scrollIntoView()},function(e){bx.innerHTML='';add(bx,el('div','empty',e.message))})}
  // who, and the stake
  function rival(f){bAsk(f,${tq('Who do you want to race?')});var ob=el('div');ob.id='opp';f.appendChild(ob);opp();
    if(H.credits){var g=el('div','twocol'),sl=el('label'),si=el('input');add(sl,el('span',null,${tq('Stake (credits each)')}));
      si.type='text';si.id='stake';si.inputMode='numeric';si.maxLength=4;si.value='0';add(sl,si,el('small',null,F(${tq('0 to {0}. Leave it at 0 for a friendly.')},H.maxStake)));g.appendChild(sl);f.appendChild(g);
      add(f,el('p','note'));f.lastChild.id='bal';balance()}
    else add(f,el('p','note',${tq('A friendly: stakes come with credits, which are not on yet.')}))}
  function stakeNow(){return H.credits&&$('stake')?$('stake').value.trim()||'0':'0'}
  function rivalCheck(){if(!OPP)return [${tq('Pick who you challenge first.')},$('opp').querySelector('input')];
    if(!/^\\d+$/.test(stakeNow())||+stakeNow()>H.maxStake)return [${tq('The stake: a whole number of credits, 0 for a friendly.')},$('stake')]}
  function namePh(){return OPP&&ME?F(${tq('{0} vs {1}')},ME.name,OPP.name):${tq('e.g. Friday duel')}}
  function opp(){var box=$('opp');box.innerHTML='';
    if(OPP){var c=el('div','opp');who(c,OPP);var x=el('button','linkbtn',${tq('change')});x.onclick=function(){OPP=null;opp()};add(c,x);box.appendChild(c)}
    else picker(box,function(p){OPP=p;opp()},${tq('Find a driver by name')});
    var fn=$('fn');if(fn)fn.placeholder=namePh()}
  function send(){var b=this,st=stakeNow();
    if(+st&&!confirm(F(${tq('Challenge {0} with {1} credits each?')},OPP.name,st)))return;
    b.disabled=true;var to=OPP;
    api('/api/h2h',{opponent:to.steamId,stake:+st,event:B.body()}).then(function(){b.disabled=false;OPP=null;opp();msg('hm',F(${tq('Sent: {0} has {1} hours to answer.')},to.name,${hours}),true);
      load().then(function(){$('outgoing').scrollIntoView({behavior:'smooth',block:'center'})});balance()},function(e){b.disabled=false;msg('hm',e.message)})}

  var to=Q.get('to');if(to&&/^\\d{17}$/.test(to))OPP={steamId:to,name:Q.get('name')||F(${tq('driver …{0}')},to.slice(-4))};
  account().then(function(me){
    if(!me){['incoming','outgoing','active','past'].forEach(function(id){$(id).innerHTML=''});$('incoming').appendChild(el('div','empty',${tq('Sign in with Steam to see your 1V1s.')}));
      $('acts').appendChild(steamBtn());H={credits:false};form();return}
    var nb=el('a','btn',${tq('Challenge a driver')});nb.href='#new';$('acts').appendChild(nb);load()});
  `, env);
}

// ------------------------------------------------------------------ /cups
export function cupsPage(env) {
  return shell(t('Cups') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily</div><h1>${t('Cups')}</h1>
  <p class="note">${t("Knockouts of 1V1s for up to 128 drivers, seeded by {0}. Drive your match in the app's <b>CUPS</b> tab before the round closes. Lower total goes through.", `<a href="/ranking">${t('rating')}</a>`)}</p>
  <p class="note"><a href="/tcups">${t('Team cups ›')}</a> ${t('Knockouts of team matches: a team signs up with its drivers.')}</p>
  <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="m"></div></div>
  <h2>${t('Open for entries')}</h2><div id="open"></div>
  <h2>${t('Under way')}</h2><div id="running"></div>
  <h2>${t('Finished')}</h2><div id="finished"></div>
  <h2 id="new">${t('Create a cup')}</h2><div class="formcard" id="form"></div>`, `${SOCIAL_JS()}${BUILDER_JS()}${IMPORT_JS()}
  var C=null,CAT=null,B=null,FORM=false,CS={};   // CS: the matches' event (the builder fills it in)
  function bsize(n){var b=2;while(b<n)b*=2;return b}
  function load(){return api('/api/cups').then(render,function(e){msg('m',e.message)})}
  function render(c){C=c;list('open',c.open,${tq('No cup open for entries right now: create one below.')});list('running',c.running,${tq('No cup under way.')});
    list('finished',c.finished,${tq('None yet.')});if(!FORM){FORM=true;form()}}
  // a server browser each (a UI review: they were cards, a banner each): a row a line, its columns sortable; JOIN beside
  // an open cup's row. The last column: when it starts, which round it is in, when it started
  function list(id,xs,empty){var cols=[{k:'name',h:${tq('Name')},w:'minmax(0,2.8fr)',cls:'nm'},{k:'rally',h:${tq('Rally')},w:'minmax(0,1.1fr)'},
      {k:'car',h:${tq('Car')},w:'minmax(0,1.3fr)'},{k:'stages',h:${tq('Stages')},w:'60px',cls:'num',desc:1},{k:'rounds',h:${tq('Rounds')},w:'80px',mid:1},
      {k:'drivers',h:${tq('Drivers')},w:'72px',cls:'num',desc:1}];
    if(C.credits)cols.push({k:'fee',h:${tq('Entry')},w:'64px',cls:'num',mid:1},{k:'pot',h:${tq('Pot')},w:'72px',cls:'num',desc:1});
    cols.push({k:'when',h:id==='open'?${tq('Starts')}:id==='running'?${tq('Status')}:${tq('Started')},w:'136px',cls:'st',desc:id==='finished'});
    browser($(id),cols,xs.map(function(c){return row(c,id)}),empty,ME?'84px':null)}   // (JOIN's room in each list: their columns in line)
  function row(c,kind){var b=[];if(c.official)b.push(officialBadge());if(C.mine.indexOf(c.id)>=0)b.push(el('span','badge upcoming',${tq("you're in")}));
    if(ME&&c.owner.steamId===ME.steamId)b.push(el('span','badge',${tq('yours')}));
    var rally=c.rallies?c.rallies.map(TD).join(', '):TD(c.rally),car=c.car||F(${tq('{0} class')},c.carClass),n=c.stages.length,rounds=Math.log2(bsize(c.entrants));
    var st=el('span',null,String(n)+(c.draw?' ↻':''));if(c.draw)st.title=${tq('a new draw each round')};   // (a new draw: ↻)
    var whenN=kind==='running'?roundName(c.round,rounds):when(c.starts);
    var whenW=kind==='open'?F(${tq('starts {0}')},when(c.starts)):kind==='running'?F(${tq('{0} under way')},whenN):F(${tq('started {0}')},when(c.starts));
    var r={href:'/cup/'+c.id,cls:c.official?'k-off':'',
      v:{name:c.name,rally:rally,car:car,stages:n,rounds:c.roundHours,drivers:c.entrants,fee:c.fee,pot:c.pot,when:kind==='running'?c.round:c.starts},
      c:{name:nameCell(c.name,b),rally:cell(rally,c.rallies?F(${tq('A new rally each round ({0})')},rally):rally),car:car,
        stages:cell(st,P(${tqp('{0} stage', '{0} stages')},n)+(c.draw?', '+${tq('a new draw each round')}:'')),
        rounds:cell(roundLength(c.roundHours),F(${tq('rounds of {0}')},roundLength(c.roundHours))),
        drivers:c.nations?cell(c.entrants+' · '+P(${tqp('{0} country','{0} countries')},c.countryCount||0),P(${tqp('{0} driver', '{0} drivers')},c.entrants)):kind==='open'?cell(c.entrants+'/'+c.size,F(${tq('{0} of {1} drivers')},c.entrants,c.size)):cell(String(c.entrants),P(${tqp('{0} driver', '{0} drivers')},c.entrants)),
        fee:c.fee?cell(cr(c.fee),FN(${tq('entry {0}')},cr(c.fee))):cell(${tq('Free')},${tq('free entry')}),
        pot:c.pot?cell(cr(c.pot),FN(${tq('pot {0}')},cr(c.pot))):null,when:cell(whenN,whenW)}};
    if(kind==='open'&&ME&&C.mine.indexOf(c.id)<0&&c.entrants<c.size&&Date.now()<c.starts){var j=el('button','btn small',${tq('Join')});j.onclick=function(){join(c,j)};r.x=j}
    return r}
  function join(c,b){if(!confirm(F(${tq('Join {0}?')},c.name)+(c.fee?' '+F(${tq('Entry fee: {0} credits.')},c.fee):'')))return;
    b.disabled=true;api('/api/cups/'+c.id+'/join',{}).then(function(){msg('m',F(${tq('You are in {0}.')},c.name),true);load()},function(e){b.disabled=false;msg('m',e.message)})}

  // ---- a new cup: its settings, then what every match races (the league event builder, without a window)
  function radios(name,vals,labels,cur){var d=el('div','radio');vals.forEach(function(v,i){var l=el('label'),inp=el('input');inp.type='radio';inp.name=name;inp.value=String(v);inp.checked=v===cur;
    add(l,inp,el('span',null,labels[i]));d.appendChild(l)});return d}
  function picked(name){var x=document.querySelector('input[name='+name+']:checked');return x?x.value:''}
  function field(p,label,node){var l=el('label');add(l,el('span',null,label),node);p.appendChild(l);return l}
  function form(){var f=$('form');f.innerHTML='';
    if(!ME){add(f,el('p','muted',${tq('Sign in with Steam to create a cup.')}));f.appendChild(steamBtn());return}
    var ib=el('div');f.appendChild(ib);
    var bx=el('div','builder');f.appendChild(bx);add(bx,el('div','empty',${tq('Loading…')}));
    api('/api/catalog').then(function(c){CAT=c;B=eventBuilder(bx,{cat:CAT,state:CS,name:false,window:false,imp:ib,msg:'cm',send:{label:${tq('Create cup')},fn:create},before:[
        {id:'cup',name:${tq('Cup')},title:${tq('Cup')},keep:true,draw:cupPart,check:cupCheck,sum:function(){return [$('cn').value.trim(),P(${tqp('{0} driver', '{0} drivers')},+picked('csz'))]}},
        {id:'when',name:${tq('Schedule')},title:${tq('Schedule')},keep:true,draw:whenPart,check:whenCheck,sum:function(){return [when(new Date($('cst').value).getTime()),
          ${tq('Round length')}+': '+roundLength(+picked('crh'))+(C.credits?' · '+(+$('cfee').value?F(${tq('Entry fee: {0} credits.')},+$('cfee').value):${tq('free entry')}):'')]}}]});B.draw();
      eventImporter(ib,{mode:'cup',scroll:bx,load:function(ev){B.load(ev.body)}})},
      function(e){bx.innerHTML='';add(bx,el('div','empty',e.message))})}
  function cupPart(f){var L=C.limits,g=el('div','twocol');f.appendChild(g);
    var nm=el('input');nm.type='text';nm.id='cn';nm.maxLength=60;nm.placeholder=${tq('e.g. Wales Gravel Cup')};field(g,${tq('Name')},nm);
    var sz=el('div');sz.appendChild(radios('csz',L.sizes,L.sizes.map(function(n){return P(${tqp('{0} driver', '{0} drivers')},n)}),8));field(g,${tq('Maximum drivers')},sz);sz.onchange=prizes;
    var ab=el('textarea');ab.id='ca';ab.maxLength=600;ab.placeholder=${tq('House rules, a Discord link, anything drivers should know')};field(f,${tq('Description (optional)')},ab)}
  function cupCheck(){if($('cn').value.trim().length<3)return [${tq('give the cup a name (3 to 60 characters)')},$('cn')]}
  function whenPart(f){var L=C.limits,g2=el('div','twocol');f.appendChild(g2);
    var stt=el('input');stt.type='datetime-local';stt.id='cst';stt.value=localInput(Math.ceil(Date.now()/3600000)*3600000+86400000);field(g2,${tq('Starts')},stt).appendChild(el('small',null,${tq('Entries close and round 1 begins. Your time zone.')}));
    var rh=el('div');rh.appendChild(radios('crh',L.roundHours,L.roundHours.map(function(h){return F(${tq('{0} h')},h)}),24));field(g2,${tq('Round length')},rh);
    if(C.credits){var g3=el('div','twocol');f.appendChild(g3);
      var fe=el('input');fe.type='text';fe.id='cfee';fe.inputMode='numeric';fe.maxLength=4;fe.value='0';field(g3,${tq('Entry fee (credits)')},fe).appendChild(el('small',null,F(${tq('0 to {0}. Leave it at 0 for a free cup.')},L.maxFee)));
      var sp=el('select');sp.id='csp';Object.keys(L.splits).forEach(function(k){opt(sp,k,TD(L.splits[k].label),'all')});opt(sp,'custom',${tq('Custom')},'all');
      field(g3,${tq('Prize split')},sp);sp.onchange=prizes;var pz=el('div','prizes');pz.id='cpz';f.appendChild(pz)}}
  function whenCheck(){if(!new Date($('cst').value).getTime())return [${tq('Set when the cup starts.')},$('cst')];
    if(C.credits&&(!/^\\d+$/.test($('cfee').value.trim()||'0')||+$('cfee').value>C.limits.maxFee))return [${tq('The entry fee: a whole number of credits, 0 for free.')},$('cfee')];
    if(C.credits&&$('csp').value==='custom'){var t=0;document.querySelectorAll('.pzi').forEach(function(x){t+=(+x.value||0)*(+x.dataset.n)});if(t!==100)return F(${tq('Total: {0}%')},t)+' ≠ 100%'}}
  // a custom split: a % for 1st, 2nd, then each of 3rd-4th, 5th-8th... down the bracket (src/cups.js checkSplit)
  var PZ=[60,30,5];
  function prizes(){var p=$('cpz');if(!p)return;p.innerHTML='';if($('csp').value!=='custom')return;
    var size=+picked('csz'),groups=Math.log2(size)+1,tot=el('div','tot');
    add(p,el('p','note',${tq("% of the pot for each place. A better place can't get less. Places nobody reaches go to the winner.")}));
    for(var g=0;g<groups;g++)(function(g){var n=g<2?1:Math.pow(2,g-1),lo=g<2?g+1:n+1,i=el('input');i.type='text';i.inputMode='numeric';i.maxLength=3;
      i.className='pzi';i.dataset.n=n;i.value=PZ[g]==null?'':String(PZ[g]);i.oninput=function(){PZ[g]=this.value.trim()===''?null:+this.value;total()};
      field(p,n===1?nth(lo):F(${tq('{0}–{1} each')},nth(lo),nth(2*n)),i)})(g);
    p.appendChild(tot);
    function total(){var t=0;p.querySelectorAll('.pzi').forEach(function(x){t+=(+x.value||0)*(+x.dataset.n)});tot.textContent=F(${tq('Total: {0}%')},t);tot.className='tot'+(t===100?'':' bad')}
    total()}
  function create(){var b=this,fee=C.credits?$('cfee').value.trim()||'0':'0';
    var st=new Date($('cst').value).getTime();
    var custom=C.credits&&$('csp').value==='custom',pz=[].map.call(document.querySelectorAll('.pzi'),function(x){return x.value.trim()});
    b.disabled=true;
    api('/api/cups',{name:$('cn').value,about:$('ca').value,size:+picked('csz'),fee:+fee,split:C.credits&&!custom?$('csp').value:'all',
      prizes:custom?pz:undefined,event:B.body(),starts:st,roundHours:+picked('crh')})
      .then(function(j){location.href='/cup/'+j.id},function(e){b.disabled=false;msg('cm',e.message)})}
  account().then(function(me){var nb=el('a','btn',${tq('Create a cup')});nb.href='#new';$('acts').appendChild(nb);if(!me)$('acts').appendChild(steamBtn());load()});
  `, env);
}

// ------------------------------------------------------------------ /cup/:id
export function cupPage(id, env, meta = {}) {
  return shell(t('Cup') + ' · ACR Daily', `${CSS}
  <img class="banner" id="banner" alt="" hidden>
  <div class="top"><div class="kick" id="kick"><a href="/cups">${t('Cups')}</a></div><h1 id="name"></h1><p class="about" id="about"></p>
    <div class="facts" id="facts"></div>
    <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="am"></div></div>
  <div class="livenow" id="livenow" hidden></div>
  <style>${EVENT_LIVE_CSS}</style><div id="livemap" hidden></div>
  <h2>${t('Bracket')}</h2><div id="bracket"></div>
  <h2>${t('All matches')}</h2><div class="facts" id="spec" style="margin-top:0"></div><div id="rules"></div>
  <div class="tablewrap" style="margin-top:14px"><table class="itin" id="stages"></table></div>
  <h2>${t('Drivers')}</h2><div class="tablewrap"><table id="entrants"></table></div>`, `${SOCIAL_JS()}
  var id=${JSON.stringify(id)},X=null;
  if(NARROW.addEventListener)NARROW.addEventListener('change',function(){if(X)bracket(X)});
  function fact(box,k){var d=el('div'),b=el('b');for(var i=2;i<arguments.length;i++)add(b,arguments[i]);add(d,el('span','k',k),b);$(box).appendChild(d)}
  function load(){return api('/api/cups/'+id).then(render,function(e){$('name').textContent=e.status===404?${tq('No such cup')}:${tq('Cup')};msg('am',e.message)})}
  function render(c){X=c;document.title=c.name+' · ACR Daily';$('name').textContent=c.name;$('about').textContent=c.about||'';showBanner($('banner'),c.banner);
    var open=c.status==='open',n=c.entrants.length,k=$('kick');k.innerHTML='';var ca=el('a',null,${tq('Cups')});ca.href='/cups';add(k,ca,' · ');if(c.official)add(k,officialBadge(),' ');
    var NAT=c.nations,nc=NAT?(c.countries||[]).length:0;
    add(k,(NAT?(c.rounds?F(${tq('{0}-country knockout')},Math.pow(2,c.rounds)):${tq('Nations knockout')}):F(${tq('{0}-driver knockout')},c.rounds?Math.pow(2,c.rounds):c.size))+' ');   // (drawn: the bracket's size, the smallest that holds who joined)
    k.appendChild(c.status==='running'?el('span','badge open',roundName(c.round,c.rounds)):open?el('span','badge open',${tq('open for entries')}):
      el('span','badge',c.status==='finished'?${tq('finished')}:${tq('called off')}));
    $('facts').innerHTML='';
    if(NAT){var wc=(c.countries||[]).filter(function(x){return x.place===1})[0];if(wc){var ws=el('span');flag(ws,wc.nation);add(ws,wc.name);fact('facts',${tq('Winner')},ws)}
      fact('facts',${tq('Countries')},String(nc));fact('facts',${tq('Drivers')},String(n))}
    else{var w=c.entrants.filter(function(e){return e.place===1})[0];if(w)fact('facts',${tq('Winner')},who(el('span'),w));
    fact('facts',${tq('Drivers')},F(${tq('{0} of {1}')},n,c.size))}
    fact('facts',${tq('Entry')},c.fee?cr(c.fee):${tq('Free')});
    if(c.prize)fact('facts',${tq('Prize from ACR Daily')},cr(c.prize));
    if(c.pot){if(c.fee)fact('facts',${tq('Pot')},cr(c.pot));fact('facts',${tq('Shared')},c.split.length===1?${tq('Winner takes all')}:c.prizes.map(function(g){return g.places+' '+g.pct+'%'+(g.each?' '+${tq('each')}:'')}).join(' · '))}
    fact('facts',open?${tq('Starts')}:${tq('Started')},when(c.starts)+(open&&left(c.starts)?' ('+left(c.starts)+')':''));
    fact('facts',${tq('Each round')},roundLength(c.roundHours));
    // the rounds close at fixed times: the start plus a round's length each (the next opens once the last is decided)
    var cl=open?c.starts+c.roundHours*3600000:c.status==='running'?Math.max.apply(null,[0].concat(c.matches.filter(function(m){return m.round===c.round&&m.closes}).map(function(m){return m.closes}))):0;
    if(cl)fact('facts',open?${tq('Round 1 closes')}:F(${tq('{0} closes')},roundName(c.round,c.rounds)),when(cl)+(!open&&left(cl)?' ('+F(${tq('{0} left')},left(cl))+')':''));
    if(c.official)fact('facts',${tq('Run by')},c.owner.name,' ',officialBadge());else fact('facts',${tq('Run by')},c.owner.name);
    acts(c);bracket(c);spec(c);entrants(c);
    // under way: the round's matches on one live map (they race the same stages), as on the dailies; while the cup hides
    // its stages, who is on which stage without the map (src/eventlive.js); its answers keep the bracket's and the
    // strip's LIVE marks too
    if(c.status==='running'&&!LVSTART){LVSTART=true;liveMap($('livemap'),{url:'/api/cups/'+id+'/live',sat:function(no){return '/lab/map?cup='+id+'&ss='+no},
      secret:${tq('The live map stays hidden with the stage names until the cup is over. Who is on which stage:')},
      on:function(){return X&&X.status==='running'},onData:liveData})}}
  var LVSTART=false;
  function acts(c){var a=$('acts');a.innerHTML='';if(c.status!=='open'||Date.now()>=c.starts)return;
    if(!c.me.signedIn){a.appendChild(steamBtn(${tq('Sign in with Steam to join')}));return}
    // a nations cup: a driver joins for the country of their flag, kept for the whole cup; no flag, no entry
    var NC=c.nations&&(c.me.nation||c.me.country),NCN=function(x){var s=el('span');flag(s,x);var y=(c.countries||[]).filter(function(q){return q.nation===x})[0];add(s,' ',y?y.name:c.me.countryName||x.toUpperCase());return s};
    if(c.nations&&!c.me.entered&&!c.me.country){var nf=el('p','note');var dl=el('a',null,${tq('your driver page')});dl.href=ME?'/d/'+ME.steamId:'/';
      add(nf,FN(${tq('You race for your country here: pick your flag on {0} first.')},dl));a.appendChild(nf);return}
    if(c.me.entered){add(a,el('span','badge upcoming',${tq("you're in")}));if(NC)add(a,' ',FN(${tq('for {0}')},NCN(NC)),' ');var lv=el('button','btn ghost small',${tq('Leave')});
      lv.onclick=function(){if(!confirm(F(${tq('Leave {0}?')},c.name)+(c.fee?' '+F(${tq('Your entry fee of {0} credits comes back.')},c.fee):'')))return;lv.disabled=true;
        api('/api/cups/'+id+'/leave',{}).then(load,function(e){lv.disabled=false;msg('am',e.message)})};a.appendChild(lv)}
    else if(!c.nations&&c.entrants.length>=c.size)add(a,el('span','muted',${tq('The cup is full.')}));
    else{var j=NC?add(el('button','btn'),FN(${tq('Join for {0}')},NCN(NC)),c.fee?' · ':null,c.fee?cr(c.fee):null):add(el('button','btn'),${tq('Join')},c.fee?' · ':null,c.fee?cr(c.fee):null);
      j.onclick=function(){if(!confirm(F(${tq('Join {0}?')},c.name)+(NC?' '+F(${tq('You race for {0} for the whole cup, even if you change your flag later.')},NCN(NC).textContent.trim()):'')+(c.fee?' '+F(${tq('Entry fee: {0} credits.')},c.fee):'')))return;
        j.disabled=true;api('/api/cups/'+id+'/join',{}).then(function(){msg('am',${tq('You are in. The draw is made at the start.')},true);load()},function(e){j.disabled=false;msg('am',e.message)})};a.appendChild(j)}
    if(c.me.owner){var cx=el('button','btn danger small',${tq('Call the cup off')});
      cx.onclick=function(){if(!confirm(F(${tq('Call {0} off? Every entry fee goes back and the drivers are told.')},c.name)))return;cx.disabled=true;
        api('/api/cups/'+id+'/cancel',{}).then(load,function(e){cx.disabled=false;msg('am',e.message)})};a.appendChild(cx)}}

  // ---- the bracket: a column a round (stacked on a phone), each match its two sides, the winner marked
  function bracket(c){var box=$('bracket');box.innerHTML='';
    if(c.status==='open'&&c.nations){box.appendChild(el('div','empty',F(${tq('The draw is made at the start ({0}): countries with at least {1} drivers, seeded by their drivers\' average rating. Each match is two countries; the better average time goes through. Every driver counts: a DNF or a missed match counts as the slowest time plus {2} s. Round 1 closes {3}, then one round every {4}.')},when(c.starts),c.nations.min,c.nations.plusS,when(c.starts+c.roundHours*3600000),roundLength(c.roundHours))));return}
    if(c.status==='open'){box.appendChild(el('div','empty',F(c.seeding==='random'?${tq('The draw is made at the start ({0}), seeded at random. Round 1 closes {1}, then one round every {2}.')}:${tq('The draw is made at the start ({0}), seeded by rating. Round 1 closes {1}, then one round every {2}.')},when(c.starts),when(c.starts+c.roundHours*3600000),roundLength(c.roundHours))));return}
    if(!c.rounds){box.appendChild(el('div','empty',${tq('Called off. Entry fees were refunded.')}));return}
    var br=el('div','bracket'),R=c.rounds;
    if(NARROW.matches)return phoneBracket(c,box);
    for(var r=1;r<=R;r++){var ms=c.matches.filter(function(m){return m.round===r}),col=el('div','rnd'+(c.status==='running'&&r===c.round?' now':''));
      add(col,el('div','rh',roundName(r,R)));var l=el('div','rl');
      for(var s=0;s<Math.pow(2,R-r);s++){var m=ms.filter(function(x){return x.slot===s})[0];l.appendChild(m?match(m):tbd())}
      col.appendChild(l);br.appendChild(col)}
    box.appendChild(br)}
  // a phone: one round at a time, the one being driven first (tabs for the others), its matches first and the byes in
  // one line (stacked, a 128-driver cup put the live Final some 3,100 px down, under a column of byes: a UI review)
  var BRSEL=null;
  function phoneBracket(c,box){var R=c.rounds,cur=c.status==='running'?c.round:R,sel=BRSEL&&BRSEL<=R?BRSEL:cur;
    var tabs=el('div','tabs rtabs');for(var r=R;r>=1;r--)(function(r){var b=el('button','tab'+(r===sel?' on':''),roundName(r,R));
      if(r===cur&&c.status==='running')b.appendChild(el('span','dot'));b.onclick=function(){BRSEL=r;bracket(c)};tabs.appendChild(b)})(r);box.appendChild(tabs);
    var ms=c.matches.filter(function(m){return m.round===sel}).sort(function(a,b){return a.slot-b.slot});
    var real=ms.filter(function(m){return m.a&&m.b}),byes=ms.filter(function(m){return !(m.a&&m.b)&&(m.a||m.b)});
    var col=el('div','rnd'+(sel===cur&&c.status==='running'?' now':''));var l=el('div','rl');
    real.forEach(function(m){l.appendChild(match(m))});
    if(!real.length&&!byes.length)l.appendChild(el('div','empty',${tq('Drawn when the round before is over.')}));
    if(byes.length){var by=el('p','byes');add(by,el('b',null,P(${tqp('{0} bye', '{0} byes')},byes.length)+': '),byes.map(function(m){var p=m.a||m.b;return p.name}).join(', '));l.appendChild(by)}
    // a nations cup: each match's drivers under it (a phone has no hover)
    if(c.nations)real.forEach(function(m,i){var mt=l.children[i];[m.a,m.b].forEach(function(p){if(!p||!p.drivers)return;var d=el('div','muted');d.style.cssText='font-size:12px;padding:2px 10px';
      d.textContent=p.name+': '+p.drivers.map(function(x){return x.name+(x.status==='finished'&&x.totalMs!=null?' '+ms(x.totalMs):x.status==='dnf'?' DNF':'')}).join(', ');mt.appendChild(d)})});
    col.appendChild(l);box.appendChild(col)}
  function side(m,p){var row=el('div','sd');
    if(!p){row.classList.add('bye');add(row,el('span','sn'),el('span','nm',${tq('bye')}),el('span','tm'));return row}
    var won=m.winner===p.steamId;if(m.winner)row.classList.add(won?'won':'lost');if(ME&&p.steamId===ME.steamId)row.classList.add('me');
    var nm=el('span','nm');flag(nm,p.country);teamTag(nm,p);add(nm,p.name);nm.title=p.name;var tm=el('span','tm');
    if(p.drivers){   // a nations cup: a country; its average, how many of its drivers have driven, each of them on hover
      if(ME&&p.drivers.some(function(d){return d.steamId===ME.steamId}))row.classList.add('me');
      nm.appendChild(el('span','muted',' · '+p.drivers.length));
      nm.title=p.name+'\\n'+p.drivers.map(function(d){return d.name+'  '+(d.status==='finished'?(d.totalMs==null?${tq('finished')}:ms(d.totalMs)):d.status==='dnf'?${tq('DNF')}:d.status==='running'?'SS'+(d.done+1):'–')}).join('\\n');
      var on=!m.winner&&p.drivers.filter(function(d){var x=LV[m.eventId+':'+d.steamId];return x&&x.state==='live'}).length;
      if(on){row.classList.add('onstage');tm.appendChild(el('span','lv','● '+P(${tqp('{0} on stage','{0} on stage')},on)))}
      else if(m.a&&m.b){if(p.totalMs!=null)tm.textContent='⌀ '+ms(p.totalMs);else if(p.status)tm.textContent=F(${tq('{0}/{1} driven')},p.done,p.drivers.length);else tm.textContent=m.winner?'':'–'}
      add(row,el('span','sn',p.seed?String(p.seed):''),nm,tm);return row}
    var lv=!m.winner&&LV[m.eventId+':'+p.steamId];
    if(lv&&lv.state==='live'){row.classList.add('onstage');tm.appendChild(el('span','lv','● SS'+(lv.stageNo+1)+' '+Math.round(100*lv.progress)+'%'))}
    else if(m.a&&m.b){if(p.status==='finished')tm.textContent=p.totalMs==null?${tq('finished')}:ms(p.totalMs);else if(p.status==='dnf'||p.status==='dsq')tm.appendChild(el('span','dnf',p.status==='dnf'?${tq('DNF')}:${tq('DSQ')}));
      else if(p.status)tm.appendChild(el('span','run','SS'+(p.done+1)));else tm.textContent=m.winner?'':'–'}
    add(row,el('span','sn',p.seed?String(p.seed):''),nm,tm);return row}
  function match(m){var b=el('div','mt');add(b,side(m,m.a),side(m,m.b));var f=el('div','mf');
    var live=!m.winner&&[m.a,m.b].some(function(p){return p&&(p.drivers||[p]).some(function(d){var x=LV[m.eventId+':'+d.steamId];return x&&x.state==='live'})});
    add(f,el('span',live?'lvt':null,live?${tq('LIVE')}:m.note||(m.winner?'':m.eventId?${tq('under way')}:'')));
    if(live){var w=el('a','lvw',${tq('Watch ›')});w.href='/lab/map?event='+m.eventId;f.appendChild(w)}
    else if(m.eventId){var a=el('a',null,${tq('Match ›')});a.href='/e/'+m.eventId;f.appendChild(a)}b.appendChild(f);return b}

  // ---- the matches being driven right now: asked by the live map while the cup runs (every few seconds while someone
  // is on a stage, else every 15 s: the server's timing)
  var LV={};
  ${EVENT_LIVE_JS()}
  function liveData(j){var was=Object.keys(LV).length;LV={};(j.drivers||[]).forEach(function(d){LV[d.eventId+':'+d.steamId]=d});
    var now=Object.keys(LV).length;if(now||was){bracket(X);liveNow()}}
  function liveNow(){var box=$('livenow');box.innerHTML='';var on=Object.keys(LV).map(function(k){return LV[k]}).filter(function(d){return d.state==='live'});
    box.hidden=!on.length;if(!on.length)return;add(box,el('span','lvt',${tq('LIVE NOW')}));
    on.forEach(function(d){var a=el('a','lvd');a.href='/lab/map?event='+d.eventId;flag(a,d.country);teamTag(a,d);add(a,d.name+' · SS'+(d.stageNo+1)+' · '+Math.round(100*d.progress)+'% ›');box.appendChild(a)})}
  function tbd(){var b=el('div','mt tbd');for(var i=0;i<2;i++){var r=el('div','sd');add(r,el('span','sn'),el('span','nm',${tq('to be decided')}),el('span','tm'));b.appendChild(r)}
    add(b,el('div','mf'));return b}

  // ---- what every match races
  function spec(c){var s=$('spec');s.innerHTML='';fact('spec',c.rallies?${tq('Locations')}:${tq('Location')},c.rallies?c.rallies.map(TD).join(', '):TD(c.rally));
    if(c.cars)fact('spec',${tq('Cars')},F(${tq('a new car each round: {0}')},c.cars.join(', ')));else fact('spec',c.car?${tq('Car')}:${tq('Car class')},c.car||F(${tq('{0} (each picks a car of it)')},c.carClass));
    fact('spec',${tq('Stages')},c.stages.length+(c.draw?', '+${tq('a new draw each round')}:''));var r=$('rules');r.innerHTML='';r.appendChild(ruleChips(c.rules));
    // a new rally each round (in random order, all of them before one comes back), its stages drawn
    if(c.rallies)r.appendChild(el('p','note',F(${tq('A new rally each round, in random order: {0} (all of them before one comes back). {1} of its stages drawn at random, the same for every match; where a rally has fewer roads, one may come up twice, the other way.')},c.rallies.map(TD).join(', '),c.stages.length)));
    else if(c.draw)r.appendChild(el('p','note',F(${tq('New stages each round: {0} random {1} stages, the same for every match.')},c.stages.length,TD(c.rally))));
    if(c.hidden&&hiddenNote(c.hidden))r.appendChild(el('p','note',(c.byRound?HIDDEN_ROUND:HIDDEN_CUP)[(c.hidden.stages?'s':'')+(c.hidden.weather?'w':'')+(c.hidden.times?'t':'')]+
      (c.revealed?'':' '+${tq('Each driver sees the set-up when they press DRIVE on their match in the app.')})));
    var t=$('stages');t.innerHTML='';
    // a cup that draws: each round's draw so far (the slots until the first), else its stages
    var sets=c.draw?(c.roundStages||[]).map(function(x){return{head:roundName(x.round,c.rounds)+(c.rallies&&x.rally?' · '+TD(x.rally):''),stages:x.stages,round:x.round}}):[{head:null,stages:c.round>1&&(c.roundStages||[])[0]?c.roundStages[0].stages:c.stages,round:c.round>1?0:c.round}];
    if(c.draw&&!sets.length)sets=[{head:${tq('Drawn when the cup starts')},stages:c.stages}];
    sets.forEach(function(set){var h=el('tr');add(h,el('th',null,''),el('th',null,set.head||${tq('Stage')}),el('th','r',${tq('Start')}),el('th',null,${tq('Weather')}));t.appendChild(h);
      var days=set.stages.some(function(x){return x.day>1});   // (a rally of more than one day: each day a heading)
      set.stages.forEach(function(x,i){if(days&&(!i||x.day!==set.stages[i-1].day)){var dr=el('tr','day'),td=el('td',null,F(${tq('Day {0}')},x.day));td.colSpan=4;dr.appendChild(td);t.appendChild(dr)}
        var hs=c.hidden&&c.hidden.stages&&!c.revealed&&!(set.round<c.round);   // (a round over: shown, src/cups.js roundShown)
        var tr=el('tr');add(tr,el('td','pos','SS'+(i+1)),el('td','drv',x.name||(hs?${tq('Hidden')}:c.rallies?${tq('a stage, drawn')}:F(${tq('a stage of {0}, drawn')},TD(c.rally)))),el('td','r',hid(x.time)),el('td',null,x.weather==null?${tq('Hidden')}:WX[x.weather]||x.weather));t.appendChild(tr)})})}
  var HIDDEN_CUP=${JSON.stringify({ s: t('Stage names are hidden until the cup is over.'), w: t('The weather is hidden until the cup is over.'),
    t: t('The times are hidden until the cup is over.'), sw: t('Stage names and weather are hidden until the cup is over.'),
    st: t('Stage names and times are hidden until the cup is over.'), wt: t('Weather and times are hidden until the cup is over.'),
    swt: t('Stage names, weather and times are hidden until the cup is over.') }).replace(/</g, '\\u003c')};
  // a cup that draws each round's stages (c.byRound): the names and weather shown once each round is over
  var HIDDEN_ROUND=${JSON.stringify({ s: t("Each round's stage names are hidden until the round is over."),
    w: t("Each round's weather is hidden until the round is over."), t: t('The times are hidden until the cup is over.'),
    sw: t("Each round's stage names and weather are hidden until the round is over."),
    st: t("Each round's stage names are hidden until the round is over, the times until the cup is over."),
    wt: t("Each round's weather is hidden until the round is over, the times until the cup is over."),
    swt: t("Each round's stage names and weather are hidden until the round is over, the times until the cup is over.") }).replace(/</g, '\\u003c')};

  // ---- the drivers: seed once drawn, how far each got
  function entrants(c){if(c.nations)return nationsTable(c);var t=$('entrants');t.innerHTML='';var seeded=c.entrants.some(function(e){return e.seed});
    var h=el('tr');add(h,el('th',null,seeded?${tq('Seed')}:''),el('th',null,${tq('Driver')}),el('th','r',${tq('Rating')}),el('th','r',c.status==='open'?'':${tq('Result')}));t.appendChild(h);
    if(!c.entrants.length){var tr=el('tr'),td=el('td','empty',${tq('Nobody yet.')});td.colSpan=4;tr.appendChild(td);t.appendChild(tr);return}
    var out={};c.matches.forEach(function(m){if(m.winner&&m.a&&m.b){out[m.winner===m.a.steamId?m.b.steamId:m.a.steamId]=roundName(m.round,c.rounds)}});
    c.entrants.forEach(function(e,i){var tr=el('tr',(e.place===1?'p1':'')+(ME&&e.steamId===ME.steamId?' me':''));
      add(tr,el('td','pos',e.seed?String(e.seed):String(i+1)));var d=el('td','drv');flag(d,e.country);teamTag(d,e);var dl=el('a',null,e.name);dl.href='/d/'+e.steamId;dl.style.textDecoration='none';d.appendChild(dl);tr.appendChild(d);
      tr.appendChild(el('td','r muted',e.rating!=null?String(e.rating):'–'));
      var res=e.place?nth(e.place):out[e.steamId]?F(${tq('out in the {0}')},out[e.steamId].toLowerCase()):c.status==='running'?${tq('still in')}:'';
      tr.appendChild(el('td','r'+(e.place===1?' tot':' muted'),res));t.appendChild(tr)})}
  // a nations cup: the countries (seed once drawn, drivers, average rating, how far each got), each with its drivers
  function nationsTable(c){var t=$('entrants');t.innerHTML='';var hd=t.parentNode.previousElementSibling;if(hd&&hd.tagName==='H2')hd.textContent=${tq('Countries')};var seeded=(c.countries||[]).some(function(e){return e.seed});
    var h=el('tr');add(h,el('th',null,seeded?${tq('Seed')}:''),el('th',null,${tq('Country')}),el('th','r',${tq('Drivers')}),el('th','r',${tq('Rating')}),el('th','r',c.status==='open'?'':${tq('Result')}));t.appendChild(h);
    if(!(c.countries||[]).length){var tr0=el('tr'),td0=el('td','empty',${tq('Nobody yet.')});td0.colSpan=5;tr0.appendChild(td0);t.appendChild(tr0);return}
    var out={};c.matches.forEach(function(m){if(m.winner&&m.a&&m.b){out[m.winner===m.a.steamId?m.b.steamId:m.a.steamId]=roundName(m.round,c.rounds)}});
    c.countries.forEach(function(x,i){var mine=ME&&c.entrants.some(function(e){return e.nation===x.nation&&e.steamId===ME.steamId});
      var tr=el('tr',(x.place===1?'p1':'')+(mine?' me':''));add(tr,el('td','pos',x.seed?String(x.seed):String(i+1)));
      var d=el('td','drv');flag(d,x.nation);add(d,el('b',null,x.name));
      var who0=c.entrants.filter(function(e){return e.nation===x.nation});var sm=el('div','muted');sm.style.cssText='font-size:12px;white-space:normal;line-height:1.5;max-width:640px';
      who0.forEach(function(e,k){if(k)sm.appendChild(document.createTextNode(', '));var a=el('a',null,e.name);a.href='/d/'+e.steamId;a.style.textDecoration='none';sm.appendChild(a)});d.appendChild(sm);tr.appendChild(d);
      tr.appendChild(el('td','r',String(x.drivers)+(c.status==='open'&&x.drivers<c.nations.min?' · '+F(${tq('needs {0}')},c.nations.min):'')));
      tr.appendChild(el('td','r muted',String(x.rating)));
      var res=x.place?nth(x.place):out[x.nation]?F(${tq('out in the {0}')},out[x.nation].toLowerCase()):c.status==='running'?${tq('still in')}:'';
      tr.appendChild(el('td','r'+(x.place===1?' tot':' muted'),res));t.appendChild(tr)})}
  account().then(load);
  `, env, meta);
}

// (the team 1V1s' and team cups' pages use the same look and helpers: src/teampages.js)
export { CSS as SOCIAL_CSS, SOCIAL_JS };
