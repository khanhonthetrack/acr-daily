// The league pages: /rallies (every championship and rally, create, a private rally's code), /l/:id (a championship:
// join, or ask to join a private one; its staff answer the requests), /l/:id/new and /e/:id/edit (the event builder),
// /e/:id (an event: itinerary and standings; a private rally's asks for its code), /join/:code (a private rally's
// invite). Static shells; the data comes from the API (src/leagues.js), signed in with the website's Steam sign-in
// (/login, a session cookie).

import { coinSvg, FAVICON } from './logo.js';
import { BANNER, COMMUNITY_EVENTS_APP, LIMITS, POINTS_PRESETS, POWER_PRESET } from './leagues.js';
import { TEAM } from './drivers.js';
import { CHAMP_METHODS } from './teamscore.js';
import { SCORING_JS } from './teampages.js';
import { downloadUrl } from './release.js';
import { BONUS_CSS, BONUS_JS } from './bonus.js';
import { TM_JS } from './tmtext.js';
import { I18N_JS, LANG_CSS, langTag, N_, t, tq, tqp, ts } from './i18n.js';
import { HEADER_CSS, siteHeader } from './header.js';
import { EVENT_LIVE_CSS, EVENT_LIVE_JS } from './eventlive.js';
import { escMeta, metaTags } from './pagemeta.js';
import { PAGER_CSS, PAGER_JS } from './pager.js';
import { STARS_CSS, STARS_JS } from './stars.js';
import { STEPS_CSS, STEPS_JS } from './steps.js';
import { SURE_CSS, sureJs } from './sure.js';

const CSS = `
:root{--bg:#0A0A0B;--panel:#111113;--line:#1F1F23;--line2:#2B2B31;--fg:#F4F4F5;--fg2:#A1A1AA;--fg3:#85858E;--acc:#E30613;--acct:#FF4655;--bad:#FF453A;--slow:#FF9F0A;--good:#30D158;--steam:#171A21}
*{box-sizing:border-box;margin:0}
html{background:var(--bg)}
body{color:var(--fg);font:15px/1.5 Barlow,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:1200px;margin:0 auto;padding:0 24px 64px}
/* Rallies (0033): a championship (a league) in the leagues' blue, a rally (one event, anyone's) in pink */
.k-champ{--k:#5BA8FF}.k-rally{--k:#FF7AC6}.k-off{--k:var(--acc)}
/* a list as a server browser (the rallies, the championships, the cups): a row a line, no banners, no descriptions,
   each kind's colour down its left; a column sorts when its heading is pressed (they were cards, a banner and a
   description each: messy). A narrower screen leaves out the .mid columns; a tablet or a phone has no headings, each row
   its name and a line of what it is under it, each count with its words (.sbw, not .sbv: "12 drivers") */
.sb{margin-top:6px;border-top:1px solid var(--line2)}.sbgap{margin-top:18px}
.sbh,.sbr{display:flex;align-items:stretch;border-left:3px solid var(--k,transparent)}
.sbh{border-bottom:1px solid var(--line2);border-left-color:transparent}
.sbh .g,.sbl{flex:1;min-width:0;display:grid;grid-template-columns:var(--cols);gap:0 16px;align-items:center;padding:0 12px 0 13px}
.sbh .sbc{background:none;border:0;padding:0;min-height:38px;text-align:left;color:var(--fg3);font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;cursor:pointer}
.sbh .sbc:hover,.sbh .sbc[aria-sort]{color:var(--fg)}
.sbh .sbc[aria-sort=ascending]:after{content:' \\25B2';font-size:8px;vertical-align:1px}.sbh .sbc[aria-sort=descending]:after{content:' \\25BC';font-size:8px;vertical-align:1px}
.sbr{border-bottom:1px solid var(--line)}
.sbr:hover{background:var(--panel)}
.sbl{text-decoration:none;min-height:48px;padding-top:8px;padding-bottom:8px}
.sbc{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px;color:var(--fg2)}
.sbc.sb-num,.sbc.sb-st{text-align:right;font-variant-numeric:tabular-nums}
.sbh .sbc.sb-num,.sbh .sbc.sb-st{text-align:right}
.sbl .sbc.sb-nm{display:flex;align-items:center;gap:8px;color:var(--fg);font:600 16px/1.25 Barlow,sans-serif}
.sbl .sb-nm .sbt{min-width:0;overflow:hidden;text-overflow:ellipsis}.sbc.sb-nm .badge{flex:none}
.sbr:hover .sbc.sb-nm .sbt{color:var(--acct)}
.sbc .sbw{display:none}
.sbx{flex:none;width:var(--act,0);display:flex;align-items:center;justify-content:flex-end;padding-right:12px}
.sbhide{background:none;border:0;color:var(--fg3);font:18px/1 sans-serif;cursor:pointer;padding:4px 6px}
.sbhide:hover{color:var(--fg)}
.sbshow{margin-top:8px}
@media (max-width:1080px){.sbh .g,.sbl{grid-template-columns:var(--colsm)}.sb .sb-mid{display:none}}
@media (max-width:860px){.sbh{display:none}
  .sbl{display:block;padding:10px 10px 10px 12px;font-size:13px;line-height:1.6}
  .sbc{display:inline;white-space:normal;overflow:visible;font-size:13px;text-align:left!important}
  .sbc:empty{display:none!important}
  .sbl .sbc.sb-nm{display:flex;flex-wrap:wrap;gap:4px 8px;margin-bottom:3px}.sbl .sbc.sb-nm .sbt{overflow:visible;overflow-wrap:anywhere}
  .sbc.sb-nm~.sbc:before{content:'\\00B7';margin:0 6px;color:var(--fg3)}.sbc.sb-nm+.sbc:before{content:none}
  .sbc .sbv{display:none}.sbc .sbw{display:inline}
  .sbx{width:auto;padding-left:6px}}
.kindtag{font:700 11px/1 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;margin-bottom:5px}
.kindtag.champ{color:#5BA8FF}.kindtag.rally{color:#FF7AC6}.legend{display:flex;gap:18px;margin-top:16px}
.badge.org{border-color:#5BA8FF;color:#5BA8FF}.badge.tw{border-color:#BF94FF;color:#BF94FF}.legend .kindtag{margin:0}.legend .kindtag:before{content:'';display:inline-block;width:10px;height:10px;margin-right:7px;background:currentColor;vertical-align:-1px}
/* a count of unread messages (the inbox's threads) */
.unread{display:inline-block;min-width:17px;margin-left:6px;padding:2px 4px;background:var(--acc);color:#fff;font:700 11px/1 Barlow,sans-serif;letter-spacing:0;text-align:center;vertical-align:1px}
.unread[hidden]{display:none}
.linkbtn{background:none;border:0;color:var(--fg3);font:inherit;cursor:pointer;padding:0;text-decoration:underline}
.linkbtn:hover{color:var(--fg)}
.steam{display:inline-flex;align-items:center;gap:8px;background:var(--steam);color:#fff;border:1px solid #2A475E;padding:8px 14px;font:600 13px/1 Barlow,sans-serif;text-decoration:none;white-space:nowrap}
.steam:hover{background:#2A475E}
.top{margin-top:28px;padding-top:20px;border-top:2px solid var(--fg)}
.kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;color:var(--acct,#FF4655);text-transform:uppercase}
.kick a{text-decoration:none}
.kick a:hover{text-decoration:underline}
h1{font:700 clamp(36px,6vw,64px)/.95 'Barlow Condensed',sans-serif;text-transform:uppercase;margin-top:12px;overflow-wrap:anywhere}
h2{font:700 24px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em;margin:36px 0 14px}
h3{font:600 15px/1.2 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.1em;color:var(--fg2);margin:18px 0 8px}
.note{color:var(--fg2);font-size:14px;margin:12px 0 0;max-width:760px}
.about{color:var(--fg);margin-top:14px;max-width:760px;white-space:pre-line}
.about a{color:var(--fg);text-decoration:underline;overflow-wrap:anywhere}
.muted{color:var(--fg3)}
.k{font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg3)}
.facts{display:flex;flex-wrap:wrap;gap:10px 28px;margin-top:18px}
.facts div{min-width:120px}
.facts b{display:block;font:600 18px/1.2 'Barlow Condensed',sans-serif;margin-top:5px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px}
.chip{border:1px solid var(--line2);padding:4px 9px;font:600 12px/1 Barlow,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:var(--fg2)}
.badge{display:inline-block;padding:3px 7px;font:700 11px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase;border:1px solid var(--line2);color:var(--fg2);vertical-align:2px}
.badge.open{background:var(--acc);border-color:var(--acc);color:#fff}
.badge.upcoming{border-color:var(--fg2);color:var(--fg)}
.badge.private{border-color:var(--slow);color:var(--slow)}.badge.private svg{vertical-align:-1px}
.badge.ask{border-color:#5BA8FF;color:#5BA8FF}
.badge.official{background:var(--acc);border-color:var(--acc);color:#fff}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
.card{background:var(--panel);border:1px solid var(--line);padding:18px}
.card h3{margin-top:0}
.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.item{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:13px 0;border-bottom:1px solid var(--line);text-decoration:none}
.item:hover .t{color:var(--acct,#FF4655)}
.item .t{font:700 20px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase}
.item .s{color:var(--fg2);font-size:13px;margin-top:4px}
.item .r{text-align:right;color:var(--fg2);font-size:13px;white-space:nowrap}
.empty{color:var(--fg3);padding:16px 0;border-bottom:1px solid var(--line)}
label{display:block;margin:12px 0 0}
label>span{display:block;font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg3);margin-bottom:6px}
input[type=text],input[type=email],input[type=number],input[type=time],input[type=datetime-local],select,textarea{width:100%;background:#0E0E10;border:1px solid var(--line2);color:var(--fg);font:15px/1.3 Barlow,sans-serif;padding:9px 10px;border-radius:0;color-scheme:dark}
textarea{min-height:76px;resize:vertical}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--fg2)}
.radio{display:flex;gap:6px;flex-wrap:wrap}
.radio label{margin:0}
.radio input{position:absolute;opacity:0}
.radio span{display:block;border:1px solid var(--line2);padding:8px 12px;font:600 13px/1 Barlow,sans-serif;color:var(--fg2);cursor:pointer;margin:0;letter-spacing:.02em;text-transform:none}
.radio input:checked+span{border-color:var(--acc);color:var(--fg);background:#1A0B0C}
.btn{display:inline-block;background:var(--acc);color:#fff;border:1px solid var(--acc);padding:10px 18px;font:700 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;cursor:pointer;text-decoration:none;white-space:nowrap}
.btn:hover{filter:brightness(1.12)}
.btn.ghost{background:none;color:var(--fg);border-color:var(--line2)}
.btn.ghost:hover{border-color:var(--fg2)}
.btn.small{padding:6px 10px;font-size:12px}
.btn.twitch{background:#9146FF;border-color:#9146FF;color:#fff}
.btn.danger{background:none;color:var(--bad);border-color:#5a1f1c}
.btn:disabled{opacity:.45;cursor:default;filter:none}
.cr{white-space:nowrap}
.coin{display:inline-block;width:.95em;height:.95em;margin-left:.22em;vertical-align:-.12em}
.msg{margin-top:10px;font-size:14px;min-height:1px}
.msg.bad{color:var(--bad)}
.msg.good{color:var(--good)}
.code{font:700 26px/1 'Barlow Condensed',sans-serif;letter-spacing:.14em}
.tablewrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
.tablewrap.more{box-shadow:inset -22px 0 18px -16px rgba(255,255,255,.22)}.tablewrap.less.more{box-shadow:inset -22px 0 18px -16px rgba(255,255,255,.22),inset 22px 0 18px -16px rgba(255,255,255,.12)}
.tablewrap.less:not(.more){box-shadow:inset 22px 0 18px -16px rgba(255,255,255,.12)}
.hbar{position:sticky;bottom:0;z-index:3;height:22px;padding:6px 0;background:var(--bg);border-top:1px solid var(--line2);cursor:pointer;touch-action:none;user-select:none}
.hbar[hidden]{display:none}.hbar .htrack{margin-right:72px}.hbar .hthumb{height:10px;border-radius:5px;background:var(--fg3);min-width:40px}.hbar:hover .hthumb,.hbar.drag .hthumb{background:var(--fg2)}
.swipe{font:600 11px/1 Barlow,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--fg2);margin:4px 0 8px}.swipe[hidden]{display:none}
table.phone th:first-child,table.phone td.pos{position:sticky;left:0;z-index:1;background:var(--bg);min-width:34px;width:34px;padding-right:6px}
table.phone th:nth-child(2),table.phone td.drv{position:sticky;left:34px;z-index:1;background:var(--bg);max-width:42vw;overflow:hidden;text-overflow:ellipsis}
table.phone tr.me td.pos,table.phone tr.me td.drv{background:#2A0A0E}
table.phone td.tot small.why{max-width:none;min-width:8.5em}
table.wide .stk{position:sticky;z-index:1;background:var(--bg)}table.wide tr.me .stk{background:#2A0A0E}
table.wide .stk.last{box-shadow:inset -1px 0 0 var(--line2)}
table.wide .tg{padding-left:28px;padding-right:4px}table.wide .tg.gp{padding-right:28px;box-shadow:inset -1px 0 0 var(--line)}
table{border-collapse:collapse;width:100%;font-feature-settings:'tnum'}
th{font:600 11px/1 Barlow,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--fg3);padding:8px 10px 10px 0;text-align:left;white-space:nowrap;border-bottom:1px solid var(--line2)}
th.r,td.r{text-align:right}
td{padding:10px 10px 10px 0;border-bottom:1px solid var(--line);white-space:nowrap;vertical-align:middle}
td.pos{width:40px;font:600 18px/1 'Barlow Condensed',sans-serif;color:var(--fg2)}
tr.p1 td.pos{color:var(--acct,#FF4655)}
td.drv{font-weight:500}
td.drv a.dname{text-decoration:none}td.drv a.dname:hover{text-decoration:underline}
.cmt{white-space:normal;font:italic 400 12.5px/1.35 Barlow,sans-serif;color:var(--fg2);margin-top:3px;max-width:520px;overflow-wrap:anywhere}   /* a driver's comment on the run (src/comments.js) */
.cmt .only{font-style:normal;color:var(--fg3)}   /* my own, before the week is over: only I see it */
td.tot{font:700 19px/1 'Barlow Condensed',sans-serif}
td.t{font:600 15px/1 'Barlow Condensed',sans-serif}
td.t small{display:block;font:500 11px/1.2 Barlow,sans-serif;color:var(--fg3);margin-top:3px}
td.t small.pen{color:var(--slow)}
td.muted small{display:block;font:500 11px/1.2 Barlow,sans-serif;color:var(--fg3);margin-top:3px}
td.tot small.why{display:block;font:500 11px/1.25 Barlow,sans-serif;color:var(--fg3);margin-top:3px;white-space:normal;max-width:200px;margin-left:auto}
td.t.w{color:var(--acct,#FF4655)}
.dnf{color:var(--bad);font:600 13px/1 Barlow,sans-serif;letter-spacing:.04em}
.run{color:var(--slow);font:600 13px/1 Barlow,sans-serif}
tr.me td.drv{color:var(--acct,#FF4655)}tr.me td{background:rgba(227,6,19,.12)}   /* my row, signed in (as the dailies' sheets) */
.flagimg{width:18px;height:12px;margin-right:8px;vertical-align:-1px;object-fit:cover;box-shadow:0 0 0 1px rgba(255,255,255,.12)}
.teamtag{font:700 1.02em/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;margin-right:6px;white-space:nowrap}
.itin td{white-space:normal}
.itin tr.day td{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--fg);padding-top:20px}
.itin tr.sp td{color:var(--fg3);font-size:13px}
.steps{counter-reset:s;margin-top:10px;padding:0;list-style:none}
.steps li{counter-increment:s;padding:6px 0 6px 30px;position:relative;color:var(--fg2)}
.steps li:before{content:counter(s);position:absolute;left:0;top:6px;width:20px;height:20px;border:1px solid var(--line2);text-align:center;font:600 12px/18px Barlow,sans-serif;color:var(--fg)}
.steps b{color:var(--fg);font-weight:600}
.builder .day{border:1px solid var(--line);background:var(--panel);padding:14px 14px 10px;margin-top:12px}
.builder .dayhead{display:flex;justify-content:space-between;align-items:center}
.builder .dayhead b{font:700 18px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.06em}
.builder .sprow{color:var(--fg3);font-size:13px;padding:10px 0 6px;border-bottom:1px solid var(--line)}
.builder .st{display:grid;grid-template-columns:44px minmax(150px,2.2fr) 92px minmax(90px,1fr) minmax(90px,1fr) 116px 92px;gap:8px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line)}
.builder .st .no{font:700 16px/1 'Barlow Condensed',sans-serif;color:var(--fg2)}
.builder .st .sp{font-size:12px;color:var(--fg2);display:flex;align-items:center;gap:5px;margin:0;line-height:1.2}
.builder .st .tools{display:flex;gap:4px}
.builder .st .stc{display:flex;flex-direction:column;gap:6px;min-width:0}
.builder .st .tools button{background:none;border:1px solid var(--line2);color:var(--fg2);width:28px;height:28px;cursor:pointer}
.builder .st .tools button:hover{color:var(--fg);border-color:var(--fg2)}
.builder .between{font-size:12px;color:var(--fg3);padding:4px 0 0 52px}
.imp{border:1px solid var(--line2);background:var(--panel);margin:18px 0 6px}
.imp>summary{cursor:pointer;padding:14px 16px;font:700 16px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;text-transform:uppercase;list-style:none}
.imp>summary::-webkit-details-marker{display:none}
.imp>summary:before{content:'+';display:inline-block;width:18px;color:var(--acct)}
.imp[open]>summary:before{content:'\\2013'}
.imp .impbody{padding:0 16px 16px}
.imp .dl{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.imp .drop{display:block;border:1px dashed var(--line2);padding:20px 14px;text-align:center;color:var(--fg2);cursor:pointer;margin-top:4px}
.imp .drop:hover,.imp .drop.over{border-color:var(--acct);color:var(--fg)}
.imp .drop input{display:none}
.imp table{margin-top:10px}.imp td{white-space:normal;vertical-align:top;line-height:1.35}
.imp td.rw{width:54px;font:700 17px/1.2 'Barlow Condensed',sans-serif;color:var(--fg2)}
.imp td.cl{width:120px;color:var(--fg2)}
.imp td small{display:block;color:var(--fg3);margin-top:3px}
.imp .imphead{font:700 16px/1.3 Barlow,sans-serif;margin:18px 0 4px}.imp .imphead.bad{color:var(--bad)}.imp .imphead.good{color:var(--good)}
.imp .warns{margin:10px 0 0;padding-left:18px;color:var(--slow);font-size:13px}
.sheetdl{display:inline-flex;gap:8px;flex-wrap:wrap;vertical-align:middle}
.imp .acts{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:14px}
.twocol{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
.tcg label>small{display:block;margin-top:6px;color:var(--fg3);font-size:13px}
.sum{margin-top:14px;color:var(--fg2)}
.danger-zone{margin-top:40px;padding-top:16px;border-top:1px solid var(--line)}
.banner{display:block;width:100%;aspect-ratio:3/1;object-fit:cover;margin-top:24px;background:var(--panel);border:1px solid var(--line)}
.banner[hidden]{display:none}
.banner:not([hidden])+.top{margin-top:0;border-top:0}
.item .grow{flex:1;min-width:0}
.bannerset{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap;margin-top:6px}
.bannerset .prev{width:300px;max-width:100%;aspect-ratio:3/1;object-fit:cover;border:1px solid var(--line2);background:#0E0E10}
.bannerset .none{width:300px;max-width:100%;aspect-ratio:3/1;border:1px dashed var(--line2);display:flex;align-items:center;justify-content:center;color:var(--fg3);font-size:13px}
.filebtn{position:relative;overflow:hidden}
.filebtn input{position:absolute;inset:0;opacity:0;cursor:pointer}
.tabs{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px}
.tab{background:none;border:1px solid var(--line2);color:var(--fg2);padding:7px 12px;font:600 13px/1 Barlow,sans-serif;cursor:pointer}
.tab:hover{color:var(--fg);border-color:var(--fg2)}
.tab.on{border-color:var(--acc);color:var(--fg);background:#1A0B0C}
/* a team's colour (league teams), drivers ticked (nominations) */
.colors{display:flex;gap:6px;flex-wrap:wrap}
.colors label{margin:0;position:relative}
.colors input{position:absolute;opacity:0}
.colors span{display:block;width:30px;height:30px;border:2px solid var(--line2);cursor:pointer;margin:0}
.colors input:checked+span{border-color:var(--fg)}
.ticks{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:8px}
.ticks label{display:flex;gap:6px;align-items:center;margin:0;text-transform:none;letter-spacing:0;font:500 14px Barlow,sans-serif;color:var(--fg)}
.ticks input{width:auto}
/* the standings within a class or a division (Overall, Rally4, PRO...) */
.tabs.sub{margin:10px 0 8px}.tabs.sub .tab{padding:5px 10px;font-size:12px}
.builder .classes{margin-top:8px}
.builder .classes label{display:flex;align-items:center;gap:8px;margin:6px 0 0;font-size:14px;color:var(--fg2)}
.builder .classes b{color:var(--fg);font-weight:600}
select.div{width:auto;padding:5px 8px;font-size:13px}
td.dropped{color:var(--fg3);text-decoration:line-through}
td small.ps{display:block;font:500 11px/1.2 Barlow,sans-serif;color:var(--good);margin-top:3px}
td.t small.st{color:var(--bad)}
td.t small.st.back{color:var(--good)}
.badge.admin{border-color:var(--fg2);color:var(--fg)}
.badge.owner{background:var(--acc);border-color:var(--acc);color:#fff}
.badge.season{border-color:var(--line2);color:var(--fg2)}
.decision{display:flex;justify-content:space-between;gap:14px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line)}
.decision b{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.06em;margin-right:8px}
.decision .bad{color:var(--bad)}
.decision .good{color:var(--good)}
.stewform{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;margin-top:16px}
.stewform label{flex:1 1 150px;margin:0}.stewform label:has([maxlength="200"]){flex:3 1 260px}
.stewform input,.stewform select{height:42px}.stewform .row{margin:0}
.stewform .btn.small,.stewacts .btn.small{height:42px;padding:0 16px;font-size:13px;line-height:40px}
.stewtwo{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:0 28px}.stewtwo label{flex:1 1 110px}
.stewacts{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.actions{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
@media (max-width:760px){.stewtwo{grid-template-columns:minmax(0,1fr)}.stewacts .btn{flex:1 1 40%;text-align:center}}
/* a list's rows on a phone: the name across the width, what it is under it, the drivers and the time left on their own
   line (the name had a third of a 360 px screen, one to four words a line, and the page went sideways: a UI review) */
@media (max-width:560px){.item{flex-wrap:wrap;align-items:flex-start;gap:8px 12px}
  .item .grow{flex:1 1 180px;min-width:0}.item .t{overflow-wrap:anywhere}
  .item .s{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
  .item .r{flex:1 1 100%;display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;text-align:left;white-space:normal}
  .item .r br{display:none}
  }
/* a finger's room on a touch screen: 44 px at least (WCAG's target size) */
@media (pointer:coarse){.tab,.btn.small,.linkbtn,.radio span{min-height:44px;display:inline-flex;align-items:center}.tabs.sub .tab{padding:5px 12px}}
@media (max-width:760px){.wrap{padding:0 16px 48px}.twocol{grid-template-columns:1fr}
  .builder .st{grid-template-columns:34px 1fr 108px;}.builder .st .w{grid-column:2/4}.builder .st .sp{grid-column:2/3}.builder .st .tools{grid-column:3/4;justify-content:flex-end}}
${PAGER_CSS}
${STARS_CSS}
`;

