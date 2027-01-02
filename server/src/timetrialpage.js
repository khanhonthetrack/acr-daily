// The time trial's page (/tt, ?week=<its Monday> for a past week): the week's two stages, each with its map (everyone
// on it live, as the home page's dailies: src/stagemap.js) and its board (every driver's best time, their runs and the
// prize their place pays), entering, and how it works. Data: /api/tt... (src/timetrial.js).

import { shell } from './leaguepages.js';
import { STAGE_MAP_CSS, STAGE_MAP_JS } from './stagemap.js';
import { LIVE_COPY_S } from './glide.js';
import { t, tq, tqp } from './i18n.js';
import { ASSISTS_CSS, ASSISTS_JS } from './assists.js';

const CSS = `<style>
.tts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 40px;margin-top:30px}
.tts>.ttc{padding-bottom:28px}
/* side by side, both share their rows, as the dailies' (src/site.js): one may have a longer name, a button to enter, a pot */
@media(min-width:901px){.tts>.ttc{display:grid;grid-row:span 9;grid-template-rows:subgrid;grid-template-columns:minmax(0,1fr)}
  .tts .ss{grid-row:1}.tts h2{grid-row:2}.tts .car{grid-row:3}.tts .cond{grid-row:4}.tts .map{grid-row:5;width:100%;align-self:start}.tts .onstage{grid-row:6}
  .tts .acts{grid-row:7}.tts .pot{grid-row:8}.tts .tablewrap{grid-row:9;min-width:0}}
.ttc{border-top:3px solid var(--tt);padding-top:16px;min-width:0}
.ttc .ss{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;color:var(--tt);text-transform:uppercase}
.ttc .ss span{color:var(--fg3);margin-left:10px;letter-spacing:.12em;font-size:13px}
.ttc h2{margin:10px 0 6px;font-size:30px;overflow-wrap:anywhere}
.ttc .car{font-size:16px}
.ttc .cond{color:var(--fg2);font-size:14px}
.ttc .acts{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:14px 0 6px;min-height:34px}
.ttc .mine{color:var(--fg2);font-size:14px}
.ttc .mine b{color:var(--fg);font-weight:600}
.ttc .pot{color:var(--fg2);font-size:14px;margin-bottom:6px}
.ttc table{margin-top:6px}
.ttc td.prize{color:var(--good);font:600 15px/1 'Barlow Condensed',sans-serif}
.ttc td.runs{color:var(--fg3);font-size:13px}
.ttc tr.paid td.pos{color:var(--fg)}
.ttc tr.p1 td.pos{color:var(--tt)}
.ttc tr.cut td{border-bottom:1px dashed var(--fg3)}
.weeknav{display:flex;gap:18px;margin-top:18px;font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase}
.weeknav a{color:var(--fg2);text-decoration:none}.weeknav a:hover{color:var(--fg)}
.how{max-width:760px;color:var(--fg2);padding-left:18px}.how li{margin:6px 0}.how b{color:var(--fg)}
.ttc .map{margin:14px 0 4px}
.ttc .onstage{color:var(--fg2);font-size:13px;min-height:20px}
.ttc .onstage b{color:var(--tt);font-weight:600}
.ttc.also{margin-top:30px;max-width:760px}
.ttc.also .car{margin-top:6px}
.ttc.also a{color:var(--tt);font:600 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;text-decoration:none}
.tttabs{display:flex;gap:4px;margin-top:22px;border-bottom:1px solid var(--line)}
.tttabs a{padding:10px 18px;font:700 16px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg2);text-decoration:none;border-bottom:3px solid transparent;margin-bottom:-1px}
.tttabs a.on{color:var(--fg);border-bottom-color:var(--tt)}.tttabs a:hover{color:var(--fg)}
.tttabs a small{font:600 12px/1 Barlow,sans-serif;color:var(--fg3);margin-left:6px;letter-spacing:0}
.comm-h{margin:34px 0 0;display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}.comm-h h2{margin:0}
.comm-h span{color:var(--fg3);font-size:14px}.comm-h a{color:var(--tt);font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;text-decoration:none}
${STAGE_MAP_CSS}
${ASSISTS_CSS}
.ttc th.asth{text-align:center}
:root{--tt:#BF5AF2}
.top .kick{color:var(--tt)}
@media (max-width:900px){.tts{grid-template-columns:1fr}}
</style>`;

