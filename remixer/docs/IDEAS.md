<!--
SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
SPDX-License-Identifier: GPL-3.0-or-later
-->

# Ideas and open questions

Things that were looked into but not built (yet), with what is known. Pick
one up, or open an issue to discuss it first.

## Mix different stages (pieces from several levels)

**Status (0.4.0):** the two stages of **one rally** mix (experimental,
command line: `--mix`, `--concat`, `Name:a-b` pieces in `--sequence`; see
`stagegen/mix.py`). Open: the window, share codes, the other stage's rally
props and its own background terrain, and stages of **different rallies**
(below). The text below is the original analysis.

Today every stage is built from **one** source level: its pieces are cut,
moved, repeated and joined, and a new level is written from that level's
cells, terrain tiles, collision and tables. Mixing pieces of two stages, or
chaining whole stages, needs content from several levels in one world.

The install has two stages per rally (Wales: Hafren North + South; Greece:
Elatia + Loutraki; Alsace: Munster + Saverne; Monte Carlo: Bollene +
Sisteron; Sweden: Vargasen + Fredriksberg).

What it would take:

| Part | Same rally | Different rallies |
|---|---|---|
| Pieces tagged with their source (`HafrenNorth:3-6 HafrenSouth:7-11`) | moderate | same |
| Cells of two levels in one new level: rename both, merge the runtime spatial hash (the cell copies for repeats are a template) | core work | same |
| Main level: sky, lighting, start/finish and route actors exist once; one stage hosts, the other's actors are appended or dropped | hardest part | same |
| Collision, terrain tiles, foliage: existing code, run per source | mostly there | same |
| Environment (sky, light, weather, tyres follow the host rally) | identical | does not fit: foreign terrain under the host's light, gravel next to snow |
| Joins between stages (road width, terrain style) | similar | visible seams |

Estimate: several days for two stages of the same rally, with risk (the
engine is picky about World Partition data, as the cell copies showed).
Suggested first milestone: Hafren North + South back to back (two big pieces,
one join, no new search).

Chaining **all** stages is the same work; only one environment can be active,
so most of the route would look wrong, and the build would exceed 10 GB.
Chaining with a loading screen in between is what the game's own rally mode
already does.

### Runtime alternatives

- **Dynamic unloading** is already what World Partition does while driving;
  memory is not the limit, getting two levels' content into one world is.
- **Teleport** from the end of stage A to the start of stage B (both in one
  world) would avoid the join, but still needs the merging above, needs UE4SS
  on players' PCs (Remixer works with plain mod files today), and the game's
  stage logic (route spline, distance, timer, respawn, finish) expects one
  continuous route.
- **Load stage B at runtime as a level instance** (`LoadLevelInstance`) at an
  offset next to stage A, near A's finish. If this works for World Partition
  levels, no merging would be needed at all. Unreal may not support runtime
  level instances of World Partition maps; untested. Cheap experiment (about an
  hour with UE4SS): while driving Hafren South, load Hafren North as an
  instance and check whether its cells appear.

## Fully procedural stages from the game's assets

**Status:** planned, after the current round of visual fixes. The remixer
stays the way to get the real stages; this is a second kind of stage next to
it, not a replacement.

**First feasibility result (2026-12-05):** a level cooked by the stock UE
5.6.1 engine **loads and renders in ACR**: a generated 1.8 km road and terrain
strip (geometry from Python, assets built by editor Python with Geometry
Script, cooked by UAT into its own chunk, installed in `~mods`, opened with
LoadTrace, photographed with the direct tour). Findings:

