// /mods: the drivers' own mods (src/mods.js), stages and cars, and after them the ones the site has had all along
// (src/community.js: a page with nothing of the drivers' yet isn't an empty one). Each a card: its picture with its name
// on it, the road itself (as its sender drove it; on the satellite picture where they have put it on the map) or a car's
// class as on its door, who made it, the stars, DOWNLOAD (its author's link, counted), a rally on it, "Report".
//
// The user, 24 Dec 2026: "Make a pass on the mod page, it looks very blank no effort". So: what is on it is the mods' own
// (photos, roads, lengths, makers), in the colours a rally has: the picture at the top is a start line of one of them,
// what happens to a mod sent in is told by the boards along a stage, the surfaces have their colours. The form shows the
// card it makes as it is filled in; the driver's own mods come first, a tile a stage they still have to drive.
//
// The form reads the mod's file in the sender's browser (src/modfile.js): its size, its checksum, the stages in it. The
// file itself is never sent: the site hosts no mod, and the app takes only the file whose checksum was approved here.
// In the leagues' look (src/leaguepages.js shell), as the liveries' page is.

import { t, tq, tqp } from './i18n.js';
import { shell } from './leaguepages.js';
import { CARS } from './cars.js';
import { GAME_BUILD, MOD, SURFACES } from './mods.js';
import { PHOTOS_URL } from './community.js';
import { earthJs } from './earth.js';
import { PLACE_CSS, placeHtml, placeJs } from './modmap.js';
import { MODS_APP } from './modset.js';
import { modFileJs } from './modfile.js';
import { CLAIM, HOST, hosting } from './modhost.js';

// (the picture at the top: Seby31's Créquy, one of the stages listed below, our own screenshot: client/acr_daily/photos/photos.json)
const HERO = { src: `${PHOTOS_URL}/seby31-crequy.jpg`, stage: 'Créquy - St-Michel-sous-Bois', by: 'Seby31' };

