// /mods/submit: the page before the form (the user, 31 Dec 2026: "prepare a submission page before submitting, potentially with what you ideally want,
// maybe a zip template. Think about it as a conference submission system"). As a call for papers has them: the dates of the round, what a submission
// needs, a template, how it is judged and what the answer can be. What it asks for is what sent mods back in the last week of 2026: a stage list left
// out, a .rar nobody could look into, a second version in the zip, a marshal in the way (docs/mods.md "The weekly check"). The form: /mods/new.

import { t, tq, tqp } from './i18n.js';
import { shell } from './leaguepages.js';
import { MODS_CSS } from './modcard.js';
import { HOST } from './modhost.js';
import { rounds } from './modrounds.js';

const CSS = `<style>${MODS_CSS}
.cfm{max-width:980px;margin:0 auto}
.cfm .bk{display:inline-block;margin:22px 0 10px;color:var(--fg2);font-size:14px;text-decoration:none}.cfm .bk:hover{color:var(--fg)}
.cfm h1{margin:0;font:800 54px/1 'Barlow Condensed',sans-serif;letter-spacing:.01em;text-transform:uppercase}
.cfm .lead{max-width:640px;margin:12px 0 0;color:var(--fg2);font-size:18px;line-height:1.5}
.cfm .rd3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:28px 0 0;border:1px solid var(--line);border-top:3px solid var(--mods);background:var(--panel)}
.cfm .rd3>div{padding:20px 22px;border-left:1px solid var(--line)}.cfm .rd3>div:first-child{border-left:0}
.cfm .rd3 span{display:block;color:var(--fg2);font-size:14px}.cfm .rd3 b{display:block;margin-top:8px;font:800 28px/1.05 'Barlow Condensed',sans-serif}.cfm .rd3 small{display:block;margin-top:6px;color:var(--fg3);font-size:13px}
.cfm .rd3 small.now{color:var(--mods);font-weight:600}
.cfm .later{margin:12px 0 0;color:var(--fg3);font-size:14px}
.cfm .go{display:flex;flex-wrap:wrap;gap:12px;margin:24px 0 0}
.cfm h2{margin-top:52px}
.need{margin:0;padding:0;list-style:none;counter-reset:n;border-bottom:1px solid var(--line)}
.need li{position:relative;display:grid;grid-template-columns:minmax(0,300px) minmax(0,1fr);gap:6px 28px;padding:18px 0 18px 48px;border-top:1px solid var(--line);counter-increment:n}
.need li:before{content:counter(n);position:absolute;left:0;top:16px;width:28px;height:28px;background:var(--mods);color:#1A0F00;font:800 17px/28px 'Barlow Condensed',sans-serif;text-align:center}
.need b{font:600 17px/1.35 Barlow,sans-serif;color:var(--fg)}.need p{margin:0;color:var(--fg2);font-size:15px;line-height:1.5}
.need.nice li{padding-left:0}.need.nice li:before{display:none}
.tpl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;align-items:center;border:1px solid var(--line);background:var(--panel);padding:26px}
.tpl p{margin:0 0 12px;color:var(--fg2);font-size:15px;line-height:1.5}
.tpl pre{margin:0;padding:16px 18px;background:#0E0E10;border:1px solid var(--line2);color:var(--fg2);font:13px/1.65 ui-monospace,Consolas,monospace;overflow-x:auto}.tpl pre b{color:var(--fg);font-weight:600}
.ans3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.ans3>div{border:1px solid var(--line);border-top:3px solid var(--c);background:var(--panel);padding:18px 20px;color:var(--fg2);font-size:15px;line-height:1.5}
.ans3 b{display:block;margin-bottom:8px;font:800 23px/1.05 'Barlow Condensed',sans-serif;text-transform:uppercase;color:var(--fg)}
.cfm .end2{margin:44px 0 0;padding:26px;border:1px solid var(--line);background:var(--panel);display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between}.cfm .end2 p{margin:0;font-size:17px}
@media(max-width:760px){.cfm h1{font-size:42px}.cfm .rd3,.ans3,.tpl{grid-template-columns:minmax(0,1fr)}.cfm .rd3>div{border-left:0;border-top:1px solid var(--line)}.cfm .rd3>div:first-child{border-top:0}.need li{grid-template-columns:minmax(0,1fr)}}
</style>`;

