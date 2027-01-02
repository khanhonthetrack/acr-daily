// What's new in each app version, in plain words for drivers. One list, published four ways:
// - the app: after each update, its WHAT'S NEW screen over the app (client/acr_daily/whatsnew.py): the version's photo,
//   headline and changes, each tagged NEW / IMPROVED / FIXED / NOTE, and under them every version the driver skipped
//   since the one they last saw (GET /api/changelog/<version>?since=<last seen>). Opened again any time from
//   SETTINGS › About › WHAT'S NEW, or the "UPDATED TO ... · WHAT'S NEW" bar;
// - the website's /changelog (src/changelogpage.js), with the same tags;
// - the Discord bot's #changelog channel: one post per version, once LATEST_VERSION goes live (syncChangelog, from
//   the cron in src/index.js; the channel is made by the bot like #faq, src/discordfaq.js);
// - the GitHub Release's notes (.github/workflows/release.yml, through scripts/whatsnew.mjs).
//
// EVERY RELEASE ADDS ITS ENTRY HERE, at the top, in the commit that bumps the app's __version__: the server's tests
// (test/changelog.test.mjs) and the release workflow fail without one. Write for drivers, not for developers: what
// they will notice, one short line each, plain text (no markdown, no HTML). From 0.0.31 on each entry has, for the
// app's screen (POPUP_FROM, checked by the tests):
//   title  its headline, the big words over the photo (70 characters at most);
//   photo  the photo behind it: a key of client/acr_daily/photos/photos.json (a new photo goes there, with its
//          author and licence; it ships inside that version's app);
//   changes  2 to 12 short lines (160 characters at most each): the screen is read in passing (it scrolls when
//          they don't fit). From 0.1.6 on
//          (KINDS_FROM) each line says what kind of change it is, its tag on the screen and the website:
//            NEW(N_(line))      something to try          BETTER(N_(line))   works better than it did
//            FIX(N_(line))      a bug gone                NOTE(N_(line))     worth knowing (a version needed...)
// The list starts at 0.0.30. A version without an entry (none put out) has its changes under the next one. An entry
// newer than LATEST_VERSION stays off the website, Discord and the app until the server says that version is out.
// Its words in N_(): the website and the app's screen say them in the reader's language once the catalogs have them
// (server/src/locales, tools/i18n/extract.py check; English until then); Discord and the GitHub Release say English.

import { N_, t } from './i18n.js';

export const POPUP_FROM = '0.0.31';
export const POPUP = { title: 70, lines: [2, 12], line: 160 };
export const KINDS_FROM = '0.1.5.1';          // (0.1.6's entry, written under its test build's number)
/** A change's kind: its tag in the app's WHAT'S NEW screen and on /changelog (Discord and GitHub say the words only). */
export const KINDS = ['new', 'better', 'fix', 'note'];
const kind = (k) => (text) => ({ kind: k, text });
const NEW = kind('new'), BETTER = kind('better'), FIX = kind('fix'), NOTE = kind('note');
/** A change's words, and its kind (null: an entry from before the kinds, a plain string). */
export const lineText = (c) => (typeof c === 'string' ? c : c.text);
export const lineKind = (c) => (typeof c === 'string' ? null : c.kind);
/** The versions older than the asked one that its screen lists under it, at most (the rest: on the website). */
export const EARLIER_MAX = 8;

// The first test builds' lines (0.1.5.2, 0.1.5.3), the last six of 0.1.6's
const RALLIES_LINE = NEW(N_("LEAGUES is now RALLIES: one list that scrolls, and anyone can create a rally on the website. Championships are run by Community organizers."));
const OFFICIAL_LINE = NOTE(N_("A daily now counts only if you press START OFFICIAL RALLY (after DRIVE) and drive it in Rally Weekend mode. Runs in other modes don't count."));
const COMMENT_LINE = NEW(N_("After a run you can add a comment: shown with your time on the timing sheet once the day or the week is over, or sent to whoever runs the event."));
const LIVERIES_LINE = NEW(N_("New in COMMUNITY: LIVERIES, the drivers' liveries from the website, put into the game in one click. CUPS lists every cup, like RALLIES."));
const HEADER_LINE = BETTER(N_("A calmer header: the shop is in PROFILE, the language in SETTINGS. No timing sheet under the cards. FPS drops? Settings › Timer › Hide while driving."));
const WHATSNEW_LINE = NEW(N_("A new WHAT'S NEW screen after each update, with every version you skipped. Open it again any time: SETTINGS › About › WHAT'S NEW."));
const FIRST_TESTS = [RALLIES_LINE, OFFICIAL_LINE, COMMENT_LINE, LIVERIES_LINE, HEADER_LINE, WHATSNEW_LINE];
// (0.1.5.48 on: no START OFFICIAL RALLY to press, the start line says what makes a run count: the app's COMMIT_REQUIRED)
const WEEKEND_LINE = NOTE(N_("A daily counts only in Rally Weekend mode: runs in other modes don't count. Once the clock starts, a restart or quitting is a DNF."));
// (0.1.5.52 on: the game mod checks the game against the event before the start, and watches it during the stage)
const RULES_LINE = NOTE(N_("Before the start the app checks the game against the event: mode, settings, driving aids. Switching to what it forbids on a stage is a DNF."));

// 0.1.6, the public release after 0.1.5 (20 Nov 2026): everything since 0.1.5, as public players get it (London the
// only community track; Lousã, Chile and WRC Generations stay the testers'). The 0.1.5.X test builds show it too, under
// their own number (entryForBuild, changelogFor).
const RANKED_LINE = NEW(N_("RANKED: a ranked rally every hour, four series in turn. Register in the 30 minutes before; at the hour its 3 stages are drawn and the start list is out."));
const TEAMS_LINE = NEW(N_("Team competitions: a championship can score its teams too, and teams take each other on in team 1V1s and team cups. Captains name up to 3 managers to help."));
const NEXT = [
  RANKED_LINE,
  NEW(N_("Ranked rallies start one car at a time. The game shows your place: red while you wait, green when it's your turn. Your rating and world rank are by your name.")),
  NEW(N_("Championships: join a public one, or ask to join a private one and its organizer lets you in. Private rallies are joined with their code.")),
  RALLIES_LINE,
  NEW(N_("ACR Daily's timer, stage strip and standings are now drawn by the game itself, next to its own HUD, and show in VR. The app adds the game mod it needs.")),
  BETTER(N_("No more windows over the game: Move the overlays, Hide while driving and the delta trend are gone. Set the displays' size and place in SETTINGS › Timer.")),
  WEEKEND_LINE,
  RULES_LINE,
  NEW(N_("New in COMMUNITY: ACR DAILY London, two stages through Westminster, installed in one click. Ready for the game's 0.7 update.")),
  TEAMS_LINE,
  COMMENT_LINE,
  LIVERIES_LINE,
];

