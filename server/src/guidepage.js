// /guide - how to take part: install, sign in, open ACR DAILY in the game, DRIVE; then the dailies (with
// CODRIVER), the rules, credits, the time trial, ranked and custom events, championships, 1V1s, cups, licences, WATCH,
// community content, the rating, the driver page, the shop, the inbox, the app's states and a short FAQ. The numbers come
// from the code that applies them (credits.js, h2h.js, cups.js, rating.js, timetrial.js), so the page can't drift from the
// rules. The longer version is docs/ in the repository.

// the Steam logo mark (Simple Icons); Steam is a trademark of Valve Corporation
const STEAM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11.979 0C5.678 0 .511 4.86.022 11.037l6.432 2.658c.545-.371 1.203-.59 1.912-.59.063 0 .125.004.188.006l2.861-4.142V8.91c0-2.495 2.028-4.524 4.524-4.524 2.494 0 4.524 2.031 4.524 4.527s-2.03 4.525-4.524 4.525h-.105l-4.076 2.911c0 .052.004.105.004.159 0 1.875-1.515 3.396-3.39 3.396-1.635 0-3.016-1.173-3.331-2.727L.436 15.27C1.862 20.307 6.486 24 11.979 24c6.627 0 11.999-5.373 11.999-12S18.605 0 11.979 0zM7.54 18.21l-1.473-.61c.262.543.714.999 1.314 1.25 1.297.539 2.793-.076 3.332-1.375.263-.63.264-1.319.005-1.949s-.75-1.121-1.377-1.383c-.624-.26-1.29-.249-1.878-.03l1.523.63c.956.4 1.409 1.5 1.009 2.455-.397.957-1.497 1.41-2.454 1.012H7.54zm11.415-9.303c0-1.662-1.353-3.015-3.015-3.015-1.665 0-3.015 1.353-3.015 3.015 0 1.665 1.35 3.015 3.015 3.015 1.663 0 3.015-1.35 3.015-3.015zm-5.273-.005c0-1.252 1.013-2.266 2.265-2.266 1.249 0 2.266 1.014 2.266 2.266 0 1.251-1.017 2.265-2.266 2.265-1.253 0-2.265-1.014-2.265-2.265z"/></svg>';

import { siteDownloadUrl, latestVersion, releasePage } from './release.js';
import { compareVersions } from './changelog.js';
import { coinSvg, envelopeSvg, FAVICON } from './logo.js';
import { CREDITS, WAGER } from './credits.js';
import { H2H } from './h2h.js';
import { CUP } from './cups.js';
import { RANK } from './rankpoints.js';
import { RATING } from './rating.js';
import { TT } from './timetrial.js';
import { LANG_CSS, langTag, t, tq } from './i18n.js';
import { HEADER_CSS, siteHeader } from './header.js';
import { metaTags } from './pagemeta.js';

