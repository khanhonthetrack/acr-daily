// A driver's mod on the map (24 Dec 2026, the user: "For tracks the submitter should say how to get the map and satellite").
//
// The map asks nobody anything: a stage's line is the road its sender drove (src/mods.js modRun). The satellite pictures
// need one thing more, where on Earth that road is, and the game's files don't say. The game's own stages were laid on the
// real roads by hand (tools/gamefiles/geo -> geofits.js); a driver's stage by its sender, on /mods: once they have driven
// it, "Put it on the map" shows its line on satellite pictures and they pull its two ends onto the real road. What comes
// out is what geofits.js holds for the others: [lat, lon, rotDeg, scale] of the game's (0, 0), mirrored in x. An invented
// place has none, and just has no satellite picture.
//
// A mod's stages are often one piece of ground (a stage, its reverse, its short cuts): placing one places the others too,
// unless they are unticked. Kept in mods.earth: {stage id in small letters: [lat, lon, rotDeg, scale]}.
import { t, tq } from './i18n.js';

/** A road's line with few points, its shape kept (Ramer-Douglas-Peucker, the tolerance grown until it fits): whole metres. */
export function thinLine(points, max = 40) {
  const p = (points || []).map((q) => [Math.round(q[0]), Math.round(q[1])]);
  if (p.length <= max) return p;
  const off = (a, b, q) => {
    const dx = b[0] - a[0], dz = b[1] - a[1], l = dx * dx + dz * dz;
    const k = l ? Math.max(0, Math.min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dz) / l)) : 0;
    return Math.hypot(q[0] - a[0] - k * dx, q[1] - a[1] - k * dz);
  };
  for (let tol = 2; ; tol *= 1.6) {
    const keep = new Set([0, p.length - 1]), todo = [[0, p.length - 1]];
    while (todo.length && keep.size <= max) {
      const [i, j] = todo.pop();
      let far = 0, at = -1;
      for (let k = i + 1; k < j; k++) { const d = off(p[i], p[j], p[k]); if (d > far) { far = d; at = k; } }
      if (far > tol) { keep.add(at); todo.push([i, at], [at, j]); }
    }
    if (keep.size <= max) return [...keep].sort((a, b) => a - b).map((i) => p[i]);
  }
}

/** What the page sends for a stage: [lat, lon, rotDeg, scale] -> the same, rounded, or null when it can't be one. Mods are
 *  built 1:1 or nearly (the game's own Saverne is 1.02). */
export function checkEarth(v) {
  if (!Array.isArray(v) || v.length !== 4 || !v.every((x) => typeof x === 'number' && Number.isFinite(x))) return null;
  const [lat, lon, rot, k] = v;
  if (Math.abs(lat) > 85 || Math.abs(lon) > 180 || k < 0.85 || k > 1.18) return null;
  return [+lat.toFixed(7), +lon.toFixed(7), +((rot % 360 + 360) % 360).toFixed(2), +k.toFixed(4)];
}

export const PLACE_CSS = `
body.placing{overflow:hidden}body.placing #bmc-wbtn{display:none!important}   /* (the coffee button's own z-index is above everything) */
.plc{position:fixed;inset:0;z-index:60;background:var(--bg);display:grid;grid-template-columns:minmax(0,1fr) 360px}
.plc[hidden],.plc [hidden]{display:none!important}
.plc .mp{background:#111;min-height:0}
.plc .sd{border-left:1px solid var(--line);padding:22px 20px;overflow:auto;display:flex;flex-direction:column;gap:14px}
.plc h2{margin:0;border:0;padding:0;font-size:30px}
.plc ol{margin:0;padding-left:18px;color:var(--fg2);font-size:14px;line-height:1.5}
.plc ol b{color:var(--fg);font-weight:600}
.plc .end{display:inline-block;width:11px;height:11px;border-radius:50%;border:2px solid #fff;vertical-align:-1px}
.plc .end.a{background:var(--good)}.plc .end.b{background:var(--acc)}
.plc .hits button{display:block;width:100%;text-align:left;background:none;border:0;border-top:1px solid var(--line);color:var(--fg);padding:8px 0;font:14px/1.3 Barlow,sans-serif;cursor:pointer}
.plc .hits button:hover{color:var(--mods)}
.plc label.tick{display:flex;gap:9px;align-items:flex-start;color:var(--fg);font-size:14px;margin:0}
.plc label.tick input{margin-top:3px;accent-color:var(--acc)}
.plc .go{display:flex;gap:8px;flex-wrap:wrap;margin-top:auto;padding-top:10px}
.plc .leaflet-marker-icon.end{display:block;width:22px;height:22px;box-shadow:0 0 0 2px #000a,0 2px 10px #000;cursor:grab}
@media(max-width:820px){.plc{grid-template-columns:1fr;grid-template-rows:52vh minmax(0,1fr)}.plc .sd{border-left:0;border-top:1px solid var(--line);padding:14px 16px}}
`;