export const CHANGELOG = [
  {
    version: '0.3.4', date: '2027-01-02', title: N_("More cars and stages, installed by the app"), photo: 'wales',
    changes: [
      NEW(N_("Rallye du Touquet by Neyte now has eight stages. Bimont - Embry and Aix-en-Issart - Sempy are new. Your times on the other six stay.")),
      NEW(N_("Mitsubishi Evo VIII by JJ SimLab: the app now installs the car itself, with its own sounds and anti-lag. No separate installer is needed.")),
      NEW(N_("WATCH: RANKED and World Rally Series sessions now show the live gap to the stage's leader, estimated between the splits.")),
      FIX(N_("Installed tracks that were missing in the game: the tables of the licence stages could hide them. The app now puts this right by itself.")),
      NEW(N_("PROFILE: your recent results show your place as a percentage of all drivers, for example \"top 12 %\", from ten drivers on.")),
      FIX(N_("Road to Pro: a message said that you need licences for the career. That was wrong: no licence is needed.")),
      FIX(N_("WATCH: the in-car cameras no longer jump forward several times a second at speeds above about 95 km/h.")),
      FIX(N_("WATCH: drivers in events, championships and RANKED are now shown until they have crossed the finish line.")),
      FIX(N_("WATCH: in RANKED and World Rally Series sessions, the time at the finish now includes penalties.")),
    ],
  },
  {
    version: '0.3.3', date: '2027-01-02', title: N_("Ranked and ghost cars stay with you"), photo: 'wales',
    changes: [
      NEW(N_("Championships: a season can now limit its drivers' rating.")),
      NEW(N_("ROAD TO PRO: STANDINGS shows every driver before the first rally, 30 per page, with buttons for ALL, ME and MY TEAM.")),
      BETTER(N_("Ranked: with no answer from the server, the start line says WAIT. Before, it said READY, and starting could cost you minutes.")),
      BETTER(N_("REGISTER in RANKED checks whether it worked before it shows an error, so one click is enough.")),
      BETTER(N_("Ghost cars stay on the road when the connection drops for a few seconds.")),
      BETTER(N_("The limit for ghost cars, Most cars at once, can now be set while ghost cars are off.")),
      BETTER(N_("Motion seats: TEST now drives like a real stage for 10 seconds, so more seat software should respond to it.")),
      BETTER(N_("Licence stages: if an antivirus blocks the stage builder, the app now says so and names the file to allow.")),
      FIX(N_("Ranked: a busy server no longer takes your place in the next stage's queue. The app keeps asking for it.")),
      FIX(N_("Ghost cars no longer all disappear when a driver near you has a letter like é or ł in their name.")),
    ],
  },
  {
    version: '0.3.2', date: '2027-01-01', title: N_("Fixed classes for championships"), photo: 'wales',
    changes: [
      NEW(N_("ROAD TO PRO: all Rookies now race in one big group, with new points: 500 for a win. The best half of the finishers win prize money.")),
      NEW(N_("Winter rallies: AUTO now picks tyres for the weather, and the app says which tyre suits which stages. The number of tyres shown is right again.")),
      NEW(N_("Championships: a season can now fix each driver's class. The class of a driver's first round then applies all season.")),
      NEW(N_("Motion seats: TEST in SETTINGS tilts the seat for 4 seconds and shows which program receives the data.")),
      BETTER(N_("DOWNLOADS: HIDE is now a yellow button, easy to find. It takes a track or car you don't want to see off your list.")),
      FIX(N_("Time trials in the game: YES to the entry fee now enters you and starts the stage. Before, you were back on the list and nothing happened.")),
      FIX(N_("Replays show the livery you drove with. Replays from before this version keep the game's own paint.")),
      FIX(N_("Practice replays in seven of the game's cars, such as the Lancia Delta S4 and the Peugeot 206, can be watched in the game again.")),
      FIX(N_("An update blocked by an antivirus no longer stays at 100 %. The app says which file to allow.")),
      FIX(N_("The app no longer asks about a crash after you have installed a newer version.")),
      FIX(N_("The app no longer closes by itself when you press PLAY or open a folder or a web page.")),
      FIX(N_("If the displays in the game are missing, the app now tells you.")),
    ],
  },
  {
    version: '0.3.1', date: '2027-01-01', title: N_("Ghost cars and WATCH are back"), photo: 'greece',
    changes: [
      FIX(N_("Ghost cars and WATCH work again: our live server was offline and has moved to a new home. Your app finds it by itself.")),
      BETTER(N_("CODRIVER: voice that goes through our server no longer loses words when a lot is said at once.")),
      BETTER(N_("Send diagnostics now also says whether the app reached our live server, and if not, why.")),
      NOTE(N_("This version is required from the dailies of 1 January.")),
    ],
  },
  {
    version: '0.3.0', date: '2026-12-31', title: N_("Career mode starts on 1 January"), photo: 'career-banner',
    changes: [
      NEW(N_("CAREER opens on 1 January at 01:00 UTC. Your place in the daily ranking decides your tier and your start money.")),
      NEW(N_("From 1 January you can choose a sponsor and buy your first car. Season 1 and its first rally start on Tuesday 5 January.")),
      BETTER(N_("More than 800 texts in the app and on the website have been rewritten in clear, neutral language.")),
      BETTER(N_("The new texts are available in all ten languages.")),
    ],
  },
  {
    version: '0.2.40', date: '2026-12-31', title: N_("A much faster app, in and out of the game"), photo: 'dailies',
    changes: [
      BETTER(N_("DOWNLOADS opens almost at once and no longer freezes twice a second while it is open, so scrolling is smooth.")),
      BETTER(N_("The app freezes far less in the first seconds after you start it.")),
      FIX(N_("Two bad faults fixed: the app could freeze after a rally stage, and our game mod could crash the game in its main menu.")),
      BETTER(N_("In the game, pages with long results lists cost far less frame rate. DAILIES no longer causes regular hitches.")),
      BETTER(N_("The mouse wheel scrolls about three rows a turn in the game, not one, and further in the app's window.")),
      NEW(N_("Long boards in the game show the first 100 drivers, with SHOW ALL under them. Your own time stays in view.")),
      FIX(N_("One broken community stage no longer takes all the others out of the game: it alone is left out, and its card says why.")),
      FIX(N_("A mod its maker sent again as a new one now takes the old one's place, instead of saying a file is in the way.")),
      NEW(N_("DOWNLOADS: sort by newest or last updated, see which version you have, and look through all liveries in one list.")),
      BETTER(N_("Far fewer \"are you sure?\" windows: DRIVE just goes. The app asks before the stage you are on ends or your credits are spent.")),
      NEW(N_("REPLAY › WATCH also works with a mod's car, free camera included, if you have the mod. If not, it says which one you need.")),
      FIX(N_("Linux: ACR Daily opened with protontricks-launch now updates itself and opens again. Thanks to woldendans.")),
    ],
  },
  {
    version: '0.2.39', date: '2026-12-30', title: N_("Updates that go through, and names you can hide"), photo: 'greece',
    changes: [
      FIX(N_("Updating no longer fails with \"one of its files is in use\" because the game or another program still has one of our files open.")),
      FIX(N_("The app no longer freezes for a while after a stage when your wheel's driver fails in the background.")),
      FIX(N_("Community stages and the rally school can now be made on PCs with an older processor, where a tool stopped with \"illegal instruction\".")),
      BETTER(N_("If the ACR DAILY tile is missing in the game, the app's window now says why and what to do.")),
      BETTER(N_("WATCH says when drivers are on a rally that hides its stages, instead of looking empty.")),
      BETTER(N_("\"Saving your official time\" shows what really happens, with the seconds left, and is full only once your time is in.")),
      NEW(N_("Ghost cars: a key or wheel button of its own hides only the drivers' names while you drive. The cars stay.")),
      NEW(N_("SETTINGS › Timer: switch off the gap to the leader while driving. The timer then only says LIVE and how far you are.")),
      BETTER(N_("RALLIES: SORT and SHOW are lists to pick from, MINE shows the ones you are driving, and your choice is there again next time.")),
      NEW(N_("Organizers: send one message to all drivers of your event, or only to those who haven't started or are still driving.")),
    ],
  },
  {
    version: '0.2.38', date: '2026-12-30', title: N_("Watching a replay no longer ends your rally"), photo: 'replay',
    changes: [
      FIX(N_("Pausing a stage to watch the game's replay no longer ends your run as \"restarted\". It counts as a pause, in rallies, dailies and ranked.")),
      FIX(N_("Installed tracks and cars that were missing in the game are back: from ACR Launcher, ACR Builder and other mod tools. The game waits until its lists are ready.")),
      FIX(N_("The progress bar no longer stands at 99% for minutes. A step that takes longer than usual says so, with its time.")),
      BETTER(N_("Large pages in the game, like DAILIES, open with a much shorter freeze: a long list is filled in while you see its top.")),
      NEW(N_("MULTIPLAYER: your own championships are at the top of the list, with the open round and the time left in it.")),
      NEW(N_("DOWNLOADS: hide the tracks and cars you don't care for, pick several values in one filter, and find your filters as you left them.")),
      NEW(N_("Rallies: organizers choose what a stage missed before rejoining counts as: a fixed time, or the slowest time + X minutes.")),
      BETTER(N_("Licences: DRIVE asks first only when the game has to restart.")),
      FIX(N_("Started while the stage lists are being made, ACR Daily says so in a small window and no longer opens several times.")),
      FIX(N_("\"The app closed by itself\" is no longer asked when it didn't.")),
      FIX(N_("Rallies: a DNF the stewards took back no longer returns by itself.")),
      BETTER(N_("If your antivirus removes the licence stage builder, ACR Daily tells you so and what to do.")),
    ],
  },
  {
    version: '0.2.37', date: '2026-12-29', title: N_("Your wheel's buttons keep working in ACR Daily"), photo: 'greece',
    changes: [
      FIX(N_("Wheel buttons no longer stop working in ACR Daily after a while: 0.2.36 could lose your wheel between stages until you restarted the app.")),
      FIX(N_("Rallies: a time the stewards set for you stays. Your app could send the old DNF again and undo it.")),
      NEW(N_("DOWNLOADS › TRACKS: Dobka - Partecznik by Krzysztof Dej, 5.7 km of tarmac and gravel in Poland. Also for Rally Weekend and events.")),
      FIX(N_("The tyres you pick in ACR Daily reach your car. After another race in the same session, the picks could go to that old race and get lost.")),
      FIX(N_("An event without ABS or traction control now switches them off in the race you're driving, not in one before it.")),
      BETTER(N_("Monte Carlo's snow tyre is now called Tarmac snow, so it isn't mistaken for Sweden's.")),
      FIX(N_("ACR Daily no longer looks at car setup pages the game has already closed. That could have crashed the game.")),
      FIX(N_("UPDATE works again right after an update that failed, even with its message still open.")),
      FIX(N_("Dates in your language no longer cause an error on a Windows set to another language.")),
    ],
  },
  {
    version: '0.2.36', date: '2026-12-29', title: N_("Ghost cars that cost you far fewer frames"), photo: 'wales',
    changes: [
      BETTER(N_("Driving with many ghost cars is much smoother: with ten of them at night, about a third more frames per second in our tests, and more on slower PCs.")),
      FIX(N_("A driver in a car your game hadn't loaded yet could freeze it for up to half a second. Now it's under a tenth of a second.")),
      BETTER(N_("If ghost cars still slow your game down, ACR Daily shows fewer of them by itself and tells you. They come back once there's room.")),
      NEW(N_("SETTINGS › In-game displays › Most cars at once: choose to see the 3, 5 or 10 nearest ghost cars.")),
      FIX(N_("The app never closes the game while you're on a stage any more because new stages are ready. It waits until you're in the main menu.")),
      FIX(N_("A comment you hadn't sent when the app closed is asked for again when you open it.")),
      FIX(N_("ACR Daily's pages in the game no longer hitch each time a new time or live count comes in, like on DAILIES.")),
      FIX(N_("In rain or snow, the road now stays as the event set it until your clock starts. Before, it got wetter the longer you waited.")),
      FIX(N_("If the game crashes while a stage is being set up, the app says so at once and names other mods that could be the cause.")),
      FIX(N_("Wheels and controllers are now read in a process of their own: a failing driver can no longer close ACR Daily.")),
      NOTE(N_("REMIX stages ACR Daily made for events are now deleted from your PC, 1 to 2 GB each: the last of those events is over. Licence stages stay.")),
      NOTE(N_("SETTINGS › Send diagnostics now also says how busy your PC was while you drove, with a few known programs like Discord or SimHub, to find short freezes.")),
    ],
  },
  {
    version: '0.2.35', date: '2026-12-28', title: N_("Wet and snowy roads in rallies"), photo: 'sweden-4',
    changes: [
      NEW(N_("Rallies: the organizer can set the road at the start of each stage: dry, damp, wet, soaked, some snow or covered in snow.")),
      NEW(N_("Shakedown: if the organizer allows it, you can repeat it until you start SS1. Press SHAKEDOWN AGAIN beside CONTINUE.")),
      NEW(N_("Events without driving aids: ACR Daily switches your ABS and traction control off for you, and puts your own settings back afterwards.")),
      NOTE(N_("Ranked rallies and the World Rally Series now always have the game's Complete start: you drive up to the line. ACR Daily sets it, and puts yours back.")),
      BETTER(N_("Rallies: if you began a stage and didn't finish it, the app warns you before a second start, which ends your rally (DNF).")),
      FIX(N_("ACR Daily's box no longer covers the game's car setup page.")),
      FIX(N_("On some PCs the game stood still for up to 3 seconds on a stage while our game mod waited for a file. The game no longer waits for it.")),
      FIX(N_("Shared mods in DOWNLOADS: unpacking a big one now shows how far it is instead of staying at 0 %, and CANCEL stops it.")),
      FIX(N_("\"ACR Daily is closed\" in the game: its X works now, and it stays away from replays and Photo Mode with the game's controls hidden too.")),
      FIX(N_("Stages built on your PC: the ACRDaily-build folder no longer looks like a second copy of the game (24 GB). An old one is cleared at the app's start.")),
      FIX(N_("A stage that couldn't be built on your PC now says which check failed, not the last one that passed.")),
      FIX(N_("DOWNLOADS › TRACKS: Czarna Góra can be installed now. One of our checks refused it, because much of its scenery is far from the road.")),
    ],
  },
  {
    version: '0.2.34', date: '2026-12-28', title: N_("A clear view of the results in ranked rallies"), photo: 'alsace',
    changes: [
      FIX(N_("Ranked and World Rally Series: our big BREAK board no longer covers NEXT STAGE and the times on the game's results screen.")),
      BETTER(N_("On the results screen, the countdown to your next stage is now on a small board in the bottom right corner.")),
      FIX(N_("DOWNLOADS: a track no longer says Installed while the game's rallies don't have it. It says why, if the app knows, and TRY AGAIN adds it.")),
      BETTER(N_("DOWNLOADS › CARS: X7R1's Ford Puma Rally1 2024 has a new version, V3. It takes the place of both older ones, with and without the helmet camera.")),
      NEW(N_("CAREER on the website: bid in the auction house at acrdaily.com too, not only in the app.")),
      NEW(N_("DOWNLOADS › TRACKS: Czarna Góra by Marcin Steblej, 16.8 km of tarmac from Rajd Dolnośląski in Poland.")),
      FIX(N_("An update no longer leaves you without the app: if one of its files is in use, your old version comes back and opens again.")),
      FIX(N_("Your own shared mod: the app no longer keeps asking you to close the game when it is closed already.")),
      FIX(N_("DRIVE no longer restarts the game again and again after you've corrected the date on your PC.")),
      BETTER(N_("\"ACR Daily is closed\" over a stage: close it with its X. It no longer shows in replays and Photo Mode.")),
      BETTER(N_("MODS on the website: send in your stage or car without driving it first. Once it's in DOWNLOADS, the first clean run, by anyone, opens it for events.")),
      BETTER(N_("LICENCES: if another mod keeps a test from starting, the app now names that mod's file.")),
    ],
  },
  {
    version: '0.2.33', date: '2026-12-26', title: N_("Share your own mods, and race on them online"), photo: 'community',
    changes: [
      NEW(N_("MODS on the website: send in your own stage or car and drive each stage clean once. Once it is checked, everyone has it in DOWNLOADS.")),
      NEW(N_("Rate every stage, car, livery and setup with 1 to 5 stars: click the stars in DOWNLOADS or on the website. Sort by top rated to find the good ones.")),
      NEW(N_("Published mods are in the pool, for community time trials and your own events.")),
      NEW(N_("Shakedown, one stage to try the car that counts for nothing: in ONLINE RALLIES if the organizer adds one, in ROAD TO PRO before every championship rally.")),
      NEW(N_("ACR LAUNCHER opens ACR Launcher, the mod manager. DOWNLOADS lists its library and shows what's in your game: stages and cars from it can be driven here too.")),
      NEW(N_("DOWNLOADS › MY MODS: FIND MODS ON THIS PC finds stages and cars that aren't in your game yet, like a zip you never installed. INSTALL puts them in.")),
      NEW(N_("ROAD TO PRO from Season 1: during a rally, its results go up to the last stage you've finished. Organizers can turn this on for their own rallies.")),
      NEW(N_("DOWNLOADS › TRACKS: Rallye du Touquet by Neyte has a sixth stage, Lebiez - Créquy, and service parks. Your times on the other five stay.")),
      BETTER(N_("DOWNLOADS › TRACKS: Olecko by SKNN has a new version, now under Rally Poland 24: rebuilt junctions, hay bales that stop you, a lighter load on your PC.")),
      BETTER(N_("DOWNLOADS: SAPPORO TEINE RALLY SCHOOL 0.9.6 by Uzu Rally Lab: the right tyres in the snow, a fairer off-road rule, no run-up before the start.")),
      FIX(N_("Mods with sounds or names of their own work side by side. Japanese co-drivers silent with car mods? Update the Japanese Language Pack (0.10.1).")),
      FIX(N_("Rallies that go from snow to tarmac no longer keep the snow setup. An app left open installs a required update. DRIVE on Linux restarts the game properly.")),
    ],
  },
  {
    version: '0.2.32', date: '2026-12-26', title: N_("Fixes for ranked rallies, and clearer crash reports"), photo: 'sweden-3',
    changes: [
      FIX(N_("Ranked and World Rally Series: if the app closed during a stage, driving that stage again afterwards is no longer a DNF.")),
      FIX(N_("Events and ranked: starting Forêt de Munster right after Forêt in Alsace is no longer taken for a restart that ends your rally.")),
      BETTER(N_("SETTINGS › Send diagnostics now includes why ACR Daily itself closed or crashed, so we can fix it.")),
      BETTER(N_("DOWNLOADS: when a file you downloaded yourself can't be found or is the wrong version, the app now says so and what to do.")),
      NEW(N_("If ACR Daily closes while you're on a stage, the game now shows a warning and tells you what to do.")),
      NEW(N_("SETTINGS › In-game displays: set a key, or a wheel or pad button, to hide and show the ghost cars while you drive.")),
      BETTER(N_("DOWNLOADS › TRACKS: RP24 Szuter (Olecko) by SKNN has a new version: the road on its real line and width, and a lighter load on your PC.")),
      BETTER(N_("DRIVE now asks you to update a community track first when its road has changed since your version.")),
      NEW(N_("Drivers without a profile picture or a flag now show a \"?\" one, in the app and on the website.")),
      BETTER(N_("Tracks and cars kept in subfolders of the game's mods folder now show in the game's menu together with those from DOWNLOADS.")),
      FIX(N_("REMIX and licence stages whose files were taken out of the game by something else now leave the game's menu too: picking one could crash it.")),
      FIX(N_("ACR Daily no longer switches off your other UE4SS mods. Any it had switched off need switching on once more.")),
    ],
  },
  {
    version: '0.2.31', date: '2026-12-25', title: N_("Six new stages: PEC de Fafe, Giraglia and four in the Contour desert"), photo: 'pf-fafe',
    changes: [
      NEW(N_("DOWNLOADS › TRACKS: PEC de Fafe by PF track creator, 11 km of Rally de Portugal gravel, built on your PC. Also for Rally Weekend and events.")),
      NEW(N_("DOWNLOADS › TRACKS: Macinaggio - Centuri by vbrdjgreg, 13.4 km of tarmac from Corsica's 2006 Giraglia. Also for Rally Weekend and events.")),
      NEW(N_("DOWNLOADS › TRACKS: four Contour stages by generaljudas, desert gravel from 1.3 to 15 km. Also for Rally Weekend and events.")),
      NEW(N_("DOWNLOADS › TRACKS: pick tracks by country, author, surface or what's installed, or search. Each track's credits are now a click away.")),
      NEW(N_("Linux, a first version: install ACR Daily next to the game with protontricks and it finds the game by itself. How to: acrdaily.com/guide")),
      NEW(N_("Results of a past daily or time trial week show wheel, gamepad or keyboard next to the assists, and can be filtered by it.")),
      NEW(N_("SETTINGS: with ghost cars on, the drivers' names over them can now be switched off.")),
      NEW(N_("SETTINGS: choose which parts of the post-race interview you see: the question, the voice message, the text.")),
      FIX(N_("Ghost cars no longer stay parked at the stop control: they go once their driver's results screen opens, or a few seconds after they stop.")),
      FIX(N_("Writing a comment after a stage: the box no longer closes on its own while you type.")),
      FIX(N_("Pressing DRIVE on a licence test whose stage is missing from the game no longer crashes the game.")),
    ],
  },
  {
    version: '0.2.30', date: '2026-12-25', title: N_("Fixes: no more false retirements in events, and times that get sent"), photo: 'leagues',
    changes: [
      FIX(N_("Smoother driving: ACR Daily did needless work in the game on every frame, with ghost cars off too. Still stutters? Use Send diagnostics.")),
      FIX(N_("A stage driven outside your event, like a time attack or practice, no longer counts as the event's run, so it can't put you out.")),
      FIX(N_("Cockpit-only events: if the game hangs or crashes, it no longer counts as leaving the cockpit camera.")),
      FIX(N_("DRIVE no longer stops when you have a mod with a hyphen in its stage's name.")),
      FIX(N_("A finished run is kept on your PC until the server has it. Closing the app too soon no longer loses your time.")),
      FIX(N_("When the stewards cancel the last stage of a rally, you're finished without driving it.")),
      FIX(N_("CAREER shows a finished rally at once. The Warm-Up could still say 7 / 8 for a moment after the last stage.")),
      BETTER(N_("The Warm-Up pays its €5,000 for finishing as soon as you finish, not when the rally closes.")),
      BETTER(N_("Gold is easier to reach in eight licence tests that asked for too fast a time, like Club 4.")),
    ],
  },
  {
    version: '0.2.29', date: '2026-12-24', title: N_("RP24 Szuter, and smoother replays from inside the car"), photo: 'replay',
    changes: [
      NOTE(N_("Merry Christmas from ACR Daily! Thank you for driving with us.")),
      NOTE(N_("Ghost cars are now ON for everyone: drivers on your stage show as cars in the game. Turn off: SETTINGS › Ghost cars. Sorry if you have to do it again :)")),
      NEW(N_("DOWNLOADS › TRACKS: RP24 Szuter by SKNN, Masuria gravel ending with Rally Poland 2024's Olecko stage. Rally Weekend and events too.")),
      NEW(N_("DOWNLOADS › TRACKS, free from Albert Palahí: Semetín, a Barum Rally classic, and from 25 December, 04:00 UTC, the full Tossa de Mar with six stages.")),
      NOTE(N_("Stage swap on 25 December, 04:00 UTC: full Tossa for its demo, Neyte's Touquet pack for his three old stages. Rallies that open after it need the new ones.")),
      FIX(N_("REPLAYS and TV: no more stutter on the cockpit, in-car and passenger cameras. The game's co-driver no longer tries to call the notes of the car you watch.")),
      FIX(N_("Sign in with Steam on networks that block the app's server address: the app switches to acrdaily.com by itself.")),
      BETTER(N_("Jaszkowa Reverse shows under its own name, and under Poland, in the game's menus.")),
      BETTER(N_("Setting up the game now shows its progress in % and about how long is left.")),
      NEW(N_("WHAT'S NEW has a Previously button: a list of every version before, each with its own page. In the game's SETTINGS too.")),
      FIX(N_("DOWNLOADS: the scrollbar can be dragged with the mouse, and Page Up and Page Down work. The same drive is no longer listed twice.")),
    ],
  },
  {
    version: '0.2.28', date: '2026-12-23', title: N_("X7R1's Ford Puma Rally1, and community cars side by side"), photo: 'x7r1-puma-rally1',
    changes: [
      NEW(N_("DOWNLOADS › CARS: the Ford Puma Rally1 2024 by X7R1, one car for tarmac and one for gravel, with or without the helmet camera. For offline practice.")),
      FIX(N_("You can have several community cars in the game together. Before, only one of them showed in the car list.")),
      BETTER(N_("Mitsubishi Evo VIII 3.1.0.4 by JJ SimLab: its engine sound is fixed. If you have the older one, update it in DOWNLOADS › CARS.")),
      FIX(N_("CAREER's dates: your tier and start money come on 1 January, and Season 1 starts with Monte Carlo on 5 January. Its calendar says so now.")),
    ],
  },
  {
    version: '0.2.27', date: '2026-12-23', title: N_("Goworów in the snow and on gravel, split times you can hide"), photo: 'acrp-goworow-snow',
    changes: [
      NEW(N_("Two new stages in DOWNLOADS by Marcin Steblej: Goworów Snow and Goworów Gravel, 14.4 km each. Rallies, cups and time trials can be set on them too.")),
      NEW(N_("SETTINGS › Timer › Show split times: turn it off and no split window opens while you drive. Your finish always shows.")),
      FIX(N_("DRIVE no longer says a community stage is missing when you have it: Goworów, Spalona, or Fafe, Ouninpohja and Laukaa put in by hand.")),
      FIX(N_("SAPPORO TEINE RALLY SCHOOL 0.9.5 in DOWNLOADS: the versions before it turned the game's off-track rules off on every stage. Please update it.")),
      NEW(N_("DOWNLOADS › COMMENTARY: Uzu Rally Lab's Japanese Language Pack, the game's menus in Japanese and two Japanese co-drivers.")),
      NOTE(N_("On 25 December, 04:00 UTC, Neyte's Rallye du Touquet pack of five stages takes the place of the three there now. It needs this version.")),
    ],
  },
  {
    version: '0.2.26', date: '2026-12-22', title: N_("Road to Pro opens with the New Year Warm-Up"), photo: 'sweden-3',
    changes: [
      NEW(N_("CAREER's preseason: the New Year Warm-Up, 8 stages in Sweden, Alsace and Greece until 1 January, in a Peugeot 208 Rally4 lent for it, repairs free.")),
      NEW(N_("The Warm-Up pays for finishing, for your place and for the Power Stage. Find it on HOME's CAREER tile, or in RALLIES.")),
      NEW(N_("CAREER has its own tab in the top menu, with two parts: Road to Pro and Licences. PRACTICE is now SCHOOL and opens the school's page directly.")),
      NEW(N_("RANK: a new number for ranked and World Rally Series sessions. Everyone starts at 1200. With 6 or more signed up, a session moves it.")),
      NEW(N_("CAREER's shops are open: DEALER, packs, AUCTION HOUSE, GARAGE. Licence medals pay career money, the ones you have too.")),
      NOTE(N_("On 1 January, 01:00 UTC, the daily ranking sets everyone's tier and start money. Season 1 starts on 5 January with Monte Carlo. More in CAREER's ABOUT tab.")),
      BETTER(N_("RALLIES: an event in several countries shows its first country's photo, and Sweden's events have their photo again.")),
      NEW(N_("COMMUNITY: 24 stages. Fafe and Ouninpohja by Balti Racing, Laukaa by Lari Hoppula, Goworów and Spalona in Poland by Marcin Steblej.")),
      NEW(N_("Rallies, championships, cups, 1V1s and time trials can be set on Fafe, Ouninpohja, Laukaa, Goworów and Spalona, with their maps on satellite pictures.")),
      NEW(N_("DOWNLOADS has MY MODS: drop a mod's .zip, .7z or .rar on it and it goes into the game. ✕ takes it out again.")),
      NEW(N_("Every mod has a dot, green, yellow or red, and the reason when something is wrong with it.")),
      NEW(N_("PROBLEM REPORT, in MY MODS, saves a file with your mods and logs for whoever helps you, without your name or Steam id. Nothing is sent.")),
    ],
  },
  {
    version: '0.2.25', date: '2026-12-20', title: N_("Assists on the results, everyone on the school's map"), photo: 'dailies',
    changes: [
      NEW(N_("Results show what each run was driven with: ABS, traction control and cockpit view, lit when used. Dailies once the day is over, time trials once the week is.")),
      NEW(N_("SCHOOL: the big map (M) shows every driver free roaming and the SCHOOL DAILY's start. The minimap keeps the daily at its edge.")),
      BETTER(N_("SCHOOL DAILY: from 22 Dec the hill climb is two times, TARMAC CLIMB and GRAVEL CLIMB, split where the road turns to gravel. Finish marks show from 300 m.")),
      FIX(N_("No more crash on DRIVE into the school while the other drivers' cars were still loading.")),
      FIX(N_("The school is no longer reported missing from the game's list of stages after every restart.")),
      FIX(N_("SCHOOL with no WEATHER & TIME picked: its weather and time of day now come from the school itself.")),
      BETTER(N_("RANKED results with six stages: the drivers' names keep their room. CODRIVER: the phone's QR code also shows its link, with COPY LINK.")),
      BETTER(N_("Freezes: Send diagnostics now includes the game mod's frame timings, and the mod no longer opens its files again while you drive.")),
    ],
  },
  {
    version: '0.2.24', date: '2026-12-19', title: N_("The school's map is back, RANKED out of your way"), photo: 'school-uzu',
    changes: [
      FIX(N_("SAPPORO TEINE RALLY SCHOOL 0.9.4 in DOWNLOADS: FREE DRIVE's map, minimap and activities are back, and no crash when its stage is missing.")),
      FIX(N_("The school's replay before a lesson no longer shows ACR Daily's cones and props on the plaza.")),
      BETTER(N_("RANKED: the big board is now top right on the stage, off the road and the countdown. The small one is bottom right, off the repair times.")),
      BETTER(N_("RANKED: no interview in the break between stages. Once your session is over, each stage's interview comes one after another.")),
      FIX(N_("MULTIPLAYER results: long event names and lists of places stay in their column.")),
      BETTER(N_("DOWNLOADS says where installed tracks, cars and liveries are (the game's own folder) and how much each folder holds. OPEN GAME FOLDER opens it.")),
    ],
  },
  {
    version: '0.2.23', date: '2026-12-18', title: N_("SCHOOL DAILY in any weather"), photo: 'school-uzu',
    changes: [
      NEW(N_("SCHOOL DAILY counts in any weather and time of day. The leaderboard shows each time's weather as an icon, and its time of day.")),
      BETTER(N_("A licence test's DRIVE says what is in its way: a rally in progress is asked about, and a changed stage starts the game again on the test.")),
      FIX(N_("A community stage no longer goes missing from the app after a time trial on it.")),
      FIX(N_("DOWNLOADS: the cards in the queue keep their width and no longer push the others out of the window.")),
    ],
  },
  {
    version: '0.2.22', date: '2026-12-18', title: N_("The rally school starts with remixed stages"), photo: 'school-uzu',
    changes: [
      FIX(N_("SAPPORO TEINE RALLY SCHOOL with remixed stages installed: the app brings ACR Remixer's tables up to date, so the school starts instead of crashing.")),
      BETTER(N_("If the school isn't in the game's list of stages yet, PRACTICE says so instead of starting it: close the game and ACR Daily adds it.")),
    ],
  },
  {
    version: '0.2.21', date: '2026-12-18', title: N_("Service parks that repair, CUSTOM events in sessions"), photo: 'greece',
    changes: [
      FIX(N_("World Rally Series: your car reaches the service parks before SS4 and SS6 with its damage, and their time goes on repairs.")),
      BETTER(N_("RANKED: at a change of country the break says what to do: back to the main menu, then CONTINUE on RANKED.")),
      FIX(N_("The break's countdown no longer jumps straight to your turn when your PC's clock is corrected.")),
      FIX(N_("SAPPORO TEINE RALLY SCHOOL with London installed: both go in the game's stage list, and the school starts instead of crashing.")),
      NEW(N_("CUSTOM events in several sessions: the results add up across them, by each driver's best start or average. Set it up on the website.")),
      NEW(N_("CUSTOM events can send their results to the maker's own website, as rallies and championships do.")),
    ],
  },
  {
    version: '0.2.20', date: '2026-12-18', title: N_("A rally school, PARTY mode and a new HOME"), photo: 'school-uzu',
    changes: [
      NEW(N_("PRACTICE: SAPPORO TEINE RALLY SCHOOL by Uzu Rally Lab. Install it in DOWNLOADS, then take its lessons or drive freely with everyone online.")),
      NEW(N_("SCHOOL DAILY: a new run, car, weather and time each day in the school's free drive. A time on its board: +40 credits, each daily task +20.")),
      NEW(N_("PARTY: friends on one PC take turns at the Service Park, in a party rally or the dailies. Each driver's time counts as their own.")),
      NEW(N_("Sign in with your phone: scan the QR code in the launcher or the game. You can also sign in by email, or add an email on your driver page.")),
      NEW(N_("A co-driver on a phone: scan the driver's QR code, sit in, and be named in the results without the game.")),
      NEW(N_("RANKED: a small WAIT / GO board top right in the pause menu, the results and the Service Park, for when the game starts you by itself.")),
      BETTER(N_("HOME in the game: CAREER is out for now; the bottom row is ONLINE RALLIES, WATCH and PRACTICE.")),
      BETTER(N_("COMMUNITY is no longer in the game: tracks, cars, liveries and car setups are in DOWNLOADS, in the ACR Daily app.")),
      NEW(N_("Keep your downloads on any drive: DOWNLOADS › CHANGE FOLDER. LEGACY MENU opens the app's whole window, with the game's tabs.")),
      FIX(N_("Penalties given after the finish line are counted, even when you leave the results screen quickly.")),
      FIX(N_("FREE CAM no longer keeps flying after a key is let go, and names stay over their cars.")),
      FIX(N_("A PC crash no longer signs you out or resets the app.")),
    ],
  },
  {
    version: '0.2.19', date: '2026-12-16', title: N_("One place for every download"), photo: 'remix',
    changes: [
      NEW(N_("DOWNLOADS in the launcher: commentary, tracks, cars, liveries and licence stages in one place, without starting the game.")),
      NEW(N_("FREE CAM in WATCH: press F and fly around like a drone, with the mouse and W A S D. Everyone's name is over their car.")),
      NEW(N_("Pick as many as you want: they are done one after another, each with a progress bar, and you can cancel any of them.")),
      BETTER(N_("Liveries in DOWNLOADS are picked by car, and sorted by rating, newest or most downloaded.")),
      NOTE(N_("Tracks, cars, commentary and whole licences are now downloaded in the app. Liveries, and what DRIVE needs, still install in the game.")),
      FIX(N_("Licence times that were never sent: on many Club stages the app took the finish for a DNF.")),
      FIX(N_("Licence stages rebuilt: no more signs or rocks in the air, grass through the road, or holes beside corners. Build them once more: your times stay.")),
      FIX(N_("RANKED TV follows World Rally Series events from one country to the next, and to the last stage.")),
      BETTER(N_("Licence stages are built much faster, and BUILD ALL makes up to three at once.")),
      BETTER(N_("All five licences can stay installed (about 90 GB), each stage stored once. Remove a licence in the launcher to free space.")),
      BETTER(N_("SETTINGS is in tabs: GENERAL, IN-GAME DISPLAYS, MICROPHONE, WATCH and ABOUT.")),
      NEW(N_("The post-race interview can be turned off: SETTINGS › GENERAL.")),
    ],
  },
  {
    // World Rally Series '27 (src/wrs.js, the user 15 Dec 2026): the preseason from 18 Dec, Season 1 from 8 Jan 2027;
    // its sessions in RANKED (a card a round, the car picked once), its pages /wrs and /wrs/<round>.
    version: '0.2.18', date: '2026-12-15', title: N_("World Rally Series '27"), photo: 'leagues',
    changes: [
      NEW(N_("World Rally Series '27: a season championship for the World Rally Cars. One event a weekend, six sessions: Friday, Saturday and Sunday at 12:00 and 20:00 UTC.")),
      NEW(N_("Three days, six stages: a short service park after SS3, a long one before SS6, the power stage. Hardcore, no ABS, no TC.")),
      NEW(N_("Retired? Come back for the power stage after the long service park. Its top 20 get bonus points.")),
      NEW(N_("Points to the top 100 of each event, your best 8 of 12 count. A stage you don't finish counts as 30:00; with three starts or more, your average counts.")),
      NOTE(N_("Preseason on the next three weekends, just for fun and practice. Season 1 starts on Friday 8 January 2027, on Road to Pro's weeks.")),
      NEW(N_("Its calendar, standings and every event's itinerary on acrdaily.com/wrs.")),
      NOTE(N_("REMIX, the hardcore daily, ends after 15 December. Remixed stages stay for your own rallies and events: the best are in COMMUNITY › ACR REMIXER.")),
      BETTER(N_("WATCH and TV run smoother with many cars on the stage.")),
      FIX(N_("The streaming overlay shows as soon as ACR Daily starts, not only once WATCH runs.")),
    ],
  },
  {
    // since 0.2.16: MY CALENDAR (src/calendar.js, the user 14 Dec 2026: "a personal calendar directly synced" with Gmail
    // and Outlook); #679's saved time (68a40b4a); the drivers' names in the English and Japanese commentary (packs
    // en-6d06072982, ja-f1609701bd). Translated into the nine languages (14 Dec 2026).
    version: '0.2.17', date: '2026-12-14', title: N_("Your events in your own calendar"), photo: 'leagues',
    changes: [
      NEW(N_("PROFILE › CALENDAR: every event you are in, championship rounds, rallies, 1V1s, cups, live rallies and CUSTOM events, the next ones listed.")),
      NEW(N_("Subscribe in Google Calendar, Outlook or Apple Calendar in one click: it keeps itself up to date as you enter events and as their times change.")),
      NOTE(N_("Your calendar's link is yours alone. Shared it by mistake? NEW LINK makes another and the old one stops working.")),
      // (issue #679: the game sets its "turns to" weather to random after the run; leagues.changed_in_game)
      FIX(N_("A daily's time the game saved is no longer set aside as \"random weather\" after the run.")),
      BETTER(N_("The English and Japanese commentators say the names of over 1,300 drivers.")),
    ],
  },
  {
    // since 0.2.15 (14 Dec 2026): Club to World open (licences.js LC.openApp 0.2.16), driven again on acrd.14 (and
    // Fredriksberg's seven on acrd.15, LC.build: room to stop after the finish); medals
    // eased on the first real runs; DAILIES' cards on one grid; the in-game check of 14 Dec (modstart.py, the stage list,
    // the community banners). Translated into the nine languages (14 Dec 2026).
    version: '0.2.16', date: '2026-12-14', title: N_("All five licences open, and medals within reach"), photo: 'remix',
    changes: [
      NEW(N_("LICENCES: Club, National, Continental and World are open: 60 more tests, each timed from its start line to its finish line.")),
      BETTER(N_("LICENCES: the medal times are easier, set on your first runs: a good club driver now gets gold, and bronze is there for everyone.")),
      // (issue #140: remixer acrd.16 as the installer, our list without the remixer's rows: stagelist.remixer_above)
      FIX(N_("The game starts again after a whole licence goes in at once: the game's stage list is written right, with only the stages that are in the game.")),
      FIX(N_("DAILIES and TIME TRIAL: the cards line up, with their buttons and times level, and REMIX's rules no longer run over the next card.")),
      NEW(N_("Rallies, championships, cups, 1V1s and private time trials can be set on Neyte's, Seby31's and JAnVi's stages: the app gives them a Rally Weekend in the game.")),
      FIX(N_("CAREER › LICENCES: long test names fit on their tiles, and the test you pick stays readable.")),
      FIX(N_("COMMUNITY: Neyte's Bernieulles - Rollez now shows its own pictures in the game's menus.")),
      BETTER(N_("COMMUNITY: Neyte's, Seby31's and JAnVi's stages have pictures of their own on their cards.")),
      FIX(N_("COMMUNITY: two tracks put in at once both make it into the game's stage list, and the list is no longer made again every time the app starts.")),
      FIX(N_("When ACR DAILY's game mod doesn't start with the game (now and then, after big installs), the app starts the game again if it started it, or tells you.")),
      FIX(N_("A DRIVE the game turns down no longer leaves ACR DAILY stuck in the game until you answer its question in the app's window.")),
    ],
  },
  {
    // since 0.2.14 (test builds 0.2.14.N): Club to World open to test builds (licences.js LC.openApp), all 75 tests
    // autodriven with acrd.8; overtake.gg stages in COMMUNITY (Neyte x3, Seby31's Créquy; JAnVi's demo off). English only:
    // translate at release.
    // (released 13 Dec 2026 with Rookie only: the user kept Club to World closed for it, LC.openApp 0.2.16)
    version: '0.2.15', date: '2026-12-13', title: N_("Licence tests timed start to finish, and new community stages"), photo: 'remix',
    changes: [
      BETTER(N_("LICENCES: each test is timed from its start line to its finish line, by the game's own clock: no run-up. The leaderboards and medals start again.")),
      NEW(N_("New in COMMUNITY › TRACKS: three Rallye du Touquet stages by Neyte, and Créquy - St-Michel-sous-Bois by Seby31.")),
      BETTER(N_("Community stages from overtake.gg: download them on their page, and the app finds them in your downloads and puts them in your game, beside the others.")),
      BETTER(N_("ACR Remixer keeps itself up to date: a new version is fetched by the app as it needs it, with no app update.")),
      FIX(N_("A community stage you install shows in the game's menu at once, not only after the next REMIX stage.")),
      FIX(N_("LICENCES: every test ends at its stop control after the finish, with the results and SERVICE PARK (some Greek tests never ended).")),
      FIX(N_("LICENCES: no more ground over the road at the start of the Greek tests.")),
      FIX(N_("LICENCES: a test's time is sent when the clock stops at its finish line (Rookie 3, 10 and 12 said \"clock frozen away from the finish\").")),
      FIX(N_("The game stuck on its loading screen after the Rookie tests went in with 0.2.13: the app writes the game's stage list again.")),
      NEW(N_("COMMUNITY › TRACKS: JAnVi Stages (demo), twelve stages in Portugal, Sardinia, France and Finland.")),
      FIX(N_("REMIX and licence stages are made with JAnVi's stages in the game.")),
      FIX(N_("REMIX: the clock stops at the finish line (on the 12 Dec day it ran on to the end of the road).")),
    ],
  },
  {
    // since 0.2.13: licence tests made with remixer acrd.7 (acrd.6 ground, acrd.7 forest + gantries).
    version: '0.2.14', date: '2026-12-13', title: N_("Licence tests look finished"), photo: 'remix',
    changes: [
      FIX(N_("Licence tests: the start and finish arches now stand over their lines, so you see where a test ends.")),
      FIX(N_("Licence tests: a forest around the made-up part of the road, no more bare grey hills in the distance.")),
      FIX(N_("Licence tests: no floating plants or rocks, and no grass or ground over the road.")),
    ],
  },
  {
    // since 0.2.12 (5f659d4f..): CAREER > LICENCES (career-licences, CAREER's seasons off: ROAD TO PRO soon), the menu
    // (CAREER on HOME, CODRIVER split), licences on profiles, ACR DAILY's own remixer build (remixer/), #113-#121.
    // (Its line on splits, the dailies rated in groups of about 30, was taken out on 15 Dec 2026: splits were reverted
    // on 13 Dec 2026 and each daily is one race again, migrations/0074_splits.sql.)
    version: '0.2.13', date: '2026-12-12', title: N_("CAREER opens with LICENCES, and a cleaner REMIX"), photo: 'remix',
    changes: [
      NEW(N_("CAREER on the home screen: LICENCE is open now, ROAD TO PRO (seasons, a team, your own cars) is coming soon.")),
      NEW(N_("LICENCES (beta): the Rookie licence is open, 15 short tests. A medal on each earns it, gold on all the gold one. Club to World are coming soon.")),
      BETTER(N_("Licence tests are Single Rally Stages: RESTART after the finish for another go, and pick the next test in the game's menu.")),
      NEW(N_("Rookie's tests teach the basics: braking before the corner, pace notes, hairpins, crests, weight transfer, snow and rain.")),
      NEW(N_("Your licence on your profile, in the app and on the website.")),
      BETTER(N_("CODRIVER is split: its daily is a card on DAILIES, its casual lobbies are MULTIPLAYER's CODRIVER tab next to RANKED and CUSTOM.")),
      FIX(N_("REMIX: made by ACR DAILY's own build of ACR Remixer, with fixes for invisible walls and rocks, props without collision and gaps at the joins.")),
      NEW(N_("Results: star drivers, and show All, My team or Starred on timing sheets and standings.")),
      BETTER(N_("Hide a rally you are not interested in from the lists, and show it again whenever you like.")),
      BETTER(N_("CUSTOM events make their REMIX stages when you register, not when you press DRIVE.")),
      NOTE(N_("Stages by ACR Remixer (hiro98 and contributors, GPL-3.0-or-later), made on your PC from your own game.")),
    ],
  },
  {
    // since 0.2.11 (b72ed9cf..): #103/#112 (3ca19998), #104 (9d7a6b38), #105 (8de96a37), #108 (ba84eb1b),
    // #109 (441c6793), #110 (8b0137f5), a league's last stage reloaded (01bb5061), live rooms by stage (e8c36b21).
    version: '0.2.12', date: '2026-12-11', title: N_("A community car, and fixes for custom events and service"), photo: 'alsace',
    changes: [
      NEW(N_("New in COMMUNITY › CARS: JJ SimLab's Mitsubishi Evo VIII, installed in one click, for offline practice (dailies, leagues and CAREER use the game's own cars).")),
      FIX(N_("CUSTOM: the second event of the night lets its drivers in (they stayed waiting until a DNS).")),
      FIX(N_("Championships: when the game loads a rally's last stage again after its finish, your result counts (it was a DNF \"the event's stages changed in the game\").")),
      FIX(N_("Damage repaired at the Service Park no longer comes back at the first knock on the next stage.")),
      FIX(N_("After a rally's last stage, the game's Main Menu button no longer restarts the stage.")),
      BETTER(N_("No more short freezes every few seconds during rally events.")),
      FIX(N_("Tossa de Mar: the game's list no longer shows Thiérache, which crashed the game when picked.")),
      FIX(N_("Liveries: the car filter works again, and the list loads a page at a time.")),
      BETTER(N_("Live cars: you see every driver on your stage, whatever language their game is in.")),
    ],
  },
  {
    // since 0.2.10 (db93edcd..): championship live rounds (011b2df2), CUSTOM car choice (cca74131), credit chips (730380f6),
    // replays' 5 minutes (2b62e4ba), rating from the dailies (7207c6dd), teams without a limit (df08febd).
    version: '0.2.11', date: '2026-12-06', title: N_("Live championship rounds, your car in CUSTOM"), photo: 'leagues',
    changes: [
      NEW(N_("Championships: live rounds. Drivers register, then go one car at a time, and the results count in the season. Its owner and admins add them on its page.")),
      FIX(N_("CUSTOM: registering in the app lets you choose your car on an event with several cars or classes (it took the first one).")),
      NEW(N_("The credits a finish pays are shown on SS1, the time trial and CODRIVER.")),
      BETTER(N_("Replays: a DNF the server followed for up to 5 minutes is taken back by itself (was 1 minute).")),
      NOTE(N_("Your rating now counts only the two dailies, and cup matches only in cups started by the MINI CHALLENGE.")),
      BETTER(N_("Teams: no limit on the number of drivers in a team.")),
    ],
  },
  {
    // since 0.2.9 (0b0f1c35..): commentary redone (0d610af2, 34e14a1c, 44c621c7, 851a1d4e, 3783f27a, 718b89d3, 0ce743f5),
    // CUSTOM TV + private by code (c703d5d7), ranked late starts (3beb2548, 0de78f84, 633f3d39, cec9d0da), legs' last stage
    // (ed1a97bd), Thiérache's list (79f618b0), see-through ghosts switch (f5d3715e), slow frames (46a36b51), ranked chat
    // (d010b28b), standings bar (cfa6db9e, ea7db355).
    version: '0.2.10', date: '2026-12-06', title: N_("Livelier commentary, TV on custom events"), photo: 'corsica',
    changes: [
      BETTER(N_("WATCH TV commentary is livelier in every language: faster voices, real conversations between the commentators, times said the way people say them.")),
      BETTER(N_("Polish and Hungarian commentary recorded again with clearer voices.")),
      NOTE(N_("Every language has a new commentary pack: press UPDATE on yours in SETTINGS › Commentary.")),
      NEW(N_("CUSTOM: WATCH TV on every custom event under way. A private event is watched with its code.")),
      NEW(N_("Ghost cars: SETTINGS › See-through up close can be switched off if it costs you frames.")),
      BETTER(N_("Ranked chat: after TURN OFF, a small CHAT · TURN ON button stays on screen.")),
      FIX(N_("Ranked: a start a few seconds after your turn ended counts in that turn, with the seconds late as a penalty, not a huge jump start.")),
      FIX(N_("Events in legs: the game reloading a leg's last stage after the finish is no longer a DNF.")),
      FIX(N_("COMMUNITY: removing Thiérache no longer brings its stage list back later and crashes the game.")),
      BETTER(N_("Standings on the website: a sideways scroll bar stays at the bottom of the screen on long tables.")),
      BETTER(N_("The game mod logs slow frames and searches less while you drive, to help find the short freezes.")),
    ],
  },
  {
    // since 0.2.8 (aeccde54..): no aids = ABS + TC only everywhere (e7476d8f, cff019d1), commentary in 9 more languages
    // (60620b2f, 4dd4927e, 941c84cc..cd3264f6), WATCH's sub-tabs + INTERVIEWS (7daa7fa4, 28f0a6c2), commentary packs in
    // SETTINGS (978705f1), the ghosts' tyre sound (552e1131), HOME's WATCH tile (e2cebf2d), wheel buttons (87f6917a).
    version: '0.2.9', date: '2026-12-05', title: N_("Commentary in your language, a new WATCH"), photo: 'monte-carlo',
    changes: [
      NEW(N_("WATCH TV commentary in 10 languages, each with its own voices. Pick one in SETTINGS, where you download or remove each language.")),
      NEW(N_("WATCH has three tabs: LIVE, REPLAY and INTERVIEWS. INTERVIEWS plays the day's team radio messages, daily by daily, once you have driven it.")),
      BETTER(N_("HOME: the WATCH tile takes REPLAY's place. Your replays are in WATCH › REPLAY.")),
      FIX(N_("Tyre sounds are back: ghost cars no longer silence your car's tyres for the whole stage and its replay.")),
      FIX(N_("No-aids events allow the starting handbrake assist everywhere: only ABS and TC must be off.")),
      FIX(N_("The app no longer crashes when a wheel's buttons are read at a ranked start.")),
      FIX(N_("WATCH TV: many commentary fixes in every language; no goodbye when TV moves to the other daily.")),
    ],
  },
  {
    // since 0.2.7 (a1c20727..): the interview's comment box (e8fc53ad), stage scores for remixed stages only (e8fc53ad),
    // REMIX splits (e8fc53ad), custom events + crews (8540eda1, 562fffcb), TV fixes (decdef68, 20aca03a), several countries +
    // crews' voice (d58567cd), see-through ghosts (c5928a6d), drive alone + phone notes (820ffd13), Tossa (64c7440c, f15154aa),
    // the stage list after ACR Remixer's (51bbc007), community tracks in events (3a288bb3).
    version: '0.2.8', date: '2026-12-04', title: N_("MULTIPLAYER: ranked and your own events"), photo: 'leagues',
    changes: [
      NEW(N_("RANKED is now MULTIPLAYER, with two tabs: RANKED and CUSTOM.")),
      NEW(N_("Custom events: make your own multi-stage event on the website (stages, car, start time, gaps, how many drivers, a logo), public or private. It runs like ranked.")),
      NEW(N_("Crew events: a driver and a co-driver sign up as a pair. The co-driver rides in the driver's car and reads the pace notes.")),
      NEW(N_("Custom events can take stages from several countries and several car classes; each class has its own results.")),
      NEW(N_("Crew events: the driver and co-driver hear each other, and the game's own co-driver stays off on the event's stages.")),
      NEW(N_("CODRIVER daily and crew events: drive alone, or with a co-driver on a phone (a private QR code). Crew results list the co-driver beside the driver.")),
      NEW(N_("New in COMMUNITY: Albert Palahí's Tossa de Mar - Sant Feliu, a tarmac stage on the Costa Brava, in Free Practice and Rally Weekend.")),
      NEW(N_("Rallies, championships and custom events can use the community tracks (Tossa, Lousã, Thiérache, London). DRIVE offers to install a missing one.")),
      BETTER(N_("Ghost cars turn see-through when they come close to your car.")),
      FIX(N_("Rally Weekend's calendar no longer crashes the game when ACR Remixer's stages are installed.")),
      FIX(N_("REMIX: splits show the other drivers' times; the starting handbrake assist is allowed (only ABS and TC off); stages change country daily, joins checked.")),
      FIX(N_("TV: no more stutter after a driver pauses; a stopped car is called out only after a while; the drivers' poll shows when the commentators mention it.")),
    ],
  },
  {
    // since 0.2.6 (1fdb349f..0911dac8): the TV crash on a livery of another model (watch.livery_for), real weather
    // (6ea47e60), REMIX in any language (6ac80457), DRIVE's restart loop (9b28c32a), the REMIX card's banner (0911dac8).
    version: '0.2.7', date: '2026-12-04', title: N_("REMIX fixes and real weather"), photo: 'remix',
    changes: [
      NEW(N_("A rally can take the real weather of any place in the world: each stage gets that place's weather on its day, at its start time.")),
      FIX(N_("REMIX and remixed stages count with the game in any language: a game not in English left the run as practice, never sent.")),
      FIX(N_("REMIX: DRIVE no longer closes the game again and again when the stage is already in it.")),
      FIX(N_("The REMIX card in the game shows its picture.")),
      FIX(N_("WATCH TV no longer crashes the game when it follows a driver in another car than the daily's.")),
      FIX(N_("A driver's livery is only shown on the car followed when it was made for that car.")),
    ],
  },
  {
    // everything since 0.2.5 (9a86d0d1..cc0a7f8d): REMIX (62aa8cd0, d6dc70f3, 4f99b3f1, cc0a7f8d), remixed stages in
    // events (cb7a1ae8), stage scores + ACR REMIXER (306056ee, cc0a7f8d), the commentary x2 (8213419b, ae36beba), TV
    // (2446d5cd, 1e2237e8, 56d9e90d, 81392929, 6947c119, 8bea1baa, 597359a4, 0806f06a), Twitch (2f436d72, c5cd5a69,
    // 0f95198f), the interview in steps (0aa699a8), the displays in replay / Photo Mode (0806f06a), 3e557ed0, 4049a495.
    version: '0.2.6', date: '2026-12-03', title: N_("REMIX: a stage nobody has driven, every day"), photo: 'remix',
    changes: [
      NEW(N_("REMIX, a third daily: ACR Remixer joins pieces of the game's roads into a new stage on your PC. Hardcore, no ABS, TC or start assist, no respawns, one go.")),
      NEW(N_("Remixed stages in any event: rallies, championships, cups, 1V1s and time trials. The organizer picks a place, a seed and a length.")),
      NEW(N_("Score each stage from 1 to 10 in the post-race interview. COMMUNITY › ACR REMIXER lists the remixed stages drivers liked best, ready to drive again.")),
      NEW(N_("David, Ava and Jimmie have twice as much to say: hundreds of new chats, stories, jokes and arguments, sometimes both talking at once.")),
      NEW(N_("WATCH TV compares two close runs on the same road: one car named in red, the other in blue. Replays show the driver's name and team.")),
      BETTER(N_("WATCH TV plays team radio from both dailies, shows the studio while every car waits at its start, and goes quiet while it moves to the other daily.")),
      NEW(N_("Twitch subscribers of ACR Daily get a purple name on TV and on their driver page. Link your Twitch on your driver page.")),
      NEW(N_("ACR Daily's displays hide in the game's replay and Photo Mode. Want them there? SETTINGS › Timer › In replays and Photo Mode.")),
      BETTER(N_("The post-race interview is one window in three steps, with your stage score first.")),
      BETTER(N_("A daily you have already driven today says DRIVEN on its card in the game: one go a day.")),
      FIX(N_("Your post-race voice message is kept when you delete it and record it again. A league run that doesn't count now tells you why.")),
    ],
  },
  {
    // everything since 0.2.4 (735114f7..146a303c): the stream overlay without its AI voice (36741a4b), TV's poll, cameras
    // and finish times (293c6a22), Jimmie's segments and team radio (939ba2b2, 7181c988), the interview (a4f6a87b,
    // 52c26547), recalled team radios and the time left in hours and minutes (5a13dad2); its test builds (0.2.4.X)
    // show it under their own number. Translated at the release (9 languages).
    version: '0.2.5', date: '2026-12-02', title: N_("Team radio on TV, a fairer post-race interview"), photo: 'wales',
    changes: [
      NEW(N_("Your team radio message on RANKED too: after a ranked stage, record one and everyone watching RANKED TV can hear it.")),
      BETTER(N_("The post-race interview comes once your time is in, never at the finish line, and sits top left. Your comment key (F9) records or opens the box.")),
      BETTER(N_("Everyone on a daily, or on a ranked stage, gets the same question, so TV's poll adds up. Other events ask only for a comment.")),
      FIX(N_("Jimmie no longer goes silent after naming a driver: their team radio plays to the end, and earlier messages come back for viewers just tuning in.")),
      FIX(N_("Team radio sounds clear: no more static from a silent microphone, and the app tells you when it can't hear you. The commentary downloads as the app starts.")),
      FIX(N_("WATCH TV: the poll no longer pushes the speed dial off the screen, the roadside cameras see the car, and a finish shows the time with penalties.")),
      BETTER(N_("The time left for the dailies reads 7h 40m, not 7:40.")),
    ],
  },
  {
    // everything since 0.2.3 (68bad80..a9369c2): the calendar-day fix (1dfd80d), SETUPS (35eb5af, 5244587, f7271a2), the
    // NEXT STAGE save on the results screen (af000be), times sent with the game's save (6919f92), the tyres (c302150),
    // dynamic weather + rallies' Discord (f7271a2), the in-game displays (8e5ad7f, 27a2a22), CODRIVER (2176771, a9369c2),
    // RANKED / WATCH (13b2144, 4150a11, 50e441d, d191962, 2548b81), live splits (ed5ebe9), Santa + Nations Cup
    // (c8c18af, 0d1e5da); then (a9369c2..a4518f5): WATCH TV (c026c88..a39a0f0, 332b6eb, dd78331..a3e4a1b, 1e37c9f,
    // 8532329), the commentary (33f5f24..2ee77e6, 0d0c3a9: English as a download pack), the post-race interview and
    // team radio (dd78331, fc52b91, 7bdf5da, c95f1bb), hidden rallies (a18f1cb), cup round results (1cb7d91, c5fa991),
    // ONLINE RALLIES filters (f9cc353), CODRIVER on triple screens (de7cdd0) and the phone notes' language (80bb397);
    // its test builds (0.2.3.X) show it under their own number
    version: '0.2.4', date: '2026-12-02', title: N_("WATCH TV with commentary, car setups, changing weather"), photo: 'monte-carlo',
    changes: [
      NEW(N_("WATCH TV: a live show of the dailies and RANKED that picks the cars itself, with titles, replays of the big moments, a studio and aerial views.")),
      NEW(N_("Commentary on WATCH TV: David and Ava call the stage, Jimmie reports from the roadside. English for now, downloaded the first time you watch TV.")),
      NEW(N_("After a daily, a short post-race interview: answer a question, add a comment or a 20-second team radio message that WATCH TV may play that day.")),
      NEW(N_("SETUPS in COMMUNITY: share your setup for a car and stage, use someone else's, or send it as a file. DRIVE puts the one you pick on your car.")),
      NEW(N_("Changing weather: a rally or championship stage can turn to rain or snow during the stage, at the same moment of everyone's run.")),
      NEW(N_("Two special events: Secret Santa (5 Dec, a secret car, a Santa badge) and the Nations Cup, where countries race on their drivers' average time.")),
      BETTER(N_("Your time goes with the game's own result, penalties after the line included, and a crash or freeze on the results screen no longer loses the stage.")),
      FIX(N_("Tyres: the picker counts to the rally's real total (16, 24 or 36), and the tyres you pick are on the car even when DRIVE has to start the game.")),
      BETTER(N_("CODRIVER: a cleaner pacenote panel (Enter moves it on triple screens), the crew stays together after the finish, and the phone notes are in your language.")),
      BETTER(N_("Pages in the game update in place instead of flashing. ONLINE RALLIES can be sorted and filtered, and a cup round's results show once the round is over.")),
      NEW(N_("Organizers can turn on live splits, post the standings to their own Discord channel, and hide a rally or championship from the lists (joined by code).")),
      FIX(N_("DRIVE no longer stops with \"unexpected day in the Rally Weekend calendar\" when your own Rally Weekend in the game skips a day.")),
    ],
  },
  {
    // everything since 0.2.2 the app brings: REPLAYS (40bd8d2..1bff980), the whole car carried (a851847, 82b69d4,
    // 2a22ef9), HOME (bea6bb4), WATCH (9141f0c, 0430987, PR 100, 699e27c), the tile (0f9f619), CODRIVER's words
    // (a18b549, 699e27c), the supporters bar (2fb17af..acae0e0); its test builds (0.2.2.X) show it under their own number
    version: '0.2.3', date: '2026-11-27', title: N_("Replays, your whole car, CODRIVER in your language"), photo: 'alsace',
    changes: [
      NEW(N_("REPLAYS: every run is kept as a replay. Watch yours from the REPLAY tile in the game, or share its link.")),
      FIX(N_("A DNF from a lost connection, a frozen game or a result that never arrived is taken back by itself: your replay shows the run was driven.")),
      BETTER(N_("Your whole car goes on to the next stage as you left it: dents, panels, tyres, windscreen cracks and the repair screen.")),
      NEW(N_("CODRIVER: the pacenotes come in your language, in the words co-drivers there use.")),
      FIX(N_("CODRIVER: you can talk to your partner in the lobby already, not only once the stage starts.")),
      BETTER(N_("WATCH shows only the event's own cars, each driver's flag by their name, and its keys on screen: Left / Right driver, Up / Down camera.")),
      FIX(N_("WATCH: your own car no longer stands in the way of the car you follow, and its livery is no longer mixed with the one you watch.")),
      FIX(N_("WATCH from the cockpit or the passenger seat: the wheels stay under the car.")),
      BETTER(N_("HOME in the game: ONLINE RALLIES, CODRIVER, REPLAY and COMMUNITY under EVENTS and RANKED.")),
      FIX(N_("The ACR DAILY tile stays on the menu after SEARCH LOBBIES.")),
      FIX(N_("CONTINUE after a crash on a rally across several places or days no longer says to drive the first stages again. It starts at the stage you are on.")),
      NEW(N_("The launcher thanks the drivers who support ACR DAILY on Buy Me a Coffee. Apps too old to run update themselves.")),
    ],
  },
  {
    // CODRIVER (9594476..58f1c07, 01d8b02), special events (b9e29e8, 18a97d3), Oxmod's Thierache (b44aa6d, ef7475a),
    // Steam sign-in (a4722ca), the broadcast feed (548ed1c), event settings at DRIVE/CONTINUE (0b15df7); its test
    // builds (0.2.1.X) show it under their own number; the wheel in ACR DAILY, the tile after another mode, the start
    // line naming the conditions (release-0.2.2); required from the 26 Nov dailies
    version: '0.2.2', date: '2026-11-26', title: N_("CODRIVER, special events and Thiérache"), photo: 'thierache',
    changes: [
      NEW(N_("CODRIVER: a daily for two. One drives, the other reads the pacenotes, and you hear each other like a crew in the car.")),
      NEW(N_("Special events: the Skoda Saturday Challenge, Saturday 28 November at 12:00 UK time. Free to enter, 50 credits for every finish. Sign up any time in RANKED.")),
      NEW(N_("WATCH LIVE in RANKED: watch any stage of a ranked session under way.")),
      NEW(N_("New in COMMUNITY: Oxmod's Thiérache stages, S1 and Chemin des Érables. They work in time trials, dailies and events too.")),
      BETTER(N_("DRIVE and CONTINUE always set the game to the event's settings. Before the start, the app lists any setting or aid that would make the run a DNF.")),
      BETTER(N_("On the start line, the check names what the stage runs with: Hardcore Mode, damage and driving aids.")),
      FIX(N_("Wheel and pad: OK in ACR DAILY presses only what is highlighted, and the game's own menu no longer moves behind it.")),
      FIX(N_("The ACR DAILY tile is back on MULTIPLAYER after you come back from another mode.")),
      BETTER(N_("Sign-in: with Steam running, you sign in on Steam's own page in one click, no password.")),
      NEW(N_("Streaming: SETTINGS › Streaming overlay gives OBS the stage you WATCH, with the car's gauge.")),
    ],
  },
  {
    // times sent at the finish line (e1a5941, report #559), events across places (c1358c6), the car at the line carried
    // (3018980), community installs from the game (PR 97), the installer (a882127); required from the 25 Nov dailies
    version: '0.2.1', date: '2026-11-24', title: N_("Your time at the finish line, rallies across countries"), photo: 'alsace',
    changes: [
      NOTE(N_("How times are collected now: 3 seconds after you cross the finish line, the app sends the stage clock at the line plus the game's penalties.")),
      BETTER(N_("A crash after the line, a game stuck loading or closed on its results screen no longer loses your time: it has already gone.")),
      NOTE(N_("Championships, cups, 1V1s and ranked: restarting a stage you have already finished is a DNF.")),
      NEW(N_("Events across countries: one rally can take SS1 in Alsace and SS2 in Sweden. Each country is its own leg, set up in the game without a restart.")),
      NEW(N_("The car you finish with goes on to the next stage: damage, wear and tyres as they were at the line, not after a crash past it.")),
      NEW(N_("Tyres for each surface: an event across countries has a tab for its tarmac, gravel or winter stages. Snow stages take snow tyres.")),
      NEW(N_("Community stages download again: INSTALL in COMMUNITY, in the game. It closes the game, builds the stage and starts the game again by itself.")),
      NEW(N_("Stewards can take back a DNF, retire an entry or set a stage's time. Their decisions show on the event's page.")),
      BETTER(N_("WATCH is smooth: drivers are shown 5 seconds behind, so their cars no longer speed up and slow down.")),
      FIX(N_("Fixed crashes: on the results screen with frame generation on, when the car you watch finishes, and on DRIVE just after installing London.")),
      NOTE(N_("From the 25 November dailies on, runs need 0.2.1: older apps show the red UPDATE bar.")),
    ],
  },
  {
    // 0.2: the app inside the game (a private build first: client/acr_daily/ingameapp.py, docs/ingame-app.md)
    version: '0.2.0', date: '2026-11-22', title: N_("ACR Daily inside the game"), photo: 'dailies',
    changes: [
      NEW(N_("Everything is in the game now: MULTIPLAYER › ACR DAILY. Events, Ranked, Online Rallies, Watch, Profile and Community, with your wheel or pad.")),
      NEW(N_("DRIVE goes straight to the Service Park, no restart. Pick your car, tyres and livery first.")),
      NEW(N_("WATCH: everyone on a stage right now, dailies, time trials and championships. Follow them live as a TV broadcast, their livery on, their engine heard.")),
      NEW(N_("TV, in-car, cockpit, onboard and helicopter cameras; AUTO cuts between them.")),
      NEW(N_("A live tower, splits against the fastest, and a WRC-style gauge with speed, gear, revs and pedals.")),
      NEW(N_("Ranked chat on the stage: press T to write to the drivers of your session.")),
      NEW(N_("Liveries: pick from tiles, and a new one works without restarting the game.")),
      BETTER(N_("Your time goes as soon as you leave the stage's results, penalties included: a game stuck loading no longer loses it.")),
      BETTER(N_("The app itself is a small launcher: sign in, WHAT'S NEW and PLAY.")),
      BETTER(N_("Ghost cars sit on the road and their wheels turn.")),
      FIX(N_("A run only counts when ACR Daily took you to the stage, not a Rally Weekend set up by hand.")),
    ],
  },  {
    // rallies over 9 stages were split by day in the game (0.1.5.39-0.1.7): event 71's day 2 looked like a new rally
    version: '0.1.8', date: '2026-11-20', title: N_("Long rallies in one go again"), photo: 'alsace',
    changes: [
      BETTER(N_("Rallies of up to 3 days are set up whole in the game again, however many stages: no more second part that looks like a new rally.")),
      NOTE(N_("A rally you are already driving in parts goes on in parts until you finish it.")),
    ],
  },
  {
    // the game's 0.7 can keep more than one Rally Weekend set-up in its save (its Challenges...): 0.1.6 stopped there
    version: '0.1.7', date: '2026-11-20', title: N_("DRIVE works again after the game's 0.7 update"), photo: 'greece',
    changes: [
      FIX(N_("DRIVE stopped for some drivers after the game's 0.7 update, saying there was no Rally Weekend set-up in the save. Fixed.")),
      BETTER(N_("The app now finds your own Rally Weekend in the game's save, whatever else the game keeps in it.")),
    ],
  },
  {
    // the 0.1.5.X test builds from 0.1.5.4 on show it as their own (changelogFor, releaseNotes)
    version: '0.1.6', date: '2026-11-20', title: N_("Ranked rallies, championships and London"), photo: 'london',
    changes: NEXT,
  },
  {
    // a test build: 0.1.5.2 and the timer showing the official time's wait (saving, then saved)
    version: '0.1.5.3', date: '2026-11-15', title: N_("Rallies for everyone, and comments on your runs"), photo: 'leagues',
    changes: FIRST_TESTS,
  },
  {
    // a test build (four parts: GitHub's prerelease, nobody offered it): 0.1.6's work with every daily run counting from
    // its start again (app.PRACTICE_CHECK off: the save can't tell START RALLY from Practice then)
    version: '0.1.5.2', date: '2026-11-15', title: N_("Rallies for everyone, and comments on your runs"), photo: 'leagues',
    changes: FIRST_TESTS,
  },
  {
    version: '0.1.5', date: '2026-11-14', title: N_("Only a Rally Weekend keeps your time"), photo: 'monte-carlo',
    changes: [
      BETTER(N_("Drove a daily as a Single Rally Stage? The app now tells you: only a Rally Weekend (DRIVE sets it up) keeps the game's time.")),
      NEW(N_("The app now plays a sound and shows a Windows notification when your official time is saved, or lost.")),
      NEW(N_("New in Settings: Send diagnostics. It sends the app's notes and the game's save with a line from you, and gives you a report number.")),
      FIX(N_("Leagues: a rally the game took back no longer ends your entry, and an event can now keep a DNF in the results at the slowest time + a few minutes.")),
    ],
  },
  {
    version: '0.1.4', date: '2026-11-13', title: N_("When the game loses your time, the app's counts"), photo: 'alsace',
    changes: [
      NEW(N_("If the game loses a finished run's time, the app's own time now counts instead, for a run without respawns.")),
      BETTER(N_("When the game loses a finished run's time, the report the app sends now says what the game did: whether it froze, and how it ended.")),
      BETTER(N_("After a finish, the app now reads the game's save only once the game has left it alone for 10 seconds, so it never gets in the way of the game saving your time.")),
      FIX(N_("After a practice run the timer now says it's practice, instead of showing \"Sending...\" for good.")),
    ],
  },
  {
    version: '0.1.2', date: '2026-11-13', title: N_('On the trail of the stuck loading screen'), photo: 'greece',
    changes: [
      NEW(N_("If the game sticks on its loading screen after a stage and your time is lost, the app now sends the game's own log of that session to ACR Daily.")),
      NOTE(N_('The log shows where the game stopped, so the cause can be found. Your Windows user and PC names are taken out.')),
      NOTE(N_('It goes as your own report: follow it under “Report a problem” on the website. The app tells you when it has gone.')),
      NOTE(N_('From the 14 November dailies on, runs need 0.1.2 (the time trial: from today). Older apps show the red UPDATE bar.')),
    ],
  },
  {
    version: '0.1.1', date: '2026-11-12', title: N_('Your official time, saved'), photo: 'wales',
    changes: [
      NEW(N_("While a finished run waits for the game's official time, the timer window says in orange what saves it: go on from the game's results screen.")),
      BETTER(N_('Restarting the stage or quitting the game from the results screen loses that time, and the app now tells you so straight away.')),
      FIX(N_('A finished first run now counts even when practice runs reach the server first (a server fix: no update needed for it).')),
    ],
  },
  {
    version: '0.1.0', date: '2026-11-11', title: N_('ACR Daily speaks your language'), photo: 'monte-carlo',
    changes: [
      NEW(N_('The app and the website now come in 10 languages: English, Polish, Hungarian, Japanese, German, French, Spanish, Italian, Portuguese (Brazil) and Chinese.')),
      NOTE(N_('Pick yours with the globe at the top of the app or in SETTINGS. The website follows your browser, or the globe in its header.')),
      FIX(N_('Fixed: a run the game had saved could still go in as a DNF ("the game closed before saving its official result"). Those runs now count.')),
      NOTE(N_('From the 12 November dailies on, runs need 0.1.0: older apps show the red UPDATE bar.')),
    ],
  },
  {
    version: '0.0.30', date: '2026-11-11', title: N_('Ghost cars: race the other drivers live, in your game'),
    changes: [
      NEW(N_('New: everyone driving your stage right now shows up as a real car in your game, so you can see who is ahead and race them live.')),
      NOTE(N_('Try it: SETTINGS, Ghost cars, switch it on. The app adds the small game mod it needs for you, and takes it out again when you switch it off. It is still a test: tell us how it goes.')),
      BETTER(N_('Smooth netcode: positions come 20 times a second and each car follows a smooth line, with no jumping ahead and snapping back.')),
      BETTER(N_('Light on your PC: ten ghost cars cost the game about a third of what they did in testing (8 ms a frame, down from 23).')),
      BETTER(N_('Ready for 30 drivers on one stage, and ghost cars appear without a hitch.')),
      NEW(N_('Also new: the window can go as narrow as 560 px, for a screen stood on its end, and AUTO gets through the Service Park with the Peugeot 206 WRC.')),
    ],
  },
];

