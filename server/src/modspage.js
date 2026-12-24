// /mods: the drivers' own mods (src/mods.js): stages, cars and anything else for the game. Each a card: its preview, what
// it is, who made it, the stars and what drivers wrote with them, its stages, DOWNLOAD (its author's link, counted) and
// "Report a problem". What it is, a search and the order picked at the top (/mods#m12 opens on one). Below: how it goes,
// the form to share one (signed in with Steam) and the driver's own, with where each stands, to change or take back.
//
// The form reads the mod's file in the sender's browser (src/modfile.js): its size, its checksum, the stages in it. The
// file itself is never sent: the site hosts no mod, and the app takes only the file whose checksum was approved here.
// In the leagues' look (src/leaguepages.js shell), as the liveries' page is.

import { t, tq, tqp } from './i18n.js';
import { shell } from './leaguepages.js';
import { CARS } from './cars.js';
import { GAME_BUILD, MOD, SURFACES } from './mods.js';
import { MODS_APP } from './modset.js';
import { modFileJs } from './modfile.js';

const CSS = `<style>
.md-top{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
.md-filters{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-end;margin-top:26px;padding:14px 16px;background:var(--panel);border:1px solid var(--line)}
.md-filters label{margin:0;min-width:200px;flex:1 1 200px;max-width:320px}
.md-filters .tabs{margin:0;flex:0 0 auto}
.md-filters label.only{display:flex;align-items:center;gap:7px;flex:0 0 auto;min-width:0;padding-bottom:9px;color:var(--fg2);font-size:14px;cursor:pointer}
.md-filters label.only input{accent-color:var(--acc)}
.md-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px;margin-top:14px;align-items:start}
.md{background:var(--panel);border:1px solid var(--line);display:flex;flex-direction:column;min-width:0;scroll-margin-top:90px}
.md.hit{border-color:var(--acct,#FF4655)}
.md .shot{display:block;width:100%;aspect-ratio:16/9;padding:0;border:0;background:#0E0E10;cursor:zoom-in;overflow:hidden}
.md .shot img{display:block;width:100%;height:100%;object-fit:cover}
.md .bd{padding:14px 16px 16px;display:flex;flex-direction:column;gap:8px}
.md .kind{font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--acct,#FF4655)}
.md h3{font:700 24px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.01em;color:var(--fg);margin:0;overflow-wrap:anywhere}
.md .by{color:var(--fg2);font-size:13px;overflow-wrap:anywhere}
.md .by a{color:var(--fg)}
.md .desc{margin:0;color:var(--fg2);font-size:14px;white-space:pre-line;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.md .desc.open{display:block}
.md .lk{align-self:flex-start;padding:0;border:0;background:none;color:var(--fg2);font:inherit;font-size:13px;cursor:pointer;text-decoration:underline}
.md .lk.dim{color:var(--fg3);font-size:12px}
.md .lk[disabled]{text-decoration:none;cursor:default}
.md ul.sg{margin:0;padding:0;list-style:none;color:var(--fg);font-size:14px}
.md ul.sg li{padding:4px 0;border-top:1px solid var(--line);overflow-wrap:anywhere}
.md .bdg{display:flex;gap:6px;flex-wrap:wrap}
.badge.app{border-color:var(--good);color:var(--good)}
.badge.on{border-color:#5BA8FF;color:#5BA8FF}
.md .foot{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding-top:6px}
.md .foot .s{color:var(--fg3);font-size:13px}
.md .rv{border-top:1px solid var(--line);padding-top:8px;font-size:14px;color:var(--fg2);overflow-wrap:anywhere;white-space:pre-line}
.md .rv b{color:var(--fg);font-weight:600}
.md .rv i{color:#FFD60A;font-style:normal;letter-spacing:1px}
.md .ask{display:flex;flex-direction:column;gap:8px;padding:10px;border:1px solid var(--line2);background:#0E0E10}
.md .ask textarea{min-height:64px}
.stars{display:flex;align-items:center;gap:1px;flex-wrap:wrap;font-size:13px}
.stars button{padding:0 1px;border:0;background:none;color:#3A3A42;font-size:22px;line-height:1;cursor:pointer}
.stars button.on{color:#FFD60A}
.stars.mine button.on{color:var(--acct,#FF4655)}
.stars.can:hover button{color:var(--acct,#FF4655)}
.stars.can button:hover~button{color:#3A3A42}
.stars button[disabled]{cursor:default}
.stars .s{margin-left:8px;color:var(--fg3)}
.steps5{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:14px}
@media(min-width:1000px){.steps5{grid-template-columns:repeat(5,1fr)}}
.steps5 div{padding:14px 16px;border:1px solid var(--line);background:var(--panel);color:var(--fg2);font-size:14px}
.steps5 b{display:block;margin-bottom:6px;font:700 18px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;color:var(--fg)}
.mdform{max-width:860px}
.mdform [hidden]{display:none!important}
.mdform .two{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:760px){.mdform .two{grid-template-columns:1fr}}
.hint{color:var(--fg3);font-size:13px;margin-top:5px}
input[type=url],input[type=search]{width:100%;background:#0E0E10;border:1px solid var(--line2);color:var(--fg);font:15px/1.3 Barlow,sans-serif;padding:9px 10px;border-radius:0;color-scheme:dark}
input[type=file]{color:var(--fg2);font:14px Barlow,sans-serif;max-width:100%}
#f-read{margin-top:8px;color:var(--fg2);font-size:14px;overflow-wrap:anywhere}
#f-read code{font:500 12px/1.4 ui-monospace,Consolas,monospace;color:var(--fg3)}
#f-read .warn{color:var(--slow)}
#f-bar{height:4px;margin-top:8px;background:var(--line);max-width:320px}
#f-bar i{display:block;height:100%;width:0;background:var(--good)}
.sgrow{display:grid;grid-template-columns:1fr 1fr auto;gap:8px;margin-top:8px;align-items:center}
@media(max-width:560px){.sgrow{grid-template-columns:1fr auto}.sgrow input:first-child{grid-column:1/-1}}
.mdform details{margin-top:14px;border:1px solid var(--line);padding:10px 14px}
.mdform summary{cursor:pointer;color:var(--fg)}
.mdform .tick{display:flex;gap:9px;align-items:flex-start;color:var(--fg);font-size:14px;margin-top:16px}
.mdform .tick input{margin-top:3px;accent-color:var(--acc)}
#f-prev{display:block;margin-top:10px;max-width:320px;border:1px solid var(--line2)}
.st{display:inline-block;border:1px solid var(--line2);padding:3px 7px;font:600 11px/1 Barlow,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--fg2)}
.st.published{border-color:var(--good);color:var(--good)}
.st.rejected,.st.hidden{border-color:var(--bad);color:var(--bad)}
.mine .item .t{font-size:18px;overflow-wrap:anywhere}
.mine .nt{color:var(--fg2);font-size:13px;white-space:pre-wrap;margin-top:4px}
.mine .drv{max-width:560px;margin-top:8px}
.mine .drv .n{color:var(--fg);font-size:14px;font-weight:600}
.mine .pbar{height:6px;margin:5px 0;background:var(--line)}
.mine .pbar i{display:block;height:100%;background:var(--good)}
.st.testing{border-color:#FFD60A;color:#FFD60A}
.mine img{width:120px;aspect-ratio:16/9;object-fit:cover;border:1px solid var(--line);flex:none;background:#0E0E10}
@media(max-width:560px){.mine img{display:none}}
.zoom{position:fixed;inset:0;background:rgba(0,0,0,.88);display:flex;align-items:center;justify-content:center;padding:24px;z-index:50;cursor:zoom-out}
.zoom img{max-width:100%;max-height:100%;box-shadow:0 10px 40px rgba(0,0,0,.6)}
.zoom[hidden]{display:none}
</style>`;