/** The dialog's own markup, once a page. */
export const placeHtml = () => `<div class="plc" id="plc" role="dialog" aria-modal="true" aria-labelledby="plc-t" hidden><div class="mp" id="plc-map"></div><div class="sd">
  <h2 id="plc-t">${t('Put it on the map')}</h2>
  <label id="plc-w"><span>${t('Stage')}</span><select id="plc-s"></select></label>
  <label><span>${t('Find the place')}</span><input type="search" id="plc-q" maxlength="80" placeholder="${t('a town, or 48.0320, 7.1204')}"></label>
  <div class="hits" id="plc-h"></div>
  <ol><li>${t('Find the place, then pull the <b>start</b> {0} onto the real start of the stage.', '<i class="end a"></i>')}</li>
    <li>${t('Pull the other end {0} until the whole line lies on the real road.', '<i class="end b"></i>')}</li></ol>
  <label class="tick" id="plc-aw"><input type="checkbox" id="plc-a" checked><span style="all:unset">${t('Its other stages (thin lines) are on the same ground: place them with it')}</span></label>
  <div class="note" id="plc-n"></div>
  <div class="go"><button class="btn" id="plc-ok" type="button">${t('Save the place')}</button><button class="btn ghost" id="plc-no" type="button">${t('Cancel')}</button>
    <button class="linkbtn" id="plc-x" type="button" hidden>${t('Take it off the map')}</button></div>
  <div class="msg" id="plc-m"></div></div></div>`;

/** Browser code: placeMod(mod id, done). The page has $, el, add, api, msg (the shell's) and earthLL (src/earth.js), and no `L` of its
 *  own: that is Leaflet. */
