// CAREER > LICENCES (the user, 7 Dec 2026: "Create a career page ... a page called licences. Create 5 licences: rookie,
// club, national, continental, world. Starting from rookie, create 15 stages and car combinations (from 5 countries
// each) focusing on particular aspect to learn, using acr remixer. Write the objectives down briefly. Add some text to
// explain learning objectives. Each challenge should have the leaderboard.")
//
// A licence is a ladder of short tests, each teaching one thing: a car, conditions and a short stage made for it. The
// stage is ACR Remixer's (github.com/vale981/acr-remixer, GPL-3.0-or-later, run on each driver's PC: client
// acr_daily/remix.py) from 0.4.5 on, a road WRITTEN AS PACENOTES ('100 R1 80 L1 tightens 80'): the real stage's start
// and finish (its surface, trees and road), the road between them drawn from the notes. The same notes and the same
// remixer version make the same stage on every PC, named after the notes (SGN<FNV-1a of the notes><stage>: cli.py
// _own_name), so a test is fixed by its level and its notes alone.
//
// A test is short (the user, 7 Dec 2026: "each challenge should be between 15 and 30 seconds (one turn, one u turn
// etc.) - its a learning thing"): the road written as notes, the SECTION, between the real stage's start piece and its
// finish piece. Where the section starts and ends is the remixer's (layout.json: the 'connector' piece's s_start /
// s_end), sent with the stage's centre line by the first app that made it (POST /route, kept). A run with a respawn
// doesn't count (clean runs only).
// Timed START TO FINISH since 13 Dec 2026 (the user: "modify the licence stages so that the time on the whole stage
// matters, not just a particular turn"; "writing NOT TIMED is very confusing"): from LC.build on (acrd.13) the remixer
// puts the start line LC.lineM / 2 before the section and the finish line as far after it (remixer gates.gate_plan
// force), so the game's own clock is the test's time: a standing start at the line, the section, the finish. Before,
// only the section was timed, from the trace (a flying start, the clock running on the run-up): those runs are kept
// apart (lc_runs_section, migration 0081) and the boards started again. An app that can't make the tests with a build
// that times them so (LC.stageTimed) sees the licences as coming soon and its runs aren't taken: update first.
//
// Medals: each test's time (t.gold) is the model's for a quick driver on the section (worked out from the notes: each
// corner's radius, the surface's grip, the car's top speed, a flying start); timed start to finish, it has LC.launchMs
// for the standing start and the LC.lineM between the lines and the section added (stageMs: an estimate, to tune on
// real runs, LC.tune once they came); gold is 4 % over that, silver 14 % over it, bronze 38 % over it (14 Dec 2026:
// LC.gold; before, gold 5 % under, silver 4 % over, bronze 25 % over: the user, 11 Dec 2026, "make gold and silver a
// bit more challenging, bronze can be simple (needed to get a license anyway)", on section times). A licence is
// earned with a medal, bronze or better, on every one of its tests: the next one opens then, and CAREER takes it (the
// Rookie licence to start a career, each tier's to race in it). Gold on every test is the licence in gold, a bonus (the
// user, 7 Dec 2026: "rookies should also get a licence"; Rookie: "bronze on all 15").
//
// Five licences of fifteen tests each, three in each of the five countries, harder and longer as they go (the user,
// 7 Dec 2026: "increase the difficulty and prepare stages for all licences ... They can get increasing length"):
// Rookie 15-27 s of gold, Club 19-34 s, National 27-46 s, Continental 44-66 s, World 55-90 s, in faster cars and worse
// weather. The Scandinavian flick is taught in Club (C10) and asked for again in National (N10), Continental (E11)
// and World (W11). The gold times are a model's (each corner's radius from the notes, the surface's grip and the
// weather's, the car's power, grip and top speed, a flying start, the fog's and the dark's cost), with less slack in
// each licence: Rookie +6 %, Club +4.5 %, National +3.5 %, Continental +2.5 %, World +1.5 %. Tune them on real runs.
//
// Drive a test as often as you like, a Single Rally Stage (RESTART for another go): each driver's best time is on its
// board. Rules: the daily's (src/weekend.js: light penalties, respawns allowed but the run doesn't count, aids free). Not rated, no credits.
//
// API:  GET  /api/licences             the licences, their tests (each a stage for the app: remix, car, conditions,
//                                      medals), my best and medal on each, which I have earned
//       GET  /api/licences/board?test= a test's board: each driver's best, with its medal
//       POST /api/licences/route       {test, route, lengthM}: the stage made on a PC (the first one's stays)
//       POST /api/licences/runs        my run ('lc:<test>'): finished, with the game's official result
// Pages: /licences (src/licencespage.js; /career/licences goes there).

import { carByName } from './cars.js';
import { SURFACE, describe } from './conditions.js';
import { validateRun } from './validate.js';
import { levelOf } from './remixstages.js';
import { WEEKEND_RULES } from './weekend.js';
import { N_, t, registerData } from './i18n.js';
import { timesAt } from './realism.js';

export const LC = {
  // the remixer the tests are made with (its pacenote roads: --pacenotes, from 0.4.5): ACR DAILY's own build since 11 Dec
  // 2026 (remixer/ in the repository: the upstream's synthetic-stage fixes after 0.4.5, and ours); each test's stage is
  // sent again by the first app that makes it with this one (lc_stages.remixer)
  remixer: '0.4.5-acrd.1',
  // ...and the one an app that can fetch it makes them with (its X-ACR-Remixers): 0.4.5-acrd.3 (12 Dec 2026) puts the
  // level's start and finish lines on the test's own first and last pieces (with acrd.1 the clock never started on
  // Bollene, Elatia and Vargasen, and Bollene, Elatia, Saverne and Fredriksberg never finished). Its road and timed
  // section are acrd.1's (only those lines move), so the stages kept under `remixer` stay right for both.
  // (acrd.4: the finish on a short last piece too: Fredriksberg's ended mid-road)
  // (acrd.5: the splits on the generated road too: some tests took no finish)
  // (acrd.6: the generated stages' ground: no floating plants and rocks, no grass over the road)
  // (acrd.7: a forest around the generated road, and the start and finish gantries over their lines)
  // (acrd.8: no parked cars or marshals on the road at a moved finish, Elatia's stop control)
  // (acrd.9: the finish arch over the line the clock stops at, Saverne's stood 60 m after it)
  // (acrd.10: Saverne's finish arch, its gantry known by its class: no arch at its finish before)
  // (acrd.11: a mod's versioned packages left out: with JAnVi's stages in the game every build failed)
  // (acrd.12: a remixed stage's splits in order; the licence tests' as before)
  // (acrd.13: a licence test's start and finish lines at the ends of its section: timed start to finish)
  // (acrd.14: the stop control after the moved finish: Elatia's tests never ended, Bollene's ended on the line; the
  // surrounding ground's coarse LODs kept under the road: on Elatia's start the car drove under a grid of ground)
  // (acrd.15: room to stop after the finish on Fredriksberg: its last piece, 59 m, ended the stage 9 m after the line;
  // the others' stages as acrd.14's. 14 Dec 2026: Club to World driven start to stop on acrd.14, Fredriksberg's on .15)
  // (acrd.18, 16 Dec 2026, the user on Club 1: "levitating signs in the air, levitating rocks", "underworld hole bug",
  // "a mashup of road and grass": the ground as it is drawn put right on every test; its lines as acrd.15's,
  // so the boards go on, no time taken off. Club and National 1-5 driven start to stop, the rest not yet)
  // (acrd.19, the same day: no net on the banks, no deep trench beside the road. All 75 built with it, 13 of them driven
  // to the finish, the others on the builds just before it; World 15's test car left the road at 2,050 m, not explained)
  build: '0.4.5-acrd.19',
  // the builds before it an app may know instead, newest first: the newest one an app can fetch makes its tests
  // (0.2.13 knows acrd.5, not acrd.6: it keeps making them with acrd.5, not acrd.1; 0.2.14 knows acrd.7)
  older: ['0.4.5-acrd.18', '0.4.5-acrd.15', '0.4.5-acrd.14', '0.4.5-acrd.13', '0.4.5-acrd.12', '0.4.5-acrd.11', '0.4.5-acrd.10', '0.4.5-acrd.9', '0.4.5-acrd.8', '0.4.5-acrd.7', '0.4.5-acrd.6',
    '0.4.5-acrd.5'],
  // the builds whose stages are timed start to finish (their lines at the section's ends): only an app making the
  // tests with one of these drives them (stageTimed), the others see them coming soon
  stageTimed: ['0.4.5-acrd.13', '0.4.5-acrd.14', '0.4.5-acrd.15', '0.4.5-acrd.18', '0.4.5-acrd.19'],
  launchMs: 2500,               // the standing start's cost on the model's flying-start time (an estimate)
  lineM: 20,                    // the start line 10 m before the section, the finish line 10 m after it
  // the licences not open yet, whatever a driver has earned (the user, 11 Dec 2026: "For licence just keep rookie open
  // (others are coming soon), at least for now"): shown as coming soon, without their tests, and not driven
  // (12 Dec 2026, the user: "lets make only rookie stages public", for 0.2.13: the four after it closed again)
  soon: new Set(['club', 'national', 'continental', 'world']),
  // ...except for the test builds (a four-part version: 0.2.13.3...) and the public apps from this version on, making
  // the tests with LC.build or one of LC.older (the user, 13 Dec 2026: "build a TEST BUILD ONLY. All 75 stages should be
  // available"): the public 0.2.13 and 0.2.14 and the website still see Rookie only. Empty: LC.soon for every app.
  // (13 Dec 2026, releasing 0.2.15, the user: Rookie only for it: Club to World not driven on the new timing yet)
  openApp: '0.2.16',
  // each medal's time: the test's time start to finish (stageMs) times this. 14 Dec 2026, the first real runs timed
  // start to finish (the user: "you can see my performance in r1-r3. this level should be around gold. Your gold times
  // are a bit hardcore"): fitted over every driver's best on R1-R5, a good club driver (the user: 7th of 14 on R1) is
  // 1.02 times stageMs; gold at 0.95 asked for the first two of the field only. Before: gold 0.95, silver 1.04,
  // bronze 1.25 (made easier only: no medal or licence earned is lost).
  gold: 1.04,
  silver: 1.14,
  bronze: 1.38,
  // the model against real runs, test by test (the same fit: each test's time over every driver who drove it, against
  // their other tests; shrunk where few drove it): R1's 200 m straight is quicker than the model has it, the Mini's
  // and the Fulvia's standing starts slower. Tests not here: 1.
  // (14 Dec 2026, 61 best times of 21 drivers, the fit centred on R1-R4, server/tools/licence-tune.mjs --min 5: R1-R4 as
  // they were, within 2 %; R5's two blind crests 17 % slower than the model for all three who drove it: no gold, no
  // silver. Made easier only: a medal once shown stays.)
  // (24 Dec 2026, 3,488 best times of 415 drivers, the same tool with --min 10: the eight tests whose gold was out of
  // reach. Club 4's crests are 17 % slower than the model: 1 gold in 49, where a Club test's usual is 9 in 10. Easier
  // only, again; the tests the model has too slow stay as they are.)
  tune: { 'rookie-01': 0.95, 'rookie-02': 1.01, 'rookie-03': 1.03, 'rookie-04': 1.03, 'rookie-05': 1.18,
    'club-04': 1.17, 'club-06': 1.08, 'continental-04': 1.10, 'continental-06': 1.11, 'continental-12': 1.12,
    'world-04': 1.12, 'world-06': 1.17 },
};
export const MEDALS = ['gold', 'silver', 'bronze'];

