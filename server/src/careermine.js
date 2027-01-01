// A driver's own ROAD TO PRO on the website (the user, 1 Jan 2027: "I WANT FULL FUNCTIONALITY"): everything of the app's CAREER but the driving.
// Parts of careerpage.js's page, its styles and its script (it calls mdraw() with every /api/career answer; the garage is its own, gdraw):
//   #myseason   my rallies and the off weeks' side events, with my results and the historic car to borrow; the news; past seasons
//   #mysponsor  the season's three offers to sign, or the sponsor with its target and the rival
//   #myint      an interview's questions, answered
//   #mymoney    what is in hand, the season's in and out, the last payments
//   [data-buy]  a new car bought (the dealer's cards and a car's own view); [data-pack] a pack bought, then opened (openPack)
// Every price is paid on a second press (sure.js). The calls and their rules are the app's: career.js careerApi.
import { tq, tqp } from './i18n.js';

export const MINE_CSS = `
.todo{list-style:none;margin:12px 0 0;padding:0}.todo li{border-top:1px solid #2b2b31}.todo a{display:flex;justify-content:space-between;gap:10px;padding:11px 0;color:#f4f4f5;text-decoration:none;font-size:15px;font-weight:600}.todo a::after{content:'›';color:#FF4655;font-size:20px;line-height:1}.todo a:hover{color:#fff;text-decoration:underline}
.mb{background:#000;border:1px solid #2b2b31;padding:14px 16px}.mb+.mb{margin-top:12px}.mb h3{margin:0;font:700 24px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;color:#fff}.mb p{margin:6px 0 0;font-size:14px;color:#a1a1aa;line-height:1.5}.mb .good,.good{color:#30D158}.mb .bad,.badc{color:#FF453A}
.mgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:12px}.mgrid .mb+.mb{margin-top:0}
.mr{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:11px 0;border-top:1px solid #1c1c21}.mr:first-child{border-top:0;padding-top:0}.mr:last-child{padding-bottom:0}.mr .no{font:700 24px/1 'Barlow Condensed',sans-serif;color:#63636b;text-align:center}
.mr .nm,.mr .nm a{font:700 19px/1.15 'Barlow Condensed',sans-serif;color:#fff;text-decoration:none}.mr .nm a:hover{text-decoration:underline}.mr .wh{font-size:13px;color:#a1a1aa;margin-top:2px;line-height:1.4}.mr .rs{text-align:right;font:700 20px/1.1 'Barlow Condensed',sans-serif;color:#fff}.mr .rs.good{color:#30D158}.mr .rs.badc{color:#FF453A}.mr .rs small{display:block;font:500 12px/1.3 Barlow,sans-serif;color:#a1a1aa;margin-top:2px}
.mr .xb{margin-top:8px}.mr.now .no{color:#30D158}.mr.old .nm,.mr.old .nm a{color:#a1a1aa}
.nw{display:grid;grid-template-columns:62px minmax(0,1fr) auto;gap:12px;padding:9px 0;border-top:1px solid #1c1c21;font-size:14px;line-height:1.45;color:#d4d4d8}.nw:first-child{border-top:0;padding-top:0}.nw time{color:#85858e;font-size:13px}.nw b{white-space:nowrap}.nw.pay{grid-template-columns:62px minmax(0,1fr) auto}.nw small{color:#85858e}
.ofs{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.of1{background:#000;border:1px solid #2b2b31;border-top:4px solid var(--c);padding:14px 16px;display:flex;flex-direction:column}.of1 .logo{display:block;width:170px;max-width:100%;height:auto;margin:6px 0 4px}.of1 .big{font:700 34px/1 'Barlow Condensed',sans-serif;color:#fff;margin-top:6px}
.of1 dl{margin:12px 0 14px}.of1 dl div{display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-top:1px solid #1c1c21;font-size:14px;color:#d4d4d8}.of1 dt,.of1 dd{margin:0}.of1 dd{font-weight:700;color:#30D158}.of1 .btn{margin-top:auto;text-align:center;justify-content:center}
.kk{font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.18em;color:#85858e;text-transform:uppercase}.mbig{font:700 38px/1.05 'Barlow Condensed',sans-serif;color:#fff;margin-top:8px;overflow-wrap:anywhere}.mbig.sm{font-size:26px}.mbig a{color:inherit;text-decoration-thickness:1px}
.iq{border:0;margin:0;padding:16px 0 0}.iq+.iq{border-top:1px solid #2b2b31;margin-top:16px}.iq legend{padding:0;font:700 22px/1.2 'Barlow Condensed',sans-serif;color:#fff;float:left;width:100%;margin-bottom:10px}.iq legend+*{clear:both}
.ia{display:grid;grid-template-columns:20px minmax(0,1fr);gap:4px 10px;align-items:start;padding:12px;border:1px solid #2b2b31;margin-top:8px;cursor:pointer;color:#f4f4f5;font-size:15px;line-height:1.4}.ia:hover{border-color:#71717a}.ia:has(input:checked){border-color:#f4f4f5;background:#1c1c21}.ia input{margin:3px 0 0;width:17px;height:17px;accent-color:#E30613}.ia span{font:600 15px/1.4 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:#f4f4f5}.ia small{grid-column:2;font-size:13px;color:#a1a1aa}
.mcells{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:12px}.mcells .mb+.mb{margin-top:0}.mcells b{display:block;margin-top:7px;font:700 30px/1 'Barlow Condensed',sans-serif;color:#fff}.fl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 10px;padding:7px 0;font-size:14px;color:#d4d4d8}.fl i{grid-column:1/-1;height:5px;background:#1c1c21}.fl i s{display:block;height:5px;background:var(--b)}
.mmore{margin-top:12px}.pko{margin-top:12px}.pko .btn,.pko .xb{width:100%;justify-content:center;padding-left:6px;padding-right:6px;box-sizing:border-box;text-align:center}.pko .odds{margin-top:8px;font-size:12px;color:#a1a1aa;line-height:1.5}.pa .bb{background:#E30613;border-color:#E30613;color:#fff}.pa .bb:disabled{background:#000;border-color:#3f3f46;color:#85858e;cursor:default;opacity:1}
.buyb{margin:12px 0 10px;padding:12px;background:#1c1c21}.buyb p{margin:0 0 8px;font-size:14px;color:#d4d4d8}.buyb .btn+p{margin:10px 0 0;color:#a1a1aa;font-size:13px}
/* a pack opened: the whole window; it waits, tears, its cards come out face down and are turned one by one */
.pov{position:fixed;inset:0;z-index:900;background:radial-gradient(circle at 50% 42%,#26262d 0,#0b0b0e 62%,#050506 100%);overflow:hidden auto;display:flex;flex-direction:column;align-items:center;color:#fff;text-align:center;overscroll-behavior:contain}
.pov>h2{margin:22px 16px 0;font:700 30px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;text-transform:uppercase}.pov .hint{margin:8px 16px 0;color:#d4d4d8;font-size:15px;min-height:22px}
.pstage{position:relative;overflow-x:clip;flex:1 0 auto;width:100%;display:flex;align-items:center;justify-content:center;min-height:420px}.pbag{position:relative;width:min(62vw,290px);aspect-ratio:570/840;border:0;background:none;padding:0;cursor:pointer;animation:pdrop .7s cubic-bezier(.3,1.4,.5,1) both,pbob 2.4s .8s ease-in-out infinite}.pbag img{position:absolute;inset:0;width:100%;height:100%}
.pglow{position:absolute;left:50%;top:50%;width:min(150vw,760px);aspect-ratio:1;transform:translate(-50%,-50%);pointer-events:none;opacity:.35;animation:pspin 40s linear infinite}.pbag:focus-visible,.pcd:focus-visible{outline:3px solid #fff;outline-offset:6px}
.torn .pbag{pointer-events:none;animation:pfall 1.15s .3s cubic-bezier(.6,0,.9,.5) both}.torn .pbag .tp1{animation:ptear .75s cubic-bezier(.3,0,.4,1) both;transform-origin:93% 10%}.torn .pglow{animation:pflash 1.5s ease-out both}
.pcs{display:flex;flex-wrap:wrap;gap:16px;justify-content:center;padding:18px 14px;width:100%;box-sizing:border-box;max-width:1240px;perspective:1400px}.pcd{position:relative;width:min(42vw,216px);aspect-ratio:495/705;border:0;padding:0;background:none;cursor:pointer;animation:prise .7s cubic-bezier(.2,1.2,.4,1) both;color:#fff}
.pcd .in{position:absolute;inset:0;transform-style:preserve-3d;transition:transform .55s cubic-bezier(.3,1.3,.5,1)}.pcd.on .in{transform:rotateY(180deg)}.pcd .pf1{position:absolute;inset:0;backface-visibility:hidden;-webkit-backface-visibility:hidden;background-size:100% 100%}.pcd .fc{transform:rotateY(180deg);container-type:inline-size}.pcd:not(.on):hover .in{transform:translateY(-8px)}
.pcd.on.hot::before{content:'';position:absolute;inset:-45%;background:var(--g) center/contain no-repeat;animation:phot .9s ease-out both;pointer-events:none}.fc>*{position:absolute;left:8%;right:8%;text-align:center;font-family:'Barlow Condensed',sans-serif;font-weight:700;line-height:1.05}
.fc .f1{top:6%;left:11%;right:auto;font-size:17cqi;color:var(--ink)}.fc .f2{top:8%;right:12%;left:auto;font-size:6.2cqi;letter-spacing:.06em;color:var(--ink);text-align:right;text-transform:uppercase}.fc .f3{top:24%;height:36%;left:5%;right:5%;background:center/cover no-repeat}.fc .f3.ic{background-size:contain;top:22%;height:34%}.fc .f4{top:63.5%;font-size:9cqi;text-transform:uppercase;color:#fff;text-shadow:0 1px 3px #000}.fc .f5{top:75.5%;font-size:7.4cqi;font-weight:600;line-height:1.18;color:#f4f4f5;text-shadow:0 1px 3px #000}.fc .f5.lg{font-size:6.3cqi}
.pend{padding:6px 16px 30px;display:flex;gap:10px;flex-wrap:wrap;justify-content:center;align-items:center}.pend .cr{flex-basis:100%;text-align:center}
@keyframes pdrop{from{transform:translateY(-110vh) rotate(-9deg)}to{transform:none}}@keyframes pbob{0%,100%{transform:none}35%{transform:translateY(-8px) rotate(-1.4deg)}50%{transform:rotate(1.6deg)}62%{transform:rotate(-1.4deg) scale(1.02)}}@keyframes pspin{to{transform:translate(-50%,-50%) rotate(360deg)}}
@keyframes ptear{0%{transform:none}55%{transform:rotate(27deg) translate(4px,20px)}100%{transform:rotate(60deg) translate(120px,-160px);opacity:0}}@keyframes pfall{0%{transform:none}30%{transform:translateY(-14px) scale(1.04)}100%{transform:translateY(90vh) rotate(8deg);opacity:0}}@keyframes pflash{0%{opacity:.4;transform:translate(-50%,-50%) scale(.7)}35%{opacity:1;transform:translate(-50%,-50%) scale(1.4)}100%{opacity:.18;transform:translate(-50%,-50%) scale(1)}}
@keyframes prise{from{transform:translateY(60vh) scale(.6) rotate(8deg);opacity:0}to{transform:none;opacity:1}}@keyframes phot{0%{opacity:0;transform:scale(.4)}50%{opacity:1;transform:scale(1.1)}100%{opacity:.45;transform:scale(1)}}
@media(prefers-reduced-motion:reduce){.pov *,.pov *::before{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important;transition-duration:.01s!important}}
@media(max-width:600px){.mbig{font-size:32px}.mcells b{font-size:23px}.mcells .mb{padding:12px 10px}.nw{grid-template-columns:48px minmax(0,1fr) auto;gap:9px}.pcs{gap:12px;padding:12px 8px}.pov>h2{font-size:25px;margin-top:16px}}
`;

