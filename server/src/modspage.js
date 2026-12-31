// /mods: the drivers' own mods (src/mods.js), stages and cars, and after them the ones the site has had all along
// (src/community.js: a page with nothing of the drivers' yet isn't an empty one). Each a card: its picture with its name
// on it, the road itself (as its sender drove it; on the satellite picture where they have put it on the map) or a car's
// class as on its door, who made it, the stars, DOWNLOAD (its author's link, counted), a rally on it, "Report".
//
// The user, 24 Dec 2026: "Make a pass on the mod page, it looks very blank no effort". So: what is on it is the mods' own
// (photos, roads, lengths, makers), in the colours a rally has: the picture at the top is a start line of one of them,
// what happens to a mod sent in is told by the boards along a stage, the surfaces have their colours. The driver's own mods
// come first, a tile a stage they still have to drive. Sharing one has a page of its own (/mods/new, src/modsendpage.js).
// In the leagues' look (src/leaguepages.js shell), as the liveries' page is.

import { t, tq, tqp } from './i18n.js';
import { shell } from './leaguepages.js';
import { earthJs } from './earth.js';
import { placeHtml, placeJs } from './modmap.js';
import { cardJs, HERO, MODS_CSS } from './modcard.js';
import { CLAIM, hosting } from './modhost.js';

const CSS = `<style>${MODS_CSS}
.ckd{display:flex;align-items:center;gap:8px;margin:0;color:var(--fg);cursor:pointer}.ckd input{width:18px;height:18px;margin:0;accent-color:#30D158}.ckd span{margin:0;font:600 14px/1 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg)}</style>`;

// The boards along a rally stage, in their colours: the clock of the time control, the start's flag, STOP, the chequered
// flag of the finish, and the end of the control
const board = (bg, inner) => `<svg viewBox="0 0 64 64" aria-hidden="true"><rect x="2" y="2" width="60" height="60" rx="5" fill="${bg}"/><rect x="5.5" y="5.5" width="53" height="53" rx="3" fill="none" stroke="#fff" stroke-width="2"/>${inner}</svg>`;
const BOARDS = {
  clock: board('#D5121E', '<circle cx="32" cy="32" r="16" fill="#fff"/><path d="M32 21v11l8 5" fill="none" stroke="#0A0A0B" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>'),
  flag: board('#D5121E', '<path d="M22 50V15" stroke="#fff" stroke-width="4" stroke-linecap="round"/><path d="M24 16c7-4 11 4 19 0v17c-8 4-12-4-19 0z" fill="#fff"/>'),
  stop: board('#D5121E', '<text x="32" y="38.500" text-anchor="middle" font-family="Barlow Condensed,sans-serif" font-weight="800" font-size="20" letter-spacing=".5" fill="#fff">STOP</text>'),
  finish: board('#D5121E', `<g transform="translate(17 17)">${[0, 1, 2, 3].flatMap((y) => [0, 1, 2, 3].map((x) => `<rect x="${x * 7.5}" y="${y * 7.5}" width="7.5" height="7.5" fill="${(x + y) % 2 ? '#0A0A0B' : '#fff'}"/>`)).join('')}</g>`),
  end: '<svg viewBox="0 0 64 64" aria-hidden="true"><rect x="2" y="2" width="60" height="60" rx="5" fill="#E8D9B5"/><path d="M14 44 40 14M20 50 46 20M26 56 52 26" transform="translate(-1 -3)" stroke="#0A0A0B" stroke-width="3.5"/></svg>',
};