- Cook with **versioned properties** (`BuildCookRun ... -VersionCookedContent`).
  The default unversioned cook crashes even for an empty level ("Bad import
  index" in a light component): ACR's engine classes differ from stock, and
  unversioned data only matches identical class layouts.
- Editor build ~20 s, cook ~25 s, load in the game ~25 s.
- Own materials don't render (engine checker fallback); **the game's own
  materials work** through stand-ins at their exact paths in a never-cooked
  folder (`DirectoriesToNeverCook`, `[CookSettings]
  CookContentMissingSeverity=Warning`). The parent materials without masks
  show only their first layer; the game paints road, verge and grass with
  per-tile mask virtual textures (`MasksA`/`MasksB`: a 9-material blend).

### Minimum product and the chosen route (2026-12-05)

Minimum product: a gravel, snow or tarmac road with interesting turns and
pacenotes, some trees and shrubs, inspired by the real stages.

The car drives on the stage's **baked collision** (`DA_<Location>BakedData`),
which the remixer already writes, so the synthetic stages build on the
remixer instead of on a fully cooked level:

- **Host:** a remixer level of the chosen surface (Wales gravel, Sweden snow,
  Monte Carlo tarmac) brings sky, light, weather, start/finish, timing, route
  spline, menu entry and install.
- **Route:** a generator for interesting turns, with curvature, corner
  sequences and crests from the real route splines; pacenotes from
  `stagegen/pacenotes.py`.
- **Geometry:** the host's tiles hidden; generated road and terrain with the
  host's road and terrain materials, written into **template meshes** cooked
  once by us and shipped (our writer fills in vertices and triangles, as
  `mesh_clip.py` rewrites cooked meshes): **players need no Unreal**.
- **Collision:** generated from the same geometry into the baked collision.
- **Foliage:** the host's trees and shrubs placed by rules (instances, as
  the remixer already moves them).

**Pieces keyed by pacenote** (user's idea): a synthetic piece is
`pacenote x arc length x elevation change x variant`, e.g. `L4`, 80 m,
+6 m, seed 17: direction and severity (later modifiers: tightens, opens,
long, over crest), arc length and elevation change in classes, the variant a
seed for everything random inside the class (exact radius, camber, width,
edges). Pieces are generated from key + seed, nothing is pre-built.

- Fixed boundaries make every join exact: straight ends (each corner carries
  its clothoid entry and exit), the same cross-section and grade at the ends.
- Terrain and foliage are not part of a piece: generated for the whole stage
  after chaining, from noise over world positions, so they are seamless too.
- Real stages as inspiration: their pacenote sequences (which corner follows
  which, lengths, grades) give a Markov chain that generates stages driving
  like Wales or Monte Carlo.
- Pacenotes are exact by construction (still checked against the geometry);
  the layout search (no self-crossing, bounds, length) works as in the
  remixer; share codes are a list of keys and seeds; later the GUI can build
  a stage written as pacenotes.

Ways to describe a stage (all end as the same piece sequence; thoughts):

1. **Mix in percentages:** e.g. 30 % fast (5-6), 50 % medium (3-4), 20 %
   slow (1-2, hairpins), plus length and character (flat, rolling, mountain).
2. **Style of a real stage:** "drives like Hafren South": that stage's
   corner sequences, lengths and grades drive the generator; combined with
   (1) by reweighting the chain to the requested mix, so the rhythm stays
   realistic (a braking zone after a fast section, not a hairpin out of a 6).
3. **Pacenotes in, stage out:** written in the co-driver's language, e.g.
   `L4 long into R2 tightens 100 crest R5 50 L3`: `into` = no straight,
   `100` = 100 m straight, modifiers pick the piece's shape. Mixed forms too:
   random, but "a hairpin at 2 km", "the last kilometre fast".

Refinements: severity (radius, speed) and turn angle are separate keys (an
L4 can be a kink or a 90-degree corner; the arc length follows); a fixed
sequence can cross itself, so straight lengths, exact angles and elevation
are adjusted to resolve it, keeping the sequence, and the tool says so when
it can't; the built stage's pacenotes are regenerated and compared with the
request; road width, verges and foliage follow the host location.

**Progress (2026-12-06), `--cfg synthetic_ground=true`** (experimental):
the route still comes from a normal remixer layout, but everything the car
drives on and sees near the road is generated (`stagegen/build/synth.py`,
`mesh_fill.py`): a road cross-section and terrain strip along the route
(150 m, blending into the surrounding ground, kept to its own stretch where
the route comes back near itself), 2 km ground tiles around it, all filled
into the host's track tiles as templates (every LOD), with matching baked
collision. Drive check: no holes, no steps, gravel all the way. Learned: the
backdrop must stay (it writes the runtime virtual texture with the ground
colours the road and terrain materials read). Open: the terrain material's
masks (its layers show in odd patterns), foliage of our own, and above all
**free centrelines** (a generated middle between the host's start and finish
pieces: the build's pieces are cut stretches of real tiles, so a generated
piece needs its own path through actor and foliage assignment).

**Minimum product working (2026-12-06), command line:**
`stagegen build --level <host> --synthetic-middle 3000 --seed N
[--corners slow:20,medium:50,fast:30] [--road-width 6.5] [--road-width-var 0.15]`
builds the host's real start and finish pieces with a generated road in
between (straights and corners from the corner mix, clothoid ramps, grade
limit, kept clear of itself), pacenotes from the new road, the host's road
surface and ground (what lies under and beside its own route line), its
trees planted along the generated stretch, the generated surroundings, and
the start/finish pieces' props kept off it. Checked in the game and with
the drive check on gravel (Hafren South), snow (Vargasen) and tarmac
(Bollene). Since then: the window (GUI section "Generated road"),
pacenotes in / stage out, and the host's real road and terrain out to
22.5 m bent onto the generated corners, with collision from the host's
real cross-section (camber, verges, ditches, real road width).

First drive by the user (2026-12-06): "it drives but it's strange"
(jagged terrain, road a bit narrow and floating above the terrain, poor
camber, the map very flat), "but otherwise pretty cool". Answered by
the real cross-section and bent terrain above, smoother noise, crests and
dips on the road (up to 12 %), and hillsides from 20 m beside the road
(about ±12 m at 60 m). Next: the user's next drive; more pacenote calls
(below); the snow triangle pattern at Vargasen 1000 m.

Second drive (same day): "pretty drivable"; terraces beside the road at
0.7 km (fixed: the section read only the track tiles, see git log);
the road still feels narrower than in the built-in stages; the ripples
were only visual.

**Ground texture: fake gravel roads** (user's request: "maybe the ground
texture could be generated as well (otherwise there are weird fake gravel
roads everywhere)"). **Mostly solved:** the terrain materials
(`MI_Terrain9MatBlend10xx`) place their masks by position, one mask per
`TileSize(meters)` (350 m on Hafren South); on the templates at the
origin the host tile's mask, its road included, repeated every 350 m.
The templates' materials now get a huge negative tile size (one grassy
corner of the mask all over; `stagegen/build/matinst.py`). Left: a few
darker, slightly dotted patches where a template's corner is another
layer; snow materials (Vargasen) have no such parameter. The Vargasen
1000 m triangle pattern is gone in the builds since the real
cross-section. Before that, ruled out with builds and camera tours (no
visible change): the generated strip's UVs (constant UV), the
backdrop's UV0 (a planar mapping onto one 4096 m mask over the level),
the bent road meshes' lateral extent (cut at the road's edge), lifting
the strip over the host's gravel areas (the collision shows grass at the
patches), the ground tiles' UVs (pointed at a road-free part of their
mask). So the terrain materials (`MI_Terrain9MatBlend10xx`, one per mesh,
nine-layer blend) take their masks by world position or through the
runtime virtual texture, not by UV. Next: read the material's parameters
and which textures it samples how (UE source/editor with the cooked
material), then either move what writes the virtual texture or give the
ground meshes a material instance with clean masks.

