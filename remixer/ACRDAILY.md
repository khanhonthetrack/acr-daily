# ACR Remixer: ACR DAILY's build

This folder is a copy of [ACR Remixer](https://github.com/vale981/acr-remixer) by hiro98 (vale981) and its
contributors, **GPL-3.0-or-later** (LICENSE, LICENSES/, REUSE.toml): its backend (`stagegen/`), the open-source Oodle
shim, the PyInstaller spec and the tests. Not the GUI. It is a separate program under its own licence, not part of the
ACR DAILY app (MIT): the app downloads its build and runs it as a command line (client/acr_daily/remix.py).

- Upstream: `main` at `4595341b6eee693915099d13a5d32a92fe74640a` (after v0.4.5, 7 Dec 2026: synthetic-stage and pace-note work).
- Version: VERSION (`0.4.5-acrd.N`). The workflow .github/workflows/remixer.yml builds
  `stagegen-backend.exe` and publishes it as release `remixer-v<version>`; the app fetches it by its SHA-256
  (remix.VERSIONS). A published version is never rebuilt: change VERSION for any change here.

## 0.4.5-acrd.21 (31 Dec 2026): another mod's stage list that can't be read no longer stops every stage

"only 60 of 70 rows found": the topmost copy of a stage table in the game was a mod's whose rows can't be told apart, and both making a stage
(its rows are tried as it is built) and putting it in failed on it, for every stage of a licence.

44. **Such a copy is left out with a note, and the next one is used** (`top_readable` in build/tables.py), as a versioned one already was. With
    nothing to fall back to, the error keeps the reason.

The roads are acrd.19's: a licence stage made with either is the same test, so the app (0.3.1) keeps the ones made with acrd.19 (client remix.MADE_BY).

## 0.4.5-acrd.20 (29 Dec 2026): no wall across the road behind a join

Event 405's SS7 (Bollene, seed 420488, 4300 m; ACR DAILY issue #127): "a wall appears on the road", a DNF for everyone. Built
again with acrd.19 it was still there: 60 cm of rock over the whole width at 1083 m, 11 m behind a join. The build's own check
said so ("STEPS in the road ... 1083 m (+0.8 m: +62 cm)") and nothing acted on it.

43. **A prop that would stand on the new road is cut or left out** (`standing_on_road`, `props_off_road` in build/wp.py): a prop goes whole
    with the piece its pivot is nearest to, so the end of a long wall beside the source road reached over the road that the join
    leads to. Its collision, where it goes, is looked at every 25 cm: anything 15 cm to 2 m over the road, up to half a metre from
    its edge, that did not stand on the source road. One over 10 m long is cut up over the pieces, as the long rockfaces are, and keeps what
    is beside its own road; a shorter one goes. The check says which.

Only stages with such a prop differ from acrd.19's.

## 0.4.5-acrd.18 (16 Dec 2026): a pace-notes stage's ground as the player sees it

The user, driving the first Club test: "levitating signs in the air, levitating rocks", an "underworld hole bug", "some
roads which seem like a mashup of road and grass". The drive check passed every stage: it probes the collision under the
wheels, never what is drawn. `stagegen/build/visualcheck.py` (`check <build> --seen <level>`) reads the finished container
as the game does, and compares every object's height over the drawn ground with the original level's. On Hafren North C1:
28 of 80 objects and 10,000 plants and rocks in the air, grass over the road in 17 places, ledges up to 9.9 m, 3 m from
the road. Now none of them.

30. **The ground takes the level's real terrain around its start and finish** (`build/synthground.py` `real_field`,
    `OriginalGround`): it had the real cross-section out to 22 m and made-up hills beyond it, so houses and walls stood on
    hills that were not there. Where the level draws no ground (behind Munster's garden walls), the ground around it. The
    cliffs and embankments (meshes of their own in Greece, Monte Carlo and Hafren North) are ground too.
31. **Everything stands as high over the drawn ground as over its own** (`wp.py` `synth_reground`): the old height came
    from the track tiles' collision alone. Where a start has none (Hafren North's first 267 m), it read another place's
    and every sign, board and spectator hung 3.0 m up, the cap. A prop at a join whose foot no longer fits is left out.
32. **The level's own road at the start and the finish too**, not a plain generated one; the generated road carries on
    30 cm under it everywhere, at every detail level (it was cut away there: holes where a coarser level had no
    triangle). Along the generated stretch, a verge on top of a wall is left out: the wall isn't there, it hung.