/** A test: n, level (the remixer's source stage), car, weather, time, notes (the road: the timed section), gold (ms on
 *  the section), m (the section's length as the notes make it), and its words:
 *  title, focus (the one thing it teaches), objective (what to do, briefly), learn (why, and how). */
const T = (n, level, car, weather, time, notes, gold, m, title, focus, objective, learn) =>
  ({ n, level, car, weather, time, notes, gold, m, title, focus, objective, learn });
// A test that starts with the car already broken (the user, 7 Dec 2026: "in some challenges (just a few), the car is
// already broken? To practice this aspect as well"): damage = {part: life points 0-100, the rest 100}, put on the car on
// the start line by the mod as it does for an event's car carried over (drive.lua restore_damage). Only the part names
// the game was seen to use (docs/replays.md: Engine, GearBox, Radiator). Its gold is set slower than the same road with
// a healthy car (an estimate: to be checked against real runs).
const broken = (t, damage) => ({ ...t, damage });

const ROOKIE = [
  // Wales: gravel in the forest
  T(1, 'WalesS4HafrenSouth', 'Peugeot 208 Rally4', 'LightCloud', 'morning', '200 R3 80', 15800, 382,
    N_('Brake before the corner'), N_('Braking in a straight line'),
    N_("One straight into a 3. Do all your braking with the wheels straight, then turn in."),
    N_('On gravel a car that brakes and turns at once runs wide. Brake hard while the car is straight, ease off the brake as you turn in, and the car goes where you point it. It feels slow and it is the quickest way through.')),
  T(2, 'WalesS4HafrenSouth', 'Peugeot 208 Rally4', 'HeavyCloud', 'midday', 'L5 R4 long L4', 22900, 596,
    N_('Listen to your co-driver'), N_('Reading the pace notes'),
    N_("A 5, a long 4 and a 4, one after another. Drive it on the notes alone."),
    N_('A 5 is fast, a 3 is slower, "long" turns further, "opens" gets wider. Listen to each call and set the speed for the corner before you see it. Turn the notes on full in the game; drive the road you hear, not the one you see.')),
  T(3, 'WalesS4HafrenSouth', 'Mini Cooper S 1275', 'Clear', 'afternoon', '100 R1 80', 14600, 266,
    N_('Hairpins'), N_('Turning a slow corner'),
    N_("One hairpin. Slow down early, turn the car round, leave it on the power."),
    N_('A hairpin is won on the way out. Brake early and in a straight line, turn in late, and pull the handbrake for a moment if the car will not turn. Once it points down the road, power. Entering too fast costs more than it ever wins.')),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Lancia Fulvia Coupe HF', 'Clear', 'midday', '80 R2 160', 17300, 354,
    N_('Slow in, fast out'), N_('Exit speed'),
    N_("A slow 2, then a long straight. Give up a little on the way in to be quick on the way out."),
    N_('The straight after a corner is driven at the speed you leave it with. Brake a touch earlier, aim for a late apex, and get on the power before the apex. A front-wheel-drive car pulls itself out of a corner: let it.')),
  T(5, 'GreeceS3Elatia', 'Peugeot 208 Rally4', 'Clear', 'afternoon', '60 crest L5 40 crest R5 60', 22000, 660,
    N_('Over the crest'), N_('Crests and jumps'),
    N_("Two corners, each ending on a crest. Land with the wheels straight and the car settled."),
    N_('A car in the air cannot steer or brake. Finish the corner before the crest, keep the wheels straight and the power steady as you go over, and only turn again once the car has landed. Lift on the crest if the road turns right after it.')),
  T(6, 'GreeceS3Elatia', 'Skoda Fabia RS Rally2', 'LightCloud', 'morning', '80 R4 long tightens 100', 15200, 384,
    N_('Corners that tighten'), N_('Tightening corners'),
    N_("A long 4 that tightens. Enter slower than it looks and keep some speed in hand."),
    N_('"Tightens" means the end is slower than the start. Take the corner at the speed of its tightest part, stay wide on the way in so you can see round it, and keep the car balanced. Braking mid-corner on gravel spins a car.')),
  // Alsace: tarmac, vineyards and villages
  T(7, 'AlsaceS2Munster', 'Peugeot 208 Rally4', 'Clear', 'midday', '220 L2 80', 17300, 414,
    N_('Braking points on tarmac'), N_('Late, hard braking'),
    N_("A long straight into a 2 on tarmac. Brake later and harder than on gravel."),
    N_('Tarmac grips far more than gravel: the car stops in half the distance. Pick a mark, brake hard and straight, release smoothly as you turn in. Move the mark a little later on each run until you run wide, then take it back one step.')),
  T(8, 'AlsaceS2Munster', 'Peugeot 208 Rally4', 'LightCloud', 'afternoon', 'L3 into R3 into L3 into R3', 14700, 328,
    N_('Rhythm'), N_('Linked corners'),
    N_("Four corners straight into each other. Place the car for the next one, not this one."),
    N_('"Into" means no straight in between: each corner sets you up for the next. Leave a left-hander on the right side of the road for the right-hander after it. Smooth hands keep the car flowing; a jerk in one corner spoils the next two.')),
  T(9, 'AlsaceS2Munster', 'Alpine A110 1800', 'Clear', 'morning', '80 R2 opens 200', 15400, 394,
    N_('Corners that open'), N_('Early power'),
    N_("A 2 that opens onto a long straight. Turn in, and be on the power early as the road straightens."),
    N_('"Opens" means the exit is faster than the entry. Turn in tight, then let the car run wide as you add power. A rear-wheel-drive car pushes from behind: feed the power in gently, and lift a little if the rear steps out.')),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'Clear', 'morning', 'L3 into R3 into L3 into R4', 17900, 368,
    N_('Weight transfer'), N_('Turning on snow'),
    N_("Four corners into each other on snow. Use the car's weight to turn it."),
    N_('On snow the tyres hardly grip: the car turns when its weight is on the front. Lift or brake gently before the corner to load the front, turn in, then power to hold the slide. A small flick the other way before a corner swings the car round.')),
  T(11, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'LightCloud', 'midday', 'L5 R6 L5', 24500, 784,
    N_('Commitment'), N_('Fast corners'),
    N_("A fast 5, a 6 and a 5 on snow. Keep your foot in and trust the car."),
    N_('Fast corners are taken on small inputs: a little steering, a steady throttle. Lifting in a fast corner on snow unsettles the car more than staying on the power. Look far ahead; the banks of snow at the side will hold a car that slides a little.')),
  T(12, 'SwedenS1Vargasen', 'Skoda Fabia RS Rally2', 'LightSnow', 'afternoon', '200 R2 60', 17100, 374,
    N_('Stopping on snow'), N_('Braking distances'),
    N_("A long straight into a slow 2 on snow. Brake far earlier than you think."),
    N_('On snow a car needs two or three times the distance it needs on tarmac to slow down. Brake early and firmly, never lock the wheels (the car will not turn with them locked), and arrive slow. Being early costs a second; being late costs the stage.')),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Mini Cooper S 1275', 'Clear', 'midday', '60 L1 40 R1 40', 15200, 272,
    N_('Mountain hairpins'), N_('Hairpins on tarmac'),
    N_("Two hairpins on a mountain road. Tidy lines, no sliding: on tarmac a slide is slow."),
    N_('Tarmac grips, so a hairpin is driven on the line: brake late and straight, turn in late, clip the inside at the apex, and use all of the road on the way out. Keep the handbrake for the tightest one only.')),
  T(14, 'MonteCarloS1Bollene', 'Peugeot 208 Rally4', 'LightRain', 'evening', 'L4 R3 into L4 long', 19400, 448,
    N_('Rain at dusk'), N_('Trusting the notes'),
    N_("Three corners on wet tarmac as the light goes. Drive on what your co-driver says."),
    N_('In the rain the grip is lower and changes on every patch of road; at dusk you see less of it. Brake earlier, turn more gently, and let the notes tell you what is coming. Smooth is fast when the road is wet.')),
  T(15, 'MonteCarloS1Bollene', 'Peugeot 208 Rally4', 'LightCloud', 'afternoon',
    'R3 tightens into L2 60 crest R4 L1 40', 26600, 564,
    N_('Rookie final'), N_('Everything together'),
    N_("A corner that tightens into a 2, a crest, then a hairpin. Everything you learned, in one go."),
    N_('The final test of the Rookie licence: no new skill, all of them at once. Brake in a straight line, listen to the notes, land straight, be patient where the road tightens and early on the power where it opens.')),
];