export function modsPage(env) {
  const mb = (MOD.maxShotBytes / 1e6).toFixed(1);
  const classes = [...new Set(CARS.map((c) => c.cls))];
  const tick = (id, words) => `<label class="tick"><input type="checkbox" id="${id}"><span style="all:unset">${words}</span></label>`;
  return shell(t('Mods') + ' · ACR Daily', `${CSS}
  <div class="top"><div class="kick">ACR Daily · ${t('community')}</div><h1>${t('Mods')}</h1>
  <p class="note">${t('Stages and cars made by the drivers. Install one from the ACR Daily app (<b>DOWNLOADS</b>, app {0} or newer), rate it, and take it to an online rally.', MODS_APP)}</p>
  <div class="md-top"><a class="btn" href="#send">${t('Share your mod')}</a><a class="btn ghost" href="#how">${t('How it works')}</a></div></div>

  <div class="md-filters">
    <div class="tabs" id="kinds"></div>
    <label><span>${t('Search')}</span><input type="search" id="q" maxlength="60"></label>
    <label><span>${t('Sort by')}</span><select id="sort"><option value="top">${t('Top rated')}</option><option value="new">${t('Newest')}</option><option value="clicks">${t('Most downloaded')}</option></select></label>
    <label class="only"><input type="checkbox" id="only"><span style="all:unset">${t('Rally ready only')}</span></label>
  </div>
  <div id="list"><div class="empty">${t('Loading…')}</div></div>

  <h2 id="how">${t('How it works')}</h2>
  <div class="steps5">
    <div><b>1 · ${t('Share the link')}</b>${t('Upload your mod wherever you like and fill in the form. ACR Daily hosts no files: your browser only reads its checksum.')}</div>
    <div><b>2 · ${t('Drive it yourself')}</b>${t('Install it from DOWNLOADS in the app: until it is published, only you see it there. Then drive every stage in it once, start to finish with no resets: 24 stages, 24 clean runs. A car needs one, on any stage.')}</div>
    <div><b>3 · ${t('We check it')}</b>${t('Once you have driven it all, the admin looks at it. Nobody else sees it before that. A new version goes the same way, and the one that is up stays up until then.')}</div>
    <div><b>4 · ${t('Drivers install and rate it')}</b>${t('The app installs only the exact file that was approved. If the file at the link changes, it is refused and reported.')}</div>
    <div><b>5 · ${t('Race on it')}</b>${t('Your runs put it in the pool: once it is published, its stages, or the car, can be picked for online rallies and championships. Whoever joins is asked to install it first.')}</div>
  </div>

  <h2 id="send">${t('Share your mod')}</h2>
  <div id="signin"></div>
  <form class="mdform" id="f" hidden onsubmit="return false" novalidate>
    <p class="note" id="f-edit" hidden></p>
    <label><span>${t('What it is')}</span></label>
    <div class="radio" id="f-kind">
      <label><input type="radio" name="kind" value="track" checked><span>${t('A stage')}</span></label>
      <label><input type="radio" name="kind" value="car"><span>${t('A car')}</span></label></div>
    <div class="hint">${t("Only new stages and new cars: not a mod that changes the game's own.")}</div>
    <label><span>${t('The file people download')}</span><input type="file" id="f-file" accept=".zip,.7z,.rar,.tcacr">
      <div class="hint">${t('A .zip, .7z or .rar with the mod in it, or a .tcacr stage. It is not uploaded: your browser reads its checksum and the stages in it.')}</div>
      <div id="f-bar" hidden><i></i></div><div id="f-read"></div></label>
    <label><span>${t('Download link')}</span><input type="url" id="f-link" maxlength="${MOD.link}" placeholder="https://">
      <div class="hint">${t('Where that same file can be downloaded: overtake.gg, Google Drive (shared with "Anyone with the link"), Dropbox, a GitHub release, MEGA, MediaFire, your own site. Where the link leads to the file itself, the app gets it on its own; otherwise it opens your page and picks the download up.')}</div></label>
    <div class="two">
      <label><span>${t('Name')}</span><input type="text" id="f-title" maxlength="${MOD.title[1]}"></label>
      <label><span>${t('Made by')}</span><input type="text" id="f-author" maxlength="${MOD.author[1]}"></label>
      <label><span>${t('Version')}</span><input type="text" id="f-version" maxlength="40" placeholder="1.0"></label>
    </div>
    <div data-for="track">
      <div class="two">
        <label><span>${t('Location')}</span><input type="text" id="f-location" maxlength="${MOD.location[1]}" placeholder="${t('a country or a region')}"></label>
        <label><span>${t('Surface')}</span><select id="f-surface"><option value="">${t('Pick the surface')}</option>${SURFACES.map((s) => `<option value="${s}">${t(s)}</option>`).join('')}</select></label>
      </div>
      <label><span>${t('Its stages')}</span></label>
      <div class="hint">${t("Each stage's id in the game, and its name. The ids are read from the file when it is a .zip or a .tcacr; for a .7z or .rar, type them in.")}
        ${t('You drive every stage in this list once before the mod goes to the admin.')}</div>
      <div id="f-stages"></div>
      <button class="btn ghost small" type="button" id="f-more" style="margin-top:10px">${t('Add a stage')}</button>
    </div>
    <div data-for="car">
      <div class="two"><label><span>${t('Class')}</span><select id="f-carcls"><option value="">${t('Pick the class')}</option>${classes.map((c) => `<option>${c}</option>`).join('')}</select></label></div>
      <div class="hint">${t('Online rallies list it in this class. You drive it once before it goes to the admin: that run is what puts it in the pool.')}</div>
    </div>
    <label><span>${t('Description (optional)')}</span><textarea id="f-desc" maxlength="${MOD.description}" placeholder="${t('What it is, what is special about it, whose work it builds on.')}"></textarea></label>
    <div class="two"><label><span>${t('Made for game build (optional)')}</span><input type="text" id="f-build" maxlength="12" inputmode="numeric" placeholder="${GAME_BUILD}"></label></div>
    <label><span>${t('Preview')}</span><input type="file" id="f-shot" accept="image/png,image/jpeg,image/webp">
      <div class="hint">${t('A screenshot from the game, ideally 16:9. This picture is sent, made smaller in your browser first ({0} MB at most).', mb)}</div><img id="f-prev" alt="" hidden></label>
    ${tick('f-rights', t('I made this mod, or its author lets me share it here.'))}
    <div class="row" style="margin-top:16px"><button class="btn" id="f-send" type="submit">${t('Send your mod')}</button>
      <button class="btn ghost" id="f-cancel" type="button" hidden>${t('Cancel')}</button></div>
    <div class="msg" id="f-msg"></div>
  </form>

  <div id="minebox" hidden><h2>${t('Your mods')}</h2><div class="mine" id="mine"></div></div>
  <div class="zoom" id="zoom" hidden><img id="zoomimg" alt=""></div>`, `
  ${modFileJs()}
  var L={all:[],kind:'',sort:'top',q:'',only:false,mine:[]};
  var FORM={shot:'',file:null,edit:null,pick:0,busy:false};
  function remember(k,v){try{localStorage.setItem(k,v)}catch(e){}}
  function recall(k){try{return localStorage.getItem(k)||''}catch(e){return ''}}
  var params=new URLSearchParams(location.search);
  L.kind=['track','car'].indexOf(params.get('kind'))>=0?params.get('kind'):'';
  L.sort=['top','new','clicks'].indexOf(recall('acr-mod-sort'))>=0?recall('acr-mod-sort'):'top';
  $('sort').value=L.sort;

  var KIND={track:${tq('Stage')},car:${tq('Car')}},KINDS=[['',${tq('All')}],['track',${tq('Stages')}],['car',${tq('Cars')}]];
  var VOTES=${tqp('{0} vote', '{0} votes')},DLS=${tqp('{0} download', '{0} downloads')},SURF=${JSON.stringify(Object.fromEntries(SURFACES.map((s) => [s, t(s)]))).replace(/</g, '\\u003c')};
  function size(n){return n>=1e9?(n/1e9).toFixed(1)+' GB':n>=1e6?Math.round(n/1e6)+' MB':Math.max(1,Math.round(n/1e3))+' KB'}
  function votesText(l){var n=!l.votes?${tq('No votes')}:P(VOTES,l.votes,l.votes);return l.votes?l.stars.toFixed(1)+' · '+n:n}
  // (top rated: a single five doesn't beat twenty fours and fives: each mod starts with three votes of 3.5)
  function weight(l){return (l.stars*l.votes+10.5)/(l.votes+3)}
  function sorted(list){var by={top:function(a,b){return weight(b)-weight(a)||b.votes-a.votes||b.published-a.published},
    new:function(a,b){return b.published-a.published},clicks:function(a,b){return b.clicks-a.clicks||b.published-a.published}}[L.sort];
    return list.slice().sort(by)}

  // five stars: my own vote when there is one (red), else the average (gold); a click votes (signed in, not on my own mod),
  // then a few words can go with it
  function stars(l,ask){var own=ME&&l.by&&l.by.steamId===ME.steamId,can=!!ME&&!own;
    var box=el('div','stars'+(l.mine?' mine':'')+(can?' can':''));var shown=l.mine||Math.round(l.stars);
    for(var n=1;n<=5;n++)(function(n){var b=el('button',n<=shown?'on':null,'★');b.type='button';
      b.title=!ME?${tq('Sign in with Steam to rate it')}:own?${tq('Your own mod')}:P(${tqp('{0} star', '{0} stars')},n,n);b.setAttribute('aria-label',b.title);
      if(own)b.disabled=true;
      b.onclick=function(){if(!ME){location.href=signin();return}if(!can)return;
        api('/api/mods/'+l.id+'/vote',{stars:n}).then(function(d){l.votes=d.votes;l.stars=d.stars;l.mine=d.mine;box.replaceWith(stars(l,ask));ask()},
          function(e){alert(e.message)})};
      box.appendChild(b)})(n);
    box.appendChild(el('span','s',votesText(l)+(l.mine?' · '+F(${tq('your vote: {0}')},l.mine):'')));return box}
  function words(l,slot,again){slot.innerHTML='';var a=el('div','ask'),tx=el('textarea');tx.maxLength=${MOD.review};tx.value=l.mineText||'';
    tx.placeholder=${tq('A few words for the others (optional)')};var r=el('div','row'),ok=el('button','btn small',${tq('Save')}),no=el('button','lk',${tq('Not now')});ok.type=no.type='button';
    no.onclick=function(){slot.innerHTML=''};
    ok.onclick=function(){ok.disabled=true;api('/api/mods/'+l.id+'/vote',{stars:l.mine,text:tx.value}).then(function(){l.mineText=tx.value.trim();slot.innerHTML='';again()},
      function(e){ok.disabled=false;alert(e.message)})};
    add(r,ok,no);add(a,tx,r);slot.appendChild(a)}
  // what drivers wrote with their stars
  function reviews(l,box){return api('/api/mods/'+l.id+'/reviews').then(function(j){box.innerHTML='';
    if(!j.reviews.length)box.appendChild(el('div','rv',${tq('Nobody has written anything yet.')}));
    j.reviews.forEach(function(r){var d=el('div','rv');add(d,el('b',null,r.by.name||''),' ',el('i',null,'★★★★★'.slice(0,r.stars)),' · '+FDATE(r.at)+'\\n'+r.text);box.appendChild(d)})})}
  var WHY=[['link',${tq('The link does not work')}],['changed',${tq('It is not the file described here')}],['broken',${tq('It crashes or breaks the game')}],['stolen',${tq("It is someone else's work")}]];
  function report(l,slot,btn){slot.innerHTML='';var a=el('div','ask'),s=el('select'),r=el('div','row'),ok=el('button','btn small',${tq('Report')}),no=el('button','lk',${tq('Cancel')});
    WHY.forEach(function(w){var o=el('option',null,w[1]);o.value=w[0];s.appendChild(o)});ok.type=no.type='button';no.onclick=function(){slot.innerHTML=''};
    ok.onclick=function(){ok.disabled=true;api('/api/mods/'+l.id+'/flag',{reason:s.value}).then(function(){slot.innerHTML='';btn.disabled=true;
      btn.textContent=${tq('Reported, thanks: we will look into it.')}},function(e){ok.disabled=false;alert(e.message)})};
    add(r,ok,no);add(a,s,r);slot.appendChild(a)}

  function card(l){var c=el('article','md');c.id='m'+l.id;
    if(l.shot){var sh=el('button','shot');sh.type='button';sh.title=${tq('See it full size')};
      var im=el('img');im.loading='lazy';im.alt=l.title;im.src=l.shot;sh.appendChild(im);sh.onclick=function(){$('zoomimg').src=l.shot;$('zoom').hidden=false};c.appendChild(sh)}
    var bd=el('div','bd'),ask=el('div'),rv=el('div');
    var by=el('div','by',F(${tq('made by {0}')},l.author)+' · '+F(${tq('version {0}')},l.version)+' · '+FDATE(l.published));
    if(l.by&&l.by.steamId&&l.by.name&&l.by.name!==l.author){var a=el('a',null,l.by.name);a.href='/d/'+encodeURIComponent(l.by.steamId);by.appendChild(document.createTextNode(' · '));add(by,FN(${tq('sent by {0}')},a))}
    var again=function(){if(rv.firstChild)reviews(l,rv)};
    add(bd,el('div','kind',[KIND[l.kind],l.location,SURF[l.surface]].filter(Boolean).join(' · ')),el('h3',null,l.title),by,
      stars(l,function(){words(l,ask,again)}));
    var rl=el('button','lk',${tq('Read the reviews')});rl.type='button';
    rl.onclick=function(){if(rv.firstChild){rv.innerHTML='';rl.textContent=${tq('Read the reviews')};return}
      reviews(l,rv).then(function(){rl.textContent=${tq('Hide the reviews')}},function(e){alert(e.message)})};
    if(l.votes)bd.appendChild(rl);add(bd,ask,rv);
    if(l.description){var p=el('p','desc',l.description),more=el('button','lk more',${tq('Show all')});more.type='button';more.hidden=true;
      more.onclick=function(){var o=p.classList.toggle('open');more.textContent=o?${tq('Show less')}:${tq('Show all')}};add(bd,p,more)}
    if(l.stages.length){var ul=el('ul','sg');l.stages.slice(0,3).forEach(function(s){ul.appendChild(el('li',null,s.name))});bd.appendChild(ul);
      if(l.stages.length>3){var ms=el('button','lk',P(${tqp('and {0} more', 'and {0} more')},l.stages.length-3,l.stages.length-3));ms.type='button';
        ms.onclick=function(){l.stages.slice(3).forEach(function(s){ul.appendChild(el('li',null,s.name))});ms.remove()};bd.appendChild(ms)}}
    var bg=el('div','bdg');
    if(l.direct){var ap=el('span','badge app',${tq('App installs it')});ap.title=${tq('The ACR Daily app downloads it and puts it into the game: DOWNLOADS')};bg.appendChild(ap)}
    if(l.rally){var rb=el('span','badge on',${tq('Rally ready')});rb.title=${tq('It can be in online rallies and championships')};bg.appendChild(rb)}
    if(bg.firstChild)bd.appendChild(bg);
    var f=el('div','foot'),info=function(){return F(${tq('from {0}')},l.hostName||l.host)+' · '+size(l.file.size)+' · '+P(DLS,l.clicks,l.clicks)};
    var d=el('a','btn small',${tq('Download')}),cnt=el('span','s',info());d.href=l.go;d.target='_blank';d.rel='noopener nofollow';
    d.onclick=function(){l.clicks++;setTimeout(function(){cnt.textContent=info()},50)};add(f,d);
    if(l.rally){var mk=el('a','btn small ghost',${tq('Make a rally')});mk.href='/rallies/new?'+(l.kind==='car'?'car='+encodeURIComponent(l.title):'rally='+encodeURIComponent(l.place||l.location));f.appendChild(mk)}
    add(f,cnt);bd.appendChild(f);
    var sl=el('div'),fl=el('button','lk dim',${tq('Report a problem')});fl.type='button';fl.onclick=function(){if(!ME){location.href=signin();return}report(l,sl,fl)};
    add(bd,fl,sl);c.appendChild(bd);return c}

  function tabs(){var b=$('kinds');b.innerHTML='';KINDS.forEach(function(k){var n=k[0]?L.all.filter(function(l){return l.kind===k[0]}).length:L.all.length;
    var x=el('button','tab'+(L.kind===k[0]?' on':''),k[1]+' ('+n+')');x.type='button';x.onclick=function(){L.kind=k[0];var u=new URL(location.href);
      if(L.kind)u.searchParams.set('kind',L.kind);else u.searchParams.delete('kind');u.hash='';history.replaceState(null,'',u);tabs();render()};b.appendChild(x)})}
  function render(){var box=$('list');box.innerHTML='';var q=L.q.trim().toLowerCase();
    var list=sorted(L.all.filter(function(l){return (!L.kind||l.kind===L.kind)&&(!L.only||l.rally)&&(!q||
      [l.title,l.author,l.location,l.description,l.by&&l.by.name].concat(l.stages.map(function(s){return s.name})).join(' ').toLowerCase().indexOf(q)>=0)}));
    if(!list.length){box.appendChild(el('div','empty',L.all.length?${tq('No mods like that.')}:${tq('No mods yet: share the first one!')}));return}
    var g=el('div','md-grid');list.forEach(function(l){g.appendChild(card(l))});box.appendChild(g);
    paginate(g,'md|'+L.kind+'|'+L.sort+'|'+L.only+'|'+q,g,30,function(){[].forEach.call(g.querySelectorAll('.desc'),function(p){
      if(p.offsetParent)p.nextSibling.hidden=p.scrollHeight<=p.clientHeight+1})})}
  // /mods#m12: that one in front of the others, whatever is picked at the top
  function open(){var m=/^#m(\\d+)$/.exec(location.hash);if(!m)return;var l=L.all.filter(function(x){return x.id===+m[1]})[0];if(!l)return;
    if(L.kind&&L.kind!==l.kind||L.q||L.only){L.kind=L.q='';L.only=false;$('q').value='';$('only').checked=false;tabs();render()}
    var c=$('m'+l.id),g=c&&c.parentNode;if(!c)return;if(!c.offsetParent&&g.pageTo)g.pageTo(c);c.classList.add('hit');c.scrollIntoView({block:'center'})}
  window.addEventListener('hashchange',open);

  $('zoom').onclick=function(){$('zoom').hidden=true};
  document.addEventListener('keydown',function(e){if(e.key==='Escape')$('zoom').hidden=true});
  $('sort').onchange=function(){L.sort=this.value;remember('acr-mod-sort',L.sort);render()};
  $('q').oninput=function(){L.q=this.value;render()};
  $('only').onchange=function(){L.only=this.checked;render()};

  // ---- the form
  function kind(){return document.querySelector('input[name=kind]:checked').value}
  function setKind(k){[].forEach.call(document.querySelectorAll('input[name=kind]'),function(x){x.checked=x.value===k});
    [].forEach.call(document.querySelectorAll('[data-for]'),function(x){x.hidden=x.getAttribute('data-for')!==k})}
  [].forEach.call(document.querySelectorAll('input[name=kind]'),function(x){x.onchange=function(){setKind(this.value)}});
  function stageRow(s){var r=el('div','sgrow'),i=el('input'),n=el('input'),x=el('button','linkbtn',${tq('remove')});i.type=n.type='text';x.type='button';
    i.placeholder=${tq('id in the game')};n.placeholder=${tq('name')};i.setAttribute('aria-label',i.placeholder);n.setAttribute('aria-label',n.placeholder);
    i.maxLength=60;n.maxLength=${MOD.stageName[1]};i.value=s.stageId||'';n.value=s.name||'';
    x.onclick=function(){r.remove();if(!$('f-stages').firstChild)stageRow({})};add(r,i,n,x);$('f-stages').appendChild(r)}
  function stagesNow(){return [].map.call($('f-stages').children,function(r){return{stageId:r.children[0].value.trim(),name:r.children[1].value.trim()}}).filter(function(s){return s.stageId||s.name})}
  function setStages(l){$('f-stages').innerHTML='';(l.length?l:[{}]).forEach(stageRow)}
  $('f-more').onclick=function(){stageRow({})};
  // a name to start from: AcrXsLn01WestminsterBridgeFullForward -> Westminster Bridge
  function nameOf(id){var s=id.replace(/^AcrXs[A-Z][a-z]\\d\\d/,'').replace(/^x[0-9a-f]{8}/,'').replace(/_/g,' ').replace(/(Full)?Forward$/,'').replace(/(Full)?Reverse$/,' Reverse');
    return s.replace(/([a-z0-9])([A-Z])/g,'$1 $2').replace(/\\s+/g,' ').trim()||id}

  // the file: its checksum and what is in it, read here
  $('f-file').onchange=function(){var file=this.files[0],me=++FORM.pick,out=$('f-read'),bar=$('f-bar');FORM.file=null;out.innerHTML='';bar.hidden=true;msg('f-msg','');
    if(!file){if(FORM.edit)keepFile();return}
    if(!/\\.(zip|7z|rar|tcacr)$/i.test(file.name)){add(out,el('span','warn',${tq('A .zip, .7z, .rar or .tcacr file.')}));return}
    FORM.busy=true;bar.hidden=false;bar.firstChild.style.width='0';out.textContent=${tq('Reading the file…')};
    var gone=function(){return me!==FORM.pick},inside=lookInside(file);
    fileSha(file,function(x){if(!gone())bar.firstChild.style.width=(x*100).toFixed(1)+'%'},gone).then(function(sha){return inside.then(function(i){
      if(gone())return;FORM.busy=false;bar.hidden=true;FORM.file={name:file.name,size:file.size,sha256:sha};told(i)})})
      .catch(function(e){if(gone())return;FORM.busy=false;bar.hidden=true;out.innerHTML='';add(out,el('span','warn',${tq('The file could not be read. Pick it again.')}))})};
  function fileLine(){var out=$('f-read'),f=FORM.file;out.innerHTML='';add(out,f.name+' · '+size(f.size),el('br'),el('code',null,'SHA-256 '+f.sha256))}
  function told(i){fileLine();var out=$('f-read'),say=function(s,w){add(out,el('br'),el('span',w?'warn':null,s))};
    if(i.read&&!i.game)say(${tq("There is nothing of the game's in it (.pak, .ucas, .utoc or .tcacr): is it the right file?")},true);
    if(i.kind&&!FORM.edit)setKind(i.kind);
    if(i.twice)say(${tq('The same file is in it more than once (versions to choose from): the app cannot know which one to install. Better a download for each.')},true);
    if(i.stages.length){say(P(${tqp('{0} stage found in it', '{0} stages found in it')},i.stages.length,i.stages.length));
      var had={};stagesNow().forEach(function(s){had[s.stageId.toLowerCase()]=s.name});
      setStages(i.stages.slice(0,${MOD.stages}).map(function(s){return{stageId:s.stageId,name:had[s.stageId.toLowerCase()]||s.name||nameOf(s.stageId)}}));
      if(!$('f-title').value.trim())$('f-title').value=(i.stages[0].name||nameOf(i.stages[0].stageId)).slice(0,${MOD.title[1]})}
    else if(i.read&&i.game&&!i.kind)say(${tq('No stage and no new car were found in it, and only those can be shared. If it is a stage, type its id in below.')},true);
    else if(kind()==='track')say(i.read?${tq('No stage ids found in it: type them in below.')}:${tq('A .7z or .rar cannot be looked into here: type its stages in below.')},i.read)}

  // the preview, made smaller here (a JPEG at most 1600 px wide)
  function shrink(file,w,q){return new Promise(function(ok,no){var img=new Image();img.onload=function(){
      var k=Math.min(1,w/img.width),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);
      c.getContext('2d').drawImage(img,0,0,c.width,c.height);URL.revokeObjectURL(img.src);ok(c.toDataURL('image/jpeg',q))};
    img.onerror=function(){no(new Error(${tq('That picture cannot be read: a PNG, JPEG or WebP')}))};img.src=URL.createObjectURL(file)})}
  var MAX=${MOD.maxShotBytes};
  $('f-shot').onchange=function(){var file=this.files[0],pv=$('f-prev');FORM.shot='';pv.hidden=true;msg('f-msg','');if(!file)return;
    shrink(file,1600,.85).then(function(d){return d.length*.75>MAX?shrink(file,1280,.7):d}).then(function(d){
      if(d.length*.75>MAX)throw new Error(${tq('That picture is too big even made smaller')});FORM.shot=d;pv.src=d;pv.hidden=false},function(e){msg('f-msg',e.message)})};

  function clear(){['title','link','version','location','surface','desc','build','carcls','file','shot'].forEach(function(i){$('f-'+i).value=''});
    FORM.shot='';FORM.file=null;FORM.edit=null;FORM.pick++;FORM.busy=false;$('f-prev').hidden=true;$('f-read').innerHTML='';$('f-bar').hidden=true;$('f-rights').checked=false;
    $('f-edit').hidden=true;$('f-cancel').hidden=true;$('f-send').textContent=${tq('Send your mod')};setStages([]);setKind('track');$('f-author').value=recall('acr-mod-author')||(ME&&ME.name)||''}
  function keepFile(){var e=FORM.edit.edit;FORM.file={name:e.file_name,size:e.file_size,sha256:e.sha256};fileLine()}
  // one of mine changed: the form with what it says now; the file only when it is a new one
  function edit(l){clear();FORM.edit=l;var e=l.edit,c=e.car||{};setKind(e.kind);setStages(e.stages||[]);
    [['title',e.title],['author',e.author],['version',e.version],['link',e.link],['location',e.location],['surface',e.surface],['desc',e.description],['build',e.build],
      ['carcls',c.cls]].forEach(function(x){$('f-'+x[0]).value=x[1]||''});
    $('f-rights').checked=true;keepFile();
    var n=$('f-edit');n.textContent=F(l.status==='published'?${tq('Changing {0}. What is up stays up until the admin has looked at the change. A new file needs a new version number, and you drive it all again.')}:${tq('Changing {0}. With a new file, you drive it all again; then it goes to the admin.')},l.title);n.hidden=false;
    $('f-cancel').hidden=false;$('f-send').textContent=${tq('Send the change')};$('send').scrollIntoView()}
  $('f-cancel').onclick=function(){clear();msg('f-msg','')};
  $('f-send').onclick=function(){var b=this,k=kind(),ed=FORM.edit;
    if(FORM.busy){msg('f-msg',${tq('Your browser is still reading the file: a moment.')});return}
    if(!FORM.file){msg('f-msg',${tq('Pick the file people download from your link.')});return}
    if(!FORM.shot&&!ed){msg('f-msg',${tq('Add the preview picture.')});return}
    if(!$('f-rights').checked){msg('f-msg',${tq('Tick that it is yours to share.')});return}
    var body={kind:k,file:FORM.file,rights:true};
    [['title'],['author'],['version'],['link'],['build'],['desc','description']].forEach(function(x){body[x[1]||x[0]]=$('f-'+x[0]).value});
    if(k==='track'){body.location=$('f-location').value;body.surface=$('f-surface').value;body.stages=stagesNow()}
    if(k==='car')body.car={cls:$('f-carcls').value};
    if(FORM.shot)body.shot=FORM.shot;
    b.disabled=true;msg('f-msg',${tq('Sending…')},true);
    api('/api/mods'+(ed?'/'+ed.id:''),body).then(function(j){remember('acr-mod-author',body.author.trim());clear();var d=j.drive;
      msg('f-msg',d.ready?${tq('Received, thanks! It shows here once the admin has published it (you are told in your inbox).')}
        :k==='car'?${tq('Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do one clean run in it, on any stage. Then it goes to the admin.')}
        :P(${tqp('Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do a clean run on its stage. Then it goes to the admin.',
    'Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do a clean run on each of its {0} stages. Then it goes to the admin.')},d.left.length,d.left.length),true);mine()},
      function(e){msg('f-msg',e.message)}).then(function(){b.disabled=false})};

  // ---- my own: where each stands; change or take back one
  var SAID={testing:${tq('Now drive it')},pending:${tq('Waiting for the admin')},published:${tq('Published')},rejected:${tq('Not published')},hidden:${tq('Taken off')}};
  // what its sender still has to drive: how many of its stages are done, and which are left
  function toDrive(l){var d=l.drive,b=el('div','drv');if(l.waiting)b.appendChild(el('div','nt',F(${tq('Version {0} is yours to drive now. The one that is up stays up until then.')},l.waiting)));
    if(l.kind==='track'){var br=el('div','pbar'),i=el('i');i.style.width=(100*d.done/d.total)+'%';br.appendChild(i);
      add(b,el('div','n',P(${tqp('{1} of {0} stage driven', '{1} of {0} stages driven')},d.total,d.done)),br);
      var left=el('div','nt'),say=function(n){left.textContent=F(${tq('Still to drive: {0}')},d.left.slice(0,n).join(', '))};say(6);b.appendChild(left);
      if(d.left.length>6){var m=el('button','linkbtn',P(${tqp('and {0} more', 'and {0} more')},d.left.length-6,d.left.length-6));m.type='button';m.onclick=function(){say(99);m.remove()};b.appendChild(m)}}
    b.appendChild(el('div','nt',l.kind==='car'?${tq('Install it from DOWNLOADS in the ACR Daily app, where only you see it, and do one clean run in it on any stage: start to finish, no resets. The app sends it by itself, and then it goes to the admin.')}
      :${tq('Install it from DOWNLOADS in the ACR Daily app, where only you see it, and drive every stage once: start to finish, no resets. The app sends each run by itself, and after the last one it goes to the admin.')}));return b}
  function mine(){return api('/api/mods/mine').then(function(j){var box=$('mine');box.innerHTML='';$('minebox').hidden=!j.mods.length;
    j.mods.forEach(function(l){var it=el('div','item');var im=el('img');im.alt='';if(l.shot)im.src=l.shot;
      var d=el('div','grow');add(d,el('div','t',l.title),el('div','s',KIND[l.kind]+' · '+F(${tq('version {0}')},l.version)+' · '+F(${tq('sent {0}')},FDATE(l.created))+(l.status==='published'?' · '+votesText(l)+' · '+P(DLS,l.clicks,l.clicks):'')));
      if(l.status==='testing'||l.waiting&&!l.drive.ready)d.appendChild(toDrive(l));
      if(l.waiting&&l.drive.ready)d.appendChild(el('div','nt',F(${tq('Your change (version {0}) is waiting for the admin.')},l.waiting)));
      if(l.note)d.appendChild(el('div','nt',l.note));
      var r=el('div','r'),ed=el('button','linkbtn',${tq('change')}),del=el('button','linkbtn',${tq('delete')});ed.type=del.type='button';
      ed.onclick=function(){edit(l)};
      del.onclick=function(){if(!confirm(F(${tq('Delete {0}? Its card, its stars and its reviews go, and no new event can use it.')},l.title)))return;
        api('/api/mods/'+l.id+'/delete',{}).then(function(){mine();load()},function(e){alert(e.message)})};
      add(r,el('span','st '+l.status,SAID[l.status]||l.status),el('br'),ed,' · ',del);add(it,im,d,r);box.appendChild(it)})},function(){})}

  function load(){return api('/api/mods').then(function(j){L.all=j.mods;tabs();render();open()},
    function(e){$('list').innerHTML='';$('list').appendChild(el('div','empty',F(${tq('Could not load the mods: {0}')},e.message)))})}

  setStages([]);setKind('track');
  account().then(function(me){
    if(!me){var s=$('signin');add(s,el('p','note',${tq('Sign in with Steam to share a mod and to rate them.')}+' '),steamBtn())}
    else{$('f').hidden=false;$('f-author').value=recall('acr-mod-author')||me.name||'';mine()}
    return load()}).then(function(){if(location.hash==='#send')$('send').scrollIntoView();if(location.hash==='#mine'&&ME)mine().then(function(){$('minebox').scrollIntoView()})});`, env);
}
