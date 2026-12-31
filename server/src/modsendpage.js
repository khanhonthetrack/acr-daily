// /mods/new: sharing a mod, one small step at a time (the user, 26 Dec 2026: "make it step by step, so you click next or back, instead of one
// superlong form"): the file, where people get it, the details, its stages, a picture, and a last look at it before it is sent. /mods/new?edit=12:
// one of my own changed; it starts at that last look, where each part has its EDIT.
//
// Back and Next are always at the same place, the same size. The browser's own back button goes a step back too. Each step says what is missing when
// Next is pressed, at the field itself; the server looks at everything again (src/mods.js checkMod). The file is read in the browser (src/modfile.js)
// and, if its author wants it here, goes up once everything else is right (src/modhost.js).

import { t, tq, tqp } from './i18n.js';
import { shell } from './leaguepages.js';
import { GAME_BUILD, MOD, SURFACES } from './mods.js';
import { earthJs } from './earth.js';
import { modFileJs } from './modfile.js';
import { cardJs, MODS_CSS } from './modcard.js';
import { HOST, hosting } from './modhost.js';
import { oddJs } from './zipcheck.js';

const CSS = `<style>${MODS_CSS}
.wz{max-width:760px;margin:0 auto;--sc:var(--mods)}   /* (.stp, .nv, .ln: src/steps.js, in every page's style) */
.wz .bk{display:inline-block;margin:22px 0 10px;color:var(--fg2);font-size:14px;text-decoration:none}.wz .bk:hover{color:var(--fg)}
.wz h1{margin:0;font:800 46px/1 'Barlow Condensed',sans-serif;letter-spacing:.01em;text-transform:uppercase}
.wz .sub{margin:8px 0 0;color:var(--fg2);font-size:16px;line-height:1.5}
.wz .box{border:1px solid var(--line);background:var(--panel);padding:28px}
.wz .box h2{display:block;margin:0;font:800 30px/1.05 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase}.wz .box h2:before{display:none}
.wz .box h2+p{margin:8px 0 0;color:var(--fg2);font-size:15px;line-height:1.5}
.wz section{min-height:404px}
.wz .f{display:block;margin:20px 0 0}.wz .f>span{margin-bottom:7px;font:600 14px/1.2 Barlow,sans-serif;letter-spacing:0;text-transform:none;color:var(--fg)}
.wz .f>span i{font-style:normal;font-weight:400;color:var(--fg3)}
.wz .f input,.wz .f select,.wz .f textarea,.sg input{height:44px;padding:0 12px;font-size:16px}.wz .f textarea{height:auto;min-height:104px;padding:11px 12px}
.wz .f small,.wz .tip{display:block;margin-top:7px;color:var(--fg3);font-size:13px;line-height:1.45}
.wz .bad{border-color:var(--bad)!important}
.wz .g{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:0 16px}.wz .g .f{grid-column:span 2}.wz .g .f.w4{grid-column:span 4}.wz .g .f.w3{grid-column:span 3}
/* a place to drop a file on */
.dz{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;min-height:190px;margin:22px 0 0;padding:24px;border:1px dashed #4A4A54;background:#0E0E10;text-align:center;cursor:pointer}
.dz:hover,.dz.over,.dz:focus-within{border-color:var(--mods)}
.dz input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer}
.dz b{font:600 17px/1.3 Barlow,sans-serif;color:var(--fg)}.dz em{font-style:normal;color:var(--fg3);font-size:13px}
.dz .btn{pointer-events:none}
.dz.pic{width:480px;max-width:100%;aspect-ratio:16/9;min-height:0;padding:0;overflow:hidden;box-sizing:border-box}.dz.has{border-style:solid;border-color:var(--line2)}.dz.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
/* the file picked, a step looked back at: a line with its button at the end */
.got{margin:22px 0 0;padding:16px 18px;border:1px solid var(--line2)}
.got .btn{flex:none}
.pb{height:6px;margin-top:12px;background:var(--line2)}.pb i{display:block;height:100%;width:0;background:var(--mods);transition:width .2s}
.warn{margin:12px 0 0;color:var(--slow);font-size:14px;line-height:1.45}
/* one of two: the whole box is the button */
.pk{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:22px 0 0}
.pk label{position:relative;margin:0;cursor:pointer}.pk input{position:absolute;opacity:0}
.pk label>div{height:100%;padding:18px;border:1px solid var(--line2);background:#0E0E10}
.pk b{display:flex;align-items:center;gap:10px;font:600 17px/1.2 Barlow,sans-serif;color:var(--fg)}
.pk b:before{content:'';flex:none;width:16px;height:16px;border:2px solid #5A5A64;border-radius:50%;background:none}
.pk p{margin:8px 0 0 26px;color:var(--fg2);font-size:14px;line-height:1.45}
.pk input:checked+div{border-color:var(--mods)}.pk input:checked+div b:before{border-color:var(--mods);background:radial-gradient(circle,var(--mods) 0 4px,transparent 5px)}
.pk input:focus-visible+div{outline:2px solid var(--mods);outline-offset:2px}.pk input:disabled+div{opacity:.5;cursor:default}
.pk.sm label>div{padding:13px 16px}
/* its stages: a name each */
.sg{display:grid;grid-template-columns:28px minmax(0,1fr) 44px;gap:10px;align-items:center;margin-top:10px}
.sg>i{font:700 16px/1 'Barlow Condensed',sans-serif;font-style:normal;color:var(--fg3);text-align:right}
.sg .two{display:grid;grid-template-columns:1fr;gap:10px}.ids .sg .two{grid-template-columns:1fr 1fr}.sg .id{display:none}.ids .sg .id{display:block}
.sg button{width:44px;height:44px;border:1px solid var(--line2);background:none;color:var(--fg2);font-size:20px;line-height:1;cursor:pointer}.sg button:hover{color:var(--fg);border-color:var(--fg2)}
.und{display:flex;flex-wrap:wrap;align-items:center;gap:12px 20px;margin:16px 0 0}
.wz .ck{display:flex;gap:11px;align-items:flex-start;margin:20px 0 0;color:var(--fg);font-size:15px;line-height:1.45;cursor:pointer}
.wz .ck input{flex:none;width:18px;height:18px;margin:2px 0 0;accent-color:var(--mods)}.wz .ck span{all:unset}
#f-ans{margin:24px 0 0;padding:16px 18px;border:1px solid var(--line2)}#f-ans>b{font:600 15px/1.2 Barlow,sans-serif;color:var(--fg)}#f-ans .ck{margin-top:12px}
.wz .er{min-height:20px;margin:18px 0 0;color:var(--bad);font-size:14px;line-height:1.4}
.look{display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:26px;margin:22px 0 0;align-items:start}
.look .md .foot,.look .md .zm{display:none}.look .md{padding-bottom:16px}
.nx{margin:22px 0 0;padding:0;list-style:none;counter-reset:n}
.nx li{position:relative;padding:14px 0 14px 46px;border-top:1px solid var(--line);color:var(--fg);font-size:16px;line-height:1.45;counter-increment:n}
.nx li:before{content:counter(n);position:absolute;left:0;top:12px;width:28px;height:28px;background:var(--mods);color:#1A0F00;font:800 17px/28px 'Barlow Condensed',sans-serif;text-align:center}
.wz .end{display:flex;gap:12px;flex-wrap:wrap;margin:22px 0 0}.wz .end .btn{min-width:150px;text-align:center}
.wz details{margin:20px 0 0}.wz summary{color:var(--fg2);font-size:14px;cursor:pointer}.wz summary:hover{color:var(--fg)}
/* (the coffee button would lie on Next) */
@media(max-width:900px){#bmc-wbtn{display:none!important}}
@media(max-width:620px){.wz .box{padding:20px 16px}.wz section{min-height:0}.pk,.look{grid-template-columns:minmax(0,1fr)}.wz .g .f,.wz .g .f.w3,.wz .g .f.w4{grid-column:1/-1}.wz .g .f.h{grid-column:span 3}.wz h1{font-size:38px}.wz .end .btn{flex:1;min-width:0}.look .md{max-width:360px}.ids .sg .two{grid-template-columns:1fr}}
</style>`;

