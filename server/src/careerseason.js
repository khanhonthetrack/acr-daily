// ROAD TO PRO's SEASON tab (src/careerpage.js): the season as a calendar, a month at a time (its buttons top left), its rallies and side events as bars on their days, and
// beside it the one picked: what it is, its dates, my result, the old car to borrow. Under it the news and how a season works. (The user, 1 Jan
// 2027: "season could be shown in a calendar view rather than some random table", "you can use two columns for desktop".)
// It looks as Google Calendar's and Outlook's month does (the user, the same day): Today, the arrows and the month's name top left, slim bars of one
// colour a kind, flat where they go on in the next week, today's number in a circle.
// The same for everybody, from the page's own rules (seasonData); signed in with what /api/career says of mine (o.calendar, o.sides).
import { t, tq, tqp } from './i18n.js';

const DAY = 86400000;
const WEEKDAYS = Date.UTC(2027, 0, 4);                   // (a Monday: the days' names)

/** What the script draws: the season's months (the first day of each, UTC), and its rallies and side events by date. rallies: [{no, place, pic, opens, closes, fin}];
 *  sides: [{kind, name, places, pics, about, twist, pay, cars, stages, opens, closes}], their words in the page's language. */
export function seasonData(rallies, sides) {
  const items = [...rallies.map((x) => ({ k: `r${x.no}`, ...x })), ...sides.map((x) => ({ k: `s${x.opens}${x.kind}`, side: true, ...x }))]
    .sort((a, b) => a.opens - b.opens);
  const last = Math.max(...items.map((x) => x.closes)) - 1, d = new Date(Math.min(...items.map((x) => x.opens))), months = [];
  for (let m = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1); m <= last; m = Date.UTC(new Date(m).getUTCFullYear(), new Date(m).getUTCMonth() + 1, 1)) months.push(m);
  return { months, items };
}

export const SEASON_CSS = `
.g2{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:0 24px;align-items:start}.g2.half{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.g2>*{min-width:0}@media(max-width:1000px){.g2,.g2.half{grid-template-columns:minmax(0,1fr)}}
.scal{background:#0d0d10;border:1px solid #2b2b31;border-radius:8px;overflow:hidden;font-family:Barlow,system-ui,sans-serif}.cmo{display:flex;flex-wrap:wrap;align-items:center;gap:8px 4px;padding:12px 14px}.cmo button{height:36px;border:1px solid transparent;border-radius:18px;background:none;color:#d4d4d8;font:600 14px/1 Barlow,sans-serif;cursor:pointer}.cmo button:hover:not(:disabled){background:#26262b;color:#fff}.cmo button:disabled{color:#52525b;cursor:default}
.cmo .tdy{border-color:#52525b;padding:0 18px;margin-right:6px}.cmo .arr{width:36px;padding:0}.cmo .arr svg{display:block;margin:auto}.cmo h3{margin:0 auto 0 8px;font:600 22px/1.2 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:#fff}.cmo .mth{padding:0 13px}.cmo .mth.on{background:#3a3a42;color:#fff}
.scal .wd{display:grid;grid-template-columns:repeat(7,minmax(0,1fr))}.scal .wd span{padding:6px 0 4px;text-align:center;font:600 12px/1 Barlow,sans-serif;color:#a1a1aa;border-left:1px solid #26262b}.scal .wd span:first-child{border-left:0}
.swk{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));grid-template-rows:34px;grid-auto-rows:22px;gap:3px 0;min-height:98px;align-content:start;position:relative}
.swk .dy{grid-row:1/span 4;text-align:center;padding-top:4px;border-left:1px solid #26262b;border-bottom:1px solid #26262b;font:500 13px/26px Barlow,sans-serif;color:#e4e4e7;min-height:98px;box-sizing:border-box}.swk .dy:first-child{border-left:0}.swk:last-child .dy{border-bottom:0}.swk .dy.out{color:#63636b}.swk .dy span{display:inline-block;min-width:26px;height:26px;border-radius:13px}
.swk .dy.td{background:#1b1b20}.swk .dy.td span{background:#f4f4f5;color:#000;font-weight:700}
.cb{z-index:1;display:block;min-width:0;height:22px;margin:0 6px 0 3px;padding:0 8px;border:0;border-radius:5px;background:#c4101c;color:#fff;font:600 13px/22px Barlow,sans-serif;text-align:left;cursor:pointer;overflow:hidden;white-space:nowrap}.cb b{float:right;margin-left:6px}.cb.s{background:#17698f}
.cb.more{margin-left:0;border-top-left-radius:0;border-bottom-left-radius:0}.cb.goes{margin-right:0;border-top-right-radius:0;border-bottom-right-radius:0}.cb:hover{filter:brightness(1.15)}.cb.old{opacity:.5}.cb.on{opacity:1;box-shadow:inset 0 0 0 2px #fff}.cb:focus-visible{outline:2px solid #fff;outline-offset:1px}
.cdt{background:#000;border:1px solid #2b2b31;border-top:4px solid #E30613}.cdt.s{border-top-color:#64D2FF}.cdt .pc0{aspect-ratio:16/8;background:#111114 center/cover no-repeat}.cdt .in{padding:14px 16px 16px}.cdt h3{margin:6px 0 0;font:700 30px/1.02 'Barlow Condensed',sans-serif;text-transform:uppercase;overflow-wrap:anywhere}
.cdt h3{color:#fff}.cdt p{margin:10px 0 0;font-size:14px;line-height:1.5;color:#d4d4d8}.cdt dl{margin:12px 0 0}.cdt dl div{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid #1c1c21;font-size:14px;color:#a1a1aa}.cdt dt,.cdt dd{margin:0}.cdt dd{color:#fff;font-weight:600;text-align:right}.cdt dd.good{color:#30D158}.cdt dd.badc{color:#FF453A}
.cdt .tw{margin-top:12px;padding:8px 10px;background:#2a1c07;color:#FFB340;font-size:14px;line-height:1.45}.cdt .tw b{display:block}.cdt .go{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
@media(min-width:1001px){#scd{position:sticky;top:64px}}@media(max-width:1000px){#scd{margin-top:14px}}
@media(max-width:600px){.cmo{padding:10px 8px}.cmo h3{font-size:19px;margin-left:4px}.cmo .tdy{padding:0 14px;margin-right:2px}.cmo .mth{display:none}.swk,.swk .dy{min-height:84px}.cb{margin:0 3px 0 1px;padding:0 5px;font-size:12px}}
`;

