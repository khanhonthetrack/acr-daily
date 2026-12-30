// How many are online, drawn (src/presence.js countOnline keeps the numbers, a count every 5 minutes): the ranges to pick, how many
// now and the most, two charts to point at (how many, and in % of the players on Steam), each day's highest as a table to unfold. For the admin page's Online tab and COMMUNITY's Stats
// (/stats, src/onlinepage.js; the user, 30 Dec 2026: "You can also put this in the community tab (stats), just above donate").

export const ONLINE_CSS = `.onl .lead{color:var(--fg2);font-size:15px;line-height:1.5;max-width:80ch;margin:0 0 14px}
.onl .rng{display:flex;flex-wrap:wrap;gap:8px}.onl .rng button{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;
  padding:10px 13px;border:1px solid var(--line2);background:none;color:var(--fg);cursor:pointer}.onl .rng button:hover{border-color:var(--fg2)}
.onl .rng button[aria-pressed=true]{border-color:var(--fg);background:var(--fg);color:#0A0A0B}
.onl .rng button:focus-visible{outline:2px solid var(--fg);outline-offset:2px}
.onl .nums{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.onl .nums+.rng{margin-top:20px}.onl .num{border:1px solid var(--line);background:var(--panel);padding:12px 16px;min-width:150px;flex:0 1 auto}
.onl .num b{display:block;font:700 34px/1.1 'Barlow Condensed',sans-serif}.onl .num span{color:var(--fg2);font-size:13px}
.onl .plot{position:relative;border:1px solid var(--line);background:var(--panel);padding:14px 16px 10px;margin-top:10px}
.onl .plot h3{font:600 18px/1.2 'Barlow Condensed',sans-serif;margin:0;text-transform:none;letter-spacing:0}
.onl .plot svg{display:block;width:100%;height:auto;margin-top:8px;touch-action:pan-y}.onl .plot svg text{font:12px Barlow,sans-serif;fill:var(--fg2)}
.onl .tip{position:absolute;pointer-events:none;background:#000;border:1px solid var(--line2);padding:6px 9px;font-size:13px;white-space:nowrap}.onl .tip b{font-weight:600}
.onl table{border-collapse:collapse;margin-top:14px;font-size:14px;width:auto}.onl th,.onl td{padding:5px 18px 5px 0;text-align:right;border-bottom:1px solid var(--line);background:none}
.onl th:first-child,.onl td:first-child{text-align:left}.onl th{color:var(--fg2);font-weight:500;text-transform:none;letter-spacing:0;font-size:14px}
.onl th:last-child,.onl td:last-child{padding-right:0}@media (max-width:700px){.onl th,.onl td{padding-right:12px;font-size:13px}}
.onl details{margin-top:14px}.onl summary{cursor:pointer;color:var(--fg2);font-size:14px;padding:6px 0;width:max-content}.onl summary:hover{color:var(--fg)}.onl details table{margin-top:4px}
.onl .none{color:var(--fg2);padding:18px 0}.onl [hidden]{display:none!important}`;