const CLUB = [
  // Wales: gravel in the forest
  T(1, 'WalesS3HafrenNorth', 'Fiat 131 Abarth', 'LightCloud', 'morning', '80 R3 into L3 60 R4 80', 20400, 486,
    N_("Driving on the throttle"), N_("Rear-wheel drive on gravel"),
    N_("Two linked 3s in the Fiat 131 on wet gravel. Steer the rear with your right foot."),
    N_("A rear-wheel-drive car turns with the throttle as much as with the wheel. A little more power swings the rear out and points the nose in; a little less brings it back. Keep the inputs small and early: by the time the slide is big, it is too late.")),
  T(2, 'WalesS3HafrenNorth', 'Skoda Fabia RS Rally2', 'HeavyCloud', 'midday', '140 L1 80 R4 60', 19800, 468,
    N_("The handbrake hairpin"), N_("Handbrake turns"),
    N_("A hairpin after a straight. Brake, pull the handbrake for a moment, and drive out."),
    N_("The handbrake locks the rear wheels and swings the car round a corner too tight to steer through. Brake first in a straight line, turn in, then a short pull (not a long one) as the car starts to turn, and back on the power at once. Too early and you slide into the outside bank.")),
  T(3, 'WalesS3HafrenNorth', 'Peugeot 208 Rally4', 'LightFog', 'afternoon', 'R4 L4 long R3 tightens L5 60', 30500, 758,
    N_("Fog"), N_("Driving on the notes"),
    N_("Four corners in fog. You will see each one late: take its speed from the call."),
    N_("In fog the road appears a few metres at a time. The notes are the only thing that tells you what is past the next 30 metres. Brake for the number you hear, not for what you see, and trust a 5 to be fast even when it looks blind.")),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Alpine A110 1800', 'Clear', 'midday', '80 crest R6 60 crest L6 60 R4 80', 34200, 1110,
    N_("Flat over the top"), N_("Crests at speed"),
    N_("Three fast corners, the first two each with a crest after it. Stay flat and land straight."),
    N_("At club pace the crests come quicker. Finish the steering before the top, keep the throttle steady (a lift in the air pitches the nose down) and land with the wheels pointing down the road. Then, and only then, turn.")),
  broken(T(5, 'GreeceS3Elatia', 'Lancia Fulvia Coupe HF', 'Clear', 'afternoon', 'L4 into R4 into L5 into R4 into L4 80', 31400, 738,
    N_("A tired engine"), N_("Nursing a tired engine"),
    N_("The Fulvia's engine is hurt before you start: it has little power left. Five corners into each other: never scrub speed you can keep."),
    N_("With a damaged engine the car can't win speed back on a straight, so it has to keep it through the corners. Wide entries, gentle steering, no sliding, no braking where a lift will do. Hold each gear a little longer and don't ask the engine for more than it has.")),
    { Engine: 55 }),
  T(6, 'GreeceS3Elatia', 'Fiat 124 Abarth', 'LightCloud', 'morning', '160 R4 long 40 L3 tightens 80', 23600, 546,
    N_("Lift to turn"), N_("Lift-off oversteer"),
    N_("A long 4, then a 3 that tightens. Lift off the throttle to tuck the nose in."),
    N_("Lifting off moves the car's weight forward: the front grips more, the rear less, and the car turns in. It is quicker than braking for a corner that only needs a little less speed. Lift, turn, and be back on the power as the car rotates.")),
  // Alsace: tarmac, vineyards and villages
  T(7, 'AlsaceS4Saverne', 'Peugeot 208 Rally4', 'Clear', 'midday', '160 R2 short into L2 short 100 R3 80', 22000, 522,
    N_("The chicane"), N_("Quick changes of direction"),
    N_("A short 2 right into a short 2 left, through a village. Straighten the line."),
    N_("A chicane is driven as one corner: brake once, straight, then take the straightest line through both turns, using the inside of each. Fast hands, a calm car. Brake twice or take each turn on its own and you lose the time twice.")),
  T(8, 'AlsaceS4Saverne', 'Alpine A110 1800', 'LightRain', 'afternoon', 'L3 60 R4 long 60 L2 100', 26500, 600,
    N_("Rear-wheel drive in the wet"), N_("Smooth power on wet tarmac"),
    N_("Three corners in the Alpine on wet tarmac. Squeeze the throttle, never stab it."),
    N_("On wet tarmac a light rear-wheel-drive car spins its rear wheels easily. Feed the power in as the steering unwinds, short-shift if you have to, and keep the car straight before you are at full throttle.")),
  T(9, 'AlsaceS4Saverne', 'VW Polo GTI R5', 'Clear', 'morning', '200 R3 tightens 60 L4 80', 19400, 544,
    N_("Trail braking"), N_("Braking into the corner"),
    N_("A straight into a 3 that tightens. Keep a little brake on as you turn in."),
    N_("Easing off the brake gradually as you turn in, instead of all at once before the corner, keeps weight on the front tyres while they steer. The car turns in sharper, and you can brake later. Too much brake while turning and the car pushes or spins.")),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS3Fredriksberg', 'Fiat 131 Abarth', 'Clear', 'morning', '100 R5 short into L2 long 120', 21500, 464,
    N_("The Scandinavian flick"), N_("The pendulum turn"),
    N_("A short right, then straight into a long left 2 on snow. Flick right to swing the car into the left."),
    N_("The Scandinavian flick: just before a left-hander, steer briefly right, then hard left. The car's weight swings like a pendulum and the rear steps out towards the outside, so the car is already pointing into the corner as you reach it. On snow, start it early and keep the power on through the swing.")),
  T(11, 'SwedenS3Fredriksberg', 'Skoda Fabia RS Rally2', 'LightSnow', 'midday', 'L4 into R4 into L4 long 60 R5 60', 28200, 738,
    N_("Leaning on the banks"), N_("Snow banks"),
    N_("Linked corners on fresh snow. Let the car lean on the snow banks, never dig into them."),
    N_("In Sweden the banks of snow at the roadside can hold a car round the outside of a corner. Brush them gently with the rear and they help; hit them with the front and they grab the car and pull it in. Aim to touch, never to hit.")),
  T(12, 'SwedenS3Fredriksberg', 'Audi Quattro Gr4', 'HeavyCloud', 'afternoon', 'R5 60 L3 into R5 60 L4 80', 30200, 784,
    N_("Left-foot braking"), N_("Balancing a four-wheel-drive car"),
    N_("Fast corners in the Quattro on snow. Brake with the left foot while keeping the power on."),
    N_("A four-wheel-drive car pushes wide when you power through a corner. A touch of brake with the left foot, while the right foot keeps the throttle on, moves weight to the front and tucks the nose in without losing the drive. Lightly: a big press stops the car.")),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Lancia Fulvia Coupe HF', 'Clear', 'midday', '60 L1 50 R1 50 L1 60', 23600, 398,
    N_("Three hairpins"), N_("Hairpin sequence"),
    N_("Three hairpins, left, right, left, up a col in the Fulvia. Same rhythm on each."),
    N_("In a run of hairpins, the exit of one sets up the next. Late turn-in, early power, and line the car up on the short straight for the next braking. A mistake on the first costs you on all three: take the first one a little slow.")),
  T(14, 'MonteCarloS1Bollene', 'Alpine A110 1800', 'LightSnow', 'morning', 'R3 60 L4 long 40 R2 80', 30300, 560,
    N_("Ice on the col"), N_("Patches of ice"),
    N_("Snow on the tarmac in the Alpine. The grip comes and goes: be ready for it."),
    N_("On a snowy mountain road the grip changes every few metres. Brake early and gently, keep the steering light, and expect to slide where the road is shaded. Smooth inputs leave grip for the moment the car finds ice.")),
  T(15, 'MonteCarloS1Bollene', 'Fiat 131 Abarth', 'Clear', 'afternoon', 'L5 crest R4 tightens into L2 60 R3 into L4 opens 100', 32000, 850,
    N_("Club final"), N_("Everything at club pace"),
    N_("Crest, a corner that tightens into a 2, then a 3 into a 4 that opens. Put it all together."),
    N_("The last test of the Club licence: a crest, a tightening corner, linked bends and a fast exit, in a rear-wheel-drive car. Commit where it is fast, be patient where it tightens, and use the throttle to steer.")),
];

