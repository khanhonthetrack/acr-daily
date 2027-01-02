import { t, registerData, langTag } from './i18n.js';
import { countryName } from './countries.js';
import { liveMods, modOfStage } from './modset.js';

// Community content: what the app's COMMUNITY page lists and installs into the game (client acr_daily/community.py).
// Two categories, tracks and cars. Every item says who made it (`author`) and everyone it owes (`credits`: its makers,
// its tools, its data), shown on its card.
//
// An item's files are a release on GitHub (khanhonthetrack/acr-daily, tagged with the item's id): manifest.json there says what
// the package is (its version, the ACR build it was built for, its zip's size and SHA-256, the files the zip puts into
// the game's Paks\~mods) and the app fetches it first, so a new build of the stage needs only a new upload, no deploy.
// The ACR build matters: acr-extrastages' menu registry is built against one build of the game, and a stale registry
// hides the game's own rows after a patch, so the app installs a package only on its build and takes it out again
// when the game is updated (until a package for the new build is up).
//
// A community stage is driven like the game's own (its stage ids join the game's for routes and DRIVE), but never
// enters the dailies' pool on its own: only a time trial (or a daily) the admin puts on it (python admin.py
// tt-schedule / schedule), whose stage then says which item it needs (`requires`).
//
// Stages from other tools (the test builds only, `testOnly`: a public app isn't sent them), installed their own way
// (the item's `install`, client community.py):
//   'manager'  Sando Rally's original stages (sandorally.com, Diego Sandoval): free for personal play, downloaded only
//              from sandorally.com and never repacked, installed only with Sando's own Stage Manager (it builds the
//              game's stage list from the player's own game files). The app downloads the official zip (`download`: its
//              address, size and SHA-256 as sandorally.com publishes them), unpacks it and opens the manager.
//              A car comes the same way (kind 'car': JJ SimLab's Evo VIII, below): its maker's installer puts it in.
//   'link'     stages a tool makes on the player's PC: Stage-Exporter (Faviogames) converts WRC Generations' stages
//              from the player's own copy of that game. Only a link: nothing is downloaded from here, and no pack of
//              converted WRC Generations stages is offered (they are that game's, for its owners to make themselves).
// `group`: the tool that puts an item's stages into the game's one stage list. Only one tool's stages show at a time
// (each writes the whole list), so the app warns when stages of two groups are in the game.
// `stages`: the game's ids of their variants (the stage list's rows), which the app finds in the game's packages, and
// which join the game's own for routes; like London's, they never enter the dailies' pool on their own.
// `off`: taken off the list for now (no app is offered it), but still known by its stages (their names, old results).
//
// The drivers' own mods (src/mods.js, /mods) join the list as items `mod-<id>` (src/modset.js has them), with `mod: {...}`
// (their stars, who sent them).
//
// API: GET /api/community -> {categories: [{id, name, items: [...]}]}

const REPO = 'https://github.com/khanhonthetrack/acr-daily';
// the app's own photos as GitHub serves them (client/acr_daily/photos): an item's `image` there reaches every app, the
// ones without the photo bundled too (photos.fetch), and costs the Worker nothing (embedded, the five banners of 14 Dec
// 2026 took its bundle over the 3 MB a free plan allows)
export const PHOTOS_URL = 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/photos';

// Sando Rally's Chile BioBio (sandorally.com/original-stages): its registration.json in the download names the rows.
const SANDO_CHILE_BIOBIO = {
  id: 'sando-chile-biobio',
  kind: 'track',
  off: true,                                   // (off the list for now: the user, 19 Nov 2026, the game's 0.7 update)
  testOnly: true,
  group: 'sando',
  install: 'manager',
  managerName: "Sando Rally's Stage Manager",
  tool: "Sando Rally's Stage Manager",
  name: 'Chile BioBio',
  subtitle: 'Sando Rally · 8.7 km, and 8.6 km reversed · gravel · Chile · Free Practice',
  description: 'Two original gravel stages on one road near La Cumbre and Laraquete in Arauco, Chile, driven both '
    + 'ways. Rebuilt from public map and elevation data. Sando Rally\'s Stage Manager installs it: ACR Daily downloads '
    + 'it from sandorally.com and opens the manager for you. Free Practice only.',
  author: 'Sando Rally',
  location: 'Chile',
  surface: 'Gravel',                           // (a time trial's stage line: where, and on what)
  freePracticeOnly: true,
  stages: [
    { stageId: 'SandoChlBioFull', name: 'Chile BioBio' },
    { stageId: 'SandoChlBioRevFull', name: 'Chile BioBio Reverse' },
  ],
  page: 'https://sandorally.com/original-stages',
  download: {
    version: '0.4.2',
    acrBuild: '25170642',
    url: 'https://dl.sandorally.com/chile-biobio/1aa8be953497/Sando-Rally-Chile-BioBio-0.4.2.zip',
    name: 'Sando-Rally-Chile-BioBio-0.4.2.zip',
    size: 4319139566,
    sha256: '1aa8be9534975e5f1fa3fb74ce9dad84f272339d66c4f084fe7f9a8555dc5f93',
    manager: 'Sando-Rally-Original-Stage-Manager.exe',
    pack: 'ChileBioBio',                       // (his manager's name for it in its state: the installed version, UPDATE)
  },
  terms: 'Free for personal play. Downloaded only from sandorally.com; not to be sold, changed or repacked. Not '
    + 'affiliated with Supernova Games Studios, KUNOS Simulazioni or 505 Games.',
  credits: 'By Diego Sandoval & Sando Rally. Map data (c) OpenStreetMap contributors (ODbL); elevation: Copernicus '
    + 'GLO-30 ((c) DLR, Airbus), SRTM (USGS); land cover (c) ESA WorldCover 2021 (CC BY 4.0); textures CC0 from Poly '
    + 'Haven by Rob Tuytel, Charlotte Baglioni, Amal Kumar, Dario Barresi and Greg Zaal. Full notices in the download.',
};

// JJ SimLab's Mitsubishi Evo VIII (github.com/JJSimLab/Mitsubishi-Evo-VIII-ACR), the first
// community car (the user, 7 Dec 2026, test builds; public from 0.2.12). Its maker ships it with its own installer, which backs up the
// player's saves, settings and other mods before it changes anything, refuses to install over his full Rally
// Collection, and takes the car out again ("Use original cars"): so, like Sando's stages, the app downloads the
// official release zip from GitHub (checked by size and SHA-256), unpacks it and opens that installer; it never
// repacks his files. The car is found in the game by its package (`carFiles`, in Paks, as his CONTENTS.json lists
// it). Offline practice only, as its notes say: the dailies, leagues and CAREER use the game's own cars.
// 3.1.0.4 (20 Dec 2026, Group N: the engine sound that was missing under the turbo's, anti-lag; made to share ACR
// Daily's UE4SS) names its package by what was there before: GroupN_3100 in a game without the car, GroupN_3000 over
// 2.0 or an earlier 3.x, GroupNOnly_3201 beside his private cars. `carSets` has them all, and 2.0's as an older
// version (UPDATE); the apps up to 0.2.27 read only `carFiles` (a game without the car before).
const packageFiles = (stem) => ['pak', 'ucas', 'utoc'].map((x) => `${stem}.${x}`);
const JJSIMLAB_EVO8 = {
  id: 'jjsimlab-evo8',
  kind: 'car',
  minApp: '0.2.12',                            // (public from 0.2.12, 11 Dec 2026: an app before it knows no car item)
  install: 'manager',
  managerName: "JJ SimLab's Evo 8 installer",
  tool: "JJ SimLab's Evo 8 installer",
  name: 'Mitsubishi Lancer Evolution VIII',
  subtitle: 'JJ SimLab · Evo VIII Group N · offline practice',
  photo: 'jjsimlab-evo8',                      // (in the Service Park, shot in the game: as Neyte's)
  image: `${PHOTOS_URL}/jjsimlab-evo8.jpg`,
  description: 'A free custom Evo VIII in Group N trim: its own engine, gearbox and suspension setup, new engine '
    + 'sound, anti-lag you can switch, shift lights and three liveries. ACR Daily downloads the official release from '
    + "GitHub and opens JJ SimLab's installer, which adds the car or updates version 2.0, and takes it out again. "
    + 'Offline practice only: dailies, leagues and CAREER use the game\'s own cars.',
  author: 'JJ SimLab',
  carFiles: [...packageFiles('zz_JJSEvo8GroupN_3100_P'), ...packageFiles('zz_JJSEvo8Register_3100_P')],
  carSets: [
    { version: '3.1.0.4', files: packageFiles('zz_JJSEvo8GroupN_3100_P') },
    { version: '3.1.0.4', files: packageFiles('zz_JJSEvo8GroupN_3000_P') },
    { version: '3.1.0.4', files: packageFiles('zzzzzzzzzzzzzzz_JJSGroupNOnly_3201_P') },
    { version: '2.0', files: packageFiles('zz_JJSEvo8Standalone2_P') },
  ],
  page: 'https://github.com/JJSimLab/Mitsubishi-Evo-VIII-ACR',
  support: { name: 'YouTube', url: 'https://www.youtube.com/@JJ.SimLab' },   // ({name, url}: a bare string broke the apps' CARS page)
  download: {
    version: '3.1.0.4',
    acrBuild: '26756580',
    url: 'https://github.com/JJSimLab/Mitsubishi-Evo-VIII-ACR/releases/download/v3.1.0.4/JJSimLab-Evo-VIII-Group-N-3.1.0.4.zip',
    name: 'JJSimLab-Evo-VIII-Group-N-3.1.0.4.zip',
    size: 465232993,
    sha256: '246c44dd331c4cfceb8db2d5280203855ce80d73a220be7860f812cc0a7f4815',
    manager: 'JJ SimLab - Evo VIII Group N 3.1.0.4/JJSimLab_Evo8_GroupN_3.1.exe',
    gameSize: 4000000000,                      // (its notes ask for 4 GB free: a 2.4 GB package, and its backups)
  },
  terms: 'Free. An independent development mod for offline practice; servers may reject modified cars. Provided '
    + 'as-is by JJ SimLab. Not an official Assetto Corsa Rally or Mitsubishi release, and not affiliated with them.',
  credits: 'By JJ SimLab. Support the channel: youtube.com/@JJ.SimLab.',
};

// WRC Generations' stages, made on the player's PC from their own copy of that game: INSTALL has the app run Stage
// Exporter (Albert Palahi's add-on to Sando Rally's Stage Export Tool 0.3.7, published on GitHub by Faviogames) for that
// one stage, and REMOVE takes it out again. Sando no longer offers his tool (sandorally.com/stage-export-tool-discontinued:
// he took it down so as not to be part of people sharing exported stages): the app uses a copy already on the player's
// PC, else downloads the Internet Archive's copy of his file (base.download, checked byte for byte), and nothing it
// makes leaves that PC.
export const STAGE_EXPORTER = {
  id: 'stage-exporter',
  name: 'Stage Exporter',
  author: 'Albert Palahi',
  version: '1.6.3',
  // its files: its release's own zip ("Stage-Exporter-v1.6.3-Instalar.zip": from 1.6.2 only that one carries payload/bin,
  // its files for the game's 0.7, build 26756580: their mappings and a level migrator; GitHub's archive of the commit
  // doesn't), checked as a whole (zipSha256, GitHub's own digest of the asset) and file by file: payloadSha256 is the
  // SHA-256 of the lines "<path>\t<SHA-256 of the file>\n" of every file under payload/, sorted by path. From 1.5 its
  // pack is in Paks\~mods. Stages made before 1.6.2 must be made again on 0.7 (its notes).
  commit: 'df8d9230cbfc3e18a6003cb67d6b1f8ed0f3f5dc',
  url: 'https://github.com/Faviogames/Stage-Exporter/releases/download/v1.6.3/Stage-Exporter-v1.6.3-Instalar.zip',
  zipSha256: 'a04e496019d36ec3bbd537609157cb301bc880972513db268cf6b6b7fef380bf',
  files: 83,
  payloadSha256: '2c9d2efb53e65cb3cae28d85d7521e26dd465fe70a1bb7bc3db76f8e5a2754a6',
  page: 'https://github.com/Faviogames/Stage-Exporter',
  base: { name: 'Sando Rally Stage Export Tool', version: '0.3.7', author: 'Sando Rally',
    page: 'https://sandorally.com/stage-export-tool-discontinued',
    // (without it on the player's PC: the Internet Archive's copy of sandorally.com's own zip, 4 Nov 2026; `id_` = the
    // file as it was served, byte for byte)
    download: {
      name: 'Sando-Rally-Stage-Export-Tool-0.3.7.zip',
      url: 'https://web.archive.org/web/20261104103223id_/https://sandorally.com/downloads/Sando-Rally-Stage-Export-Tool-0.3.7.zip',
      size: 84427633,
      sha256: '2b54bcc50e5fe308782684254d56227108120cee30171e33bfcf79f55dc446ce',
    } },
  minutes: 40,                                 // (making one stage, as its guide says: "40 minutes or more")
};

// its stages: every one it can make (custom/data/allowed_stages.json and stage_builds: slug, variant_row, stage_name,
// acr_surface), less Belgium's three (ZonneBeke, Dikkebus, Kemmelberg: Sando's tool stops on a road piece turned in their
// one level, BE_YPRES; tried 2026-11-17)
const WRCG_COUNTRY = { es: 'Spain', fr: 'Corsica', gr: 'Greece', it: 'Italy', ke: 'Kenya', mx: 'Mexico',
  panzerplatte: 'Germany', pt: 'Portugal', se: 'Sweden' };
// each country's photo on its stages' cards (the app's own: client photos/, from 0.1.5.54; the user, 19 Nov 2026: "each
// stage of WRCG should have a banner from that country"). Greece's and Sweden's are the rallies' (livigno: Rally Sweden).
const WRCG_PHOTO = { es: 'spain', fr: 'corsica', gr: 'greece', it: 'italy', ke: 'kenya', mx: 'mexico',
  panzerplatte: 'germany', pt: 'portugal', se: 'livigno' };
const WRCG_STAGES = [
  ['es_ss1', 'WrcgEsSS1Full', 'Riudecanyes', 'tarmac'], ['es_ss1r', 'WrcgEsSS1RFull', 'Riudecanyes reverse', 'tarmac'],
  ['es_ss4', 'WrcgEsSS4Full', 'Savallà', 'tarmac'], ['es_ss4r', 'WrcgEsSS4RFull', 'Savallà reverse', 'tarmac'],
  ['fr_ss1', 'WrcgFrSS1Full', 'Pietrosella', 'tarmac'], ['fr_ss1r', 'WrcgFrSS1RFull', 'Pietrosella reverse', 'tarmac'],
  ['gr_ss3', 'WrcgGrSS3Full', 'Paleohori', 'gravel'],
  ['it_ss1', 'WrcgItSS1Full', 'Ronde', 'tarmac'], ['it_ss1r', 'WrcgItSS1RFull', 'Ronde reverse', 'tarmac'],
  ['ke_es1', 'WrcgKeES1Full', 'Ntulele', 'gravel'], ['ke_es1r', 'WrcgKeES1RFull', 'Ntulele reverse', 'gravel'],
  ['ke_ss1', 'WrcgKeSS1Full', 'Ngema', 'gravel'], ['ke_ss1r', 'WrcgKeSS1RFull', 'Ngema reverse', 'gravel'],
  ['ke_ss2', 'WrcgKeSS2Full', 'Seyabei', 'gravel'], ['ke_ss2r', 'WrcgKeSS2RFull', 'Seyabei reverse', 'gravel'],
  ['mx_es1', 'WrcgMxES1Full', 'El Chocolate', 'gravel'], ['mx_ss1', 'WrcgMxSS1Full', 'Media Luna', 'gravel'],
  ['mx_ss2', 'WrcgMxSS2Full', 'Ibarrilla', 'gravel'],
  ['panzerplatte', 'WrcgDePanzerplatteFull', 'Arena Panzerplatte', 'tarmac'], ['pt_ss4', 'WrcgPtSS4Full', 'Arganil', 'gravel'],
  ['se_ss3', 'WrcgSeSS3Full', 'Sävar', 'snow'], ['se_ss4', 'WrcgSeSS4Full', 'Brattby', 'snow'],
];

// who made a WRC Generations stage possible: the game's makers, and the tools that convert it
const WRCG_CREDITS = 'Stage from WRC Generations by KT Racing (Nacon), made from your own copy. Converted by Stage '
  + 'Exporter (Albert Palahi) and Sando Rally\'s Stage Export Tool (Diego Sandoval), with retoc (Truman Kilen and '
  + 'Archengius) and UAssetAPI (atenfyr).';

function wrcgItem([slug, stageId, name, surface]) {
  const country = WRCG_COUNTRY[slug.split('_')[0]];
  return {
    id: `wrcg-${slug.replace(/_/g, '-')}`,
    kind: 'track',
    photo: WRCG_PHOTO[slug.split('_')[0]],
    // (test builds only: on the game's 0.7 Stage Exporter 1.6.3 can't make a stage on a PC that never made one before
    // the update: Sando's core takes a template from a test level 0.7 removed, DA_oval_cutscene_authoringBakedData;
    // tried 20 Nov 2026)
    testOnly: true,
    off: true,                                 // (off the list, test builds too: the user, 26 Dec 2026; still known by their stages)
    group: 'wrcg',
    install: 'export',                         // (made on the player's PC: the app runs `exporter` for `slug`)
    exporter: STAGE_EXPORTER.id,
    slug,
    tool: STAGE_EXPORTER.name,                 // (what takes its stages out: the app's warning names it)
    name,
    location: country,                         // (a time trial's stage line: where, and on what)
    surface: surface[0].toUpperCase() + surface.slice(1),
    subtitle: `WRC Generations · ${country} · ${surface}`,
    description: 'Made on your PC from your own copy of WRC Generations by Stage Exporter, Albert Palahi\'s add-on to '
      + 'Sando Rally\'s Stage Export Tool. In the game it is under [MOD] and its country, in Free Practice and Rally '
      + 'Weekend.',
    author: 'Albert Palahi, Sando Rally',
    stages: [{ stageId, name }],
    terms: 'Made from your own WRC Generations, for your own play: never share the stages it makes. WRC Generations and '
      + 'its stages belong to their owners.',
    credits: WRCG_CREDITS,
  };
}

const WRCG_ITEMS = WRCG_STAGES.map(wrcgItem);