/** One line over time, to point at: statPlot(into, title, points [[ms, value...]], which value, ms a point covers, the days shown, the dates' language) */
const PLOT_JS = `function share(x){return (x<10?Math.round(x*10)/10:Math.round(x))+'%'}
function statPlot(into,title,P,c,step,DAYS,LC,pct){
  function e(tag,cls,text){var x=document.createElement(tag);if(cls)x.className=cls;if(text!=null)x.textContent=String(text);return x}
  function n(x){return x.toLocaleString(LC)}
  function at(t){return new Date(t).toLocaleString(LC,!DAYS?{weekday:'short',day:'numeric',month:'short'}:{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
  P=P.filter(function(p){return p[c]!=null});if(!P.length)return;
  var box=e('div','plot');box.appendChild(e('h3',null,title));into.appendChild(box);
  var W=Math.max(260,box.clientWidth-32),H=220,L=40,B=24,T=10,t1=P[P.length-1][0]+step,t0=Math.min(P[0][0],t1-6*step),hi=Math.max.apply(null,P.map(function(p){return p[c]}));
  // (round steps, at most 5 lines)
  var g=1;[1,2,5,10,20,50,100,200,500,1000,2000,5000,10000].some(function(x){g=x;return hi/x<=4});var top=Math.max(g,Math.ceil(hi/g)*g);
  function X(t){return L+(W-L-6)*(t-t0)/(t1-t0)}function Y(v){return T+(H-T-B)*(1-v/top)}
  var s='';for(var v=0;v<=top;v+=g)s+='<line x1="'+L+'" x2="'+(W-6)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="'+(v?'#26262b':'#474747')+'"/><text x="'+(L-8)+'" y="'+(Y(v)+4)+'" text-anchor="end">'+v+(pct?'%':'')+'</text>';
  // the days (or hours, months) along the bottom, where there is room for the word
  var d=new Date(t0),hrs=DAYS===1,mon=!DAYS&&t1-t0>62*86400000,last=-1e9,wide=hrs?68:52;d.setMinutes(0,0,0);if(!hrs)d.setHours(0);if(mon)d.setDate(1);
  for(var i=0;i<400&&+d<=t1;i++){if(+d>=t0&&X(+d)-last>=wide&&X(+d)<W-wide&&(!hrs||d.getHours()%3===0)){last=X(+d);
      s+='<line x1="'+last+'" x2="'+last+'" y1="'+T+'" y2="'+(H-B)+'" stroke="#1f1f23"/><text x="'+(last+4)+'" y="'+(H-7)+'">'+
        d.toLocaleString(LC,hrs?{hour:'2-digit',minute:'2-digit'}:mon?{month:'short'}:{day:'numeric',month:'short'}).replace(/[<&]/g,'')+'</text>'}
    if(hrs)d.setHours(d.getHours()+1);else if(mon)d.setMonth(d.getMonth()+1);else d.setDate(d.getDate()+1)}
  // (a break where nothing was counted; the hours before the counts began are an hour apart)
  var runs=[],cur=null;P.forEach(function(p,i){if(!cur||p[0]-P[i-1][0]>Math.max(2.5*step,4500000)){cur=[];runs.push(cur)}cur.push([X(p[0]+step/2),Y(p[c])])});
  runs.forEach(function(r){var l=r.map(function(z){return z[0].toFixed(1)+','+z[1].toFixed(1)}).join('L');
    s+='<path d="M'+l+'L'+r[r.length-1][0].toFixed(1)+','+Y(0)+'L'+r[0][0].toFixed(1)+','+Y(0)+'Z" fill="#338ced" opacity=".14"/><path d="M'+l+(r.length<2?'h.01':'')+
      '" fill="none" stroke="#338ced" stroke-width="'+(r.length<2?6:2)+'" stroke-linejoin="round" stroke-linecap="round"/>'});
  s+='<g visibility="hidden"><line y1="'+T+'" y2="'+(H-B)+'" stroke="#9c9c9c"/><circle r="5" fill="#338ced" stroke="#111113" stroke-width="2"/></g>';
  var h=e('div');h.innerHTML='<svg width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'" role="img">'+s+'</svg>';var svg=h.firstChild;svg.setAttribute('aria-label',title);box.appendChild(svg);
  var tip=e('div','tip'),mark=svg.lastChild;tip.hidden=true;box.appendChild(tip);
  svg.onpointermove=svg.onpointerdown=function(ev){var b=svg.getBoundingClientRect(),x=(ev.clientX-b.left)*W/b.width,p=P[0];
    P.forEach(function(z){if(Math.abs(X(z[0]+step/2)-x)<Math.abs(X(p[0]+step/2)-x))p=z});var px=X(p[0]+step/2),py=Y(p[c]);
    mark.setAttribute('visibility','visible');mark.firstChild.setAttribute('x1',px);mark.firstChild.setAttribute('x2',px);mark.lastChild.setAttribute('cx',px);mark.lastChild.setAttribute('cy',py);
    tip.textContent='';tip.appendChild(e('b',null,pct?share(p[c]):n(p[c])));tip.appendChild(document.createTextNode('  '+at(p[0])+(pct?' \\u00b7 Steam: '+n(p[4]):'')));tip.hidden=false;tip.style.left=Math.max(4,Math.min(px+24,box.clientWidth-tip.offsetWidth-6))+'px';tip.style.top='34px'};
  svg.onpointerleave=function(){tip.hidden=true;mark.setAttribute('visibility','hidden')}}`;