/** opts.week: a private time trial's key ('p-<code>', src/timetrial.js): its own page (/tt/p/<code>), its stages
 *  and their dates, no weeks to go through. */
export function timeTrialPage(env, opts = {}) {
  const priv = opts.week || '';
  const title = priv ? t('Private time trial') : t('Time trial');
  return shell(title + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick" id="kick">${title}</div><h1 id="h1">${title}</h1>
  <p class="note" id="note">${priv ? t("Only people with this link see this page. Drive its stages from the <b>TIME TRIAL</b> tab of the newest app: your best time is the one on the sheet.")
    : t("Two stages all week, Monday to Monday (UTC). Drive them as often as you like from the app's <b>TIME TRIAL</b> tab: your best time is the one on the sheet.")}</p>
  <div class="facts" id="facts"></div><nav class="weeknav" id="weeknav"></nav><div class="msg" id="m"></div></div>
  ${priv ? '' : `<nav class="tttabs" id="tttabs"><a href="/tt" data-tab="official">${t('Official')}</a><a href="/tt?tab=community" data-tab="community">${t('Community')}<small id="commn"></small></a></nav>`}
  <div class="tts" id="stages"></div>
  <div id="also"></div>
  <h2>${t('How it works')}</h2>
  <ul class="how" id="how"></ul>`, `
  var Q=new URLSearchParams(location.search),PRIV=${JSON.stringify(priv)},WEEK=PRIV||Q.get('week')||'',T=null;
  var TAB=PRIV?'':(Q.get('tab')==='community'?'community':'official');
  // the maps (src/stagemap.js): each stage's, by slot; everyone on the stage live this week
  var NS='http://www.w3.org/2000/svg',maps={};
  function sv(tag,a){var e=document.createElementNS(NS,tag);for(var k in a||{})e.setAttribute(k,a[k]);return e}
  ${STAGE_MAP_JS()}
  ${ASSISTS_JS(tq)}
  function names(ss){return ss.map(function(s){return 'TT'+s.slot}).join(' '+${tq('and')}+' ')}
  function stageLine(s){return [TD(s.rally),TD(s.surface),s.lengthM?km(s.lengthM):''].filter(Boolean).join(' · ')}
  // the credits a finish pays (CREDITS.ttFinish: each stage, once a driver a week), with a stage's prizes or without
  function fin(t,li){var r=t.stages.filter(function(s){return s.reward})[0];
    if(r)li(el('b',null,${tq('Credits for finishing')}),FN(${tq(': {0} for each stage you finish, once a week.')},'',cr(r.reward)))}
  function how(t){var h=$('how');h.innerHTML='';var li=function(){var l=el('li');add.apply(null,[l].concat([].slice.call(arguments)));h.appendChild(l)};
    if(t.private){if(t.listed)li(F(${tq("Its stages are in the app's TIME TRIAL tab from version {0}.")},t.minApp||''));
      else li(el('b',null,${tq('Private')}),${tq(': only people with this link see this page, and only the newest app shows its stages.')});
      li(el('b',null,${tq('Unlimited runs')}),${tq(": after each run, leave the game's results screen (it saves your time there) and press DRIVE again. Only your best time counts; restarts and DNFs are not sent.")});
      li(el('b',null,${tq('Free')}),${tq(': no entry fee and no prizes. Sign in and drive.')});
      if(t.stages.some(function(s){return s.requires}))li(el('b',null,${tq('Community tracks')}),${tq(": install them from the app's DOWNLOADS page (one click), then DRIVE.")});
      if(t.stages.some(function(s){return s.modCar}))li(el('b',null,${tq('Cars made by drivers')}),${tq(": install the car from the app's DOWNLOADS page (one click), then DRIVE.")});
      fin(t,li);li(${tq('Everyone on a stage shows on its map live, as on the dailies. Not rated.')});return}
    li(el('b',null,${tq('Two stages a week')}),${tq(", new every Monday at 00:00 UTC, each with its car, weather and time of day. DRIVE in the app sets it up in the game as a one-stage Rally Weekend; the game's own stage time + penalty goes on the sheet.")});
    li(el('b',null,${tq('Unlimited runs')}),${tq(": after each run, leave the game's results screen (it saves your time there) and press DRIVE again. Only your best time counts; restarts and DNFs are not sent.")});
    var free=t.stages.filter(function(s){return !s.fee}),paid=t.stages.filter(function(s){return s.fee});
    if(free.length&&paid.length)li(el('b',null,P(${tqp('{1} is free', '{1} are free')},free.length,names(free))),${tq(': no entry fee and no prizes. Sign in and drive.')});
    paid.forEach(function(s){li(el('b',null,F(${tq('TT{0} entry')},s.slot)+' '),cr(s.fee),${tq(', paid before your first run on it (DRIVE asks, or Enter here).')})});
    if(paid.length)li(el('b',null,free.length?F(${tq('Prizes on {0}')},names(paid)):${tq('Prizes')}),${tq(": once the week is over, the top half of the drivers with a time (rounded up) get their fee back plus a share of everyone else's fees, more for each place higher up: with 5 places paid, P1 gets 5 shares, P2 4 ... P5 1. Set no time and your fee comes back.")});
    else li(el('b',null,${tq('Free')}),${tq(': no entry fee and no prizes this week.')});
    fin(t,li);li(${tq('Everyone on a stage shows on its map live, as on the dailies. Not rated.')})}
  function load(){return api('/api/tt'+(WEEK?'?week='+encodeURIComponent(WEEK):'')).then(render,function(e){msg('m',e.message)})}
  function render(t){T=t;var f=$('facts'),n=$('weeknav'),box=$('stages');f.innerHTML='';n.innerHTML='';box.innerHTML='';maps={};PB={};
    if(!t.private){tabs(t);if(TAB==='community'){community(t);return}}
    also(t.also||[]);
    if(t.prev){var p=el('a',null,${tq('‹ Week before')});p.href='/tt?week='+t.prev;n.appendChild(p)}
    if(t.next){var x=el('a',null,t.next===t.current?${tq('This week ›')}:${tq('Week after ›')});x.href=t.next===t.current?'/tt':'/tt?week='+t.next;n.appendChild(x)}
    // (a community one: the community time trials before and after it, as the official weeks)
    if(t.commPrev){var cp=el('a',null,${tq('‹ Week before')});cp.href=t.commPrev;n.appendChild(cp)}
    if(t.commNext){var cn=el('a',null,t.commNextOpen?${tq('This week ›')}:${tq('Week after ›')});cn.href=t.commNextOpen?'/tt?tab=community':t.commNext;n.appendChild(cn)}
    if(t.on===false){add(f,el('div','muted',t.startsAt?F(${tq('The time trial starts {0}.')},FDATE(t.startsAt,{wd:true})):${tq('The time trial is off on this server.')}));return}
    if(t.private){if(t.title){$('kick').textContent=t.title;document.title=t.title+' · ACR Daily'}
      if(t.listed){if(t.title)$('h1').textContent=t.title;
        $('note').innerHTML=F(${tq("Drive its stages from the <b>TIME TRIAL</b> tab of the app, from version {0}: your best time is the one on the sheet.")},t.minApp||'')}}
    else $('kick').textContent=t.week===t.current?F(${tq('Time trial · week {0}')},t.isoWeek.no):F(${tq('Time trial · week {0} of {1}')},t.isoWeek.no,t.isoWeek.year);
    var open=Date.now()<t.endsAt;
    function fact(k,v){var d=el('div');add(d,el('span','k',k),add(el('b'),v));f.appendChild(d)}
    fact(open?${tq('Closes in')}:${tq('Closed')},open?left(t.endsAt):when(t.endsAt));
    fact(t.private?${tq('Dates')}:${tq('Week')},FDATE(t.startsAt,{utc:true})+' – '+FDATE(t.endsAt-1,{utc:true}));
    var paid=t.stages.filter(function(s){return s.fee}),entry=el('span');
    t.stages.forEach(function(s,i){add(entry,(i?' · ':'')+'TT'+s.slot+' ',s.fee?cr(s.fee):${tq('free')})});
    fact(${tq('Entry')},paid.length?entry:${tq('Free')});
    if(paid.length)fact(${tq('Prizes')},paid.length<t.stages.length?F(${tq('{0} · top half')},names(paid)):${tq('Top half')});
    how(t);
    if(!t.stages.length){box.appendChild(el('div','empty',${tq('No stages this week.')}));return}
    var tm=t.stages[0].timing;   // how often the server wants the live map asked (wrangler.toml), as on the home page
    if(tm){LIVE_BUSY=Math.max(Math.min(tm.livePollS,Math.ceil(tm.liveSendS/2)),2*tm.liveSendS-2);LIVE_IDLE=tm.liveIdleS;
      LIVE_DELAY=(tm.liveSendS+LIVE_BUSY+1+${LIVE_COPY_S})*1000;LIVE_GAP=(3*tm.liveSendS+${LIVE_COPY_S})*1000}
    t.stages.forEach(function(s){box.appendChild(stage(t,s,open))});
    pollLive(true)}
  // OFFICIAL / COMMUNITY (the user, 24 Nov 2026: "2 tabs, official and community, instead of community being pretty
  // much hidden"): COMMUNITY has the community time trials open now (the listed private pages: London, Lousã...), each
  // with its stages, maps and boards as the official ones
  function tabs(t){var nv=$('tttabs');if(!nv)return;[].forEach.call(nv.querySelectorAll('a'),function(a){a.classList.toggle('on',a.getAttribute('data-tab')===TAB)});
    var c=$('commn');if(c)c.textContent=(t.also||[]).length?String((t.also||[]).length):''}
  function community(t){var box=$('stages'),pages=t.also||[];$('also').innerHTML='';box.className='';
    $('kick').textContent=${tq('Time trial · community')};
    $('note').innerHTML=${tq("Time trials on community stages (made by drivers, not in the game): install the stage from the app's <b>DOWNLOADS</b> page in one click, then DRIVE from the <b>TIME TRIAL</b> tab. Your best time is the one on the sheet.")};
    var h=$('how');h.innerHTML='';[${tq('Each community time trial runs on its own dates, free, as many runs as you like.')},
      ${tq("Its stages show in the app's TIME TRIAL tab once the app is new enough (its page says from which version).")},
      ${tq('Everyone on a stage shows on its map live. Not rated.')}].forEach(function(x){h.appendChild(el('li',null,x))});
    // the same top as the official week's (the user, 26 Nov 2026): closes in, dates, entry, and the week before
    var f=$('facts'),n=$('weeknav');
    if(t.commPrev){var pv=el('a',null,${tq('‹ Week before')});pv.href=t.commPrev;n.appendChild(pv)}
    if(!pages.length){box.appendChild(el('div','empty',${tq('No community time trial is open right now.')}));return}
    var s0=Math.min.apply(null,pages.map(function(p){return p.startsAt})),e0=Math.max.apply(null,pages.map(function(p){return p.endsAt})),open=Date.now()<e0;
    function fact(k,v){var d=el('div');add(d,el('span','k',k),add(el('b'),v));f.appendChild(d)}
    fact(open?${tq('Closes in')}:${tq('Closed')},open?left(e0):when(e0));
    fact(${tq('Dates')},FDATE(s0,{utc:true})+' – '+FDATE(e0-1,{utc:true}));
    fact(${tq('Entry')},${tq('Free')});
    if(pages.length===1){var go1=el('a',null,${tq('Its page ›')});go1.href=pages[0].page;n.appendChild(go1)}
    pages.forEach(function(p){var key='p-'+String(p.page||'').split('/').pop();
      var grid=el('div','tts');
      if(pages.length>1){   // (several open at once: each under its own name and dates)
        var hd=el('div','comm-h'),go=el('a',null,${tq('Its page ›')});go.href=p.page;
        add(hd,el('h2',null,p.title||${tq('Community time trial')}),el('span',null,FDATE(p.startsAt,{utc:true})+' – '+FDATE(p.endsAt-1,{utc:true})),go);
        box.appendChild(hd)}
      box.appendChild(grid);grid.appendChild(el('div','empty',${tq('Loading…')}));
      api('/api/tt?week='+encodeURIComponent(key)).then(function(tp){grid.innerHTML='';var open=Date.now()<tp.endsAt;
        (tp.stages||[]).forEach(function(s){grid.appendChild(stage(tp,s,open))})},function(e){grid.innerHTML='';grid.appendChild(el('div','empty',e.message))})})}
  // the listed private pages open now (the main page only): their stages, dates and a link to their own page
  function also(pages){var a=$('also');a.innerHTML='';
    pages.forEach(function(p){var c=el('div','ttc also');
      var ss=el('div','ss',${tq('Also open')});add(ss,el('span',null,FDATE(p.startsAt,{utc:true})+' – '+FDATE(p.endsAt-1,{utc:true})));c.appendChild(ss);
      if(p.title)c.appendChild(el('h2',null,p.title));
      p.stages.forEach(function(s){c.appendChild(el('div','car','TT'+s.slot+' · '+[TD(s.rally),s.name].filter(Boolean).join(' · ')))});
      var go=el('a',null,${tq('Its page ›')});go.href=p.page;var d=el('div','acts');d.appendChild(go);c.appendChild(d);a.appendChild(c)})}
  function stage(t,s,open){var c=el('div','ttc');
    var ss=el('div','ss','TT'+s.slot);add(ss,el('span',null,stageLine(s)));c.appendChild(ss);
    add(c,el('h2',null,s.menuName||s.stageName),el('div','car',s.car+(s.carClass?' · '+s.carClass:'')+(s.modCar?' · '+${tq('mod')}:'')),
      el('div','cond',[TD(s.weatherLabel),TD(s.timeLabel)].filter(Boolean).join(' · ')));
    var mb=el('div','map');c.appendChild(mb);var on=el('div','onstage');c.appendChild(on);
    var x={slot:s.slot,on:on};maps[s.slot]=x;
    x.m=drawMap(mb,s.route,EARTH[s.track],EARTH[s.track]?(window.innerWidth<=700?74:92):0);
    satButton(mb,s,false);
    var acts=el('div','acts');c.appendChild(acts);
    if(open&&s.fee){if(!t.signedIn)acts.appendChild(steamBtn(${tq('Sign in to enter')}));
      else if(s.me&&!s.me.entered){var b=el('button','btn small');add(b,${tq('Enter')}+' · ',cr(s.fee));b.onclick=function(){enter(s,b)};acts.appendChild(b)}}
    if(s.me&&(s.me.entered||!s.fee)){var mn=el('span','mine');
      if(s.me.bestMs!=null)add(mn,FN(P(${tqp('Your best {1} · {0} run', 'Your best {1} · {0} runs')},s.me.runs,'{1}'),'',el('b',null,ms(s.me.bestMs))));
      else add(mn,s.fee?${tq('You are in: drive it from the app')}:${tq('Drive it from the app')});acts.appendChild(mn)}
    var pot=el('div','pot');c.appendChild(pot);
    if(s.reward)add(pot,FN(${tq('{0} for your first finish this week')},'',cr(s.reward)),s.fee?' · ':'');
    if(s.fee)add(pot,FN(P(${tqp('{0} driver entered · pot {1}', '{0} drivers entered · pot {1}')},s.entrants,'{1}'),'',cr(s.pot)));
    var tw=el('div','tablewrap');c.appendChild(tw);tw.appendChild(el('div','empty',${tq('Loading…')}));
    api('/api/tt/board?week='+t.week+'&slot='+s.slot).then(function(b){sheet(tw,b,s)},function(e){tw.innerHTML='';tw.appendChild(el('div','empty',e.message))});
    return c}
  function sheet(tw,b,s){tw.innerHTML='';if(!b.entries.length){tw.appendChild(el('div','empty',${tq('No times yet.')}));return}
    // (each best run's ABS / TC / cockpit view, src/assists.js: once the week is over, the user 20 Dec 2026)
    var over=!!T&&(T.private?Date.now()>=T.endsAt:T.week!==T.current);
    var key='tt'+b.week+'/'+b.slot,flt=over?controllerFilter(b.entries,key,function(){sheet(tw,b,s)}):null,rows=over?byController(b.entries,key):b.entries.map(function(e){return{e:e,pos:e.rank,gap:e.gapMs}});if(flt)tw.appendChild(flt);
    var tb=el('table'),hr=el('tr');[[${tq('Pos')}],[${tq('Driver')}],[${tq('Time')},'r'],[${tq('Gap')},'r'],[${tq('Runs')},'r']].concat(over?[['','ctlh'],[${tq('Assists')},'asth']]:[]).concat(b.prizes?[[${tq('Prize')},'r']]:[]).forEach(function(h){var th=el('th',h[1]||null,h[0]);
      if(h[1]==='ctlh'){th.title=${tq('Controller')};th.setAttribute('aria-label',th.title)}
      if(h[1]==='asth')th.title=${tq('ABS · traction control · cockpit view. Lit: used (cockpit: driven in the cockpit view the whole way)')};hr.appendChild(th)});
    var th=el('thead');th.appendChild(hr);tb.appendChild(th);var body=el('tbody');tb.appendChild(body);
    var paid=b.stats.paidPlaces;
    var mine=null;
    rows.forEach(function(x){var e=x.e,tr=el('tr',(x.pos===1?'p1 ':'')+(b.prizes&&e.rank<=paid?'paid ':'')+(b.prizes&&!CTLPICK[key]&&e.rank===paid&&b.entries.length>paid?'cut ':'')+(ME&&e.steamId===ME.steamId?'me':''));
      tr.appendChild(el('td','pos',String(x.pos)));tr._who={sid:e.steamId,tag:rowTag(e)};
      var d=el('td','drv'),a=el('a');d.appendChild(starBtn(e.steamId,function(){if(whoMode()==='starred')sheet(tw,b,s)}));a.href='/d/'+e.steamId;a.style.textDecoration='none';flag(a,e.country);teamTag(a,e);if(e.look&&e.look.badge)add(a,e.look.badge+' ');
      // the name in its colour from the shop, a gradient across it as on the daily sheets
      var nm=el('span',null,e.name||${tq('a driver')}),lk=e.look;a.appendChild(nm);
      if(lk&&lk.grad){nm.style.backgroundImage='linear-gradient(90deg,'+lk.grad.join(',')+')';nm.style.webkitBackgroundClip='text';nm.style.backgroundClip='text';nm.style.color='transparent'}
      else if(lk&&lk.color)a.style.color=lk.color;d.appendChild(a);
      if(e.comment){var cm=el('div','cmt','“'+e.comment+'”');cm.title=${tq('Driver\'s comment on the run')};d.appendChild(cm)}   // (src/comments.js)
      if(ME&&e.steamId===ME.steamId)mine=d;
      tr.appendChild(d);
      var tm=el('td','t r',ms(e.totalMs));if(e.totalMs>e.clockMs)tm.appendChild(el('small','pen',F(${tq('{0} penalty')},pen(e.totalMs-e.clockMs))));tr.appendChild(tm);
      tr.appendChild(el('td','t r',x.pos===1?'':gap(x.gap)));
      tr.appendChild(el('td','runs r',String(e.runs)));
      if(over){tr.appendChild(controllerIcon(e.assists));tr.appendChild(assistIcons(e.assists))}
      if(b.prizes){var pz=el('td','prize r');if(e.prize)pz.appendChild(cr(e.prize));tr.appendChild(pz)}
      body.appendChild(tr)});
    tw.appendChild(tb);
    // All / My team / Starred, as on the dailies' sheets (src/stars.js): the rows not in it hidden, the places the overall ones
    whoBar(tb,function(){sheet(tw,b,s)});
    whoApply([].slice.call(body.children),function(m,n){
      if(!n){var tr=el('tr');tr.setAttribute('data-nopage','');var td=el('td','empty',m==='team'?${tq('No drivers from your team on this stage.')}:${tq('No starred drivers on this stage. Use the ☆ next to a driver\'s name to add one.')});td.colSpan=hr.children.length;tr.appendChild(td);body.appendChild(tr)}
      paginate(body,key+(CTLPICK[key]||'')+m,tb)});   // (30 a page: src/pager.js)
    // the comments are everyone's once the week is over (src/commentboard.js); until then a driver sees their own
    if(mine&&b.commentsAt&&Date.now()<b.commentsAt){var on='tt:'+b.week+'/'+b.slot;
      api('/api/comments/mine?on='+encodeURIComponent(on)).then(function(j){var t=j&&j.comments&&j.comments[on];if(!t||!mine.isConnected)return;
        var cm=el('div','cmt','“'+t+'”');cm.appendChild(el('span','only',' · '+${tq('visible only to you until the week is over')}));mine.appendChild(cm)},function(){})}
    if(b.prizes)tw.appendChild(el('p','note',b.settled?F(${tq('Paid out {0}.')},when(b.settled)):F(${tq('Prizes based on the current pot, paid at the end of the week (top {0} of {1}).')},paid,b.entries.length)))}
  function enter(s,b){if(!sure(b,F(${tq('Enter TT{0} ({1}) for {2} credits?')},s.slot,s.menuName||s.stageName,s.fee)))return;
    b.disabled=true;api('/api/tt/enter',{slot:s.slot}).then(function(){msg('m',F(${tq("You are in TT{0}. Drive it from the app's TIME TRIAL tab.")},s.slot),true);load()},
      function(e){b.disabled=false;msg('m',e.message)})}
  // the live maps: both stages in one request, every LIVE_BUSY s while someone is on one, every LIVE_IDLE s otherwise,
  // this week only and nothing while the tab is hidden; the cars played back between the apps' updates (drawLive)
  var liveN=0,anyLive=false,liveBusy=false,LIVE_BUSY=8,LIVE_IDLE=15;
  function pollLive(force){if(!T||!T.on||(T.private?Date.now()>=T.endsAt:T.week!==T.current)||document.hidden||liveBusy)return;
    if(force!==true&&liveN++%(anyLive?LIVE_BUSY:LIVE_IDLE))return;
    liveBusy=true;
    api('/api/tt/live?week='+T.week+'&slot=all').then(function(d){var all=d.drivers||[];anyLive=all.length>0;
      Object.keys(maps).forEach(function(slot){var x=maps[slot],mine=all.filter(function(y){return String(y.slot)===slot}),
          driving=mine.filter(function(y){return y.state==='live'}).length;
        drawLive(x,{drivers:mine},d.now);x.on.innerHTML='';
        if(driving)add(x.on,FN(P(${tqp('{1} driver on the stage now', '{1} drivers on the stage now')},driving,'{1}'),'',el('b',null,'● '+driving)))})},
      function(){}).then(function(){liveBusy=false})}
  setInterval(pollLive,1000);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)pollLive(true)});
  account().then(load,load);
  `, env);
}
