// The drivers' pages: /d/<steamId> (a driver: rating, results, career, leagues, cups; their own name, picture and team
// when it is theirs), /ranking (the world ranking), /teams (all teams, a new one, joining one) and /t/<id> (a team).
// In the leagues' look (src/leaguepages.js shell); the data from src/drivers.js and rating.js. Every name a driver
// wrote is put in with textContent (el, add), never as HTML.

import { AVATAR, NAME, TEAM } from './drivers.js';
import { shell } from './leaguepages.js';
import { RANK } from './rankpoints.js';
import { RATING } from './rating.js';
import { ACH_PAGE_JS } from './achievements.js';
import { COUNTRIES } from './countries.js';
import { t, tq, tqp } from './i18n.js';

// the flags a driver can pick (src/countries.js), by name; CNAME: a code's name
// country names in the page's language (the browser's own, Intl.DisplayNames), else src/countries.js's English
export const COUNTRY_JS = () => `var COUNTRIES=${JSON.stringify(COUNTRIES.map((c) => [c.code, c.name]))},CNAME={};
(function(){var dn=null;try{dn=new Intl.DisplayNames([LOC],{type:'region'})}catch(e){}
  COUNTRIES.forEach(function(c){var n=null;try{n=dn&&/^[a-z]{2}$/.test(c[0])?dn.of(c[0].toUpperCase()):null}catch(e){}if(n&&n!==c[0].toUpperCase())c[1]=n;CNAME[c[0]]=c[1]});
  if(LANG!=='en')COUNTRIES.sort(function(a,b){return a[1].localeCompare(b[1],LOC)})})();`;

const CSS = `<style>
.dhead{display:flex;align-items:center;gap:22px;margin-top:14px}
.dhead h1{margin-top:0}
.bigav{width:96px;height:96px;border-radius:50%;object-fit:cover;flex:none;background:var(--panel);border:2px solid var(--line2)}
.bigav[hidden]{display:none}
.sub{display:flex;flex-wrap:wrap;align-items:center;gap:6px 16px;margin-top:10px;color:var(--fg2);font-size:14px}
.sub a{text-decoration:none}.sub a:hover{text-decoration:underline}
.tagl{font:700 18px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;margin-right:8px}
.tmprev{margin-top:12px;padding:12px 14px;border:1px solid var(--line2);background:#0E0E10}
.pvline{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px;margin-top:8px;font:700 24px/1.1 'Barlow Condensed',sans-serif}
.pvline.sm{font:500 15px/1.3 Barlow,sans-serif}
.tagb{font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;margin-right:6px}
.lic{display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding:16px 18px;border:1px solid var(--line2);background:#0E0E10}
.lic .lk{font:700 12px/1 Barlow,sans-serif;letter-spacing:.2em;color:var(--fg3)}
.lic .ln{font:700 34px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em;margin-top:4px}
.lic .ln.gold{color:#FFD60A}.lic .ln.none{color:var(--fg3)}
.lic .lp{color:var(--fg2);font-size:14px}
.lic .lt{display:inline-flex;align-items:center;justify-content:center;width:46px;height:46px;font:700 24px/1 'Barlow Condensed',sans-serif;background:#EDEDEF;color:#0A0A0B}
.lic .lt.gold{background:#FFD60A}
.statgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));border-top:1px solid var(--line);border-left:1px solid var(--line)}
.statgrid div{padding:14px 16px;border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.statgrid b{display:block;font:700 26px/1.1 'Barlow Condensed',sans-serif;margin-top:6px;overflow-wrap:anywhere}
.statgrid small{display:block;color:var(--fg3);font-size:12px;margin-top:2px}
.chart{width:100%;height:auto;aspect-ratio:9/2;min-height:150px;display:block;border:1px solid var(--line);background:var(--panel)}
.chart .ln{fill:none;stroke:var(--acc);stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.chart .ar{fill:rgba(227,6,19,.10)}
.chart .gd{stroke:var(--line);stroke-width:1}
.chart .st{stroke:var(--fg3);stroke-width:1;stroke-dasharray:4 4}
.chart .pt{fill:var(--panel);stroke:var(--fg2);stroke-width:2;cursor:default}
.chart .pt.up{stroke:var(--good)}.chart .pt.down{stroke:var(--bad)}
.chart .pt:hover{fill:var(--fg)}
.chart .pk{fill:none;stroke:#FFD60A;stroke-width:1.5}
.chart .pkt{fill:#FFD60A}
.chart text{fill:var(--fg3);font:600 12px Barlow,sans-serif}
.legend{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;margin-top:8px;color:var(--fg3);font-size:12px}
.legend .sw{display:inline-block;width:14px;height:0;margin-right:5px;vertical-align:3px;border-top:2px solid var(--acc)}
.legend .sw.st{border-top:1px dashed var(--fg3)}
.legend .sw.up,.legend .sw.down{width:9px;height:9px;border:2px solid var(--good);border-radius:50%;vertical-align:-1px}
.legend .sw.down{border-color:var(--bad)}
.achn{font:600 15px/1 Barlow,sans-serif;color:var(--fg3);letter-spacing:0;text-transform:none;margin-left:8px}
.achgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:8px}
.ach{display:flex;gap:12px;align-items:center;padding:10px 12px;border:1px solid var(--line);background:var(--panel)}
.ach .ic{flex:none;width:56px;height:56px}.ach .ic svg{display:block}
.ach .tx{min-width:0;display:flex;flex-direction:column;gap:2px}
.ach b{font:700 17px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.02em}
.ach .d{font-size:12.5px;color:var(--fg2);line-height:1.3}
.ach .w{font-size:11.5px;color:var(--fg3)}
.ach:not(.on){opacity:.75}.ach:not(.on) b{color:var(--fg2)}
td.up{color:var(--good)}td.down{color:var(--bad)}
.editcard{margin-top:28px}
/* my own page: a card for each thing, across the page (the user, 17 Dec 2026): the email first, twice as wide */
.egrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:22px}
.egrid .card{display:flex;flex-direction:column;align-items:flex-start;gap:12px;padding:20px}
.egrid .card.wide{grid-column:span 2}
.egrid h3,.egrid .note{margin:0}
.egrid .row{gap:10px}
.egrid input[type=text],.egrid input[type=email],.egrid select{width:100%;box-sizing:border-box}
.egrid .msg{margin:0}.egrid .msg:empty{display:none}
.egrid form.row{width:100%}.egrid form.row input{flex:1 1 220px;width:auto}
.avset .none{display:flex;align-items:center;justify-content:center;width:72px;height:72px;border-radius:50%;background:var(--acc);font:700 26px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em}
.egrid .addr{font-size:20px;overflow-wrap:anywhere}
@media(max-width:980px){.egrid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:640px){.egrid{grid-template-columns:minmax(0,1fr);gap:12px}.egrid .card.wide{grid-column:auto}}
@media(min-width:981px){.calgrid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 40px}.calgrid .callist{margin-top:14px}}
.avset{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:6px}
.avset img{width:72px;height:72px;border-radius:50%;object-fit:cover;border:1px solid var(--line2);background:#0E0E10}
.colors{display:flex;gap:6px;flex-wrap:wrap}
.colors label{margin:0}
.colors input{position:absolute;opacity:0}
.colors span{display:block;width:30px;height:30px;border:2px solid var(--line2);cursor:pointer}
.colors input:checked+span{border-color:var(--fg)}
.pager{display:flex;gap:10px;align-items:center;margin-top:14px;color:var(--fg2);font-size:14px}
tr.me td{background:#1A0B0C}
td.drv a{text-decoration:none}td.drv a:hover{text-decoration:underline}
.av{width:22px;height:22px;border-radius:50%;object-fit:cover;vertical-align:-6px;margin-right:8px}
nav.dtabs{display:flex;gap:2px;margin:26px 0 0;border-bottom:1px solid var(--line2);overflow-x:auto;scrollbar-width:none}
nav.dtabs::-webkit-scrollbar{display:none}
nav.dtabs button{flex:none;background:none;border:0;border-bottom:2px solid transparent;margin-bottom:-1px;color:var(--fg2);
  font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:13px 16px;cursor:pointer;white-space:nowrap}
nav.dtabs button:hover{color:var(--fg)}nav.dtabs button.on{color:var(--fg);border-bottom-color:var(--acc)}
/* a phone (the user, 14 Dec 2026: how the tabs look on a phone): a visitor's four fit; more (my own page) scroll sideways,
   faded at the edge that has more */
@media(max-width:560px){nav.dtabs button{font-size:13.5px;letter-spacing:.07em;padding:12px 9px}}
nav.dtabs.mr{-webkit-mask-image:linear-gradient(90deg,#000 80%,transparent);mask-image:linear-gradient(90deg,#000 80%,transparent)}
nav.dtabs.ml{-webkit-mask-image:linear-gradient(90deg,transparent,#000 20%);mask-image:linear-gradient(90deg,transparent,#000 20%)}
nav.dtabs.ml.mr{-webkit-mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent);mask-image:linear-gradient(90deg,transparent,#000 15%,#000 85%,transparent)}
section.dtab>h2:first-child{margin-top:26px}section.dtab .editcard:first-child{margin-top:22px}
.calbtns{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:14px}.calbtns.more{margin-top:8px}
.calbtns .lbl{font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--fg2);margin-right:4px}
.callist{margin-top:14px;border-top:1px solid var(--line)}
.callist .item .t{font-size:18px;text-transform:none}
.callist .badge.now{color:var(--good);border-color:var(--good)}
.callist .s .badge{margin-right:6px;vertical-align:1px}
.calhow{margin:14px 0 0;padding-left:18px;color:var(--fg2);font-size:13.5px;line-height:1.5;max-width:760px}
@media (max-width:760px){.dhead{gap:14px}.bigav{width:64px;height:64px}}
</style>`;

