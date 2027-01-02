// A mod's card (its picture, its road, its stars, its buttons) and the look of the mods' pages: /mods (modspage.js) shows every mod with it, and
// the last step of sharing one (/mods/new, modsendpage.js) shows the sender theirs. Functions as a string for the pages' scripts: they have the
// shell's helpers ($, el, add, api, F, P...), earthJs and the #zoom box.

import { t, tq, tqp } from './i18n.js';
import { MOD, SURFACES } from './mods.js';
import { PHOTOS_URL } from './community.js';
import { PLACE_CSS } from './modmap.js';

// (the picture at the top: Seby31's Créquy, one of the stages listed below, our own screenshot: client/acr_daily/photos/photos.json)
const HERO = { src: `${PHOTOS_URL}/seby31-crequy.jpg`, stage: 'Créquy - St-Michel-sous-Bois', by: 'Seby31' };

export { HERO };
export const MODS_CSS = `:root{--mods:#FF9F0A}
.mds [hidden]{display:none!important}
.mds h2{display:flex;align-items:center;gap:12px;margin:46px 0 16px;padding:0;border:0;font:800 30px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.03em;text-transform:uppercase;scroll-margin-top:90px}
.mds h2:before{content:'';flex:none;width:6px;height:24px;background:var(--mods);transform:skewX(-14deg)}
.mds h2 small{margin-left:auto;font:600 13px/1 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg3)}
/* the top: a car on the start line of a stage a driver made, at night */
.mh{position:relative;overflow:hidden;margin-top:6px;min-height:440px;border:1px solid var(--line);border-bottom:3px solid var(--mods);background:#000;display:flex;flex-direction:column;justify-content:flex-end}
.mh .bg{position:absolute;inset:0 0 0 30%;background:url(${HERO.src}) 50% 70%/cover no-repeat}
.mh .bg:after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,#000 0,rgba(0,0,0,.72) 22%,rgba(0,0,0,0) 52%),linear-gradient(0deg,rgba(0,0,0,.8),rgba(0,0,0,0) 38%)}
.mh .tx{position:relative;padding:34px 34px 26px;max-width:560px}
.mh .kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.24em;text-transform:uppercase;color:var(--mods)}
.mh h1{margin:10px 0 0;font:800 96px/.86 'Barlow Condensed',sans-serif;letter-spacing:.005em;text-transform:uppercase}
.mh p{margin:16px 0 0;color:#D4D4D8;font-size:17px;line-height:1.5;max-width:520px}
.mh .act{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
.mh .bar{position:relative;display:flex;flex-wrap:wrap;align-items:flex-end;gap:12px 26px;padding:14px 34px 16px;border-top:1px solid rgba(255,255,255,.12);background:rgba(0,0,0,.5);min-height:58px}
#nums{display:flex;flex-wrap:wrap;gap:8px 26px}
.mh .bar b{font:800 26px/1 'Barlow Condensed',sans-serif;margin-right:6px}
.mh .bar span{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#C9C9D0}
.mh .bar em{margin-left:auto;font:400 12px/1.3 Barlow,sans-serif;color:#A1A1AA}
@media(max-width:760px){.mh{min-height:0}.mh .bg{inset:0 0 auto;height:260px}.mh .bg:after{background:linear-gradient(0deg,#000 0,rgba(0,0,0,.35) 60%,rgba(0,0,0,.2))}
  .mh .tx{padding:150px 18px 18px}.mh h1{font-size:72px}.mh .bar{padding:14px 18px}.mh .bar em{margin-left:0;width:100%}}
/* what to look at */
.mt{display:flex;align-items:center;gap:8px 10px;flex-wrap:wrap;margin-bottom:16px}
.mt .tabs{margin:0;display:flex;gap:6px}
.mt .tabs button{background:var(--panel);color:var(--fg2);border:1px solid var(--line);padding:11px 15px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;cursor:pointer}
.mt .tabs button i{font-style:normal;color:var(--fg3);margin-left:7px}
.mt .tabs button.on{background:var(--mods);border-color:var(--mods);color:#1A0F00}.mt .tabs button.on i{color:#5C3800}
.mt .tabs button,.mt input[type=search],.mt select{height:42px;box-sizing:border-box}
.mt input[type=search]{flex:1 1 200px;width:auto;max-width:300px;margin-left:auto}
.mt select{width:auto}
@media(max-width:700px){.mt input[type=search]{max-width:none;margin:0;flex:1 1 180px}}
/* a stage or a car: its picture with its name on it, then its road (or its class, as on its door) beside the words */
.mg{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:stretch}
@media(max-width:1060px){.mg{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:700px){.mg{grid-template-columns:minmax(0,1fr)}}
.md{position:relative;background:var(--panel);border:1px solid var(--line);display:flex;flex-direction:column;min-width:0;scroll-margin-top:90px;transition:border-color .15s}
.md:hover{border-color:#3A3A42}
.md.hit{border-color:var(--mods)}
.md .pic{position:relative;aspect-ratio:16/9;overflow:hidden;background:repeating-linear-gradient(-58deg,rgba(255,255,255,.035) 0 10px,transparent 10px 24px),#0E0E10}
.md .pic>img,.md .pic>.sat{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.md .pic:after{content:'';position:absolute;inset:0;pointer-events:none;background:linear-gradient(0deg,rgba(0,0,0,.88) 0,rgba(0,0,0,.35) 38%,rgba(0,0,0,0) 62%)}
.md .pic button.zm{position:absolute;inset:0;z-index:1;padding:0;border:0;background:none;cursor:zoom-in}
.md .tg{position:absolute;z-index:2;left:0;top:12px;display:flex;pointer-events:none;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase}
.md .tg span{padding:6px 10px;margin-right:1px;background:rgba(0,0,0,.78);color:#fff}
.md .tg span:first-child{background:var(--sf,#F4F4F5);color:#0A0A0B}
.md .nm{position:absolute;z-index:2;left:16px;right:16px;bottom:12px;pointer-events:none}
.md .nm h3{margin:0;font:800 29px/.98 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.01em;color:#fff;overflow-wrap:anywhere;text-wrap:balance}
.md .nm div{margin-top:5px;color:#D4D4D8;font-size:13px}
.md .bd{display:grid;grid-template-columns:112px minmax(0,1fr);gap:14px;padding:14px 16px 0;flex:1;align-content:start}
.md .bd.solo{grid-template-columns:minmax(0,1fr)}
.md .by{color:var(--fg2);font-size:13px;overflow-wrap:anywhere}.md .by a,.md .by b{color:var(--fg);font-weight:600}
.md .desc{margin:6px 0 0;color:var(--fg2);font-size:14px;line-height:1.45;white-space:pre-line;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.md .desc.open{display:block}
.md .lk{align-self:flex-start;padding:0;border:0;background:none;color:var(--fg2);font:inherit;font-size:13px;cursor:pointer;text-decoration:underline;text-underline-offset:2px}
.md .lk:hover{color:var(--fg)}.md .lk[disabled]{text-decoration:none;cursor:default}
.md .foot{display:flex;align-items:center;gap:8px 10px;flex-wrap:wrap;padding:12px 16px 14px;margin-top:12px;border-top:1px solid var(--line)}
.md .foot{min-height:55px;box-sizing:border-box}.md .foot .s{color:var(--fg3);font-size:13px;line-height:1.3}.md .foot .lk{align-self:center}.md .foot .btn+.lk{margin-left:auto}
.md .under{padding:0 16px}
.md .rv{border-top:1px solid var(--line);padding:8px 0;font-size:14px;color:var(--fg2);overflow-wrap:anywhere;white-space:pre-line}
.md .rv b{color:var(--fg);font-weight:600}.md .rv i{color:#FFD60A;font-style:normal;letter-spacing:1px}
.md .ask{display:flex;flex-direction:column;gap:8px;padding:10px;margin-top:10px;border:1px solid var(--line2);background:#0E0E10}
.md .ask textarea{min-height:64px}
/* a road: its line as it was driven, on the satellite picture where its maker has put it on the map */
.rd{position:relative;display:block;width:112px;height:112px;overflow:hidden;background:#060607;color:inherit;border:1px solid var(--line2)}
.rd img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:saturate(.8) brightness(.72)}
.rd svg,.sat svg{position:absolute;inset:0;width:100%;height:100%}
.rd svg path,.sat svg path{fill:none;stroke-linejoin:round;stroke-linecap:round;vector-effect:non-scaling-stroke}
path.r0{stroke:#000;stroke-opacity:.6;stroke-width:5}path.r1{stroke:#fff;stroke-width:2.2}
.sat path.r0{stroke-width:9}.sat path.r1{stroke-width:4}
.sat{display:block;background:#060607}.sat img{width:100%;height:100%;object-fit:cover;filter:saturate(.8) brightness(.72)}
.rdn{margin-top:5px;width:112px;font:600 12px/1.25 Barlow,sans-serif;color:var(--fg2);overflow-wrap:anywhere}
.sgs{display:flex;flex-wrap:wrap;gap:5px;padding:12px 16px 0}
.sgs button{position:relative;width:38px;height:38px;padding:0;color:var(--fg3);font:600 13px/1 Barlow,sans-serif;background:#060607;border:1px solid var(--line);cursor:pointer}
.sgs button svg{position:absolute;inset:0;width:100%;height:100%}.sgs path.r0{display:none}.sgs path.r1{stroke-width:1.4;stroke:var(--fg3);fill:none;vector-effect:non-scaling-stroke}
.sgs button:hover path.r1,.sgs button.on path.r1{stroke:#fff}.sgs button.on{border-color:var(--mods)}
.sgs button.more{color:var(--fg2)}
.stars{display:flex;align-items:center;gap:1px;flex-wrap:wrap;font-size:13px;margin-top:6px}
.stars button{padding:0 1px;border:0;background:none;color:#3A3A42;font-size:20px;line-height:1;cursor:pointer}
.stars button.on{color:#FFD60A}.stars.mine button.on{color:var(--mods)}
.stars.can:hover button{color:var(--mods)}.stars.can button:hover~button{color:#3A3A42}
.stars button[disabled]{cursor:default}.stars .s{margin-left:7px;color:var(--fg3)}.stars .dl{flex-basis:100%;margin:3px 0 0}
/* how it works: the boards along a rally stage, on its road */
.road{position:relative;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:26px;padding-top:6px}
.road:before{content:'';position:absolute;left:0;right:0;top:36px;height:3px;background:repeating-linear-gradient(90deg,#3A3A42 0 22px,transparent 22px 36px)}
.road>div{position:relative;color:var(--fg2);font-size:14px;line-height:1.5}
.road svg{display:block;width:64px;height:64px;margin-bottom:14px;outline:8px solid var(--bg);background:var(--bg)}
.road b{display:block;margin-bottom:6px;font:800 21px/1.05 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase;color:var(--fg)}
@media(max-width:940px){.road{grid-template-columns:minmax(0,1fr);gap:24px}.road:before{left:31px;right:auto;top:0;bottom:0;width:3px;height:auto;background:repeating-linear-gradient(180deg,#3A3A42 0 22px,transparent 22px 36px)}
  .road>div{padding-left:86px;min-height:64px}.road svg{position:absolute;left:0;top:0;margin:0}}
.warn{margin:10px 0 0;border-left:3px solid #FFB020;background:rgba(255,176,32,.1);padding:8px 11px;font-size:14px;line-height:1.4;color:#FFD48A}
/* my own */
.st{display:inline-block;border:1px solid var(--line2);padding:4px 8px;font:700 12px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--fg2)}
.st.published{border-color:var(--good);color:var(--good)}
.st.rejected,.st.hidden{border-color:var(--bad);color:var(--bad)}
.st.testing{background:var(--mods);border-color:var(--mods);color:#1A0F00}
.my{border:1px solid var(--line);background:var(--panel);padding:18px 20px;margin-bottom:12px}
.my .hd{display:flex;align-items:flex-start;gap:16px}
.my .hd img{width:128px;aspect-ratio:16/9;object-fit:cover;border:1px solid var(--line);flex:none;background:#0E0E10}
@media(max-width:560px){.my .hd img{display:none}}
.my .grow{flex:1;min-width:0}
.my .t{font:800 24px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase;overflow-wrap:anywhere}
.my .s,.my .nt{color:var(--fg2);font-size:13px;margin-top:4px;white-space:pre-wrap;line-height:1.5}
.my .ac{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:16px}.my .ac .btn{min-width:86px;text-align:center}.my .ac .s{margin:0 0 0 6px}
.act2{margin-top:30px}
.my .n{margin-top:16px;font:800 19px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:6px;margin-top:10px}
.tiles div{position:relative;height:88px;border:1px dashed #3A3A42;color:var(--fg3);padding:7px 8px;overflow:hidden;font:600 12px/1.15 Barlow,sans-serif}
.tiles div.ok{border:1px solid #2C5B38;background:#0C140E;color:var(--fg)}
.tiles span{position:absolute;left:8px;right:8px;bottom:6px;z-index:1;text-shadow:0 0 6px #000,0 0 3px #000;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tiles svg{position:absolute;left:50%;top:4px;width:52px;height:52px;margin-left:-26px}.tiles path{fill:none;vector-effect:non-scaling-stroke}.tiles path.r0{display:none}.tiles path.r1{stroke:var(--good);stroke-width:1.8}
.zoom{position:fixed;inset:0;background:rgba(0,0,0,.88);display:flex;align-items:center;justify-content:center;padding:24px;z-index:50;cursor:zoom-out}
.zoom img{max-width:100%;max-height:100%;box-shadow:0 10px 40px rgba(0,0,0,.6)}
.zoom[hidden]{display:none}
.claim{max-width:680px}.claim .note{margin:0 0 16px;font-size:16px;line-height:1.5}.claim .two{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}.claim .row{margin-top:16px}
.claim label>span{font:600 14px/1.2 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg)}.claim input,.claim select{height:44px;font-size:16px}
@media(max-width:560px){.claim .two{grid-template-columns:1fr}}
input[type=url],input[type=search]{width:100%;background:#0E0E10;border:1px solid var(--line2);color:var(--fg);font:15px/1.3 Barlow,sans-serif;padding:9px 10px;border-radius:0;color-scheme:dark}
@media(prefers-reduced-motion:reduce){.md{transition:none}}
${PLACE_CSS}`;