/** The script's part. It uses careerpage.js's own: el, add, api, toast, sure, eur, F, P, FDATE, carPic, credit, logo, PA, PH, TC, TN, DCM, ME, ME_O, READY. */
export const mineJs = () => `
  // ---- my own career (src/careermine.js)
  var LN={start:${tq('Savings')},finish:${tq('Sponsor: finish')},target:${tq('Sponsor: target')},rival:${tq('Sponsor: rival')},prize:${tq('Prize money')},season:${tq('Season prize')},promotion:${tq('Promotion')},licence:${tq('Licence')},bonus:${tq('Better contract')},
    pack:${tq('Packs opened')},packcash:${tq('Cash from packs')},medal:${tq('Licence medal')},rent:${tq('Car borrowed')},goldlicence:${tq('Gold licence')},side:${tq('Side event')},sale:${tq('Car sold')},service:${tq('Service Park')},garage:${tq('Garage')},recovery:${tq('Recovery truck')},
    car:${tq('Car bought')},press:${tq('Interview')},auction:${tq('Won at auction')},commission:${tq('Auction house commission')}};
  var ANS={},MOREN=false,MOREP=false;
  function career(path,body,b,text,then){b.disabled=true;return api('/api/career/'+path,body).then(function(o){b.disabled=false;mine(o);shopMe(o);if(text)toast(text);if(then)then(o)},
      function(e){b.disabled=false;if(e.status===401)toast(${tq('Sign in with Steam first.')},true);else toast(e.message)})}
  function signed(n){return (n>0?'+':'')+eur(n)}
  function kk(t){return el('div','kk',t)}
  function days(a,b){return FDATE(a)+' – '+FDATE(b-1)}
  function head2(t,more){var h=el('div','ghd');add(h,el('h2',null,t));if(more)h.appendChild(more);return h}
  function moreBtn(text,fn){var b=el('button','xb mmore',text);b.type='button';b.onclick=fn;return b}
  // what waits for me, in the box YOUR CAREER
  function todoList(o){var L=[],live=o.round;if(live&&live.me&&live.me.status&&live.me.status!=='running')live=null;
    if(live)L.push(['/e/'+live.eventId,F(${tq('{0} is live. Drive it in the app.')},live.name)]);
    if(o.sponsor&&(o.sponsor.offers||[]).length)L.push(['#sponsor',${tq('Pick your sponsor')}]);
    if(!(o.cars||[]).some(function(c){return c.active}))L.push(['#garage',${tq('Get a car to race')}]);
    if(o.press&&(o.press.open||[]).length)L.push(['#sponsor/interview',${tq('Answer your interview')}]);
    if(!L.length)return null;var u=el('ul','todo');L.forEach(function(x){var li=el('li'),a=el('a',null,x[1]);a.href=x[0];li.appendChild(a);u.appendChild(li)});return u}

  // SEASON: my rallies and side events by date
  function mySeason(o){var box=$('myseason');box.innerHTML='';var s=el('section','sec'),b=el('div','mb'),now=Date.now(),my=(o.standings||[]).filter(function(r){return r.me&&r.rounds})[0];
    s.appendChild(head2(${tq('Your season')},my?add(el('span'),el('b',null,'P'+my.pos),' · '+F(${tq('{0} points')},my.points)):null));
    var L=(o.calendar||[]).map(function(c){return {at:c.opens,c:c}}).concat((o.sides||[]).map(function(x){return {at:x.opens,x:x}}));L.sort(function(a,b){return a.at-b.at});
    L.forEach(function(q){var c=q.c||q.x,me=c.me||{},on=c.status==='open',r=el('div','mr'+(on?' now':c.closes<now?' old':'')),d=el('div'),nm=el('div','nm'),rs=el('div','rs'),txt='',sm='',cls='';
      var a=c.eventId?el('a',null,q.c?c.rally:c.title+' · '+c.rally):el('span',null,q.c?c.rally:c.title+' · '+c.rally);if(c.eventId)a.href='/e/'+c.eventId;nm.appendChild(a);if(q.c&&c.finale)nm.appendChild(document.createTextNode(' · '+${tq('Season Finale')}));
      add(d,nm,el('div','wh',days(c.opens,c.closes)+' · '+P(${tqp('{0} stage', '{0} stages')},c.stages)+(q.x&&c.pay?' · '+c.pay:'')));
      if(me.status==='dnf'){txt='DNF';cls='badc'}else if(me.pos){txt='P'+me.pos;cls=me.pos<=3?'good':''}else if(me.status==='running'){txt=${tq('Running')};cls='good'}else if(me.status==='finished'){txt=${tq('Finished')};cls='good'}else if(on){txt=${tq('Live')};cls='good'}else if(c.closes<now)txt='–';
      if(q.c&&me.status==='running')sm=F(${tq('{0} of {1} stages')},me.done||0,c.stages);else{var bits=[];if(me.points&&me.points.pts!=null)bits.push(F(${tq('{0} points')},me.points.pts));if(me.earned)bits.push(eur(me.earned));sm=bits.join(' · ')}
      rs.textContent=txt;if(cls)rs.classList.add(cls);if(sm)rs.appendChild(el('small',null,sm));
      if(q.x&&c.car&&c.closes>now&&!me.status){var h=c.car.have;add(d,el('div','wh',F(${tq('Car: {0}')},c.car.name)+(h?' · '+${tq('in your garage')}:'')));
        if(!h){var bb=el('button','xb',F(${tq('Borrow it: {0} an event')},eur(c.car.rent)));bb.type='button';bb.onclick=function(){career('car/borrow',{car:c.car.id},bb,F(${tq('The {0} is in your garage.')},c.car.name))};d.appendChild(bb)}}
      add(r,el('div','no',q.c?(c.finale?'F':String(c.no)):'·'),d,rs);b.appendChild(r)});
    if(!L.length)add(b,el('p',null,${tq('No rallies yet.')}));s.appendChild(b);
    s.appendChild(add(el('p','note'),${tq('You drive in the app. Everything else works here too.')}));box.appendChild(s);
    // the news
    var N=o.news||[],s2=el('section','sec'),n=el('div','mb');s2.appendChild(head2(${tq('News')}));if(!N.length)add(n,el('p',null,${tq('Nothing yet.')}));
    N.slice(0,MOREN?99:6).forEach(function(x){var r=el('div','nw'),t=el('time',null,FDATE(x.at));add(r,t,el('div',null,x.text));if(x.amount)add(r,el('b',x.amount>0?'good':'badc',signed(x.amount)));n.appendChild(r)});
    if(N.length>6&&!MOREN)n.appendChild(moreBtn(${tq('Show more')},function(){MOREN=true;mySeason(ME_O)}));s2.appendChild(n);box.appendChild(s2);
    var H=o.history||[];if(H.length){var s3=el('section','sec'),OUT={up:${tq('Promoted')},down:${tq('Relegated')}};add(s3,head2(${tq('Past seasons')}),htable([${tq('Season')},${tq('Championship')},${tq('Place')},${tq('Points')},''],H.map(function(h){
      return [h.season,h.champName||h.champ,h.pos?'P'+h.pos+' / '+h.field:'–',String(h.points||0),OUT[h.outcome]||'']})));box.appendChild(s3)}}

  // SPONSOR: three offers, or the one signed with its target and my rival
  var OFC={safe:'#30D158',fair:'#5BA8FF',bold:'#FF4655'},OFN={safe:${tq('Safe')},fair:${tq('Fair')},bold:${tq('Bold')}};
  function pays(p){var d=el('dl');[[${tq('Target met')},p.target],[${tq('Rival beaten')},p.rival],[${tq('Each finish')},p.finish]].forEach(function(x){d.appendChild(add(el('div'),el('dt',null,x[0]),el('dd',null,signed(x[1]))))});return d}
  function secs(ms){var s=Math.abs(ms)/1000;return s>=60?Math.floor(s/60)+':'+(s%60<10?'0':'')+(s%60).toFixed(1):s.toFixed(1)+' s'}
  function mySponsor(o){var box=$('mysponsor'),S=o.sponsor||{},G=S.goal||{},L=S.last;box.innerHTML='';var s=el('section','sec');
    if((S.offers||[]).length){add(s,head2(${tq('Pick your sponsor')}),el('p','lead',F(${tq('For the whole season ({0}). Harder targets pay more, and missing one costs nothing. If you pick none, the Fair one signs you when you start your first rally.')},S.season)));
      var g=el('div','ofs');S.offers.forEach(function(x){var d=el('div','of1'),b=el('button','btn small',${tq('Sign')});d.style.setProperty('--c',OFC[x.offer]);b.type='button';
        add(d,kk(OFN[x.offer]||x.offerName),logo('sponsor-'+x.key,x.name),el('div','c',x.name),el('div','big',F(${tq('P{0} or better')},x.target)),el('p','note',${tq('Your target now')}),pays(x.pay),b);
        b.onclick=function(){if(sure(b,F(${tq('Sign {0} for the whole season? You can\'t change it later.')},x.name)))career('sign',{key:x.key},b,F(${tq('{0} is your sponsor now.')},x.name))};g.appendChild(d)});
      s.appendChild(g);box.appendChild(s);return}
    if(!S.signed)return;var Q=S.signed,rv=G.rival,gr=el('div','mgrid'),a=el('div','mb'),t=el('div','mb'),r=el('div','mb');
    add(a,kk(${tq('Your sponsor')}),logo('sponsor-'+Q.key,Q.name),el('h3',null,Q.name),el('p',null,(OFN[Q.offer]||Q.offerName)+' · '+S.season));a.querySelector('.logo').style.cssText='display:block;width:150px;height:auto;margin:8px 0 4px';var ps=pays(Q.pay);ps.className='';add(a,add(el('div','of1'),ps));a.lastChild.style.cssText='border:0;padding:0';
    add(t,kk(${tq('Your target')}),el('div','mbig',G.target?F(${tq('P{0} or better')},G.target):${tq('Set when the rally opens')}),
      el('p',null,G.target?F(${tq('Expected from your pace: P{0} of {1}.')},G.expected,G.field):L&&L.target?F(${tq('Last rally: P{0} or better.')},L.target)+' '+(L.targetMet?${tq('You made it.')}:${tq('You missed it.')}):${tq('Your target is based on your pace.')}),el('p','good',F(${tq('{0} if you make it')},signed(Q.pay.target))));
    add(r,kk(${tq('Your rival')}));
    if(rv){var nm=el('div','mbig'+((rv.name||'').length>14?' sm':'')),line,c='';driverName(nm,rv);r.appendChild(nm);
      if(L)line=L.rivalBeaten==null?${tq('Last rally: a draw.')}:L.rivalAway?${tq("Last rally your rival didn't drive: you finished, so you beat them.")}:L.rivalBeaten?${tq('Last rally you finished ahead.')}:${tq('Last rally your rival finished ahead.')};
      else if(G.gap){line=F(G.gap.ms<0?${tq('You lead by {0} after SS{1}.')}:${tq('You are {0} behind after SS{1}.')},secs(G.gap.ms),G.gap.stages);c=G.gap.ms<0?'good':'bad'}
      else line=rv.started?${tq('Your rival has set times.')}:${tq("Not started yet. If they don't drive this rally, finish it and you beat them.")};
      add(r,el('p',null,F(${tq('This season: {0} – {1}')},rv.score.me,rv.score.them)),el('p',c,line),el('p','good',F(${tq('{0} if you finish ahead')},signed(Q.pay.rival))))}
    else add(r,el('div','mbig',${tq('Nobody yet')}),el('p',null,${tq('The driver closest to your pace. The same rival all season.')}));
    add(gr,a,t,r);add(s,head2(${tq('Your sponsor and your rival')}),gr);
    var nx=(o.press||{}).next||{},w=[];if(nx.target)w.push(F(${tq('{0} if you reach your target')},'±'+nx.target+' %'));if(nx.sure)w.push('+'+nx.sure+' %');(nx.beat||[]).forEach(function(x){w.push(F(${tq('{0} if you beat {1}')},'±'+x.pct+' %',x.name))});
    if(w.length)add(s,el('p','note',${tq('From your interviews, for your next rally:')}+' '+w.join(' · ')));box.appendChild(s)}

  // an interview: its questions, each with what the answer does to the sponsor's money
  function myInterview(o){var box=$('myint'),O=((o.press||{}).open||[]);box.innerHTML='';O.forEach(function(p){var f=el('form','mb'),A=ANS[p.id]=ANS[p.id]||{},b=el('button','btn small',${tq('Send my answers')});b.type='submit';b.style.marginTop='16px';
      add(f,kk(p.title),el('p',null,${tq('Your answers are public. They change your sponsor money at your next rally.')}+' '+F(${tq('You can answer until {0}.')},FDATETIME(p.closes))));
      p.questions.forEach(function(q,i){var fs=el('fieldset','iq');fs.appendChild(el('legend',null,q.q));q.answers.map(function(a,k){return [k,a]}).concat([[-1,null]]).forEach(function(z){var l=el('label','ia'),r=el('input'),a=z[1],e=a&&a.effect||null,w='';r.type='radio';r.name='q'+p.id+'-'+i;r.checked=A[i]===z[0];r.onchange=function(){A[i]=z[0]};
          if(e)w=e.on==='sure'?F(${tq('{0} for sure')},'+'+e.pct+' %'):F(e.on==='beat'?${tq('{0} if you beat {1}, {2} if not')}:${tq('{0} if you reach your target, {2} if not')},'+'+e.pct+' %',e.name||'','-'+e.pct+' %');
          if(a&&a.rival)w=(w?w+' · ':'')+${tq('They are told')};add(l,r,el('span',null,a?'\\u201c'+a.t+'\\u201d':${tq('No comment.')}));if(w)l.appendChild(el('small',null,w));fs.appendChild(l)});f.appendChild(fs)});
      f.appendChild(b);f.onsubmit=function(e){e.preventDefault();var miss=-1;p.questions.forEach(function(q,i){if(A[i]==null&&miss<0)miss=i});
        if(miss>=0){toast(${tq('Answer every question first. You can also pick “No comment.”')});f.querySelectorAll('.iq')[miss].scrollIntoView({behavior:'smooth',block:'center'});return}
        career('press',{id:p.id,answers:p.questions.map(function(q,i){return A[i]})},b,${tq('Your answers are sent.')},quotes)};box.appendChild(f)})}

  // MONEY
  function myMoney(o){var box=$('mymoney'),m=o.me,M=o.money||{},S=(M.season||[]).filter(function(r){return r.kind!=='start'&&r.kind!=='adjust'&&r.amount}),net=S.reduce(function(a,r){return a+r.amount},0),top=Math.max.apply(null,[1].concat(S.map(function(r){return Math.abs(r.amount)})));box.innerHTML='';
    var s=el('section','sec'),c=el('div','mcells');function cell(k,v,cl){add(c,add(el('div','mb'),kk(k),el('b',cl,v)))}cell(${tq('Money')},eur(m.money));cell(${tq('Held by your bids')},eur(m.held));cell(${tq('This season')},signed(net),net<0?'badc':net>0?'good':null);add(s,head2(${tq('Your money')}),c);
    if(S.length){var g=el('div','mgrid');[[${tq('Money in')},1,'#30D158'],[${tq('Money out')},-1,'#FF453A']].forEach(function(z){var b=el('div','mb'),L=S.filter(function(r){return r.amount*z[1]>0}).sort(function(a,b){return Math.abs(b.amount)-Math.abs(a.amount)});b.appendChild(kk(z[0]));
        L.forEach(function(r){var d=el('div','fl'),i=el('i'),x=el('s');x.style.width=Math.max(2,Math.abs(r.amount)/top*100)+'%';x.style.setProperty('--b',z[2]);i.appendChild(x);add(d,el('span',null,LN[r.kind]||r.kind),el('b',null,eur(Math.abs(r.amount))),i);b.appendChild(d)});if(!L.length)add(b,el('p',null,${tq('Nothing yet.')}));g.appendChild(b)});s.appendChild(g)}
    var L=(M.ledger||[]).filter(function(r){return r.amount}),b=el('div','mb');b.appendChild(kk(${tq('Last payments')}));L.slice(0,MOREP?99:10).forEach(function(r){var d=el('div','nw pay'),w=el('div',null,LN[r.kind]||(r.kind==='adjust'?${tq('Correction')}:r.kind));if(r.note)add(w,' ',el('small',null,r.note));add(d,el('time',null,FDATE(r.at)),w,el('b',r.amount>0?'good':'badc',signed(r.amount)));b.appendChild(d)});
    if(!L.length)add(b,el('p',null,${tq('Nothing yet.')}));if(L.length>10&&!MOREP)b.appendChild(moreBtn(${tq('Show more')},function(){MOREP=true;myMoney(ME_O)}));s.appendChild(b);box.appendChild(s)}

  // DEALER: a new car bought
  function buyState(c){var s=STOCK&&STOCK[c.car];if(!ME_O||!s)return null;var pay=s.pay!=null?s.pay:c.price,sp=ME_O.me.spendable;return {s:s,pay:pay,short:pay-sp,out:s.left<=0}}
  function buyGo(c,b){var z=buyState(c);if(!z)return;if(!sure(b,F(${tq('Buy the {0} for {1}? It is number {2} of {3}.')},c.name,eur(z.pay),z.s.run-z.s.left+1,z.s.run)))return;career('car/buy',{car:c.car},b,F(${tq('The {0} is yours. You find it in your garage.')},c.name))}
  function buys(){[].forEach.call(document.querySelectorAll('[data-buyc]'),function(b){var c=DCM[b.getAttribute('data-buyc')],z=buyState(c);b.hidden=!z;if(!z)return;b.disabled=z.out||z.short>0;b.textContent=z.out?${tq('Sold out')}:z.short>0?F(${tq('{0} short')},eur(z.short)):${tq('Buy')};b.onclick=function(){buyGo(c,b)}});
    [].forEach.call(document.querySelectorAll('[data-buy]'),function(d){var c=DCM[d.getAttribute('data-buy')],z=buyState(c);d.innerHTML='';
      if(!z){if(!READY)return;if(!ME)add(d,el('p',null,${tq('Sign in with Steam to buy this car.')}),steamBtn());else add(d,el('p',null,${tq('Open CAREER in the game\'s menu to see it.')}));return}
      if(z.out){add(d,el('p',null,${tq('Sold out this season')}));return}
      if(z.short>0){add(d,el('p',null,F(${tq('You need {0} more.')},eur(z.short))));return}
      var b=el('button','btn small',F(${tq('Buy for {0}')},eur(z.pay)));b.type='button';b.onclick=function(){buyGo(c,b)};d.appendChild(b);
      if((z.s.champs||[]).indexOf(ME_O.me.champ)<0)add(d,el('p',null,${tq("You can't race it in your championship.")}))})}

  // PACKS
  function myPacks(o){var S=o&&o.store;[].forEach.call(document.querySelectorAll('[data-pack]'),function(d){var k=d.getAttribute('data-pack'),p=S&&S.packs.filter(function(x){return x.key===k})[0],b=d.querySelector('button');if(b)b.remove();if(!p)return;
      var short=p.price-o.me.spendable;b=el('button','btn small',short>0?F(${tq('{0} short')},eur(short)):F(${tq('Open for {0}')},eur(p.price)));b.type='button';b.disabled=short>0;if(short>0)b.className='xb';
      b.onclick=function(){if(sure(b,F(${tq('Open this pack for {0} of your career money?')},eur(p.price))))career('pack',{pack:k},b,'',function(r){if(r.store&&r.store.last)openPack(r.store.last)})};d.insertBefore(b,d.firstChild)});
    var m=$('mypack');m.innerHTML='';if(!S){if(READY&&ON&&!ME)add(m,el('p','note',${tq('Sign in with Steam to open packs.')}),steamBtn());return}
    add(m,el('p','note',F(${tq('You have {0}.')},eur(o.me.spendable))));if(S.last)m.appendChild(moreBtn(${tq('See your last pack again')},function(){openPack(S.last,true)}))}
  function cardWords(p){if(p.kind==='cash')return [eur(p.amount),${tq('Added to your money.')}];
    var big=p.kind==='garage'||p.kind==='dealer'?'-'+p.pct+' %':p.kind==='contract'?'+'+p.pct+' %':eur(p.save);
    var what=p.kind==='garage'?F(${tq('Off garage repairs. Saves up to {0}.')},eur(p.left)):p.kind==='dealer'?F(${tq('Off new cars at the dealer. Saves up to {0}.')},eur(p.left)):
      p.kind==='service'?${tq('Off your Service Park time.')}:p.kind==='truck'?F(${tq('Off recovery trucks, up to {0} each.')},eur(p.each)):p.kind==='borrow'?F(${tq('Off borrowed historic cars, up to {0} each.')},eur(p.each)):
      F(${tq('More sponsor money, up to {0} a rally.')},eur(p.each));
    if(/truck|borrow|contract/.test(p.kind))what+=' '+F(${tq('Uses left: {0}.')},p.left);return [big,what]}
  var CST={new:${tq('New')},wreck:${tq('Wreck')},worn:${tq('Used')},good:${tq('Good')},works:${tq('Ex-works')}};
  // (a car's frame by what it is, as the app's ig_packs.skin; the dark words on the light metals)
  function skin(c){return c.kind!=='car'?c.grade:c.state==='wreck'?'wreck':c.up>0?(c.tier==='world'?'icon':'hero'):({new:'gold',works:'works',good:'silver'})[c.state]||'bronze'}
  function face(c){var f=el('div','pf1 fc'),k=skin(c),car=c.kind==='car',pic=el('div','f3'+(car?'':' ic')),W=car?null:cardWords(c),ph=car&&PH[c.car];f.style.backgroundImage='url('+PA+'/card-'+k+'.png)';f.style.setProperty('--ink',/bronze|silver|gold|icon/.test(k)?'#1B1206':'#fff');
    pic.style.backgroundImage='url('+(car?(ph?ph.src:''):PA+'/icon-'+c.kind+'.png')+')';
    if(car)add(f,el('div','f1',String(c.rating)),el('div','f2',(CST[c.state]||'')+' · '+(c.cls||'')),pic,el('div','f4',c.name),el('div','f5',F(${tq('Worth {0}')},eur(c.guide))+(c.bill?' · '+F(${tq('repairs {0}')},eur(c.bill)):'')));
    else add(f,el('div','f1',W[0]),pic,el('div','f4',c.kind==='cash'?${tq('Cash')}:HN[c.kind]||c.kind),el('div','f5'+(W[1].length>58?' lg':''),W[1]));return f}
  function openPack(L,again){var old=document.activeElement,v=el('div','pov'),st=el('div','pstage'),gl=el('img','pglow'),h=el('h2',null,({bronze:${tq('Bronze')},silver:${tq('Silver')},gold:${tq('Gold')}})[L.pack]||L.pack),hint=el('p','hint',${tq('Tap the pack to open it.')}),end=el('div','pend'),bag=el('button','pbag'),C=L.cards||[],left=C.length,cards=[];
    v.setAttribute('role','dialog');v.setAttribute('aria-modal','true');v.setAttribute('aria-label',${tq('Your pack')});hint.setAttribute('aria-live','polite');gl.src=PA+'/burst-'+(L.pack==='silver'?'rare':'gold')+'.png';gl.alt='';bag.type='button';bag.setAttribute('aria-label',${tq('Open the pack')});
    ['packbody-'+L.pack,'packtop-'+L.pack].forEach(function(n,i){var im=el('img',i?'tp1':null);im.src=PA+'/'+n+'.png';im.alt='';bag.appendChild(im)});['back-'+L.pack].concat(C.map(function(c){return 'card-'+skin(c)})).forEach(function(n){new Image().src=PA+'/'+n+'.png'});
    function close(){document.removeEventListener('keydown',key,true);document.documentElement.style.overflow='';v.remove();if(old&&old.focus&&document.contains(old))old.focus()}
    function key(e){if(e.key==='Escape'&&!left){e.preventDefault();close()}else if(e.key==='Tab'){var F_=[].slice.call(v.querySelectorAll('button:not(:disabled),a[href]')),i=F_.indexOf(document.activeElement);if(!F_.length)return;e.preventDefault();F_[(i+(e.shiftKey?-1:1)+F_.length)%F_.length].focus()}}
    function foot(){end.innerHTML='';if(left){var all=el('button','xb',${tq('Turn all over')});all.type='button';all.onclick=function(){cards.forEach(function(x,i){setTimeout(function(){x.turn()},i*220)});all.disabled=true};end.appendChild(all);return}
      hint.textContent=C.some(function(c){return c.kind==='car'})?${tq('The car is in your garage.')}:${tq('The cards are in your garage.')};var g=el('a','btn small',${tq('Garage')}),d=el('button','xb',${tq('Close')});g.href='#garage';g.onclick=close;d.type='button';d.onclick=close;add(end,g,d);
      C.forEach(function(c){if(c.kind==='car'&&PH[c.car])end.appendChild(credit(PH[c.car]))});g.focus({preventScroll:true})}
    function table(){var t=el('div','pcs');bag.remove();hint.textContent=${tq('Tap the cards to turn them over.')};C.forEach(function(c,i){var b=el('button','pcd'),n=el('div','in'),bk=el('div','pf1');b.type='button';b.style.animationDelay=i*.09+'s';bk.style.backgroundImage='url('+PA+'/back-'+L.pack+'.png)';b.setAttribute('aria-label',F(${tq('Card {0}')},i+1));
        if(c.grade==='epic'||c.kind==='car'){b.classList.add('hot');b.style.setProperty('--g','url('+PA+'/burst-'+(c.kind==='car'?'gold':'epic')+'.png)')}add(n,bk,face(c));b.appendChild(n);
        b.turn=function(){if(b.classList.contains('on'))return;b.classList.add('on');b.setAttribute('aria-label',[].map.call(b.querySelectorAll('.fc div'),function(x){return x.textContent}).filter(Boolean).join(', '));left--;if(!left)setTimeout(foot,650)};b.onclick=b.turn;cards.push(b);t.appendChild(b)});
      st.appendChild(t);if(again)cards.forEach(function(x){x.turn()});else{foot();cards[0]&&cards[0].focus({preventScroll:true})}}
    add(st,gl);add(v,h,hint,st,end);document.body.appendChild(v);document.documentElement.style.overflow='hidden';document.addEventListener('keydown',key,true);
    if(again){v.classList.add('torn');table();return}
    st.appendChild(bag);bag.onclick=function(){if(v.classList.contains('torn'))return;v.classList.add('torn');hint.textContent='';setTimeout(table,matchMedia('(prefers-reduced-motion:reduce)').matches?60:1050)};bag.focus({preventScroll:true})}

  function mdraw(){var o=ME_O;if(!o){buys();myPacks(null);if(READY&&ON&&!ME)[['mysponsor',${tq('Sign in with Steam to pick your sponsor.')}],['mymoney',${tq('Sign in with Steam to see your money.')}],['myseason',${tq('Sign in with Steam to see your season.')}]].forEach(function(x){var b=$(x[0]),d=el('div','mb');b.innerHTML='';add(d,el('p',null,x[1]),steamBtn());d.style.marginTop='22px';b.appendChild(d)});return}
    mySeason(o);mySponsor(o);myInterview(o);myMoney(o);buys();myPacks(o)}
`;
