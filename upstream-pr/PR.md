**Title:** Fix invisible walls, missing collision, join gaps and builds stuck at "finishing"

## What does this change?

Players of ACR Daily (which builds its daily REMIX stage with ACR Remixer) reported, on stages built with 0.4.3 and 0.4.5:

- invisible walls and rocks right beside the road
- log stacks and other props you could drive through
- a gap in the road at a join that launched the car
- a build that stayed at "finishing" (99 %) and never ended

This PR has four commits, one per problem. Each commit message gives the cause in detail.

1. **Drive check: bounded triangle search, build never hangs "finishing"**
   - The drive check after a build searched every coarse ground triangle for every route sample as soon as the stage had one huge triangle, such as a plane under the map. Long stages could take minutes and gigabytes of memory.
   - It now searches in size classes that double, with the same results (a 3 km test stage: 14 s / 1 GB before, 0.8 s / 116 MB after).
   - It runs with a 10-minute limit and reports SKIPPED instead of holding the build.
2. **Collision follows the actors: no invisible walls, no props without it**
   - Baked collision was assigned triangle by triangle (nearest piece, lateral limit, ownership), while the visible actor moved by its pivot, was parked, or stayed behind. Wherever the two rules disagreed, the collision and the prop came apart.
   - Now each actor's collision does exactly what its visual did: moved with the same transform, kept in place, or left out.
   - Also fixed: hidden trees (`--no-forest`) that still had collision, PCG rocks and logs with none, and collision copied once per repeated piece.
   - Switch: `WPConfig.collision_follows_actors` (`--cfg collision_follows_actors=false` restores the old rule).
3. **Collision: service park props a piece takes along keep collision**
   - Service-park props moved into the new stage lost their collision. They now get a moved copy, and the park keeps its own.
4. **Joins: ownership looks up the other piece with its smoothing undone**
   - At a join, the terrain-ownership lookup ignored the join smoothing (shears of up to a few metres), so both pieces could leave a spot of ground out.
   - The lookup now goes through the exact inverse of the shears (fixed-point iteration, under 1 mm).
   - Switch: `WPConfig.join_exact_inverse`.
   - This is a likely cause of the reported gap, not a confirmed one.

Both behaviour changes default to on and can be switched off on their own.

## How was it tested?

- `python -m pytest -m "not game" tests`: 153 passed. New synthetic tests cover:
  - moved collision lands where the engine draws the moved mesh (with pitch, roll and scale)
  - layers without a copy drop their collision
  - foliage collision parts follow their instances
  - the unwarp inverts random joins to 1e-13 m
  - a huge triangle gives the same drive report quickly
  - a slow or failing drive check is skipped or reported
- `ruff format --check`, `ruff check` and `reuse lint` are clean.
- A Windows PyInstaller build of the backend runs, and ACR Daily ships it as `0.4.5-acrd.1`.
- **Not yet checked against a real game install.** The build report and in-game driving are still to do. Feedback from a real build is very welcome.

- [ ] The build report shows no new problems (drivability, "fail to re-decode", filler coverage)
- [ ] Driven in the game (if it changes what gets built)

Based on upstream `main` at 4595341. Thank you for ACR Remixer!