const parts = (v) => String(v).split('.').map((x) => parseInt(x, 10) || 0);
/** a < b: -1, equal: 0, a > b: 1 (versions as 0.0.30) */
export function compareVersions(a, b) {
  const x = parts(a), y = parts(b);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) < (y[i] || 0) ? -1 : 1;
  return 0;
}

export const entryFor = (version) => CHANGELOG.find((e) => e.version === String(version)) || null;

/** A build's entry: its own; for a test build (four parts: 0.1.5.4, made by .github/workflows/dev.yml from main, which
 *  writes none for each) without one, the release it leads to: the lowest entry above it (0.1.6). -> entry or null */
export function entryForBuild(version) {
  const own = entryFor(version);
  if (own || parts(version).length < 4) return own;
  const above = CHANGELOG.filter((e) => compareVersions(e.version, version) > 0);
  return above.length ? above[above.length - 1] : null;
}

/** The entries people can see: the version they get (LATEST_VERSION) and older, newest first; never a test build's
 *  own (four parts: 0.1.5.2, its testers' only: the release after it says it all). */
export const published = (latest) => CHANGELOG.filter((e) => compareVersions(e.version, latest) <= 0 && parts(e.version).length < 4);

/** Is a version's entry out for the app? Once the server hands that version out (LATEST_VERSION or older); a test
 *  build's (four parts, 0.1.5.1: a prerelease only its testers have, never LATEST_VERSION) for whoever runs it. */