// helpers of these pages: a driver's name with their flag and team tag, linking their page; a place; a rating change
const DRV_JS = () => `
// a team's tag and name, with their Trackmania $ codes (src/tmtext.js: TM_JS in the shell's script, src/leaguepages.js)
function tag(p,t,cls){if(!t)return p;tmInto(p,t.tagFmt||t.fmt,t.tag||t.text,t.color,cls||'tagb');return p}
function tname(p,t){tmInto(p,t.nameFmt,t.name,null,'tname');return p}
// a team's name, tag and colour in a form, the $ codes explained, a live preview
function teamFields(box,t,colors){var g=el('div','twocol');box.appendChild(g);
  var nl=el('label');add(nl,el('span',null,${tq('Name')}));var ni=el('input');ni.type='text';ni.maxLength=${TEAM.fmtMax.name};ni.placeholder=${tq('e.g. $f90Gravel $fffFoxes')};ni.value=t?(t.nameFmt||t.name):'';nl.appendChild(ni);g.appendChild(nl);
  var tl=el('label');add(tl,el('span',null,${tq('Tag (2 to 4 letters or digits)')}));var ti=el('input');ti.type='text';ti.maxLength=${TEAM.fmtMax.tag};ti.placeholder=${tq('e.g. $f00G$fffF$00fX')};ti.value=t?(t.tagFmt||t.tag):'';tl.appendChild(ti);g.appendChild(tl);
  var cl=el('label');add(cl,el('span',null,${tq('Colour')}));var cs=el('div','colors');colors.forEach(function(c,i){var l=el('label'),inp=el('input');inp.type='radio';inp.name='tc';inp.value=c;inp.checked=t?c===t.color:!i;
    var sw=el('span');sw.style.background=c;add(l,inp,sw);cs.appendChild(l)});cl.appendChild(cs);box.appendChild(cl);
  box.appendChild(el('p','note',${tq('Formatting codes: $f00 a colour (3 hex digits), $o bold, $i italic, $w wide, $n narrow, $t capitals, $s shadow, $g the team colour, $z plain.')}));
  var pv=el('div','tmprev');box.appendChild(pv);
  function col(){return (cs.querySelector('input:checked')||{}).value}
  function prev(){pv.innerHTML='';pv.appendChild(el('span','k',${tq('Preview')}));
    // as the server keeps it: a tag without codes in capitals
    var tv=ti.value,tt=/\\$(?!\\$)./.test(tv.replace(/\\$\\$/g,''))?{tagFmt:tv}:{tag:(tv||'TAG').toUpperCase()};tt.color=col();
    var big=el('div','pvline');tag(big,tt,'tagl');tname(big,{name:ni.value||${tq('Team name')},nameFmt:ni.value});
    var small=el('div','pvline sm');tag(small,tt);add(small,ME?ME.name:${tq('Driver')});add(pv,big,small)}
  ni.oninput=prev;ti.oninput=prev;cs.onchange=prev;prev();
  return function(){return {name:ni.value,tag:ti.value,color:col()}}}
function drv(p,x){flag(p,x.country);tag(p,x.team);var a=el('a',null,x.name||${tq('a driver')});a.href='/d/'+x.steamId;p.appendChild(a);return p}
function nth(n){if(LANG!=='en')return F(${tq('{0}.')},n);var s=['th','st','nd','rd'],v=n%100;return n+(s[(v-20)%10]||s[v]||s[0])}
function day(d){return FDATE(d+'T00:00:00Z',{utc:true})}
function delta(v){return v==null?'':(v>0?'+':v<0?'−':'±')+Math.abs(v).toFixed(1)}
var START=${RATING.start},RSTART=${RANK.start};
`;

