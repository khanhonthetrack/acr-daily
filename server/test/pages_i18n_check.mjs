// Every page in every language: made, and its scripts compile (a translation can't break a page's script).
// node test/pages_i18n_check.mjs [lang]
import { inLang, CODES, _setCatalog } from '../src/i18n.js';
import { sitePage } from '../src/site.js';
import { guidePage } from '../src/guidepage.js';
import { statsPage } from '../src/statspage.js';
import { viewerPage } from '../src/viewer.js';
import { labMapPage } from '../src/labmap.js';
import { leaguesPage, leaguePage, eventPage, eventEditPage, joinPage, rallyNewPage } from '../src/leaguepages.js';
import { timeTrialPage } from '../src/timetrialpage.js';
import { creditsPage } from '../src/creditspage.js';
import { reportPage } from '../src/reportpage.js';
import { inboxPage, h2hPage, cupsPage, cupPage } from '../src/socialpages.js';
import { driverPage, rankingPage, teamsPage, teamPage } from '../src/driverpages.js';
import { changelogPage } from '../src/changelogpage.js';
import { liveriesPage } from '../src/liverypage.js';
import { modsPage } from '../src/modspage.js';
import { modSendPage } from '../src/modsendpage.js';
import { modCallPage } from '../src/modcallpage.js';
import { customEditPage, customPage } from '../src/customevents.js';
import { donatePage } from '../src/donatepage.js';
import { onlinePage } from '../src/onlinepage.js';
import { teamH2hPage, teamCupsPage, teamCupPage } from '../src/teampages.js';
import { qrPage } from '../src/qrlogin.js';

import { emailLinkPage, privacyPage, signInPage } from '../src/emaillogin.js';
import { partyPage } from '../src/partypage.js';
import { notesPage } from '../src/casualpage.js';

const env = { CREDITS_FROM: '2026-10-12', SOURCE_URL: 'https://github.com/x/y', DISCORD_URL: 'https://discord.gg/x', LATEST_VERSION: '0.0.30',
  DOWNLOAD_URL: 'https://example.com/ACR-Daily.exe', TIME_TRIAL_FROM: '2026-11-09' };
const QRC = { h: 'a'.repeat(64), expires: Date.now() + 200000, country: 'PL', check: '0427' };
const pages = {
  online: () => onlinePage(env),
  site: () => sitePage(env), guide: () => guidePage(env), stats: () => statsPage('2026-11-10', 1), viewer: () => viewerPage(5),
  lab: () => labMapPage(), leagues: () => leaguesPage(env), league: () => leaguePage('7', env), event: () => eventPage(3, env),
  newEvent: () => eventEditPage({ leagueId: '7' }, env), editEvent: () => eventEditPage({ eventId: 3 }, env), join: () => joinPage('ABCDEFGH', env), newRally: () => rallyNewPage(env),
  tt: () => timeTrialPage(env), ttPrivate: () => timeTrialPage(env, { week: 'p-abcdefghij' }), credits: () => creditsPage(env), report: () => reportPage(env), inbox: () => inboxPage(env),
  h2h: () => h2hPage(env), cups: () => cupsPage(env), cup: () => cupPage('abcd1234', env), driver: () => driverPage('76561198000000000', env),
  ranking: () => rankingPage(env), teams: () => teamsPage(env), team: () => teamPage('12', env), changelog: () => changelogPage(env), liveries: () => liveriesPage(env), mods: () => modsPage(env), modSend: () => modSendPage(env), modCall: () => modCallPage(env, Date.now()), newCustom: () => customEditPage(env), editCustom: () => customEditPage(env, 'abcd1234'), custom: () => customPage(env, 'abcd1234'), donate: () => donatePage(env),
  teamH2h: () => teamH2hPage(env), teamCups: () => teamCupsPage(env), teamCup: () => teamCupPage('abcd1234', env),
  // signing in the PC with a phone (src/qrlogin.js): signed in, signed out, a code out of time
  qr: () => qrPage(env, 'A'.repeat(64), QRC, { name: 'Ann "<x>"' }), qrSignedOut: () => qrPage(env, 'A'.repeat(64), QRC, null),
  qrExpired: () => qrPage(env, 'A'.repeat(64), null, null),
  // signing in by email (src/emaillogin.js), a hotseat party (src/partypage.js), the notes page's SIT IN (src/casualpage.js)
  signIn: () => signInPage(env, '/me'), emailLink: () => emailLinkPage(env, 'a'.repeat(64), 'a•••@x.com'), emailLinkOver: () => emailLinkPage(env, 'a'.repeat(64), null),
  privacy: () => privacyPage(env), party: () => partyPage(env, 'ABCD2345'), partyGone: () => partyPage(env, null),
  sitIn: () => notesPage('abcdefghijkl', { wait: true, title: 'CODRIVER' }, { driver: '<x>', open: true }, { name: 'Ann "<x>"' }),
  sitInOut: () => notesPage('abcdefghijkl', { wait: true, title: 'CODRIVER' }, { driver: '<x>', open: true }, null),
};
let bad = 0;
// pseudo: every word in Polish with quotes, a backslash and a < around it (a translation must not break a page's script)
if (process.argv[2] === 'pseudo') {
  _setCatalog('pl', new Proxy({}, { get: (o, k) => (typeof k === 'string' ? `Ł'\\<${k}>'ł` : undefined) }));
  process.argv[2] = 'pl';
}
for (const code of (process.argv[2] ? [process.argv[2]] : CODES)) {
  for (const [name, make] of Object.entries(pages)) {
    let html;
    try { html = inLang(code, make); } catch (e) { bad++; console.log('MAKE', code, name, e.message); continue; }
    const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
    scripts.forEach((s, i) => { try { new Function(s); } catch (e) { bad++; console.log('SCRIPT', code, name, i, e.message); } });
    // a helper put in as a function's text (\${X} for \${X()}) still compiles: look for it
    if (/\(\) => `/.test(html)) { bad++; console.log('FUNCTION TEXT', code, name); }
    if (!html.includes(`<html lang=`)) { bad++; console.log('NO LANG', code, name); }
    const handlers = [...html.matchAll(/ on\w+="([^"]*)"/g)].map((m) => m[1].replace(/&quot;/g, '"'));
    handlers.forEach((s) => { try { new Function(s); } catch (e) { bad++; console.log('HANDLER', code, name, e.message, s.slice(0, 80)); } });
  }
}
console.log(bad ? `${bad} problems` : 'all pages fine');
process.exit(bad ? 1 : 0);