const isOut = (e, latest) => compareVersions(e.version, latest) <= 0 || parts(e.version).length >= 4;

/** An entry as the app's screen gets it, its words in the language it is made in: changes as before (plain lines, as
 *  apps before 0.1.6 read them) and, beside them, each one's kind (null: none). */
const forApp = (e) => ({ version: e.version, date: e.date, title: e.title ? t(e.title) : null, photo: e.photo || null,
  changes: e.changes.map((c) => t(lineText(c))), kinds: e.changes.map(lineKind) });

/** What the app's WHAT'S NEW screen gets for its version (GET /api/changelog/<version>): the entry once that version
 *  is out, else null; its words in the language it is made in (index.js: the request's, inLang). A test build's (four
 *  parts: a prerelease only its testers have, never LATEST_VERSION), own or its release's (entryForBuild), is out for
 *  whoever runs it, under the build's own number (0.1.5.42: its testers never read of a release that isn't out, and
 *  the app keeps that number as the screen it saw); null for a test build after one whose screen was the same entry
 *  (since: nothing new to show; the app counts it seen). since (?since=, the version whose screen the driver saw
 *  last; '0' for all): earlier, the released versions out between that one and this one, newest first (EARLIER_MAX
 *  at most), for the updates they skipped (never a test build's own entry: the entry they lead to says it all). */