const NATIONAL = [
  // Wales: gravel in the forest
  T(1, 'WalesS4HafrenSouth', 'Hyundai i20 N Rally2', 'HeavyRain', 'morning', 'L4 R5 into L4 80 R3 60 L5 80', 34900, 946,
    N_("Standing water"), N_("Heavy rain on gravel"),
    N_("Five corners in heavy rain in Wales. Smooth inputs, earlier braking."),
    N_("Heavy rain turns gravel to mud and leaves puddles that grab a wheel. Brake earlier, keep the car straight through water, and avoid sudden steering: the grip is low and it changes.")),
  T(2, 'WalesS3HafrenNorth', 'Subaru Impreza S3', 'LightFog', 'evening', 'R5 L4 long R4 L5 into R3 80 L4 60', 41800, 1110,
    N_("Dusk and fog"), N_("Driving blind"),
    N_("Six corners in fog as the light goes. The notes are all you have."),
    N_("Fog at dusk is the hardest light there is: the road is grey on grey. Drive the notes with commitment and use the edges you can see to place the car. Respect the 3 at the end of the fast part.")),
  T(3, 'WalesS4HafrenSouth', 'Peugeot 208 Rally4', 'LightCloud', 'midday', '100 L2 60 R1 180 L5 60', 30900, 730,
    N_("Exit is everything"), N_("Hairpin onto a straight"),
    N_("A 2, a hairpin, then a long straight. Lose a little in, gain a lot out."),
    N_("The hairpin leads onto the longest straight of the test, so its exit sets the time for 180 metres. Turn in late, get the car pointing straight early and put the power down before the apex.")),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Lancia Delta HF Integrale Evo', 'Clear', 'midday', 'R6 L5 R5 L6 crest R5 80', 42400, 1458,
    N_("Fast gravel"), N_("High-speed flow"),
    N_("Fast corners and a crest in the Integrale. Small inputs at high speed."),
    N_("At 170 km/h on gravel, a big steering input unsettles the car for the next 100 metres. Look far ahead, steer with your fingertips, and let the car drift a little. Lifting is better than braking in a fast corner.")),
  T(5, 'GreeceS3Elatia', 'Peugeot 306 Maxi', 'Clear', 'afternoon', 'L3 into R2 60 L3 tightens 60 R4 into L3 80', 30200, 642,
    N_("Front-wheel drive on loose gravel"), N_("Driving a kit car"),
    N_("Slow, linked corners in the 306 Maxi. Pull the car out with the front wheels."),
    N_("A front-wheel-drive car understeers when it has too much power in a corner. Brake hard and late, rotate the car with a lift or the handbrake, then let the front wheels pull it out. Never wait for the rear to come round on its own.")),
  T(6, 'GreeceS3Elatia', 'VW Polo GTI R5', 'LightCloud', 'morning', '100 crest L4 crest R3 60 crest L5 60 R4 80', 35900, 996,
    N_("Blind crests"), N_("Trusting what you cannot see"),
    N_("Three crests over corners. You cannot see the road behind them: commit on the notes."),
    N_("A crest hides the corner behind it. Your co-driver has told you which way it goes: place the car on the right side of the road before the top, so it lands pointing into the corner.")),
  // Alsace: tarmac, vineyards and villages
  broken(T(7, 'AlsaceS2Munster', 'Peugeot 306 Maxi', 'Clear', 'midday', 'L3 into R3 into L4 into R2 60 L4 80 R3 80', 31100, 764,
    N_("A sick gearbox"), N_("Nursing a sick gearbox"),
    N_("The 306's gearbox is damaged before you start. Six tarmac corners: change gear as little as you can and keep the flow."),
    N_("A damaged gearbox is slow to shift and can miss a gear. Pick one gear for a group of corners and stay in it, use the engine's range instead of the lever, and shift calmly when you must, never mid-corner. A smooth line costs fewer changes than a busy one.")),
    { GearBox: 40 }),
  T(8, 'AlsaceS4Saverne', 'Subaru Impreza S3', 'LightRain', 'afternoon', 'R4 L3 60 R2 tightens 60 L4 60 R5 80', 33800, 890,
    N_("Grip in the wet"), N_("Finding the grip"),
    N_("Five corners on wet tarmac. Find the grip and stay on it."),
    N_("Wet tarmac grips best where cars have driven: the dark, clean line. Painted lines, kerbs and the dirty edges are like ice. Brake on the clean line, turn gently, and be patient with the power.")),
  T(9, 'AlsaceS2Munster', 'Hyundai i20 N Rally2', 'Clear', 'morning', '220 R1 100 L2 120 R4 80', 30300, 782,
    N_("Late apex"), N_("Slow corners, fast straights"),
    N_("Hairpins between long straights on tarmac. Late apex every time."),
    N_("A late apex means turning in later and more sharply, so the car points down the next straight sooner and you can accelerate earlier. Between two straights, it is always the faster way.")),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS1Vargasen', 'VW Polo GTI R5', 'LightSnow', 'morning', '140 L5 short into R1 120 L4 80', 25700, 610,
    N_("Flick into a hairpin"), N_("The Scandinavian flick"),
    N_("A short left, then straight into a hairpin right on snow. Flick left to swing in."),
    N_("A flick before a hairpin swings the car round before you reach it. Steer left briefly, lift so the rear goes light, then turn right hard: the rear swings out and the car points round the hairpin. Back on the power as it rotates, or it keeps spinning.")),
  T(11, 'SwedenS3Fredriksberg', 'Lancia Delta HF Integrale Evo', 'Clear', 'midday', 'R6 L6 R5 crest L5 R6 80', 44600, 1572,
    N_("Speed on snow"), N_("Trusting studs"),
    N_("Fast corners on snow in the Integrale. Studded tyres grip more than you think."),
    N_("Studs bite into ice and hard-packed snow. On fast Swedish roads you can take far more speed than it seems: keep the car in a slight slide, power on, and use the banks.")),
  T(12, 'SwedenS1Vargasen', 'Subaru Impreza S3', 'HeavySnow', 'afternoon', 'R3 60 L3 long 60 R4 into L4 60 R3 80', 34500, 770,
    N_("Fresh snow"), N_("Deep snow"),
    N_("Corners in heavy snow. The grip is less and the line is hidden."),
    N_("Fresh snow covers the line and the grip. Brake earlier, keep the wheels in the tracks where they are, and expect the car to slide wider than on hard snow.")),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Peugeot 208 Rally4', 'LightSnow', 'midday', '80 R2 60 L3 tightens 60 R3 60 L4 80', 36000, 680,
    N_("Snow on tarmac"), N_("Rally4 in the snow"),
    N_("Four corners on a snowy mountain road. Slow down early, turn gently."),
    N_("Snow on tarmac is slippery in a way gravel never is: the car slides and keeps sliding. Brake well before the corner and in a straight line, then turn in smoothly. The Rally4 is light; it will turn if you are patient.")),
  T(14, 'MonteCarloS1Bollene', 'Hyundai i20 N Rally2', 'HeavyRain', 'evening', 'L4 R3 into L3 80 R2 60 L4 long 60 R5 60', 42600, 1014,
    N_("Night rain"), N_("Rain in the dark"),
    N_("Six corners in heavy rain at night. Lights, notes and patience."),
    N_("In the dark the headlights show only the road ahead, not the corner's exit. Drive the notes, brake earlier than you would by day, and never brake while turning on wet tarmac.")),
  T(15, 'MonteCarloS1Bollene', 'Lancia Delta HF Integrale Evo', 'Clear', 'afternoon', 'R5 L4 into R3 tightens 60 crest L5 R2 60 L1 80 R4 opens 60', 43600, 1206,
    N_("National final"), N_("Everything at national pace"),
    N_("A corner that tightens, a crest, a hairpin and a fast exit in the Integrale."),
    N_("The last test of the National licence: all you have learned in one flowing test. Commit where it is fast, be precise where it is slow, and keep it clean: a respawn doesn't count.")),
];