**Road width:** the host's border splines say 3.8 m (median) on Hafren
South; the generated road used that before 2026-12-06 (too narrow). Now
the bent real road shows its own width (gravel 6.2 m median from the
collision). Still feels narrower than the built-in stages to the user:
compare side by side; maybe an option to widen the bent road (lateral
scale of the road meshes, the terrain shifted out).

**Track selection preview:** the small preview in the track selection
didn't show the new stage's map (the menu's big route map and elevation
profile do since 0.4.3). Done 2026-12-06: the track row's own picture
row (`<stage>Track`) now shows the new forward route map; confirmed in
the game's menu by the user (2026-12-07).

Third drive (2026-12-07, 8 m road): "seems to work", "otherwise cool. i
think grass would go a long way making it look better". Dark netted
patches beside the road and a netted sheet on a bank: fixed (the bent
terrain's materials, and the strip's terrain only 25 cm under the bent
terrain; see git log). Grass, branches and rocks now follow the bent
terrain. Artifacts found and fixed since (see git log): the sheets in
the sky were the service park's terrain over the stage (stages now go
east of it); the dark netted ground and near-black grass came from the
backdrop tiles under the stretch (hidden there) and the bent terrain's
materials (only the bent road shows now). Open:
- respawn planes (RespawnPlanes spline meshes) still follow the host's
  road, not the generated one: respawning on the stretch likely wrong
- the game crashed once ("Unknown preshader opcode", Preshader.cpp) with
  the grass build; its material edits were the clean float copies only,
  so the cause is open. Looking into it found a real bug (fixed in
  `matinst.py`): edits of other values (2048) also hit integer data with
  the same bits. Not seen again in the next tour.