// ------------------------------------------------------------------ /d/<steamId>
export function driverPage(sid, env, meta = {}) {
  return shell(t('Driver') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick"><a href="/ranking">${t('Drivers')}</a></div>
    <div class="dhead"><img class="bigav" id="av" alt="" hidden><div style="min-width:0"><h1 id="name">…</h1><div class="sub" id="sub"></div></div></div>
    <div class="facts" id="facts"></div>
    <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="m"></div></div>
  <nav class="dtabs" id="dtabs" role="tablist">
    <button type="button" role="tab" data-t="overview" class="on">${t('Overview')}</button>
    <button type="button" role="tab" data-t="results">${t('Results')}</button>
    <button type="button" role="tab" data-t="events">${t('Events')}</button>
    <button type="button" role="tab" data-t="achievements">${t('Achievements')}</button>
    <button type="button" role="tab" data-t="calendar" hidden>${t('Calendar')}</button>
    <button type="button" role="tab" data-t="page" hidden>${t('Your page')}</button></nav>
  <section class="dtab" data-t="overview">
    <h2>${t('Rating')}</h2><div id="rating"></div>
    <h2>${t('Rank')}</h2><div id="rankpts"></div>
    <h2>${t('Licence')}</h2><div class="lic" id="licence"></div>
    <h2>${t('Career')}</h2><div class="statgrid" id="stats"></div></section>
  <section class="dtab" data-t="results" hidden>
    <h2>${t('Recent dailies')}</h2><div class="tablewrap"><table id="recent"></table></div>
    <h2>${t('Ranked')}</h2><div class="tablewrap"><table id="ranked"></table></div>
    <div id="wrsw" hidden><h2>World Rally Series ’27</h2><div id="wrs" style="display:flex;flex-wrap:wrap;gap:8px"></div></div></section>
  <section class="dtab" data-t="events" hidden>
    <h2>${t('Championships')}</h2><div id="leagues"></div>
    <h2>${t('Cups')}</h2><div id="cups"></div></section>
  <section class="dtab" data-t="achievements" hidden>
    <h2 id="achievements">${t('Achievements')} <span class="achn" id="achn"></span></h2><div class="achgrid" id="ach"></div></section>
  <section class="dtab" data-t="calendar" hidden><div id="cal"></div></section>
  <section class="dtab" data-t="page" hidden><div id="edit"></div></section>`, `${DRV_JS()}${COUNTRY_JS()}
  var SID=${JSON.stringify(sid)},D=null;
  // ---- the page in tabs (the user, 14 Dec 2026: "the website feels a bit too long"): the tab in the address (#results...),
  // so a link opens it; the old links' #calendar and #achievements too; Calendar and Your page on my own page only
  function showTab(k,keep){var bs=[].slice.call(document.querySelectorAll('#dtabs button'));
    if(!bs.some(function(b){return b.dataset.t===k&&!b.hidden}))k='overview';
    bs.forEach(function(b){var on=b.dataset.t===k;b.className=on?'on':'';b.setAttribute('aria-selected',on?'true':'false')});
    [].forEach.call(document.querySelectorAll('section.dtab'),function(s){s.hidden=s.dataset.t!==k});
    var on=bs.filter(function(b){return b.dataset.t===k})[0],n=$('dtabs');
    if(on&&n.scrollWidth>n.clientWidth)n.scrollLeft=Math.max(0,on.offsetLeft-n.offsetLeft-(n.clientWidth-on.offsetWidth)/2);
    edges();
    if(keep)history.replaceState(null,'',location.pathname+location.search+(k==='overview'?'':'#'+k))}
  // (the faded edges: where the row has more to scroll to)
  function edges(){var n=$('dtabs');n.classList.toggle('ml',n.scrollLeft>2);n.classList.toggle('mr',n.scrollLeft+n.clientWidth<n.scrollWidth-2)}
  $('dtabs').addEventListener('scroll',edges,{passive:true});window.addEventListener('resize',edges);
  [].forEach.call(document.querySelectorAll('#dtabs button'),function(b){b.onclick=function(){showTab(b.dataset.t,true)}});
  window.addEventListener('hashchange',function(){showTab(location.hash.slice(1))});
  function fact(k){var d=el('div'),b=el('b');for(var i=1;i<arguments.length;i++)add(b,arguments[i]);add(d,el('span','k',k),b);$('facts').appendChild(d)}
  ${ACH_PAGE_JS()}
  function load(){return api('/api/drivers/'+SID).then(render,function(e){$('name').textContent=e.status===404?${tq('No such driver')}:${tq('Driver')};msg('m',e.message)})}
  function render(d){D=d;document.title=d.name+' · ACR Daily';var n=$('name');n.textContent=d.name;
    // the colour from the shop; a gradient across the name only (inline-block: the heading's whole width would show
    // little but its first colour)
    if(d.look&&d.look.grad){n.style.display='inline-block';n.style.backgroundImage='linear-gradient(90deg,'+d.look.grad.join(',')+')';
      n.style.webkitBackgroundClip='text';n.style.backgroundClip='text';n.style.color='transparent'}
    else if(d.look&&d.look.color)n.style.color=d.look.color;
    if(d.avatar){$('av').src=d.avatar;$('av').hidden=false}else $('av').hidden=true;
    var s=$('sub');s.innerHTML='';
    if(!d.me){var sb=el('span');sb.appendChild(starBtn(d.steamId));add(sb,${tq('Star')});s.appendChild(sb)}   // (src/stars.js, issue #115)
    if(d.team){var ta=el('a');ta.href='/t/'+d.team.id;tag(ta,d.team,'tagl');tname(ta,d.team);s.appendChild(ta)}
    var c=el('span');flag(c,d.country);if(d.country)add(c,CNAME[d.country]||d.country.toUpperCase());s.appendChild(c);
    if(d.look&&d.look.badge)s.appendChild(el('span',null,d.look.badge));
    if(d.organizer)s.appendChild(el('span','badge org',${tq('Community organizer')}));   // (runs championships: the admin's rank)
    if(d.steamName)s.appendChild(el('span',null,F(${tq('Steam: {0}')},d.steamName)));
    s.appendChild(el('span',null,F(${tq('Driving since {0}')},FDATE(d.since,{year:true}))));
    $('facts').innerHTML='';var r=d.rating,st=d.stats;
    if(r){fact(${tq('Rating')},String(r.rating));fact(${tq('World rank')},F(${tq('#{0} of {1}')},r.rank,r.of));fact(${tq('Peak')},String(r.peak))}
    if(d.rankRating)fact(${tq('Rank')},d.rankRating.rating+' · #'+d.rankRating.rank);
    fact(${tq('Dailies')},String(st.dailies));fact(${tq('Wins')},String(st.wins));fact(${tq('Podiums')},String(st.podiums));
    fact(${tq('1V1s')},st.oneVone.won+' – '+st.oneVone.lost+(st.oneVone.drawn?' – '+st.oneVone.drawn:''));
    var a=$('acts');a.innerHTML='';
    if(!d.me&&d.signedIn){var mg=el('a','btn ghost',${tq('Message')});mg.href='/inbox?with='+d.steamId;
      var ch=el('a','btn',${tq('Challenge to a 1V1')});ch.href='/1v1?to='+d.steamId+'&name='+encodeURIComponent(d.name);add(a,mg,ch)}
    if(/^7656119/.test(d.steamId)){var sp=el('a','btn ghost small',${tq('Steam profile')});sp.href='https://steamcommunity.com/profiles/'+d.steamId;sp.target='_blank';sp.rel='noopener';a.appendChild(sp)}
    else if(d.me){var ls=el('a','btn',${tq('Link Steam')});ls.href='/auth/link/steam';ls.title=${tq('Your results are kept.')};
      var da=el('button','btn ghost small',${tq('Delete my account')});da.type='button';
      da.onclick=function(){if(sure(this,${tq('Delete your account? Your email address, name, picture and messages will be permanently deleted. Your results remain without your name.')}))
        api('/auth/email/delete',{sure:true}).then(function(){location.href='/'},function(e){alert(e.message)})};add(a,ls,da)}
    twitch(d,a,s);
    [].forEach.call(document.querySelectorAll('#dtabs button[data-t="calendar"],#dtabs button[data-t="page"]'),function(b){b.hidden=!d.me});
    if(d.me){edit(d);calendar()}rating(d);rankPts(d);licence(d);achievements(d);stats(d);recent(d);ranked(d);wrsT(d);leagues(d);cups(d);
    showTab(location.hash.slice(1))}

  // ---- their licence (CAREER > LICENCES, src/licences.js licenceOf): the highest earned, how far into the next
  function licence(d){var b=$('licence'),L=d.licence;b.innerHTML='';if(!L){b.hidden=true;return}b.hidden=false;
    var t=el('span','lt'+(L.gold?' gold':''),L.id?L.id.charAt(0).toUpperCase():'–'),w=el('div');
    add(w,el('div','lk',${tq('RALLY LICENCE')}),el('div','ln'+(L.gold?' gold':'')+(L.id?'':' none'),L.id?(L.name+(L.gold?' · '+${tq('GOLD')}:'')).toUpperCase():${tq('NONE YET')}));
    var p=el('div','lp');
    if(L.next)add(p,F(${tq('Next: {0}, {1} of {2} tests with a medal')},L.next.name,L.next.medalled||0,L.next.total||0));
    else if(L.id)add(p,${tq('Every licence earned.')});
    var g=el('a','btn ghost small',${tq('Licences')});g.href='/licences';
    add(b,t,w,el('span',null,''),p,g);w.style.marginRight='8px'}

  // ---- Twitch (src/twitchsubs.js): their channel, a subscriber's mark, and on my own page LINK / UNLINK
  var TW={linked:${tq('Twitch linked.')},taken:${tq('That Twitch account is linked to another driver.')},cancelled:${tq('Twitch sign-in cancelled. No account was linked.')}};
  function twitch(d,a,s){var tw=d.twitch;
    if(tw&&tw.sub)s.appendChild(el('span','badge tw',${tq('Twitch subscriber')}));
    if(tw){var tc=el('a','btn ghost small',F(${tq('Twitch: {0}')},tw.name));tc.href=tw.url;tc.target='_blank';tc.rel='noopener';a.appendChild(tc)}
    if(!d.me||!d.twitchOn)return;
    if(!tw){var ln=el('a','btn small twitch',${tq('Link Twitch')});ln.id='twitch';ln.href='/auth/twitch/link';
      ln.title=${tq('Subscribers to ACR Daily on Twitch receive a badge next to their name, access to Twitch items in the shop and an achievement. Your Twitch name is shown on this page.')};a.appendChild(ln)}
    else{var ul=el('button','btn ghost small',${tq('Unlink Twitch')});ul.onclick=function(){
      ul.disabled=true;api('/api/me/twitch/unlink',{}).then(load,function(e){ul.disabled=false;msg('m',e.message)})};a.appendChild(ul)}
    var q=/[?&]twitch=(linked|taken|cancelled)/.exec(location.search);if(q){msg('m',TW[q[1]],q[1]==='linked');history.replaceState(null,'',location.pathname)}}

  // ---- achievements, as Steam shows them: the unlocked ones first (newest first), each its tile, name, what it takes,
  // when, and how many drivers have it; the rest greyed with a lock
  function achievements(d){var box=$('ach');box.innerHTML='';var got={},n=0;(d.achievements||[]).forEach(function(a){got[a.id]=a;if(a.at)n++});
    $('achn').textContent=F(${tq('{0} of {1}')},n,ACH.length);
    var list=ACH.slice().sort(function(x,y){var a=got[x.id]||{},b=got[y.id]||{};return (b.at||0)-(a.at||0)});
    list.forEach(function(a){var g=got[a.id]||{},on=!!g.at,c=el('div','ach'+(on?' on':''));c.title=a.name+': '+a.desc;
      var ic=el('div','ic');ic.innerHTML=achievementIcon(a,on,56);c.appendChild(ic);
      var t=el('div','tx');add(t,el('b',null,a.name),el('span','d',a.desc));
      add(t,el('span','w',(on?F(${tq('Unlocked {0}')},day(new Date(g.at).toISOString().slice(0,10)))+' · ':'')+F(${tq('{0}% of drivers')},g.rarity||0)));c.appendChild(t);box.appendChild(c)})}

  // ---- the rating over time (the last 60 changes): a line with a dot a race (pointed at or tapped: what, when, the
  // change), the start value and the peak marked, the first and last dates under it
  function race(h){if(h.name)return h.name+' · '+day(new Date(h.at).toISOString().slice(0,10));var m=/^daily:(\\d{4}-\\d{2}-\\d{2})\\/(\\d)$/.exec(h.ref||'');return m?F(${tq('Daily SS{0}')},m[2])+' · '+day(m[1]):/^cup:/.test(h.ref||'')?${tq('Cup match')}+' · '+day(new Date(h.at).toISOString().slice(0,10)):${tq('Race')}}
  function rating(d){var box=$('rating');box.innerHTML='';
    if(!d.ratingOn){box.appendChild(el('p','note',F(${tq('The rating starts soon. Everyone starts at {0}.')},START)));return}
    if(!d.rating){box.appendChild(el('p','note',F(${tq('Not rated yet. Drive a daily to get a rating. Everyone starts at {0}.')},START)));return}
    chart(box,d.history,START,${tq('Rating history')},${tq('Rating after each race')});
    var rl=el('a',null,${tq('world ranking')});rl.href='/ranking';
    box.appendChild(add(el('p','note'),FN(P(${tqp('{0} rated race. Only the two dailies count; a DNF counts as last. See the {1}.', '{0} rated races. Only the two dailies count; a DNF counts as last. See the {1}.')},d.rating.races,'{1}'),'',rl)))}
  // ---- RANK (src/rankpoints.js): the ranked and World Rally Series sessions' own number, its graph as the rating's
  function rankPts(d){var box=$('rankpts');box.innerHTML='';
    if(!d.rankOn){box.appendChild(el('p','note',F(${tq('Rank starts soon. Everyone starts at {0}.')},RSTART)));return}
    if(!d.rankRating){box.appendChild(el('p','note',${tq('No rank yet. Drive a ranked or World Rally Series session with {0} or more signed up. Everyone starts at {1}.', RANK.min, RANK.start)}));return}
    chart(box,d.rankHistory,RSTART,${tq('Rank history')},${tq('Rank after each session')});
    var rl=el('a',null,${tq('world ranking')});rl.href='/ranking?tab=rank';
    box.appendChild(add(el('p','note'),FN(P(${tqp('{0} session counted. A DNF or not starting counts as last. See the {1}.', '{0} sessions counted. A DNF or not starting counts as last. See the {1}.')},d.rankRating.races,'{1}'),'',rl)))}
  function chart(box,hs,START,title,legend){var first=hs.length?Math.round(hs[0].rating-hs[0].delta):START;
    var pts=[first].concat(hs.map(function(h){return h.rating}));
    var W=900,H=200,pl=44,pr=14,pt=16,pb=26,lo=Math.min.apply(null,pts.concat([START])),hi=Math.max.apply(null,pts.concat([START]));
    var pad=Math.max(10,(hi-lo)*.12);lo=Math.floor((lo-pad)/10)*10;hi=Math.ceil((hi+pad)/10)*10;
    var NS='http://www.w3.org/2000/svg';function sv(tag,attrs,text){var e=document.createElementNS(NS,tag);for(var k in attrs)e.setAttribute(k,attrs[k]);if(text!=null)e.textContent=text;return e}
    var svg=sv('svg',{viewBox:'0 0 '+W+' '+H,'class':'chart',role:'img','aria-label':title});
    function y(v){return pt+(hi-v)/(hi-lo)*(H-pt-pb)}function x(i){return pts.length<2?(pl+W-pr)/2:pl+i*(W-pl-pr)/(pts.length-1)}
    // the scale: four lines, the start value dashed
    for(var k=0;k<=3;k++){var v=Math.round(lo+(hi-lo)*k/3);svg.appendChild(sv('line',{'class':'gd',x1:pl,x2:W-pr,y1:y(v),y2:y(v)}));svg.appendChild(sv('text',{x:pl-6,y:y(v)+4,'text-anchor':'end'},String(v)))}
    svg.appendChild(sv('line',{'class':'st',x1:pl,x2:W-pr,y1:y(START),y2:y(START)}));
    var line=pts.map(function(v,i){return x(i).toFixed(1)+','+y(v).toFixed(1)}).join(' ');
    svg.appendChild(sv('polygon',{'class':'ar',points:x(0).toFixed(1)+','+(H-pb)+' '+line+' '+x(pts.length-1).toFixed(1)+','+(H-pb)}));
    svg.appendChild(sv('polyline',{'class':'ln',points:line}));
    // the peak
    var pk=pts.indexOf(Math.max.apply(null,pts));if(pk>0){svg.appendChild(sv('circle',{'class':'pk',cx:x(pk),cy:y(pts[pk]),r:6}));
      svg.appendChild(sv('text',{'class':'pkt',x:Math.min(Math.max(x(pk),pl+30),W-pr-30),y:y(pts[pk])-11,'text-anchor':'middle'},F(${tq('Peak {0}')},pts[pk])))}
    // a dot a race, its tooltip: what, when, the change and the rating after it
    hs.forEach(function(h,i){var c=sv('circle',{'class':'pt '+(h.delta>0?'up':h.delta<0?'down':''),cx:x(i+1),cy:y(h.rating),r:hs.length>40?3:4});
      c.appendChild(sv('title',null,race(h)+': '+delta(h.delta)+' → '+h.rating));svg.appendChild(c)});
    // the dates: the first race and the last
    if(hs.length){svg.appendChild(sv('text',{x:x(1),y:H-8,'text-anchor':hs.length>1?'start':'middle'},day(new Date(hs[0].at).toISOString().slice(0,10))));
      if(hs.length>1)svg.appendChild(sv('text',{x:x(pts.length-1),y:H-8,'text-anchor':'end'},day(new Date(hs[hs.length-1].at).toISOString().slice(0,10))))}
    box.appendChild(svg);
    var lg=el('div','legend');add(lg,el('span','sw ln'),legend+' ',el('span','sw st'),F(${tq('The start ({0})')},START)+' ',el('span','sw up'),${tq('Up')}+' ',el('span','sw down'),${tq('Down')});box.appendChild(lg)}

  function stats(d){var st=d.stats,g=$('stats');g.innerHTML='';
    function cell(k,v,small){var c=el('div');add(c,el('span','k',k),el('b',null,v));if(small)c.appendChild(el('small',null,small));g.appendChild(c)}
    cell(${tq('Dailies driven')},String(st.dailies),F(${tq('{0} finished')},st.finishes));
    cell(${tq('Best place')},st.best?nth(st.best):'–',st.wins?P(${tqp('{0} win', '{0} wins')},st.wins):'');
    cell(${tq('Distance')},st.km.toLocaleString(LOC)+' km',${tq('finished runs, practice too')});
    cell(${tq('Runs')},String(st.runs),${tq('every run, practice too')});
    cell(${tq('Favourite car')},st.cars.length?st.cars[0].car:'–',st.cars.length?P(${tqp('{0} run', '{0} runs')},st.cars[0].runs):'');
    cell(${tq('Favourite rally')},TD(st.rally)||'–','');
    cell(${tq('1V1s')},F(${tq('{0} won')},st.oneVone.won),F(${tq('{0} lost')},st.oneVone.lost)+(st.oneVone.drawn?', '+F(${tq('{0} no contest')},st.oneVone.drawn):''))}

  // (from ten drivers on: "top 33 %" of three says nothing, #265)
  function top(p,n){return n>=10&&p?el('small','muted',' · '+F(${tq('top {0} %')},Math.ceil(100*p/n))):null}
  function recent(d){var t=$('recent');t.innerHTML='';var h=el('tr');
    [${tq('Day')},'',${tq('Stage')},${tq('Car')},${tq('Place')},${tq('Time')},d.ratingOn?${tq('Rating')}:''].forEach(function(x,i){h.appendChild(el('th',i>=4?'r':null,x))});t.appendChild(h);
    if(!d.recent.length){var tr=el('tr'),td=el('td','empty',${tq('No dailies yet.')});td.colSpan=7;tr.appendChild(td);t.appendChild(tr);return}
    d.recent.forEach(function(r){var tr=el('tr',r.place===1?'p1':'');
      var dl=el('a',null,day(r.date));dl.href='/?date='+r.date;add(tr,add(el('td'),dl),el('td','muted','SS'+r.slot),el('td',null,r.stage||''),el('td','muted',r.car||''));
      tr.appendChild(el('td','r'+(r.place===1?' tot':''),r.place?nth(r.place)+' / '+r.field:${tq('DNF')}));
      var tp=top(r.place,r.field);if(tp)tr.lastChild.appendChild(tp);
      var tt=el('td','r t');if(r.totalMs!=null&&r.runId){var ta=el('a',null,ms(r.totalMs));ta.href='/run/'+r.runId;tt.appendChild(ta)}tr.appendChild(tt);
      tr.appendChild(el('td','r '+(r.delta>0?'up':r.delta<0?'down':'muted'),delta(r.delta)));t.appendChild(tr)})}

  // ---- the ranked rallies they drove (the last 15): when, the series, the rally, where they came, their time; each to
  // its results (/e/<id>)
  // ---- their World Rally Series trophies (src/wrsapi.js driverWrs): each round on the podium, each season's top three
  function wrsT(d){var L=d.wrs||[],w=$('wrsw'),b=$('wrs');if(!w||!b)return;b.innerHTML='';w.hidden=!L.length;
    L.forEach(function(x){var a=document.createElement('a');a.href=x.page;a.style.cssText='display:inline-flex;gap:8px;align-items:center;padding:8px 12px;border:1px solid var(--line);border-left:3px solid '+(x.place===1?'#F5C542':x.place===2?'#D7DCE3':'#CD7F32')+';background:var(--panel);text-decoration:none;color:inherit';
      a.textContent=(x.round?['🏆','🥈','🥉'][x.place-1]+' ':(x.place===1?'👑 ':'🏅 '))+x.name+(x.round?'':' · '+(x.place===1?'Champion':'P'+x.place));b.appendChild(a)})}
  function ranked(d){var t=$('ranked');t.innerHTML='';var h=el('tr'),L=d.ranked||[];
    [${tq('Day')},${tq('Series')},${tq('Rally')},${tq('Place')},${tq('Time')},d.rankOn?${tq('Rank')}:''].forEach(function(x,i){h.appendChild(el('th',i>=3?'r':null,x))});t.appendChild(h);
    if(!L.length){var tr=el('tr'),td=el('td','empty',${tq('No ranked rallies yet.')});td.colSpan=6;tr.appendChild(td);t.appendChild(tr);return}
    L.forEach(function(r){var tr=el('tr',r.rank===1?'p1':'');
      var dl=el('a',null,FDATE(r.starts)+' '+new Date(r.starts).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'}));dl.href='/e/'+r.eventId;
      add(tr,add(el('td'),dl),el('td',null,r.seriesName||r.series),el('td','muted',TD(r.rally)||''));
      tr.appendChild(el('td','r'+(r.rank===1?' tot':''),r.rank?nth(r.rank)+' / '+r.drivers:${tq('DNF')}));
      var tp=top(r.rank,r.drivers);if(tp)tr.lastChild.appendChild(tp);
      tr.appendChild(el('td','r t',r.totalMs!=null&&r.rank?ms(r.totalMs):''));
      tr.appendChild(el('td','r '+(r.rankDelta>0?'up':r.rankDelta<0?'down':'muted'),delta(r.rankDelta)));t.appendChild(tr)})}

  var ROLES={owner:${tq('owner')},admin:${tq('admin')},member:${tq('member')}};
  function leagues(d){var b=$('leagues');b.innerHTML='';
    if(!d.leagues.length){if(d.me){var l=el('a',null,${tq('rallies page')});l.href='/rallies';b.appendChild(add(el('div','empty'),FN(${tq('No championships yet. Find one on the {0}.')},l)))}
      else b.appendChild(el('div','empty',${tq('No championships to show.')}));return}
    d.leagues.forEach(function(l){var a=el('a','item');a.href='/l/'+l.id;var g=el('div','grow');add(g,el('div','t',l.name));
      var r=el('div','r');var lf=l.closes?left(l.closes):'';if(lf)add(r,el('span','badge left',F(${tq('{0} left')},lf)),' ');if(l.role!=='member')r.appendChild(el('span','badge '+l.role,ROLES[l.role]||l.role));if(!l.public)add(r,' ',el('span','badge private',${tq('private')}));add(a,g,r);b.appendChild(a)})}

  function cups(d){var b=$('cups');b.innerHTML='';
    if(!d.cups.length){b.appendChild(el('div','empty',${tq('No cups yet.')}));return}
    d.cups.forEach(function(c){var a=el('a','item');a.href='/cup/'+c.id;var g=el('div','grow');add(g,el('div','t',c.name),el('div','s',P(${tqp('{0} driver', '{0} drivers')},c.drivers)+' · '+FDATE(c.starts)));
      add(a,g,el('div','r',c.place?nth(c.place):c.status==='running'?${tq('under way')}:c.status==='open'?${tq('entered')}:''));b.appendChild(a)})}

  // ---- my own page: my name, my picture, my team
  function edit(d){var box=$('edit');box.innerHTML='';var me=d.me,grid=el('div','egrid'),card,em=el('div','msg');em.id='em';box.appendChild(grid);
    function sec(title,wide){card=el('div','card'+(wide?' wide':''));if(title)card.appendChild(el('h3',null,title));grid.appendChild(card);return card}
    // (what came of a click is said in the card it was made in)
    ['click','submit','change'].forEach(function(k){grid.addEventListener(k,function(ev){var c=ev.target.closest&&ev.target.closest('.card');if(c&&em.parentNode!==c){em.textContent='';c.appendChild(em)}},true)});
    sec(null,true).appendChild(em);var first=el('div');first.style.display='contents';card.insertBefore(first,em);
    if(/^7656119/.test(d.steamId))mailbox(first);
    else{var lk=el('a','btn small',${tq('Link Steam')});lk.href='/auth/link/steam';add(first,el('h3',null,${tq('Link Steam')}),lk,el('p','note',${tq('Your results are kept.')}))}
    sec(${tq('Your name on ACR Daily')});var ni=el('input');ni.type='text';ni.maxLength=${NAME.max};ni.value=me.customName||'';ni.setAttribute('aria-label',${tq('Your name on ACR Daily')});if(me.steamName)ni.placeholder=F(${tq('{0} (your Steam name)')},me.steamName);card.appendChild(ni);
    var nb=el('div','row');card.appendChild(nb);var sv=el('button','btn small',${tq('Save the name')});var rs=el('button','btn ghost small',${tq('Use my Steam name')});add(nb,sv,me.customName?rs:null);
    var soon=me.nextNameChange&&me.nextNameChange>Date.now();
    card.appendChild(el('p','note',F(${tq('{0} to {1} characters, not taken by anyone else.')},${NAME.min},${NAME.max})+' '+(soon?F(${tq('One change a week (next: {0}).')},FDATE(me.nextNameChange)):${tq('One change a week.')})));
    if(soon){sv.disabled=true;rs.disabled=true}
    sv.onclick=function(){if(!ni.value.trim()&&!me.customName){msg('em',${tq('Please enter a name.')});return}sv.disabled=true;api('/api/me/name',{name:ni.value}).then(function(){msg('em',${tq('Saved.')},true);load();account()},function(e){sv.disabled=false;msg('em',e.message)})};
    rs.onclick=function(){if(!sure(this,${tq('Use your Steam name again? This counts as your name change for this week.')}))return;rs.disabled=true;api('/api/me/name',{name:null}).then(function(){load();account()},function(e){rs.disabled=false;msg('em',e.message)})};
    sec(${tq('Your picture')});var av=el('div','avset');card.appendChild(av);if(d.avatar){var img=el('img');img.alt='';img.src=d.avatar;av.appendChild(img)}else av.appendChild(el('span','none',d.name.slice(0,2).toUpperCase()));
    var fb=el('span','btn ghost small filebtn',${tq('Upload a picture')});var fi=el('input');fi.type='file';fi.accept='image/png,image/jpeg,image/webp';fb.appendChild(fi);av.appendChild(fb);
    if(me.ownAvatar){var sa=el('button','btn ghost small',${tq('Use my Steam picture')});sa.onclick=function(){sa.disabled=true;
      api('/api/me/avatar',{remove:true}).then(function(){load();account()},function(e){sa.disabled=false;msg('em',e.message)})};av.appendChild(sa)}
    card.appendChild(el('p','note',${tq('Any picture, cropped to a square.')}));
    sec(${tq('Your flag')});var fs=el('select');fs.setAttribute('aria-label',${tq('Your flag')});card.appendChild(fs);var fr=el('div','row');card.appendChild(fr);
    var no=el('option',null,${tq('No flag')});no.value='';fs.appendChild(no);
    COUNTRIES.forEach(function(c){var o=el('option',null,c[1]);o.value=c[0];fs.appendChild(o)});fs.value=d.country||'';
    var fv=el('button','btn small',${tq('Save the flag')});fv.disabled=me.countrySet;var fp=el('span');flag(fp,d.country);add(fr,fv,fp);
    fs.onchange=function(){fp.innerHTML='';flag(fp,fs.value);fv.disabled=me.countrySet&&fs.value===(d.country||'')};
    fv.onclick=function(){fv.disabled=true;api('/api/me/country',{country:fs.value||null}).then(function(){msg('em',${tq('Saved.')},true);load()},function(e){fv.disabled=false;msg('em',e.message)})};
    if(!me.countrySet)card.appendChild(el('p','note',d.country?${tq('From your in-game driver profile until you pick one.')}:${tq('No flag selected.')}));
    fi.onchange=function(){var f=fi.files&&fi.files[0];if(!f)return;square(f).then(function(b){
      return fetch('/api/me/avatar',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'image/jpeg'},body:b}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||'error '+r.status);return j})})})
      .then(function(){msg('em',${tq('Your picture has been saved.')},true);load();account()},function(e){msg('em',e.message)});fi.value=''};
    sec(${tq('Your team')});var tm=el('div','row');card.appendChild(tm);
    if(d.team){var tl=el('a');tl.href='/t/'+d.team.id;tag(tl,d.team,'tagl');tname(tl,d.team);tl.style.textDecoration='none';add(tm,tl,d.team.captain?el('span','badge owner',${tq('captain')}):null)}
    else{var ct=el('a','btn ghost small',${tq('Create or join a team')});ct.href='/teams';add(tm,el('span','muted',${tq('No team yet.')}),ct)}
  }
  // ---- an email address on my Steam account, to sign in with too (src/emaillogin.js)
  function mailbox(b){api('/auth/email/mine').then(function(r){if(r.on||r.email)draw(r)},function(){});
    function err(x){return function(e){x.disabled=false;msg('em',e.message)}}
    // (at the top of the page too, whatever the tab, until there is one: it opens the form here)
    function top(r){var t=$('admail');if(t)t.remove();if(!r.on||r.email)return;t=el('button','btn small',${tq('Add an email address')});t.id='admail';t.type='button';
      t.onclick=function(){showTab('page',true);ask(r);b.parentNode.scrollIntoView({block:'center'})};$('acts').insertBefore(t,$('acts').firstChild)}
    function draw(r){top(r);b.innerHTML='';add(b,el('h3',null,${tq('Sign in by email too')}));var row=el('div','row');b.appendChild(row);
      if(r.email){var rm=el('button','btn ghost small',${tq('Remove')}),ch=el('button','btn ghost small',${tq('Another address')});b.insertBefore(el('strong','addr',r.email),row);add(row,r.on?ch:null,rm);
        ch.onclick=function(){ask(r)};
        rm.onclick=function(){if(!sure(this,${tq('Remove your email address? You will then be able to sign in only with Steam.')}))return;rm.disabled=true;
          api('/auth/email/remove',{}).then(function(x){x.on=r.on;draw(x);msg('em',${tq('Removed.')},true)},err(rm))};
        b.appendChild(el('p','note',${tq('You can sign in with this address or with Steam. The address is visible only to you.')}));return}
      var ad=el('button','btn small',${tq('Add an email address')});row.appendChild(ad);ad.onclick=function(){ask(r)};
      b.appendChild(el('p','note',${tq('This allows you to sign in without Steam on any device. The address is visible only to you.')}))}
    function ask(r){b.innerHTML='';add(b,el('h3',null,${tq('Sign in by email too')}));
      var f=el('form','row'),i=el('input'),go=el('button','btn small',${tq('Send me a code')}),no=el('button','btn ghost small',${tq('Cancel')}),n=el('p','note',${tq('Your email address')}),T='';
      i.type='email';i.required=true;i.maxLength=254;i.autocomplete='email';i.setAttribute('aria-label',${tq('Your email address')});no.type='button';no.onclick=function(){msg('em','');draw(r)};add(f,i,go,no);add(b,n,f);i.focus();
      f.onsubmit=function(ev){ev.preventDefault();go.disabled=true;msg('em','');
        if(!T){var a=i.value.trim();api('/auth/email/start',{email:a,add:true}).then(function(x){T=x.ticket;if(x.dev)console.log(x.dev.text);n.textContent=F(${tq('We sent a code to {0}. Enter it here.')},a)+' '+${tq('Delivery can take a minute. Please also check your spam folder.')};
          i.value='';i.type='text';i.inputMode='numeric';i.autocomplete='one-time-code';i.maxLength=7;i.setAttribute('aria-label',n.textContent);go.textContent=${tq('Done')};go.disabled=false;i.focus()},err(go))}
        else api('/auth/email/add',{ticket:T,code:i.value}).then(function(x){x.on=true;draw(x);msg('em',${tq('Email address added. You can now use it to sign in.')},true)},err(go))}}}
  // ---- my calendar (src/calendar.js): every event I'm in, as a calendar Google Calendar, Outlook, Apple Calendar... subscribe
  // to (the user, 14 Dec 2026: "a personal calendar directly synced"); the next ones listed here
  var CALK={league:${tq('Championship')},event:${tq('Rally')},h2h:${tq('1V1')},cup:${tq('Cup match')},th2h:${tq('Team 1V1')},tcup:${tq('Team cup match')},
    live:${tq('Live rally')},custom:${tq('CUSTOM event')},cupround:${tq('Cup round')},tcupround:${tq('Team cup round')}};
  // each kind in its part's colour, as the app's tags (client ingamekit.COLOUR)
  var CALC={league:'#5BA8FF',event:'#FF7AC6',h2h:'#FF9F43',th2h:'#FF9F43',cup:'#FFD60A',tcup:'#FFD60A',cupround:'#FFD60A',tcupround:'#FFD60A',live:'#FF4655',custom:'#30D158'};
  var CALALL=false;
  function calendar(){var box=$('cal');box.innerHTML='';var card=el('div','card editcard');card.id='calendar';box.appendChild(card);
    add(card,el('h3',null,${tq('Your calendar')}),el('p','note',${tq('Add all your events to your calendar: championship rounds, rallies, 1V1s, cups, live rallies and CUSTOM events. After subscribing, new events and time changes are updated automatically.')}));
    // (subscribing first: a calendar that fetches it again by itself; the copy to download below, small)
    var bt=el('div','calbtns'),bm=el('div','calbtns more'),lst=el('div','callist'),how=el('ul','calhow'),cm=el('div','msg'),two=el('div','calgrid');cm.id='cm';
    card.appendChild(add(two,add(el('div'),bt,bm,cm,how),lst));
    var tz='';try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
    api('/api/me/calendar'+(tz?'?tz='+encodeURIComponent(tz):'')).then(function(c){var f=c.feed;
      function b(t,h,cls,own,to){var a=el('a','btn small'+(cls?' '+cls:''),t);a.href=h;if(!own){a.target='_blank';a.rel='noopener'}(to||bt).appendChild(a);return a}
      bt.appendChild(el('span','lbl',${tq('Subscribe in')}));
      b(${tq('Google Calendar')},f.google);b(${tq('Outlook.com')},f.outlook,'ghost');b(${tq('Outlook (work or school)')},f.office,'ghost');
      b(${tq('Apple Calendar')},f.webcal,'ghost',true);
      var cp=el('button','btn ghost small',${tq('Copy the link')});bm.appendChild(cp);
      cp.onclick=function(){(navigator.clipboard?navigator.clipboard.writeText(f.ics):Promise.reject()).then(function(){msg('cm',${tq('Link copied. In your calendar app, add a calendar from the internet (a subscription) and paste it.')},true)},function(){prompt(${tq('Your calendar link')},f.ics)})};
      b(${tq('Download a copy (.ics)')},f.download,'ghost',true,bm);
      var nw=el('button','btn ghost small',${tq('New link')});bm.appendChild(nw);
      nw.onclick=function(){if(!sure(this,${tq('Create a new link? The old link will stop working, and you will need to subscribe again with the new one.')}))return;
        nw.disabled=true;api('/api/me/calendar/reset',{}).then(function(){calendar();msg('cm',${tq('New link created. Please subscribe again with this link.')},true)},function(e){nw.disabled=false;msg('cm',e.message)})};
      how.innerHTML='';[${tq('Google Calendar: opens it on a computer and adds this calendar (Android phones then show it too).')},
        ${tq('Outlook: Outlook.com for a personal account, work or school for Microsoft 365.')},
        ${tq('Apple Calendar: on a Mac, an iPhone or an iPad. Thunderbird and other apps: copy the link and add it as a calendar from the internet.')},
        ${tq('Subscribed, it updates by itself: Apple Calendar and Outlook every few hours, Google Calendar up to once a day. A downloaded copy never changes.')},
        ${tq('Keep this link private. Anyone who has it can see your events. If you shared it by mistake, create a new one.')}].forEach(function(x){how.appendChild(el('li',null,x))});
      calList(lst,c.events||[])},function(e){msg('cm',e.message)})}
  function calWhen(e){var day=e.end-e.start<=86400000;
    return day?FDATETIME(e.start)+' – '+new Date(e.end).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'}):F(${tq('{0} to {1}')},FDATETIME(e.start),FDATETIME(e.end))}
  function calList(b,L){b.innerHTML='';var now=Date.now();
    if(!L.length){var l=el('a',null,${tq('rallies page')});l.href='/rallies';b.appendChild(add(el('div','empty'),FN(${tq('No upcoming events. Events you enter are shown here and in your calendar. Find events on the {0}.')},l)));return}
    (CALALL?L:L.slice(0,8)).forEach(function(e){var a=el('a','item');a.href=e.url;var g=el('div','grow');
      var kb=el('span','badge',CALK[e.kind]||'');if(CALC[e.kind]){kb.style.color=CALC[e.kind];kb.style.borderColor=CALC[e.kind]}
      add(g,el('div','t',e.title),add(el('div','s'),kb,' ',[e.where,e.car,calWhen(e)].filter(Boolean).join(' · ')));
      var r=el('div','r');if(e.start<=now)add(r,el('span','badge now',${tq('open now')}),' ',F(${tq('{0} left')},left(e.end)));else add(r,F(${tq('in {0}')},left(e.start)));
      add(a,g,r);b.appendChild(a)});
    if(L.length>8){var mo=el('button','btn ghost small',CALALL?${tq('Show fewer')}:F(${tq('Show all {0}')},L.length));mo.style.marginTop='12px';
      mo.onclick=function(){CALALL=!CALALL;calList(b,L)};b.appendChild(mo)}}
  // a picture cut to its middle square, 256 x 256 JPEG, small enough to send
  function square(f){return new Promise(function(ok,no){var u=URL.createObjectURL(f),i=new Image();i.onload=function(){URL.revokeObjectURL(u);
      var s=Math.min(i.naturalWidth,i.naturalHeight),c=document.createElement('canvas');c.width=c.height=256;
      c.getContext('2d').drawImage(i,(i.naturalWidth-s)/2,(i.naturalHeight-s)/2,s,s,0,0,256,256);
      (function go(q){c.toBlob(function(b){if(!b)return no(new Error(${tq('that picture could not be read')}));if(b.size>${AVATAR.maxBytes}&&q>0.4)return go(q-0.15);ok(b)},'image/jpeg',q)})(0.88)};
    i.onerror=function(){URL.revokeObjectURL(u);no(new Error(${tq('that file is not a picture')}))};i.src=u})}
  account().then(load,load);
  `, env, meta);
}

// ------------------------------------------------------------------ /ranking
export function rankingPage(env) {
  return shell(t('World ranking') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily</div><h1>${t('World ranking')}</h1>
  <nav class="dtabs" id="rtabs" role="tablist" style="margin-top:14px"><button type="button" role="tab" data-t="rating">${t('Rating')}</button><button type="button" role="tab" data-t="rank">${t('Rank')}</button></nav>
  <p class="note" data-tab="rank" hidden>${t('Everyone starts at {0}. Every ranked and World Rally Series session with {1} or more signed up counts, and it never resets. Beating higher-ranked drivers gains more; a DNF, or signing up and not starting, counts as last. Updated about 35 minutes after a session closes.', RANK.start, RANK.min)}</p>
  <p class="note" data-tab="rating">${t('Everyone starts at {0}, only the two dailies count, and it never resets. Beating higher-rated drivers gains more; a DNF counts as last. Updated after each day ends.', RATING.start)}</p>
  <div class="row" style="margin-top:18px"><select id="country" style="width:auto"></select><span id="mine"></span></div>
  <div class="msg" id="m"></div></div>
  <div class="tablewrap" style="margin-top:22px"><table id="rank"></table></div>
  <div class="pager" id="pager"></div>`, `${DRV_JS()}${COUNTRY_JS()}
  var Q=new URLSearchParams(location.search),C=Q.get('country')||'',PG=+(Q.get('page')||1)||1,K=Q.get('tab')==='rank'?'rank':'rating',R=null,FIRST=true,ASK=0;
  function go(c,p){C=c;PG=p;var u=[K==='rank'?'tab=rank':'',C?'country='+C:'',PG>1?'page='+PG:''].filter(Boolean).join('&');
    history.replaceState(null,'','/ranking'+(u?'?'+u:''));load()}
  // ---- the two tabs: the dailies' rating, and RANK (src/rankpoints.js)
  function tabs(){[].forEach.call(document.querySelectorAll('#rtabs button'),function(b){var on=b.dataset.t===K;b.className=on?'on':'';b.setAttribute('aria-selected',on?'true':'false');
      b.onclick=function(){if(K===b.dataset.t)return;K=b.dataset.t;FIRST=true;msg('m','');tabs();go('',1)}});
    [].forEach.call(document.querySelectorAll('.note[data-tab]'),function(p){p.hidden=p.dataset.tab!==K})}
  // (the answer to the last question only: a tab changed meanwhile)
  function load(){var n=++ASK;return api('/api/ranking?page='+PG+(C?'&country='+C:'')+(K==='rank'?'&kind=rank':'')).then(function(r){if(n===ASK)render(r)},function(e){if(n===ASK)msg('m',e.message)})}
  function render(r){R=r;var s=$('country');if(FIRST){FIRST=false;s.innerHTML='';var o=el('option',null,${tq('All countries')});o.value='';s.appendChild(o);
      r.countries.forEach(function(c){var o=el('option',null,(CNAME[c.code]||c.code.toUpperCase())+' ('+c.drivers+')');o.value=c.code;s.appendChild(o)});s.value=C;s.onchange=function(){go(s.value,1)}}
    if(!r.ratingOn)msg('m',K==='rank'?${tq('Rank starts soon. Everyone starts at {0}.', RANK.start)}:${tq("Ratings are not active yet. All drivers will start at {0}.", RATING.start)},true);
    var mi=$('mine');mi.innerHTML='';if(r.me&&r.me.rank){var b=el('button','btn ghost small',F(${tq('Me: #{0} · {1}')},r.me.rank,r.me.rating));
      b.onclick=function(){go('',Math.ceil(r.me.rank/r.size))};mi.appendChild(b)}
    var t=$('rank');t.innerHTML='';var h=el('tr');['#',${tq('Driver')},K==='rank'?${tq('Rank')}:${tq('Rating')},${tq('Races')},${tq('Peak')}].forEach(function(x,i){h.appendChild(el('th',i>=2?'r':null,x))});t.appendChild(h);
    if(!r.rows.length){var tr=el('tr'),td=el('td','empty',K==='rank'?${tq('No ranked drivers yet.')}:${tq('No rated drivers yet.')});td.colSpan=5;tr.appendChild(td);t.appendChild(tr)}
    r.rows.forEach(function(x){var tr=el('tr',(x.rank===1?'p1':'')+(r.me&&x.steamId===r.me.steamId?' me':''));
      add(tr,el('td','pos',String(x.rank)));var d=el('td','drv');if(x.avatar){var i=el('img','av');i.src=x.avatar;i.alt='';d.appendChild(i)}drv(d,x);tr.appendChild(d);
      add(tr,el('td','r tot',String(x.rating)),el('td','r muted',String(x.races)),el('td','r muted',String(x.peak)));t.appendChild(tr)});
    var pg=$('pager');pg.innerHTML='';var pages=Math.max(1,Math.ceil(r.total/r.size));
    if(pages>1){var pv=el('button','btn ghost small',${tq('‹ Better')});pv.disabled=PG<=1;pv.onclick=function(){go(C,PG-1)};
      var nx=el('button','btn ghost small',${tq('Next ›')});nx.disabled=PG>=pages;nx.onclick=function(){go(C,PG+1)};add(pg,pv,el('span',null,F(${tq('Page {0} of {1} · {2}')},PG,pages,P(${tqp('{0} driver', '{0} drivers')},r.total))),nx)}
    else if(r.total)pg.appendChild(el('span',null,P(${tqp('{0} driver', '{0} drivers')},r.total)))}
  tabs();account().then(load,load);
  `, env);
}