const CONTINENTAL = [
  // Wales: gravel in the forest
  T(1, 'WalesS3HafrenNorth', 'Lancia Delta S4', 'LightCloud', 'morning', 'L5 R4 80 L3 into R4 long 100 L5 R4 tightens 80 L4 100', 48600, 1392,
    N_("Group B power"), N_("Managing power"),
    N_("Seven corners in the Delta S4 on gravel. More power than grip: use your right foot carefully."),
    N_("A Group B car has far more power than its tyres can use on gravel. Full throttle out of a slow corner just spins the wheels. Squeeze the power in as the car straightens, and be ready for a lot of speed on every straight.")),
  T(2, 'WalesS4HafrenSouth', 'Audi Quattro Gr4', 'LightRain', 'midday', 'R3 60 L3 long 60 R2 80 L4 tightens 60 R4 into L3 80 R5 80', 49300, 1174,
    N_("Quattro understeer"), N_("A heavy nose"),
    N_("Seven corners in the wet in the Audi Quattro. Get it turned before you power on."),
    N_("The Quattro carries its engine ahead of the front axle: it wants to go straight. Brake earlier, get the car turned in with a lift or a touch of left foot, and only then go to full power. Power too early and it ploughs wide.")),
  T(3, 'WalesS3HafrenNorth', 'Lancia Stratos HF', 'LightFog', 'afternoon', 'R4 into L4 into R3 60 L5 crest R4 80 L3 into R3 60 L5 80', 49000, 1292,
    N_("The Stratos on gravel"), N_("A short, nervous car"),
    N_("Linked corners in fog in the Lancia Stratos. Small inputs: it turns at once."),
    N_("The Stratos has a very short wheelbase: it rotates quickly and slides suddenly. Steer less than you think, catch slides early and keep the throttle steady through corners. Calm hands are fast hands.")),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Lancia Rally 037 Evo2', 'Clear', 'midday', 'L4 R5 crest L3 tightens 60 R4 long 100 L2 80 R5 L4 100', 55500, 1444,
    N_("Rear drive at full power"), N_("The 037"),
    N_("Seven corners in the Lancia 037 on rough gravel. Rear-wheel drive, Group B power."),
    N_("The 037 was the last rear-wheel-drive car to win the world title. It needs a gentle right foot: let the rear slide a little to point the car, then drive straight. Too much angle and the car stops going forward.")),
  broken(T(5, 'GreeceS3Elatia', 'Citroen Xsara WRC', 'Clear', 'afternoon', '260 R2 80 L5 R4 60 L3 80 R5 L5 crest R4 100', 60100, 1650,
    N_("Running hot"), N_("Keeping a hot engine alive"),
    N_("The Xsara's radiator is damaged before you start, in the Greek heat. A long straight into a 2, then fast corners: get it to the end."),
    N_("A broken radiator lets the engine run hot, and a hot engine loses power. The longer you hold it at the top of the revs, the worse it gets. Shift a little earlier, lift where it costs nothing, and save the engine for the parts of the road where power matters.")),
    { Radiator: 30 }),
  T(6, 'GreeceS3Elatia', 'Lancia Delta S4 Evo2 Italtecnica', 'LightCloud', 'morning', '80 crest R6 crest L5 crest R6 60 L3 80 R5 crest L5 100', 53300, 1860,
    N_("Big jumps"), N_("Jumps at speed"),
    N_("Crests over fast corners in the Delta S4 Evo2. Land straight, then turn."),
    N_("At Group S speed a crest is a jump. Get the car straight before the take-off, keep the throttle steady in the air, and only steer once the car has landed. Landing sideways costs seconds, or the car.")),
  // Alsace: tarmac, vineyards and villages
  T(7, 'AlsaceS2Munster', 'Lancia Rally 037 Evo2', 'Clear', 'midday', 'R3 into L3 60 R4 long L2 60 R4 into L5 80 R2 60 L4 100', 46600, 1290,
    N_("The 037 on tarmac"), N_("Rear drive on tarmac"),
    N_("Eight tarmac corners in the 037. A tidy line, the rear just under control."),
    N_("On tarmac a rear-wheel-drive Group B car is precise but can snap. Brake late and straight, turn in smoothly and feed the power in progressively. A little slide is fine; a big one is slow.")),
  T(8, 'AlsaceS4Saverne', 'Peugeot 206 WRC', 'HeavyRain', 'evening', 'L4 R3 60 L2 tightens 80 R4 long 60 L3 into R3 80 L5 80', 47800, 1176,
    N_("WRC in heavy rain"), N_("Rain at night on tarmac"),
    N_("Seven corners in heavy rain at night in the 206 WRC. Brake early, turn gently."),
    N_("A modern WRC car is quick in the dry but on wet tarmac at night the grip is low and hard to read. Brake earlier, carry less speed into corners and more out of them, and keep the steering smooth.")),
  T(9, 'AlsaceS2Munster', 'Lancia Stratos HF', 'Clear', 'afternoon', '120 R1 120 L4 into R4 60 L2 100 R5 L3 80', 41300, 1116,
    N_("The Stratos on tarmac"), N_("Hairpin and quick corners"),
    N_("A hairpin, then quick corners in the Stratos. Precision on tarmac."),
    N_("The Stratos turns sharply: on tarmac that's an advantage. Brake late and straight into the hairpin, turn in tightly, and use its agility in the quick corners after. Don't let the rear overtake the front.")),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS1Vargasen', 'Audi Quattro Gr4', 'Clear', 'morning', 'R5 L4 into R4 60 L3 long 60 R5 into L5 80 R3 80', 49700, 1278,
    N_("The Quattro on snow"), N_("Four-wheel drive on snow"),
    N_("Fast corners on snow in the Quattro. Pendulum the heavy car into each corner."),
    N_("On snow the Quattro's grip from four driven wheels is an advantage, but its weight pushes it wide. Lift or flick to rotate it before each corner, then all four wheels pull it out.")),
  T(11, 'SwedenS3Fredriksberg', 'Lancia Delta S4', 'LightSnow', 'midday', 'L6 R5 short into L2 long 120 R5 L5 short into R2 100 L5 80', 52700, 1444,
    N_("Flicks at Group B speed"), N_("The Scandinavian flick at speed"),
    N_("Two Scandinavian flicks into long hairpins in the Delta S4 on snow."),
    N_("At Group B speed the flick has to start earlier: the car swings further and faster. Flick, catch the swing with the throttle, and hold the slide round the hairpin. Two in one test: the second one is set up by how cleanly you leave the first.")),
  T(12, 'SwedenS1Vargasen', 'Peugeot 206 WRC', 'HeavyCloud', 'afternoon', 'R6 L6 R5 L5 crest R6 L6 crest R5 L4 100', 65500, 2328,
    N_("Flat on ice"), N_("Commitment at speed"),
    N_("A long flat-out run on ice in the 206 WRC. Keep your foot in."),
    N_("Long, fast and on ice: it's all about trust. Don't lift for the crests, keep the car on a slight angle, and let the banks catch a mistake. The more you hesitate, the more the car slides.")),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Lancia Stratos HF', 'LightSnow', 'evening', '60 L2 60 R3 tightens 60 L1 80 R4 L3 into R4 60 L4 80', 55100, 1030,
    N_("Monte at night"), N_("Snow in the dark"),
    N_("Hairpins and corners in the snow at night in the Stratos."),
    N_("Monte Carlo at night in the snow: the hardest Monte there is. Light, nervous car, no grip, short sight. Respect the hairpins, brake early and in a straight line, and drive the notes.")),
  T(14, 'MonteCarloS1Bollene', 'Citroen Xsara WRC', 'LightRain', 'morning', 'R4 L3 into R4 60 L2 80 R3 opens 100 L4 into R3 60 L5 100', 46900, 1256,
    N_("Changing grip"), N_("Damp tarmac"),
    N_("Eight corners on damp tarmac in the Xsara WRC. The grip changes all the time."),
    N_("On a damp road some corners are almost dry, some wet. Brake a little early, feel the grip on turn-in, and adjust. Commit only when you know the grip is there.")),
  T(15, 'MonteCarloS1Bollene', 'Lancia Delta S4 Evo2 Italtecnica', 'Clear', 'afternoon', 'L5 R4 into L3 tightens 60 crest R5 L2 60 R1 100 L4 opens 140 R5 crest L4 100', 57000, 1778,
    N_("Continental final"), N_("Everything at Group S pace"),
    N_("Nine corners, crests and a hairpin in the Delta S4 Evo2. Clean and fast."),
    N_("The last test of the Continental licence: the fastest car, a long flowing road, crests and a hairpin. Use everything you learned, and drive it clean: one respawn and the run doesn't count.")),
];

const WORLD = [
  // Wales: gravel in the forest
  T(1, 'WalesS4HafrenSouth', 'Citroen Xsara WRC', 'Storm', 'evening', 'R5 L4 into R4 60 L3 long 60 R5 L5 crest R3 tightens 80 L4 into R4 80 L5 100', 71300, 1892,
    N_("The storm"), N_("Driving in a storm"),
    N_("Ten corners in a storm at dusk in the Xsara WRC. Rain, wind, little light."),
    N_("In a storm the grip and the view are both at their worst. Drive within what you can see and what the notes tell you, keep every input smooth, and finish clean: a world-class time comes from no mistakes, not from risk.")),
  T(2, 'WalesS3HafrenNorth', 'Lancia Delta S4 Evo2 Italtecnica', 'HeavyFog', 'morning', 'L5 R5 into L4 60 R4 long L3 80 R5 crest L5 R4 tightens 60 L3 80 R5 100', 70500, 2022,
    N_("Blind in fog"), N_("Fog at Group S speed"),
    N_("Ten corners in thick fog in the Delta S4 Evo2. You see 30 metres; the car does 200."),
    N_("Thick fog at Group S speed is only possible on the notes. Trust every call, set the car up early for each corner and do not brake for what looks scary; brake for what the notes say.")),
  T(3, 'WalesS4HafrenSouth', 'Fiat 131 Abarth', 'HeavyRain', 'afternoon', 'L4 R3 into L3 60 R2 80 L4 long 60 R3 into L4 60 R2 tightens 80 L4 100', 62200, 1364,
    N_("Rear drive in the mud"), N_("Rear-wheel drive in heavy rain"),
    N_("Nine corners in heavy rain in the Fiat 131. Mud, puddles, rear-wheel drive."),
    N_("In the mud a rear-wheel-drive car slides on the slightest provocation. Short-shift, steer with the throttle, keep the car straight in the puddles. Patience is speed.")),
  // Greece: rough, rocky gravel in the heat
  T(4, 'GreeceS3Elatia', 'Peugeot 206 WRC', 'Clear', 'midday', 'R6 L5 crest R6 L5 R5 crest L6 R4 80 L5 R5 crest L6 R4 100', 84300, 2990,
    N_("Flat-out gravel"), N_("Total commitment"),
    N_("Eleven fast corners and crests in the 206 WRC. A world-class road at world-class pace."),
    N_("Fast Greek gravel: 5s and 6s, crests, almost no braking. Hold the throttle, place the car before each crest, and stay calm. The time is made in the corners you don't lift for.")),
  T(5, 'GreeceS3Elatia', 'Lancia Stratos HF', 'Storm', 'afternoon', 'R4 L3 into R4 60 L4 tightens 60 R5 crest L4 80 R3 into L3 80 R4 long 100', 65600, 1528,
    N_("Rough and wet"), N_("The Stratos in a storm"),
    N_("Nine corners in a storm in the Stratos on rough gravel."),
    N_("Rough rocky gravel, a storm and a nervous car. Keep the car straight on the bumps, brake gently, and catch the rear early. A world-class drive is a calm one.")),
  T(6, 'GreeceS3Elatia', 'Lancia Delta S4', 'Clear', 'morning', '100 crest R6 crest L6 crest R5 80 L3 crest R5 crest L5 60 R2 80 L5 crest R6 100', 78200, 2688,
    N_("Jumps at 200"), N_("Big air"),
    N_("Crests, crests and more crests in the Delta S4 on fast gravel."),
    N_("Every crest at Group B speed is a jump. Straight before take-off, steady throttle in the air, land and only then turn. Seven jumps: a crooked landing on any one costs the test.")),
  // Alsace: tarmac, vineyards and villages
  T(7, 'AlsaceS4Saverne', 'Lancia Delta S4 Evo2 Italtecnica', 'LightRain', 'evening', 'R4 L3 into R3 60 L2 100 R4 long L4 60 R3 tightens 80 L5 R4 into L3 100', 60000, 1562,
    N_("Group S in the wet"), N_("The S4 Evo2 on wet tarmac"),
    N_("Ten corners on wet tarmac at night in the Delta S4 Evo2."),
    N_("On wet tarmac 500 horsepower is a lot. Squeeze the power, short-shift, and keep the car straight. Brake earlier than you want and carry speed in the faster corners.")),
  T(8, 'AlsaceS2Munster', 'Citroen Xsara WRC', 'HeavyFog', 'midday', 'L3 into R3 into L4 60 R2 100 L4 long R4 60 L3 tightens 60 R5 L4 into R4 100', 54500, 1542,
    N_("Fog on tarmac"), N_("Precision in the fog"),
    N_("Ten tarmac corners in thick fog in the Xsara WRC."),
    N_("In thick fog tarmac corners come up suddenly, and there is no room to slide. Drive the notes, place the car precisely, and use your braking marks: you won't see the apex until you are there.")),
  broken(T(9, 'AlsaceS4Saverne', 'Lancia Rally 037 Evo2', 'HeavyRain', 'afternoon', 'R3 60 L3 long 80 R2 100 L4 into R3 60 L4 tightens 80 R5 L4 100', 60300, 1376,
    N_("Bring it home"), N_("Nursing a hurt car home"),
    N_("The 037 is hurt all over before you start: engine, gearbox and radiator. Eight corners in heavy rain on tarmac: bring it home fast."),
    N_("The last stage of a hard day: the car is damaged and the road is wet. Gentle on the power, early and calm with the gears, straight on the brakes. A broken car rewards a tidy driver: every slide, every missed shift and every minute at full revs costs you more than it would in a healthy car.")),
    { Engine: 55, GearBox: 50, Radiator: 45 }),
  // Sweden: snow and ice, the banks of snow
  T(10, 'SwedenS3Fredriksberg', 'Lancia Rally 037 Evo2', 'Blizzard', 'morning', 'R4 L4 into R4 60 L3 long 60 R5 L4 tightens 80 R4 into L4 80 R5 100', 66100, 1594,
    N_("Blizzard"), N_("Rear drive in a blizzard"),
    N_("Nine corners in a blizzard in the 037 on snow."),
    N_("Little grip, little view, rear-wheel drive. Use the banks, flick into the slow corners, and steer with the throttle. The notes are your eyes.")),
  T(11, 'SwedenS1Vargasen', 'Lancia Delta S4 Evo2 Italtecnica', 'Clear', 'midday', 'L6 R5 short into L2 long 100 R6 L5 short into R2 long 100 L6 R5 short into L3 100 R5 120', 73500, 2194,
    N_("Pendulum"), N_("Three Scandinavian flicks"),
    N_("Three Scandinavian flicks into long corners, at Group S speed on snow."),
    N_("Three flicks in one test. Start each flick early, catch the swing with the power and hold the slide round the corner. The rhythm of the flicks is the rhythm of the test.")),
  T(12, 'SwedenS3Fredriksberg', 'Citroen Xsara WRC', 'HeavySnow', 'evening', 'R5 L5 into R4 60 L4 long 60 R5 crest L5 R3 tightens 80 L4 into R4 100 L5 100', 72900, 2042,
    N_("Night snow"), N_("Snow in the dark at WRC pace"),
    N_("Ten corners on snow at night in the Xsara WRC."),
    N_("Snow at night: the banks reflect the light, the road is white on white. Drive the notes, commit on the fast parts and keep the car tidy where it is slow.")),
  // Monte Carlo: mountain tarmac
  T(13, 'MonteCarloS1Bollene', 'Lancia Delta S4', 'HeavySnow', 'midday', '60 L2 60 R3 tightens 60 L1 60 R4 L3 into R3 60 L2 80 R4 long 100', 68000, 1206,
    N_("Snow on the col"), N_("Group B on snowy tarmac"),
    N_("Hairpins on a snowy col in the Delta S4. Enormous power, almost no grip."),
    N_("The worst combination: a Group B car on a snowy mountain road. Brake very early, turn gently, and barely touch the power until the car is straight. One spin and the test is over.")),
  T(14, 'MonteCarloS1Bollene', 'Mini Cooper S 1275', 'Blizzard', 'evening', 'L3 60 R2 60 L1 60 R3 into L3 60 R1 80 L4 80', 70800, 934,
    N_("Small car, big weather"), N_("The Mini in a blizzard"),
    N_("Hairpins in a blizzard at night in the Mini."),
    N_("The Mini has little power and less weight: in a blizzard it is pushed around by every rut. Keep momentum, flick it into the hairpins, and never lose the front. A test of patience.")),
  T(15, 'MonteCarloS1Bollene', 'Lancia Delta S4 Evo2 Italtecnica', 'LightRain', 'evening', 'R5 L4 into R3 tightens 60 crest L5 R2 60 L1 100 R4 opens 140 L5 crest R4 80 L3 into R3 60 L2 80 R5 120', 87100, 2386,
    N_("World final"), N_("Everything, at the very top"),
    N_("Thirteen corners, crests and a hairpin on wet tarmac at night in the Delta S4 Evo2."),
    N_("The last test of all: the fastest car, the longest road, the worst conditions. Everything from Rookie to here, at once. Drive it clean: only a perfect run is world class.")),
];