**Road width:** done 2026-12-06: Road width (`--road-width`) scales the
bent real road sideways (0: the stage's own).

**More pacenote calls** (user's request): beyond corners, crests and
"tightens": ditches, "don't cut", "over bridge", "keep in/out", "jump",
"bumps", "narrows", "opens", "water splash" and similar, both called on
generated roads (from the geometry: a ditch inside a corner from the real
cross-section, narrows from the road width) and accepted in
"pacenotes in, stage out". Needs the game's own call vocabulary (which
words the co-driver has recordings for).
Vocabulary: 126 words in the game's 59 tables (most common: And, Into,
OverCrest, Long, the corners, Tightens, Dist40-Dist350, Caution, Short,
DontCut, Opens, KeepIn, Brake; rarer: DitchInside/Outside, Narrows,
OverBumps, OverJumpSmall, Jump, OverBridge, Widens, BadCamber). Done
2026-12-07: distance rows, And/Into, Short, Tightens/Opens, OverCrest,
Dip, Caution. Next: DontCut/ditches and Narrows from the cross-section
and width at the corner; jumps from strong crests; the same words in
"pacenotes in".

First step (done as above): a "synthetic piece": a host stage with all tiles hidden, one
template mesh with the generated road and generated collision, driven with
the existing route, pacenote and tour tools.

Libraries (GPL-compatible, few new dependencies for the frozen backend):
pyfastnoiselite or opensimplex (terrain noise), scipy `stats.qmc.PoissonDisk`
(foliage spacing), scipy splines or pyclothoids (clothoid road curves),
shapely (road corridors and clearances), optionally trimesh;
`scipy.spatial.Delaunay` or mapbox_earcut for triangulation (not `triangle`:
its licence is not GPL-compatible). Erosion, if ever: a small numpy
implementation.

### Why

Instead of cutting existing stages apart and gluing them back together,
generate the whole stage: a new centreline, road and terrain built along it
in one piece, dressed with the game's own assets. Unlimited variety, any
length, and above all **no joins**: nearly every visual fault of remixed
stages comes from them (steps and coarse ground at joins, filler slabs,
mountains, forests and rock faces that floated where their original ground
used to be). It is less of a hack in the geometry. It moves the difficulty
into the toolchain and into making it look good.

### What exists

- Synthetic layouts from the early prototype (`stagegen/fake.py`) and
  connector pieces between real ones (`stagegen/connector.py`: Hermite curves
  matching heading, grade and width).
- Pacenotes from any geometry (`stagegen/pacenotes.py`), menu tables and
  menu maps (`build/tables.py`, `build/menu_map.py`), install/uninstall, the
  drive check and the direct camera tour (`tools/acr_tour.py`): all of it
  works for a procedural stage too.
- The game's engine version (UE 5.6) and its source, built, outside the repo.

### Two ways to build the level

1. **Write cooked data ourselves** (as the remixer does): new static meshes
   with LODs, baked Chaos collision with physical materials, World Partition
   cells and runtime hash, HISM instances, all written in Python.
   `mesh_clip.py`/`hlod.py` only rewrite existing cooked meshes; creating
   meshes, and especially baked collision, from scratch is a project of its
   own.
2. **Let the engine cook it** (the usual modding route, preferred): a UE 5.6
   project named like the game, with stand-in assets at the game's paths
   (materials, meshes, blueprints the stage refers to), the level generated
   with editor Python (road and terrain meshes, collision, World Partition,
   HLODs, foliage), cooked by the engine into an IoStore container that
   refers to the game's real assets by path. The engine then writes all the
   formats we would otherwise reverse-engineer.

   Biggest unknown: whether Kunos changed the engine in ways that break mod
   cooking (custom physical surfaces, shaders, package or class versions).
   Engine code and editor projects stay **outside the repository** (Epic
   EULA); the repo would hold only the generator scripts.

### Making it look like a rally stage

A road with scattered trees looks generic quickly. The good version is a
**hybrid**: generate road and terrain, then kit-bash the game's own pieces
along them by rules (distance to the road, slope, side, density): verges,
ditches, rock cuts and rock faces, walls, barriers, signs, buildings and
villages, the game's foliage sets, road and terrain materials with their
texture blending, decals for wear. One environment per stage (Wales, Greece,
...) with that rally's kit, sky and lighting.

Driving feel needs its own tuning: camber, crests, bumps, edge drop-offs,
the right physical surface under the wheels (the drive check measures it).