const CSS = `<style>
:root{--mods:#FF9F0A}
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
.md .foot .s{color:var(--fg3);font-size:13px;margin-left:auto}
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
.door{width:112px;height:112px;background:#F4F4F5;color:#0A0A0B;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;border:5px solid #F4F4F5;outline:1px solid var(--line2);box-shadow:inset 0 0 0 2px #0A0A0B}
.door b{font:800 32px/.9 'Barlow Condensed',sans-serif;text-align:center;overflow-wrap:anywhere;padding:0 6px}.door b.l{font-size:22px}
.door span{font:700 11px/1 'Barlow Condensed',sans-serif;letter-spacing:.16em;text-transform:uppercase}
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
/* the form, with the card it makes beside it */
.sh{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:26px;align-items:start}
.sh .see{position:sticky;top:92px}
.sh .see .cap{font:600 12px/1 Barlow,sans-serif;color:var(--fg3);margin-bottom:10px}
.sh .see .md .foot,.sh .see .md .zm{display:none}.sh .see .md{padding-bottom:16px}
.sh .see .md .pic>.none{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--fg3);font-size:13px;padding:0 20px 50px;text-align:center}
@media(max-width:980px){.sh{grid-template-columns:minmax(0,1fr)}.sh .see{position:static;order:2;max-width:420px}}
.sh fieldset{margin:0 0 14px;padding:18px 20px 20px;border:1px solid var(--line);background:var(--panel);min-width:0}
.sh legend{float:left;width:100%;padding:0;margin:0 0 12px;font:800 21px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.03em;text-transform:uppercase;color:var(--fg)}
.sh legend+*{clear:both;margin-top:0}
.sh fieldset .btn.ghost.small{margin-top:10px}
.mdform [hidden]{display:none!important}
.mdform .two{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
@media(max-width:760px){.mdform .two{grid-template-columns:1fr}}
.hint{color:var(--fg3);font-size:13px;margin-top:5px;line-height:1.45}
input[type=url],input[type=search]{width:100%;background:#0E0E10;border:1px solid var(--line2);color:var(--fg);font:15px/1.3 Barlow,sans-serif;padding:9px 10px;border-radius:0;color-scheme:dark}
input[type=file]{color:var(--fg2);font:14px Barlow,sans-serif;max-width:100%}
input[type=file]::file-selector-button{background:none;color:var(--fg);border:1px solid var(--line2);padding:9px 14px;margin-right:12px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;cursor:pointer}
input[type=file]::file-selector-button:hover{border-color:var(--fg2)}
#f-read{margin-top:8px;color:var(--fg2);font-size:14px;overflow-wrap:anywhere}
#f-read code{font:500 12px/1.4 ui-monospace,Consolas,monospace;color:var(--fg3)}
#f-read .warn{color:var(--slow)}
#f-bar{height:4px;margin-top:8px;background:var(--line);max-width:320px}
#f-bar i{display:block;height:100%;width:0;background:var(--good)}
.sgrow{display:grid;grid-template-columns:1fr 1fr auto;gap:8px;margin-top:8px;align-items:center}
@media(max-width:560px){.sgrow{grid-template-columns:1fr auto}.sgrow input:first-child{grid-column:1/-1}}
.mdform .tick{display:flex;gap:9px;align-items:flex-start;color:var(--fg);font-size:14px;margin-top:16px}
.mdform .tick input{margin-top:3px;accent-color:var(--acc)}
.need{border:1px solid var(--line);background:var(--panel);display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:0}
.need>div{padding:22px 24px}.need>div+div{border-left:1px solid var(--line)}
.need p{margin:0 0 16px;color:var(--fg);font-size:17px;line-height:1.5}
.need ul{margin:0;padding:0;list-style:none;color:var(--fg2);font-size:15px}
.need li{padding:9px 0;border-top:1px solid var(--line)}.need li:first-child{border-top:0;padding-top:0}
@media(max-width:760px){.need{grid-template-columns:minmax(0,1fr)}.need>div+div{border-left:0;border-top:1px solid var(--line)}}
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
.my .ac{display:flex;gap:8px 14px;flex-wrap:wrap;align-items:center;margin-top:14px}
.my .n{margin-top:16px;font:800 19px/1.1 'Barlow Condensed',sans-serif;letter-spacing:.02em;text-transform:uppercase}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:6px;margin-top:10px}
.tiles div{position:relative;height:88px;border:1px dashed #3A3A42;color:var(--fg3);padding:7px 8px;overflow:hidden;font:600 12px/1.15 Barlow,sans-serif}
.tiles div.ok{border:1px solid #2C5B38;background:#0C140E;color:var(--fg)}
.tiles span{position:absolute;left:8px;right:8px;bottom:6px;z-index:1;text-shadow:0 0 6px #000,0 0 3px #000;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tiles svg{position:absolute;left:50%;top:4px;width:52px;height:52px;margin-left:-26px}.tiles path{fill:none;vector-effect:non-scaling-stroke}.tiles path.r0{display:none}.tiles path.r1{stroke:var(--good);stroke-width:1.8}
.zoom{position:fixed;inset:0;background:rgba(0,0,0,.88);display:flex;align-items:center;justify-content:center;padding:24px;z-index:50;cursor:zoom-out}
.zoom img{max-width:100%;max-height:100%;box-shadow:0 10px 40px rgba(0,0,0,.6)}
.zoom[hidden]{display:none}
.claim{max-width:680px}.claim summary{cursor:pointer;font:600 16px/1.4 Barlow,sans-serif;color:var(--fg2);padding:6px 0}.claim summary:hover{color:var(--fg)}
@media(prefers-reduced-motion:reduce){.md{transition:none}}
${PLACE_CSS}</style>`;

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
  const mb = (MOD.maxShotBytes / 1e6).toFixed(1), here = hosting(env);         // (files can be kept here: the author picks, src/modhost.js)
  const classes = [...new Set(CARS.map((c) => c.cls))];
  const tick = (id, words) => `<label class="tick"><input type="checkbox" id="${id}"><span style="all:unset">${words}</span></label>`;
  return shell(t('Mods') + ' · ACR Daily', `${CSS}<div class="mds">
  <section class="mh"><div class="bg"></div><div class="tx"><div class="kick">${t('Community')}</div><h1>${t('Mods')}</h1>
    <p>${t('Stages and cars made by drivers, for everyone. Install them from the ACR Daily app, then race them in community time trials, rallies and championships.')}</p>
    <div class="act"><a class="btn" href="#send">${t('Share your mod')}</a><a class="btn ghost" href="#how">${t('How it works')}</a></div></div>
    <div class="bar"><div id="nums"></div><em>${t('In the picture: {0}, by {1}', HERO.stage, HERO.by)}</em></div></section>

  <div id="minebox" hidden><h2>${t('Your mods')}</h2><div id="mine"></div></div>

  <h2>${t('Stages and cars')}</h2>
  <div class="mt"><div class="tabs" id="kinds"></div>
    <input type="search" id="q" maxlength="60" placeholder="${t('Search: a place, a maker, a car')}" aria-label="${t('Search')}">
    <select id="sort" aria-label="${t('Sort by')}"><option value="top">${t('Top rated')}</option><option value="new">${t('Newest')}</option><option value="clicks">${t('Most downloaded')}</option></select></div>
  <div id="list"><div class="empty">${t('Loading…')}</div></div>

  <h2 id="how">${t('How it works')}</h2>
  <div class="road">
    <div>${BOARDS.clock}${here ? `<b>${t('Share the file')}</b>${t('Upload it here, or keep it where it is and give its link: you choose. Fill in the form, and your browser reads its checksum.')}`
    : `<b>${t('Share the link')}</b>${t('Upload your mod wherever you like and fill in the form. ACR Daily hosts no files: your browser only reads its checksum.')}`}</div>
    <div>${BOARDS.flag}<b>${t('Drive it yourself')}</b>${t('Install it from DOWNLOADS in the app: until it is published, only you see it there. Then drive every stage in it once, start to finish with no resets: 24 stages, 24 clean runs. A car needs one, on any stage.')}</div>
    <div>${BOARDS.stop}<b>${t('We check it')}</b>${t('Once you have driven it all, the admin looks at it. Nobody else sees it before that. A new version goes the same way, and the one that is up stays up until then.')}</div>
    <div>${BOARDS.finish}<b>${t('Into the pool')}</b>${t('Once published, its stages or its car can be picked for community time trials, and by anyone who organizes a rally or a championship. The dailies, the weekly time trial and ranked never use mods.')}</div>
    <div>${BOARDS.end}<b>${t('Drivers install and rate it')}</b>${t('The app installs only the exact file that was approved. If the file at the link changes, it is refused and reported.')}</div>
  </div>

  <h2 id="send">${t('Share your mod')}</h2>
  <div class="need" id="signin" hidden><div><p>${t('Sign in with Steam to share a mod and to rate them.')}</p><span id="steam"></span></div>
    <ul style="padding:22px 24px"><li>${t('The mod as one file, and a link to it that anyone can open')}</li><li>${t('A screenshot from the game')}</li>
      <li>${t('ACR Daily {0} or newer, to drive it: a clean run on every stage, or one in the car', MODS_APP)}</li></ul></div>
  <div class="sh" id="sh" hidden>
  <form class="mdform" id="f" onsubmit="return false" novalidate>
    <p class="note" id="f-edit" hidden></p>
    <fieldset><legend>${t('What it is')}</legend>
      <div class="radio" id="f-kind">
        <label><input type="radio" name="kind" value="track" checked><span>${t('A stage')}</span></label>
        <label><input type="radio" name="kind" value="car"><span>${t('A car')}</span></label></div>
      <div class="hint">${t("Only new stages and new cars: not a mod that changes the game's own.")}</div></fieldset>
    <fieldset><legend>${here ? t('The file') : t('The file and its link')}</legend>
      ${here ? `<div class="radio" id="f-host">
        <label><input type="radio" name="host" value="here" checked><span>${t('ACR Daily hosts it')}</span></label>
        <label><input type="radio" name="host" value="link"><span>${t('I host it myself')}</span></label></div>
      <div class="hint" data-host="here">${t('It is uploaded from this page ({0} GB at most), and everyone installs it in one click, with no link that can stop working. Delete your mod here and the file is deleted at once.', HOST.fileMax / 1e9)}</div>
      <div class="hint" data-host="link">${t('The file stays where you put it, and ACR Daily only has its link. If the link stops working, nobody new can install your mod.')}</div>` : ''}
      <label><span>${t('The file people download')}</span><input type="file" id="f-file" accept=".zip,.7z,.rar,.tcacr">
        <div class="hint" data-host="here">${t('A .zip, .7z or .rar with the mod in it, or a .tcacr stage. Your browser reads its checksum and the stages in it. It is uploaded when you send the form.')}</div>
        <div class="hint" data-host="link">${t('A .zip, .7z or .rar with the mod in it, or a .tcacr stage. It is not uploaded: your browser reads its checksum and the stages in it.')}</div>
        <div id="f-bar" hidden><i></i></div><div id="f-read"></div></label>
      <label><span data-host="link">${t('Download link')}</span><span data-host="here">${t('Its page elsewhere (optional)')}</span><input type="url" id="f-link" maxlength="${MOD.link}" placeholder="https://">
        <div class="hint" data-host="here">${t('Your page for it, if it has one: overtake.gg, Patreon, your own site. It is on its card.')}</div>
        <div class="hint" data-host="link">${t('Where that same file can be downloaded: overtake.gg, Google Drive (shared with "Anyone with the link"), Dropbox, a GitHub release, MEGA, MediaFire, your own site. Where the link leads to the file itself, the app gets it on its own; otherwise it opens your page and picks the download up.')}</div></label>
      <div data-host="link">${tick('f-members', t('Only my supporters can get it (Patreon, Ko-fi...).'))}
      <div class="hint">${t('The link is then the page where they get it, not the file. Its card says so, and organizers see it before they pick it. ACR Daily never gives anyone the file.')}</div></div></fieldset>
    <fieldset><legend>${t('On its card')}</legend>
      <div class="two">
        <label><span>${t('Name')}</span><input type="text" id="f-title" maxlength="${MOD.title[1]}"></label>
        <label><span>${t('Made by')}</span><input type="text" id="f-author" maxlength="${MOD.author[1]}"></label>
        <label><span>${t('Version')}</span><input type="text" id="f-version" maxlength="40" placeholder="1.0"></label>
        <label data-for="track"><span>${t('Location')}</span><input type="text" id="f-location" maxlength="${MOD.location[1]}" placeholder="${t('a country or a region')}"></label>
        <label data-for="track"><span>${t('Surface')}</span><select id="f-surface"><option value="">${t('Pick the surface')}</option>${SURFACES.map((s) => `<option value="${s}">${t(s)}</option>`).join('')}</select></label>
        <label data-for="car"><span>${t('Class')}</span><select id="f-carcls"><option value="">${t('Pick the class')}</option>${classes.map((c) => `<option>${c}</option>`).join('')}</select></label>
        <label><span>${t('Made for game build (optional)')}</span><input type="text" id="f-build" maxlength="12" inputmode="numeric" placeholder="${GAME_BUILD}"></label>
      </div>
      <label><span>${t('Description (optional)')}</span><textarea id="f-desc" maxlength="${MOD.description}" placeholder="${t('What it is, what is special about it, whose work it builds on.')}"></textarea></label>
      <label><span>${t('Preview')}</span><input type="file" id="f-shot" accept="image/png,image/jpeg,image/webp">
        <div class="hint">${t('A screenshot from the game, ideally 16:9. This picture is sent, made smaller in your browser first ({0} MB at most).', mb)}</div></label></fieldset>
    <fieldset data-for="track"><legend>${t('Its stages')}</legend>
      <div class="hint">${t("Each stage's id in the game, and its name. The ids are read from the file when it is a .zip or a .tcacr; for a .7z or .rar, type them in.")}
        ${t('You drive every stage in this list once before the mod goes to the admin.')}</div>
      <div id="f-stages"></div>
      <button class="btn ghost small" type="button" id="f-more">${t('Add a stage')}</button>
      <div class="hint" style="margin-top:14px">${t('Its map is drawn from your runs. For the satellite picture, you put its line on the real road here, once you have driven it.')}</div></fieldset>
    <fieldset data-for="car"><legend>${t('Its run')}</legend>
      <div class="hint">${t('You drive it once, on any stage, before it goes to the admin. That run is what puts it in the pool, in the class you picked.')}</div></fieldset>
    ${tick('f-rights', `<span style="all:unset" data-host="link">${t('I made this mod, or its author lets me share it here.')}</span><span style="all:unset" data-host="here">${t('I made this mod, or its author lets me upload it here. ACR Daily may keep the file and give it to drivers until I delete it.')}</span>`)}
    <div class="row" style="margin-top:16px"><button class="btn" id="f-send" type="submit">${t('Send your mod')}</button>
      <button class="btn ghost" id="f-cancel" type="button" hidden>${t('Cancel')}</button></div>
    <div class="msg" id="f-msg"></div>
  </form>
  <div class="see"><div class="cap">${t('Its card, as drivers will see it')}</div><div id="see"></div></div></div>
  </div>

  <h2 id="claim">${t('Is something here your work?')}</h2>
  <details class="claim"><summary>${t('Ask us to take it down')}</summary>
    <p class="note">${t('If a mod on this page is yours, or has your work in it, and nobody asked you: tell us. You need no account. We look at it and answer by email.')}</p>
    <form class="mdform" id="c" onsubmit="return false" novalidate>
      <label><span>${t('Which mod')}</span><select id="c-mod"><option value="">${t('Pick it, or say which below')}</option></select></label>
      <div class="two"><label><span>${t('Your name')}</span><input type="text" id="c-name" maxlength="${CLAIM.name[1]}" autocomplete="name"></label>
        <label><span>${t('Email')}</span><input type="email" id="c-email" maxlength="254" autocomplete="email"></label></div>
      <label><span>${t('What is yours, and where the original is')}</span><textarea id="c-text" maxlength="${CLAIM.text[1]}"></textarea></label>
      <div class="row" style="margin-top:12px"><button class="btn" id="c-send" type="submit">${t('Send')}</button></div><div class="msg" id="c-msg"></div></form></details>
  ${placeHtml()}
  <div class="zoom" id="zoom" hidden><img id="zoomimg" alt=""></div>`, `
  ${modFileJs()}
  ${earthJs()}
  ${placeJs()}
  var LIST={all:[],shelf:[],kind:'',sort:'top',q:'',mine:[]};
  var FORM={shot:'',file:null,raw:null,edit:null,pick:0,busy:false,ready:false,up:false},HERE=${here ? 'true' : 'false'};
  function remember(k,v){try{localStorage.setItem(k,v)}catch(e){}}
  function recall(k){try{return localStorage.getItem(k)||''}catch(e){return ''}}
  var params=new URLSearchParams(location.search);
  LIST.kind=['track','car'].indexOf(params.get('kind'))>=0?params.get('kind'):'';
  LIST.sort=['top','new','clicks'].indexOf(recall('acr-mod-sort'))>=0?recall('acr-mod-sort'):'top';
  $('sort').value=LIST.sort;

  var KIND={track:${tq('Stage')},car:${tq('Car')}},KINDS=[['',${tq('All')}],['track',${tq('Stages')}],['car',${tq('Cars')}]];
  var VOTES=${tqp('{0} vote', '{0} votes')},DLS=${tqp('{0} download', '{0} downloads')},SURF=${JSON.stringify(Object.fromEntries(SURFACES.map((s) => [s, t(s)]))).replace(/</g, '\\u003c')};
  function size(n){return n>=1e9?(n/1e9).toFixed(1)+' GB':n>=1e6?Math.round(n/1e6)+' MB':Math.max(1,Math.round(n/1e3))+' KB'}
  function votesText(l){var n=!l.votes?${tq('No votes')}:P(VOTES,l.votes,l.votes);return l.votes?l.stars.toFixed(1)+' · '+n:n}
  // (top rated: a single five doesn't beat twenty fours and fives: each mod starts with three votes of 3.5)
  function weight(l){return (l.stars*l.votes+10.5)/(l.votes+3)}
  function sorted(list){var by={top:function(a,b){return weight(b)-weight(a)||b.votes-a.votes||b.published-a.published},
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
        api('/api/mods/'+l.id+'/vote',{stars:n}).then(function(d){l.votes=d.votes;l.stars=d.stars;l.mine=d.mine;box.replaceWith(stars(l,ask));ask()},
          function(e){alert(e.message)})};
      box.appendChild(b)})(n);
    add(box,el('span','s',votesText(l)+(l.mine?' · '+F(${tq('your vote: {0}')},l.mine):'')),el('span','s dl',P(DLS,l.clicks,l.clicks)));return box}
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
    var w=el('textarea');w.maxLength=${MOD.review};w.placeholder=${tq('Whose work it is, and where the original is')};w.setAttribute('aria-label',w.placeholder);w.hidden=true;s.onchange=function(){w.hidden=s.value!=='stolen'};
    ok.onclick=function(){ok.disabled=true;api('/api/mods/'+l.id+'/flag',{reason:s.value,text:s.value==='stolen'?w.value:''}).then(function(){slot.innerHTML='';btn.disabled=true;
      btn.textContent=${tq('Reported, thanks: we will look into it.')}},function(e){ok.disabled=false;alert(e.message)})};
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
    else if(sample)pic.appendChild(el('div','none',${tq('The preview picture goes here')}));
    if(l.kind==='car')tg.appendChild(el('span',null,KIND.car));
    else{var sf=el('span',null,SURF[l.surface]||KIND.track);if(SFC[l.surface])sf.style.setProperty('--sf',SFC[l.surface]);add(tg,sf,total?el('span',null,km(total)):null,many?el('span',null,P(${tqp('{0} stage', '{0} stages')},l.stages.length,l.stages.length)):null)}
    if(l.members){var sup=el('span',null,${tq('Supporters only')});sup.style.cssText='background:#F96854;color:#0A0A0B';tg.appendChild(sup)}
    add(nm,el('h3',null,l.title||${tq('Its name')}),l.location?el('div',null,l.location):null);add(pic,tg,nm);c.appendChild(pic);

    var bd=el('div','bd'),left=el('div'),right=el('div');
    if(l.kind==='car'&&l.car&&l.car.cls){var dr=el('div','door');add(dr,el('span',null,${tq('Class')}),el('b',l.car.cls.length>4?'l':null,l.car.cls));left.appendChild(dr)}
    var show=function(s){left.innerHTML='';if(!s||!s.line)return;var r=roadOf(s,100,100,14,'224,224'),box=el(s.track&&r.img?'a':'div','rd');
      if(s.track&&r.img){box.href='/lab/map?stage='+encodeURIComponent(s.track);box.title=${tq('The stage on satellite imagery')};box.setAttribute('aria-label',box.title+': '+s.name)}
      add(box,r.img,r.svg);left.appendChild(box);if(many)left.appendChild(el('div','rdn',s.name+(s.lengthM?' · '+km(s.lengthM):'')))};
    if(l.kind==='track'&&(l.shot||many))show(at);
    if(!left.firstChild)bd.className='bd solo';else bd.appendChild(left);

    var by=el('div','by'),own=l.link&&(l.shelf||l.hosted),who=el(own?'a':'b',null,l.author||'…');if(own){who.href=l.link;who.target='_blank';who.rel='noopener'}
    add(by,FN(${tq('made by {0}')},who),l.version?' · '+F(${tq('version {0}')},l.version):null);
    if(!sample&&l.by&&l.by.steamId&&l.by.name&&l.by.name!==l.author){var a=el('a',null,l.by.name);a.href='/d/'+encodeURIComponent(l.by.steamId);add(by,' · ',FN(${tq('sent by {0}')},a))}
    var ask=el('div'),rv=el('div'),sl=el('div'),again=function(){if(rv.firstChild)reviews(l,rv)};right.appendChild(by);
    if(!l.shelf&&!sample)right.appendChild(stars(l,function(){words(l,ask,again)}));
    if(l.description){var p=el('p','desc',l.description),more=el('button','lk more',${tq('Show all')});more.type='button';more.hidden=true;
      more.onclick=function(){var o=p.classList.toggle('open');more.textContent=o?${tq('Show less')}:${tq('Show all')}};add(right,p,more)}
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
      d.title=F(${tq('from {0}')},l.hostName||l.host)+' · '+size(l.file.size)+(l.direct?' · '+${tq('The ACR Daily app downloads it and puts it into the game: DOWNLOADS')}:'');
      d.onclick=function(){l.clicks++;c.querySelector('.dl').textContent=P(DLS,l.clicks,l.clicks)};f.appendChild(d)}
    if(l.shelf?place:l.rally){var mk=el('a','btn small ghost',${tq('Make a rally')});mk.href='/rallies/new?'+(l.kind==='car'?'car='+encodeURIComponent(l.title):'rally='+encodeURIComponent(place));f.appendChild(mk)}
    if(l.elsewhere&&l.get){var gt=el('a','btn small',l.elsewhere==='launcher'?${tq('Get ACR Launcher')}:${tq("Its maker's page")});gt.href=l.get;gt.target='_blank';gt.rel='noopener nofollow';f.insertBefore(gt,f.firstChild)}
    if(l.shelf)f.appendChild(el('span','s',l.elsewhere==='launcher'?${tq('Installed with ACR Launcher')}:l.elsewhere?${tq('Not in our DOWNLOADS')}:${tq('In the app: DOWNLOADS')}));
    else{if(l.votes){var rl=el('button','lk',${tq('Reviews')});rl.type='button';rl.onclick=function(){if(rv.firstChild){rv.innerHTML='';return}reviews(l,rv).catch(function(e){alert(e.message)})};f.appendChild(rl)}
      var fl=el('button','lk',${tq('Report')});fl.type='button';fl.title=${tq('Report a problem')};fl.onclick=function(){if(!ME){location.href=signin();return}report(l,sl,fl)};f.appendChild(fl)}
    c.appendChild(f);return c}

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
    // (the drivers' own first, in the order picked; then the ones the app has had all along)
    var list=sorted(LIST.all.filter(fits)).concat(LIST.shelf.filter(fits));
    if(!list.length){box.appendChild(el('div','empty',${tq('Nothing like that here yet.')}));return}
    var g=el('div','mg');list.forEach(function(l){g.appendChild(card(l))});box.appendChild(g);
    paginate(g,'md|'+LIST.kind+'|'+LIST.sort+'|'+q,g,12,clamp)}
  function clamp(){[].forEach.call(document.querySelectorAll('.mg .desc'),function(p){if(p.offsetParent&&!p.classList.contains('open'))p.nextSibling.hidden=p.scrollHeight<=p.clientHeight+1})}
  // /mods#m12: that one in front of the others, whatever is picked at the top
  function open(){var m=/^#m(\\d+)$/.exec(location.hash);if(!m)return;var l=LIST.all.filter(function(x){return x.id===+m[1]})[0];if(!l)return;
    if(LIST.kind&&LIST.kind!==l.kind||LIST.q){LIST.kind=LIST.q='';$('q').value='';tabs();render()}
    var c=$('m'+l.id),g=c&&c.parentNode;if(!c)return;if(!c.offsetParent&&g.pageTo)g.pageTo(c);c.classList.add('hit');c.scrollIntoView({block:'center'})}
  window.addEventListener('hashchange',open);

  $('zoom').onclick=function(){$('zoom').hidden=true};
  document.addEventListener('keydown',function(e){if(e.key==='Escape')$('zoom').hidden=true});
  $('sort').onchange=function(){LIST.sort=this.value;remember('acr-mod-sort',LIST.sort);render()};
  $('q').oninput=function(){LIST.q=this.value;render()};

  // ---- the form
  function kind(){return document.querySelector('input[name=kind]:checked').value}
  function setKind(k){[].forEach.call(document.querySelectorAll('input[name=kind]'),function(x){x.checked=x.value===k});
    [].forEach.call(document.querySelectorAll('[data-for]'),function(x){x.hidden=x.getAttribute('data-for')!==k});see()}
  [].forEach.call(document.querySelectorAll('input[name=kind]'),function(x){x.onchange=function(){setKind(this.value)}});
  // where the file is: kept here, or at a link of theirs (src/modhost.js)
  function hosted(){return HERE&&document.querySelector('input[name=host]:checked').value==='here'}
  function setHost(h){[].forEach.call(document.querySelectorAll('input[name=host]'),function(x){x.checked=x.value===h});
    [].forEach.call(document.querySelectorAll('[data-host]'),function(x){x.hidden=x.getAttribute('data-host')!==h});if(h==='here')$('f-members').checked=false}
  [].forEach.call(document.querySelectorAll('input[name=host]'),function(x){x.onchange=function(){setHost(this.value);see()}});
  function stageRow(s){var r=el('div','sgrow'),i=el('input'),n=el('input'),x=el('button','linkbtn',${tq('remove')});i.type=n.type='text';x.type='button';
    i.placeholder=${tq('id in the game')};n.placeholder=${tq('name')};i.setAttribute('aria-label',i.placeholder);n.setAttribute('aria-label',n.placeholder);
    i.maxLength=60;n.maxLength=${MOD.stageName[1]};i.value=s.stageId||'';n.value=s.name||'';
    x.onclick=function(){r.remove();if(!$('f-stages').firstChild)stageRow({});see()};add(r,i,n,x);$('f-stages').appendChild(r)}
  function stagesNow(){return [].map.call($('f-stages').children,function(r){return{stageId:r.children[0].value.trim(),name:r.children[1].value.trim()}}).filter(function(s){return s.stageId||s.name})}
  function setStages(l){$('f-stages').innerHTML='';(l.length?l:[{}]).forEach(stageRow)}
  $('f-more').onclick=function(){stageRow({})};
  // its card, as it is so far
  function see(){if(!FORM.ready)return;var k=kind(),v=function(i){return $('f-'+i).value.trim()},old=FORM.edit&&FORM.edit.road||[];$('see').innerHTML='';
    $('see').appendChild(card({kind:k,title:v('title'),author:v('author'),version:v('version'),location:k==='track'?v('location'):'',surface:v('surface'),description:v('desc'),members:$('f-members').checked,
      shot:FORM.shot||(FORM.edit&&FORM.edit.shot)||'',car:{cls:v('carcls')},stages:k==='track'?stagesNow().map(function(s,i){return{name:s.name,line:old[i]&&old[i].line,earth:old[i]&&old[i].earth,lengthM:old[i]&&old[i].lengthM}}):[]},true))}
  $('f').addEventListener('input',see);$('f').addEventListener('change',see);
  // a name to start from: AcrXsLn01WestminsterBridgeFullForward -> Westminster Bridge
  function nameOf(id){var s=id.replace(/^AcrXs[A-Z][a-z]\\d\\d/,'').replace(/^x[0-9a-f]{8}/,'').replace(/_/g,' ').replace(/(Full)?Forward$/,'').replace(/(Full)?Reverse$/,' Reverse');
    return s.replace(/([a-z0-9])([A-Z])/g,'$1 $2').replace(/\\s+/g,' ').trim()||id}

  // the file: its checksum and what is in it, read here
  $('f-file').onchange=function(){var file=this.files[0],me=++FORM.pick,out=$('f-read'),bar=$('f-bar');FORM.file=FORM.raw=null;out.innerHTML='';bar.hidden=true;msg('f-msg','');
    if(!file){if(FORM.edit)keepFile();return}
    if(!/\\.(zip|7z|rar|tcacr)$/i.test(file.name)){add(out,el('span','warn',${tq('A .zip, .7z, .rar or .tcacr file.')}));return}
    FORM.busy=true;bar.hidden=false;bar.firstChild.style.width='0';out.textContent=${tq('Reading the file…')};
    var gone=function(){return me!==FORM.pick},inside=lookInside(file);
    fileSha(file,function(x){if(!gone())bar.firstChild.style.width=(x*100).toFixed(1)+'%'},gone).then(function(sha){return inside.then(function(i){
      if(gone())return;FORM.busy=false;bar.hidden=true;FORM.file={name:file.name,size:file.size,sha256:sha};FORM.raw=file;told(i);see()})})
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
  $('f-shot').onchange=function(){var file=this.files[0];FORM.shot='';msg('f-msg','');if(!file)return;
    shrink(file,1600,.85).then(function(d){return d.length*.75>MAX?shrink(file,1280,.7):d}).then(function(d){
      if(d.length*.75>MAX)throw new Error(${tq('That picture is too big even made smaller')});FORM.shot=d;see()},function(e){msg('f-msg',e.message)})};

  // the file sent here, a part at a time; one cut off goes on where it stopped when the same file is sent again
  function putPart(id,i,b,on,tries){return new Promise(function(ok,no){var x=new XMLHttpRequest(),bad=function(code,m){var e=new Error(m);e.code=code;no(e)};x.open('PUT','/api/mods/upload/'+id+'/'+i);
      x.upload.onprogress=function(e){on(e.loaded)};x.onerror=function(){bad(0,${tq('No connection to the site.')})};
      x.onload=function(){if(x.status===200)return ok();var j={};try{j=JSON.parse(x.responseText)}catch(e){}bad(x.status,j.error||${tq('error')}+' '+x.status)};x.send(b)})
    .catch(function(e){if(e.code&&e.code<500||tries>=6)throw e;return new Promise(function(ok){setTimeout(ok,1500*Math.pow(2,tries))}).then(function(){return putPart(id,i,b,on,tries+1)})})}
  function sendFile(body){var file=FORM.raw,bar=$('f-bar'),q={};Object.keys(body).forEach(function(k){if(k!=='shot')q[k]=body[k]});q.mod=FORM.edit?FORM.edit.id:null;
    return api('/api/mods/upload',q).then(function(u){if(u.done)return u.id;var have={};u.have.forEach(function(n){have[n]=1});bar.hidden=false;FORM.up=true;
      function at(n){bar.firstChild.style.width=(100*n/file.size).toFixed(1)+'%';msg('f-msg',F(${tq('Uploading: {0} of {1}. Keep this page open.')},size(n),size(file.size)),true)}
      function next(i){var from=(i-1)*u.part;if(i>u.parts)return api('/api/mods/upload/'+u.id+'/done',{}).then(function(){return u.id});if(have[i])return next(i+1);at(from);
        return putPart(u.id,i,file.slice(from,Math.min(file.size,from+u.part)),function(n){at(from+n)},0).then(function(){return next(i+1)})}
      return next(1)}).then(function(id){FORM.up=false;bar.hidden=true;return id},function(e){FORM.up=false;bar.hidden=true;
        var c=e.code||e.status;if(!c||c>=500)e=new Error(F(${tq('The upload stopped ({0}). Press send again and it goes on where it was.')},e.message));throw e})}
  window.addEventListener('beforeunload',function(e){if(FORM.up){e.preventDefault();e.returnValue=''}});

  function clear(){['title','link','version','location','surface','desc','build','carcls','file','shot'].forEach(function(i){$('f-'+i).value=''});
    if(HERE)setHost('here');FORM.shot='';FORM.file=FORM.raw=null;FORM.edit=null;FORM.pick++;FORM.busy=false;$('f-read').innerHTML='';$('f-bar').hidden=true;$('f-rights').checked=$('f-members').checked=false;
    $('f-edit').hidden=true;$('f-cancel').hidden=true;$('f-send').textContent=${tq('Send your mod')};setStages([]);setKind('track');$('f-author').value=recall('acr-mod-author')||(ME&&ME.name)||''}
  function keepFile(){var e=FORM.edit.edit;FORM.file={name:e.file_name,size:e.file_size,sha256:e.sha256};fileLine()}
  // one of mine changed: the form with what it says now; the file only when it is a new one
  function edit(l){clear();FORM.edit=l;var e=l.edit,c=e.car||{};setKind(e.kind);setStages(e.stages||[]);
    [['title',e.title],['author',e.author],['version',e.version],['link',e.link],['location',e.location],['surface',e.surface],['desc',e.description],['build',e.build],
      ['carcls',c.cls]].forEach(function(x){$('f-'+x[0]).value=x[1]||''});
    if(HERE)setHost(e.upload?'here':'link');$('f-rights').checked=true;$('f-members').checked=e.access==='members';keepFile();see();
    var n=$('f-edit');n.textContent=F(l.status==='published'?${tq('Changing {0}. What is up stays up until the admin has looked at the change. A new file needs a new version number, and you drive it all again.')}:${tq('Changing {0}. With a new file, you drive it all again; then it goes to the admin.')},l.title);n.hidden=false;
    $('f-cancel').hidden=false;$('f-send').textContent=${tq('Send the change')};$('send').scrollIntoView()}
  $('f-cancel').onclick=function(){clear();msg('f-msg','')};
  $('f-send').onclick=function(){var b=this,k=kind(),ed=FORM.edit;
    if(FORM.busy){msg('f-msg',${tq('Your browser is still reading the file: a moment.')});return}
    if(!FORM.file){msg('f-msg',${tq('Pick the file people download.')});return}
    // (kept here already, and still the same one: only its words change)
    var mine0=hosted()&&ed&&!ed.lost&&ed.edit.upload&&ed.edit.sha256===FORM.file.sha256?ed.edit.upload:null;
    if(hosted()&&!mine0&&!FORM.raw){msg('f-msg',${tq('Pick the file once more: this time it is uploaded.')});return}
    if(!FORM.shot&&!ed){msg('f-msg',${tq('Add the preview picture.')});return}
    if(!$('f-rights').checked){msg('f-msg',${tq('Tick that it is yours to share.')});return}
    var body={kind:k,file:FORM.file,rights:true,access:$('f-members').checked?'members':null};
    [['title'],['author'],['version'],['link'],['build'],['desc','description']].forEach(function(x){body[x[1]||x[0]]=$('f-'+x[0]).value});
    if(k==='track'){body.location=$('f-location').value;body.surface=$('f-surface').value;body.stages=stagesNow()}
    if(k==='car')body.car={cls:$('f-carcls').value};
    if(FORM.shot)body.shot=FORM.shot;
    b.disabled=true;msg('f-msg',${tq('Sending…')},true);
    (hosted()&&!mine0?sendFile(body):Promise.resolve(mine0)).then(function(up){body.upload=up;msg('f-msg',${tq('Sending…')},true);return api('/api/mods'+(ed?'/'+ed.id:''),body)}).then(function(j){remember('acr-mod-author',body.author.trim());clear();var d=j.drive;
      msg('f-msg',d.ready?${tq('Received, thanks! It shows here once the admin has published it (you are told in your inbox).')}
        :k==='car'?${tq('Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do one clean run in it, on any stage. Then it goes to the admin.')}
        :P(${tqp('Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do a clean run on its stage. Then it goes to the admin.',
    'Received! Now drive it: install it from DOWNLOADS in the app (only you see it there) and do a clean run on each of its {0} stages. Then it goes to the admin.')},d.left.length,d.left.length),true);mine()},
      function(e){msg('f-msg',e.message)}).then(function(){b.disabled=false})};

  // ---- my own: where each stands; change or take back one
  var SAID={testing:${tq('Now drive it')},pending:${tq('Waiting for the admin')},published:${tq('Published')},rejected:${tq('Not published')},hidden:${tq('Taken off')}};
  // what its sender still has to drive: a tile a stage, with the road of each one that is done
  function toDrive(l){var d=l.drive,b=el('div');if(l.waiting)b.appendChild(el('div','nt',F(${tq('Version {0} is yours to drive now. The one that is up stays up until then.')},l.waiting)));
    if(l.kind==='track'){b.appendChild(el('div','n',P(${tqp('{1} of {0} stage driven', '{1} of {0} stages driven')},d.total,d.done)));
      var g=el('div','tiles');l.road.forEach(function(s){var x=el('div',s.line?'ok':'');if(s.line)x.appendChild(roadOf(s,100,100,14).svg);x.appendChild(el('span',null,s.name));x.title=s.name+(s.lengthM?' · '+km(s.lengthM):'');g.appendChild(x)});b.appendChild(g)}
    b.appendChild(el('div','nt',l.kind==='car'?${tq('Install it from DOWNLOADS in the ACR Daily app, where only you see it, and do one clean run in it on any stage: start to finish, no resets. The app sends it by itself, and then it goes to the admin.')}
      :${tq('Install it from DOWNLOADS in the ACR Daily app, where only you see it, and drive every stage once: start to finish, no resets. The app sends each run by itself, and after the last one it goes to the admin.')}));return b}
  function mine(){return api('/api/mods/mine').then(function(j){var box=$('mine');box.innerHTML='';$('minebox').hidden=!j.mods.length;
    // (what waits for them first)
    j.mods.sort(function(a,b){return (b.status==='testing')-(a.status==='testing')}).forEach(function(l){var it=el('div','my'),hd=el('div','hd'),im=el('img');im.alt='';if(l.shot)im.src=l.shot;
      var d=el('div','grow');add(d,el('div','t',l.title),el('div','s',KIND[l.kind]+' · '+F(${tq('version {0}')},l.version)+' · '+F(${tq('sent {0}')},FDATE(l.created))+(l.status==='published'?' · '+votesText(l)+' · '+P(DLS,l.clicks,l.clicks):'')));
      if(l.waiting&&l.drive.ready)d.appendChild(el('div','nt',F(${tq('Your change (version {0}) is waiting for the admin.')},l.waiting)));
      if(l.note)d.appendChild(el('div','nt',l.note));
      if(l.lost)d.appendChild(el('div','nt',${tq('Its file is not here any more: it was deleted because nobody could get the mod for 30 days. Press change and upload it again.')}));
      add(hd,im,d,el('span','st '+l.status,SAID[l.status]||l.status));it.appendChild(hd);
      if(l.status==='testing'||l.waiting&&!l.drive.ready)it.appendChild(toDrive(l));
      // (where it is on Earth, for the satellite picture: once there is a road to put there, src/modmap.js)
      var ac=el('div','ac'),lines=(l.road||[]).filter(function(s){return s.line}),put=(l.road||[]).filter(function(s){return s.earth}).length;
      if(lines.length){var pb=el('button','btn small ghost',put===lines.length?${tq('Change its place on the map')}:${tq('Put it on the map')});pb.type='button';
        pb.onclick=function(){pb.disabled=true;placeMod(l.id,function(){mine();load()}).catch(function(e){alert(e.message)}).then(function(){pb.disabled=false})};ac.appendChild(pb);
        if(!put)ac.appendChild(el('span','s',${tq('For its satellite picture. Not a real place? Then leave it.')}));
        else if(put<lines.length)ac.appendChild(el('span','s',F(${tq('On the map: {0} of {1}')},put,lines.length)))}
      var ed=el('button','linkbtn',${tq('change')}),del=el('button','linkbtn',${tq('delete')});ed.type=del.type='button';
      ed.onclick=function(){edit(l)};
      del.onclick=function(){if(!confirm(F(${tq('Delete {0}? Its card, its stars and its reviews go, and no new event can use it.')},l.title)+(l.events?'\\n\\n'+P(${tqp('{0} event that is open or coming needs it: a driver who does not have it yet cannot install it any more.',
    '{0} events that are open or coming need it: a driver who does not have it yet cannot install it any more.')},l.events,l.events):'')))return;
        api('/api/mods/'+l.id+'/delete',{}).then(function(){mine();load()},function(e){alert(e.message)})};
      add(ac,ed,del);it.appendChild(ac);box.appendChild(it)})},function(){})}

  function load(){return api('/api/mods').then(function(j){LIST.all=j.mods;LIST.shelf=j.shelf.map(function(x){x.shelf=true;return x});claims();numbers();tabs();render();open()},
    function(e){$('list').innerHTML='';$('list').appendChild(el('div','empty',F(${tq('Could not load the mods: {0}')},e.message)))})}

  // ---- "this is my work": from anyone (src/modhost.js claim)
  function claims(){var s=$('c-mod'),v=s.value;while(s.options.length>1)s.remove(1);LIST.all.slice().sort(function(a,b){return a.title.localeCompare(b.title)}).forEach(function(l){var o=el('option',null,l.title+' · '+l.author);o.value=l.id;s.appendChild(o)});s.value=v}
  $('c-send').onclick=function(){var b=this;b.disabled=true;msg('c-msg',${tq('Sending…')},true);api('/api/mods/claim',{mod:$('c-mod').value,name:$('c-name').value,email:$('c-email').value,text:$('c-text').value}).then(function(){
    $('c').reset();msg('c-msg',${tq('Received. We look at it and answer by email.')},true)},function(e){msg('c-msg',e.message)}).then(function(){b.disabled=false})};

  setStages([]);setKind('track');setHost(HERE?'here':'link');
  account().then(function(me){
    if(!me){$('signin').hidden=false;$('steam').appendChild(steamBtn())}
    else{$('sh').hidden=false;FORM.ready=true;$('f-author').value=recall('acr-mod-author')||me.name||'';see();mine()}
    return load()}).then(function(){if(location.hash==='#send')$('send').scrollIntoView();if(location.hash==='#mine'&&ME)mine().then(function(){$('minebox').scrollIntoView()})});`, env);
}