export const LICENCES = [
  { id: 'rookie', name: N_('Rookie'), about: N_("Your first licence. Fifteen short stages in five countries, each one teaching one thing: braking, the notes, hairpins, crests, rhythm, snow, rain. A medal on all fifteen earns the licence; gold on all fifteen, the gold licence."),
    prefix: 'R', tests: ROOKIE },
  { id: 'club', name: N_('Club'), about: N_("Club rallies: rear-wheel drive, the handbrake, fog, and the Scandinavian flick. Fifteen tests of 20 to 35 seconds. A medal on all fifteen earns the licence; gold on all fifteen, the gold licence."),
    prefix: 'C', tests: CLUB },
  { id: 'national', name: N_('National'), about: N_("National championship pace: Rally2 and Group A cars, heavy rain, fog, night and snow. Fifteen tests of 25 to 45 seconds. A medal on all fifteen earns the licence; gold on all fifteen, the gold licence."),
    prefix: 'N', tests: NATIONAL },
  { id: 'continental', name: N_('Continental'), about: N_("Continental rounds: the legends of Group B and the WRC cars, on the fastest roads. Fifteen tests of 40 to 65 seconds. A medal on all fifteen earns the licence; gold on all fifteen, the gold licence."),
    prefix: 'E', tests: CONTINENTAL },
  { id: 'world', name: N_('World'), about: N_("World class: the hardest roads, the worst weather, the fastest cars. Fifteen tests of up to 90 seconds. A medal on all fifteen earns the licence; gold on all fifteen, the gold licence."),
    prefix: 'W', tests: WORLD },
];

/** 'rookie-03' -> {licence, test}, else null. */
export function testOf(id, soon = LC.soon) {
  const m = String(id || '').match(/^([a-z]+)-(\d{2})$/);
  if (!m) return null;
  const lic = LICENCES.find((l) => l.id === m[1] && !soon.has(l.id));   // (one coming soon: none of its tests yet)
  const t = lic && lic.tests.find((x) => x.n === +m[2]);
  return t ? { licence: lic, test: t } : null;
}
export const testId = (lic, t) => `${lic.id}-${String(t.n).padStart(2, '0')}`;
for (const lic of LICENCES) for (const t of lic.tests) t.tune = LC.tune[testId(lic, t)] || 1;
export const isLcId = (cid) => /^lc:[a-z]+-\d{2}$/.test(String(cid || ''));

/** FNV-1a 32-bit of the text (UTF-8), upper-case hex: the remixer's _fnv_tag. */
export function fnvTag(text) {
  let h = 0x811c9dc5;
  for (const b of new TextEncoder().encode(text)) h = Math.imul(h ^ b, 0x01000193) >>> 0;
  return h.toString(16).toUpperCase().padStart(8, '0');
}

/** The test's stage as the remixer and the game name it (cli.py _own_name / display_name): its level, its forward
 *  variant (the stage id in the save), and the start of its name in the game's telemetry. */
export function stageNames(t) {
  const lv = levelOf(t.level);
  const short = String(t.level).replace(/^[A-Z][a-z]+(?:[A-Z][a-z]+)?S\d+/, '');
  const level = `SGN${fnvTag(t.notes.toLowerCase().split(/\s+/).filter(Boolean).join(' '))}${short}`;
  return { level, stageId: level + 'FullForward',
    trackPrefix: `${lv ? lv.rally : ''} ${lv ? lv.name : short} · from pacenotes`.slice(0, 32) };
}

/** The model's time start line to finish line (ms): the section's (t.gold, a flying start) with the standing start
 *  and the road between the lines and the section at its average speed; times the test's tune (LC.tune: real runs). */
export const stageMs = (t) => Math.round((t.gold + LC.launchMs + (t.m ? Math.round(LC.lineM * t.gold / t.m) : 0)) * (t.tune || 1));

/** Its medal times (ms start to finish, to 0.1 s): {gold, silver, bronze}. */
export function medalTimes(t) {
  const at = (k) => Math.round(stageMs(t) * LC[k] / 100) * 100;
  return { gold: at('gold'), silver: at('silver'), bronze: at('bronze') };
}

/** The app makes the tests with a build that times them start to finish (LC.stageTimed). */
export const stageTimed = (req) => LC.stageTimed.includes(buildFor(req));

/** A run's time on the test's section (ms): the clock where its trace crossed the section's start and end on the
 *  stage's route (the first app's), or null (no route or section yet, or the trace never got there). */
export function sectionTime(trace, stage) {
  if (!stage || !stage.route || stage.section_from == null || !Array.isArray(trace) || trace.length < 4) return null;
  let pts;
  try { pts = JSON.parse(stage.route); } catch { return null; }
  if (!Array.isArray(pts) || pts.length < 10) return null;
  const L = stage.length_m;
  const [a, b] = timesAt(trace, { points: pts }, [stage.section_from / L, stage.section_to / L], 0);
  return a != null && b != null && b > a ? b - a : null;
}
export const medalOf = (times, ms) => (!times || ms == null ? null : MEDALS.find((m) => ms <= times[m]) || null);

/** A test as the app drives it (a time trial stage's shape: timetrial.js stageOut) and the pages show it. */
/** The remixer an app makes the tests with: the newest of LC.build and LC.older it can fetch (X-ACR-Remixers), else
 * LC.remixer. */
export function buildFor(req) {
  const known = String((req && req.headers && req.headers.get('X-ACR-Remixers')) || '').split(',').map((x) => x.trim());
  return [LC.build, ...LC.older].find((v) => known.includes(v)) || LC.remixer;
}

/** The licences coming soon for this app: none for a test build or one from LC.openApp on that makes the tests with
 *  LC.build or LC.older, else LC.soon. deps: licencesApi's (appVersion, olderThan). */