// ------------------------------------------------------------------ /teams
export function teamsPage(env) {
  return shell(t('Teams') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily</div><h1>${t('Teams')}</h1>
  <p class="note">${t("Your team's tag shows next to your name. One team each, joined with an invite code.")}</p><div class="msg" id="m"></div></div>
  <div class="grid" style="margin-top:22px" id="forms"></div>
  <h2>${t('All teams')}</h2><div class="tablewrap"><table id="teams"></table></div>`, `${DRV_JS()}
  var T=null;
  function load(){return api('/api/teams').then(render,function(e){msg('m',e.message)})}
  function render(r){T=r;var t=$('teams');t.innerHTML='';var h=el('tr');[${tq('Tag')},${tq('Team')},${tq('Drivers')},${tq('Rating')}].forEach(function(x,i){h.appendChild(el('th',i>=2?'r':null,x))});t.appendChild(h);
    if(!r.teams.length){var tr=el('tr'),td=el('td','empty',${tq('No teams yet.')});td.colSpan=4;tr.appendChild(td);t.appendChild(tr)}
    r.teams.forEach(function(x){var tr=el('tr',r.mine===x.id?'me':'');var tg=el('td');tag(tg,x,'tagl');var n=el('td','drv'),a=el('a');tname(a,x);a.href='/t/'+x.id;n.appendChild(a);
      (x.labels||[]).forEach(function(l){var c=el('span','muted',' #'+l);c.style.fontSize='12px';n.appendChild(c)});   // (its #labels: #163)
      add(tr,tg,n,el('td','r',String(x.members)),el('td','r muted',x.rating!=null?String(x.rating):'–'));t.appendChild(tr)});
    h.setAttribute('data-nopage','');paginate(t,'teams',t.parentNode);   // (30 a page: src/pager.js)
    forms(r)}
  function forms(r){var f=$('forms');f.innerHTML='';
    if(!ME){var c=el('div','card');add(c,el('h3',null,${tq('Your team')}),el('p','muted',${tq('Sign in with Steam to create or join a team.')}));c.appendChild(steamBtn());f.appendChild(c);return}
    if(r.mine){var c2=el('div','card');add(c2,el('h3',null,${tq('Your team')}));var l=el('a','btn ghost',${tq('Go to your team')});l.href='/t/'+r.mine;c2.appendChild(l);f.appendChild(c2);return}
    var mk=el('div','card');f.appendChild(mk);add(mk,el('h3',null,${tq('Create a team')}));
    var fields=teamFields(mk,null,r.colors);
    var sb=el('button','btn',${tq('Create the team')});sb.style.marginTop='12px';mk.appendChild(sb);
    sb.onclick=function(){sb.disabled=true;api('/api/teams',fields())
      .then(function(j){location.href='/t/'+j.id},function(e){sb.disabled=false;msg('m',e.message)})};
    var jn=el('div','card');f.appendChild(jn);add(jn,el('h3',null,${tq('Join with an invite code')}));
    var ci=el('input');ci.type='text';ci.maxLength=9;ci.placeholder='XXXX-XXXX';ci.value=new URLSearchParams(location.search).get('code')||'';jn.appendChild(ci);
    var jb=el('button','btn',${tq('Join')});jb.style.marginTop='12px';jn.appendChild(jb);
    jb.onclick=function(){jb.disabled=true;api('/api/teams/join',{code:ci.value}).then(function(j){location.href='/t/'+j.id},function(e){jb.disabled=false;msg('m',e.message)})}}
  account().then(load,load);
  `, env);
}

// ------------------------------------------------------------------ /t/<id>
export function teamPage(id, env, meta = {}) {
  return shell(t('Team') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick"><a href="/teams">${t('Teams')}</a></div><h1 id="name">…</h1>
    <div class="facts" id="facts"></div>
    <div id="labels" style="margin-top:12px"></div><p id="about" class="tabout" style="white-space:pre-line;max-width:760px;margin:12px 0 0"></p>
    <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="m"></div></div>
  <h2>${t('Drivers')}</h2><div class="tablewrap"><table id="members"></table></div>
  <div id="career"></div>
  <div id="captain"></div>`, `${DRV_JS()}
  var ID=${JSON.stringify(id)},X=null;
  function fact(k){var d=el('div'),b=el('b');for(var i=1;i<arguments.length;i++)add(b,arguments[i]);add(d,el('span','k',k),b);$('facts').appendChild(d)}
  // the team's description with its http(s) addresses as links (#163: its Discord, YouTube...): text nodes and <a> only,
  // never HTML; a sentence's last . , ; : ! ? ) stays text
  function aboutText(node,s){node.textContent='';s=String(s||'');var re=/https?:\\/\\/[^\\s<>]+/g,at=0,m;
    while((m=re.exec(s))){var u=m[0].replace(/[.,;:!?)\\]]+$/,'');if(!u.length)continue;
      if(m.index>at)node.appendChild(document.createTextNode(s.slice(at,m.index)));
      var a=document.createElement('a');a.href=u;a.textContent=u;a.target='_blank';a.rel='nofollow noopener noreferrer';node.appendChild(a);
      at=m.index+u.length;re.lastIndex=at}
    if(at<s.length)node.appendChild(document.createTextNode(s.slice(at)))}
  function labelChips(p,ls){(ls||[]).forEach(function(l){var c=el('span','badge','#'+l);c.style.marginRight='6px';p.appendChild(c)});return p}
  function load(){return api('/api/teams/'+ID).then(render,function(e){$('name').textContent=e.status===404?${tq('No such team')}:${tq('Team')};msg('m',e.message)})}
  function render(t){X=t;document.title=t.name+' · ACR Daily';var n=$('name');n.innerHTML='';tag(n,t,'tagl');n.lastChild.style.fontSize='inherit';n.lastChild.style.marginRight='14px';tname(n,t);
    $('facts').innerHTML='';fact(${tq('Drivers')},String(t.members.length));fact(${tq('Rating')},t.rating!=null?String(t.rating):'–');
    var cap=t.members.filter(function(m){return m.captain})[0];if(cap)fact(${tq('Captain')},cap.name);
    var mgs=t.members.filter(function(m){return m.manager}).map(function(m){return m.name});if(mgs.length)fact(${tq('Managers')},mgs.join(', '));
    var cl=el('a',null,${tq('Team 1V1s ›')});cl.href='/team1v1'+(t.me&&!t.me.member?'?team='+t.id+'#new':'');var tc=el('a',null,${tq('Team cups ›')});tc.href='/tcups';
    fact(${tq('Competitions')},cl,' · ',tc);
    var lb=$('labels');lb.innerHTML='';labelChips(lb,t.labels);lb.hidden=!(t.labels&&t.labels.length);
    var ab=$('about');aboutText(ab,t.about);ab.hidden=!t.about;
    var a=$('acts');a.innerHTML='';var me=t.me;
    if(me&&me.member){add(a,el('span','k',${tq('Invite code')}),el('span','code',t.code));
      var lv=el('button','btn ghost small',${tq('Leave the team')});lv.onclick=function(){if(!sure(this,F(${tq('Leave {0}?')},t.name)+(me.captain&&t.members.length>1?' '+${tq('The longest-serving member becomes the captain.')}:t.members.length===1?' '+${tq('You are the last member. The team will be closed.')}:'')))return;
        lv.disabled=true;api('/api/teams/'+ID+'/leave',{}).then(function(j){location.href=j.closed?'/teams':'/t/'+ID},function(e){lv.disabled=false;msg('m',e.message)})};a.appendChild(lv)}
    else if(me){var jl=el('a','btn',${tq('Join with its invite code')});jl.href='/teams'+(new URLSearchParams(location.search).get('code')?'?code='+encodeURIComponent(new URLSearchParams(location.search).get('code')):'');a.appendChild(jl)}
    else a.appendChild(steamBtn());
    var tb=$('members');tb.innerHTML='';var h=el('tr');[${tq('Driver')},${tq('Rating')},${tq('Races')},''].forEach(function(x,i){h.appendChild(el('th',i&&i<3?'r':null,x))});tb.appendChild(h);
    t.members.forEach(function(m){var tr=el('tr',me&&m.steamId===me.steamId?'me':'');var d=el('td','drv');if(m.avatar){var i=el('img','av');i.src=m.avatar;i.alt='';d.appendChild(i)}
      flag(d,m.country);tag(d,t);var l=el('a',null,m.name);l.href='/d/'+m.steamId;d.appendChild(l);if(m.captain)add(d,' ',el('span','badge owner',${tq('captain')}));
      if(m.manager)add(d,' ',el('span','badge',${tq('manager')}));
      add(tr,d,el('td','r tot',m.rating!=null?String(m.rating):'–'),el('td','r muted',String(m.races)));var ac=el('td','r');
      if(me&&me.captain&&m.steamId!==me.steamId){var cp=el('button','btn ghost small',${tq('Make captain')});cp.onclick=function(){if(!sure(this,F(${tq('Make {0} the captain?')},m.name)))return;
          api('/api/teams/'+ID+'/captain',{steamId:m.steamId}).then(load,function(e){msg('m',e.message)})};
        var kk=el('button','btn danger small',${tq('Remove')});kk.onclick=function(){if(!sure(this,F(${tq('Remove {0} from the team?')},m.name)))return;
          api('/api/teams/'+ID+'/kick',{steamId:m.steamId}).then(load,function(e){msg('m',e.message)})};
        var mg=el('button','btn ghost small',m.manager?${tq('Remove as manager')}:${tq('Make manager')});mg.title=${tq('Managers sign the team up for team cups, send and answer team 1V1s and name who drives')};
        mg.onclick=function(){api('/api/teams/'+ID+'/manager',{steamId:m.steamId,on:!m.manager}).then(load,function(e){msg('m',e.message)})};add(ac,mg,' ',cp,' ',kk)}
      tr.appendChild(ac);tb.appendChild(tr)});
    career(t);captain(t)}
  // ---- ROAD TO PRO: the team's drivers in CAREER by tier and group, and pictures of it to post (huguis487, #suggestions,
  // 24 Dec 2026: "export a picture (PNG?) at the end of each race showing the team drivers' results relative to their
  // respective ladders", "at the end of each season ... the standings for each split"): drawn here, nothing kept
  function gTitle(g){return g.tierNo+'. '+g.tierName+' · '+g.champName+(g.groups>1?' · '+F(${tq('Group {0}')},g.group):'')}
  function lastRound(c){var no=0;c.groups.forEach(function(g){g.rounds.forEach(function(r){
    if(r.no>no&&g.drivers.some(function(d){return d.cells&&d.cells[r.eventId]}))no=r.no})});return no||null}
  function career(t){var box=$('career');api('/api/teams/'+ID+'/career').then(function(c){box.innerHTML='';
    var gs=(c&&c.groups||[]).filter(function(g){return g.drivers.length});if(!gs.length)return;
    add(box,el('h2',null,${tq('Road to Pro')}));var card=el('div','card');box.appendChild(card);
    card.appendChild(el('p','note',F(${tq("{0}: the team's drivers in CAREER, by tier and group.")},c.season)));
    gs.forEach(function(g){var h=el('div');h.style.marginTop='12px';h.appendChild(el('b',null,gTitle(g)));card.appendChild(h);
      g.drivers.forEach(function(d){var r=el('div');add(r,el('span','muted',F(${tq('P{0} of {1}')},d.pos,g.size)+' · '+F(${tq('{0} pts')},d.points)+'  '),d.name);card.appendChild(r)})});
    var me=t.me,lead=me&&me.member&&(me.captain||t.members.some(function(m){return m.steamId===me.steamId&&m.manager}));
    if(!lead)return;
    // (what: the last rally or the season's standings; then a picture, the same as text to paste, or the data as a sheet)
    var kind='rally',seg=el('div','row');seg.style.marginTop='16px';var k1=el('button','btn small',${tq('Last rally')}),k2=el('button','btn ghost small',${tq('Season standings')});
    var pick=function(k){kind=k;k1.className='btn small'+(k==='rally'?'':' ghost');k2.className='btn small'+(k==='season'?'':' ghost')};
    k1.onclick=function(){pick('rally')};k2.onclick=function(){pick('season')};add(seg,k1,' ',k2);card.appendChild(seg);
    var row=el('div','row');row.style.marginTop='10px';var b1=el('button','btn',${tq('Picture (PNG)')}),b2=el('button','btn ghost',${tq('Copy as text')}),
      b3=el('button','btn ghost',${tq('Data (CSV)')});b3.title=${tq('Every rally of the season and the standings, one row a driver: for a spreadsheet or a bot')};
    b1.onclick=function(){picture(c,kind)};b2.onclick=function(){copyText(c,kind,b2)};b3.onclick=function(){sheet(c)};add(row,b1,' ',b2,' ',b3);card.appendChild(row);
    card.appendChild(el('p','note',${tq("The team's results to post on your Discord: a picture, or text to paste. Only the captain and managers see these buttons.")}))},
    function(){box.innerHTML=''})}
  function lines(c,kind){var no=kind==='rally'?lastRound(c):null;
    if(kind==='rally'&&!no){msg('m',${tq('No rally driven by the team yet this season.')});return null}
    var L=[];c.groups.forEach(function(g){if(!g.drivers.length)return;
      if(kind==='rally'){var r=g.rounds.filter(function(x){return x.no===no})[0];L.push({h:gTitle(g),sub:r?r.name:''});
        var ds=g.drivers.map(function(d){var x=r&&d.cells&&d.cells[r.eventId];return {d:d,x:x,k:x?(x.dnf?9e3:x.pos):1e4}});
        ds.sort(function(a,b){return a.k-b.k});
        ds.forEach(function(o){L.push({left:o.x?(o.x.dnf?'DNF':'P'+o.x.pos):'–',name:o.d.name,right:o.x&&!o.x.dnf&&o.x.pts?F(${tq('+{0} pts')},o.x.pts):'',dim:!o.x||o.x.dnf})})}
      else{L.push({h:gTitle(g),sub:F(${tq('{0} in the group')},g.size)});
        g.drivers.forEach(function(d){L.push({left:'P'+d.pos,name:d.name,right:F(${tq('{0} pts')},d.points),zone:d.zone})})}});
    var title=kind==='rally'?F(${tq('{0} · Rally {1}')},c.season,no):F(${tq('{0} · Standings')},c.season);
    return {L:L,title:title,no:no}}
  function fileName(c,what,ext){return (c.team.tag+'-'+what).toLowerCase().replace(/[^a-z0-9-]+/g,'-')+'.'+ext}
  function save(blob,name){var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;
    document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},2000)}
  // the same as the picture, as text for Discord: in a code block, so the places line up
  function copyText(c,kind,btn){var o=lines(c,kind);if(!o)return;var pad=function(x,n){x=String(x);while(x.length<n)x+=' ';return x};
    var out=['**'+c.team.tag+' '+c.team.name+'** · '+${tq('Road to Pro')}+' · '+o.title,'\x60\x60\x60'];
    o.L.forEach(function(x){if(x.h){if(out.length>2)out.push('');out.push(x.h+(x.sub?'  ('+x.sub+')':''));return}
      out.push(('  '+pad(x.left,5)+pad(x.name,24)+(x.zone==='up'?'▲ ':x.zone==='down'?'▼ ':'')+(x.right||'')).replace(/\\s+$/,''))});
    out.push('\x60\x60\x60');var txt=out.join('\\n');
    var done=function(){msg('m',${tq('Copied to the clipboard.')},true)};
    if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(txt).then(done,function(){prompt(${tq('Copy this:')},txt)});
    else prompt(${tq('Copy this:')},txt)}
  // the season's data: one row a driver, every rally's place (or DNF) and points, the standings
  function sheet(c){var q=function(v){v=v==null?'':String(v);return /[",\\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
    var n=0;c.groups.forEach(function(g){g.rounds.forEach(function(r){if(r.no>n)n=r.no})});
    var head=['season','team','tier','championship','group','driver','place','of','points','zone'];for(var i=1;i<=n;i++)head.push('rally'+i+'_place','rally'+i+'_points');
    var rows=[head];c.groups.forEach(function(g){g.drivers.forEach(function(d){
      var r=[c.season,c.team.tag,g.tierNo+' '+g.tierName,g.champName,g.group,d.name,d.pos,g.size,d.points,d.zone||''];
      for(var i=1;i<=n;i++){var rd=g.rounds.filter(function(x){return x.no===i})[0],x=rd&&d.cells&&d.cells[rd.eventId];
        r.push(x?(x.dnf?'DNF':x.pos):'',x&&x.pts!=null?x.pts:'')}rows.push(r)})});
    save(new Blob(['\\ufeff'+rows.map(function(r){return r.map(q).join(',')}).join('\\r\\n')],{type:'text/csv'}),fileName(c,'road-to-pro','csv'))}
  function picture(c,kind){var o=lines(c,kind);if(!o)return;var L=o.L,title=o.title,no=o.no;
    var draw=function(){var W=1080,P=56,y=0,H=P+150+L.reduce(function(a,x){return a+(x.h?84:46)},0)+96;
      var cv=document.createElement('canvas');cv.width=W;cv.height=H;var g=cv.getContext('2d');
      var FONT=' "Barlow Condensed", "Arial Narrow", Arial, sans-serif';
      g.fillStyle='#0d0d0f';g.fillRect(0,0,W,H);g.fillStyle='#E30613';g.fillRect(0,0,W,8);
      y=P+40;g.fillStyle=c.team.color||'#E30613';g.font='700 30px'+FONT;var tw=g.measureText(c.team.tag).width+24;
      g.fillRect(P,y-30,tw,40);g.fillStyle='#0d0d0f';g.fillText(c.team.tag,P+12,y);
      g.fillStyle='#fff';g.font='700 40px'+FONT;g.fillText(c.team.name,P+tw+16,y+2);
      y+=44;g.fillStyle='#E30613';g.font='700 22px'+FONT;g.fillText(${tq('ROAD TO PRO')},P,y);
      y+=40;g.fillStyle='#fff';g.font='700 34px'+FONT;g.fillText(title,P,y);y+=24;
      L.forEach(function(x){if(x.h){y+=58;g.fillStyle='#fff';g.font='700 28px'+FONT;g.fillText(x.h.toUpperCase(),P,y);
          if(x.sub){g.fillStyle='#9a9aa0';g.font='500 22px'+FONT;var w=g.measureText(x.sub).width;g.fillText(x.sub,W-P-w,y)}
          g.fillStyle='#2a2a2e';g.fillRect(P,y+12,W-2*P,2);y+=26;return}
        y+=46;g.font='700 28px'+FONT;g.fillStyle=x.dim?'#9a9aa0':(x.left==='P1'?'#FFD60A':'#fff');g.fillText(x.left,P+16,y);
        g.fillStyle=x.dim?'#9a9aa0':'#fff';g.font='500 28px'+FONT;g.fillText(x.name,P+120,y);
        var rt=(x.zone==='up'?'▲ ':x.zone==='down'?'▼ ':'')+(x.right||'');if(rt){g.fillStyle=x.zone==='up'?'#30D158':x.zone==='down'?'#FF453A':'#9a9aa0';
          var w2=g.measureText(rt).width;g.fillText(rt,W-P-w2,y)}});
      g.fillStyle='#6b6b70';g.font='500 20px'+FONT;g.fillText('acrdaily.com',P,H-30);
      cv.toBlob(function(b){if(b)save(b,fileName(c,kind==='rally'?'rally-'+no:'standings','png'))},'image/png')};
    if(document.fonts&&document.fonts.load)document.fonts.load('700 28px "Barlow Condensed"').then(draw,draw);else draw()}
  // ---- the captain: the name, tag and colour; a new invite code
  function captain(t){var box=$('captain');box.innerHTML='';if(!t.me||!t.me.captain)return;
    add(box,el('h2',null,${tq('Captain')}));var c=el('div','card');box.appendChild(c);var fields=teamFields(c,t,t.colors);
    // its description and #labels (#163)
    var al=el('label');add(al,el('span',null,${tq('About the team (links to your Discord, YouTube... become clickable)')}));var at=el('textarea');at.maxLength=${TEAM.aboutMax};at.rows=4;at.value=t.about||'';
    at.placeholder=${tq('Description of the team and who can join')};al.appendChild(at);c.appendChild(al);
    var ll=el('label');add(ll,el('span',null,F(${tq('Labels (up to {0})')},${TEAM.labels})));var li=el('input');li.type='text';li.maxLength=120;li.placeholder=${tq('e.g. #casual #oceania #beginners-welcome')};
    li.value=(t.labels||[]).map(function(x){return '#'+x}).join(' ');ll.appendChild(li);c.appendChild(ll);
    var sv=el('button','btn',${tq('Save')});var rn=el('button','btn ghost',${tq('New invite code')});var row=el('div','row');row.style.marginTop='14px';add(row,sv,rn);c.appendChild(row);
    sv.onclick=function(){sv.disabled=true;var b=fields();b.about=at.value;b.labels=li.value;api('/api/teams/'+ID+'/edit',b)
      .then(function(){sv.disabled=false;msg('m',${tq('Saved.')},true);load()},function(e){sv.disabled=false;msg('m',e.message)})};
    rn.onclick=function(){if(!sure(this,${tq('Create a new invite code? The old code will stop working.')}))return;api('/api/teams/'+ID+'/code',{}).then(load,function(e){msg('m',e.message)})}}
  account().then(load,load);
  `, env, meta);
}