// helpers every page's script uses: $, el, api (JSON, the session cookie), times, sign-in state in the header
// the pages' own helpers, in the language the page is made in (src/i18n.js); a long list 30 at a time (src/pager.js)
const JS = () => `
${I18N_JS()}
${PAGER_JS()}
${STARS_JS()}
${sureJs(tq('Press again to confirm.'))}
function $(id){return document.getElementById(id)}
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function add(p){for(var i=1;i<arguments.length;i++){var c=arguments[i];if(c==null)continue;if(Array.isArray(c)){add.apply(null,[p].concat(c));continue}p.appendChild(typeof c==='string'?document.createTextNode(c):c)}return p}
function api(path,body){var o={credentials:'same-origin',cache:'no-store',headers:{}};
  if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body)}
  return fetch(path,o).then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok){var e=new Error(j.error||('error '+r.status));e.status=r.status;e.body=j;throw e}return j})})}
function signin(){return '/login?next='+encodeURIComponent(location.pathname+location.search)}
function steamBtn(text){var a=el('a','steam',text||${tq('Sign in with Steam')});a.href=signin();return a}
function ms(t){if(t==null)return '';var s=Math.floor(t/1000),m=Math.floor(s/60);return m+':'+String(s%60).padStart(2,'0')+'.'+String(t%1000).padStart(3,'0')}
function gap(t){return t?'+'+(t<60000?(t/1000).toFixed(3):ms(t)):''}
function pen(t){return t?'+'+Math.round(t/1000)+' s':''}
function secs(t){var a=Math.abs(t)/1000;return (t<0?'−':'+')+(a%1?a.toFixed(1):a)+' s'}
function when(t){return FDATETIME(t)}
function left(t){var d=t-Date.now();if(d<=0)return '';var h=Math.floor(d/3600000),m=Math.floor(d%3600000/60000);
  return h>=48?P(${tqp('{0} day', '{0} days')},Math.floor(h/24)):h>=1?F(${tq('{0} h {1} min')},h,m):F(${tq('{0} min')},m)}
function km(m){return m==null?${tq('hidden')}:(m/1000).toFixed(1)+' km'}
// links to download events as a sheet (src/eventsheet.js): base = '/api/events/<id>/sheet' or '/api/leagues/<id>/sheet'; the dates in the visitor's time zone
function sheetLinks(base,cls){var tz='';try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}var q=tz?'tz='+encodeURIComponent(tz):'',w=el('span','sheetdl');
  [[${tq('Excel')},'.xlsx?'+q,''],[${tq('CSV')},'.csv?'+q,' ghost'],[${tq('CSV with semicolons')},'.csv?sep=;&'+q,' ghost']].forEach(function(x){
    var a=el('a','btn small'+x[2]+(cls||''),x[0]);a.href=base+x[1];a.setAttribute('download','');w.appendChild(a);w.appendChild(document.createTextNode(' '))});return w}
// a hidden event (src/hidden.js): what it keeps until it ends -> "Stage names, weather and times are hidden until it ends." or ''
var HIDDEN_NOTE=${JSON.stringify({ s: t('Stage names are hidden until it ends.'), w: t('The weather is hidden until it ends.'),
    t: t('The times are hidden until it ends.'), sw: t('Stage names and weather are hidden until it ends.'),
    st: t('Stage names and times are hidden until it ends.'), wt: t('Weather and times are hidden until it ends.'),
    swt: t('Stage names, weather and times are hidden until it ends.') }).replace(/</g, '\\u003c')};
function hiddenNote(h){if(!h)return '';var k=(h.stages?'s':'')+(h.weather?'w':'')+(h.times?'t':'');return k?HIDDEN_NOTE[k]:''}
function hid(v){return v==null?${tq('Hidden')}:v}
// how a season scores, in words (src/leagues.js describeSeason, in the page's language)
function seasonAbout(s){if(!s||!s.points)return (s&&s.about)||'';var t=s.points.table,o=F(${tq('{0} points for P1–P{1}')},t.join('-'),t.length);
  if(s.points.finisher)o+=F(${tq(', then {0} for every finisher')},s.points.finisher);
  if(s.power&&s.power.length)o+=F(${tq("; Power Stage (each event's last stage): {0} bonus points")},s.power.join('-'));
  if(s.drop)o+=P(${tqp("; each driver's worst round is dropped", "; each driver's {0} worst rounds are dropped")},s.drop);
  if(s.drop&&s.power&&s.power.length)o+=${tq(', Power Stage points included')};
  return o+(s.points.retired===false?${tq('. A DNF or DSQ scores nothing.')}:${tq('. A DSQ scores nothing. A DNF scores nothing, unless an event\'s retirement rule keeps it in the results: then it scores for its place.')})+(s.classLock?' '+${tq('Drivers keep the class of their first round for the whole season.')}:'')+(hasLimits(s)?' '+F(${tq('For drivers with a daily rating of {0} when they start their first round.')},ratingRange(s)):'')}
// a season's rating limits (src/classlock.js): "1400 to 1600", "1400 or higher", "1600 or lower"
function hasLimits(s){return !!s&&(s.ratingMin!=null||s.ratingMax!=null)}
function ratingRange(s){return s.ratingMin==null?F(${tq('{0} or lower')},s.ratingMax):s.ratingMax==null?F(${tq('{0} or higher')},s.ratingMin):F(${tq('{0} to {1}')},s.ratingMin,s.ratingMax)}
var COIN=${JSON.stringify(coinSvg())};   // an amount of credits (the credits pages): the coin by it
${BONUS_JS()}function cr(n,cls){var s=el('span','cr'+(cls?' '+cls:''),String(n));s.insertAdjacentHTML('beforeend',COIN);return s}
function flag(p,c){var i=el('img','flagimg');i.src=c?'https://flagcdn.com/w40/'+c+'.png':'/brand/no-flag.png';i.alt=c?c.toUpperCase():'?';p.appendChild(i)}
${TM_JS}
// a driver's team tag before their name: x.team {tag, color, tagFmt} (src/drivers.js), or x.look.tag {text, color, fmt}
function teamTag(p,x){var t=x&&(x.team||(x.look&&x.look.tag));if(t&&(t.tag||t.text))tmInto(p,t.tagFmt||t.fmt,t.tag||t.text,t.color,'teamtag');return p}
// a phone's width (the standings' columns: the totals first) and a table wider than its place: a shade on the side that
// has more and a line saying it scrolls, until it is scrolled (scrollHint(wrap))
var NARROW=window.matchMedia?matchMedia('(max-width:760px)'):{matches:false};
function scrollHint(w,text){if(!w)return;var hint=w.previousElementSibling;   // (a few back: the All / My team bar may sit between: stars.js whoBar)
  for(var i=0;hint&&i<3&&!hint.classList.contains('swipe');i++)hint=hint.previousElementSibling;
  if(hint&&!hint.classList.contains('swipe'))hint=null;
  if(!hint){hint=el('div','swipe',(text||${tq('Swipe the table sideways for each stage')})+'  →');w.parentNode.insertBefore(hint,w)}
  // the swipe bar: our own, under the table and stuck to the bottom of the screen while the table is on it (its own
  // scrollbar was at the table's end, off the screen on a long table; a phone hides it anyway). Drag it, or tap where
  // to go; its track ends short of the corner's coffee button. (a player, 5 Dec 2026: "This swipe bar should always be visible on the bottom of the shown page")
  var bar=w._bar,th;
  if(!bar){bar=el('div','hbar');bar.setAttribute('aria-hidden','true');var track=el('div','htrack');th=el('div','hthumb');track.appendChild(th);bar.appendChild(track);w.parentNode.insertBefore(bar,w.nextSibling);w._bar=bar;
    bar.addEventListener('pointerdown',function(ev){ev.preventDefault();var r=track.getBoundingClientRect(),tw=th.offsetWidth,tr=th.getBoundingClientRect();
      var grab=ev.clientX>=tr.left&&ev.clientX<=tr.right?ev.clientX-tr.left:tw/2;
      function mv(e){var maxX=r.width-tw,x=e.clientX-r.left-grab;w.scrollLeft=(maxX>0?Math.max(0,Math.min(1,x/maxX)):0)*(w.scrollWidth-w.clientWidth)}
      function up(){bar.classList.remove('drag');bar.removeEventListener('pointermove',mv);bar.removeEventListener('pointerup',up);bar.removeEventListener('pointercancel',up)}
      try{bar.setPointerCapture(ev.pointerId)}catch(x){}bar.classList.add('drag');mv(ev);
      bar.addEventListener('pointermove',mv);bar.addEventListener('pointerup',up);bar.addEventListener('pointercancel',up)})}
  th=bar.firstChild.firstChild;
  function mark(){var more=w.scrollWidth>w.clientWidth+2;w.classList.toggle('more',more&&w.scrollLeft+w.clientWidth<w.scrollWidth-2);w.classList.toggle('less',w.scrollLeft>2);hint.hidden=!more||w.scrollLeft>2;
    bar.hidden=!more;if(more){var bw=bar.firstChild.clientWidth,tw=Math.max(40,bw*w.clientWidth/w.scrollWidth);th.style.width=tw+'px';
      th.style.transform='translateX('+((bw-tw)*w.scrollLeft/Math.max(1,w.scrollWidth-w.clientWidth))+'px)'}}
  if(!w._hinted){w._hinted=true;w.addEventListener('scroll',mark,{passive:true});window.addEventListener('resize',mark)}mark()}
// a driver's name, to their driver page (as on every other board: the standings had it as plain words, a UI review)
function driverName(p,x){var a=el(x.steamId?'a':'span','dname',x.name||${tq('a driver')});if(x.steamId){a.href='/d/'+x.steamId;a.title=${tq('Driver page')}}p.appendChild(a);return p}
function msg(id,text,good){var m=$(id);if(m){m.textContent=text||'';m.className='msg'+(text?(good?' good':' bad'):'')}}
function showBanner(img,url){if(url){img.src=url;img.hidden=false}else{img.removeAttribute('src');img.hidden=true}}
// a description's text with its http(s) addresses as links (regulations, a Discord: #113, 11 Dec 2026). Text nodes and
// <a> elements only, never HTML: nothing written in it can become markup. A sentence's last . , ; : ! ? ) stays text.
function aboutText(node,s){node.textContent='';s=String(s||'');var re=/https?:\\/\\/[^\\s<>]+/g,at=0,m;
  while((m=re.exec(s))){var u=m[0].replace(/[.,;:!?)\\]]+$/,'');if(!u.length)continue;
    if(m.index>at)node.appendChild(document.createTextNode(s.slice(at,m.index)));
    var a=document.createElement('a');a.href=u;a.textContent=u;a.target='_blank';a.rel='nofollow noopener noreferrer';node.appendChild(a);
    at=m.index+u.length;re.lastIndex=at}
  if(at<s.length)node.appendChild(document.createTextNode(s.slice(at)));return node}
function officialBadge(){var b=el('span','badge official',${tq('official')});b.title=${tq('Run by ACR Daily')};return b}
// a private championship (drivers ask to join) or rally (its code lets a driver in): a lock, its word beside it (0043)
var LOCK='<svg viewBox="0 0 12 14" width="9" height="11" aria-hidden="true"><path d="M3 6.5V4.2a3 3 0 0 1 6 0v2.3" fill="none" stroke="currentColor" stroke-width="1.7"/><rect x="1" y="6" width="10" height="7.5" rx="1.2" fill="currentColor"/></svg>';
function lockBadge(title){var b=el('span','badge private');b.innerHTML=LOCK;add(b,' '+${tq('private')});if(title)b.title=title;return b}
// a list as a server browser (the rallies, the championships, the cups): a row a line, sorted by a column when its
// heading is pressed (again: the other way). cols: [{k, h: its heading, w: its grid width, cls: 'nm' (the name), 'num'
// or 'st' (right), mid: left out on a narrower screen, desc: high first}]; rows: [{href, cls (its kind's colour),
// v: {k: what sorts}, c: {k: a node or text}, x: a button beside it, outside its link}]; act: the buttons' width
function browser(box,cols,rows,empty,act){box.innerHTML='';if(!rows.length){box.appendChild(el('div','empty',empty));return}
  var sb=el('div','sb'),hd=el('div','sbh'),g=el('div','g'),body=el('div'),st={k:null,d:1};
  function w(cs){return cs.map(function(c){return c.w}).join(' ')}
  sb.style.setProperty('--cols',w(cols));sb.style.setProperty('--colsm',w(cols.filter(function(c){return !c.mid})));if(act)sb.style.setProperty('--act',act);
  function cls(c){return 'sbc'+(c.cls?' sb-'+c.cls:'')+(c.mid?' sb-mid':'')}
  cols.forEach(function(c){var b=el('button',cls(c),c.h);b.type='button';b.onclick=function(){st.d=st.k===c.k?-st.d:c.desc?-1:1;st.k=c.k;
    [].forEach.call(g.children,function(x){x.removeAttribute('aria-sort')});b.setAttribute('aria-sort',st.d>0?'ascending':'descending');draw()};g.appendChild(b)});
  add(hd,g,act?el('div','sbx'):null);
  function cmp(x,y){return typeof x==='string'?x.localeCompare(y):x<y?-1:x>y?1:0}
  function draw(){body.innerHTML='';var rs=rows.slice();
    if(st.k)rs.sort(function(a,b){var x=a.v[st.k],y=b.v[st.k];return x==null?(y==null?0:1):y==null?-1:cmp(x,y)*st.d});
    rs.forEach(function(r){var row=el('div','sbr'+(r.cls?' '+r.cls:'')),a=el('a','sbl');a.href=r.href;
      cols.forEach(function(c){var d=el('div',cls(c)),x=r.c[c.k];if(x!=null&&x!=='')add(d,x);if(c.cls==='nm')d.title=r.v[c.k];a.appendChild(d)});
      add(row,a);if(act){var s=el('div','sbx');if(r.x)s.appendChild(r.x);row.appendChild(s)}body.appendChild(row)})}
  draw();add(sb,hd,body);box.appendChild(sb)}
// in a list's column: what it shows under its heading (n), and on a phone, where there are no headings, in words (w)
function cell(n,w){var s=el('span');add(s,add(el('span','sbv'),n),add(el('span','sbw'),w));return s}
// a name in a list, its badges after it
function nameCell(name,badges){var s=el('span');s.style.display='contents';add(s,el('span','sbt',name),badges);return s}
var ME=null;
// who is signed in: ME, and the header's account (src/header.js headerMe); today's bonus claimed (src/bonus.js)
function account(){return api('/api/me').then(function(me){if(!me.signedIn)throw new Error('signed out');ME=me;headerMe(me);
    if(me.credits)claimBonus($('crhost'),me.credits);return me})
  .catch(function(){ME=null;headerMe(null);return null})}
`;

export function shell(title, body, script, env = {}, meta = {}) {
  // meta (src/pagemeta.js describe): the page's own title (a name: plain text), a line and a picture for a shared link
  const own = meta.title ? escMeta(meta.title) + ' · ACR Daily' : title;
  return `<!doctype html>
<html lang="${langTag()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${own}</title>
${metaTags({ ...meta, title: meta.title ? meta.title + ' · ACR Daily' : title.replace(/&amp;/g, '&'), site: env.SITE_URL || '' })}
<link rel="icon" href="${FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<style>${CSS}${STEPS_CSS}${SURE_CSS}${HEADER_CSS}${BONUS_CSS}${LANG_CSS}</style>
</head>
<body>
${siteHeader(env)}
<main class="wrap">${body}</main>
<script>
${JS()}
(function(){
${script}
})();
</script>
</body>
</html>`;
}

// ------------------------------------------------------------------ a page that isn't there (404)
// Any address that isn't a page (it answered {"error":"not found"} in JSON), and an event, championship, cup, driver
// or team that doesn't exist (they answered 200, their sections empty): what it is, and the way back (a UI review,
// Nov 2026). The API's addresses still answer in JSON.
const MISSING = { page: N_('Page not found'), event: N_('No such event'), league: N_('No such championship'), cup: N_('No such cup'),
  driver: N_('No such driver'), team: N_('No such team') };
export function notFoundPage(env, what = 'page') {
  const head = t(MISSING[what] || MISSING.page);
  return shell(head + ' · ACR Daily', `
  <div class="top"><div class="kick">404</div><h1>${head}</h1>
  <p class="note">${t('The link may be incorrect, or the page may have been deleted.')}</p>
  <div class="row" style="margin-top:22px"><a class="btn" href="/">${t("Today's stages")}</a>
  <a class="btn ghost" href="/rallies">${t('Rallies')}</a><a class="btn ghost" href="/tt">${t('Time trial')}</a>
  <a class="btn ghost" href="/cups">${t('Cups')}</a></div></div>`, 'account();', env, { title: '', description: '' });
}

// ------------------------------------------------------------------ /leagues
export function leaguesPage(env) {
  // Rallies (0033): the championships (leagues: rounds, seasons; made by Community organizers) and the rallies (one
  // event anyone makes), each kind in its colour; CREATE A RALLY on its own page (/rallies/new)
  // every championship and rally is listed, public or private (0043): a private championship is asked to join on its
  // page, a private rally needs its code (typed in below, or on its page)
  return shell(t('Rallies') + ' · ACR Daily', `
  <div class="top"><div class="kick">ACR Daily</div><h1>${t('Rallies')}</h1>
  <p class="note">${t("Take part in rallies created by other players or in the rounds of a championship. Each driver has one attempt, and the game's official times count. All rallies are listed in the app under RALLIES. Private rallies require a code.")}</p>
  <div class="row" style="margin-top:16px" id="topb"></div>
  <div class="legend"><span class="kindtag champ">${t('Championship')}</span><span class="kindtag rally">${t('Rally')}</span></div></div>
  <style>
  /* a phone (the user, 14 Dec 2026: how the rallies page looks on a phone): the open rallies and the championships in two
     tabs (the championships were 20 rallies down), as the driver page's; both lists as before on a wider screen */
  nav.rtabs{display:none}
  @media(max-width:700px){
    nav.rtabs{display:flex;gap:2px;margin:30px 0 0;border-bottom:1px solid var(--line2)}
    nav.rtabs button{flex:1;background:none;border:0;border-bottom:2px solid transparent;margin-bottom:-1px;color:var(--fg2);
      font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.1em;text-transform:uppercase;padding:13px 6px;cursor:pointer}
    nav.rtabs button.on{color:var(--fg);border-bottom-color:var(--acc)}nav.rtabs i{font-style:normal;color:var(--fg3);margin-left:4px}
    section.rsec>h2{display:none}section.rsec{margin-top:14px}section.rsec.off{display:none}}
  </style>
  <h2>${t('Yours')}</h2><div id="mine"></div>
  <nav class="rtabs" id="rtabs" role="tablist"><button type="button" role="tab" data-t="ral" class="on">${t('Open rallies')}<i id="nral"></i></button>
    <button type="button" role="tab" data-t="pub">${t('Championships')}<i id="npub"></i></button></nav>
  <section class="rsec" data-t="ral"><h2>${t('Open rallies')}</h2><div id="ral"></div></section>
  <section class="rsec off" data-t="pub"><h2>${t('Championships')}</h2><div id="pub"></div></section>
  <div class="grid" style="margin-top:22px">
    <div class="card" id="champcard"><h3>${t('Create a championship')}</h3><div id="create"></div></div>
    <div class="card" id="codecard"><h3>${t('Private rally code')}</h3>
      <label><span>${t('Code')}</span><input type="text" id="code" placeholder="ABCD-EFGH" maxlength="12" autocomplete="off"></label>
      <div class="row" style="margin-top:12px"><button class="btn" id="joinb">${t('Enter code')}</button></div><div class="msg" id="joinmsg"></div></div>
  </div>`, `
  // the lists (a UI review): a server browser each, a row a line, without banners or descriptions (on the rally's or
  // championship's own page); a rally's: its rally, car, stages, maker, drivers and time left, sorted soonest to close
  var RCOLS=[{k:'name',h:${tq('Name')},w:'minmax(0,2.4fr)',cls:'nm'},{k:'rally',h:${tq('Rally')},w:'minmax(0,1.1fr)'},
    {k:'car',h:${tq('Car')},w:'minmax(0,1.4fr)'},{k:'stages',h:${tq('Stages')},w:'64px',cls:'num',desc:1},
    {k:'by',h:${tq('Organizer')},w:'minmax(0,1fr)',mid:1},{k:'drivers',h:${tq('Drivers')},w:'70px',cls:'num',desc:1},{k:'when',h:${tq('Status')},w:'184px',cls:'st'}];
  var CCOLS=[{k:'name',h:${tq('Name')},w:'minmax(0,2.4fr)',cls:'nm'},{k:'by',h:${tq('Organizer')},w:'minmax(0,1.2fr)'},
    {k:'events',h:${tq('Events')},w:'70px',cls:'num',desc:1},{k:'drivers',h:${tq('Drivers')},w:'70px',cls:'num',desc:1},{k:'when',h:${tq('Status')},w:'176px',cls:'st'}];
  // (a phone's tabs: the list in the address, #championships)
  function rtab(k,keep){[].forEach.call(document.querySelectorAll('#rtabs button'),function(b){var on=b.dataset.t===k;b.className=on?'on':'';b.setAttribute('aria-selected',on?'true':'false')});
    [].forEach.call(document.querySelectorAll('section.rsec'),function(s){s.classList.toggle('off',s.dataset.t!==k)});
    if(keep)history.replaceState(null,'',location.pathname+location.search+(k==='pub'?'#championships':''))}
  [].forEach.call(document.querySelectorAll('#rtabs button'),function(b){b.onclick=function(){rtab(b.dataset.t,true)}});
  if(location.hash==='#championships')rtab('pub');
  // a long list of classes ("H3 or H2 or H1 or B2 ..."): the first two and how many more (the whole list on its page and
  // in the tooltip)
  function shortCar(c){var p=String(c||'').split(' or ');return p.length>3?p.slice(0,2).join(' or ')+' +'+(p.length-2):c}
  function rallyRow(x){var car=x.car||shortCar(x.carClass);
    return {href:'/e/'+x.id,cls:'k-rally',
      v:{name:x.name,rally:TD(x.rally),car:car,stages:x.stages,by:x.owner,drivers:x.drivers,when:x.status==='open'?x.closes:x.status==='upcoming'?1e14+x.opens:2e14},
      c:{name:nameCell(x.name,x.public?null:lockBadge(${tq('Private: drivers need its code')})),rally:TD(x.rally),car:car,
        stages:cell(String(x.stages),P(${tqp('{0} stage', '{0} stages')},x.stages)),by:cell(x.owner,F(${tq('by {0}')},x.owner)),
        drivers:cell(String(x.drivers),P(${tqp('{0} driver', '{0} drivers')},x.drivers)),
        when:x.status==='open'?el('span','badge open',F(${tq('{0} left')},left(x.closes))):x.status==='upcoming'?${tq('Opens')}+' '+when(x.opens):${tq('finished')}}}}
  var ASKED={};   // my requests to join (0043): championship id -> pending / declined
  function champRow(l){var b=[];if(l.official)b.push(officialBadge());if(!l.public)b.push(lockBadge(${tq('Private: drivers ask to join')}));
    if(ASKED[l.id]==='pending')b.push(el('span','badge ask',${tq('asked')}));
    if(l.applications)b.push(el('span','badge open',P(${tqp('{0} request', '{0} requests')},l.applications)));
    return {href:'/l/'+l.id,cls:'k-champ',
      v:{name:l.name,by:l.owner||'',events:l.events,drivers:l.members,when:l.openEvents?-l.openEvents:l.nextOpens||9e15},
      c:{name:nameCell(l.name,b),by:l.owner?cell(l.owner,F(${tq('by {0}')},l.owner)):'',
        events:cell(String(l.events),P(${tqp('{0} event', '{0} events')},l.events)),drivers:cell(String(l.members),P(${tqp('{0} driver', '{0} drivers')},l.members)),
        when:l.openEvents?el('span','badge open',F(${tq('{0} open')},l.openEvents)):l.nextOpens?F(${tq('next: {0}')},when(l.nextOpens)):''}}}
  function rallies(box,xs,empty){browser(box,RCOLS,xs.map(rallyRow),empty)}
  // the open rallies with the ones I hid left out (issue #116: kept in this browser), never one I'm in; "Show hidden (n)"
  // under them, and a hidden one shown again with its button
  var HIDKEY='acrHiddenRallies',SHOWHID=false;
  function hidden(){try{var a=JSON.parse(localStorage.getItem(HIDKEY)||'[]');return Array.isArray(a)?a:[]}catch(e){return []}}
  function setHidden(id,on){var a=hidden().filter(function(x){return x!==String(id)});if(on)a.push(String(id));try{localStorage.setItem(HIDKEY,JSON.stringify(a.slice(-500)))}catch(e){}}
  function openRallies(box,xs,mine,empty){var hid=hidden(),inn={};(mine||[]).forEach(function(x){inn[x.id]=1});
    var gone=xs.filter(function(x){return hid.indexOf(String(x.id))>=0&&!inn[x.id]});
    var shown=SHOWHID?xs:xs.filter(function(x){return gone.indexOf(x)<0});
    browser(box,RCOLS,shown.map(function(x){var r=rallyRow(x);if(inn[x.id])return r;var h=gone.indexOf(x)>=0,b=el('button','sbhide',h?'\u21ba':'\u00d7');b.type='button';
      b.title=h?${tq('Show in the list')}:${tq('Hide from the list (in this browser only)')};b.setAttribute('aria-label',b.title);
      b.onclick=function(ev){ev.preventDefault();setHidden(x.id,!h);openRallies(box,xs,mine,empty)};r.x=b;return r}),
      gone.length&&!SHOWHID?${tq('All open rallies are hidden.')}:empty,'34px');
    if(gone.length){var t=el('button','btn ghost sbshow',SHOWHID?${tq('Hide them again')}:F(${tq('Show hidden ({0})')},gone.length));t.type='button';
      t.onclick=function(){SHOWHID=!SHOWHID;openRallies(box,xs,mine,empty)};box.appendChild(t)}}
  function champs(box,ls,empty){browser(box,CCOLS,ls.map(champRow),empty)}
  function create(me,org){var c=$('create');c.innerHTML='';
    if(!me){add(c,el('p','muted',${tq('Sign in with Steam first.')}));c.appendChild(steamBtn());return}
    if(!org){add(c,el('p','muted',${tq('Championships are created by Community organizers. To apply for this role, please ask on Discord. Anyone can create a rally.')}));return}
    c.innerHTML='<label><span>${ts('Name')}</span><input type="text" id="ln" maxlength="60" placeholder="${ts('e.g. Friday Night Rally Club')}"></label>'+
      '<label><span>${ts('About (optional)')}</span><textarea id="la" maxlength="600" placeholder="${ts('For example: who can join, how often events take place, your Discord')}"></textarea></label>'+
      '<p class="note">${ts('You can add a banner afterwards.')}</p>'+
      '<label><span>${ts('Who can join')}</span></label><div class="radio"><label><input type="radio" name="lp" value="1" checked><span>${ts('Public: anyone can join')}</span></label>'+
      '<label><input type="radio" name="lp" value="0"><span>${ts('Private: drivers ask to join, you accept them')}</span></label>'+
      '<label><input type="radio" name="lp" value="h"><span>${ts('Hidden: on no list, drivers join with its invite link or code')}</span></label></div>'+
      '<div class="row" style="margin-top:14px"><button class="btn" id="lc">${ts('Create a championship')}</button></div><div class="msg" id="lcmsg"></div>';
    $('lc').onclick=function(){var b=this;b.disabled=true;var v=document.querySelector('input[name=lp]:checked').value;
      api('/api/leagues',{name:$('ln').value,about:$('la').value,public:v==='1',hidden:v==='h'})
        .then(function(j){location.href='/l/'+j.id},function(e){b.disabled=false;msg('lcmsg',e.message)})}}
  function load(me){api('/api/leagues').then(function(j){
    ASKED={};(j.applied||[]).forEach(function(a){ASKED[a.id]=a.status});
    openRallies($('ral'),j.rallies,j.myRallies,${tq('No open rallies. Rallies you create are visible to all drivers in the app.')});
    // every championship, public and private (0043): ACR Daily's own first, then the most drivers
    var all=j.public.concat(j.private||[]).sort(function(a,b){return (b.official?1:0)-(a.official?1:0)||b.members-a.members});
    champs($('pub'),all,${tq('No championships yet.')});
    $('nral').textContent=j.rallies.length?String(j.rallies.length):'';$('npub').textContent=all.length?String(all.length):'';
    // mine: my rallies, then my championships, a list each (their columns differ)
    if(me){var m=$('mine');m.innerHTML='';
      if(!j.myRallies.length&&!j.mine.length)m.appendChild(el('div','empty',${tq('No rallies or championships yet. Create a rally or join a championship below.')}));
      else{if(j.myRallies.length)rallies(m.appendChild(el('div')),j.myRallies);if(j.mine.length)champs(m.appendChild(el('div','sbgap')),j.mine)}}
    var tb=$('topb');tb.innerHTML='';var cr=el('a','btn',${tq('Create a rally')});cr.href='/rallies/new';tb.appendChild(cr);
    if(j.organizer){var cc=el('a','btn ghost',${tq('Create a championship')});cc.href='#champcard';tb.appendChild(cc)}
    // (a private rally's code: its box is at the foot of the page, far down on a phone)
    var ec=el('a','btn ghost',${tq('Enter a code')});ec.href='#codecard';ec.onclick=function(e){e.preventDefault();$('codecard').scrollIntoView({behavior:'smooth'});setTimeout(function(){$('code').focus({preventScroll:true})},400)};tb.appendChild(ec);
    create(me,j.organizer)})}
  account().then(function(me){
    if(!me){$('mine').innerHTML='';add($('mine'),el('div','empty',${tq('Sign in with Steam to see your rallies and championships, or create a rally.')}+' '),steamBtn());
      $('joinb').onclick=function(){location.href=signin()};load(null);return}
    // a private rally's code; a championship's old one: its page (where a driver joins or asks to join, 0043)
    $('joinb').onclick=function(){var b=this;b.disabled=true;
      api('/api/leagues/join',{code:$('code').value}).then(function(j){location.href=j.eventId?'/e/'+j.eventId:'/l/'+j.id},function(e){
        if(e.status===410&&e.body&&e.body.id){location.href='/l/'+e.body.id;return}b.disabled=false;msg('joinmsg',e.message)})};
    load(me)});
  `, env);
}

// ------------------------------------------------------------------ /join/:code
// A private rally's invite: its code in the link (a championship's old link opens its page: src/index.js, 0043)
export function joinPage(code, env) {
  return shell(t('Join a rally') + ' · ACR Daily', `
  <img class="banner" id="banner" alt="" hidden>
  <div class="top"><div class="kick" id="kick">${t('Invitation')}</div><h1 id="name">${t('Rally')}</h1><p class="about" id="about"></p>
  <div class="facts" id="facts"></div><div class="row" style="margin-top:22px" id="act"></div><div class="msg" id="m"></div></div>`, `
  var code=${JSON.stringify(code)};
  account().then(function(me){
    api('/api/leagues/code?code='+encodeURIComponent(code)).then(function(l){
      if(l.kind==='league'&&!l.hidden){location.replace('/l/'+l.id);return}   // (a hidden one's: joined here, 0058)
      $('name').textContent=l.name;aboutText($('about'),l.about);document.title=l.name+' · ACR Daily';showBanner($('banner'),l.banner);
      if(l.official)add($('kick'),' ',officialBadge());
      $('facts').innerHTML='';var f=el('div');add(f,el('span','k',${tq('Drivers')}),el('b',null,String(l.members)));$('facts').appendChild(f);
      var a=$('act');
      var rk=l.kind==='event',to=rk?'/e/'+l.eventId:'/l/'+l.id;if(rk){$('kick').innerHTML='';add($('kick'),el('span','kindtag rally',${tq('Rally')}))}
      if(l.member){var g=el('a','btn',rk?${tq('Open the rally')}:${tq('Open the championship')});g.href=to;a.appendChild(g);msg('m',rk?${tq('You are in this rally already.')}:${tq('You are in this championship already.')},true);return}
      if(!me){a.appendChild(steamBtn(${tq('Sign in with Steam to join')}));return}
      var b=el('button','btn',F(${tq('Join {0}')},l.name));b.onclick=function(){b.disabled=true;
        api('/api/leagues/join',{code:code}).then(function(){location.href=to},function(e){b.disabled=false;msg('m',e.message)})};
      a.appendChild(b)},
    function(e){$('name').textContent=${tq('Invite link not valid')};msg('m',e.message)})});
  `, env);
}