/** data: seasonData's. It uses careerpage.js's and careermine.js's own: el, add, F, P, eur, head2, htable, career, steamBtn, LN. */
export const seasonJs = (data) => `
  var CAL=${JSON.stringify(data).replace(/</g, '\\u003c')},CSEL=null,CMON=null,CD=${DAY},MOREN=false;
  // an item of the season with mine: my rally of that number, my side event of those days
  function calMine(o,x){var L=(o&&(x.side?o.sides:o.calendar))||[];return L.filter(function(c){return x.side?c.opens===x.opens&&c.kind===x.kind:c.no===x.no})[0]||null}
  function calName(x,c){return x.side?(c&&c.title)||x.name:x.place}
  function calRes(c){var m=c&&c.me;if(!m||!m.status)return null;return m.status==='dnf'?['DNF','badc']:m.pos?['P'+m.pos,m.pos<=3?'good':'']:m.status==='running'?[${tq('Running')},'good']:m.status==='finished'?[${tq('Finished')},'good']:null}
  function calPick(now){var I=CAL.items;return (I.filter(function(x){return x.opens<=now&&now<x.closes})[0]||I.filter(function(x){return x.opens>now})[0]||I[I.length-1]).k}
  function calMonth(t){var M=CAL.months,i=M.length-1;while(i>0&&M[i]>t)i--;return i}
  function calDraw(o){var box=$('scal'),now=Date.now(),today=Math.floor(now/CD)*CD,i;CSEL=CSEL||calPick(now);var pick=CAL.items.filter(function(x){return x.k===CSEL})[0];
    if(CMON==null)CMON=calMonth(Math.max(pick.opens,Math.min(now,pick.closes-1)));box.innerHTML='';
    // (another month: the one picked stays while it is in it, else the month's first)
    function go(n,cls){CMON=n;var p=CAL.items.filter(function(x){return x.k===CSEL})[0],m=CAL.months[n],end=CAL.months[n+1]||Infinity;
      if(p.closes<=m||p.opens>=end)CSEL=(CAL.items.filter(function(x){return x.opens>=m&&x.opens<end})[0]||p).k;calDraw(ME_O);var f=$('scal').querySelector(cls);if(f&&!f.disabled)f.focus()}
    function name(m,o){return new Date(m).toLocaleDateString(LOC,o)}
    function arrow(d,lab,cls,n){var b=el('button','arr '+cls);b.type='button';b.setAttribute('aria-label',lab);b.title=lab;b.disabled=n<0||n>=CAL.months.length;b.innerHTML='<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="'+d+'"/></svg>';b.onclick=function(){go(n,'.'+cls)};return b}
    var mo=el('div','cmo'),tb=el('button','tdy',${tq('Today')}),TM=calMonth(now),T0=new Date(CAL.months[TM]),here=now>=CAL.months[0]&&now<Date.UTC(T0.getUTCFullYear(),T0.getUTCMonth()+1,1);tb.type='button';tb.onclick=function(){go(TM,'.tdy')};if(here)mo.appendChild(tb);
    add(mo,arrow('M15 5l-7 7 7 7',${tq('Previous month')},'bk',CMON-1),arrow('M9 5l7 7-7 7',${tq('Next month')},'fw',CMON+1),el('h3',null,name(CAL.months[CMON],{month:'long',year:'numeric',timeZone:'UTC'})));
    CAL.months.forEach(function(m,n){var b=el('button','mth'+(n===CMON?' on':''),name(m,{month:'short',timeZone:'UTC'}));b.type='button';b.setAttribute('aria-pressed',n===CMON);b.onclick=function(){go(n,'.mth.on')};mo.appendChild(b)});box.appendChild(mo);
    var wd=el('div','wd');for(i=0;i<7;i++)wd.appendChild(el('span',null,new Date(${WEEKDAYS}+i*CD).toLocaleDateString(LOC,{weekday:'short',timeZone:'UTC'})));box.appendChild(wd);
    var M0=CAL.months[CMON],D0=new Date(M0),M1=Date.UTC(D0.getUTCFullYear(),D0.getUTCMonth()+1,1);
    for(var a=M0-((D0.getUTCDay()+6)%7)*CD;a<M1;a+=7*CD){var b=a+7*CD,wk=el('div','swk'),ends=[];
      for(i=0;i<7;i++){var d=a+i*CD,c0=el('div','dy'+(d===today?' td':d<M0||d>=M1?' out':''));c0.style.gridColumn=i+1;c0.appendChild(el('span',null,String(new Date(d).getUTCDate())));if(d===today){c0.setAttribute('aria-current','date');c0.title=${tq('Today')}}wk.appendChild(c0)}
      CAL.items.forEach(function(x){var s=Math.max(a,Math.floor(x.opens/CD)*CD),e=Math.min(b,Math.ceil(x.closes/CD)*CD);if(s>=e)return;
        var l=0;while(ends[l]>s)l++;ends[l]=e;var c=calMine(o,x),r=calRes(c),q=el('button','cb'+(x.side?' s':'')+(x.opens<a?' more':'')+(x.closes>b?' goes':'')+(x.k===CSEL?' on':'')+(x.closes<=now?' old':''));q.type='button';
        q.style.gridColumn=((s-a)/CD+1)+' / '+((e-a)/CD+1);q.style.gridRow=l+2;q.setAttribute('aria-pressed',x.k===CSEL);q.title=calName(x,c);
        add(q,r&&x.closes<=b?el('b',null,r[0]):null,(x.opens<a?'':x.side?'':x.fin?${tq('Finale')}+' · ':F(${tq('Rally {0}')},x.no)+' · ')+calName(x,c));
        q.onclick=function(){CSEL=x.k;calDraw(ME_O);var n=$('scd'),y=n.getBoundingClientRect();if(y.top>innerHeight-160||y.bottom<80)n.scrollIntoView({block:'start',behavior:'smooth'})};wk.appendChild(q)});
      box.appendChild(wk)}
    calOne(o,CAL.items.filter(function(x){return x.k===CSEL})[0],now)}
  function calOne(o,x,now){var box=$('scd'),c=calMine(o,x),r=calRes(c),m=(c&&c.me)||{},on=x.opens<=now&&now<x.closes,n=el('div','in'),p=el('div','pc0'),dl=el('dl');box.innerHTML='';box.className='cdt'+(x.side?' s':'');
    p.style.backgroundImage='url(/career/shot/'+x.pic+'.webp)';add(box,p,n);
    add(n,el('div','kk',(x.side?${tq('Side event')}:x.fin?${tq('Season Finale')}:F(${tq('Rally {0}')},x.no))+(on?' · '+${tq('Live')}:'')),el('h3',null,calName(x,c)));
    if(x.side)add(n,el('p',null,x.about));else add(n,el('p',null,x.fin?${tq('Double prize money and 1.5x points.')}:${tq('You see the stages 24 hours before the start.')}));
    if(x.twist){var tw=el('div','tw');add(tw,el('b',null,x.twist.name),x.twist.about);n.appendChild(tw)}
    function row(k,v,cl){if(v!=null&&v!=='')dl.appendChild(add(el('div'),el('dt',null,k),el('dd',cl,v)))}
    row(${tq('Opens')},FDATETIME(x.opens));row(${tq('Closes')},FDATETIME(x.closes));if(x.side)row(${tq('Where')},x.places);
    var st=c?c.stages:x.stages;if(st)row(${tq('Stages')},String(st));if(x.side)row(${tq('Pays')},c&&c.pay?c.pay:x.pay);
    if(r)row(${tq('Your result')},r[0]+(m.status==='running'&&!x.side?' · '+F(${tq('{0} of {1} stages')},m.done||0,st):''),r[1]||null);
    if(m.points&&m.points.pts!=null)row(${tq('Points')},String(m.points.pts));if(m.earned)row(${tq('Earned')},eur(m.earned));
    if(x.side){if(c&&c.car)row(${tq('Car')},c.car.name+(c.car.have?' · '+${tq('in your garage')}:''));else x.cars.forEach(function(z){row(z[0],z[1])})}
    n.appendChild(dl);var go=el('div','go');
    if(c&&c.eventId){var a=el('a','btn small',${tq('Open the rally')});a.href='/e/'+c.eventId;go.appendChild(a)}
    if(x.side&&c&&c.car&&!c.car.have&&c.closes>now&&!m.status){var bb=el('button','xb',F(${tq('Borrow: {0} per event')},eur(c.car.rent)));bb.type='button';bb.onclick=function(){career('car/borrow',{car:c.car.id},bb,F(${tq('The {0} is in your garage.')},c.car.name))};go.appendChild(bb)}
    if(go.firstChild)n.appendChild(go)}

  // SEASON: the calendar with mine on it, my place, the news, the seasons before
  function mySeason(o){calDraw(o);var h=$('seash'),my=((o&&o.standings)||[]).filter(function(r){return r.me&&r.rounds})[0];h.textContent='';if(my)add(h,el('b',null,'P'+my.pos),' · '+P(${tqp('{0} point', '{0} points')},my.points));
    var box=$('mynews'),N=(o&&o.news)||[],n=el('div','mb');box.innerHTML='';if(!o){if(READY&&ON&&!ME){add(n,el('p',null,${tq('Sign in with Steam to see your season.')}),steamBtn());add(box,head2(${tq('News')}),n)}return}
    if(!N.length)add(n,el('p',null,${tq('Nothing yet.')}));
    N.slice(0,MOREN?99:6).forEach(function(x){var r=el('div','nw'),t=el('time',null,FDATE(x.at));add(r,t,el('div',null,x.text));if(x.amount)add(r,el('b',x.amount>0?'good':'badc',signed(x.amount)));n.appendChild(r)});
    if(N.length>6&&!MOREN)n.appendChild(moreBtn(${tq('Show more')},function(){MOREN=true;mySeason(ME_O)}));add(box,head2(${tq('News')}),n);
    var H=o.history||[],pb=$('mypast');pb.innerHTML='';if(H.length){var s3=el('section','sec'),OUT={up:${tq('Promoted')},down:${tq('Relegated')}};add(s3,head2(${tq('Past seasons')}),htable([${tq('Season')},${tq('Championship')},${tq('Place')},${tq('Points')},''],H.map(function(h){
      return [h.season,h.champName||h.champ,h.pos?'P'+h.pos+' / '+h.field:'–',String(h.points||0),OUT[h.outcome]||'']})));pb.appendChild(s3)}}
`;

/** The tab. name: the season's; words: [how a season works, a paragraph each]. */
export const seasonHtml = (esc, name, words) => `<section class="sec"><div class="ghd"><h2>${esc(t('Season'))} · ${esc(name)}</h2><span id="seash"></span></div>
    <div class="g2"><div class="scal" id="scal"></div><div class="cdt" id="scd"></div></div><p class="note">${esc(t('The days are in UTC.'))}</p></section>
  <div class="g2 half"><section class="sec" id="mynews"></section>
    <section class="sec"><div class="ghd"><h2>${esc(t('How a season works'))}</h2></div><div class="mb">${words.map((w) => `<p>${esc(w)}</p>`).join('')}</div></section></div><div id="mypast"></div>`;