/** The view's script: onlineView(into, {load: days -> Promise of GET /api/online's answer, failed(e)}) -> {load()}.
 *  tq: the words as the page's script takes them (tq: in the reader's language). loc: the language the dates are in. */
export const onlineJs = (tq, loc = 'undefined') => `${PLOT_JS}
function onlineView(into,o){
  var DAYS=7,FOLD=false,J=null,TOP=null,LC=${loc},RNG=[[1,${tq('24 hours')}],[7,${tq('7 days')}],[30,${tq('30 days')}],[0,${tq('All time')}]];into.classList.add('onl');
  function e(tag,cls,text){var x=document.createElement(tag);if(cls)x.className=cls;if(text!=null)x.textContent=String(text);return x}
  function put(p){for(var i=1;i<arguments.length;i++)p.appendChild(typeof arguments[i]==='string'?document.createTextNode(arguments[i]):arguments[i]);return p}
  function n(x){return x.toLocaleString(LC)}
  function when(t){return new Date(t).toLocaleString(LC,{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
  // (fresh: opened, or five minutes on. Another range picked changes the chart alone, never the numbers above it)
  function load(fresh){var d=DAYS;return o.load(d).then(function(j){if(d!==DAYS)return;J=j;if(fresh||!TOP)TOP={now:j.now,peak:j.peak,steam:j.steam};draw()}).catch(function(x){if(o.failed)o.failed(x)})}
  function draw(){into.innerHTML='';J.points=J.points.filter(function(p){return p[1]!=null});   // (the days before LIVE NOW have no number)
    into.appendChild(e('p','lead',${tq('Updated every 5 minutes.')}+(J.since&&J.points.length&&J.points[0][0]<J.since-J.stepMs?' '+${tq('Before {0}: estimates.')}.replace('{0}',new Date(J.since).toLocaleDateString(LC,{day:'numeric',month:'short',year:'numeric'})):'')));
    var s=e('div','nums'),k=TOP.peak;function num(v,w,about){s.appendChild(put(e('div','num'),e('b',null,(about?'~':'')+n(v)),e('span',null,w)))}
    num(TOP.now,${tq('online now')});if(TOP.steam)s.appendChild(put(e('div','num'),e('b',null,share(100*TOP.now/TOP.steam)),e('span',null,${tq('of Steam players')})));if(k){if(k.apps)num(k.apps[0],${tq('peak online')}+', '+when(k.apps[1]),k.apps[2])}into.appendChild(s);
    var r=e('div','rng');RNG.forEach(function(g){var b=e('button',null,g[1]);b.type='button';b.setAttribute('aria-pressed',String(g[0]===DAYS));b.onclick=function(){DAYS=g[0];load(false)};r.appendChild(b)});into.appendChild(r);
    if(!J.points.length){into.appendChild(e('div','none',${tq('No data yet.')}));return}
    plot(1,${tq('Players online')});plot(3,${tq('% of Steam players')},true);
    // (each day's highest: the same numbers to read)
    var days=[],by={};J.points.forEach(function(p){var d=new Date(p[0]).toLocaleDateString(LC,{weekday:'short',day:'numeric',month:'short',year:DAYS?undefined:'numeric'});
      if(!by[d]){by[d]=[d,null];days.push(by[d])}if(p[1]!=null)by[d][1]=Math.max(by[d][1]||0,p[1]);});
    var t=e('table');t.appendChild(put(e('tr'),e('th',null,${tq('Day')}),e('th',null,${tq('Online')})));
    var f=e('details');f.open=FOLD;f.ontoggle=function(){FOLD=f.open};f.appendChild(e('summary',null,${tq('Daily peaks')}));days.reverse().forEach(function(d){t.appendChild(put(e('tr'),e('td',null,d[0]),e('td',null,d[1]==null?'\\u2013':n(d[1]))))});f.appendChild(t);into.appendChild(f)}
  function plot(c,title,pct){statPlot(into,title,J.points,c,J.stepMs,DAYS,LC,pct)}
  var wide=0;addEventListener('resize',function(){if(J&&into.clientWidth&&into.clientWidth!==wide){wide=into.clientWidth;draw()}});
  return {load:function(){return load(true)}}}`;
