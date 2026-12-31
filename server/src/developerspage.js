// /developers: the public API (src/publicapi.js) and the embeds (src/embeds.js) for people, above all a championship's
// organizers putting its results on their own site. In the leagues' look (src/leaguepages.js shell), in the reader's
// language (its words in the catalogs, server/src/locales); paths, parameters and code stay as they are (placeholders).

import { N_, t } from './i18n.js';
import { shell } from './leaguepages.js';
import { embedSnippet } from './embeds.js';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const code = (s) => `<code>${esc(s)}</code>`;

const CSS = `<style>
.dev{max-width:880px}
.dev h2{margin-top:30px}
.dev code,.dev pre{font:13px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace}
.dev code{background:#16161A;border:1px solid var(--line);padding:1px 5px}
.dev pre{background:#101013;border:1px solid var(--line);padding:12px 14px;overflow-x:auto;white-space:pre}
.ep{width:100%;border-collapse:collapse;margin:8px 0}
.ep td{border-top:1px solid var(--line);padding:8px 10px 8px 0;vertical-align:top}
.ep td:first-child{white-space:nowrap;font:13px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace;color:var(--fg)}
.ep td:last-child{color:var(--fg2)}
.csv{border:1px solid var(--good);color:var(--good);font:600 10px/1 Barlow,sans-serif;padding:2px 5px;letter-spacing:.08em;margin-left:6px}
</style>`;

const ENDPOINTS = [
  ['/api/v1', N_('Overview of the API.')],
  ['/api/v1/championships', N_('Every championship: id, name, members, events, its page.')],
  ['/api/v1/championships/{id}', N_('A championship: members (team, division), events (status, winner once known), seasons.')],
  ['/api/v1/championships/{id}/standings?season={id}', N_('Its season tables: drivers, each class and division, teams. Points per event.'), true],
  ['/api/v1/events/{id}', N_('An event: itinerary (stages, weather, times of day) and full results: total, gap, each stage, penalties, each class and division.'), true],
  ['/api/v1/events/{id}/live', N_('Who is on its stages right now: stage, progress (0-1), time, position (x, z). Ask again every pollSeconds.')],
  ['/api/v1/events/{id}/map', N_('Its stages\' routes, as points in the same x, z as the live positions: draw the map, then the cars on it.')],
  ['/api/v1/cups/{id}', N_('A cup: entrants and seeds, every match, the winner of each.')],
  ['/api/v1/dailies?date={YYYY-MM-DD}', N_('A day\'s dailies: stage, car, weather.')],
  ['/api/v1/dailies/{date}/{slot}', N_('A daily\'s results.'), true],
  ['/api/v1/dailies/{date}/{slot}/live', N_('Who is on a daily\'s stage right now: progress (0-1), time, position (x, z). Ask again every pollSeconds.')],
  ['/api/v1/timetrials?week={YYYY-MM-DD}', N_('A week\'s time trial stages (the week: its Monday).')],
  ['/api/v1/timetrials/{week}/{slot}', N_('A time trial stage\'s results.'), true],
  ['/api/v1/timetrials/{week}/{slot}/live', N_('Who is on a time trial stage right now.')],
  ['/api/v1/ranking?country={cc}&page={n}', N_('The world ranking, 100 a page.'), true],
  ['/api/v1/drivers/{steamId}', N_('A driver: country, team, rating and world rank.')],
  ['/api/v1/custom', N_('The custom events to come and under way (the public ones), and the last week\'s with their winners.')],
  ['/api/v1/custom/{id}', N_('A custom event: its settings and stages. Its results: /api/v1/events/{eventId}, once it runs.')],
];