export function modSendPage(env) {
  const here = hosting(env), max = HOST.fileMax / 1e9;
  const opt = (s) => ` <i>(${s})</i>`;
  return shell(t('Share your mod') + ' · ACR Daily', `${CSS}<div class="mds wz">
  <a class="bk" href="/mods">‹ ${t('All mods')}</a>
  <h1 id="ttl">${t('Share your mod')}</h1>
  <p class="sub" id="sub">${t('Made a stage or a car? Share it here, and other drivers can install it and race on it.')}</p>
  <p class="sub"><a href="/mods/submit">${t('What a mod needs, and a zip to start from')}</a></p>

  <div class="box" id="out" hidden style="margin-top:24px"><h2>${t('Sign in first')}</h2><p>${t('That way drivers know who made it, and you can update it later.')}</p>
    <div class="end" id="steam"></div></div>

  <div id="wz" hidden>
  <ol class="stp" id="stp"></ol>
  <form class="box" id="f" novalidate>
    <section data-step="file"><h2>${t('Pick your file')}</h2><p>${t('One file with the whole mod in it.')}</p>
      <label class="dz" id="dz-file"><b>${t('Drop it here')}</b><span class="btn ghost">${t('Choose a file')}</span><em>.zip, .tcacr</em><input type="file" id="f-file" accept=".zip,.tcacr" aria-label="${t('Choose a file')}"></label>
      <div class="got" id="got" hidden><div class="ln" style="border:0;padding:0"><div><b id="got-n"></b><small id="got-s"></small></div><button class="btn ghost" type="button" id="got-b">${t('Choose another')}</button></div>
        <div class="pb" id="got-p" hidden><i></i></div></div>
      <div id="f-warn"></div>
      <div id="f-is" hidden><div class="pk sm" id="f-kind"><label><input type="radio" name="kind" value="track" checked><div><b>${t('A stage')}</b></div></label>
        <label><input type="radio" name="kind" value="car"><div><b>${t('A car')}</b></div></label></div>
      <span class="tip">${t("New stages and new cars only, please. Mods that change the game's own can't be shared here.")}</span></div></section>

    <section data-step="get"><h2>${t('How do people get it?')}</h2>
      ${here ? `<div class="pk" id="f-host"><label><input type="radio" name="host" value="here" checked><div><b>${t('Upload it here')}</b><p>${t('One click to install. Up to {0} GB.', max)}</p></div></label>
        <label><input type="radio" name="host" value="link"><div><b>${t('Use my own link')}</b><p>${t('On overtake.gg, Google Drive, Patreon...')}</p></div></label></div><div class="warn" id="host-w" hidden></div>`
    : `<p>${t('Link to where your file is: overtake.gg, Google Drive, Dropbox, GitHub, MEGA, your own site...')}</p>`}
      <label class="f"><span data-host="link">${t('Download link')}</span><span data-host="here">${t('Your page for it')}${opt(t('optional'))}</span><input type="url" id="f-link" maxlength="${MOD.link}" placeholder="https://">
        <small data-host="link" id="link-h">${t("It has to give people the same file you just picked. On Google Drive, share it with “Anyone with the link”.")}</small>
        <small data-host="here">${t('We link to it from your mod, so people can find the rest of your work.')}</small></label>
      <label class="ck" data-host="link"><input type="checkbox" id="f-members"><span>${t('Only my supporters can download it (Patreon, Ko-fi...)')}</span></label>
      <span class="tip" id="mem-t" hidden>${t("Then link the page where they get it, not the file. We'll mark it as supporters only, so nobody is surprised.")}</span></section>

    <section data-step="about"><h2>${t('Tell us about it')}</h2>
      <div class="g"><label class="f w4"><span>${t('Name')}</span><input type="text" id="f-title" maxlength="${MOD.title[1]}"></label>
        <label class="f"><span>${t('Version')}</span><input type="text" id="f-version" maxlength="40" placeholder="1.0"></label>
        <label class="f" id="by"><span>${t('Made by')}</span><input type="text" id="f-author" maxlength="${MOD.author[1]}"></label>
        <label class="f h" data-for="track"><span>${t('Country or region')}</span><input type="text" id="f-location" maxlength="${MOD.location[1]}"></label>
        <label class="f h" data-for="track"><span>${t('Surface')}</span><select id="f-surface"><option value="">${t('Choose')}</option>${SURFACES.map((s) => `<option value="${s}">${t(s)}</option>`).join('')}</select></label></div>
      <label class="f"><span>${t('Description')}${opt(t('optional'))}</span><textarea id="f-desc" maxlength="${MOD.description}" placeholder="${t("What's it like to drive?")}"></textarea></label>
      <details id="f-more"><summary>${t('It only works with one version of the game')}</summary>
        <label class="f"><span>${t('Game build number')}${opt(t('optional'))}</span><input type="text" id="f-build" maxlength="12" inputmode="numeric" placeholder="${GAME_BUILD}"><small>${t("You find it on Steam, in the game's properties under Updates.")}</small></label></details></section>

    <section data-step="stages"><h2>${t('Name your stages')}</h2><p id="sg-p"></p>
      <div id="f-stages"></div>
      <div class="und"><button class="btn ghost" type="button" id="sg-add">${t('Add a stage')}</button><button class="linkbtn" type="button" id="sg-ids">${t('Edit the IDs')}</button></div></section>

    <section data-step="pic"><h2>${t('Add a picture')}</h2><p>${t('A screenshot from the game works best.')}</p>
      <label class="dz pic" id="dz-shot"><b>${t('Drop it here')}</b><span class="btn ghost">${t('Choose a picture')}</span><img alt="" hidden><input type="file" id="f-shot" accept="image/png,image/jpeg,image/webp" aria-label="${t('Choose a picture')}"></label>
      <div class="und" id="shot-t" hidden><button class="btn ghost" type="button" id="shot-b">${t('Choose another')}</button></div></section>

    <section data-step="send"><h2 id="send-h">${t('Ready to send?')}</h2><p>${t('This is how drivers will see it.')}</p>
      <div class="look"><div id="see"></div><div id="rows"></div></div>
      <div id="f-ans"><b>${t('Your check')}</b>
        ${[['driven', 'track', t('I installed this very file and drove every stage from start to finish, without a respawn.')], ['driven', 'car', t('I installed this very file and drove the car from start to finish, without a respawn.')],
    ['clear', 'track', t('Nobody and nothing is in the way: no marshal at the start or the stop, no bales on the road.')], ['notes', 'track', t('The pace notes are right and go on to the finish.')],
    ['alone', '', t("Nothing else is in the file: no installer, no second version to pick from.")]].map(([k, f, w]) => `<label class="ck"${f ? ` data-for="${f}"` : ''}><input type="checkbox" class="ans" value="${k}"><span>${w}</span></label>`).join('')}</div>
      <label class="ck"><input type="checkbox" id="f-rights"><span data-host="link">${t("It's my mod, or its author said I can share it.")}</span><span data-host="here">${t("It's my mod, or its author said I can share it. ACR Daily can keep the file and pass it on until I delete it.")}</span></label>
      <span class="tip">${t('We try every mod in the game before it goes up, also with tools that drive and look by themselves (AI).')}</span>
      <div id="up" hidden><div class="pb"><i></i></div><span class="tip" id="up-t"></span></div></section>

    <div class="er" id="er" role="alert"></div>
    <div class="nv"><button class="btn ghost" type="button" id="bk">${t('Back')}</button><button class="btn" type="submit" id="nx">${t('Next')}</button></div>
  </form></div>

  <div class="box" id="done" hidden style="margin-top:24px"><h2>${t('Got it, thanks!')}</h2><p id="done-p"></p><ol class="nx" id="done-l"></ol>
    <div class="end"><a class="btn" href="/mods#mine">${t('See your mods')}</a><a class="btn ghost" href="/mods/new">${t('Share another')}</a></div></div>
  </div>
  <div class="zoom" id="zoom" hidden><img id="zoomimg" alt=""></div>`, `
  ${modFileJs()}
  ${oddJs()}
  ${earthJs()}
  ${cardJs()}
  var F0={shot:'',file:null,raw:null,edit:null,pick:0,busy:false,up:false,sent:false,ids:false},HERE=${here ? 'true' : 'false'},MAXUP=${HOST.fileMax},AT='file',FAR=0,ONE=false;       // ONE: one part put right from the last look, then back to it
  function remember(k,v){try{localStorage.setItem(k,v)}catch(e){}}
  function recall(k){try{return localStorage.getItem(k)||''}catch(e){return ''}}
  function all(q,f){[].forEach.call(document.querySelectorAll(q),f)}
  function val(i){return $('f-'+i).value.trim()}
  function picked(n){return document.querySelector('input[name='+n+']:checked').value}
  function kind(){return picked('kind')}
  function hosted(){return HERE&&picked('host')==='here'}

  // ---- the steps
  var NAMES={file:${tq('File')},get:${tq('Download')},about:${tq('Details')},stages:${tq('Stages')},pic:${tq('Picture')},send:${tq('Send')}};
  function steps(){return ['file','get','about','stages','pic','send'].filter(function(s){return s!=='stages'||kind()==='track'})}
  function bar(){var b=$('stp'),S=steps(),at=S.indexOf(AT);b.innerHTML='';S.forEach(function(s,i){var li=el('li',i===at?'on':i<at?'was':''),x=el('button');x.type='button';x.appendChild(el('span',null,NAMES[s]));
      x.setAttribute('aria-label',(i+1)+'. '+NAMES[s]);if(i===at)x.setAttribute('aria-current','step');x.disabled=i>FAR||F0.up;x.onclick=function(){if(i<at||!wrong(AT)){ONE=false;go(s)}};li.appendChild(x);b.appendChild(li)})}
  function show(s){AT=s;var S=steps(),i=S.indexOf(s);FAR=Math.max(FAR,i);all('[data-step]',function(x){x.hidden=x.getAttribute('data-step')!==s});err('');bar();
    if(s==='get')hostable();if(s==='stages')stagesSay();if(s==='send')look();
    if(s==='send')ONE=false;$('bk').textContent=i||ONE?${tq('Back')}:${tq('Cancel')};$('nx').textContent=s==='send'?${tq('Send it')}:ONE?${tq('Done')}:${tq('Next')}}
  // (each step a page of the browser's history: its back button goes one back, not off the page)
  function go(s){if(s===AT)return;show(s);history.pushState({s:s},'');top()}
  function top(){var y=$('stp').getBoundingClientRect().top+scrollY-90;if(scrollY>y)scrollTo(0,Math.max(0,y))}
  window.addEventListener('popstate',function(e){if(F0.up||F0.sent)return;show(e.state&&e.state.s||(F0.edit?'send':'file'))});
  function err(m,at){all('.bad',function(x){x.classList.remove('bad')});$('er').textContent=m?m.charAt(0).toUpperCase()+m.slice(1):'';if(at){at.classList.add('bad');if(at.focus)at.focus()}return !!m}
  function between(v,a,b){return v.length>=a&&v.length<=b}
  // what is still missing on this step, said at the field itself -> true: not on to the next one yet
  function wrong(S){
    if(S==='file'){if(F0.empty&&F0.raw)return err(${tq("We can't find anything for the game in there (.pak, .ucas, .utoc or .tcacr). Is it the right file?")});if(F0.entry==='none')return err(${tq("The file with the stage list isn't in here, so nobody would see the stage in the game. Add it, make the zip again and pick it here.")});if(F0.busy)return err(${tq('Still reading your file, one moment.')});if(!F0.file)return err(${tq('Pick your file first.')});if(F0.packed)return err(${tq('Make the zip again first, as it says above.')})}
    if(S==='get'){var l=val('link');if(!l&&!hosted())return err(${tq('Add your download link.')},$('f-link'));if(l&&!/^https:\\/\\/[^\\s.]+\\.[^\\s]+$/i.test(l))return err(${tq("That link doesn't look right. It should start with https://")},$('f-link'))}
    if(S==='about'){if(!between(val('title'),2,${MOD.title[1]}))return err(${tq('Give it a name.')},$('f-title'));if(!between(val('author'),2,${MOD.author[1]}))return err(${tq('Who made it?')},$('f-author'));
      if(kind()==='track'){if(!between(val('location'),2,${MOD.location[1]}))return err(${tq('Which country or region is it in?')},$('f-location'));if(!val('surface'))return err(${tq('Choose the surface.')},$('f-surface'))}
      if(!/^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/.test(val('version')))return err(${tq('Add a version, like 1.0.')},$('f-version'))}
    if(S==='stages'){var bad=null;all('.sg',function(r){var i=r.querySelector('.id'),n=r.querySelector('.nm');if(bad)return;if(!i.value.trim()&&!n.value.trim())return;if(!i.value.trim())bad=[i,${tq('This stage needs its ID from the game.')}];else if(!between(n.value.trim(),2,${MOD.stageName[1]}))bad=[n,${tq('Give this stage a name.')}]});
      if(bad){if(bad[0].className.indexOf('id')>=0)ids(true);return err(bad[1],bad[0])}if(!stagesNow().length)return err(${tq('Add at least one stage.')})}
    if(S==='pic'&&!F0.shot&&!F0.edit)return err(${tq('Add a picture first.')},$('dz-shot'));
    if(S==='send'){var no=asks()&&answers(false)[0];if(no)return err(${tq('Go through the list and tick each line.')},no)}
    if(S==='send'&&!$('f-rights').checked)return err(${tq('Please tick the box first.')},$('f-rights'));
    return false}
  // its maker's own check: asked for each new file (the server's list: src/mods.js ANSWERS)
  function answers(on){return [].filter.call(document.querySelectorAll('.ans'),function(x){return !x.parentNode.hidden&&x.checked===on})}
  function asks(){return !F0.edit||!F0.file||F0.file.sha256!==F0.edit.edit.sha256}
  $('bk').onclick=function(){var S=steps(),i=S.indexOf(AT);if(ONE)go('send');else if(i)go(S[i-1]);else location.href='/mods'};
  // (all of it once more before it goes: another file may have brought other stages)
  function missing(){return steps().some(function(s){if(!wrong(s))return false;if(s!==AT){ONE=true;show(s);history.pushState({s:s},'');wrong(s)}return true})}
  $('f').onsubmit=function(e){e.preventDefault();if(F0.up||wrong(AT))return;if(AT==='send'){if(!missing())send();return}var S=steps();go(ONE?'send':S[S.indexOf(AT)+1])};

  // ---- the file: read here
  function drop(z,f){['dragover','dragenter'].forEach(function(n){z.addEventListener(n,function(e){e.preventDefault();z.classList.add('over')})});['dragleave','drop'].forEach(function(n){z.addEventListener(n,function(){z.classList.remove('over')})});
    z.addEventListener('drop',function(e){e.preventDefault();var x=e.dataTransfer.files[0];if(x)f(x)})}
  function warn(s){$('f-warn').appendChild(el('p','warn',s))}
  function gotFile(sub){$('dz-file').hidden=true;$('got').hidden=false;$('got-n').textContent=F0.file?F0.file.name:'';$('got-s').textContent=sub}
  function take(file){var me=++F0.pick;F0.file=F0.raw=null;F0.odd='';F0.packed=false;F0.entry=null;$('f-warn').innerHTML='';err('');$('f-is').hidden=true;
    if(!/\\.(zip|tcacr)$/i.test(file.name)){$('dz-file').hidden=false;$('got').hidden=true;err(/\\.(7z|rar)$/i.test(file.name)?${tq("Please make it a .zip. We can't look inside a .7z or .rar.")}:${tq("That kind of file won't work. It has to be a .zip or a .tcacr.")});return}
    F0.busy=true;$('dz-file').hidden=true;$('got').hidden=false;$('got-n').textContent=file.name;$('got-s').textContent=${tq('Reading your file...')};var b=$('got-p');b.hidden=false;b.firstChild.style.width='0';
    var gone=function(){return me!==F0.pick},inside=lookInside(file);
    // (may it be kept here: known before it goes up, src/zipcheck.js. One that can't be read: the site says)
    var odd=/\\.(7z|rar)$/i.test(file.name)?Promise.resolve(''):zipList(file).then(function(l){return l?oddOne(l.map(function(e){return e.name}),/\\.tcacr$/i.test(file.name)):''}).catch(function(){return ''});
    fileSha(file,function(x){if(!gone())b.firstChild.style.width=(x*100).toFixed(1)+'%'},gone).then(function(sha){return odd.then(function(o){if(!gone())F0.odd=o;return inside}).then(function(i){if(gone())return;F0.busy=false;b.hidden=true;F0.file={name:file.name,size:file.size,sha256:sha};F0.raw=file;told(i)})})
      .catch(function(){if(gone())return;F0.busy=false;b.hidden=true;$('dz-file').hidden=false;$('got').hidden=true;err(${tq("We couldn't read that file. Try picking it again.")})})}
  $('f-file').onchange=function(){if(this.files[0])take(this.files[0]);this.value=''};
  $('got-b').onclick=function(){$('f-file').click()};
  drop($('dz-file'),take);drop($('got'),take);
  function told(i){var n=i.stages.length;gotFile(size(F0.file.size)+(n?' · '+P(${tqp('{0} stage inside', '{0} stages inside')},n,n):''));err('');
    if(i.read&&!i.game)warn(${tq("We can't find anything for the game in there (.pak, .ucas, .utoc or .tcacr). Is it the right file?")});
    F0.empty=!!i.read&&!i.game;F0.packed=!!i.packed;F0.entry=i.entry||null;
    if(i.packed)warn(${tq("This zip is packed in a way most programs can't open. Windows does that with big files. Make it again with 7-Zip, as a .zip or .7z, then pick it here.")});
    if(i.entry==='none')warn(${tq("Drivers wouldn't see this stage in the game: the file with the stage list isn't in here. Add it (often called registry or menu), or ask in our Discord.")});
    if(F0.raw)sheetIn(F0.raw).then(function(x){if(x.sheet)fill(x.sheet);if(x.cover&&!F0.shot)takeShot(x.cover)});
    if(i.twice)warn(${tq("The same file is in there more than once. If it's several versions, please share each one on its own.")});
    if(i.kind&&!F0.edit)setKind(i.kind);$('f-is').hidden=!!F0.edit;F0.read=i.read;
    if(n){var had={};stagesNow().forEach(function(s){had[s.stageId.toLowerCase()]=s.name});
      setStages(i.stages.slice(0,${MOD.stages}).map(function(s){return{stageId:s.stageId,name:had[s.stageId.toLowerCase()]||s.name||nameOf(s.stageId)}}));if(!val('title'))$('f-title').value=(i.stages[0].name||nameOf(i.stages[0].stageId)).slice(0,${MOD.title[1]});ids(false)}
    else if(i.read&&i.game&&!i.kind)warn(${tq("We didn't find a new stage or car in it. If it's a stage, you can type its ID in later.")});
    bar()}
  // the sheet in the template's zip (mod.json): into every field that is still empty
  function fill(j){if(F0.edit){if(j.version)$('f-version').value=j.version;return}
    var was=val('title'),auto=stagesNow().some(function(s){return s.name===was});if(j.title&&(!was||auto))$('f-title').value=j.title;
    [['version',j.version],['location',j.location],['surface',j.surface],['desc',j.description],['link',j.link],['build',j.build]].forEach(function(x){if(x[1]&&!val(x[0]))$('f-'+x[0]).value=x[1]});if(j.author)$('f-author').value=j.author;if(j.build)$('f-more').open=true;
    var l=stagesNow();if(l.length&&j.stages.length)setStages(l.map(function(s,i){var m=j.stages.filter(function(x){return x.stageId&&x.stageId.toLowerCase()===s.stageId.toLowerCase()})[0]||(l.length===j.stages.length&&!j.stages.some(function(x){return x.stageId})?j.stages[i]:null);return {stageId:s.stageId,name:m?m.name:s.name}}));
    $('got-s').textContent+=' · '+${tq('filled in from your mod.json')}}
  function setKind(k){all('input[name=kind]',function(x){x.checked=x.value===k});all('[data-for]',function(x){x.hidden=x.getAttribute('data-for')!==k});$('by').classList.toggle('w3',k==='car');bar()}
  all('input[name=kind]',function(x){x.onchange=function(){setKind(this.value)}});
  // a name to start from: AcrXsLn01WestminsterBridgeFullForward -> Westminster Bridge
  function nameOf(id){var s=id.replace(/^AcrXs[A-Z][a-z]\\d\\d/,'').replace(/^x[0-9a-f]{8}/,'').replace(/_/g,' ').replace(/(Full)?Forward$/,'').replace(/(Full)?Reverse$/,' Reverse');
    return s.replace(/([a-z0-9])([A-Z])/g,'$1 $2').replace(/\\s+/g,' ').trim()||id}

  // ---- where people get it: from here, or at a link of theirs (src/modhost.js)
  function setHost(h){all('input[name=host]',function(x){x.checked=x.value===h});all('[data-host]',function(x){x.hidden=x.getAttribute('data-host')!==h});if(h==='here')$('f-members').checked=false;members()}
  all('input[name=host]',function(x){x.onchange=function(){setHost(this.value);err('')}});
  function members(){var on=$('f-members').checked;$('mem-t').hidden=!on;$('link-h').hidden=on||hosted()}$('f-members').onchange=members;
  function hostable(){if(!HERE)return;var why=ME&&!/^7656119/.test(ME.steamId||'')?${tq('Uploading needs a Steam account. You can link yours on your driver page.')}:F0.file&&F0.file.size>MAXUP?F(${tq('Your file is {0}, which is too big to upload here. Use your own link for this one.')},size(F0.file.size))
      :F0.raw&&/\\.(7z|rar)$/i.test(F0.raw.name)?${tq("We can't look inside a .7z or .rar, so it can't be uploaded here. Make it a .zip, or use your own link.")}
      :F0.odd?F(${tq("There's a file in it that can't be uploaded here: {0}. Only mod files, pictures and plain text can. Take it out, or use your own link.")},F0.odd.slice(-80)):'';
    var x=document.querySelector('input[name=host][value=here]'),w=$('host-w');x.disabled=!!why;w.hidden=!why;w.textContent=why;if(why)setHost('link')}

  // ---- its stages
  function stageRow(s){var r=el('div','sg'),two=el('div','two'),n=el('input','nm'),i=el('input','id'),x=el('button',null,'×');n.type=i.type='text';x.type='button';n.value=s.name||'';i.value=s.stageId||'';n.maxLength=${MOD.stageName[1]};i.maxLength=60;
    n.placeholder=${tq('Name')};i.placeholder=${tq('ID in the game')};n.setAttribute('aria-label',n.placeholder);i.setAttribute('aria-label',i.placeholder);x.title=${tq('Remove')};x.setAttribute('aria-label',x.title);
    x.onclick=function(){r.remove();if(!$('f-stages').firstChild)stageRow({});count()};add(two,n,i);add(r,el('i'),two,x);$('f-stages').appendChild(r);return n}
  function count(){all('.sg>i',function(x,k){x.textContent=k+1})}
  function stagesNow(){return [].map.call(document.querySelectorAll('.sg'),function(r){return{stageId:r.querySelector('.id').value.trim(),name:r.querySelector('.nm').value.trim()}}).filter(function(s){return s.stageId||s.name})}
  function setStages(l){$('f-stages').innerHTML='';(l.length?l:[{}]).forEach(stageRow);count()}
  function ids(on){F0.ids=on;$('f-stages').classList.toggle('ids',on);$('sg-ids').hidden=on}
  function stagesSay(){var l=stagesNow(),none=!l.some(function(s){return s.stageId});if(none)ids(true);
    $('sg-p').textContent=none?${tq("We can't look inside a .7z or .rar, so we need each stage's ID from the game's files too.")}:${tq('This is what drivers see when they pick one.')}}
  $('sg-add').onclick=function(){var n=stageRow({});count();ids(true);n.focus()};$('sg-ids').onclick=function(){ids(true)};

  // ---- the picture, made smaller here (a JPEG at most 1600 px wide)
  function shrink(file,w,q){return new Promise(function(ok,no){var img=new Image();img.onload=function(){
      var k=Math.min(1,w/img.width),c=document.createElement('canvas');c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);
      c.getContext('2d').drawImage(img,0,0,c.width,c.height);URL.revokeObjectURL(img.src);ok(c.toDataURL('image/jpeg',q))};
    img.onerror=function(){no(new Error(${tq("We can't open that picture. Try a PNG or JPEG.")}))};img.src=URL.createObjectURL(file)})}
  var MAX=${MOD.maxShotBytes};
  function shotNow(src){var im=$('dz-shot').querySelector('img');im.hidden=!src;if(src)im.src=src;$('dz-shot').classList.toggle('has',!!src);$('shot-t').hidden=!src}
  function takeShot(file){err('');shrink(file,1600,.85).then(function(d){return d.length*.75>MAX?shrink(file,1280,.7):d}).then(function(d){
      if(d.length*.75>MAX)throw new Error(${tq('That picture is too big. Try a smaller one.')});F0.shot=d;shotNow(d)},function(e){err(e.message)}).catch(function(e){err(e.message)})}
  $('shot-b').onclick=function(){$('f-shot').click()};
  $('f-shot').onchange=function(){if(this.files[0])takeShot(this.files[0]);this.value=''};drop($('dz-shot'),takeShot);

  // ---- the last look
  function look(){$('f-ans').hidden=!asks();var k=kind(),old=F0.edit&&F0.edit.road||[],st=k==='track'?stagesNow():[];$('see').innerHTML='';
    $('see').appendChild(card({kind:k,title:val('title'),author:val('author'),version:val('version'),location:k==='track'?val('location'):'',surface:val('surface'),description:val('desc'),members:$('f-members').checked,
      shot:F0.shot||(F0.edit&&F0.edit.shot)||'',stages:st.map(function(s,i){return{name:s.name,line:old[i]&&old[i].line,earth:old[i]&&old[i].earth,lengthM:old[i]&&old[i].lengthM}})},true));
    var box=$('rows');box.innerHTML='';function line(s,what,sub){var r=el('div','ln'),d=el('div'),b=el('button','btn ghost small',${tq('Edit')});b.type='button';b.setAttribute('aria-label',b.textContent+': '+NAMES[s]);b.onclick=function(){ONE=true;go(s)};add(d,what);if(sub)d.appendChild(el('small',null,sub));add(r,d,b);box.appendChild(r)}
    var f=F0.file||{name:'',size:0};line('file',f.name,size(f.size));line('get',hosted()?${tq('Uploaded here')}:$('f-members').checked?${tq('Supporters only')}:${tq('Your own link')},val('link'));
    line('about',val('title'),val('author')+' · '+val('version'));if(k==='track')line('stages',P(${tqp('{0} stage', '{0} stages')},st.length,st.length),st.slice(0,3).map(function(s){return s.name}).join(', ')+(st.length>3?'...':''));line('pic',${tq('Picture')})}

  // ---- sent: the file first when it goes here, a part at a time; one cut off goes on where it stopped when the same file is sent again
  function putPart(id,i,b,on,tries){return new Promise(function(ok,no){var x=new XMLHttpRequest(),bad=function(code,m){var e=new Error(m);e.status=code;no(e)};x.open('PUT','/api/mods/upload/'+id+'/'+i);
      x.upload.onprogress=function(e){on(e.loaded)};x.onerror=function(){bad(0,${tq('the connection dropped')})};
      x.onload=function(){if(x.status===200)return ok();var j={};try{j=JSON.parse(x.responseText)}catch(e){}bad(x.status,j.error||${tq('error')}+' '+x.status)};x.send(b)})
    .catch(function(e){if(e.status&&e.status<500||tries>=6)throw e;return new Promise(function(ok){setTimeout(ok,1500*Math.pow(2,tries))}).then(function(){return putPart(id,i,b,on,tries+1)})})}
  function sendFile(body){var file=F0.raw,q={};Object.keys(body).forEach(function(k){if(k!=='shot')q[k]=body[k]});q.mod=F0.edit?F0.edit.id:null;
    return api('/api/mods/upload',q).then(function(u){if(u.done)return u.id;var have={};u.have.forEach(function(n){have[n]=1});$('up').hidden=false;
      function at(n){$('up').querySelector('i').style.width=(100*n/file.size).toFixed(1)+'%';$('up-t').textContent=F(${tq('Uploading {0} of {1}. Keep this page open.')},size(n),size(file.size))}
      function next(i){var from=(i-1)*u.part;if(i>u.parts)return api('/api/mods/upload/'+u.id+'/done',{}).then(function(){return u.id});if(have[i])return next(i+1);at(from);
        return putPart(u.id,i,file.slice(from,Math.min(file.size,from+u.part)),function(n){at(from+n)},0).then(function(){return next(i+1)})}
      return next(1)}).then(null,function(e){if(!e.status||e.status>=500)e=new Error(F(${tq('The upload stopped ({0}). Press “Send it” again to pick up where it left off.')},e.message));throw e})}
  function locked(on){F0.up=on;['nx','bk','f-rights'].forEach(function(i){$(i).disabled=on});all('#rows button',function(x){x.disabled=on});bar();if(on)$('nx').textContent=${tq('Sending...')};else{$('up').hidden=true;$('nx').textContent=${tq('Send it')}}}
  function send(){var k=kind(),ed=F0.edit,body={kind:k,file:F0.file,rights:true,access:$('f-members').checked?'members':null,title:val('title'),author:val('author'),version:val('version'),link:val('link'),build:val('build'),description:val('desc')};
    // (here already, and still the same file: only its words change)
    var kept=hosted()&&ed&&!ed.lost&&ed.edit.upload&&ed.edit.sha256===F0.file.sha256?ed.edit.upload:null;
    if(hosted()&&!kept&&!F0.raw){ONE=true;go('file');err(${tq('Pick your file once more so we can upload it.')});return}
    if(k==='track'){body.location=val('location');body.surface=val('surface');body.stages=stagesNow();if(F0.entry)body.entry=F0.entry}
    if(F0.shot)body.shot=F0.shot;if(asks())body.answers=answers(true).map(function(x){return x.value});err('');locked(true);
    (hosted()&&!kept?sendFile(body):Promise.resolve(kept)).then(function(up){body.upload=up;return api('/api/mods'+(ed?'/'+ed.id:''),body)}).then(function(j){remember('acr-mod-author',body.author);sent(j.drive,k,j.round)},function(e){locked(false);err(e.message)})}
  function sent(d,k,rd){F0.up=false;F0.sent=true;$('wz').hidden=$('sub').hidden=true;$('done').hidden=false;var l=$('done-l');l.innerHTML='';
    $('done-p').textContent=d.ready?rd?F(${tq('It is in the round that closes on {0}. You hear from us in your inbox by {1}.')},FDATE(rd.closes),FDATE(rd.answer)):${tq("We'll take a look and put it up. You'll get a message in your inbox.")}:${tq('Before anyone else gets it, drive it yourself:')};var more=d.left.length&&!F0.edit;l.hidden=d.ready&&!more;   // (a change: nothing to ask of them)
    if(d.ready&&!more){scrollTo(0,0);return}
    if(d.ready){l.appendChild(el('li',null,k==='car'?${tq("Want it open for rallies right away? Install it from DOWNLOADS in the ACR Daily app and do one clean run in it, on any stage. Or leave it: the first driver to do that opens it.")}:${tq("Want it open for rallies right away? Install it from DOWNLOADS in the ACR Daily app and drive each stage once, start to finish, without a reset. Or leave it: the first driver to do that opens it.")}));scrollTo(0,0);return}
    [${tq('Install it from DOWNLOADS in the ACR Daily app. Only you can see it there for now.')},k==='car'?${tq('Do one clean run in it, on any stage.')}:P(${tqp('Drive it once, start to finish, without a reset.', 'Drive each of the {0} stages once, start to finish, without a reset.')},d.left.length,d.left.length),
      ${tq("That's it. We get your runs automatically, take a look and publish it. You'll get a message in your inbox.")}].forEach(function(s){l.appendChild(el('li',null,s))});scrollTo(0,0)}
  window.addEventListener('beforeunload',function(e){if(F0.up||F0.raw&&!F0.sent){e.preventDefault();e.returnValue=''}});

  // ---- one of mine changed: what it says now, and the last look first
  function edit(l){F0.edit=l;var e=l.edit;setKind(e.kind);setStages(e.stages||[]);ids(false);
    [['title',e.title],['author',e.author],['version',e.version],['link',e.link],['location',e.location],['surface',e.surface],['desc',e.description],['build',e.build]].forEach(function(x){$('f-'+x[0]).value=x[1]||''});
    if(e.build)$('f-more').open=true;if(HERE)setHost(e.upload?'here':'link');$('f-rights').checked=true;$('f-members').checked=e.access==='members';members();F0.file={name:e.file_name,size:e.file_size,sha256:e.sha256};gotFile(size(e.file_size));shotNow(l.shot);
    $('ttl').textContent=F(${tq('Edit {0}')},l.title);$('sub').textContent=l.status==='published'?${tq("What's online stays there until we've checked your changes. A new file needs a new version number.")}:'';$('send-h').textContent=${tq('Change what you like')};
    FAR=9;ONE=!!l.lost;show(l.lost?'file':'send');if(l.lost)err(${tq("Your file isn't here any more. Pick it again to upload it.")})}

  // (put right: no longer red)
  $('f').addEventListener('input',function(e){if($('er').textContent&&e.target.type!=='file')err('')});
  $('zoom').onclick=function(){$('zoom').hidden=true};
  setStages([]);setKind('track');setHost(HERE?'here':'link');
  account().then(function(me){
    if(!me){$('out').hidden=false;$('steam').appendChild(steamBtn());return}
    $('f-author').value=recall('acr-mod-author')||me.name||'';var id=+new URLSearchParams(location.search).get('edit');
    return (id?api('/api/mods/mine').then(function(j){return j.mods.filter(function(m){return m.id===id})[0]}):Promise.resolve(null)).then(function(m){$('wz').hidden=false;if(m)edit(m);else show('file')})});`, env);
}
