// /career: CAREER on the website (src/career.js, docs/career.md): the ladder from Rookie to World, this season's 13
// rounds, any championship's standings with its promotion and relegation places, the money (entry, service by the
// minute, crews, insurance, prizes), the sponsors and teams, the jobs, the legends; the signed-in driver's own career at
// the top. Driven in the app (the game's CAREER tab). Hidden for now, like LICENCES beside it (/career/licences): linked
// from nowhere, out of search engines (src/index.js).
//
// The look is LICENCES' (src/licencespage.js): black and white, hard edges, big condensed numbers, red for what
// matters. Money is euros, the career's own (never ACR Daily's credits).

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';
import { rulesOut } from './career.js';
import { CAREER, ROTATIONS, seasonAt } from './careerdata.js';
import { epochOf } from './careerhooks.js';

const SHOT = { Wales: 'wales', Greece: 'greece', Alsace: 'alsace', Sweden: 'sweden', 'Monte Carlo': 'monte-carlo' };
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const eur = (n) => `€${Math.round(n || 0).toLocaleString('en-US')}`;
const pct = (x) => `${Math.round(x * 100)} %`;

const CSS = `<style>
.cw{max-width:1200px}
.csub{display:flex;gap:0;border:1px solid #2b2b31;width:max-content;margin:0 0 14px}
.csub a{padding:9px 18px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#a1a1aa;text-decoration:none;border-right:1px solid #2b2b31}
.csub a:last-child{border-right:0}.csub a.on{background:#f4f4f5;color:#000}.csub a:hover:not(.on){background:#1c1c21;color:#f4f4f5}
.chero{position:relative;overflow:hidden;border:1px solid #2b2b31;background:#000;min-height:330px;display:grid;grid-template-columns:1fr 400px;gap:24px;padding:30px 30px 26px}
@media(max-width:900px){.chero{grid-template-columns:1fr}}
.chero .bg{position:absolute;inset:0;background-size:cover;background-position:center;opacity:.5}
.chero .bg:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#000 0%,rgba(0,0,0,.9) 40%,rgba(0,0,0,.45) 75%,rgba(0,0,0,.8) 100%)}
.chero .txt,.chero .mine{position:relative}
.kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.24em;color:#FF4655;text-transform:uppercase}
.chero h1{margin:8px 0 0;font:700 84px/.9 'Barlow Condensed',sans-serif;text-transform:uppercase}
.chero h1 span{display:block;font-size:22px;letter-spacing:.32em;color:#a1a1aa;margin-top:10px;font-weight:600}
.chero p{max-width:600px;color:#d4d4d8;font-size:16px;line-height:1.55;margin:16px 0 0}
.steps{display:flex;margin-top:20px;border:1px solid #2b2b31;width:max-content;max-width:100%;flex-wrap:wrap}
.steps div{padding:8px 14px;border-right:1px solid #2b2b31;font:600 13px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#a1a1aa;background:rgba(0,0,0,.6)}
.steps div:last-child{border-right:0}.steps b{color:#f4f4f5;margin-right:6px}
.mine{background:#f4f4f5;color:#000;padding:20px 22px;align-self:start}
.mine .k{font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:#52525b;text-transform:uppercase}
.mine h3{margin:6px 0 2px;font:700 34px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;color:#000}
.mine .sub{font:600 14px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.12em;color:#52525b;text-transform:uppercase}
.mine .nums{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin:16px 0 4px;border-top:2px solid #000;padding-top:12px}
.mine .nums b{display:block;font:700 30px/1 'Barlow Condensed',sans-serif}.mine .nums b.bad{color:#C8102E}.mine .nums b.up{color:#1E7A36}
.mine p{font-size:14px;color:#3f3f46;margin:10px 0 0;line-height:1.45}
.mine .steam{margin-top:12px}
.sec{margin:30px 0 0}.sec>h2{font:700 30px/1 'Barlow Condensed',sans-serif;letter-spacing:.04em;text-transform:uppercase;margin:0 0 4px}
.sec>.lead{color:#a1a1aa;font-size:15px;margin:0 0 14px;max-width:860px;line-height:1.5}
.ladder{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}
@media(max-width:1000px){.ladder{grid-template-columns:repeat(2,1fr)}}
.tier{background:#000;border:1px solid #2b2b31;padding:16px 16px 14px;position:relative}
.tier .n{font:700 46px/1 'Barlow Condensed',sans-serif;color:#FF4655}
.tier h3{margin:2px 0 0;font:700 24px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.tier .lic{font:600 12px/1.3 'Barlow Condensed',sans-serif;letter-spacing:.14em;color:#85858e;text-transform:uppercase;margin-top:4px}
.tier .fmt{margin:10px 0;font-size:13px;color:#d4d4d8;line-height:1.5;border-top:1px solid #2b2b31;padding-top:10px}
.tier .ch{margin-top:10px}.tier .ch b{display:block;font:700 17px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em}
.tier .ch i{display:block;font-style:normal;font-size:12px;color:#a1a1aa;line-height:1.45}
.tier .side{font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.2em;color:#FF4655;text-transform:uppercase}
.cal{display:grid;grid-template-columns:repeat(13,1fr);gap:4px}
@media(max-width:900px){.cal{grid-template-columns:repeat(5,1fr)}}
.rd{background:#000;border:1px solid #2b2b31;padding:10px 8px;min-height:92px;position:relative;overflow:hidden}
.rd .w{font:700 26px/1 'Barlow Condensed',sans-serif}.rd .r{font:600 13px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;margin-top:4px}
.rd .d{font-size:11px;color:#85858e;margin-top:4px}.rd.past{opacity:.45}.rd.now{background:#f4f4f5;color:#000;border-color:#f4f4f5}.rd.now .d{color:#3f3f46}
.rd.fin{border-color:#FF4655}.rd .f{position:absolute;right:6px;top:6px;font:700 10px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;color:#FF4655}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.chips button{background:#000;color:#a1a1aa;border:1px solid #2b2b31;padding:8px 12px;font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;cursor:pointer}
.chips button.on{background:#f4f4f5;color:#000;border-color:#f4f4f5}
table.cst{width:100%;border-collapse:collapse;font-size:14px}
table.cst th{text-align:left;font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e;padding:8px;border-bottom:1px solid #2b2b31}
table.cst td{padding:8px;border-bottom:1px solid #1c1c21}table.cst .r{text-align:right}
table.cst tr.up td:first-child{box-shadow:inset 4px 0 #30d158}table.cst tr.down td:first-child{box-shadow:inset 4px 0 #FF4655}
table.cst tr.me td{background:#1c1c21}
.zl{display:flex;gap:16px;font-size:13px;color:#a1a1aa;margin-top:10px}.zl i{display:inline-block;width:10px;height:10px;margin-right:6px}
.money{display:grid;grid-template-columns:1.4fr 1fr;gap:16px}@media(max-width:900px){.money{grid-template-columns:1fr}}
table.mt{width:100%;border-collapse:collapse;font-size:14px;background:#000;border:1px solid #2b2b31}
table.mt th,table.mt td{padding:8px 10px;border-bottom:1px solid #1c1c21;text-align:right}table.mt th:first-child,table.mt td:first-child{text-align:left}
table.mt th{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#85858e}
.box{background:#000;border:1px solid #2b2b31;padding:16px 18px}.box h4{margin:0 0 6px;font:700 18px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.box p,.box li{font-size:14px;color:#d4d4d8;line-height:1.5}.box ul{margin:6px 0 0;padding-left:18px}.box+.box{margin-top:10px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:8px}
.sp{background:#000;border:1px solid #2b2b31;padding:14px 16px;border-top:4px solid var(--c)}
.sp b{display:block;font:700 20px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em}
.sp .o{font-size:14px;color:#d4d4d8;margin:6px 0}.sp .t{font-size:12px;color:#a1a1aa;line-height:1.5}
.sp .q{font:600 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#85858e;margin-top:8px}
.legends{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px}
.leg{background:#000;border:1px solid #2b2b31;padding:12px 14px}.leg .s{font:600 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;color:#85858e;text-transform:uppercase}
.leg ol{margin:8px 0 0;padding-left:22px;font-size:14px}
.note{color:#85858e;font-size:13px}
</style>`;