export function developersPage(env) {
  const site = env.SITE_URL || '';
  const rows = ENDPOINTS.map(([p, what, c]) => `<tr><td>${esc(p)}</td><td>${esc(t(what))}${c ? '<span class="csv">CSV</span>' : ''}</td></tr>`).join('');
  return shell(`${esc(t('Developers'))} · ACR Daily`, `${CSS}
  <div class="dev">
  <div class="top"><div class="kick">ACR Daily</div><h1>${esc(t('Results on your website'))}</h1>
  <p class="note">${esc(t("Results, standings and live timing from ACR Daily for your championship page, club website or stream overlay. Use an embed or the API. Access is free and requires no key or account."))}</p></div>

  <h2>${esc(t('Embeds'))}</h2>
  <p class="note">${esc(t("Paste an embed into your page. The content is updated automatically: results every minute while an event is open, live timing every few seconds. Your championship's page provides embeds for its own events."))}</p>
  <table class="ep">
    <tr><td>/embed/event/{id}</td><td>${esc(t("An event's results, each class and division to pick."))}</td></tr>
    <tr><td>/embed/event/{id}/live</td><td>${esc(t("Live timing: the stage's map and who is on it."))}</td></tr>
    <tr><td>/embed/championship/{id}</td><td>${t("A championship's standings: drivers, classes, divisions, teams. {0} for one season.", code('?season={id}'))}</td></tr>
    <tr><td>/embed/championships</td><td>${esc(t('Every championship: members, events, how many are open.'))}</td></tr>
    <tr><td>/embed/ranking</td><td>${t('The world ranking. {0} for one country, {1} for how many drivers (25 by default, 100 at most).', code('?country=it'), code('limit=10'))}</td></tr>
    <tr><td>/embed/daily</td><td>${t("Today's dailies, both to pick. {0} for another day, {1} for one stage only.", code('?date=YYYY-MM-DD'), code('slot=1'))}</td></tr>
    <tr><td>/embed/timetrial</td><td>${t("This week's time trial, both stages to pick. {0} for another week (its Monday), {1} for one stage only.", code('?week=YYYY-MM-DD'), code('slot=1'))}</td></tr>
    <tr><td>/embed/cup/{id}</td><td>${esc(t("A cup: its winner and every round's matches."))}</td></tr>
    <tr><td>/embed/driver/{steamId}</td><td>${esc(t("A driver's card: world rank, rating, team."))}</td></tr>
    <tr><td>/embed/custom</td><td>${esc(t("The custom events to come, and the last week's with their winners."))}</td></tr>
    <tr><td>/embed/custom/{id}</td><td>${t('A custom event: when, the car, the stages, who signed up; its results once it starts. {0} for a private one.', code('?code=XXXX-XXXX'))}</td></tr>
  </table>
  <p class="note">${t('Options: {0} (dark by default), {1} (a colour, no #), {2} (no heading).', code('theme=light'), code('accent=FF4655'), code('title=0'))}
  ${t("{0} for its language (else the visitor's own).", code('lang=pl'))}</p>
  <pre>${esc(embedSnippet(site, '/embed/championship/{id}?theme=light', 560))}</pre>
  <pre>${esc(embedSnippet(site, '/embed/ranking?country=it&limit=10', 520))}</pre>

  <h2 id="broadcast">${esc(t('For broadcasters'))}</h2>
  <p class="note">${esc(t('TV graphics for your stream, ready made: the standings tower with flags, a LIVE bug, the driver on the stage with their time and how far they are, and between cars the full classification and the stage, in turn. Made for 1920 x 1080; the background stays see-through.'))}</p>
  <table class="ep">
    <tr><td>/broadcast/daily/{1|2}</td><td>${esc(t("Today's daily stage."))}</td></tr>
    <tr><td>/broadcast/dailies</td><td>${esc(t('ACR DAILY: Dailies. A frame for a 21:9 game (3440 x 1440): the game on top at 1920 x 804, both dailies\' boards and the commentary under it.'))}</td></tr>
    <tr><td>/broadcast/tt/{1|2}</td><td>${esc(t("This week's time trial stage."))}</td></tr>
    <tr><td>/broadcast/event/{id}</td><td>${t("An event: a championship's, a cup's or a ranked session's. {0} for a private rally.", code('?code=XXXX-XXXX'))}</td></tr>
  </table>
  <p class="note"><b>OBS / Streamlabs:</b> ${esc(t('Sources → + → Browser. Paste the address, width 1920, height 1080. Put it above your game capture.'))}
  <b>vMix:</b> ${esc(t('Add Input → Web Browser, 1920 x 1080.'))}</p>
  <p class="note">${t('Options: {0} (only these parts: tower, bug, lower, studio), {1} (seconds per studio page), {2} (a dark backdrop, to look at it in a browser), {3}, {4}.',
    code('parts=tower,lower'), code('rotate=10'), code('bg=1'), code('accent=E30613'), code('lang=pl'))}</p>
  <pre>${esc(site)}/broadcast/daily/1?parts=tower,bug,lower,studio&amp;rotate=12</pre>
  <p class="note">${esc(t('In the game, ACR DAILY\'s WATCH puts the camera on the drivers themselves (TV cameras, onboard, helicopter) with the same graphics: run WATCH on the PC you stream from and capture the game. Your own graphics instead: draw them from the live endpoints below (who is on the stage, how far, their time), asked every pollSeconds.'))}</p>

  <h2>API</h2>
  <p class="note">${t("JSON, read-only, open to every site (CORS). Times are in milliseconds. The tables marked CSV also come as {0}, ready for a spreadsheet. The ids are in each page's address: {1}, {2}, {3}, {4}.",
    code('?format=csv'), `<code>${esc(site)}/l/<b>{id}</b></code>`, '<code>/e/<b>{id}</b></code>', '<code>/cup/<b>{id}</b></code>', '<code>/d/<b>{steamId}</b></code>')}</p>
  <table class="ep">${rows}</table>
  <pre>fetch('${esc(site)}/api/v1/events/43')
  .then(r =&gt; r.json())
  .then(e =&gt; e.results.forEach(r =&gt; console.log(r.rank, r.name, r.totalMs)));</pre>

  <h2 id="webhooks">${esc(t('Webhooks'))}</h2>
  <p class="note">${esc(t("A championship's owner, or a rally's maker, can give their own site's address (its settings, Your website). Once each event closes, the server sends its results there: a POST with JSON, the event as {0} gives it and, for a championship's round, its season's standings as {1} give them."))
    .replace('{0}', code('/api/v1/events/{id}')).replace('{1}', code('/api/v1/championships/{id}/standings'))}</p>
  <pre>POST https://your.site/acr
X-ACR-Event: event.results
X-ACR-Delivery: event-43
X-ACR-Signature: sha256=&lt;hex&gt;

{"type": "event.results", "delivery": "event-43", "sent": "…", "event": {…}, "championship": {"id": "…", "name": "…", "season": {…}}}</pre>
  <p class="note">${esc(t('Check the signature: HMAC-SHA256 of the body with your key, in hex. Answer with any 2xx within 10 seconds. Any other answer is tried again every 5 minutes for a day, with the same delivery id. 410 Gone disconnects the address.'))}</p>
  <pre>// Node
const ok = 'sha256=' + crypto.createHmac('sha256', KEY).update(rawBody).digest('hex') === req.headers['x-acr-signature'];</pre>
  <p class="note">${esc(t("A CUSTOM event in several sessions has one address and key for all its sessions. Each session's results come as above, then, once the last session is over, one more delivery with the results added up across them (best or average, as the event counts them):"))}</p>
  <pre>X-ACR-Event: custom.group.results
X-ACR-Delivery: group-12

{"type": "custom.group.results", "delivery": "group-12", "sent": "…", "group": {"id": 12, "name": "…", "url": "…", "count": "best" | "average" | "best2",
  "dnfMs": 1800000, "stages": 6, "sessions": [{"no": 1, "id": 12, "starts": "…", "url": "…", "eventId": 43, "cancelled": false}, …],
  "standings": [{"place": 1, "steamId": "…", "name": "…", "country": "…", "car": "…", "scoreMs": 612340, "average": false,
    "finishedStarts": 2, "starts": [{"session": 1, "eventId": 43, "totalMs": 612340, "finished": true}, …]}, …]}}</pre>

  <h2>${esc(t('Visibility'))}</h2>
  <p class="note">${t("The API returns the same data as the public website. The results of a private rally require its invite code: {0} (for the event, its live timing, its map and its embeds). Weather, stages or times that an event hides remain hidden until it closes.", code('?code=XXXX-XXXX'))}</p>
  <p class="note">${t("A hidden championship and its events need its view key: {0}. Its organizers find it in the embed code on its page. It only reads: nobody can join with it.", code('?view=…'))}</p>

  <h2>${esc(t('Rate limits'))}</h2>
  <p class="note">${t('Answers are kept for a few seconds (live timing) to a few minutes (results and tables), so asking more often only gets the same answer. Ask live timing every {0} at most. The {1} answers keep their fields: new ones may come, none go. Questions or ideas: {2}.',
    code('pollSeconds'), code('v1'), `<a href="/discord">${esc(t('our Discord'))}</a>`)}</p>
  </div>`, 'account();', env);
}
