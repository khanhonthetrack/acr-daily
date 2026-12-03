// /remixer: ACR Remixer's community page (the user, 3 Dec 2026: "a space (in community i guess, call it ACR Remixer)
// where they can vote for seeds they like ... acr remixer has a ranking and possibility to drive"). Under the REMIX
// banner: the remixed stages the drivers scored, best first (src/stagevotes.js: 1 to 10 in the post-race interview,
// after driving one), each with its map (no satellite: the remixer's own roads), its seed and length, its score and
// how many gave one; DRIVE IT makes a rally of it (/rallies/new?remix=<level>:<seed>:<length>, the builder with that
// stage in it), COPY its numbers for an event's sheet. NEW: REMIX's days driven and not scored yet (a driver who drove
// one scores it here). ALL STAGES: the game's stages ranked the same way. A score of mine changes here too.

import { shell } from './leaguepages.js';
import { t, tq } from './i18n.js';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const CSS = `<style>
.rmx{max-width:1100px}
.rmxban{position:relative;overflow:hidden;min-height:230px;padding:26px 28px 22px;border:1px solid var(--line);
  background:linear-gradient(90deg,rgba(10,10,11,.96) 0%,rgba(10,10,11,.82) 42%,rgba(10,10,11,.2) 100%),url(/remix/banner.webp) center/cover no-repeat #111}
.rmxban .kick{color:#FF4655}
.rmxban h1{margin:6px 0 0;font:700 64px/1 'Barlow Condensed',sans-serif;letter-spacing:.02em}
.rmxban h1 span{color:#E30613}
.rmxban p{max-width:560px;color:var(--fg2);font-size:16px;line-height:1.5;margin:10px 0 0}
.rmxban .cite{margin-top:16px;font-size:12px;color:var(--fg3)}.rmxban .cite a{color:var(--fg2)}
@media(max-width:620px){.rmxban h1{font-size:44px}.rmxban{padding:20px 16px}}
.how{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 6px}
@media(max-width:720px){.how{grid-template-columns:1fr}}
.how div{background:var(--panel);border:1px solid var(--line);padding:12px 14px;font-size:14px;line-height:1.45;color:var(--fg2)}
.how b{display:block;color:var(--fg);font:600 15px/1.2 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;margin-bottom:4px}
.rtabs{display:flex;gap:4px;margin:22px 0 14px;border-bottom:1px solid var(--line)}
.rtabs button{background:none;border:0;border-bottom:3px solid transparent;color:var(--fg2);padding:10px 14px;cursor:pointer;
  font:600 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase}
.rtabs button.on{color:var(--fg);border-bottom-color:#E30613}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
.rc{position:relative;display:flex;flex-direction:column;background:var(--panel);border:1px solid var(--line);overflow:hidden}
.rc .map{position:relative;height:150px;background:#0E0E10;border-bottom:1px solid var(--line)}
.rc .map svg{display:block;width:100%;height:100%}
.rc .map .none{position:absolute;inset:0;display:grid;place-items:center;color:var(--fg3);font-size:13px}
.rc .rk{position:absolute;left:10px;top:8px;font:700 26px/1 'Barlow Condensed',sans-serif;color:var(--fg)}
.rc .body{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.rc h3{margin:0;font:600 20px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.04em}
.rc .sub{color:var(--fg2);font-size:13px}
.rc .sc{display:flex;align-items:baseline;gap:8px;margin-top:2px}
.rc .sc b{font:700 30px/1 'Barlow Condensed',sans-serif;color:#FFD60A}
.rc .sc small{color:var(--fg2);font-size:13px}
.rc .acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:auto;padding-top:8px}
.votes{display:flex;flex-wrap:wrap;gap:4px;align-items:center}
.votes span{color:var(--fg2);font-size:12px;margin-right:4px;text-transform:uppercase;letter-spacing:.08em}
.votes button{min-width:30px;height:30px;padding:0 6px;background:var(--panel2,#1A1A1E);border:1px solid var(--line2);color:var(--fg2);cursor:pointer;font:600 14px/1 Barlow,sans-serif}
.votes button.on{background:#FFD60A;border-color:#FFD60A;color:#0A0A0B}
.votes button:hover{color:var(--fg);border-color:var(--fg3)}
.glist{width:100%;border-collapse:collapse}
.glist td,.glist th{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}
.glist th{color:var(--fg2);font:600 12px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase}
.glist .num{text-align:right;white-space:nowrap}.glist b{color:#FFD60A}
.rmx .empty{padding:26px 18px}
</style>`;