// ------------------------------------------------------------------ /l/:id
export function leaguePage(id, env, meta = {}) {
  return shell(t('Championship') + ' · ACR Daily', `
  <img class="banner" id="banner" alt="" hidden>
  <div class="top"><div class="kick" id="kick">${t('Championship')}</div><h1 id="name"></h1><p class="about" id="about"></p>
    <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="am"></div></div>
  <div id="reqbox"></div><div id="ownerbox"></div>
  <style>${EVENT_LIVE_CSS}</style><div id="evlive"></div>
  <h2>${t('Events')}</h2><div id="evs"></div>
  <h2>${t('Championship')}</h2><div id="seasons"></div>
  <div id="teamsec"></div>
  <h2>${t('Drivers')}</h2><div id="members"></div><div class="msg" id="mm"></div><div id="bans"></div>`, `
  var id=${JSON.stringify(id)},q=new URLSearchParams(location.search),L=null,SEL=null,GSEL='',LMS={};
  if(NARROW.addEventListener)NARROW.addEventListener('change',function(){if(L)seasons(L)});
  ${EVENT_LIVE_JS()}
  ${TEAMS_JS()}
  var PRESETS=${JSON.stringify(Object.fromEntries(Object.entries(POINTS_PRESETS).map(([k, v]) => [k, { ...v, label: t(v.label) }])))},POWER=${JSON.stringify(POWER_PRESET)};
  function load(){return api('/api/leagues/'+id).then(render,function(e){
    $('name').textContent=e.status===404?${tq('No such championship')}:${tq('Championship')};msg('am',e.message)})}
  function evById(eid){return L.events.filter(function(e){return e.id===eid})[0]}
  function seasonById(sid){return L.seasons.filter(function(s){return s.id===sid})[0]}
  function render(l){L=l;document.title=l.name+' · ACR Daily';$('name').textContent=l.name;aboutText($('about'),l.about);showBanner($('banner'),l.banner);
    $('kick').textContent=(l.owner.name?F(l.hidden?${tq('Hidden championship · {0} · run by {1}')}:l.public?${tq('Public championship · {0} · run by {1}')}:${tq('Private championship · {0} · run by {1}')},P(${tqp('{0} driver', '{0} drivers')},l.members.length),l.owner.name):
      F(l.hidden?${tq('Hidden championship · {0}')}:l.public?${tq('Public championship · {0}')}:${tq('Private championship · {0}')},P(${tqp('{0} driver', '{0} drivers')},l.members.length)));
    if(l.official)$('kick').insertBefore(officialBadge(),$('kick').firstChild).insertAdjacentText('afterend',' ');
    var a=$('acts');a.innerHTML='';
    if(!l.me.signedIn)a.appendChild(steamBtn(l.public?${tq('Sign in with Steam to join')}:${tq('Sign in with Steam to ask to join')}));
    else if(!l.me.member&&l.public){var j=el('button','btn',${tq('Join this championship')});j.onclick=function(){j.disabled=true;
      api('/api/leagues/'+id+'/join',{}).then(load,function(e){j.disabled=false;msg('am',e.message)})};a.appendChild(j)}
    else if(!l.me.member)askBox(a,l);
    else if(!l.me.owner&&!l.career){var lv=el('button','btn ghost small',${tq('Leave')});lv.onclick=function(){
      api('/api/leagues/'+id+'/leave',{}).then(function(){location.href='/rallies'},function(e){msg('am',e.message)})};a.appendChild(lv)}
    if(l.me.staff){var ne=el('a','btn',${tq('New event')});ne.href='/l/'+id+'/new';a.appendChild(ne)}
    // a hidden one (0058): its staff hand out its invite, the only way in
    if(l.code){var iv=el('div','row');iv.style.width='100%';var link=location.origin+'/join/'+l.code;
      add(iv,el('span','code',l.code));var cl=el('button','btn ghost small',${tq('Copy invite link')});
      cl.onclick=function(){navigator.clipboard.writeText(link).then(function(){msg('am',F(${tq('Copied: {0}')},link),true)})};iv.appendChild(cl);
      add(iv,el('span','muted',${tq('Hidden: on no list, drivers join with this link or code.')}));a.appendChild(iv)}
    if(l.me.staff&&l.events&&l.events.length){var dd=el('span','muted',${tq('Download its events as a spreadsheet:')}+' ');a.appendChild(dd);a.appendChild(sheetLinks('/api/leagues/'+id+'/sheet'))}
    if(l.me.role==='admin')add(a,el('span','badge admin',${tq('you are an admin')}));
    requests(l);manage(l);events(l);liveMaps(l);seasons(l);teamsSec(l);members(l)}
  // a private one (0043): asked to join, with a word to its admins; asked: waiting (or taken back); declined: when again
  function askBox(a,l){var ap=l.me.application;
    if(l.me.banned){add(a,el('span','muted',${tq("You can't join this championship.")}+(l.me.banned.reason?' ('+l.me.banned.reason+')':'')));return}
    if(ap&&ap.status==='pending'){add(a,el('span','badge ask',${tq('asked')}),el('span','muted',F(${tq('You requested to join on {0}. You will receive the decision in your inbox.')},FDATE(ap.at))));
      var wb=el('button','btn ghost small',${tq('Withdraw the request')});wb.onclick=function(){wb.disabled=true;
        api('/api/leagues/'+id+'/withdraw',{}).then(load,function(e){wb.disabled=false;msg('am',e.message)})};a.appendChild(wb);return}
    if(ap&&ap.status==='declined'&&ap.again>Date.now()){add(a,el('span','muted',F(${tq('Your request was declined. You can submit a new request from {0}.')},FDATE(ap.again))));return}
    var f=el('div');f.style.width='100%';f.style.maxWidth='560px';
    add(f,el('p','note',${tq('This championship is private. Requests to join are approved by its admins.')}));
    var ta=el('textarea');ta.maxLength=200;ta.placeholder=${tq('Message to the admins (optional)')};ta.style.marginTop='10px';ta.style.minHeight='56px';f.appendChild(ta);
    var b=el('button','btn',${tq('Ask to join')});b.style.marginTop='10px';b.onclick=function(){b.disabled=true;
      api('/api/leagues/'+id+'/apply',{message:ta.value}).then(function(){return load()},function(e){b.disabled=false;msg('am',e.message)})};
    f.appendChild(b);a.appendChild(f)}
  // ---- the requests to join, for its owner and admins to accept or decline (0043), and a driver added straight away
  function requests(l){var box=$('reqbox');box.innerHTML='';if(!l.me.staff)return;var A=l.applications||[];
    var c=el('div','card');c.style.marginTop='26px';box.appendChild(c);
    add(c,el('h3',null,${tq('Requests to join')}));
    if(!A.length)add(c,el('p','muted',l.public?${tq('Public: drivers join without asking.')}:${tq('No requests right now.')}));
    A.forEach(function(x){var it=el('div','item'),d=el('div'),tt=el('div','t');tt.style.fontSize='17px';flag(tt,x.country);driverName(tt,x);
      add(d,tt,el('div','s',FDATE(x.at)+(x.message?' · '+x.message:'')));it.appendChild(d);var act=el('div','actions');
      var ok=el('button','btn small',${tq('Accept')});ok.onclick=function(){answer(x,'accept',ok)};
      var no=el('button','btn ghost small',${tq('Decline')});no.onclick=function(){answer(x,'decline',no)};
      add(act,ok,no);it.appendChild(act);c.appendChild(it)});
    add(c,el('div','msg'));c.lastChild.id='rqm';
    add(c,el('h3',null,${tq('Add a driver')}));var r=el('div','row'),inp=el('input');inp.type='text';inp.placeholder=${tq('Driver name')};
    inp.style.flex='1';inp.style.width='auto';inp.style.minWidth='200px';add(r,inp);var found=el('div');add(c,r,found);var tmr=null;
    inp.oninput=function(){clearTimeout(tmr);var qv=inp.value.trim();if(qv.length<2){found.innerHTML='';return}
      tmr=setTimeout(function(){api('/api/players?q='+encodeURIComponent(qv)).then(function(j){found.innerHTML='';
        var inL={};l.members.forEach(function(m){inL[m.steamId]=1});
        j.players.forEach(function(p){var it=el('div','item'),d=el('div','t');d.style.fontSize='16px';flag(d,p.country);add(d,p.name);it.appendChild(d);
          if(inL[p.steamId])it.appendChild(el('span','muted',${tq('member')}));
          else{var ab=el('button','btn small',${tq('Add')});ab.onclick=function(){ab.disabled=true;
            api('/api/leagues/'+id+'/add',{steamId:p.steamId}).then(function(){return load().then(function(){msg('rqm',F(${tq('{0} has been added and notified.')},p.name),true)})},
              function(e){ab.disabled=false;msg('rqm',e.message)})};it.appendChild(ab)}
          found.appendChild(it)});
        if(!j.players.length)found.appendChild(el('p','muted',${tq('No driver found with this name.')}))},function(e){msg('rqm',e.message)})},250)}}
  function answer(x,how,b){b.disabled=true;api('/api/leagues/'+id+'/'+how,{steamId:x.steamId}).then(function(){return load().then(function(){
    msg('rqm',how==='accept'?F(${tq('{0} has been added and notified.')},x.name):F(${tq('The request of {0} was declined. The driver has been notified.')},x.name),true)})},
    function(e){b.disabled=false;msg('rqm',e.message)})}
  // each open round: its drivers on its stages live, as on the dailies; a round hiding its stages, on a map only for
  // who sees them, else who is on which stage (src/eventlive.js)
  function liveMaps(l){l.events.forEach(function(e){if(LMS[e.id]||e.status!=='open')return;
    var d=el('div'),a=el('a',null,e.name);a.href='/e/'+e.id;$('evlive').appendChild(d);
    LMS[e.id]=liveMap(d,{url:'/api/events/'+e.id+'/live',title:[${tq('LIVE')},' · ',a],sat:function(no){return '/lab/map?event='+e.id+'&ss='+no},
      on:function(){var x=L&&evById(e.id);return !!x&&x.status==='open'}})})}

  // ---- its link (the owner and admins), divisions, teams, settings, banner, Discord (the owner). No invite code: every
  // championship is listed, a private one asked to join on this page (0043)
  function manage(l){var box=$('ownerbox');box.innerHTML='';if(!l.me.staff)return;
    var c=el('div','card');c.style.marginTop='26px';box.appendChild(c);
    add(c,el('h3',null,${tq('Share')}));var link=location.origin+'/l/'+id;
    var r=el('div','row');add(r,el('span','muted',link));var cp=el('button','btn ghost small',${tq('Copy link')});
    cp.onclick=function(){navigator.clipboard.writeText(link).then(function(){msg('om',F(${tq('Copied: {0}')},link),true)})};r.appendChild(cp);c.appendChild(r);
    add(c,el('div','msg'));c.lastChild.id='om';
    embedBox(c,l);
    // divisions: each its own standings; drivers are put in one under Drivers
    add(c,el('h3',null,${tq('Divisions')}),el('p','note',${tq('E.g. PRO, AM. Each division gets its own standings. Put drivers in one under Drivers. Leave empty for none.')}));
    var dr=el('div','row'),dv=el('input');dv.type='text';dv.placeholder='PRO, AM';dv.value=l.divisions.join(', ');dv.style.flex='1';dv.style.width='auto';dv.style.minWidth='200px';
    var dsv=el('button','btn small',${tq('Save divisions')});dsv.onclick=function(){var keep=dv.value.split(',').map(function(x){return x.trim().toLowerCase()});
      var gone=l.divisions.filter(function(x){return keep.indexOf(x.toLowerCase())<0&&l.members.some(function(m){return m.division===x})});
      if(gone.length&&!sure(this,F(${tq('Drivers in {0} will no longer be in a division. Continue?')},gone.join(', '))))return;
      api('/api/leagues/'+id+'/divisions',{divisions:dv.value}).then(function(){GSEL='';load()},function(e){msg('dvm',e.message)})};
    add(dr,dv,dsv);c.appendChild(dr);add(c,el('div','msg'));c.lastChild.id='dvm';
    teamSettings(c,l);
    if(!l.me.owner)return;
    add(c,el('h3',null,${tq('Championship settings')}));
    var f=el('div','twocol');f.innerHTML='<label><span>${ts('Name')}</span><input type="text" id="en" maxlength="60"></label>'+
      '<label><span>${ts('Who can join')}</span><select id="ep"><option value="1">${ts('Public: anyone can join')}</option><option value="0">${ts('Private: drivers ask to join')}</option>'+
      '<option value="h">${ts('Hidden: on no list, joined with its invite link or code')}</option></select></label>';
    c.appendChild(f);add(c,el('label'));c.lastChild.innerHTML='<span>${ts('About')}</span><textarea id="ea" maxlength="600"></textarea>';
    $('en').value=l.name;$('ea').value=l.about||'';$('ep').value=l.hidden?'h':l.public?'1':'0';
    var sv=el('button','btn small',${tq('Save')});sv.style.marginTop='12px';sv.onclick=function(){var v=$('ep').value;
      api('/api/leagues/'+id+'/edit',{name:$('en').value,about:$('ea').value,public:v==='1',hidden:v==='h'})
      .then(function(){msg('sm',${tq('Saved.')},true);load()},function(e){msg('sm',e.message)})};c.appendChild(sv);add(c,el('div','msg'));c.lastChild.id='sm';
    bannerBox(c,l);commentsBox(c,l);discordBox(c,l);siteHookBox(c,l);
    var dz=el('div','danger-zone');add(dz,el('h3',null,${tq('Delete the championship')}),el('p','note',${tq('This permanently deletes its events, seasons and results.')}));
    var del=el('button','btn danger small',${tq('Delete championship')});del.style.marginTop='10px';del.onclick=function(){var t=prompt(F(${tq('Type the championship name to delete it: {0}')},l.name));if(t==null)return;
      api('/api/leagues/'+id+'/delete',{confirm:t}).then(function(){location.href='/rallies'},function(e){msg('dm',e.message)})};
    dz.appendChild(del);add(dz,el('div','msg'));dz.lastChild.id='dm';c.appendChild(dz)}
  // the banner: any wide picture, cut to 3:1 from its middle and made a 1200 x 400 JPEG here (src/leagues.js BANNER)
  function makeBanner(file){return new Promise(function(ok,no){
    if(!/^image\\/(png|jpeg|webp)$/.test(file.type))return no(new Error(${tq('a PNG, JPEG or WebP picture, please')}));
    var u=URL.createObjectURL(file),img=new Image();
    img.onerror=function(){URL.revokeObjectURL(u);no(new Error(${tq('this picture could not be read')}))};
    img.onload=function(){URL.revokeObjectURL(u);var iw=img.naturalWidth,ih=img.naturalHeight,W=1200,H=400,s=Math.max(W/iw,H/ih);
      if(s>2)return no(new Error(F(${tq('the picture is {0} x {1}: it needs to be at least 600 x 200')},iw,ih)));
      var cv=document.createElement('canvas');cv.width=W;cv.height=H;var g=cv.getContext('2d');
      g.fillStyle='#0A0A0B';g.fillRect(0,0,W,H);g.imageSmoothingQuality='high';g.drawImage(img,(W-iw*s)/2,(H-ih*s)/2,iw*s,ih*s);
      var qs=[0.86,0.78,0.7,0.6,0.5];(function next(k){cv.toBlob(function(b){
        if(!b)return no(new Error(${tq('the browser could not make the banner')}));
        if(b.size<=${BANNER.maxBytes})return ok(b);
        if(k===qs.length-1)return no(new Error(${tq('the picture is too large, please choose another one')}));
        next(k+1)},'image/jpeg',qs[k])})(0)};
    img.src=u})}
  function bannerBox(c,l){add(c,el('h3',null,${tq('Banner')}));
    var wrap=el('div','bannerset'),pv;
    if(l.banner){pv=el('img','prev');pv.alt='';pv.src=l.banner}else pv=el('div','none',${tq('No banner yet')});
    var side=el('div'),pick=el('span','btn ghost small filebtn',l.banner?${tq('Change picture')}:${tq('Choose a picture')});
    var fi=el('input');fi.type='file';fi.accept='image/png,image/jpeg,image/webp';pick.appendChild(fi);side.appendChild(pick);
    if(l.banner){var rm=el('button','btn ghost small',${tq('Remove')});rm.style.marginLeft='6px';rm.onclick=function(){
      api('/api/leagues/'+id+'/banner',{remove:true}).then(load,function(e){msg('bm',e.message)})};side.appendChild(rm)}
    add(side,el('p','note',${tq('A wide picture, cropped to 3:1. Offensive content is not permitted.')}));
    add(wrap,pv,side);c.appendChild(wrap);add(c,el('div','msg'));c.lastChild.id='bm';
    fi.onchange=function(){var f=fi.files&&fi.files[0];if(!f)return;msg('bm',${tq('Making the banner...')},true);
      makeBanner(f).then(function(b){msg('bm',F(${tq('Uploading ({0} KB)...')},Math.round(b.size/1000)),true);
        return fetch('/api/leagues/'+id+'/banner',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'image/jpeg'},body:b})
          .then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok)throw new Error(j.error||('error '+r.status));return j})})})
      .then(function(){msg('bm','');load()},function(e){fi.value='';msg('bm',e.message)})}}
  // ---- on the organizers' own site (src/embeds.js, src/publicapi.js): an embed's code to copy, and the same as data
  function embedBox(c,l){add(c,el('h3',null,${tq('Embed on your website')}));
    add(c,el('p','note',${tq("Copy the code to show the standings, event results or live timing on your website. The content is updated automatically.")}));
    if(l.hidden)add(c,el('p','note',${tq("This championship is hidden. The code contains a key that shows its standings and results to visitors of your page. The key cannot be used to join.")}));
    var f=el('div','row'),what=el('select'),pick=el('select'),th=el('select');
    [['standings',${tq('Standings')}],['results',${tq('Results')}],['live',${tq('Live timing')}]].forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];what.appendChild(o)});
    [['dark',${tq('Dark')}],['light',${tq('Light')}]].forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];th.appendChild(o)});
    [what,pick,th].forEach(function(s){s.style.width='auto';s.style.minWidth='0'});add(f,what,pick,th);c.appendChild(f);
    var code=el('textarea');code.readOnly=true;code.rows=3;code.style.width='100%';code.style.marginTop='8px';code.style.fontFamily='ui-monospace,Consolas,monospace';code.style.fontSize='12px';
    var row=el('div','row'),cp=el('button','btn ghost small',${tq('Copy code')}),data=el('span','muted');add(row,cp,data);add(c,code,row,el('div','msg'));c.lastChild.id='emm';
    function opts(){pick.innerHTML='';var list=what.value==='standings'?(l.seasons||[]).map(function(s){return[s.id,s.name]}):(l.events||[]).map(function(e){return[e.id,e.name]});
      if(what.value==='standings'&&list.length>1)list.unshift(['',${tq('Latest season')}]);
      list.forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];pick.appendChild(o)});pick.style.display=list.length?'':'none';show()}
    function show(){var site=location.origin,p,api;
      if(what.value==='standings'){p='/embed/championship/'+id+(pick.value?'?season='+pick.value:'');api='/api/v1/championships/'+id+'/standings'+(pick.value?'?season='+pick.value:'')}
      else{if(!pick.value){code.value='';data.textContent='';return}p='/embed/event/'+pick.value+(what.value==='live'?'/live':'');api='/api/v1/events/'+pick.value+(what.value==='live'?'/live':'')}
      // a hidden one's view key in it (its staff get it): without, the embed is an anonymous visitor, who gets nothing of
      // a hidden championship; not its code, which would let whoever reads the organizer's page join (#107, 14 Dec 2026)
      if(l.view){var cq='view='+encodeURIComponent(l.view);p+=(p.indexOf('?')<0?'?':'&')+cq;api+=(api.indexOf('?')<0?'?':'&')+cq}
      if(th.value==='light')p+=(p.indexOf('?')<0?'?':'&')+'theme=light';
      code.value='<iframe src="'+site+p+'" width="100%" height="'+(what.value==='live'?640:560)+'" style="border:0;max-width:100%" loading="lazy" title="ACR Daily"></iframe>';
      data.innerHTML='';add(data,document.createTextNode(${tq('As data:')}+' '));var j=el('a',null,'JSON');j.href=api;j.target='_blank';add(data,j);
      if(what.value!=='live'){add(data,document.createTextNode(' · '));var cv=el('a',null,'CSV');cv.href=api+(api.indexOf('?')<0?'?':'&')+'format=csv';add(data,cv)}
      add(data,document.createTextNode(' · '));var dv=el('a',null,${tq('For developers')});dv.href='/developers';add(data,dv)}
    what.onchange=opts;pick.onchange=show;th.onchange=show;
    cp.onclick=function(){if(!code.value)return;navigator.clipboard.writeText(code.value).then(function(){msg('emm',${tq('Copied.')},true)})};
    opts()}
  ${DISCORD_BOX_JS()}

  // ---- events
  function evItem(e){var a=el('a','item');a.href='/e/'+e.id;var d=el('div');
    var t=el('div','t',e.name+' ');t.appendChild(el('span','badge '+e.status,e.status==='open'?${tq('open')}:e.status==='upcoming'?${tq('upcoming')}:${tq('finished')}));
    var s=e.seasonId&&seasonById(e.seasonId);
    if(e.hidden)add(t,' ',el('span','badge',${tq('hidden')}));
    if(e.live)add(t,' ',el('span','badge',${tq('live')}));
    add(d,t,el('div','s',(s?s.name:${tq('One-off')})+' · '+TD(e.rally)+' · '+P(${tqp('{0} stage', '{0} stages')},e.stages)+' · '+P(${tqp('{0} day', '{0} days')},e.days)+' · '+(e.lengthM==null?${tq('stages hidden')}:km(e.lengthM))+' · '+
      (e.car||(e.carClasses?e.carClasses.join(', '):F(${tq('{0} class')},e.carClass)))));
    var r=el('div','r');
    if(e.status==='open')add(r,F(${tq('closes {0}')},when(e.closes)),el('br'),F(${tq('{0} started · {1} finished')},e.entries,e.finished));
    else if(e.status==='upcoming')add(r,F(${tq('opens {0}')},when(e.opens)));
    else add(r,e.winner?F(${tq('won by {0}')},e.winner):${tq('no finishers')},el('br'),F(${tq('{0} of {1} finished')},e.finished,e.entries));
    add(a,d,r);return a}
  function events(l){var box=$('evs');box.innerHTML='';
    // its live rounds to come (one car at a time, src/customevents.js): register on each one's page; once under way, an event below
    var lr=l.liveRounds||[],any=lr.length>0;
    if(lr.length||l.me.staff){var lh=el('div','row');lh.style.cssText='display:flex;justify-content:space-between;align-items:center;gap:10px';
      add(lh,el('h3',null,${tq('Live rounds')}));
      if(l.me.staff){var na=el('a','btn ghost small',${tq('+ Live round')});na.href='/custom/new?league='+l.id;na.title=${tq('Drivers register and start one car at a time. The results count towards the season.')};lh.appendChild(na)}
      box.appendChild(lh)}
    lr.forEach(function(r){var a=el('a','item');a.href=r.page;var sn=r.seasonId&&seasonById(r.seasonId);
      var t=el('div','t',r.name+' ');t.appendChild(el('span','badge upcoming',${tq('live')}));
      add(a,add(el('div'),t,el('div','s',when(r.starts)+(sn?' · '+sn.name:''))),
        add(el('div','r'),F(r.crew?${tq('{0} / {1} crews')}:${tq('{0} / {1} drivers')},r.drivers,r.maxDrivers),el('br'),
          Date.now()<r.signupFrom?F(${tq('registration opens {0}')},when(r.signupFrom)):${tq('registration open')}));box.appendChild(a)});
    var groups=[['open',${tq('Open now')}],['upcoming',${tq('Coming up')}],['closed',${tq('Finished')}]];
    groups.forEach(function(g){var es=l.events.filter(function(e){return e.status===g[0]});if(g[0]==='closed')es.reverse();if(!es.length)return;any=true;
      box.appendChild(el('h3',null,g[1]));es.forEach(function(e){box.appendChild(evItem(e))})});
    if(!any)box.appendChild(el('div','empty',l.me.staff?${tq('No events yet. Use NEW EVENT to create one.')}:${tq('No events yet.')}))}
  // ---- seasons: one tab each, the one under way first shown
  function seasons(l){var box=$('seasons');box.innerHTML='';var ss=l.seasons;var nb=null;
    if(l.me.staff){nb=el('button','btn ghost small',${tq('+ New season')});nb.onclick=function(){seasonForm(null)}}
    if(!ss.length){add(box,el('div','empty',${tq('No season yet.')}+(l.me.staff?' '+${tq('Create a season, then select it when you create an event.')}:'')));
      if(nb){nb.style.marginTop='10px';box.appendChild(nb)}add(box,el('div'));box.lastChild.id='sform';return}
    if(SEL==null||!seasonById(SEL)){var run=ss.filter(function(s){return s.events.some(function(eid){var e=evById(eid);return e&&e.status!=='upcoming'})});
      SEL=(run.length?run[run.length-1]:ss[ss.length-1]).id}
    var tabs=el('div','tabs');ss.forEach(function(s){var t=el('button','tab'+(s.id===SEL?' on':''),s.name);t.onclick=function(){SEL=s.id;seasons(l)};tabs.appendChild(t)});
    if(nb)tabs.appendChild(nb);box.appendChild(tabs);
    var s=seasonById(SEL);var head=el('div','row');head.style.justifyContent='space-between';add(head,el('p','note',seasonAbout(s)+' '+${tq('Open events are included with their current results (events with hidden times after they end). Ties are decided by the number of wins.')}));
    if(l.me.staff){var eb=el('button','btn ghost small',${tq('Edit season')});eb.onclick=function(){seasonForm(s)};head.appendChild(eb)}
    box.appendChild(head);add(box,el('div'));box.lastChild.id='sform';
    // its classes (multi-class events) and the league's divisions: each its own championship
    var G=s.groups||[],g=G.filter(function(x){return x.kind+':'+x.name===GSEL})[0],rows=g?g.standings:s.standings;
    if(G.length){var gt=el('div','tabs sub');[{kind:'',name:${tq('Overall')}}].concat(G).forEach(function(x){var k=x.kind?x.kind+':'+x.name:'';
      var b=el('button','tab'+((g?GSEL:'')===k?' on':''),x.name);b.onclick=function(){GSEL=k;seasons(l)};gt.appendChild(b)});box.appendChild(gt)}
    var evs=s.events.map(evById).filter(function(e){return e&&e.status!=='upcoming'});
    var tw=el('div','tablewrap'),t=el('table');tw.appendChild(t);box.appendChild(tw);
    // (a phone: Points and Wins after the name, the rounds sideways after them: as the event's standings)
    var phone=NARROW.matches;t.className=phone?'phone':'';
    function row(tr,c){(phone?[c.pos,c.drv,c.pts,c.wins]:[c.pos,c.drv]).concat(c.rs,phone?[]:[c.wins,c.pts]).forEach(function(x){tr.appendChild(x)})}
    // (no e here: the event page's "Driver / co-driver" header threw on every league with a season, and the drivers list below never filled)
    var h=el('tr');row(h,{pos:el('th',null,${tq('Pos')}),drv:el('th',null,${tq('Driver')}),wins:el('th','r',${tq('Wins')}),pts:el('th','r',${tq('Points')}),
      rs:evs.map(function(e,i){var th=el('th','r');var a=el('a',null,F(${tq('R{0}')},i+1));a.href='/e/'+e.id;a.title=e.name;th.appendChild(a);return th})});t.appendChild(h);
    if(!rows.length){var tr=el('tr'),td=el('td','empty',s.events.length?${tq('No results yet.')}:${tq('No events in this season yet.')});td.colSpan=4+evs.length;tr.appendChild(td);t.appendChild(tr)}
    rows.forEach(function(p){var tr=el('tr',p.rank===1?'p1':'');var d=el('td','drv');flag(d,p.country);teamTag(d,p);driverName(d,p);
      var rs=evs.map(function(e){var c=p.cells[e.id],td=el('td','r'+(c&&c.dropped?' dropped':''));
        if(!c||c.absent)td.textContent='·';else if(c.pos){td.textContent=c.pts;if(c.power)td.appendChild(el('small','ps',F(${tq('{0} + {1} PS')},c.pts-c.power,c.power)))}
        else if(c.dsq)td.appendChild(el('span','dnf',${tq('DSQ')}));else if(c.dnf)td.appendChild(el('span','dnf',${tq('DNF')}));else td.appendChild(el('span','run','…'));
        td.title=e.name+(c&&c.pos?': P'+c.pos+(c.classified?' ('+${tq('DNF')}+')':'')+(c.power?', '+F(${tq('Power Stage +{0}')},c.power):''):'')+(c&&c.dropped?' '+${tq('(dropped)')}:'');return td});
      row(tr,{pos:el('td','pos',String(p.rank)),drv:d,wins:el('td','r',String(p.wins)),pts:el('td','r tot',String(p.points)),rs:rs});t.appendChild(tr)});
    h.setAttribute('data-nopage','');paginate(t,'season'+s.id+'|'+(g?GSEL:''),tw);   // (30 a page: src/pager.js)
    if(rows.length)scrollHint(tw,${tq('Swipe the table sideways for each round')});if(s.teamChamp&&l.teams)teamTable(box,l,s,evs);if(s.budget&&s.budget.teams)budgetTable(box,l,s);if(s.staff)seasonDrivers(box,l,s)}
  // for its staff: each driver's rating and class in a season that limits or fixes them, and the exceptions (src/classlock.js)
  function seasonDrivers(box,l,s){var S=s.staff,det=el('details');det.id='sdrv';det.open=!!seasonDrivers.open;det.ontoggle=function(){seasonDrivers.open=det.open};det.style.marginTop='14px';
    add(det,el('summary',null,F(${tq('Drivers of this season ({0})')},S.drivers.length)),el('p','note',(hasLimits(s)?${tq('An exception lets a driver in outside the rating limits.')}+' ':'')+
      (s.classLock?${tq('A new class applies from the next round the driver starts. Results already driven stay in the class they were driven in.')}:'')),el('div','msg'));det.lastChild.id='sdm';
    var tw=el('div','tablewrap'),t=el('table');tw.appendChild(t);det.appendChild(tw);var h=el('tr');add(h,el('th',null,${tq('Driver')}),el('th','r',${tq('Daily rating')}));
    if(hasLimits(s))h.appendChild(el('th',null,${tq('Participation')}));if(s.classLock)h.appendChild(el('th',null,${tq('Class')}));t.appendChild(h);
    function pick(opts,v,label,send){var x=el('select','div');x.setAttribute('aria-label',label);opts.forEach(function(o){var e=el('option',null,o[1]);e.value=o[0];e.selected=o[0]===v;x.appendChild(e)});
      x.onchange=function(){x.disabled=true;api('/api/seasons/'+s.id+'/driver',send(x.value)).then(load,function(e){x.disabled=false;x.value=v;msg('sdm',e.message)})};return x}
    S.drivers.forEach(function(d){var m=l.members.filter(function(y){return y.steamId===d.steamId})[0];if(!m)return;
      var tr=el('tr'),n=el('td','drv');flag(n,m.country);teamTag(n,m);add(n,m.name);add(tr,n,el('td','r',d.rating==null?'1500 ('+${tq('no rating yet')}+')':String(d.rating)));
      if(hasLimits(s)){var c=el('td');if(d.started)c.textContent=${tq('In the season')};
        else c.appendChild(pick([['',d.out?${tq('Outside the limits')}:${tq('Within the limits')}],['1',${tq('Exception: may enter')}]],d.allow?'1':'',F(${tq('Entry of {0}')},m.name),function(v){return{steamId:d.steamId,allow:v==='1'}}));tr.appendChild(c)}
      if(s.classLock){var k=el('td');k.appendChild(pick([['',d.cls&&!d.put?F(${tq('{0} (first round)')},d.cls):${tq('Class of their first round')}]].concat(S.classes.map(function(x){return[x,x]})),d.put||'',F(${tq('Class of {0}')},m.name),
        function(v){return{steamId:d.steamId,cls:v||null}}));tr.appendChild(k)}
      t.appendChild(tr)});
    h.setAttribute('data-nopage','');paginate(t,'sdrv'+s.id,tw);box.appendChild(det)}
  function seasonForm(s){var box=$('sform');box.innerHTML='';var f=el('div','card');f.style.margin='14px 0';box.appendChild(f);
    add(f,el('h3',null,s?F(${tq('Edit {0}')},s.name):${tq('New season')}));
    var g=el('div','twocol');g.innerHTML='<label><span>${ts('Name')}</span><input type="text" id="sn" maxlength="60" placeholder="${ts('e.g. 2026 Autumn')}"></label>'+
      '<label><span>${ts('Points')}</span><select id="sp"></select></label>'+
      '<label class="cust"><span>${ts('Points from P1 down')}</span><input type="text" id="st" placeholder="25, 18, 15, 12, 10, 8, 6, 4, 2, 1"></label>'+
      '<label class="cust"><span>${ts('Then, for every other finisher')}</span><input type="text" id="sf" placeholder="0"></label>'+
      '<label><span>${ts("Power Stage bonus (each event's last stage)")}</span><select id="sw"><option value="">${ts('None')}</option><option value="wrc">'+F(${tq('{0} (as in the WRC)')},POWER.join('-'))+'</option><option value="custom">${ts('Your own…')}</option></select></label>'+
      '<label class="custw"><span>${ts('Bonus from P1 down')}</span><input type="text" id="swt" placeholder="5, 4, 3, 2, 1"></label>'+
      '<label><span>${ts('Worst rounds dropped (each driver)')}</span><select id="sd"></select></label>'+
      // (#162: a DNF kept in an event's results by its retirement rule)
      '<label><span>${ts("A DNF kept in by an event's retirement rule")}</span><select id="sr"><option value="no">${ts('Scores nothing')}</option><option value="yes">${ts('Scores for its place')}</option></select></label>'+
      // (issue #190: src/classlock.js)
      '<label><span>${ts("Each driver's class")}</span><select id="scl"><option value="">${ts('Any class, in every round')}</option><option value="1">${ts('The class of their first round, all season')}</option></select><small>${ts('With a fixed class, every round needs the same classes. Drivers can still change cars within their class.')}</small></label>'+
      // (issue #137: src/classlock.js)
      '<label><span>${ts('Lowest daily rating')}</span><input type="number" id="srl" min="0" max="5000" step="1" placeholder="${ts('No limit')}"></label>'+
      '<label><span>${ts('Highest daily rating')}</span><input type="number" id="srh" min="0" max="5000" step="1" placeholder="${ts('No limit')}"><small>${ts('Checked once, when a driver starts their first round. After that they stay in the season. Drivers without a rating count as 1500.')}</small></label>';
    f.appendChild(g);
    Object.keys(PRESETS).forEach(function(k){var o=el('option',null,PRESETS[k].label);o.value=k;$('sp').appendChild(o)});var oc=el('option',null,${tq('Your own…')});oc.value='custom';$('sp').appendChild(oc);
    for(var i=0;i<=5;i++){var od=el('option',null,i?String(i):${tq('None: every round counts')});od.value=String(i);$('sd').appendChild(od)}
    var pts=s?s.points:PRESETS.wrc,pw=s?s.power:[];
    var pk=Object.keys(PRESETS).filter(function(k){return PRESETS[k].table.join()===pts.table.join()&&PRESETS[k].finisher===pts.finisher})[0];
    $('sn').value=s?s.name:F(${tq('Season {0}')},L.seasons.length+1);$('sp').value=pk||'custom';$('st').value=pts.table.join(', ');$('sf').value=String(pts.finisher||0);
    $('sw').value=!pw.length?'':pw.join()===POWER.join()?'wrc':'custom';$('swt').value=pw.join(', ');$('sd').value=String(s?s.drop:0);$('sr').value=s&&s.points.retired!==false?'yes':'no';$('scl').value=s&&s.classLock?'1':'';$('srl').value=s&&s.ratingMin!=null?s.ratingMin:'';$('srh').value=s&&s.ratingMax!=null?s.ratingMax:'';
    function vis(){[].forEach.call(f.querySelectorAll('.cust'),function(x){x.style.display=$('sp').value==='custom'?'':'none'});
      [].forEach.call(f.querySelectorAll('.custw'),function(x){x.style.display=$('sw').value==='custom'?'':'none'})}
    $('sp').onchange=function(){var p=PRESETS[this.value];if(p){$('st').value=p.table.join(', ');$('sf').value=String(p.finisher)}vis()};$('sw').onchange=vis;vis();
    var tg=champFields(f,s&&s.teamChamp),bg=budgetFields(f,s&&s.budget&&s.budget.rules);
    var r=el('div','row');r.style.marginTop='14px';
    var sv=el('button','btn small',s?${tq('Save season')}:${tq('Make season')});sv.onclick=function(){sv.disabled=true;
      var w=$('sw').value,body={name:$('sn').value,points:{table:$('st').value,finisher:$('sf').value,retired:$('sr').value},power:w==='wrc'?POWER:w==='custom'?$('swt').value:[],drop:+$('sd').value,classLock:$('scl').value==='1',ratingMin:$('srl').value,ratingMax:$('srh').value};
      if(tg)body.teamChamp=tg();if(bg)body.budget=bg();
      api(s?'/api/seasons/'+s.id+'/edit':'/api/leagues/'+id+'/seasons',body).then(function(j){if(!s)SEL=j.id;load()},function(e){sv.disabled=false;msg('sfm',e.message)})};
    var cn=el('button','btn ghost small',${tq('Cancel')});cn.onclick=function(){box.innerHTML=''};add(r,sv,cn);
    if(s){var dl=el('button','btn danger small',${tq('Delete season')});dl.onclick=function(){if(!sure(this,F(${tq('Delete {0}? Its events and results are kept as standalone events.')},s.name)))return;
      api('/api/seasons/'+s.id+'/delete',{}).then(function(){SEL=null;load()},function(e){msg('sfm',e.message)})};r.appendChild(dl)}
    f.appendChild(r);add(f,el('div','msg'));f.lastChild.id='sfm';f.scrollIntoView({behavior:'smooth',block:'nearest'})}

  // ---- drivers: roles (the owner), remove and ban (the owner and admins)
  var ROLE={owner:${tq('owner')},admin:${tq('admin')},member:${tq('member')}};
  function members(l){var box=$('members');box.innerHTML='';msg('mm','');
    l.members.forEach(function(m){var it=el('div','item');var d=el('div');var t=el('div','t');t.style.fontSize='17px';
      flag(t,m.country);teamTag(t,m);add(t,m.name+' ');if(m.role!=='member')t.appendChild(el('span','badge '+m.role,ROLE[m.role]||m.role));
      if(m.division&&!(l.me.staff&&l.divisions.length))add(t,' ',el('span','badge',m.division));
      add(d,t,el('div','s',F(${tq('joined {0}')},FDATE(m.joined))));it.appendChild(d);
      var act=el('div','actions'),me=ME&&ME.steamId===m.steamId;
      if(l.me.staff&&l.divisions.length){var ds=el('select','div');ds.title=${tq('Division')};
        [['',${tq('No division')}]].concat(l.divisions.map(function(x){return[x,x]})).forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];o.selected=x[0]===(m.division||'');ds.appendChild(o)});
        ds.onchange=function(){api('/api/leagues/'+id+'/division',{steamId:m.steamId,division:this.value||null}).then(load,function(e){msg('mm',e.message)})};act.appendChild(ds)}
      if(l.me.staff&&l.teams&&l.teams.source==='league'&&l.teams.list.length){var tsl=el('select','div');tsl.title=${tq('Team')};
        [['',${tq('No team')}]].concat(l.teams.list.map(function(x){return[String(x.id),x.name]})).forEach(function(x){var o=el('option',null,x[1]);o.value=x[0];o.selected=x[0]===String(m.teamId||'');tsl.appendChild(o)});
        tsl.onchange=function(){api('/api/leagues/'+id+'/teamset',{steamId:m.steamId,teamId:this.value?+this.value:null}).then(load,function(e){msg('mm',e.message)})};act.appendChild(tsl)}
      if(l.me.owner&&m.role!=='owner'){var rb=el('button','btn ghost small',m.role==='admin'?${tq('Make member')}:${tq('Make admin')});
        rb.title=m.role==='admin'?${tq('Remove as admin')}:${tq('Admins run events, seasons, members and stewarding')};
        rb.onclick=function(){api('/api/leagues/'+id+'/role',{steamId:m.steamId,role:m.role==='admin'?'member':'admin'}).then(load,function(e){msg('mm',e.message)})};act.appendChild(rb)}
      if(!me&&(l.me.owner&&m.role!=='owner'||l.me.role==='admin'&&m.role==='member')){
        var rm=el('button','btn ghost small',${tq('Remove')});rm.onclick=function(){if(!sure(this,F(${tq('Remove {0} from the championship? The results are kept.')},m.name)))return;
          api('/api/leagues/'+id+'/remove',{steamId:m.steamId}).then(load,function(e){msg('mm',e.message)})};
        var bn=el('button','btn danger small',${tq('Ban')});bn.onclick=function(){var why=prompt(F(${tq("Ban {0}? The driver will be removed and cannot join again. Reason (shown to the driver on the next attempt to join):")},m.name),'');if(why==null)return;
          api('/api/leagues/'+id+'/remove',{steamId:m.steamId,ban:true,reason:why}).then(load,function(e){msg('mm',e.message)})};
        add(act,rm,bn)}
      it.appendChild(act);box.appendChild(it)});
    paginate(box,'members');   // (30 a page: src/pager.js)
    var bx=$('bans');bx.innerHTML='';if(!l.bans||!l.bans.length)return;
    add(bx,el('h3',null,${tq('Banned')}));l.bans.forEach(function(b){var it=el('div','item');var d=el('div');
      add(d,el('div','t',b.name),el('div','s',(b.reason?b.reason+' · ':'')+F(${tq('since {0}')},FDATE(b.at))));it.appendChild(d);
      var ub=el('button','btn ghost small',${tq('Unban')});ub.onclick=function(){api('/api/leagues/'+id+'/unban',{steamId:b.steamId}).then(load,function(e){msg('mm',e.message)})};
      it.appendChild(ub);bx.appendChild(it)})}
  account().then(load);
  `, env, meta);
}