/** The page. now: the time (the season and week drawn); on: CAREER open on the server (else: "opens soon"). */
export function careerPage(env, now = Date.now(), on = true) {
  const R = rulesOut();
  const epoch = epochOf(env);
  const s = seasonAt(Math.max(now, epoch), epoch);
  const rot = ROTATIONS[s.quarter];
  const rally = rot[s.week - 1];
  const champs = Object.fromEntries(R.champs.map((c) => [c.key, c]));
  const tierName = Object.fromEntries(R.tiers.map((x) => [x.id, t(x.name)]));

  const ladder = R.tiers.map((x, i) => {
    const side = (k, label) => {
      const c = champs[`${x.id}-${k}`];
      return `<div class="ch"><div class="side">${label}</div><b>${esc(c.name)}</b><i>${c.cars.map((v) => `${esc(v.name)} · ${eur(v.price)}`).join('<br>')}</i></div>`;
    };
    return `<div class="tier"><div class="n">${i + 1}</div><h3>${esc(t(x.name))}</h3>
      <div class="lic">${x.licence ? esc(t('Licence: {0}', t(x.name))) : esc(t('No licence needed'))}</div>
      <div class="fmt">${esc(t('{0} stages · up to {1} km a round', x.format.stages, x.format.maxKm))}<br>
        ${esc(x.finale.days > 1 ? t('Finale: {0} stages over {1} days', x.finale.stages, x.finale.days) : t('Finale: {0} stages in a day', x.finale.stages))}<br>
        ${esc(t('Entry {0} · prize money {1} a round', eur(x.entry), eur(x.purse)))}</div>
      ${side('m', t('Modern'))}${side('h', t('Historic'))}</div>`;
  }).join('');

  const cal = rot.map((r, i) => {
    const w = i + 1, starts = s.starts + i * 7 * 86400000;
    const cls = w < s.week ? ' past' : w === s.week && now >= epoch ? ' now' : '';
    return `<div class="rd${cls}${w === CAREER.weeks ? ' fin' : ''}">${w === CAREER.weeks ? `<span class="f">${esc(t('Finale'))}</span>` : ''}
      <div class="w">${w}</div><div class="r">${esc(t(r))}</div><div class="d" data-t="${starts}"></div></div>`;
  }).join('');

  const crews = Object.entries(R.crews).map(([k, c]) => [k, { privateer: t('Privateer'), semipro: t('Semi-pro crew'), works: t('Works crew') }[k], c]);
  const moneyRows = R.tiers.map((x) => `<tr><td>${esc(t(x.name))}</td><td>${eur(x.entry)}</td><td>${eur(x.purse)}</td>
    <td>${crews.map(([k]) => eur(x.service[k])).join(' / ')}</td><td>${eur(x.crew.semipro)} / ${eur(x.crew.works)}</td><td>${eur(x.insurance)}</td><td>${eur(x.overdraft)}</td></tr>`).join('');

  const sponsors = R.sponsors.map((x) => `<div class="sp" style="--c:${esc(x.color)}"><b>${esc(x.name)}</b>
    <div class="o">${esc(x.objective)}</div>
    <div class="t">${esc(x.bonus ? t('Retainer {0} a round · bonus {1} each time', eur(x.retainer), eur(x.bonus)) : t('Retainer {0} a round', eur(x.retainer)))}${x.goalBonus ? '<br>' + esc(t('Season goal: {0}', eur(x.goalBonus))) : ''}</div>
    <div class="q">${esc(t('From {0}', tierName[x.tier]))}${x.rep ? ' · ' + esc(t('reputation {0}', x.rep)) : ''}</div></div>`).join('');
  const terms = R.teamTerms;
  const teams = R.teams.map((x) => `<div class="sp" style="--c:${esc(x.color)}"><b>${esc(x.name)}</b>
    <div class="o">${esc(x.make)}</div><div class="t">${x.champs.map((k) => esc(champs[k] ? champs[k].name : k)).join(' · ')}</div></div>`).join('');

  const jobs = R.jobs.map((j) => `<li>${esc(j.name)}: <b>${eur(j.pay)}</b></li>`).join('');
  const shot = SHOT[rally] ? `/career/shot/${SHOT[rally]}.webp` : '/remix/banner.webp';

  return shell(t('Career') + ' · ACR Daily', `${CSS}
  <div class="cw">
  <nav class="csub"><a class="on" href="/career">${esc(t('Career'))}</a><a href="/career/licences">${esc(t('Licences'))}</a></nav>
  <div class="chero"><div class="bg" style="background-image:url(${shot})"></div>
    <div class="txt"><div class="kick">${esc(t('Career'))} · ${esc(s.name)} · ${esc(t('Week {0} of {1}', s.week, CAREER.weeks))}</div>
      <h1>${esc(t('From Rookie to World'))}<span>${esc(t('Your own money · your own car'))}</span></h1>
      <p>${esc(t('Four seasons a year, a round every week. Start in a Rookie championship with {0} of savings, buy or rent a car, pay the entry and the Service Park by the minute, and keep the damage you bring home. The top of each championship goes up a tier at the season\'s end, with its licence; the bottom goes down.', eur(R.startMoney)))}</p>
      <div class="steps"><div><b>4</b>${esc(t('Seasons a year'))}</div><div><b>13</b>${esc(t('Rounds'))}</div><div><b>5</b>${esc(t('Tiers'))}</div><div><b>10</b>${esc(t('Championships'))}</div></div>
      <p style="font-size:14px;color:#a1a1aa">${esc(t('Driven in the app: the game\'s CAREER tab.'))}${on ? '' : ' ' + esc(t('CAREER opens soon.'))}</p></div>
    <div class="mine" id="mine"><div class="k">${esc(t('Your career'))}</div><p>${esc(t('Loading…'))}</p></div></div>

  <section class="sec"><h2>${esc(t('The ladder'))}</h2>
    <p class="lead">${esc(t('Five tiers, each with a Modern and a Historic championship. At the season\'s end the top {0} go up (with the next licence: LICENCES), the bottom {1} go down. A driver needs {2} rounds to be classified.', pct(R.up), pct(R.down), R.minRounds))}</p>
    <div class="ladder">${ladder}</div></section>

  <section class="sec"><h2>${esc(t('This season'))} · ${esc(s.name)}</h2>
    <p class="lead">${esc(t('Each round is open all week, the same stages for both championships of a tier, hidden until you drive them. Round 13 is the Season Finale: more stages, double prize money.'))}</p>
    <div class="cal">${cal}</div></section>

  <section class="sec"><h2>${esc(t('Standings'))}</h2>
    <div class="chips" id="chips"></div><div id="table"><div class="note">${esc(t('Loading…'))}</div></div>
    <div class="zl"><span><i style="background:#30d158"></i>${esc(t('Promotion'))}</span><span><i style="background:#FF4655"></i>${esc(t('Relegation'))}</span></div></section>

  <section class="sec"><h2>${esc(t('The money'))}</h2>
    <p class="lead">${esc(t('Everything costs: the entry, the crew, the insurance, every minute at the Service Park (an hour at most), the recovery truck after a retirement, and the garage between rallies. Prize money, start money, sponsors, a team\'s budget, the weekly jobs and your licences pay. Below zero is an overdraft, with {0} interest a week.', pct(R.econ.interest)))}</p>
    <div class="money"><div><table class="mt"><tr><th>${esc(t('Tier'))}</th><th>${esc(t('Entry'))}</th><th>${esc(t('Prize money'))}</th>
      <th>${esc(t('Service / min'))}</th><th>${esc(t('Crew / round'))}</th><th>${esc(t('Insurance'))}</th><th>${esc(t('Overdraft'))}</th></tr>${moneyRows}</table>
      <p class="note">${esc(t('Service a minute: privateer / semi-pro crew / works crew. Crew a round: semi-pro / works. The Finale\'s entry is {0}× and its prize money {1}×.', R.econ.finaleEntry, R.econ.finalePurse))}</p></div>
      <div><div class="box"><h4>${esc(t('Crews'))}</h4><ul>${crews.map(([, name, c]) => `<li><b>${esc(name)}</b>: ${esc(t('service time {0}, the garage {1}', pct(c.service), pct(c.garage)))}</li>`).join('')}</ul></div>
        <div class="box"><h4>${esc(t('Insurance'))}</h4><p>${esc(t('A premium each round; the insurer pays {0} of a garage bill above the excess ({1} × the tier).', pct(R.insurance.share), eur(R.insurance.excess)))}</p></div>
        <div class="box"><h4>${esc(t('Season prizes'))}</h4><p>${R.econ.seasonPrizes.map((p, i) => `P${i + 1} ${eur(p)}`).join(' · ')} ${esc(t('(× the tier)'))}<br>${esc(t('Promotion {0} · a licence {1}', eur(R.econ.promotion), eur(R.econ.licence)))}</p></div>
        <div class="box"><h4>${esc(t('Weekly jobs'))}</h4><ul>${jobs}</ul></div></div></div></section>

  <section class="sec"><h2>${esc(t('Sponsors'))}</h2>
    <p class="lead">${esc(t('A sponsor pays a retainer each round you start, a bonus each time you meet its objective, and more at the season\'s end if you reach its goal. More slots on the car as you go up.'))}</p>
    <div class="cards">${sponsors}</div></section>

  <section class="sec"><h2>${esc(t('Teams'))}</h2>
    <p class="lead">${esc(t('A supported team gives a budget for the season (spent before your own money: entries, service, repairs) and a podium bonus; a works team also lends its car and pays a salary, if you meet its target. Reputation opens the doors: supported from {0}, works from {1} in Rookie.', terms.supported.rep[0], terms.works.rep[0]))}</p>
    <div class="cards">${teams}</div></section>

  <section class="sec"><h2>${esc(t('Sanctioned events'))}</h2>
    <p class="lead">${esc(t('An organizer can sanction their own rally for a tier: the tier\'s cars and its rules, an entry fee they choose. Career drivers pay it from their career money; with four finishers or more the prize money is most of the fees and a bonus from ACR Daily.'))}</p></section>

  <section class="sec"><h2>${esc(t('Legends'))}</h2><div class="legends" id="legends"><div class="note">${esc(t('The World podiums, season by season.'))}</div></div></section>
  </div>`, `
  var CH=${JSON.stringify(R.champs.map((c) => ({ key: c.key, name: c.name, tier: c.tier }))).replace(/</g, '\\u003c')},TN=${JSON.stringify(tierName).replace(/</g, '\\u003c')};
  var ON=${on ? 'true' : 'false'},SEL=null;
  function eur(n){n=Math.round(n||0);return (n<0?'-':'')+'€'+Math.abs(n).toLocaleString('en-US')}
  [].forEach.call(document.querySelectorAll('.rd .d'),function(d){d.textContent=FDATE(+d.getAttribute('data-t'))});
  function mine(o){var b=$('mine');b.innerHTML='';add(b,el('div','k',${tq('Your career')}));
    if(!ME){add(b,el('p',null,${tq('Sign in to see your championship, your money and your place.')}),steamBtn());return}
    if(!o||!o.started){add(b,el('h3',null,ME.name||''),el('p',null,${tq('Not started yet. Start it in the app: the game\'s CAREER tab, Modern or Historic.')}));return}
    var m=o.me,row=(o.standings||[]).filter(function(r){return r.me})[0];
    add(b,el('h3',null,m.champName),el('div','sub',(TN[m.tier]||m.tierName)+' · '+o.season.name+' · '+F(${tq('Week {0}')},o.season.week)));
    var n=el('div','nums');
    add(n,add(el('div'),el('div','k',${tq('Money')}),el('b',m.money<0?'bad':null,eur(m.money))),
      add(el('div'),el('div','k',${tq('Reputation')}),el('b',null,String(m.rep))),
      add(el('div'),el('div','k',${tq('Place')}),el('b',row&&row.zone==='up'?'up':row&&row.zone==='down'?'bad':null,row?'P'+row.pos:'–')));b.appendChild(n);
    var car=(o.cars||[]).filter(function(c){return c.active})[0];
    add(b,el('p',null,(car?car.name:${tq('No car yet')})+' · '+m.repLevel+(o.round?' · '+o.round.name:'')));SEL=SEL||m.champ}
  function chips(){var c=$('chips');c.innerHTML='';CH.forEach(function(x){var b=el('button',x.key===SEL?'on':'',x.name);b.title=TN[x.tier];
    b.onclick=function(){SEL=x.key;chips();table()};c.appendChild(b)})}
  function table(){var box=$('table');box.innerHTML='';add(box,el('div','note',${tq('Loading…')}));
    api('/api/career/standings?champ='+SEL).then(function(j){box.innerHTML='';
      if(!j.standings.length){add(box,el('div','note',${tq('No one has driven a round of this season yet.')}));return}
      var tb=el('table','cst'),h=el('tr');add(h,el('th',null,'#'),el('th',null,${tq('Driver')}));
      j.rounds.forEach(function(r){add(h,el('th','r',String(r.week)))});add(h,el('th','r',${tq('Wins')}),el('th','r',${tq('Points')}));tb.appendChild(h);
      j.standings.forEach(function(x){var tr=el('tr',(x.zone||'')+(ME&&ME.steamId===x.steamId?' me':'')),d=el('td');driverName(d,x);
        add(tr,el('td',null,String(x.pos)),d);j.rounds.forEach(function(r){var c=(x.cells||{})[r.week];add(tr,el('td','r',c?(c.dnf?'DNF':String(c.pts)):''))});
        add(tr,el('td','r',String(x.wins||0)),el('td','r',String(x.points)));tb.appendChild(tr)});
      var w=el('div');w.style.overflowX='auto';w.appendChild(tb);box.appendChild(w)},
      function(e){box.innerHTML='';add(box,el('div','note',ON?e.message:${tq('CAREER opens soon.')}))})}
  function legends(L){var box=$('legends');if(!L||!L.length)return;box.innerHTML='';var by={};
    L.forEach(function(r){var k=r.season+' · '+(r.champ==='world-h'?${tq('Historic')}:${tq('Modern')});(by[k]=by[k]||[]).push(r)});
    Object.keys(by).forEach(function(k){var c=el('div','leg'),ol=el('ol');add(c,el('div','s',k));by[k].forEach(function(r){var li=el('li');driverName(li,r);ol.appendChild(li)});c.appendChild(ol);box.appendChild(c)})}
  account().then(function(){return ON?api('/api/career'):null}).then(function(o){mine(o);if(o)legends(o.legends)},function(){mine(null)})
    .then(function(){SEL=SEL||'rookie-m';chips();table()});
  `, env);
}
