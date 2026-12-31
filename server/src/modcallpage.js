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
  const start = `<a class="btn" href="/mods/new">${t('Submit a mod')}</a>`;
  const templates = (first) => `<a class="btn${first}" href="/mods/template/stage.zip" download>${t('Stage template (.zip)')}</a><a class="btn ghost" href="/mods/template/car.zip" download>${t('Car template (.zip)')}</a>`;
  return shell(t('Mod submissions') + ' · ACR Daily', `${CSS}<div class="mds cfm">
  <a class="bk" href="/mods">‹ ${t('All mods')}</a>
  <h1>${t('Mod submissions')}</h1>
  <p class="lead">${t('Stages and cars for Assetto Corsa Rally are reviewed once a week. Accepted mods are published on the website and in the ACR Daily app.')}</p>
  <div class="rd3" id="rd3">
    <div><span>${t('Submission deadline')}</span><b id="d-c"></b><small class="now" id="d-l"></small></div>
    <div><span>${t('Review period')}</span><b id="d-t"></b></div>
    <div><span>${t('Notification')}</span><b id="d-a"></b><small>${t('Message in your inbox')}</small></div></div>
  <p class="later" id="later"></p>
  <div class="go">${start}${templates(' ghost')}</div>

  <h2>${t('Submission requirements')}</h2>
  <ol class="need">${[
    [t('File format'), t('One .zip file with one mod, up to {0} GB. .7z and .rar files are not accepted. The archive must not contain installers, other programs or alternative versions of the mod.', HOST.fileMax / 1e9)],
    [t('Stage list'), t('The stage list must be included, otherwise the stage does not appear in the game. Some tools save it as a separate file, for example worldlaps_menu_999_P. It is not required for ACR Builder stages.')],
    [t('Testing'), t('Install the exact file you submit, without other copies of the mod, and drive every stage from start to finish without a respawn.')],
    [t('Road'), t('Marshals, spectators and objects must not block the road. Check the start and the stop control in particular.')],
    [t('Pace notes'), t('Pace notes must be correct and cover the whole stage.')],
    [t('Name'), t('Use the same name on the website and in the game. Replace default names such as "Nuova Speciale".')],
    [t('Rights and licence'), t('You must be the author or have the author\'s permission. Credit the work of others in the README. The licence must allow other players to use the mod, and ACR Daily to test it, including with automated tools (AI). The template includes a suitable licence.')],
  ].map(li).join('')}</ol>

  <h2>${t('Recommendations')}</h2>
  <ul class="need nice">${[
    [t('Hosting'), t('Upload the file to ACR Daily, so that players can install it directly from the app. An external link must lead to the file itself.')],
    [t('File size'), t('Under 2 GB if possible. Create larger .zip files with 7-Zip, because those made by Windows often cannot be opened.')],
    [t('Stage IDs'), t('Keep the stage IDs the same in every version. Existing rallies depend on them.')],
    [t('Track limits'), t('Place barriers where a car could leave the map.')],
  ].map(li).join('')}</ul>

  <h2>${t('Submission template')}</h2>
  <div class="tpl"><div><p>${t('The template contains the folder structure, a README, a licence and a checklist. The submission form is filled in automatically from mod.json and cover.jpg.')}</p>
    <div class="go" style="margin-top:18px">${templates('')}</div></div>
    <pre><b>HafrenSouth-1.0.zip</b>
  mod.json       ${t('name, version, stages')}
  cover.jpg      ${t('screenshot')}
  README.txt     ${t('description and credits')}
  LICENSE.txt    ${t('licence')}
  files/
    HafrenSouth_P.pak
    HafrenSouth_P.ucas
    HafrenSouth_P.utoc</pre></div>

  <h2>${t('Review process')}</h2>
  <ol class="need">${[
    [t('Installation'), t('The submitted file is installed with the ACR Daily app.')],
    [t('Loading'), t('The mod must appear in the game under its name and load without errors.')],
    [t('Test drive'), t('A reviewer drives the stage or car and returns to the main menu.')],
    [t('Verification'), t('A published mod is marked "New" until a player has completed all of its stages without a respawn. It is then marked "Checked". The mark is removed if two players report the same problem.')],
  ].map(li).join('')}</ol>

  <h2>${t('Decisions')}</h2>
  <div class="ans3">
    <div style="--c:#30D158"><b>${t('Accepted')}</b>${t('The mod is published on the website and in the app.')}</div>
    <div style="--c:#FF9F0A"><b>${t('Revision required')}</b>${t('You receive a list of corrections and can submit a new file for the next deadline.')}</div>
    <div style="--c:#F5474D"><b>${t('Rejected')}</b>${t('The mod modifies the original cars or stages of the game, or you do not have the right to share it.')}</div></div>

  <div class="end2"><p id="last"></p>${start}</div></div>`, `
  var R=${JSON.stringify(next)},DAY=86400000,DAYS=${tqp('{0} day left', '{0} days left')},HOURS=${tqp('{0} hour left', '{0} hours left')};
  function long(ms){return new Date(ms).toLocaleDateString(LOC,{weekday:'long',day:'numeric',month:'long'})}
  function short(ms){return new Date(ms).toLocaleDateString(LOC,{weekday:'short',day:'numeric',month:'short'})}
  function draw(){while(R.length>1&&Date.now()>R[0].closes)R.shift();var r=R[0],left=r.closes-Date.now(),d=Math.floor(left/DAY),h=Math.max(1,Math.ceil(left/3600000));
    $('d-c').textContent=long(r.closes);$('d-l').textContent=new Date(r.closes).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'})+' · '+(d>0?P(DAYS,d,d):P(HOURS,h,h));
    $('d-t').textContent=short(r.closes+3600000)+' – '+short(r.answer);$('d-a').textContent=long(r.answer);
    $('later').textContent=R.length>1?F(${tq('Next deadlines: {0}. All times are in your time zone.')},R.slice(1).map(function(x){return short(x.closes)}).join(', ')):'';
    $('last').textContent=F(${tq('Submission deadline: {0}')},long(r.closes)+', '+new Date(r.closes).toLocaleTimeString(LOC,{hour:'2-digit',minute:'2-digit'}))}
  draw();setInterval(draw,60000);account();`, env);
}