// a league's (or a rally's) Discord posts box, for its owner (leaguePage, eventPage)
const DISCORD_BOX_JS = () => `
  // (a rally's page has one too, for its maker: its own address and words, the page loaded again after a change)
  function discordBox(c,l,to,after,note){to=to||'/api/leagues/'+id+'/discord';after=after||load;add(c,el('h3',null,'Discord'));
    add(c,el('p','note',note||${tq('Posts to your Discord when an event opens, a day before it closes, and the results. Paste a channel webhook (channel settings › Integrations › Webhooks). Keep it private.')}));
    var r=el('div','row');
    if(l.discord&&l.discord.set){add(r,el('span','muted',F(${tq('Connected (webhook …{0})')},l.discord.hint)));
      var tb=el('button','btn ghost small',${tq('Send a test message')});tb.onclick=function(){tb.disabled=true;
        api(to,{test:true}).then(function(){tb.disabled=false;msg('dcm',${tq('Test message sent. Please check the channel.')},true)},function(e){tb.disabled=false;msg('dcm',e.message)})};
      var dc=el('button','btn ghost small',${tq('Disconnect')});dc.onclick=function(){
        api(to,{remove:true}).then(after,function(e){msg('dcm',e.message)})};
      add(r,tb,dc)}
    else{var inp=el('input');inp.type='text';inp.placeholder='https://discord.com/api/webhooks/…';inp.style.flex='1';inp.style.minWidth='240px';inp.style.width='auto';
      var cb=el('button','btn small',${tq('Connect')});cb.onclick=function(){cb.disabled=true;
        api(to,{webhook:inp.value}).then(after,function(e){cb.disabled=false;msg('dcm',e.message)})};add(r,inp,cb)}
    c.appendChild(r);add(c,el('div','msg'));c.lastChild.id='dcm'}
  // who reads its drivers' stage comments once an event has closed (src/comments.js, #119)
  function commentsBox(c,l,to,after,mode){to=to||'/api/leagues/'+id+'/comments';after=after||load;add(c,el('h3',null,${tq("Drivers' comments")}));
    var sel=el('select');[['driver',${tq('Each driver decides when sending')}],['open',${tq('Visible to everyone')}],['private',${tq('Visible to you and your admins only')}]]
      .forEach(function(o){var op=el('option',null,o[1]);op.value=o[0];sel.appendChild(op)});sel.value=mode||l.comments||'driver';
    add(c,el('p','note',${tq('Who can read the drivers\' stage comments after an event has closed. Until then, comments are visible only to the driver and to you.')}));
    var r=el('div','row');sel.onchange=function(){api(to,{mode:sel.value}).then(function(){msg('cmm',${tq('Saved.')},true)},function(e){msg('cmm',e.message)})};
    add(r,sel);c.appendChild(r);add(c,el('div','msg'));c.lastChild.id='cmm'}
  // its results sent to the owner's own website (src/sitehooks.js): the address, the key its deliveries are signed with
  function siteHookBox(c,l,to,after,note){to=to||'/api/leagues/'+id+'/sitehook';after=after||load;var h=l.siteHook||{};add(c,el('h3',null,${tq('Your website')}));
    add(c,el('p','note',note||${tq('Sends each event\'s results, and the season\'s standings, to your site as JSON once it closes. Your site gets a POST signed with the key below.')}));
    var dl=el('a',null,${tq('How it works')});dl.href='/developers#webhooks';add(c,dl);
    var r=el('div','row'),inp=el('input');inp.type='text';inp.placeholder='https://';inp.style.flex='1';inp.style.minWidth='240px';inp.style.width='auto';
    if(h.set)inp.value=h.url;var sb=el('button','btn small',h.set?${tq('Save')}:${tq('Connect')});
    sb.onclick=function(){sb.disabled=true;api(to,{url:inp.value}).then(after,function(e){sb.disabled=false;msg('shm',e.message)})};add(r,inp,sb);
    if(h.set){var tb=el('button','btn ghost small',${tq('Send a test')});tb.onclick=function(){tb.disabled=true;
        api(to,{test:true}).then(function(){tb.disabled=false;msg('shm',${tq('Test sent. Your website responded.')},true)},function(e){tb.disabled=false;msg('shm',e.message)})};
      var rm=el('button','btn ghost small',${tq('Disconnect')});rm.onclick=function(){
        api(to,{remove:true}).then(after,function(e){msg('shm',e.message)})};add(r,tb,rm)}
    c.appendChild(r);
    if(h.set){var k=el('div','row');add(k,el('span','muted',${tq('Signing key')}),el('code',null,h.key));
      var nk=el('button','btn ghost small',${tq('New key')});nk.onclick=function(){if(!sure(this,${tq('Create a new key? Your website must use the new key from now on.')}))return;
        api(to,{url:h.url,newKey:true}).then(after,function(e){msg('shm',e.message)})};k.appendChild(nk);c.appendChild(k)}
    add(c,el('div','msg'));c.lastChild.id='shm'}`;

// ------------------------------------------------------------------ teams (src/leagueteams.js, teamscore.js)
// A season's team championship in words, in the page's language (the API's teamAbout is English)
const CHAMP_JS = () => `
function champAbout(c){if(!c)return '';var o=[c.best?P(${tqp("Each team's best driver counts.", "Each team's best {0} drivers count.")},c.best):${tq('Every driver in a team counts.')}],pts=(c.table||[]).join('-');
  if(c.method==='drivers'){o.push(${tq('Their championship points are added up at each event.')});if(!c.power)o.push(${tq("Power Stage points don't count.")})}
  else if(c.method==='reranked')o.push(F(${tq('Only drivers in teams are ranked, and their positions score {0} points.')},pts));
  else if(c.method==='season')o.push(${tq('Their points over the whole season are added up.')});
  // (one missing: src/teamscore.js teamResult)
  else{o.push(F(c.by==='avg'?${tq('Teams are ranked by average time at each event and score {0} points.')}:c.by==='places'?${tq('Teams are ranked by their total of finishing positions at each event and score {0} points.')}:${tq('Teams are ranked by total time at each event and score {0} points.')},pts));
    if(!c.best&&c.min>1)o.push(F(${tq('At least {0} drivers have to finish.')},c.min));
    o.push(c.short!=='slowest'?${tq('A team with fewer finishers ranks lower.')}:c.by==='places'?${tq('A missing driver counts as one place behind last.')}:
      F(${tq('A missing driver gets the slowest time{0}.')},(c.plusPct?' + '+c.plusPct+' %':'')+(c.plusS?' + '+c.plusS+' s':'')))}
  if(c.nominate){o.push(P(${tqp('Teams nominate {0} driver before each event opens.', 'Teams nominate up to {0} drivers before each event opens.')},c.nominate));o.push(c.fallback==='none'?${tq('A team that nominates nobody scores nothing.')}:${tq('If a team nominates nobody, all its drivers count.')})}
  if(c.drop)o.push(P(${tqp("Each team's worst round is dropped.", "Each team's worst {0} rounds are dropped.")},c.drop));
  o.push(${tq('Drivers score for the team they were in at the time.')});return o.join(' ')}
function tTag(p,t){if(t&&t.tag)tmInto(p,t.tagFmt,t.tag,t.color,'teamtag');return p}`;

// The league page's teams: the settings (staff), the teams and who is in them, a season's team standings and penalties,
// the team championship's form
const TEAMS_JS = () => `${CHAMP_JS()}
  var TCOLORS=${JSON.stringify(TEAM.colors)},METHODS=${JSON.stringify(Object.fromEntries(Object.entries(CHAMP_METHODS).map(([k, v]) => [k, t(v)])))};
  function nameOf(sid){var m=L.members.filter(function(x){return x.steamId===sid})[0];return m?m.name:${tq('a driver')}}
  function teamSettings(c,l){var T=l.teams||{};
    add(c,el('h3',null,${tq('Teams')}),el('p','note',${tq("Team standings in the championships: the championship's own teams, or the drivers' ACR Daily teams. Each season then says how its team championship scores.")}));
    var g=el('div','twocol');g.innerHTML='<label><span>${ts('Teams')}</span><select id="tsrc"><option value="">${ts('None')}</option><option value="league">${ts("The league's own teams")}</option><option value="site">${ts("ACR Daily's teams (/teams)")}</option></select></label>'+
      '<label class="tlg"><span>${ts('Who puts drivers in teams')}</span><select id="tpick"><option value="admins">${ts('The admins')}</option><option value="drivers">${ts('The drivers themselves')}</option><option value="managers">${ts("Each team's manager")}</option></select></label>'+
      '<label class="tlg"><span>${ts('Drivers in a team at most')}</span><input type="number" id="tmax" min="1" max="50"></label>'+
      '<label class="tlg"><span>${ts('Transfers')}</span><select id="ttr"><option value="open">${ts('Open (points stay with the team driven for)')}</option><option value="admins">${ts('By the admins only, once a driver has driven for a team')}</option></select></label>';
    c.appendChild(g);$('tsrc').value=T.source||'';$('tpick').value=T.pick||'admins';$('tmax').value=String(T.max||10);$('ttr').value=T.transfers||'open';
    function vis(){[].forEach.call(g.querySelectorAll('.tlg'),function(x){x.style.display=$('tsrc').value==='league'?'':'none'})}$('tsrc').onchange=vis;vis();
    var sv=el('button','btn small',${tq('Save teams')});sv.style.marginTop='12px';sv.onclick=function(){var src=$('tsrc').value;
      api('/api/leagues/'+id+'/teams',src?{source:src,pick:$('tpick').value,max:$('tmax').value,transfers:$('ttr').value}:{off:true}).then(load,function(e){msg('tsm',e.message)})};
    c.appendChild(sv);add(c,el('div','msg'));c.lastChild.id='tsm'}
  function teamsSec(l){var box=$('teamsec');box.innerHTML='';var T=l.teams;if(!T)return;
    add(box,el('h2',null,${tq('Teams')}));
    var note=T.source==='site'?${tq('Drivers drive for their ACR Daily team (/teams).')}:T.pick==='drivers'?${tq('Pick your team below.')}:
      T.pick==='managers'?${tq("Each team's manager picks its drivers.")}:${tq('The admins put drivers in teams.')};
    add(box,el('p','note',note+' '+${tq('Points stay with the team a driver drove the event for.')}));
    var mine=ME&&l.members.filter(function(m){return m.steamId===ME.steamId})[0],myTeam=mine?mine.teamId:null;
    // an invite from a team's manager: accept or decline it
    var inv=mine&&mine.teamInvite&&!myTeam?T.list.filter(function(t){return t.id===mine.teamInvite})[0]:null;
    if(inv){var ib=el('div','card');ib.style.marginBottom='14px';var it0=el('div','t');tTag(it0,inv);add(it0,F(${tq('{0} invites you to drive for it.')},inv.name));ib.appendChild(it0);
      var ia=el('div','row');ia.style.marginTop='10px';var ac=el('button','btn small',${tq('Accept')}),dc=el('button','btn ghost small',${tq('Decline')});
      ac.onclick=function(){api('/api/leagues/'+id+'/teamset',{steamId:ME.steamId,teamId:inv.id}).then(load,function(e){msg('tm',e.message)})};
      dc.onclick=function(){api('/api/leagues/'+id+'/teamdecline',{}).then(load,function(e){msg('tm',e.message)})};add(ia,ac,dc);ib.appendChild(ia);box.appendChild(ib)}
    if(!T.list.length)add(box,el('div','empty',T.source==='site'?${tq("None of the championship's drivers is in a team yet.")}:${tq('No teams yet.')}));
    T.list.forEach(function(t){var it=el('div','item');var d=el('div');var h=el('div','t');h.style.fontSize='17px';tTag(h,t);add(h,t.name+' ');
      if(t.id===myTeam)h.appendChild(el('span','badge upcoming',${tq('your team')}));
      var sub=[P(${tqp('{0} driver', '{0} drivers')},t.drivers.length)+(T.source==='league'?' / '+T.max:'')];if(t.manager)sub.push(F(${tq('manager: {0}')},t.manager.name));
      var invited=l.members.filter(function(m){return m.teamInvite===t.id&&!m.teamId});
      add(d,h,el('div','s',sub.join(' · ')),el('div','s',t.drivers.map(nameOf).join(', ')));
      if(invited.length)d.appendChild(el('div','s',F(${tq('invited: {0}')},invited.map(function(m){return m.name}).join(', '))));it.appendChild(d);
      var act=el('div','actions');
      if(T.source==='league'&&l.me.member){
        if(T.pick==='drivers'&&t.id!==myTeam){var jb=el('button','btn ghost small',${tq('Join')});jb.onclick=function(){api('/api/leagues/'+id+'/teamset',{steamId:ME.steamId,teamId:t.id}).then(load,function(e){msg('tm',e.message)})};act.appendChild(jb)}
        if(t.id===myTeam){var lb=el('button','btn ghost small',${tq('Leave')});lb.onclick=function(){api('/api/leagues/'+id+'/teamset',{steamId:ME.steamId,teamId:null}).then(load,function(e){msg('tm',e.message)})};act.appendChild(lb)}
        if(T.pick==='managers'&&T.runs.indexOf(t.id)>=0){var free=l.members.filter(function(m){return !m.teamId&&m.teamInvite!==t.id});
          if(free.length){var sel=el('select','div');var o0=el('option',null,${tq('Invite a driver…')});o0.value='';sel.appendChild(o0);
            free.forEach(function(m){var o=el('option',null,m.name);o.value=m.steamId;sel.appendChild(o)});
            sel.onchange=function(){if(this.value)api('/api/leagues/'+id+'/teaminvite',{steamId:this.value,teamId:t.id}).then(function(){msg('tm',${tq('Invitation sent. The driver can accept or decline it on this page.')},true);load()},function(e){msg('tm',e.message)})};act.appendChild(sel)}
          invited.forEach(function(m){var cb=el('button','btn ghost small',F(${tq('Withdraw the invitation to {0}')},m.name));cb.onclick=function(){api('/api/leagues/'+id+'/teaminvite',{steamId:m.steamId,teamId:null}).then(load,function(e){msg('tm',e.message)})};act.appendChild(cb)})
          t.drivers.forEach(function(sid){var xb=el('button','btn ghost small',F(${tq('Release {0}')},nameOf(sid)));xb.onclick=function(){api('/api/leagues/'+id+'/teamset',{steamId:sid,teamId:null}).then(load,function(e){msg('tm',e.message)})};act.appendChild(xb)})}}
      if(T.source==='league'&&(l.me.staff||T.runs.indexOf(t.id)>=0)){var eb=el('button','btn ghost small',${tq('Edit')});eb.onclick=function(){teamForm(t)};act.appendChild(eb)}
      if(T.source==='league'&&l.me.staff){var db=el('button','btn danger small',${tq('Delete')});db.onclick=function(){if(!sure(this,F(${tq('Delete {0}? Its drivers will have no team, and its points will be removed from the team standings.')},t.name)))return;
        api('/api/leagues/'+id+'/teamdelete',{teamId:t.id}).then(load,function(e){msg('tm',e.message)})};act.appendChild(db)}
      it.appendChild(act);box.appendChild(it)});
    add(box,el('div','msg'));box.lastChild.id='tm';
    if(T.source==='league'&&l.me.staff){var nb=el('button','btn ghost small',${tq('+ New team')});nb.style.marginTop='10px';nb.onclick=function(){teamForm(null)};box.appendChild(nb)}
    add(box,el('div'));box.lastChild.id='tform'}
  function teamForm(t){var box=$('tform');box.innerHTML='';var f=el('div','card');f.style.margin='14px 0';box.appendChild(f);
    add(f,el('h3',null,t?F(${tq('Edit {0}')},t.name):${tq('New team')}));
    var g=el('div','twocol');g.innerHTML='<label><span>${ts('Name')}</span><input type="text" id="tn" maxlength="30"></label><label><span>${ts('Tag (2 to 4 letters or digits)')}</span><input type="text" id="tt" maxlength="4"></label>'+
      (L.me.staff?'<label><span>${ts('Manager')}</span><select id="tmg"></select></label>':'')+'<label><span>${ts('Colour')}</span><div class="colors" id="tcol"></div></label>';
    f.appendChild(g);$('tn').value=t?t.name:'';$('tt').value=t&&t.tag||'';
    if(L.me.staff){var o0=el('option',null,${tq('None (the admins)')});o0.value='';$('tmg').appendChild(o0);
      L.members.forEach(function(m){var o=el('option',null,m.name);o.value=m.steamId;$('tmg').appendChild(o)});$('tmg').value=t&&t.manager?t.manager.steamId:''}
    TCOLORS.forEach(function(c,i){var lb=el('label'),r=el('input');r.type='radio';r.name='tcolor';r.value=c;r.checked=t?t.color===c:i===1;var sw=el('span');sw.style.background=c;add(lb,r,sw);$('tcol').appendChild(lb)});
    var r=el('div','row');r.style.marginTop='14px';var sv=el('button','btn small',t?${tq('Save team')}:${tq('Make team')});
    sv.onclick=function(){var body={name:$('tn').value,tag:$('tt').value,color:(f.querySelector('input[name=tcolor]:checked')||{}).value};
      if(L.me.staff)body.manager=$('tmg').value||null;if(t)body.teamId=t.id;
      sv.disabled=true;api('/api/leagues/'+id+(t?'/teamedit':'/teamadd'),body).then(load,function(e){sv.disabled=false;msg('tfm',e.message)})};
    var cn=el('button','btn ghost small',${tq('Cancel')});cn.onclick=function(){box.innerHTML=''};add(r,sv,cn);f.appendChild(r);add(f,el('div','msg'));f.lastChild.id='tfm'}
  // a season's team standings: points per round (who counted in the cell's tooltip), wins, the stewards' points penalties
  function teamTable(box,l,s,evs){add(box,el('h3',null,${tq('Teams')}),el('p','note',champAbout(s.teamChamp)));
    var tw=el('div','tablewrap'),t=el('table');tw.appendChild(t);box.appendChild(tw);var season=s.teamChamp.method==='season';
    var h=el('tr');add(h,el('th',null,${tq('Pos')}),el('th',null,${tq('Team')}));
    evs.forEach(function(e,i){var th=el('th','r');var a=el('a',null,F(${tq('R{0}')},i+1));a.href='/e/'+e.id;a.title=e.name;th.appendChild(a);h.appendChild(th)});
    add(h,el('th','r',${tq('Wins')}),el('th','r',${tq('Points')}));t.appendChild(h);
    var rows=s.teamStandings||[];
    if(!rows.length){var tr0=el('tr'),td0=el('td','empty',${tq('No teams yet.')});td0.colSpan=4+evs.length;tr0.appendChild(td0);t.appendChild(tr0)}
    rows.forEach(function(p){var tr=el('tr',p.rank===1?'p1':'');add(tr,el('td','pos',String(p.rank)));var d=el('td','drv');tTag(d,p);add(d,p.name);
      if(season&&p.best&&p.best.length)d.appendChild(el('small','muted',' · '+p.best.map(function(x){return nameOf(x.steamId)+' '+x.points}).join(', ')));tr.appendChild(d);
      evs.forEach(function(e){var c=p.cells[e.id],td=el('td','r'+(c&&c.dropped?' dropped':''));
        if(!c||c.absent)td.textContent='·';
        else{td.textContent=String(c.pts);td.title=e.name+(c.rank?': '+F(${tq('P{0} among the teams')},c.rank):'')+(c.counted&&c.counted.length?' · '+c.counted.map(nameOf).join(', '):'')+(c.dropped?' '+${tq('(dropped)')}:'')}
        tr.appendChild(td)});
      var pt=el('td','r tot',String(p.points));if(p.penalty)pt.appendChild(el('small','pen',' '+F(${tq('incl. {0} penalty')},-p.penalty)));
      add(tr,el('td','r',String(p.wins)),pt);t.appendChild(tr)});
    h.setAttribute('data-nopage','');paginate(t,'teams'+s.id,tw);   // (30 a page: src/pager.js)
    (s.teamPenalties||[]).forEach(function(x){var it=el('div','decision');var d=el('div');var tm=(l.teams.list.filter(function(y){return y.id===x.teamId})[0]||{}).name||'';
      add(d,el('b',x.points<0?'good':'bad',(x.points>0?'−':'+')+P(${tqp('{0} point', '{0} points')},Math.abs(x.points))),' '+tm+': '+x.reason);add(d,el('div','muted',F(${tq('by {0}')},x.by)+' · '+when(x.at)));it.appendChild(d);
      if(l.me.staff){var rb=el('button','btn ghost small',${tq('Take back')});rb.onclick=function(){api('/api/seasons/'+s.id+'/teampenalty',{remove:x.id}).then(load,function(e){msg('tpm',e.message)})};it.appendChild(rb)}
      box.appendChild(it)});
    if(l.me.staff&&l.teams.list.length){var f=el('div','stewform');f.innerHTML='<label><span>${ts('Team')}</span><select id="tpt"></select></label><label><span>${ts('Points deducted (negative values restore points)')}</span><input type="text" id="tpp" placeholder="5"></label>'+
      '<label><span>${ts('Reason (public)')}</span><input type="text" id="tpr" maxlength="200"></label>';
      var b=el('button','btn small',${tq('Team penalty')});var r=el('div','row');r.appendChild(b);f.appendChild(r);box.appendChild(f);
      l.teams.list.forEach(function(y){var o=el('option',null,y.name);o.value=String(y.id);$('tpt').appendChild(o)});
      b.onclick=function(){api('/api/seasons/'+s.id+'/teampenalty',{teamId:+$('tpt').value,points:+$('tpp').value,reason:$('tpr').value}).then(load,function(e){msg('tpm',e.message)})}}
    add(box,el('div','msg'));box.lastChild.id='tpm'}
  // the season form's team budget (a league with teams: src/teambudget.js): -> a function giving its part of the body, or null
  function budgetFields(f,b){if(!L.teams)return null;add(f,el('h3',null,${tq('Team budget')}),
      el('p','note',${tq('Every team starts the season with the same credits. Each car’s entry and the repairs at the service parks are paid from them: a team that spends too much enters fewer cars later. Leave the first box empty for no budget.')}));
    var g=el('div','twocol');g.innerHTML='<label><span>${ts('Each team’s credits at the start')}</span><input type="number" id="bst" min="100" step="100" placeholder="${ts('No budget')}"></label>'+
      '<label class="bud"><span>${ts('A car’s entry in an event')}</span><input type="number" id="bfe" min="0" step="10"></label>'+
      '<label class="bud"><span>${ts('A minute of repairs at a service park (0: free)')}</span><input type="number" id="bpm" min="0" step="1"></label>';
    f.appendChild(g);$('bst').value=b?String(b.start):'';$('bfe').value=String(b?b.fee:1000);$('bpm').value=String(b?b.perMin:100);
    function vis(){[].forEach.call(f.querySelectorAll('.bud'),function(x){x.style.display=$('bst').value?'':'none'})}$('bst').oninput=vis;vis();
    return function(){return $('bst').value?{start:+$('bst').value,fee:+($('bfe').value||0),perMin:+($('bpm').value||0)}:null}}
  // a season's team budget: each team's credits now, then every credit in and out (the staff: a grant or a fine)
  function budgetTable(box,l,s){var B=s.budget;add(box,el('h3',null,${tq('Team budget')}),el('p','note',B.about));
    var tw=el('div','tablewrap'),t=el('table');tw.appendChild(t);box.appendChild(tw);
    var h=el('tr');add(h,el('th',null,${tq('Team')}),el('th','r',${tq('Cars entered')}),el('th','r',${tq('Entries')}),el('th','r',${tq('Repairs')}),el('th','r',${tq('Grants and fines')}),el('th','r',${tq('Credits left')}));t.appendChild(h);
    var n=function(x){return Math.round(x).toLocaleString('en')};
    if(!B.teams.length){var tr0=el('tr'),td0=el('td','empty',${tq('No teams yet.')});td0.colSpan=6;tr0.appendChild(td0);t.appendChild(tr0)}
    B.teams.forEach(function(x){var tr=el('tr');var d=el('td','drv');tTag(d,x);add(d,x.name);tr.appendChild(d);
      var rp=el('td','r',x.repairCredits?'−'+n(x.repairCredits):'0');if(x.repairMinutes)rp.appendChild(el('small','muted',' · '+F(${tq('{0} min')},x.repairMinutes)));
      add(tr,el('td','r',String(x.entries)),el('td','r',x.entryCredits?'−'+n(x.entryCredits):'0'),rp,el('td','r',x.adjust?(x.adjust>0?'+':'−')+n(Math.abs(x.adjust)):'0'),
        el('td','r tot'+(x.balance<B.rules.fee?' bad':''),n(x.balance)));t.appendChild(tr)});
    var teamName=function(id){return (B.teams.filter(function(y){return y.id===id})[0]||{}).name||''};
    if(B.ledger.length){var det=el('details');det.style.marginTop='10px';add(det,el('summary',null,F(${tq('Transactions ({0})')},B.ledger.length)));
      B.ledger.forEach(function(x){var it=el('div','decision');var d=el('div');
        var what=x.kind==='entry'?F(${tq('{0}’s entry in {1}')},x.name,x.event||''):x.kind==='repair'?F(${tq('{0}’s repairs before SS{1} of {2}: {3} min')},x.name,x.stage,x.event||'',x.minutes):x.reason;
        add(d,el('b',x.credits>0?'good':'bad',(x.credits>0?'+':'−')+n(Math.abs(x.credits))),' '+teamName(x.teamId)+': '+what);
        add(d,el('div','muted',(x.by?F(${tq('by {0}')},x.by)+' · ':'')+when(x.at)));it.appendChild(d);
        if(x.kind==='adjust'&&l.me.staff){var rb=el('button','btn ghost small',${tq('Take back')});rb.onclick=function(){api('/api/seasons/'+s.id+'/budget',{remove:x.id}).then(load,function(e){msg('bgm',e.message)})};it.appendChild(rb)}
        det.appendChild(it)});box.appendChild(det)}
    if(l.me.staff&&B.teams.length){var f=el('div','stewform');f.innerHTML='<label><span>${ts('Team')}</span><select id="bgt"></select></label><label><span>${ts('Credits granted (negative values are fines)')}</span><input type="number" id="bgc" placeholder="500"></label>'+
      '<label><span>${ts('Reason (public)')}</span><input type="text" id="bgr" maxlength="200"></label>';
      var b=el('button','btn small',${tq('Save grant or fine')});var r=el('div','row');r.appendChild(b);f.appendChild(r);box.appendChild(f);
      B.teams.forEach(function(y){var o=el('option',null,y.name);o.value=String(y.id);$('bgt').appendChild(o)});
      b.onclick=function(){b.disabled=true;api('/api/seasons/'+s.id+'/budget',{teamId:+$('bgt').value,credits:+$('bgc').value,reason:$('bgr').value}).then(load,function(e){b.disabled=false;msg('bgm',e.message)})}}
    add(box,el('div','msg'));box.lastChild.id='bgm'}
  // the season form's team championship (a league with teams): -> a function giving its part of the body, or null
  function champFields(f,tc){if(!L.teams)return null;add(f,el('h3',null,${tq('Team championship')}));var tg=el('div','twocol');
    tg.className='twocol tcg';tg.innerHTML='<label><span>${ts('How do teams score?')}</span><select id="tcm"><option value="">${ts('No team championship')}</option></select></label>'+
      '<label class="tc"><span>${ts('How many drivers count?')}</span><input type="number" id="tcb" min="0" max="20"><small>${ts('0 for all of them.')}</small></label>'+
      '<label class="tcr"><span>${ts("What decides a team's result?")}</span><select id="tcy"><option value="time">${ts('Total time')}</option><option value="avg">${ts('Average time')}</option><option value="places">${ts('Finishing positions')}</option></select></label>'+
      '<label class="tcr tcmn"><span>${ts('Minimum finishers')}</span><input type="number" id="tcmin" min="1" max="8"></label>'+
      '<label class="tcr"><span>${ts('If a team is short of finishers')}</span><select id="tcs"><option value="fewer">${ts('It ranks lower')}</option><option value="slowest">${ts('Missing drivers count as last')}</option></select></label>'+
      '<label class="tcr tcp"><span>${ts('Time penalty (seconds)')}</span><input type="number" id="tcps" min="0" max="3600"></label>'+
      '<label class="tcr tcp"><span>${ts('Time penalty (% of the slowest time)')}</span><input type="number" id="tcpp" min="0" max="100"></label>'+
      '<label class="tct"><span>${ts('Points for each position')}</span><input type="text" id="tctb" placeholder="25, 18, 15, 12, 10, 8, 6, 4, 2, 1"><small>${ts('Start with first place.')}</small></label>'+
      '<label class="tcd"><span>${ts('Do Power Stage points count?')}</span><select id="tcw"><option value="1">${ts('Yes')}</option><option value="0">${ts('No')}</option></select></label>'+
      '<label class="tc"><span>${ts('Nominated drivers per event')}</span><input type="number" id="tcn" min="0" max="20"><small>${ts("0 if teams don't nominate anyone.")}</small></label>'+
      '<label class="tcn"><span>${ts('If a team nominates nobody')}</span><select id="tcf"><option value="all">${ts('All its drivers count')}</option><option value="none">${ts('It scores nothing')}</option></select></label>'+
      '<label class="tco"><span>${ts('Worst rounds to drop')}</span><input type="number" id="tcdr" min="0" max="20"><small>${ts('For each team.')}</small></label>';
    f.appendChild(tg);Object.keys(METHODS).forEach(function(k){var o=el('option',null,METHODS[k]);o.value=k;$('tcm').appendChild(o)});
    $('tcm').value=tc?tc.method:'';$('tcb').value=String(tc?tc.best:2);$('tcn').value=String(tc?tc.nominate||0:0);$('tcf').value=tc&&tc.fallback||'all';
    $('tcy').value=tc&&tc.by||'time';$('tcs').value=tc&&tc.short||'fewer';$('tcps').value=String(tc&&tc.plusS||0);$('tcpp').value=String(tc&&tc.plusPct||0);$('tcmin').value=String(tc&&tc.min||1);
    $('tctb').value=(tc&&tc.table||[25,18,15,12,10,8,6,4,2,1]).join(', ');$('tcw').value=tc&&tc.power===false?'0':'1';$('tcdr').value=String(tc&&tc.drop||0);
    function sh(c,on){[].forEach.call(tg.querySelectorAll('.'+c),function(x){x.style.display=on?'':'none'})}
    var ab=el('p','note');f.appendChild(ab);
    // (what it comes to, in words, as it is filled in; the minimum only when everyone counts, the time penalty only when times decide)
    function tvis(){var m=$('tcm').value,by=$('tcy').value,slow=$('tcs').value==='slowest',best=+$('tcb').value||0;sh('tc',!!m);sh('tcn',!!m&&+$('tcn').value>0);sh('tcr',m==='result');sh('tcmn',m==='result'&&!best);sh('tcp',m==='result'&&slow&&by!=='places');
      sh('tct',m==='reranked'||m==='result');sh('tcd',m==='drivers');sh('tco',!!m&&m!=='season');
      ab.textContent=m?champAbout({method:m,best:best,nominate:+$('tcn').value||0,fallback:$('tcf').value,by:by,short:$('tcs').value,plusS:+$('tcps').value||0,plusPct:+$('tcpp').value||0,min:+$('tcmin').value||1,
        table:$('tctb').value.split(/[\\s,;-]+/).filter(Boolean),power:$('tcw').value==='1',drop:m==='season'?0:+$('tcdr').value||0}):''}
    [].forEach.call(tg.querySelectorAll('input,select'),function(x){x.addEventListener('input',tvis);x.addEventListener('change',tvis)});tvis();
    return function(){var m=$('tcm').value;return m?{method:m,best:$('tcb').value,nominate:$('tcn').value,fallback:$('tcf').value,by:$('tcy').value,short:$('tcs').value,
      plusS:$('tcps').value,plusPct:$('tcpp').value,min:$('tcmin').value,table:$('tctb').value,power:$('tcw').value==='1',drop:$('tcdr').value}:{off:true}}}`;