export const placeJs = () => `
  var PLC=null,plcN=0;
  function leaflet(){if(window.L&&window.L.map)return Promise.resolve();return new Promise(function(ok,no){
    var c=document.createElement('link');c.rel='stylesheet';c.crossOrigin='anonymous';c.href='https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css';
    c.integrity='sha512-h9FcoyWjHcOcmEVkxOfTLnmZFWIH0iZhZT1H2TbOq55xssQGEJHEaIm+PgoUaZbRvQTNTluNOEfb1ZRy6D3BOw==';document.head.appendChild(c);
    var s=document.createElement('script');s.crossOrigin='anonymous';s.src='https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js';
    s.integrity='sha512-puJW3E/qXDqYp9IfhAI54BJEaWIfloJ7JWs7OeD5i6ruC9JZL1gERT1wjtwXFlh7CjE7ZJ+/vcRZRkIYIb6p4g==';
    s.onload=function(){ok()};s.onerror=function(){no(new Error(${tq('The map could not be loaded: try again.')}))};document.head.appendChild(s)})}
  // the two ends of a line one pulls: its start, and its finish (a loop's: the point furthest from the start)
  function endsOf(p){var a=p[0],b=p[p.length-1],far=b;p.forEach(function(q){if(dist(a,q)>dist(a,far))far=q});return [a,dist(a,b)>.5*dist(a,far)?b:far]}
  function dist(a,b){return Math.sqrt((a[0]-b[0])*(a[0]-b[0])+(a[1]-b[1])*(a[1]-b[1]))}
  function metres(o,ll){return [(ll[1]-o[1])*111319.49*Math.cos(o[0]*Math.PI/180),(ll[0]-o[0])*111132.954]}   // east, north of o
  // where the game's (0, 0) is when a (game x, z) lies on A and b towards B ([lat, lon]): [lat, lon, rotDeg, scale]
  function fitOf(a,b,A,B){var g=[-(b[0]-a[0]),b[1]-a[1]],e=metres(A,B),r=Math.atan2(e[1],e[0])-Math.atan2(g[1],g[0]);
    var k=Math.max(.9,Math.min(1.1,Math.sqrt(e[0]*e[0]+e[1]*e[1])/(Math.sqrt(g[0]*g[0]+g[1]*g[1])||1))),c=Math.cos(r),s=Math.sin(r),x=-a[0]*k,z=a[1]*k,E=x*c-z*s,N=x*s+z*c,lat=A[0]-N/111132.954;
    return [lat,A[1]-E/(111319.49*Math.cos(lat*Math.PI/180)),r*180/Math.PI,k]}
  function placeMod(id,done){return Promise.all([leaflet(),api('/api/mods/'+id+'/map')]).then(function(r){var j=r[1];
    if(!j.stages.length)throw new Error(${tq('Drive a stage of it first: its line comes from your run.')});
    var M=PLC={id:id,j:j,done:done,at:0,fit:null,lines:[],pins:[]};$('plc').hidden=false;document.body.classList.add('placing');msg('plc-m','');
    M.map=L.map('plc-map');L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Imagery &copy; Esri, Maxar, Earthstar Geographics'}).addTo(M.map);
    var s=$('plc-s');s.innerHTML='';j.stages.forEach(function(x,i){var o=el('option',null,x.name);o.value=i;s.appendChild(o)});
    $('plc-w').hidden=$('plc-aw').hidden=j.stages.length<2;$('plc-q').value=j.location||'';$('plc-h').innerHTML='';pick(Math.max(0,j.stages.findIndex(function(x){return !x.earth})));
    if(!j.stages.some(function(x){return x.earth}))find()})}
  // a stage taken up: where it is, or as its neighbour lies; with nothing known yet, in the middle of the map
  function pick(i){var M=PLC,x=M.j.stages[i],by=M.j.stages.filter(function(y){return y.earth})[0];M.at=i;$('plc-s').value=i;M.ends=endsOf(x.points);
    var known=x.earth||(by&&by.earth);M.fit=known||M.fit;if(!M.fit)M.map.setView([48,8],5);else M.map.fitBounds(x.points.map(function(p){return earthLL(M.fit,p)}),{padding:[60,60]});
    $('plc-x').hidden=!x.earth;draw()}
  function drop(ll){var M=PLC,x=M.j.stages[M.at];
    // (the game's own ground lies turned about 270 degrees, every stage of it: a start, not a rule)
    M.fit=turned(ll,270);M.map.fitBounds(x.points.map(function(p){return earthLL(M.fit,p)}),{padding:[60,60]});draw()}
  function turned(A,deg){var a=PLC.ends[0],r=deg*Math.PI/180,c=Math.cos(r),s=Math.sin(r),x=-a[0],z=a[1],lat=A[0]-(x*s+z*c)/111132.954;
    return [lat,A[1]-(x*c-z*s)/(111319.49*Math.cos(lat*Math.PI/180)),deg,1]}
  function draw(){var M=PLC,x=M.j.stages[M.at];M.lines.concat(M.pins).forEach(function(l){l.remove()});M.lines=[];M.pins=[];$('plc-ok').disabled=!M.fit;if(!M.fit)return;
    var ll=function(p){return earthLL(M.fit,p)},all=M.j.stages.length>1&&$('plc-a').checked;
    if(all)M.j.stages.forEach(function(y,i){if(i!==M.at)M.lines.push(L.polyline(y.points.map(ll),{color:'#fff',weight:2,opacity:.65,interactive:false}).addTo(M.map))});
    M.lines.push(L.polyline(x.points.map(ll),{color:'#000',weight:8,opacity:.45,interactive:false}).addTo(M.map),L.polyline(x.points.map(ll),{color:'#FF9F0A',weight:4,interactive:false}).addTo(M.map));
    M.pins=M.ends.map(function(e,k){var m=L.marker(ll(e),{draggable:true,autoPan:true,keyboard:false,icon:L.divIcon({className:'end '+(k?'b':'a'),iconSize:[22,22]})}).addTo(M.map);
      m.on('drag',function(){var q=m.getLatLng(),o=earthLL(M.fit,M.ends[1-k]);
        // (the start carries the whole line along; the other end turns it, and stretches it a tenth at most)
        if(k)M.fit=fitOf(M.ends[0],M.ends[1],o,[q.lat,q.lng]);
        else{var was=earthLL(M.fit,M.ends[0]);M.fit=[M.fit[0]+q.lat-was[0],M.fit[1]+q.lng-was[1],M.fit[2],M.fit[3]]}
        lay(k)});
      m.on('dragend',draw);return m});
    note()}
  function lay(moving){var M=PLC,ll=function(p){return earthLL(M.fit,p)},n=0;
    if(M.lines.length>2)M.j.stages.forEach(function(y,i){if(i!==M.at)M.lines[n++].setLatLngs(y.points.map(ll))});
    var x=M.j.stages[M.at];M.lines[n].setLatLngs(x.points.map(ll));M.lines[n+1].setLatLngs(x.points.map(ll));
    M.pins.forEach(function(m,k){if(k!==moving)m.setLatLng(ll(M.ends[k]))});note()}
  function note(){var k=PLC.fit[3];$('plc-n').textContent=Math.abs(k-1)<.005?'':F(${tq('Drawn at {0} % of its size in the game to reach both ends. Most stages are 100 %.')},(k*100).toFixed(1))}
  function find(){var q=$('plc-q').value.trim(),box=$('plc-h'),no=++plcN;box.innerHTML='';if(!q)return;
    var m=/(-?\\d{1,2}\\.\\d+)[,\\s]+(-?\\d{1,3}\\.\\d+)/.exec(q);if(m){drop([+m[1],+m[2]]);return}      // (coordinates, or a map's address with them in it)
    api('/api/places?q='+encodeURIComponent(q)).then(function(j){if(no!==plcN||!PLC)return;if(!j.places.length)box.appendChild(el('div','note',${tq('No place found with that name.')}));
      j.places.slice(0,5).forEach(function(p){var b=el('button',null,p.label);b.type='button';b.onclick=function(){box.innerHTML='';drop([p.lat,p.lon])};box.appendChild(b)})},function(e){box.appendChild(el('div','note',e.message))})}
  function shut(){$('plc').hidden=true;document.body.classList.remove('placing');if(PLC&&PLC.map)PLC.map.remove();PLC=null}
  function save(fit){var M=PLC,s={},all=fit&&M.j.stages.length>1&&$('plc-a').checked;
    M.j.stages.forEach(function(x,i){if(i===M.at||all)s[x.stageId]=fit});$('plc-ok').disabled=true;
    return api('/api/mods/'+M.id+'/map',{stages:s}).then(function(){var d=M.done;shut();if(d)d()},function(e){$('plc-ok').disabled=false;msg('plc-m',e.message)})}
  $('plc-s').onchange=function(){pick(+this.value)};$('plc-a').onchange=function(){draw()};$('plc-no').onclick=shut;
  $('plc-ok').onclick=function(){save(PLC.fit)};$('plc-x').onclick=function(){save(null)};
  var plcT=0;$('plc-q').oninput=function(){clearTimeout(plcT);plcT=setTimeout(find,500)};
  $('plc-q').onkeydown=function(e){if(e.key==='Enter'){e.preventDefault();clearTimeout(plcT);find()}};
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&PLC)shut()});
`;