### Steps

1. **Feasibility test** (days): a 1-2 km road over generated terrain with a
   game road material and collision, cooked through the stand-in project;
   install, load and drive it with the direct tour. If ACR refuses it, we
   know before investing more; then fall back to (1) or drop the idea.
2. Road cross-section generator (surface, verges, ditches) and terrain
   around it, with plausible UVs and LODs; collision with physical materials.
3. Scattering with one rally's kit; start/finish, route spline, splits,
   pacenotes, menu entry.
4. More environments; the GUI gets a "procedural" mode next to the remixer
   (seed, length, character: twisty/fast, forest/open).

Estimate: weeks after a successful feasibility test.

## Other open items

- **Distant trees around repeated pieces:** the distant HLOD trees, treelines
  and stamped trees live in the main level, which isn't copied for repeats;
  they follow the first use of each piece, the repeats have no distant trees
  (nothing floats, the distance is just bare there).
- **Seam at the start area:** the start/service area terrain (the backdrop,
  moved as one rigid block) meets the first road tiles with a visible edge;
  the joins between pieces are fine. The height blending only acts on the
  road tiles, not on the backdrop.
- **Leftover road strip near the start** (Hafren South practice loop, about
  0.7 km): a flat strip like a road through the forest beside the stage, with
  a jagged clipped edge and parked cars on it; probably part of another
  stretch of the original road inside a tile of the piece.
- **Grass from about 4,500 m to the finish** (practice loop: reversed copy of
  7-11, then the finish piece) looks blotchier and whiter than elsewhere:
  compare with the same stretch of the original stage before treating it as
  a fault.
- **Long Elatia stage with repeats stays on the loading screen**: the 13.4 km
  share code `R2:GreeceS3Elatia:0-1021,...:FGL:37e5:3Y` (27 copied cells)
  builds cleanly, but ACR keeps loading with CPU busy and memory flat. A
  3.5 km Elatia stage with one repeated piece (15 copied cells) loads and
  drives. Next: an 11 km Elatia stage without repeats (is it length?), then
  narrow down the long layout (fewer copies, single pieces).
- **Bump before a join** (same 13.4 km stage, 11,994-11,997 m): the road
  rises 1.5 m over 20 m before the join at 12,011 m and drops 1.3 m over
  4 m. The height blending doesn't even out this join.
- **Step check measures the wrong ground there**: it only counts collision at
  most 1.5 m above the route line; where the road itself is higher, it falls
  back to the filler 8 m below and reports an 8 m pit. It should find the
  road surface first.
- **Floating terrain slivers on Greece**: strips of hillside and dark streaks
  in the sky (Elatia, 1.0 and 1.3 km). On Hafren South hiding the background
  meshes fixed this; Greece has distant terrain the filter doesn't catch.
- **acr_autotest's automatic menu path** stalls at the title screen now and
  then ("title screen does not react"), and doesn't check which stage Free
  Practice loaded: a wrong stage gave a tour of empty space. Ideas: retry
  with a timeout and a keyboard fallback, wait for the loading screen to end,
  have the StageTest mod report the loaded level and abort on a mismatch.
- **Barrier tape** is hidden for now (`WPConfig.tapes = "hide"`): each tape
  hangs from one pole and ends at the next, so poles moved by different
  pieces (or parked) stretch it across the map. Proper fix: move pole chains
  together and cut them at piece joins.
- **Terrain walls with close repeats:** when the same piece lies several
  times side by side at different heights, the cut edge of the higher terrain
  shows as a steep wall in the distance. Seam blending (60 m) isn't enough;
  ideas: lower the higher terrain over a wider zone, or filler ground in front.
- **Compressed stage containers** (zlib: 8 km stage 0.87 -> 0.42 GB) read back
  correctly, but ACR returns to the main menu when loading them, even with the
  container and per-chunk Compressed flags and raw incompressible blocks. No
  game log (shipping build). Guess: ACR accepts only Oodle in IoStore, which
  can't be written here. Retry only with a new idea.
- **Error when leaving a stage** reported by one user (UE error on exit); not
  reproducible here, details requested.
- **Track preview maps in the game:** the stage menu shows the new route
  map and elevation profile since 0.4.3; whether the in-stage map still
  shows the original route is unchecked.
- **Option to switch pacenotes off entirely** (no co-driver calls), for
  driving blind or learning a stage by heart.