export function modCallPage(env, now) {
  const next = rounds(now, 4, env), li = ([head, text]) => `<li><b>${head}</b><p>${text}</p></li>`;
  const start = `<a class="btn" href="/mods/new">${t('Start your submission')}</a>`;
  return shell(t('Submit a mod') + ' · ACR Daily', `${CSS}<div class="mds cfm">
  <a class="bk" href="/mods">‹ ${t('All mods')}</a>
  <h1>${t('Submit a mod')}</h1>
  <p class="lead">${t('Made a stage or a car for Assetto Corsa Rally? Once a week we install everything that came in, drive it in the game and publish what works.')}</p>
  <div class="rd3" id="rd3">
    <div><span>${t('This round closes')}</span><b id="d-c"></b><small class="now" id="d-l"></small></div>
    <div><span>${t('We drive it')}</span><b id="d-t"></b><small>${t('In the game, with the ACR Daily app')}</small></div>
    <div><span>${t('You hear from us by')}</span><b id="d-a"></b><small>${t('In your inbox here')}</small></div></div>
  <p class="later" id="later"></p>
  <div class="go">${start}<a class="btn ghost" href="/mods/template/stage.zip" download>${t('Template for a stage')}</a><a class="btn ghost" href="/mods/template/car.zip" download>${t('Template for a car')}</a></div>

  <h2>${t('What it needs')}</h2>
  <ol class="need">${[
    [t('One .zip with one mod in it'), t('Up to {0} GB. No .7z or .rar: we have to look inside. No installer, no program, no second version to pick from.', HOST.fileMax / 1e9)],
    [t('The stage list'), t("Without it nobody sees the stage in the game. Some tools write it to a file of its own, like worldlaps_menu_999_P: put that in too. ACR Builder stages don't need one.")],
    [t('Driven by you, with that very file'), t('Take your own copies out, install the .zip, drive every stage from start to finish without a respawn, and go back to the menu.')],
    [t('A clear road'), t('Nobody and nothing stands where a car has to go. Look at the start, the stop and the bales between them: drivers get a penalty for hitting a marshal they can\'t avoid.')],
    [t('Pace notes to the finish'), t('Right, and all the way.')],
    [t('A name of its own'), t('The same here and in the game, and not the one your tool started with, like "Nuova Speciale".')],
    [t('Your work, or work you may share'), t("Say in the README whose work is in it. Your licence has to let others drive it, and let us test it, also with tools that drive and look by themselves (AI). The template has one that does.")],
  ].map(li).join('')}</ol>

  <h2>${t('Good to have')}</h2>
  <ul class="need nice">${[
    [t('Uploaded here'), t('Drivers then install it with one click. A link of your own is fine too, if it leads to the file and not to a page full of ads.')],
    [t('Under 2 GB'), t('More drivers will get it. Bigger than that, make the .zip with 7-Zip: the one Windows makes often can\'t be opened.')],
    [t('The same ID in every version'), t('A new version gets a higher number, but its stages keep their IDs. Otherwise rallies on it break.')],
    [t('Barriers where a car would fall'), t("If you can leave the map, somebody will.")],
  ].map(li).join('')}</ul>

  <h2>${t('A zip to start from')}</h2>
  <div class="tpl"><div><p>${t('Put your files in, fill in the sheet, zip it. The form reads the sheet and the picture, so there is almost nothing left to type.')}</p>
    <div class="go" style="margin-top:18px"><a class="btn" href="/mods/template/stage.zip" download>${t('Template for a stage')}</a><a class="btn ghost" href="/mods/template/car.zip" download>${t('Template for a car')}</a></div></div>
    <pre><b>HafrenSouth-1.0.zip</b>
  mod.json       ${t('name, version, stages')}
  cover.jpg      ${t('a picture from the game')}
  README.txt     ${t('for the drivers')}
  LICENSE.txt    ${t('who may do what')}
  files/
    HafrenSouth_P.pak
    HafrenSouth_P.ucas
    HafrenSouth_P.utoc</pre></div>

  <h2>${t('How we check it')}</h2>
  <ol class="need">${[
    [t('It installs'), t('From your .zip, with one click in the ACR Daily app, beside other mods.')],
    [t('The game shows it'), t('Under the name you gave it, and it loads without a crash.')],
    [t('It drives'), t('The car stands on the road, drives off, and the game gets back to its menu.')],
    [t('It gets its mark'), t('Once somebody has driven all of it to the finish without a respawn, it says Checked. If two drivers report the same problem, the mark goes and you get a message.')],
  ].map(li).join('')}</ol>

  <h2>${t('What you hear from us')}</h2>
  <div class="ans3">
    <div style="--c:#30D158"><b>${t('Published')}</b>${t('It is on the mods page and in the app. After its first clean run, rallies can use it.')}</div>
    <div style="--c:#FF9F0A"><b>${t('Something to fix')}</b>${t('We tell you what. Send the new file from Your mods: it goes into the next round.')}</div>
    <div style="--c:#F5474D"><b>${t('Not published')}</b>${t("It changes one of the game's own cars or stages, or it isn't yours to share.")}</div></div>

  <div class="end2"><p id="last"></p>${start}</div></div>`, `
  var R=${JSON.stringify(next)},DAY=86400000,DAYS=${tqp('{0} day left', '{0} days left')},HOURS=${tqp('{0} hour left', '{0} hours left')};
  function long(ms){return new Date(ms).toLocaleDateString(LOC,{weekday:'long',day:'numeric',month:'long'})}
  function short(ms){return new Date(ms).toLocaleDateString(LOC,{weekday:'short',day:'numeric',month:'short'})}
  function draw(){while(R.length>1&&Date.now()>R[0].closes)R.shift();var r=R[0],left=r.closes-Date.now(),d=Math.floor(left/DAY),h=Math.max(1,Math.ceil(left/3600000));
    $('d-c').textContent=long(r.closes);$('d-l').textContent=new Date(r.closes).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'})+' · '+(d>0?P(DAYS,d,d):P(HOURS,h,h));
    $('d-t').textContent=short(r.closes+3600000)+' – '+short(r.answer);$('d-a').textContent=long(r.answer);
    $('later').textContent=R.length>1?F(${tq('After that: {0}. All in your time zone.')},R.slice(1).map(function(x){return short(x.closes)}).join(', ')):'';
    $('last').textContent=F(${tq('Ready? Send it by {0} and you hear from us by {1}.')},long(r.closes),long(r.answer))}
  draw();setInterval(draw,60000);account();`, env);
}