// The event page's teams: who drove for which, who counted, each team's points, nominations; the staff set the team an
// entry counts for
const EVENT_TEAMS_JS = () => `
  function nm(sid){var T=E.teams||{};return (T.names&&T.names[sid])||(E.standings.filter(function(r){return r.steamId===sid})[0]||{}).name||${tq('a driver')}}
  function teamsEv(e){var box=$('evteams');box.innerHTML='';var T=e.teams;if(!T||(!T.results.length&&!T.champ))return;
    add(box,el('h2',null,${tq('Teams')}));if(T.champ)add(box,el('p','note',champAbout(T.champ)));
    var tw=el('div','tablewrap'),t=el('table');tw.appendChild(t);box.appendChild(tw);
    var h=el('tr');add(h,el('th',null,${tq('Pos')}),el('th',null,${tq('Team')}),el('th',null,${tq('Drivers')}));if(T.nominate)h.appendChild(el('th',null,${tq('Nominated')}));
    h.appendChild(el('th','r',${tq('Points')}));t.appendChild(h);
    if(!T.results.length){var tr0=el('tr'),td0=el('td','empty',${tq('No team has a driver on it yet.')});td0.colSpan=5;tr0.appendChild(td0);t.appendChild(tr0)}
    T.results.forEach(function(x){var tr=el('tr',x.rank===1?'p1':'');add(tr,el('td','pos',x.rank?String(x.rank):''));var d=el('td','drv');tTag(d,x);add(d,x.name);tr.appendChild(d);
      var dd=el('td');x.drove.forEach(function(sid,i){if(i)add(dd,', ');add(dd,x.counted.indexOf(sid)>=0?el('b',null,nm(sid)):nm(sid))});if(!x.drove.length)dd.textContent='–';tr.appendChild(dd);
      if(T.nominate){var nd=el('td');nd.textContent=x.nominated.length?x.nominated.map(nm).join(', '):'–';
        if(T.nominationsOpen&&x.canNominate){var nb=el('button','btn ghost small',${tq('Nominate')});nb.style.marginLeft='8px';nb.onclick=function(){nominateForm(e,x)};nd.appendChild(nb)}tr.appendChild(nd)}
      tr.appendChild(el('td','r tot',x.pts==null?'–':String(x.pts)));t.appendChild(tr)});
    if(T.champ)add(box,el('p','note',${tq('In bold: the drivers who count for their team.')}));
    add(box,el('div'));box.lastChild.id='nform';add(box,el('div','msg'));box.lastChild.id='ntm';
    if(!e.me.staff||!e.standings.length)return;
    var f=el('div','stewform');f.innerHTML='<label><span>${ts('Driver')}</span><select id="etd"></select></label><label><span>${ts('Counts for')}</span><select id="ett"></select></label>';
    var b=el('button','btn ghost small',${tq('Set the team')});var r=el('div','row');r.appendChild(b);f.appendChild(r);box.appendChild(f);
    e.standings.forEach(function(x){var o=el('option',null,x.name);o.value=x.steamId;$('etd').appendChild(o)});
    var o0=el('option',null,${tq('No team')});o0.value='';$('ett').appendChild(o0);T.results.forEach(function(x){var o=el('option',null,x.name);o.value=String(x.id);$('ett').appendChild(o)});
    function cur(){var v=(T.entryTeams||{})[$('etd').value];$('ett').value=v?String(v):''}$('etd').onchange=cur;cur();
    b.onclick=function(){api('/api/events/'+id+'/entryteam',{steamId:$('etd').value,teamId:$('ett').value?+$('ett').value:null}).then(load,function(er){msg('ntm',er.message)})}}
  function nominateForm(e,x){var box=$('nform');box.innerHTML='';var f=el('div','card');f.style.margin='14px 0';box.appendChild(f);
    add(f,el('h3',null,F(${tq('Nominate for {0}')},x.name)),el('p','note',F(${tq('Up to {0} drivers: only they count for the team on this event.')},e.teams.nominate)));
    var tk=el('div','ticks');x.drivers.concat(x.nominated.filter(function(s){return x.drivers.indexOf(s)<0})).forEach(function(sid){var lb=el('label'),c=el('input');c.type='checkbox';c.value=sid;
      c.checked=x.nominated.indexOf(sid)>=0;add(lb,c,nm(sid));tk.appendChild(lb)});f.appendChild(tk);
    var r=el('div','row');r.style.marginTop='14px';var sv=el('button','btn small',${tq('Save nominations')});
    sv.onclick=function(){var ids=[].map.call(tk.querySelectorAll('input:checked'),function(c){return c.value});sv.disabled=true;
      api('/api/events/'+id+'/nominate',{teamId:x.id,steamIds:ids}).then(load,function(er){sv.disabled=false;msg('ntm',er.message)})};
    var cn=el('button','btn ghost small',${tq('Cancel')});cn.onclick=function(){box.innerHTML=''};add(r,sv,cn);f.appendChild(r)}`;