export function remixerPage(env) {
  return shell('ACR Remixer · ACR Daily', `${CSS}
  <div class="rmx">
  <div class="rmxban"><div class="kick">${esc(t('Community'))}</div><h1>ACR-<span>REMIXER</span></h1>
    <p>${esc(t("Stages made from pieces of the game's own roads, joined in an order nobody had driven. Drivers score each one after driving it: the best are here, ready to drive again."))}</p>
    <div class="cite">${esc(t('Stages made with ACR Remixer by hiro98 and contributors (GPL-3.0):'))} <a href="https://github.com/vale981/acr-remixer" target="_blank" rel="noopener">github.com/vale981/acr-remixer</a></div></div>
  <div class="how">
    <div><b>1 · ${esc(t('Drive'))}</b>${esc(t('REMIX, a new stage every day, or any event with a remixed stage in it.'))}</div>
    <div><b>2 · ${esc(t('Score'))}</b>${esc(t('1 to 10 in the post-race interview. Only drivers who drove a stage can score it; an event\'s stages show here once it is over.'))}</div>
    <div><b>3 · ${esc(t('Drive it again'))}</b>${esc(t('DRIVE IT makes a rally of a stage you like, for you and anyone you invite.'))}</div>
  </div>
  <div class="rtabs" role="tablist"><button data-t="top" class="on">${esc(t('Top remixes'))}</button><button data-t="fresh">${esc(t('New'))}</button><button data-t="games">${esc(t('All stages'))}</button></div>
  <div id="list"><div class="empty">${esc(t('Loading…'))}</div></div>
  </div>`, `
  var D=null,TAB='top',MINE={};
  function rmxMap(box,pts){var NS='http://www.w3.org/2000/svg';
    if(!pts||pts.length<2){box.appendChild(el('div','none',${tq('Map once a driver has made it')}));return}
    // (turned along its longest way, to fill the card)
    var n=pts.length,mx=0,mz=0;pts.forEach(function(p){mx+=p[0];mz+=p[1]});mx/=n;mz/=n;var sxx=0,szz=0,sxz=0;
    pts.forEach(function(p){var x=p[0]-mx,z=p[1]-mz;sxx+=x*x;szz+=z*z;sxz+=x*z});var a=-0.5*Math.atan2(2*sxz,sxx-szz),c=Math.cos(a),s=Math.sin(a);
    var q=pts.map(function(p){var x=p[0]-mx,z=p[1]-mz;return[x*c-z*s,x*s+z*c]}),x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
    q.forEach(function(p){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1])});
    var W=320,H=150,pad=16,k=Math.min((W-2*pad)/Math.max(1,x1-x0),(H-2*pad)/Math.max(1,y1-y0)),ox=(W-(x1-x0)*k)/2,oy=(H-(y1-y0)*k)/2;
    var d=q.map(function(p,i){return(i?'L':'M')+((p[0]-x0)*k+ox).toFixed(1)+' '+((p[1]-y0)*k+oy).toFixed(1)}).join('');
    var sv=document.createElementNS(NS,'svg');sv.setAttribute('viewBox','0 0 '+W+' '+H);sv.setAttribute('preserveAspectRatio','xMidYMid meet');
    function path(st,w){var e=document.createElementNS(NS,'path');e.setAttribute('d',d);e.setAttribute('fill','none');e.setAttribute('stroke',st);e.setAttribute('stroke-width',w);
      e.setAttribute('stroke-linejoin','round');e.setAttribute('stroke-linecap','round');sv.appendChild(e)}
    path('#2B2B31',6);path('#F4F4F5',2.2);
    [[q[0],'#30D158'],[q[n-1],'#E30613']].forEach(function(x){var e=document.createElementNS(NS,'circle');e.setAttribute('cx',((x[0][0]-x0)*k+ox).toFixed(1));
      e.setAttribute('cy',((x[0][1]-y0)*k+oy).toFixed(1));e.setAttribute('r','4.5');e.setAttribute('fill',x[1]);sv.appendChild(e)});
    box.appendChild(sv)}
  function km(m){return (m/1000).toFixed(1)+' km'}
  function seedLine(x){return F(${tq('seed {0} · {1} asked')},x.seed,km(x.length))}
  // 1 to 10: mine (changed here), or a REMIX day I drove and haven't scored (on: 'hc:<date>')
  function voteRow(x,on){var v=el('div','votes'),cur=MINE[x.stage]||null;add(v,el('span',null,cur?${tq('Your score')}:${tq('Your score?')}));
    for(var i=1;i<=10;i++)(function(i){var b=el('button',cur===i?'on':null,String(i));b.type='button';b.title=F(${tq('Score it {0} out of 10')},i);
      b.onclick=function(){var body=on?{on:on,score:i}:{stage:x.stage,score:i};[].forEach.call(v.querySelectorAll('button'),function(y){y.disabled=true});
        api('/api/stages/vote',body).then(function(j){MINE[x.stage]=i;if(j.avg!=null){x.avg=j.avg;x.n=j.n}draw()},function(e){alert(e.message);draw()})};v.appendChild(b)})(i);
    return v}
  function card(x,rank){var c=el('div','rc'),m=el('div','map');rmxMap(m,x.route);if(rank)m.appendChild(el('div','rk','#'+rank));c.appendChild(m);
    var b=el('div','body');add(b,el('h3',null,x.rally+' '+x.name),el('div','sub',seedLine(x)+(x.date?' · REMIX '+FDATE(Date.parse(x.date+'T12:00:00Z')):'')));
    if(x.n){var s=el('div','sc');add(s,el('b',null,x.avg.toFixed(1)),el('small',null,'/10 · '+F(x.n===1?${tq('{0} score')}:${tq('{0} scores')},x.n)));b.appendChild(s)}
    else b.appendChild(el('div','sub',x.drivers?F(x.drivers===1?${tq('{0} driver · not scored yet')}:${tq('{0} drivers · not scored yet')},x.drivers):${tq('Not scored yet')}));
    if(ME&&(MINE[x.stage]||x.drove))b.appendChild(voteRow(x,MINE[x.stage]?null:x.on));
    var acts=el('div','acts'),go=el('a','btn small',${tq('Drive it')});go.href='/rallies/new?remix='+encodeURIComponent(x.level+':'+x.seed+':'+x.length);
    go.title=${tq('Make a rally of this stage')};var cp=el('button','btn small ghost',${tq('Copy')});cp.type='button';cp.title=${tq('Its numbers, for an event or a sheet')};
    cp.onclick=function(){var s='remix:'+x.level+':'+x.seed+':'+x.length;(navigator.clipboard?navigator.clipboard.writeText(s):Promise.reject()).then(function(){cp.textContent=${tq('Copied')}},function(){prompt('',s)})};
    add(acts,go,cp);b.appendChild(acts);c.appendChild(b);return c}
  function draw(){var L=$('list');L.innerHTML='';if(!D)return;
    if(TAB==='games'){if(!D.games.length){L.appendChild(el('div','empty',${tq('No stage scored yet. Score one in the post-race interview after your next run.')}));return}
      var tb=el('table','glist'),h=el('tr');[['#',''],[${tq('Stage')},''],[${tq('Score')},'num'],[${tq('Scores')},'num']].forEach(function(x){h.appendChild(el('th',x[1],x[0]))});tb.appendChild(h);
      D.games.forEach(function(x,i){var r=el('tr');add(r,el('td',null,String(i+1)),el('td',null,x.track),add(el('td','num'),el('b',null,x.avg.toFixed(1))),el('td','num',String(x.n)));
        if(ME&&MINE[x.stage]){var td=el('td');td.appendChild(voteRow(x,null));r.appendChild(td)}tb.appendChild(r)});L.appendChild(tb);return}
    var xs=TAB==='top'?D.top:D.fresh;
    if(!xs.length){L.appendChild(el('div','empty',TAB==='top'?${tq('A remixed stage is listed here once 3 drivers have scored it. Drive REMIX and score it in the post-race interview.')}:${tq('Nothing new: every REMIX stage driven so far is in TOP REMIXES.')}));return}
    var g=el('div','cards');xs.forEach(function(x,i){g.appendChild(card(x,TAB==='top'?i+1:0))});L.appendChild(g)}
  [].forEach.call(document.querySelectorAll('.rtabs button'),function(b){b.onclick=function(){TAB=b.dataset.t;
    [].forEach.call(document.querySelectorAll('.rtabs button'),function(y){y.classList.toggle('on',y===b)});draw()}});
  account().then(function(){return api('/api/remixer')}).then(function(j){D=j;MINE=j.mine||{};if(!j.top.length&&j.fresh.length){TAB='fresh';
      [].forEach.call(document.querySelectorAll('.rtabs button'),function(y){y.classList.toggle('on',y.dataset.t==='fresh')})}draw()},
    function(e){$('list').innerHTML='';$('list').appendChild(el('div','empty',e.message))});
  `, env, { title: 'ACR Remixer', description: t('Remixed stages the drivers liked best, scored after driving them, ready to drive again.') });
}