export function changelogFor(version, latest, since = null) {
  const e = entryForBuild(version);
  const test = parts(String(version)).length >= 4;
  if (!e || (compareVersions(e.version, latest) > 0 && !test)) return null;
  if (test && since && parts(since).length >= 4 && entryForBuild(since) === e) return null;
  const out = forApp(e);
  if (test) out.version = String(version);
  if (since != null) {
    out.earlier = CHANGELOG.filter((x) => compareVersions(x.version, e.version) < 0 && compareVersions(x.version, since) > 0
      && parts(x.version).length < 4 && isOut(x, latest)).slice(0, EARLIER_MAX).map(forApp);
  }
  return out;
}

/** The GitHub Release's "What's new" (Markdown), or null when the version has no entry. A test build's, under its own
 *  number: "What's new in 0.1.5.42 (test build)". */
export function releaseNotes(version) {
  const e = entryForBuild(version);
  const test = parts(String(version)).length >= 4;
  return e ? `## What's new in ${test ? `${version} (test build)` : e.version}\n\n${e.title ? `**${e.title}**\n\n` : ''}${e.changes.map((c) => `- ${lineText(c)}`).join('\n')}\n` : null;
}

// ------------------------------------------------------------------ Discord: #changelog

export const CHANNEL = 'changelog';
const ACR_RED = 0xE30613;
const RETRY_MS = 15 * 60000;   // after Discord said no, try again this much later
const md = (s) => String(s).replace(/[\\*_~`|>#@[\]]/g, '');   // the lines are plain text: nothing Discord would read

/** One version's post. */
export function changelogMessage(e, site) {
  const icon = site ? { icon_url: `${site}/brand/acr-daily-icon-512.png` } : {};
  const link = site ? `${site}/changelog#v${e.version}` : undefined;
  return {
    embeds: [{
      // a headline: under "ACR Daily x is out", as the post's title
      ...(e.title ? { author: { name: `ACR Daily ${e.version} is out`, url: link, ...icon }, title: md(e.title) }
        : { title: `ACR Daily ${e.version} is out` }),
      url: link, color: ACR_RED,
      description: `${e.changes.map((c) => `• ${md(lineText(c))}`).join('\n')}\n\n` +
        `Update with the red **UPDATE** bar in the app${site ? `, or download it from ${site}` : ''}.`,
      footer: { text: `ACR Daily · ${e.date}`, ...icon },
    }],
    allowed_mentions: { parse: [] },
  };
}

/**
 * The cron's look at #changelog for every version out (LATEST_VERSION and older), oldest first: each one not posted
 * yet gets its post, so a version the bot missed (a deploy without this code, Discord saying no) is posted before
 * the newer ones and the channel reads in order; one Discord refused stops the newer ones until it goes through.
 * The same arguments as syncChangelog, with latest (LATEST_VERSION) for version. -> {<version>: what it did}, with
 * error: the first refusal.
 */
export async function syncChangelogs({ latest, ...args }) {
  const out = {};
  for (const e of published(latest).slice().reverse()) {
    const r = await syncChangelog({ ...args, version: e.version });
    out[e.version] = r;
    if (r && r.error) return { ...out, error: r.error };
  }
  return out;
}

/**
 * The cron's look at #changelog: posts the live version's entry once (and edits it in place if its words change
 * later). api: discordfaq.js faqApi; channel(api) -> {id} | {error} (the #changelog channel, found or made);
 * store: {get(key) -> {id, hash}|null, set(key, id, hash, note?)}, keys 'changelog:<version>' (id "<channel>/<message>");
 * 'changelog:failed' keeps when Discord last said no (id) and what it said (note: the discord table's date column).
 * -> 'unchanged' | 'posted' | 'edited' | {skipped} | {error}.
 */
export async function syncChangelog({ api, channel, store, version, site, hashOf, now = Date.now() }) {
  const e = entryFor(version);
  if (!e) return { skipped: `no changelog entry for ${version}` };
  const msg = changelogMessage(e, site);
  const hash = await hashOf(JSON.stringify(msg));
  const key = `changelog:${e.version}`;
  const rec = await store.get(key);
  if (rec && rec.hash === hash) return 'unchanged';
  const failed = await store.get('changelog:failed');
  if (failed && failed.hash === hash && now - Number(failed.id) < RETRY_MS) return 'waiting (Discord said no last time)';
  const fail = async (error) => { await store.set('changelog:failed', String(now), hash, String(error).slice(0, 500)); return { error }; };
  const said = (r) => `${r.status}${r.data && r.data.message ? ' ' + r.data.message : ''}`;
  if (rec && rec.id) {   // posted before, its words changed since: edit it (deleted on Discord: left deleted)
    const [channelId, messageId] = String(rec.id).split('/');
    const r = await api.edit(channelId, messageId, msg);
    if (!r.ok && r.status !== 404) return fail(`editing the ${e.version} changelog: Discord answered ${said(r)}`);
    await store.set(key, rec.id, hash);
    return r.ok ? 'edited' : 'unchanged (its post was deleted)';
  }
  const ch = await channel(api);
  if (ch.error) return fail(ch.error);
  const r = await api.post(ch.id, msg);
  if (!r.ok || !r.data || !r.data.id) {
    return fail(`posting the ${e.version} changelog in #${CHANNEL}: Discord answered ${said(r)}: ` +
      'the bot needs Send Messages and Embed Links there');
  }
  await store.set(key, `${ch.id}/${r.data.id}`, hash);
  return 'posted';
}