/** A request from the website: neither the app's version nor its remixers (X-ACR-Remixers). */
const isSite = (req, deps) => !(deps && deps.appVersion && deps.appVersion(req)) && !(req && req.headers && req.headers.get('X-ACR-Remixers'));
export function soonFor(req, deps) {
  const v = deps && deps.appVersion ? deps.appVersion(req) : null;
  // (an app that times only the section: every licence coming soon, update first (LC.stageTimed); the website, no app,
  // as before)
  if (v && !stageTimed(req)) return new Set(LICENCES.map((l) => l.id));
  // the website (no app): as the newest public app sees them (the user, 14 Dec 2026, 0.2.16 out: "the licences should
  // already be open for outside of rookies"; it showed Club to World as coming soon)
  if (isSite(req, deps)) return LC.openApp ? new Set() : LC.soon;
  const test = /^\d+\.\d+\.\d+\.\d+$/.test(v || '');
  if (LC.openApp && v && (test || !deps.olderThan(v, LC.openApp)) && buildFor(req) !== LC.remixer) return new Set();
  return LC.soon;
}

export function testOut(lic, t, stage, mine, version = LC.remixer) {
  const car = carByName(t.car), lv = levelOf(t.level) || {}, names = stageNames(t), id = testId(lic, t);
  const lengthM = stage ? stage.length_m : null;
  const medals = medalTimes(t);
  return {
    id: `lc:${id}`, test: id, licence: lic.id, no: t.n, code: `${lic.prefix}${t.n}`, kind: 'licence',
    title: t.title, focus: t.focus, objective: t.objective, learn: t.learn, notes: t.notes,
    name: t.title, track: names.trackPrefix, trackPrefix: names.trackPrefix, rally: lv.rally || null, stageName: lv.name || t.level,
    surface: SURFACE[lv.rally] || 'Gravel', menuName: `${lic.prefix}${t.n} · ${t.title}`, stageId: names.stageId,
    remix: { level: t.level, notes: t.notes, version, name: names.level, stageId: names.stageId },
    car: t.car, carId: car ? car.id : null, carClass: car ? car.cls : null,
    carAliases: car ? [car.telemetry, ...(car.aliases || [])].filter(Boolean) : [],
    ...describe(t.weather, t.time),
    // (a Single Rally Stage since 11 Dec 2026, the user: "when after finish, it would be nice to restart it. With rally
    // weekend there is no way to restart": the game's own RESTART for another go, another test picked in its menu
    // without a restart of the game; the time is the section's, from the trace, so the game's saved result isn't needed)
    mode: 'single', weekend: WEEKEND_RULES, penaltyMs: 0, damage: t.damage || null,
    lengthM, sectionM: t.m, section: stage && stage.section_from != null ? [stage.section_from, stage.section_to] : null,
    // (timed start to finish from LC.build on: the length timed, the section and the road to its lines)
    timing: 'stage', timedM: t.m + LC.lineM,
    medals,
    me: mine ? { bestMs: mine.total_ms, runs: mine.runs, medal: medalOf(medals, mine.total_ms) } : null,
  };
}

// (a test's stage as made by the remixer the tests are made with now, LC.remixer: another version makes another road of
// the same notes, so a new version's stages are sent again by the first app that makes them, 11 Dec 2026)
const stagesOf = async (env) => new Map(((await env.DB.prepare('SELECT test, length_m, section_from, section_to FROM lc_stages WHERE remixer = ?')
  .bind(LC.remixer).all()).results || [])
  .map((r) => [r.test, r]));

async function overview(env, me, version = LC.remixer, soonNow = LC.soon) {
  const stages = await stagesOf(env);
  const mine = me ? new Map(((await env.DB.prepare('SELECT test, total_ms, runs FROM lc_runs WHERE steam_id = ?')
    .bind(me.steam_id).all()).results || []).map((r) => [r.test, r])) : new Map();
  const counts = new Map(((await env.DB.prepare('SELECT test, COUNT(*) AS n FROM lc_runs GROUP BY test').all()).results || [])
    .map((r) => [r.test, r.n]));
  // (an app that can fetch neither LC.build nor LC.older sees what it saw before 12 Dec 2026: Rookie only, the rest coming
  // soon; with the old remixer the tests on Bollene, Elatia, Vargasen... don't start or finish)
  // (and an app that can't make them timed start to finish: all coming soon, soonFor)
  const soon = version !== LC.remixer ? soonNow : new Set([...soonNow, ...LC.soon, 'club', 'national', 'continental', 'world']);
  let open = true;
  const licences = LICENCES.map((lic) => {
    if (soon.has(lic.id)) {                // (coming soon: its name and words, no tests; the ones after it closed too)
      open = false;
      return { id: lic.id, name: lic.name, about: lic.about, open: false, comingSoon: true, earned: false, gold: false,
        passed: 0, medalled: 0, golds: 0, total: lic.tests.length, tests: [] };
    }
    const tests = lic.tests.map((t) => {
      const o = testOut(lic, t, stages.get(testId(lic, t)), mine.get(testId(lic, t)), version);
      o.drivers = counts.get(o.test) || 0;
      return o;
    });
    const medalled = tests.filter((x) => x.me && x.me.medal).length;
    const golds = tests.filter((x) => x.me && x.me.medal === 'gold').length;
    const earned = tests.length > 0 && medalled === tests.length;   // (a medal on every test; gold on all: the gold licence)
    // (every licence's tests open to drive, earned or not: the user, 12 Dec 2026: "Make all 75 tests available, not just
    // rookie"; a licence is still earned with a medal on each of its own tests)
    const out = { id: lic.id, name: lic.name, about: lic.about, open: open && tests.length > 0, comingSoon: !tests.length,
      earned, gold: earned && golds === tests.length, passed: medalled, medalled, golds, total: tests.length, tests };
    return out;
  });
  return { licences, remixer: version, signedIn: !!me, medals: { gold: LC.gold, silver: LC.silver, bronze: LC.bronze } };
}

/** A driver's medals and licences (CAREER: a tier's licence to race in it, src/career.js): {golds: Map test -> when its
 *  best run (a gold) was sent, earned: Map licence id -> when its last medal came (a medal on every test), gold: Map
 *  licence id -> the same, gold on every test, progress: Map licence id -> {medalled, golds, total}}. */
export async function licenceHoldings(env, sid) {
  return holdingsOf((await env.DB.prepare('SELECT test, total_ms, at FROM lc_runs WHERE steam_id = ?').bind(sid).all()).results || []);
}
/** Many drivers' licences earned, in one query (a season's end): Map sid -> Set(licence ids). */
export async function licencesEarned(env, sids) {
  if (!sids.length) return new Map();
  const by = new Map(sids.map((x) => [x, []]));
  const { results } = await env.DB.prepare('SELECT steam_id, test, total_ms, at FROM lc_runs WHERE steam_id IN (SELECT value FROM json_each(?))')
    .bind(JSON.stringify(sids)).all();
  for (const r of results || []) if (by.has(r.steam_id)) by.get(r.steam_id).push(r);
  return new Map([...by].map(([x, rows]) => [x, new Set(holdingsOf(rows).earned.keys())]));
}
/** A driver's licence for their page (the app's PROFILE, the website's /d/<sid>; the user, 11 Dec 2026: "space to show
 *  current licence"): the highest earned (a medal on every test), whether in gold, and how far into the next.
 *  -> {id, name, gold, tier (1-5, 0: none yet), next: {id, name, medalled, golds, total} or null}. */
export async function licenceOf(env, sid) {
  return licenceFrom(await licenceHoldings(env, sid));
}
export function licenceFrom(h) {
  let held = null, next = null;
  LICENCES.forEach((lic, i) => {
    if (h.earned.has(lic.id)) held = { id: lic.id, name: lic.name, gold: h.gold.has(lic.id), tier: i + 1 };
    // (the licence after Rookie too, once the public app has them all: LC.openApp)
    else if (!next && lic.tests.length && (LC.openApp || !LC.soon.has(lic.id))) next ={ id: lic.id, name: lic.name, ...h.progress.get(lic.id) };
  });
  return { ...(held || { id: null, name: null, gold: false, tier: 0 }), next };
}
/** licenceHoldings from a driver's lc_runs rows. */
export function holdingsOf(rows) {
  const runs = new Map(rows.map((r) => [r.test, r]));
  const golds = new Map(), earned = new Map(), gold = new Map(), progress = new Map();
  for (const lic of LICENCES) {
    let medalled = 0, nGold = 0, last = 0;
    for (const t of lic.tests) {
      const r = runs.get(testId(lic, t));
      const m = r ? medalOf(medalTimes(t), r.total_ms) : null;
      if (!m) continue;
      medalled++;
      last = Math.max(last, r.at);
      if (m === 'gold') { nGold++; golds.set(testId(lic, t), r.at); }
    }
    const total = lic.tests.length;
    progress.set(lic.id, { medalled, golds: nGold, total });
    if (total && medalled === total) earned.set(lic.id, last);
    if (total && nGold === total) gold.set(lic.id, last);
  }
  return { golds, earned, gold, progress };
}

async function buildBoard(env, id) {
  const { licence: lic, test: t } = testOf(id, new Set());     // (its caller checked it's open to this app)
  const medals = medalTimes(t);
  const { results } = await env.DB.prepare(`SELECT r.steam_id AS steamId, r.total_ms AS totalMs, r.clock_ms AS clockMs,
      r.resets, r.runs, r.at, r.splits, p.name, p.avatar, p.country, tm2.tag, tm2.color AS tagColor, tm2.tag_fmt AS tagFmt
    FROM lc_runs r JOIN players p ON p.steam_id = r.steam_id
      LEFT JOIN team_members tm ON tm.steam_id = r.steam_id LEFT JOIN teams tm2 ON tm2.id = tm.team_id
    WHERE r.test = ? AND p.banned = 0 ORDER BY r.total_ms, r.at`).bind(id).all();
  const lead = results[0];
  const entries = results.map((r, i) => ({
    steamId: r.steamId, name: r.name, avatar: r.avatar || null, country: r.country || null,
    ...(r.tag ? { look: { tag: { text: r.tag, color: r.tagColor, fmt: r.tagFmt || null } } } : {}),
    status: 'finished', rank: i + 1, totalMs: r.totalMs, clockMs: r.clockMs, resets: r.resets, runs: r.runs, at: r.at,
    gapMs: lead ? r.totalMs - lead.totalMs : null, medal: medalOf(medals, r.totalMs),
    splits: r.splits ? JSON.parse(r.splits) : null,
  }));
  return { test: id, code: `${lic.prefix}${t.n}`, title: t.title, medals, entries, drivers: entries.length, finished: entries.length };
}