// ------------------------------------------------------------------ /e/:id
export function eventPage(id, env, meta = {}) {
  return shell(t('Event') + ' · ACR Daily', `
  <img class="banner" id="banner" alt="" hidden>
  <div class="top"><div class="kick" id="kick">${t('Event')}</div><h1 id="name"></h1><p class="about" id="rabout" hidden></p>
    <div class="facts" id="facts"></div><div class="chips" id="rules"></div>
    <p class="note" id="hidn" hidden></p>
    <div class="row" style="margin-top:18px" id="acts"></div><div class="msg" id="am"></div></div>
  <style>${EVENT_LIVE_CSS}</style><div id="live" hidden></div>
  <div class="grid" style="margin-top:26px"><div class="card"><h3>${t('How to take part')}</h3><ol class="steps" id="how"></ol></div>
    <div class="card"><h3>${t('Rules')}</h3><ol class="steps" id="rulestext"></ol></div></div>
  <h2>${t('Standings')}</h2><p class="note" id="stnote" hidden></p><div id="gtabs"></div><div class="tablewrap" id="stwrap"><table id="st"></table></div>
  <div id="evteams"></div><div id="evmatch"></div>
  <div id="stewards"></div>
  <div id="rallydc" style="margin-top:22px"></div>
  <div id="shaken"></div>
  <div id="comments"></div>
  <h2>${t('Itinerary')}</h2><p class="note" id="itnote" hidden></p><p class="note" id="itdl" hidden></p><div class="tablewrap"><table class="itin" id="itin"></table></div>`, `
  var id=${JSON.stringify(id)},E=null,GSEL='',LM=null;
  if(NARROW.addEventListener)NARROW.addEventListener('change',function(){if(E)standings(E)});
  ${EVENT_LIVE_JS()}
  ${CHAMP_JS()}${EVENT_TEAMS_JS()}${SCORING_JS()}${DISCORD_BOX_JS()}
  // a team match (a team 1V1's, a team cup's): its two teams, their lineups and scores
  function matchSec(e){var box=$('evmatch');box.innerHTML='';var M=e.match;if(!M)return;
    add(box,el('h2',null,${tq('Teams')}),el('p','note',scoringAbout(M.scoring)));matchTable(box,M.teams,M.scoring);
    add(box,el('p','note',${tq('In bold: the drivers who count for their team.')}))}
  var LEVEL={off:${tq('off')},light:${tq('light')},severe:${tq('severe')},realistic:${tq('realistic')}};
  // a shakedown before SS1 (leagues.js shakedownOf): the event's stage no 1, SD here, and SS1 is no 2
  function sdOf(e){return e.stages[0]&&e.stages[0].shakedown?1:0}
  function ssn(e,no){var d=sdOf(e);return d&&+no===1?'SD':'SS'+(no-d)}
  function load(){return api('/api/events/'+id).then(render,function(e){$('name').textContent=e.status===404?${tq('No such event')}:${tq('Event')};msg('am',e.message)})}
  function fact(k,v){var d=el('div');add(d,el('span','k',k),el('b',null,v));$('facts').appendChild(d)}
  // when a hidden event shows what it keeps (the API's revealsAt: its close and the grace for late results; a cup's match:
  // when the cup is over)
  function revealWhen(e){return e.league&&e.league.kind==='cup'?${tq('All details are shown after the cup.')}:F(${tq('All details are shown on {0}.')},FDATETIME(e.revealsAt||e.closes))}
  function render(e){E=e;document.title=e.name+' · ACR Daily';$('name').textContent=e.name;showBanner($('banner'),e.league.banner);
    // a 1V1's or a cup's match (its holder league is hidden): back to its own page, no league or season
    // (a team 1V1's: th2h, a team cup's: tcup; their pages: /team1v1, /tcup/<id>)
    var hk=['h2h','cup','th2h','tcup','live'].indexOf(e.league.kind)>=0?e.league.kind:null;if(hk)navOn(hk==='h2h'||hk==='th2h'?'1v1':hk==='live'?'ranked':'cups');
    // a rally (one event, anyone's; 0033): its maker and words, in its pink; a championship's round in the leagues' blue
    var rk=e.league.kind==='event',k=$('kick');k.innerHTML='';k.style.color=rk?'#FF7AC6':hk?'':'#5BA8FF';
    aboutText($('rabout'),rk?e.league.about:'');$('rabout').hidden=!(rk&&e.league.about);
    if(rk){var ra=el('a',null,${tq('Rally')});ra.href='/rallies';add(k,ra,' · '+F(${tq('by {0}')},e.league.owner)+' · '+TD(e.rally)+' ')}
    else{var la=el('a',null,hk==='h2h'?'1V1':hk==='th2h'?${tq('Team 1V1')}:hk==='live'&&/^cust\d+$/.test(e.league.id)?${tq('Custom event')}+' · '+e.league.name:hk==='live'?${tq('Ranked')}+' · '+e.league.name:e.league.name);la.href=hk==='live'&&/^cust\d+$/.test(e.league.id)?'/c/'+e.league.id.slice(4):hk==='h2h'?'/1v1':hk==='th2h'?'/team1v1':hk==='cup'?'/cup/'+e.league.id:hk==='tcup'?'/tcup/'+e.league.id:hk==='live'?'/ranked':'/l/'+e.league.id;
    add(k,la,' · '+(hk==='cup'?${tq('cup match')}:hk==='tcup'?${tq('team cup match')}:hk?'':(e.season?e.season.name:${tq('one-off')}))+(hk==='h2h'||hk==='th2h'||hk==='live'?'':' · ')+TD(e.rally)+' ')}
    k.appendChild(el('span','badge '+e.status,e.status==='open'?${tq('open')}:e.status==='upcoming'?${tq('upcoming')}:${tq('finished')}));
    $('facts').innerHTML='';
    if(e.ownClasses)e.ownClasses.forEach(function(k){fact(k.name,k.cars.join(', '))});
    else if(e.pickedCars)fact(${tq('Cars')},F(${tq('{0} (pick one)')},e.pickedCars.join(', ')));
    else fact(e.car?${tq('Car')}:e.carClasses?${tq('Car classes')}:${tq('Car class')},e.car||(e.carClasses?F(${tq('{0} (pick a car of one)')},e.carClasses.join(', ')):F(${tq('{0} (pick one)')},e.carClass)));
    if(e.classLock)fact(${tq('Your class this season')},e.classLock);
    if(hasLimits(e.season))fact(${tq('Daily rating')},ratingRange(e.season)+(e.ratingBar?' · '+${tq('your rating is outside these limits')}:''));
    if(e.byClass===false)fact(${tq('Results')},${tq('one table for every class')});
    fact(${tq('Stages')},(e.stages.length-sdOf(e))+(sdOf(e)?' + '+${tq('Shakedown')}:'')+' · '+P(${tqp('{0} day', '{0} days')},e.days)+' · '+km(e.lengthM));
    fact(e.status==='upcoming'?${tq('Opens')}:${tq('Opened')},when(e.opens));
    fact(e.status==='closed'?${tq('Closed')}:${tq('Closes')},when(e.closes)+(e.status==='open'?' ('+F(${tq('{0} left')},left(e.closes))+')':''));
    // (a season with a team budget: my team's credits, src/teambudget.js budgetForApp)
    if(e.budget){var bu=e.budget;fact(${tq('Team budget')},(bu.team?bu.team.name:${tq('No team')})+': '+F(${tq('{0} credits')},Math.round(bu.balance).toLocaleString('en'))+
      (bu.fee&&!bu.paid?' · '+F(${tq('entry {0}')},bu.fee.toLocaleString('en')):'')+' · '+(bu.perMin?F(${tq('repairs {0}/min')},bu.perMin.toLocaleString('en')):${tq('repairs free')})+(bu.why?' · '+bu.why:''))}
    var r=$('rules');r.innerHTML='';var R=e.rules;
    [R.damage?F(${tq('Damage {0}')},LEVEL[R.damageIntensity]):${tq('No damage')},F(${tq('Wear {0}')},LEVEL[R.wear]),F(${tq('Failures {0}')},LEVEL[R.failures]),R.respawn?${tq('Respawn on')}:${tq('No respawn')},F(${tq('Penalties {0}')},LEVEL[R.penalty]||R.penalty),${tq('Time stands still')}].concat(R.hardcore?[${tq('Hardcore Mode')}]:[]).concat(R.assists==='off'?[${tq('No driving aids')}]:[]).concat(R.camera==='cockpit'?[${tq('Cockpit only')}]:[]).concat(R.retire?[F(${tq('DNF: slowest + {0} min')},R.retire)]:[]).concat(R.splits?[${tq('Live splits')}]:[]).concat(R.ownStages?[${tq('Results up to your own stage')}]:[]).forEach(function(x){r.appendChild(el('span','chip',x))});
    if(e.season&&e.season.power&&e.season.power.length)r.appendChild(el('span','chip',F(${tq('Power Stage: SS{0}')},e.stages.length-sdOf(e))));
    if(e.hidden){var hn=hiddenNote(e.hidden);if(hn)r.appendChild(el('span','chip',${tq('Hidden until it ends')}));
      $('hidn').textContent=hn?hn+' '+(e.revealed?(e.me.staff&&!rk?${tq('The setup is visible to you because you run the championship.')}:${tq('The setup is visible to you because you created the event or have pressed DRIVE.')}):${tq('Drivers see the set-up when they press DRIVE in the app.')})+' '+revealWhen(e):'';
      $('hidn').hidden=!hn}else $('hidn').hidden=true;
    var a=$('acts');a.innerHTML='';
    if(e.me.staff){var ed=el('a','btn ghost small',${tq('Edit event')});ed.href=rk?'/rallies/new?edit='+id:'/e/'+id+'/edit';
      var cp=el('a','btn ghost small',rk?${tq('Copy as a new rally')}:${tq('Copy as the next round')});cp.href=rk?'/rallies/new?from='+id:'/l/'+e.league.id+'/new?from='+id;cp.title=${tq('A new event like this one, opening when this one closes')};
      var dl=el('button','btn danger small',${tq('Delete event')});dl.onclick=function(){if(!sure(this,F(${tq('Delete {0} and its results?')},e.name)))return;
        api('/api/events/'+id+'/delete',{}).then(function(){location.href=rk?'/rallies':'/l/'+e.league.id},function(x){msg('am',x.message)})};
      var an=el('button','btn ghost small',${tq('Message the drivers')});an.onclick=function(){announce(e)};add(a,ed,cp,an,dl)}
    if(rk&&e.league.code){var iv=el('div','row');iv.style.width='100%';var link=location.origin+'/join/'+e.league.code;     // (its maker: a private rally's link)
      add(iv,el('span','code',e.league.code));var cl=el('button','btn ghost small',${tq('Copy invite link')});
      cl.onclick=function(){navigator.clipboard.writeText(link).then(function(){msg('am',F(${tq('Copied: {0}')},link),true)})};iv.appendChild(cl);
      if(!e.league.public)add(iv,el('span','muted',e.league.hidden?${tq('Hidden: on no list, drivers join with this link or code.')}:${tq('Private: drivers need this link or code.')}));a.appendChild(iv)}
    // (its maker: the rally's own Discord posts, as a championship's)
    var dcb=$('rallydc');dcb.innerHTML='';
    if(rk&&e.league.discord){var dcc=el('div','card');discordBox(dcc,e.league,'/api/events/'+id+'/discord',load,
      ${tq('Posts to your Discord when the rally opens, a day before it closes, and the final standings. Paste a channel webhook (channel settings › Integrations › Webhooks). Keep it private.')});dcb.appendChild(dcc)}
    if(rk&&e.league.siteHook){var cmc=el('div','card');cmc.style.marginTop='12px';commentsBox(cmc,e.league,'/api/events/'+id+'/comments',load,e.commentsMode);dcb.appendChild(cmc)}
    if(rk&&e.league.siteHook){var shc=el('div','card');shc.style.marginTop='12px';siteHookBox(shc,e.league,'/api/events/'+id+'/sitehook',load,
      ${tq('Sends the rally\'s final results to your site as JSON once it closes. Your site gets a POST signed with the key below.')});dcb.appendChild(shc)}
    if(e.locked)add(a,lockBadge(),el('span','muted',${tq('Private: enter its code to drive it and see the results.')}));
    if(!e.me.signedIn)a.appendChild(steamBtn());
    else if(hk){if(e.me.member)add(a,el('span','badge upcoming',${tq('your match')}))}
    else if(rk&&e.locked)codeBox(a);
    else if(rk){if(e.league.public&&!e.me.entry)add(a,el('span','muted',${tq("Open to every driver: it is in everyone's app, under RALLIES.")}))}
    else if(!e.me.member){var jl=el('a','btn',F(e.league.public?${tq('Join {0} to take part')}:${tq('Ask to join {0} to take part')},e.league.name));jl.href='/l/'+e.league.id;a.appendChild(jl)}
    var how=$('how');how.innerHTML='';
    // (in the game: ACR DAILY's ONLINE RALLIES tab holds RALLIES, 1V1 and CUPS; ranked and custom sessions are MULTIPLAYER's)
    [${tq('Start the game from the ACR Daily app, signed in with Steam, and open ACR DAILY from its MULTIPLAYER menu.')},
     F(${tq('Find the event under {0}.')},'<b>'+(hk==='live'?${tq('MULTIPLAYER')}:${tq('ONLINE RALLIES')}+' › '+(hk==='h2h'||hk==='th2h'?'1V1':hk==='cup'||hk==='tcup'?${tq('CUPS')}:${tq('RALLIES')}))+'</b>'),
     ${tq('Press <b>DRIVE</b>, pick your car if the event lets you, then <b>START</b>: the game goes to the Service Park with the rally set up. Press START STAGE.')},
     hk==='live'?null:${tq('You can stop between stages and carry on later: <b>CONTINUE</b> on the event puts you on the next stage.')}+' '+${tq('Quit the game from a service park: the game keeps its rally only then. Otherwise it takes the rally back and you drive the stages done again (they count only once).')}].forEach(function(x){if(!x)return;var li=el('li');li.innerHTML=x;how.appendChild(li)});
    var rt=$('rulestext');rt.innerHTML='';
    [${tq('One attempt: your first start counts.')},sdOf(e)?${tq('The rally begins with a free shakedown, a stage for testing and setting up the car. Its time and damage do not count. You can skip it, and if you retire on it you continue with SS1.')}:null,${tq("The game's stage times plus penalties.")},
     ${tq('Retire, restart or drive without the app: DNF.')}+(R.retire?' '+F(${tq('A DNF stays in the results: each stage not driven counts as its slowest time + {0} min.')},R.retire):''),
     R.superrally?F(R.superrallyAs==='slowest'?${tq('Retired? You can rejoin once, at the next Service Park (SUPERRALLY on the event in the app): each stage missed counts its slowest time + {0} min.')}:${tq('Retired? You can rejoin once, at the next Service Park (SUPERRALLY on the event in the app): each stage missed counts {0} min.')},R.superrally):null,${tq('Damage carries over between service parks.')},
     R.realWeather&&R.realWeather.name?F(${tq("The weather: the real weather of {0} on the day, at each stage's start time.")},R.realWeather.name):null,
     ${tq('Finish before the event closes.')},
     hk==='h2h'?${tq('Lower total wins the stakes. No finisher or a tie: stakes back.')}:
     hk==='cup'?${tq('Lower total goes through. No finisher or a tie: the higher seed does.')}:
     hk==='th2h'||hk==='tcup'?${tq('The teams are scored as below: the drivers in their lineups only.')}+(hk==='tcup'?' '+${tq('No team with a finisher or a tie: the higher seed goes through.')}:''):
     ${tq('Stewards can add time penalties or disqualify, with a reason shown below.')}
    ].concat(e.season?[F(${tq('Season: {0}.')},e.season.name)+' '+seasonAbout(e.season)]:[]).filter(Boolean).forEach(function(x){rt.appendChild(el('li',null,x))});
    standings(e);shaken(e);teamsEv(e);matchSec(e);stewards(e);comments(e);itin(e);
    // open: the drivers on its stages live, as on the dailies; its stages hidden, on a map only for who sees them, else
    // who is on which stage (src/eventlive.js)
    if(!LM&&e.status==='open'&&!e.locked)LM=liveMap($('live'),{url:'/api/events/'+id+'/live',
      sat:function(no){return '/lab/map?event='+id+'&ss='+no},names:e.stages.map(function(s){return s.name}),on:function(){return E&&E.status==='open'}})}
  // a private rally without its code (0043): the code, then it is the driver's to drive in the app (and its results to see)
  function codeBox(a){var r=el('div','row'),inp=el('input');inp.type='text';inp.placeholder='ABCD-EFGH';inp.maxLength=12;inp.autocomplete='off';
    inp.style.width='180px';var b=el('button','btn',${tq('Enter code')});b.onclick=function(){b.disabled=true;
      api('/api/events/'+id+'/join',{code:inp.value}).then(function(){msg('am','');return load()},function(x){b.disabled=false;msg('am',x.message)})};
    inp.onkeydown=function(ev){if(ev.key==='Enter')b.click()};add(r,inp,b);a.appendChild(r)}
  // the shakedown's own results (leagues.js eventStandings): places and times of everyone who finished it, in no total
  function shaken(e){var box=$('shaken');box.innerHTML='';var R=e.shakedownResults||[];if(!R.length)return;
    add(box,el('h2',null,${tq('Shakedown')}));box.appendChild(el('p','note',${tq('Shakedown: these times do not count towards the rally.')}));
    var w=el('div','tablewrap'),t=el('table'),h=el('tr');add(h,el('th',null,${tq('Pos')}),el('th',null,${tq('Driver')}),e.car?null:el('th',null,${tq('Car')}),el('th','r',${tq('Time')}));t.appendChild(h);
    var me=e.me.entry&&e.me.entry.steamId;
    R.forEach(function(r){var tr=el('tr',r.steamId===me?'me':''),d=el('td','drv');flag(d,r.country);driverName(d,r);
      add(tr,el('td','pos',String(r.pos)),d,e.car?null:el('td','muted',r.car),el('td','r t',ms(r.totalMs)));t.appendChild(tr)});
    h.setAttribute('data-nopage','');w.appendChild(t);box.appendChild(w);paginate(t,'shaken',w)}
  function standings(e){var t=$('st');t.innerHTML='';var n=e.stages.length;
    if(e.locked){$('gtabs').innerHTML='';$('stnote').hidden=false;$('stnote').textContent=F(${tq('Drivers so far: {0}. Enter the code to see the results.')},e.drivers||0);return}
    // times hidden: the standings list who has driven which stage (✓), by name; when the times show, said over them
    var masked=!!(e.hidden&&e.hidden.times&&e.standings.length&&e.standings.every(function(r){return r.rank==null}));
    $('stnote').hidden=!masked;$('stnote').textContent=masked?${tq('The times are hidden until it ends: until then this lists who has driven which stage.')}+' '+revealWhen(e):'';
    // (in the middle of it: the results up to the viewer's own last stage, hidden.js upTo)
    if(!masked&&e.upTo!=null){$('stnote').hidden=false;$('stnote').textContent=${tq("Your results go up to the last stage you've finished. The later stages show as you drive on.")}}
    // overall, or within a class (a multi-class event) or a division
    var G=e.groups||[],g=G.filter(function(x){return x.kind+':'+x.name===GSEL})[0],rows=g?g.standings:e.standings,gt=$('gtabs');gt.innerHTML='';
    if(G.length){var tb=el('div','tabs sub');[{kind:'',name:${tq('Overall')}}].concat(G).forEach(function(x){var k=x.kind?x.kind+':'+x.name:'';
      var b=el('button','tab'+((g?GSEL:'')===k?' on':''),x.name);b.onclick=function(){GSEL=k;standings(e)};tb.appendChild(b)});gt.appendChild(tb)}
    // a phone: Pos, Driver, Total and Gap first, the stages after them, sideways under the name that stays (Total, Gap
    // and DNF were off a 360 px screen, 760 to 990 px over, nothing saying it scrolled: a UI review, Nov 2026)
    // a wider screen: Pos, Driver and Car stay at the left while the stages scroll by, Total and Gap right after them (a
    // player, 5 Dec 2026: "almost impossible to good check a more then 11 stages result table while keeping the overview")
    var phone=NARROW.matches;t.className=phone?'phone':'wide';
    // (Total and Gap with room either side, a line after Gap: "it feels a bit cramped", the same player, 5 Dec 2026)
    function row(tr,c){if(!phone){if(c.tot)c.tot.classList.add('tg');if(c.gp)c.gp.classList.add('tg','gp')}
      if(!phone)[c.pos,c.drv,c.car].forEach(function(x,i,a){if(x){x.classList.add('stk');if(i===a.length-1||!a[i+1])x.classList.add('last')}});
      (phone?[c.pos,c.drv,c.tot,c.gp,c.car].concat(c.ss):[c.pos,c.drv,c.car,c.tot,c.gp].concat(c.ss)).forEach(function(x){if(x)tr.appendChild(x)})}
    var h=el('tr');row(h,{pos:el('th',null,${tq('Pos')}),drv:el('th',null,e.crew?${tq('Driver / co-driver')}:${tq('Driver')}),car:e.car?null:el('th',null,${tq('Car')}),
      ss:e.stages.map(function(s){var th=el('th','r'+(s.cancelled||s.shakedown?' muted':''),ssn(e,s.no));th.title=(s.shakedown?${tq('Shakedown')}+(s.name?' · ':''):'')+(s.name||'')+(s.cancelled?' · '+F(${tq('cancelled: {0}')},s.cancelled.reason):'');if(s.cancelled)th.style.textDecoration='line-through';return th}),tot:el('th','r',${tq('Total')}),gp:el('th','r',${tq('Gap')})});t.appendChild(h);
    if(!rows.length){var tr=el('tr'),td=el('td','empty',e.status==='upcoming'?${tq('The event has not opened yet.')}:e.standings.length?${tq('No driver in this selection has started yet.')}:${tq('No driver has started yet.')});
      td.colSpan=5+n;tr.appendChild(td);t.appendChild(tr);return}
    var meId=e.me.entry&&e.me.entry.steamId;
    var trs=[];
    rows.forEach(function(r){var tr=el('tr',(r.rank===1?'p1':'')+(r.steamId===meId?' me':''));
      var pos=el('td','pos',r.rank?String(r.rank):'');var d=el('td','drv');
      if(r.steamId){tr._who={sid:r.steamId,tag:rowTag(r)};trs.push(tr);d.appendChild(starBtn(r.steamId,function(){if(whoMode()==='starred')standings(e)}))}
      flag(d,r.country);teamTag(d,r);driverName(d,r);
      // (a crew event: the co-driver under the driver, or alone)
      if(e.crew){var co=el('div','muted');co.style.fontSize='.88em';if(r.codriver){flag(co,r.codriver.country);var ca=el('a',null,r.codriver.name||'?');ca.href='/d/'+r.codriver.steamId;co.appendChild(ca)}else co.textContent=${tq('alone')};d.appendChild(co)}
      var car=e.car?null:el('td','muted',r.car+(e.carClasses&&!g?' · '+r.cls:''));
      var ss=r.stages.map(function(s){var td=el('td','r t'+(s&&s.pos===1?' w':''));
        if(s&&s.cancelled){add(td,'–');td.className='r t muted';td.title=${tq('cancelled by the stewards, does not count')}}
        else if(s&&s.shakedown){add(td,s.timeMs==null?'–':ms(s.timeMs));if(s.place)td.appendChild(el('small',null,'P'+s.place));td.className='r t muted';td.title=${tq('shakedown, the time does not count')}}
        else if(s&&s.retired){add(td,ms(s.totalMs));td.className='r t muted';td.appendChild(el('small','pen',${tq('DNF')}));td.title=(s.reason?s.reason+' · ':'')+${tq('not driven: the slowest time on the stage + the retirement penalty')}}
        else if(s&&s.totalMs==null){add(td,'✓');td.title=${tq('driven (times hidden until the event ends)')}}
        else if(s){add(td,ms(s.totalMs));var bits=[];if(s.penaltyMs)bits.push(pen(s.penaltyMs));if(s.pos)bits.push('P'+s.pos);
          if(s.clsPos&&!g&&r.cls)bits.push(r.cls+' P'+s.clsPos);   // (several classes: the place in its own, #119)
          if(bits.length)td.appendChild(el('small',s.penaltyMs?'pen':null,bits.join(' · ')));
          if(s.stewardMs)td.appendChild(el('small','st'+(s.stewardMs<0?' back':''),F(${tq('{0} stewards')},secs(s.stewardMs))));
          td.title=F(${tq('stage time {0}')},ms(s.timeMs))+(s.penaltyMs?' + '+F(${tq('{0} game penalty')},pen(s.penaltyMs)):'')+(s.stewardMs?' '+F(${tq('{0} from the stewards')},secs(s.stewardMs)):'')+
            (s.pos&&s.cumPos?' · '+F(${tq('P{0} on the stage, P{1} overall after it')},s.pos,s.cumPos):'')+
            (s.clsPos&&s.clsCumPos&&r.cls?' · '+F(${tq('{0}: P{1} on the stage, P{2} in the class after it')},r.cls,s.clsPos,s.clsCumPos):'')+(s.cumGapMs?' · '+F(${tq('{0} behind the best after it')},gap(s.cumGapMs)):'')}return td});
      var tot=el('td','r tot');var gp=el('td','r muted');
      // (the Gap column: gaps only; why a DNF or a DSQ, a time still hidden or so far: under the total, a UI review)
      function why(x){if(x)tot.appendChild(el('small','why',x))}
      if(r.status==='finished'&&r.totalMs==null){tot.textContent=${tq('Finished')};why(${tq('time hidden')})}
      else if(r.status==='finished'){tot.textContent=ms(r.totalMs);gp.textContent=r.gapMs==null?'':gap(r.gapMs)}
      else if(r.status==='dsq'){tot.appendChild(el('span','dnf',${tq('DSQ')}));why(r.reason)}
      else if(r.status==='dnf'&&r.classified&&r.totalMs!=null){tot.textContent=ms(r.totalMs);tot.appendChild(el('small','dnf',' '+${tq('DNF')}));gp.textContent=r.gapMs==null?'':gap(r.gapMs);why(r.reason)}
      else if(r.status==='dnf'){tot.appendChild(el('span','dnf',${tq('DNF')}));why(r.reason)}
      else{tot.appendChild(el('span','run',r.done<sdOf(e)?${tq('Shakedown next')}:F(${tq('SS{0} next')},r.done+1-sdOf(e))));if(r.done>sdOf(e)&&r.totalMs!=null)why(F(${tq('{0} so far')},ms(r.totalMs)))}
      // (not finished: the gap to the best over the stages it has driven, and which: the gaps while the event runs)
      if(r.liveGapMs!=null&&r.status!=='finished'&&r.status!=='dsq'&&!(r.status==='dnf'&&r.classified)){if(r.liveGapMs)gp.textContent=gap(r.liveGapMs);gp.appendChild(el('small',null,F(${tq('after SS{0}')},r.liveGapAfter)))}
      if(r.stewardMs&&r.status!=='dsq')tot.appendChild(el('small',null,' '+F(${tq('incl. {0} stewards')},secs(r.stewardMs))));
      row(tr,{pos:pos,drv:d,car:car,ss:ss,tot:tot,gp:gp});t.appendChild(tr)});
    h.setAttribute('data-nopage','');
    // All / My team / Starred (src/stars.js, issue #115): the rows not in it hidden, the places the overall ones
    whoBar($('stwrap'),function(){standings(e)});
    whoApply(trs,function(m,n){
      if(!n){var tr=el('tr'),td=el('td','empty',m==='team'?${tq('No drivers from your team in this event.')}:${tq('No starred drivers in this event. Use the ☆ next to a driver\'s name to add one.')});tr.setAttribute('data-nopage','');td.colSpan=5+n;tr.appendChild(td);t.appendChild(tr)}
      paginate(t,'event'+(g?GSEL:'')+m,$('stwrap'),null,function(){if(!phone)stickLeft(t)})});   // (30 a page: src/pager.js)
    if(!phone)stickLeft(t);if(!t._stuck){t._stuck=true;window.addEventListener('resize',function(){if(t.className==='wide')stickLeft(t)})}
    scrollHint($('stwrap'))}
  // the pinned columns' places: each at the left edge of its header cell (the widths follow the names in them)
  function stickLeft(t){var hs=t.rows[0]?t.rows[0].querySelectorAll('.stk'):[],at=[],x0=t.getBoundingClientRect().left;
    for(var i=0;i<hs.length;i++){hs[i].style.left='';at.push(Math.round(hs[i].getBoundingClientRect().left-x0))}
    for(var r=0;r<t.rows.length;r++){var cs=t.rows[r].querySelectorAll('.stk');for(var j=0;j<cs.length&&j<at.length;j++)cs[j].style.left=at[j]+'px'}}
  // the drivers' comments on their stages, sent from the app (src/comments.js): every one for whoever runs the event (a
  // league's owner and admins, a cup's maker), else the viewer's own
  // (#119: and, once it has closed, those open to everyone: each driver's choice, or the organizer's, e.commentsMode)
  function comments(e){var box=$('comments');box.innerHTML='';var C=e.comments||[],all=e.me.readsComments,md=e.commentsMode||'driver';if(!C.length&&!all)return;
    var mine=e.me.signedIn&&C.every(function(c){return e.me.entry&&c.steamId===e.me.entry.steamId});
    add(box,el('h2',null,all||!mine?${tq("Drivers' comments")}:${tq('Your comments')}));
    box.appendChild(el('p','note',md==='open'?${tq('Sent from the app after their stages. Everyone reads them once the event has closed.')}:
      md==='driver'?${tq('Sent from the app after their stages. Whoever runs the event reads them; the ones their drivers opened are shown to everyone once it has closed.')}:
      all?${tq('Sent from the app after their stages, for whoever runs the event: the other drivers do not see them.')}:${tq('Only you and whoever runs the event see them.')}));
    if(!C.length){box.appendChild(el('div','empty',${tq('No comments yet.')}));return}
    C.forEach(function(c){var it=el('div','decision'),d=el('div'),q=el('div','cmt','“'+c.text+'”');q.style.maxWidth='none';
      add(d,el('b',null,ssn(e,c.no+1)),' '+c.name,q,el('div','muted',when(c.updated)+(c.open&&md==='driver'?' · '+${tq('for everyone')}:'')+(c.hidden?' · '+${tq('taken down by ACR Daily')}:'')));
      it.appendChild(d);box.appendChild(it)})}
  // a mod's stages or car (src/modprints.js): which files most drove, and who drove others; only whoever runs the event gets it
  function modFiles(e,M,box){if(!M.items.length&&!M.silent.length)return;
    var ss=function(a){return a.map(function(n){return ssn(e,n)}).join(', ')},line=function(b,t,sub){var d=el('div');add(d,el('b',null,b),' '+t);if(sub)add(d,el('div','muted',sub));var it=el('div','decision');it.appendChild(d);box.appendChild(it)};
    var what=function(x){return x.state==='changed'?F(${tq("version {0}, but with changed files")},x.version):x.state==='made'?(x.version?F(${tq("version {0}, built on their PC")},x.version):${tq("built on their PC")}):
      x.version?F(${tq('version {0}')},x.version):${tq("a version we don't know")}};
    add(box,el('h3',null,${tq('Mod versions')}));
    M.items.forEach(function(x){line(x.name||${tq('mod')},what(x),ss(x.stages)+' · '+P(${tqp('{0} driver', '{0} drivers')},x.drivers))});
    M.odd.forEach(function(x){line(x.name,(x.mod||${tq('mod')})+': '+(x.state==='over'?F(${tq('has another mod that changes it: {0}')},x.by.join(', ')):what(x)),
      ss(x.stages)+(x.state!=='over'&&x.most?' · '+F(${tq('most drove {0}')},x.most):''))});
    if(M.silent.length)line(${tq('No info')},M.silent.map(function(x){return x.name+' ('+ss(x.stages)+')'}).join(', '),${tq("Their app didn't say which version they used.")});
    if(M.odd.length)add(box,el('p','note',${tq("This does not change any times. A different version can mean a different road or car. The decision is yours.")}));
    else if(M.items.length&&!M.silent.length)add(box,el('p','note',${tq('Everyone drove the same version.')}))}
  // the stewards' decisions, for everyone; the owner and admins add and take them back
  // one message to the event's drivers, into their inboxes (issue #132)
  function announce(e){var old=$('annbox');if(old){old.remove();return}
    var U='/api/events/'+id+'/announce';
    api(U,{}).then(function(j){var c=el('div','card');c.id='annbox';c.style.marginTop='14px';$('am').after(c);
      add(c,el('h3',null,${tq('Message the drivers')}),el('p','note',${tq('It goes to their ACR Daily inbox, with your name. One message an hour for an event.')}));
      var s=el('select'),names={all:${tq('All participants ({0})')},waiting:${tq('Not started yet ({0})')},running:${tq('Still driving ({0})')}};
      ['all','waiting','running'].forEach(function(g){var o=el('option',null,F(names[g],j.counts[g]));o.value=g;o.disabled=!j.counts[g];s.appendChild(o)});
      var t=el('textarea');t.maxLength=j.maxLen;t.rows=3;t.style.cssText='width:100%;margin:10px 0';t.setAttribute('aria-label',${tq('Your message')});t.placeholder=${tq('Your message')};
      var b=el('button','btn small',${tq('Send')}),m=el('div','msg');m.id='annmsg';
      if(j.wait)b.disabled=true;
      b.onclick=function(){if(!t.value.trim())return;b.disabled=true;
        api(U,{to:s.value,body:t.value}).then(function(r){c.remove();msg('am',F(${tq('Sent to {0} drivers.')},r.sent),true)},function(x){b.disabled=false;msg('annmsg',x.message)})};
      add(c,s,t,b,m);if(j.wait)msg('annmsg',F(${tq('The next message can go in {0} min.')},Math.ceil(j.wait/60000)));else t.focus()},function(x){msg('am',x.message)})}
  function stewards(e){var box=$('stewards');box.innerHTML='';var D=e.decisions||[];if(!D.length&&!e.me.staff)return;
    add(box,el('h2',null,${tq('Stewards')}));
    if(!D.length)add(box,el('div','empty',${tq('No decisions.')}));
    D.forEach(function(x){var it=el('div','decision');var d=el('div');
      // (an entry's DNF taken back, an entry retired, a stage's time set by the stewards: kept as they were decided)
      if(x.kind==='cancel'||x.kind==='uncancel'){add(d,el('b',x.kind==='cancel'?'bad':'good',x.kind==='cancel'?F(${tq('SS{0} cancelled')},x.stage-sdOf(e)):F(${tq('SS{0} counts again')},x.stage-sdOf(e))),' '+x.reason);
        add(d,el('div','muted',F(${tq('by {0}')},x.by)+(x.at?' · '+when(x.at):'')));it.appendChild(d);box.appendChild(it);return}
      var tag=x.kind==='dsq'?el('b','bad',${tq('DSQ')}):x.kind==='reinstate'?el('b','good',${tq('DNF taken back')}):
        x.kind==='replay'?el('b',null,F(${tq('SS{0} replay requested')},x.stage-sdOf(e))):
        x.kind==='retire'?el('b','bad',${tq('Retired by the stewards')}):x.kind==='settime'?el('b',null,F(${tq('SS{0} time set: {1}')},x.stage-sdOf(e),ms(x.ms))):
        el('b',x.ms<0?'good':'bad',x.stage?F(${tq('{0} on SS{1}')},secs(x.ms),x.stage-sdOf(e)):F(${tq('{0} on the total')},secs(x.ms)));
      add(d,tag,' '+x.driver+': '+x.reason);add(d,el('div','muted',F(${tq('by {0}')},x.by)+(x.at?' · '+when(x.at):'')));it.appendChild(d);
      if(e.me.staff&&(x.kind==='dsq'||x.kind==='time')){var rb=el('button','btn ghost small',x.kind==='dsq'?${tq('Reinstate')}:${tq('Take back')});rb.onclick=function(){
        (x.kind==='dsq'?api('/api/events/'+id+'/dsq',{steamId:x.steamId,remove:true}):api('/api/events/'+id+'/penalty',{remove:x.id})).then(load,function(er){msg('swm',er.message)})};it.appendChild(rb)}
      box.appendChild(it)});
    if(!e.me.staff)return;
    if(e.modFiles)modFiles(e,e.modFiles,box);
    if(!e.standings.length){add(box,el('p','note',${tq('Penalties can be given once drivers have started.')}));return}
    var f=el('div','stewform');
    f.innerHTML='<label><span>${ts('Driver')}</span><select id="pd"></select></label><label><span>${ts('Applies to')}</span><select id="ps"></select></label>'+
      '<label><span>${ts('Reason (public)')}</span><input type="text" id="pr" maxlength="200" placeholder="${ts('e.g. cut at the hairpin after split 2')}"></label>';
    var ab=el('button','btn ghost small',${tq('Add penalty')}),qb=el('button','btn danger small',${tq('Disqualify')});box.appendChild(f);
    // (who and why above; under it a time penalty, a stage's time, and the rest: each with its button beside it, all the same height)
    var two=el('div','stewtwo'),p1=el('div','stewform');p1.innerHTML='<label><span>${ts('Time penalty (s)')}</span><input type="text" id="pt" placeholder="${ts('10 or -5')}"></label>';p1.appendChild(ab);two.appendChild(p1);box.appendChild(two);
    add(box,el('div','msg'));box.lastChild.id='swm';
    e.standings.forEach(function(r){var o=el('option',null,r.name+(r.status==='dsq'?' ('+${tq('DSQ')}+')':''));o.value=r.steamId;$('pd').appendChild(o)});
    var o0=el('option',null,${tq('The total')});o0.value='';$('ps').appendChild(o0);
    e.stages.forEach(function(s){if(s.shakedown)return;var o=el('option',null,ssn(e,s.no)+' · '+s.name);o.value=String(s.no);$('ps').appendChild(o)});
    ab.onclick=function(){api('/api/events/'+id+'/penalty',{steamId:$('pd').value,stage:$('ps').value,seconds:$('pt').value.replace(',','.'),reason:$('pr').value})
      .then(load,function(er){msg('swm',er.message)})};
    qb.onclick=function(){var nm=$('pd').options[$('pd').selectedIndex].text;if(!sure(this,F(${tq('Disqualify {0} from {1}? The reason is shown to everyone.')},nm,e.name)))return;
      api('/api/events/'+id+'/dsq',{steamId:$('pd').value,reason:$('pr').value}).then(load,function(er){msg('swm',er.message)})};
    // DNFs (24 Nov 2026): take a DNF back (the driver goes on from their next stage, the app with the car as it finished
    // the stage before), retire an entry, or set a stage's time (a finish the game lost: the entry moves on; or a
    // counted time corrected). The same driver, stage and reason fields; the time and its penalty below.
    var f2=el('div','stewform t2');f2.innerHTML='<label><span>${ts('Stage time (m:ss.sss)')}</span><input type="text" id="pst" placeholder="4:12.345"></label>'+
      '<label><span>${ts('Its penalty (s)')}</span><input type="text" id="psp" placeholder="0"></label>';
    var bt2=el('div','stewacts');var rb2=el('button','btn ghost small',${tq('Take back DNF')}),tb2=el('button','btn ghost small',${tq('Set stage time')}),
      xb2=el('button','btn danger small',${tq('Retire (DNF)')}),yb2=el('button','btn ghost small',${tq('Request the replay')});f2.appendChild(tb2);add(bt2,yb2,rb2,xb2,qb);
    // a stage cancelled for everyone (issue #117): the stage picked above, the reason; again: it counts again
    var cb2=el('button','btn danger small',${tq('Cancel the stage')});add(bt2,cb2);
    cb2.onclick=function(){var no=+$('ps').value;if(!no){msg('swm',${tq('Pick the stage to cancel.')});return}
      var on=!!(e.stages[no-1]&&e.stages[no-1].cancelled);
      if(!sure(this,on?F(${tq('Count SS{0} again for everyone?')},no-sdOf(e)):F(${tq('Cancel SS{0} for all drivers? No times on this stage will count, and drivers currently on it can continue. The reason is public.')},no-sdOf(e))))return;
      api('/api/events/'+id+'/steward',{op:on?'uncancel':'cancel',stage:no,reason:$('pr').value}).then(load,function(er){msg('swm',er.message)})};
    $('ps').onchange=function(){var s=e.stages[(+$('ps').value)-1];cb2.textContent=s&&s.cancelled?${tq('Count the stage again')}:${tq('Cancel the stage')}};two.appendChild(f2);box.insertBefore(bt2,$('swm'));
    // (REPLAYS, src/replays.js: the driver's app sends that stage's replay by itself; the ones sent listed under)
    yb2.onclick=function(){if(!$('ps').value){msg('swm',${tq('Pick the stage the time is for.')});return}
      api('/api/events/'+id+'/steward',{steamId:$('pd').value,reason:$('pr').value||'stewards\\' check',op:'replay',stage:+$('ps').value})
        .then(function(r){if(r&&r.code)location.href='/r/'+r.code;else load()},function(er){msg('swm',er.message)})};
    fetch('/api/replays/event/'+id,{credentials:'same-origin'}).then(function(r){return r.ok?r.json():null}).then(function(j){
      if(!j||!j.replays||!j.replays.length)return;var rl=el('div','decision');add(rl,el('b',null,${tq('Replays sent')}));
      j.replays.forEach(function(x){var a=el('a',null,' '+x.name+' · '+ssn(e,x.stage)+' · '+(x.verdict==='clean'?${tq('clean')}:${tq('needs review')}));a.href='/r/'+x.code;add(rl,el('div',null,a))});
      box.insertBefore(rl,f)});
    function stw(body){return api('/api/events/'+id+'/steward',Object.assign({steamId:$('pd').value,reason:$('pr').value},body)).then(load,function(er){msg('swm',er.message)})}
    function parseT(s){var m=/^\\s*(?:(\\d+):)?(\\d+(?:[.,]\\d+)?)\\s*$/.exec(s||'');return m?Math.round(((+(m[1]||0))*60+parseFloat(m[2].replace(',','.')))*1000):NaN}
    rb2.onclick=function(){stw({op:'reinstate'})};
    xb2.onclick=function(){var nm=$('pd').options[$('pd').selectedIndex].text;if(!sure(this,F(${tq('Retire {0} from {1} (DNF)? The reason is shown to everyone.')},nm,e.name)))return;stw({op:'retire'})};
    tb2.onclick=function(){if(!$('ps').value){msg('swm',${tq('Pick the stage the time is for.')});return}
      var t=parseT($('pst').value);if(!(t>0)){msg('swm',${tq('Give the stage time as m:ss.sss')});return}
      stw({op:'time',stage:+$('ps').value,timeMs:t,penaltyMs:Math.round((parseFloat(($('psp').value||'0').replace(',','.'))||0)*1000)})};
    e.standings.forEach(function(r,i){if(r.status==='dnf')$('pd').options[i].text+=' ('+${tq('DNF')}+')'})}
  // a hidden event: a column that is hidden for every stage goes, and one line over the table says what and until when
  // (it said Hidden in every cell, six times a stage: a UI review, Nov 2026)
  function itin(e){var t=$('itin');t.innerHTML='';var S=e.stages,none=function(k){return S.length&&S.every(function(s){return s[k]==null})};
    var noName=none('name'),noLen=none('lengthM'),noTime=none('time'),noWx=none('weatherLabel'),gone=[];
    if(noName)gone.push(${tq('stage names')});if(noLen)gone.push(${tq('lengths')});if(noTime)gone.push(${tq('start times')});if(noWx)gone.push(${tq('weather')});
    // (a copy to change: the itinerary and settings in the importer's template; not while it hides them)
    var dlp=$('itdl');dlp.innerHTML='';dlp.hidden=!(e.revealed!==false&&!e.locked&&!gone.length&&S.length);
    if(!dlp.hidden)add(dlp,${tq('Copy this event: download it as a spreadsheet, change what you like, and import it as a new event.')}+' ',sheetLinks('/api/events/'+id+'/sheet'));
    // (a cancelled stage: whether it still has to be driven, issue #126: not with only cancelled ones after it)
    var off=function(s){return!!s.cancelled},left=S.length;while(left&&off(S[left-1]))left--;
    var notes=gone.length?[F(${tq('Hidden for now: {0}.')},gone.join(', '))+' '+revealWhen(e)]:[];
    S.forEach(function(s,k){if(off(s))notes.push(F(k<left?${tq('SS{0} is cancelled and does not count. The game cannot skip it, so please drive it or retire on it, then continue.')}:${tq('SS{0} is cancelled and does not have to be driven.')},s.no-sdOf(e)))});
    $('itnote').hidden=!notes.length;$('itnote').textContent=notes.join(' ');
    var cols=1+(noName?0:1)+(noLen?0:1)+(noTime?0:1)+(noWx?0:1);
    var h=el('tr');h.appendChild(el('th',null,''));if(!noName)h.appendChild(el('th',null,${tq('Stage')}));if(!noLen)h.appendChild(el('th','r',${tq('Length')}));
    if(!noTime)h.appendChild(el('th','r',${tq('Start')}));if(!noWx)h.appendChild(el('th',null,${tq('Weather')}));if(cols>1)t.appendChild(h);
    // (the shakedown: day 0, before the rally's own first day; the user, 1 Jan 2027)
    var day=-1;S.forEach(function(s){var d=s.shakedown?0:s.day;if(d!==day){day=d;var tr=el('tr','day'),td=el('td',null,F(${tq('Day {0}')},day));td.colSpan=cols;tr.appendChild(td);t.appendChild(tr)}
      if(s.service){var sp=el('tr','sp'),pk={short:30,long:90}[s.zone],td2=el('td',null,${tq('Service park')}+(pk?' · '+F(${tq('{0} min')},pk):''));td2.colSpan=cols;sp.appendChild(td2);t.appendChild(sp)}
      var ps=e.season&&e.season.power&&e.season.power.length&&s.no===S.length?' ('+${tq('Power Stage')}+')':'';
      var tr2=el('tr');tr2.appendChild(el('td','pos',(s.shakedown?${tq('Shakedown')}:ssn(e,s.no))+(noName?ps:'')));if(!noName)tr2.appendChild(el('td','drv',hid(s.name)+ps));
      if(!noLen)tr2.appendChild(el('td','r',km(s.lengthM)));if(!noTime)tr2.appendChild(el('td','r',hid(s.time)));if(!noWx)tr2.appendChild(el('td',null,hid(s.weatherLabel==null?null:TD(s.weatherLabel)+(s.turnsToLabel?' → '+TD(s.turnsToLabel):'')+(s.road?' · '+TD(s.road.label):''))));t.appendChild(tr2)})}
  account().then(load);
  `, env, meta);
}