// Oxmod's Thierache stages (patreon.com/cw/oxmod; the user, 25 Nov 2026: "Integrate the following stages to the
// community tracks, make sure all stages can live together (give credit to Oxmod)"). All rights reserved, no
// redistribution: the app downloads each zip from Oxmod's own Patreon post on the player's PC (its file link) and checks
// it against the SHA-256 below (his SHA256SUMS.txt and the zip's own), and nothing of it is hosted here. From each zip
// the app takes only the stage's own containers (not his installer, nor the program it starts with Windows, nor
// Chemin des Erables' two packs that replace the game's own grass, kerb and sand surfaces and its crowds' reaction for
// every stage: dailies and ranked rallies are driven on the game's own), and the set's stage list in the version for
// what is installed (S1 alone, Chemin alone, both), packed again under a name of its own (its own is London's:
// community.py place_registry).
const OXMOD_ZIP_SUMS = {
  'menu/S1_seule/zz_acrxs_registry_P.pak': '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd',
  'menu/S1_seule/zz_acrxs_registry_P.ucas': '56c69427f5c9c8d9c54e989b15db4c090e7b64bda9e958e1c41425fcd0091e44',
  'menu/S1_seule/zz_acrxs_registry_P.utoc': '66caf217946ad8453a111d397a1182e5e29280cc06b7bdcaf90930d191bbe225',
  'menu/Chemin_seul/zz_acrxs_registry_P.pak': '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd',
  'menu/Chemin_seul/zz_acrxs_registry_P.ucas': 'cd3805ec2b5676d7f1f8eadfda46ebba8076b21769d227179e5dadd26a89d664',
  'menu/Chemin_seul/zz_acrxs_registry_P.utoc': 'b81622431798edde4f08e6132ee065a4978287662a7492a7ee4dac6282935605',
  'menu/S1_et_Chemin/zz_acrxs_registry_P.pak': '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd',
  'menu/S1_et_Chemin/zz_acrxs_registry_P.ucas': 'f6c7e1bbfa82119250b18f828befadce1dda5eac683a66ccf7748a9de435b0e1',
  'menu/S1_et_Chemin/zz_acrxs_registry_P.utoc': '6d109498b0da92a383f03105e32ea6dc4a9a921621f076e1db4e450d356b0717',
};
const OXMOD_REGISTRY = {
  name: 'zz_acrxs_oxmod_registry_P', group: 'oxmod',
  variants: { 'oxmod-thierache-s1': 'menu/S1_seule/zz_acrxs_registry_P', 'oxmod-chemin-erables': 'menu/Chemin_seul/zz_acrxs_registry_P',
    'oxmod-chemin-erables+oxmod-thierache-s1': 'menu/S1_et_Chemin/zz_acrxs_registry_P' },
  sha256: OXMOD_ZIP_SUMS,
  tools: STAGE_EXPORTER.base.download,           // (retoc packs it: Sando's tool, unless his tools are on the PC already)
  // its Rally Weekend (none in his list: Free Practice only): three calendars of Thierache added to it on the PC, keyed
  // as the app names an AcrXs stage's (rallyweekend.location_preset: AcrXsThi04FullForward -> AcrXsThiWeekendShort)
  calendars: { location: 'Thierache', key: 'AcrXsThi', name: 'Thiérache', text: 'Stages by Oxmod (patreon.com/cw/oxmod).' },
};
const oxFile = (name, size, sha256) => ({ name, from: `~mods/${name}`, size, sha256 });
const OXMOD_PAK = '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd';
const OXMOD_CREDITS = 'By Oxmod (patreon.com/cw/oxmod), downloaded from his Patreon. Built with ACR Extra Stages '
  + '(cherrymcgerry). Geographic data (c) IGN, Licence Ouverte 2.0. The host level, trees and the crowds are the game\'s '
  + 'own, from your copy of it.';
const OXMOD_TERMS = '(c) 2026 Oxmod, all rights reserved: downloaded only from his Patreon, never shared or repacked. '
  + 'Unofficial mod, not affiliated with Kunos Simulazioni, Supernova Games Studios or 505 Games.';
const OXMOD_ITEMS = [
  {
    id: 'oxmod-thierache-s1',
    kind: 'track',
    minApp: '0.2.2',                            // (the first app that takes a zip from its author's link and its list)
    name: 'Thiérache · Le Bois du Mont',
    subtitle: 'Oxmod · S1 Braye-en-Thiérache - Harcigny · 6.8 km · tarmac · France',
    description: 'A tarmac stage in the Thiérache, in the Aisne: bocage, hedges, brick villages and crests one after '
      + 'another, after a stage of the Rallye régional de Vervins. INSTALL downloads it from Oxmod\'s Patreon and puts '
      + 'it in your game, beside the other stages.',
    author: 'Oxmod',
    location: 'Thiérache',
    surface: 'Tarmac',
    stages: [{ stageId: 'AcrXsThi04FullForward', name: 'Braye-en-Thiérache - Harcigny' }],      // (the game's menu: S1)
    photo: 'thierache',
    group: 'oxmod',
    tool: 'ACR Daily',
    terms: OXMOD_TERMS,
    credits: OXMOD_CREDITS,
    support: { name: 'Patreon', url: 'https://www.patreon.com/cw/oxmod' },
    package: {
      version: '3.4', acrBuild: '26756580',
      zip: { name: 'Thierache_S1_v3.4.zip', size: 797312565, sha256: 'c050abd1e756bc0c8021467719f050399dd5bc8df7f0cc0fc95ce512dfdd21ac',
        url: 'https://www.patreon.com/file?h=175683992&m=790343161', page: 'https://www.patreon.com/posts/175683992' },
      files: [oxFile('zz_acrxs_s_acrxsthi04_P.pak', 347, OXMOD_PAK),
        oxFile('zz_acrxs_s_acrxsthi04_P.ucas', 2038943664, '0639676305dbb3b6b7034e377624dc4c6d78fde6906443305c43bd8b86a3b000'),
        oxFile('zz_acrxs_s_acrxsthi04_P.utoc', 484557, 'b39943e057214f8a608f2fcdb06cdcc2db3c7bb0e91907949a3047836d47d917')],
      registry: OXMOD_REGISTRY,
    },
  },
  {
    id: 'oxmod-chemin-erables',
    kind: 'track',
    minApp: '0.2.2',
    name: 'Thiérache · Chemin des Érables',
    subtitle: 'Oxmod · 2.7 km · gravel · France · with and without ruts',
    description: 'A short gravel test stage on a forest track under autumn maples: puddles, a ford, crowds and smoke. '
      + 'Two versions in the game\'s menu, with ruts and without. INSTALL downloads it from Oxmod\'s Patreon and puts '
      + 'it in your game, beside the other stages.',
    author: 'Oxmod',
    location: 'Thiérache',
    surface: 'Gravel',
    stages: [{ stageId: 'AcrXsThi05FullForward', name: 'Chemin des Érables (avec ornières)' },
      { stageId: 'AcrXsThi06FullForward', name: 'Chemin des Érables (sans ornières)' }],
    photo: 'chemin-erables',
    group: 'oxmod',
    tool: 'ACR Daily',
    terms: OXMOD_TERMS,
    credits: OXMOD_CREDITS,
    support: { name: 'Patreon', url: 'https://www.patreon.com/cw/oxmod' },
    package: {
      version: '1.2', acrBuild: '26756580',
      zip: { name: 'Chemin_des_Erables_v1.2.zip', size: 384850694, sha256: '8fb6b4542a6aa2aab0f2020ccc28b7d7e29e11a81f29554577ca4c922d2b0bbb',
        url: 'https://www.patreon.com/file?h=176009113&m=788813231', page: 'https://www.patreon.com/posts/176009113' },
      files: [oxFile('zz_acrxs_s_acrxsthi05_P.pak', 347, OXMOD_PAK),
        oxFile('zz_acrxs_s_acrxsthi05_P.ucas', 441855576, 'cb86787f47acc11ee5328590378d70d7c2643f2a7f3d08bb222b3cca536366ed'),
        oxFile('zz_acrxs_s_acrxsthi05_P.utoc', 107652, 'eea425e7bf070c5d447e2f16ebbbd76c87a6b3553e161bebdb92292c61422b86'),
        oxFile('zz_acrxs_s_acrxsthi06_P.pak', 347, OXMOD_PAK),
        oxFile('zz_acrxs_s_acrxsthi06_P.ucas', 441855576, 'b9ce54cd6a8db38172f9edc5de8791f26b5c3d8eb4ccacec4b37b5db69505345'),
        oxFile('zz_acrxs_s_acrxsthi06_P.utoc', 107652, 'c13fa181f03970e579037d325fca7434de297ff2bf4c59a9286e896bac1809fa')],
      registry: OXMOD_REGISTRY,
    },
  },
];

// Stages from overtake.gg (the user, 13 Dec 2026: "in Downloads there are downloaded community stages. Integrate them in
// game like prior stages. Give appropriate credit and links to the authors"). overtake.gg gives a download only to a
// signed-in member, so the player downloads each zip on its page (`page`, no `url`) and the app finds it in their
// downloads by its size and SHA-256 (community.py find_page_download), takes its containers into ~mods, each checked, and
// adds their stages to the one stage list (stagelist.py). Nothing of theirs is hosted here. Free Practice in their own
// tables (no Rally Weekend calendars of theirs).
// In events, time trials, cups and 1V1s (the user, 14 Dec 2026: "add the community stages to the list/pool of tracks, to
// the csv league templates and everywhere else"): from the app whose one stage list opens their tracks to the Rally
// Weekend and adds calendars for their locations (client stagelist.OPEN, rallyweekend.location_preset), `eventsApp`
// (leagues.js eventAppOf: an older app is refused with 426 before it sets up a rally it can't). Not game-tested yet.
const OVERTAKE = 'https://www.overtake.gg/downloads/';
const OPEN_LIST_APP = '0.2.16';
/** Neyte's pack takes the place of his three single stages at this moment (the user, 22 Dec 2026: "available from december 25th
 *  04:00, all of them"): the last open events on the old ones close then, Community Showcase's Round 2 opens on 29 Dec. The
 *  items go on and off by the clock (`off`), the routes by the cron (src/routesnext.js): no deploy needed on the day. */
export const TOUQUET_FROM = Date.UTC(2026, 11, 25, 4);
const TOUQUET_APP = '0.2.27';                  // (Neyte's pack of five: the app that takes his three old ones out, client community.replaced)
const TCACR_FILE_APP = '0.2.27';               // (a download that is the .tcacr itself, client community.build_stage; DRIVE knows them)
const MAPS22_APP = '0.2.26';                   // (Fafe, Ouninpohja, Laukaa: client stagelist.OPEN's balti and laukaa)
const UNOFFICIAL = 'Unofficial mod, not affiliated with Kunos Simulazioni, Supernova Games Studios or 505 Games.';

// Neyte's Rallye du Touquet stages (Pas-de-Calais, France): each zip carries its stage, its stage list and its menu
// pictures (CoteOpaleMenu_<n>_P). Frencq - Widehem's and Bernieulles - Rollez's menus have one name, CoteOpaleMenu_20_P:
// Bernieulles - Rollez's goes in as CoteOpaleMenu_21_P (`renamed`: its index then says the id of that name), so both
// load. Each brings the location Côte d'Opale naming only its own stage: the app's stage list puts them together.
const NEYTE_CREDITS = 'By Neyte (overtake.gg), downloaded from his page. Elevation, buildings and vegetation: IGN '
  + '(LiDAR HD, RGE ALTI, BD ORTHO), Licence Ouverte Etalab 2.0; roads and tracks (c) OpenStreetMap contributors (ODbL). '
  + 'Objects, materials, plants and sounds are the game\'s own, from your copy of it.';
const NEYTE_TERMS = 'Free to share; no resale and no reuse of the files without Neyte\'s permission. Downloaded only '
  + 'from his overtake.gg page, never hosted here. ' + UNOFFICIAL;