/** My run: finished on the test's stage and car (the game's official result). Each driver's best stays. */
async function submit(req, env, me, now, deps) {
  const { json, err } = deps;
  let sub;
  try { sub = await req.json(); } catch { return err('bad json'); }
  const cid = String((sub && sub.challengeId) || '');
  if (!stageTimed(req)) return err('Update ACR DAILY: the licence tests are timed from the start line to the finish line now.', 426);
  const found = isLcId(cid) ? testOf(cid.slice(3), soonFor(req, deps)) : null;
  if (!found) return err('invalid run: not a licence test');
  const old = deps.tooOld(req, sub);
  if (old) return old;
  const { licence: lic, test: t } = found, id = testId(lic, t);
  const names = stageNames(t);
  const tr = String(sub.track || '');
  if (!(tr.length >= names.trackPrefix.length && tr.startsWith(names.trackPrefix)) || sub.car !== t.car) {
    return err('invalid: not this test\'s stage/car', 422);
  }
  const stage = await env.DB.prepare('SELECT length_m, route, section_from, section_to FROM lc_stages WHERE test = ? AND remixer = ?')
    .bind(id, LC.remixer).first();
  if (!stage) return err('this test\'s stage is not known yet: drive it again', 409);
  // (the game's official result when the app sends one; a Single Rally Stage's run has none: the app's own, the
  // game's clock start line to finish line)
  // (judged on the road the clock covers, the section and the 20 m to its lines, not the whole stage built: the run-up
  // before the start line and the road after the finish aren't driven against the clock)
  const v0 = validateRun(sub, { length: t.m + LC.lineM }, 0, !!(sub.official || sub.appTime));
  if (!v0.ok) return err('invalid: ' + v0.reason, 422);
  if (v0.status !== 'finished') return json({ ok: true, status: v0.status, counted: false });
  if (v0.resets) return json({ ok: true, status: 'finished', counted: false, reason: 'respawned' });
  // (the section driven, by the trace: the run went over the test's own road; and the clock no quicker than a car could
  // ever drive start to finish, 250 km/h on average)
  const sec = sectionTime(v0.trace, stage);
  const clock = v0.clockMs;
  if (sec == null || !(clock > 0) || clock < (t.m + LC.lineM) / (250 / 3.6) * 1000 || clock < sec) {
    return err('invalid: the timed section was not driven', 422);
  }
  const v = { ...v0, totalMs: clock, clockMs: clock };
  const had = await env.DB.prepare('SELECT total_ms FROM lc_runs WHERE test = ? AND steam_id = ?').bind(id, me.steam_id).first();
  const best = !had || v.totalMs < had.total_ms;
  const splits = null;
  await env.DB.prepare(`INSERT INTO lc_runs (test, steam_id, total_ms, clock_ms, resets, splits, app_version, at, runs)
      VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, 1)
      ON CONFLICT (test, steam_id) DO UPDATE SET runs = runs + 1,
        total_ms = CASE WHEN ?3 < total_ms THEN ?3 ELSE total_ms END,
        clock_ms = CASE WHEN ?3 < total_ms THEN ?4 ELSE clock_ms END,
        resets = CASE WHEN ?3 < total_ms THEN ?5 ELSE resets END,
        splits = CASE WHEN ?3 < total_ms THEN ?6 ELSE splits END,
        app_version = CASE WHEN ?3 < total_ms THEN ?7 ELSE app_version END,
        at = CASE WHEN ?3 < total_ms THEN ?8 ELSE at END`)
    .bind(id, me.steam_id, v.totalMs, v.clockMs ?? null, v.resets || 0, splits ? JSON.stringify(splits) : null,
      String(sub.appVersion || '').slice(0, 20), now).run();
  const b = await buildBoard(env, id);
  const mine = b.entries.find((e) => e.steamId === me.steam_id);
  return json({ ok: true, status: 'finished', counted: true, best, totalMs: v.totalMs, bestMs: mine ? mine.totalMs : v.totalMs,
    medal: medalOf(b.medals, v.totalMs), bestMedal: mine ? mine.medal : null, medals: b.medals,
    rank: mine ? mine.rank : null, drivers: b.drivers });
}

// The licences' words in the request's language (the app sends its own as Accept-Language; the website's page fetches
// with its cookie): each licence's name and about, each test's title, focus, objective, learn and its weather and time
// of day as shown (13 Dec 2026, the user: "Translate everything missing. Including the licence description stuff").
// Only what is shown: the rally, the stage's name, the track and its prefix, menuName, the stage id, the car and the
// remix spec stay as they are, the app matches the game's telemetry and menu with them (licences.py _make, judge.py),
// picks the rally's photo by it (ig_career.py) and the website its picture (licencespage.js SHOT).
const said = (s) => (typeof s === 'string' && s ? t(s) : s);
/** 'Afternoon (16:00)' in the language: its time of day said, the hour as it is. */
export const timeSaid = (s) => {
  const m = typeof s === 'string' ? s.match(/^(.+?) \((\d{1,2}:\d{2})\)$/) : null;
  return m ? `${t(m[1])} (${m[2]})` : said(s);
};
export function testWords(x) {
  if (!x || typeof x !== 'object') return x;
  for (const k of ['title', 'focus', 'objective', 'learn', 'weatherLabel']) if (k in x) x[k] = said(x[k]);
  if ('timeLabel' in x) x.timeLabel = timeSaid(x.timeLabel);
  return x;
}
export function licenceWords(j) {
  for (const l of (j && j.licences) || []) {
    l.name = said(l.name);
    l.about = said(l.about);
    for (const x of l.tests || []) testWords(x);
  }
  if (j && typeof j.title === 'string' && Array.isArray(j.entries)) j.title = said(j.title);   // (a test's board)
  return j;
}
registerData(/^\/api\/licences(\/board)?$/, licenceWords);
// (a driver's licence on their page: its name)
registerData(/^\/api\/drivers\/[^/]+$/, (j) => {
  const l = j && j.licence;
  if (l && typeof l === 'object') {
    l.name = said(l.name);
    if (l.next && typeof l.next === 'object') l.next.name = said(l.next.name);
  }
});

/** /api/licences...: a Response, or null when the path isn't one. deps: as the time trial's (index.js ttDeps). */
export async function licencesApi(req, env, path, url, me, sameOrigin, now, deps) {
  if (path !== '/api/licences' && !path.startsWith('/api/licences/')) return null;
  const { json, err } = deps;
  const post = req.method === 'POST';
  const soon = soonFor(req, deps);
  // (the website, no app: the tests as LC.build makes them, see soonFor)
  if (path === '/api/licences' && !post) return json(await overview(env, me, isSite(req, deps) && LC.openApp ? LC.build : buildFor(req), soon));
  if (path === '/api/licences/board' && !post) {
    const id = url.searchParams.get('test');
    if (!testOf(id, soon)) return err('no such test', 404);
    return json(await buildBoard(env, id));
  }
  if (!post) return err('not found', 404);
  if (!me) return err('sign in first', 401);
  if (!sameOrigin) return err('forbidden', 403);
  if (path === '/api/licences/route') {
    let b;
    try { b = await req.json(); } catch { return err('bad json'); }
    if (!testOf(b && b.test, soon)) return err('no such test', 404);
    const pts = Array.isArray(b.route) ? b.route.filter((p) => Array.isArray(p) && p.length >= 2 && p.every(Number.isFinite)) : [];
    const len = Math.round(Number(b.lengthM));
    const sec = Array.isArray(b.section) ? b.section.map(Number) : [];
    if (pts.length < 10 || pts.length > 5000 || !(len >= 300 && len <= 8000)) return err('bad route');
    if (sec.length !== 2 || !(sec[0] >= 0 && sec[1] > sec[0] + 50 && sec[1] <= len)) return err('bad section');
    // (the first app's stays, so it must be the stage the notes make: its timed section the notes' own length, the
    // remixer's 2 m short of it, and its centre line as long as it says; else one app could set a short section for
    // everyone. 75 tests built on 12 Dec 2026: the section t.m - 2 m every time, the line within 2 % of lengthM)
    const { test: tt } = testOf(b.test, soon);
    if (Math.abs((sec[1] - sec[0]) - (tt.m - 2)) > 6) return err('bad section: not this test\'s road');
    let drawn = 0;
    for (let i = 1; i < pts.length; i++) drawn += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    if (Math.abs(drawn - len) > Math.max(20, len * 0.04)) return err('bad route: its line is not its length');
    await env.DB.prepare(`INSERT INTO lc_stages (test, remixer, length_m, route, section_from, section_to, by, at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (test) DO UPDATE SET remixer = excluded.remixer, length_m = excluded.length_m,
        route = excluded.route, section_from = excluded.section_from, section_to = excluded.section_to, by = excluded.by,
        at = excluded.at WHERE lc_stages.remixer <> excluded.remixer`).bind(b.test, LC.remixer, len,
      JSON.stringify(pts.map((p) => [Math.round(p[0] * 10) / 10, Math.round(p[1] * 10) / 10])),
      Math.round(sec[0] * 10) / 10, Math.round(sec[1] * 10) / 10, me.steam_id, now).run();
    const s = await env.DB.prepare('SELECT length_m, section_from, section_to FROM lc_stages WHERE test = ?').bind(b.test).first();
    return json({ ok: true, lengthM: s.length_m, section: [s.section_from, s.section_to] });
  }
  if (path === '/api/licences/runs') return submit(req, env, me, now, deps);
  return err('not found', 404);
}