// ------------------------------------------------------------------ the event builder (shared)
// What an event races, as a form: its location, car or class, settings and itinerary (days, stages, service parks,
// weather, start times), and as asked its name, season and opening/closing time. A league's event (below), a
// head-to-head's challenge and a cup's matches (src/socialpages.js) are made with it. In a page's script:
//   var B=eventBuilder(box,{cat (GET /api/catalog), state: S, name: false | {label, placeholder, optional}, seasons: [...] | null,
//     window: true | false, windowNote, limited, multi (several classes offered: a league's event),
//     shakedown (it may open with one), basics: function(section) and basicsCheck, basicsSum (the page's own fields beside the name),
//     before: [step...], more: [step...] (the page's own steps, before the event's and after them: src/steps.js), edit (starts at the
//     last look), imp (the importer's box: beside the first step, and where a file led to), send: {label, fn}, msg}); B.draw();
// It is a few steps with Back and Next (src/steps.js), the last one a look at all of it; an event drivers have started (limited) has
// so little left to change that it stays one page. S holds the form ({name, rally, carMode, car, carClass, rules, days: [[{track, time,
// weather, service}]], opens, closes, seasonId, hide: {weather, times, stages}}; what is missing gets the defaults, everything hidden for
// hide); B.body() is the event as the API takes it (checkEvent); B.load(event) puts one from a sheet in and goes to the last look.
// builderFrom(S, event) fills S from an event of the API.
export const BUILDER_JS = () => `${STEPS_JS()}
function pad(n){return String(n).padStart(2,'0')}
function localInput(t){var d=new Date(t);return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+'T'+pad(d.getHours())+':'+pad(d.getMinutes())}
function opt(sel,v,t,cur){var o=el('option',null,t);o.value=v;if(v===cur)o.selected=true;sel.appendChild(o)}
function builderFrom(S,x){S.rally=x.rally;var own=x.ownClasses||x.classes;S.carMode=x.car?'car':own?'own':x.pickedCars?'cars':x.carClasses?'classes':'class';S.car=x.car||'';
  S.own=(own||[]).map(function(k){return{name:k.name,cars:k.cars.slice()}});S.cars=own?[]:(x.pickedCars||[]).slice();S.byClass=x.byClass!==false;
  S.carClass=x.carClasses?x.carClasses[0]:x.carClass||'';S.carClasses=(x.carClasses||[]).slice();S.rules=x.rules;
  S.days=[];x.stages.forEach(function(s){while(S.days.length<s.day)S.days.push([]);S.days[s.day-1].push({track:s.track,time:s.time,weather:s.weather,turnsTo:s.turnsTo||null,road:s.road&&(s.road.id||s.road)||null,service:s.service,shakedown:!!s.shakedown})});
  // (what it hides, as its maker set it: a copy came up with all three ticked whatever the source hid, Timo 21 Nov 2026)
  var hs=x.hideSet||x.hidden;if(hs)S.hide={weather:!!hs.weather,times:!!hs.times,stages:!!hs.stages}}
var LEVELS={off:${tq('off')},light:${tq('light')},severe:${tq('severe')},realistic:${tq('realistic')}};
// a labelled field, with a line under it if it needs one; one of a few, each with a line of its own; a box to tick
function bField(p,label,node,hint){var l=el('label');add(l,el('span',null,label),node);if(hint)l.appendChild(el('small',null,hint));p.appendChild(l);return l}
function bPick(p,name,list,cur,set,off){list.forEach(function(x){if(!x)return;var l=el('label','op'+(off&&x[0]!==cur?' off':'')),i=el('input'),s=el('span',null,x[1]);i.type='radio';i.name=name;i.value=x[0];i.checked=x[0]===cur;i.disabled=!!off&&x[0]!==cur;
  i.onchange=function(){set(x[0])};if(x[2])s.appendChild(el('small',null,x[2]));add(l,i,s);p.appendChild(l)})}
function bTick(p,label,hint,on,set,off){var l=el('label','tk'),i=el('input'),s=el('span',null,label);i.type='checkbox';i.checked=!!on;i.disabled=!!off;i.onchange=function(){set(i.checked)};if(hint)s.appendChild(el('small',null,hint));add(l,i,s);p.appendChild(l);return i}
function bAsk(p,text,hint){var q=el('div','q',text);if(hint)q.appendChild(el('small',null,hint));p.appendChild(q)}
function eventBuilder(box,o){var CAT=o.cat,S=o.state,limited=!!o.limited;
  // (the stages may come from several locations, checkEvent: S.rally is the one new stages are taken from)
  function rally(){return CAT.rallies.filter(function(r){return r.name===S.rally})[0]}
  function placeOf(track){return CAT.rallies.filter(function(r){return r.stages.some(function(s){return s.track===track})})[0]}
  function stageOf(track){var r=placeOf(track);return r?r.stages.filter(function(s){return s.track===track})[0]:null}
  // the shakedown (rallies and championship events: o.shakedown): the first stage of day 1, by its flag
  function sdn(){var x=S.days&&S.days[0]&&S.days[0][0];return x&&x.shakedown?1:0}
  function noSd(){if(sdn()&&!o.shakedown){S.days[0].shift();if(S.days[0][0])S.days[0][0].service=true}}
  noSd();
  if(!rally()){var f0=(S.days||[]).reduce(function(a,d){return a.concat(d)},[])[0];S.rally=(f0&&placeOf(f0.track)||{}).name||''}
  function newStage(day){var st=rally().stages,used=S.days.reduce(function(a,d){return a.concat(d)},[]).map(function(x){return x.track});
    var free=st.filter(function(s){return used.indexOf(s.track)<0})[0]||st[0];var last=day.length?day[day.length-1].time:'08:00';
    var h=Math.min(22,parseInt(last,10)+(day.length?2:0));return{track:free?free.track:'',time:pad(h)+':'+last.slice(3),weather:'Clear',service:false}}
  function fresh(){S.days=[[newStage([])]];S.days[0][0].service=true}
  if(!S.rally)S.rally='Wales';if(!S.carMode)S.carMode='car';
  if(!S.rules)S.rules=Object.assign({},CAT.rules.defaults);
  if(!S.car)S.car=CAT.cars[0].name;if(!S.carClass)S.carClass=CAT.classes[0].cls;if(!S.carClasses)S.carClasses=[];
  if(!S.cars)S.cars=[];if(!S.own)S.own=[];if(S.byClass==null)S.byClass=true;
  if((S.carMode==='classes'||S.carMode==='cars'||S.carMode==='own')&&!o.multi)S.carMode='class';
  if(!S.hide)S.hide={weather:true,times:true,stages:true};   // (src/hidden.js: the default for every new event)
  if(!S.days||!S.days.some(function(d){return d.length})){S.days=[[]];fresh()}
  // ---- its parts, a step each
  // its name, its season and when it is open, with the page's own beside them (o.basics)
  function basics(b){var top=el('div','twocol');b.appendChild(top);
    if(o.name!==false){var nm=o.name||{},nl=el('label'),ni=el('input');add(nl,el('span',null,nm.label||${tq('Name')}));
      ni.type='text';ni.id='fn';ni.maxLength=60;ni.placeholder=nameHint()||${tq('e.g. Round 3: Rally Wales')};ni.value=S.name||'';
      ni.oninput=function(){S.name=this.value};nl.appendChild(ni);top.appendChild(nl)}
    if(o.seasons){var sl=el('label');sl.innerHTML='<span>${ts('Season')}</span>';var ss=el('select');
      o.seasons.forEach(function(s){opt(ss,String(s.id),s.name,S.seasonId)});
      opt(ss,'new',o.seasons.length?${tq('New season')}:${tq('Season 1')},S.seasonId);
      opt(ss,'',${tq('None, this is a one-off')},S.seasonId);ss.onchange=function(){S.seasonId=this.value};add(sl,ss,el('small',null,${tq('You can change how points work on the championship page.')}));b.appendChild(sl)}
    if(o.window){var w=el('div','twocol');w.innerHTML='<label><span>${ts('Opens')}</span><input type="datetime-local" id="fo"></label><label><span>${ts('Closes')}</span><input type="datetime-local" id="fc"></label>';b.appendChild(w);
      $('fo').value=localInput(S.opens);$('fc').value=localInput(S.closes);
      $('fo').onchange=function(){S.opens=new Date(this.value).getTime()};$('fc').onchange=function(){S.closes=new Date(this.value).getTime()};
      add(b,el('small',null,${tq('Times are in your time zone.')}+(o.windowNote?' '+o.windowNote:'')))}
    if(o.basics)o.basics(b)}
  function basicsCheck(){var n=String(S.name||'').trim();
    if(o.name!==false&&!(o.name&&o.name.optional)&&n.length<3)return [${tq('Enter a name with at least 3 characters.')},$('fn')];
    if(o.window){if(!(S.opens>0&&S.closes>0))return [${tq('Choose when it opens and closes.')},$(S.opens>0?'fc':'fo')];
      if(S.closes<=S.opens)return [${tq('The closing time has to be after the opening time.')},$('fc')];
      if(S.closes-S.opens>CAT.limits.windowDays*86400000)return [F(${tq('an event is open for at most {0} days')},CAT.limits.windowDays),$('fc')];
      if(S.closes<Date.now()+3600000)return [${tq('the event must stay open for at least another hour')},$('fc')]}
    return o.basicsCheck&&o.basicsCheck()}
  function basicsSum(){var a=[],n=String(S.name||'').trim();if(o.window)a.push(when(S.opens)+' – '+when(S.closes));
    if(o.seasons)a.push(S.seasonId===''?${tq('One-off')}:S.seasonId==='new'?${tq('A new season')}:(o.seasons.filter(function(x){return String(x.id)===S.seasonId})[0]||{}).name||'');
    if(o.basicsSum)a.push(o.basicsSum());return [n||nameHint(),a.filter(Boolean).join(' · ')]}
  function nameHint(){var x=o.name&&o.name.placeholder;return (typeof x==='function'?x():x)||''}
  // the stages: where new ones come from, the weather, the itinerary
  function stages(b){var top=el('div','twocol');b.appendChild(top);
    var rl=el('label'),rs=el('select');add(rl,el('span',null,${tq('Location')}));rs.id='fr';rl.appendChild(rs);top.appendChild(rl);
    // (a community place some app can't drive yet: the first that can, 14 Dec 2026, leagues.js eventAppOf)
    CAT.rallies.forEach(function(r){opt(rs,r.name,TD(r.name)+(r.surface?' ('+TD(r.surface).toLowerCase()+')':'')+(r.community?' · '+${tq('Community tracks')}+
      (r.minApp&&r.minApp!==${JSON.stringify(COMMUNITY_EVENTS_APP)}?' (ACR Daily '+r.minApp+')':''):''),S.rally)});
    // (where new stages come from; the itinerary kept, unless it is still the one stage a new event starts with)
    rs.onchange=function(){var all=S.days.reduce(function(a,d){return a.concat(d)},[]),only=all.length===1&&!S.touched;
      S.rally=this.value;if(only)fresh();draw()};
    realWx(top);days(b);summary()}
  function mins(x){var m=/^(\\d{1,2}):(\\d{2})/.exec(x||'');return m?+m[1]*60+ +m[2]:null}
  function stagesCheck(){var st=flat(),sd=sdn(),bad='',ss=function(k){return k<sd?${tq('Shakedown')}:'SS'+(k+1-sd)};
    if(S.rules.realWeather&&!S.rules.realWeather.name)return ${tq('pick the place for the real weather')};
    if(st.length-sd>CAT.limits.stages)return F(${tq('at most {0} stages')},CAT.limits.stages);
    if(S.days.some(function(d,i){return d.length-(i?0:sd)>CAT.limits.stagesPerDay}))return F(${tq('at most {0} stages a day')},CAT.limits.stagesPerDay);
    if(sd&&st.length<2)return ${tq('add a stage after the shakedown')};
    if(sd&&st.slice(1).some(function(x){return x.track===st[0].track}))return ${tq("the shakedown: pick a stage the rally doesn't use")};
    st.forEach(function(x,k){if(bad)return;var p=st[k-1];if(mins(x.time)===null)bad=F(${tq('{0}: the start time is HH:MM')},ss(k));
      else if(p&&k!==sd&&p.day===x.day&&mins(x.time)<=mins(p.time))bad=F(${tq('{0} starts after {1} on the same day')},ss(k),ss(k-1))});return bad}
  function stagesSum(){var st=flat(),m=0,at=[];st.forEach(function(x){var g=stageOf(x.track),p=placeOf(x.track);if(g&&!x.shakedown)m+=g.lengthM;if(p&&at.indexOf(TD(p.name))<0)at.push(TD(p.name))});
    var rw=S.rules.realWeather;return [P(${tqp('{0} stage', '{0} stages')},st.length-sdn())+' · '+P(${tqp('{0} day', '{0} days')},S.days.length)+' · '+km(m),
      at.join(', ')+(sdn()?' · '+${tq('Shakedown')}:'')+(rw&&rw.name?' · '+${tq('Real weather')}+': '+rw.name:'')]}
  // the car
  function cars(b){bAsk(b,${tq('Which cars are allowed?')});
    var rd=el('div','radio');rd.innerHTML='<label><input type="radio" name="cm" value="car"><span>${ts('One car')}</span></label><label><input type="radio" name="cm" value="class"><span>${ts('One class')}</span></label>'+
      (o.multi?'<label><input type="radio" name="cm" value="classes"><span>${ts('Several classes')}</span></label>'+
        '<label><input type="radio" name="cm" value="cars"><span>${ts('Specific cars')}</span></label><label><input type="radio" name="cm" value="own"><span>${ts('Your own classes')}</span></label>':'');b.appendChild(rd);
    [].forEach.call(document.querySelectorAll('input[name=cm]'),function(x){x.checked=x.value===S.carMode;x.onchange=function(){S.carMode=this.value;draw()}});
    var mods=CAT.modCars||[],every=CAT.cars.concat(mods),modWord=function(c){return c.members?c.name+' · '+${tq('supporters only')}:c.name};
    var carsOf=function(k){return CAT.cars.filter(function(c){return c.cls===k}).map(function(c){return c.name}).join(', ')};
    if(S.carMode==='classes'){var ck=el('div','classes');b.appendChild(ck);
      CAT.classes.forEach(function(k){var l=el('label','sp'),cb=el('input');cb.type='checkbox';cb.checked=S.carClasses.indexOf(k.cls)>=0;
        cb.onchange=function(){S.carClasses=CAT.classes.map(function(x){return x.cls}).filter(function(c){return c===k.cls?cb.checked:S.carClasses.indexOf(c)>=0})};
        add(l,cb,el('b',null,k.cls),' ('+k.group+'): '+carsOf(k.cls));ck.appendChild(l)});byClassBox(b)}
    // (#119: "RWD without the Audi": the exact cars, by class; their classes follow from them)
    else if(S.carMode==='cars'){var cl=el('div','classes');b.appendChild(cl);
      CAT.classes.concat(mods.length?[{cls:mods[0].cls,group:${tq('mod')}}]:[]).forEach(function(k){var cs2=every.filter(function(c){return c.cls===k.cls});if(!cs2.length)return;
        var hd=el('div');hd.style.marginTop='6px';add(hd,el('b',null,k.cls),' ('+k.group+')');cl.appendChild(hd);
        cs2.forEach(function(c){var l=el('label','sp'),cb=el('input');cb.type='checkbox';cb.checked=S.cars.indexOf(c.name)>=0;
          cb.onchange=function(){S.cars=every.map(function(x){return x.name}).filter(function(n){return n===c.name?cb.checked:S.cars.indexOf(n)>=0});draw()};
          add(l,cb,modWord(c));cl.appendChild(l)})});
      var many=[];every.forEach(function(c){if(S.cars.indexOf(c.name)>=0&&many.indexOf(c.cls)<0)many.push(c.cls)});
      if(many.length>1)byClassBox(b)}
    // (their maker's own classes, any cars together, the community's too: the user, 27 Dec 2026)
    else if(S.carMode==='own'){while(S.own.length<2)S.own.push({name:F(${tq('Class {0}')},S.own.length+1),cars:[]});
      var og=el('div','twocol');b.appendChild(og);S.own.forEach(function(k,i){var n=el('input');n.type='text';n.maxLength=20;n.value=k.name;n.onchange=function(){k.name=this.value.trim();draw()};
        var lb=bField(og,F(${tq('Class {0}')},i+1),n);if(S.own.length>2){var x=el('button','btn ghost small',${tq('Remove')});x.type='button';x.onclick=function(){S.own.splice(i,1);draw()};lb.appendChild(x)}});
      if(S.own.length<8){var more=el('button','btn ghost small',${tq('Add a class')});more.type='button';more.style.marginTop='10px';more.onclick=function(){S.own.push({name:F(${tq('Class {0}')},S.own.length+1),cars:[]});draw()};b.appendChild(more)}
      bAsk(b,${tq('Which class is each car in?')});var ol=el('div','classes');b.appendChild(ol);
      every.forEach(function(c){var l=el('label','sp'),s=el('select'),at=-1;S.own.forEach(function(k,i){if(k.cars.indexOf(c.name)>=0)at=i});
        opt(s,'-1',${tq('Not allowed')},String(at));S.own.forEach(function(k,i){opt(s,String(i),k.name||String(i+1),String(at))});s.setAttribute('aria-label',c.name);
        s.onchange=function(){var to=+this.value;S.own.forEach(function(k,i){k.cars=k.cars.filter(function(n){return n!==c.name});if(i===to)k.cars.push(c.name)})};
        s.style.width='auto';add(l,s,el('b',null,modWord(c)),' · '+c.cls);ol.appendChild(l)});byClassBox(b)}
    else{var cs=el('select');bField(b,S.carMode==='car'?${tq('Car')}:${tq('Class')},cs,S.carMode==='car'?'':${tq('Each driver picks any car from this class.')});
      if(S.carMode==='car'){CAT.cars.forEach(function(c){opt(cs,c.name,c.name+' · '+c.cls,S.car)});
        // (the drivers' cars in the pool, src/mods.js: every driver installs it first)
        mods.forEach(function(c){opt(cs,c.name,c.name+' · '+c.cls+(c.members?' · '+${tq('supporters only')}:''),S.car)});cs.onchange=function(){S.car=this.value;summary()}}
      else{CAT.classes.forEach(function(k){opt(cs,k.cls,k.cls+' ('+k.group+'): '+carsOf(k.cls),S.carClass)});cs.onchange=function(){S.carClass=this.value}}}
  }
  function carsCheck(){if(S.carMode==='own'&&S.own.some(function(k){return !k.name||!k.cars.length}))return ${tq('Give each class a name and at least one car.')};
    if(S.carMode==='classes'&&!S.carClasses.length||S.carMode==='cars'&&!S.cars.length||S.carMode==='car'&&!S.car)return ${tq('Choose at least one car or class.')}}
  function carsSum(){return S.carMode==='car'?[S.car,'']:S.carMode==='cars'?[S.cars.join(', '),'']:S.carMode==='own'?[S.own.map(function(k){return k.name}).join(', '),S.own.map(function(k){return k.cars.join(', ')}).join(' · ')]:S.carMode==='classes'?[S.carClasses.join(', '),'']:[S.carClass,'']}
  function rulesSum(){var R=S.rules,L=function(x){return LEVELS[x]||x};
    return [R.hardcore?${tq('Hardcore Mode')}:[R.damage?F(${tq('Damage {0}')},L(R.damageIntensity)):${tq('No damage')},F(${tq('Wear {0}')},L(R.wear)),F(${tq('Failures {0}')},L(R.failures)),F(${tq('Penalties {0}')},L(R.penalty))].join(' · '),
      [R.respawn?${tq('Respawn on')}:${tq('No respawn')}].concat(R.assists==='off'?[${tq('No driving aids')}]:[],R.camera==='cockpit'?[${tq('Cockpit only')}]:[],R.retire?[F(${tq('DNF: slowest + {0} min')},R.retire)]:[],
        R.superrally?[R.superrallyAs==='slowest'?F(${tq('Back in: slowest + {0} min')},R.superrally):F(${tq('Back in: {0} min a stage')},R.superrally)]:[]).join(' · ')]}
  function seeSum(){var H=S.hide,hid=[H.stages?${tq('Stages')}:'',H.weather?${tq('Weather')}:''].filter(Boolean),R=S.rules;
    return [F(${tq('Results: {0}')},(R.ownStages?${tq('Stage by stage')}:H.times?${tq('When the event is over')}:${tq('Immediately')}))+(R.splits?' · '+${tq('Live splits')}:''),
      hid.length?F(${tq('Hidden until a driver starts: {0}')},hid.join(', ')):'']}
  var W=null,LAND=false;
  function draw(){if(!limited){if(!W)W=wizard();W.draw();return}
    // (drivers have started it: what is left to change, on one page)
    var b=box;b.innerHTML='';b.classList.add('wiz');add(b,el('p','note',${tq('Drivers have already started, so only these can change. You can move the closing time later, not earlier.')}));basics(b);if(o.window)$('fo').disabled=true;hiding(b);
    (o.more||[]).forEach(function(s){add(b,el('h3',null,s.title));s.draw(b)});
    var sv=el('button','btn',o.send.label);sv.style.marginTop='22px';sv.onclick=o.send.fn;b.appendChild(sv);add(b,el('div','msg'));b.lastChild.id=o.msg}
  function wizard(){return stepper(box,{msg:o.msg,edit:o.edit,send:o.send,
    steps:(o.before||[]).concat([
      {id:'basics',name:${tq('Details')},title:${tq('Details')},draw:basics,check:basicsCheck,sum:basicsSum,skip:function(){return o.name===false&&!o.window&&!o.seasons}},
      {id:'stages',name:${tq('Stages')},title:${tq('Stages')},draw:stages,check:stagesCheck,sum:stagesSum},
      {id:'car',name:${tq('Cars')},title:${tq('Cars')},draw:cars,check:carsCheck,sum:carsSum},
      {id:'rules',name:${tq('Rules')},title:${tq('Rules')},draw:rules,check:rulesCheck,sum:rulesSum},
      {id:'see',name:${tq('Visibility')},title:${tq('Visibility')},draw:results,sum:seeSum}],o.more||[]),
    look:{name:${tq('Review')},title:${tq('Review')},draw:cautions},
    // (the importer: beside the first step, and with what it says where its file led to)
    onshow:function(id,first){if(o.imp)o.imp.hidden=!(first||LAND)}})}
  // several classes: their results split by class, or all in one table (#119)
  function byClassBox(b){bTick(b,${tq('Separate results for each class')},'',S.byClass!==false,function(on){S.byClass=on})}
  // what the drivers don't see until it ends (src/hidden.js), so nobody practises it beforehand
  // (what: the event has started, so what is hidden can be shown but nothing more hidden)
  function hiding(b){bAsk(b,${tq('Hidden from drivers')},${tq('You can show these now, but not hide anything else.')});
    [['stages',${tq('Stages')}],['weather',${tq('Weather')}],['times',${tq('Results')}]].forEach(function(x){bTick(b,x[1],'',S.hide[x[0]],function(on){S.hide[x[0]]=on},!S.hide[x[0]])})}
  function level(x){var s=LEVELS[x]||String(x);return s.charAt(0).toUpperCase()+s.slice(1)}
  function sel(p,label,key,values,names,hint){var s=el('select'),cur=S.rules[key]!=null?String(S.rules[key]):String(values[0]);values.forEach(function(v,i){opt(s,v,names?names[i]:level(v),cur)});
    s.onchange=function(){S.rules[key]=this.value==='true'?true:this.value==='false'?false:this.value;draw()};bField(p,label,s,hint)}
  function mins0(p,label,key,none,some,hint){var s=el('select');(key==='retire'?[0,1,2,5,10,15,30]:[0,5,10,15,30]).forEach(function(m){opt(s,String(m),m?F(some,m):none,String(S.rules[key]||0))});
    s.onchange=function(){var m=+this.value;if(m)S.rules[key]=m;else delete S.rules[key]};bField(p,label,s,hint)}
  function rules(b){var g=el('div','twocol'),R=S.rules;b.appendChild(g);
    sel(g,${tq('Hardcore Mode')},'hardcore',['false','true'],[${tq('Off')},${tq('On')}],${tq('Sets damage, wear, failures and penalties to Realistic.')});
    if(R.hardcore)Object.assign(R,{damage:true,damageIntensity:'realistic',wear:'realistic',failures:'realistic',penalty:'realistic'});
    else{var ds=el('select');['off','light','severe','realistic'].forEach(function(v){opt(ds,v,level(v),R.damage?R.damageIntensity||'light':'off')});
      ds.onchange=function(){R.damage=this.value!=='off';if(R.damage)R.damageIntensity=this.value};bField(g,${tq('Damage')},ds,${tq('Can be repaired in service parks.')});
      sel(g,${tq('Tyre and car wear')},'wear',CAT.rules.levels);sel(g,${tq('Mechanical failures')},'failures',CAT.rules.levels);
      sel(g,${tq('Penalties')},'penalty',CAT.rules.penalty,null,${tq('For cutting corners, respawning and jump starts.')})}
    sel(g,${tq('Respawning')},'respawn',['true','false'],[${tq('Allowed')},${tq('Not allowed')}]);
    sel(g,${tq('Driving aids')},'assists',CAT.rules.assists||['any','off'],[${tq('Allowed')},${tq('No ABS or traction control')}]);
    sel(g,${tq('Camera')},'camera',CAT.rules.camera||['any','cockpit'],[${tq('Any')},${tq('Cockpit only')}]);
    // (a retirement: out, or in with the slowest time and minutes for each stage missed, src/leagues.js eventStandings; and CAREER's superrally for
    // every event: Discord #general, 23 Dec 2026, e/922, a night stage retired on, day 2 not driven)
    add(b,el('h3',null,${tq('If someone retires')}));var g2=el('div','twocol');b.appendChild(g2);
    mins0(g2,${tq('Their result')},'retire',${tq('DNF')},${tq('Slowest time + {0} min for each stage they miss')});
    backIn(g2)}
  // back in after a retirement: what a missed stage counts as is the organizer's choice (leagues.js BACK_IN_AS, issue #233)
  function backIn(p){var s=el('select'),R=S.rules,kind=S.backBad||(R.superrally?(R.superrallyAs==='slowest'?'slowest':'minutes'):'');
    [['',${tq('No')}],['slowest',${tq('Yes, once: slowest time + minutes for each stage they miss')}],['minutes',${tq('Yes, once: a fixed time for each stage they miss')}]].forEach(function(x){opt(s,x[0],x[1],kind)});
    s.onchange=function(){delete S.backBad;delete R.superrallyAs;if(!this.value)delete R.superrally;else{R.superrally=R.superrally||10;if(this.value==='slowest')R.superrallyAs='slowest'}draw()};
    bField(p,${tq('Can they rejoin?')},s,${tq('They rejoin at the next service park.')});if(!kind)return;
    // (the organizer's own minutes; not a whole number in reach: kept as typed, and said at NEXT: rulesCheck)
    var m=el('input');m.type='number';m.min=1;m.max=${LIMITS.retireMinutes};m.step=1;m.inputMode='numeric';m.value=S.backBad?S.backWas:R.superrally;
    m.oninput=function(){var v=+this.value;if(/^\\d+$/.test(this.value.trim())&&v>=1&&v<=${LIMITS.retireMinutes}){R.superrally=v;if(kind==='slowest')R.superrallyAs='slowest';delete S.backBad}
      else{delete R.superrally;delete R.superrallyAs;S.backBad=kind;S.backWas=this.value}};
    bField(p,kind==='slowest'?${tq('Minutes added to the slowest time')}:${tq('Minutes for each stage they miss')},m,F(${tq('1 to {0}')},${LIMITS.retireMinutes}))}
  function rulesCheck(){if(S.backBad)return F(${tq('Rejoining: enter a whole number of minutes from 1 to {0}.')},${LIMITS.retireMinutes})}
  // what the drivers see of each other while they drive
  // The results as they come in, up to each driver's own last stage (a championship's event or a rally: src/hidden.js upTo), or once it is over
  // (hide.times). Live splits show the others' times on the stage, so nothing is held back with them (src/leagues.js checkEvent)
  function results(b){var R=S.rules,H=S.hide;if(R.splits)delete R.ownStages;if(R.splits||R.ownStages)H.times=false;
    bAsk(b,${tq('When can drivers see the results?')});
    bPick(b,'bres',[['all',${tq('Immediately')}],o.shakedown?['own',${tq('Stage by stage')},${tq("They see times up to the last stage they've finished.")}]:null,
      ['end',${tq('When the event is over')},${tq("Stage start times are hidden until then too.")}]],R.ownStages?'own':H.times?'end':'all',
      function(v){if(v==='own')R.ownStages=true;else delete R.ownStages;H.times=v==='end'},R.splits);
    bTick(b,${tq('Show live splits')},${tq("Drivers see how they compare at each split. Results can't be held back with this on.")},R.splits,function(on){if(on)R.splits=true;else delete R.splits;draw()});
    bAsk(b,${tq('Hide these details until a driver starts?')},${tq('Prevents practice before the event.')});
    bTick(b,${tq('Stages')},'',H.stages,function(on){H.stages=on});bTick(b,${tq('Weather')},'',H.weather,function(on){H.weather=on})}
  // real-world weather (Ballaround, 3 Dec 2026; src/realweather.js): a place anywhere, its weather on each stage's day at
  // its start time, looked up before the event opens; the weather set by hand on each stage until then, and if none is found
  function realWx(b){var rw=S.rules.realWeather,l=el('label');add(l,el('span',null,${tq('Weather')}));var s=el('select');
    opt(s,'hand',${tq('Set for each stage')},rw?'real':'hand');opt(s,'real',${tq('Real weather')},rw?'real':'hand');
    s.onchange=function(){if(this.value==='real')S.rules.realWeather=S.rules.realWeather||{};else delete S.rules.realWeather;draw()};
    l.appendChild(s);b.appendChild(l);if(!rw)return;b=b.parentNode;
    var box=el('div');box.style.cssText='display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:8px';
    var q=el('input');q.type='text';q.maxLength=60;q.placeholder=${tq('Town or city')};q.value=rw.name||'';
    var go=el('button','btn ghost small',${tq('Find')});go.type='button';var pick=el('select');pick.style.display='none';
    var note=el('p','note');
    function says(){note.textContent=rw.name?F(${tq('Every stage uses the real weather in {0} for its day and start time. The weather is retrieved 3 hours before the event opens.')},rw.name):${tq('Which place should the weather come from?')}}
    go.onclick=function(){go.disabled=true;api('/api/places?q='+encodeURIComponent(q.value)).then(function(j){go.disabled=false;pick.innerHTML='';
      if(!j.places||!j.places.length){pick.style.display='none';note.textContent=${tq('No place found by that name.')};return}
      j.places.forEach(function(p,i){opt(pick,String(i),p.label,'0')});pick.style.display='';
      var use=function(){var p=j.places[+pick.value];rw=S.rules.realWeather={name:p.label,lat:p.lat,lon:p.lon};q.value=p.label;says()};
      pick.onchange=use;use()},function(e){go.disabled=false;note.textContent=e.message})};
    q.onkeydown=function(e){if(e.key==='Enter'){e.preventDefault();go.onclick()}};
    add(box,q,go,pick);b.appendChild(box);b.appendChild(note);says()}
  // the shakedown on or off: a stage the rally doesn't use, at SS1's time and weather to begin with
  function sdBox(b){bTick(b,${tq('Add a shakedown')},${tq("A practice stage before SS1. It doesn't count towards the results.")},sdn(),function(on){var d=S.days[0];
      if(on){var x=newStage([]),f=d[0];if(f){x.time=f.time;x.weather=f.weather;x.turnsTo=f.turnsTo||null;x.road=f.road||null;f.service=true}x.service=true;x.shakedown=true;d.unshift(x)}else{d.shift();fixSp(d)}S.touched=true;draw()});
    if(sdn())bTick(b,${tq('Drivers can repeat it')},${tq('As often as they like, until they start SS1. Only their last run is shown.')},S.rules.shakedownAgain,function(on){if(on)S.rules.shakedownAgain=true;else delete S.rules.shakedownAgain})}
  function days(b){var no=0,sd=sdn();if(o.shakedown)sdBox(b);
    S.days.forEach(function(d,di){var box=el('div','day');var hd=el('div','dayhead');add(hd,el('b',null,F(${tq('Day {0}')},di+1)));
      if(S.days.length>1){var x=el('button','btn ghost small',${tq('Remove day')});x.onclick=function(){S.days.splice(di,1);draw()};hd.appendChild(x)}
      box.appendChild(hd);var th=el('div','st hd');add(th,el('span'),el('span',null,${tq('Stage')}),el('span',null,${tq('Start')}),el('span',null,${tq('Weather')}),el('span',null,${tq('Changes to')}));box.appendChild(el('div','sprow',${tq('Service park')}));box.appendChild(th);
      d.forEach(function(s,si){no++;var sh=!di&&sd&&!si,first=!di&&sd&&si===1;if(si>0&&(s.service||first))box.appendChild(el('div','sprow',${tq('Service park')}));
        var r=el('div','st');add(r,el('span','no',sh?'SD':'SS'+(no-sd)));if(sh)r.title=${tq('Shakedown')};
        // (every location's stages, the one new stages come from first: an event may cross several)
        var ss=el('select');[rally()].concat(CAT.rallies.filter(function(x){return x!==rally()})).forEach(function(g){if(!g)return;
          var og=el('optgroup');og.label=TD(g.name);g.stages.forEach(function(x){opt(og,x.track,x.name+' · '+km(x.lengthM)+(x.from&&x.from!==x.name?' · '+F(${tq('in the {0} download')},x.from):'')+(x.members?' · '+${tq('supporters only')}:''),s.track)});ss.appendChild(og)});
        // (a stage no event can take any more, in an event made before: shown as it is, until another is picked)
        if(!stageOf(s.track))opt(ss,s.track,String(s.track||'?'),s.track);
        ss.setAttribute('aria-label',${tq('Stage')});ss.onchange=function(){s.track=this.value;S.touched=true;summary()};
        var cell=el('div','stc');cell.appendChild(ss);r.appendChild(cell);
        // (the road as it starts, src/conditions.js ROADS: under the stage, where the app people have can set it; an event that has one shows it)
        var rds=o.shakedown?CAT.roads||[]:[];if(rds.length||s.road){var rd=el('select');rd.title=${tq('Road at the start')};rd.setAttribute('aria-label',rd.title);
          opt(rd,'',${tq('Road at the start: as the weather')},s.road||'');rds.forEach(function(x){opt(rd,x.id,TD(x.label),s.road||'')});
          if(s.road&&!rds.some(function(x){return x.id===s.road}))opt(rd,s.road,s.road,s.road);rd.onchange=function(){s.road=this.value||null};cell.appendChild(rd)}
        var ti=el('input');ti.type='time';ti.setAttribute('aria-label',${tq('Start')});ti.value=s.time;ti.onchange=function(){s.time=this.value};r.appendChild(ti);
        var ws=el('select','w');ws.setAttribute('aria-label',${tq('Weather')});CAT.weathers.forEach(function(w){opt(ws,w.id,TD(w.label),s.weather)});ws.onchange=function(){s.weather=this.value};r.appendChild(ws);
        // (dynamic weather: what it turns to during the stage, the same for every driver)
        var wt=el('select','w');wt.title=${tq('Changes to')};wt.setAttribute('aria-label',wt.title);opt(wt,'',${tq('No change')},s.turnsTo||'');
        CAT.weathers.forEach(function(w){opt(wt,w.id,TD(w.label),s.turnsTo||'')});wt.onchange=function(){s.turnsTo=this.value||null};r.appendChild(wt);
        var spl=el('label','sp');if(sh)add(spl,${tq('Shakedown')});else if(si>0&&!first){var cb=el('input');cb.type='checkbox';cb.checked=!!s.service;cb.onchange=function(){s.service=this.checked;draw()};add(spl,cb,${tq('Service first')})}r.appendChild(spl);
        var tools=el('span','tools');
        var up=el('button',null,'↑');up.title=${tq('Move up')};up.disabled=si===0||sh||first;up.onclick=function(){d.splice(si-1,0,d.splice(si,1)[0]);fixSp(d);draw()};
        var dn=el('button',null,'↓');dn.title=${tq('Move down')};dn.disabled=si===d.length-1||sh;dn.onclick=function(){d.splice(si+1,0,d.splice(si,1)[0]);fixSp(d);draw()};
        var rm=el('button',null,'✕');rm.title=${tq('Remove')};rm.onclick=function(){d.splice(si,1);if(!di&&sdn()&&d.length===1)d.push(newStage([]));if(!d.length&&S.days.length>1)S.days.splice(di,1);else if(!d.length)d.push(newStage(d));fixSp(d);draw()};
        add(tools,up,dn,rm);r.appendChild(tools);box.appendChild(r)});
      var as=el('button','btn ghost small',${tq('+ Add stage')});as.style.marginTop='10px';as.onclick=function(){d.push(newStage(d));draw()};box.appendChild(as);b.appendChild(box)});
    var ad=el('button','btn ghost small',${tq('+ Add day')});ad.style.marginTop='12px';ad.onclick=function(){var nd=[newStage([])];nd[0].service=true;S.days.push(nd);draw()};
    if(S.days.length>=CAT.limits.days)ad.disabled=true;b.appendChild(ad);add(b,el('div','sum'));b.lastChild.id='sum'}
  function fixSp(d){if(d.length)d[0].service=true;if(d[1]&&d[0].shakedown)d[1].service=true}
  function flat(){var out=[];S.days.forEach(function(d,di){d.forEach(function(s,si){out.push({track:s.track,day:di+1,service:si===0?true:!!s.service,weather:s.weather,turnsTo:s.turnsTo||null,road:o.shakedown&&s.road||undefined,time:s.time,shakedown:s.shakedown?true:undefined})})});return out}
  function summary(){var s=$('sum');if(!s)return;var st=flat(),m=0;st.forEach(function(x){var g=stageOf(x.track);if(g&&!x.shakedown)m+=g.lengthM});
    s.textContent=P(${tqp('{0} stage', '{0} stages')},st.length-sdn())+', '+km(m)+'. '+F(${tq('You can have up to {0} stages over {1} days.')},CAT.limits.stages,CAT.limits.days);
    cautions(s)}
  // what an organizer should know of what they picked: under the itinerary, and on the last look
  function cautions(s){var st=flat();
    // (a stage whose new version comes at a set time, src/leagues.js catalog changes: an event open then would change halfway)
    var ch=[],at=0;st.forEach(function(x){var g=stageOf(x.track);if(g&&g.changes>Date.now()&&ch.indexOf(g.name)<0){ch.push(g.name);at=g.changes}});
    if(ch.length){var wn=el('p','note',F(${tq('{0}: a new version comes on {1}. Close the event before then, or open it after: one open at that moment changes stages halfway.')},ch.join(', '),FDATETIME(at)));wn.style.color='#FFD60A';s.appendChild(wn)}
    // (a mod its maker gives to supporters only, src/poolmods.js: whoever hasn't paid for it can't start)
    var own=[];st.forEach(function(x){var g=stageOf(x.track);if(g&&g.members&&own.indexOf(g.name)<0)own.push(g.name)});
    if(S.carMode==='car')(CAT.modCars||[]).forEach(function(c){if(c.members&&c.name===S.car)own.push(c.name)});
    var some=S.carMode==='cars'?S.cars:S.carMode==='own'?S.own.reduce(function(a,k){return a.concat(k.cars)},[]):[];
    some=(CAT.modCars||[]).filter(function(c){return c.members&&some.indexOf(c.name)>=0}).map(function(c){return c.name});
    if(some.length)s.appendChild(el('p','note',F(${tq("{0}: only its maker's supporters can drive this car.")},some.join(', '))));
    if(own.length){var on=el('p','note',F(${tq("{0}: only its maker's supporters can get it. Nobody else can drive this event.")},own.join(', ')));on.style.color='#FFD60A';s.appendChild(on)}}
  function body(){var b={rally:S.rally,rules:S.rules,stages:flat(),hide:S.hide};if(o.name!==false)b.name=S.name;if(o.window){b.opens=S.opens;b.closes=S.closes}
    if(S.carMode==='car')b.car=S.car;else if(S.carMode==='cars')b.cars=S.cars;else if(S.carMode==='own')b.classes=S.own;else if(S.carMode==='classes')b.carClasses=S.carClasses;else b.carClass=S.carClass;
    if(S.carMode==='cars'||S.carMode==='classes'||S.carMode==='own')b.byClass=S.byClass!==false;return b}
  // an event from a sheet (src/eventsheet.js: the body of an imported event) put in the form; the page sets its name and dates
  function load(x){builderFrom(S,x);noSd();var f0=S.days.reduce(function(a,d){return a.concat(d)},[])[0];
    S.rally=(f0&&placeOf(f0.track)||{}).name||S.rally;S.touched=true;draw();if(W){LAND=true;W.loaded();LAND=false}}
  return {S:S,draw:draw,body:body,load:load}}
`;