export function modsPage(env) {
  const here = hosting(env);         // (files can be kept here: the author picks, src/modhost.js)
  return shell(t('Mods') + ' · ACR Daily', `${CSS}<div class="mds">
  <section class="mh"><div class="bg"></div><div class="tx"><div class="kick">${t('Community')}</div><h1>${t('Mods')}</h1>
    <p>${t('Stages and cars made by drivers, for everyone. Install them from the ACR Daily app, then race them in community time trials, rallies and championships.')}</p>
    <div class="act"><a class="btn" href="/mods/submit">${t('Share your mod')}</a><a class="btn ghost" href="#how">${t('How it works')}</a></div></div>
    <div class="bar"><div id="nums"></div><em>${t('In the picture: {0}, by {1}', HERO.stage, HERO.by)}</em></div></section>

  <div id="minebox" hidden><h2>${t('Your mods')}</h2><div id="mine"></div></div>

  <h2>${t('Stages and cars')}</h2>
  <div class="mt"><div class="tabs" id="kinds"></div>
    <input type="search" id="q" maxlength="60" placeholder="${t('Search: a place, a maker, a car')}" aria-label="${t('Search')}">
    <select id="sort" aria-label="${t('Sort by')}"><option value="top">${t('Top rated')}</option><option value="new">${t('Newest')}</option><option value="clicks">${t('Most downloaded')}</option></select>
    <label class="ckd"><input type="checkbox" id="ckd"><span>${t('Checked only')}</span></label></div>
  <div id="list"><div class="empty">${t('Loading…')}</div></div>

  <h2 id="how">${t('How it works')}</h2>
  <div class="road">
    <div>${BOARDS.clock}<b>${t('Share it')}</b>${here ? t('Upload your stage or car, or link to where it already is.') : t('Tell us about your stage or car, and link to where people can download it.')}</div>
    <div>${BOARDS.flag}<b>${t('Drive it')}</b>${t("A stage or a car opens for rallies with its first clean run, yours or anyone's.")}</div>
    <div>${BOARDS.stop}<b>${t('We check it')}</b>${t('Once a week we try all that came in. Until it is published, nobody else can see it.')}</div>
    <div>${BOARDS.finish}<b>${t('Race on it')}</b>${t('Now anyone can use it in rallies, championships and community time trials. Dailies and ranked never need a mod.')}</div>
    <div>${BOARDS.end}<b>${t('Hear what they think')}</b>${t('Drivers give it stars and leave a few words.')}</div>
  </div>
  <div class="act2"><a class="btn" href="/mods/submit">${t('Share your mod')}</a></div>

  <h2 id="claim">${t('Is this your work?')}</h2>
  <div class="claim"><p class="note">${t("If someone shared your work here without asking you, tell us and we'll sort it out. You don't need an account.")}</p>
    <button class="btn ghost" type="button" id="c-open">${t('Tell us about it')}</button>
    <form id="c" hidden novalidate>
      <label><span>${t('Which mod?')}</span><select id="c-mod"><option value="">${t('Choose')}</option></select></label>
      <div class="two"><label><span>${t('Your name')}</span><input type="text" id="c-name" maxlength="${CLAIM.name[1]}" autocomplete="name"></label>
        <label><span>${t('Your email')}</span><input type="email" id="c-email" maxlength="254" autocomplete="email"></label></div>
      <label><span>${t("What's yours, and where can we see the original?")}</span><textarea id="c-text" maxlength="${CLAIM.text[1]}"></textarea></label>
      <div class="row"><button class="btn" id="c-send" type="submit">${t('Send')}</button></div></form><div class="msg" id="c-msg"></div></div>
  ${placeHtml()}
  <div class="zoom" id="zoom" hidden><img id="zoomimg" alt=""></div>`, `
  ${earthJs()}
  ${placeJs()}
  var LIST={all:[],shelf:[],kind:'',sort:'top',q:'',mine:[],checked:false};
  function remember(k,v){try{localStorage.setItem(k,v)}catch(e){}}
  function recall(k){try{return localStorage.getItem(k)||''}catch(e){return ''}}
  var params=new URLSearchParams(location.search);
  LIST.kind=['track','car'].indexOf(params.get('kind'))>=0?params.get('kind'):'';
  LIST.sort=['top','new','clicks'].indexOf(recall('acr-mod-sort'))>=0?recall('acr-mod-sort'):'top';
  $('sort').value=LIST.sort;

  ${cardJs()}
  function everything(){return LIST.all.concat(LIST.shelf)}
  function tabs(){var b=$('kinds');b.innerHTML='';KINDS.forEach(function(k){var n=everything().filter(function(l){return !k[0]||l.kind===k[0]}).length;
    var x=el('button',LIST.kind===k[0]?'on':'',k[1]);x.type='button';x.appendChild(el('i',null,String(n)));x.setAttribute('aria-pressed',LIST.kind===k[0]);x.onclick=function(){LIST.kind=k[0];var u=new URL(location.href);
      if(LIST.kind)u.searchParams.set('kind',LIST.kind);else u.searchParams.delete('kind');u.hash='';history.replaceState(null,'',u);tabs();render()};b.appendChild(x)})}
  function numbers(){var all=everything(),n=$('nums'),st=all.reduce(function(a,l){return a+l.stages.length},0),cars=all.filter(function(l){return l.kind==='car'}).length,by={};
    all.forEach(function(l){by[l.author.toLowerCase()]=1});by=Object.keys(by).length;n.innerHTML='';
    [[${tqp('{0} stage', '{0} stages')},st],[${tqp('{0} car', '{0} cars')},cars],[${tqp('{0} maker', '{0} makers')},by]].forEach(function(x){var f=typeof x[0]==='string'?x[0]:x[0][Math.min(PI(x[1]),x[0].length-1)];
      n.appendChild(add(el('span'),FN(f,el('b',null,String(x[1])))))})}
  function render(){var box=$('list');box.innerHTML='';var q=LIST.q.trim().toLowerCase(),fits=function(l){return (!LIST.kind||l.kind===LIST.kind)&&(!q||
      [l.title,l.author,l.location,l.description,l.by&&l.by.name].concat(l.stages.map(function(s){return s.name})).join(' ').toLowerCase().indexOf(q)>=0)};
    // (best rated: all of them; else the drivers' own in the order picked, then the ones the app has had all along)
    var all=LIST.all.filter(function(l){return fits(l)&&(!LIST.checked||l.checked)}),shelf=LIST.shelf.filter(fits),list=LIST.sort==='top'?sorted(all.concat(shelf)):sorted(all).concat(shelf);
    if(!list.length){box.appendChild(el('div','empty',${tq('Nothing like that here yet.')}));return}
    var g=el('div','mg');list.forEach(function(l){g.appendChild(card(l))});box.appendChild(g);
    paginate(g,'md|'+LIST.kind+'|'+LIST.sort+'|'+(LIST.checked?1:0)+'|'+q,g,12,clamp)}
  function clamp(){[].forEach.call(document.querySelectorAll('.mg .desc'),function(p){if(p.offsetParent&&!p.classList.contains('open'))p.nextSibling.hidden=p.scrollHeight<=p.clientHeight+1})}
  // /mods#m12: that one in front of the others, whatever is picked at the top
  function open(){var m=/^#m(\\d+)$/.exec(location.hash);if(!m)return;var l=LIST.all.filter(function(x){return x.id===+m[1]})[0];if(!l)return;
    if(LIST.kind&&LIST.kind!==l.kind||LIST.q){LIST.kind=LIST.q='';$('q').value='';tabs();render()}
    var c=$('m'+l.id),g=c&&c.parentNode;if(!c)return;if(!c.offsetParent&&g.pageTo)g.pageTo(c);c.classList.add('hit');c.scrollIntoView({block:'center'})}
  window.addEventListener('hashchange',open);

  $('zoom').onclick=function(){$('zoom').hidden=true};
  document.addEventListener('keydown',function(e){if(e.key==='Escape')$('zoom').hidden=true});
  $('sort').onchange=function(){LIST.sort=this.value;remember('acr-mod-sort',LIST.sort);render()};
  $('ckd').onchange=function(){LIST.checked=this.checked;render()};
  $('q').oninput=function(){LIST.q=this.value;render()};

  // ---- my own: where each stands; change or take back one
  var SAID={testing:${tq('Your turn to drive')},pending:${tq('Being checked')},published:${tq('Published')},rejected:${tq('Not published')},hidden:${tq('Taken down')}};
  // what its sender still has to drive: a tile a stage, with the road of each one that is done
  function toDrive(l){var d=l.drive,b=el('div');if(l.waiting)b.appendChild(el('div','nt',F(${tq('Version {0} is ready for you to drive. The current one stays up until the new one is published.')},l.waiting)));
    if(l.kind==='track'){b.appendChild(el('div','n',P(${tqp('{1} of {0} stage driven', '{1} of {0} stages driven')},d.total,d.done)));
      var g=el('div','tiles');l.road.forEach(function(s){var x=el('div',s.line?'ok':'');if(s.line)x.appendChild(roadOf(s,100,100,14).svg);x.appendChild(el('span',null,s.name));x.title=s.name+(s.lengthM?' · '+km(s.lengthM):'');g.appendChild(x)});b.appendChild(g)}
    b.appendChild(el('div','nt',l.kind==='car'?${tq('Install it from DOWNLOADS in the ACR Daily app and do one clean run in it, on any stage. We get the run automatically and take it from there.')}
      :${tq('Install it from DOWNLOADS in the ACR Daily app and drive each stage once, without a reset. We get your runs automatically and take it from there.')}));return b}
  function mine(){return api('/api/mods/mine').then(function(j){var box=$('mine');box.innerHTML='';$('minebox').hidden=!j.mods.length;
    // (what waits for them first)
    j.mods.sort(function(a,b){return (b.status==='testing')-(a.status==='testing')}).forEach(function(l){var it=el('div','my'),hd=el('div','hd'),im=el('img');im.alt='';if(l.shot)im.src=l.shot;
      var d=el('div','grow');add(d,el('div','t',l.title),el('div','s',KIND[l.kind]+' · '+F(${tq('version {0}')},l.version)+' · '+F(${tq('sent {0}')},FDATE(l.created))+(l.status==='published'?' · '+votesText(l)+' · '+P(DLS,l.clicks,l.clicks):'')));
      if(l.waiting&&!l.asked)d.appendChild(el('div','nt',F(${tq('Your update (version {0}) is being checked.')},l.waiting)));
      if(l.round)d.appendChild(el('div','nt',F(${tq('In the round that closes on {0}. You hear from us by {1}.')},FDATE(l.round.closes),FDATE(l.round.answer))));
      if(l.note)d.appendChild(el('div','nt',l.note));
      if(l.lost)d.appendChild(el('div','nt',${tq("The file is gone: we delete it when a mod hasn't been available for 30 days. Press Edit to upload it again.")}));
      add(hd,im,d,el('span','st '+l.status,SAID[l.status]||l.status));it.appendChild(hd);
      if(l.status==='testing'||l.waiting&&l.asked)it.appendChild(toDrive(l));
      else if(l.status==='pending'&&l.drive.left.length)it.appendChild(el('div','nt',l.kind==='car'?${tq("Want it open for rallies right away? Install it from DOWNLOADS in the ACR Daily app and do one clean run in it, on any stage. Or leave it: the first driver to do that opens it.")}:${tq("Want it open for rallies right away? Install it from DOWNLOADS in the ACR Daily app and drive each stage once, start to finish, without a reset. Or leave it: the first driver to do that opens it.")}));
      // (where it is on Earth, for the satellite picture: once there is a road to put there, src/modmap.js)
      var ac=el('div','ac'),lines=(l.road||[]).filter(function(s){return s.line}),put=(l.road||[]).filter(function(s){return s.earth}).length;
      var ed=el('a','btn small ghost',${tq('Edit')}),del=el('button','btn small ghost',${tq('Delete')});ed.href='/mods/new?edit='+l.id;del.type='button';ac.appendChild(ed);
      if(lines.length){var pb=el('button','btn small ghost',put===lines.length?${tq('Move it on the map')}:${tq('Put it on the map')});pb.type='button';pb.title=${tq("Gives it a satellite picture. Skip it if the place isn't real.")};
        pb.onclick=function(){pb.disabled=true;placeMod(l.id,function(){mine();load()}).catch(function(e){alert(e.message)}).then(function(){pb.disabled=false})};ac.appendChild(pb)}
      ac.appendChild(del);if(put&&put<lines.length)ac.appendChild(el('span','s',F(${tq('On the map: {0} of {1}')},put,lines.length)));
      del.onclick=function(){if(!sure(this,F(${tq('Delete {0}? Its page, stars and reviews go too.')},l.title)+(l.events?'\\n\\n'+P(${tqp("{0} open or upcoming event uses it. Drivers who don't have it yet won't be able to install it.", "{0} open or upcoming events use it. Drivers who don't have it yet won't be able to install it.")},l.events,l.events):'')))return;
        api('/api/mods/'+l.id+'/delete',{}).then(function(){mine();load()},function(e){alert(e.message)})};
      it.appendChild(ac);box.appendChild(it)})},function(){})}

  function load(){return api('/api/mods').then(function(j){LIST.all=j.mods;LIST.shelf=j.shelf.map(function(x){x.shelf=true;return x});claims();numbers();tabs();render();open()},
    function(e){$('list').innerHTML='';$('list').appendChild(el('div','empty',F(${tq('Could not load the mods: {0}')},e.message)))})}

  // ---- "this is my work": from anyone (src/modhost.js claim)
  function claims(){var s=$('c-mod'),v=s.value;while(s.options.length>1)s.remove(1);LIST.all.slice().sort(function(a,b){return a.title.localeCompare(b.title)}).forEach(function(l){var o=el('option',null,l.title+' · '+l.author);o.value=l.id;s.appendChild(o)});s.value=v}
  $('c-open').onclick=function(){this.hidden=true;$('c').hidden=false;$('c-mod').focus()};
  $('c').onsubmit=function(e){e.preventDefault();var b=$('c-send');b.disabled=true;msg('c-msg','');api('/api/mods/claim',{mod:$('c-mod').value,name:$('c-name').value,email:$('c-email').value,text:$('c-text').value}).then(function(){
    $('c').hidden=true;msg('c-msg',${tq("Thanks, we've got it. We'll look into it and get back to you by email.")},true)},function(e){msg('c-msg',e.message.charAt(0).toUpperCase()+e.message.slice(1))}).then(function(){b.disabled=false})};

  // (the form was here: the app and old links say /mods#send)
  if(location.hash==='#send')location.replace('/mods/new');
  account().then(function(me){if(me)mine();return load()}).then(function(){if(location.hash==='#mine'&&ME)mine().then(function(){$('minebox').scrollIntoView()});if(location.hash==='#claim')$('claim').scrollIntoView()});`, env);
}