const neyte = (id, name, km, about, slug, zip, size, sha256, stageId, files) => ({
  id: `neyte-${id}`,
  kind: 'track',
  // (his pack of five has new versions of these three, under the same names in the game: no longer offered from then on;
  // past events still say their stages' names. `changes`: whoever makes an event on them is told, src/leagues.js catalog)
  get off() { return Date.now() >= TOUQUET_FROM; },
  changes: TOUQUET_FROM,
  minApp: '0.2.15',                            // (the first app that puts Côte d'Opale's stages together and knows the set)
  eventsApp: OPEN_LIST_APP,
  name,
  subtitle: `Neyte · ${km} km · tarmac · France · Rallye du Touquet`,
  description: `${about} In the game it is under Rallye du Touquet, in Free Practice and Rally Weekend (the app adds its `
    + 'calendars on your PC). INSTALL opens its '
    + 'overtake.gg page: download it there (a free account), and the app finds it in your downloads and puts it in your '
    + 'game, beside the other stages.',
  author: 'Neyte',
  location: 'Côte d\'Opale',
  surface: 'Tarmac',
  stages: [{ stageId, name }],
  // (its start, shot in the game, 14 Dec 2026: the app's photo, bundled from 0.2.16, and from GitHub for the older ones)
  photo: `neyte-${id}`,
  image: `${PHOTOS_URL}/neyte-${id}.jpg`,
  group: 'neyte',
  tool: 'ACR Daily',
  terms: NEYTE_TERMS,
  credits: NEYTE_CREDITS,
  support: { name: 'Ko-fi', url: 'https://ko-fi.com/neyte' },
  page: OVERTAKE + slug,
  package: {
    version: zip.match(/_v([\d.]+)_/)[1], acrBuild: '26756580',
    zip: { name: zip, size, sha256, page: OVERTAKE + slug },
    files,
    tools: STAGE_EXPORTER.base.download,       // (Sando's tools, unless on the PC already: the one stage list is made with them)
  },
});
const NEYTE_ITEMS = [
  neyte('frencq-widehem', 'Frencq - Widehem', '12.7', 'Narrow, bumpy back roads of the Pas-de-Calais from under the A16 '
    + 'bridge, through Rosamel and Frencq, up to Widehem: potholes, cracks and patches, two bale chicanes, full pace notes.',
  'frencq-widehem-rallye-du-touquet-france.89737/', 'Frencq-Widehem_v0.3_Neyte.zip', 361998126,
  '6864bcda0f4bf4c2cef3cce83862c63bbe81b31da9d33b4da54b07342c6cb769', 'FrencqWidehemNord', [
        { name: 'CoteOpaleMenu_20_P.pak', from: 'Frencq-Widehem/~mods/Frencq-Widehem/CoteOpaleMenu_20_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'CoteOpaleMenu_20_P.ucas', from: 'Frencq-Widehem/~mods/Frencq-Widehem/CoteOpaleMenu_20_P.ucas', size: 18938744, sha256: '0d3e8ad361b53ebbd6735633e78735f543345c5e27f3c629ccdd4bbdfbbf1103' },
        { name: 'CoteOpaleMenu_20_P.utoc', from: 'Frencq-Widehem/~mods/Frencq-Widehem/CoteOpaleMenu_20_P.utoc', size: 5605, sha256: '72bcd8b03d69e711d9289c1b72871fbe62aeae4d6675292cc93acd5d4cb966bb' },
        { name: 'FrencqWidehemTables_15_P.pak', from: 'Frencq-Widehem/~mods/Frencq-Widehem/FrencqWidehemTables_15_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'FrencqWidehemTables_15_P.ucas', from: 'Frencq-Widehem/~mods/Frencq-Widehem/FrencqWidehemTables_15_P.ucas', size: 70996, sha256: '94cf242b1a3419f6c7744314510bdcc388af57f58b2e1f104b146396d1bb123b' },
        { name: 'FrencqWidehemTables_15_P.utoc', from: 'Frencq-Widehem/~mods/Frencq-Widehem/FrencqWidehemTables_15_P.utoc', size: 969, sha256: '913cee72e62ba47c2d869313463259e9cc2599d3722401f59b4ce57d63d51a24' },
        { name: 'frencqwidehem_P.pak', from: 'Frencq-Widehem/~mods/Frencq-Widehem/frencqwidehem_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'frencqwidehem_P.ucas', from: 'Frencq-Widehem/~mods/Frencq-Widehem/frencqwidehem_P.ucas', size: 1281382423, sha256: '67c1d3b4e32bc29e17413654d7c622d0b9ba8ae853ffcfcb3ea416686cdcb3aa' },
        { name: 'frencqwidehem_P.utoc', from: 'Frencq-Widehem/~mods/Frencq-Widehem/frencqwidehem_P.utoc', size: 268255, sha256: '98eede0dc5759878e12122eebef8f946b8183cdbdd8f24a9e54baf0426498dea' },
  ]),
  neyte('camiers-longvilliers', 'Camiers - Longvilliers', '12.3', 'Country roads of the Opal Coast between Camiers and '
    + 'Longvilliers.', 'camiers-longvilliers-rallye-du-touquet-france.89672/', 'Camiers-Longvilliers_v0.1_Neyte.zip',
  335689464, 'cdfe3987d56c1f82ed87bcf005ef9d5539ca823fe7c94df31f77c013e2beb5f9', 'CamiersLongvilliersV2Nord', [
        { name: 'CamiersLongvilliersV2Tables_13_P.pak', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CamiersLongvilliersV2Tables_13_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'CamiersLongvilliersV2Tables_13_P.ucas', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CamiersLongvilliersV2Tables_13_P.ucas', size: 70558, sha256: '50b4a91a9b445f8cf5b679df9bc8b8a1e1cc0e8330a5d5669156a871ac83eb16' },
        { name: 'CamiersLongvilliersV2Tables_13_P.utoc', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CamiersLongvilliersV2Tables_13_P.utoc', size: 969, sha256: '9d067095aabc3336a96b073ef553bb0ac0be0e8abd3df40577db5554799c2ea5' },
        { name: 'CoteOpaleMenu_19_P.pak', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CoteOpaleMenu_19_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'CoteOpaleMenu_19_P.ucas', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CoteOpaleMenu_19_P.ucas', size: 18938748, sha256: 'ff45628333a95ad99eab35c6c1ad2593b224bd3415a80c2fbc8f9bfd55472028' },
        { name: 'CoteOpaleMenu_19_P.utoc', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/CoteOpaleMenu_19_P.utoc', size: 5661, sha256: '0919c36d65496c4a70417cd5b2b374f35472b722d247c8031d842c37176ad416' },
        { name: 'camierslongvilliersv2_P.pak', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/camierslongvilliersv2_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'camierslongvilliersv2_P.ucas', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/camierslongvilliersv2_P.ucas', size: 1183870547, sha256: 'ecafa77ea009f5521dd977a70ded452d6299adb0ee9a8c4b97277cdd11d47e0e' },
        { name: 'camierslongvilliersv2_P.utoc', from: 'Camiers-Longvilliers/~mods/Camiers-Longvilliers/camierslongvilliersv2_P.utoc', size: 252684, sha256: 'e516d2cfa0dec60d274e968fd3bec574e7c77544e353f81947ff613de166d128' },
  ]),
  neyte('bernieulles-rollez', 'Bernieulles - Rollez', '7.9', 'Country roads of the Opal Coast hinterland between '
    + 'Bernieulles and Rollez.', 'bernieulles-rollez-rallye-du-touquet-france.89692/', 'Bernieulles-Rollez_v0.1_Neyte.zip',
  243698098, 'dcfcfc67ca4afaa6a52dce9baf89dc1a52617687438edf459572a449cca69f6b', 'BernieullesRollezNord', [
        { name: 'BernieullesRollezTables_17_P.pak', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/BernieullesRollezTables_17_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'BernieullesRollezTables_17_P.ucas', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/BernieullesRollezTables_17_P.ucas', size: 71456, sha256: 'bb19751ad9b153eb14ef96e8948ce615158fc8c2f8b5cf29f3f0d66ed9d04508' },
        { name: 'BernieullesRollezTables_17_P.utoc', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/BernieullesRollezTables_17_P.utoc', size: 969, sha256: 'c444d0694a2c7e7e5805dc51c035bb2c8335d04103efddc54011052df1fd87bd' },
        { name: 'CoteOpaleMenu_21_P.pak', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/CoteOpaleMenu_20_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'CoteOpaleMenu_21_P.ucas', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/CoteOpaleMenu_20_P.ucas', size: 18939238, sha256: 'c64198a50bfad7f3356ac356c46e43d114e32f569a92635fd8e3c5135b3452a8' },
        { name: 'CoteOpaleMenu_21_P.utoc', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/CoteOpaleMenu_20_P.utoc', size: 5633, sha256: 'baef835aff0d4395f5e71d35332530f3ecef737ca3cb7b4c2ce580a3a9d787de', renamed: true },
        { name: 'bernieullesrollez_P.pak', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/bernieullesrollez_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'bernieullesrollez_P.ucas', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/bernieullesrollez_P.ucas', size: 871142537, sha256: '6c89e149e0658379b79bb9d22f6fd4b0e332ffdc03652980e67deb6ef4a09ccd' },
        { name: 'bernieullesrollez_P.utoc', from: 'Bernieulles-Rollez/~mods/Bernieulles-Rollez/bernieullesrollez_P.utoc', size: 187389, sha256: 'a5353c71544220a18b9865919d1bb3b73fdb4e445b4e1ce77c2ef28fcddb05c7' },
  ]),
];

// Neyte's pack, Rallye du Touquet (v0.3.8, 22 Dec 2026): his three stages again (Frencq - Widehem 1.6 km shorter, Camiers -
// Longvilliers on narrower roads) and two new ones, with one stage list, the houses in containers of their own and a Rally
// Weekend calendar of its own. The game's names of the three are the same as before, and a run's track is known by its
// name, so the old and the new can't both be in the game or in events: the app takes the old ones out (`replaces`).
// v0.5 (24 Dec 2026): a sixth stage, Lebiez - Créquy (its route: migration 0112), service parks, road edges, TV cameras. The
// five's centre lines are v0.3.8's to the centimetre, so their routes and times stay and no `roadSince` is needed; the apps
// from TOUQUET_APP on read its stage list as they did (its containers of the new stage carry none).
// v0.5.2 (26 Dec 2026): wet roads and lighting. The six centre lines are v0.5's to the point, its stage list and houses are the
// same files: only the stages' own containers are new, so nothing else changes here.
// v0.8 (2 Jan 2027): two more stages, Bimont - Embry and Aix-en-Issart - Sempy (their routes: migration 0137). The six centre lines
// are v0.5.2's to the point, so their routes, events and times stay.
const TOUQUET_SLUG = 'rallye-du-touquet-6-stages-pas-de-calais-france.90026/';
const TOUQUET = {
  id: 'neyte-rallye-du-touquet',
  kind: 'track',
  get off() { return Date.now() < TOUQUET_FROM; },
  minApp: TOUQUET_APP,
  eventsApp: TOUQUET_APP,
  name: 'Rallye du Touquet',
  subtitle: 'Neyte · 8 stages, 7.9 to 13.5 km · tarmac · France',
  description: 'Eight stages on the narrow, bumpy back roads of the Pas-de-Calais: Frencq - Widehem, Camiers - Longvilliers, '
    + 'Bernieulles - Rollez, Verlincthun - Halinghen, Verchocq - Ergny, Lebiez - Créquy, Bimont - Embry and '
    + 'Aix-en-Issart - Sempy. It needs about 14 GB. It takes the place of Neyte\'s three single stages: INSTALL takes those out. In the game it is under Rallye du Touquet, in Free Practice and Rally Weekend. INSTALL '
    + 'opens its overtake.gg page: download it there (a free account), and the app finds it in your downloads and puts it in '
    + 'your game, beside the other stages.',
  author: 'Neyte',
  location: 'Côte d\'Opale',
  surface: 'Tarmac',
  stages: [
    { stageId: 'FrencqWidehemV2Nord', name: 'Frencq - Widehem' },
    { stageId: 'CamiersLongvilliersSisteronNord', name: 'Camiers - Longvilliers' },
    { stageId: 'BernieullesRollezV2Nord', name: 'Bernieulles - Rollez' },
    { stageId: 'VerlincthunHalinghenV2Nord', name: 'Verlincthun - Halinghen' },
    { stageId: 'VerchocqErgnyV2Nord', name: 'Verchocq - Ergny' },
    { stageId: 'LebiezCrequyNord', name: 'Lebiez - Créquy' },
    { stageId: 'BimontEmbryNord', name: 'Bimont - Embry' },
    { stageId: 'AixEnIssartSempyNord', name: 'Aix-en-Issart - Sempy' },
  ],
  photo: 'neyte-rallye-du-touquet',
  image: `${PHOTOS_URL}/neyte-rallye-du-touquet.jpg`,
  group: 'neyte',
  tool: 'ACR Daily',
  terms: NEYTE_TERMS,
  credits: NEYTE_CREDITS,
  support: { name: 'Ko-fi', url: 'https://ko-fi.com/neyte' },
  page: OVERTAKE + TOUQUET_SLUG,
  package: {
    version: '0.8', acrBuild: '26756580',
    zip: { name: 'Rallye-du-Touquet_v0.8_Neyte.zip', size: 5102343499,
      sha256: '8a0762c07246689b8e53862f752072fa0875aa4a2d7082e381c164d1be1ceb3a', page: OVERTAKE + TOUQUET_SLUG },
    files: [
      ['aixenissartsempy_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['aixenissartsempy_P.ucas', 2150765284, 'c4f117555ee514489ed6476129473d537a12e95fa2525a53e5da235ea890ca92'],
      ['aixenissartsempy_P.utoc', 442405, 'f8ac595e683c8351e51642e2141215e5c8bce134611d7aa82e38f0c51619e72a'],
      ['bernieullesrollezv2_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['bernieullesrollezv2_P.ucas', 1354813629, '64eda30c5efe905b17ef13656ffad22464d2c4df85958ca970c41223ca3ce52e'],
      ['bernieullesrollezv2_P.utoc', 287432, '4d5ecba4bc9fb8fae5c3a5bce15a7b1956b77f01aa593ae20440bc62b7d0de67'],
      ['bimontembry_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['bimontembry_P.ucas', 1562542633, '58a7fd879ebe35d62e19ce51748a989ad7818d28a025547e2db4688458002b2f'],
      ['bimontembry_P.utoc', 325632, '72078e9240d62d4a364f7b9a65da7c98f80ae522e94d40c573d0070c7cf04a97'],
      ['camierslongvillierssisteron_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['camierslongvillierssisteron_P.ucas', 1889458689, '1f6787b0fbc2a40aa7d71d08d0c9f81efd8f1233d3be179529c7d6d92c6ccaed'],
      ['camierslongvillierssisteron_P.utoc', 395328, '33e5b29fe6efcdc4ba643b681eb6d95c9ae7b55bc01f54769015551578cecd4e'],
      ['CoteOpaleMaisons_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['CoteOpaleMaisons_P.ucas', 266931740, '1237c827addf6a6887c2ea3a80c79c5da23a6cdb58969b6532931cd4827b0d08'],
      ['CoteOpaleMaisons_P.utoc', 237976, '51920965491a887c1e11e7c3dfeb14914b8fe32036588cc5d7d5f5382de8d7b1'],
      ['CoteOpaleMenu_31_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['CoteOpaleMenu_31_P.ucas', 138191234, 'c34e45929d96b7887e24af534a0a7a90be525d6290abd13ba5bfcd3a3bad09d7'],
      ['CoteOpaleMenu_31_P.utoc', 32892, '95cb9a1b863b1a13ad39b0111127588ced1cfab300d2034849eb9ebf29c18efc'],
      ['frencqwidehemv2_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['frencqwidehemv2_P.ucas', 1959291164, '938d8757398a9b1d2feccc0ecc9afa7063cbf0a6be2ebb94d019fd272cf7a153'],
      ['frencqwidehemv2_P.utoc', 405482, '633ae4171061c0d51d0e291efdf0e4f49a3a2de084a274dba0da49b042a26525'],
      ['lebiezcrequy_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['lebiezcrequy_P.ucas', 1585302948, '18fa145e9e9396905a3516251c39f8161e4f944688dc01a19b278620c0deaf48'],
      ['lebiezcrequy_P.utoc', 330797, '411c1cdf4dcd3b26b6c644916b6276ec3c4b5b0e63bb0dda906d9d90cd27bbe0'],
      ['MaisonsAixSempy_44_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['MaisonsAixSempy_44_P.ucas', 57279685, '7d7cd5056b911c0cc3ea53e1ce7151d8c21f3b70a7060d502d24b09ad2e8d3dc'],
      ['MaisonsAixSempy_44_P.utoc', 71454, 'ebfca426b68488a8e411d96dd418f25292d5a6a7aa0f0fb0cdf1cdda7f8a4603'],
      ['MaisonsBimont_43_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['MaisonsBimont_43_P.ucas', 17724345, 'acf08d8031cb52b1bb8fa22bd87d36469902c4f97ac402dc31da064837e1eb0e'],
      ['MaisonsBimont_43_P.utoc', 17690, 'cfead80387c62a1901a25939accfafe053b609dbd19caec7bd1b23978f9ad302'],
      ['MaisonsLebiez_41_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['MaisonsLebiez_41_P.ucas', 90098446, 'fde1e176892f3a9a31d85a435d32d71cafa433d7067cb2e8dfb9d2ef6fa2a7dc'],
      ['MaisonsLebiez_41_P.utoc', 48279, '417b5280590b4ffcadf5479800baa520ee9f65f2587420c807794dd2c2d11c07'],
      ['MaisonsRelief_40_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['MaisonsRelief_40_P.ucas', 228218873, 'ede62e2148dd1da928a2829e850bdf7cf07dd64fc20892d6eb7994dffc088e58'],
      ['MaisonsRelief_40_P.utoc', 199631, 'eddd4f8a8ac552f5fe183278d0d5178b294f16d935a8c288b6aea6fe3122cd37'],
      ['RallyeDuTouquetTables_30_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['RallyeDuTouquetTables_30_P.ucas', 81175, 'f6a49e271fd694c4d9d0ca05882911f9ec599f5b94a750eaee70842cbe70d44b'],
      ['RallyeDuTouquetTables_30_P.utoc', 969, '1a3ef968759e968e2be2894da960b5287f3038eb5c1a046de368cd4ec975151a'],
      ['verchocqergnyv2_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['verchocqergnyv2_P.ucas', 1826507644, '28979f5f7c0c48b3eb36e0395fabc3ac6026ee0b26b28b599683d93e69c26958'],
      ['verchocqergnyv2_P.utoc', 379673, 'd9c1e1955f0d907730cbf5b3aba61763b19740c169c21f663905055b05134781'],
      ['verlincthunhalinghenv2_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['verlincthunhalinghenv2_P.ucas', 1713619977, 'cabad4440b333c71c6f3b3915d27ea48f9186883daddd8413da9120a9d999414'],
      ['verlincthunhalinghenv2_P.utoc', 357645, '858d388a15536b9dbaa173b0544726c0fc4b29c589dd23097e95d288f3affed8'],
    ].map(([name, size, sha256]) => ({ name, from: `Rallye-du-Touquet/~mods/Rallye-du-Touquet/${name}`, size, sha256 })),
    // (the items it takes the place of, and their files, as we put them in and as their zips have them)
    replaces: {
      items: NEYTE_ITEMS.map((it) => it.id),
      files: [...new Set(NEYTE_ITEMS.flatMap((it) => it.package.files.flatMap((f) => [f.name, f.from.split('/').pop()])))],
    },
    tools: STAGE_EXPORTER.base.download,
  },
};

// JAnVi Sim Tech's free demo: the first 1.5 km of each of its stages, in four places (Fafe, Bassacutena, Bessenay,
// Ouninpohja), under one location of its own. Its stage list carries every row of the game's tables as another build of
// the game had them: only its own rows are taken (stagelist.NEW_ONLY).
const JANVI_DEMO = {
  id: 'janvi-demo',
  kind: 'track',
  // (13 Dec 2026: its packages are versioned, which ACR Remixer can't read: with it in the game every REMIX and licence
  // stage failed to build. From acrd.11 the remixer leaves them out (its stages reach the remixer's menu tables through
  // the app's own stage list, made with Sando's tools, which read them): 0.2.15 is the first app with it.)
  minApp: '0.2.15',
  eventsApp: OPEN_LIST_APP,
  name: 'JAnVi Stages (demo)',
  subtitle: 'JAnVi Sim Tech · 12 stages of 1.5 km · Portugal, Sardinia, France, Finland · demo',
  description: 'Rally stages from real places, built from open map and terrain data: Fafe (Portugal), Bassacutena '
    + '(Sardinia), Bessenay - St-Laurent-de-Chamousset (France) and Ouninpohja with its Yellow House jump (Finland). This '
    + 'free demo has the first 1.5 km of every stage; the full ones are for its supporters. In the game they are under '
    + 'JAnVi Stages, in Free Practice. INSTALL opens its overtake.gg page: download it there (a free account), and the '
    + 'app finds it in your downloads and puts it in your game.',
  author: 'JAnVi Sim Tech',
  location: 'JAnVi Stages',
  surface: 'Gravel',
  stages: [['FafeFull', 'Fafe'], ['FafeCut1', 'Ruivães – Vila Pouca'], ['FafeCut2', 'Salto da Pedreira'],
    ['FafeCut3', 'Confurco – Malhadouro'], ['BassacutenaFull', 'Bassacutena'], ['BassacutenaCut1', 'Bassacutena Sud'],
    ['BassacutenaCut2', 'Bassacutena Nord'], ['BessenayFull', 'Bessenay - St-Laurent de Chamousset'],
    ['BessenayCut1', 'Bessenay - Montrottier'], ['BessenayCut2', 'Montrottier - St-Laurent de Chamousset'],
    ['OuninpohjaFull', 'Ouninpohja'], ['OuninpohjaCut1', 'Yellow House Jump']].map(([stageId, name]) => ({ stageId, name })),
  photo: 'janvi-demo',                         // (Yellow House Jump's start, shot in the game: as Neyte's)
  image: `${PHOTOS_URL}/janvi-demo.jpg`,
  group: 'janvi',
  tool: 'ACR Daily',
  terms: 'A free demo by JAnVi Sim Tech, downloaded only from its overtake.gg page, never hosted here. ' + UNOFFICIAL,
  credits: 'By JAnVi Sim Tech (ghenon on overtake.gg), downloaded from its page. Stages after rally-maps.com; map data (c) '
    + 'OpenStreetMap contributors (ODbL); terrain: IGN LiDAR HD and BD ORTHO (Licence Ouverte 2.0), DGT Portugal (CC BY '
    + '4.0), INGV TINITALY (CC BY 4.0), National Land Survey of Finland (CC BY 4.0). Made with FModel and UE4SS. The '
    + 'game\'s own assets, from your copy of it.',
  support: { name: 'overtake.gg', url: OVERTAKE + 'janvi-acr-stages-bassacutena-sardinia-bessenay-france-ouninpohja-finland.89520/' },
  page: OVERTAKE + 'janvi-acr-stages-bassacutena-sardinia-bessenay-france-ouninpohja-finland.89520/',
  package: {
    version: '1.69', acrBuild: '26756580',
    zip: { name: 'JAnVi_Demo_v1-69.zip', size: 2032581132, sha256: '0f28f12c61c2af6dde1c25c60d1f981d7ce140e5d795c99a19aecc25021bc87d',
      page: OVERTAKE + 'janvi-acr-stages-bassacutena-sardinia-bessenay-france-ouninpohja-finland.89520/' },
    files: [
        { name: 'zz_janvi_Bassacutena_v1-69_demo_P.pak', from: 'JAnVi_Demo_v1-69/zz_janvi_Bassacutena_v1-69_demo_P.pak', size: 339, sha256: 'ba4b690aaa7766cd415f9efe2457fa8c29c7bcacf611c5d5cdd6404141e53689' },
        { name: 'zz_janvi_Bassacutena_v1-69_demo_P.ucas', from: 'JAnVi_Demo_v1-69/zz_janvi_Bassacutena_v1-69_demo_P.ucas', size: 518692800, sha256: 'c08347d7436f327441ae8386f489752d689e5ae40e5856cff7cf45c2d65551d8' },
        { name: 'zz_janvi_Bassacutena_v1-69_demo_P.utoc', from: 'JAnVi_Demo_v1-69/zz_janvi_Bassacutena_v1-69_demo_P.utoc', size: 638731, sha256: '65ecd65771ab83ec88e8bb5e733dd5e5e66582dadcf932a58ba6abe72da58ce6' },
        { name: 'zz_janvi_Bessenay_v1-69_demo_P.pak', from: 'JAnVi_Demo_v1-69/zz_janvi_Bessenay_v1-69_demo_P.pak', size: 339, sha256: 'a7c8f5d66694a7f5ee5f7aafc4aa64fca336e41c38d4a666f85cc7460fb512e7' },
        { name: 'zz_janvi_Bessenay_v1-69_demo_P.ucas', from: 'JAnVi_Demo_v1-69/zz_janvi_Bessenay_v1-69_demo_P.ucas', size: 556618416, sha256: '32e8962c201f845ef519f7c63af9cbe92c37b9a2337503f767d30b7684ba8abb' },
        { name: 'zz_janvi_Bessenay_v1-69_demo_P.utoc', from: 'JAnVi_Demo_v1-69/zz_janvi_Bessenay_v1-69_demo_P.utoc', size: 672247, sha256: 'aba2d0d43c55ad4f1a8138a5f80832b2e55dcc2ce01fccde0e1325f22b21f20a' },
        { name: 'zz_janvi_Fafe_v1-69_demo_P.pak', from: 'JAnVi_Demo_v1-69/zz_janvi_Fafe_v1-69_demo_P.pak', size: 339, sha256: '80976ca1280e04abeaca138ec4e71773a5a2e53fb55facb08dd67832d59a618d' },
        { name: 'zz_janvi_Fafe_v1-69_demo_P.ucas', from: 'JAnVi_Demo_v1-69/zz_janvi_Fafe_v1-69_demo_P.ucas', size: 400887792, sha256: 'a42b86fdec4946722373a44be91afc2d03e26704f72daf496db52961fa2911f5' },
        { name: 'zz_janvi_Fafe_v1-69_demo_P.utoc', from: 'JAnVi_Demo_v1-69/zz_janvi_Fafe_v1-69_demo_P.utoc', size: 497055, sha256: 'bbd116ea608a675b132838c06868336feb5fc9d48f3fab469fae5ada4da71472' },
        { name: 'zz_janvi_Ouninpohja_v1-69_demo_P.pak', from: 'JAnVi_Demo_v1-69/zz_janvi_Ouninpohja_v1-69_demo_P.pak', size: 339, sha256: 'f281742eb254c3fcdf742e76fc5160463477d5f00d895669ba2441f94477e187' },
        { name: 'zz_janvi_Ouninpohja_v1-69_demo_P.ucas', from: 'JAnVi_Demo_v1-69/zz_janvi_Ouninpohja_v1-69_demo_P.ucas', size: 564696096, sha256: 'fb49daf4ce91ae68c5b6cec666f699647f79191a840b82cddb971333073cd31e' },
        { name: 'zz_janvi_Ouninpohja_v1-69_demo_P.utoc', from: 'JAnVi_Demo_v1-69/zz_janvi_Ouninpohja_v1-69_demo_P.utoc', size: 640696, sha256: 'cdac901feb2bbd87be49d331a352f2a80e23f6501f5d0ba00ca23a1c65113e04' },
        { name: 'zz_janvi_Registration_v1-69_demo_P.pak', from: 'JAnVi_Demo_v1-69/zz_janvi_Registration_v1-69_demo_P.pak', size: 339, sha256: 'ea3412a680cd77d9ee76a97c5a51bf76d0456f62f2b7b249b9d24d51f98807a3' },
        { name: 'zz_janvi_Registration_v1-69_demo_P.ucas', from: 'JAnVi_Demo_v1-69/zz_janvi_Registration_v1-69_demo_P.ucas', size: 61951856, sha256: '82018471f36e90c10309c419098c65b3cd70ecc76d80e45810deec645b88ad92' },
        { name: 'zz_janvi_Registration_v1-69_demo_P.utoc', from: 'JAnVi_Demo_v1-69/zz_janvi_Registration_v1-69_demo_P.utoc', size: 28497, sha256: '8bd69267b6cc19e17b7522bfb208004cbf1c00f394fd24de955c9ab0fc0c1eaa' },
    ],
    tools: STAGE_EXPORTER.base.download,
  },
};

// Seby31's Créquy - St-Michel-sous-Bois (UltraCarMod): JCRR's stage, converted to the game with his permission. A 7-Zip
// archive (community.py unpacks it with Windows' own tar): its 17 containers go into ~mods; not its own UE4SS nor the
// small UE4SS mod that switches the lanterns off by day (they stay lit), nor its list merger (the app makes the one list).
const SEBY31_CREQUY = {
  id: 'seby31-crequy',
  kind: 'track',
  minApp: '0.2.15',
  eventsApp: OPEN_LIST_APP,
  name: 'Créquy - St-Michel-sous-Bois',
  subtitle: 'Seby31 · 15.1 km · tarmac · France · day and night',
  description: 'JCRR\'s classic tarmac stage, converted to Assetto Corsa Rally: 15 km through Créquy and Embry, street '
    + 'lights, torches and fireworks at night (set the time between 19:00 and 06:00). In the game it is under Rallye du '
    + 'Touquet, in Free Practice. INSTALL opens its overtake.gg page: download it there (a free account; 3 GB, about 8 GB '
    + 'in the game), and the app finds it in your downloads and puts it in your game.',
  author: 'Seby31',
  location: 'Rallye du Touquet',
  surface: 'Tarmac',
  stages: [{ stageId: 'CrequyFullForward', name: 'Créquy - St-Michel-sous-Bois' }],
  photo: 'seby31-crequy',                      // (its start at night, shot in the game: as Neyte's)
  image: `${PHOTOS_URL}/seby31-crequy.jpg`,
  group: 'crequy',
  tool: 'ACR Daily',
  terms: 'Downloaded only from its overtake.gg page, never hosted here. The lanterns\' day/night switch (a UE4SS mod in '
    + 'the download) isn\'t installed: they stay lit. ' + UNOFFICIAL,
  credits: 'By Seby31 (UltraCarMod), after JCRR\'s Créquy stage, converted and shared with his permission. Downloaded from '
    + 'its overtake.gg page.',
  support: { name: 'overtake.gg', url: OVERTAKE + 'cr%C3%A9quy-stmichel-sousbois.89695/' },
  page: OVERTAKE + 'cr%C3%A9quy-stmichel-sousbois.89695/',
  package: {
    version: '3', acrBuild: '26756580',
    zip: { name: 'Crequy_ACR07_v3.7z', size: 3005515981, sha256: '8ee09b7502450e2a443f2a6cf17d9486ace5095ea95f7f3d465f1d970a3c42b7',
      page: OVERTAKE + 'cr%C3%A9quy-stmichel-sousbois.89695/' },
    files: [
        { name: 'zzz_ACR_MapsBottes_98_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsBottes_98_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsBottes_98_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsBottes_98_P.ucas', size: 372256, sha256: '2d5038ff3a4eb27cf1f2bca20a160a7c73caba2cb0639122e81f8ae1bf6d4d23' },
        { name: 'zzz_ACR_MapsBottes_98_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsBottes_98_P.utoc', size: 1146, sha256: '07829c7e894d884e98a1098b30076ce7a672a3feb02cff9dd368cfb06d12c2a0' },
        { name: 'zzz_ACR_MapsCam_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsCam_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsCam_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsCam_97_P.ucas', size: 4202938, sha256: '1a000d0f05bdbd81d876a0149255834076893b3da78d0a90be40bd767d188aaa' },
        { name: 'zzz_ACR_MapsCam_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsCam_97_P.utoc', size: 1255, sha256: '93b578b6eb4281d0d200ef84b4fa69790204e75e270e6b01829c201de008e35d' },
        { name: 'zzz_ACR_MapsChargementCrequy_100_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsChargementCrequy_100_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsChargementCrequy_100_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsChargementCrequy_100_P.ucas', size: 8297591, sha256: '424a3e5db57bf42082940c1b0d39870f414c6b0b426e92c86ead3b654ad071b0' },
        { name: 'zzz_ACR_MapsChargementCrequy_100_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsChargementCrequy_100_P.utoc', size: 2154, sha256: '000c81944f07759f53ab466608dc2d1a5e0215efa28e5abe8ad9283c6707daa3' },
        { name: 'zzz_ACR_MapsEolienne_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsEolienne_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsEolienne_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsEolienne_97_P.ucas', size: 447926, sha256: 'f7693cfa61bddb7065ad25842fc51ebc1f81359363c49418c39ced2acbb4e6fb' },
        { name: 'zzz_ACR_MapsEolienne_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsEolienne_97_P.utoc', size: 1040, sha256: '00af17ba0babc444e5a96d186c9a4f62c70c6985b2e3f8331fed77723a8acd95' },
        { name: 'zzz_ACR_MapsFeuillage_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsFeuillage_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsFeuillage_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsFeuillage_97_P.ucas', size: 161423, sha256: '0c8fcd659d8dd79a87cbd491daa74af4a32299f56cb0f3f7226389a2070d32f9' },
        { name: 'zzz_ACR_MapsFeuillage_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsFeuillage_97_P.utoc', size: 2083, sha256: '91c82af424826c024b714e79591d1ad0dbf4ecf7c770f5af8d61ab374a515eb0' },
        { name: 'zzz_ACR_MapsHaies_98_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsHaies_98_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsHaies_98_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsHaies_98_P.ucas', size: 12247386, sha256: 'f371b86b65164bad14a1456297f2b9aa9d99742b84e5d9984d9b11466209aa3e' },
        { name: 'zzz_ACR_MapsHaies_98_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsHaies_98_P.utoc', size: 4680, sha256: '595a7d0548c03d3d950593bb1f20557176eaca4c5ab6c2e3fe3985650d0bbb7d' },
        { name: 'zzz_ACR_MapsNotes_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsNotes_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsNotes_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsNotes_97_P.ucas', size: 11436, sha256: '5de2097cf7c7b70ee5fc98522804fd184c59d96ca3756179ffa7f25de52fd837' },
        { name: 'zzz_ACR_MapsNotes_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsNotes_97_P.utoc', size: 487, sha256: 'ee13bee667a6ead003d394cf89574c41d792bcbec94be5d63e4e6b77324688e7' },
        { name: 'zzz_ACR_MapsParc_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsParc_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsParc_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsParc_97_P.ucas', size: 4666383, sha256: '451afe6c334d42c5d1ad78d277b5ef194ad0aac17a874eb20a23bcf036a2886b' },
        { name: 'zzz_ACR_MapsParc_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsParc_97_P.utoc', size: 1439, sha256: '24d3241461420b7b867451d80689c7c76a87e20178435e00e30360ee4e67d032' },
        { name: 'zzz_ACR_MapsPluie_98_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsPluie_98_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsPluie_98_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsPluie_98_P.ucas', size: 3708889, sha256: 'e84e48f16893137ef5829ca1d7815086df69b2fbbf447501b132b056107fa450' },
        { name: 'zzz_ACR_MapsPluie_98_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsPluie_98_P.utoc', size: 57108, sha256: '8c391ff76bfdffa62fde3dcbb14f8c3c9e98d2460af9f82d3eb5f868f5f3be36' },
        { name: 'zzz_ACR_MapsSect_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsSect_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsSect_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsSect_97_P.ucas', size: 71299667, sha256: '82eb673bc8f35baa520c85ab1aee96842e4bf4ce3515bae00dde0ebcb0b271fa' },
        { name: 'zzz_ACR_MapsSect_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsSect_97_P.utoc', size: 13531, sha256: 'e400b48c82cbb486399ca0e5984b8a81e2398a4feba9955639a39180413ec7af' },
        { name: 'zzz_ACR_MapsStop_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsStop_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsStop_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsStop_97_P.ucas', size: 27554, sha256: 'df8367e22a1f5f4059c9c9ffae9d95089bd898413941d17d169fe1ca482744e1' },
        { name: 'zzz_ACR_MapsStop_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsStop_97_P.utoc', size: 592, sha256: '3a92fc8eca7a9002e7668b64f2c86238d447bd8fd021e6d69c50b59b90205c63' },
        { name: 'zzz_ACR_MapsTablesCrequy_100_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsTablesCrequy_100_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_MapsTablesCrequy_100_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsTablesCrequy_100_P.ucas', size: 125176, sha256: 'b5df02ecff2fb7410d94c59dab486eb9f78338e85ca4dbd16a9ff4191188c479' },
        { name: 'zzz_ACR_MapsTablesCrequy_100_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_MapsTablesCrequy_100_P.utoc', size: 1133, sha256: '8287ecaebec680ca532b8a6046fb39834fd5bdf3ca020e291060b39c785528cd' },
        { name: 'zzz_ACR_Maps_95_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_95_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_Maps_95_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_95_P.ucas', size: 2472371243, sha256: 'a20d119b88f3a286f2a9fe2cde36a39c3a4e6d4a034731e69b3d672a0a7b74e0' },
        { name: 'zzz_ACR_Maps_95_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_95_P.utoc', size: 1226993, sha256: '1b27f05ffa6de281e1828139d1e29ab866dc27b31ab15622ea6804257e6de9f6' },
        { name: 'zzz_ACR_Maps_96_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_96_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_Maps_96_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_96_P.ucas', size: 4069571703, sha256: '6e9e8045f9253c3de6d2cbf8d02a5ca00eafcd3b7d98c9301aea684564839fe6' },
        { name: 'zzz_ACR_Maps_96_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_96_P.utoc', size: 1476343, sha256: '90da79c5e17bf8a56a51de89e50998b1c736549d3d0e51e8ae4c0a0c4e69239c' },
        { name: 'zzz_ACR_Maps_97_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_97_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_Maps_97_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_97_P.ucas', size: 676108702, sha256: '8a0a28a1add931e90f112160b595cc0d906f0b94a445ef18ba2e4bb9640cedbf' },
        { name: 'zzz_ACR_Maps_97_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_97_P.utoc', size: 218444, sha256: 'e98c330bd51f68698b78f19dd31474d76482a0d7cf275abbc1e9d9faf4511913' },
        { name: 'zzz_ACR_Maps_98_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_98_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_Maps_98_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_98_P.ucas', size: 342409655, sha256: '9c80a50a26ad597b4aef66a4525115cccb776a03e0c209abfa70e8b7b39e7815' },
        { name: 'zzz_ACR_Maps_98_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_98_P.utoc', size: 64041, sha256: 'c5c7dcf70db064331c8a43a17d7df6f56b9fad53c49739cfcaf0c8bcf3962c84' },
        { name: 'zzz_ACR_Maps_99_P.pak', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_99_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_ACR_Maps_99_P.ucas', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_99_P.ucas', size: 213275088, sha256: '1e58375fff5bc605bfb5b801701d2ff9e25653897a54b6e59c75bec500f77473' },
        { name: 'zzz_ACR_Maps_99_P.utoc', from: 'Crequy_ACR07_v3/contenu/Paks/zzz_ACR_Maps_99_P.utoc', size: 67547, sha256: '04051fb04d9f20d1479587809bce34b7c97b668ba894032ca853c3f99bf95a22' },
    ],
    tools: STAGE_EXPORTER.base.download,
  },
};

// Balti Racing's stages (22 Dec 2026, the user: "Integrate the new community maps ... Give appropriate credits to the
// authors as usual. Add the new community maps to the pool"): Fafe and Ouninpohja, each both ways and in parts, free on
// their Patreon with a free membership (its page signs the player in, so it is downloaded there and found by the app).
// Each zip has a stage list of one name, pakchunk98-RallyStagesList_9_P, naming only its own stage: each goes in under a
// name of its own (`renamed`), and the app's stage list puts them together.
const BALTI_PAGE = 'https://www.patreon.com/cw/BaltiRacingTracks';
const both = (id, names) => names.flatMap(([cut, name]) => [
  { stageId: `${id}${cut}Forward`, name }, { stageId: `${id}${cut}Reverse`, name: `${name} Reverse` }]);
const balti = (id, name, subtitle, about, place, page, data, stages, zip, files) => ({
  id: `balti-${id}`,
  kind: 'track',
  minApp: MAPS22_APP,                          // (the first app that puts their data layers together: stagelist.TABLES)
  eventsApp: MAPS22_APP,
  name,
  subtitle: `Balti Racing · ${subtitle}`,
  description: `${about} In the game it is under World: ${place}, in Free Practice and Rally Weekend (the app adds its `
    + 'calendars on your PC). INSTALL opens Balti Racing\'s Patreon: download it there (a free membership), and the app '
    + 'finds it in your downloads and puts it in your game, beside the other stages.',
  author: 'Balti Racing',
  location: place,
  surface: 'Gravel',
  stages,
  photo: `balti-${id}`,                        // (its start, shot in the game: as Neyte's)
  image: `${PHOTOS_URL}/balti-${id}.jpg`,
  group: 'balti',
  tool: 'ACR Daily',
  terms: 'Free with a free membership of Balti Racing\'s Patreon. Downloaded only from there, never hosted here. ' + UNOFFICIAL,
  credits: `By Balti Racing (Balti Racing Tracks), downloaded from their Patreon. Map data (c) OpenStreetMap contributors `
    + `(ODbL); terrain: ${data}. Plants, props and materials are the game's own, from your copy of it.`,
  support: { name: 'Patreon', url: BALTI_PAGE },
  signup: 'Patreon',                           // (its download is for their Patreon's members, a free sign-up: said before INSTALL)
  page,
  package: { version: '1', acrBuild: '26756580', zip: { ...zip, page }, files, tools: STAGE_EXPORTER.base.download },
});
const BALTI_ITEMS = [
  balti('fafe', 'Fafe', '6 stages, up to 11.1 km · gravel · Portugal', 'Rally de Portugal\'s Fafe with its big jump: the '
    + 'full 11.1 km both ways, and two shorter stages of 5.6 to 6.1 km both ways.', 'Portugal',
  'https://www.patreon.com/collection/2555777', 'Direção-Geral do Território, Portugal (national laser survey, CC BY 4.0)',
  both('RSFafeFade', [['Full', 'Fafe'], ['Cut1', 'Fafe Short 1'], ['Cut2', 'Fafe Short 2']]),
  { name: 'Fafe.zip', size: 246534324, sha256: 'fdf0b9cf72371ed384125c16d44dbcfe76941b10067ec8bbbeb6a94dc3177600' }, [
        { name: 'pakchunk97-RallyStagesFafeFade_P.pak', from: 'Fafe/Copy into the game/pakchunk97-RallyStagesFafeFade_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'pakchunk97-RallyStagesFafeFade_P.ucas', from: 'Fafe/Copy into the game/pakchunk97-RallyStagesFafeFade_P.ucas', size: 781803893, sha256: 'c06aae1519936451afd0a96b636ad3f959e7ea7439f23ca3a0cf138217b727e6' },
        { name: 'pakchunk97-RallyStagesFafeFade_P.utoc', from: 'Fafe/Copy into the game/pakchunk97-RallyStagesFafeFade_P.utoc', size: 205908, sha256: '6d11689ad2a96c4406bc2f9eebd77cedca7fe9eb08e0db55cb6c0b5f1a30a2f5' },
        { name: 'pakchunk98-RallyStagesListFafe_9_P.pak', from: 'Fafe/Copy into the game/pakchunk98-RallyStagesList_9_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'pakchunk98-RallyStagesListFafe_9_P.ucas', from: 'Fafe/Copy into the game/pakchunk98-RallyStagesList_9_P.ucas', size: 43880838, sha256: '8d7e511619bdd377914e29503dba5aaffc3a177bfa889b7a8309c2a9035d30c2' },
        { name: 'pakchunk98-RallyStagesListFafe_9_P.utoc', from: 'Fafe/Copy into the game/pakchunk98-RallyStagesList_9_P.utoc', size: 12537, sha256: 'f94c7dec3e3239073e083ecb73efa2a62336018cef1b1d4b1fb4ce29823ed0f6', renamed: true },
  ]),
  balti('ouninpohja', 'Ouninpohja', '14 stages, up to 24 km · gravel · Finland', 'Rally Finland\'s Ouninpohja, fast and full '
    + 'of jumps: the full 24 km both ways, two halves of about 12 km and four shorter stages of 5 to 6.5 km, all both ways.',
  'Finland', 'https://www.patreon.com/collection/2555775', 'National Land Survey of Finland (CC BY 4.0)',
  both('RSOuninpohjaFade', [['Full', 'Ouninpohja'], ['Half1', 'Ouninpohja Half 1'], ['Half2', 'Ouninpohja Half 2'],
    ['Cut1', 'Ouninpohja Short 1'], ['Cut2', 'Ouninpohja Short 2'], ['Cut3', 'Ouninpohja Short 3'], ['Cut4', 'Ouninpohja Short 4']]),
  { name: 'Ouninpohja.zip', size: 412481231, sha256: 'd890d62531120e84a5f51eb5abbdb4a6b5d7b964f7e6f45fd01151887c81f604' }, [
        { name: 'pakchunk97-RallyStagesOuninpohjaFade_P.pak', from: 'Ouninpohja/Copy into the game/pakchunk97-RallyStagesOuninpohjaFade_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'pakchunk97-RallyStagesOuninpohjaFade_P.ucas', from: 'Ouninpohja/Copy into the game/pakchunk97-RallyStagesOuninpohjaFade_P.ucas', size: 1653387667, sha256: '5034e66e40f15071a4eaa6f11cc4ebec45b503b6ccce2fc0ee0cb1a92bfaecc7' },
        { name: 'pakchunk97-RallyStagesOuninpohjaFade_P.utoc', from: 'Ouninpohja/Copy into the game/pakchunk97-RallyStagesOuninpohjaFade_P.utoc', size: 465414, sha256: 'c2a7dc25411a0499be9d0c39fd623c5b37b912cc4e6af083998b3f2f3cb272a8' },
        { name: 'pakchunk98-RallyStagesListOuninpohja_9_P.pak', from: 'Ouninpohja/Copy into the game/pakchunk98-RallyStagesList_9_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'pakchunk98-RallyStagesListOuninpohja_9_P.ucas', from: 'Ouninpohja/Copy into the game/pakchunk98-RallyStagesList_9_P.ucas', size: 50015667, sha256: '0782094f78d4ad30eea72f33d649763da05e7a47554442ae2e7899cb349d3ad9' },
        { name: 'pakchunk98-RallyStagesListOuninpohja_9_P.utoc', from: 'Ouninpohja/Copy into the game/pakchunk98-RallyStagesList_9_P.utoc', size: 14430, sha256: 'd202e1b7452f633689d5b49e6c058d8d8acd5b8fdf756f055bb6a050581d4d4d', renamed: true },
  ]),
];

// Lari Hoppula's Laukaa (22 Dec 2026, the same request): one container, with its stage list in tables of its own beside
// the game's (client stagelist.own_db). The licence: free from the author's site for personal play, never changed, converted or
// repacked, so it goes in as it is and nothing of it is hosted here.
const LARI_LAUKAA = {
  id: 'lari-laukaa',
  kind: 'track',
  minApp: MAPS22_APP,                          // (the first app that adds its Rally Weekend)
  eventsApp: MAPS22_APP,
  name: 'Laukaa',
  subtitle: 'Lari Hoppula · 18.2 km · gravel · Finland',
  description: 'Rally Finland\'s Laukaa: 18 km of fast gravel through forest and fields, made from Finland\'s open laser '
    + 'scans and aerial photos. In the game it is under Finland, in every mode, Rally Weekend too (the app adds its '
    + 'calendars on your PC). INSTALL downloads it from Lari Hoppula\'s own site and puts it in your game as it is, beside '
    + 'the other stages.',
  author: 'Lari Hoppula',
  location: 'Finland',
  surface: 'Gravel',
  stages: [{ stageId: 'RsgLaukaa01R2Forward', name: 'Laukaa' }],
  photo: 'lari-laukaa',
  image: `${PHOTOS_URL}/lari-laukaa.jpg`,
  group: 'laukaa',
  tool: 'ACR Daily',
  terms: '(c) 2026 Lari Hoppula. Free for personal play, from acr.lari.dev only: no selling, no changing, converting or '
    + 'repacking, no reuse of its parts without their written permission. Never hosted here. ' + UNOFFICIAL,
  credits: 'By Lari Hoppula, downloaded from acr.lari.dev. Data: National Land Survey of Finland (elevation model, laser '
    + 'scanning, orthophotos, topographic database), Natural Resources Institute Finland (Multi-source National Forest '
    + 'Inventory 2023), Geological Survey of Finland, Digiroad (Finnish Transport Infrastructure Agency), all CC BY 4.0. '
    + 'Trees, plants, rocks, props and materials are the game\'s own, from your copy of it.',
  support: { name: 'acr.lari.dev', url: 'https://acr.lari.dev/' },
  page: 'https://acr.lari.dev/',
  package: {
    version: '2026.12.11', acrBuild: '26756580',
    zip: { name: 'Laukaa_2026.12.11.zip', size: 504931998, sha256: '21472b52baeac78a6a77d8e7536d3b6e998a466b6e54cb6601d3b090f1141fb7',
      url: 'https://acr.lari.dev/Laukaa_2026.12.11.zip', page: 'https://acr.lari.dev/' },
    files: [
        { name: 'zzz_rsg_laukaa01_P.pak', size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
        { name: 'zzz_rsg_laukaa01_P.ucas', size: 1569341716, sha256: '053c9d56088ecd5b07235df8e0d477f26410536bc19904ca662c42b74a066c0f' },
        { name: 'zzz_rsg_laukaa01_P.utoc', size: 651219, sha256: '71ed5a4a839dcceab843944185ceb57d9325c4e7318ff180a38d8f18c6d19c1b' },
    ],
    tools: STAGE_EXPORTER.base.download,
  },
};

// SKNN's RP24 Szuter (24 Dec 2026, the user: "SKNN made it. Maker is ok to download from this link. Google drive is
// official"): ACR Extra Stages' built containers and its own stage list in a .zip on Google Drive. Drive asks before a
// file this big ("can't scan it for viruses"), so INSTALL opens the page and the app finds the zip in the downloads by its
// size and SHA-256 (as overtake.gg's). Its files start zz_acrxs_ as London's: the app before 0.2.29 took them for London's
// set (stageswitch.GROUPS: 'sknn' from 0.2.29), so it's offered from there. Its own list keeps it to Free Practice: the
// app's one stage list opens it to the Rally Weekend with three calendars of its place (stagelist.OPEN, from 0.2.29), so
// it is in events from that app on. Version 4 (25 Dec 2026, the maker's "v17"): the whole Olecko road moved onto its real
// line (up to 14 m) at its real width, so its route is read from that version's own files (migration 0111); nobody had a time
// on the one before.
// Version 5 (26 Dec 2026): the road's line is version 4's to the centimetre, but the stage has a new id (AcrXsOL01, was AcrXsLB00),
// a new name in the game (RALLY POLAND 24 Olecko, was RP24 Szuter RP24 Szuter: its route and the events still to come, migration
// 0113) and new file names, which the apps before 0.2.33 take for Sando's (client stageswitch.GROUPS): offered from there.
// `roadSince`: an older copy hasn't the stage of that id, so DRIVE asks for the UPDATE first.
const SKNN_APP = '0.2.33';
const SKNN_PAGE = 'https://drive.google.com/file/d/1CrQsxXJjlZQAawbiuRfkLxWhcWhSPBHX/view';
const SKNN_PAK = '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd';
const SKNN_SZUTER = {
  id: 'sknn-rp24-szuter',
  kind: 'track',
  minApp: SKNN_APP,
  eventsApp: SKNN_APP,
  name: 'Rally Poland 24: Olecko',             // (until version 5: RP24 Szuter (Olecko), whose item id it keeps)
  subtitle: 'SKNN · 18.7 km · gravel · Poland',
  description: 'Masuria gravel: a forest cutting, crests and chicanes, a village on tarmac and cobbles, a lake, a level '
    + 'crossing, a wind farm and the Rosochackie jump, then the full Olecko stage of Rally Poland 2024 (SS4 and SS7), made '
    + 'from survey data. INSTALL opens its Google Drive page: download it there (2.4 GB, about 4.4 GB in the game), and '
    + 'the app finds it in your downloads and puts it in your game.',
  author: 'SKNN',
  location: 'RALLY POLAND 24',
  surface: 'Gravel',
  stages: [{ stageId: 'AcrXsOL01FullForward', name: 'Olecko' }],
  photo: 'community',                          // (until a picture of its own)
  group: 'sknn',
  tool: 'ACR Daily',
  terms: 'Shared by SKNN: downloaded only from its Google Drive page, never hosted here. ' + UNOFFICIAL,
  credits: 'By SKNN, downloaded from their Google Drive. Built with ACR Extra Stages (cherrymcgerry). The host level, '
    + 'trees and props are the game\'s own, from your copy of it.',
  support: { name: 'Google Drive', url: SKNN_PAGE },
  page: SKNN_PAGE,
  package: {
    version: '5', acrBuild: '26756580', roadSince: '5',     // (DRIVE asks for the UPDATE first on an older one: client community.old_road)
    zip: { name: 'RallyPoland_Olecko-v5.zip', size: 2359556147, sha256: 'dea93dc0384ad1a530a0bbbbabc0a65073d98ed2f933248e5e066b29d6f303e1', page: SKNN_PAGE },
    files: [
      { name: 'RallyPoland_Olecko_P.pak', size: 347, sha256: SKNN_PAK },
      { name: 'RallyPoland_Olecko_P.ucas', size: 4405280615, sha256: '6c68f89968a53d78bfa8e6a3ec12160c7c5c1154095a6135d96e3c9d05ec82e4' },
      { name: 'RallyPoland_Olecko_P.utoc', size: 1097921, sha256: '0ce088a15928e312f5be8bb19b4747d57bff2e2746e7b63ad4db214eaa476425' },
      { name: 'RallyPoland_Olecko_Menu_P.pak', size: 347, sha256: SKNN_PAK },
      { name: 'RallyPoland_Olecko_Menu_P.ucas', size: 1885638, sha256: '0badfde90486643ccf7885dc6b04b6e20543ea6afdd881c8392d1d8c3d9b2afb' },
      { name: 'RallyPoland_Olecko_Menu_P.utoc', size: 1890, sha256: '3424722d9d9b144a7ba98de3732cf63be934c60d8bbb4f55b39ffc80504257ea' },
      { name: 'RallyPoland_Olecko_Pilot_P.pak', size: 347, sha256: SKNN_PAK },
      { name: 'RallyPoland_Olecko_Pilot_P.ucas', size: 20360, sha256: '5cb1533e3f6714184723784ed5f6c58ce4f9c6e7ec22221af20e78736e358572' },
      { name: 'RallyPoland_Olecko_Pilot_P.utoc', size: 488, sha256: '88f2e1f3e85b9d9a2a6957fd062c7b73b50e85c009294b600d9040267fc449b1' },
    ],
    // (versions 3 and 4, put in by hand: the maker asks to take them out; the app's own copy goes with the UPDATE)
    replaces: {
      items: [],
      files: ['s_acrxslb00_rp24v10', 's_acrxslb00_rp24v17', 's_acrxslb00_pilot', 'registry_acrxslb00']
        .flatMap((n) => ['pak', 'ucas', 'utoc'].map((x) => `zz_acrxs_${n}_P.${x}`)),
    },
  },
};

// Albert Palahí's Christmas gift (24 Dec 2026, the user: "Add these 2 to community tracks. From Albert Palahi"): the full Tossa de Mar and
// the first beta of Semetín, free on a public post of his Patreon (its files download without an account). Tossa is in ACR Launcher's library
// too, the same file: since 28 Dec 2026 it is that one's, in the pool with the rest of the library (migration 0120, src/poolmods.js), and
// Semetín alone is here, until SEMETIN_FROM. The zip has the stage's one container, which carries its own copy of the stage list; the small menu containers
// beside it (tramosmenu_41_P, one for each combination of his stages, all of one name) are his installer's: the app's own one stage
// list does that work (client stagelist.OPEN 'albert'), with a Rally Weekend, so they are left out.
const ALBERT_APP = '0.2.29';                   // (the first app that knows the set: stageswitch.GROUPS, stagelist.OPEN)
const albertPost = (h) => `https://www.patreon.com/posts/${h}`;
const albert = (it, version, post, zip, stem, folder, files, replaces) => ({
  kind: 'track',
  minApp: ALBERT_APP,
  eventsApp: ALBERT_APP,
  author: 'Albert Palahí',
  surface: 'Tarmac',
  group: 'albert',
  tool: 'ACR Daily',
  terms: 'Free from Albert Palahí, downloaded from his own Patreon, never hosted here. ' + UNOFFICIAL,
  support: { name: 'Patreon', url: 'https://www.patreon.com/cw/AlbertPalahi' },
  page: albertPost(post),
  package: {
    version, acrBuild: '26756580',
    zip: { ...zip, page: albertPost(post) },
    files: files.map(([x, size, sha256]) => ({ name: `${stem}.${x}`, from: `${folder}/paks/${stem}.${x}`, size, sha256 })),
    ...(replaces ? { replaces } : {}),
    // (Sando's tools, unless on the PC already: the app makes its one stage list with them)
    tools: STAGE_EXPORTER.base.download,
  },
  ...it,
});
/** Semetín is ACR Launcher's from this moment (the user, 30 Dec 2026: "Semetin from acr launcher has priority. So, we should remove our
 *  semetin and put theirs"): our own v0.8.1 r3 goes (`off`), and its library's Barum Rally Zlín (v0.9, in the pool: migration 0122) is the one.
 *  Not before: its road is another than r3's (its two lines read from the files: Tam starts 213 m further on, both ways go round behind
 *  the bus stop at km 6.5), and the last open event on r3 closes an hour earlier. The routes change with it (src/routesnext.js, migration
 *  0117: v0.8.1 r4's, whose road v0.8.9 and v0.9 have to the centimetre), and whoever makes an event that is open then is told (`changes`).
 *  `roadSince`: until then DRIVE asks for ours of someone who has the launcher's, or Albert Palahí's own installer's (the new road on r3's
 *  route: "the clock started 211 m away from the stage start", issue #194). docs/touquet-switch.md */
export const SEMETIN_FROM = Date.UTC(2027, 0, 7, 7);
const semetin = (version, name, post, m, size, sha256, files) => { const it = albert({
  id: 'palahi-semetin',
  name: 'Semetín',
  subtitle: "Albert Palahí · 11.8 km, both ways · tarmac · Czechia · beta",
  description: "A classic of the Barum Czech Rally Zlín, from a LiDAR scan: fast, very narrow tarmac through woods and villages by Vsetín, with crowds, log piles and pace notes. A first beta. In the game it is under Barum Czech Rally Zlín, in Free Practice and Rally Weekend. INSTALL downloads it from his Patreon (0.9 GB).",
  location: 'Barum Czech Rally Zlín',
  stages: [{ stageId: 'SemetinFull', name: 'Semetín' }, { stageId: 'SemetinBack', name: 'Semetín (zpět)' }],
  photo: 'community',                          // (until a picture of its own)
  credits: 'By Albert Palahí (patreon.com/cw/AlbertPalahi), downloaded from his Patreon. LiDAR and orthophoto: ČÚZK, 2026 '
    + '(CC BY 4.0); buildings and side roads (c) OpenStreetMap contributors. Pace notes: Xavi; road signs: Danilo.',
}, version, post, { name: `${name}.zip`, size, sha256, url: `https://www.patreon.com/file?h=${post}&m=${m}` },
'semetin_30_P', name, files); it.package.roadSince = version; return it; };
const SEMETIN_PAK = ['pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'];
const SEMETIN_R3 = semetin('0.8.1-r3', 'ACR_Semetin_Installer_v0.8.1_r3', 179189650, 810433737, 877986075,
  'f8d8de49161b12d0bcfe4e9e5833a4203aa3560b62ead5630345827e1cb0c3fb', [SEMETIN_PAK,
  ['ucas', 812777824, '378534a7a10558eab325a56309839d9314f8a18b941b9f434990064064466f32'],
  ['utoc', 510841, '6b7a4f03fea395735322e22ca6e1cf13443b293106cd8ef98148e1f64aee6200'],
]);
const PALAHI_SEMETIN = { ...SEMETIN_R3, get changes() { return SEMETIN_FROM; }, get off() { return Date.now() >= SEMETIN_FROM; } };

// Contour gravel stages by generaljudas. Each ZIP has its own menu under Contour Stages.
// Keep withdrawn stages known for previous runs, but out of Downloads and new events.
const CONTOUR_APP = '0.2.31';                  // (the first app that knows the set: stageswitch.GROUPS, stagelist.OPEN)
const CONTOUR_PAGE = 'https://generaljudas.github.io/contour-track-painter/';
const CONTOUR_RELEASE = 'https://github.com/generaljudas/contour-track-painter/releases/download/';
const CONTOUR_PAK = '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd';
const contour = (it, menu, credits, zip, folder, containers, version = 'R2', tag = 'christmas-rally-r2') => ({
  kind: 'track',
  minApp: CONTOUR_APP,
  eventsApp: CONTOUR_APP,
  author: 'generaljudas',
  location: 'Contour Stages',
  surface: 'Gravel',
  stages: [{ stageId: `${it.level}FullForward`, name: menu }],
  photo: it.id,
  image: `https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/photos/${it.id}.jpg`,
  group: 'contour',
  tool: 'ACR Daily',
  terms: 'By generaljudas, downloaded from their GitHub, never hosted here. Its maker asks: offline only, and take the '
    + 'stages out before online play, official events or leaderboard attempts in the game. ' + UNOFFICIAL,
  credits: 'By generaljudas, made with Contour (generaljudas.github.io/contour-track-painter), downloaded from their GitHub. '
    + credits + 'Dunes: USGS 3DEP. The host level, trees and props are the game\'s own, from your copy of it.',
  support: { name: 'Contour', url: CONTOUR_PAGE },
  page: CONTOUR_PAGE,
  package: {
    version, acrBuild: '26756580',
    zip: { ...zip, url: CONTOUR_RELEASE + tag + '/' + zip.name, page: CONTOUR_PAGE },
    files: containers.flatMap(([stem, ucas, ucasSha, utoc, utocSha]) => [['pak', 347, CONTOUR_PAK], ['ucas', ucas, ucasSha], ['utoc', utoc, utocSha]]
      .map(([x, size, sha256]) => ({ name: `${stem}.${x}`, from: `${folder}/${stem}.${x}`, size, sha256 }))),
    // (Sando's tools, unless on the PC already: the app makes its one stage list with them)
    tools: STAGE_EXPORTER.base.download,
  },
  ...(({ level, ...rest }) => rest)(it),
});
const OSM_ROADS = 'Road guide (c) OpenStreetMap contributors (ODbL). ';
const WALES_LIDAR = 'Terrain: Welsh Government LiDAR via DataMapWales, public sector information under the Open Government Licence v3.0. ';
const CONTOUR_ITEMS = [
  contour({
    id: 'contour-el-habal', level: 'ContourLidar83d59aac2cc7',
    name: 'El Habal – La Noria',
    subtitle: 'generaljudas · 6.2 km · gravel · desert',
    description: 'A desert climb, 170 m up between scrub and dunes. After the last right, 160 m flat out to the finish, then room to slow down. In the game it is under Contour Stages. 1.6 GB to download, 2.9 GB in the game.',
  }, 'El Habal – La Noria', OSM_ROADS + WALES_LIDAR, { name: 'El-Habal-Forward-R2.zip', size: 1550589950,
    sha256: 'bcedd07d57c5d5a2161c417d9e9a40c1a67c684dd929b542ebe162715484021c' }, 'Contour El Habal', [
    ['pakchunk99-ContourLidarWorld83d59aac2cc75e2b529d_9_P', 297077552, '007d4a8719682a2b0f995026a83b1415dd78f91797e245f064f0c061700d478a',
      71936, '06decd978253d5b5932aae71a8ac0d2207d7358bf0e84e624f141a010f13308e'],
    ['pakchunk99-ContourPaintLidar83d59aac2cc7_97_P', 2616594768, '2e62fee6a8b52940c1000d3588d0b257eee49152a13483989959cde6c33deadb',
      2335684, 'c054384f71e9858767a9aaed1499a85bbcd8ba18ea293dc7a7c75dcf81027fa2'],
    ['pakchunk99-ContourMenuLidar83d59aac2cc7_1_P', 70272, '6be37f3b3843e1cef61034f6e347d759ffe4b49b413f9be07606ecad2b9cd68f',
      1080, '6d8f499e0194a2f0a4e30f4b209a019931622fbf972439a77a1e475d47dcc816'],
  ]),
  contour({
    id: 'contour-panuco', level: 'ContourLidar50fc9107d53d',
    name: 'Pánuco – Copala',
    subtitle: 'generaljudas · 13.4 km · gravel · desert',
    description: 'A long desert road of banked turns that ends 151 m lower than it starts, and one last hairpin. In the game it is under Contour Stages. 1.7 GB to download, 3.3 GB in the game.',
  }, 'Pánuco – Copala', OSM_ROADS + WALES_LIDAR, { name: 'Panuco-Forward-R2.zip', size: 1684962200,
    sha256: 'fda0ca96a19e8d069c82a432879aafb232975f96000abcfd2ae45fb0ef838194' }, 'Contour Panuco Forward', [
    ['pakchunk99-ContourLidarWorld50fc9107d53dde94e7bd_9_P', 320369712, '9e9293b715f15487e56f6a1cd1216d30786768de7f6be53aefab8201abeac950',
      76208, 'd5df2046cdf40b452a03e952e59a402c7b67f1ac2a21f3f31d76ed0c0826c09f'],
    ['pakchunk99-ContourPaintLidar50fc9107d53d_99_P', 2930068192, 'da7c91fe7c0118ac0ca2bbeb62a6c549ad86273471281a8d4c69d0e0e23fa427',
      2466520, '74ebb4e69e5da2d382953488b37b53f34ab4f8ac6a7113713b249708b13277e1'],
    ['pakchunk99-ContourMenuLidar50fc9107d53d_1_P', 70256, 'b29a4c1511f03ccec741cb99dd48cf9be13c33b6c947e7af7d7173bb0772f7c1',
      1080, '700d9a22a11d94181b12cbc7d3109cfcc1fd52f5be1e8abeed26960bcec4ac23'],
  ]),
  contour({
    id: 'contour-kuri-bush', level: 'ContourLidar7d9337491888',
    off: true,  // Withdrawn at the author's request.
    name: 'Kuri Bush – Desert',
    subtitle: 'generaljudas · 15.1 km · gravel · desert',
    description: "Otago's Kuri Bush Road in New Zealand, turned into a desert: the longest of the Contour stages. In the game it is under Contour Stages, as Kuri Bush - Desert R1. 2.7 GB to download, 5 GB in the game.",
  }, 'Kuri Bush - Desert R1', OSM_ROADS + 'Terrain: LiDAR 1 m DEM, Toitū Te Whenua Land Information New Zealand (CC BY 4.0), changed. ',
  { name: 'Kuri-Bush-R2.zip', size: 2662178225, sha256: '5e7a338fbf2459ed798bbe6b27aff9c5aa591136cf90d61641cc13d4fc19243b', parts: [
    { name: 'Kuri-Bush-R2.zip.001', size: 1342177280, sha256: 'aad12b19230327e9b617ab13ee83abbfd553404a3993ebce8756ae38f4687b65' },
    { name: 'Kuri-Bush-R2.zip.002', size: 1320000945, sha256: '1b02701c8d682b46d383dddc5d4d8bf501c1c7fcc60be6df959e4d142a869a20' },
  ] }, 'Contour Kuri Bush', [
    ['pakchunk99-ContourLidarWorld7d933749188892a21444_9_P', 337982272, '00a5ee53b967de739f676344b2596208ccd5cff3afaec393af47a972ac6bc968',
      79424, '792f21cd03448f35555b495795adb51fa767541d39567206fa7767d2edfc0e11'],
    ['pakchunk99-ContourPaintLidar7d9337491888_86_P', 4567475616, 'd104cb712eef0a3531e0412626930623a1ea0671c88978607a642f0d1834ec3c',
      4269385, '9069ee5d6a10b8b99cf798eb5141ffaf90c0e575ef9f3e0d4f5412f403cc0000'],
    ['pakchunk99-ContourEventCard7d9337491888_1_P', 66355840, '8bbd5c823a8a48478f7975bb309e9c114cbc8df8121dbd0c5d45459935c24270',
      12610, 'b8626958807b96c545019fe5b5b76cbcdb4471129c8138703c367e4537b35432'],
    ['pakchunk99-ContourMenuLidar7d9337491888_1_P', 70208, '82f41de8a39c0701dced2571f738f2e347e6cbb04c35becc1444b4de409cf3e3',
      1080, '359847fd8278ef192a64ac47ccab899d70237489855ed36a0b4ac2857d22027c'],
  ]),
  contour({
    id: 'contour-free-draw-hairpin', level: 'ContourLidarebbcea16b100',
    name: 'Switchback School',
    subtitle: 'generaljudas · 1.3 km · gravel · desert · practice stage',
    description: 'Practise braking downhill through linked bends, then carry speed out of a banked 24 m hairpin. Find Switchback School under Contour Stages. 0.42 GB to download, 0.88 GB in the game.',
  }, 'Switchback School', '', { name: 'Switchback-School-R3.zip', size: 422266866,
    sha256: '037505bb345e3ab51668f7275ae96272bff293c411ebd160c0be1e9278486579' }, 'Contour Switchback School', [
    ['pakchunk99-ContourLidarWorldebbcea16b100cfcf57e4_9_P', 279270096, 'a5195f258a9c62c47d35e038144b27f350e5a3a038f6514cd19bc81e1e2462fb',
      68672, '328ccd31dd8a18319fffea551e3505c909a0f95a6056bd6341be59519bdc0b76'],
    ['pakchunk99-ContourPaintLidarebbcea16b100_97_P', 536501088, 'b2107f48e746a8e884076fc16b16de208afed97510529f5f50944e4d6c5dd533',
      382210, 'dbe97bf9539442f61de07f11cbdc43d643dba2a9713519b1286d0b267a500080'],
    ['pakchunk99-ContourEventCardebbcea16b100_1_P', 66355840, '6dd75668476c40a5effdb9acdd4a0bb3564e8834072cc0589085cff7c84e5b48',
      12610, '60f4703bc6816441eb73c9bd3e54fd2dc566d4bf59b0f14e2eee93fe887b3868'],
    ['pakchunk99-ContourMenuLidarebbcea16b100_1_P', 70192, '4c8d18964031ecdbd9ac2921f58c0bf2d813fa09385a55485d6dcb0ac6ce98d5',
      1080, '547f4bc5ad4c84d3febe1ea8feec9ac192995040bf11d3d0257caab5ce6914e7'],
  ], 'R3', 'switchback-school-r3'),
];

// PF track creator's Fafe (25 Dec 2026, the user: "also integrate this"), free as a Christmas present: an installer kit of the
// same kind as Hattori Rally's Lousã (it builds the stage on the player's PC from their own game: client community.build_kit),
// on MEGA, which downloads in the browser only: INSTALL opens the page and the app finds the zip. Called PEC de Fafe here, as
// the game's menu says, next to Balti Racing's Fafe. Never hosted here.
const PF_MEGA = 'https://mega.nz/file/ZXASVZaR#udQ2qkq9s3rLxdP3BGdeVl8G-lLrbSvzclAN-FFHUrI';
const PF_FAFE = {
  id: 'pf-fafe',
  kind: 'track',
  minApp: CONTOUR_APP,                         // (stageswitch.GROUPS, stagelist.OPEN, rallyweekend.OWN_PLACE: the same 0.2.31)
  eventsApp: CONTOUR_APP,
  name: 'PEC de Fafe',
  subtitle: 'PF track creator · 11.1 km · gravel · Portugal',
  description: "Rally de Portugal's Fafe as driven in 2026 (SS21 and SS23, the Wolf Power Stage), made from Portugal's lidar terrain. INSTALL opens its MEGA page: download it there, and the app builds the stage on your PC in 5 to 15 minutes. About 20 GB free on the game's drive while it builds, 1 GB after.",
  author: 'PF track creator',
  location: 'Portugal',
  surface: 'Gravel',
  stages: [{ stageId: 'AcrXsPtFafeFullForward', name: 'Fafe' }],
  photo: 'pf-fafe',
  image: 'https://raw.githubusercontent.com/khanhonthetrack/acr-daily/main/client/acr_daily/photos/pf-fafe.jpg',
  group: 'pftrack',
  tool: 'ACR Daily',
  terms: 'By PF track creator, downloaded from their MEGA, never hosted here. Share the download, never the stage files it builds '
    + 'in your game. ' + UNOFFICIAL,
  credits: 'By PF track creator (ko-fi.com/pftrackcreator, YouTube @PF_track_creator), downloaded from their MEGA. Built with ACR '
    + 'Extra Stages (cherrymcgerry), CUE4Parse (FabianFG) and retoc (Truman Kilen and Archengius). Terrain: Direção-Geral do '
    + 'Território, Portugal (CC BY 4.0); route after rally-maps.com. The host level, trees, rocks, road and ground are the game\'s '
    + 'own, from your copy of it.',
  support: { name: 'Ko-fi', url: 'https://ko-fi.com/pftrackcreator' },
  page: PF_MEGA,
  package: {
    version: '1',
    zip: { name: 'Fafe - Assetto Corsa Rally.zip', size: 335268658, sha256: 'c0ce18937ae7943eb12b1d616ad88cf20cc9f22967f88c689cdd6ffab8c74e21',
      page: PF_MEGA },
    kit: { format: 1, script: 'Fafe-installer/install.ps1', dist: 'kit/work/acr/additive/dist',
      registry: { from: 'kit/work/acr/additive/mod-registry', name: 'zz_acrxs_fafe_registry_P', tool: 'kit/work/bin/bin/retoc.exe' } },
    files: ['zz_acrxs_fafe_registry_P', 'zz_acrxs_s_acrxsptfafe_P'].flatMap((stem) => ['pak', 'ucas', 'utoc'].map((x) => ({ name: `${stem}.${x}` }))),
    // (Sando's tools, unless on the PC already: the app makes its one stage list with them)
    tools: STAGE_EXPORTER.base.download,
  },
};

// vbrdjgreg's Macinaggio - Centuri (25 Dec 2026, the user: "Put credits and link to overtake page"), the Ronde de la Giraglia's stage in
// Cap Corse, made with ACR Map Generator from IGN's open lidar. Its maker asked for it in our list, with their name, the tool's
// (its terms ask for it on every stage) and their overtake.gg page, and gave this Google Drive link so it installs by itself; if
// Drive no longer gives it (its daily limit), INSTALL opens the overtake.gg page. A stage list of its own in ACR Map Generator's
// name for one, and a container of menu tables: one set from 0.2.31 (stageswitch.GROUPS 'acrmg'). Never hosted here.
const GIRAGLIA_PAGE = 'https://www.overtake.gg/threads/giraglia-2006-macinaggio-centuri-corsica.303728/';
const GIRAGLIA = {
  id: 'vbrdjgreg-giraglia',
  kind: 'track',
  minApp: CONTOUR_APP,
  eventsApp: CONTOUR_APP,
  name: 'Macinaggio - Centuri',
  subtitle: 'vbrdjgreg · 13.4 km · tarmac · Corsica',
  description: "The 2006 Ronde de la Giraglia's stage across Cap Corse, made from France's lidar terrain: tarmac over the "
    + 'hills between stone walls, with real landmarks and some 400 spectators. In the game it is under Giraglia 2006. 0.4 GB to '
    + 'download, 1 GB in the game.',
  author: 'vbrdjgreg',
  location: 'Giraglia 2006',
  surface: 'Tarmac',
  stages: [{ stageId: 'AcrMgGiragliaSS1FullForward', name: 'Macinaggio - Centuri' }],
  photo: 'vbrdjgreg-giraglia',
  image: `${PHOTOS_URL}/vbrdjgreg-giraglia.jpg`,
  group: 'acrmg',
  tool: 'ACR Daily',
  terms: 'By vbrdjgreg, downloaded from their own link, never hosted here. Free to share, not for sale. An unofficial tribute, not '
    + 'affiliated with the rally, its organisers, the clubs or the brands shown. ' + UNOFFICIAL,
  credits: 'By vbrdjgreg (overtake.gg). Made with ACR Map Generator (github.com/icq4ever/ACRMapGenerator). Stage design: CC BY-SA 4.0. '
    + 'Terrain, trees and ground: © IGN – LiDAR HD, BD ORTHO, BD TOPO, BD CARTO, BD Forêt; ASP/IGN – RPG; Ministère de '
    + 'l\'Agriculture/IGN – BCAE 2 (Etalab 2.0). Route: © OpenStreetMap contributors (ODbL).',
  support: { name: 'overtake.gg', url: GIRAGLIA_PAGE },
  page: GIRAGLIA_PAGE,
  package: {
    version: '1.0', acrBuild: '26756580',
    zip: { name: 'Giraglia 2006 - Macinaggio Centuri v1.0.zip', size: 383704799,
      sha256: '486d375fa9b25e5ae5f0fcf9e02161525c6220fb020c7c7702a06d36951e5987',
      url: 'https://drive.usercontent.google.com/download?id=1lgArxC07-rHzIf5HpZIs0OKahj18oFl7&export=download&confirm=t', page: GIRAGLIA_PAGE },
    files: [
      ['pakchunk99-GiragliaMenu_P', 29592512, 'ca511b8a6d9d14e70f69f3fd028bb0e863b4c897fc545d647ebeda031b9b3b05',
        6582, '717be8eedc5340e33bb60885691d1fb22aeffe36adac9dd8be38216742dce00d'],
      ['pakchunk99-PublicCorse_P', 192378240, '941dd9c7fe3af9119da8e0b33c36c2c09c97043bc9c3be14f59e0c2783949235',
        80972, '25f359d2f8293e9306f5a556db13846ef93c7cdc030e0019b0180a711aaadc94'],
      ['zz_acrmg_registry_2_P', 1883159, '99a294cae50ed44edb781f9dbc3b2abb5aa13f45749ee5c9047df4a5ee8ca1ef',
        1739, '9b0ed30d23016ca1ff02692feb458979687079cb43ddbadec644c4d57578827d'],
      ['zz_acrmg_s_acrmggiragliass1_P', 734713949, '4c4a1ad5b3785c3c8f7d48515907f0961de81be71961a0389e48640ec6f8c838',
        156399, '08a9204b1523ea330aed76b2f65dac40f83c981ddf0f895aebef8a689fc1540b'],
    ].flatMap(([stem, ucas, ucasSha, utoc, utocSha]) => [['pak', 347, CONTOUR_PAK], ['ucas', ucas, ucasSha], ['utoc', utoc, utocSha]]
      .map(([x, size, sha256]) => ({ name: `${stem}.${x}`, from: `Giraglia 2006 - Macinaggio Centuri/COPY INTO ~mods/${stem}.${x}`, size, sha256 }))),
    // (Sando's tools, unless on the PC already: the app makes its one stage list with them)
    tools: STAGE_EXPORTER.base.download,
  },
};

// Krzysztof Dej's Dobka - Partecznik (29 Dec 2026, the user: "Add this to the community track mods"; its maker sent it for that), tarmac in
// Poland, made in Blender and built with ACR Extra Stages, from its maker's own Google Drive, never hosted here. Its stage list has the name
// ACR DAILY London's has, so it goes in under one of its own (`renamed`); the app's one stage list opens it to the Rally Weekend.
// Build 57: 56 carried the game's own PM_SurfaceCobblestones and PM_SurfaceSpecial, so the game's stages had another road with it in the game
// (never offered). 57 replaces none of the game's packages but the stage lists' tables, seen in its containers' tables of contents: look there
// again before a newer build goes in. Its route: tools/gamefiles/community_routes.py --gates, migration 0121.
const DOBKA_PAGE = 'https://drive.google.com/file/d/1tcJlQVhqItZQjp8AMi-4V4lVNYKUNT-B/view';
const DOBKA_DIR = 'Dobka-Partecznik_ACR_build57/pliki/paki';
const DOBKA_APP = '0.2.37';                    // (the first app that knows the set: stageswitch.GROUPS, stagelist.OPEN)
const DOBKA = {
  id: 'dej-dobka-partecznik',
  kind: 'track',
  minApp: DOBKA_APP,
  eventsApp: DOBKA_APP,
  name: 'Dobka - Partecznik',
  subtitle: 'Krzysztof Dej · 5.7 km · tarmac and gravel · Poland',
  description: 'A narrow road from Dobka to Partecznik in Poland: about two thirds asphalt and concrete, the rest gravel, with pace '
    + 'notes. In the game it is under Polska. '
    + '0.9 GB to download, 2.6 GB in the game.',
  author: 'Krzysztof Dej',
  location: 'Polska',
  surface: 'Tarmac',                           // (most of it, by its pace notes' own calls: gravel off the start and in two stretches more)
  stages: [{ stageId: 'AcrXsPlDobkaTestFullForward', name: 'Dobka - Partecznik' }],
  photo: 'community',                          // (until a picture of its own)
  group: 'dobka',
  tool: 'ACR Daily',
  terms: 'By Krzysztof Dej, downloaded from their own Google Drive, never hosted here. ' + UNOFFICIAL,
  credits: 'By Krzysztof Dej (Tea3k), downloaded from their Google Drive. Built with ACR Extra Stages (cherrymcgerry). The host level is the '
    + 'game\'s own.',
  support: { name: 'Google Drive', url: DOBKA_PAGE },
  page: DOBKA_PAGE,
  package: {
    version: '57', acrBuild: '26756580',
    zip: { name: 'Dobka-Partecznik_ACR_build57.zip', size: 913032618, sha256: '55097fcf6a91703556cabf36fce20fcc7446f064795245aba7bda38672a21cae',
      url: 'https://drive.usercontent.google.com/download?id=1tcJlQVhqItZQjp8AMi-4V4lVNYKUNT-B&export=download&confirm=t', page: DOBKA_PAGE },
    files: [
      { name: 'zz_acrxs_dobka_registry_P.pak', from: `${DOBKA_DIR}/zz_acrxs_registry_P.pak`, size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
      { name: 'zz_acrxs_dobka_registry_P.ucas', from: `${DOBKA_DIR}/zz_acrxs_registry_P.ucas`, size: 686665, sha256: '283dc321915a2b1fb27f77241b2debec352123c53e91e835060a2c811ad3449b' },
      { name: 'zz_acrxs_dobka_registry_P.utoc', from: `${DOBKA_DIR}/zz_acrxs_registry_P.utoc`, size: 1447, sha256: '13faf4e4267ce51308a92e8abc1911ae50648b599844e2011b70e7d18425f715', renamed: true },
      { name: 'zz_acrxs_rosliny_10_P.pak', from: `${DOBKA_DIR}/zz_acrxs_rosliny_10_P.pak`, size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
      { name: 'zz_acrxs_rosliny_10_P.ucas', from: `${DOBKA_DIR}/zz_acrxs_rosliny_10_P.ucas`, size: 824283594, sha256: '183dad78992706c48b4a11ad2ca28153feeb66811d982e0339c8f1d06e2b8a68' },
      { name: 'zz_acrxs_rosliny_10_P.utoc', from: `${DOBKA_DIR}/zz_acrxs_rosliny_10_P.utoc`, size: 151737, sha256: 'a191be7ddb02c31a0acf570fca43308d6771ece3d9f07bfe2f0842841196f398' },
      { name: 'zz_acrxs_s_acrxspldobkatest_P.pak', from: `${DOBKA_DIR}/zz_acrxs_s_acrxspldobkatest_P.pak`, size: 347, sha256: '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd' },
      { name: 'zz_acrxs_s_acrxspldobkatest_P.ucas', from: `${DOBKA_DIR}/zz_acrxs_s_acrxspldobkatest_P.ucas`, size: 1804708666, sha256: '14df712d49ee121315979baafd9efbd46a0abe631130dc6175ddaf4a9298b0f1' },
      { name: 'zz_acrxs_s_acrxspldobkatest_P.utoc', from: `${DOBKA_DIR}/zz_acrxs_s_acrxspldobkatest_P.utoc`, size: 372634, sha256: 'f7bb6c4c25a45822337a4840582f0e5e462bf44c6a8563517f12f6669e022c3a' },
    ],
    // (Sando's tools, unless on the PC already: the app makes its one stage list with them)
    tools: STAGE_EXPORTER.base.download,
  },
};

// Marcin Steblej's stages in Poland (22 Dec 2026, the user: "add them to the installer ... with pictures and credit"), shared
// as .tcacr files (TreCorsa's, a zip with the stage in the open acrxs/stage-ir format) in a .rar on MEGA. MEGA downloads in
// the browser only: INSTALL opens the page, the app finds the .rar, and makes the stage on the player's PC from it and their
// own game (`package.tcacr`: the id it gets, client tcstage.py; its names in the game: tcstage.CATALOGUE). Never hosted here.
// In events under Poland (leagues.js COMMUNITY_EVENT_GROUPS): their Rally Weekend calendars are made with them.
const STEBLEJ_CREDITS = 'By Marcin Steblej (AssettoCorsa RallyPoland), downloaded from their MEGA. Made with TreCorsa. Built on '
  + 'your PC with ACR Extra Stages\' builder (cherrymcgerry), CUE4Parse (FabianFG) and retoc (Truman Kilen and Archengius). '
  + 'The host level, the plants and the crowds are the game\'s own, from your copy of it.';
const steblej = (id, name, km, surface, about, tcacr, file, mega, app = MAPS22_APP) => ({
  id: `acrp-${id}`,
  kind: 'track',
  minApp: app,                                 // (the first app that builds it)
  name,
  subtitle: `Marcin Steblej · ${km} km · ${surface.toLowerCase()} · Poland`,
  description: `${about} INSTALL opens its MEGA page: download it there, and the app builds the stage on your PC in 5 to 10 `
    + 'minutes. 16 GB of memory recommended.',
  author: 'Marcin Steblej',
  location: 'Poland',                          // (each a place of its own in the game's menu, called as the stage)
  surface,
  stages: [{ stageId: `${tcacr}FullForward`, name }],
  photo: `acrp-${id}`,                         // (shot in the game: as Neyte's)
  image: `${PHOTOS_URL}/acrp-${id}.jpg`,
  group: 'tcacr',
  tool: 'ACR Daily',
  terms: 'Shared for free by Marcin Steblej. Downloaded only from their MEGA, never hosted here. ' + UNOFFICIAL,
  credits: STEBLEJ_CREDITS,
  support: { name: 'MEGA', url: `https://mega.nz/file/${mega}` },
  page: `https://mega.nz/file/${mega}`,
  package: { version: '1', acrBuild: '26756580', tcacr, zip: { ...file, page: `https://mega.nz/file/${mega}` }, files: [] },
});
const STEBLEJ_ITEMS = [
  steblej('goworow', 'Goworów', '14.5', 'Tarmac', 'Tarmac between fields and rows of poplars at Goworów, with a jump, crowds '
    + 'and pace notes.', 'AcrXsVt99xc1ec94ad', { name: 'acrp_goworow_acr_asfalt_jump.rar', size: 786173547,
    sha256: '6551b69986757653df0b3ddc999e5e05ec4767b18e10c86f71a3a97f6b93217f' }, 'eWJFDYwI#kmYHmA6vlVfhnWMUeGrE8Xg2aEcZV7Mc1o56pn7cRPM'),
  steblej('spalona', 'Spalona', '26.5', 'Gravel', 'Gravel through villages and forest at Spalona, by Nowa Bystrzyca, with '
    + 'crowds and pace notes.', 'AcrXsVp53xa7835a88', { name: 'acrp_spalona_acr_grawel (4).rar', size: 1106698179,
    sha256: 'd7e79ca35e592bd51d310c3952ce384668576a626a0fad8e911098fc0c9232a7' }, 'jCZUSJzB#cCuduT3xBXamWZSdBbZuTwpaF1fQfA_KiUGJZXMnqgc'),
  steblej('spalona-1983', 'Spalona 1983', '26.5', 'Tarmac', 'The 1983 version of Spalona, on tarmac: the same road, with crowds '
    + 'and pace notes.', 'AcrXsYf39x7e508d3a', { name: 'acrp_spalona_acr_tarmac (3).rar', size: 1072070740,
    sha256: '94f9cf501af6cf02a5e8101c00ae321bc3c8e6f4c57bf02723ea0e71848f4d90' }, 'TK5lwb7Q#bDdpE74zMjHXTT0ihf1vZ5OwFN0XA3xpMv3_k0ePTMc'),
  steblej('goworow-gravel', 'Goworów Gravel', '14.5', 'Gravel', 'The road of Goworów on gravel, between fields and rows of trees, with '
    + 'pace notes.', 'AcrXsLf27xd53532de', { name: 'acrp_goworow_acr_grawel (5).tcacr', size: 2120312401,
    sha256: '0f77a221ff94e7d0d91ed2df1a6a93e18613a2ceb5926c447bf2b112a2bc1da1' }, 'Ha4w3QiY#oafAWpArptKqglilvwuiZXzKc7lr3EkrCV3k6v60Vmk', TCACR_FILE_APP),
  // (a .rar as the first three; 0.2.27 is the first app that knows its name and its tyres)
  steblej('goworow-snow', 'Goworów Snow', '14.4', 'Snow', 'The road of Goworów in winter: snow on the road, snow banks beside it, and '
    + 'pace notes.', 'AcrXsSx31x31acf99c', { name: 'acrp_goworow_acr_snow_t (1).rar', size: 788818998,
    sha256: '53cbadddfa8a9ded14e71ce660bb486cc09d9f064b7688c51e466e154a1b3bdc' }, 'yOoDGZ4K#l-y711PPtAKV50FcDKVta5oUiI3KLTOW9XTtpxDAgwI', TCACR_FILE_APP),
  // (23 Dec 2026, the user: "the same as others from poland made by Marci"; a .rar as Goworów Snow's. Its name and country in
  // the game's menu from the app after 0.2.28, tcstage.CATALOGUE: before, the file's own, "ACRP Jaszkowa REV ACR". Not in
  // events until its route is in: routes come from the built stage or a driven run)
  steblej('jaszkowa', 'Jaszkowa Reverse', '15.3', 'Tarmac', 'Tarmac at Jaszkowa, driven the other way: fields, wooden houses and '
    + 'crowds by the road, with pace notes.', 'AcrXsZr31xef05c233', { name: 'acrp_jaszkowa_rev_acr (1).rar', size: 856318691,
    sha256: '364b07cc06c32f98819ab75fd44c71b57759827a34520f2537100cafc0f82d89' }, 'uaohVQwJ#4jydgrGb1sed2VfthU6tHqUMxV_xHrCJRPt3dnVDHp0'),
  // (28 Dec 2026, the user: "Add"; sent in on /mods first. A .rar; its name in the game's menu the file's own until 0.2.34, "ACRP
  // Rajd Dolnośląski Czarna Góra". Its picture: its maker's own)
  steblej('czarna-gora', 'Czarna Góra', '16.8', 'Tarmac', 'Tarmac through the mountains at Czarna Góra, a stage of Rajd Dolnośląski '
    + '2019, made from LiDAR data, with pace notes.', 'AcrXsRx73xf4b9dfaa', { name: 'ACRP Czarna Góra.rar', size: 924217440,
    sha256: '28fa14c004efa38d9726fc2b14ebd3951c8f1bf398a44bee61f706885a1c6428' }, 'mH5EFRzD#vaEVwPcSf7y13HEEyLAd0849kubu-R_HyC2PV__wALQ'),
];

// X7R1's Ford Puma Rally1 (patreon.com/X7R1; the user, 23 Dec 2026: "Integrate to the launcher"): plain game packages,
// no installer, so the app installs it itself as it does a stage: from his own Patreon post, each file checked, never
// hosted here. Two cars in the game (tarmac, gravel). It carries its own copy of the game's car lists, as JJ SimLab's Evo
// does: with both in the game only one showed, so the app makes one list for them (carlist.py), from 0.2.28.
// V3 (27 Dec 2026): one download. v1 had two, with and without a moving helmet camera, their files of the same names; V3 has
// the game's usual cockpit view and takes the place of both (`replaces`: whoever has the helmet one sees UPDATE).
const X7R1_POST = 'https://www.patreon.com/X7R1/posts/assetto-corsa-v3-179370235';
const X7R1_PUMA = {
  id: 'x7r1-puma-rally1-nocam',                    // (v1's without the helmet camera: its drivers and stars stay with it)
  kind: 'car',
  // (its cars in the game: events have them from the pool, src/poolmods.js, and DRIVE installs this for them; the user, 27 Dec 2026: "pick puma")
  carIds: ['X7R1Puma2024', 'X7R1PumaGravel2024'],
  minApp: '0.2.28',
  name: 'Ford Puma Rally1 2024',
  subtitle: "X7R1 · Rally1 2024 · tarmac and gravel",
  description: "The Ford Puma Rally1 as two cars, one set up for tarmac and one for gravel: 500 hp, four-wheel drive, a working dash and 32 liveries. The cockpit view is the game's usual, steady one. INSTALL downloads it from X7R1's Patreon and puts both in your game, beside the other cars. For practice, and for events whose organizer picks them. Dailies, RANKED and CAREER use the game's own cars.",
  photo: 'x7r1-puma-rally1',
  image: `${PHOTOS_URL}/x7r1-puma-rally1.jpg`,
  author: 'X7R1',
  tool: 'ACR Daily',
  terms: 'Downloaded only from X7R1\'s Patreon, never hosted here. An independent mod for offline practice; servers may '
    + 'reject modified cars. Not affiliated with Ford or M-Sport. ' + UNOFFICIAL,
  credits: 'By X7R1 (patreon.com/X7R1), downloaded from their Patreon.',
  support: { name: 'Patreon', url: X7R1_POST },
  package: {
    version: '3', acrBuild: '26756580',
    zip: { name: 'X7R1-Ford-Puma-Rally1-2024-V3-Stable.zip', size: 235206962,
      sha256: 'ce8fd25c2ecfaa5e73eafeb238cb8d02abfe8e824ce84db5e80bd22ee46f86dd',
      url: 'https://www.patreon.com/file?h=179370235&m=811269773', page: X7R1_POST },
    files: [
      { name: 'pakchunk99-X7R1PumaRally1_1_P.pak', size: 34075602, sha256: '28c131049931f77666786bcfcff2194c0672f410eca15992043db97258bfb71b' },
      { name: 'pakchunk99-X7R1PumaRally1_1_P.ucas', size: 1453082493, sha256: 'bc8ce5ec6364626602fc397b38baa9d247c879e875131b7622d1eddf717cd28b' },
      { name: 'pakchunk99-X7R1PumaRally1_1_P.utoc', size: 390059, sha256: '36a4deeb64270b53fd005865746e2a369c7753022c0baf43810187a43ad46cfd' },
    ],
    replaces: { items: ['x7r1-puma-rally1'], files: [] },
  },
};

// Daniel González's Ford Focus RS WRC 06 (patreon.com/DanielGonzalezdesigner; the user, 27 Dec 2026: "Maybe directly link to the
// download"): free, and his readme says: for personal use, not to be put on other sites, share the Patreon link. So it is downloaded
// from there by each player's own app, never hosted here. Its package has the game's car tables in it (carlist.py, from 0.2.28). His
// zip's three liveries besides the car's own go in Documents, by hand: the app takes a mod's game packages only.
const FOCUS06_POST = 'https://www.patreon.com/DanielGonzalezdesigner/posts/ford-focus-rs-06-179378660';
const FOCUS06 = {
  id: 'danielgonzalez-focus-wrc06',
  kind: 'car',
  carIds: ['FordFocusWRC06'],                      // (in events from the pool, src/poolmods.js; DRIVE installs this for it)
  minApp: '0.2.28',
  name: 'Ford Focus RS WRC 06',
  subtitle: 'Daniel González · WRC 2006 · tarmac and gravel',
  description: "Ford's 2006 World Rally Car, driven by Marcus Grönholm and Mikko Hirvonen: 300 hp, four-wheel drive, a five-speed sequential gearbox and setups for tarmac and gravel. INSTALL downloads it from Daniel González's Patreon and puts it in your game, in the BP-Ford 2007 livery. Three more liveries are in his download, to put in by hand. It's a first version: the dials, the wipers and its own damage are still to come. For practice, and for events whose organizer picks it. Picture: the real car, by Rob Oo (CC BY 2.0).",
  photo: 'danielgonzalez-focus-wrc06',
  image: `${PHOTOS_URL}/danielgonzalez-focus-wrc06.jpg`,
  author: 'Daniel González',
  tool: 'ACR Daily',
  terms: 'Free, for personal use. Downloaded only from Daniel González\'s Patreon, never hosted here: share his link, not the file. '
    + 'Not affiliated with Ford. ' + UNOFFICIAL,
  credits: 'By Daniel González (patreon.com/DanielGonzalezdesigner), downloaded from his Patreon.',
  support: { name: 'Patreon', url: FOCUS06_POST },
  package: {
    version: '1.0', acrBuild: '26756580',
    zip: { name: 'FordFocusWRC06_v1.0.zip', size: 35044481,
      sha256: '3488c5c9b556e852432b177fcc1691715be6cab0007696f4e27aee8f1356aff6',
      url: 'https://www.patreon.com/file?h=179378660&m=811340316', page: FOCUS06_POST },
    files: [
      { name: 'FordFocusWRC06_P.pak', size: 339, sha256: 'de1d40fe03b7e9c1e854648834e8f8695b7bccc5d6261ae1450d37039e265fb2' },
      { name: 'FordFocusWRC06_P.ucas', size: 30411744, sha256: 'f74b4b4dec14a982dae89545aed6fb3f6a3a1e4a520e545284ac1a4bd730a91e' },
      { name: 'FordFocusWRC06_P.utoc', size: 47797, sha256: '7b5260124059da10cb1136ca24f304045fa4ec0b4d8cc029df86846fae1fc136' },
    ].map((f) => ({ ...f, from: `FordFocusWRC06_v1.0/1_COCHE/Ford Focus RS WRC - 2006/${f.name}` })),
  },
};

// The same car without its installer (Pedro of JJ SimLab on Discord, 2 Jan 2027: "a plain Evo VIII Group N ZIP with no installer"), from the app
// that puts a mod's own script and sounds in place (client community.py extras): its controller for UE4SS (anti-lag, shift lights) and a sound
// bank; the script makes the exhaust's sounds as the game starts, from the player's own Polo GTI R5's. Version 1.3.4 is newer than 3.1.0.4: the
// edition without the installer counts anew. Each version is read and tried here before it is listed: its script runs in every player's game.
const JJSIMLAB_EVO8_APP = '0.3.4';
JJSIMLAB_EVO8.before = JJSIMLAB_EVO8_APP;            // (older apps keep the one with the installer)
const JJS_CAR = 'acr/Content/Paks/~mods/Cars/JJ SimLab - Lancer Evo VIII Group N/';
const JJSIMLAB_EVO8_ZIP = {
  id: JJSIMLAB_EVO8.id,
  kind: 'car',
  minApp: JJSIMLAB_EVO8_APP,
  name: JJSIMLAB_EVO8.name,
  subtitle: JJSIMLAB_EVO8.subtitle,
  photo: JJSIMLAB_EVO8.photo,
  image: JJSIMLAB_EVO8.image,
  description: 'A free custom Evo VIII in Group N trim: its own engine, gearbox and suspension setup, anti-lag you can switch with F7, shift lights '
    + 'and its own exhaust sound, which the car\'s script makes from your own game files when the game starts. An older version of the car is '
    + 'replaced. Offline practice only: dailies, leagues and CAREER use the game\'s own cars.',
  author: JJSIMLAB_EVO8.author,
  tool: 'ACR Daily',
  carSets: JJSIMLAB_EVO8.carSets,                    // (the versions his installer put in: UPDATE)
  page: 'https://github.com/JJSimLab/Evo-VIII-ACR-Launcher',
  support: JJSIMLAB_EVO8.support,
  terms: JJSIMLAB_EVO8.terms,
  credits: JJSIMLAB_EVO8.credits,
  package: {
    version: '1.3.4', acrBuild: '26756580',
    zip: { name: 'JJ-SimLab-Evo-VIII-Group-N.zip', size: 403492579,
      sha256: 'f28083c21a1e9289b8e9c22237ff0fdd4d6f3d79d46fdb02e05798cf7baf90c9',
      url: 'https://github.com/JJSimLab/Evo-VIII-ACR-Launcher/releases/download/v1.3.4/JJ-SimLab-Evo-VIII-Group-N.zip' },
    files: [
      ['zz_JJSEvo8GroupNCluster_3215_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNCluster_3215_P.ucas', 97349927, 'f4240b1ee11586716ee2dabe8469d192b3979547866448d791fdcf1c3fd67da1'],
      ['zz_JJSEvo8GroupNCluster_3215_P.utoc', 19206, '46ba3702e980519c237ac6c9d6f2c697a1703249bca5bd4083b1c2ceeb9c0d0d'],
      ['zz_JJSEvo8GroupNGrille_3210_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNGrille_3210_P.ucas', 4198237, '447d4ee39f49facc82a21b560ef69a90e8141c297022f5038388ecbcfca62ec5'],
      ['zz_JJSEvo8GroupNGrille_3210_P.utoc', 1230, 'a87238433c3ef925ba405fb1ac5a5c014c8cad2ba69c9ea2c377146106b8c1c0'],
      ['zz_JJSEvo8GroupNHandling_3205_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNHandling_3205_P.ucas', 206518, '54e737767487d2794f96305106aa6276cec99d8dd5ff673fb9325740e41ccd4b'],
      ['zz_JJSEvo8GroupNHandling_3205_P.utoc', 995, '22e0ca9c598a70063e9f600584120b8f15e1e05204fe7ae331b6ad19e1df6f96'],
      ['zz_JJSEvo8GroupNHinges_3206_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNHinges_3206_P.ucas', 12584878, '1134d4abc244148f749fcdcd7cd2e0c6c224f598400ed9dec10986b8f904a605'],
      ['zz_JJSEvo8GroupNHinges_3206_P.utoc', 3394, '12ad030f0088ba330a72a0097a2acecb96f131cd451b3c5e8a6067f87d36b237'],
      ['zz_JJSEvo8GroupNHinges_3211_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNHinges_3211_P.ucas', 13561198, 'bded915a5371e3db8f5fec8cc72e445b26fb45775d8a5be8e3faafb0428a3494'],
      ['zz_JJSEvo8GroupNHinges_3211_P.utoc', 3574, '6372060b24791b8f048735035f27264ced555f85b434cb893bdfa71cceb9d060'],
      ['zz_JJSEvo8GroupNPaint_3207_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNPaint_3207_P.ucas', 537194679, '0d03868be68b8b06199b3489f200b121cbf3d6cf706a469f7a06411775c085a0'],
      ['zz_JJSEvo8GroupNPaint_3207_P.utoc', 100846, 'ee1a7b265015e2bc7e682d551d44a5d8e10d4f715088fac1c55380723e5b3769'],
      ['zz_JJSEvo8GroupNRims_3212_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNRims_3212_P.ucas', 1701, '0efa29df6c894197bafa1e751caedcd1747b47ceecc6499d5791c6c91bd55dd7'],
      ['zz_JJSEvo8GroupNRims_3212_P.utoc', 476, '54e68413ebc3f4368da6b3165ab33bcd8e8f3d60357d9b6722ad154019b0d827'],
      ['zz_JJSEvo8GroupNStart_3209_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNStart_3209_P.ucas', 2320, '0516af7314a5977e6374de083856d3608f4ccbe0f0426b8250aa17cea83f18ea'],
      ['zz_JJSEvo8GroupNStart_3209_P.utoc', 748, 'a5177d3a68e9359802259174ce07990d616ec84f644aaab5af671ea774684ac5'],
      ['zz_JJSEvo8GroupNVisual_3213_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNVisual_3213_P.ucas', 213411392, 'ce11f60ba24b797c52d0887f8e7a358614ab0d4eb41f0c1992604cf918ced0f9'],
      ['zz_JJSEvo8GroupNVisual_3213_P.utoc', 40646, '215e3fb5d002086cf8e04f9c4b2de8ef6e62bdf89c7f7cbcdd21b1b4565fd436'],
      ['zz_JJSEvo8GroupNZSteering_3214_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupNZSteering_3214_P.ucas', 9877, '9237774cdeb1802b985b2e9fe593464ba35b989d510113fb11764e951cac9b57'],
      ['zz_JJSEvo8GroupNZSteering_3214_P.utoc', 476, '28763f649fb6cba7edae6f1ea663c45d01be57ffa8495342ffcb912d80fe9cdb'],
      ['zz_JJSEvo8GroupN_3100_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8GroupN_3100_P.ucas', 2160827397, 'fd667c3f973835b0c325a0ec6f564e44d7e7d14c694104584b595193184bcb5f'],
      ['zz_JJSEvo8GroupN_3100_P.utoc', 469888, '3d1fb9380312ebf1512bd51af3435573c745a09cb209891d7fb941738ca8059f'],
      ['zz_JJSEvo8Register_3100_P.pak', 347, '75e7144577253917f6da7312ef5e585b12fb728226a22b0938323751a6b555cd'],
      ['zz_JJSEvo8Register_3100_P.ucas', 459736, '81fd35cf652ca8cf3fd32e61175741010f7a077416dabfb2e3f0cd919cab7540'],
      ['zz_JJSEvo8Register_3100_P.utoc', 2740, '8fa3ddf3d70cd1989fec834ae9375d7962d9cbd748cd9e15799cf7c66ed3e9cd'],
    ].map(([name, size, sha256]) => ({ name, from: JJS_CAR + name, size, sha256 })),
    extras: [
      { to: 'ue4ss/Mods/JJSDriverInput/Scripts/main.lua', from: 'acr/Binaries/Win64/ue4ss/Mods/JJSDriverInput/Scripts/main.lua', size: 487445,
        sha256: 'c7fa71d05f2b98f5e2ef66f4722a685c811510fc3af95b213a8dfef38a8ee1be' },
      { to: 'ue4ss/Mods/JJSDriverInput/enabled.txt', from: 'acr/Binaries/Win64/ue4ss/Mods/JJSDriverInput/enabled.txt', size: 0,
        sha256: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855' },
      { to: 'FMod/Desktop/JJSEvo8/JJSEvo8_GroupNAfterfire.bank', from: 'acr/Content/FMod/Desktop/JJSEvo8/JJSEvo8_GroupNAfterfire.bank', size: 1890464,
        sha256: 'bdca33b3adb0f7cad99ee65ea12abe57408e52eff5aa63c7b1cd2f0dfa37b825' },
    ],
    makes: ['FMod/Desktop/JJSEvo8/JJSEvo8_QuietExhaust73.bank'],
    off: ['Evo8LiveALS'],                            // (2.0's own anti-lag script: two would fight over the throttle)
    replaces: { items: [], files: JJSIMLAB_EVO8.carSets.slice(1).flatMap((c) => c.files) },
  },
};

export const COMMUNITY = [
  {
    id: 'tracks',
    name: 'TRACKS',
    items: [
      {
        id: 'acrdaily-london',
        kind: 'track',
        name: 'London',                          // (the user, 19 Nov 2026: "call it just London")
        subtitle: 'Westminster, both ways · 5.1 km · tarmac · city',
        description: 'Closed-road city stages through London\'s West End: Marylebone, Fitzrovia, Soho, round '
          + 'Trafalgar Square and down Whitehall to the finish in Parliament Square under the Elizabeth Tower, '
          + 'and the same streets the other way. Barriers on both kerbs, crowds, two chicanes, the Service Park on '
          + 'Horse Guards Parade. Made from open map data, built on your PC from your own copy of the game.',
        author: 'ACR DAILY',
        location: 'London',                      // the location row the track adds to the game's menu
        surface: 'Tarmac',
        stages: [
          // the game's ids of its stages (AcrXs<id> + the variant): Marylebone - Whitehall and the same streets the
          // other way, Whitehall - Marylebone
          { stageId: 'AcrXsLn02r0FullForward', name: 'Westminster' },
          { stageId: 'AcrXsLn02r1FullForward', name: 'Westminster Reverse' },
        ],
        // its release: the card's picture and the manifest (from version 8 a package built on the player's PC: the
        // app's community.py assemble)
        image: `${REPO}/releases/download/acrdaily-london/card.jpg`,
    photo: 'london',          // the app's own copy of its picture (client photos/london.jpg), shown until the image is in
        manifest: `${REPO}/releases/download/acrdaily-london/manifest.json`,
        group: 'acrdaily',                       // (its stage list)
        tool: 'ACR Daily',                       // (what takes its stages out: the app's warning names it)
        credits: 'By ACR DAILY, built with ACR Extra Stages (cherrymcgerry) and retoc (Truman Kilen and Archengius). '
          + 'Map data (c) OpenStreetMap contributors (ODbL) via Overture Maps; land cover: ESA WorldCover (CC BY '
          + '4.0); heights: Copernicus and Environment Agency (OGL). The trees, crowds, marshals, barrier frames, cars, '
          + 'gantries and the Service Park are the game\'s own, from your copy of it. Full list: CREDITS.txt in the '
          + 'package.',
      },
      {
        id: 'hattori-lousa',
        kind: 'track',
        minApp: '0.1.6',                         // (the first public app that builds an author's kit and takes a zip
                                                 // from its page: Hattori Rally's installer, from his Patreon)
        name: 'Lousã',
        subtitle: 'Hattori Rally · 6.7 km · gravel · Portugal',
        description: 'A Rally de Portugal gravel stage in the Serra da Lousã, made from Portugal\'s lidar terrain. '
          + 'Hattori Rally\'s installer is free on his Patreon: INSTALL downloads it from there and the app does the '
          + 'rest. Built on your PC from your own copy of the game: about 10 minutes, and about '
          + '20 GB free on the game\'s drive while it builds.',
        photo: 'portugal',                       // (until its own picture is in)
        author: 'Hattori Rally',
        location: 'Portugal',
        surface: 'Gravel',
        stages: [{ stageId: 'AcrXsPtLousaFullForward', name: 'Lousã' }],
        // its release: the card's picture and the manifest (a package its author's kit builds on the player's PC:
        // the app's community.py build_kit)
        image: `${REPO}/releases/download/hattori-lousa/card.jpg`,
        // (?v=: GitHub's download CDN kept the replaced manifest.json for hours, 1 Dec 2026; a new address reads the new one)
        manifest: `${REPO}/releases/download/hattori-lousa/manifest.json?v=0.3`,
        group: 'lousa',                          // (its own stage list: the stage switch shows it or London)
        tool: 'ACR Daily',
        terms: 'Free for offline single-player play. Share the download, never the stage files it builds in your game. '
          + 'Not affiliated with Kunos Simulazioni, Supernova Games Studios or 505 Games.',
        // (as its own CREDITS.md, version 0.2: the stage, its tools, its data, and the game's own parts)
        credits: 'By Hattori Rally (on Patreon: patreon.com/FilipeFerreira), downloaded from his Patreon. Built with '
          + 'ACR Extra Stages and acr-rewind (cherrymcgerry), CUE4Parse (FabianFG) and retoc (Truman Kilen and '
          + 'Archengius). Terrain: Direção-Geral do Território, Portugal (CC BY 4.0); route after rally-maps.com. The '
          + 'host level, trees, rocks, road and ground are the game\'s own, from your copy of it. Full list: CREDITS.md '
          + 'in the download.',
        // its author's own page for it: a link on its card
        // (its zip comes from there too: the manifest's zip `url`, Patreon's own link to the file in his v0.3 post
        // (29 Nov 2026), downloaded by the app; `page`, the post, if that link stops working)
        support: { name: 'Patreon', url: 'https://www.patreon.com/FilipeFerreira/posts/lousa-v0-3-176730019' },
      },
      ...OXMOD_ITEMS,
      PALAHI_SEMETIN,
      TOUQUET, ...NEYTE_ITEMS,
      SEBY31_CREQUY,
      JANVI_DEMO,
      ...BALTI_ITEMS,
      LARI_LAUKAA,
      ...STEBLEJ_ITEMS,
      SKNN_SZUTER,
      ...CONTOUR_ITEMS,
      PF_FAFE,
      GIRAGLIA,
      DOBKA,
      SANDO_CHILE_BIOBIO,
      ...WRCG_ITEMS,
    ],
  },
  { id: 'cars', name: 'CARS', items: [JJSIMLAB_EVO8, JJSIMLAB_EVO8_ZIP, X7R1_PUMA, FOCUS06] },
];

const ITEMS = COMMUNITY.flatMap((c) => c.items);

/** Our own items that are ACR Launcher's to install once they are `off`: id -> its library's (src/poolmods.js; the app takes ours out for it). */
export const GIVEN = new Map([['palahi-semetin', 'barum-rally-zlin']]);
export const given = (it) => !!it.off && GIVEN.has(it.id);
const givenStages = () => ITEMS.filter(given).flatMap((it) => it.stages.map((s) => s.stageId.toLowerCase()));

/** Every community stage id (as the game spells it). */
export const COMMUNITY_STAGE_IDS = ITEMS.flatMap((it) => (it.stages || []).map((s) => s.stageId));
/** Whether a stage id (lower case) was ours and is ACR Launcher's now. */
export const stageGiven = (id) => givenStages().includes(id);

/** The item a stage id belongs to (case-insensitive: the save's case varies), or null. */
export function itemOfStage(stageId) {
  const id = String(stageId || '').toLowerCase();
  // (two items may share a stage id: the one on offer now)
  const has = ITEMS.filter((it) => !given(it) && (it.stages || []).some((s) => s.stageId.toLowerCase() === id));
  return has.find((it) => !it.off) || has[0] || (modOfStage(stageId) || {}).item || null;   // (or a driver's mod's)
}

// Which country a track is in, for DOWNLOADS › TRACKS' filter (the user, 25 Dec 2026: "maybe add filters or sth to pick based
// on country or author"): by its place in the game's menu, or by the item where that place says nothing (JAnVi's demo is
// in four; Contour's roads are real ones laid in a desert, its Hairpin drawn by hand: in none).
const COUNTRY_AT = {
  London: ['gb'], Portugal: ['pt'], 'Thiérache': ['fr'], 'Costa Brava Rally': ['es'], 'Costa Brava': ['es'],
  'Barum Czech Rally Zlín': ['cz'], 'Barum Rally Zlín': ['cz'], "Côte d'Opale": ['fr'], 'Rallye du Touquet': ['fr'], Finland: ['fi'], Poland: ['pl'],
  'RALLY POLAND 24': ['pl'], Chile: ['cl'], Spain: ['es'], Corsica: ['fr'], Greece: ['gr'], Italy: ['it'], Kenya: ['ke'],
  'Giraglia 2006': ['fr'], Polska: ['pl'], Mexico: ['mx'], Germany: ['de'], Sweden: ['se'],
};
const COUNTRY_OF = {
  'janvi-demo': ['pt', 'it', 'fr', 'fi'],
  'contour-el-habal': ['mx'], 'contour-panuco': ['mx'], 'contour-kuri-bush': ['nz'], 'contour-free-draw-hairpin': [],
};
/** A track's countries: [{code, name}], [] for one that is nowhere real, null when nobody said (a test keeps it from that). */
export function countriesOf(it) {
  const codes = COUNTRY_OF[it.id] || COUNTRY_AT[it.location];
  return codes ? codes.map((code) => ({ code, name: countryName(code) })) : null;
}

/** The item of ours that installs a car, by the car's id in the game, or null. */
export const itemOfCar = (id) => ITEMS.find((it) => !it.off && (it.carIds || []).some((x) => x.toLowerCase() === String(id || '').toLowerCase())) || null;

/** What the cards say of the stages and cars in the pool that the app doesn't install itself (src/poolmods.js). */
export const POOL_WORDS = {
  library: "In ACR Launcher's mod library: ACR Launcher installs, updates and removes it. Once it is in your game, DRIVE knows it.",
  found: 'Some drivers have it in their game. ACR Daily has no download of it: get it from its maker. Once it is in your game, DRIVE knows it.',
  members: "For its maker's supporters only: get it from their page. ACR Daily has no download of it. Once it is in your game, DRIVE knows it.",
  theirs: 'Picture and description: ACR Launcher',
};

/** Each item's words as its card shows them (subtitle, description), for their translations: tools/i18n/extract.py
 *  reads them from here (they are put together from pieces, so it can't read them from the code). */
export const CARD_WORDS = [...new Set(ITEMS.flatMap((it) => [it.subtitle, it.description]).concat(Object.values(POOL_WORDS)).filter((s) => typeof s === 'string' && s))];
// The cards in the request's language (the app sends its own as Accept-Language; 13 Dec 2026, the user: "Translate
// everything missing"): the subtitle and description only. The name, the author, the stages' names and the location
// stay as they are (the game's menu shows them so; the app matches the stages by them), and so do the terms and the
// credits (the makers' own conditions and the attributions their data asks for, as written).
registerData(/^\/api\/community$/, (j) => {
  for (const c of (j && j.categories) || []) {
    for (const it of c.items || []) {
      for (const k of ['subtitle', 'description']) if (typeof it[k] === 'string' && it[k]) it[k] = t(it[k]);
      if (it.credits === POOL_WORDS.theirs) it.credits = t(it.credits);                       // (ours about ACR Launcher's; its own words, `about`, as written)
      for (const x of it.countries || []) {
        try { x.name = new Intl.DisplayNames([langTag()], { type: 'region' }).of(x.code.toUpperCase()) || x.name; } catch { /* (English) */ }
      }
    }
  }
});

/** The menu names of the community stages: {stageId: name}. */
export const COMMUNITY_MENU_NAMES = Object.fromEntries(ITEMS.flatMap((it) => (it.stages || []).map((s) => [s.stageId, s.name])));

/** GET /api/community: the categories with their items; image addresses absolute (siteUrl: the website). An item
 *  `testOnly` goes only to a test build (test: the app asking is one, a four-part version: src/voids.js testBuild);
 *  an item with `minApp` only to a test build or an app of that version or newer (app: its version, null when
 *  unknown); `tools` (the stage makers an item's `exporter` names) go with the items that need them. An item `off`
 *  goes to no app. */
export function catalog(siteUrl = '', { test = false, app = null, mine = [] } = {}) {
  const newEnough = (it) => (!it.minApp || test || (app != null && !olderThan(app, it.minApp)))
    && !(it.before && (test || (app != null && !olderThan(app, it.before))));          // (before: the apps from that version on have another of the same id)
  const out = {
    categories: COMMUNITY.map((c) => ({
      id: c.id,
      name: c.name,
      items: c.items.filter((it) => !it.off && (test || !it.testOnly) && newEnough(it))
        .map(({ minApp, before, eventsApp, off, changes, carIds, ...it }) => ({ ...it,
          ...(c.id === 'tracks' ? { countries: countriesOf(it) || undefined } : {}),
          image: it.image && it.image.startsWith('/') ? siteUrl + it.image : it.image })),
    })),
  };
  // the drivers' mods, after the catalogue's own: their picture and their file's link are this site's (its /go counts the
  // download and sends on to the author's; without an https address of ours, in a test, the page only). mine: the ones the
  // driver asking has sent, still to be driven or looked at, in place of the version of them that is up (mods.js testItems)
  // (and the pool's others, ACR Launcher's library and what drivers have in their games: nothing of theirs to download, src/poolmods.js)
  const mods = mine.concat(liveMods().filter((it) => !mine.some((x) => x.id === it.id) && !(it.carId && itemOfCar(it.carId)))).filter(newEnough).map(({ minApp, ...it }) => {
    if (it.install === 'launcher') { const { mod, ...x } = it; return { ...x, ...(x.kind === 'track' ? { countries: countriesOf(x) || undefined } : {}) }; }
    const { car, place, live, earth, ...mod } = it.mod, zip = { ...it.package.zip };
    if (zip.url && zip.url.startsWith('/')) { if (siteUrl.startsWith('https://')) zip.url = siteUrl + zip.url; else delete zip.url; }
    return { ...it, image: it.image && siteUrl + it.image, package: { ...it.package, zip }, mod };
  });
  for (const [kind, id] of [['track', 'tracks'], ['car', 'cars']]) {
    out.categories.find((c) => c.id === id).items.push(...mods.filter((it) => it.kind === kind));
  }
  if (out.categories.some((c) => c.items.some((it) => it.exporter === STAGE_EXPORTER.id))) {
    out.tools = { [STAGE_EXPORTER.id]: STAGE_EXPORTER };           // (what an `exporter` item's INSTALL runs)
  }
  return out;
}

/** Version a older than b ("0.1.5" < "0.1.6" < "0.1.6.1"): numbers part by part, a missing part 0. */
function olderThan(a, b) {
  const pa = String(a).split('.').map(Number), pb = String(b).split('.').map(Number);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) < (pb[i] || 0);
  }
  return false;
}