// ------------------------------------------------------------------ events from a spreadsheet (the importer, shared)
// A folded panel above a builder: the template to download, a file (.xlsx or .csv) to choose or drop, and what the server
// found in it (src/eventsheet.js, POST /api/events/import): every problem with its row and column, or the events it
// would make. One event goes straight into the form below; several can be made at once (a league) or loaded one at a time.
//   eventImporter(box,{mode: 'league' | 'rally' | 'cup', leagueId, open, scroll: the node to scroll to,
//     load: function(event) (puts it in the form), create: function(events) -> promise (a league: all of them at once)})
export const IMPORT_JS = () => `
function eventImporter(box,o){var mode=o.mode||'league',tz='',last=null;
  try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
  var d=el('details','imp');if(o.open)d.open=true;d.appendChild(el('summary',null,${tq('Import from Excel or CSV')}));
  var body=el('div','impbody');d.appendChild(body);
  add(body,el('p','note',mode==='league'?${tq('Create several events in a spreadsheet: one row is one stage, and a new event name starts the next event, so one file can hold a whole season. Download the template, fill it in, then choose the file. Problems are listed with row and column. Events are only created when you press the button.')}
    :mode==='custom'?${tq('Build the custom event in a spreadsheet: one row is one stage, and the first row also says when it starts and how the session runs. Download the template, fill it in, then choose the file: it fills the form below, and every problem is listed with its row and column.')}
    :mode==='rally'?${tq('Build the rally in a spreadsheet: one row is one stage. Download the template, fill it in, then choose the file: it fills the form below, and every problem is listed with its row and column.')}
    :${tq("Build the matches' event in a spreadsheet: one row is one stage. Download the template, fill it in, then choose the file: it fills the form below, and every problem is listed with its row and column.")}));
  var dl=el('div','dl');body.appendChild(dl);
  [[${tq('Excel template (.xlsx, with drop-downs)')},'/api/events/template.xlsx?for='+mode,true],[${tq('CSV template')},'/api/events/template.csv?for='+mode],
   [${tq('CSV template with semicolons (Excel in Europe)')},'/api/events/template.csv?sep=;&for='+mode]].forEach(function(x){
    var a=el('a','btn small'+(x[2]?'':' ghost'),x[0]);a.href=x[1];a.setAttribute('download','');dl.appendChild(a)});
  var drop=el('label','drop'),inp=el('input');inp.type='file';inp.accept='.xlsx,.csv,.tsv,.txt,text/csv';
  add(drop,${tq('Choose the filled-in file (.xlsx or .csv), or drop it here')},inp);body.appendChild(drop);
  var res=el('div');body.appendChild(res);
  drop.ondragover=function(e){e.preventDefault();drop.className='drop over'};drop.ondragleave=function(){drop.className='drop'};
  drop.ondrop=function(e){e.preventDefault();drop.className='drop';if(e.dataTransfer.files[0])run(e.dataTransfer.files[0])};
  inp.onchange=function(){var f=inp.files[0];if(f)run(f);inp.value=''};
  function run(file){res.innerHTML='';add(res,el('p','note',F(${tq('Reading {0}…')},file.name)));
    fetch('/api/events/import?for='+mode+'&tz='+encodeURIComponent(tz)+(o.leagueId?'&league='+encodeURIComponent(o.leagueId):''),
      {method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/octet-stream'},body:file})
      .then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok)throw new Error(r.status===401?${tq('Sign in with Steam first.')}:j.error||('error '+r.status));return j})})
      .then(show,function(e){res.innerHTML='';add(res,el('div','msg bad',e.message))})}
  function row(){var r=el('tr');for(var i=0;i<arguments.length;i++){var c=arguments[i],td=el('td',c&&c.cls);
      if(c&&c.nodes)add(td,c.nodes);else td.textContent=c&&c.text!=null?c.text:c==null?'':c;r.appendChild(td)}return r}
  function show(j){res.innerHTML='';last=j;
    if(j.errors.length){
      add(res,el('div','imphead bad',P(${tqp('{0} problem found. Nothing was imported: fix it in your sheet and choose the file again.','{0} problems found. Nothing was imported: fix them in your sheet and choose the file again.')},j.errors.length+j.more)));
      var t=el('table'),h=el('thead');h.appendChild(row({text:${tq('Row')}},{text:${tq('Column')}},{text:${tq('Problem')}}));
      for(var i=0;i<h.firstChild.children.length;i++)h.firstChild.children[i].outerHTML=h.firstChild.children[i].outerHTML.replace(/^<td/,'<th').replace(/td>$/,'th>');
      t.appendChild(h);var tb=el('tbody');
      j.errors.forEach(function(x){var m=el('div',null,x.message);if(x.event)m.appendChild(el('small',null,F(${tq('Event: {0}')},x.event)));
        tb.appendChild(row({cls:'rw',text:x.row==null?'–':x.row},{cls:'cl',text:x.column||''},{nodes:m}))});
      t.appendChild(tb);var w=el('div','tablewrap');w.appendChild(t);res.appendChild(w);
      if(j.more)add(res,el('p','note',P(${tqp('…and {0} more problem.','…and {0} more problems.')},j.more)));
      warns(j);return}
    var n=j.events.length;
    if(!n){add(res,el('div','msg bad',${tq('No events in the file.')}));return}
    if(n===1&&mode!=='league'||n===1){var ev=j.events[0];use(ev);
      add(res,el('div','imphead good',F(${tq('Loaded {0} into the form below: check it, change what you like, then save.')},ev.name?'"'+ev.name+'"':${tq('the event')})));warns(j);return}
    add(res,el('div','imphead good',P(${tqp('{0} event found.','{0} events found.')},n)));
    var t2=el('table'),h2=el('thead');h2.appendChild(row({text:${tq('Event')}},{text:${tq('Where')}},{text:${tq('Car')}},{text:${tq('Stages')}},mode==='cup'?'':{text:${tq('Open')}},mode==='league'?{text:${tq('Season')}}:'',''));
    for(var k=0;k<h2.firstChild.children.length;k++)h2.firstChild.children[k].outerHTML=h2.firstChild.children[k].outerHTML.replace(/^<td/,'<th').replace(/td>$/,'th>');
    t2.appendChild(h2);var b2=el('tbody');
    j.events.forEach(function(ev){var s=ev.summary,ld=el('button','btn ghost small',${tq('Load into the form')});
      ld.onclick=function(){use(ev);add(res,'')};
      var sn=ev.season==='new'?${tq('A new season')}:ev.season==null?${tq('One-off')}:((j.seasons||[]).filter(function(x){return x.id===ev.season})[0]||{name:String(ev.season||'')}).name;
      var nm=el('div',null,ev.name||'');nm.appendChild(el('small',null,F(${tq('rows {0}–{1}')},ev.rows[0],ev.rows[1])));
      b2.appendChild(row({nodes:nm},s.places.map(TD).join(' · '),s.car||s.classes.join(', '),F(${tq('{0} · {1} km')},s.stages,s.km),
        mode==='cup'?'':when(s.opens)+(s.closes?' → '+when(s.closes):''),mode==='league'?sn:'',{nodes:ld}))});
    t2.appendChild(b2);var w2=el('div','tablewrap');w2.appendChild(t2);res.appendChild(w2);
    warns(j);
    if(mode==='league'&&o.create){var a=el('div','acts'),cb=el('button','btn',P(${tqp('Create {0} event','Create {0} events')},n)),mm=el('span','msg');
      cb.onclick=function(){cb.disabled=true;mm.className='msg';mm.textContent='';
        o.create(j.events).catch(function(e){cb.disabled=false;mm.className='msg bad';mm.textContent=e.message})};
      add(a,cb,mm);res.appendChild(a)}}
  function warns(j){if(!j.warnings||!j.warnings.length)return;var u=el('ul','warns');
    j.warnings.forEach(function(x){u.appendChild(el('li',null,(x.row?F(${tq('Row {0}: ')},x.row):'')+x.message))});res.appendChild(u)}
  function use(ev){o.load(ev);var sc=o.scroll;if(sc&&sc.scrollIntoView)sc.scrollIntoView({behavior:'smooth',block:'start'})}
  box.innerHTML='';box.appendChild(d)}
`;

// ------------------------------------------------------------------ /rallies/new: a rally (0033), anyone's
// One event, held by a league of its own (kind 'event'): public (every app lists it) or private (listed with a lock:
// its code, or its invite link with the code in it, lets a driver in; 0043).
// ?edit=<event id>: its maker changes it; ?from=<event id>: a new rally like that event; ?rally=<place>, ?car=<name>: a
// new one there, or in that car (a mod's card, src/modspage.js).
export function rallyNewPage(env) {
  return shell(t('New rally') + ' · ACR Daily', `
  <div class="top"><div class="kick"><span class="kindtag rally">${t('Rally')}</span></div><h1 id="h">${t('New rally')}</h1>
  <p class="note">${t('Set up a rally for other drivers. Everyone gets one attempt.')}</p></div>
  <div id="imp"></div>
  <div class="builder" id="b"><div class="empty">${t('Loading…')}</div></div>`, `${BUILDER_JS()}${IMPORT_JS()}
  var Q=new URLSearchParams(location.search),eventId=+Q.get('edit')||null,FROM=+Q.get('from')||null,CAT=null,EV=null,limited=false,B=null;
  var S={name:'',rally:'Wales',carMode:'car',car:'',carClass:'',carClasses:[],rules:null,opens:null,closes:null,days:[[]],about:'',pub:true};
  navOn('leagues');
  function start(){Promise.all([api('/api/catalog'),eventId?api('/api/events/'+eventId):null,FROM&&!eventId?api('/api/events/'+FROM):null]).then(function(r){
      CAT=r[0];EV=r[1];var src=r[2],now=Date.now();
      if(EV){if(EV.league.kind!=='event'||!EV.me.owner){fail(${tq('Only the creator can edit a rally.')});return}
        $('h').textContent=${tq('Edit rally')};limited=EV.standings.length>0;
        S.name=EV.name;S.opens=EV.opens;S.closes=EV.closes;builderFrom(S,EV);S.about=EV.league.about||'';S.pub=EV.league.public;S.hidden=!!EV.league.hidden;
        var hs=EV.hideSet||EV.hidden;S.hide=hs?{weather:!!hs.weather,times:!!hs.times,stages:!!hs.stages}:{weather:false,times:false,stages:false}}
      else if(src){builderFrom(S,src);S.name=src.name;var len=src.closes-src.opens;S.opens=Math.max(src.closes,Math.ceil(now/3600000)*3600000);S.closes=S.opens+len;
        if(src.league.kind==='event'){S.about=src.league.about||'';S.pub=src.league.public;S.hidden=!!src.league.hidden}}
      else{S.opens=Math.ceil(now/3600000)*3600000;S.closes=S.opens+7*86400000;
        // (from a mod's card, /mods: its place, or its car)
        var pl=Q.get('rally'),ca=Q.get('car');if(CAT.rallies.some(function(x){return x.name===pl}))S.rally=pl;
        if(CAT.cars.concat(CAT.modCars||[]).some(function(c){return c.name===ca}))S.car=ca}
      B=eventBuilder($('b'),{cat:CAT,state:S,seasons:null,window:true,limited:limited,multi:true,shakedown:true,edit:!!(EV||src),imp:$('imp'),msg:'fm',
        send:{label:eventId?${tq('Save changes')}:${tq('Create rally')},fn:save},basicsSum:function(){return S.hidden?${tq('Hidden')}:S.pub?${tq('Public')}:${tq('Private')}},basics:function(b){
        var ab=el('textarea');ab.maxLength=600;ab.placeholder=${tq('Rules, a Discord link or other information for drivers')};ab.value=S.about;ab.oninput=function(){S.about=this.value};bField(b,${tq('Description (optional)')},ab);
        // (hidden: 0058, on no list; its code, or its invite link with the code in it, the only way in)
        bAsk(b,${tq('Who can join?')});bPick(b,'rp',[['1',${tq('Anyone')},${tq('Visible to everyone in the app.')}],['0',${tq('People with the code')},${tq('Visible to everyone, but a code is required to join.')}],['h',${tq('People with the link')},${tq("Not listed publicly.")}]],
          S.hidden?'h':S.pub?'1':'0',function(v){S.pub=v==='1';S.hidden=v==='h'})}});
      B.draw();
      if(!eventId)eventImporter($('imp'),{mode:'rally',scroll:$('b'),load:function(ev){S.name=ev.name;S.opens=ev.body.opens;S.closes=ev.body.closes;B.load(ev.body)}})}).catch(function(e){fail(e.status===401?${tq('Sign in with Steam first.')}:e.message)})}
  function fail(t){var b=$('b');b.innerHTML='';add(b,el('div','empty',t));if(!ME)b.appendChild(steamBtn())}
  function save(){var b=this;b.disabled=true;
    var body=limited?{name:S.name,closes:S.closes,hide:S.hide}:B.body();body.about=S.about;body.public=!!S.pub&&!S.hidden;body.hidden=!!S.hidden;
    api(eventId?'/api/events/'+eventId+'/edit':'/api/rallies',body).then(function(j){location.href='/e/'+(eventId||j.id)},function(e){b.disabled=false;msg('fm',e.message)})}
  account().then(function(me){if(!me){fail(${tq('Sign in with Steam first.')});return}start()});
  `, env);
}

// ------------------------------------------------------------------ /l/:id/new, /e/:id/edit: a league's event
export function eventEditPage({ leagueId = null, eventId = null }, env) {
  return shell((eventId ? t('Edit event') : t('New event')) + ' · ACR Daily', `
  <div class="top"><div class="kick" id="kick">${t('New event')}</div><h1 id="h">${eventId ? t('Edit event') : t('New event')}</h1>
  <p class="note">${t('Add an event to your championship. Everyone gets one attempt.')}</p></div>
  <div id="imp"></div>
  <div class="builder" id="b"><div class="empty">${t('Loading…')}</div></div>`, `${BUILDER_JS()}${IMPORT_JS()}
  var leagueId=${JSON.stringify(leagueId)},eventId=${JSON.stringify(eventId)},CAT=null,EV=null,LG=null,limited=false,B=null;
  var FROM=new URLSearchParams(location.search).get('from');
  var S={name:'',rally:'Wales',carMode:'car',car:'',carClass:'',carClasses:[],rules:null,opens:null,closes:null,days:[[]],seasonId:''};
  function nextName(n){var m=/^(.*?)(\\d+)(\\D*)$/.exec(n);return m?m[1]+(+m[2]+1)+m[3]:n+' 2'}   // "Round 2" -> "Round 3"
  function start(){Promise.all([api('/api/catalog'),eventId?api('/api/events/'+eventId):null,FROM&&!eventId?api('/api/events/'+FROM):null]).then(function(r){
      CAT=r[0];EV=r[1];var src=r[2];leagueId=EV?EV.league.id:leagueId;
      return api('/api/leagues/'+leagueId).then(function(lg){LG=lg;
        if(!lg.me.staff){fail(EV?${tq("Only the championship's owner and admins can edit its events.")}:${tq("Only the championship's owner and admins can create events.")});return}
        if(EV){$('kick').textContent=F(${tq('{0} · edit')},lg.name);limited=EV.standings.length>0;
          S.name=EV.name;S.opens=EV.opens;S.closes=EV.closes;S.seasonId=EV.seasonId==null?'':String(EV.seasonId);builderFrom(S,EV);
          var hs=EV.hideSet||EV.hidden;S.hide=hs?{weather:!!hs.weather,times:!!hs.times,stages:!!hs.stages}:{weather:false,times:false,stages:false}}
        else{$('kick').textContent=F(${tq('{0} · new event')},lg.name);
          var ss=lg.seasons;S.seasonId=ss.length?String(ss[ss.length-1].id):'new';
          if(src){builderFrom(S,src);S.name=nextName(src.name);var len=src.closes-src.opens;S.opens=Math.max(src.closes,Math.ceil(Date.now()/3600000)*3600000);S.closes=S.opens+len;
            S.seasonId=src.seasonId==null?'':String(src.seasonId);$('h').textContent=${tq('Next round')}}
          else{var now=Date.now();S.opens=Math.ceil(now/3600000)*3600000;S.closes=S.opens+7*86400000}}
        B=eventBuilder($('b'),{cat:CAT,state:S,seasons:LG.seasons,window:true,limited:limited,multi:true,shakedown:true,edit:!!(EV||src),imp:$('imp'),msg:'fm',
          send:{label:eventId?${tq('Save changes')}:${tq('Create event')},fn:save}});
        B.draw();
        // (new events only: a sheet makes events, it does not change one)
        if(!eventId)eventImporter($('imp'),{mode:'league',leagueId:leagueId,open:true,scroll:$('b'),
          load:function(ev){S.name=ev.name;S.opens=ev.body.opens;S.closes=ev.body.closes;S.seasonId=ev.season==='new'?'new':ev.season==null?'':String(ev.season);B.load(ev.body)},
          create:function(evs){return api('/api/leagues/'+leagueId+'/importevents',{events:evs.map(function(e){return Object.assign({},e.body,{seasonId:e.season})})}).then(function(){location.href='/l/'+leagueId})}})})}).catch(function(e){fail(e.status===401?${tq('Sign in with Steam first.')}:e.message)})}
  function fail(t){var b=$('b');b.innerHTML='';add(b,el('div','empty',t));if(!ME)b.appendChild(steamBtn())}
  function save(){var b=this;b.disabled=true;var season=S.seasonId===''?null:S.seasonId;
    var body=B.body();body.seasonId=season;
    if(limited)body={name:S.name,closes:S.closes,seasonId:season,hide:S.hide};
    api(eventId?'/api/events/'+eventId+'/edit':'/api/leagues/'+leagueId+'/events',body).then(function(j){
      location.href='/e/'+(eventId||j.id)},function(e){b.disabled=false;msg('fm',e.message)})}
  account().then(function(me){if(!me){fail(${tq('Sign in with Steam first.')});return}start()});
  `, env);
}