export function guidePage(env) {
  const download = siteDownloadUrl(env);
  // the file it gives (ACR-Daily-0.2.1.zip): what the checks below are run on
  const dlName = (download.split('/').pop() || 'ACR-Daily.exe').replace(/[^\w.-]/g, '');
  const release = releasePage(env);
  const linux = compareVersions(latestVersion(env), '0.2.31') >= 0;   // (the first app that runs there, docs/linux.md)
  const repo = (env.SOURCE_URL || '').replace(/^https:\/\/github\.com\//, '');
  const coin = coinSvg();
  // an amount of credits with the coin: "1,000" (by hand: a Worker's first Intl call costs ~14 ms of CPU)
  const cr = (n) => `<b>${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',')}</b>${coin}`;
  return `<!doctype html>
<html lang="${langTag()}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${t('ACR Daily guide')}</title>
${metaTags({ title: t('ACR Daily guide'), description: t('How to take part in ACR Daily.'), url: '/guide', site: env.SITE_URL || '' })}
<link rel="icon" href="${FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Barlow:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--bg:#0A0A0B;--line:#1F1F23;--line2:#2B2B31;--fg:#F4F4F5;--fg2:#A1A1AA;--fg3:#85858E;--acc:#E30613;--acct:#FF4655;--bad:#FF453A;--good:#30D158;--steam:#171A21}
*{box-sizing:border-box;margin:0}
html{background:var(--bg)}
body{color:var(--fg);font:16px/1.6 Barlow,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit}
.wrap{max-width:880px;margin:0 auto;padding:0 24px}
.top{margin-top:28px;padding-top:20px;border-top:2px solid var(--fg)}
.kick{font:700 15px/1 'Barlow Condensed',sans-serif;letter-spacing:.08em;color:var(--acct,#FF4655)}
h1{font:700 clamp(40px,6vw,72px)/.95 'Barlow Condensed',sans-serif;text-transform:uppercase;margin-top:12px}
.lead{color:var(--fg2);margin:14px 0 8px;max-width:60ch}
h2{font:700 28px/1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em;margin:56px 0 6px}
.k{font:600 11px/1 Barlow,sans-serif;letter-spacing:.14em;text-transform:uppercase;color:var(--fg3)}
ol.steps{list-style:none;padding:0;margin-top:22px;counter-reset:s}
ol.steps>li{display:grid;grid-template-columns:56px 1fr;gap:0 8px;padding:20px 0;border-top:1px solid var(--line);counter-increment:s}
ol.steps>li::before{content:counter(s,decimal-leading-zero);font:700 26px/1 'Barlow Condensed',sans-serif;color:var(--acct,#FF4655)}
.steps h3{font:700 20px/1.1 'Barlow Condensed',sans-serif;text-transform:uppercase;letter-spacing:.02em;margin-bottom:6px}
.steps p,.steps li li{color:var(--fg2)}
.steps p+p{margin-top:8px}
b,strong{color:var(--fg);font-weight:600}
.path{font:600 15px/1.5 'Barlow Condensed',sans-serif;letter-spacing:.04em;color:var(--fg)}
.path i{font-style:normal;color:var(--fg3);margin:0 6px}
.btn{display:inline-flex;align-items:center;gap:8px;margin-top:10px;font:600 14px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;padding:10px 14px}
.btn.dl{background:var(--acc);color:var(--fg)}.btn.dl:hover{background:var(--fg);color:var(--bg)}
.btn.steam{background:var(--steam);color:#fff;cursor:default}
.btn svg{width:18px;height:18px;fill:currentColor}
table{width:100%;border-collapse:collapse;margin-top:14px}
td{padding:11px 0;border-top:1px solid var(--line);vertical-align:top}
td:first-child{width:150px;padding-right:16px;white-space:nowrap}
td+td{color:var(--fg2)}
.badge{font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em}
.live{color:var(--acct,#FF4655)}.ready{color:var(--good)}.muted{color:var(--fg2)}
.small{font-size:13px;color:var(--fg3);margin-top:10px}
code{font:13px/1.5 Consolas,ui-monospace,monospace;color:var(--fg);background:#141417;padding:1px 6px;word-break:break-all}
.faq dt{font-weight:600;margin-top:18px}
.faq dd{color:var(--fg2);margin:4px 0 0}
footer{margin-top:64px;border-top:1px solid var(--line);padding:20px 0 48px;color:var(--fg3);font-size:13px}
/* the contents, and each part of the game in its own colour (as in the headers and the app's tabs) */
.toc{display:flex;flex-wrap:wrap;gap:8px 18px;margin-top:22px;padding:14px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.toc a{font:600 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;text-transform:uppercase;text-decoration:none;color:var(--fg2)}
.toc a:hover{color:var(--fg)}.toc a.mode{color:var(--m)}
h2 .tag{display:inline-block;margin-right:10px;padding:3px 7px 2px;font:700 13px/1 'Barlow Condensed',sans-serif;letter-spacing:.12em;color:#0A0A0B;background:var(--m,var(--fg));vertical-align:6px}
.m-tt{--m:#BF5AF2}.m-leagues{--m:#5BA8FF}.m-1v1{--m:#FF9F43}.m-cups{--m:#FFD60A}.m-inbox{--m:#4CD6C0}.m-ranked{--m:#FF375F}
.part{margin-top:14px;color:var(--fg2)}
.part p+p{margin-top:8px}
.coin{display:inline-block;width:1em;height:1em;vertical-align:-.15em;margin-left:.15em}
td .coin{width:.95em;height:.95em}
.env{display:inline-block;width:1.2em;height:1.2em;vertical-align:-.25em;color:#4CD6C0}
.note{margin-top:12px;padding:10px 14px;border-left:3px solid var(--acc);background:#111113;color:var(--fg2);font-size:15px}
@media (max-width:640px){.wrap{padding:0 16px}ol.steps>li{grid-template-columns:40px 1fr}td:first-child{width:110px;white-space:normal}}
${LANG_CSS}
${HEADER_CSS}
</style>
</head>
<body>
${siteHeader(env, { me: true })}
<main class="wrap">
  <div class="top">
    <div class="kick">${t('GUIDE')}</div>
    <h1>${t('How to take part')}</h1>
    <p class="lead">${t('Two new stages every day, with the same car and conditions for all drivers and one timing sheet. You need Assetto Corsa Rally on Steam and a Windows PC. Setup takes about five minutes.')}</p>
  </div>
  <nav class="toc" aria-label="${t('Contents')}">
    <a href="#start">${t('Set up')}</a><a href="#dailies">${t('The dailies')}</a><a href="#rules">${t('Rules')}</a><a href="#credits">${t('Credits')}</a>
    <a class="mode m-tt" href="#tt">${t('Time trial')}</a><a class="mode m-ranked" href="#ranked">${t('RANKED')}</a><a class="mode m-leagues" href="#leagues">${t('Championships')}</a><a class="mode m-1v1" href="#1v1">1V1</a><a class="mode m-cups" href="#cups">${t('Cups')}</a>
    <a href="#roadtopro">${t('Road to Pro')}</a><a href="#licences">${t('Licences')}</a><a href="#school">${t('School')}</a><a href="#party">${t('Party')}</a><a href="#watch">${t('Watch')}</a><a href="#community">${t('Community')}</a>
    <a href="#rating">${t('Rating')}</a><a href="#driver">${t('Your page')}</a><a href="#shop">${t('Shop')}</a><a class="mode m-inbox" href="#inbox">${t('Inbox')}</a>
    <a href="#app">${t('The app')}</a><a href="#faq">${t('FAQ')}</a>
  </nav>

  <ol class="steps" id="start">
    <li><div>
      <h3>${t('Get the app')}</h3>
      <p>${t('Download the zip, open it and run <b>ACR-Daily-Setup.exe</b>. It installs ACR Daily for you alone (no administrator needed), adds it to the Start menu and keeps it up to date.')}</p>
      <p>${t('Windows may say <b>“Windows protected your PC”</b> the first time. Click <b>More info › Run anyway</b>.')}</p>
      ${download ? `<a class="btn dl" href="${download}">${t('Download the app')}</a>` : ''}
      ${release ? `<p class="small">${t('v{0}, built by GitHub from the public code. {1}.', `${latestVersion(env)} (<a href="/changelog">${t("what's new")}</a>)`, `<a href="#verify">${t('Check it')}</a>`)}</p>` : ''}
    </div></li>
    <li><div>
      <h3>${t('Sign in with Steam')}</h3>
      <p>${t("Open ACR Daily and click <b>SIGN IN WITH STEAM</b>. With Steam running, it's one click on Steam's own page. We never see your password.")}</p>
      <span class="btn steam">${STEAM} ${t('Sign in with Steam')}</span>
      <p>${t("Sign in with your phone: scan the QR code in the launcher or the game. You can also sign in by email, or add an email on your driver page.")}</p>
      <p class="small">${t('If you already have an account with Steam, please continue with Steam. Email accounts have the same features, and Steam can be linked later.')}</p>
    </div></li>
    <li><div>
      <h3>${t('Open ACR DAILY in the game')}</h3>
      <p>${t("Press <b>PLAY</b> in the app to start the game. In the game's main menu, go to MULTIPLAYER and press the <b>ACR DAILY</b> tile. You can use your wheel, gamepad or keyboard in its menus.")}</p>
      <p class="path">MULTIPLAYER <i>›</i> ACR DAILY</p>
      <p>${t('The first time, the app adds a small game mod (UE4SS) that draws ACR DAILY, its timer and its displays in the game, in VR too. If the game was already running, start it again once.')}</p>
    </div></li>
    <li><div>
      <h3>${t('Press DRIVE')}</h3>
      <p>${t('Pick the daily, or any event, and press <b>DRIVE</b>. Choose your car, tyres and livery if the event lets you, then <b>START</b>: the game goes straight to the Service Park with the stage, car and conditions set. Press START STAGE.')}</p>
      <p>${t("The app shows {0} when you're on the right stage in the right car.", `<span class="badge ready">${t('READY')}</span>`)}</p>
      <p class="small">${t("If ACR DAILY's game mod isn't running, DRIVE restarts the game with the stage set up instead. Your save is backed up first: SETTINGS › Game save › Restore the save puts it back.")}</p>
    </div></li>
    <li><div>
      <h3>${t('Drive')}</h3>
      <p>${t('Timing starts with the stage clock ({0}). You see your gap at each split, and your time goes on the sheet when you finish.', `<span class="badge live">${t('LIVE')}</span>`)}</p>
    </div></li>
  </ol>

  <h2 id="dailies">${t('The dailies')}</h2>
  <table>
    <tr><td><b>${t('SS1 · free')}</b></td><td>${t('Finish your first run and get {0}.', cr(CREDITS.finish))}</td></tr>
    <tr><td><b>${t('SS2 · wager')}</b></td><td>${t('The entry stake is {0} and is paid when you press DRIVE. ACR Daily adds {0} to the pot. At the end of the day, the faster half of the drivers receive {1} each, the others lose their stake, and the remainder goes to the winner. If no driver finishes, all stakes are refunded.', cr(WAGER.stake), cr(2 * WAGER.stake))}</td></tr>${env.COPILOT_FROM ? `
    <tr><td><b>CODRIVER</b></td><td>${t('A daily for two: one drives, the other reads the pace notes from the passenger seat or on a phone. Once a day as the driver and once as the co-driver, and {0} each for a finish.', cr(CREDITS.copilotFinish))}</td></tr>` : ''}
  </table>

  <h2 id="rules">${t('Rules')}</h2>
  <table>
    <tr><td><b>${t('First run counts')}</b></td><td>${t('Later runs are practice.')}</td></tr>
    <tr><td><b>${t('Rally Weekend only')}</b></td><td>${t("Runs in other modes are practice. Changing the game's settings or driving aids the event doesn't allow during a stage is a DNF.")}</td></tr>
    <tr><td><b>${t('Set up by ACR DAILY')}</b></td><td>${t("Only a stage DRIVE took you to counts. A Rally Weekend set up by hand in the game's menus is practice, even with the same settings.")}</td></tr>
    <tr><td><b>${t('Your time')}</b></td><td>${t("The game's official time plus its penalties (Light).")}</td></tr>
    <tr><td><b>${t('Damage')}</b></td><td>${t('Light damage and wear, no failures, manual respawn on.')}</td></tr>
    <tr><td><b>${t('DNF')}</b></td><td>${t('Restart, retire, quit or stop for 30 seconds. A run never finished is a DNF after an hour.')}</td></tr>
    <tr><td><b>${t('Shortcuts')}</b></td><td>${t('You must pass 90 % of the route checkpoints.')}</td></tr>
    <tr><td><b>${t('Car and stage')}</b></td><td>${t("Only the daily's count.")}</td></tr>
    <tr><td><b>${t('New stages')}</b></td><td>${t('Every day at 00:00 UTC.')}</td></tr>
  </table>

  <h2 id="credits">${t('Credits')} ${coin}</h2>
  <table>
    <tr><td><b>${t('Welcome')}</b></td><td>${t('{0} on your first day.', cr(CREDITS.welcome))}</td></tr>
    <tr><td><b>${t('Daily bonus')}</b></td><td>${t('{0} each day you open the app or the website.', cr(CREDITS.daily))}</td></tr>
    <tr><td><b>${t('Finish SS1')}</b></td><td>${cr(CREDITS.finish)}.</td></tr>
    <tr><td><b>${t('Finish a time trial')}</b></td><td>${t('{0} for each stage, once a week (TT1 to TT4).', cr(CREDITS.ttFinish))}</td></tr>
    <tr><td><b>${t('Finish the CODRIVER daily')}</b></td><td>${t('{0} each for the driver and the co-driver.', cr(CREDITS.copilotFinish))}</td></tr>
    <tr><td><b>${t('Use credits for')}</b></td><td>${t("The SS2 stake, the {0}'s TT2 entry, 1V1 stakes, cup entry fees and {1}.", `<a href="#tt">${t('time trial')}</a>`, `<a href="#shop">${t('the shop')}</a>`)}</td></tr>
  </table>
  <p class="note">${t("Credits cannot be bought, sold or transferred.")}</p>

  <h2 id="tt"><span class="tag m-tt">${t('TIME TRIAL')}</span>${t('Weekly time trial')}</h2>
  <div class="part">
    <p>${t("Two stages a week, new every Monday at 00:00 UTC, each with its own car and conditions. Find them under <b>EVENTS › TIME TRIAL</b> and drive them as often as you like until the week ends: only your best time goes on the {0}. After a run, leave the game's results screen (it saves your time there) and press <b>DRIVE</b> again for another go.", `<a href="/tt">${t('sheet')}</a>`)}</p>
    ${env.CREDITS_FROM ? `<p>${t("TT{0} is free: no entry fee, no prizes. The other stage's entry is {1}, before your first run on it. When the week is over the top half of its drivers with a time win: their fee back plus a share of everyone else's fees, more for each place higher up. No time set: your fee comes back.", TT.freeSlot, cr(TT.fee))}</p>` : ''}
  </div>

  <h2 id="ranked"><span class="tag m-ranked">${t('RANKED')}</span>${t('Ranked rallies')}</h2>
  <div class="part">
    <p>${t("A ranked rally every hour, four series in turn: Rally2, Rally4 Junior Cup, Group 4 Classics and Sixties Heroes. Register in the app's <b>RANKED</b> tab in the 30 minutes before the hour.")}</p>
    <p>${t("At the hour its 3 stages are drawn. One car starts at a time: the game shows your place, red while you wait, green when it's your turn. Each rally gets its results page.")}</p>
    <p>${t("World Rally Series '27: a season championship for the World Rally Cars. One event a weekend, six sessions: Friday, Saturday and Sunday at 12:00 and 20:00 UTC.")} ${t('Points to the top 100 of each event; the season counts your best 8 of 12.')}</p>
    <p>${t("Its calendar, standings and every event's itinerary on acrdaily.com/wrs.").replace('acrdaily.com/wrs', '<a href="/wrs">acrdaily.com/wrs</a>')}</p>
    <p>${t('Anyone can set up a live event of their own ({0}): its stages, cars, start time and the gap between cars, for solo drivers or crews of driver and co-driver. Drivers register under <b>MULTIPLAYER › CUSTOM</b> or on the event\'s page.', `<a href="/custom">${t('Custom events')}</a>`)}</p>
  </div>

  <h2 id="leagues"><span class="tag m-leagues">${t('RALLIES')}</span>${t('Championships')}</h2>
  <div class="part">
    <p>${t('Clubs that run their own multi-stage rallies and championships. Free, no credits.')}</p>
    <p>${t('Anyone can create a rally ({0}); championships are run by Community organizers. In the game they are all under <b>ONLINE RALLIES</b>, with your 1V1s and cups.', `<a href="/rallies/new">${t('Create a rally')}</a>`)}</p>
    <p>${t('Every championship is listed. Join a public one; ask to join a private one, and its admins accept you. A private rally needs its code.')}</p>
    <p>${t('An event can have several car classes, and a championship can have divisions such as PRO and AM. Each class and division gets its own standings, in each event and over the season.')}</p>
  </div>

  <h2 id="1v1"><span class="tag m-1v1">1V1</span>${t('Challenge a driver')}</h2>
  <div class="part">
    <p>${t("Challenge any driver from their {0}, the {1} or the app's <b>1V1</b> tab. You choose the stages, car, conditions, how long it's open (up to {2} days) and a stake (0 to {3} each).", `<a href="#driver">${t('page')}</a>`, `<a href="/1v1">${t('1V1 page')}</a>`, H2H.windowDays, cr(H2H.maxStake))}</p>
    <p>${t('They have {0} hours to accept. Lower total wins both stakes; a tie or no finisher returns them. It\'s paid as soon as you have both driven. <b>Rematch</b> sends the same challenge again.', H2H.answerMs / 3600000)}</p>
  </div>

  <h2 id="cups"><span class="tag m-cups">${t('CUPS')}</span>${t('Knockout cups')}</h2>
  <div class="part">
    <p>${t("Knockouts of 1V1s for up to {0} drivers. Join on the {1} or in the app before it starts. Seeds go by {2}; if the cup isn't full, the top seeds get byes.", CUP.sizes[CUP.sizes.length - 1], `<a href="/cups">${t('cups page')}</a>`, `<a href="#rating">${t('rating')}</a>`)}</p>
    <p>${t('Drive your match before the round closes. Lower total goes through; if nobody finishes, the higher seed does. Your inbox reminds you a day before.')}</p>
    <p>${t('Anyone can run a cup and decide how the pot is shared: a % for each place, down the bracket. <b>Official</b> cups are ours: prize credits on top, sometimes new stages each round, and posts on {0}.', '<a href="/discord">Discord</a>')}</p>
  </div>

  <h2 id="roadtopro">${t('Road to Pro')}</h2>
  <div class="part">
    <p>${t('Rally seasons with your own cars and money. Five tiers, Rookie to World.')} ${t("Play it in the app: CAREER in the game's menu.")}</p>
    <p><a href="/career">${t('Road to Pro')}</a></p>
  </div>

  <h2 id="licences">${t('Licences')}</h2>
  <div class="part">
    <p>${t("Five licences, Rookie to World: 75 short tests, each teaching one thing (braking, pace notes, crests, snow, the Scandinavian flick...) with its own car, conditions and a stage made on your PC. Drive a test as often as you like. A medal on every test of a licence earns it, and it shows on your profile.")}</p>
    <p>${t('In the game: <b>CAREER › LICENCES</b>. Every test, its medal times and its board: {0}.', `<a href="/licences">${t('Licences')}</a>`)}</p>
  </div>

  <h2 id="school">${t('School')}</h2>
  <div class="part">
    <p>${t('<b>SCHOOL</b>: SAPPORO TEINE RALLY SCHOOL by Uzu Rally Lab. Install it in DOWNLOADS, then take its lessons or drive freely with everyone online.')}</p>
    <p>${t("SCHOOL DAILY: a new run, car, weather and time each day in the school's free drive. A time on its board: +40 credits, each daily task +20.")}</p>
  </div>

  <h2 id="party">${t('Party')}</h2>
  <div class="part">
    <p>${t("PARTY: friends on one PC take turns at the Service Park, in a party rally or the dailies. Each driver's time counts as their own.")}</p>
  </div>

  <h2 id="watch">${t('Watch')}</h2>
  <div class="part">
    <p>${t('<b>WATCH</b> shows everyone on a stage right now as a TV broadcast, with commentary in your language: roadside, in-car and helicopter cameras, a live tower and splits. Your replays are under <b>WATCH › REPLAY</b>, and the drivers\' team radio messages under <b>INTERVIEWS</b>.')}</p>
    <p>${t('Every run is kept on your PC as a replay. If the game loses a finish (it freezes or closes after the line), your replay usually takes the DNF back by itself.')}</p>
  </div>

  <h2 id="community">${t('Community')}</h2>
  <div class="part">
    <p>${t("Tracks made by the community install in one click from <b>DOWNLOADS › TRACKS</b> in the app: London, Lousã, Thiérache, the Côte d'Opale and Créquy stages, JAnVi's demo, Fafe, Ouninpohja, Laukaa, Goworów, Spalona, the Contour stages and Macinaggio - Centuri. Rallies, championships and time trials can use them, and DRIVE offers to install one you don't have.")}</p>
    <p>${t("<b>DOWNLOADS</b> also has the drivers' liveries ({0}), car setups to share and use ({1}), and <b>MY MODS</b> for mods of your own.", `<a href="/liveries">${t('Liveries')}</a>`, `<a href="/setups">${t('Setups')}</a>`)}</p>
    <p>${t('You can submit your own stage or car on {0}. After the review, all drivers can install it from the app, rate it and use it in online rallies.', `<a href="/mods">${t('Mods')}</a>`)}</p>
  </div>

  <h2 id="rating">${t('Rating')}</h2>
  <div class="part">
    <p>${t('Everyone starts at {0}. Only the two dailies count. Beating higher-rated drivers gains more; a DNF counts as last. It never resets. Dailies are rated after the day ends. See the {1}.', `<b>${RATING.start}</b>`, `<a href="/ranking">${t('world ranking')}</a>`)}</p>
    <p><b>${t('Rank')}</b>: ${t('Everyone starts at {0}. Every ranked and World Rally Series session with {1} or more signed up counts, and it never resets. Beating higher-ranked drivers gains more; a DNF, or signing up and not starting, counts as last. Updated about 35 minutes after a session closes.', RANK.start, RANK.min)}</p>
  </div>

  <h2 id="driver">${t('Your page and teams')}</h2>
  <div class="part">
    <p>${t("Every driver has a page ({0}) with their rating, results, stats and achievements. On yours you can set a name (one change a week), a picture, your flag and a team. A team's coloured tag shows next to its drivers' names ({1}).", `<a href="/me">${t('yours')}</a>`, `<a href="/teams">${t('teams')}</a>`)}</p>
    <p>${t("<b>PROFILE › CALENDAR</b> puts every event you've entered in Google Calendar, Outlook or Apple Calendar, and keeps it up to date.")}</p>
  </div>

  <h2 id="shop">${t('Shop')}</h2>
  <div class="part">
    <p>${t("Use credits for a name colour, a badge or a frame for your picture. These items are cosmetic and do not affect your times ({0}).", `<a href="/credits#shop">${t('shop')}</a>`)}</p>
  </div>

  <h2 id="inbox"><span class="tag m-inbox">${t('INBOX')}</span>${t('Inbox')} ${envelopeSvg()}</h2>
  <div class="part">
    <p>${t('Challenges, cup matches, results and messages from other drivers. You can block or report anyone.')}</p>
  </div>

  <h2 id="app">${t('The app')}</h2>
  <table>
    <tr><td><span class="badge muted">${t('STANDBY')}</span></td><td>${t('Waiting for the game, stage or car.')}</td></tr>
    <tr><td><span class="badge ready">${t('READY')}</span></td><td>${t('Right stage and car. Timing starts with the stage clock.')}</td></tr>
    <tr><td><span class="badge live">${t('LIVE')}</span></td><td>${t('On the stage.')}</td></tr>
    <tr><td><span class="badge muted">${t('NOT COUNTING')}</span></td><td>${t("On a stage, but this run won't count: practice, or not set up by ACR DAILY. The strip says why.")}</td></tr>
    <tr><td><span class="badge">${t('FINISHED')}</span></td><td>${t('Your time is sent once the game saves it on the results screen: its stage time plus its penalties, including any given just after the line.')}</td></tr>
    <tr><td><span class="badge live">${t('DNF')}</span> / <span class="badge live">${t('INVALID')}</span></td><td>${t('Restarted or quit / missed part of the route.')}</td></tr>
  </table>
  <p class="lead">${t('In the game: a stage strip with you, the leaders and anyone else on the stage, and ghost cars of the drivers on it right now.')}</p>

  ${release ? `<h2 id="verify">${t('Is the download the open-source code?')}</h2>
  <p class="lead">${t('Yes. GitHub builds it from the public {0} and signs a {1}. You can check it:', `<a href="${env.SOURCE_URL}">${t('code')}</a>`, `<a href="https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations">${t('build attestation')}</a>`)}</p>
  <table>
    <tr><td><b>${t('Version')}</b></td><td>v${latestVersion(env)} · <a href="/changelog">${t("what's new")}</a> · <a href="${release}">${t('release and build log')}</a></td></tr>
    <tr><td><b>SHA-256</b></td><td><code id="sha">${t('loading…')}</code></td></tr>
    <tr><td><b>${t('Quick check')}</b></td><td>${t('{0} should print the same.', `<code>certutil -hashfile ${dlName} SHA256</code>`)}</td></tr>
    <tr><td><b>${t('Full check')}</b></td><td><code>gh attestation verify ${dlName} --repo ${repo}</code> (<a href="https://cli.github.com">GitHub CLI</a>)</td></tr>
  </table>` : ''}

  <h2 id="faq">${t('FAQ')}</h2>
  <dl class="faq">
    <dt>${t('Can I buy credits?')}</dt>
    <dd>${t('No. Credits are earned by driving.')}</dd>
    <dt>${t('Why is DRIVE locked on SS2?')}</dt>
    <dd>${t('SS2 requires a stake of {0} credits. You earn credits by finishing SS1 ({1}) and by opening the app each day ({2}).', WAGER.stake, CREDITS.finish, CREDITS.daily)}</dd>
    <dt>${t('Where are my 1V1 and cup matches?')}</dt>
    <dd>${t('In ACR DAILY, under <b>ONLINE RALLIES › 1V1</b> and <b>CUPS</b>.')}</dd>
    <dt>${t("The ACR DAILY tile isn't in the game.")}</dt>
    <dd>${t("Start the game with the app's <b>PLAY</b> and keep the app open while you play. The first time, the app adds its game mod: if the game was already running, start it again.")}</dd>
    ${linux ? `<dt id="linux">${t('Does it run on Linux?')}</dt>
    <dd>${t("A first version does. With protontricks installed and the game started once, run {0} in a terminal. Then start the game with <b>PLAY</b> in the app: it closes and opens again with the game. {1}", '<code>protontricks-launch --appid 3917090 "/path/to/ACR-Daily-Setup.exe"</code>', `<a href="https://github.com/khanhonthetrack/acr-daily/blob/main/docs/linux.md">${t('More about Linux')}</a>`)}</dd>` : ''}
    <dt>${t('How do I update?')}</dt>
    <dd>${t('Click <b>UPDATE</b> in the ACR Daily window when it shows. The app installs the new version by itself.')}</dd>
    <dt>${t("The timer doesn't show in the game.")}</dt>
    <dd>${t('Start the game again after the app first adds its mod, and check SETTINGS › In-game displays › Show the timer.')}</dd>
    <dt>${t('My time is missing.')}</dt>
    <dd>${t('Most missing results are recovered automatically from your replay. If yours is not, open SETTINGS › Game save › <b>Send diagnostics</b> in the game. This sends us the app\'s log and your save.')}</dd>
    <dt>${t('Does the app change my game?')}</dt>
    <dd>${t('DRIVE sets the stage up in the game, and writes it into your save when the game has to restart (with a backup). The app adds a small game mod (UE4SS) that draws ACR DAILY in the game. A rally you had in progress is set aside and <b>PUT BACK</b> returns it. Community tracks and liveries go in only when you install them.')}</dd>
    <dt>${t('Can I see how a run was driven?')}</dt>
    <dd>${t('Click a time on the timing sheet.')}</dd>
    <dt>${t('How do I report a problem?')}</dt>
    <dd>${t("{0}: describe the problem and attach a screenshot, the game's log and its save (the page explains where to find them). The status of your report is shown there and in your inbox.", `<a href="/report">${t('Report a problem')}</a>`)}</dd>
  </dl>
</main>
<script>
fetch('/api/version').then(function(r){return r.json()}).then(function(v){
  var el=document.getElementById('sha'); if(el) el.textContent=v.downloadSha256||v.sha256||${tq('not published yet')};
}).catch(function(){var el=document.getElementById('sha'); if(el) el.textContent=${tq('could not load')};});
</script>
<footer><div class="wrap">${t('ACR Daily is a free, open-source fan project, not affiliated with the makers of Assetto Corsa Rally or with Valve. Steam and the Steam logo are trademarks of Valve Corporation.')}</div></footer>
</body>
</html>`;
}