33. **The backdrop terrain isn't drawn**: at the start it lay at the same height as the generated ground, grass and road
    through each other.
34. **The ground beside the road is joined to the road's strip at its own edge points** (`synthground.stitched`): the strip
    is pulled in on the inside of corners, and the coarse ground beyond it lay up to 10 m lower: a ledge to look under.
35. **No ground through the real verge, no spikes**: the coarser generated ground came through the hollows of the real
    road's verge as a net of dark triangles (Munster), and one cross-section that read a cliff's top stood up as a spike
    (Bollene). What is wholly hidden lies lower, a verge the ground covers isn't drawn, a lone reading goes.
36. **Nothing on the road that grew over or under it**: trees on the hill over Bollene's tunnel came down onto the road
    (nine of them before National 15's finish, ACR DAILY 16 Dec 2026). The audit names anything but grass on the road.
37. **Every post-race camera at the stage's finish**: Hafren North has four, one was moved, and the results showed trees
    in an empty sky.
38. **No net on the banks** (acrd.19): the generated ground's material had its masks stretched to 1000 km, and its depth
    effect broke up into a net of black cells (Munster). 250 km (at 100 Bollene turned mossy); found by trying sizes in the running game.
39. **The car on the village's street, not in it** (acrd.19): Bollene's streets lie 10 to 27 cm over the route line the
    driven surface followed, for the first 44 m: driven at the street's height there.
40. **The generated road all road** (acrd.19): where the level has no road mesh (Elatia from 234 m to 1 km, every start and
    finish piece's ends) part of it was drawn in its template's roadside material: moss on the driving line.
41. **Stages built while another is installed** (acrd.19): the stage list, rewritten then, is waited for; the build stopped.
42. **No trench beside the road** (`no_trenches` in build/synth.py, 0.4.5-acrd.19). Where the level's road stands on a
   wall, the generated road copies the drop beside it; on the inside of a corner the ground farther out comes back to
   the surrounding ground's height, and a trench up to 6.8 m deep and about 3 m wide was left 4 m from the road. A car
   going wide at Bollene (World 15, 1850 m) fell into it. Filled along the generated road up to 0.8 m under the lower of
   its two sides; a slope, or a wall with the valley under it, stays. Measured on all 75 licence stages before: Bollene
   worst, Saverne and Munster 2 to 4 m. After, World 15: 6.8 m became a 1 m ditch. The build's own drive check reads the
   route line and the wheels only, so it did not see these.

Road, collision along the route, timing lines and pace notes are as acrd.17's: times stay comparable. About as fast to make.

## 0.4.5-acrd.17 (15 Dec 2026): the same stages, made faster

The user: "is there a faster way to build licence tracks?". Every file comes out the same, byte for byte, as 0.4.5-acrd.15's
and acrd.16's source makes it (six licence tests from five levels and two remixed stages compared), in about half the time
or less.

27. **Tree spots** (`stagegen/build/scatter.py`): scipy's Poisson disk sampling tested one candidate at a time in Python,
    a quarter of a licence test's build. The same draws, a centre's 30 candidates tested together: 10 times as fast.
28. **Ground over points, and trees moved** (`mesh_clip.surface_over`, `foliage.move_hism`): all triangles, all boxes of a
    component together instead of one by one.
29. **The game's containers opened once** (`extract/iostore.py`), not for each of a build's 2,000 reads, their indexes read
    once, and the stage just written opened once to be checked.

## ACR DAILY's changes (players' reports on REMIX, 3-10 Dec 2026)

1. **Collision follows the actors** (`collision_follows_actors`, on): each prop's baked collision now does what its
   visual did (moved with the same transform, kept, or dropped), instead of being assigned triangle by triangle with
   another rule. Fixes invisible walls and rocks beside the road (parked giant scenery, hidden tape poles, cut route
   cells, repeated pieces), and props with no collision (log stacks, PCG rocks). Off: `--cfg collision_follows_actors=false`.
2. **Service park props taken along by a piece keep their collision.**
3. **Joins: exact inverse of the join smoothing** for ground ownership (`join_exact_inverse`, on): both pieces no
   longer drop the same ground beside the road at a join.
4. **The build never hangs at "finishing"**: the drive check's triangle search bounded, and run with a 600 s limit.

Checked with the tests (`python -m pytest tests -m "not game"`) only; not yet driven in the game. These should go back
upstream as pull requests (AGENTS.md).

## 0.4.5-acrd.15 (14 Dec 2026): room to stop after a pace-notes stage's finish on Fredriksberg

23. **A finish piece long enough to stop on** (`stagegen/cli.py` `_finish_cut`, `MIN_FINISH_PIECE_M` 100 m): a
    `--pacenotes` stage keeps the level's last piece between tile crossings; Fredriksberg's is 59 m, so the road ended
    49 m after the forced finish and its stop control came 9 m after the line (every run braked too late: the game's
    5 s). A last piece under 100 m takes the one before it too (Fredriksberg: 1182 m; the stop control 148 m after the
    finish, as on the real stage). The other levels' last pieces are 141-392 m: unchanged. The join is better too (C10:
    -27 deg; with the 59 m piece a 60 deg kink and a 13 % step that the smoothing left sharp).
24. **A level's split inside that piece goes onto the timed road** (`gates.gate_plan` force): the finish line is at
    the last piece's start, so a split between it and the level's own finish would come after the line, the game's
    sectors out of order (no finish). Spread with the others, in order. (None of the eight levels has one there now.)
25. **Emptying a template tile's other meshes needs no vertex layout** (`build/mesh_fill.py` `fill_payload`): a LOD
    that shows nothing gets one point and no triangles; its tangents, UVs and colours are left. One of the templates
    picked for Fredriksberg's long finish piece had a LOD the remixer can't read ("LOD 1: vertex data layout not
    understood") and stopped the build.
## 0.4.5-acrd.14 (13 Dec 2026): a pace-notes stage's stop control after its finish; no ground over the road

21. **The stop control goes with a moved finish** (`stagegen/build/gates.py` `stop_plan`, `STOP_KINDS`;
    `timing_stations`' `stop`; `stagegen/build/wp.py` `STOP_KINDS_`): with the finish forced to the end of the
    generated road (acrd.13), the stop control (`BC_EndSequenceTrigger_C`: crossing it ends the stage, the results
    and SERVICE PARK come; the post-race camera; the arch over it) stayed with the level's last piece: 0-152 m after
    the finish, or before it where it stands just before that piece (Elatia 4 m: the stage never ended; Bollene
    16 m: the stage ended as the finish was crossed; Vargasen 15 m after it). It now stands as far after the finish
    as on the real stage (212-350 m) where the road allows, at least 120 m, and 40 m before the road's end (Rookie:
    91-212 m). Driven: Hafren South, Elatia, Vargasen and Bollene end at their stop with results and SERVICE PARK.
22. **The surrounding ground's coarse LODs kept under the route** (`stagegen/build/synth.py` `under_route`, used by
    `wp.py` for each ground tile's LOD1 and LOD2): those LODs take every 2nd / 4th point of the 30 m grid, and their
    60-120 m triangles bridged dips in the road (Elatia's start road: the 60 m LOD 1 m over it from 14 to 38 m, the
    120 m one up to 12 m). The game drew them close up: the car drove under a grid of ground (R6, Skoda Fabia RS
    Rally2, 25-30 m). Now the corners of any coarse triangle within 2 m of the route line (and 4, 8 and 15 m beside
    it) go down by the difference. The 30 m grid itself already sinks 3 m under the route.

## 0.4.5-acrd.13 (13 Dec 2026): a pace-notes stage timed from its start line to its finish line

20. **A pace-notes stage's start and finish lines at the ends of its generated road** (`stagegen/build/gates.py`
    `gate_plan(force=True)`, `timing_stations`' `start_line`, from `stagegen/build/wp.py` when the layout has a
    connector piece): the start line 10 m before the generated road, the finish line 10 m after it, so the game's own
    clock times the road written as notes and nothing else (ACR DAILY's licence tests: "the time on the whole stage
    matters", the user). The start group (spawn, start trigger, gantry) moves with the forward start line, keeping
    its distances to it; the level's forward start line is told from the reverse variant's by the cells' data layers
    (`_cell_variants`). Remixed stages (no connector) are unchanged. Checked with the tests and the lines' new places
    in two builds (Hafren South R1, Saverne C7: start 112 m -> 274 m, finish 9180 m -> 814 m around a 520 m road);
    not yet driven in the game.

## 0.4.5-acrd.12 (13 Dec 2026): a remixed stage's splits in order, so it finishes

19. **A remixed stage's splits go on its road in the level's order** (`stagegen/build/wp.py` `_ends_are_the_levels`,
    `stagegen/build/gates.py` `gate_plan`'s split rule, until now for pace-notes stages only): the game times a stage
    sector by sector, in order. A remixed stage kept each split with the piece holding it, or where it was when none
    did, so some were kilometres from the new road and others on a piece driven backwards: the finish line was
    crossed with the clock running on. The REMIX daily of 12 Dec 2026 (Fredriksberg, seed 716978: splits at 2330 m,
    off the road, and 4866 m, on a reversed piece) finished for 27 drivers of 104 ("no finishing box", Discord).
    When the stage's first and last pieces are the level's own start and end (forwards, as its search forces them),
    the splits between them are spread over the new road in their order, as for the pace-notes stages; the start and
    finish stay with their pieces.

## 0.4.5-acrd.11 (13 Dec 2026): a mod's versioned packages left out, not a failed build

18. **Versioned packages are left out** (`stagegen/extract/zen.py` `VersionedPackage`, `stagegen/build/tables.py`
    `top_readable`): JAnVi Sim Tech's stages (overtake.gg) carry versioned copies of the game's stage tables (their
    properties tagged, which this reader doesn't read). With them in the game every REMIX and licence stage failed to
    build ("versioned zen package") and the `tables` command too. Now a mod's copy that can't be read is noted and its
    rows left out, and when the copy the game would load is one, the last readable copy is used instead (the merge
    and the menu-table container's header alike). Checked on a copy of the game's Paks with JAnVi's demo in: a stage
    builds and installs, `tables` writes with ACR DAILY's own stage list over JAnVi's copy and without it. (JAnVi's
    stages reach the menu through ACR DAILY's stage list, which reads them with Sando's tools.)

## 0.4.5-acrd.10 (13 Dec 2026): Saverne's finish arch, found by its class

17. **A gantry is known by its class too** (`stagegen/build/gates.py` `kind_with_class`): an actor's kind was read
    from its name only, and Saverne's start and finish arches are `BC_GantryAlsace` actors named
    `StaticMeshActor_UAID_...`. The forward finish's (9180 m) has only its truss legs as meshes of its own, narrower
    than the 3 m the mesh gantries need, so it stayed 8 km from the new road; the one gantry acrd.9 moved over the line
    (9240 m) is the reversed stage's start arch, in the reverse's props data layer, never shown driving forward. The
    class (the export's class import) now says it is a gantry, in the gates and the move alike. Saverne C7 driven: the
    Rally Alsace arch over the line at 814 m, where the clock stops. Munster's and Bollene's mesh-named gantries are
    found as before (2 and 4 in their finish groups: acrd.9's one-gantry rule does not apply, as before).

## 0.4.5-acrd.9 (13 Dec 2026): the finish arch where the clock stops

16. **A finish group's one gantry goes over the line the clock stops at** (`stagegen/build/gates.py`): the game stops
    the clock at the group's first line. Saverne's finish has lines at 9180 and 9240 m and its one gantry over the
    second, so on a test the arch stood 60 m after the finish. When a moved finish group has exactly one gantry and it
    is not over the first line, it goes there. Groups with a gantry over the first line (Elatia, Bollene, Munster,
    Vargasen, Fredriksberg, Hafren South) and mesh gantries are as before. Saverne C7: the arch at 814 m, the line.

## 0.4.5-acrd.8 (13 Dec 2026): no parked cars at a moved finish

15. **The stop control's cars and marshals go from a moved finish** (`stagegen/build/gates.py` `stop_clear_lateral`,
    `build/wp.py`): a finish line moved onto the last piece (item 6) stands among what was after the level's own
    finish, its stop control: on Elatia the last piece starts there, and the moved line had an SUV and a motorhome on
    the road 10 m after it and marshals on it (the braking zone). Parked vehicles within 10 m of the road and crowd
    spawners within 7 m, from 50 m before the moved finish to the road's end, are taken off with their collision. A
    finish a piece holds is untouched. Elatia R4: 15 vehicles and 1 crowd.

## 0.4.5-acrd.7 (12 Dec 2026): a forest around generated stages

13. **The generated surroundings are planted** (`SYNTH_FOREST_M`, 800 m from the route, trees ~9 m apart): only
    the 60 m beside the generated stretch had trees, and the bare surrounding ground showed, past where grass is
    drawn, as grey hillsides standing up against the sky. The level's spare forest trees (those no piece keeps) go
    there, in a random order, never on a kept piece's own ground. Hafren South (Rookie R1): a grey wall at the end of
    the first straight, the ground 30 m up 500 m ahead.
14. **The start and finish gantries go with their lines** (`stagegen/build/gates.py`): items 6-8 moved only the
    timing actors, so the clock started and stopped but the gantry over the road (what the driver sees as the
    start or the finish: `BC_Gantry<Country>_C`, or on Munster and Bollene two `SM_RallyGantryHalf7m` meshes)
    stayed in the level's original place. A gantry within 10 m of a moved line now goes with it; one at a line a
    piece holds moves with the piece, as before.

## 0.4.5-acrd.6 (12 Dec 2026): generated stages' ground

9. **Plants, rocks and props on a generated stage stand on its ground** (`stagegen/build/wp.py`): the stage's first
   and last pieces keep their own plants and props, but their ground is the generated strip (the real cross-section
   only near the road). Those beyond it kept their real height and floated or sank; the ones bent onto the generated
   stretch stood on the strip's first draft, made before it is blended into the surrounding ground. Each now keeps its
   height above the ground it stood on. Elatia and Vargasen: grass, bushes and rocks metres up beside the road.
10. **The strip's terrain goes 30 cm under the bent real road both ways**: the sign was the wrong way round, so the
    terrain above the road stayed and the terrain under a raised verge was pushed further down.
11. **The generated road is hidden only where the bent real road is under the route** (checked every metre). Where
    the bend left a gap, the car drove on bare terrain.
12. **The landscape tile moving with the start piece goes under the generated road**: it kept its real heights all
    around the start area, and a route coming back near the start ran under it. Hafren South: grass up to the bonnet
    for 40 m before the finish, the road gone.

## 0.4.5-acrd.5 (12 Dec 2026): the splits on the new road

8. **A pace-note stage's split lines are on its generated road, in order** (`stagegen/build/gates.py`): the game
   times a stage sector by sector (each RaceSector has an Index: 0 the start, the last the finish, the splits
   between; read in the game with a UE4SS probe). The splits no piece holds stayed where they were, kilometres from
   the new road, and the game then sometimes took no finish: Bollene C14, Saverne N8 and Munster N9 crossed the
   finish with the clock running on (the HUD gave the stage 2.1-5.4 km). They are now spread between the start and
   the finish lines, 15 m clear of both. Driven in the game: C14, N8, N9 and C10 start, time and finish.

## 0.4.5-acrd.4 (12 Dec 2026): the finish on a short last piece

7. **The finish line goes on the last piece however short it is** (`stagegen/build/gates.py`): 6 left it where it was
   when the last piece was shorter than its 10 m margin and 60 m run-out. Fredriksberg's is 59 m, and its finish
   (near the level's start) was crossed on the generated road: the stage ended at 371 m of 642. Now it goes 10 m into
   the piece with at least 25 m to stop. Driven in the game with 6 (acrd.3): the Club tests on Hafren North, Elatia,
   Saverne and Bollene start, time and finish.

## 0.4.5-acrd.3 (12 Dec 2026): pace-note stages start and finish

6. **A pace-note stage's start and finish lines are on its first and last pieces** (`stagegen/build/gates.py`,
   `build/wp.py`): `--pacenotes` keeps the level's first and last pieces between tile crossings (`0-1`, `N-2..N-1`).
   The start and finish lines (RaceSector, with the start sequence's trigger and target point) moved only with a piece
   that holds them, so where the first crossing comes before the start line (Bollene 57 m / line 172 m, Elatia
   68 / 214-318, Vargasen 61 / 228-290, Fredriksberg 121 / 254-374) the car never crossed it and the clock never
   started, and where the last piece begins after the finish line (Bollene, Elatia, Saverne, Fredriksberg) the stage
   never finished. The lines are read from the level's cells (every variant's at each end, not the reversed route's);
   those outside the pieces are put on them: the start's, in order, just before the first piece's end (10 m), the
   finish's just after the last piece's start. Longer pieces were tried first: the generated road must keep 70 m from
   them and often could not. The generated road, and so the timed section, is unchanged. Checked with the tests
   and the lines' new places in a build; not yet driven in the game (the PC was locked).

## 0.4.5-acrd.2 (12 Dec 2026): the game no longer crashes at start

5. **DT_TracksTextures rows read right** (`stagegen/build/tables.py`, `_row_offsets`): a row whose first field is an
   asset path (`/Game/...` then its asset's own name) was split in two, so the merged table the install writes was a
   few bytes off (each texture row is 30 bytes) and the game stopped at start with "DT_TracksTextures: Serial size
   mismatch" (seen with 1 and with 15 licence stages installed). A name right after the path of an asset of that name is
   now never taken for a new row. Checked: every installed mod's DT_TracksTextures parses at 30 bytes a row, and the game
   starts with the tables the fixed install writes.