export const cardJs = () => `
  var KIND={track:${tq('Stage')},car:${tq('Car')}},KINDS=[['',${tq('All')}],['track',${tq('Stages')}],['car',${tq('Cars')}]];
  var VOTES=${tqp('{0} vote', '{0} votes')},DLS=${tqp('{0} download', '{0} downloads')},SURF=${JSON.stringify(Object.fromEntries(SURFACES.map((s) => [s, t(s)]))).replace(/</g, '\\u003c')};
  function size(n){return n>=1e9?(n/1e9).toFixed(1)+' GB':n>=1e6?Math.round(n/1e6)+' MB':Math.max(1,Math.round(n/1e3))+' KB'}
  // (a driver's own mod, or one of the others: src/ratings.js)
  function vote(l,n,text){return l.shelf?api('/api/rate',{item:l.id,stars:n}):api('/api/mods/'+l.id+'/vote',text===undefined?{stars:n}:{stars:n,text:text})}
  function votesText(l){var n=!l.votes?${tq('No votes')}:P(VOTES,l.votes,l.votes);return l.votes?l.stars.toFixed(1)+' · '+n:n}
  // (top rated: a single five doesn't beat twenty fours and fives: each mod starts with three votes of 3.5)
  function weight(l){return (l.stars*l.votes+10.5)/(l.votes+3)}
  function sorted(list){var by={top:function(a,b){return weight(b)-weight(a)||b.votes-a.votes||(b.published||0)-(a.published||0)},
    new:function(a,b){return b.published-a.published},clicks:function(a,b){return b.clicks-a.clicks||b.published-a.published}}[LIST.sort];
    return list.slice().sort(by)}

  // five stars: my own vote when there is one (red), else the average (gold); a click votes (signed in, not on my own mod),
  // then a few words can go with it
  function stars(l,ask){var own=ME&&l.by&&l.by.steamId===ME.steamId,can=!!ME&&!own;
    var box=el('div','stars'+(l.mine?' mine':'')+(can?' can':''));var shown=l.mine||Math.round(l.stars);
    for(var n=1;n<=5;n++)(function(n){var b=el('button',n<=shown?'on':null,'★');b.type='button';
      b.title=!ME?${tq('Sign in with Steam to rate it')}:own?${tq('Your own mod')}:P(${tqp('{0} star', '{0} stars')},n,n);b.setAttribute('aria-label',b.title);
      if(own)b.disabled=true;
      b.onclick=function(){if(!ME){location.href=signin();return}if(!can)return;
        vote(l,n).then(function(d){l.votes=d.votes;l.stars=d.stars;l.mine=d.mine;box.replaceWith(stars(l,ask));if(ask)ask()},
          function(e){alert(e.message)})};
      box.appendChild(b)})(n);
    add(box,el('span','s',votesText(l)+(l.mine?' · '+F(${tq('your vote: {0}')},l.mine):'')),l.shelf?null:el('span','s dl',P(DLS,l.clicks,l.clicks)));return box}
  function words(l,slot,again){slot.innerHTML='';var a=el('div','ask'),tx=el('textarea');tx.maxLength=${MOD.review};tx.value=l.mineText||'';
    tx.placeholder=${tq('Review (optional)')};var r=el('div','row'),ok=el('button','btn small',${tq('Save')}),no=el('button','lk',${tq('Cancel')});ok.type=no.type='button';
    no.onclick=function(){slot.innerHTML=''};
    ok.onclick=function(){ok.disabled=true;vote(l,l.mine,tx.value).then(function(){l.mineText=tx.value.trim();slot.innerHTML='';again()},
      function(e){ok.disabled=false;alert(e.message)})};
    add(r,ok,no);add(a,tx,r);slot.appendChild(a)}
  // what drivers wrote with their stars
  function reviews(l,box){return api('/api/mods/'+l.id+'/reviews').then(function(j){box.innerHTML='';
    if(!j.reviews.length)box.appendChild(el('div','rv',${tq('No reviews yet.')}));
    j.reviews.forEach(function(r){var d=el('div','rv');add(d,el('b',null,r.by.name||''),' ',el('i',null,'★★★★★'.slice(0,r.stars)),' · '+FDATE(r.at)+'\\n'+r.text);box.appendChild(d)})})}
  var WHY=[['link',${tq('The link does not work')}],['changed',${tq('The file does not match the description')}],['broken',${tq('It crashes the game')}],['hit',${tq('A person or object blocks the road')}],['road',${tq('Objects left on the road')}],['notes',${tq('Pace notes are wrong or incomplete')}],['stolen',${tq("Published without the author's permission")}]];
  function report(l,slot,btn){slot.innerHTML='';var a=el('div','ask'),s=el('select'),r=el('div','row'),ok=el('button','btn small',${tq('Report')}),no=el('button','lk',${tq('Cancel')});
    WHY.forEach(function(w){var o=el('option',null,w[1]);o.value=w[0];s.appendChild(o)});ok.type=no.type='button';no.onclick=function(){slot.innerHTML=''};
    var w=el('textarea');w.maxLength=${MOD.review};var says=function(){var own=s.value==='stolen';w.hidden=!own&&['hit','road','notes','broken'].indexOf(s.value)<0;w.placeholder=own?${tq("Name of the author and a link to the original work")}:${tq('Description and location of the problem (optional)')};w.setAttribute('aria-label',w.placeholder)};s.onchange=says;says();
    ok.onclick=function(){ok.disabled=true;api('/api/mods/'+l.id+'/flag',{reason:s.value,text:w.hidden?'':w.value}).then(function(){slot.innerHTML='';btn.disabled=true;
      btn.textContent=${tq('Thank you for the report. We will look into it.')}},function(e){ok.disabled=false;alert(e.message)})};
    add(r,ok,no);add(a,s,w,r);slot.appendChild(a)}

  // ---- a road: its line, north up where it is on Earth (then on the satellite picture), else as it is in the game
  function sv(tag,at){var e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(var k in at)e.setAttribute(k,at[k]);return e}
  function mercY(lat){return Math.log(Math.tan(Math.PI/4+lat*Math.PI/360))}
  // W, H: the box in its own units; the line in the middle of it with a margin (foot: room kept under it for the name)
  function roadOf(s,W,H,pad,pic,foot){var g=s.earth||EARTH[s.track],pts=s.line,out={svg:sv('svg',{viewBox:'0 0 '+W+' '+H,'aria-hidden':'true'})},q;
    if(g)q=pts.map(function(p){var ll=earthLL(g,p);return [ll[1]*Math.PI/180,-mercY(ll[0])]});else q=pts;
    var x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;q.forEach(function(p){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1])});
    var k=Math.min((W-2*pad)/(x1-x0||1e-9),(H-2*pad-(foot||0))/(y1-y0||1e-9)),cx=(x0+x1)/2,cy=(y0+y1)/2+(foot||0)/2/k,P2=function(p){return [(p[0]-cx)*k+W/2,(p[1]-cy)*k+H/2]};
    var d='M'+q.map(function(p){return P2(p).map(function(v){return v.toFixed(1)}).join(' ')}).join('L'),u=Math.min(W,H)/100;
    add(out.svg,sv('path',{d:d,'class':'r0'}),sv('path',{d:d,'class':'r1'}));
    [[q[0],'#30D158'],[q[q.length-1],'#E30613']].forEach(function(e){var c=P2(e[0]);out.svg.appendChild(sv('circle',{cx:c[0],cy:c[1],r:3.6*u,fill:e[1],stroke:'#fff','stroke-width':1.1*u}))});
    if(g&&pic){var deg=function(v){return v*180/Math.PI},la=function(y){return deg(2*Math.atan(Math.exp(-y))-Math.PI/2)},hx=W/2/k,hy=H/2/k;
      var im=el('img');im.alt='';im.loading='lazy';im.src='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export?bbox='+
        [deg(cx-hx),la(cy+hy),deg(cx+hx),la(cy-hy)].map(function(v){return v.toFixed(5)}).join(',')+'&bboxSR=4326&imageSR=3857&size='+pic+'&format=jpg&f=image';out.img=im}
    return out}
  function km(m){return m?(m/1000).toLocaleString(LOC,{minimumFractionDigits:1,maximumFractionDigits:1})+' km':''}
  var SFC={Tarmac:'#A9B4C2',Gravel:'#D9A05B',Snow:'#E9F4FF',Mixed:'#B7C78A'};

  // sample: the card of the form, as it is being filled in
  function card(l,sample){var c=el('article','md'),many=l.stages.length>1,at=l.stages.filter(function(s){return s.line})[0]||l.stages[0]||null;if(!sample&&l.id)c.id='m'+l.id;
    var total=l.stages.reduce(function(a,s){return a+(s.lengthM||0)},0);
    var pic=el('div','pic'),nm=el('div','nm'),tg=el('div','tg');
    if(l.shot){var im=el('img');im.loading='lazy';im.alt='';im.src=l.shot;pic.appendChild(im);var z=el('button','zm');z.type='button';z.title=${tq('See it full size')};z.setAttribute('aria-label',z.title+': '+l.title);
      z.onclick=function(){$('zoomimg').src=l.shot;$('zoom').hidden=false};pic.appendChild(z)}
    else if(at&&at.line){var big=roadOf(at,160,90,9,'640,360',26),sat=el('div','sat');add(sat,big.img,big.svg);pic.appendChild(sat)}
    else if(sample)pic.appendChild(el('div','none',${tq('Picture')}));
    if(l.kind==='car')tg.appendChild(el('span',null,KIND.car));
    else{var sf=el('span',null,SURF[l.surface]||KIND.track);if(SFC[l.surface])sf.style.setProperty('--sf',SFC[l.surface]);add(tg,sf,total?el('span',null,km(total)):null,many?el('span',null,P(${tqp('{0} stage', '{0} stages')},l.stages.length,l.stages.length)):null)}
    if(l.members){var sup=el('span',null,${tq('Supporters only')});sup.style.cssText='background:#F96854;color:#0A0A0B';tg.appendChild(sup)}
    add(nm,el('h3',null,l.title||${tq('Name')}),l.location?el('div',null,l.location):null);add(pic,tg,nm);c.appendChild(pic);

    var bd=el('div','bd'),left=el('div'),right=el('div');
    var show=function(s){left.innerHTML='';if(!s||!s.line)return;var r=roadOf(s,100,100,14,'224,224'),box=el(s.track&&r.img?'a':'div','rd');
      if(s.track&&r.img){box.href='/lab/map?stage='+encodeURIComponent(s.track);box.title=${tq('The stage on satellite imagery')};box.setAttribute('aria-label',box.title+': '+s.name)}
      add(box,r.img,r.svg);left.appendChild(box);if(many)left.appendChild(el('div','rdn',s.name+(s.lengthM?' · '+km(s.lengthM):'')))};
    if(l.kind==='track'&&(l.shot||many))show(at);
    if(!left.firstChild)bd.className='bd solo';else bd.appendChild(left);

    var by=el('div','by'),own=l.link&&(l.shelf||l.hosted),who=el(own?'a':'b',null,l.author||'…');if(own){who.href=l.link;who.target='_blank';who.rel='noopener'}
    add(by,FN(${tq('made by {0}')},who),l.version?' · '+F(${tq('version {0}')},l.version):null);
    if(!sample&&l.by&&l.by.steamId&&l.by.name&&l.by.name!==l.author){var a=el('a',null,l.by.name);a.href='/d/'+encodeURIComponent(l.by.steamId);add(by,' · ',FN(${tq('sent by {0}')},a))}
    // (a stage or a car nobody has driven yet: in no event until somebody does)
    if(!sample&&l.kind==='car'&&!l.shelf&&!(l.car&&l.car.id))right.appendChild(el('div','by',${tq("Available for rallies after one clean run (no resets) on any stage.")}));
    var shut=!sample&&l.kind==='track'?l.stages.filter(function(s){return !s.track}).length:0;
    if(shut)right.appendChild(el('div','by',shut===l.stages.length&&shut===1?${tq("Available for rallies after one clean run (no resets).")}:${tq("Some of its stages are not available for rallies yet. Each needs one clean run (no resets).")}));
    var ask=el('div'),rv=el('div'),sl=el('div'),again=function(){if(rv.firstChild)reviews(l,rv)};right.appendChild(by);
    // (what two drivers or more report: src/mods.js modOut)
    var bad={broken:${tq('At least two drivers report that this mod crashes or breaks the game.')},hit:${tq('At least two drivers report an obstacle on the road that cannot be avoided.')},road:${tq('At least two drivers report objects left on the road.')},notes:${tq('At least two drivers report wrong or missing pace notes.')}}[l.trouble];
    if(!sample&&bad)right.appendChild(el('div','warn',bad));
    if(!sample)right.appendChild(stars(l,l.shelf?null:function(){words(l,ask,again)}));
    if(l.description){var p=el('p','desc',l.description),more=el('button','lk more',${tq('Show all')});more.type='button';more.hidden=true;
      more.onclick=function(){var o=p.classList.toggle('open');more.textContent=o?${tq('Show less')}:${tq('Show all')}};add(right,p,more)}
    if(l.credit)right.appendChild(el('div','by',l.credit));
    bd.appendChild(right);c.appendChild(bd);

    if(many&&l.stages.some(function(s){return s.line})){var row=el('div','sgs'),put=function(s){var b=el('button');b.type='button';b.title=s.name+(s.lengthM?' · '+km(s.lengthM):'');b.setAttribute('aria-label',b.title);
        if(s.line)b.appendChild(roadOf(s,100,100,18).svg);else b.textContent=l.stages.indexOf(s)+1;b.className=s===at?'on':'';b.onclick=function(){[].forEach.call(row.children,function(x){x.classList.remove('on')});b.classList.add('on');show(s)};return b};
      l.stages.slice(0,l.stages.length>8?7:8).forEach(function(s){row.appendChild(put(s))});
      if(l.stages.length>8){var m=el('button','more','+'+(l.stages.length-7));m.type='button';m.onclick=function(){m.remove();l.stages.slice(7).forEach(function(s){row.appendChild(put(s))})};row.appendChild(m)}
      c.appendChild(row)}
    if(sample)return c;

    var un=el('div','under');add(un,ask,rv,sl);c.appendChild(un);
    var f=el('div','foot'),place=l.shelf?(l.stages.filter(function(s){return s.place})[0]||{}).place:l.place||l.location;
    if(!l.shelf){var d=el('a','btn small',${tq('Download')});d.href=l.go;d.target='_blank';d.rel='noopener nofollow';
      d.title=F(${tq('from {0}')},l.hostName||l.host)+' · '+size(l.file.size)+(l.direct?' · '+${tq('Install it with the ACR Daily app: DOWNLOADS')}:'');
      d.onclick=function(){l.clicks++;c.querySelector('.dl').textContent=P(DLS,l.clicks,l.clicks)};f.appendChild(d)}
    if(l.shelf?place:l.rally){var mk=el('a','btn small ghost',${tq('Create a rally')});mk.href='/rallies/new?'+(l.kind==='car'?'car='+encodeURIComponent(l.title):'rally='+encodeURIComponent(place));f.appendChild(mk)}
    if(l.elsewhere&&l.get){var gt=el('a','btn small',l.elsewhere==='launcher'?${tq('Get ACR Launcher')}:${tq("Download from the author")});gt.href=l.get;gt.target='_blank';gt.rel='noopener nofollow';f.insertBefore(gt,f.firstChild)}
    if(l.shelf)f.appendChild(el('span','s',l.elsewhere==='launcher'?${tq('Install it with ACR Launcher')}:l.elsewhere?'':${tq('Install it from the app')}));
    else{if(l.votes){var rl=el('button','lk',${tq('Reviews')});rl.type='button';rl.onclick=function(){if(rv.firstChild){rv.innerHTML='';return}reviews(l,rv).catch(function(e){alert(e.message)})};f.appendChild(rl)}
      var fl=el('button','lk',${tq('Report')});fl.type='button';fl.title=${tq('Report a problem')};fl.onclick=function(){if(!ME){location.href=signin();return}report(l,sl,fl)};f.appendChild(fl)}
    c.appendChild(f);return c}
`;
